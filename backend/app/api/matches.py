from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.orchestrator import AgentOrchestrator
from app.database.session import get_db
from app.models import FoundItem, ItemImage, LostItem, Match, User
from app.schemas.schemas import AnalyzeMatchRequest
from app.security.dependencies import get_current_user
from app.security.sanitizers import redact_pii

router = APIRouter(prefix="/api/matches", tags=["AI Matching"])


def _serialize_match(match: Match, db: Session, viewer: User) -> dict:
    lost = match.lost_item
    found = match.found_item
    lost_imgs = (
        db.query(ItemImage)
        .filter(ItemImage.report_type == "lost", ItemImage.report_id == lost.id)
        .all()
    )
    found_imgs = (
        db.query(ItemImage)
        .filter(ItemImage.report_type == "found", ItemImage.report_id == found.id)
        .all()
    )
    is_privileged = viewer.role == "admin" or viewer.id == found.user_id

    return {
        "id": match.id,
        "lost_item_id": match.lost_item_id,
        "found_item_id": match.found_item_id,
        "image_score": match.image_score,
        "text_score": match.text_score,
        "category_score": match.category_score,
        "colour_score": match.colour_score,
        "location_score": match.location_score,
        "time_score": match.time_score,
        "feature_score": match.feature_score,
        "overall_score": match.overall_score,
        "confidence_tier": match.confidence_tier,
        "matching_attributes": match.matching_attributes or [],
        "differences": match.differences or [],
        "ai_explanation": match.ai_explanation,
        "status": match.status,
        "created_at": match.created_at,
        "lost_item": {
            "id": lost.id,
            "report_code": lost.report_code,
            "user_id": lost.user_id,
            "item_name": lost.item_name,
            "category": lost.category,
            "colour": lost.colour,
            "lost_location": lost.lost_location,
            "city": lost.city,
            "lost_at": lost.lost_at,
            "image_url": lost_imgs[0].image_url if lost_imgs else None,
        },
        # Privacy-safe found item preview: private_features & storage_location hidden!
        "found_item": {
            "id": found.id,
            "report_code": found.report_code,
            "user_id": found.user_id,
            "item_name": found.item_name,
            "category": found.category,
            "colour": found.colour,
            "description": redact_pii(found.description) if not is_privileged else found.description,
            "found_location": found.found_location,
            "city": found.city,
            "found_at": found.found_at,
            "storage_location": found.storage_location if is_privileged else "Protected until ownership verified",
            "image_url": found_imgs[0].image_url if found_imgs else None,
        },
    }


@router.post("/analyze")
def analyze_matches(
    payload: AnalyzeMatchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.report_type == "lost":
        report = db.query(LostItem).filter(LostItem.id == payload.report_id).first()
    else:
        report = db.query(FoundItem).filter(FoundItem.id == payload.report_id).first()

    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")
    if report.user_id != current_user.id and current_user.role not in ("admin", "org_manager"):
        raise HTTPException(status_code=403, detail="Not authorized to analyze this report.")

    result = AgentOrchestrator().process_submitted_report(db, payload.report_type, payload.report_id)
    return result


@router.get("")
def list_matches(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Match).join(LostItem).join(FoundItem)
    if current_user.role not in ("admin", "recovery_agent"):
        if current_user.role == "org_manager" and current_user.organization_id:
            query = query.filter(
                (LostItem.user_id == current_user.id)
                | (FoundItem.user_id == current_user.id)
                | (FoundItem.organization_id == current_user.organization_id)
            )
        else:
            query = query.filter(
                (LostItem.user_id == current_user.id) | (FoundItem.user_id == current_user.id)
            )
    matches = query.order_by(Match.overall_score.desc(), Match.created_at.desc()).all()
    return [_serialize_match(m, db, current_user) for m in matches]


@router.get("/{match_id}")
def get_match(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found.")
    is_party = (
        match.lost_item.user_id == current_user.id
        or match.found_item.user_id == current_user.id
        or current_user.role in ("admin", "recovery_agent", "org_manager")
    )
    if not is_party:
        raise HTTPException(status_code=403, detail="Access denied to this match.")
    return _serialize_match(match, db, current_user)


@router.post("/{match_id}/accept")
def accept_match(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found.")
    if match.lost_item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Only the claimant or admin can accept a match.")
    match.status = "accepted"
    db.commit()
    return {"message": "Match accepted. Proceed to ownership verification.", "status": match.status}


@router.post("/{match_id}/reject")
def reject_match(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found.")
    if (
        match.lost_item.user_id != current_user.id
        and match.found_item.user_id != current_user.id
        and current_user.role != "admin"
    ):
        raise HTTPException(status_code=403, detail="Not authorized.")
    match.status = "rejected"
    db.commit()
    return {"message": "Match marked as rejected.", "status": match.status}
