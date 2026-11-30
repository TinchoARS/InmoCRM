"""activity admin_only

Revision ID: 0010_activity_admin_only
Revises: 0009_google_calendar
Create Date: 2026-11-30

El historial de un cliente borrado pasa a ser solo para administradores (antes quedaba visible
para todos al perder el vínculo con el cliente).
"""
from alembic import op
import sqlalchemy as sa

revision = "0010_activity_admin_only"
down_revision = "0009_google_calendar"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("activities") as batch:
        batch.add_column(sa.Column("admin_only", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("activities") as batch:
        batch.drop_column("admin_only")
