"""
graph/workflow.py
LangGraph 双管线工作流

    普通问答：literature_retrieve → general_qa → END
    实验规划：literature_retrieve → param_extract → param_validate → experiment_plan → END
              (校验不通过时回退重试)
"""

import json, logging, hashlib, os, datetime
from typing import Literal
from langgraph.graph import StateGraph, END, START
from graph.state import RAGState
from graph.nodes import (
    literature_retrieve_node, general_qa_node,
    param_extract_node, param_validate_node, experiment_plan_node,
)

logger = logging.getLogger("graph.workflow")
MAX_EXTRACT_RETRIES = 2

# ═══════════════════════════════════════════
# 路由：检测是否为实验规划请求
# ═══════════════════════════════════════════

EXPERIMENT_KEYWORDS = [
    "设计实验", "实验方案", "规划实验", "实验设计", "实验计划",
    "experiment plan", "experiment design",
    "帮我设计", "生成实验", "写实验", "做个实验",
    "运行参数", "诊断配置", "操作序列",
]


def _is_experiment_request(question: str) -> bool:
    q = question.lower()
    return any(kw in q for kw in EXPERIMENT_KEYWORDS)


# ═══════════════════════════════════════════
# 条件路由
# ═══════════════════════════════════════════

def route_after_literature(state: RAGState) -> Literal["general_qa_node", "param_extract_node", "__end__"]:
    if state.get("error"):
        return END
    q = state.get("question", "")
    if _is_experiment_request(q):
        logger.info("[router] experiment request → param_extract")
        return "param_extract_node"
    logger.info("[router] general QA → general_qa")
    return "general_qa_node"


def route_after_validate(state: RAGState) -> Literal["experiment_plan_node", "param_extract_node", "__end__"]:
    if state.get("error"):
        return END
    if state.get("param_validation_passed"):
        return "experiment_plan_node"
    attempts = state.get("param_extract_attempts", 0)
    if attempts >= MAX_EXTRACT_RETRIES:
        logger.warning(f"[router] max retries {attempts}, fallback to plan")
        return "experiment_plan_node"
    logger.info(f"[router] retry extract {attempts}/{MAX_EXTRACT_RETRIES}")
    return "param_extract_node"


# ═══════════════════════════════════════════
# 图构建
# ═══════════════════════════════════════════

def build_graph() -> StateGraph:
    wf = StateGraph(RAGState)
    wf.add_node("literature_retrieve_node", literature_retrieve_node)
    wf.add_node("general_qa_node", general_qa_node)
    wf.add_node("param_extract_node", param_extract_node)
    wf.add_node("param_validate_node", param_validate_node)
    wf.add_node("experiment_plan_node", experiment_plan_node)

    wf.add_edge(START, "literature_retrieve_node")

    wf.add_conditional_edges("literature_retrieve_node", route_after_literature, {
        "general_qa_node": "general_qa_node",
        "param_extract_node": "param_extract_node",
        END: END,
    })

    wf.add_edge("general_qa_node", END)
    wf.add_edge("param_extract_node", "param_validate_node")

    wf.add_conditional_edges("param_validate_node", route_after_validate, {
        "experiment_plan_node": "experiment_plan_node",
        "param_extract_node": "param_extract_node",
        END: END,
    })

    wf.add_edge("experiment_plan_node", END)
    return wf.compile()


# ═══════════════════════════════════════════
# 入口
# ═══════════════════════════════════════════

# Agent 名称映射（用于 workflow_logs）
AGENT_NAMES = {
    "literature_retrieve_node": "文献检索专家",
    "general_qa_node": "科学撰稿人",
    "param_extract_node": "参数提取专家",
    "param_validate_node": "参数校验专家",
    "experiment_plan_node": "实验方案规划师",
}


def _log_node_start(state: RAGState, node_name: str) -> int | None:
    """记录节点开始日志（同步上下文）"""
    from db.database import sync_run_async
    from db import crud

    async def _inner():
        async with async_session_maker() as db:
            log = await crud.create_workflow_log(db, {
                "task_id": state.get("task_id"),
                "session_id": state.get("session_id"),
                "node_name": node_name,
                "agent_name": AGENT_NAMES.get(node_name),
                "status": "running",
                "input_summary": f"question: {state.get('question', '')[:200]}",
            })
            return log.id
    try:
        from db.database import async_session_maker
        return sync_run_async(_inner())
    except Exception as e:
        logger.warning(f"DB log start failed [{node_name}]: {e}")
        return None


def _log_node_end(log_id: int | None, status: str, summary: str = ""):
    """记录节点结束日志（同步上下文）"""
    if log_id is None:
        return
    from db.database import sync_run_async, async_session_maker
    from db import crud

    async def _inner():
        async with async_session_maker() as db:
            await crud.update_workflow_log(
                db, log_id,
                status=status,
                output_summary=summary[:500],
                completed_at=datetime.datetime.now(datetime.UTC),
            )
    try:
        sync_run_async(_inner())
    except Exception as e:
        logger.warning(f"DB log end failed: {e}")


def run_rag(question: str) -> dict:
    graph = build_graph()
    session_id = hashlib.md5(question.encode("utf-8")).hexdigest()[:16]
    initial: RAGState = {
        "question": question,
        "session_id": session_id,
        "task_id": None,
        "retrieved_docs": [], "context": "", "sources": [],
        "retrieval_score": 0.0, "extracted_params": {}, "param_extract_attempts": 0,
        "param_validation_passed": False, "param_validation_issues": "",
        "experiment_plan": "", "generation": "", "intermediate_steps": [],
        "error": None, "is_finished": False,
    }
    result = graph.invoke(initial)
    is_exp = _is_experiment_request(question)
    return {
        "answer": result.get("experiment_plan" if is_exp else "generation", ""),
        "extracted_params": result.get("extracted_params", {}),
        "validation_passed": result.get("param_validation_passed", False),
        "steps": result.get("intermediate_steps", []),
        "error": result.get("error"),
        "is_experiment": is_exp,
        "sources": result.get("sources", []),
    }
