from datetime import date, time
from typing import Optional
from fastapi import HTTPException
from app.models.events import Event
from app.services.aws import upload_uploadfile_to_key
from app.services.s3_paths import event_cover_key, event_guest_key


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


def _to_bool(val, default: bool = False) -> bool:
    return default if val is None else str(val).lower() in ("true", "1", "yes")


def _parse_tags(raw) -> list:
    return [t.strip() for t in str(raw or "").split(",") if t.strip()]


def attach_event_media(e: Event, form) -> None:
    cov = form.get("cover_image")
    if cov and hasattr(cov, "filename") and cov.filename:
        try:
            e.cover_image = upload_uploadfile_to_key(cov, event_cover_key(e.title, e.id, cov.filename), "image/jpeg")
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to upload cover image to S3: {exc}")
    elif isinstance(cov, str) and cov:
        e.cover_image = cov

    gst = form.get("guest_photo")
    if gst and hasattr(gst, "filename") and gst.filename:
        try:
            e.guest_photo = upload_uploadfile_to_key(gst, event_guest_key(e.title, e.id, gst.filename), "image/jpeg")
        except Exception as exc:
            raise HTTPException(status_code=500, detail=f"Failed to upload guest photo to S3: {exc}")
    elif isinstance(gst, str) and gst:
        e.guest_photo = gst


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
    attach_event_media(e, form)
