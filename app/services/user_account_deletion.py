import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy import delete, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.donations import SavedDonation
from app.models.users import User, UserNotificationState, UserPaymentAccount
from app.services.aws import delete_s3_url
from app.services.member_cleanup_service import _delete_firebase_uids

logger = logging.getLogger(__name__)

_USER_SOFT_DELETE_COLUMNS = [
    ("is_deleted", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("deleted_at", "TIMESTAMP"),
    ("deletion_reason", "VARCHAR(500)"),
    ("deleted_email", "VARCHAR(254)"),
]


async def migrate_user_soft_delete_columns(conn) -> None:
    """Add soft-delete columns on users table safely at startup."""
    dialect = conn.dialect.name
    for col, col_type in _USER_SOFT_DELETE_COLUMNS:
        try:
            if dialect == "postgresql":
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN IF NOT EXISTS {col} {col_type}"))
            else:
                await conn.execute(text(f"ALTER TABLE users ADD COLUMN {col} {col_type}"))
        except Exception as exc:
            logger.debug("Column migration skip for users.%s: %s", col, exc)


async def soft_delete_user_account(
    db: AsyncSession,
    user: User,
    reason: Optional[str] = None,
) -> Dict[str, Any]:
    """Soft-delete a non-staff user account while preserving donation receipts and freeing credentials."""
    if user.is_admin or user.role_id is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Staff portal accounts cannot be self-deleted. Please ask a Super Admin to revoke staff access first.",
        )

    if getattr(user, "is_deleted", False):
        return {
            "success": True,
            "message": "Your account has already been deleted.",
            "deleted_at": user.deleted_at.isoformat() if user.deleted_at else None,
        }

    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    orig_email = user.email
    fb_uid = user.firebase_uid
    old_avatar = user.profile_image_url

    await db.execute(delete(UserPaymentAccount).where(UserPaymentAccount.user_id == user.id))
    await db.execute(delete(SavedDonation).where(SavedDonation.user_id == user.id))
    await db.execute(delete(UserNotificationState).where(UserNotificationState.user_id == user.id))

    user.is_deleted = True
    user.is_active = False
    user.deleted_at = now_utc
    user.deletion_reason = reason.strip()[:500] if reason and reason.strip() else None
    user.deleted_email = orig_email
    user.email = f"deleted_{user.id}@deleted.jamiamosque.local"
    user.username = f"deleted_{uuid.uuid4().hex[:12]}"
    user.firebase_uid = None
    user.fcm_token = None
    user.phone_number = None
    user.address = None
    user.bio = None
    user.default_donation_account = None
    user.profile_image_url = None
    user.hashed_password = None

    await db.commit()

    if old_avatar:
        try:
            delete_s3_url(old_avatar)
        except Exception:
            pass
    if fb_uid:
        _delete_firebase_uids([fb_uid])

    return {
        "success": True,
        "message": "Your account has been deleted.",
        "deleted_at": now_utc.isoformat(),
    }
