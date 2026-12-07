import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.models.itikaf import ItikafRegistration

router = APIRouter()


@router.get("/verify/{code}")
@router.get("/verify/{code}/")
async def verify_itikaf_pass(code: str, db: AsyncSession = Depends(get_db)):
    stmt = select(ItikafRegistration).where(ItikafRegistration.registration_code == code.strip().upper())
    reg = (await db.execute(stmt)).scalars().first()
    if not reg:
        raise HTTPException(status_code=404, detail="Itikaf pass not found")
    return {
        "valid": reg.status in ("Approved", "Checked-In"),
        "registration_code": reg.registration_code,
        "season_label": reg.season_label,
        "full_name": reg.full_name,
        "id_number": reg.id_number,
        "residential_area": reg.residential_area,
        "status": reg.status,
        "passport_photo_url": reg.passport_photo_url,
        "created_at": reg.created_at,
    }


@router.get("/registrations/{reg_id}/asset/{kind}")
@router.get("/registrations/{reg_id}/asset/{kind}/")
async def proxy_itikaf_asset(
    reg_id: int,
    kind: str,
    current_user=Depends(require_permission("events.manage")),
    db: AsyncSession = Depends(get_db),
):
    reg = await db.get(ItikafRegistration, reg_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Registration not found")
    url = reg.passport_photo_url if kind == "passport" else reg.id_document_url if kind == "id_document" else None
    if not url:
        raise HTTPException(status_code=400, detail="Invalid asset kind")
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            res = await client.get(url)
            res.raise_for_status()
            ctype = res.headers.get("content-type", "image/jpeg")
            return Response(content=res.content, media_type=ctype)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Failed to fetch S3 asset: {e}")
