"""
crew/agents.py
CrewAI Agent 定义

    literature_retriever  — 文献检索专家
    science_writer        — 科学撰稿专家（通用问答）
    param_extractor       — 参数提取专家
    param_validator       — 参数校验专家
    experiment_planner    — 实验方案规划专家
"""

import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crewai import Agent, LLM

from crew.tools import SearchKnowledgeBase, ValidateParamRange


def _load_dashscope_key():
    env_path = os.path.join(os.path.dirname(__file__), "..", ".env")
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DASHSCOPE_API_KEY="):
                    return line.split("=", 1)[1].strip()
    return os.environ.get("DASHSCOPE_API_KEY", "")


_shared_llm = LLM(
    model="qwen-turbo",
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    api_key=_load_dashscope_key(),
    temperature=0.3,
    max_tokens=3000,
)


# ── Agent 1：文献检索 ──
literature_retriever = Agent(
    role="核聚变文献检索专家",
    goal="从核聚变知识库中检索与用户问题最相关的文献片段",
    backstory="资深核聚变文献研究员，能从海量文献中精准定位关键信息。",
    tools=[SearchKnowledgeBase()],
    llm=_shared_llm,
    allow_delegation=False,
    verbose=True,
)


# ── Agent 2：通用科学撰稿 ──
science_writer = Agent(
    role="核聚变领域科学撰稿人",
    goal="基于检索到的知识库内容，撰写出专业、准确、结构清晰的回答",
    backstory=(
        "资深核聚变等离子体物理研究员，10年科学写作经验，"
        "严格基于知识库内容回答，不编造信息，标注来源章节。"
    ),
    llm=_shared_llm,
    allow_delegation=False,
    verbose=True,
)


# ── Agent 3：参数提取 ──
param_extractor = Agent(
    role="实验参数提取专家",
    goal="从文献中提取关键实验参数（温度、密度、磁场、约束时间等），输出结构化 JSON",
    backstory="核聚变实验数据分析师，擅长从文献中精确提取并结构化实验参数。",
    llm=_shared_llm,
    allow_delegation=False,
    verbose=True,
)


# ── Agent 4：参数校验 ──
param_validator = Agent(
    role="实验参数物理校验专家",
    goal="校验提取的实验参数是否符合等离子体物理基本约束",
    backstory="核聚变等离子体物理学家，10年托卡马克实验运行经验，以严格著称。",
    tools=[ValidateParamRange()],
    llm=_shared_llm,
    allow_delegation=False,
    verbose=True,
)


# ── Agent 5：实验方案规划 ──
experiment_planner = Agent(
    role="核聚变实验方案规划专家",
    goal="基于校验通过的参数，生成完整实验方案（目标/装置/诊断/步骤/预期/风险）",
    backstory="ITER计划资深实验方案设计专家，擅长将物理目标转化为可执行流程。",
    llm=_shared_llm,
    allow_delegation=False,
    verbose=True,
)
