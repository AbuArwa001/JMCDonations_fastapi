from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from app.api.deps import get_db, get_optional_current_user, require_permission
from app.models.events import Event, EventRegistration
from app.models.users import User
from app.schemas.v1.events import EventRegistrationCreate, EventRegistrationResponse

router = APIRouter()


@router.post("/{event_id}/register", response_model=EventRegistrationResponse, status_code=status.HTTP_201_CREATED)
@router.post("/{event_id}/register/", response_model=EventRegistrationResponse, status_code=status.HTTP_201_CREATED)
async def register_for_event(
    event_id: int,
    payload: Optional[EventRegistrationCreate] = None,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    event = await db.get(Event, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")

    full_name = (payload.full_name if payload else None) or (current_user.name if current_user else None) or (current_user.username if current_user else "Guest Attendee")
    email = (payload.email if payload else None) or (current_user.email if current_user else None)
    phone = (payload.phone if payload else None) or (current_user.phone_number if current_user else None)

    if current_user:
        existing = (await db.execute(
            select(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.user_id == current_user.id)
        )).scalars().first()
        if existing:
            return existing
    elif email:
        existing = (await db.execute(
            select(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.email == email)
        )).scalars().first()
        if existing:
            return existing

    reg = EventRegistration(
        event_id=event_id,
        user_id=current_user.id if current_user else None,
        full_name=full_name,
        email=email,
        phone=phone,
    )
    db.add(reg)
    await db.commit()
    await db.refresh(reg)
    return reg


@router.delete("/{event_id}/register", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/{event_id}/register/", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_event_registration(
    event_id: int,
    current_user: Optional[User] = Depends(get_optional_current_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user:
        await db.execute(
            delete(EventRegistration).where(EventRegistration.event_id == event_id, EventRegistration.user_id == current_user.id)
        )
        await db.commit()


@router.get("/{event_id}/registrations", response_model=List[EventRegistrationResponse])
@router.get("/{event_id}/registrations/", response_model=List[EventRegistrationResponse])
async def list_event_registrations(
    event_id: int,
    current_user=Depends(require_permission("events.manage")),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(
        select(EventRegistration).where(EventRegistration.event_id == event_id).order_by(EventRegistration.created_at.desc())
    )
    return list(res.scalars().all())
