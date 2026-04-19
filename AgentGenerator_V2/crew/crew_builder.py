from __future__ import annotations

from agents.manager_agent import ManagerAgent
from llm.gemini_client import GeminiClient


def build_manager(max_iterations: int = 12) -> ManagerAgent:
    llm = GeminiClient()
    return ManagerAgent(llm=llm, max_iterations=max_iterations)
