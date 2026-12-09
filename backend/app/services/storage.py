import io
import os
import uuid
from pathlib import Path
from typing import Optional

import httpx
from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageFilter

from app.core.config import get_settings

ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
PRIVACY_REDACTION_CATEGORIES = {"Identity Cards", "Documents"}


class StorageService:
    def __init__(self):
        self.settings = get_settings()
        self.upload_root = Path(self.settings.UPLOAD_DIR)
        self.upload_root.mkdir(parents=True, exist_ok=True)

    async def validate_and_read(self, file: UploadFile) -> tuple[bytes, str]:
        if file.content_type and file.content_type.lower() not in ALLOWED_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported image type '{file.content_type}'. Allowed: JPEG, PNG, WEBP.",
            )
        raw = await file.read()
        if not raw:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded image file is empty.",
            )
        if len(raw) > self.settings.MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Image exceeds max size of {self.settings.MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB.",
            )
        try:
            with Image.open(io.BytesIO(raw)) as img:
                img.verify()
            with Image.open(io.BytesIO(raw)) as img:
                fmt = (img.format or "").upper()
                if fmt not in ALLOWED_FORMATS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invalid image format '{fmt}'. Only JPEG, PNG, and WEBP are accepted.",
                    )
                ext = "jpg" if fmt == "JPEG" else fmt.lower()
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Corrupted or malicious image file rejected.",
            )
        return raw, ext

    def apply_privacy_redaction_if_needed(
        self, raw_bytes: bytes, category: str
    ) -> tuple[bytes, bool]:
        if category not in PRIVACY_REDACTION_CATEGORIES:
            return raw_bytes, False

        with Image.open(io.BytesIO(raw_bytes)) as img:
            rgb = img.convert("RGB")
            w, h = rgb.size
            box = (int(w * 0.15), int(h * 0.25), int(w * 0.85), int(h * 0.85))
            region = rgb.crop(box).filter(ImageFilter.GaussianBlur(radius=8))
            rgb.paste(region, box)
            out = io.BytesIO()
            rgb.save(out, format="JPEG", quality=88)
            return out.getvalue(), True

    def save_image(
        self,
        raw_bytes: bytes,
        ext: str,
        report_type: str,
        category: str = "",
    ) -> dict:
        processed_bytes, is_redacted = self.apply_privacy_redaction_if_needed(raw_bytes, category)
        filename = f"{report_type}_{uuid.uuid4().hex}.{ext}"

        if self.settings.has_cloudinary:
            import cloudinary
            import cloudinary.uploader

            cloudinary.config(
                cloud_name=self.settings.CLOUDINARY_CLOUD_NAME,
                api_key=self.settings.CLOUDINARY_API_KEY,
                api_secret=self.settings.CLOUDINARY_API_SECRET,
                secure=True,
            )
            result = cloudinary.uploader.upload(
                io.BytesIO(processed_bytes),
                folder=f"traceback_ai/{report_type}",
                public_id=Path(filename).stem,
                resource_type="image",
            )
            return {
                "image_url": result["secure_url"],
                "public_id": result["public_id"],
                "is_redacted": is_redacted,
                "local_path": None,
                "raw_bytes": raw_bytes,
            }

        if self.settings.has_vercel_blob:
            content_type = "image/jpeg" if ext == "jpg" else f"image/{ext}"
            resp = httpx.put(
                f"https://blob.vercel-storage.com/{report_type}/{filename}",
                content=processed_bytes,
                headers={
                    "Authorization": f"Bearer {self.settings.BLOB_READ_WRITE_TOKEN}",
                    "x-api-version": "7",
                    "content-type": content_type,
                },
                timeout=30.0,
            )
            if resp.status_code in (200, 201):
                data = resp.json()
                return {
                    "image_url": data["url"],
                    "public_id": data.get("pathname", f"{report_type}/{filename}"),
                    "is_redacted": is_redacted,
                    "local_path": None,
                    "raw_bytes": raw_bytes,
                }

        target_dir = self.upload_root / report_type
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / filename
        target_path.write_bytes(processed_bytes)
        return {
            "image_url": f"/uploads/{report_type}/{filename}",
            "public_id": f"{report_type}/{filename}",
            "is_redacted": is_redacted,
            "local_path": str(target_path),
            "raw_bytes": raw_bytes,
        }

    def load_image_bytes(self, image_url: str) -> Optional[bytes]:
        if image_url.startswith("http"):
            try:
                resp = httpx.get(image_url, timeout=15.0)
                if resp.status_code == 200:
                    return resp.content
            except Exception:
                return None
        if image_url.startswith("/uploads/"):
            rel = image_url.removeprefix("/uploads/")
            path = self.upload_root / rel
            if path.exists():
                return path.read_bytes()
        if os.path.exists(image_url):
            return Path(image_url).read_bytes()
        return None
