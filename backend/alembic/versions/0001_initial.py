"""Initial WeaveID schema with pgvector HNSW index and append-only audit_log trigger.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-02
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

EMBEDDING_DIM = 512


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    json_type = postgresql.JSONB() if is_pg else sa.JSON()
    embedding_type = Vector(EMBEDDING_DIM) if is_pg else sa.JSON()
    audit_id_type = sa.BigInteger() if is_pg else sa.Integer()

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.Column("display_name", sa.String(120), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("failed_login_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_role", "users", ["role"])
    if is_pg:
        op.execute("CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email))")

    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("family_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("replaced_by_id", sa.Uuid(), sa.ForeignKey("refresh_tokens.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])

    op.create_table(
        "weaver_profiles",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("region", sa.String(120), nullable=False, server_default=""),
        sa.Column("craft", sa.String(120), nullable=False, server_default=""),
        sa.Column("bio", sa.Text(), nullable=False, server_default=""),
        sa.Column("loom_type", sa.String(80), nullable=False, server_default=""),
        sa.Column("verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "images",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("object_key", sa.String(200), nullable=False, unique=True),
        sa.Column("purpose", sa.String(24), nullable=False),
        sa.Column("mime", sa.String(32), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_images_owner_id", "images", ["owner_id"])

    op.create_table(
        "listings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("weaver_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("material", sa.String(80), nullable=False),
        sa.Column("weave_type", sa.String(80), nullable=False, server_default=""),
        sa.Column("price_paise", sa.BigInteger(), nullable=False),
        sa.Column("price_floor_paise", sa.BigInteger(), nullable=False),
        sa.Column("max_discount_bps", sa.Integer(), nullable=False, server_default="1500"),
        sa.Column("lead_time_days", sa.Integer(), nullable=False, server_default="21"),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("price_paise > 0", name="ck_listings_price_positive"),
        sa.CheckConstraint(
            "price_floor_paise > 0 AND price_floor_paise <= price_paise", name="ck_listings_floor_le_price"
        ),
        sa.CheckConstraint("max_discount_bps >= 0 AND max_discount_bps <= 10000", name="ck_listings_discount_bps"),
    )
    op.create_index("ix_listings_weaver_id", "listings", ["weaver_id"])
    op.create_index("ix_listings_status", "listings", ["status"])

    op.create_table(
        "listing_images",
        sa.Column("listing_id", sa.Uuid(), sa.ForeignKey("listings.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("image_id", sa.Uuid(), sa.ForeignKey("images.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
    )

    op.create_table(
        "fingerprints",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("weaver_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("listing_id", sa.Uuid(), sa.ForeignKey("listings.id", ondelete="SET NULL"), nullable=True),
        sa.Column("image_id", sa.Uuid(), sa.ForeignKey("images.id", ondelete="RESTRICT"), nullable=False, unique=True),
        sa.Column("patch_note", sa.String(200), nullable=False, server_default=""),
        sa.Column("embedding", embedding_type, nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False),
        sa.Column("classifier_label", sa.String(32), nullable=False),
        sa.Column("classifier_score", sa.Float(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_fingerprints_weaver_id", "fingerprints", ["weaver_id"])
    op.create_index("ix_fingerprints_listing_id", "fingerprints", ["listing_id"])
    if is_pg:
        op.execute(
            "CREATE INDEX ix_fingerprints_embedding_hnsw ON fingerprints USING hnsw (embedding vector_cosine_ops)"
        )

    op.create_table(
        "negotiations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("listing_id", sa.Uuid(), sa.ForeignKey("listings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("buyer_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("weaver_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="open"),
        sa.Column("agreed_price_paise", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_negotiations_listing_id", "negotiations", ["listing_id"])
    op.create_index("ix_negotiations_buyer_id", "negotiations", ["buyer_id"])
    op.create_index("ix_negotiations_weaver_id", "negotiations", ["weaver_id"])

    op.create_table(
        "offers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("negotiation_id", sa.Uuid(), sa.ForeignKey("negotiations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("by_user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("message", sa.String(500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount_paise > 0", name="ck_offers_amount_positive"),
    )
    op.create_index("ix_offers_negotiation_id", "offers", ["negotiation_id"])

    op.create_table(
        "commissions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("listing_id", sa.Uuid(), sa.ForeignKey("listings.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("negotiation_id", sa.Uuid(), sa.ForeignKey("negotiations.id", ondelete="SET NULL"), nullable=True),
        sa.Column("buyer_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("weaver_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("fingerprint_id", sa.Uuid(), sa.ForeignKey("fingerprints.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("progress_image_id", sa.Uuid(), sa.ForeignKey("images.id", ondelete="RESTRICT"), nullable=True),
        sa.Column("delivery_verification_id", sa.Uuid(), nullable=True),
        sa.Column("notes", sa.String(1000), nullable=False, server_default=""),
        sa.Column("total_paise", sa.BigInteger(), nullable=False),
        sa.Column("yarn_tranche_paise", sa.BigInteger(), nullable=False),
        sa.Column("final_tranche_paise", sa.BigInteger(), nullable=False),
        sa.Column("funded_paise", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("released_paise", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("refunded_paise", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("state", sa.String(32), nullable=False, server_default="CREATED"),
        sa.Column("state_before_dispute", sa.String(32), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("total_paise > 0", name="ck_commissions_total_positive"),
        sa.CheckConstraint(
            "yarn_tranche_paise >= 0 AND final_tranche_paise >= 0 "
            "AND yarn_tranche_paise + final_tranche_paise = total_paise",
            name="ck_commissions_tranches_sum",
        ),
        sa.CheckConstraint(
            "funded_paise >= 0 AND released_paise >= 0 AND refunded_paise >= 0 "
            "AND released_paise + refunded_paise <= funded_paise AND funded_paise <= total_paise",
            name="ck_commissions_money_conserved",
        ),
    )
    op.create_index("ix_commissions_listing_id", "commissions", ["listing_id"])
    op.create_index("ix_commissions_buyer_id", "commissions", ["buyer_id"])
    op.create_index("ix_commissions_weaver_id", "commissions", ["weaver_id"])
    op.create_index("ix_commissions_state", "commissions", ["state"])

    op.create_table(
        "fingerprint_verifications",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("fingerprint_id", sa.Uuid(), sa.ForeignKey("fingerprints.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requested_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("image_id", sa.Uuid(), sa.ForeignKey("images.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("commission_id", sa.Uuid(), sa.ForeignKey("commissions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("similarity", sa.Float(), nullable=False),
        sa.Column("threshold", sa.Float(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_fingerprint_verifications_fingerprint_id", "fingerprint_verifications", ["fingerprint_id"])

    if is_pg:
        op.create_foreign_key(
            "fk_commissions_delivery_verification",
            "commissions",
            "fingerprint_verifications",
            ["delivery_verification_id"],
            ["id"],
            ondelete="RESTRICT",
        )

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("commission_id", sa.Uuid(), sa.ForeignKey("commissions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("amount_paise", sa.BigInteger(), nullable=False),
        sa.Column("provider", sa.String(24), nullable=False),
        sa.Column("provider_ref", sa.String(120), nullable=False, unique=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("amount_paise >= 0", name="ck_payments_amount_nonneg"),
    )
    op.create_index("ix_payments_commission_id", "payments", ["commission_id"])

    op.create_table(
        "disputes",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("commission_id", sa.Uuid(), sa.ForeignKey("commissions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("opened_by", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="open"),
        sa.Column("resolved_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("resolution_note", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_disputes_commission_id", "disputes", ["commission_id"])
    op.create_index("ix_disputes_status", "disputes", ["status"])

    op.create_table(
        "agent_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("weaver_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("payload", json_type, nullable=False),
        sa.Column("rationale", sa.String(1000), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="proposed"),
        sa.Column("result", json_type, nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_agent_actions_weaver_id", "agent_actions", ["weaver_id"])

    op.create_table(
        "audit_log",
        sa.Column("id", audit_id_type, primary_key=True, autoincrement=True),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("actor_role", sa.String(16), nullable=False),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("entity_type", sa.String(32), nullable=False),
        sa.Column("entity_id", sa.String(64), nullable=False),
        sa.Column("from_state", sa.String(32), nullable=True),
        sa.Column("to_state", sa.String(32), nullable=True),
        sa.Column("metadata", json_type, nullable=False),
        sa.Column("request_id", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_audit_log_actor_id", "audit_log", ["actor_id"])
    op.create_index("ix_audit_log_action", "audit_log", ["action"])
    op.create_index("ix_audit_log_entity", "audit_log", ["entity_type", "entity_id"])

    if is_pg:
        op.execute(
            "CREATE OR REPLACE FUNCTION audit_log_immutable() RETURNS trigger AS $$ "
            "BEGIN RAISE EXCEPTION 'audit_log is append-only'; END; $$ LANGUAGE plpgsql;"
        )
        op.execute(
            "CREATE TRIGGER trg_audit_log_immutable BEFORE UPDATE OR DELETE ON audit_log "
            "FOR EACH ROW EXECUTE FUNCTION audit_log_immutable();"
        )
    else:
        op.execute(
            "CREATE TRIGGER audit_log_no_update BEFORE UPDATE ON audit_log "
            "BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;"
        )
        op.execute(
            "CREATE TRIGGER audit_log_no_delete BEFORE DELETE ON audit_log "
            "BEGIN SELECT RAISE(ABORT, 'audit_log is append-only'); END;"
        )

    op.create_table(
        "idempotency_keys",
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("key", sa.String(128), nullable=False),
        sa.Column("endpoint", sa.String(120), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("response_status", sa.Integer(), nullable=False),
        sa.Column("response_body", json_type, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "key"),
    )

    op.create_table(
        "webhook_events",
        sa.Column("provider", sa.String(24), nullable=False),
        sa.Column("event_id", sa.String(120), nullable=False),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("provider", "event_id"),
    )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    if is_pg:
        op.execute("DROP TRIGGER IF EXISTS trg_audit_log_immutable ON audit_log")
        op.execute("DROP FUNCTION IF EXISTS audit_log_immutable")
        op.drop_constraint("fk_commissions_delivery_verification", "commissions", type_="foreignkey")
    for name in (
        "webhook_events",
        "idempotency_keys",
        "audit_log",
        "agent_actions",
        "disputes",
        "payments",
        "fingerprint_verifications",
        "commissions",
        "offers",
        "negotiations",
        "fingerprints",
        "listing_images",
        "listings",
        "images",
        "weaver_profiles",
        "refresh_tokens",
        "users",
    ):
        op.drop_table(name)
