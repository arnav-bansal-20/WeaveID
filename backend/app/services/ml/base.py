"""Abstract ML interfaces so trained models (PyTorch / ONNX) drop in without touching routes or DB code."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ClassificationResult:
    label: Literal["handloom", "powerloom"]
    score: float  # confidence in [0.0, 1.0] for the returned label
    model_version: str


@dataclass(frozen=True)
class EmbeddingResult:
    vector: list[float]  # L2-normalised vector of length EMBEDDING_DIM
    model_version: str


class LoomClassifier(ABC):
    """Distinguishes handloom weave structure from powerloom before fingerprint registration."""

    @abstractmethod
    def classify(self, image_bytes: bytes) -> ClassificationResult: ...


class PatchEmbedder(ABC):
    """Maps a macro fabric-patch image to a unit vector in R^EMBEDDING_DIM."""

    @abstractmethod
    def embed(self, image_bytes: bytes) -> EmbeddingResult: ...
