import re
from typing import Any
from sqlalchemy.orm import Session
from app.agents.base import log_agent_execution
from app.ai.embeddings import generate_text_embedding
from app.ai.gemini_client import GeminiClient
from app.ai.vision import CATEGORIES
from app.models import FoundItem, ItemEmbedding, LostItem


class ReportAnalysisAgent:
    """
    Agent 1: Understands submitted reports, extracts structured characteristics,
    classifies items, detects missing information, and generates semantic text embeddings.
    """

    NAME = "ReportAnalysisAgent"

    def analyze_report(
        self,
        db: Session,
        report_type: str,
        report: LostItem | FoundItem,
    ) -> dict[str, Any]:
        def _run() -> dict[str, Any]:
            gemini = GeminiClient()
            missing_fields = []
            if not report.brand:
                missing_fields.append("brand")
            if len((report.description or "").strip()) < 20:
                missing_fields.append("detailed_description")

            extra_text = (
                report.distinctive_features
                if isinstance(report, LostItem)
                else (report.public_features or "")
            )
            full_text = (
                f"{report.item_name} {report.category} {report.colour} "
                f"{report.brand or ''} {report.description} {extra_text} "
                f"{report.city}"
            ).strip()

            extracted: dict[str, Any] = {
                "normalized_category": report.category if report.category in CATEGORIES else "Other",
                "extracted_colour": report.colour.lower(),
                "extracted_brand": report.brand,
                "keywords": sorted(set(re.findall(r"[a-z0-9]{3,}", full_text.lower())))[:20],
                "missing_information": missing_fields,
                "is_incomplete": len(missing_fields) >= 2 or len((report.description or "").strip()) < 12,
                "analysis_source": "dev_fallback",
            }

            if gemini.is_available:
                ai_res = gemini.generate_json(
                    "Extract structured characteristics from this lost/found item report as JSON: "
                    "{normalized_category, extracted_brand, extracted_colour, keywords (array), "
                    "distinctive_characteristics (array), missing_information (array), is_incomplete (bool)}.\n"
                    f"Report: name={report.item_name}, category={report.category}, colour={report.colour}, "
                    f"brand={report.brand}, desc={report.description}"
                )
                if ai_res:
                    extracted.update(ai_res)
                    extracted["analysis_source"] = "gemini_api"

            # Merge into report.ai_extracted_features without overwriting image analysis
            existing_ai = dict(report.ai_extracted_features or {})
            existing_ai.update(extracted)
            report.ai_extracted_features = existing_ai
            db.add(report)

            # Generate and store semantic text embedding
            text_vec = generate_text_embedding(full_text)
            emb = (
                db.query(ItemEmbedding)
                .filter(
                    ItemEmbedding.report_type == report_type,
                    ItemEmbedding.report_id == report.id,
                )
                .first()
            )
            if not emb:
                emb = ItemEmbedding(
                    report_type=report_type,
                    report_id=report.id,
                    text_embedding=text_vec,
                )
                db.add(emb)
            else:
                emb.text_embedding = text_vec
            db.commit()
            return extracted

        return log_agent_execution(
            db,
            self.NAME,
            f"analyze_{report_type}_report",
            f"{report_type}:{report.id}",
            _run,
        )
