from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.models.itikaf import ItikafRegistration, ItikafSeason
from app.schemas.v1.itikaf import ItikafSeasonCreate, ItikafSeasonResponse, ItikafSeasonUpdate

router = APIRouter()


async def ensure_default_season(db: AsyncSession) -> None:
    existing = (await db.execute(select(ItikafSeason).limit(1))).scalars().first()
    if not existing:
        db.add(ItikafSeason(
            title="Itikaf 1447 / 2026",
            season_label="1447/2026",
            hijri_year="1447",
            gregorian_year=2026,
            description="Last 10 Nights Spiritual Retreat at Jamia Mosque Nairobi",
            is_open=True,
        ))
        await db.commit()


@router.get("/seasons", response_model=List[ItikafSeasonResponse])
@router.get("/seasons/", response_model=List[ItikafSeasonResponse])
async def list_itikaf_seasons(open_only: bool = False, db: AsyncSession = Depends(get_db)):
    await ensure_default_season(db)
    stmt = select(ItikafSeason)
    if open_only:
        stmt = stmt.where(ItikafSeason.is_open.is_(True))
    seasons = list((await db.execute(stmt.order_by(ItikafSeason.gregorian_year.desc(), ItikafSeason.id.desc()))).scalars().all())
    counts_rows = (await db.execute(select(ItikafRegistration.season_label, func.count(ItikafRegistration.id)).group_by(ItikafRegistration.season_label))).all()
    counts = {lbl: int(c) for lbl, c in counts_rows}
    out = []
    for s in seasons:
        resp = ItikafSeasonResponse.model_validate(s)
        resp.registration_count = counts.get(s.season_label, 0)
        out.append(resp)
    return out


@router.post("/seasons", response_model=ItikafSeasonResponse, status_code=status.HTTP_201_CREATED)
@router.post("/seasons/", response_model=ItikafSeasonResponse, status_code=status.HTTP_201_CREATED)
async def create_itikaf_season(data: ItikafSeasonCreate, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    dup = (await db.execute(select(ItikafSeason).where(ItikafSeason.season_label == data.season_label.strip()))).scalars().first()
    if dup:
        raise HTTPException(status_code=400, detail=f"Itikaf season '{data.season_label}' already exists.")
    s = ItikafSeason(**data.model_dump())
    s.season_label = s.season_label.strip()
    db.add(s)
    await db.commit()
    await db.refresh(s)
    resp = ItikafSeasonResponse.model_validate(s)
    resp.registration_count = 0
    return resp


@router.patch("/seasons/{season_id}", response_model=ItikafSeasonResponse)
@router.patch("/seasons/{season_id}/", response_model=ItikafSeasonResponse)
async def update_itikaf_season(season_id: int, data: ItikafSeasonUpdate, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    s = await db.get(ItikafSeason, season_id)
    if not s:
        raise HTTPException(status_code=404, detail="Itikaf season not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(s, k, v)
    await db.commit()
    await db.refresh(s)
    cnt = (await db.execute(select(func.count(ItikafRegistration.id)).where(ItikafRegistration.season_label == s.season_label))).scalar() or 0
    resp = ItikafSeasonResponse.model_validate(s)
    resp.registration_count = int(cnt)
    return resp


@router.delete("/seasons/{season_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/seasons/{season_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_itikaf_season(season_id: int, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    s = await db.get(ItikafSeason, season_id)
    if not s:
        raise HTTPException(status_code=404, detail="Itikaf season not found")
    await db.delete(s)
    await db.commit()
