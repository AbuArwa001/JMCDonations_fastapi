import os
import uuid
import shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.models.events import EventImage

router = APIRouter()


@router.post("/images")
@router.post("/images/")
async def upload_event_image(
    request: Request,
    current_user=Depends(require_permission("events.manage")),
    db: AsyncSession = Depends(get_db),
):
    form = await request.form()
    event_id = form.get("event_id") or form.get("event")
    image_file = form.get("image")
    caption = form.get("caption")
    if not event_id or not image_file or not hasattr(image_file, "filename"):
        raise HTTPException(status_code=400, detail="event_id and image file required")

    ext = os.path.splitext(image_file.filename or "")[1] or ".jpg"
    img_name = f"gallery_{uuid.uuid4().hex[:10]}{ext}"
    dest = Path("static/events") / img_name
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as buf:
        shutil.copyfileobj(image_file.file, buf)

    img_path = f"/static/events/{img_name}"
    ev_img = EventImage(event_id=int(event_id), image=img_path, caption=str(caption) if caption else None)
    db.add(ev_img)
    await db.commit()
    await db.refresh(ev_img)
    return {"id": ev_img.id, "event_id": ev_img.event_id, "image": img_path, "caption": ev_img.caption}


@router.delete("/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/images/{image_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event_image(
    image_id: int,
    current_user=Depends(require_permission("events.manage")),
    db: AsyncSession = Depends(get_db),
):
    ev_img = await db.get(EventImage, image_id)
    if not ev_img:
        raise HTTPException(status_code=404, detail="Gallery image not found")

    if ev_img.image and ev_img.image.startswith("/static/events/"):
        file_path = Path(ev_img.image.lstrip("/"))
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass

    await db.delete(ev_img)
    await db.commit()
    return None
