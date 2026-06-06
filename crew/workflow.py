"""
crew/workflow.py
CrewAI 独立测试入口 —— 可选的纯 CrewAI 实验规划管线
（主管线在 graph/workflow.py，通过 LangGraph 编排）
"""

import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from crewai import Crew, Process
from crew.tools import set_vector_store
from crew.agents import (
    literature_retriever,
    param_extractor,
    param_validator,
    experiment_planner,
)
from crew.tasks import literature_task, extract_task, validate_task, plan_task


def run_crew_experiment(question: str) -> str:
    """纯 CrewAI 顺序执行（无 LangGraph，用于对比测试）"""
    try:
        from vector_store import VectorStore
        store = VectorStore()
        if store.load("vector_data"):
            set_vector_store(store)
    except Exception as e:
        return f"Error: vector store init failed: {e}"

    crew = Crew(
        agents=[literature_retriever, param_extractor, param_validator, experiment_planner],
        tasks=[literature_task, extract_task, validate_task, plan_task],
        process=Process.sequential,
        verbose=False,
    )

    try:
        result = crew.kickoff(inputs={"question": question, "feedback": ""})
        return str(result.raw) if hasattr(result, "raw") else str(result)
    except Exception as e:
        return f"Error: {e}"


if __name__ == "__main__":
    test = "设计一个在HL-3托卡马克上进行的H模等离子体约束实验"
    print(f"\n{'='*60}\nCrewAI-only 测试\n需求: {test}\n{'='*60}\n")
    output = run_crew_experiment(test)
    print(f"\n{'─'*40}\n【输出】\n{'─'*40}")
    print(output)
