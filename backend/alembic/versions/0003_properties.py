"""properties table

Revision ID: 0003_properties
Revises: 0002_clients
Create Date: 2026-08-22
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_properties"
down_revision = "0002_clients"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "properties",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("address", sa.String(length=180), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False, server_default="Buenos Aires"),
        sa.Column("operation_type", sa.String(length=30), nullable=False),
        sa.Column("property_type", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="disponible"),
        sa.Column("price", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="USD"),
        sa.Column("bedrooms", sa.Integer(), nullable=True),
        sa.Column("bathrooms", sa.Integer(), nullable=True),
        sa.Column("area_m2", sa.Float(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("cover_image_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_properties_title", "properties", ["title"])
    op.create_index("ix_properties_address", "properties", ["address"])
    op.create_index("ix_properties_city", "properties", ["city"])
    op.create_index("ix_properties_operation_type", "properties", ["operation_type"])
    op.create_index("ix_properties_property_type", "properties", ["property_type"])
    op.create_index("ix_properties_status", "properties", ["status"])


def downgrade() -> None:
    op.drop_index("ix_properties_status", table_name="properties")
    op.drop_index("ix_properties_property_type", table_name="properties")
    op.drop_index("ix_properties_operation_type", table_name="properties")
    op.drop_index("ix_properties_city", table_name="properties")
    op.drop_index("ix_properties_address", table_name="properties")
    op.drop_index("ix_properties_title", table_name="properties")
    op.drop_table("properties")
