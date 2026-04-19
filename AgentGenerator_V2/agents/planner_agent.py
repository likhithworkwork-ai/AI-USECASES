from __future__ import annotations

import json
from typing import List

from llm.gemini_client import GeminiClient
from state.project_state import ProjectState, TaskSpec


class PlannerAgent:
    def __init__(self, llm: GeminiClient) -> None:
        self.llm = llm

    def build_plan(self, state: ProjectState) -> None:
        schema_hint = json.dumps(
            {
                "clarified_request": "string",
                "plan_summary": "string",
                "tasks": [
                    {
                        "task_id": "string like T1",
                        "title": "string",
                        "objective": "string",
                        "inputs": ["string"],
                        "success_criteria": ["string"],
                        "preferred_agent_style": "string",
                        "priority": 1,
                    }
                ],
            },
            indent=2,
        )

        base_note = ""
        if state.base_project_dir:
            base_note = (
                "\nYou are modifying an EXISTING codebase (forked from a prior project). "
                "Prefer incremental edits, preserve unrelated functionality, and avoid re-scaffolding.\n"
            )

        prompt = f"""
Client request:
{state.client_request}
{base_note}

Base project context (if present):
{state.base_context}

Create an execution plan. Break work into clear tasks that can be delegated to dynamic agents.
Keep tasks minimal, actionable, and independently verifiable.
        """.strip()

        response = self.llm.complete_json(
            prompt=prompt,
            schema_hint=schema_hint,
            system_instruction=(
                "You are a planning intelligence for a multi-agent execution system. "
                "Return concise JSON only."
            ),
        )

        state.clarified_request = response.get("clarified_request", state.client_request)
        state.plan_summary = response.get("plan_summary", "")
        tasks = response.get("tasks", [])
        state.tasks = [self._to_task_spec(task) for task in tasks]
        state.task_queue = [task.task_id for task in self._sort_by_priority(state.tasks)]
        state.add_decision(
            step="planning",
            decision="plan_created",
            rationale=f"Created {len(state.tasks)} tasks from client request.",
        )

    @staticmethod
    def _to_task_spec(task: dict) -> TaskSpec:
        return TaskSpec(
            task_id=task.get("task_id", "").strip() or "T_UNK",
            title=task.get("title", "").strip() or "Untitled Task",
            objective=task.get("objective", "").strip() or "No objective provided",
            inputs=task.get("inputs", []) or [],
            success_criteria=task.get("success_criteria", []) or [],
            preferred_agent_style=task.get("preferred_agent_style", "generalist"),
            priority=int(task.get("priority", 1)),
        )

    @staticmethod
    def _sort_by_priority(tasks: List[TaskSpec]) -> List[TaskSpec]:
        return sorted(tasks, key=lambda t: t.priority)
