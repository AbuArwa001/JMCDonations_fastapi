from datetime import date, time
from typing import Optional
from fastapi import HTTPException
from app.services.aws import upload_uploadfile_to_key
from app.services.s3_paths import khutba_imam_key


def parse_date(date_str: Optional[str]) -> date:
    try:
        return date.fromisoformat(str(date_str)) if date_str else date.today()
    except Exception:
        return date.today()


def parse_time(time_str: Optional[str]) -> time:
    try:
        if time_str:
            parts = [int(p) for p in str(time_str).split(":")[:2]]
            return time(parts[0], parts[1])
    except Exception:
        pass
    return time(13, 0)


def save_khutba_photo(photo_field) -> Optional[str]:
    if not photo_field:
        return None
    if hasattr(photo_field, "filename") and photo_field.filename:
        try:
            key = khutba_imam_key(photo_field.filename)
            return upload_uploadfile_to_key(photo_field, key, content_type_fallback="image/png")
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to upload khutba photo to S3: {e}")
    if isinstance(photo_field, str) and photo_field:
        return photo_field
    return None


def make_full_image_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    if url.startswith("http://") or url.startswith("https://"):
        return url
    base = "https://donations-api.jamiamosque.co.ke"
    return f"{base}{url}" if url.startswith("/") else f"{base}/{url}"
