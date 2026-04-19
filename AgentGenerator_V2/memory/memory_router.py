from __future__ import annotations

from pathlib import Path
from typing import Dict, Iterable, List, Optional, Protocol

from memory.rag_memory import RagMemory

try:
    from memory.vector_memory import VectorMemory

    HAS_VECTOR = True
except Exception:
    VectorMemory = None  # type: ignore
    HAS_VECTOR = False


class MemoryBackend(Protocol):
    def add(
        self,
        *,
        project_dir: str,
        kind: str,
        text: str,
        tags: Optional[List[str]] = None,
        meta: Optional[Dict[str, str]] = None,
    ):
        ...

    def query_multi(
        self,
        *,
        project_dirs: List[str],
        query_text: str,
        k: int = 5,
        kinds: Optional[Iterable[str]] = None,
    ):
        ...


class MemoryRouter:
    """
    Prefer vector memory when enabled and available; otherwise fallback to RagMemory.
    """

    def __init__(self) -> None:
        self.fallback = RagMemory()
        self.vector = None

        enabled = (Path("outputs") / ".use_vector_memory").exists() or (
            str(__import__("os").getenv("USE_VECTOR_MEMORY", "false")).lower() in {"1", "true", "yes"}
        )
        if enabled and HAS_VECTOR:
            try:
                self.vector = VectorMemory()
            except Exception:
                self.vector = None

    def add(self, *, project_dir: str, kind: str, text: str, tags=None, meta=None):
        if self.vector is not None:
            try:
                return self.vector.add(project_dir=project_dir, kind=kind, text=text, tags=tags, meta=meta)
            except Exception:
                pass
        return self.fallback.add(project_dir=project_dir, kind=kind, text=text, tags=tags, meta=meta)

    def query_multi(self, *, project_dirs: List[str], query_text: str, k: int = 5, kinds=None):
        if self.vector is not None:
            try:
                return self.vector.query_multi(project_dirs=project_dirs, query_text=query_text, k=k, kinds=kinds)
            except Exception:
                pass
        return self.fallback.query_multi(project_dirs=project_dirs, query_text=query_text, k=k, kinds=kinds)

