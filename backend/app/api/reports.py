import uuid
from typing import Optional

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.ai.vision import analyze_item_image
from app.database.session import get_db
from app.models import FoundItem, ItemImage, LostItem, User
from app.notifications.manager import dispatch_notification
from app.schemas.schemas import FoundItemUpdate, LostItemUpdate
from app.security.crypto import decrypt_sensitive, encrypt_sensitive
from app.security.dependencies import get_current_user, get_optional_user
from app.security.sanitizers import redact_pii, sanitize_text
from app.services.report_helpers import (
    dispatch_report_pipeline,
    fetch_images_for_report,
    fetch_images_map,
    parse_iso_timestamp,
    persist_report_images,
    validate_uploads,
)
from app.services.storage import StorageService

router = APIRouter(prefix="/api", tags=["Lost & Found Reports"])


def _serialize_images(images: list[ItemImage], include_analysis: bool = True) -> list[dict]:
    return [
        {
            "id": img.id,
            "image_url": img.image_url,
            "is_redacted": img.is_redacted,
            "analysis": img.analysis_json if include_analysis else None,
        }
        for img in images
    ]


def _serialize_lost(item: LostItem, images: list[ItemImage], viewer: Optional[User]) -> dict:
    is_owner_or_staff = bool(
        viewer and (viewer.id == item.user_id or viewer.role in ("admin", "org_manager", "recovery_agent"))
    )
    return {
        "id": item.id,
        "report_code": item.report_code,
        "user_id": item.user_id,
        "organization_id": item.organization_id,
        "item_name": item.item_name,
        "category": item.category,
        "description": item.description if is_owner_or_staff else redact_pii(item.description),
        "colour": item.colour,
        "brand": item.brand,
        "distinctive_features": item.distinctive_features if is_owner_or_staff else None,
        "lost_location": item.lost_location,
        "city": item.city,
        "latitude": item.latitude,
        "longitude": item.longitude,
        "lost_at": item.lost_at,
        "contact_preference": item.contact_preference if is_owner_or_staff else "in_app",
        "ai_extracted_features": item.ai_extracted_features,
        "status": item.status,
        "images": _serialize_images(images, include_analysis=True),
        "created_at": item.created_at,
    }


def _serialize_found(item: FoundItem, images: list[ItemImage], viewer: Optional[User]) -> dict:
    """
    Privacy-enforced serializer for Found Items.
    `private_features` and `storage_location` are NEVER exposed to unverified regular users.
    """
    is_privileged = bool(
        viewer
        and (
            viewer.id == item.user_id
            or viewer.role in ("admin", "recovery_agent")
            or (viewer.role == "org_manager" and viewer.organization_id == item.organization_id)
        )
    )
    return {
        "id": item.id,
        "report_code": item.report_code,
        "user_id": item.user_id,
        "organization_id": item.organization_id,
        "item_name": item.item_name,
        "category": item.category,
        "description": redact_pii(item.description) if not is_privileged else item.description,
        "colour": item.colour,
        "brand": item.brand if is_privileged else None,
        "public_features": item.public_features,
        "private_features": decrypt_sensitive(item.private_features) if is_privileged else None,
        "storage_location": item.storage_location if is_privileged else "Protected (Available after verification)",
        "item_condition": item.item_condition,
        "found_location": item.found_location,
        "city": item.city,
        "latitude": item.latitude,
        "longitude": item.longitude,
        "found_at": item.found_at,
        "ai_extracted_features": item.ai_extracted_features,
        "status": item.status,
        "images": _serialize_images(images, include_analysis=is_privileged),
        "created_at": item.created_at,
    }


def _get_lost_or_404(db: Session, item_id: str) -> LostItem:
    item = db.query(LostItem).filter(LostItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lost item report not found.")
    return item


def _get_found_or_404(db: Session, item_id: str) -> FoundItem:
    item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Found item report not found.")
    return item


@router.post("/ai/preview-image")
async def preview_image_analysis(
    file: UploadFile = File(...),
    item_name: Optional[str] = Form(default=None),
    category: Optional[str] = Form(default=None),
    current_user: User = Depends(get_current_user),
):
    storage = StorageService()
    raw_bytes, _ = await storage.validate_and_read(file)
    return analyze_item_image(raw_bytes, hint_name=item_name, hint_category=category)


@router.post("/lost-items", status_code=status.HTTP_201_CREATED)
async def create_lost_item(
    background_tasks: BackgroundTasks,
    item_name: str = Form(...),
    category: str = Form(...),
    description: str = Form(...),
    colour: str = Form(...),
    lost_location: str = Form(...),
    city: str = Form(...),
    lost_at: str = Form(...),
    brand: Optional[str] = Form(default=None),
    distinctive_features: Optional[str] = Form(default=None),
    contact_preference: str = Form(default="in_app"),
    organization_id: Optional[str] = Form(default=None),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
    run_sync: bool = Form(default=False),
    images: list[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parsed_lost_at = parse_iso_timestamp(lost_at, field_name="lost_at")
    storage = StorageService()
    validated_uploads = await validate_uploads(storage, images)

    item = LostItem(
        report_code=f"LST-{uuid.uuid4().hex[:8].upper()}",
        user_id=current_user.id,
        organization_id=organization_id or current_user.organization_id,
        item_name=sanitize_text(item_name),
        category=sanitize_text(category),
        description=sanitize_text(description),
        colour=sanitize_text(colour),
        brand=sanitize_text(brand) if brand else None,
        distinctive_features=sanitize_text(distinctive_features) if distinctive_features else None,
        lost_location=sanitize_text(lost_location),
        city=sanitize_text(city),
        latitude=latitude,
        longitude=longitude,
        lost_at=parsed_lost_at,
        contact_preference=sanitize_text(contact_preference),
        status="open",
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    saved_images, raw_by_id = persist_report_images(
        db, storage, "lost", item.id, item.category, validated_uploads
    )
    dispatch_notification(
        db=db,
        user_id=current_user.id,
        title="Lost Report Submitted",
        message=f"Your lost-item report {item.report_code} ({item.item_name}) has been submitted. Our AI agents are scanning for matches.",
        notification_type="lost_report_submitted",
        related_entity_type="lost_item",
        related_entity_id=item.id,
        dedup_key=f"lost_submitted:{item.id}",
    )

    dispatch_mode = dispatch_report_pipeline(
        db, background_tasks, "lost", item, raw_by_id, run_sync
    )
    data = _serialize_lost(item, saved_images, current_user)
    data["ai_pipeline_dispatch"] = dispatch_mode
    return data


@router.get("/lost-items")
def list_lost_items(
    mine: bool = Query(default=False),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(LostItem)
    if mine:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required.")
        query = query.filter(LostItem.user_id == current_user.id)
    if category:
        query = query.filter(LostItem.category == category)
    if status_filter:
        query = query.filter(LostItem.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (LostItem.item_name.ilike(like))
            | (LostItem.description.ilike(like))
            | (LostItem.lost_location.ilike(like))
        )
    items = query.order_by(LostItem.created_at.desc()).all()
    img_map = fetch_images_map(db, "lost", [item.id for item in items])
    return [_serialize_lost(item, img_map.get(item.id, []), current_user) for item in items]


@router.get("/lost-items/{item_id}")
def get_lost_item(
    item_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = _get_lost_or_404(db, item_id)
    return _serialize_lost(item, fetch_images_for_report(db, "lost", item.id), current_user)


@router.put("/lost-items/{item_id}")
def update_lost_item(
    item_id: str,
    payload: LostItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_lost_or_404(db, item_id)
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to update this report.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, sanitize_text(val) if isinstance(val, str) else val)
    db.commit()
    db.refresh(item)
    return _serialize_lost(item, fetch_images_for_report(db, "lost", item.id), current_user)


@router.delete("/lost-items/{item_id}")
def delete_lost_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_lost_or_404(db, item_id)
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this report.")
    db.query(ItemImage).filter(ItemImage.report_type == "lost", ItemImage.report_id == item.id).delete()
    db.delete(item)
    db.commit()
    return {"message": "Lost item report deleted."}


@router.post("/found-items", status_code=status.HTTP_201_CREATED)
async def create_found_item(
    background_tasks: BackgroundTasks,
    item_name: str = Form(...),
    category: str = Form(...),
    description: str = Form(...),
    colour: str = Form(...),
    private_features: str = Form(...),
    found_location: str = Form(...),
    city: str = Form(...),
    storage_location: str = Form(...),
    found_at: str = Form(...),
    brand: Optional[str] = Form(default=None),
    public_features: Optional[str] = Form(default=None),
    item_condition: str = Form(default="good"),
    organization_id: Optional[str] = Form(default=None),
    latitude: Optional[float] = Form(default=None),
    longitude: Optional[float] = Form(default=None),
    run_sync: bool = Form(default=False),
    images: list[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    parsed_found_at = parse_iso_timestamp(found_at, field_name="found_at")
    storage = StorageService()
    validated_uploads = await validate_uploads(storage, images)

    item = FoundItem(
        report_code=f"FND-{uuid.uuid4().hex[:8].upper()}",
        user_id=current_user.id,
        organization_id=organization_id or current_user.organization_id,
        item_name=sanitize_text(item_name),
        category=sanitize_text(category),
        description=sanitize_text(description),
        colour=sanitize_text(colour),
        brand=sanitize_text(brand) if brand else None,
        private_features=encrypt_sensitive(sanitize_text(private_features)),
        public_features=sanitize_text(public_features) if public_features else None,
        item_condition=sanitize_text(item_condition),
        found_location=sanitize_text(found_location),
        city=sanitize_text(city),
        storage_location=sanitize_text(storage_location),
        latitude=latitude,
        longitude=longitude,
        found_at=parsed_found_at,
        status="available",
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    saved_images, raw_by_id = persist_report_images(
        db, storage, "found", item.id, item.category, validated_uploads
    )
    dispatch_notification(
        db=db,
        user_id=current_user.id,
        title="Found Report Submitted",
        message=f"Thank you! Found-item report {item.report_code} ({item.item_name}) is recorded. Private details remain protected.",
        notification_type="found_report_submitted",
        related_entity_type="found_item",
        related_entity_id=item.id,
        dedup_key=f"found_submitted:{item.id}",
    )

    dispatch_mode = dispatch_report_pipeline(
        db, background_tasks, "found", item, raw_by_id, run_sync
    )
    data = _serialize_found(item, saved_images, current_user)
    data["ai_pipeline_dispatch"] = dispatch_mode
    return data


@router.get("/found-items")
def list_found_items(
    mine: bool = Query(default=False),
    category: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    query = db.query(FoundItem)
    if mine:
        if not current_user:
            raise HTTPException(status_code=401, detail="Authentication required.")
        query = query.filter(FoundItem.user_id == current_user.id)
    if category:
        query = query.filter(FoundItem.category == category)
    if status_filter:
        query = query.filter(FoundItem.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (FoundItem.item_name.ilike(like))
            | (FoundItem.description.ilike(like))
            | (FoundItem.found_location.ilike(like))
        )
    items = query.order_by(FoundItem.created_at.desc()).all()
    img_map = fetch_images_map(db, "found", [item.id for item in items])
    return [_serialize_found(item, img_map.get(item.id, []), current_user) for item in items]


@router.get("/found-items/{item_id}")
def get_found_item(
    item_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = _get_found_or_404(db, item_id)
    return _serialize_found(item, fetch_images_for_report(db, "found", item.id), current_user)


@router.put("/found-items/{item_id}")
def update_found_item(
    item_id: str,
    payload: FoundItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_found_or_404(db, item_id)
    is_org_mgr = current_user.role == "org_manager" and current_user.organization_id == item.organization_id
    if item.user_id != current_user.id and current_user.role != "admin" and not is_org_mgr:
        raise HTTPException(status_code=403, detail="Not authorized to update this report.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, sanitize_text(val) if isinstance(val, str) else val)
    db.commit()
    db.refresh(item)
    return _serialize_found(item, fetch_images_for_report(db, "found", item.id), current_user)


@router.delete("/found-items/{item_id}")
def delete_found_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = _get_found_or_404(db, item_id)
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this report.")
    db.query(ItemImage).filter(ItemImage.report_type == "found", ItemImage.report_id == item.id).delete()
    db.delete(item)
    db.commit()
    return {"message": "Found item report deleted."}
