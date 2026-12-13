import logging
import re
import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Set
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.users import User
from app.models.transactions import Transaction
from app.models.itikaf import ItikafRegistration
from app.models.events import EventRegistration
from app.services.firebase import init_firebase

logger = logging.getLogger(__name__)
PLAY_BOT_EMAIL_RE = re.compile(r"^[a-z]+\.\d{5}@gmail\.com$", re.IGNORECASE)


async def _get_protected_user_ids(db: AsyncSession, candidate_ids: List[uuid.UUID]) -> Set[uuid.UUID]:
    if not candidate_ids:
        return set()
    protected: Set[uuid.UUID] = set()
    for model, col in [
        (Transaction, Transaction.user_id),
        (ItikafRegistration, ItikafRegistration.user_id),
        (EventRegistration, EventRegistration.user_id),
    ]:
        rows = (await db.execute(select(col).where(col.in_(candidate_ids)).distinct())).scalars().all()
        protected.update(r for r in rows if r is not None)
    return protected


def _delete_firebase_uids(uids: List[str]) -> None:
    if not uids:
        return
    try:
        from firebase_admin import auth
        init_firebase()
        for uid in uids:
            try:
                auth.delete_user(uid)
            except Exception:
                pass
    except Exception as exc:
        logger.warning("Firebase cleanup skipped: %s", exc)


async def safe_bulk_delete_members(db: AsyncSession, user_ids: List[uuid.UUID]) -> Dict[str, int]:
    if not user_ids:
        return {"deleted_count": 0, "skipped_staff": 0, "skipped_with_activity": 0}
    users = list((await db.execute(select(User).where(User.id.in_(user_ids)))).scalars().all())
    skipped_staff = 0
    non_staff: List[User] = []
    for u in users:
        if u.is_admin or u.role_id is not None:
            skipped_staff += 1
        else:
            non_staff.append(u)

    protected_ids = await _get_protected_user_ids(db, [u.id for u in non_staff])
    deletable = [u for u in non_staff if u.id not in protected_ids]
    skipped_activity = len(non_staff) - len(deletable)

    if deletable:
        del_ids = [u.id for u in deletable]
        fb_uids = [u.firebase_uid for u in deletable if u.firebase_uid]
        await db.execute(delete(User).where(User.id.in_(del_ids), User.is_admin.is_(False)))
        await db.commit()
        _delete_firebase_uids(fb_uids)

    return {
        "deleted_count": len(deletable),
        "skipped_staff": skipped_staff,
        "skipped_with_activity": skipped_activity,
    }


async def cleanup_play_test_accounts(db: AsyncSession, min_age_days: int = 0) -> Dict[str, int]:
    stmt = select(User).where(User.is_admin.is_(False), User.role_id.is_(None))
    if min_age_days > 0:
        cutoff = datetime.utcnow() - timedelta(days=min_age_days)
        stmt = stmt.where((User.ss_login.is_(None)) | (User.ss_login <= cutoff))
    candidates = list((await db.execute(stmt)).scalars().all())
    bot_ids = [u.id for u in candidates if u.email and PLAY_BOT_EMAIL_RE.match(u.email.strip())]
    return await safe_bulk_delete_members(db, bot_ids)
