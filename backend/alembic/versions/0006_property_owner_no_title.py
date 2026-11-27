"""property owner and no title

Revision ID: 0006_property_owner_no_title
Revises: 0005_user_token_version
Create Date: 2026-11-26

- `properties.created_by_id`: usuario que cargó la propiedad (null en las existentes y si se
  borra el usuario).
- Se elimina `properties.title`: la propiedad se identifica por su dirección. Al bajar la
  migración se recrea con la dirección como valor.
"""
from alembic import op
import sqlalchemy as sa

revision = "0006_property_owner_no_title"
down_revision = "0005_user_token_version"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("properties") as batch:
        batch.add_column(sa.Column("created_by_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_properties_created_by_id_users", "users", ["created_by_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_index("ix_properties_created_by_id", ["created_by_id"])
        batch.drop_index("ix_properties_title")
        batch.drop_column("title")


def downgrade() -> None:
    with op.batch_alter_table("properties") as batch:
        batch.add_column(sa.Column("title", sa.String(length=160), nullable=True))
    op.execute("UPDATE properties SET title = address")
    with op.batch_alter_table("properties") as batch:
        batch.alter_column("title", existing_type=sa.String(length=160), nullable=False)
        batch.create_index("ix_properties_title", ["title"])
        batch.drop_index("ix_properties_created_by_id")
        batch.drop_constraint("fk_properties_created_by_id_users", type_="foreignkey")
        batch.drop_column("created_by_id")
