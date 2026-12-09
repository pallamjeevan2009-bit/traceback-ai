"""Initial schema with pgvector indexes for PostgreSQL.

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa
from app.database.session import Base
from app import models  # noqa: F401

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_item_images_embedding_cosine "
            "ON item_images USING ivfflat (image_embedding vector_cosine_ops) WITH (lists = 50)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_item_embeddings_text_cosine "
            "ON item_embeddings USING ivfflat (text_embedding vector_cosine_ops) WITH (lists = 50)"
        )
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_item_embeddings_image_cosine "
            "ON item_embeddings USING ivfflat (image_embedding vector_cosine_ops) WITH (lists = 50)"
        )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
