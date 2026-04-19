from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class PastRun:
    report_path: str
    client_request: str
    build_root_dir: str
    runnable_dir: str
    run_status: str


def load_past_runs(outputs_dir: Path) -> List[PastRun]:
    runs: List[PastRun] = []
    for report in sorted(outputs_dir.glob("run_report_*.txt"), key=lambda p: p.stat().st_mtime, reverse=True):
        parsed = _parse_report(report)
        if not parsed:
            continue
        runs.append(
            PastRun(
                report_path=str(report),
                client_request=parsed.get("client_request", ""),
                build_root_dir=parsed.get("trace", {}).get("build_root_dir", "") or "",
                runnable_dir=parsed.get("trace", {}).get("runnable_dir", "") or "",
                run_status=parsed.get("trace", {}).get("run_status", "") or "",
            )
        )
    return runs


def search_runs(runs: List[PastRun], query: str, limit: int = 15) -> List[PastRun]:
    q = (query or "").strip().lower()
    if not q:
        return runs[:limit]
    out: List[PastRun] = []
    for r in runs:
        hay = f"{r.client_request} {r.runnable_dir} {r.run_status}".lower()
        if q in hay:
            out.append(r)
        if len(out) >= limit:
            break
    return out


def _parse_report(report_path: Path) -> Optional[Dict]:
    text = report_path.read_text(encoding="utf-8", errors="ignore")
    marker = "=== Execution Trace (JSON) ==="
    idx = text.find(marker)
    if idx == -1:
        return None
    json_text = text[idx + len(marker) :].strip()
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

