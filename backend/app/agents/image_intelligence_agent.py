from typing import Any
from sqlalchemy.orm import Session
from app.agents.base import log_agent_execution
from app.ai.embeddings import generate_image_embedding
from app.ai.vision import analyze_item_image
from app.models import FoundItem, ItemEmbedding, ItemImage, LostItem
from app.services.storage import StorageService


class ImageIntelligenceAgent:
    """
    Agent 2: Analyzes uploaded item images, detects object category & dominant colours,
    extracts visual characteristics/OCR, and stores 512-d image embeddings in pgvector/DB.
    """

    NAME = "ImageIntelligenceAgent"

    def process_report_images(
        self,
        db: Session,
        report_type: str,
        report: LostItem | FoundItem,
        raw_images_by_id: dict[str, bytes] | None = None,
    ) -> dict[str, Any]:
        def _run() -> dict[str, Any]:
            images = (
                db.query(ItemImage)
                .filter(
                    ItemImage.report_type == report_type,
                    ItemImage.report_id == report.id,
                )
                .all()
            )
            if not images:
                return {"processed_count": 0, "status": "no_images"}

            storage = StorageService()
            aggregated_colors: list[str] = []
            aggregated_traits: list[str] = []
            primary_embedding: list[float] | None = None
            source = "dev_fallback"

            for img_row in images:
                img_bytes = (raw_images_by_id or {}).get(img_row.id)
                if not img_bytes:
                    img_bytes = storage.load_image_bytes(img_row.image_url)
                if not img_bytes:
                    continue

                analysis = analyze_item_image(
                    img_bytes,
                    hint_name=report.item_name,
                    hint_category=report.category,
                )
                embedding = generate_image_embedding(img_bytes)

                img_row.analysis_json = analysis
                img_row.image_embedding = embedding
                db.add(img_row)

                if primary_embedding is None:
                    primary_embedding = embedding
                source = analysis.get("analysis_source", source)
                if analysis.get("primary_color"):
                    aggregated_colors.append(str(analysis["primary_color"]))
                for sc in analysis.get("secondary_colors") or []:
                    aggregated_colors.append(str(sc))
                for tr in analysis.get("distinctive_characteristics") or []:
                    aggregated_traits.append(str(tr))

            if primary_embedding is not None:
                emb_row = (
                    db.query(ItemEmbedding)
                    .filter(
                        ItemEmbedding.report_type == report_type,
                        ItemEmbedding.report_id == report.id,
                    )
                    .first()
                )
                if not emb_row:
                    emb_row = ItemEmbedding(
                        report_type=report_type,
                        report_id=report.id,
                        image_embedding=primary_embedding,
                    )
                    db.add(emb_row)
                else:
                    emb_row.image_embedding = primary_embedding

            existing_ai = dict(report.ai_extracted_features or {})
            existing_ai["image_analysis_source"] = source
            existing_ai["detected_colors"] = list(dict.fromkeys(aggregated_colors))
            existing_ai["visual_characteristics"] = list(dict.fromkeys(aggregated_traits))
            if len(aggregated_colors) > 1:
                existing_ai["secondary_colors"] = aggregated_colors[1:]
            report.ai_extracted_features = existing_ai
            db.add(report)
            db.commit()

            return {
                "processed_count": len(images),
                "analysis_source": source,
                "detected_colors": existing_ai.get("detected_colors", []),
            }

        return log_agent_execution(
            db,
            self.NAME,
            f"process_{report_type}_images",
            f"{report_type}:{report.id}",
            _run,
        )
