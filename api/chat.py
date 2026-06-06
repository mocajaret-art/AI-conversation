"""
核聚变知识库问答接口
普通问答：LangGraph 检索→撰稿（~15s）
实验规划：LangGraph 检索→提取→校验→规划（~50s，带条件重试）

流式输出每个 Agent 的结果，用户可渐进查看。
"""

import os, hashlib, json, uuid, datetime
from fastapi import APIRouter, HTTPException, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from embedding import load_api_key
from vector_store import VectorStore
from graph.workflow import run_rag
from db.database import get_db, async_session_maker
from db import crud

router = APIRouter()
vector_store: VectorStore = None

class ChatRequest(BaseModel):
    question: str

class ChatResponse(BaseModel):
    answer: str
    sources: list = []

_streaming_locks = {}

def init_vector_store():
    global vector_store
    load_api_key()
    store = VectorStore()
    if store.load():
        vector_store = store
        print(f"向量存储已加载，共 {store.count} 条向量")
        return True
    print("未找到向量存储，请先运行 build.py")
    return False


def sse(event_type: str, content: str) -> str:
    """构建 SSE 事件"""
    return f"data: {json.dumps({'type': event_type, 'content': content}, ensure_ascii=False)}\n\n"


def _stream_answer(question: str):
    """流式输出 —— 每个 Agent 完成后立即推送，完成后写入 DB"""
    lock_key = hashlib.md5(question.encode("utf-8")).hexdigest()
    if lock_key in _streaming_locks:
        yield sse("error", "该问题正在处理中")
        yield "data: [DONE]\n\n"
        return
    _streaming_locks[lock_key] = True

    session_id = hashlib.md5(question.encode("utf-8") + os.urandom(4)).hexdigest()[:16]
    task_id = None
    start_ts = datetime.datetime.utcnow()
    answer_text = ""
    sources_list = []

    try:
        # 创建 DB 任务记录（在后台线程中通过 run_coroutine_threadsafe 执行）
        yield sse("status", "检索文献中...")
        result = run_rag(question)

        if result.get("error"):
            yield sse("error", result["error"])
            yield "data: [DONE]\n\n"
            return

        if result.get("is_experiment"):
            yield sse("status", "参数提取中...")
            params = result.get("extracted_params", {})
            yield sse("params", json.dumps(params, ensure_ascii=False))

            passed = result.get("validation_passed", False)
            yield sse("status", f"参数校验: {'通过' if passed else '未通过'}")

            yield sse("status", "生成实验方案中...")
        else:
            yield sse("status", "撰稿中...")

        answer_text = result.get("answer", "")
        sources_list = result.get("sources", [])
        yield sse("token", answer_text)
        yield sse("done", answer_text)
        yield "data: [DONE]\n\n"

    except Exception as e:
        answer_text = f"错误: {str(e)}"
        yield sse("error", str(e))
        yield "data: [DONE]\n\n"
    finally:
        _streaming_locks.pop(lock_key, None)

        # ── 异步写入 DB ──
        duration = int((datetime.datetime.utcnow() - start_ts).total_seconds() * 1000)
        workflow_type = "experiment_plan" if "experiment" in str(result.get("is_experiment", False)) else "general_qa"

        async def _persist():
            async with async_session_maker() as db:
                # 写入聊天记录
                await crud.create_chat(db, {
                    "session_id": session_id,
                    "question": question,
                    "answer": answer_text,
                    "sources": sources_list or [{"source": "rag", "score": 0}],
                    "workflow_type": workflow_type,
                    "duration_ms": duration,
                })
                await db.commit()

        try:
            from db.database import sync_run_async
            sync_run_async(_persist())
        except Exception as db_err:
            print(f"⚠ DB 写入失败: {db_err}")


def _process_question_sync(question: str) -> dict:
    result = run_rag(question)
    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])
    return {"answer": result.get("answer", ""), "sources": []}


@router.post("/chat")
async def chat_post(request: ChatRequest):
    return StreamingResponse(
        _stream_answer(request.question),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.get("/chat/sync")
async def chat_sync_get(question: str = ""):
    if not question:
        return {"answer": "请提供问题参数 ?question=你的问题"}
    return _process_question_sync(question)


@router.post("/chat/sync", response_model=ChatResponse)
async def chat_sync_post(request: ChatRequest):
    return _process_question_sync(request.question)


# ── 新增：聊天历史查询 ──

@router.get("/history")
async def get_chat_history(
    session_id: str = Query(..., description="会话标识"),
    limit: int = Query(50, le=200),
    db: AsyncSession = Depends(get_db),
):
    """按 session_id 查询聊天历史"""
    records = await crud.list_chat_history(db, session_id, limit=limit)
    return [
        {
            "id": str(r.id),
            "question": r.question,
            "answer": r.answer,
            "workflow_type": r.workflow_type,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat(),
        }
        for r in records
    ]


@router.get("/history/sessions")
async def list_sessions(
    limit: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db),
):
    """列出所有会话 ID（按最新时间倒序）"""
    from sqlalchemy import select, func, desc
    from db.models import ChatHistory

    stmt = (
        select(ChatHistory.session_id, func.max(ChatHistory.created_at).label("last_time"))
        .group_by(ChatHistory.session_id)
        .order_by(desc("last_time"))
        .limit(limit)
    )
    result = await db.execute(stmt)
    rows = result.all()
    return [
        {"session_id": row.session_id, "last_message": row.last_time.isoformat()}
        for row in rows
    ]
