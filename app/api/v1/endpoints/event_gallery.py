from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.models.events import Event, EventImage
from app.services.aws import upload_uploadfile_to_key, delete_s3_url
from app.services.s3_paths import event_gallery_key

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

    event = await db.get(Event, int(event_id))
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    try:
        key = event_gallery_key(event.title, event.id, image_file.filename)
        img_url = upload_uploadfile_to_key(image_file, key, content_type_fallback="image/jpeg")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload gallery image to S3: {e}")

    ev_img = EventImage(event_id=event.id, image=img_url, caption=str(caption) if caption else None)
    db.add(ev_img)
    await db.commit()
    await db.refresh(ev_img)
    return {"id": ev_img.id, "event_id": ev_img.event_id, "image": img_url, "caption": ev_img.caption}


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

    delete_s3_url(ev_img.image)
    await db.delete(ev_img)
    await db.commit()
    return None
