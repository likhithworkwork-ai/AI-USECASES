from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from uuid import uuid4

from interaction.sqlite_logger import ChatLogger
from interaction.project_diagnostics import collect_project_diagnostics
from llm.gemini_client import GeminiClient
from memory.memory_router import MemoryRouter
from execution.fork_utils import load_parent_project_dir


@dataclass
class AgentContext:
    agent_id: str
    name: str
    role: str
    style: str
    assigned_task_ids: List[str]
    task_summaries: List[Dict]
    files_touched: List[str]


class AgentConversationHub:
    def __init__(
        self,
        llm: GeminiClient,
        client_request: str,
        trace: Dict,
        chat_logger: Optional[ChatLogger] = None,
        session_id: Optional[str] = None,
    ) -> None:
        self.llm = llm
        self.client_request = client_request
        self.trace = trace
        self.agents = self._build_agent_contexts(trace)
        self.memory = MemoryRouter()
        self.chat_logger = chat_logger
        self.session_id = session_id or str(uuid4())

        if self.chat_logger:
            self.chat_logger.log_session(
                session_id=self.session_id,
                project_id=str(trace.get("runnable_dir") or trace.get("build_root_dir") or ""),
                intent=client_request,
                status="running",
                start_ts=datetime.utcnow().isoformat(),
                metadata=trace,
            )

    def list_agents(self) -> List[AgentContext]:
        return list(self.agents.values())

    def reply(self, agent_id: str, user_issue: str, runnable_dir: Optional[Path] = None) -> str:
        context = self.agents.get(agent_id)
        if context is None:
            return f"Unknown agent '{agent_id}'. Available: {', '.join(self.agents.keys())}"

        snapshots = []
        diagnostics = {}
        if runnable_dir is not None and runnable_dir.exists():
            diagnostics = collect_project_diagnostics(runnable_dir, user_issue)
            candidates = self._candidate_files_for_fix(context, runnable_dir, user_issue, diagnostics=diagnostics)
            for rel in candidates:
                p = (runnable_dir / rel).resolve()
                try:
                    p.relative_to(runnable_dir.resolve())
                except ValueError:
                    continue
                if not p.exists() or not p.is_file():
                    continue
                text = p.read_text(encoding="utf-8", errors="ignore")
                sha = self._sha256_text(text)
                snapshots.append(
                    {
                        "path": rel,
                        "base_sha256": sha,
                        "content": self._truncate_for_prompt(text),
                    }
                )

        mem_items = []
        if runnable_dir is not None and runnable_dir.exists():
            parent = load_parent_project_dir(runnable_dir)
            dirs = [str(runnable_dir.resolve())]
            if parent is not None:
                dirs.append(str(parent.resolve()))
            for e in self.memory.query_multi(
                project_dirs=dirs,
                query_text=user_issue,
                k=5,
            ):
                mem_items.append(
                    {
                        "kind": getattr(e, "kind", ""),
                        "created_at_unix": getattr(e, "created_at_unix", 0),
                        "tags": getattr(e, "tags", []),
                        "text": getattr(e, "text", ""),
                    }
                )

        prompt = f"""
You are the agent {context.agent_id} ({context.name}).
Role: {context.role}
Style: {context.style}

Original client request:
{self.client_request}

Tasks assigned to you:
{json.dumps(context.assigned_task_ids, indent=2)}

Your prior task outputs summary:
{json.dumps(context.task_summaries, indent=2)}

Files you likely touched:
{json.dumps(context.files_touched, indent=2)}

User reports this flaw:
{user_issue}

Current file snapshots (may be truncated for display):
{json.dumps(snapshots, indent=2)}

Retrieved project memory:
{json.dumps(mem_items, indent=2)}

Collected project diagnostics:
{json.dumps(diagnostics, indent=2)}

Respond as this responsible agent:
1) Root cause analysis
2) Exact fix steps
3) Files to update
4) Quick validation steps
Use the diagnostics and current file snapshots as primary evidence. If the issue is environmental, dependency-related, or caused by the wrong working directory, say that explicitly.
Keep it practical and concise.
        """.strip()

        response = self.llm.complete(
            prompt=prompt,
            system_instruction=(
                "You are a software engineer agent accountable for your own implementation quality."
            ),
            temperature=0.2,
        )

        if self.chat_logger:
            self.chat_logger.log_participant(
                participant_id=context.agent_id,
                name=context.name,
                role=context.role,
            )
            self.chat_logger.log_chat(
                session_id=self.session_id,
                actor="user",
                role="user",
                actor_type="human",
                message_type="request",
                message=user_issue,
            )
            self.chat_logger.log_chat(
                session_id=self.session_id,
                actor=context.agent_id,
                role=context.role,
                actor_type="agent",
                message_type="response",
                message=response,
            )

        return response

    def propose_fix(self, agent_id: str, user_issue: str, runnable_dir: Optional[Path] = None) -> Dict:
        context = self.agents.get(agent_id)
        if context is None:
            return {"summary": "Unknown agent id", "file_contents": {}}

        snapshots = []
        diagnostics = {}
        if runnable_dir is not None and runnable_dir.exists():
            diagnostics = collect_project_diagnostics(runnable_dir, user_issue)
            candidates = self._candidate_files_for_fix(context, runnable_dir, user_issue, diagnostics=diagnostics)
            for rel in candidates:
                p = (runnable_dir / rel).resolve()
                try:
                    p.relative_to(runnable_dir.resolve())
                except ValueError:
                    continue
                if not p.exists() or not p.is_file():
                    continue
                text = p.read_text(encoding="utf-8", errors="ignore")
                sha = self._sha256_text(text)
                snapshots.append(
                    {
                        "path": rel,
                        "base_sha256": sha,
                        "content": self._truncate_for_prompt(text),
                    }
                )

        mem_items = []
        if runnable_dir is not None and runnable_dir.exists():
            parent = load_parent_project_dir(runnable_dir)
            dirs = [str(runnable_dir.resolve())]
            if parent is not None:
                dirs.append(str(parent.resolve()))
            for e in self.memory.query_multi(
                project_dirs=dirs,
                query_text=user_issue,
                k=6,
            ):
                mem_items.append(
                    {
                        "kind": getattr(e, "kind", ""),
                        "created_at_unix": getattr(e, "created_at_unix", 0),
                        "tags": getattr(e, "tags", []),
                        "text": getattr(e, "text", ""),
                    }
                )

        schema = {
            "summary": "what you fixed or why no change",
            "already_implemented": False,
            "evidence": ["path + short explanation"],
            "file_updates": {
                "relative/path.ext": {
                    "base_sha256": "sha256 of the current file you started from (or empty if new file)",
                    "content": "full updated file content"
                }
            },
        }

        prompt = f"""
You are agent {context.agent_id} ({context.name}).
Role: {context.role}

Original client request:
{self.client_request}

Tasks assigned to you:
{json.dumps(context.assigned_task_ids, indent=2)}

Your prior outputs:
{json.dumps(context.task_summaries, indent=2)}

User issue to fix:
{user_issue}

Return JSON only:
{{
  "summary": "what you fixed",
  "already_implemented": true/false,
  "evidence": ["short evidence if already implemented"],
  "file_updates": {{
    "relative/path.ext": {{
      "base_sha256": "sha256 of the current file you started from",
      "content": "full updated file content"
    }}
  }}
}}

Rules:
- Apply minimal edits to the CURRENT code (preserve unrelated logic/styles).
- Use the provided file snapshots as the source of truth when present.
- If the feature is already present and correct, set `already_implemented=true`, leave `file_updates` empty, and fill `evidence`.
- Do NOT set `already_implemented=true` if diagnostics show an unresolved build/runtime error tied to a specific file or import.
- Otherwise, `file_updates` must be non-empty and include complete file content for each updated file.
- Do not include markdown fences.
- Keep paths relative to project root.

Current file snapshots (may be truncated for display):
{json.dumps(snapshots, indent=2)}

Retrieved project memory:
{json.dumps(mem_items, indent=2)}

Collected project diagnostics:
{json.dumps(diagnostics, indent=2)}
        """.strip()
        out = self.llm.complete_json(
            prompt=prompt,
            schema_hint=json.dumps(schema, indent=2),
            system_instruction="Return actionable code fixes as JSON. Do not omit required fields.",
        )

        if self.chat_logger:
            self.chat_logger.log_participant(
                participant_id=context.agent_id,
                name=context.name,
                role=context.role,
            )
            self.chat_logger.log_chat(
                session_id=self.session_id,
                actor="user",
                role="user",
                actor_type="human",
                message_type="propose_fix_request",
                message=user_issue,
            )
            self.chat_logger.log_chat(
                session_id=self.session_id,
                actor=context.agent_id,
                role=context.role,
                actor_type="agent",
                message_type="propose_fix_response",
                message=json.dumps(out) if isinstance(out, dict) else str(out),
            )

        if not isinstance(out, dict):
            return {"summary": "Invalid model response", "already_implemented": False, "evidence": [], "file_updates": {}}

        # Basic sanitation: ensure keys exist.
        out.setdefault("summary", "")
        out.setdefault("already_implemented", False)
        out.setdefault("evidence", [])
        out.setdefault("file_updates", {})
        return out

    @staticmethod
    def apply_fix(runnable_dir: Path, fix_payload: Dict) -> Tuple[int, List[str], List[str]]:
        written: List[str] = []
        conflicts: List[str] = []

        if not isinstance(fix_payload, dict):
            return 0, [], []

        file_updates = fix_payload.get("file_updates")
        # Backward-compat: accept older {"file_contents": {...}} payloads.
        if file_updates is None:
            file_contents = fix_payload.get("file_contents", {})
            if not isinstance(file_contents, dict):
                return 0, [], []
            file_updates = {k: {"base_sha256": "", "content": v} for k, v in file_contents.items()}

        if not isinstance(file_updates, dict):
            return 0, [], []

        for rel, update in file_updates.items():
            safe = AgentConversationHub._safe_rel_path(str(rel))
            if not safe:
                continue
            target = (runnable_dir / safe).resolve()
            try:
                target.relative_to(runnable_dir.resolve())
            except ValueError:
                continue

            base_sha = ""
            content = ""
            if isinstance(update, dict):
                base_sha = str(update.get("base_sha256", "") or "")
                content = str(update.get("content", "") or "")
            else:
                content = str(update)

            if not content.strip():
                continue

            if base_sha and target.exists():
                current = target.read_text(encoding="utf-8", errors="ignore")
                current_sha = AgentConversationHub._sha256_text(current)
                if current_sha != base_sha:
                    conflicts.append(str(target))
                    continue

            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            written.append(str(target))

        return len(written), written, conflicts

    @staticmethod
    def _build_agent_contexts(trace: Dict) -> Dict[str, AgentContext]:
        agents = trace.get("agents", {}) or {}
        results = trace.get("results", []) or []
        contexts: Dict[str, AgentContext] = {}

        for agent_id, data in agents.items():
            touched_files: List[str] = []
            summaries: List[Dict] = []
            for result in results:
                if result.get("agent_id") != agent_id:
                    continue
                payload = result.get("raw_payload", {}) or {}
                file_contents = payload.get("file_contents", {}) if isinstance(payload, dict) else {}
                if isinstance(file_contents, dict):
                    touched_files.extend([str(p) for p in file_contents.keys()])
                summaries.append(
                    {
                        "task_id": result.get("task_id"),
                        "status": result.get("status"),
                        "output": str(result.get("output", ""))[:500],
                        "notes": str(result.get("notes", ""))[:300],
                    }
                )

            contexts[agent_id] = AgentContext(
                agent_id=agent_id,
                name=str(data.get("name", "Unknown")),
                role=str(data.get("role", "Unknown")),
                style=str(data.get("style", "generalist")),
                assigned_task_ids=list(data.get("assigned_task_ids", []) or []),
                task_summaries=summaries,
                files_touched=sorted(set(touched_files)),
            )
        return contexts

    @staticmethod
    def _safe_rel_path(path: str) -> str:
        normalized = path.replace("\\", "/").lstrip("/")
        parts = [p for p in normalized.split("/") if p and p != "."]
        if any(p == ".." for p in parts):
            return ""
        return "/".join(parts)

    @staticmethod
    def _sha256_text(text: str) -> str:
        return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()

    @staticmethod
    def _truncate_for_prompt(text: str, limit: int = 4000) -> str:
        if len(text) <= limit:
            return text
        head = text[:2500]
        tail = text[-1200:]
        return head + "\n\n/* ...truncated... */\n\n" + tail

    @staticmethod
    def _candidate_files_for_fix(
        context: AgentContext,
        runnable_dir: Path,
        user_issue: str,
        diagnostics: Optional[Dict] = None,
    ) -> List[str]:
        diagnostics = diagnostics or {}
        signals = diagnostics.get("issue_signals", {}) if isinstance(diagnostics, dict) else {}

        # Start with exact failing files from diagnostics; these are more reliable than agent memory.
        candidates: List[str] = []
        exact_files: List[str] = []
        for raw in list(signals.get("failing_source_files", []) or []):
            norm = str(raw).replace("\\", "/").strip()
            if norm.startswith("./"):
                norm = norm[2:]
            if norm:
                exact_files.append(norm)

        for raw in list(signals.get("paths_in_issue", []) or []):
            p = Path(str(raw).strip())
            if p.suffix and p.exists():
                try:
                    rel = str(p.resolve().relative_to(runnable_dir.resolve())).replace("\\", "/")
                    exact_files.append(rel)
                except Exception:
                    pass

        candidates.extend(exact_files)
        candidates.extend(list(context.files_touched))

        # Also include any file paths mentioned in the issue text.
        for token in user_issue.replace("\\", "/").split():
            if "/" in token and "." in token and len(token) < 200:
                token = token.strip(".,;:()[]{}\"'")
                candidates.append(token)

        # Keep only existing files, project-relative, deduped. Cap to reduce prompt bloat.
        out: List[str] = []
        seen = set()
        for rel in candidates:
            safe = AgentConversationHub._safe_rel_path(rel)
            if not safe or safe in seen:
                continue
            p = (runnable_dir / safe)
            if p.exists() and p.is_file():
                out.append(safe)
                seen.add(safe)
                # If both App.js and App.jsx (or ts/tsx pairs) exist, show both to avoid false "already implemented" answers.
                sibling_base = p.with_suffix("")
                for ext in [".js", ".jsx", ".ts", ".tsx"]:
                    sibling = sibling_base.with_suffix(ext)
                    if sibling == p or not sibling.exists() or not sibling.is_file():
                        continue
                    try:
                        sibling_rel = str(sibling.resolve().relative_to(runnable_dir.resolve())).replace("\\", "/")
                    except Exception:
                        continue
                    if sibling_rel not in seen:
                        out.append(sibling_rel)
                        seen.add(sibling_rel)
            if len(out) >= 8:
                break
        return out


def load_report(report_path: Path) -> Optional[Dict]:
    if not report_path.exists():
        return None

    text = report_path.read_text(encoding="utf-8", errors="ignore")
    marker = "=== Execution Trace (JSON) ==="
    idx = text.find(marker)
    if idx == -1:
        return None

    json_text = text[idx + len(marker):].strip()
    start = json_text.find("{")
    if start == -1:
        return None

    try:
        trace = json.loads(json_text[start:])
    except json.JSONDecodeError:
        return None

    req_marker = "=== Client Request ==="
    req = ""
    if req_marker in text:
        req_start = text.find(req_marker) + len(req_marker)
        next_section = text.find("=== Manager Final Response ===")
        req = text[req_start:next_section].strip() if next_section != -1 else ""

    return {"client_request": req, "trace": trace}


def latest_report(outputs_dir: Path) -> Optional[Path]:
    reports = sorted(outputs_dir.glob("run_report_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    return reports[0] if reports else None
