"""Orchestration service connecting DB models, preprocessing, SIFT/ORB/RANSAC, DINOv2, and FAISS."""

from __future__ import annotations

import uuid
from pathlib import Path

import numpy as np
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.authentication import FabricFingerprint, VerificationRecord
from app.models.marketplace import Product
from app.services.fingerprinting import (
    ALGORITHM_VERSION,
    CAPTURE_GUIDANCE_STEPS,
    DINOV2_MODEL_ID,
    FingerprintThresholds,
)
from app.services.fingerprinting.classical_cv import (
    extract_orb_features,
    extract_sift_features,
    load_features_npz,
    save_features_npz,
)
from app.services.fingerprinting.dinov2_embedder import (
    DINOv2Embedder,
    get_dinov2_embedder,
    load_embedding_npy,
    save_embedding_npy,
)
from app.services.fingerprinting.hybrid_engine import run_hybrid_verification
from app.services.fingerprinting.preprocessing import (
    decode_and_preprocess,
    save_original_and_processed,
)
from app.services.fingerprinting.vector_index import FabricVectorIndex, IndexEntry


def _load_rgb_from_path(path: Path, max_dim: int = 1024) -> np.ndarray:
    raw = path.read_bytes()
    prep = decode_and_preprocess(raw, thresholds=FingerprintThresholds(max_resize_dim=max_dim))
    return prep.rgb_array


class FabricFingerprintEngine:
    def __init__(
        self,
        settings: Settings,
        thresholds: FingerprintThresholds | None = None,
        embedder: DINOv2Embedder | None = None,
    ) -> None:
        self.settings = settings
        self.thresholds = thresholds or FingerprintThresholds()
        self.embedder = embedder or get_dinov2_embedder()
        self.vector_index = FabricVectorIndex(settings.faiss_index_dir)

    def _resolve_storage_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        if p.is_absolute():
            return p
        return (self.settings.storage_dir / p).resolve()

    def register_fabric(
        self,
        *,
        db: Session,
        product: Product,
        piece_code: str,
        region_label: str,
        notes: str,
        raw_bytes: bytes,
        filename: str | None,
        enable_dinov2: bool = True,
    ) -> tuple[FabricFingerprint, dict[str, object]]:
        if db.query(FabricFingerprint).filter(FabricFingerprint.piece_code == piece_code).first() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"piece_code '{piece_code}' is already registered",
            )

        try:
            prep = decode_and_preprocess(raw_bytes, filename=filename, thresholds=self.thresholds)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        if prep.quality_status != "OK":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "quality_status": prep.quality_status,
                    "blur_score": prep.blur_score,
                    "brightness_mean": prep.brightness_mean,
                    "image_width": prep.original_width,
                    "image_height": prep.original_height,
                    "message": prep.guidance_message,
                    "capture_guidance": list(CAPTURE_GUIDANCE_STEPS),
                },
            )

        existing_dups = (
            db.query(FabricFingerprint)
            .filter(FabricFingerprint.image_sha256 == prep.original_sha256)
            .all()
        )
        dup_codes = [d.piece_code for d in existing_dups]

        self.settings.fingerprints_dir.mkdir(parents=True, exist_ok=True)
        orig_path, proc_path = save_original_and_processed(
            raw_bytes=raw_bytes,
            preprocessed=prep,
            base_dir=self.settings.fingerprints_dir,
            prefix=f"fp_{product.id}",
        )

        sift_feat = extract_sift_features(prep.clahe_gray_array, max_features=self.thresholds.max_features)
        orb_feat = extract_orb_features(prep.clahe_gray_array, max_features=self.thresholds.max_features)

        feat_dir = self.settings.fingerprints_dir / "descriptors"
        uid = uuid.uuid4().hex[:12]
        sift_path = feat_dir / f"sift_{product.id}_{uid}.npz"
        orb_path = feat_dir / f"orb_{product.id}_{uid}.npz"
        save_features_npz(sift_feat, sift_path)
        save_features_npz(orb_feat, orb_path)

        emb_path_rel: str | None = None
        emb_vec: np.ndarray | None = None
        if enable_dinov2:
            emb_vec = self.embedder.extract_embedding(prep.rgb_array)
            if emb_vec is not None:
                emb_dir = self.settings.fingerprints_dir / "embeddings"
                emb_path = emb_dir / f"dinov2_{product.id}_{uid}.npy"
                save_embedding_npy(emb_vec, emb_path)
                emb_path_rel = emb_path.relative_to(self.settings.storage_dir).as_posix()

        fp = FabricFingerprint(
            product_id=product.id,
            artisan_id=product.artisan_id,
            piece_code=piece_code,
            region_label=region_label,
            image_storage_path=orig_path.relative_to(self.settings.storage_dir).as_posix(),
            processed_image_path=proc_path.relative_to(self.settings.storage_dir).as_posix(),
            image_sha256=prep.original_sha256,
            extraction_method="SIFT+ORB+DINOv2" if emb_vec is not None else "SIFT+ORB",
            sift_descriptor_path=sift_path.relative_to(self.settings.storage_dir).as_posix(),
            orb_descriptor_path=orb_path.relative_to(self.settings.storage_dir).as_posix(),
            dinov2_embedding_path=emb_path_rel,
            sift_keypoint_count=sift_feat.keypoint_count,
            orb_keypoint_count=orb_feat.keypoint_count,
            quality_status=prep.quality_status,
            blur_score=prep.blur_score,
            brightness_mean=prep.brightness_mean,
            image_width=prep.original_width,
            image_height=prep.original_height,
            algorithm_version=ALGORITHM_VERSION,
            model_version=DINOV2_MODEL_ID,
            status="active",
            notes=notes,
        )
        db.add(fp)
        db.flush()

        dinov2_indexed = False
        if emb_vec is not None:
            self.vector_index.add_embedding(
                IndexEntry(
                    fingerprint_id=fp.id,
                    piece_code=fp.piece_code,
                    product_id=fp.product_id,
                    artisan_id=fp.artisan_id or 0,
                ),
                emb_vec,
            )
            fp.feature_index_ref = f"{self.vector_index.backend_name}:id={fp.id}"
            dinov2_indexed = True

        db.commit()
        db.refresh(fp)

        return fp, {
            "dinov2_indexed": dinov2_indexed,
            "vector_index_backend": self.vector_index.backend_name,
            "duplicate_image_detected": len(dup_codes) > 0,
            "duplicate_piece_codes": dup_codes,
        }

    def verify_fabric(
        self,
        *,
        db: Session,
        fp: FabricFingerprint,
        submitted_by_user_id: int,
        raw_bytes: bytes,
        filename: str | None,
        enable_dinov2: bool = True,
    ) -> VerificationRecord:
        try:
            query_prep = decode_and_preprocess(raw_bytes, filename=filename, thresholds=self.thresholds)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        self.settings.verification_images_dir.mkdir(parents=True, exist_ok=True)
        ver_orig_path, ver_proc_path = save_original_and_processed(
            raw_bytes=raw_bytes,
            preprocessed=query_prep,
            base_dir=self.settings.verification_images_dir,
            prefix=f"ver_{fp.id}",
        )

        ref_orig = self._resolve_storage_path(fp.image_storage_path)
        ref_rgb = _load_rgb_from_path(ref_orig, max_dim=self.thresholds.max_resize_dim)

        ref_sift_path = self._resolve_storage_path(fp.sift_descriptor_path or "")
        ref_sift = load_features_npz(ref_sift_path)

        ref_orb = None
        if fp.orb_descriptor_path:
            orb_p = self._resolve_storage_path(fp.orb_descriptor_path)
            if orb_p.exists():
                ref_orb = load_features_npz(orb_p)

        ref_dinov2 = None
        if fp.dinov2_embedding_path:
            emb_p = self._resolve_storage_path(fp.dinov2_embedding_path)
            if emb_p.exists():
                ref_dinov2 = load_embedding_npy(emb_p)

        viz_filename = f"viz_{fp.id}_{uuid.uuid4().hex[:12]}.jpg"
        viz_full_path = (self.settings.verification_images_dir / "visualizations" / viz_filename).resolve()

        result = run_hybrid_verification(
            query_prep=query_prep,
            ref_sha256=fp.image_sha256,
            ref_rgb=ref_rgb,
            ref_sift=ref_sift,
            ref_orb=ref_orb,
            ref_dinov2=ref_dinov2,
            thresholds=self.thresholds,
            embedder=self.embedder,
            visualization_output_path=viz_full_path,
            enable_dinov2=enable_dinov2,
        )

        viz_rel: str | None = None
        if result.visualization_path is not None and result.visualization_path.exists():
            viz_rel = result.visualization_path.relative_to(self.settings.storage_dir).as_posix()

        sim_score = result.dinov2_similarity if result.dinov2_similarity is not None else result.ransac_inlier_ratio
        rec = VerificationRecord(
            fingerprint_id=fp.id,
            submitted_by_user_id=submitted_by_user_id,
            verification_image_path=ver_orig_path.relative_to(self.settings.storage_dir).as_posix(),
            processed_image_path=ver_proc_path.relative_to(self.settings.storage_dir).as_posix(),
            visualization_image_path=viz_rel,
            verification_sha256=query_prep.original_sha256,
            outcome=result.verification_status,
            quality_status=result.image_quality_status,
            exact_duplicate=result.exact_duplicate,
            sift_match_count=result.sift_match_count,
            orb_match_count=result.orb_match_count,
            ransac_inlier_count=result.ransac_inlier_count,
            ransac_inlier_ratio=result.ransac_inlier_ratio,
            spatial_coverage=result.spatial_coverage,
            homography_valid=result.homography_valid,
            dinov2_similarity=result.dinov2_similarity,
            similarity_score=sim_score,
            method_used="+".join(result.algorithms_used),
            algorithms_used=",".join(result.algorithms_used),
            decision_explanation=result.decision_explanation,
            recommended_next_action=result.recommended_next_action,
            processing_time_ms=result.processing_time_ms,
            algorithm_version=result.algorithm_version,
            model_version=result.model_version,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        return rec
