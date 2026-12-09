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
from app.agents.orchestrator import AgentOrchestrator
from app.ai.vision import analyze_item_image
from app.database.session import get_db
from app.models import FoundItem, ItemImage, LostItem, User
from app.notifications.manager import dispatch_notification
from app.schemas.schemas import FoundItemUpdate, LostItemUpdate
from app.security.crypto import decrypt_sensitive, encrypt_sensitive
from app.security.dependencies import get_current_user, get_optional_user
from app.security.sanitizers import redact_pii, sanitize_text
from app.services.storage import StorageService
from app.workers.tasks import enqueue_report_pipeline

router = APIRouter(prefix="/api", tags=["Lost & Found Reports"])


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
        "images": [
            {
                "id": img.id,
                "image_url": img.image_url,
                "is_redacted": img.is_redacted,
                "analysis": img.analysis_json,
            }
            for img in images
        ],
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
        # Strictly hidden unless privileged!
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
        "images": [
            {
                "id": img.id,
                "image_url": img.image_url,
                "is_redacted": img.is_redacted,
                "analysis": img.analysis_json if is_privileged else None,
            }
            for img in images
        ],
        "created_at": item.created_at,
    }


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
    from datetime import datetime

    try:
        parsed_lost_at = datetime.fromisoformat(lost_at.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid lost_at timestamp format (use ISO-8601).")

    storage = StorageService()
    validated_uploads: list[tuple[bytes, str]] = []
    for f in images[:5]:
        if f.filename:
            validated_uploads.append(await storage.validate_and_read(f))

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

    saved_images: list[ItemImage] = []
    raw_by_id: dict[str, bytes] = {}
    for raw_bytes, ext in validated_uploads:
        stored = storage.save_image(raw_bytes, ext, "lost", category=item.category)
        img_row = ItemImage(
            report_type="lost",
            report_id=item.id,
            image_url=stored["image_url"],
            public_id=stored["public_id"],
            is_redacted=stored["is_redacted"],
        )
        db.add(img_row)
        db.commit()
        db.refresh(img_row)
        saved_images.append(img_row)
        raw_by_id[img_row.id] = raw_bytes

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

    if run_sync:
        pipeline_result = AgentOrchestrator().process_submitted_report(
            db, "lost", item.id, raw_images_by_id=raw_by_id
        )
        db.refresh(item)
        dispatch_mode = f"sync:{pipeline_result.get('matches_found', 0)}_matches"
    else:
        dispatch_mode = enqueue_report_pipeline(background_tasks, "lost", item.id)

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
    results = []
    for item in items:
        imgs = (
            db.query(ItemImage)
            .filter(ItemImage.report_type == "lost", ItemImage.report_id == item.id)
            .all()
        )
        results.append(_serialize_lost(item, imgs, current_user))
    return results


@router.get("/lost-items/{item_id}")
def get_lost_item(
    item_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = db.query(LostItem).filter(LostItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lost item report not found.")
    imgs = (
        db.query(ItemImage)
        .filter(ItemImage.report_type == "lost", ItemImage.report_id == item.id)
        .all()
    )
    return _serialize_lost(item, imgs, current_user)


@router.put("/lost-items/{item_id}")
def update_lost_item(
    item_id: str,
    payload: LostItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(LostItem).filter(LostItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lost item report not found.")
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to update this report.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, sanitize_text(val) if isinstance(val, str) else val)
    db.commit()
    db.refresh(item)
    imgs = (
        db.query(ItemImage)
        .filter(ItemImage.report_type == "lost", ItemImage.report_id == item.id)
        .all()
    )
    return _serialize_lost(item, imgs, current_user)


@router.delete("/lost-items/{item_id}")
def delete_lost_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(LostItem).filter(LostItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Lost item report not found.")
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
    from datetime import datetime

    try:
        parsed_found_at = datetime.fromisoformat(found_at.replace("Z", "+00:00"))
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid found_at timestamp format (use ISO-8601).")

    storage = StorageService()
    validated_uploads: list[tuple[bytes, str]] = []
    for f in images[:5]:
        if f.filename:
            validated_uploads.append(await storage.validate_and_read(f))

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

    saved_images: list[ItemImage] = []
    raw_by_id: dict[str, bytes] = {}
    for raw_bytes, ext in validated_uploads:
        stored = storage.save_image(raw_bytes, ext, "found", category=item.category)
        img_row = ItemImage(
            report_type="found",
            report_id=item.id,
            image_url=stored["image_url"],
            public_id=stored["public_id"],
            is_redacted=stored["is_redacted"],
        )
        db.add(img_row)
        db.commit()
        db.refresh(img_row)
        saved_images.append(img_row)
        raw_by_id[img_row.id] = raw_bytes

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

    if run_sync:
        pipeline_result = AgentOrchestrator().process_submitted_report(
            db, "found", item.id, raw_images_by_id=raw_by_id
        )
        db.refresh(item)
        dispatch_mode = f"sync:{pipeline_result.get('matches_found', 0)}_matches"
    else:
        dispatch_mode = enqueue_report_pipeline(background_tasks, "found", item.id)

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
    results = []
    for item in items:
        imgs = (
            db.query(ItemImage)
            .filter(ItemImage.report_type == "found", ItemImage.report_id == item.id)
            .all()
        )
        results.append(_serialize_found(item, imgs, current_user))
    return results


@router.get("/found-items/{item_id}")
def get_found_item(
    item_id: str,
    current_user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Found item report not found.")
    imgs = (
        db.query(ItemImage)
        .filter(ItemImage.report_type == "found", ItemImage.report_id == item.id)
        .all()
    )
    return _serialize_found(item, imgs, current_user)


@router.put("/found-items/{item_id}")
def update_found_item(
    item_id: str,
    payload: FoundItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Found item report not found.")
    is_org_mgr = current_user.role == "org_manager" and current_user.organization_id == item.organization_id
    if item.user_id != current_user.id and current_user.role != "admin" and not is_org_mgr:
        raise HTTPException(status_code=403, detail="Not authorized to update this report.")

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(item, field, sanitize_text(val) if isinstance(val, str) else val)
    db.commit()
    db.refresh(item)
    imgs = (
        db.query(ItemImage)
        .filter(ItemImage.report_type == "found", ItemImage.report_id == item.id)
        .all()
    )
    return _serialize_found(item, imgs, current_user)


@router.delete("/found-items/{item_id}")
def delete_found_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.query(FoundItem).filter(FoundItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Found item report not found.")
    if item.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this report.")
    db.query(ItemImage).filter(ItemImage.report_type == "found", ItemImage.report_id == item.id).delete()
    db.delete(item)
    db.commit()
    return {"message": "Found item report deleted."}
