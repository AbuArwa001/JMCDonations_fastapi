import uuid
from typing import Optional
from fastapi import APIRouter, Body, Depends, HTTPException, UploadFile, File
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, get_current_active_user
from app.services.aws import upload_uploadfile_to_key, delete_s3_url
from app.services.s3_paths import user_avatar_key
from app.services.user_account_deletion import soft_delete_user_account
from app.services.user_service import get_user_response
from app.models.users import User, UserNotificationState
from app.schemas.v1.users import (
    UserResponse, UserUpdate, NotificationStateResponse,
    NotificationStateUpdate, NotificationSyncRequest,
)

router = APIRouter()


class AccountDeleteRequest(BaseModel):
    reason: Optional[str] = None


@router.get("/me", response_model=UserResponse)
async def get_current_user_profile(current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    return await get_user_response(db, current_user)


@router.patch("/me", response_model=UserResponse)
async def update_current_user_profile(user_in: UserUpdate, current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    for field, val in user_in.model_dump(exclude_unset=True).items():
        setattr(current_user, field, val)
    await db.commit()
    return await get_user_response(db, current_user)


@router.post("/me/avatar", response_model=UserResponse)
async def upload_avatar(file: UploadFile = File(...), current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    old_url = current_user.profile_image_url
    try:
        key = user_avatar_key(current_user.email, current_user.id, file.filename or "profile_photo.png")
        avatar_url = upload_uploadfile_to_key(file, key, content_type_fallback="image/png")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload avatar to S3: {e}")
    current_user.profile_image_url = avatar_url
    await db.commit()
    if old_url and old_url != avatar_url:
        delete_s3_url(old_url)
    return await get_user_response(db, current_user)


async def _get_or_create_state(db: AsyncSession, user_id: uuid.UUID) -> UserNotificationState:
    st = await db.get(UserNotificationState, user_id)
    if not st:
        st = UserNotificationState(user_id=user_id, deleted_ids=[], read_ids=[])
        db.add(st)
    return st


@router.get("/me/notifications", response_model=NotificationStateResponse)
async def get_user_notifications(current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    st = await db.get(UserNotificationState, current_user.id)
    return NotificationStateResponse(deleted_ids=st.deleted_ids if st else [], read_ids=st.read_ids if st else [])


@router.post("/me/notifications/sync", response_model=NotificationStateResponse)
async def sync_notifications(req: NotificationSyncRequest, current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    st = await _get_or_create_state(db, current_user.id)
    st.deleted_ids = list(set((st.deleted_ids or []) + req.deleted_ids))
    st.read_ids = list(set((st.read_ids or []) + req.read_ids))
    await db.commit()
    return NotificationStateResponse(deleted_ids=st.deleted_ids, read_ids=st.read_ids)


@router.post("/me/notifications/delete", response_model=NotificationStateResponse)
@router.post("/me/notifications/clear-all", response_model=NotificationStateResponse)
async def delete_notifications(req: NotificationStateUpdate, current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    st = await _get_or_create_state(db, current_user.id)
    st.deleted_ids = list(set((st.deleted_ids or []) + req.notification_ids))
    await db.commit()
    return NotificationStateResponse(deleted_ids=st.deleted_ids, read_ids=st.read_ids)


@router.post("/me/notifications/read", response_model=NotificationStateResponse)
async def mark_notifications_read(req: NotificationStateUpdate, current_user: User = Depends(get_current_active_user), db: AsyncSession = Depends(get_db)):
    st = await _get_or_create_state(db, current_user.id)
    st.read_ids = list(set((st.read_ids or []) + req.notification_ids))
    await db.commit()
    return NotificationStateResponse(deleted_ids=st.deleted_ids, read_ids=st.read_ids)


@router.delete("/me")
@router.delete("/me/", include_in_schema=False)
@router.post("/me/delete")
@router.post("/me/delete/", include_in_schema=False)
async def soft_delete_my_account(
    payload: Optional[AccountDeleteRequest] = Body(default=None),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
):
    return await soft_delete_user_account(
        db, current_user, reason=payload.reason if payload else None
    )
