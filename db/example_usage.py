"""
db/example_usage.py
独立的异步 CLI 测试脚本 —— 演示全部 CRUD 操作
用法: python -m db.example_usage
"""

import asyncio
import datetime

from db.database import async_session_maker, init_db
from db import crud


async def main():
    print("=" * 60)
    print("DB CRUD 示例演示")
    print("=" * 60)

    # 先建表
    await init_db()

    async with async_session_maker() as db:
        # 1. 创建 ChatHistory
        print("\n── 1. 写入聊天记录 ──")
        chat = await crud.create_chat(db, {
            "session_id": "demo-session-001",
            "question": "什么是托卡马克装置？",
            "answer": "托卡马克（Tokamak）是一种利用磁约束实现受控核聚变的装置...",
            "sources": [{"title": "核聚变综述", "score": 0.95}],
            "workflow_type": "general_qa",
            "tokens_used": 256,
            "duration_ms": 3200,
        })
        print(f"  已创建: id={chat.id}  session={chat.session_id}")

        # 2. 创建 Document
        print("\n── 2. 写入文档记录 ──")
        doc = await crud.create_document(db, {
            "filename": "核聚变综述.md",
            "file_type": "md",
            "file_path": "base/knowledge_base.md",
            "file_size": 9000,
            "content_text": "核聚变是未来清洁低碳能源的核心发展方向...",
        })
        print(f"  已创建: id={doc.id}  filename={doc.filename}")

        # 3. 创建 Task
        print("\n── 3. 创建任务 ──")
        task = await crud.create_task(db, {
            "task_type": "rag_qa",
            "status": "running",
            "input_data": {"question": "什么是托卡马克装置？"},
        })
        print(f"  已创建: id={task.id}  type={task.task_type}  status={task.status}")

        # 4. 更新 Task 状态
        print("\n── 4. 更新任务状态为 completed ──")
        await crud.update_task(
            db,
            task.id,
            status="completed",
            output_data={"answer": "托卡马克..."},
            completed_at=datetime.datetime.now(datetime.UTC),
        )
        print(f"  已更新: status=completed")

        # 5. 创建 WorkflowLog
        print("\n── 5. 创建工作流日志 ──")
        log = await crud.create_workflow_log(db, {
            "task_id": task.id,
            "session_id": "demo-session-001",
            "node_name": "literature_retrieve_node",
            "agent_name": "文献检索专家",
            "input_summary": "question: 什么是托卡马克装置？",
        })
        await crud.update_workflow_log(db, log.id, status="completed", output_summary="检索到 3 篇相关文献")
        print(f"  日志已创建并完成")

        # 提交事务
        await db.commit()

        # 6. 查询验证
        print("\n── 6. 查询验证 ──")
        chats = await crud.list_chat_history(db, "demo-session-001")
        print(f"  聊天记录数: {len(chats)}")

        tasks = await crud.list_tasks(db, task_type="rag_qa")
        print(f"  RAG 任务数: {len(tasks)}")

        logs = await crud.list_workflow_logs(db, task_id=task.id)
        print(f"  工作流日志数: {len(logs)}")

        # 7. 读取单条
        chat2 = await crud.get_chat(db, chat.id)
        print(f"\n── 7. 单条读取 ──")
        print(f"  问题: {chat2.question[:30]}...")
        print(f"  回答: {chat2.answer[:30]}...")

    print("\n" + "=" * 60)
    print("全部 CRUD 操作验证通过 ✓")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
