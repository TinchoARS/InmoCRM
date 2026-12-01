"""portals

Revision ID: 0012_portals
Revises: 0011_assistant
Create Date: 2026-12-01

Portales inmobiliarios: datos de la propiedad que piden los avisos (superficie cubierta,
ambientes, cocheras, antigüedad, expensas y coordenadas), la cuenta de la inmobiliaria en cada
portal, los avisos publicados desde el CRM y las consultas que llegan por el portal.
"""
from alembic import op
import sqlalchemy as sa

revision = "0012_portals"
down_revision = "0011_assistant"
branch_labels = None
depends_on = None

PROPERTY_COLUMNS = (
    ("covered_area_m2", sa.Float()),
    ("rooms", sa.Integer()),
    ("garages", sa.Integer()),
    ("age_years", sa.Integer()),
    ("expenses", sa.Float()),
    ("latitude", sa.Float()),
    ("longitude", sa.Float()),
)


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    for name, column_type in PROPERTY_COLUMNS:
        op.add_column("properties", sa.Column(name, column_type, nullable=True))

    op.create_table(
        "portal_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("portal", sa.String(20), nullable=False, unique=True),
        sa.Column("agency_code", sa.String(80), nullable=False),
        sa.Column("contact_name", sa.String(120), nullable=False),
        sa.Column("contact_email", sa.String(255), nullable=False),
        sa.Column("contact_phone", sa.String(30), nullable=False),
        sa.Column("default_plan", sa.String(60), nullable=True),
        sa.Column("associated", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("associated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("leads_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("leads_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("leads_next_page", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        *_timestamps(),
    )

    op.create_table(
        "portal_publications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "property_id", sa.Integer(), sa.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("portal", sa.String(20), nullable=False),
        sa.Column("listing_code", sa.String(60), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("plan", sa.String(60), nullable=False),
        sa.Column("title", sa.String(80), nullable=True),
        sa.Column("property_type_id", sa.String(20), nullable=False),
        sa.Column("location_id", sa.String(40), nullable=False),
        sa.Column("location_name", sa.String(200), nullable=True),
        sa.Column("portal_listing_id", sa.String(40), nullable=True),
        sa.Column("messages", sa.JSON(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("outdated", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("unpublished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("property_id", "portal", name="uq_portal_publications_property_portal"),
        sa.UniqueConstraint("portal", "listing_code", name="uq_portal_publications_portal_code"),
    )
    op.create_index("ix_portal_publications_property_id", "portal_publications", ["property_id"])
    op.create_index("ix_portal_publications_created_by_id", "portal_publications", ["created_by_id"])

    op.create_table(
        "portal_leads",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("portal", sa.String(20), nullable=False),
        sa.Column("external_id", sa.String(40), nullable=False),
        sa.Column("contact_type", sa.Integer(), nullable=True),
        sa.Column("listing_code", sa.String(60), nullable=True),
        sa.Column(
            "property_id", sa.Integer(), sa.ForeignKey("properties.id", ondelete="SET NULL"), nullable=True
        ),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("phone", sa.String(40), nullable=True),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("portal", "external_id", name="uq_portal_leads_portal_external"),
    )
    op.create_index("ix_portal_leads_property_id", "portal_leads", ["property_id"])
    op.create_index("ix_portal_leads_client_id", "portal_leads", ["client_id"])
    op.create_index("ix_portal_leads_received_at", "portal_leads", ["received_at"])


def downgrade() -> None:
    op.drop_table("portal_leads")
    op.drop_table("portal_publications")
    op.drop_table("portal_accounts")
    for name, _ in reversed(PROPERTY_COLUMNS):
        op.drop_column("properties", name)
