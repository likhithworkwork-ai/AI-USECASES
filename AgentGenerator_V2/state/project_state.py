from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TaskSpec:
    task_id: str
    title: str
    objective: str
    inputs: List[str] = field(default_factory=list)
    success_criteria: List[str] = field(default_factory=list)
    preferred_agent_style: str = "generalist"
    priority: int = 1


@dataclass
class AgentSpec:
    agent_id: str
    name: str
    role: str
    style: str
    tools: List[str] = field(default_factory=list)
    assigned_task_ids: List[str] = field(default_factory=list)


@dataclass
class TaskResult:
    task_id: str
    agent_id: str
    status: str
    output: str
    confidence: float
    created_at: str = field(default_factory=_now_iso)
    notes: str = ""
    raw_payload: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DecisionLog:
    step: str
    decision: str
    rationale: str
    created_at: str = field(default_factory=_now_iso)


@dataclass
class ProjectState:
    client_request: str
    clarified_request: str = ""
    plan_summary: str = ""
    base_project_dir: str = ""
    base_context: str = ""
    tasks: List[TaskSpec] = field(default_factory=list)
    task_queue: List[str] = field(default_factory=list)
    completed_task_ids: List[str] = field(default_factory=list)
    failed_task_ids: List[str] = field(default_factory=list)
    agents: Dict[str, AgentSpec] = field(default_factory=dict)
    results: List[TaskResult] = field(default_factory=list)
    decisions: List[DecisionLog] = field(default_factory=list)
    final_response: Optional[str] = None
    build_root_dir: str = ""
    materialized_files: List[str] = field(default_factory=list)
    run_log_path: str = ""
    run_status: str = "not_attempted"
    runnable_dir: str = ""

    def get_task(self, task_id: str) -> Optional[TaskSpec]:
        for task in self.tasks:
            if task.task_id == task_id:
                return task
        return None

    def add_decision(self, step: str, decision: str, rationale: str) -> None:
        self.decisions.append(DecisionLog(step=step, decision=decision, rationale=rationale))

    def mark_task_complete(self, task_id: str) -> None:
        if task_id in self.task_queue:
            self.task_queue.remove(task_id)
        if task_id not in self.completed_task_ids:
            self.completed_task_ids.append(task_id)

    def mark_task_failed(self, task_id: str) -> None:
        if task_id in self.task_queue:
            self.task_queue.remove(task_id)
        if task_id not in self.failed_task_ids:
            self.failed_task_ids.append(task_id)
