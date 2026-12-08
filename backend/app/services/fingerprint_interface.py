"""Phase 3 service interface for fabric fingerprinting (OpenCV / ORB / SIFT / RANSAC / DINOv2 / FAISS).

NOTE: Visual fabric patch matching verifies whether two photos show the same registered cloth piece.
It does NOT by itself prove handloom manufacturing or geographic origin.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class FingerprintVerificationResult:
    outcome: str  # "verified" | "needs_review" | "no_match"
    similarity_score: float | None
    method_used: str
    note: str


class FabricFingerprintService(Protocol):
    def register_swatch(self, product_id: int, piece_code: str, image_path: str) -> dict[str, str]:
        """Register a reference close-up swatch for a physical product piece."""
        ...

    def verify_swatch(self, piece_code: str, verification_image_path: str) -> FingerprintVerificationResult:
        """Compare a delivery/buyer photo against the registered swatch."""
        ...


class UnimplementedFingerprintService:
    """Placeholder implementation for Phase 2 foundation."""

    def register_swatch(self, product_id: int, piece_code: str, image_path: str) -> dict[str, str]:
        raise NotImplementedError("Fabric fingerprinting (ORB/SIFT/DINOv2/FAISS) will be implemented in Phase 3")

    def verify_swatch(self, piece_code: str, verification_image_path: str) -> FingerprintVerificationResult:
        raise NotImplementedError("Fabric verification will be implemented in Phase 3")
