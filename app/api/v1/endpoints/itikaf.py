import uuid
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, get_db, get_optional_current_user, require_permission
from app.models.core_config import AppFeature
from app.models.itikaf import ItikafRegistration, ItikafSeason
from app.schemas.v1.itikaf import ItikafRegistrationResponse, ItikafStatusUpdate
from app.services.aws import delete_s3_url, upload_uploadfile_to_key
from app.services.s3_paths import itikaf_id_doc_key, itikaf_passport_key

router = APIRouter()
VALID_STATUSES = {"Pending", "Approved", "Rejected", "Checked-In"}

@router.post("/register", response_model=ItikafRegistrationResponse, status_code=status.HTTP_201_CREATED)
@router.post("/register/", response_model=ItikafRegistrationResponse, status_code=status.HTTP_201_CREATED)
async def register_itikaf(request: Request, user=Depends(get_optional_current_user), db: AsyncSession = Depends(get_db)):
    feat = (await db.execute(select(AppFeature).where(AppFeature.name == "itikaf_connect"))).scalars().first()
    if feat and not feat.is_active:
        raise HTTPException(status_code=403, detail="Itikaf Connect registration is currently closed.")
    form = await request.form()
    req_fields = ["full_name", "id_number", "phone_number", "next_of_kin_name", "next_of_kin_phone", "residential_area"]
    vals = {k: str(form.get(k) or "").strip() for k in req_fields}
    if any(not v for v in vals.values()):
        raise HTTPException(status_code=400, detail="All personal and next-of-kin fields are required.")
    passport, id_doc = form.get("passport_photo"), form.get("id_document")
    if not passport or not hasattr(passport, "filename") or not passport.filename:
        raise HTTPException(status_code=400, detail="Passport-size photo is required.")
    if not id_doc or not hasattr(id_doc, "filename") or not id_doc.filename:
        raise HTTPException(status_code=400, detail="Copy of ID/Passport is required.")
    season_id_raw = form.get("season_id")
    season_obj = await db.get(ItikafSeason, int(season_id_raw)) if season_id_raw and str(season_id_raw).isdigit() else None
    if not season_obj and form.get("season_label"):
        season_obj = (await db.execute(select(ItikafSeason).where(ItikafSeason.season_label == str(form.get("season_label")).strip()))).scalars().first()
    if season_obj:
        if season_obj.end_date and season_obj.end_date < date.today():
            if season_obj.is_open:
                season_obj.is_open = False
                await db.commit()
            raise HTTPException(status_code=403, detail=f"Registration deadline for {season_obj.title} has passed.")
        if not season_obj.is_open:
            raise HTTPException(status_code=403, detail=f"Registration for {season_obj.title} is closed.")
        if season_obj.max_capacity:
            cur = (await db.execute(select(func.count(ItikafRegistration.id)).where(ItikafRegistration.season_label == season_obj.season_label))).scalar() or 0
            if cur >= season_obj.max_capacity:
                raise HTTPException(status_code=400, detail=f"{season_obj.title} has reached full capacity.")
        if user:
            limit_u = season_obj.max_per_user or 3
            mine = (await db.execute(select(func.count(ItikafRegistration.id)).where(ItikafRegistration.user_id == user.id, ItikafRegistration.season_label == season_obj.season_label))).scalar() or 0
            if mine >= limit_u:
                raise HTTPException(status_code=400, detail=f"Limit of {limit_u} applications per account reached. Ask other participants to download the Jamia Mosque app to register.")
    season = season_obj.season_label if season_obj else str(form.get("season_label") or "1447/2026").strip()
    hijri_tag = (season_obj.hijri_year if season_obj else season.split("/")[0])[:6]
    medical = str(form.get("medical_condition") or "None").strip() or "None"
    reg = ItikafRegistration(
        registration_code=f"ITK-{hijri_tag}-{uuid.uuid4().hex[:5].upper()}", season_id=season_obj.id if season_obj else None,
        season_label=season, user_id=user.id if user else None, medical_condition=medical,
        passport_photo_url="", id_document_url="", status="Pending", **vals,
    )
    db.add(reg)
    await db.flush()
    try:
        reg.passport_photo_url = upload_uploadfile_to_key(passport, itikaf_passport_key(season, reg.full_name, reg.id, passport.filename), "image/jpeg")
        reg.id_document_url = upload_uploadfile_to_key(id_doc, itikaf_id_doc_key(season, reg.full_name, reg.id, id_doc.filename), "image/jpeg")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to upload documents to S3: {e}")
    await db.commit()
    await db.refresh(reg)
    return reg

@router.get("/me", response_model=List[ItikafRegistrationResponse])
@router.get("/me/", response_model=List[ItikafRegistrationResponse])
async def my_itikaf_registrations(user=Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = select(ItikafRegistration).where(ItikafRegistration.user_id == user.id).order_by(ItikafRegistration.created_at.desc())
    return list((await db.execute(stmt)).scalars().all())

@router.get("/registrations", response_model=List[ItikafRegistrationResponse])
@router.get("/registrations/", response_model=List[ItikafRegistrationResponse])
async def list_itikaf_registrations(
    status_filter: Optional[str] = Query(None, alias="status"), search: Optional[str] = Query(None),
    current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db),
):
    stmt = select(ItikafRegistration)
    if status_filter:
        stmt = stmt.where(ItikafRegistration.status == status_filter)
    if search:
        q = f"%{search.strip()}%"
        stmt = stmt.where(or_(
            ItikafRegistration.full_name.ilike(q), ItikafRegistration.id_number.ilike(q),
            ItikafRegistration.phone_number.ilike(q), ItikafRegistration.registration_code.ilike(q),
            ItikafRegistration.residential_area.ilike(q),
        ))
    return list((await db.execute(stmt.order_by(ItikafRegistration.created_at.desc()))).scalars().all())

@router.patch("/registrations/{reg_id}", response_model=ItikafRegistrationResponse)
@router.patch("/registrations/{reg_id}/", response_model=ItikafRegistrationResponse)
async def update_itikaf_registration(reg_id: int, data: ItikafStatusUpdate, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    reg = await db.get(ItikafRegistration, reg_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registration not found")
    if data.status is not None:
        if data.status not in VALID_STATUSES:
            raise HTTPException(status_code=400, detail=f"Invalid status. Allowed: {', '.join(sorted(VALID_STATUSES))}")
        reg.status = data.status
    if data.admin_notes is not None:
        reg.admin_notes = data.admin_notes
    await db.commit()
    await db.refresh(reg)
    return reg

@router.delete("/registrations/{reg_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/registrations/{reg_id}/", status_code=status.HTTP_204_NO_CONTENT)
async def delete_itikaf_registration(reg_id: int, current_user=Depends(require_permission("events.manage")), db: AsyncSession = Depends(get_db)):
    reg = await db.get(ItikafRegistration, reg_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registration not found")
    delete_s3_url(reg.passport_photo_url)
    delete_s3_url(reg.id_document_url)
    await db.delete(reg)
    await db.commit()
