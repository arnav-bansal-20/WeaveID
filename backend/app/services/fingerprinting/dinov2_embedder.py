"""DINOv2 visual embedding extraction using facebook/dinov2-small (CPU-compatible, cached locally)."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np
from PIL import Image

from app.services.fingerprinting import DINOV2_MODEL_ID

logger = logging.getLogger("weaveid.dinov2")


class DINOv2Embedder:
    """Lazy-initialized singleton wrapper around facebook/dinov2-small."""

    def __init__(self, model_id: str = DINOV2_MODEL_ID) -> None:
        self.model_id = model_id
        self._lock = threading.Lock()
        self._processor = None
        self._model = None
        self._torch = None
        self._device = "cpu"
        self._load_error: str | None = None

    @property
    def is_available(self) -> bool:
        self._ensure_loaded()
        return self._model is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def _ensure_loaded(self) -> None:
        if self._model is not None or self._load_error is not None:
            return
        with self._lock:
            if self._model is not None or self._load_error is not None:
                return
            try:
                import torch
                from transformers import AutoImageProcessor, AutoModel

                self._torch = torch
                self._device = "cuda" if torch.cuda.is_available() else "cpu"
                local_model_dir = Path(__file__).resolve().parents[4] / "models" / "dinov2-small"
                load_source = str(local_model_dir) if local_model_dir.is_dir() else self.model_id
                try:
                    self._processor = AutoImageProcessor.from_pretrained(load_source, local_files_only=True)
                    self._model = AutoModel.from_pretrained(load_source, local_files_only=True)
                except OSError:
                    self._processor = AutoImageProcessor.from_pretrained(self.model_id)
                    self._model = AutoModel.from_pretrained(self.model_id)

                self._model.to(self._device)
                self._model.eval()
            except Exception as exc:
                self._load_error = f"{type(exc).__name__}: {exc}"
                logger.warning("DINOv2 unavailable, continuing with classical CV: %s", self._load_error)

    def extract_embedding(self, rgb_array: np.ndarray) -> np.ndarray | None:
        """Return an L2-normalized 384-dim float32 embedding, or None if unavailable."""
        self._ensure_loaded()
        if self._model is None or self._processor is None or self._torch is None:
            return None

        pil_img = Image.fromarray(rgb_array)
        inputs = self._processor(images=pil_img, return_tensors="pt")
        inputs = {k: v.to(self._device) for k, v in inputs.items()}
        with self._torch.no_grad():
            outputs = self._model(**inputs)
            cls_vec = outputs.last_hidden_state[:, 0].squeeze(0).detach().cpu().numpy().astype(np.float32)

        norm = float(np.linalg.norm(cls_vec))
        if norm > 0.0:
            cls_vec = cls_vec / norm
        return cls_vec


def cosine_similarity(vec_a: np.ndarray, vec_b: np.ndarray) -> float:
    a = np.asarray(vec_a, dtype=np.float32)
    b = np.asarray(vec_b, dtype=np.float32)
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def save_embedding_npy(vec: np.ndarray, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.save(path, np.asarray(vec, dtype=np.float32))


def load_embedding_npy(path: Path) -> np.ndarray:
    return np.asarray(np.load(path, allow_pickle=False), dtype=np.float32)


_default_embedder: DINOv2Embedder | None = None


def get_dinov2_embedder() -> DINOv2Embedder:
    global _default_embedder
    if _default_embedder is None:
        _default_embedder = DINOv2Embedder()
    return _default_embedder
