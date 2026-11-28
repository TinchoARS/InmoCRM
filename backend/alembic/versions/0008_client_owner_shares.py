"""client owner and shares

Revision ID: 0008_client_owner_shares
Revises: 0007_client_property_relations
Create Date: 2026-11-27

Cada cliente le pertenece a quien lo carga (owner_id) y se puede compartir con compañeros
(client_shares). Los clientes que ya existían quedan a nombre del primer admin.

Tipos: comprador, inquilino y propietario (vendedor e inversionista pasan a comprador).
Propiedades: properties.owner_client_id, el cliente propietario (null si no tiene).
Orígenes: web, zonaprop, facebook, whatsapp, referido (portal → zonaprop, walk_in → referido,
otro → web). El downgrade no revierte esos valores.
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_client_owner_shares"
down_revision = "0007_client_property_relations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("clients") as batch:
        batch.add_column(sa.Column("owner_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_clients_owner_id_users", "users", ["owner_id"], ["id"], ondelete="SET NULL")
        batch.create_index("ix_clients_owner_id", ["owner_id"])

    op.create_table(
        "client_shares",
        sa.Column("client_id", sa.Integer(), sa.ForeignKey("clients.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_client_shares_user_id", "client_shares", ["user_id"])

    with op.batch_alter_table("properties") as batch:
        batch.add_column(sa.Column("owner_client_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_properties_owner_client_id_clients", "clients", ["owner_client_id"], ["id"], ondelete="SET NULL"
        )
        batch.create_index("ix_properties_owner_client_id", ["owner_client_id"])

    op.execute(
        "UPDATE clients SET owner_id = (SELECT MIN(id) FROM users WHERE role = 'admin') WHERE owner_id IS NULL"
    )
    op.execute(
        "UPDATE clients SET client_type = 'comprador' "
        "WHERE client_type NOT IN ('comprador', 'inquilino', 'propietario')"
    )
    op.execute("UPDATE clients SET source = 'zonaprop' WHERE source = 'portal'")
    op.execute("UPDATE clients SET source = 'referido' WHERE source = 'walk_in'")
    op.execute(
        "UPDATE clients SET source = 'web' "
        "WHERE source NOT IN ('web', 'zonaprop', 'facebook', 'whatsapp', 'referido')"
    )


def downgrade() -> None:
    with op.batch_alter_table("properties") as batch:
        batch.drop_index("ix_properties_owner_client_id")
        batch.drop_constraint("fk_properties_owner_client_id_clients", type_="foreignkey")
        batch.drop_column("owner_client_id")
    op.drop_index("ix_client_shares_user_id", table_name="client_shares")
    op.drop_table("client_shares")
    with op.batch_alter_table("clients") as batch:
        batch.drop_index("ix_clients_owner_id")
        batch.drop_constraint("fk_clients_owner_id_users", type_="foreignkey")
        batch.drop_column("owner_id")
