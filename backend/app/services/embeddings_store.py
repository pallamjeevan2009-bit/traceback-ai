from typing import Optional

from sqlalchemy.orm import Session

from app.models import ItemEmbedding


def upsert_item_embedding(
    db: Session,
    report_type: str,
    report_id: str,
    *,
    text_embedding: Optional[list[float]] = None,
    image_embedding: Optional[list[float]] = None,
) -> ItemEmbedding:
    """Create or update the embedding row for a lost or found report."""
    emb = (
        db.query(ItemEmbedding)
        .filter(
            ItemEmbedding.report_type == report_type,
            ItemEmbedding.report_id == report_id,
        )
        .first()
    )
    if not emb:
        emb = ItemEmbedding(
            report_type=report_type,
            report_id=report_id,
            text_embedding=text_embedding,
            image_embedding=image_embedding,
        )
        db.add(emb)
    else:
        if text_embedding is not None:
            emb.text_embedding = text_embedding
        if image_embedding is not None:
            emb.image_embedding = image_embedding
    return emb
