from sqlalchemy.orm import Session

from app.agents.base import log_agent_execution
from app.core.config import get_settings
from app.matching.engine import (
    fetch_vector_candidates_local,
    fetch_vector_candidates_pgvector,
    score_candidate_pair,
)
from app.models import FoundItem, ItemEmbedding, LostItem, Match


class MatchmakingAgent:
    """
    Agent 3: Searches opposite-side reports using vector similarity + attribute
    scoring, calculates 7-dimension match confidence, ranks candidates, and saves matches.
    """

    NAME = "MatchmakingAgent"

    def find_matches_for_report(
        self,
        db: Session,
        report_type: str,
        report: LostItem | FoundItem,
    ) -> list[Match]:
        def _run() -> list[Match]:
            settings = get_settings()
            source_emb = (
                db.query(ItemEmbedding)
                .filter(
                    ItemEmbedding.report_type == report_type,
                    ItemEmbedding.report_id == report.id,
                )
                .first()
            )

            if report_type == "lost":
                assert isinstance(report, LostItem)
                query = db.query(FoundItem).filter(
                    FoundItem.status.in_(["available", "matched"]),
                    FoundItem.user_id != report.user_id,
                )
                if source_emb and source_emb.text_embedding:
                    top_ids = (
                        fetch_vector_candidates_pgvector(db, "lost", source_emb.text_embedding, limit=40)
                        if settings.is_postgres
                        else fetch_vector_candidates_local(db, "lost", source_emb.text_embedding, limit=40)
                    )
                    if top_ids:
                        query = query.filter(FoundItem.id.in_(top_ids))
                candidates = query.all()
            else:
                assert isinstance(report, FoundItem)
                query = db.query(LostItem).filter(
                    LostItem.status.in_(["open", "matched"]),
                    LostItem.user_id != report.user_id,
                )
                if source_emb and source_emb.text_embedding:
                    top_ids = (
                        fetch_vector_candidates_pgvector(db, "found", source_emb.text_embedding, limit=40)
                        if settings.is_postgres
                        else fetch_vector_candidates_local(db, "found", source_emb.text_embedding, limit=40)
                    )
                    if top_ids:
                        query = query.filter(LostItem.id.in_(top_ids))
                candidates = query.all()

            created_or_updated: list[Match] = []
            for cand in candidates:
                lost_item = report if report_type == "lost" else cand
                found_item = cand if report_type == "lost" else report

                lost_emb = (
                    source_emb
                    if report_type == "lost"
                    else db.query(ItemEmbedding)
                    .filter(
                        ItemEmbedding.report_type == "lost",
                        ItemEmbedding.report_id == lost_item.id,
                    )
                    .first()
                )
                found_emb = (
                    source_emb
                    if report_type == "found"
                    else db.query(ItemEmbedding)
                    .filter(
                        ItemEmbedding.report_type == "found",
                        ItemEmbedding.report_id == found_item.id,
                    )
                    .first()
                )

                scores = score_candidate_pair(lost_item, found_item, lost_emb, found_emb)
                if scores["overall_score"] < settings.MATCH_MIN_THRESHOLD:
                    continue

                existing = (
                    db.query(Match)
                    .filter(
                        Match.lost_item_id == lost_item.id,
                        Match.found_item_id == found_item.id,
                    )
                    .first()
                )
                if existing:
                    for key, val in scores.items():
                        setattr(existing, key, val)
                    match_row = existing
                else:
                    match_row = Match(
                        lost_item_id=lost_item.id,
                        found_item_id=found_item.id,
                        status="pending",
                        **scores,
                    )
                    db.add(match_row)

                if lost_item.status == "open":
                    lost_item.status = "matched"
                if found_item.status == "available":
                    found_item.status = "matched"

                db.commit()
                db.refresh(match_row)
                created_or_updated.append(match_row)

            created_or_updated.sort(key=lambda m: m.overall_score, reverse=True)
            return created_or_updated

        return log_agent_execution(
            db,
            self.NAME,
            f"find_matches_for_{report_type}",
            f"{report_type}:{report.id}",
            _run,
        )
