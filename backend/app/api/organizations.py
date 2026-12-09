from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.models import FoundItem, LostItem, Organization, RecoveryCase, User
from app.schemas.schemas import OrganizationCreate, OrganizationResponse, UserResponse
from app.security.dependencies import get_current_user, require_roles
from app.security.sanitizers import sanitize_text

router = APIRouter(prefix="/api/organizations", tags=["Organizations"])


@router.get("", response_model=list[OrganizationResponse])
def list_organizations(db: Session = Depends(get_db)):
    return db.query(Organization).order_by(Organization.organization_name.asc()).all()


@router.post("", response_model=OrganizationResponse, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    current_user: User = Depends(require_roles(["org_manager", "admin"])),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(Organization)
        .filter(Organization.organization_name.ilike(payload.organization_name.strip()))
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="Organization with this name already exists.")

    org = Organization(
        organization_name=sanitize_text(payload.organization_name),
        organization_type=sanitize_text(payload.organization_type),
        address=sanitize_text(payload.address),
        city=sanitize_text(payload.city),
        contact_email=payload.contact_email.strip().lower(),
    )
    db.add(org)
    db.commit()
    db.refresh(org)

    if current_user.role == "org_manager" and not current_user.organization_id:
        current_user.organization_id = org.id
        db.commit()

    return org


@router.get("/dashboard")
def organization_dashboard(
    current_user: User = Depends(require_roles(["org_manager", "admin"])),
    db: Session = Depends(get_db),
):
    org_id = current_user.organization_id
    org = db.query(Organization).filter(Organization.id == org_id).first() if org_id else None
    if not org:
        return {
            "organization": None,
            "stats": {
                "total_reports": 0,
                "items_in_custody": 0,
                "pending_claims": 0,
                "successful_recoveries": 0,
                "staff_count": 0,
            },
            "location_analytics": [],
            "staff": [],
            "custody_items": [],
        }

    lost_q = db.query(LostItem).filter(LostItem.organization_id == org.id)
    found_q = db.query(FoundItem).filter(FoundItem.organization_id == org.id)
    found_items = found_q.order_by(FoundItem.created_at.desc()).all()
    lost_items = lost_q.all()

    custody_items = [f for f in found_items if f.status in ("available", "matched")]
    recovered_count = sum(1 for f in found_items if f.status == "recovered")
    pending_claims = sum(1 for f in found_items if f.status == "matched")

    staff = (
        db.query(User)
        .filter(User.organization_id == org.id, User.role.in_(["org_manager", "recovery_agent"]))
        .all()
    )

    loc_counts: dict[str, int] = {}
    for f in found_items:
        loc_counts[f.found_location] = loc_counts.get(f.found_location, 0) + 1
    for l in lost_items:
        loc_counts[l.lost_location] = loc_counts.get(l.lost_location, 0) + 1

    return {
        "organization": OrganizationResponse.model_validate(org),
        "stats": {
            "total_reports": len(lost_items) + len(found_items),
            "items_in_custody": len(custody_items),
            "pending_claims": pending_claims,
            "successful_recoveries": recovered_count,
            "staff_count": len(staff),
        },
        "location_analytics": [
            {"location": loc, "reports": cnt} for loc, cnt in sorted(loc_counts.items(), key=lambda x: -x[1])
        ],
        "staff": [UserResponse.model_validate(s) for s in staff],
        "custody_items": [
            {
                "id": f.id,
                "report_code": f.report_code,
                "item_name": f.item_name,
                "category": f.category,
                "found_location": f.found_location,
                "storage_location": f.storage_location,
                "status": f.status,
                "found_at": f.found_at,
            }
            for f in found_items
        ],
    }


@router.post("/staff/{user_id}")
def assign_staff_member(
    user_id: str,
    current_user: User = Depends(require_roles(["org_manager", "admin"])),
    db: Session = Depends(get_db),
):
    if not current_user.organization_id:
        raise HTTPException(status_code=400, detail="Create or join an organization first.")
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    target.organization_id = current_user.organization_id
    if target.role == "user":
        target.role = "recovery_agent"
    db.commit()
    return {"message": f"{target.full_name} assigned to organization.", "user_id": target.id}
