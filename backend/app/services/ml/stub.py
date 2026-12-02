"""Deterministic stub implementations used until real weights trained on repo datasets are plugged in."""

from __future__ import annotations

import io
import math
from functools import lru_cache

from PIL import Image as PilImage

from app.core.config import EMBEDDING_DIM, get_settings
from app.services.ml.base import ClassificationResult, EmbeddingResult, LoomClassifier, PatchEmbedder


class StubLoomClassifier(LoomClassifier):
    model_version = "stub-loom-cls-v1"

    def classify(self, image_bytes: bytes) -> ClassificationResult:
        s = get_settings()
        return ClassificationResult(
            label=s.ml_stub_classifier_label,
            score=s.ml_stub_classifier_score,
            model_version=self.model_version,
        )


class StubPatchEmbedder(PatchEmbedder):
    """Spatial-colour descriptor in R^512 (unit-normalised).

    Same patch re-photographed/re-encoded yields cosine similarity ~1.0; distinct patches diverge.
    Replace with a trained vision backbone by implementing ``PatchEmbedder``.
    """

    model_version = "stub-patch-emb-v1"

    def embed(self, image_bytes: bytes) -> EmbeddingResult:
        with PilImage.open(io.BytesIO(image_bytes)) as im:
            rgb = im.convert("RGB").resize((16, 10), PilImage.Resampling.BILINEAR)
            gray = im.convert("L").resize((8, 4), PilImage.Resampling.BILINEAR)
            raw = list(rgb.tobytes()) + list(gray.tobytes())  # 480 + 32 = 512 ints in [0..255]

        if len(raw) != EMBEDDING_DIM:
            raise RuntimeError(f"unexpected descriptor size {len(raw)}")
        vals = [(b / 127.5) - 1.0 for b in raw]
        norm = math.sqrt(sum(v * v for v in vals))
        unit = [v / norm for v in vals]
        return EmbeddingResult(vector=unit, model_version=self.model_version)


@lru_cache
def get_classifier() -> LoomClassifier:
    return StubLoomClassifier()


@lru_cache
def get_embedder() -> PatchEmbedder:
    return StubPatchEmbedder()
