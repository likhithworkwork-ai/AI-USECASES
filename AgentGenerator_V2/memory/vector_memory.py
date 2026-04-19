from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import chromadb
from dotenv import load_dotenv

try:
    # New SDK (preferred)
    from google import genai as genai_new  # type: ignore
except Exception:  # pragma: no cover
    genai_new = None


def _load_project_env() -> None:
    # Be robust to where the script is executed from.
    root = Path(__file__).resolve().parents[1]
    env_path = root / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path)
    else:
        load_dotenv()


@dataclass
class MemoryHit:
    kind: str
    created_at_unix: int
    tags: List[str]
    text: str
    score: float
    project_dir: str


class GenaiEmbedder:
    def __init__(self) -> None:
        _load_project_env()
        if genai_new is None:
            raise RuntimeError("google.genai is not available.")
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set (check AgentGenerator_V2/.env).")
        self._client = genai_new.Client(api_key=api_key)

        # You can force a specific one via GEMINI_EMBEDDING_MODEL.
        forced = os.getenv("GEMINI_EMBEDDING_MODEL", "").strip()
        discovered = self._discover_embedding_models()

        candidates: List[str] = []
        if forced:
            candidates.extend(self._normalize_forced_model(forced))

        # Prefer discovered models that explicitly support embedContent.
        candidates.extend([m for m in discovered if m not in candidates])

        if not candidates:
            raise RuntimeError(
                "No embedding models available for embedContent. "
                "Run models.list() and set GEMINI_EMBEDDING_MODEL, or use VECTOR_EMBEDDER=hash."
            )

        self._model_candidates = candidates
        self.model = candidates[0]

    def embed(self, texts: List[str]) -> List[List[float]]:
        vectors: List[List[float]] = []
        for t in texts:
            last_err: Exception | None = None
            for cand in self._model_candidates:
                if not cand:
                    continue
                try:
                    resp = self._client.models.embed_content(model=cand, contents=t)
                except Exception as e:
                    last_err = e
                    msg = str(e).lower()
                    if "not found" in msg or "not supported" in msg or "statuscode.not_found" in msg:
                        continue
                    raise

                vec = None
                # google.genai EmbedContentResponse typically exposes `embeddings=[ContentEmbedding(values=[...])]`
                if hasattr(resp, "embeddings"):
                    embs = getattr(resp, "embeddings") or []
                    if embs and hasattr(embs[0], "values"):
                        vec = getattr(embs[0], "values")
                if vec is None:
                    vec = getattr(resp, "embedding", None)
                if vec is None and isinstance(resp, dict):
                    # Best-effort for dict-like responses.
                    if "embeddings" in resp and resp["embeddings"]:
                        first = resp["embeddings"][0]
                        if isinstance(first, dict) and "values" in first:
                            vec = first["values"]
                    vec = vec or resp.get("embedding")
                if vec is None:
                    last_err = RuntimeError("Embedding response missing vector.")
                    continue
                # Lock onto the first working model for subsequent calls.
                self.model = cand
                vectors.append(list(vec))
                break
            else:
                raise RuntimeError(f"Failed to embed content with all model candidates: {self._model_candidates}") from last_err
        return vectors

    def _discover_embedding_models(self) -> List[str]:
        models = list(self._client.models.list())
        out: List[str] = []
        for m in models:
            name = getattr(m, "name", "") or ""
            actions = getattr(m, "supported_actions", []) or []
            if "embedContent" not in actions:
                continue
            if "embedding" not in name.lower():
                continue
            out.append(str(name))
        return out

    @staticmethod
    def _normalize_forced_model(forced: str) -> List[str]:
        f = forced.strip()
        out = []
        if f:
            out.append(f)
            if not f.startswith("models/"):
                out.append(f"models/{f}")
        # Dedupe preserve order.
        seen = set()
        deduped = []
        for x in out:
            if x not in seen:
                deduped.append(x)
                seen.add(x)
        return deduped


class HashEmbedder:
    """
    Offline deterministic embedder (no network/API required).
    Not as semantically strong as true embeddings, but enables end-to-end vector RAG.
    """

    def __init__(self, dim: int = 256) -> None:
        self.dim = dim

    def embed(self, texts: List[str]) -> List[List[float]]:
        out: List[List[float]] = []
        for t in texts:
            vec = [0.0] * self.dim
            for tok in _simple_tokens(t):
                h = int(hashlib.sha256(tok.encode("utf-8", errors="ignore")).hexdigest()[:8], 16)
                idx = h % self.dim
                sign = 1.0 if (h & 1) == 0 else -1.0
                vec[idx] += sign
            # L2 normalize
            norm = sum(v * v for v in vec) ** 0.5
            if norm > 0:
                vec = [v / norm for v in vec]
            out.append(vec)
        return out


class VectorMemory:
    """
    Persistent embedding-based RAG memory backed by ChromaDB.
    Keyed by project_dir. Each entry is stored as a single document with metadata.
    """

    def __init__(self, persist_dir: Optional[Path] = None) -> None:
        self.persist_dir = persist_dir or Path(os.getenv("VECTOR_MEMORY_DIR", "outputs/vector_memory"))
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.client = chromadb.PersistentClient(path=str(self.persist_dir))
        self.collection = self.client.get_or_create_collection(name="agentgen_memory")
        self.embedder = self._select_embedder()

    def add(
        self,
        *,
        project_dir: str,
        kind: str,
        text: str,
        tags: Optional[List[str]] = None,
        meta: Optional[Dict[str, str]] = None,
    ) -> str:
        now = int(time.time())
        payload = {
            "project_dir": str(project_dir),
            "kind": kind,
            "created_at_unix": now,
            "tags": tags or [],
            "meta": meta or {},
            "text": text.strip(),
        }
        doc = json.dumps(payload, ensure_ascii=False)
        entry_id = self._stable_id(payload)
        vec = self.embedder.embed([self._embed_text(payload)])[0]

        self.collection.upsert(
            ids=[entry_id],
            documents=[doc],
            embeddings=[vec],
            metadatas=[
                {
                    "project_dir": str(project_dir),
                    "kind": kind,
                    "created_at_unix": now,
                    "tags": ",".join(tags or []),
                }
            ],
        )
        return entry_id

    def query_multi(
        self,
        *,
        project_dirs: List[str],
        query_text: str,
        k: int = 5,
        kinds: Optional[Iterable[str]] = None,
    ) -> List[MemoryHit]:
        dirs = [str(d) for d in project_dirs if str(d).strip()]
        if not dirs:
            return []

        where: Dict[str, object] = {"project_dir": {"$in": dirs}}
        if kinds:
            where["kind"] = {"$in": [str(x) for x in kinds]}

        vec = self.embedder.embed([query_text])[0]
        res = self.collection.query(
            query_embeddings=[vec],
            n_results=max(1, k),
            where=where,
            include=["documents", "distances", "metadatas"],
        )
        docs = (res.get("documents") or [[]])[0]
        dists = (res.get("distances") or [[]])[0]

        hits: List[MemoryHit] = []
        for doc, dist in zip(docs, dists):
            try:
                payload = json.loads(doc)
            except Exception:
                continue
            hits.append(
                MemoryHit(
                    kind=str(payload.get("kind", "")),
                    created_at_unix=int(payload.get("created_at_unix", 0)),
                    tags=list(payload.get("tags", []) or []),
                    text=str(payload.get("text", "")),
                    score=float(dist),
                    project_dir=str(payload.get("project_dir", "")),
                )
            )
        return hits

    @staticmethod
    def _embed_text(payload: Dict[str, object]) -> str:
        tags = payload.get("tags", [])
        return (
            f"kind={payload.get('kind','')}\n"
            f"project_dir={payload.get('project_dir','')}\n"
            f"tags={tags}\n"
            f"text={payload.get('text','')}\n"
        )

    @staticmethod
    def _stable_id(payload: Dict[str, object]) -> str:
        raw = f"{payload.get('project_dir')}|{payload.get('kind')}|{payload.get('text')}"
        return "vm_" + hashlib.sha256(raw.encode("utf-8", errors="ignore")).hexdigest()[:24]

    @staticmethod
    def _select_embedder():
        forced = os.getenv("VECTOR_EMBEDDER", "").strip().lower()
        if forced == "hash":
            return HashEmbedder()
        if forced == "genai":
            return GenaiEmbedder()

        # Auto: try google.genai, then hash.
        try:
            return GenaiEmbedder()
        except Exception:
            return HashEmbedder()


def _simple_tokens(text: str) -> List[str]:
    # Keep this consistent with RagMemory tokenization style.
    text = (text or "").lower()
    out: List[str] = []
    current = []
    for ch in text:
        if ch.isalnum() or ch == "_":
            current.append(ch)
        else:
            if len(current) >= 3:
                out.append("".join(current))
            current = []
    if len(current) >= 3:
        out.append("".join(current))
    return out
