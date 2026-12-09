import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session
from app.agents.base import log_agent_execution
from app.models import Match, RecoveryCase, User
from app.notifications.manager import dispatch_notification

RECOVERY_STAGES = [
    "Match Identified",
    "User Notified",
    "Claim Submitted",
    "Ownership Verification",
    "Verification Approved",
    "Handover Scheduled",
    "Item Handed Over",
    "Recovery Confirmed",
    "Case Closed",
]


class RecoveryCoordinationAgent:
    """
    Agent 6: Coordinates recovery workflows, suggests safe public handover locations,
    assigns recovery agents, tracks 9-stage progress, and handles dual confirmation & closure.
    """

    NAME = "RecoveryCoordinationAgent"

    def suggest_safe_locations(self, found_location: str, city: str) -> list[str]:
        base = found_location or "Campus / Facility"
        city_label = city or "Local Area"
        return [
            f"Main Security / Lost & Found Desk near {base}",
            f"Central Administration Reception, {city_label}",
            f"Public Police / Community Help Kiosk, {city_label}",
        ]

    def initiate_recovery_case(
        self,
        db: Session,
        match: Match,
        initial_stage: str = "Verification Approved",
    ) -> RecoveryCase:
        def _run() -> RecoveryCase:
            existing = db.query(RecoveryCase).filter(RecoveryCase.match_id == match.id).first()
            if existing:
                return existing

            lost = match.lost_item
            found = match.found_item

            # Auto-assign an available recovery agent (preferring same organization if any)
            agent_query = db.query(User).filter(User.role == "recovery_agent", User.is_active.is_(True))
            if found.organization_id:
                org_agent = agent_query.filter(User.organization_id == found.organization_id).first()
                agent = org_agent or agent_query.first()
            else:
                agent = agent_query.first()

            suggestions = self.suggest_safe_locations(found.found_location, found.city)
            now_iso = datetime.now(timezone.utc).isoformat()
            timeline = [
                {"stage": "Match Identified", "timestamp": now_iso, "note": f"Match score {match.overall_score:.1f}%"},
                {"stage": "User Notified", "timestamp": now_iso, "note": "Parties notified"},
                {"stage": "Claim Submitted", "timestamp": now_iso, "note": "Claimant initiated verification"},
                {"stage": "Ownership Verification", "timestamp": now_iso, "note": "Verification evaluated"},
                {"stage": initial_stage, "timestamp": now_iso, "note": "Recovery Coordination Agent opened case"},
            ]

            case = RecoveryCase(
                case_code=f"RCV-{uuid.uuid4().hex[:8].upper()}",
                match_id=match.id,
                claimant_id=lost.user_id,
                finder_id=found.user_id,
                assigned_agent_id=agent.id if agent else None,
                handover_location=suggestions[0],
                suggested_locations=suggestions,
                recovery_status=initial_stage,
                timeline=timeline,
                messages=[
                    {
                        "sender_role": "ai_agent",
                        "sender_name": "Recovery Coordination Agent",
                        "message": f"Case created. Suggested safe handover spot: {suggestions[0]}.",
                        "timestamp": now_iso,
                    }
                ],
            )
            db.add(case)
            db.commit()
            db.refresh(case)

            if agent:
                dispatch_notification(
                    db=db,
                    user_id=agent.id,
                    title="New Recovery Case Assigned",
                    message=f"You have been assigned recovery case {case.case_code} for {found.item_name}.",
                    notification_type="recovery_agent_assigned",
                    related_entity_type="recovery",
                    related_entity_id=case.id,
                    dedup_key=f"agent_assign:{case.id}:{agent.id}",
                )
            return case

        return log_agent_execution(
            db,
            self.NAME,
            "initiate_recovery_case",
            f"match:{match.id}",
            _run,
        )

    def validate_transition(self, current_stage: str, next_stage: str) -> bool:
        if next_stage not in RECOVERY_STAGES:
            return False
        if next_stage == current_stage:
            return True
        cur_idx = RECOVERY_STAGES.index(current_stage) if current_stage in RECOVERY_STAGES else 0
        nxt_idx = RECOVERY_STAGES.index(next_stage)
        return nxt_idx >= cur_idx
