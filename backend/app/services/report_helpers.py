from datetime import datetime
from typing import Iterable, Optional
from fastapi import BackgroundTasks, HTTPException, UploadFile
from sqlalchemy.orm import Session
from app.agents.orchestrator import AgentOrchestrator
from app.models import ItemImage
from app.services.storage import StorageService
from app.workers.tasks import enqueue_report_pipeline


def parse_iso_timestamp(raw_value: str, field_name: str = "timestamp") -> datetime:
    """Parse an ISO-8601 timestamp string or raise HTTP 400 with a clear message."""
    try:
        return datetime.fromisoformat(raw_value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid {field_name} format (expected ISO-8601).",
        ) from exc


async def validate_uploads(
    storage: StorageService, images: Iterable[UploadFile], limit: int = 5
) -> list[tuple[bytes, str]]:
    """Validate up to `limit` uploaded image files before persisting a report."""
    validated: list[tuple[bytes, str]] = []
    for f in list(images)[:limit]:
        if f.filename:
            validated.append(await storage.validate_and_read(f))
    return validated


def persist_report_images(
    db: Session,
    storage: StorageService,
    report_type: str,
    report_id: str,
    category: str,
    validated_uploads: list[tuple[bytes, str]],
) -> tuple[list[ItemImage], dict[str, bytes]]:
    """Persist validated images to configured storage and create ItemImage rows."""
    saved_images: list[ItemImage] = []
    raw_by_id: dict[str, bytes] = {}
    for raw_bytes, ext in validated_uploads:
        stored = storage.save_image(raw_bytes, ext, report_type, category=category)
        img_row = ItemImage(
            report_type=report_type,
            report_id=report_id,
            image_url=stored["image_url"],
            public_id=stored["public_id"],
            is_redacted=stored["is_redacted"],
        )
        db.add(img_row)
        db.flush()
        saved_images.append(img_row)
        raw_by_id[img_row.id] = raw_bytes
    db.commit()
    for img in saved_images:
        db.refresh(img)
    return saved_images, raw_by_id


def fetch_images_for_report(
    db: Session, report_type: str, report_id: str
) -> list[ItemImage]:
    """Fetch all ItemImage records for a single lost or found report."""
    return (
        db.query(ItemImage)
        .filter(ItemImage.report_type == report_type, ItemImage.report_id == report_id)
        .all()
    )


def fetch_images_map(
    db: Session, report_type: str, report_ids: list[str]
) -> dict[str, list[ItemImage]]:
    """Batch-fetch ItemImage records keyed by report_id to avoid N+1 queries."""
    if not report_ids:
        return {}
    rows = (
        db.query(ItemImage)
        .filter(
            ItemImage.report_type == report_type,
            ItemImage.report_id.in_(report_ids),
        )
        .all()
    )
    grouped: dict[str, list[ItemImage]] = {rid: [] for rid in report_ids}
    for row in rows:
        grouped.setdefault(row.report_id, []).append(row)
    return grouped


def dispatch_report_pipeline(
    db: Session,
    background_tasks: BackgroundTasks,
    report_type: str,
    report: object,
    raw_by_id: dict[str, bytes],
    run_sync: bool,
) -> str:
    """Run the multi-agent AI pipeline synchronously or enqueue it in the background."""
    report_id = getattr(report, "id")
    if run_sync:
        pipeline_result = AgentOrchestrator().process_submitted_report(
            db, report_type, report_id, raw_images_by_id=raw_by_id
        )
        db.refresh(report)
        return f"sync:{pipeline_result.get('matches_found', 0)}_matches"
    return enqueue_report_pipeline(background_tasks, report_type, report_id)
