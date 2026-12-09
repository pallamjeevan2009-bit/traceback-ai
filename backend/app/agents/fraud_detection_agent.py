from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.agents.base import log_agent_execution
from app.models import FoundItem, FraudAlert, LostItem, OwnershipVerification


class FraudDetectionAgent:
    """
    Agent 7: Detects duplicate report submissions, suspicious rapid-fire reports,
    repeated ownership verification failures, and flags high-risk cases for admin review.
    """

    NAME = "FraudDetectionAgent"

    def inspect_report(
        self,
        db: Session,
        report_type: str,
        report: LostItem | FoundItem,
    ) -> list[FraudAlert]:
        def _run() -> list[FraudAlert]:
            alerts: list[FraudAlert] = []
            cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

            if report_type == "lost":
                recent = (
                    db.query(LostItem)
                    .filter(
                        LostItem.user_id == report.user_id,
                        LostItem.id != report.id,
                        LostItem.created_at >= cutoff,
                    )
                    .all()
                )
            else:
                recent = (
                    db.query(FoundItem)
                    .filter(
                        FoundItem.user_id == report.user_id,
                        FoundItem.id != report.id,
                        FoundItem.created_at >= cutoff,
                    )
                    .all()
                )

            # Duplicate check
            for prev in recent:
                if (
                    prev.item_name.strip().lower() == report.item_name.strip().lower()
                    and prev.category == report.category
                ):
                    alert = FraudAlert(
                        user_id=report.user_id,
                        report_type=report_type,
                        report_id=report.id,
                        risk_level="medium",
                        reason=f"Potential duplicate {report_type} submission for '{report.item_name}' within 24h.",
                        review_status="pending",
                    )
                    db.add(alert)
                    alerts.append(alert)
                    break

            # Burst submission check
            if len(recent) >= 5:
                alert = FraudAlert(
                    user_id=report.user_id,
                    report_type=report_type,
                    report_id=report.id,
                    risk_level="high",
                    reason=f"Unusual volume: {len(recent) + 1} {report_type} reports submitted in 24h.",
                    review_status="pending",
                )
                db.add(alert)
                alerts.append(alert)

            if alerts:
                db.commit()
            return alerts

        return log_agent_execution(
            db,
            self.NAME,
            f"inspect_{report_type}_report",
            f"{report_type}:{report.id}",
            _run,
        )

    def inspect_verification_attempt(
        self,
        db: Session,
        verification: OwnershipVerification,
    ) -> FraudAlert | None:
        def _run() -> FraudAlert | None:
            failed_count = (
                db.query(OwnershipVerification)
                .filter(
                    OwnershipVerification.claimant_id == verification.claimant_id,
                    OwnershipVerification.verification_status == "Verification Failed",
                )
                .count()
            )
            if verification.attempts >= verification.max_attempts or failed_count >= 2:
                existing = (
                    db.query(FraudAlert)
                    .filter(
                        FraudAlert.user_id == verification.claimant_id,
                        FraudAlert.report_id == verification.id,
                    )
                    .first()
                )
                if existing:
                    return existing
                alert = FraudAlert(
                    user_id=verification.claimant_id,
                    report_type="verification",
                    report_id=verification.id,
                    risk_level="high",
                    reason=(
                        f"Repeated verification failures detected (attempts={verification.attempts}, "
                        f"total_failed_claims={failed_count}). Escalated for admin review."
                    ),
                    review_status="pending",
                )
                db.add(alert)
                db.commit()
                db.refresh(alert)
                return alert
            return None

        return log_agent_execution(
            db,
            self.NAME,
            "inspect_verification_attempt",
            f"verification:{verification.id}",
            _run,
        )
