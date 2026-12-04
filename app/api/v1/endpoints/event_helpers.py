from datetime import date, time
from typing import Optional
from fastapi import HTTPException
from app.models.events import Event
from app.services.aws import upload_uploadfile_to_s3


def parse_event_date(raw) -> date:
    try:
        return date.fromisoformat(str(raw))
    except Exception:
        return date.today()


def parse_event_time(raw, fallback: Optional[time] = None) -> Optional[time]:
    if not raw:
        return fallback
    try:
        parts = [int(p) for p in str(raw).split(":")[:2]]
        return time(parts[0], parts[1])
    except Exception:
        return fallback


def upload_event_asset(field, prefix: str) -> Optional[str]:
    if not field:
        return None
    if hasattr(field, "filename") and field.filename:
        try:
            return upload_uploadfile_to_s3(
                field, folder="events", prefix=prefix, ext_fallback=".jpg", content_type_fallback="image/jpeg"
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to upload {prefix} image to S3: {e}")
    if isinstance(field, str) and field:
        return field
    return None


def _to_bool(val, default: bool = False) -> bool:
    if val is None:
        return default
    return str(val).lower() in ("true", "1", "yes")


def _parse_tags(raw) -> list:
    return [t.strip() for t in str(raw or "").split(",") if t.strip()]


def build_event_from_form(form, created_by_id) -> Event:
    title, ev_date_raw, st_raw = form.get("title"), form.get("event_date"), form.get("start_time")
    if not title or not ev_date_raw or not st_raw:
        raise HTTPException(status_code=400, detail="Title, event_date, and start_time are required")
    cat_val = form.get("category_id")
    return Event(
        title=str(title),
        story=str(form.get("story") or ""),
        venue_name=str(form.get("venue_name") or "Jamia Mosque"),
        venue_address=str(form.get("venue_address") or ""),
        venue_map_link=str(form.get("venue_map_link") or ""),
        guest_name=str(form.get("guest_name")) if form.get("guest_name") else None,
        category_id=int(cat_val) if cat_val and str(cat_val).isdigit() else None,
        event_date=parse_event_date(ev_date_raw),
        start_time=parse_event_time(st_raw, time(9, 0)),
        end_time=parse_event_time(form.get("end_time"), None),
        cover_image=upload_event_asset(form.get("cover_image"), "cover"),
        guest_photo=upload_event_asset(form.get("guest_photo"), "guest"),
        tags=_parse_tags(form.get("tags")),
        is_registration_required=_to_bool(form.get("is_registration_required"), False),
        published=_to_bool(form.get("published"), True),
        created_by_id=created_by_id,
    )


def apply_event_form_update(e: Event, form) -> None:
    for f in ("title", "story", "venue_name", "venue_address", "venue_map_link", "guest_name"):
        if f in form:
            setattr(e, f, str(form.get(f)))
    if "category_id" in form:
        cat_id = form.get("category_id")
        e.category_id = int(cat_id) if cat_id and str(cat_id).isdigit() else None
    if "event_date" in form:
        e.event_date = parse_event_date(form.get("event_date"))
    if "start_time" in form:
        e.start_time = parse_event_time(form.get("start_time"), e.start_time)
    if "end_time" in form:
        e.end_time = parse_event_time(form.get("end_time"), e.end_time)
    if "published" in form:
        e.published = _to_bool(form.get("published"), e.published)
    if "is_registration_required" in form:
        e.is_registration_required = _to_bool(form.get("is_registration_required"), e.is_registration_required)
    if "tags" in form:
        e.tags = _parse_tags(form.get("tags"))
    cov = upload_event_asset(form.get("cover_image"), "cover")
    if cov:
        e.cover_image = cov
    gst = upload_event_asset(form.get("guest_photo"), "guest")
    if gst:
        e.guest_photo = gst
