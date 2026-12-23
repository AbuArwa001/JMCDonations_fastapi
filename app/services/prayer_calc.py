import math
from datetime import date, datetime, timedelta, timezone
from typing import Dict, Optional, Tuple
from sqlalchemy import text

try:
    from zoneinfo import ZoneInfo
    EAT_TZ = ZoneInfo("Africa/Nairobi")
except Exception:
    EAT_TZ = timezone(timedelta(hours=3))

METHOD_ANGLES: Dict[str, Tuple[float, float]] = {
    "MUSLIM_WORLD_LEAGUE": (18.0, 17.0),
    "ISLAMIC_SOCIETY_OF_NORTH_AMERICA": (15.0, 15.0),
    "EGYPTIAN": (19.5, 17.5),
    "UMM_AL_QURA": (18.5, 0.0),  # Isha = Maghrib + 90 min
    "KARACHI": (18.0, 18.0),
    "TEHRAN": (17.7, 14.0),
    "SHIA": (16.0, 14.0),
}

HIJRI_MONTHS = [
    "Muharram", "Safar", "Rabi' al-Awwal", "Rabi' al-Thani",
    "Jumada al-Awwal", "Jumada al-Thani", "Rajab", "Sha'ban",
    "Ramadan", "Shawwal", "Dhu al-Qi'dah", "Dhu al-Hijjah",
]

KENYAN_DEFAULT_CITIES = [
    ("Nairobi", -1.286389, 36.817223),
    ("Mombasa", -4.043477, 39.668206),
    ("Kisumu", -0.091702, 34.767956),
    ("Nakuru", -0.303099, 36.080025),
    ("Eldoret", 0.514277, 35.269779),
    ("Garissa", -0.453229, 39.646099),
    ("Lamu", -2.271694, 40.902008),
    ("Malindi", -3.220194, 40.11689),
]


def now_eat() -> datetime:
    """Return current wall-clock time in East Africa Time (Africa/Nairobi, UTC+3)."""
    return datetime.now(EAT_TZ)


async def migrate_prayer_override_columns(conn) -> None:
    """Add is_daily column on prayer_time_overrides safely at startup."""
    try:
        if conn.dialect.name == "postgresql":
            await conn.execute(text("ALTER TABLE prayer_time_overrides ADD COLUMN IF NOT EXISTS is_daily BOOLEAN NOT NULL DEFAULT FALSE"))
        else:
            await conn.execute(text("ALTER TABLE prayer_time_overrides ADD COLUMN is_daily BOOLEAN NOT NULL DEFAULT FALSE"))
    except Exception:
        pass


def _d2r(d: float) -> float: return math.radians(d)
def _r2d(r: float) -> float: return math.degrees(r)


def _sun_position(jd: float) -> Tuple[float, float]:
    d = jd - 2451545.0
    g = (357.529 + 0.98560028 * d) % 360.0
    q = (280.459 + 0.98564736 * d) % 360.0
    l = (q + 1.915 * math.sin(_d2r(g)) + 0.020 * math.sin(_d2r(2 * g))) % 360.0
    e = 23.439 - 0.00000036 * d
    ra = _r2d(math.atan2(math.cos(_d2r(e)) * math.sin(_d2r(l)), math.cos(_d2r(l)))) / 15.0
    ra = ra % 24.0
    decl = _r2d(math.asin(math.sin(_d2r(e)) * math.sin(_d2r(l))))
    eqt = q / 15.0 - ra
    if eqt > 12: eqt -= 24
    if eqt < -12: eqt += 24
    return decl, eqt


def _hour_angle(lat: float, decl: float, angle: float) -> float:
    num = -math.sin(_d2r(angle)) - math.sin(_d2r(lat)) * math.sin(_d2r(decl))
    den = math.cos(_d2r(lat)) * math.cos(_d2r(decl))
    val = max(-1.0, min(1.0, num / den))
    return _r2d(math.acos(val)) / 15.0


def _fmt(hours: float) -> str:
    h_mod = hours % 24.0
    total_mins = int(round(h_mod * 60))
    return f"{(total_mins // 60) % 24:02d}:{total_mins % 60:02d}"


def format_hijri(
    target: date,
    offset_days: int = 0,
    rollover_at_maghrib: bool = True,
    maghrib_time: Optional[str] = None,
    reference_now: Optional[datetime] = None,
) -> str:
    now = reference_now or now_eat()
    extra_day = 0
    if rollover_at_maghrib and target == now.date():
        mh, mm = 18, 30
        if maghrib_time and ":" in maghrib_time:
            try:
                p = maghrib_time.strip().split(":")
                mh, mm = int(p[0]), int(p[1])
            except Exception:
                pass
        if (now.hour, now.minute) >= (mh, mm):
            extra_day = 1

    dt = datetime(target.year, target.month, target.day, 12, 0, 0, tzinfo=timezone.utc) + timedelta(
        days=offset_days + extra_day
    )
    jd = dt.timestamp() / 86400.0 + 2440587.5
    l = int(math.floor(jd - 1948440 + 10632))
    n = int(math.floor((l - 1) / 10631))
    l2 = l - 10631 * n + 354
    j = int(math.floor((10985 - l2) / 5316)) * int(math.floor((50 * l2) / 17719)) + int(math.floor(l2 / 5670)) * int(math.floor((43 * l2) / 15238))
    l3 = l2 - int(math.floor((30 - j) / 15)) * int(math.floor((17719 * j) / 50)) - int(math.floor(j / 16)) * int(math.floor((15238 * j) / 43)) + 29
    m = int(math.floor((24 * l3) / 709))
    d = l3 - int(math.floor((709 * m) / 24))
    y = 30 * n + j - 30
    return f"{d} {HIJRI_MONTHS[max(0, min(11, m - 1))]} {y} AH"


def calculate_prayer_times(
    lat: float,
    lng: float,
    target: date,
    method: str = "MUSLIM_WORLD_LEAGUE",
    tz_offset: float = 3.0,
) -> Dict[str, str]:
    jd = (datetime(target.year, target.month, target.day, 12, 0, 0, tzinfo=timezone.utc).timestamp() / 86400.0) + 2440587.5
    decl, eqt = _sun_position(jd)
    dhuhr = 12.0 + tz_offset - lng / 15.0 - eqt
    fajr_ang, isha_ang = METHOD_ANGLES.get((method or "").upper(), (18.0, 17.0))

    sunrise = dhuhr - _hour_angle(lat, decl, 0.833)
    maghrib = dhuhr + _hour_angle(lat, decl, 0.833)
    fajr = dhuhr - _hour_angle(lat, decl, fajr_ang)
    asr_ang = -_r2d(math.atan(1.0 / (1.0 + math.tan(abs(_d2r(lat - decl))))))
    asr = dhuhr + _hour_angle(lat, decl, asr_ang)
    isha = (maghrib + 1.5) if isha_ang == 0.0 else (dhuhr + _hour_angle(lat, decl, isha_ang))

    return {
        "fajr": _fmt(fajr), "sunrise": _fmt(sunrise), "dhuhr": _fmt(dhuhr),
        "asr": _fmt(asr), "maghrib": _fmt(maghrib), "isha": _fmt(isha),
    }
