"""google calendar

Revision ID: 0009_google_calendar
Revises: 0008_client_owner_shares
Create Date: 2026-11-27

Cada usuario puede conectar su Google Calendar (google_calendar_connections, refresh token
cifrado) y la cola de eventos por borrar. Las visitas guardan el id del evento creado y en el calendario de quién está.
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_google_calendar"
down_revision = "0008_client_owner_shares"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "google_calendar_connections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("google_email", sa.String(255), nullable=True),
        sa.Column("refresh_token_encrypted", sa.Text(), nullable=False),
        sa.Column("calendar_id", sa.String(255), nullable=False, server_default="primary"),
        sa.Column("reminder_minutes", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="conectado"),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index(
        "ix_google_calendar_connections_user_id", "google_calendar_connections", ["user_id"], unique=True
    )

    op.create_table(
        "google_pending_deletions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_id", sa.String(1024), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_google_pending_deletions_user_id", "google_pending_deletions", ["user_id"])

    with op.batch_alter_table("visits") as batch:
        batch.add_column(sa.Column("google_event_id", sa.String(1024), nullable=True))
        batch.add_column(sa.Column("google_event_owner_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("google_sync_error", sa.Text(), nullable=True))
        batch.create_foreign_key(
            "fk_visits_google_event_owner_id_users", "users", ["google_event_owner_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_index("ix_visits_google_event_owner_id", ["google_event_owner_id"])


def downgrade() -> None:
    with op.batch_alter_table("visits") as batch:
        batch.drop_index("ix_visits_google_event_owner_id")
        batch.drop_constraint("fk_visits_google_event_owner_id_users", type_="foreignkey")
        batch.drop_column("google_sync_error")
        batch.drop_column("google_event_owner_id")
        batch.drop_column("google_event_id")
    op.drop_index("ix_google_pending_deletions_user_id", table_name="google_pending_deletions")
    op.drop_table("google_pending_deletions")
    op.drop_index("ix_google_calendar_connections_user_id", table_name="google_calendar_connections")
    op.drop_table("google_calendar_connections")
