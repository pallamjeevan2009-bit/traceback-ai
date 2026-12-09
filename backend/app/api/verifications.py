from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.fraud_detection_agent import FraudDetectionAgent
from app.agents.ownership_verification_agent import OwnershipVerificationAgent
from app.agents.recovery_coordination_agent import RecoveryCoordinationAgent
from app.database.session import get_db
from app.models import Match, OwnershipVerification, User
from app.notifications.manager import dispatch_notification
from app.schemas.schemas import VerificationReviewRequest, VerificationSubmitRequest
from app.security.dependencies import get_current_user, require_roles

router = APIRouter(prefix="/api/verification", tags=["Ownership Verification"])


def _serialize_verification(v: OwnershipVerification, viewer: User) -> dict:
    # NEVER return encrypted_reference_data or hidden answers to claimant!
    is_admin = viewer.role == "admin"
    return {
        "id": v.id,
        "match_id": v.match_id,
        "claimant_id": v.claimant_id,
        "questions": v.questions,
        "submitted_answers": v.submitted_answers,
        "verification_status": v.verification_status,
        "confidence_score": v.confidence_score if (is_admin or v.verification_status != "Pending Verification") else None,
        "ai_assessment": v.ai_assessment if is_admin else (
            {"reasoning": v.ai_assessment.get("reasoning")} if v.ai_assessment else None
        ),
        "attempts": v.attempts,
        "max_attempts": v.max_attempts,
        "reviewed_by": v.reviewed_by,
        "reviewer_notes": v.reviewer_notes,
        "created_at": v.created_at,
        "updated_at": v.updated_at,
    }


@router.get("")
def list_verifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(OwnershipVerification)
    if current_user.role not in ("admin", "org_manager"):
        query = query.filter(OwnershipVerification.claimant_id == current_user.id)
    rows = query.order_by(OwnershipVerification.created_at.desc()).all()
    return [_serialize_verification(r, current_user) for r in rows]


@router.post("/{match_id}/start")
def start_verification(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found.")
    if match.lost_item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the lost-item claimant can start verification.")

    agent = OwnershipVerificationAgent()
    verification = agent.create_verification_challenge(db, match, current_user.id)
    match.status = "accepted"
    db.commit()

    dispatch_notification(
        db=db,
        user_id=current_user.id,
        title="Ownership Verification Requested",
        message=f"Answer the private verification questions for match {match.found_item.report_code} to confirm ownership.",
        notification_type="verification_requested",
        related_entity_type="verification",
        related_entity_id=verification.id,
        dedup_key=f"verif_start:{verification.id}",
    )
    return _serialize_verification(verification, current_user)


@router.get("/{verification_id}")
def get_verification(
    verification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.query(OwnershipVerification).filter(OwnershipVerification.id == verification_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Verification record not found.")
    if v.claimant_id != current_user.id and current_user.role not in ("admin", "org_manager"):
        raise HTTPException(status_code=403, detail="Access denied.")
    return _serialize_verification(v, current_user)


@router.post("/{verification_id}/submit")
def submit_verification_answers(
    verification_id: str,
    payload: VerificationSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.query(OwnershipVerification).filter(OwnershipVerification.id == verification_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Verification record not found.")
    if v.claimant_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Access denied.")
    if v.verification_status in ("Verification Successful", "Verification Failed"):
        raise HTTPException(
            status_code=400,
            detail=f"Verification is already finalized as '{v.verification_status}'.",
        )
    if v.attempts >= v.max_attempts:
        v.verification_status = "Verification Failed"
        db.commit()
        raise HTTPException(status_code=400, detail="Maximum verification attempts exceeded.")

    v.verification_status = "Verification In Progress"
    db.commit()

    agent = OwnershipVerificationAgent()
    updated = agent.evaluate_answers(
        db,
        v,
        [{"id": a.id, "answer": a.answer} for a in payload.answers],
    )

    if updated.verification_status in ("Verification Failed", "Manual Review Required"):
        FraudDetectionAgent().inspect_verification_attempt(db, updated)

    if updated.verification_status == "Verification Successful":
        RecoveryCoordinationAgent().initiate_recovery_case(
            db, updated.match, initial_stage="Verification Approved"
        )
        dispatch_notification(
            db=db,
            user_id=updated.claimant_id,
            title="Ownership Verification Completed",
            message="Your ownership verification succeeded! A recovery case has been created for safe handover.",
            notification_type="verification_completed",
            related_entity_type="verification",
            related_entity_id=updated.id,
        )
    elif updated.verification_status == "Verification Failed":
        dispatch_notification(
            db=db,
            user_id=updated.claimant_id,
            title="Ownership Verification Rejected",
            message="Verification did not meet ownership criteria and has been flagged for administrator review.",
            notification_type="verification_rejected",
            related_entity_type="verification",
            related_entity_id=updated.id,
        )

    return _serialize_verification(updated, current_user)


@router.post("/{verification_id}/review")
def review_verification(
    verification_id: str,
    payload: VerificationReviewRequest,
    admin_user: User = Depends(require_roles(["admin", "org_manager"])),
    db: Session = Depends(get_db),
):
    v = db.query(OwnershipVerification).filter(OwnershipVerification.id == verification_id).first()
    if not v:
        raise HTTPException(status_code=404, detail="Verification record not found.")

    v.reviewed_by = admin_user.id
    v.reviewer_notes = payload.notes
    if payload.decision == "approve":
        v.verification_status = "Verification Successful"
        db.commit()
        RecoveryCoordinationAgent().initiate_recovery_case(
            db, v.match, initial_stage="Verification Approved"
        )
        dispatch_notification(
            db=db,
            user_id=v.claimant_id,
            title="Ownership Verification Approved by Reviewer",
            message="An administrator approved your ownership verification. Proceed to schedule handover.",
            notification_type="verification_completed",
            related_entity_type="verification",
            related_entity_id=v.id,
        )
    else:
        v.verification_status = "Verification Failed"
        db.commit()
        dispatch_notification(
            db=db,
            user_id=v.claimant_id,
            title="Ownership Verification Rejected",
            message=f"Reviewer declined ownership verification. {payload.notes or ''}".strip(),
            notification_type="verification_rejected",
            related_entity_type="verification",
            related_entity_id=v.id,
        )

    db.refresh(v)
    return _serialize_verification(v, admin_user)
