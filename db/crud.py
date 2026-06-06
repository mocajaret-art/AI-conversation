"""
db/crud.py
每个表的异步 CRUD 操作
"""

import datetime
import uuid
from typing import Any, Optional

from sqlalchemy import select, delete, desc
from sqlalchemy.ext.asyncio import AsyncSession

from db.models import ChatHistory, Document, Task, WorkflowLog


# ═══════════════════════════════════════════
# ChatHistory
# ═══════════════════════════════════════════

async def create_chat(db: AsyncSession, data: dict) -> ChatHistory:
    """写入一条聊天记录"""
    record = ChatHistory(**data)
    db.add(record)
    await db.flush()
    return record


async def get_chat(db: AsyncSession, chat_id: uuid.UUID) -> Optional[ChatHistory]:
    result = await db.execute(select(ChatHistory).where(ChatHistory.id == chat_id))
    return result.scalar_one_or_none()


async def list_chat_history(
    db: AsyncSession,
    session_id: str,
    limit: int = 50,
    offset: int = 0,
) -> list[ChatHistory]:
    """按 session_id 查询聊天记录，按时间倒序"""
    stmt = (
        select(ChatHistory)
        .where(ChatHistory.session_id == session_id)
        .order_by(desc(ChatHistory.created_at))
        .offset(offset)
        .limit(limit)
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ═══════════════════════════════════════════
# Document
# ═══════════════════════════════════════════

async def create_document(db: AsyncSession, data: dict) -> Document:
    record = Document(**data)
    db.add(record)
    await db.flush()
    return record


async def get_document(db: AsyncSession, doc_id: uuid.UUID) -> Optional[Document]:
    result = await db.execute(select(Document).where(Document.id == doc_id))
    return result.scalar_one_or_none()


async def list_documents(
    db: AsyncSession,
    limit: int = 50,
    offset: int = 0,
) -> list[Document]:
    stmt = select(Document).order_by(desc(Document.created_at)).offset(offset).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def update_document_status(
    db: AsyncSession,
    doc_id: uuid.UUID,
    status: str,
    **extra,
) -> Optional[Document]:
    doc = await get_document(db, doc_id)
    if not doc:
        return None
    doc.status = status
    for k, v in extra.items():
        setattr(doc, k, v)
    await db.flush()
    return doc


# ═══════════════════════════════════════════
# Task
# ═══════════════════════════════════════════

async def create_task(db: AsyncSession, data: dict) -> Task:
    record = Task(**data)
    db.add(record)
    await db.flush()
    return record


async def get_task(db: AsyncSession, task_id: uuid.UUID) -> Optional[Task]:
    result = await db.execute(select(Task).where(Task.id == task_id))
    return result.scalar_one_or_none()


async def update_task(
    db: AsyncSession,
    task_id: uuid.UUID,
    **kwargs,
) -> Optional[Task]:
    task = await get_task(db, task_id)
    if not task:
        return None
    for k, v in kwargs.items():
        setattr(task, k, v)
    await db.flush()
    return task


async def list_tasks(
    db: AsyncSession,
    task_type: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 50,
) -> list[Task]:
    stmt = select(Task)
    if task_type:
        stmt = stmt.where(Task.task_type == task_type)
    if status:
        stmt = stmt.where(Task.status == status)
    stmt = stmt.order_by(desc(Task.created_at)).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ═══════════════════════════════════════════
# WorkflowLog
# ═══════════════════════════════════════════

async def create_workflow_log(db: AsyncSession, data: dict) -> WorkflowLog:
    record = WorkflowLog(**data)
    db.add(record)
    await db.flush()
    return record


async def update_workflow_log(
    db: AsyncSession,
    log_id: int,
    **kwargs,
) -> Optional[WorkflowLog]:
    result = await db.execute(select(WorkflowLog).where(WorkflowLog.id == log_id))
    log = result.scalar_one_or_none()
    if not log:
        return None
    for k, v in kwargs.items():
        setattr(log, k, v)
    await db.flush()
    return log


async def list_workflow_logs(
    db: AsyncSession,
    task_id: Optional[uuid.UUID] = None,
    session_id: Optional[str] = None,
    limit: int = 100,
) -> list[WorkflowLog]:
    stmt = select(WorkflowLog)
    if task_id:
        stmt = stmt.where(WorkflowLog.task_id == task_id)
    if session_id:
        stmt = stmt.where(WorkflowLog.session_id == session_id)
    stmt = stmt.order_by(WorkflowLog.started_at).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())
