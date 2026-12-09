from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.recovery_coordination_agent import RECOVERY_STAGES, RecoveryCoordinationAgent
from app.database.session import get_db
from app.models import Match, OwnershipVerification, RecoveryCase, User
from app.notifications.manager import dispatch_notification
from app.schemas.schemas import (
    RecoveryCreateRequest,
    RecoveryMessageRequest,
    RecoveryStatusUpdateRequest,
)
from app.security.dependencies import get_current_user
from app.security.sanitizers import sanitize_text

router = APIRouter(prefix="/api/recovery", tags=["Recovery & Handover"])


def _serialize_case(case: RecoveryCase, db: Session) -> dict:
    claimant = db.query(User).filter(User.id == case.claimant_id).first()
    finder = db.query(User).filter(User.id == case.finder_id).first()
    agent = db.query(User).filter(User.id == case.assigned_agent_id).first() if case.assigned_agent_id else None
    found_item = case.match.found_item if case.match else None
    lost_item = case.match.lost_item if case.match else None

    return {
        "id": case.id,
        "case_code": case.case_code,
        "match_id": case.match_id,
        "claimant_id": case.claimant_id,
        "claimant_name": claimant.full_name if claimant else "Claimant",
        "finder_id": case.finder_id,
        "finder_name": finder.full_name if finder else "Finder",
        "assigned_agent_id": case.assigned_agent_id,
        "assigned_agent_name": agent.full_name if agent else "Unassigned",
        "item_name": found_item.item_name if found_item else (lost_item.item_name if lost_item else "Item"),
        "category": found_item.category if found_item else None,
        "storage_location": found_item.storage_location if found_item else None,
        "handover_location": case.handover_location,
        "suggested_locations": case.suggested_locations or [],
        "scheduled_at": case.scheduled_at,
        "recovery_status": case.recovery_status,
        "claimant_confirmed": case.claimant_confirmed,
        "finder_confirmed": case.finder_confirmed,
        "agent_confirmed": case.agent_confirmed,
        "timeline": case.timeline or [],
        "messages": case.messages or [],
        "stages": RECOVERY_STAGES,
        "created_at": case.created_at,
        "completed_at": case.completed_at,
    }


def _ensure_case_access(case: RecoveryCase, user: User):
    allowed = (
        user.id in (case.claimant_id, case.finder_id, case.assigned_agent_id)
        or user.role in ("admin", "org_manager", "recovery_agent")
    )
    if not allowed:
        raise HTTPException(status_code=403, detail="Access denied to this recovery case.")


@router.post("", status_code=201)
def create_recovery_case(
    payload: RecoveryCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == payload.match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found.")
    if (
        match.lost_item.user_id != current_user.id
        and match.found_item.user_id != current_user.id
        and current_user.role not in ("admin", "org_manager", "recovery_agent")
    ):
        raise HTTPException(status_code=403, detail="Not authorized to create recovery for this match.")

    verif = (
        db.query(OwnershipVerification)
        .filter(
            OwnershipVerification.match_id == match.id,
            OwnershipVerification.verification_status == "Verification Successful",
        )
        .first()
    )
    if not verif and current_user.role not in ("admin", "org_manager"):
        raise HTTPException(
            status_code=400,
            detail="Ownership verification must be approved before initiating recovery.",
        )

    agent = RecoveryCoordinationAgent()
    case = agent.initiate_recovery_case(db, match)
    if payload.handover_location:
        case.handover_location = sanitize_text(payload.handover_location)
    if payload.scheduled_at:
        case.scheduled_at = payload.scheduled_at
        case.recovery_status = "Handover Scheduled"
        timeline = list(case.timeline or [])
        timeline.append({
            "stage": "Handover Scheduled",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "note": f"Scheduled at {case.handover_location}",
        })
        case.timeline = timeline
    db.commit()
    db.refresh(case)
    return _serialize_case(case, db)


@router.get("")
def list_recovery_cases(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(RecoveryCase)
    if current_user.role == "admin":
        pass
    elif current_user.role == "recovery_agent":
        query = query.filter(
            (RecoveryCase.assigned_agent_id == current_user.id)
            | (RecoveryCase.assigned_agent_id.is_(None))
        )
    elif current_user.role == "org_manager" and current_user.organization_id:
        query = query.join(Match).join(Match.found_item).filter(
            (RecoveryCase.claimant_id == current_user.id)
            | (RecoveryCase.finder_id == current_user.id)
            | (Match.found_item.has(organization_id=current_user.organization_id))
        )
    else:
        query = query.filter(
            (RecoveryCase.claimant_id == current_user.id)
            | (RecoveryCase.finder_id == current_user.id)
        )
    cases = query.order_by(RecoveryCase.created_at.desc()).all()
    return [_serialize_case(c, db) for c in cases]


@router.get("/{case_id}")
def get_recovery_case(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(RecoveryCase).filter(RecoveryCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Recovery case not found.")
    _ensure_case_access(case, current_user)
    return _serialize_case(case, db)


@router.put("/{case_id}/status")
def update_recovery_status(
    case_id: str,
    payload: RecoveryStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(RecoveryCase).filter(RecoveryCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Recovery case not found.")
    _ensure_case_access(case, current_user)

    agent = RecoveryCoordinationAgent()
    if payload.recovery_status not in RECOVERY_STAGES and payload.recovery_status != "Cancelled":
        raise HTTPException(status_code=400, detail=f"Invalid recovery status: {payload.recovery_status}")
    if (
        payload.recovery_status != "Cancelled"
        and case.recovery_status != "Cancelled"
        and not agent.validate_transition(case.recovery_status, payload.recovery_status)
    ):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status transition from '{case.recovery_status}' to '{payload.recovery_status}'.",
        )

    if payload.handover_location:
        case.handover_location = sanitize_text(payload.handover_location)
    if payload.scheduled_at:
        case.scheduled_at = payload.scheduled_at
    if payload.assigned_agent_id and current_user.role in ("admin", "org_manager"):
        case.assigned_agent_id = payload.assigned_agent_id

    case.recovery_status = payload.recovery_status
    timeline = list(case.timeline or [])
    timeline.append({
        "stage": payload.recovery_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "note": sanitize_text(payload.note) if payload.note else f"Updated by {current_user.full_name}",
    })
    case.timeline = timeline

    if payload.recovery_status == "Case Closed":
        case.completed_at = datetime.now(timezone.utc)
        case.match.lost_item.status = "recovered"
        case.match.found_item.status = "recovered"

    db.commit()
    db.refresh(case)

    notif_type = (
        "recovery_scheduled"
        if payload.recovery_status == "Handover Scheduled"
        else "item_handed_over"
        if payload.recovery_status == "Item Handed Over"
        else "recovery_completed"
    )
    for uid in {case.claimant_id, case.finder_id}:
        dispatch_notification(
            db=db,
            user_id=uid,
            title=f"Recovery Update: {case.recovery_status}",
            message=f"Recovery case {case.case_code} is now '{case.recovery_status}' (Location: {case.handover_location or 'TBD'}).",
            notification_type=notif_type,
            related_entity_type="recovery",
            related_entity_id=case.id,
        )

    return _serialize_case(case, db)


@router.post("/{case_id}/confirm")
def confirm_recovery(
    case_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(RecoveryCase).filter(RecoveryCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Recovery case not found.")
    _ensure_case_access(case, current_user)

    if current_user.id == case.claimant_id:
        case.claimant_confirmed = True
    elif current_user.id == case.finder_id:
        case.finder_confirmed = True
    elif current_user.role in ("recovery_agent", "admin", "org_manager"):
        case.agent_confirmed = True
    else:
        raise HTTPException(status_code=403, detail="Not authorized to confirm this recovery.")

    now = datetime.now(timezone.utc)
    timeline = list(case.timeline or [])
    timeline.append({
        "stage": "Confirmation Recorded",
        "timestamp": now.isoformat(),
        "note": f"Confirmed by {current_user.full_name} ({current_user.role})",
    })

    if case.claimant_confirmed and (case.finder_confirmed or case.agent_confirmed):
        case.recovery_status = "Case Closed"
        case.completed_at = now
        case.match.lost_item.status = "recovered"
        case.match.found_item.status = "recovered"
        timeline.append({
            "stage": "Recovery Confirmed",
            "timestamp": now.isoformat(),
            "note": "Both parties confirmed successful handover",
        })
        timeline.append({
            "stage": "Case Closed",
            "timestamp": now.isoformat(),
            "note": "Successfully Recovered",
        })
        for uid in {case.claimant_id, case.finder_id}:
            dispatch_notification(
                db=db,
                user_id=uid,
                title="Recovery Successfully Completed!",
                message=f"Recovery case {case.case_code} is closed and marked Successfully Recovered.",
                notification_type="recovery_completed",
                related_entity_type="recovery",
                related_entity_id=case.id,
                dedup_key=f"recovery_closed:{case.id}:{uid}",
            )
    else:
        case.recovery_status = "Item Handed Over"

    case.timeline = timeline
    db.commit()
    db.refresh(case)
    return _serialize_case(case, db)


@router.post("/{case_id}/messages")
def send_recovery_message(
    case_id: str,
    payload: RecoveryMessageRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    case = db.query(RecoveryCase).filter(RecoveryCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Recovery case not found.")
    _ensure_case_access(case, current_user)

    messages = list(case.messages or [])
    messages.append({
        "sender_id": current_user.id,
        "sender_role": current_user.role,
        "sender_name": current_user.full_name,
        "message": sanitize_text(payload.message),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    case.messages = messages
    db.commit()
    db.refresh(case)
    return _serialize_case(case, db)
