from datetime import date as date_type
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db
from app.models.prayer_times import City, PrayerCalculationSettings, PrayerTimeOverride
from app.schemas.v1.prayer_times import DailyPrayerTimesResponse
from app.services.prayer_calc import calculate_prayer_times, format_hijri

router = APIRouter()


@router.get("/", response_model=DailyPrayerTimesResponse)
@router.get("", response_model=DailyPrayerTimesResponse, include_in_schema=False)
async def preview_prayer_times(
    city: Optional[str] = Query(None),
    target_date: Optional[date_type] = Query(None, alias="date"),
    db: AsyncSession = Depends(get_db),
):
    day = target_date or date_type.today()
    city_obj = None
    if city:
        if city.isdigit():
            city_obj = await db.get(City, int(city))
        else:
            city_obj = (await db.execute(select(City).where(func.lower(City.name) == city.strip().lower()))).scalars().first()
    if not city_obj:
        city_obj = (await db.execute(select(City).order_by(City.id.asc()))).scalars().first()
    if not city_obj:
        raise HTTPException(status_code=404, detail="No configured city found")

    settings = (await db.execute(select(PrayerCalculationSettings))).scalars().first()
    method = settings.calculation_method if settings else "MUSLIM_WORLD_LEAGUE"
    offset = settings.hijri_day_offset if settings else 0

    times = calculate_prayer_times(city_obj.latitude, city_obj.longitude, day, method=method)
    overrides = list((await db.execute(
        select(PrayerTimeOverride).where(PrayerTimeOverride.city_id == city_obj.id, PrayerTimeOverride.date == day)
    )).scalars().all())
    for ov in overrides:
        key = (ov.prayer_name or "").strip().lower()
        if key in times and ov.overridden_time:
            times[key] = ov.overridden_time.strftime("%H:%M")

    return DailyPrayerTimesResponse(
        city=city_obj.name, date=day, hijri_date=format_hijri(day, offset), **times
    )
