from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional


@dataclass
class MemoryEntry:
    entry_id: str
    created_at_unix: int
    project_dir: str
    kind: str
    text: str
    tags: List[str]
    meta: Dict[str, str]


class RagMemory:
    """
    Lightweight RAG-style memory:
    - Persists entries to a JSONL file.
    - Retrieves by simple token overlap + small recency bonus.

    This avoids external embedding dependencies while still giving "memory" behavior.
    """

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = path or Path(os.getenv("RAG_MEMORY_PATH", "outputs/memory.jsonl"))
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def add(
        self,
        *,
        project_dir: str,
        kind: str,
        text: str,
        tags: Optional[List[str]] = None,
        meta: Optional[Dict[str, str]] = None,
    ) -> MemoryEntry:
        now = int(time.time())
        entry = MemoryEntry(
            entry_id=f"mem_{now}_{abs(hash((project_dir, kind, text))) % 10_000_000}",
            created_at_unix=now,
            project_dir=str(project_dir),
            kind=kind,
            text=text.strip(),
            tags=tags or [],
            meta=meta or {},
        )
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(entry), ensure_ascii=False) + "\n")
        return entry

    def query(
        self,
        *,
        project_dir: str,
        query_text: str,
        k: int = 5,
        kinds: Optional[Iterable[str]] = None,
    ) -> List[MemoryEntry]:
        return self.query_multi(project_dirs=[project_dir], query_text=query_text, k=k, kinds=kinds)

    def query_multi(
        self,
        *,
        project_dirs: List[str],
        query_text: str,
        k: int = 5,
        kinds: Optional[Iterable[str]] = None,
    ) -> List[MemoryEntry]:
        dirs = [str(d) for d in project_dirs if str(d).strip()]
        if not dirs:
            return []

        if len(dirs) == 1:
            entries = self._load(project_dir=dirs[0], kinds=set(kinds) if kinds else None)
        else:
            merged: List[MemoryEntry] = []
            for d in dirs:
                merged.extend(self._load(project_dir=str(d), kinds=set(kinds) if kinds else None))
            entries = merged
        if not entries:
            return []

        q_tokens = self._tokens(query_text)
        if not q_tokens:
            # Fall back to newest entries.
            return sorted(entries, key=lambda e: e.created_at_unix, reverse=True)[:k]

        scored = []
        now = int(time.time())
        for e in entries:
            e_tokens = self._tokens(e.text + " " + " ".join(e.tags) + " " + json.dumps(e.meta))
            overlap = len(q_tokens.intersection(e_tokens))
            age_days = max(0.0, (now - e.created_at_unix) / 86400.0)
            recency_bonus = 1.0 / (1.0 + age_days)
            score = overlap + 0.15 * recency_bonus
            if score > 0:
                scored.append((score, e))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [e for _, e in scored[:k]]

    def _load(self, *, project_dir: str, kinds: Optional[set[str]]) -> List[MemoryEntry]:
        if not self.path.exists():
            return []
        out: List[MemoryEntry] = []
        with self.path.open("r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    raw = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if str(raw.get("project_dir", "")) != project_dir:
                    continue
                if kinds and str(raw.get("kind", "")) not in kinds:
                    continue
                out.append(
                    MemoryEntry(
                        entry_id=str(raw.get("entry_id", "")),
                        created_at_unix=int(raw.get("created_at_unix", 0)),
                        project_dir=str(raw.get("project_dir", "")),
                        kind=str(raw.get("kind", "")),
                        text=str(raw.get("text", "")),
                        tags=list(raw.get("tags", []) or []),
                        meta=dict(raw.get("meta", {}) or {}),
                    )
                )
        return out

    @staticmethod
    def _tokens(text: str) -> set[str]:
        # Keep it cheap and deterministic.
        words = re.findall(r"[a-z0-9_]+", (text or "").lower())
        return set(w for w in words if len(w) >= 3)
