"""Local FAISS vector index (with NumPy cosine fallback) mapped to database fingerprint IDs."""

from __future__ import annotations

import json
import os
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import numpy as np

if sys.platform == "darwin" and os.environ.get("WEAVEID_FORCE_FAISS") != "1":
    faiss = None
    HAS_FAISS = False
else:
    try:
        import faiss  # type: ignore

        HAS_FAISS = True
    except ImportError:
        faiss = None
        HAS_FAISS = False


@dataclass
class IndexEntry:
    fingerprint_id: int
    piece_code: str
    product_id: int
    artisan_id: int


class FabricVectorIndex:
    """Manages an IndexFlatIP (cosine similarity on normalized 384-dim embeddings) persisted to disk."""

    def __init__(self, index_dir: Path, dim: int = 384) -> None:
        self.index_dir = index_dir
        self.dim = dim
        self.index_file = index_dir / "fabric_dinov2.faiss"
        self.vectors_file = index_dir / "fabric_dinov2_vectors.npy"
        self.map_file = index_dir / "index_map.json"
        self._lock = threading.Lock()
        self._entries: list[IndexEntry] = []
        self._vectors = np.zeros((0, dim), dtype=np.float32)
        self._faiss_index = faiss.IndexFlatIP(dim) if HAS_FAISS else None
        self.load()

    @property
    def backend_name(self) -> str:
        return "faiss-cpu" if HAS_FAISS else "numpy-cosine-fallback"

    def _normalize(self, vec: np.ndarray) -> np.ndarray:
        v = np.asarray(vec, dtype=np.float32).reshape(1, -1)
        if v.shape[1] != self.dim:
            raise ValueError(f"Expected embedding dim {self.dim}, got {v.shape[1]}")
        norm = float(np.linalg.norm(v))
        if norm > 0.0:
            v = v / norm
        return v

    def load(self) -> None:
        with self._lock:
            if self.map_file.exists():
                raw = json.loads(self.map_file.read_text(encoding="utf-8"))
                self._entries = [IndexEntry(**item) for item in raw]
            else:
                self._entries = []

            if self.vectors_file.exists():
                self._vectors = np.asarray(np.load(self.vectors_file, allow_pickle=False), dtype=np.float32)
            else:
                self._vectors = np.zeros((0, self.dim), dtype=np.float32)

            if HAS_FAISS:
                if self.index_file.exists() and len(self._entries) > 0:
                    self._faiss_index = faiss.read_index(str(self.index_file))
                else:
                    self._faiss_index = faiss.IndexFlatIP(self.dim)
                    if self._vectors.shape[0] > 0:
                        self._faiss_index.add(self._vectors)

    def save(self) -> None:
        self.index_dir.mkdir(parents=True, exist_ok=True)
        payload = [
            {
                "fingerprint_id": e.fingerprint_id,
                "piece_code": e.piece_code,
                "product_id": e.product_id,
                "artisan_id": e.artisan_id,
            }
            for e in self._entries
        ]
        self.map_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        np.save(self.vectors_file, self._vectors)
        if HAS_FAISS and self._faiss_index is not None:
            faiss.write_index(self._faiss_index, str(self.index_file))

    def add_embedding(self, entry: IndexEntry, vec: np.ndarray) -> None:
        norm_v = self._normalize(vec)
        with self._lock:
            # Replace if fingerprint_id already present, otherwise append
            existing_idx = next(
                (i for i, e in enumerate(self._entries) if e.fingerprint_id == entry.fingerprint_id), None
            )
            if existing_idx is not None:
                self._entries[existing_idx] = entry
                self._vectors[existing_idx] = norm_v[0]
                if HAS_FAISS:
                    self._faiss_index = faiss.IndexFlatIP(self.dim)
                    self._faiss_index.add(self._vectors)
            else:
                self._entries.append(entry)
                self._vectors = (
                    norm_v if self._vectors.shape[0] == 0 else np.vstack([self._vectors, norm_v])
                )
                if HAS_FAISS and self._faiss_index is not None:
                    self._faiss_index.add(norm_v)
            self.save()

    def rebuild(self, records: list[tuple[IndexEntry, np.ndarray]]) -> int:
        with self._lock:
            self._entries = []
            vecs: list[np.ndarray] = []
            for entry, v in records:
                self._entries.append(entry)
                vecs.append(self._normalize(v)[0])
            self._vectors = np.stack(vecs, axis=0) if vecs else np.zeros((0, self.dim), dtype=np.float32)
            if HAS_FAISS:
                self._faiss_index = faiss.IndexFlatIP(self.dim)
                if self._vectors.shape[0] > 0:
                    self._faiss_index.add(self._vectors)
            self.save()
            return len(self._entries)

    def search(
        self,
        query_vec: np.ndarray,
        top_k: int = 5,
        allowed_fingerprint_ids: set[int] | None = None,
    ) -> list[dict[str, object]]:
        norm_q = self._normalize(query_vec)
        with self._lock:
            total = len(self._entries)
            if total == 0:
                return []

            if HAS_FAISS and self._faiss_index is not None and self._faiss_index.ntotal == total:
                scores, idxs = self._faiss_index.search(norm_q, total)
                ordered = list(zip(idxs[0].tolist(), scores[0].tolist()))
            else:
                sims = (self._vectors @ norm_q.T).ravel()
                order = np.argsort(-sims)
                ordered = [(int(i), float(sims[i])) for i in order]

            results: list[dict[str, object]] = []
            for idx, score in ordered:
                if idx < 0 or idx >= total:
                    continue
                entry = self._entries[idx]
                if allowed_fingerprint_ids is not None and entry.fingerprint_id not in allowed_fingerprint_ids:
                    continue
                results.append(
                    {
                        "fingerprint_id": entry.fingerprint_id,
                        "piece_code": entry.piece_code,
                        "product_id": entry.product_id,
                        "artisan_id": entry.artisan_id,
                        "cosine_similarity": round(float(score), 4),
                        "index_backend": self.backend_name,
                    }
                )
                if len(results) >= top_k:
                    break
            return results

    def check_consistency(self, db_fingerprint_ids: set[int]) -> dict[str, object]:
        with self._lock:
            index_ids = {e.fingerprint_id for e in self._entries}
            return {
                "index_backend": self.backend_name,
                "index_count": len(self._entries),
                "db_count": len(db_fingerprint_ids),
                "missing_from_index": sorted(db_fingerprint_ids - index_ids),
                "stale_in_index": sorted(index_ids - db_fingerprint_ids),
                "is_consistent": index_ids == db_fingerprint_ids,
            }
