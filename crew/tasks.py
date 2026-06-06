"""
crew/tasks.py
CrewAI Task 定义
"""

import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crewai import Task
from crew.agents import (
    literature_retriever, science_writer,
    param_extractor, param_validator, experiment_planner,
)


# ── 文献检索 ──
literature_task = Task(
    description=(
        "使用 search_knowledge_base 工具检索与用户需求相关的文献。\n"
        "需求：{question}\n"
        "返回完整检索结果，不要加工或总结。"
    ),
    expected_output="格式化的文献检索结果，含来源和相似度得分。",
    agent=literature_retriever,
)


# ── 通用问答撰稿 ──
qa_write_task = Task(
    description=(
        "基于以下文献检索结果撰写回答。\n\n"
        "【检索结果】\n{context}\n\n"
        "用户问题：{question}\n\n"
        "步骤：\n"
        "1. 先判断检索结果中的内容是否与用户问题相关——如果检索到的都是"
        "核聚变等离子体仿真、托卡马克等专业内容，而用户问的是完全无关的"
        "领域（如编程、天气、娱乐等），直接回复：\n"
        "   「本系统是核聚变物理知识库，未收录您所问领域的内容。请提出"
        "核聚变相关的问题，例如：什么是托卡马克？HL-3装置有哪些特点？」\n"
        "   注意：不要在回复中出现xxx、yyy等占位符词汇。\n"
        "2. 如果内容相关，严格基于检索结果回答，标注来源章节，不编造。"
    ),
    expected_output="专业的中文回答，或明确的无关拒答提示。",
    agent=science_writer,
    context=[literature_task],
)


# ── 参数提取 ──
extract_task = Task(
    description=(
        "从文献中提取关键实验参数，输出 JSON。\n"
        "参数：temperature_keV, density_m3, magnetic_field_T, "
        "plasma_current_MA, confinement_time_s, heating_power_MW, "
        "major_radius_m, minor_radius_m, beta_percent, greenwald_fraction\n"
        "文献中没有的标 null。{feedback}"
    ),
    expected_output="JSON 对象，键为参数名，值为数值或 null。",
    agent=param_extractor,
    context=[literature_task],
)


# ── 参数校验 ──
validate_task = Task(
    description=(
        "校验实验参数的物理可行性。\n"
        "使用 validate_param_range 工具，输出 passed:true/false + issues 列表。"
    ),
    expected_output="校验结论：passed (bool)、issues (list)、修正建议。",
    agent=param_validator,
    context=[extract_task, literature_task],
)


# ── 实验方案生成 ──
plan_task = Task(
    description=(
        "生成完整实验方案。六章：1.实验目标 2.装置选型 3.诊断配置 "
        "4.操作序列 5.预期结果 6.风险应对。中文、专业、可操作。"
    ),
    expected_output="完整 Markdown 实验方案，六章齐全。",
    agent=experiment_planner,
    context=[validate_task],
)
