"""
graph/state.py
共享状态定义 —— 双管线工作流的数据契约

    普通问答：question → literature → general_qa (generation) → END
    实验规划：question → literature → extract → validate → plan (experiment_plan) → END
"""

from typing import TypedDict, List, Optional, Dict, Any


class RAGState(TypedDict):
    """双管线工作流的共享状态"""

    # ── 输入层 ──
    question: str

    # ── DB 追踪 ──
    session_id: str                      # 会话标识
    task_id: Optional[str]               # 任务 ID（字符串形式）

    # ── 文献检索层 ──
    retrieved_docs: List[Dict[str, Any]]
    context: str
    sources: List[Dict[str, Any]]
    retrieval_score: float

    # ── 通用问答输出 ──
    generation: str

    # ── 参数提取层 ──
    extracted_params: Dict[str, Any]
    param_extract_attempts: int

    # ── 参数校验层 ──
    param_validation_passed: bool
    param_validation_issues: str

    # ── 实验规划输出 ──
    experiment_plan: str

    # ── 元数据 ──
    intermediate_steps: List[str]
    error: Optional[str]
    is_finished: bool
