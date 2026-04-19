from __future__ import annotations

import json
from pathlib import Path

from memory.rag_memory import RagMemory
from memory.vector_memory import VectorMemory


def migrate(jsonl_path: Path, vector_dir: Path) -> int:
    if not jsonl_path.exists():
        return 0
    vm = VectorMemory(persist_dir=vector_dir)
    count = 0
    with jsonl_path.open("r", encoding="utf-8", errors="ignore") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                raw = json.loads(line)
            except json.JSONDecodeError:
                continue
            project_dir = str(raw.get("project_dir", "")).strip()
            kind = str(raw.get("kind", "")).strip() or "note"
            text = str(raw.get("text", "")).strip()
            tags = list(raw.get("tags", []) or [])
            meta = dict(raw.get("meta", {}) or {})
            if not project_dir or not text:
                continue
            vm.add(project_dir=project_dir, kind=kind, text=text, tags=tags, meta=meta)
            count += 1
    return count


if __name__ == "__main__":
    jsonl = Path("outputs/memory.jsonl")
    vector = Path("outputs/vector_memory")
    n = migrate(jsonl, vector)
    print(f"Migrated {n} entries.")

