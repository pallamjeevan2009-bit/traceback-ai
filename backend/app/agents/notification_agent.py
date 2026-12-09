from sqlalchemy.orm import Session

from app.agents.base import log_agent_execution
from app.models import Match
from app.notifications.manager import dispatch_notification


class NotificationAgent:
    """
    Agent 5: Monitors matches and lifecycle events, deduplicates alerts,
    and sends real-time in-app + email notifications to relevant users.
    """

    NAME = "NotificationAgent"

    def notify_match_found(self, db: Session, match: Match) -> dict:
        def _run() -> dict:
            lost = match.lost_item
            found = match.found_item
            is_high = match.overall_score >= 70.0
            notif_type = "high_confidence_match" if is_high else "potential_match"
            title = (
                "High-Confidence Match Detected!"
                if is_high
                else "Potential Match Identified"
            )
            msg_claimant = (
                f"Good news! We found a possible match ({match.overall_score:.1f}% - {match.confidence_tier}) "
                f"for your missing {lost.item_name}. A report describing a similar item was submitted near "
                f"{found.found_location}. Please review the match and complete ownership verification."
            )
            dispatch_notification(
                db=db,
                user_id=lost.user_id,
                title=title,
                message=msg_claimant,
                notification_type=notif_type,
                related_entity_type="match",
                related_entity_id=match.id,
                dedup_key=f"match_claimant:{match.id}",
            )

            msg_finder = (
                f"A potential owner report matches the {found.item_name} you reported found "
                f"({match.overall_score:.1f}% match). Our verification system will confirm ownership before handover."
            )
            dispatch_notification(
                db=db,
                user_id=found.user_id,
                title="Potential Owner Found for Reported Item",
                message=msg_finder,
                notification_type=notif_type,
                related_entity_type="match",
                related_entity_id=match.id,
                dedup_key=f"match_finder:{match.id}",
            )
            return {"notified_users": [lost.user_id, found.user_id], "tier": match.confidence_tier}

        return log_agent_execution(
            db,
            self.NAME,
            "notify_match_found",
            f"match:{match.id}",
            _run,
        )
