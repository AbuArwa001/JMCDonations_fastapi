import asyncio
import logging
from app.core.database import AsyncSessionLocal
from app.services.member_cleanup_service import cleanup_play_test_accounts

logger = logging.getLogger(__name__)
WEEKLY_INTERVAL_SECONDS = 7 * 24 * 60 * 60


async def weekly_member_cleanup_loop() -> None:
    """Safely removes zero-activity Google Play synthetic test bot accounts weekly."""
    await asyncio.sleep(300)
    while True:
        try:
            async with AsyncSessionLocal() as db:
                res = await cleanup_play_test_accounts(db, min_age_days=3)
                if res.get("deleted_count", 0) > 0:
                    logger.info("Weekly bot cleanup removed %s synthetic test accounts", res["deleted_count"])
        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.warning("Weekly member cleanup error: %s", exc)
        await asyncio.sleep(WEEKLY_INTERVAL_SECONDS)
