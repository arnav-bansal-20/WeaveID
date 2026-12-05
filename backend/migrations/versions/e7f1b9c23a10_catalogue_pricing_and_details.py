"""catalogue_pricing_and_details

Revision ID: e7f1b9c23a10
Revises: d2c24bc2cbca
Create Date: 2026-12-03 16:08:30.000000
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "e7f1b9c23a10"
down_revision = "d2c24bc2cbca"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("catalogue_items") as batch_op:
        batch_op.add_column(sa.Column("reference_price_paise", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("min_reference_price_paise", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("max_reference_price_paise", sa.Integer(), nullable=False, server_default="0"))
        batch_op.add_column(sa.Column("currency", sa.String(length=8), nullable=False, server_default="INR"))
        batch_op.add_column(sa.Column("pricing_source", sa.String(length=255), nullable=False, server_default=""))
        batch_op.add_column(
            sa.Column("pricing_status", sa.String(length=32), nullable=False, server_default="SIMULATED_DEMO_PRICE")
        )
        batch_op.add_column(
            sa.Column(
                "fabric_material",
                sa.String(length=100),
                nullable=False,
                server_default="Unspecified regional textile",
            )
        )
        batch_op.add_column(sa.Column("textile_style", sa.String(length=150), nullable=False, server_default=""))
        batch_op.add_column(sa.Column("description", sa.Text(), nullable=False, server_default=""))


def downgrade() -> None:
    with op.batch_alter_table("catalogue_items") as batch_op:
        batch_op.drop_column("description")
        batch_op.drop_column("textile_style")
        batch_op.drop_column("fabric_material")
        batch_op.drop_column("pricing_status")
        batch_op.drop_column("pricing_source")
        batch_op.drop_column("currency")
        batch_op.drop_column("max_reference_price_paise")
        batch_op.drop_column("min_reference_price_paise")
        batch_op.drop_column("reference_price_paise")
