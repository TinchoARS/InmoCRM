"""user token version and employee default role

Revision ID: 0005_user_token_version
Revises: 0004_property_images
Create Date: 2026-11-26

- `users.token_version`: se incrementa al cambiar la contraseña e invalida los tokens anteriores.
- El rol por defecto en la base pasa a `empleado` (antes `admin`), igual que en el modelo.
  No modifica los usuarios existentes.
"""
from alembic import op
import sqlalchemy as sa

revision = "0005_user_token_version"
down_revision = "0004_property_images"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
        batch.alter_column("role", existing_type=sa.String(length=50), server_default="empleado")


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.alter_column("role", existing_type=sa.String(length=50), server_default="admin")
        batch.drop_column("token_version")
