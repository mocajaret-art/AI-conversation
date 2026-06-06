"""
graph/nodes.py
LangGraph 节点定义 —— 每个节点执行前后记录 DB workflow_log

    literature_retrieve_node  — 文献检索
    general_qa_node           — 通用问答（检索 + 撰稿）
    param_extract_node        — 参数提取
    param_validate_node       — 参数校验
    experiment_plan_node      — 实验方案生成
"""

import json, logging, datetime
from typing import Dict, Any
from pathlib import Path

# ── CrewAI import patch ──
_p = Path(__file__).resolve().parent.parent
import crewai_core.paths as _crp
_crp.db_storage_path = lambda: str(_p / ".crewai_storage")
import crewai_core.token_manager as _tm
@staticmethod
def _psp():
    _d = _p / ".crewai_creds"
    _d.mkdir(parents=True, exist_ok=True)
    return _d
_tm.TokenManager._get_secure_storage_path = _psp
(_p / ".crewai_storage").mkdir(parents=True, exist_ok=True)

from crewai import Crew, Process, Task as CrewAITask
from graph.state import RAGState
from crew.agents import (
    literature_retriever, science_writer,
    param_extractor, param_validator, experiment_planner,
)
from crew.tasks import literature_task, qa_write_task, extract_task, validate_task, plan_task
from crew.tools import set_vector_store

logger = logging.getLogger("graph.nodes")
MAX_EXTRACT_RETRIES = 2

# Agent 名称映射
_AGENT_NAMES = {
    "literature_retrieve_node": "文献检索专家",
    "general_qa_node": "科学撰稿人",
    "param_extract_node": "参数提取专家",
    "param_validate_node": "参数校验专家",
    "experiment_plan_node": "实验方案规划师",
}


# ── DB 日志辅助（同步上下文） ──

def _log_start(state: RAGState, node_name: str) -> int | None:
    from db.database import sync_run_async, async_session_maker
    from db import crud

    async def _inner():
        async with async_session_maker() as db:
            log = await crud.create_workflow_log(db, {
                "task_id": state.get("task_id"),
                "session_id": state.get("session_id"),
                "node_name": node_name,
                "agent_name": _AGENT_NAMES.get(node_name),
                "status": "running",
                "input_summary": f"question: {state.get('question', '')[:200]}",
            })
            await db.commit()
            return log.id
    try:
        return sync_run_async(_inner())
    except Exception as e:
        logger.warning(f"DB log start fail [{node_name}]: {e}")
        return None


def _log_end(log_id: int | None, status: str, summary: str = ""):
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
            await db.commit()
    try:
        sync_run_async(_inner())
    except Exception as e:
        logger.warning(f"DB log end fail: {e}")


def _init_vs():
    try:
        from vector_store import VectorStore
        s = VectorStore()
        if s.load("vector_data"):
            set_vector_store(s)
            return s
    except Exception as e:
        logger.error(f"vector store: {e}")


def _run_single(agent, task, inputs: dict) -> str:
    """执行单个 Agent+Task"""
    desc = task.description.format(**inputs)
    t = CrewAITask(description=desc, expected_output=task.expected_output, agent=agent)
    crew = Crew(agents=[agent], tasks=[t], process=Process.sequential, verbose=False)
    r = crew.kickoff()
    return str(r.raw) if hasattr(r, "raw") else str(r)


# ═══════════════════════════════════════════
# 节点 1：文献检索
# ═══════════════════════════════════════════

def literature_retrieve_node(state: RAGState) -> Dict[str, Any]:
    _init_vs()
    log_id = _log_start(state, "literature_retrieve_node")
    q = state.get("question", "")
    steps = list(state.get("intermediate_steps", []))
    try:
        result = _run_single(literature_retriever, literature_task, {"question": q})
        _log_end(log_id, "completed", f"检索结果长度: {len(result)}")
    except Exception as e:
        _log_end(log_id, "failed", str(e))
        return {"error": str(e), "is_finished": True, "intermediate_steps": steps + [f"retrieve failed: {e}"]}
    return {"context": result, "intermediate_steps": steps + ["literature retrieved"], "error": None}


# ═══════════════════════════════════════════
# 节点 2a：通用问答
# ═══════════════════════════════════════════

def general_qa_node(state: RAGState) -> Dict[str, Any]:
    log_id = _log_start(state, "general_qa_node")
    q = state.get("question", "")
    ctx = state.get("context", "")
    steps = list(state.get("intermediate_steps", []))
    try:
        result = _run_single(science_writer, qa_write_task, {"question": q, "context": ctx})
        _log_end(log_id, "completed", f"回答长度: {len(result)}")
    except Exception as e:
        _log_end(log_id, "failed", str(e))
        return {"error": str(e), "is_finished": True, "intermediate_steps": steps + [f"qa failed: {e}"]}
    return {"generation": result, "intermediate_steps": steps + ["qa done"], "is_finished": True, "error": None}


# ═══════════════════════════════════════════
# 节点 2b：参数提取
# ═══════════════════════════════════════════

def param_extract_node(state: RAGState) -> Dict[str, Any]:
    log_id = _log_start(state, "param_extract_node")
    attempts = state.get("param_extract_attempts", 0)
    logger.info(f"[param_extract] round {attempts + 1}")
    fb = state.get("param_validation_issues", "")
    steps = list(state.get("intermediate_steps", []))

    desc = extract_task.description.format(
        question=state.get("question", ""),
        feedback=f"\n改进建议：{fb}" if fb else ""
    )
    t = CrewAITask(description=desc, expected_output=extract_task.expected_output, agent=param_extractor)
    crew = Crew(agents=[param_extractor], tasks=[t], process=Process.sequential, verbose=False)
    try:
        r = crew.kickoff()
        raw = str(r.raw) if hasattr(r, "raw") else str(r)
        try:
            b1, b2 = raw.find("{"), raw.rfind("}")
            params = json.loads(raw[b1:b2+1]) if 0 <= b1 < b2 else {"raw": raw}
        except json.JSONDecodeError:
            params = {"raw": raw}
        _log_end(log_id, "completed", f"提取参数数: {len(params)}")
        return {"extracted_params": params, "param_extract_attempts": attempts + 1,
                "intermediate_steps": steps + [f"extract round {attempts+1}: {len(params)} params"], "error": None}
    except Exception as e:
        _log_end(log_id, "failed", str(e))
        return {"error": str(e), "is_finished": True, "intermediate_steps": steps + [f"extract failed: {e}"]}


# ═══════════════════════════════════════════
# 节点 3：参数校验
# ═══════════════════════════════════════════

def param_validate_node(state: RAGState) -> Dict[str, Any]:
    log_id = _log_start(state, "param_validate_node")
    steps = list(state.get("intermediate_steps", []))
    try:
        raw = _run_single(param_validator, validate_task, {"question": ""})
    except Exception as e:
        _log_end(log_id, "failed", str(e))
        return {"error": str(e), "is_finished": True, "intermediate_steps": steps + [f"validate error: {e}"]}

    rl = raw.lower()
    passed = any(kw in rl for kw in ["passed:true", "passed: true", "✓", "通过"]) and \
             not any(kw in rl for kw in ["不通过", "issues", "⚠", "❌", "问题:"])
    summary = "PASS" if passed else f"FAIL: {raw[:200]}"
    _log_end(log_id, "completed" if passed else "failed", summary)
    return {
        "param_validation_passed": passed,
        "param_validation_issues": "" if passed else raw,
        "intermediate_steps": steps + [f"validate: {'PASS' if passed else 'FAIL'}"],
        "error": None,
    }


# ═══════════════════════════════════════════
# 节点 4：实验方案生成
# ═══════════════════════════════════════════

def experiment_plan_node(state: RAGState) -> Dict[str, Any]:
    log_id = _log_start(state, "experiment_plan_node")
    steps = list(state.get("intermediate_steps", []))
    try:
        plan = _run_single(experiment_planner, plan_task, {"question": ""})
        _log_end(log_id, "completed", f"方案长度: {len(plan)}")
    except Exception as e:
        _log_end(log_id, "failed", str(e))
        return {"error": str(e), "is_finished": True, "intermediate_steps": steps + [f"plan failed: {e}"]}
    return {"experiment_plan": plan, "intermediate_steps": steps + ["plan generated"], "is_finished": True, "error": None}
