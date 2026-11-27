"""property image gallery

Revision ID: 0004_property_images
Revises: 0003_properties
Create Date: 2026-11-26

Reemplaza la imagen de portada única (`properties.cover_image_url`) por una galería.
Las portadas existentes se migran como primera foto de la galería, usando el mismo archivo
para las tres variantes.
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_property_images"
down_revision = "0003_properties"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "property_images",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "property_id",
            sa.Integer(),
            sa.ForeignKey("properties.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("original_key", sa.String(length=300), nullable=False),
        sa.Column("large_key", sa.String(length=300), nullable=False),
        sa.Column("thumb_key", sa.String(length=300), nullable=False),
        sa.Column("content_type", sa.String(length=50), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_property_images_property_id", "property_images", ["property_id"])

    # '/uploads/properties/abc.jpg' -> clave 'properties/abc.jpg'
    op.execute(
        """
        INSERT INTO property_images
            (property_id, position, original_key, large_key, thumb_key, content_type, size_bytes, width, height)
        SELECT id, 0,
               substr(cover_image_url, 10), substr(cover_image_url, 10), substr(cover_image_url, 10),
               'image/jpeg', 0, 0, 0
        FROM properties
        WHERE cover_image_url LIKE '/uploads/%'
        """
    )

    with op.batch_alter_table("properties") as batch:
        batch.drop_column("cover_image_url")


def downgrade() -> None:
    with op.batch_alter_table("properties") as batch:
        batch.add_column(sa.Column("cover_image_url", sa.String(length=500), nullable=True))

    op.execute(
        """
        UPDATE properties SET cover_image_url = (
            SELECT '/uploads/' || original_key FROM property_images
            WHERE property_images.property_id = properties.id
            ORDER BY position LIMIT 1
        )
        """
    )
    op.drop_index("ix_property_images_property_id", table_name="property_images")
    op.drop_table("property_images")
