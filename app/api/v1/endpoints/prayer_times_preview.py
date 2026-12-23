from datetime import date as date_type
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.models.prayer_times import City, PrayerCalculationSettings, PrayerTimeOverride
from app.schemas.v1.prayer_times import DailyPrayerTimesResponse
from app.services.prayer_calc import (
    KENYAN_DEFAULT_CITIES,
    calculate_prayer_times,
    format_hijri,
    now_eat,
)

router = APIRouter()


async def _resolve_city(db: AsyncSession, city: Optional[str]) -> City:
    city_obj = None
    if city:
        if str(city).isdigit():
            city_obj = await db.get(City, int(city))
        else:
            city_obj = (
                await db.execute(select(City).where(func.lower(City.name) == city.strip().lower()))
            ).scalars().first()
    if not city_obj:
        city_obj = (
            await db.execute(select(City).where(func.lower(City.name) == "nairobi"))
        ).scalars().first()
    if not city_obj:
        city_obj = (
            await db.execute(select(City).where(City.is_active == True).order_by(City.id.asc()))
        ).scalars().first()
    if not city_obj:
        city_obj = (await db.execute(select(City).order_by(City.id.asc()))).scalars().first()
    if not city_obj:
        for name, lat, lng in KENYAN_DEFAULT_CITIES:
            db.add(City(name=name, latitude=lat, longitude=lng, timezone="Africa/Nairobi", is_active=True))
        await db.commit()
        city_obj = (
            await db.execute(select(City).where(func.lower(City.name) == "nairobi"))
        ).scalars().first()
    if not city_obj:
        raise HTTPException(status_code=404, detail="No configured city found")
    return city_obj


async def _compute_daily_times(
    db: AsyncSession,
    city: Optional[str],
    target_date: Optional[date_type],
) -> DailyPrayerTimesResponse:
    eat_now = now_eat()
    day = target_date or eat_now.date()
    city_obj = await _resolve_city(db, city)

    settings = (await db.execute(select(PrayerCalculationSettings))).scalars().first()
    method = settings.calculation_method if settings else "MUSLIM_WORLD_LEAGUE"
    offset = int(settings.hijri_day_offset) if settings and settings.hijri_day_offset is not None else 0
    rollover = bool(settings.hijri_rollover_at_maghrib) if settings else True

    times = calculate_prayer_times(city_obj.latitude, city_obj.longitude, day, method=method)
    overrides = list((await db.execute(
        select(PrayerTimeOverride)
        .where(
            PrayerTimeOverride.city_id == city_obj.id,
            or_(PrayerTimeOverride.is_daily == True, PrayerTimeOverride.date == day),
        )
        .order_by(PrayerTimeOverride.is_daily.desc(), PrayerTimeOverride.id.asc())
    )).scalars().all())
    for ov in overrides:
        key = (ov.prayer_name or "").strip().lower()
        if key in times and ov.overridden_time:
            times[key] = ov.overridden_time.strftime("%H:%M")

    hijri_str = format_hijri(
        day,
        offset_days=offset,
        rollover_at_maghrib=rollover,
        maghrib_time=times.get("maghrib"),
        reference_now=eat_now,
    )

    return DailyPrayerTimesResponse(
        city=city_obj.name,
        date=day,
        hijri_date=hijri_str,
        calculation_method=method,
        hijri_day_offset=offset,
        hijri_rollover_at_maghrib=rollover,
        server_time_eat=eat_now.isoformat(),
        server_clock_eat=eat_now.strftime("%I:%M %p EAT"),
        **times,
    )


@router.get("/", response_model=DailyPrayerTimesResponse)
@router.get("", response_model=DailyPrayerTimesResponse, include_in_schema=False)
async def preview_prayer_times(
    city: Optional[str] = Query(None),
    target_date: Optional[date_type] = Query(None, alias="date"),
    db: AsyncSession = Depends(get_db),
):
    return await _compute_daily_times(db, city, target_date)


@router.get("/today", response_model=DailyPrayerTimesResponse)
@router.get("/today/", response_model=DailyPrayerTimesResponse, include_in_schema=False)
async def get_today_prayer_times(
    city: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    return await _compute_daily_times(db, city, None)
