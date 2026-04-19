from __future__ import annotations

import json
from typing import Dict, List, Tuple

from llm.gemini_client import GeminiClient
from state.project_state import AgentSpec, ProjectState, TaskResult, TaskSpec


class DynamicAgent:
    def __init__(self, spec: AgentSpec, llm: GeminiClient) -> None:
        self.spec = spec
        self.llm = llm

    def execute(self, task: TaskSpec, state: ProjectState) -> TaskResult:
        context = self._build_context(state)
        base_context = state.base_context or "None"
        prompt = f"""
You are agent {self.spec.name} ({self.spec.role}) with style: {self.spec.style}.

Task:
- id: {task.task_id}
- title: {task.title}
- objective: {task.objective}
- inputs: {task.inputs}
- success criteria: {task.success_criteria}

State context:
{context}

Base project context:
{base_context}

Return JSON with:
{{
  "status": "completed|blocked|partial",
  "output": "detailed result",
  "confidence": 0.0 to 1.0,
  "notes": "short notes",
  "file_contents": {{
    "relative/path/to/file.ext": "full file text"
  }},
  "commands": ["shell commands used or recommended"]
}}

Rules:
- If you claim code was created/modified, put the exact full file text in `file_contents`.
- Use project-relative paths only (example: src/App.jsx).
- Do not omit file contents for claimed changes.
        """.strip()

        raw = self.llm.complete_json(
            prompt=prompt,
            system_instruction=(
                "You are an execution agent in a multi-agent problem-solving system. "
                "Be concrete and task-focused."
            ),
        )

        return TaskResult(
            task_id=task.task_id,
            agent_id=self.spec.agent_id,
            status=(raw.get("status", "partial") or "partial").lower(),
            output=self._normalize_output(raw.get("output", "")),
            confidence=float(raw.get("confidence", 0.3)),
            notes=self._normalize_output(raw.get("notes", "")),
            raw_payload=raw if isinstance(raw, dict) else {},
        )

    @staticmethod
    def _build_context(state: ProjectState) -> str:
        last_results = state.results[-3:]
        if not last_results:
            return "No prior task outputs."
        return "\n".join(
            [
                (
                    f"- {r.task_id} by {r.agent_id}: status={r.status}, "
                    f"confidence={r.confidence}, output={DynamicAgent._preview(r.output)}"
                )
                for r in last_results
            ]
        )

    @staticmethod
    def _normalize_output(value: object) -> str:
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False) if value is not None else ""

    @staticmethod
    def _preview(value: object, limit: int = 300) -> str:
        text = value if isinstance(value, str) else DynamicAgent._normalize_output(value)
        return text[:limit]


class AgentFactory:
    def __init__(self, llm: GeminiClient) -> None:
        self.llm = llm
        self.runtime_agents: Dict[str, DynamicAgent] = {}

    def ensure_agents(self, state: ProjectState) -> None:
        if not state.tasks:
            return

        tasks_payload = [
            {
                "task_id": t.task_id,
                "title": t.title,
                "objective": t.objective,
                "preferred_agent_style": t.preferred_agent_style,
                "priority": t.priority,
            }
            for t in state.tasks
        ]

        schema_hint = json.dumps(
            {
                "agents": [
                    {
                        "agent_id": "A1",
                        "name": "string",
                        "role": "string",
                        "style": "string",
                        "tools": ["string"],
                        "assigned_task_ids": ["T1", "T2"],
                    }
                ]
            }
        )

        prompt = f"""
Design a minimal set of dynamic agents for these tasks:
{json.dumps(tasks_payload, indent=2)}

Constraints:
- Create as few agents as possible while preserving quality.
- Each task must be assigned.
- Use explicit role specialization when needed.
        """.strip()

        response = self.llm.complete_json(
            prompt=prompt,
            schema_hint=schema_hint,
            system_instruction=(
                "You are a manager-level intelligence creating a dynamic agent workforce. "
                "Return JSON only."
            ),
        )

        agent_specs = response.get("agents", [])
        if not agent_specs:
            agent_specs = self._fallback_agents(state.tasks)

        for raw in agent_specs:
            spec = AgentSpec(
                agent_id=raw.get("agent_id", "").strip() or f"A{len(state.agents) + 1}",
                name=raw.get("name", "DynamicAgent"),
                role=raw.get("role", "Task Executor"),
                style=raw.get("style", "generalist"),
                tools=raw.get("tools", []) or [],
                assigned_task_ids=raw.get("assigned_task_ids", []) or [],
            )
            state.agents[spec.agent_id] = spec
            self.runtime_agents[spec.agent_id] = DynamicAgent(spec=spec, llm=self.llm)

        state.add_decision(
            step="staffing",
            decision="dynamic_agents_created",
            rationale=f"Created {len(state.agents)} agent(s) dynamically.",
        )

    def pick_agent_for_task(self, state: ProjectState, task: TaskSpec) -> Tuple[str, DynamicAgent]:
        for spec in state.agents.values():
            if task.task_id in spec.assigned_task_ids:
                return spec.agent_id, self.runtime_agents[spec.agent_id]
        # Fallback: first available agent
        first_id = next(iter(self.runtime_agents))
        return first_id, self.runtime_agents[first_id]

    @staticmethod
    def _fallback_agents(tasks: List[TaskSpec]) -> List[dict]:
        return [
            {
                "agent_id": "A1",
                "name": "General Executor",
                "role": "Cross-functional implementation specialist",
                "style": "generalist",
                "tools": ["reasoning", "synthesis"],
                "assigned_task_ids": [task.task_id for task in tasks],
            }
        ]
