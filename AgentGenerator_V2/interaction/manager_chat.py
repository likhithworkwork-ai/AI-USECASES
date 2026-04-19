from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from interaction.agent_chat import AgentConversationHub
from interaction.project_diagnostics import collect_project_diagnostics
from interaction.sqlite_logger import ChatLogger
from llm.gemini_client import GeminiClient
from memory.memory_router import MemoryRouter


@dataclass
class RepairRun:
    routed_agents: List[str]
    applied_files: List[str]
    conflicts: List[str]
    notes: str
    already_implemented: bool
    noop_evidence: List[str]
    diagnostics: Dict


class ManagerRepairOrchestrator:
    def __init__(
        self,
        llm: GeminiClient,
        hub: AgentConversationHub,
        chat_logger: Optional[ChatLogger] = None,
    ) -> None:
        self.llm = llm
        self.hub = hub
        self.memory = MemoryRouter()
        self.chat_logger = chat_logger

    def route_agents(self, issue: str, diagnostics: Optional[Dict] = None) -> Tuple[List[str], str]:
        agents = self.hub.list_agents()
        roster = [
            {
                "agent_id": a.agent_id,
                "name": a.name,
                "role": a.role,
                "style": a.style,
                "assigned_task_ids": a.assigned_task_ids,
                "files_touched": a.files_touched,
            }
            for a in agents
        ]

        schema = json.dumps(
            {
                "agent_ids": ["A1"],
                "reason": "why these agents should handle the issue",
            }
        )
        prompt = f"""
You are the manager agent. Choose which agents should handle this issue.

Issue:
{issue}

Collected project diagnostics:
{json.dumps(diagnostics or {}, indent=2)}

Available agents (roster):
{json.dumps(roster, indent=2)}

Return JSON only.
        """.strip()

        out = self.llm.complete_json(
            prompt=prompt,
            schema_hint=schema,
            system_instruction=(
                "Select the smallest set of agents that can fix the issue without stepping on each other."
            ),
        )
        ids = out.get("agent_ids", []) if isinstance(out, dict) else []
        ids = [str(x).strip() for x in ids if str(x).strip()]
        available = {a.agent_id for a in agents}
        ids = [x for x in ids if x in available]
        if not ids and agents:
            ids = [agents[0].agent_id]
        reason = str(out.get("reason", "") if isinstance(out, dict) else "")
        return ids, reason

    def run_repair(self, issue: str, runnable_dir: Path) -> RepairRun:
        diagnostics = collect_project_diagnostics(runnable_dir, issue) if runnable_dir.exists() else {}
        agent_ids, reason = self.route_agents(issue, diagnostics=diagnostics)

        applied: List[str] = []
        conflicts: List[str] = []
        noop_evidence: List[str] = []
        already_implemented = False

        if self.chat_logger:
            # Record manager’s incoming issue request.
            self.chat_logger.log_chat(
                session_id=self.hub.session_id,
                actor="main_manager",
                role="main_manager",
                actor_type="manager",
                message_type="route_request",
                message=issue,
            )

        for agent_id in agent_ids:
            # First attempt.
            payload = self.hub.propose_fix(agent_id, issue, runnable_dir=runnable_dir)
            if self._needs_retry_after_noop(payload, diagnostics):
                payload = self.hub.propose_fix(
                    agent_id,
                    self._build_strict_retry_issue(issue, diagnostics),
                    runnable_dir=runnable_dir,
                )
            already_implemented = already_implemented or bool(payload.get("already_implemented", False))
            if isinstance(payload.get("evidence"), list):
                noop_evidence.extend([str(x) for x in payload.get("evidence", [])])
            _, files, conf = self.hub.apply_fix(runnable_dir, payload)
            applied.extend(files)
            conflicts.extend(conf)

            # If we hit conflicts, re-propose based on the new file snapshots and retry once.
            if conf:
                payload2 = self.hub.propose_fix(agent_id, issue, runnable_dir=runnable_dir)
                already_implemented = already_implemented or bool(payload2.get("already_implemented", False))
                if isinstance(payload2.get("evidence"), list):
                    noop_evidence.extend([str(x) for x in payload2.get("evidence", [])])
                _, files2, conf2 = self.hub.apply_fix(runnable_dir, payload2)
                applied.extend(files2)
                conflicts.extend(conf2)

        # Dedupe for output.
        applied = sorted(set(applied))
        conflicts = sorted(set(conflicts))
        noop_evidence = sorted(set([e for e in noop_evidence if e.strip()]))
        notes = f"Routed to {agent_ids}. {reason}".strip()

        self._record_memory(issue=issue, runnable_dir=runnable_dir, routed_agents=agent_ids, applied=applied)

        if self.chat_logger:
            self.chat_logger.log_chat(
                session_id=self.hub.session_id,
                actor="main_manager",
                role="main_manager",
                actor_type="manager",
                message_type="route_result",
                message=notes,
                metadata={"routed_agents": agent_ids, "applied_files": applied, "conflicts": conflicts},
            )
            self.chat_logger.log_session(
                session_id=self.hub.session_id,
                status="complete",
                end_ts=datetime.utcnow().isoformat(),
            )

        return RepairRun(
            routed_agents=agent_ids,
            applied_files=applied,
            conflicts=conflicts,
            notes=notes,
            already_implemented=already_implemented,
            noop_evidence=noop_evidence,
            diagnostics=diagnostics,
        )

    @staticmethod
    def _needs_retry_after_noop(payload: Dict, diagnostics: Dict) -> bool:
        if not isinstance(payload, dict):
            return False
        if not bool(payload.get("already_implemented", False)):
            return False
        if payload.get("file_updates"):
            return False
        signals = diagnostics.get("issue_signals", {}) if isinstance(diagnostics, dict) else {}
        build_errors = signals.get("build_errors", [])
        failed_import = signals.get("failed_import")
        missing_module = signals.get("missing_module")
        return bool(build_errors or failed_import or missing_module)

    @staticmethod
    def _build_strict_retry_issue(issue: str, diagnostics: Dict) -> str:
        summary = diagnostics.get("summary", []) if isinstance(diagnostics, dict) else []
        issue_signals = diagnostics.get("issue_signals", {}) if isinstance(diagnostics, dict) else {}
        return (
            f"{issue}\n\n"
            "Important: the previous response incorrectly treated this as already implemented.\n"
            "The diagnostics still show a concrete unresolved build/runtime error. "
            "Use the exact failing file/import from diagnostics as the source of truth and propose a real fix.\n\n"
            f"Diagnostics summary:\n{json.dumps(summary, indent=2)}\n\n"
            f"Issue signals:\n{json.dumps(issue_signals, indent=2)}"
        )

    def _record_memory(self, *, issue: str, runnable_dir: Path, routed_agents: List[str], applied: List[str]) -> None:
        lower = issue.lower()
        tags = []
        if any(k in lower for k in ["add", "implement", "feature", "support", "include"]):
            kind = "feature_addition"
        elif any(k in lower for k in ["bug", "error", "fail", "broken", "issue", "crash"]):
            kind = "bug_fix"
        else:
            kind = "change_request"

        # Small tag heuristic to help retrieval.
        for t in ["skip", "power", "sqrt", "log", "calculator", "todo", "snake", "vite", "build"]:
            if t in lower:
                tags.append(t)

        summary = (
            f"Issue: {issue}\n"
            f"Routed agents: {', '.join(routed_agents)}\n"
            f"Applied files: {', '.join([Path(p).name for p in applied]) if applied else 'none'}"
        )
        self.memory.add(
            project_dir=str(runnable_dir.resolve()),
            kind=kind,
            text=summary,
            tags=tags,
            meta={"runnable_dir": str(runnable_dir.resolve())},
        )
