from collections import Counter

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models import (
    AgentLog,
    Category,
    FoundItem,
    FraudAlert,
    LostItem,
    Match,
    OwnershipVerification,
    RecoveryCase,
    User,
)
from app.schemas.schemas import CategoryCreateRequest, UserResponse
from app.security.dependencies import require_roles
from app.security.sanitizers import sanitize_text

router = APIRouter(prefix="/api/admin", tags=["Administrator"])


@router.get("/dashboard")
def admin_dashboard(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    total_users = db.query(User).count()
    lost_items = db.query(LostItem).all()
    found_items = db.query(FoundItem).all()
    matches = db.query(Match).all()
    verifications = db.query(OwnershipVerification).all()
    fraud_alerts = db.query(FraudAlert).filter(FraudAlert.review_status == "pending").count()
    recoveries = db.query(RecoveryCase).all()

    recovered_count = sum(1 for r in recoveries if r.recovery_status == "Case Closed")
    active_recoveries = sum(1 for r in recoveries if r.recovery_status not in ("Case Closed", "Cancelled"))
    pending_verifs = sum(
        1
        for v in verifications
        if v.verification_status in ("Pending Verification", "Manual Review Required", "Additional Information Required")
    )

    lost_by_cat = Counter(item.category for item in lost_items)
    found_by_cat = Counter(item.category for item in found_items)
    all_cats = sorted(set(lost_by_cat.keys()) | set(found_by_cat.keys()))
    category_chart = [
        {"category": c, "lost": lost_by_cat.get(c, 0), "found": found_by_cat.get(c, 0)}
        for c in all_cats
    ]

    monthly_lost = Counter(item.created_at.strftime("%Y-%m") for item in lost_items)
    monthly_found = Counter(item.created_at.strftime("%Y-%m") for item in found_items)
    monthly_rec = Counter(r.created_at.strftime("%Y-%m") for r in recoveries if r.recovery_status == "Case Closed")
    all_months = sorted(set(monthly_lost.keys()) | set(monthly_found.keys()) | set(monthly_rec.keys()))
    monthly_trends = [
        {
            "month": m,
            "lost": monthly_lost.get(m, 0),
            "found": monthly_found.get(m, 0),
            "recovered": monthly_rec.get(m, 0),
        }
        for m in all_months
    ]

    avg_recovery_hours = 0.0
    closed_with_times = [r for r in recoveries if r.completed_at and r.created_at]
    if closed_with_times:
        avg_recovery_hours = round(
            sum(
                (r.completed_at.replace(tzinfo=None) - r.created_at.replace(tzinfo=None)).total_seconds() / 3600.0
                for r in closed_with_times
            )
            / len(closed_with_times),
            2,
        )

    total_reports = len(lost_items) + len(found_items)
    match_conversion_rate = round((len(matches) / max(1, len(lost_items))) * 100.0, 1) if lost_items else 0.0
    recovery_rate = round((recovered_count / max(1, len(lost_items))) * 100.0, 1) if lost_items else 0.0

    return {
        "kpis": {
            "total_users": total_users,
            "total_lost_reports": len(lost_items),
            "total_found_reports": len(found_items),
            "total_matches": len(matches),
            "total_recovered": recovered_count,
            "pending_verifications": pending_verifs,
            "fraud_alerts": fraud_alerts,
            "active_recoveries": active_recoveries,
            "recovery_rate": recovery_rate,
            "match_conversion_rate": match_conversion_rate,
            "avg_recovery_hours": avg_recovery_hours,
            "total_reports": total_reports,
        },
        "charts": {
            "by_category": category_chart,
            "monthly_trends": monthly_trends,
        },
    }


@router.get("/users")
def admin_list_users(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    users = db.query(User).order_by(User.created_at.desc()).all()
    return [UserResponse.model_validate(u) for u in users]


@router.put("/users/{user_id}/toggle-active")
def admin_toggle_user(
    user_id: str,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    if user.id == admin_user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own admin account.")
    user.is_active = not user.is_active
    db.commit()
    return {"id": user.id, "is_active": user.is_active}


@router.get("/reports")
def admin_list_reports(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    lost = db.query(LostItem).order_by(LostItem.created_at.desc()).all()
    found = db.query(FoundItem).order_by(FoundItem.created_at.desc()).all()
    return {
        "lost_items": [
            {
                "id": lost_item.id,
                "report_code": lost_item.report_code,
                "item_name": lost_item.item_name,
                "category": lost_item.category,
                "colour": lost_item.colour,
                "location": lost_item.lost_location,
                "city": lost_item.city,
                "status": lost_item.status,
                "created_at": lost_item.created_at,
            }
            for lost_item in lost
        ],
        "found_items": [
            {
                "id": f.id,
                "report_code": f.report_code,
                "item_name": f.item_name,
                "category": f.category,
                "colour": f.colour,
                "location": f.found_location,
                "storage_location": f.storage_location,
                "city": f.city,
                "status": f.status,
                "created_at": f.created_at,
            }
            for f in found
        ],
    }


@router.get("/matches")
def admin_list_matches(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    matches = db.query(Match).order_by(Match.overall_score.desc()).all()
    return [
        {
            "id": m.id,
            "lost_item_name": m.lost_item.item_name,
            "lost_report_code": m.lost_item.report_code,
            "found_item_name": m.found_item.item_name,
            "found_report_code": m.found_item.report_code,
            "overall_score": m.overall_score,
            "confidence_tier": m.confidence_tier,
            "status": m.status,
            "created_at": m.created_at,
        }
        for m in matches
    ]


@router.get("/fraud-alerts")
def admin_list_fraud_alerts(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    alerts = db.query(FraudAlert).order_by(FraudAlert.created_at.desc()).all()
    return [
        {
            "id": a.id,
            "user_id": a.user_id,
            "user_email": a.user.email if a.user else None,
            "report_type": a.report_type,
            "report_id": a.report_id,
            "risk_level": a.risk_level,
            "reason": a.reason,
            "review_status": a.review_status,
            "created_at": a.created_at,
        }
        for a in alerts
    ]


@router.put("/fraud-alerts/{alert_id}")
def admin_resolve_fraud_alert(
    alert_id: str,
    status_value: str = "resolved",
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    alert = db.query(FraudAlert).filter(FraudAlert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Fraud alert not found.")
    alert.review_status = sanitize_text(status_value)
    alert.reviewed_by = admin_user.id
    db.commit()
    return {"id": alert.id, "review_status": alert.review_status}


@router.get("/agent-logs")
def admin_list_agent_logs(
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    logs = db.query(AgentLog).order_by(AgentLog.created_at.desc()).limit(150).all()
    return [
        {
            "id": log_row.id,
            "agent_name": log_row.agent_name,
            "action": log_row.action,
            "input_reference": log_row.input_reference,
            "output_summary": log_row.output_summary,
            "execution_status": log_row.execution_status,
            "execution_time_ms": log_row.execution_time_ms,
            "created_at": log_row.created_at,
        }
        for log_row in logs
    ]


@router.get("/categories")
def list_categories(db: Session = Depends(get_db)):
    return db.query(Category).filter(Category.is_active.is_(True)).order_by(Category.name.asc()).all()


@router.post("/categories", status_code=201)
def create_category(
    payload: CategoryCreateRequest,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    name = sanitize_text(payload.name)
    if db.query(Category).filter(Category.name.ilike(name)).first():
        raise HTTPException(status_code=409, detail="Category already exists.")
    cat = Category(name=name, description=sanitize_text(payload.description) if payload.description else None)
    db.add(cat)
    db.commit()
    db.refresh(cat)
    return cat


@router.delete("/categories/{category_id}")
def delete_category(
    category_id: str,
    admin_user: User = Depends(require_roles(["admin"])),
    db: Session = Depends(get_db),
):
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found.")
    db.delete(cat)
    db.commit()
    return {"message": "Category deleted."}
