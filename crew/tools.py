"""
crew/tools.py
自定义 CrewAI 工具

    SearchKnowledgeBase  — 向量知识库检索
    ValidateParamRange   — 实验参数物理范围校验
"""

import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crewai.tools import BaseTool
from typing import Type
from pydantic import BaseModel, Field

from embedding import get_embedding

_vector_store = None


def set_vector_store(store):
    global _vector_store
    _vector_store = store


# ═══════════════════════════════════════════
# 工具 1：知识库检索
# ═══════════════════════════════════════════

class SearchInput(BaseModel):
    question: str = Field(description="检索关键词或问题文本")


class SearchKnowledgeBase(BaseTool):
    name: str = "search_knowledge_base"
    description: str = "从核聚变知识库中检索相关文献片段，返回含来源标注的文本。"
    args_schema: Type[BaseModel] = SearchInput

    def _run(self, question: str) -> str:
        if _vector_store is None:
            return "错误：知识库未初始化。"
        emb = get_embedding(question)
        if emb is None:
            return "错误：向量化失败。"
        results = _vector_store.search(emb, top_k=3)
        if not results:
            return "未找到相关内容。"
        lines = []
        for i, r in enumerate(results, 1):
            lines.append(
                f"[来源{i}: {r['source']}] (相似度: {r['score']:.4f})\n{r['text']}\n---"
            )
        return "\n".join(lines)


# ═══════════════════════════════════════════
# 工具 2：参数物理范围校验
# ═══════════════════════════════════════════

# 核聚变托卡马克典型参数范围
_PARAM_RANGES = {
    "temperature_keV":       (1.0,  50.0,   "keV",  "等离子体温度"),
    "density_m3":            (1e18, 1e21,   "m^-3", "等离子体密度"),
    "magnetic_field_T":      (0.5,  15.0,   "T",    "磁场强度"),
    "plasma_current_MA":     (0.1,  20.0,   "MA",   "等离子体电流"),
    "confinement_time_s":    (0.01, 10.0,   "s",    "能量约束时间"),
    "heating_power_MW":      (1.0,  100.0,  "MW",   "加热功率"),
    "major_radius_m":        (1.0,  10.0,   "m",    "大半径"),
    "minor_radius_m":        (0.2,  3.0,    "m",    "小半径"),
    "beta_percent":          (0.1,  10.0,   "%",    "等离子体beta值"),
    "greenwald_fraction":    (0.1,  1.2,    "-",    "Greenwald密度份额"),
}


class ParamValidateInput(BaseModel):
    params_json: str = Field(description="待校验的参数字典（JSON字符串），键为参数名，值为数值")


class ValidateParamRange(BaseTool):
    name: str = "validate_param_range"
    description: str = "校验实验参数是否在核聚变托卡马克装置的合理物理范围内。"
    args_schema: Type[BaseModel] = ParamValidateInput

    def _run(self, params_json: str) -> str:
        try:
            params = json.loads(params_json)
        except json.JSONDecodeError:
            return "错误：参数格式无效，请提供 JSON 字符串。"

        issues = []
        validated = {}

        for key, value in params.items():
            # 尝试匹配已知参数
            matched_key = None
            for known in _PARAM_RANGES:
                # 模糊匹配：忽略大小写和下划线/横线差异
                if key.lower().replace("_", "").replace("-", "") == known.lower().replace("_", ""):
                    matched_key = known
                    break

            if matched_key:
                lo, hi, unit, desc = _PARAM_RANGES[matched_key]
                try:
                    v = float(value)
                    validated[matched_key] = {"value": v, "unit": unit, "valid": lo <= v <= hi}
                    if not (lo <= v <= hi):
                        issues.append(
                            f"⚠ {desc}({matched_key}): {v} {unit} 超出范围 [{lo}, {hi}] {unit}"
                        )
                except (ValueError, TypeError):
                    issues.append(f"❌ {key}: 无法解析为数值")
            else:
                validated[key] = {"value": value, "unit": "未知", "valid": True}

        if issues:
            return "参数校验发现问题：\n" + "\n".join(issues)
        return "✓ 所有参数在合理范围内。"
