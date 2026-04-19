from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, TypedDict

from agents.agent_generator import AgentFactory
from agents.planner_agent import PlannerAgent
from execution.artifact_materializer import ArtifactMaterializer
from execution.base_context import build_base_context
from llm.gemini_client import GeminiClient
from state.project_state import ProjectState, TaskResult

from langgraph.graph import END, StateGraph


class GraphState(TypedDict):
    project: ProjectState
    continue_flow: bool
    max_iterations: int
    iteration: int


class ManagerAgent:
    def __init__(self, llm: GeminiClient, max_iterations: int = 12) -> None:
        self.llm = llm
        self.max_iterations = max_iterations
        self.planner = PlannerAgent(llm)
        self.factory = AgentFactory(llm)
        self.materializer = ArtifactMaterializer()
        self.graph = self._build_graph()

    def run(self, client_request: str, *, build_root_dir: str = "", base_project_dir: str = "") -> ProjectState:
        state = ProjectState(client_request=client_request)
        if build_root_dir:
            state.build_root_dir = build_root_dir
            state.runnable_dir = build_root_dir
        if base_project_dir:
            state.base_project_dir = base_project_dir
            try:
                state.base_context = build_base_context(Path(build_root_dir or base_project_dir))
            except Exception:
                state.base_context = ""
        out = self.graph.invoke(
            {
                "project": state,
                "continue_flow": True,
                "max_iterations": self.max_iterations,
                "iteration": 0,
            }
        )
        return out["project"]

    def _build_graph(self):
        graph = StateGraph(GraphState)
        graph.add_node("plan", self._node_plan)
        graph.add_node("staff", self._node_staff)
        graph.add_node("execute", self._node_execute)
        graph.add_node("evaluate", self._node_evaluate)
        graph.add_node("finalize", self._node_finalize)
        graph.set_entry_point("plan")
        graph.add_edge("plan", "staff")
        graph.add_edge("staff", "execute")
        graph.add_edge("execute", "evaluate")
        graph.add_conditional_edges(
            "evaluate",
            self._route_after_evaluate,
            {"continue": "execute", "stop": "finalize"},
        )
        graph.add_edge("finalize", END)
        return graph.compile()

    def _node_plan(self, state: GraphState) -> GraphState:
        project = state["project"]
        self.materializer.ensure_project_dir(project)
        self.planner.build_plan(project)
        return state

    def _node_staff(self, state: GraphState) -> GraphState:
        project = state["project"]
        self.factory.ensure_agents(project)
        return state

    def _node_execute(self, state: GraphState) -> GraphState:
        project = state["project"]
        if not project.task_queue:
            state["continue_flow"] = False
            return state

        task_id = project.task_queue[0]
        task = project.get_task(task_id)
        if task is None:
            project.mark_task_failed(task_id)
            return state

        agent_id, runtime_agent = self.factory.pick_agent_for_task(project, task)
        result = runtime_agent.execute(task, project)
        project.results.append(result)
        project.add_decision(
            step="execution",
            decision=f"task_{task_id}_handled_by_{agent_id}",
            rationale=f"Status={result.status}, confidence={result.confidence}",
        )
        state["iteration"] += 1
        return state

    def _node_evaluate(self, state: GraphState) -> GraphState:
        project = state["project"]
        if not project.results:
            state["continue_flow"] = False
            return state

        latest = project.results[-1]
        decision = self._evaluate_result(project, latest)
        if decision["is_complete"]:
            project.mark_task_complete(latest.task_id)
            written = self.materializer.materialize_from_result(project, latest)
            if written:
                project.add_decision(
                    step="materialization",
                    decision=f"task_{latest.task_id}_files_written",
                    rationale=f"Wrote {len(written)} file(s) into generated project.",
                )
        else:
            latest.status = "partial"
            if latest.confidence < 0.35:
                project.mark_task_failed(latest.task_id)
            else:
                if latest.task_id in project.task_queue:
                    project.task_queue.remove(latest.task_id)
                project.task_queue.append(latest.task_id)

        if (
            not project.task_queue
            or state["iteration"] >= state["max_iterations"]
            or len(project.failed_task_ids) > 2
        ):
            state["continue_flow"] = False

        return state

    def _route_after_evaluate(self, state: GraphState) -> str:
        return "continue" if state["continue_flow"] else "stop"

    def _node_finalize(self, state: GraphState) -> GraphState:
        project = state["project"]
        self.materializer.write_run_helpers(project)
        if self._auto_run_enabled():
            self.materializer.smoke_run_if_possible(project)
        project.final_response = self._synthesize_final_response(project)
        return state

    def _evaluate_result(self, project: ProjectState, result: TaskResult) -> Dict[str, Any]:
        prompt = f"""
Evaluate whether this task result should be accepted as complete.

Task:
{json.dumps(project.get_task(result.task_id).__dict__, indent=2) if project.get_task(result.task_id) else result.task_id}

Result:
{json.dumps(result.__dict__, indent=2)}

Return JSON:
{{
  "is_complete": true/false,
  "reason": "string",
  "manager_confidence": 0.0 to 1.0
}}
        """.strip()

        raw = self.llm.complete_json(
            prompt=prompt,
            system_instruction=(
                "You are a strict manager evaluator. Approve only if objective and success criteria are met."
            ),
        )
        manager_conf = float(raw.get("manager_confidence", 0.0))
        # Non-LLM check to avoid LLM-only governance.
        scope_ok, scope_reason = self._scope_guard(project, result)
        is_complete = bool(raw.get("is_complete", False)) and result.confidence >= 0.50 and scope_ok

        project.add_decision(
            step="evaluation",
            decision=f"task_{result.task_id}_{'accepted' if is_complete else 'rework'}",
            rationale=(
                f"{raw.get('reason', '')} | manager_confidence={manager_conf} | "
                f"scope_guard={scope_reason}"
            ),
        )
        return {"is_complete": is_complete, "manager_confidence": manager_conf}

    def _synthesize_final_response(self, project: ProjectState) -> str:
        summary_payload = {
            "client_request": project.client_request,
            "clarified_request": project.clarified_request,
            "completed_tasks": project.completed_task_ids,
            "failed_tasks": project.failed_task_ids,
            "build_root_dir": project.build_root_dir,
            "runnable_dir": project.runnable_dir,
            "materialized_files_count": len(project.materialized_files),
            "run_status": project.run_status,
            "results": [r.__dict__ for r in project.results],
        }
        prompt = f"""
Create the final client response.
Be transparent on what is complete, what is pending, and what actions were taken by dynamic agents.
Use plain professional tone.

Execution summary:
{json.dumps(summary_payload, indent=2)}
        """.strip()
        return self.llm.complete(
            prompt,
            system_instruction="You are the manager agent speaking to the client.",
            temperature=0.2,
        )

    # NOTE: Previously there was a non-LangGraph fallback loop implementation.
    # This tool now runs exclusively via LangGraph for deterministic flow structure.

    @staticmethod
    def _auto_run_enabled() -> bool:
        return os.getenv("AUTO_RUN_GENERATED_APP", "true").strip().lower() in {"1", "true", "yes"}

    def _scope_guard(self, project: ProjectState, result: TaskResult) -> tuple[bool, str]:
        """Hard guard against obvious template drift (e.g., Vite counter app for todo requests)."""
        request = (project.client_request or "").lower()
        payload = result.raw_payload or {}
        file_contents = payload.get("file_contents", {}) if isinstance(payload, dict) else {}
        corpus = "\n".join([str(v) for v in file_contents.values()]).lower()
        corpus = f"{corpus}\n{(result.output or '').lower()}"

        if "todo" in request:
            has_todo_signal = any(
                token in corpus
                for token in ["todo", "addtodo", "todolist", "onaddtodo", "togglecomplete"]
            )
            if not has_todo_signal:
                return False, "todo_request_without_todo_signals"

            vite_counter_signals = [
                r"\bsetcount\s*\(",
                r"count is",
                r"import\s+reactlogo\s+from\s+[\"']\./assets/react\.svg[\"']",
                r"import\s+vitelogo\s+from\s+[\"']/vite\.svg[\"']",
            ]
            if any(re.search(pat, corpus) for pat in vite_counter_signals):
                return False, "vite_counter_template_detected"

        return True, "ok"
