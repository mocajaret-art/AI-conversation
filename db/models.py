"""
db/models.py
SQLAlchemy ORM 模型定义
"""

import datetime
import uuid
from sqlalchemy import Column, String, Text, Integer, DateTime, JSON, ForeignKey, Float
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from db.database import Base


class ChatHistory(Base):
    """聊天记录"""
    __tablename__ = "chat_history"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id = Column(String(64), index=True, nullable=False, comment="会话标识，用于分组")
    question = Column(Text, nullable=False, comment="用户问题")
    answer = Column(Text, nullable=False, comment="系统回答")
    sources = Column(JSON, nullable=True, comment="检索来源列表")
    workflow_type = Column(String(32), default="general_qa", comment="工作流类型: general_qa / experiment_plan")
    tokens_used = Column(Integer, nullable=True, comment="消耗 token 数")
    duration_ms = Column(Integer, nullable=True, comment="处理耗时(毫秒)")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.UTC), comment="创建时间")


class Document(Base):
    """上传文档元数据"""
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    filename = Column(String(256), nullable=False, comment="原始文件名")
    file_type = Column(String(32), nullable=False, comment="文件类型: pdf / md / txt / docx")
    file_path = Column(String(512), nullable=False, comment="存储路径")
    file_size = Column(Integer, nullable=True, comment="文件大小(字节)")
    content_text = Column(Text, nullable=True, comment="提取的文本内容")
    vector_count = Column(Integer, nullable=True, comment="生成的向量数量")
    status = Column(String(16), default="pending", comment="状态: pending / indexed / failed")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.UTC))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.UTC), onupdate=lambda: datetime.datetime.now(datetime.UTC))


class Task(Base):
    """工作流任务跟踪"""
    __tablename__ = "tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    task_type = Column(String(64), nullable=False, comment="任务类型: rag_qa / experiment_plan / document_upload / build_kb")
    status = Column(String(16), default="pending", comment="状态: pending / running / completed / failed")
    input_data = Column(JSON, nullable=True, comment="输入数据")
    output_data = Column(JSON, nullable=True, comment="输出数据")
    error_message = Column(Text, nullable=True, comment="错误信息")
    started_at = Column(DateTime(timezone=True), nullable=True, comment="开始时间")
    completed_at = Column(DateTime(timezone=True), nullable=True, comment="完成时间")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.UTC))

    logs = relationship("WorkflowLog", back_populates="task", lazy="selectin")


class WorkflowLog(Base):
    """工作流执行节点日志"""
    __tablename__ = "workflow_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(UUID(as_uuid=True), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, comment="关联任务")
    session_id = Column(String(64), index=True, nullable=True, comment="会话标识")
    node_name = Column(String(64), nullable=False, comment="节点名称")
    agent_name = Column(String(64), nullable=True, comment="Agent 名称")
    status = Column(String(16), default="running", comment="状态: running / completed / failed")
    input_summary = Column(Text, nullable=True, comment="输入摘要")
    output_summary = Column(Text, nullable=True, comment="输出摘要")
    started_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.UTC))
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True, comment="耗时(毫秒)")
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.datetime.now(datetime.UTC))

    task = relationship("Task", back_populates="logs")
