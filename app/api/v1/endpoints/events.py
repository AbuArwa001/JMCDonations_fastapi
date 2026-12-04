from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.repositories.community_repo import CommunityRepository
from app.models.events import Event, EventCategory
from app.schemas.v1.events import EventResponse, EventCreate, EventUpdate, EventCategoryResponse
from app.api.v1.endpoints.event_helpers import build_event_from_form, apply_event_form_update, attach_event_media
from app.services.aws import delete_s3_url
from app.services.notification_dispatcher import dispatch_broadcast

router = APIRouter()

@router.get("/categories", response_model=List[EventCategoryResponse])
@router.get("/categories/", response_model=List[EventCategoryResponse])
@router.get("/categories/all", response_model=List[EventCategoryResponse])
async def list_event_categories(db: AsyncSession = Depends(get_db)):
    return list((await db.execute(select(EventCategory))).scalars().all())

@router.get("/", response_model=List[EventResponse])
@router.get("", response_model=List[EventResponse])
async def list_events(upcoming_only: bool = False, db: AsyncSession = Depends(get_db)):
    return await CommunityRepository(db).list_events(upcoming_only)

@router.post("/", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
async def create_event(request: Request, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    uid = current_user.id if current_user else None
    if "multipart/form-data" in request.headers.get("content-type", ""):
        form = await request.form()
        event = build_event_from_form(form, uid)
        db.add(event)
        await db.flush()
        attach_event_media(event, form)
    else:
        json_data = await request.json()
        for k in ("cover_image", "guest_photo"):
            if isinstance(json_data.get(k), dict):
                json_data[k] = None
        event = Event(**EventCreate(**json_data).model_dump(), created_by_id=uid)
        db.add(event)
    await db.commit()
    await db.refresh(event)
    return event

@router.get("/{id}", response_model=EventResponse)
@router.get("/{id}/", response_model=EventResponse)
async def get_event(id: int, db: AsyncSession = Depends(get_db)):
    e = await db.get(Event, id)
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    return e

@router.put("/{id}", response_model=EventResponse)
@router.put("/{id}/", response_model=EventResponse)
@router.patch("/{id}", response_model=EventResponse)
@router.patch("/{id}/", response_model=EventResponse)
async def update_event(id: int, request: Request, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    e = await db.get(Event, id)
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    if "multipart/form-data" in request.headers.get("content-type", ""):
        apply_event_form_update(e, await request.form())
    else:
        for f, v in EventUpdate(**(await request.json())).model_dump(exclude_unset=True).items():
            setattr(e, f, v)
    await db.commit()
    await db.refresh(e)
    return e

@router.delete("/{id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/{id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(id: int, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    e = await db.get(Event, id)
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    delete_s3_url(e.cover_image)
    delete_s3_url(e.guest_photo)
    for img in getattr(e, "images", []) or []:
        delete_s3_url(img.image)
    await db.delete(e)
    await db.commit()
    return None

@router.post("/{id}/notify")
@router.post("/{id}/notify/")
async def notify_event(id: int, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    e = await db.get(Event, id)
    if not e:
        raise HTTPException(status_code=404, detail="Event not found")
    count = await dispatch_broadcast(
        db=db, title=f"New Event: {e.title}", body=f"{e.venue_name} on {e.event_date.strftime('%d %b %Y')}",
        topic="all_users", data={"type": "event", "event_id": str(e.id), "title": str(e.title)},
        notification_type="event", related_id_field="related_event_id", related_id_val=e.id,
    )
    return {"status": "success", "success_count": count}
