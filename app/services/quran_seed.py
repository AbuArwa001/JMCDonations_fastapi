import logging
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.quran import Reciter, QuranSettings

logger = logging.getLogger(__name__)

DEFAULT_QARIS = [
    {"code": "afs", "name": "Mishary Rashid Alafasy", "server_url": "https://everyayah.com/data/Alafasy_128kbps/", "style": "Murattal", "bio": "Renowned Kuwaiti Qari and Imam of the Grand Mosque in Kuwait.", "is_default": True, "sort_order": 1},
    {"code": "basit", "name": "Abdul Basit Abdul Samad", "server_url": "https://everyayah.com/data/Abdul_Basit_Murattal_192kbps/", "style": "Murattal", "bio": "Classic Egyptian master of Tajwid and Murattal recitation.", "is_default": False, "sort_order": 2},
    {"code": "husr", "name": "Mahmoud Khalil Al-Husary", "server_url": "https://everyayah.com/data/Husary_128kbps/", "style": "Murattal", "bio": "Acclaimed Egyptian Qari celebrated for precision in Tajwid.", "is_default": False, "sort_order": 3},
    {"code": "maher", "name": "Maher Al Muaiqly", "server_url": "https://everyayah.com/data/MaherAlMuaiqly128kbps/", "style": "Murattal", "bio": "Imam of Masjid al-Haram in Makkah with a serene recitation.", "is_default": False, "sort_order": 4},
    {"code": "hani", "name": "Hani Ar-Rifai", "server_url": "https://everyayah.com/data/Hani_Rifai_192kbps/", "style": "Murattal", "bio": "Saudi Qari known for deeply reflective recitation.", "is_default": False, "sort_order": 5},
    {"code": "s_gmd", "name": "Saad Al-Ghamdi", "server_url": "https://everyayah.com/data/Ghamadi_40kbps/", "style": "Murattal", "bio": "Former Imam of Masjid an-Nabawi in Madinah.", "is_default": False, "sort_order": 6},
    {"code": "minsh", "name": "Mohammed Siddiq Al-Minshawi", "server_url": "https://everyayah.com/data/Minshawy_Murattal_128kbps/", "style": "Murattal", "bio": "Beloved Egyptian reciter treasured across the Muslim world.", "is_default": False, "sort_order": 7},
    {"code": "shur", "name": "Saud Al-Shuraim", "server_url": "https://everyayah.com/data/Saood_ash-Shuraym_128kbps/", "style": "Murattal", "bio": "Long-serving Imam and Khateeb of Masjid al-Haram.", "is_default": False, "sort_order": 8},
    {"code": "shatri", "name": "Abu Bakr Al-Shatri", "server_url": "https://everyayah.com/data/Abu_Bakr_Ash-Shaatree_128kbps/", "style": "Murattal", "bio": "Saudi Qari with a distinctive melodious Murattal cadence.", "is_default": False, "sort_order": 9},
    {"code": "ajm", "name": "Ahmad Al-Ajmy", "server_url": "https://everyayah.com/data/Ahmed_ibn_Ali_al-Ajamy_128kbps_ketaballah.net/", "style": "Murattal", "bio": "Popular Saudi reciter noted for emotional clarity.", "is_default": False, "sort_order": 10},
]

_RECITER_COLUMNS = [
    ("code", "VARCHAR(50)"),
    ("server_url", "VARCHAR(1000)"),
    ("style", "VARCHAR(80) DEFAULT 'Murattal'"),
    ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
    ("is_default", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("sort_order", "INTEGER NOT NULL DEFAULT 0"),
]


async def migrate_reciter_columns(conn) -> None:
    """Safely add new reciter columns on PostgreSQL or SQLite without destructive schema changes."""
    dialect = conn.dialect.name
    for col, col_type in _RECITER_COLUMNS:
        try:
            if dialect == "postgresql":
                await conn.execute(text(f"ALTER TABLE reciters ADD COLUMN IF NOT EXISTS {col} {col_type}"))
            else:
                await conn.execute(text(f"ALTER TABLE reciters ADD COLUMN {col} {col_type}"))
        except Exception as e:
            logger.debug(f"Column migration skip for reciters.{col}: {e}")


def _norm_qari(name: str) -> str:
    n = (name or "").strip().lower()
    for prefix in ("sheikh ", "shaykh ", "qari ", "imam "):
        if n.startswith(prefix):
            n = n[len(prefix):].strip()
    return n


async def ensure_default_quran_data(db: AsyncSession) -> QuranSettings:
    existing = list((await db.execute(select(Reciter).order_by(Reciter.sort_order.asc(), Reciter.id.asc()))).scalars().all())
    by_name = {_norm_qari(r.name): r for r in existing}

    changed = False
    if not existing:
        for item in DEFAULT_QARIS:
            db.add(Reciter(**item, is_active=True))
        changed = True
    else:
        has_default = any(r.is_default for r in existing)
        for item in DEFAULT_QARIS:
            match = by_name.get(_norm_qari(item["name"]))
            if match:
                if not match.server_url:
                    match.server_url = item["server_url"]
                    changed = True
                if not match.code:
                    match.code = item["code"]
                    changed = True
                if not match.style:
                    match.style = item["style"]
                    changed = True
                if not match.sort_order:
                    match.sort_order = item["sort_order"]
                    changed = True
                if not has_default and item.get("is_default"):
                    match.is_default = True
                    changed = True

    if changed:
        await db.commit()
        existing = list((await db.execute(select(Reciter).order_by(Reciter.sort_order.asc(), Reciter.id.asc()))).scalars().all())

    settings = (await db.execute(select(QuranSettings))).scalars().first()
    if not settings:
        default_r = next((r for r in existing if r.is_default), existing[0] if existing else None)
        settings = QuranSettings(
            default_reciter_id=default_r.id if default_r else None,
            default_view_mode="realMushaf",
            default_font_size=22.0,
            enable_audio_playback=True,
            enable_audio_downloads=True,
            enable_mushaf_mode=True,
            enable_flowing_mode=True,
            featured_surah_number=18,
            featured_note="Recommended reading: Surah Al-Kahf",
        )
        db.add(settings)
        await db.commit()
        await db.refresh(settings)
    return settings
