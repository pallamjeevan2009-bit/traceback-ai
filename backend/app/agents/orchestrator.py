import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.agents.fraud_detection_agent import FraudDetectionAgent
from app.agents.image_intelligence_agent import ImageIntelligenceAgent
from app.agents.matchmaking_agent import MatchmakingAgent
from app.agents.notification_agent import NotificationAgent
from app.agents.report_analysis_agent import ReportAnalysisAgent
from app.models import FoundItem, LostItem

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    """
    Central coordinator executing the multi-agent pipeline:
    ReportAnalysisAgent -> ImageIntelligenceAgent -> MatchmakingAgent
    -> FraudDetectionAgent -> NotificationAgent
    """

    def __init__(self):
        self.report_agent = ReportAnalysisAgent()
        self.image_agent = ImageIntelligenceAgent()
        self.match_agent = MatchmakingAgent()
        self.fraud_agent = FraudDetectionAgent()
        self.notification_agent = NotificationAgent()

    def process_submitted_report(
        self,
        db: Session,
        report_type: str,
        report_id: str,
        raw_images_by_id: Optional[dict[str, bytes]] = None,
    ) -> dict:
        if report_type == "lost":
            report = db.query(LostItem).filter(LostItem.id == report_id).first()
        else:
            report = db.query(FoundItem).filter(FoundItem.id == report_id).first()

        if not report:
            return {"status": "not_found", "report_id": report_id}

        # 1. Analyze text & metadata
        self.report_agent.analyze_report(db, report_type, report)

        # 2. Analyze images & generate visual embeddings
        self.image_agent.process_report_images(
            db, report_type, report, raw_images_by_id=raw_images_by_id
        )

        # 3. Search opposite database & score matches
        matches = self.match_agent.find_matches_for_report(db, report_type, report)

        # 4. Run fraud detection checks
        alerts = self.fraud_agent.inspect_report(db, report_type, report)

        # 5. Notify users for viable matches
        for match in matches:
            try:
                self.notification_agent.notify_match_found(db, match)
            except Exception as exc:
                logger.warning("Notification dispatch failed for match %s: %s", match.id, exc)

        return {
            "status": "completed",
            "report_type": report_type,
            "report_id": report_id,
            "matches_found": len(matches),
            "fraud_alerts": len(alerts),
        }
