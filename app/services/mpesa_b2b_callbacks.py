import logging
from datetime import datetime, timezone
from typing import Any, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.repositories.account_repo import TransferRepository

logger = logging.getLogger(__name__)


async def handle_b2b_result(payload: Dict[str, Any], db: AsyncSession) -> None:
    logger.info("M-Pesa B2B result callback: %s", payload)
    res = payload.get("Result", {})
    orig_id = res.get("OriginatorConversationID") or res.get("ConversationID")
    if not orig_id:
        return
    transfer = await TransferRepository(db).get_by_reference(orig_id)
    if not transfer:
        return
    if str(res.get("ResultCode")) == "0":
        transfer.status = "Completed"
        transfer.completed_at = datetime.now(timezone.utc).replace(tzinfo=None)
        if res.get("TransactionID"):
            transfer.transaction_reference = res["TransactionID"]
    else:
        transfer.status = "Failed"
        desc = res.get("ResultDesc") or "Safaricom B2B transfer failed"
        transfer.description = f"{transfer.description or ''} | {desc}".strip(" |")
    await db.commit()


async def handle_b2b_timeout(payload: Dict[str, Any], db: AsyncSession) -> None:
    logger.warning("M-Pesa B2B timeout callback: %s", payload)
    res = payload.get("Result", payload)
    orig_id = res.get("OriginatorConversationID") or res.get("ConversationID")
    if not orig_id:
        return
    transfer = await TransferRepository(db).get_by_reference(orig_id)
    if transfer and transfer.status == "Pending":
        transfer.status = "Failed"
        transfer.description = f"{transfer.description or ''} | Timed out at Safaricom".strip(" |")
        await db.commit()
