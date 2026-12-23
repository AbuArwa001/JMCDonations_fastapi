from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from app.api.deps import get_db, require_permission
from app.models.prayer_times import City, PrayerCalculationSettings, PrayerTimeOverride
from app.schemas.v1.prayer_times import (
    CityResponse, CityCreate, CityUpdate, PrayerCalculationSettingsResponse,
    PrayerCalculationSettingsUpdate, PrayerTimeOverrideResponse, PrayerTimeOverrideCreate,
)
from app.services.prayer_calc import now_eat

router = APIRouter()


@router.get("/cities", response_model=List[CityResponse])
@router.get("/cities/", response_model=List[CityResponse], include_in_schema=False)
async def list_cities(db: AsyncSession = Depends(get_db)):
    return list((await db.execute(select(City).order_by(City.name.asc()))).scalars().all())


@router.post("/cities", response_model=CityResponse, status_code=status.HTTP_201_CREATED)
@router.post("/cities/", response_model=CityResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_city(data: CityCreate, current_user=Depends(require_permission("prayer_times.manage")), db: AsyncSession = Depends(get_db)):
    c = City(**data.model_dump())
    db.add(c)
    await db.commit()
    await db.refresh(c)
    return c


@router.patch("/cities/{city_id}", response_model=CityResponse)
@router.patch("/cities/{city_id}/", response_model=CityResponse, include_in_schema=False)
async def update_city(city_id: int, data: CityUpdate, current_user=Depends(require_permission("prayer_times.manage")), db: AsyncSession = Depends(get_db)):
    city = await db.get(City, city_id)
    if not city:
        raise HTTPException(status_code=404, detail="City not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(city, k, v)
    await db.commit()
    await db.refresh(city)
    return city


@router.get("/settings", response_model=PrayerCalculationSettingsResponse)
@router.get("/settings/", response_model=PrayerCalculationSettingsResponse, include_in_schema=False)
async def get_settings(db: AsyncSession = Depends(get_db)):
    s = (await db.execute(select(PrayerCalculationSettings))).scalars().first()
    if not s:
        s = PrayerCalculationSettings(calculation_method="MUSLIM_WORLD_LEAGUE", hijri_day_offset=0, hijri_rollover_at_maghrib=True)
        db.add(s)
        await db.commit()
        await db.refresh(s)
    return s


@router.put("/settings", response_model=PrayerCalculationSettingsResponse)
@router.put("/settings/", response_model=PrayerCalculationSettingsResponse, include_in_schema=False)
async def update_settings(data: PrayerCalculationSettingsUpdate, current_user=Depends(require_permission("prayer_times.manage")), db: AsyncSession = Depends(get_db)):
    s = (await db.execute(select(PrayerCalculationSettings))).scalars().first()
    if not s:
        s = PrayerCalculationSettings(
            calculation_method=data.calculation_method or "MUSLIM_WORLD_LEAGUE",
            hijri_day_offset=data.hijri_day_offset if data.hijri_day_offset is not None else 0,
            hijri_rollover_at_maghrib=data.hijri_rollover_at_maghrib if data.hijri_rollover_at_maghrib is not None else True,
        )
        db.add(s)
    else:
        if data.calculation_method is not None: s.calculation_method = data.calculation_method
        if data.hijri_day_offset is not None: s.hijri_day_offset = data.hijri_day_offset
        if data.hijri_rollover_at_maghrib is not None: s.hijri_rollover_at_maghrib = data.hijri_rollover_at_maghrib
    await db.commit()
    await db.refresh(s)
    return s


@router.get("/overrides", response_model=List[PrayerTimeOverrideResponse])
@router.get("/overrides/", response_model=List[PrayerTimeOverrideResponse], include_in_schema=False)
async def list_overrides(db: AsyncSession = Depends(get_db)):
    return list((await db.execute(select(PrayerTimeOverride).order_by(PrayerTimeOverride.date.desc()))).scalars().all())


@router.post("/overrides", response_model=PrayerTimeOverrideResponse, status_code=status.HTTP_201_CREATED)
@router.post("/overrides/", response_model=PrayerTimeOverrideResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_override(data: PrayerTimeOverrideCreate, current_user=Depends(require_permission("prayer_times.manage")), db: AsyncSession = Depends(get_db)):
    prayer = data.prayer_name.strip().lower()
    target_date = data.date or now_eat().date()
    if data.is_daily:
        existing = (await db.execute(
            select(PrayerTimeOverride).where(
                PrayerTimeOverride.city_id == data.city_id,
                func.lower(PrayerTimeOverride.prayer_name) == prayer,
                PrayerTimeOverride.is_daily == True,
            )
        )).scalars().first()
    else:
        existing = (await db.execute(
            select(PrayerTimeOverride).where(
                PrayerTimeOverride.city_id == data.city_id,
                func.lower(PrayerTimeOverride.prayer_name) == prayer,
                PrayerTimeOverride.date == target_date,
                PrayerTimeOverride.is_daily == False,
            )
        )).scalars().first()

    if existing:
        existing.date = target_date
        existing.overridden_time = data.overridden_time
        existing.reason = data.reason
        existing.is_daily = data.is_daily
        await db.commit()
        await db.refresh(existing)
        return existing

    ov = PrayerTimeOverride(
        city_id=data.city_id,
        date=target_date,
        prayer_name=prayer,
        overridden_time=data.overridden_time,
        reason=data.reason,
        is_daily=data.is_daily,
    )
    db.add(ov)
    await db.commit()
    await db.refresh(ov)
    return ov


@router.delete("/overrides/{override_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/overrides/{override_id}/", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def delete_override(override_id: int, current_user=Depends(require_permission("prayer_times.manage")), db: AsyncSession = Depends(get_db)):
    ov = await db.get(PrayerTimeOverride, override_id)
    if not ov:
        raise HTTPException(status_code=404, detail="Override not found")
    await db.delete(ov)
    await db.commit()
