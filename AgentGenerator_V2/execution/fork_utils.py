from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional


@dataclass
class ForkResult:
    fork_dir: Path
    parent_dir: Path


def fork_project(
    *,
    parent_runnable_dir: Path,
    outputs_generated_projects_dir: Path,
    name_hint: str,
) -> ForkResult:
    parent = parent_runnable_dir.resolve()
    if not parent.exists():
        raise FileNotFoundError(f"Parent runnable dir not found: {parent}")

    outputs_generated_projects_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    slug = _slugify(name_hint)[:48] or "forked-project"
    target = (outputs_generated_projects_dir / f"{slug}_{ts}").resolve()

    ignore = shutil.ignore_patterns(
        "node_modules",
        "dist",
        ".vite",
        ".next",
        "build",
        "__pycache__",
        "*.pyc",
        ".pytest_cache",
        ".mypy_cache",
    )
    shutil.copytree(parent, target, ignore=ignore, dirs_exist_ok=False)

    meta_path = target / ".agentgen_meta.json"
    meta_path.write_text(
        json.dumps(
            {
                "parent_project_dir": str(parent),
                "forked_at": ts,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    return ForkResult(fork_dir=target, parent_dir=parent)


def load_parent_project_dir(project_dir: Path) -> Optional[Path]:
    meta = project_dir / ".agentgen_meta.json"
    if not meta.exists():
        return None
    try:
        data = json.loads(meta.read_text(encoding="utf-8", errors="ignore"))
    except json.JSONDecodeError:
        return None
    parent = str(data.get("parent_project_dir", "")).strip()
    return Path(parent) if parent else None


def _slugify(text: str) -> str:
    out = []
    for ch in (text or "").strip().lower():
        if ch.isalnum():
            out.append(ch)
        else:
            if not out or out[-1] != "-":
                out.append("-")
    slug = "".join(out).strip("-")
    return slug or "project"

