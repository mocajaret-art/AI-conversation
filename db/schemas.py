"""
db/schemas.py
Pydantic 模型：请求/响应序列化
"""

import datetime
import uuid
from typing import Any, Optional
from pydantic import BaseModel, Field


# ── ChatHistory ──

class ChatHistoryCreate(BaseModel):
    session_id: str
    question: str
    answer: str
    sources: Optional[list] = None
    workflow_type: str = "general_qa"
    tokens_used: Optional[int] = None
    duration_ms: Optional[int] = None


class ChatHistoryOut(BaseModel):
    id: uuid.UUID
    session_id: str
    question: str
    answer: str
    sources: Optional[list] = None
    workflow_type: str
    tokens_used: Optional[int] = None
    duration_ms: Optional[int] = None
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


# ── Document ──

class DocumentCreate(BaseModel):
    filename: str
    file_type: str
    file_path: str
    file_size: Optional[int] = None
    content_text: Optional[str] = None


class DocumentOut(BaseModel):
    id: uuid.UUID
    filename: str
    file_type: str
    file_path: str
    file_size: Optional[int] = None
    content_text: Optional[str] = None
    vector_count: Optional[int] = None
    status: str
    created_at: datetime.datetime
    updated_at: datetime.datetime

    model_config = {"from_attributes": True}


# ── Task ──

class TaskCreate(BaseModel):
    task_type: str
    input_data: Optional[dict] = None


class TaskUpdate(BaseModel):
    status: Optional[str] = None
    output_data: Optional[dict] = None
    error_message: Optional[str] = None


class TaskOut(BaseModel):
    id: uuid.UUID
    task_type: str
    status: str
    input_data: Optional[dict] = None
    output_data: Optional[dict] = None
    error_message: Optional[str] = None
    started_at: Optional[datetime.datetime] = None
    completed_at: Optional[datetime.datetime] = None
    created_at: datetime.datetime

    model_config = {"from_attributes": True}


# ── WorkflowLog ──

class WorkflowLogCreate(BaseModel):
    task_id: Optional[uuid.UUID] = None
    session_id: Optional[str] = None
    node_name: str
    agent_name: Optional[str] = None
    input_summary: Optional[str] = None


class WorkflowLogOut(BaseModel):
    id: int
    task_id: Optional[uuid.UUID] = None
    session_id: Optional[str] = None
    node_name: str
    agent_name: Optional[str] = None
    status: str
    input_summary: Optional[str] = None
    output_summary: Optional[str] = None
    started_at: datetime.datetime
    completed_at: Optional[datetime.datetime] = None
    duration_ms: Optional[int] = None

    model_config = {"from_attributes": True}
