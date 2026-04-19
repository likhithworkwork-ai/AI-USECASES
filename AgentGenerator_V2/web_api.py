from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from execution.fork_utils import fork_project
from interaction.agent_chat import AgentConversationHub, load_report
from interaction.manager_chat import ManagerRepairOrchestrator
from interaction.sqlite_logger import ChatLogger
from interaction.project_manager_store import (
    ProjectManagerState,
    list_registry_projects,
    load_manager_state,
    save_manager_state,
    upsert_registry,
)
from interaction.project_registry import load_past_runs
from llm.gemini_client import GeminiClient
from main import (
    _bootstrap_manager_state_from_report,
    _project_dir_from_trace,
    _validate_node_projects,
    _write_report,
    run_once,
)


BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "outputs"
GENERATED_PROJECTS_DIR = OUTPUTS_DIR / "generated_projects"
UI_DIST_DIR = BASE_DIR / "ui" / "dist"

app = FastAPI(title="Agent Generator UI API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

chat_logger = ChatLogger()


class BuildRequest(BaseModel):
    client_request: str = ""
    requirements_name: str = ""
    requirements_text: str = ""


class ForkRequest(BuildRequest):
    parent_project_id: str = ""


class ManagerChatRequest(BaseModel):
    issue: str
    requirements_name: str = ""
    requirements_text: str = ""


class AgentChatRequest(BaseModel):
    issue: str


def _compose_client_request(client_request: str, requirements_name: str, requirements_text: str) -> str:
    req_text = (requirements_text or "").strip()
    req_name = (requirements_name or "requirements.txt").strip()
    user_text = (client_request or "").strip()
    if req_text:
        prefix = f"Requirements Document ({req_name}):\n{req_text}".strip()
        return f"{prefix}\n\nUser Request:\n{user_text}".strip() if user_text else prefix
    return user_text


def _extract_final_response(report_path: Path) -> str:
    if not report_path.exists():
        return ""
    text = report_path.read_text(encoding="utf-8", errors="ignore")
    marker = "=== Manager Final Response ==="
    if marker not in text:
        return ""
    start = text.find(marker) + len(marker)
    end = text.find("=== Execution Trace (JSON) ===")
    return text[start:end].strip() if end != -1 else text[start:].strip()


def _read_log_tail(path_str: str, max_lines: int = 40) -> str:
    if not path_str:
        return ""
    path = Path(path_str)
    if not path.exists():
        return ""
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    return "\n".join(lines[-max_lines:])


def _registry_projects() -> list[dict[str, Any]]:
    projects = []
    for raw in list_registry_projects():
        if not isinstance(raw, dict):
            continue
        project_dir = str(raw.get("project_dir", "")).strip()
        if not project_dir:
            continue
        p = Path(project_dir)
        if not p.exists():
            continue
        state = load_manager_state(p)
        if state is None:
            rp = str(raw.get("last_report_path", "")).strip()
            if rp:
                _bootstrap_manager_state_from_report(Path(rp))
                state = load_manager_state(p)
        if state is None:
            continue
        projects.append(_serialize_project(state, p))
    return sorted(projects, key=lambda item: int(item.get("updated_at_unix", 0)), reverse=True)


def _fallback_report_projects() -> list[dict[str, Any]]:
    runs = load_past_runs(OUTPUTS_DIR)
    out: list[dict[str, Any]] = []
    for run in runs[:50]:
        report_path = Path(run.report_path)
        project_dir = _bootstrap_manager_state_from_report(report_path)
        if project_dir is None:
            continue
        state = load_manager_state(project_dir)
        if state is None:
            continue
        out.append(_serialize_project(state, project_dir))
    return out


def _all_projects() -> list[dict[str, Any]]:
    projects = _registry_projects()
    return projects if projects else _fallback_report_projects()


def _find_project_dir(project_id: str) -> Path:
    for project in _all_projects():
        if str(project.get("project_id")) == project_id:
            return Path(str(project["project_dir"]))
    raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")


def _load_project_state_or_404(project_id: str) -> tuple[Path, ProjectManagerState]:
    project_dir = _find_project_dir(project_id)
    state = load_manager_state(project_dir)
    if state is None:
        raise HTTPException(status_code=404, detail=f"project_manager.json missing for '{project_id}'")
    return project_dir, state


def _agent_list_from_trace(trace: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    agents = dict(trace.get("agents", {}) or {})
    for agent_id, raw in agents.items():
        item = dict(raw or {})
        item["agent_id"] = agent_id
        out.append(item)
    return sorted(out, key=lambda item: str(item.get("agent_id", "")))


def _serialize_project(state: ProjectManagerState, project_dir: Path) -> dict[str, Any]:
    trace = state.trace if isinstance(state.trace, dict) else {}
    report_path = Path(state.last_report_path) if state.last_report_path else None
    return {
        "project_id": state.project_id,
        "project_dir": str(project_dir.resolve()),
        "created_at_unix": state.created_at_unix,
        "updated_at_unix": state.updated_at_unix,
        "client_request": state.client_request,
        "last_report_path": state.last_report_path,
        "build_root_dir": state.build_root_dir,
        "runnable_dir": state.runnable_dir,
        "parent_project_dir": state.parent_project_dir,
        "notes": state.notes,
        "final_response": _extract_final_response(report_path) if report_path else "",
        "run_log_tail": _read_log_tail(str(trace.get("run_log_path", ""))),
        "run_status": str(trace.get("run_status", "")),
        "agents": _agent_list_from_trace(trace),
        "decisions": list(state.decisions or []),
        "trace": trace,
    }


def _save_state(project_dir: Path, state: ProjectManagerState, runnable_dir: Path) -> None:
    save_manager_state(project_dir, state)
    upsert_registry(
        project_dir,
        state.project_id,
        runnable_dir=str(runnable_dir.resolve()),
        client_request=state.client_request,
        last_report_path=state.last_report_path,
    )


def _validate_runnable_dir(runnable_dir: Path) -> dict[str, Any]:
    node_validation = _validate_node_projects(runnable_dir)
    if node_validation is not None:
        return node_validation

    py_files = sorted([p for p in runnable_dir.glob("*.py") if p.is_file()])
    if py_files:
        try:
            cmd = [sys.executable, "-m", "py_compile", *[p.name for p in py_files]]
            check = subprocess.run(
                cmd,
                cwd=runnable_dir,
                capture_output=True,
                text=True,
                timeout=120000,
                check=False,
            )
            return {
                "kind": "python",
                "status": "ok" if check.returncode == 0 else "failed",
                "code": check.returncode,
                "output": "\n".join((check.stdout + "\n" + check.stderr).splitlines()[-40:]).strip(),
            }
        except Exception as exc:
            return {"kind": "python", "status": "error", "message": str(exc), "output": ""}

    return {"kind": "unknown", "status": "skipped", "message": "No build/compile target detected", "output": ""}


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"ok": True}


@app.get("/api/projects")
def list_projects() -> dict[str, Any]:
    return {"projects": _all_projects()}


@app.get("/api/projects/{project_id}")
def get_project(project_id: str) -> dict[str, Any]:
    project_dir, state = _load_project_state_or_404(project_id)
    return {"project": _serialize_project(state, project_dir)}


@app.post("/api/build")
def create_build(payload: BuildRequest) -> dict[str, Any]:
    request_text = _compose_client_request(payload.client_request, payload.requirements_name, payload.requirements_text)
    if not request_text:
        raise HTTPException(status_code=400, detail="client_request or requirements_text is required")
    report_path = run_once(request_text)
    parsed = load_report(report_path)
    if not parsed:
        raise HTTPException(status_code=500, detail="Failed to parse run report")
    project_dir = _project_dir_from_trace(parsed["trace"])
    if project_dir is None:
        raise HTTPException(status_code=500, detail="Could not locate generated project directory")
    state = load_manager_state(project_dir)
    if state is None:
        raise HTTPException(status_code=500, detail="Project manager state was not persisted")
    return {"project": _serialize_project(state, project_dir)}


@app.post("/api/fork")
def create_fork(payload: ForkRequest) -> dict[str, Any]:
    request_text = _compose_client_request(payload.client_request, payload.requirements_name, payload.requirements_text)
    if not request_text:
        raise HTTPException(status_code=400, detail="client_request or requirements_text is required")
    parent_dir = _find_project_dir(payload.parent_project_id)
    forked = fork_project(
        parent_runnable_dir=parent_dir,
        outputs_generated_projects_dir=GENERATED_PROJECTS_DIR,
        name_hint=request_text,
    )
    report_path = run_once(request_text, build_root_dir=str(forked.fork_dir), base_project_dir=str(forked.parent_dir))
    parsed = load_report(report_path)
    if not parsed:
        raise HTTPException(status_code=500, detail="Failed to parse fork run report")
    project_dir = _project_dir_from_trace(parsed["trace"])
    if project_dir is None:
        raise HTTPException(status_code=500, detail="Could not locate forked project directory")
    state = load_manager_state(project_dir)
    if state is None:
        raise HTTPException(status_code=500, detail="Project manager state was not persisted for fork")
    return {"project": _serialize_project(state, project_dir)}


@app.post("/api/projects/{project_id}/manager-chat")
def manager_chat(project_id: str, payload: ManagerChatRequest) -> dict[str, Any]:
    project_dir, state = _load_project_state_or_404(project_id)
    trace = state.trace if isinstance(state.trace, dict) else {}
    runnable_dir = Path(state.runnable_dir or trace.get("runnable_dir") or trace.get("build_root_dir") or project_dir)
    if not runnable_dir.exists():
        raise HTTPException(status_code=400, detail=f"Runnable directory not found: {runnable_dir}")

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=state.client_request,
        trace=trace,
        chat_logger=chat_logger,
        session_id=project_id,
    )
    orchestrator = ManagerRepairOrchestrator(llm=llm, hub=hub, chat_logger=chat_logger)

    issue = payload.issue.strip()
    if not issue:
        raise HTTPException(status_code=400, detail="issue is required")
    if payload.requirements_text.strip():
        issue = (
            f"Requirements Document ({payload.requirements_name or 'requirements.txt'}):\n"
            f"{payload.requirements_text.strip()}\n\n"
            f"User issue:\n{issue}"
        )

    print(f"[DEBUG] manager_chat called project_id={project_id}, issue={issue}")
    run = orchestrator.run_repair(issue, runnable_dir=runnable_dir)
    validation = _validate_runnable_dir(runnable_dir)

    decision = {
        "step": "project_manager_chat",
        "decision": "repair",
        "created_at_unix": time.time(),
        "issue": payload.issue,
        "routed_agents": run.routed_agents,
        "applied_files": run.applied_files,
        "conflicts": run.conflicts,
        "already_implemented": run.already_implemented,
    }
    state.decisions.append(decision)
    _save_state(project_dir, state, runnable_dir)

    return {
        "result": {
            "routed_agents": run.routed_agents,
            "applied_files": run.applied_files,
            "conflicts": run.conflicts,
            "notes": run.notes,
            "already_implemented": run.already_implemented,
            "noop_evidence": run.noop_evidence,
            "diagnostics": run.diagnostics,
            "validation": validation,
        },
        "project": _serialize_project(state, project_dir),
    }


@app.post("/api/projects/{project_id}/agents/{agent_id}/reply")
def agent_reply(project_id: str, agent_id: str, payload: AgentChatRequest) -> dict[str, Any]:
    project_dir, state = _load_project_state_or_404(project_id)
    trace = state.trace if isinstance(state.trace, dict) else {}
    runnable_dir = Path(state.runnable_dir or trace.get("runnable_dir") or trace.get("build_root_dir") or project_dir)

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=state.client_request,
        trace=trace,
        chat_logger=chat_logger,
        session_id=project_id,
    )
    print(f"[DEBUG] agent_reply called project_id={project_id}, agent_id={agent_id}, issue={payload.issue}")
    reply = hub.reply(agent_id, payload.issue, runnable_dir=runnable_dir if runnable_dir.exists() else None)
    return {"reply": reply}


@app.post("/api/projects/{project_id}/agents/{agent_id}/fix")
def agent_fix(project_id: str, agent_id: str, payload: AgentChatRequest) -> dict[str, Any]:
    project_dir, state = _load_project_state_or_404(project_id)
    trace = state.trace if isinstance(state.trace, dict) else {}
    runnable_dir = Path(state.runnable_dir or trace.get("runnable_dir") or trace.get("build_root_dir") or project_dir)
    if not runnable_dir.exists():
        raise HTTPException(status_code=400, detail=f"Runnable directory not found: {runnable_dir}")

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=state.client_request,
        trace=trace,
        chat_logger=chat_logger,
        session_id=project_id,
    )
    print(f"[DEBUG] agent_fix called project_id={project_id}, agent_id={agent_id}, issue={payload.issue}")
    fix_payload = hub.propose_fix(agent_id, payload.issue, runnable_dir=runnable_dir)
    count, files, conflicts = hub.apply_fix(runnable_dir, fix_payload)
    validation = _validate_runnable_dir(runnable_dir)

    decision = {
        "step": "project_agent_chat",
        "decision": "agent_fix",
        "created_at_unix": time.time(),
        "agent_id": agent_id,
        "issue": payload.issue,
        "applied_files": files,
        "conflicts": conflicts,
    }
    state.decisions.append(decision)
    _save_state(project_dir, state, runnable_dir)

    return {
        "result": {
            "updated_count": count,
            "applied_files": files,
            "conflicts": conflicts,
            "summary": str(fix_payload.get("summary", "")),
            "already_implemented": bool(fix_payload.get("already_implemented", False)),
            "evidence": list(fix_payload.get("evidence", []) or []),
            "validation": validation,
        },
        "project": _serialize_project(state, project_dir),
    }


if UI_DIST_DIR.exists():
    app.mount("/assets", StaticFiles(directory=UI_DIST_DIR / "assets"), name="ui-assets")

    @app.get("/")
    def serve_ui() -> FileResponse:
        return FileResponse(UI_DIST_DIR / "index.html")
