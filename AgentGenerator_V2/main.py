from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from crew.crew_builder import build_manager
from interaction.agent_chat import AgentConversationHub, latest_report, load_report
from interaction.manager_chat import ManagerRepairOrchestrator
from interaction.sqlite_logger import ChatLogger
from interaction.project_manager_store import (
    ProjectManagerState,
    list_registry_projects,
    load_manager_state,
    save_manager_state,
    upsert_registry,
)
from interaction.project_registry import load_past_runs, search_runs
from execution.fork_utils import fork_project
from execution.fork_utils import load_parent_project_dir
from llm.gemini_client import GeminiClient

chat_logger = ChatLogger()


def run_once(client_request: str, *, build_root_dir: str | None = None, base_project_dir: str | None = None) -> Path:
    manager = build_manager(max_iterations=12)
    project = manager.run(client_request, build_root_dir=build_root_dir, base_project_dir=base_project_dir)

    trace = {
        "clarified_request": project.clarified_request,
        "plan_summary": project.plan_summary,
        "completed_task_ids": project.completed_task_ids,
        "failed_task_ids": project.failed_task_ids,
        "build_root_dir": project.build_root_dir,
        "materialized_files": project.materialized_files,
        "run_status": project.run_status,
        "run_log_path": project.run_log_path,
        "runnable_dir": project.runnable_dir,
        "agents": {k: v.__dict__ for k, v in project.agents.items()},
        "results": [r.__dict__ for r in project.results],
        "decisions": [d.__dict__ for d in project.decisions],
    }
    report_path = _write_report(
        client_request=client_request,
        final_response=project.final_response or "No response generated.",
        trace=trace,
    )
    print(f"Execution report saved to: {report_path}")
    if project.build_root_dir:
        print(f"Generated app folder: {project.build_root_dir}")
    if project.run_status != "not_attempted":
        print(f"Run status: {project.run_status}")
        if project.runnable_dir:
            print(f"Runnable directory: {project.runnable_dir}")
        if project.run_log_path:
            print(f"Run log: {project.run_log_path}")
            _print_log_tail(Path(project.run_log_path))

    _persist_project_manager_state(client_request=client_request, trace=trace, report_path=report_path)
    return report_path


def _write_report(client_request: str, final_response: str, trace: dict) -> Path:
    reports_dir = Path("outputs")
    reports_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = reports_dir / f"run_report_{ts}.txt"

    content = (
        "=== Client Request ===\n"
        f"{client_request}\n\n"
        "=== Manager Final Response ===\n"
        f"{final_response}\n\n"
        "=== Execution Trace (JSON) ===\n"
        f"{json.dumps(trace, indent=2)}\n"
    )
    report_path.write_text(content, encoding="utf-8")
    return report_path


def _print_log_tail(path: Path, max_lines: int = 35) -> None:
    if not path.exists():
        return
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    tail = lines[-max_lines:]
    if not tail:
        return
    print("\n=== Build Output (tail) ===")
    for line in tail:
        print(line)


def _project_dir_from_trace(trace: dict) -> Path | None:
    if not isinstance(trace, dict):
        return None
    build_root = str(trace.get("build_root_dir") or "").strip()
    runnable = str(trace.get("runnable_dir") or "").strip()
    candidates = [build_root, runnable]
    for c in candidates:
        if not c:
            continue
        p = Path(c)
        if p.exists() and p.is_dir():
            return p.resolve()
    return None


def _persist_project_manager_state(*, client_request: str, trace: dict, report_path: Path) -> None:
    project_dir = _project_dir_from_trace(trace)
    if project_dir is None:
        return

    existing = load_manager_state(project_dir)
    now = int(time.time())
    created_at = existing.created_at_unix if existing and existing.created_at_unix else now

    parent = load_parent_project_dir(project_dir)
    parent_str = str(parent.resolve()) if parent is not None else ""

    trace_agents = dict(trace.get("agents", {}) or {})
    trace_decisions = list(trace.get("decisions", []) or [])

    # Preserve any prior local decisions (e.g., post-build repairs) if a state already exists.
    combined_decisions: list[dict] = []
    if existing and isinstance(existing.decisions, list):
        combined_decisions.extend([d for d in existing.decisions if isinstance(d, dict)])
    combined_decisions.extend([d for d in trace_decisions if isinstance(d, dict)])
    seen = set()
    deduped: list[dict] = []
    for d in combined_decisions:
        key = json.dumps(d, sort_keys=True, default=str)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(d)

    runnable_dir = str(trace.get("runnable_dir") or "").strip()
    runnable_dir = str(Path(runnable_dir).resolve()) if runnable_dir else str(project_dir.resolve())

    state = ProjectManagerState(
        project_id=project_dir.name,
        created_at_unix=created_at,
        updated_at_unix=now,
        client_request=client_request,
        last_report_path=str(report_path.resolve()),
        build_root_dir=str(trace.get("build_root_dir") or str(project_dir)),
        runnable_dir=runnable_dir,
        parent_project_dir=parent_str,
        agents=trace_agents,
        decisions=deduped,
        trace=dict(trace),
        notes=existing.notes if existing else "",
    )
    save_manager_state(project_dir, state)
    upsert_registry(
        project_dir,
        state.project_id,
        runnable_dir=state.runnable_dir,
        client_request=state.client_request,
        last_report_path=state.last_report_path,
    )
    print(f"Project manager state saved to: {project_dir / 'project_manager.json'}")


def _bootstrap_manager_state_from_report(report_path: Path) -> Path | None:
    parsed = load_report(report_path)
    if not parsed:
        return None
    trace = parsed.get("trace", {})
    proj_dir = _project_dir_from_trace(trace)
    if proj_dir is None:
        return None
    _persist_project_manager_state(client_request=parsed.get("client_request", ""), trace=trace, report_path=report_path)
    return proj_dir


def _pick_project_dir() -> Path | None:
    projects = [p for p in list_registry_projects() if isinstance(p, dict)]
    projects = [p for p in projects if str(p.get("project_dir", "")).strip()]
    projects = [p for p in projects if Path(str(p.get("project_dir"))).exists()]
    if projects:
        query = input("Search projects (blank for recent): ").strip().lower()
        if query:
            projects = [
                p
                for p in projects
                if query in (str(p.get("client_request", "")) + " " + str(p.get("project_dir", ""))).lower()
            ]
        if not projects:
            print("No matching projects.")
            return None

        print("\nProjects:")
        for i, p in enumerate(projects[:20], start=1):
            req = str(p.get("client_request", "")).replace("\n", " ").strip()
            if len(req) > 70:
                req = req[:70] + "..."
            print(f"{i}) {p.get('project_id','')} | {req} | {p.get('project_dir','')}")

        sel = input("Choose a number: ").strip()
        if not sel.isdigit() or not (1 <= int(sel) <= min(20, len(projects))):
            print("Invalid selection.")
            return None
        chosen = projects[int(sel) - 1]
        return Path(str(chosen.get("project_dir"))).resolve()

    # Fallback: offer old run reports and bootstrap a manager state on selection.
    outputs = Path("outputs")
    runs = load_past_runs(outputs)
    if not runs:
        print("No projects found (no registry, no past run reports).")
        return None
    print("\nNo projects registry found yet. Selecting from past run reports:")
    for i, r in enumerate(runs[:20], start=1):
        short_req = (r.client_request or "").replace("\n", " ").strip()
        if len(short_req) > 70:
            short_req = short_req[:70] + "..."
        print(f"{i}) {r.run_status} | {short_req} | {r.runnable_dir or r.build_root_dir}")
    sel = input("Choose a number: ").strip()
    if not sel.isdigit() or not (1 <= int(sel) <= min(20, len(runs))):
        print("Invalid selection.")
        return None
    chosen = runs[int(sel) - 1]
    return _bootstrap_manager_state_from_report(Path(chosen.report_path))


def _pick_parent_project_dir() -> Path | None:
    projects = [p for p in list_registry_projects() if isinstance(p, dict)]
    projects = [p for p in projects if str(p.get("project_dir", "")).strip()]
    projects = [p for p in projects if Path(str(p.get("project_dir"))).exists()]
    if not projects:
        outputs = Path("outputs")
        runs = load_past_runs(outputs)
        if not runs:
            print("No projects found to fork from.")
            return None
        query = input("Search past projects (blank for recent): ").strip()
        matches = search_runs(runs, query, limit=15)
        if not matches:
            print("No matching runs found.")
            return None
        print("\nFork candidates:")
        for i, r in enumerate(matches, start=1):
            short_req = (r.client_request or "").replace("\n", " ").strip()
            if len(short_req) > 70:
                short_req = short_req[:70] + "..."
            print(f"{i}) {r.run_status} | {short_req} | {r.runnable_dir or r.build_root_dir}")
        sel = input("Choose a number to fork: ").strip()
        if not sel.isdigit() or not (1 <= int(sel) <= len(matches)):
            print("Invalid selection.")
            return None
        chosen = matches[int(sel) - 1]
        parent_dir = Path(chosen.runnable_dir or chosen.build_root_dir)
        if not parent_dir.exists():
            print(f"Chosen runnable dir not found: {parent_dir}")
            return None
        return parent_dir.resolve()

    query = input("Search projects to fork (blank for recent): ").strip().lower()
    if query:
        projects = [
            p
            for p in projects
            if query in (str(p.get("client_request", "")) + " " + str(p.get("project_dir", ""))).lower()
        ]
    if not projects:
        print("No matching projects.")
        return None
    print("\nFork candidates:")
    for i, p in enumerate(projects[:20], start=1):
        req = str(p.get("client_request", "")).replace("\n", " ").strip()
        if len(req) > 70:
            req = req[:70] + "..."
        runnable = str(p.get("runnable_dir", "")).strip() or str(p.get("project_dir", "")).strip()
        print(f"{i}) {p.get('project_id','')} | {req} | {runnable}")
    sel = input("Choose a number to fork: ").strip()
    if not sel.isdigit() or not (1 <= int(sel) <= min(20, len(projects))):
        print("Invalid selection.")
        return None
    chosen = projects[int(sel) - 1]
    runnable = str(chosen.get("runnable_dir", "")).strip() or str(chosen.get("project_dir", "")).strip()
    parent_dir = Path(runnable)
    if not parent_dir.exists():
        print(f"Chosen runnable dir not found: {parent_dir}")
        return None
    return parent_dir.resolve()


def _talk_project_menu(project_dir: Path) -> None:
    state = load_manager_state(project_dir)
    if state is None:
        # Attempt to bootstrap using the last report path recorded in the registry.
        candidates = [p for p in list_registry_projects() if str(p.get("project_dir", "")) == str(project_dir)]
        report_path = None
        if candidates:
            rp = str(candidates[0].get("last_report_path", "")).strip()
            if rp:
                report_path = Path(rp)
        if report_path and report_path.exists():
            _bootstrap_manager_state_from_report(report_path)
            state = load_manager_state(project_dir)

    if state is None:
        print(f"No project manager state found at: {project_dir / 'project_manager.json'}")
        return

    while True:
        print(f"\nProject: {state.project_id}")
        print(f"Project dir: {project_dir}")
        print(f"Runnable dir: {state.runnable_dir}")
        print("1) Talk to project manager (auto-fix)")
        print("2) Talk to a project agent")
        print("3) Show project info")
        choice = input("Choose [1/2/3] (or 'back'): ").strip().lower()
        if choice in {"back", "b", "0", "exit", "quit"}:
            return
        if choice == "1":
            _project_manager_chat(project_dir)
        elif choice == "2":
            _project_agent_chat(project_dir)
        elif choice == "3":
            _show_project_info(project_dir)
        else:
            print("Invalid choice.")


def _show_project_info(project_dir: Path) -> None:
    state = load_manager_state(project_dir)
    if state is None:
        print(f"No project manager state found at: {project_dir / 'project_manager.json'}")
        return
    print("\nProject info:")
    print(f"- project_id: {state.project_id}")
    print(f"- project_dir: {project_dir}")
    print(f"- runnable_dir: {state.runnable_dir}")
    if state.parent_project_dir:
        print(f"- parent_project_dir: {state.parent_project_dir}")
    if state.last_report_path:
        print(f"- last_report_path: {state.last_report_path}")


def _project_manager_chat(project_dir: Path) -> None:
    state = load_manager_state(project_dir)
    if state is None:
        print("Project manager state missing.")
        return
    trace = state.trace if isinstance(state.trace, dict) and state.trace else {}
    runnable_dir = Path(state.runnable_dir or trace.get("runnable_dir") or trace.get("build_root_dir") or project_dir)
    if not runnable_dir.exists():
        print(f"Runnable directory not found: {runnable_dir}")
        return

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=state.client_request,
        trace=trace,
        chat_logger=chat_logger,
    )
    orchestrator = ManagerRepairOrchestrator(llm=llm, hub=hub, chat_logger=chat_logger)

    agents = hub.list_agents()
    if not agents:
        print("No agents found in project trace.")
        return

    print(f"\nLoaded project manager: {state.project_id}")
    print("Available agents:")
    for agent in agents:
        print(f"- {agent.agent_id}: {agent.name} ({agent.role})")

    req_path = _pick_requirements_txt(prompt="Requirements .txt for context (optional, blank to skip): ")
    req_context = _read_text_limited(req_path) if req_path is not None else ""

    while True:
        issue = input("\nDescribe the flaw (or 'exit'): ").strip()
        if issue.lower() in {"exit", "quit"}:
            return
        if not issue:
            continue

        routed_issue = issue
        if req_context:
            routed_issue = f"Requirements Document:\n{req_context}\n\nUser issue:\n{issue}"

        run = orchestrator.run_repair(routed_issue, runnable_dir=runnable_dir)
        print("\n=== Manager Routing ===")
        print(run.notes)
        if isinstance(run.diagnostics, dict):
            summary = run.diagnostics.get("summary", [])
            if summary:
                print("\nDiagnostics:")
                for line in summary[:8]:
                    print(f"- {line}")

        if run.applied_files:
            print(f"\nApplied fix to {len(run.applied_files)} file(s):")
            for f in run.applied_files:
                print(f"- {f}")
        else:
            print("\nNo files were updated from manager-run fix.")
            if run.already_implemented:
                print("Reason: feature appears already implemented.")
            if run.noop_evidence:
                print("Evidence:")
                for e in run.noop_evidence[:8]:
                    print(f"- {e}")

        if run.conflicts:
            print("\nSkipped due to conflicts (not overwriting newer changes):")
            for f in run.conflicts:
                print(f"- {f}")

        _post_fix_validate(runnable_dir)

        # Persist decision history for this project manager.
        decision = {
            "step": "project_manager_chat",
            "decision": "repair",
            "created_at_unix": int(time.time()),
            "issue": issue,
            "routed_agents": run.routed_agents,
            "applied_files": run.applied_files,
            "conflicts": run.conflicts,
            "already_implemented": run.already_implemented,
            "diagnostics_summary": run.diagnostics.get("summary", []) if isinstance(run.diagnostics, dict) else [],
        }
        if isinstance(state.decisions, list):
            state.decisions.append(decision)
        save_manager_state(project_dir, state)
        upsert_registry(
            project_dir,
            state.project_id,
            runnable_dir=str(runnable_dir.resolve()),
            client_request=state.client_request,
            last_report_path=state.last_report_path,
        )


def _project_agent_chat(project_dir: Path) -> None:
    state = load_manager_state(project_dir)
    if state is None:
        print("Project manager state missing.")
        return
    trace = state.trace if isinstance(state.trace, dict) and state.trace else {}
    runnable_dir = Path(state.runnable_dir or trace.get("runnable_dir") or trace.get("build_root_dir") or project_dir)
    if not runnable_dir.exists():
        print(f"Runnable directory not found: {runnable_dir}")
        return

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=state.client_request,
        trace=trace,
        chat_logger=chat_logger,
    )
    agents = hub.list_agents()
    if not agents:
        print("No agents found in project trace.")
        return

    print(f"\nLoaded project: {state.project_id}")
    print("Available agents:")
    for agent in agents:
        print(f"- {agent.agent_id}: {agent.name} ({agent.role})")

    while True:
        selected = input("\nAgent ID (or 'exit'): ").strip()
        if selected.lower() in {"exit", "quit"}:
            return
        if not any(agent.agent_id == selected for agent in agents):
            print("Invalid agent id. Try again.")
            continue

        issue = input("Describe the flaw: ").strip()
        if not issue:
            print("Please enter a flaw description.")
            continue

        response = hub.reply(selected, issue, runnable_dir=runnable_dir if runnable_dir.exists() else None)
        print("\n=== Agent Response ===\n")
        print(response)

        action = input("\nType 'fix' to auto-apply agent fix, or press Enter to continue: ").strip().lower()
        if action != "fix":
            continue

        fix_payload = hub.propose_fix(selected, issue, runnable_dir=runnable_dir)
        count, files, conflicts = hub.apply_fix(runnable_dir, fix_payload)
        if count == 0:
            print("No files were updated from fix payload.")
            if conflicts:
                print("Conflicts detected (files changed since agent based its fix). Retry fix.")
            continue

        print(f"\nApplied fix to {count} file(s):")
        for f in files:
            print(f"- {f}")
        if conflicts:
            print("\nSkipped due to conflicts (not overwriting newer changes):")
            for f in conflicts:
                print(f"- {f}")
        _post_fix_validate(runnable_dir)

        decision = {
            "step": "project_agent_chat",
            "decision": "agent_fix",
            "created_at_unix": int(time.time()),
            "agent_id": selected,
            "issue": issue,
            "applied_files": files,
            "conflicts": conflicts,
        }
        if isinstance(state.decisions, list):
            state.decisions.append(decision)
        save_manager_state(project_dir, state)
        upsert_registry(
            project_dir,
            state.project_id,
            runnable_dir=str(runnable_dir.resolve()),
            client_request=state.client_request,
            last_report_path=state.last_report_path,
        )


def main() -> None:
    print("1) New build request")
    print("2) Fork from existing projects")
    print("3) Talk about particular project")
    mode = input("Choose mode [1/2/3]: ").strip() or "1"

    if mode == "2":
        fork_from_existing_projects()
        return
    if mode == "3":
        talk_about_project()
        return

    report_path = new_build_request()
    if report_path is None:
        return
    should_chat = input("Talk about this project now? [y/N]: ").strip().lower()
    if should_chat in {"y", "yes"}:
        parsed = load_report(report_path)
        if not parsed:
            print(f"Could not parse report: {report_path}")
            return
        proj_dir = _project_dir_from_trace(parsed["trace"])
        if proj_dir is None:
            print("Could not locate project directory from report.")
            return
        _talk_project_menu(proj_dir)


def manager_fix_with_report(report_path: Path) -> None:
    parsed = load_report(report_path)
    if not parsed:
        print(f"Could not parse report: {report_path}")
        return

    trace = parsed["trace"]
    runnable_dir = Path(trace.get("runnable_dir") or trace.get("build_root_dir") or ".")
    if not runnable_dir.exists():
        print(f"Runnable directory not found: {runnable_dir}")
        return

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=parsed["client_request"],
        trace=trace,
        chat_logger=chat_logger,
    )
    orchestrator = ManagerRepairOrchestrator(llm=llm, hub=hub, chat_logger=chat_logger)

    agents = hub.list_agents()
    if not agents:
        print("No agents found in report trace.")
        return

    print(f"\nLoaded report: {report_path}")
    print(f"Runnable directory: {runnable_dir}")
    print("Available agents:")
    for agent in agents:
        print(f"- {agent.agent_id}: {agent.name} ({agent.role})")

    req_path = _pick_requirements_txt(prompt="Requirements .txt for context (optional, blank to skip): ")
    req_context = _read_text_limited(req_path) if req_path is not None else ""

    while True:
        issue = input("\nDescribe the flaw (or 'exit'): ").strip()
        if issue.lower() in {"exit", "quit"}:
            return
        if not issue:
            continue

        routed_issue = issue
        if req_context:
            routed_issue = f"Requirements Document:\n{req_context}\n\nUser issue:\n{issue}"

        run = orchestrator.run_repair(routed_issue, runnable_dir=runnable_dir)
        print("\n=== Manager Routing ===")
        print(run.notes)
        if isinstance(run.diagnostics, dict):
            summary = run.diagnostics.get("summary", [])
            if summary:
                print("\nDiagnostics:")
                for line in summary[:8]:
                    print(f"- {line}")

        if run.applied_files:
            print(f"\nApplied fix to {len(run.applied_files)} file(s):")
            for f in run.applied_files:
                print(f"- {f}")
        else:
            print("\nNo files were updated from manager-run fix.")
            if run.already_implemented:
                print("Reason: feature appears already implemented.")
            if run.noop_evidence:
                print("Evidence:")
                for e in run.noop_evidence[:8]:
                    print(f"- {e}")

        if run.conflicts:
            print("\nSkipped due to conflicts (not overwriting newer changes):")
            for f in run.conflicts:
                print(f"- {f}")

        _post_fix_validate(runnable_dir)


def new_build_request() -> Path | None:
    req_path = _pick_requirements_txt()
    if req_path is not None:
        req_text = _read_text_limited(req_path)
        client_request = f"Requirements Document ({req_path}):\n{req_text}".strip()
    else:
        client_request = input("Client Request: ").strip()
    if not client_request:
        print("Please enter a non-empty request.")
        return None
    return run_once(client_request)


def fork_from_existing_projects() -> None:
    parent_dir = _pick_parent_project_dir()
    if parent_dir is None:
        return

    req_path = _pick_requirements_txt(prompt="Requirements .txt for new fork request (optional, blank to skip): ")
    if req_path is not None:
        req_text = _read_text_limited(req_path)
        new_request = f"Requirements Document ({req_path}):\n{req_text}".strip()
    else:
        new_request = input("New Client Request (applied to fork): ").strip()
    if not new_request:
        print("Please enter a non-empty request.")
        return

    forked = fork_project(
        parent_runnable_dir=parent_dir,
        outputs_generated_projects_dir=Path("outputs") / "generated_projects",
        name_hint=new_request,
    )
    print(f"Fork created at: {forked.fork_dir}")

    report_path = run_once(new_request, build_root_dir=str(forked.fork_dir), base_project_dir=str(forked.parent_dir))
    parsed = load_report(report_path)
    if not parsed:
        return
    proj_dir = _project_dir_from_trace(parsed["trace"])
    if proj_dir is None:
        return
    should_chat = input("Talk about the forked project now? [y/N]: ").strip().lower()
    if should_chat in {"y", "yes"}:
        _talk_project_menu(proj_dir)


def talk_about_project() -> None:
    proj_dir = _pick_project_dir()
    if proj_dir is None:
        return
    _talk_project_menu(proj_dir)


def chat_with_report(report_path: Path) -> None:
    parsed = load_report(report_path)
    if not parsed:
        print(f"Could not parse report: {report_path}")
        return

    llm = GeminiClient()
    hub = AgentConversationHub(
        llm=llm,
        client_request=parsed["client_request"],
        trace=parsed["trace"],
    )

    agents = hub.list_agents()
    if not agents:
        print("No agents found in report trace.")
        return

    print(f"\nLoaded report: {report_path}")
    print("Available agents:")
    for agent in agents:
        print(f"- {agent.agent_id}: {agent.name} ({agent.role})")

    while True:
        selected = input("\nAgent ID (or 'exit'): ").strip()
        if selected.lower() in {"exit", "quit"}:
            return
        if not any(agent.agent_id == selected for agent in agents):
            print("Invalid agent id. Try again.")
            continue

        issue = input("Describe the flaw: ").strip()
        if not issue:
            print("Please enter a flaw description.")
            continue

        runnable_dir = Path(parsed["trace"].get("runnable_dir") or parsed["trace"].get("build_root_dir") or ".")
        response = hub.reply(selected, issue, runnable_dir=runnable_dir if runnable_dir.exists() else None)
        print("\n=== Agent Response ===\n")
        print(response)

        action = input("\nType 'fix' to auto-apply agent fix, or press Enter to continue: ").strip().lower()
        if action == "fix":
            if not runnable_dir.exists():
                print(f"Runnable directory not found: {runnable_dir}")
                continue

            fix_payload = hub.propose_fix(selected, issue, runnable_dir=runnable_dir)
            count, files, conflicts = hub.apply_fix(runnable_dir, fix_payload)
            if count == 0:
                print("No files were updated from fix payload.")
                if conflicts:
                    print("Conflicts detected (files changed since agent based its fix). Retry fix.")
                continue

            print(f"\nApplied fix to {count} file(s):")
            for f in files:
                print(f"- {f}")
            if conflicts:
                print("\nSkipped due to conflicts (not overwriting newer changes):")
                for f in conflicts:
                    print(f"- {f}")
            _post_fix_validate(runnable_dir)


def _post_fix_validate(runnable_dir: Path) -> None:
    node_validation = _validate_node_projects(runnable_dir)
    if node_validation is not None:
        print(f"\nPost-fix node validation status: {node_validation.get('status', 'unknown')}")
        message = str(node_validation.get("message", "")).strip()
        if message:
            print(message)
        for target in node_validation.get("targets", []):
            rel = target.get("relative_dir", ".")
            status = target.get("status", "unknown")
            print(f"\n[{rel}] {status}")
            output = str(target.get("output", "")).strip()
            if output:
                for line in output.splitlines()[-40:]:
                    print(line)
        return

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
            print(f"\nPost-fix python compile status: {check.returncode}")
            if check.stdout.strip():
                print(check.stdout.strip())
            if check.stderr.strip():
                print(check.stderr.strip())
        except Exception as exc:
            print(f"Post-fix python validation failed: {exc}")


def _resolve_npm_command() -> str | None:
    # Windows usually exposes npm as npm.cmd
    return shutil.which("npm") or shutil.which("npm.cmd")


def _read_package_scripts(package_json: Path) -> dict[str, str]:
    try:
        data = json.loads(package_json.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return {}
    scripts = data.get("scripts", {})
    return scripts if isinstance(scripts, dict) else {}


def _discover_node_projects(project_root: Path) -> list[dict]:
    candidates = [project_root]
    try:
        candidates.extend(
            [
                p
                for p in project_root.iterdir()
                if p.is_dir() and p.name not in {"node_modules", ".git", "dist", "build", "__pycache__"}
            ]
        )
    except FileNotFoundError:
        return []

    projects: list[dict] = []
    seen: set[str] = set()
    for directory in candidates:
        package_json = directory / "package.json"
        if not package_json.exists():
            continue
        resolved = str(directory.resolve())
        if resolved in seen:
            continue
        seen.add(resolved)
        rel = "."
        try:
            rel = str(directory.resolve().relative_to(project_root.resolve())).replace("\\", "/") or "."
        except Exception:
            rel = str(directory)
        projects.append(
            {
                "dir": directory,
                "relative_dir": rel,
                "scripts": _read_package_scripts(package_json),
            }
        )
    return projects


def _validate_node_projects(project_root: Path) -> dict | None:
    projects = _discover_node_projects(project_root)
    if not projects:
        return None

    npm_cmd = _resolve_npm_command()
    if npm_cmd is None:
        return {
            "kind": "node",
            "status": "skipped",
            "message": "npm was not found in PATH.",
            "targets": [],
        }

    build_targets = [p for p in projects if "build" in p["scripts"]]
    targets = build_targets or projects
    results: list[dict] = []
    overall_status = "ok"

    for project in targets:
        rel = project["relative_dir"]
        project_dir = project["dir"]
        scripts = project["scripts"]

        try:
            install = subprocess.run(
                [npm_cmd, "install"],
                cwd=project_dir,
                capture_output=True,
                text=True,
                timeout=240000,
                check=False,
            )
        except Exception as exc:
            results.append(
                {
                    "relative_dir": rel,
                    "status": "error",
                    "output": str(exc),
                }
            )
            overall_status = "failed"
            continue

        output_parts = ["=== npm install ===", install.stdout or "", install.stderr or ""]
        if install.returncode != 0:
            results.append(
                {
                    "relative_dir": rel,
                    "status": f"install_failed_{install.returncode}",
                    "output": "\n".join(output_parts).strip(),
                }
            )
            overall_status = "failed"
            continue

        if "build" in scripts:
            build = subprocess.run(
                [npm_cmd, "run", "build"],
                cwd=project_dir,
                capture_output=True,
                text=True,
                timeout=240000,
                check=False,
            )
            output_parts.extend(["", "=== npm run build ===", build.stdout or "", build.stderr or ""])
            status = "ok" if build.returncode == 0 else f"build_failed_{build.returncode}"
            if build.returncode != 0:
                overall_status = "failed"
            results.append(
                {
                    "relative_dir": rel,
                    "status": status,
                    "output": "\n".join(output_parts).strip(),
                }
            )
        else:
            available = ", ".join(sorted(scripts.keys())) if scripts else "none"
            results.append(
                {
                    "relative_dir": rel,
                    "status": "no_build_script",
                    "output": f"{chr(10).join(output_parts).strip()}\n\nAvailable scripts: {available}".strip(),
                }
            )

    message = ""
    if not build_targets:
        message = "No build script found. Validation reported available scripts for detected Node projects."

    return {
        "kind": "node",
        "status": overall_status if build_targets else ("failed" if overall_status == "failed" else "partial"),
        "message": message,
        "targets": results,
    }


def _pick_requirements_txt(prompt: str = "Requirements .txt path (blank to browse/skip): ") -> Optional[Path]:
    raw = input(prompt).strip().strip('"').strip("'")
    if raw:
        p = Path(raw)
        if p.exists() and p.is_file() and p.suffix.lower() == ".txt":
            return p
        print("Not a valid .txt file path.")
        return None

    browse = input("Browse for a .txt file? [y/N]: ").strip().lower()
    if browse not in {"y", "yes"}:
        return None

    base = input("Start directory (blank for current): ").strip().strip('"').strip("'") or "."
    base_dir = Path(base)
    if not base_dir.exists() or not base_dir.is_dir():
        print("Invalid directory.")
        return None

    candidates = _list_txt_files(base_dir, limit=30)
    if not candidates:
        print("No .txt files found.")
        return None

    print("\nFound .txt files:")
    for i, p in enumerate(candidates, start=1):
        try:
            shown = str(p.relative_to(base_dir))
        except Exception:
            shown = str(p)
        print(f"{i}) {shown}")

    sel = input("Choose a number (blank to cancel): ").strip()
    if not sel:
        return None
    if not sel.isdigit() or not (1 <= int(sel) <= len(candidates)):
        print("Invalid selection.")
        return None
    return candidates[int(sel) - 1]


def _list_txt_files(base_dir: Path, limit: int = 30) -> list[Path]:
    files = [p for p in base_dir.rglob("*.txt") if p.is_file()]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[:limit]


def _read_text_limited(path: Path, max_chars: int = 12000) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    if len(text) <= max_chars:
        return text.strip()
    head = text[: max_chars - 300]
    tail = text[-200:]
    return (head + "\n\n[...truncated...]\n\n" + tail).strip()


def _autofix_react_build_issues(runnable_dir: Path, output: str) -> bool:
    fixed = False
    fixed = _fix_jsx_in_js_extension(runnable_dir, output) or fixed
    fixed = _fix_missing_import_files(runnable_dir, output) or fixed
    return fixed


def _fix_jsx_in_js_extension(runnable_dir: Path, output: str) -> bool:
    if ".jsx or .tsx extension" not in output and "invalid JS syntax" not in output:
        return False

    changed = False
    # Example: file: C:/.../src/components/AddTaskForm.js:23:15
    paths = re.findall(r"file:\s+([^\r\n]+?\.js):\d+:\d+", output)
    for p in paths:
        js_path = Path(p)
        if not js_path.is_absolute():
            js_path = (runnable_dir / p).resolve()
        if not js_path.exists():
            continue
        try:
            js_path.relative_to(runnable_dir.resolve())
        except ValueError:
            continue
        text = js_path.read_text(encoding="utf-8", errors="ignore")
        if not _looks_like_jsx(text):
            continue
        jsx_path = js_path.with_suffix(".jsx")
        if jsx_path.exists():
            js_path.unlink(missing_ok=True)
            changed = True
            continue
        js_path.rename(jsx_path)
        _rewrite_imports_extension(runnable_dir, js_path, jsx_path)
        changed = True

    # Also remove duplicate .js if same-stem .jsx exists and .js contains JSX.
    for js_file in runnable_dir.rglob("*.js"):
        jsx_pair = js_file.with_suffix(".jsx")
        if jsx_pair.exists():
            text = js_file.read_text(encoding="utf-8", errors="ignore")
            if _looks_like_jsx(text):
                js_file.unlink(missing_ok=True)
                changed = True
    return changed


def _looks_like_jsx(text: str) -> bool:
    return bool(re.search(r"<[A-Za-z][^>]*>|</[A-Za-z]+>", text))


def _rewrite_imports_extension(runnable_dir: Path, old_js: Path, new_jsx: Path) -> None:
    old_no_ext = old_js.with_suffix("")
    new_rel_no_ext = new_jsx.with_suffix("")
    for src in list(runnable_dir.rglob("*.js")) + list(runnable_dir.rglob("*.jsx")) + list(runnable_dir.rglob("*.ts")) + list(runnable_dir.rglob("*.tsx")):
        text = src.read_text(encoding="utf-8", errors="ignore")
        rel_to_old = _relative_import(src.parent, old_no_ext)
        if not rel_to_old:
            continue
        # replace explicit .js imports
        new_text = text.replace(rel_to_old + ".js", rel_to_old + ".jsx")
        if new_text != text:
            src.write_text(new_text, encoding="utf-8")


def _relative_import(from_dir: Path, to_path_no_ext: Path) -> str:
    try:
        rel = to_path_no_ext.relative_to(from_dir)
        rel_str = str(rel).replace("\\", "/")
    except ValueError:
        rel_str = str(Path(os.path.relpath(to_path_no_ext, from_dir))).replace("\\", "/")
    if not rel_str.startswith("."):
        rel_str = "./" + rel_str
    return rel_str


def _fix_missing_import_files(runnable_dir: Path, output: str) -> bool:
    changed = False
    # Example: Could not resolve "./TodoList.css" from "src/components/TodoList.jsx"
    misses = re.findall(r'Could not resolve "([^"]+)" from "([^"]+)"', output)
    for imp, src in misses:
        target = _resolve_import_target(runnable_dir, imp, src)
        if target is None or target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(_placeholder_for_suffix(target.suffix.lower()), encoding="utf-8")
        changed = True
    return changed


def _resolve_import_target(runnable_dir: Path, import_path: str, source_path: str) -> Path | None:
    if import_path.startswith("/"):
        return runnable_dir / "public" / import_path.lstrip("/")
    if import_path.startswith("."):
        src = Path(source_path)
        if not src.is_absolute():
            src = (runnable_dir / source_path).resolve()
        return (src.parent / import_path).resolve()
    return None


def _placeholder_for_suffix(suffix: str) -> str:
    if suffix == ".css":
        return "/* auto-generated placeholder */\n"
    if suffix == ".svg":
        return (
            "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"120\" height=\"120\" viewBox=\"0 0 120 120\">"
            "<rect width=\"120\" height=\"120\" fill=\"#f3f4f6\"/>"
            "<text x=\"10\" y=\"64\" fill=\"#6b7280\" font-size=\"12\">placeholder</text>"
            "</svg>\n"
        )
    if suffix in {".js", ".jsx", ".ts", ".tsx"}:
        return "// auto-generated placeholder\nexport default {};\n"
    return ""


if __name__ == "__main__":
    main()
