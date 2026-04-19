from __future__ import annotations

import json
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class ProjectManagerState:
    project_id: str
    created_at_unix: int
    updated_at_unix: int
    client_request: str
    last_report_path: str
    build_root_dir: str
    runnable_dir: str
    parent_project_dir: str
    agents: Dict[str, Any]
    decisions: List[Dict[str, Any]]
    trace: Dict[str, Any]
    notes: str = ""


def manager_state_path(project_dir: Path) -> Path:
    return project_dir / "project_manager.json"


def save_manager_state(project_dir: Path, state: ProjectManagerState) -> None:
    state.updated_at_unix = int(time.time())
    path = manager_state_path(project_dir)
    path.write_text(json.dumps(asdict(state), indent=2) + "\n", encoding="utf-8")


def load_manager_state(project_dir: Path) -> Optional[ProjectManagerState]:
    path = manager_state_path(project_dir)
    if not path.exists():
        return None
    try:
        raw = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except json.JSONDecodeError:
        return None

    return ProjectManagerState(
        project_id=str(raw.get("project_id", "")),
        created_at_unix=int(raw.get("created_at_unix", 0)),
        updated_at_unix=int(raw.get("updated_at_unix", 0)),
        client_request=str(raw.get("client_request", "")),
        last_report_path=str(raw.get("last_report_path", "")),
        build_root_dir=str(raw.get("build_root_dir", "")),
        runnable_dir=str(raw.get("runnable_dir", "")),
        parent_project_dir=str(raw.get("parent_project_dir", "")),
        agents=dict(raw.get("agents", {}) or {}),
        decisions=list(raw.get("decisions", []) or []),
        trace=dict(raw.get("trace", {}) or {}),
        notes=str(raw.get("notes", "")),
    )


def upsert_registry(
    project_dir: Path,
    project_id: str,
    runnable_dir: str,
    client_request: str,
    *,
    last_report_path: str = "",
) -> None:
    registry = Path("outputs") / "projects.json"
    registry.parent.mkdir(parents=True, exist_ok=True)
    data: Dict[str, Any] = {"projects": []}
    if registry.exists():
        try:
            data = json.loads(registry.read_text(encoding="utf-8", errors="ignore"))
        except json.JSONDecodeError:
            data = {"projects": []}

    projects = list(data.get("projects", []) or [])
    now = int(time.time())

    def same(p: Dict[str, Any]) -> bool:
        return str(p.get("project_id", "")) == project_id or str(p.get("project_dir", "")) == str(project_dir)

    projects = [p for p in projects if not same(p)]
    projects.append(
        {
            "project_id": project_id,
            "project_dir": str(project_dir.resolve()),
            "runnable_dir": runnable_dir,
            "client_request": client_request,
            "last_report_path": last_report_path,
            "updated_at_unix": now,
        }
    )
    projects.sort(key=lambda p: int(p.get("updated_at_unix", 0)), reverse=True)
    registry.write_text(json.dumps({"projects": projects}, indent=2) + "\n", encoding="utf-8")


def list_registry_projects() -> List[Dict[str, Any]]:
    registry = Path("outputs") / "projects.json"
    if not registry.exists():
        return []
    try:
        data = json.loads(registry.read_text(encoding="utf-8", errors="ignore"))
    except json.JSONDecodeError:
        return []
    return list(data.get("projects", []) or [])
