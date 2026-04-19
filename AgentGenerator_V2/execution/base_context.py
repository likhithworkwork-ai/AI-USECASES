from __future__ import annotations

from pathlib import Path
from typing import List


def build_base_context(project_dir: Path, max_files: int = 8, max_chars_per_file: int = 2200) -> str:
    """
    Create a compact, deterministic snapshot of an existing project to ground agents.
    Avoids dumping full repositories into prompts.
    """
    root = project_dir.resolve()
    parts: List[str] = []

    paths = _select_key_files(root)[:max_files]
    for p in paths:
        if not p.exists() or not p.is_file():
            continue
        rel = str(p.relative_to(root)).replace("\\", "/")
        text = p.read_text(encoding="utf-8", errors="ignore")
        if len(text) > max_chars_per_file:
            text = text[: max_chars_per_file - 200] + "\n/* ...truncated... */\n" + text[-180:]
        parts.append(f"FILE: {rel}\n{text}\n")

    return "\n".join(parts).strip() or "No base context available."


def _select_key_files(root: Path) -> List[Path]:
    # Prefer common entrypoints across stacks.
    preferred = [
        root / "package.json",
        root / "vite.config.js",
        root / "index.html",
        root / "src" / "main.jsx",
        root / "src" / "main.tsx",
        root / "src" / "App.jsx",
        root / "src" / "App.tsx",
        root / "src" / "App.css",
        root / "README.md",
        root / "main.py",
        root / "app.py",
    ]
    out = [p for p in preferred if p.exists()]
    return out

