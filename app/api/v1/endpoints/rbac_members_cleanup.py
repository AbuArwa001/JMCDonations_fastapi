import uuid
from typing import List
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, get_current_super_admin
from app.models.users import User
from app.services.member_cleanup_service import (
    cleanup_play_test_accounts,
    safe_bulk_delete_members,
)

router = APIRouter()


class BulkDeleteMembersRequest(BaseModel):
    user_ids: List[uuid.UUID]


@router.post("/members/bulk-delete")
@router.post("/members/bulk-delete/", include_in_schema=False)
async def bulk_delete_members(
    req: BulkDeleteMembersRequest,
    current_user: User = Depends(get_current_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return await safe_bulk_delete_members(db, req.user_ids)


@router.post("/members/cleanup-test-bots")
@router.post("/members/cleanup-test-bots/", include_in_schema=False)
async def cleanup_test_bots(
    current_user: User = Depends(get_current_super_admin),
    db: AsyncSession = Depends(get_db),
):
    return await cleanup_play_test_accounts(db, min_age_days=0)
