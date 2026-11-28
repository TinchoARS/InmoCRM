"""client-property relations

Revision ID: 0007_client_property_relations
Revises: 0006_property_owner_no_title
Create Date: 2026-11-26

Semana 4: intereses (uno por cliente y propiedad), visitas con responsable, propuestas e
historial de actividades. Intereses, visitas y propuestas se borran con el cliente o la
propiedad; las actividades se conservan con cliente, propiedad o usuario en null.
"""
from alembic import op
import sqlalchemy as sa

revision = "0007_client_property_relations"
down_revision = "0006_property_owner_no_title"
branch_labels = None
depends_on = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def _relation_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), nullable=False),
        sa.Column("property_id", sa.Integer(), sa.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False),
    ]


def _user_column(name: str) -> sa.Column:
    return sa.Column(name, sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)


def _indexes(table: str, columns: list[str]) -> None:
    for column in columns:
        op.create_index(f"ix_{table}_{column}", table, [column])


def upgrade() -> None:
    op.create_table(
        "interests",
        *_relation_columns(),
        sa.Column("level", sa.String(10), nullable=False, server_default="medio"),
        sa.Column("notes", sa.Text(), nullable=True),
        _user_column("created_by_id"),
        *_timestamps(),
        sa.UniqueConstraint("client_id", "property_id", name="uq_interests_client_property"),
    )
    _indexes("interests", ["client_id", "property_id", "created_by_id"])

    op.create_table(
        "visits",
        *_relation_columns(),
        _user_column("assigned_to_id"),
        _user_column("created_by_id"),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("status", sa.String(20), nullable=False, server_default="programada"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("feedback", sa.Text(), nullable=True),
        *_timestamps(),
    )
    _indexes("visits", ["client_id", "property_id", "assigned_to_id", "created_by_id", "scheduled_at", "status"])

    op.create_table(
        "proposals",
        *_relation_columns(),
        sa.Column("amount", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(10), nullable=False, server_default="USD"),
        sa.Column("status", sa.String(20), nullable=False, server_default="pendiente"),
        sa.Column("notes", sa.Text(), nullable=True),
        _user_column("created_by_id"),
        *_timestamps(),
    )
    _indexes("proposals", ["client_id", "property_id", "created_by_id", "status"])

    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="SET NULL"), nullable=True),
        sa.Column("property_id", sa.Integer(), sa.ForeignKey("properties.id", ondelete="SET NULL"), nullable=True),
        _user_column("user_id"),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    _indexes("activities", ["kind", "client_id", "property_id", "user_id", "occurred_at"])


def downgrade() -> None:
    for table in ("activities", "proposals", "visits", "interests"):
        op.drop_table(table)
