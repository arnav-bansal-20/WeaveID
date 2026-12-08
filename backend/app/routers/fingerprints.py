"""Fabric fingerprint registration, verification, history, and FAISS similarity search routes."""

from __future__ import annotations

import secrets
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session, joinedload

from app.config import Settings, get_settings
from app.database import get_db
from app.models.authentication import FabricFingerprint, VerificationRecord
from app.models.marketplace import Order, OrderItem, Product
from app.models.user import ArtisanProfile, BuyerProfile, User
from app.schemas.fingerprint import (
    FingerprintRegisterResponse,
    FingerprintSearchMatch,
    FingerprintSearchResponse,
    FingerprintSummaryResponse,
    VerificationResponse,
)
from app.security.deps import get_current_user, require_roles
from app.services.fingerprint_service import FabricFingerprintEngine
from app.services.fingerprinting import CAPTURE_GUIDANCE_STEPS
from app.services.fingerprinting.preprocessing import decode_and_preprocess

router = APIRouter(prefix="/api/fingerprints", tags=["fabric-fingerprinting"])


def get_fingerprint_engine(settings: Settings = Depends(get_settings)) -> FabricFingerprintEngine:
    return FabricFingerprintEngine(settings=settings)


def _to_summary(fp: FabricFingerprint) -> FingerprintSummaryResponse:
    return FingerprintSummaryResponse(
        fingerprint_id=fp.id,
        product_id=fp.product_id,
        artisan_id=fp.artisan_id,
        piece_code=fp.piece_code,
        region_label=fp.region_label,
        image_sha256=fp.image_sha256,
        quality_status=fp.quality_status,
        sift_keypoint_count=fp.sift_keypoint_count,
        orb_keypoint_count=fp.orb_keypoint_count,
        algorithm_version=fp.algorithm_version,
        model_version=fp.model_version,
        status=fp.status,
        created_at=fp.created_at,
    )


def _to_verification_response(rec: VerificationRecord) -> VerificationResponse:
    viz_url = None
    if rec.visualization_image_path:
        # Stored relative to storage_dir (e.g. verification_images/visualizations/viz_1_abc.jpg)
        viz_url = f"/storage/{rec.visualization_image_path.lstrip('/')}"
    return VerificationResponse(
        fingerprint_id=rec.fingerprint_id,
        verification_id=rec.id,
        verification_status=rec.outcome,
        image_quality_status=rec.quality_status,
        exact_duplicate=rec.exact_duplicate,
        sift_match_count=rec.sift_match_count,
        orb_match_count=rec.orb_match_count,
        ransac_inlier_count=rec.ransac_inlier_count,
        ransac_inlier_ratio=rec.ransac_inlier_ratio,
        spatial_coverage=rec.spatial_coverage,
        homography_valid=rec.homography_valid,
        dinov2_similarity=rec.dinov2_similarity,
        algorithms_used=[a for a in rec.algorithms_used.split(",") if a],
        decision_explanation=rec.decision_explanation,
        recommended_next_action=rec.recommended_next_action,
        matching_visualization_url=viz_url,
        processing_time_ms=rec.processing_time_ms or 0,
        algorithm_version=rec.algorithm_version,
        model_version=rec.model_version,
        created_at=rec.created_at,
    )


def _buyer_has_order_for_product(db: Session, user: User, product_id: int) -> bool:
    buyer = db.query(BuyerProfile).filter(BuyerProfile.user_id == user.id).first()
    if buyer is None:
        return False
    match = (
        db.query(OrderItem)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.buyer_profile_id == buyer.id, OrderItem.product_id == product_id)
        .first()
    )
    return match is not None


def _authorize_fingerprint_access(db: Session, user: User, fp: FabricFingerprint, allow_order_buyer: bool) -> None:
    role = user.role.name
    if role == "admin":
        return
    if role == "artisan":
        artisan = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == user.id).first()
        if artisan is not None and fp.artisan_id == artisan.id:
            return
    if allow_order_buyer and role == "buyer" and _buyer_has_order_for_product(db, user, fp.product_id):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Not authorized to access this fabric fingerprint",
    )


@router.post("/register", response_model=FingerprintRegisterResponse, status_code=status.HTTP_201_CREATED)
async def register_fabric_fingerprint(
    product_id: int = Form(...),
    piece_code: str = Form(default=""),
    region_label: str = Form(default="overall"),
    notes: str = Form(default=""),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    engine: FabricFingerprintEngine = Depends(get_fingerprint_engine),
) -> FingerprintRegisterResponse:
    prod = (
        db.query(Product)
        .options(joinedload(Product.artisan))
        .filter(Product.id == product_id, Product.is_deleted.is_(False))
        .first()
    )
    if prod is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    if current_user.role.name != "admin" and prod.artisan.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to register fingerprints for this product")

    raw_bytes = await file.read(settings.max_image_upload_bytes + 1)
    if len(raw_bytes) > settings.max_image_upload_bytes:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Image exceeds 5 MB upload limit")

    clean_piece_code = piece_code.strip() or f"PIECE-{prod.id}-{secrets.token_hex(4).upper()}"
    fp, extra = engine.register_fabric(
        db=db,
        product=prod,
        piece_code=clean_piece_code,
        region_label=region_label.strip() or "overall",
        notes=notes.strip(),
        raw_bytes=raw_bytes,
        filename=file.filename,
    )

    return FingerprintRegisterResponse(
        fingerprint_id=fp.id,
        product_id=fp.product_id,
        artisan_id=fp.artisan_id,
        piece_code=fp.piece_code,
        region_label=fp.region_label,
        image_sha256=fp.image_sha256,
        quality_status=fp.quality_status,
        blur_score=fp.blur_score,
        brightness_mean=fp.brightness_mean,
        image_width=fp.image_width,
        image_height=fp.image_height,
        sift_keypoint_count=fp.sift_keypoint_count,
        orb_keypoint_count=fp.orb_keypoint_count,
        dinov2_indexed=bool(extra["dinov2_indexed"]),
        vector_index_backend=str(extra["vector_index_backend"]),
        duplicate_image_detected=bool(extra["duplicate_image_detected"]),
        duplicate_piece_codes=list(extra["duplicate_piece_codes"]),
        algorithm_version=fp.algorithm_version,
        model_version=fp.model_version,
        capture_guidance=list(CAPTURE_GUIDANCE_STEPS),
        created_at=fp.created_at,
    )


@router.get("", response_model=list[FingerprintSummaryResponse])
def list_fingerprints(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FingerprintSummaryResponse]:
    role = current_user.role.name
    if role == "admin":
        rows = db.query(FabricFingerprint).order_by(FabricFingerprint.id.desc()).all()
    elif role == "artisan":
        artisan = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if artisan is None:
            return []
        rows = (
            db.query(FabricFingerprint)
            .filter(FabricFingerprint.artisan_id == artisan.id)
            .order_by(FabricFingerprint.id.desc())
            .all()
        )
    elif role == "buyer":
        buyer = db.query(BuyerProfile).filter(BuyerProfile.user_id == current_user.id).first()
        if buyer is None:
            return []
        product_ids = [
            row[0]
            for row in db.query(OrderItem.product_id)
            .join(Order, Order.id == OrderItem.order_id)
            .filter(Order.buyer_profile_id == buyer.id)
            .distinct()
            .all()
        ]
        if not product_ids:
            return []
        rows = (
            db.query(FabricFingerprint)
            .filter(FabricFingerprint.product_id.in_(product_ids))
            .order_by(FabricFingerprint.id.desc())
            .all()
        )
    else:
        return []
    return [_to_summary(r) for r in rows]


@router.post("/search", response_model=FingerprintSearchResponse)
async def search_similar_fabrics(
    top_k: int = Form(default=5, ge=1, le=20),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("artisan", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    engine: FabricFingerprintEngine = Depends(get_fingerprint_engine),
) -> FingerprintSearchResponse:
    raw_bytes = await file.read(settings.max_image_upload_bytes + 1)
    if len(raw_bytes) > settings.max_image_upload_bytes:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Image exceeds 5 MB upload limit")

    try:
        prep = decode_and_preprocess(raw_bytes, filename=file.filename, thresholds=engine.thresholds)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    q_vec = engine.embedder.extract_embedding(prep.rgb_array)
    if q_vec is None:
        return FingerprintSearchResponse(
            query_quality_status=prep.quality_status,
            dinov2_available=False,
            index_backend=engine.vector_index.backend_name,
            matches=[],
        )

    allowed_ids: set[int] | None = None
    if current_user.role.name != "admin":
        artisan = db.query(ArtisanProfile).filter(ArtisanProfile.user_id == current_user.id).first()
        if artisan is None:
            allowed_ids = set()
        else:
            allowed_ids = {
                row[0]
                for row in db.query(FabricFingerprint.id)
                .filter(FabricFingerprint.artisan_id == artisan.id)
                .all()
            }

    hits = engine.vector_index.search(q_vec, top_k=top_k, allowed_fingerprint_ids=allowed_ids)
    return FingerprintSearchResponse(
        query_quality_status=prep.quality_status,
        dinov2_available=True,
        index_backend=engine.vector_index.backend_name,
        matches=[FingerprintSearchMatch(**h) for h in hits],
    )


@router.get("/{fingerprint_id}", response_model=FingerprintSummaryResponse)
def get_fingerprint(
    fingerprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FingerprintSummaryResponse:
    fp = db.get(FabricFingerprint, fingerprint_id)
    if fp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fingerprint not found")
    _authorize_fingerprint_access(db, current_user, fp, allow_order_buyer=True)
    return _to_summary(fp)


@router.get("/{fingerprint_id}/image")
def get_fingerprint_reference_image(
    fingerprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Serve the registered fabric swatch photo strictly to authorized order buyers, owner artisan, or admin."""
    fp = db.get(FabricFingerprint, fingerprint_id)
    if fp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fingerprint not found")
    _authorize_fingerprint_access(db, current_user, fp, allow_order_buyer=True)
    rel = Path(fp.image_storage_path)
    full_path = (settings.storage_dir / rel).resolve()
    if not str(full_path).startswith(str(settings.storage_dir.resolve())) or not full_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Registered reference image not found")
    return FileResponse(full_path)


@router.post("/{fingerprint_id}/verify", response_model=VerificationResponse)
async def verify_fabric_fingerprint(
    fingerprint_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("artisan", "buyer", "admin")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    engine: FabricFingerprintEngine = Depends(get_fingerprint_engine),
) -> VerificationResponse:
    fp = db.get(FabricFingerprint, fingerprint_id)
    if fp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fingerprint not found")
    _authorize_fingerprint_access(db, current_user, fp, allow_order_buyer=True)

    raw_bytes = await file.read(settings.max_image_upload_bytes + 1)
    if len(raw_bytes) > settings.max_image_upload_bytes:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Image exceeds 5 MB upload limit")

    rec = engine.verify_fabric(
        db=db,
        fp=fp,
        submitted_by_user_id=current_user.id,
        raw_bytes=raw_bytes,
        filename=file.filename,
    )
    return _to_verification_response(rec)


@router.get("/{fingerprint_id}/history", response_model=list[VerificationResponse])
def get_fingerprint_history(
    fingerprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[VerificationResponse]:
    fp = db.get(FabricFingerprint, fingerprint_id)
    if fp is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fingerprint not found")
    _authorize_fingerprint_access(db, current_user, fp, allow_order_buyer=True)

    records = (
        db.query(VerificationRecord)
        .filter(VerificationRecord.fingerprint_id == fp.id)
        .order_by(VerificationRecord.id.desc())
        .all()
    )
    return [_to_verification_response(r) for r in records]
