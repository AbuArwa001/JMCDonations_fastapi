from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.models.quran import Reciter, SurahAudio, QuranSettings
from app.schemas.v1.quran import (
    ReciterResponse,
    ReciterUpdate,
    SurahAudioResponse,
    SurahAudioUpdate,
    QuranSettingsResponse,
    QuranSettingsUpdate,
)
from app.services.aws import upload_uploadfile_to_key, delete_s3_url
from app.services.quran_seed import ensure_default_quran_data
from app.services.s3_paths import quran_reciter_photo_key, quran_audio_key, slugify

router = APIRouter()


def _parse_bool(val, default: bool = False) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    return str(val).strip().lower() in ("1", "true", "yes", "on")


async def _parse_request_payload(request: Request):
    ctype = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in ctype or "application/x-www-form-urlencoded" in ctype:
        form = await request.form()
        return dict(form), True
    try:
        return await request.json(), False
    except Exception:
        return {}, False


async def _sync_default_reciter(db: AsyncSession, reciter_id: int) -> None:
    await db.execute(update(Reciter).values(is_default=False))
    await db.execute(update(Reciter).where(Reciter.id == reciter_id).values(is_default=True, is_active=True))
    settings = await ensure_default_quran_data(db)
    settings.default_reciter_id = reciter_id


@router.get("/reciters", response_model=List[ReciterResponse])
@router.get("/reciters/", response_model=List[ReciterResponse], include_in_schema=False)
async def list_reciters(active_only: bool = Query(False), db: AsyncSession = Depends(get_db)):
    await ensure_default_quran_data(db)
    stmt = select(Reciter).order_by(Reciter.is_default.desc(), Reciter.sort_order.asc(), Reciter.name.asc())
    if active_only:
        stmt = stmt.where(Reciter.is_active == True)
    return list((await db.execute(stmt)).scalars().all())


@router.post("/reciters", response_model=ReciterResponse, status_code=status.HTTP_201_CREATED)
@router.post("/reciters/", response_model=ReciterResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_reciter(
    request: Request,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    raw, is_form = await _parse_request_payload(request)
    name = str(raw.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Reciter name is required")

    photo_url = str(raw.get("photo") or "").strip() or None
    photo_file = raw.get("photo_file") if is_form else None

    r = Reciter(
        code=(str(raw.get("code") or "").strip() or slugify(name, 20, "qari")),
        name=name,
        bio=(str(raw.get("bio") or "").strip() or None),
        photo=photo_url,
        server_url=(str(raw.get("server_url") or "").strip() or None),
        style=(str(raw.get("style") or "Murattal").strip() or "Murattal"),
        is_active=_parse_bool(raw.get("is_active"), True),
        is_default=_parse_bool(raw.get("is_default"), False),
        sort_order=int(raw.get("sort_order") or 0),
    )
    db.add(r)
    await db.commit()
    await db.refresh(r)

    if photo_file and hasattr(photo_file, "file") and getattr(photo_file, "filename", None):
        r.photo = upload_uploadfile_to_key(photo_file, quran_reciter_photo_key(r.name, r.id, photo_file.filename))
        await db.commit()
        await db.refresh(r)

    if r.is_default:
        await _sync_default_reciter(db, r.id)
        await db.commit()
        await db.refresh(r)
    return r


@router.put("/reciters/{reciter_id}", response_model=ReciterResponse)
@router.put("/reciters/{reciter_id}/", response_model=ReciterResponse, include_in_schema=False)
@router.patch("/reciters/{reciter_id}", response_model=ReciterResponse)
@router.patch("/reciters/{reciter_id}/", response_model=ReciterResponse, include_in_schema=False)
async def update_reciter(
    reciter_id: int,
    request: Request,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    r = await db.get(Reciter, reciter_id)
    if not r:
        raise HTTPException(status_code=404, detail="Reciter not found")

    raw, is_form = await _parse_request_payload(request)
    photo_file = raw.pop("photo_file", None) if is_form else None

    if "name" in raw and str(raw["name"] or "").strip():
        r.name = str(raw["name"]).strip()
    if "code" in raw:
        r.code = str(raw["code"] or "").strip() or r.code
    if "bio" in raw:
        r.bio = str(raw["bio"] or "").strip() or None
    if "server_url" in raw:
        r.server_url = str(raw["server_url"] or "").strip() or None
    if "style" in raw:
        r.style = str(raw["style"] or "").strip() or "Murattal"
    if "photo" in raw and not photo_file:
        r.photo = str(raw["photo"] or "").strip() or None
    if "is_active" in raw:
        r.is_active = _parse_bool(raw["is_active"], r.is_active)
    if "sort_order" in raw and raw["sort_order"] is not None:
        r.sort_order = int(raw["sort_order"])
    if "is_default" in raw:
        want_default = _parse_bool(raw["is_default"], r.is_default)
        if want_default:
            await _sync_default_reciter(db, r.id)
        else:
            r.is_default = False

    if photo_file and hasattr(photo_file, "file") and getattr(photo_file, "filename", None):
        if r.photo:
            delete_s3_url(r.photo)
        r.photo = upload_uploadfile_to_key(photo_file, quran_reciter_photo_key(r.name, r.id, photo_file.filename))

    await db.commit()
    await db.refresh(r)
    return r


@router.delete("/reciters/{reciter_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/reciters/{reciter_id}/", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def delete_reciter(
    reciter_id: int,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    r = await db.get(Reciter, reciter_id)
    if not r:
        raise HTTPException(status_code=404, detail="Reciter not found")
    if r.photo:
        delete_s3_url(r.photo)
    await db.delete(r)
    await db.commit()


@router.get("/audio", response_model=List[SurahAudioResponse])
@router.get("/audio/", response_model=List[SurahAudioResponse], include_in_schema=False)
async def list_all_audio(
    reciter_id: Optional[int] = Query(None),
    surah_number: Optional[int] = Query(None, ge=1, le=114),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(SurahAudio).order_by(SurahAudio.reciter_id.asc(), SurahAudio.surah_number.asc())
    if reciter_id is not None:
        stmt = stmt.where(SurahAudio.reciter_id == reciter_id)
    if surah_number is not None:
        stmt = stmt.where(SurahAudio.surah_number == surah_number)
    return list((await db.execute(stmt)).scalars().all())


@router.get("/surahs", response_model=List[SurahAudioResponse])
@router.get("/surahs/", response_model=List[SurahAudioResponse], include_in_schema=False)
async def list_surah_audio(reciter_id: int, db: AsyncSession = Depends(get_db)):
    stmt = select(SurahAudio).where(SurahAudio.reciter_id == reciter_id).order_by(SurahAudio.surah_number.asc())
    return list((await db.execute(stmt)).scalars().all())


@router.post("/audio", response_model=SurahAudioResponse, status_code=status.HTTP_201_CREATED)
@router.post("/audio/", response_model=SurahAudioResponse, status_code=status.HTTP_201_CREATED, include_in_schema=False)
async def create_surah_audio(
    request: Request,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    raw, is_form = await _parse_request_payload(request)
    try:
        surah_number = int(raw.get("surah_number"))
        reciter_id = int(raw.get("reciter_id"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Valid surah_number and reciter_id are required")

    if not 1 <= surah_number <= 114:
        raise HTTPException(status_code=400, detail="surah_number must be between 1 and 114")

    reciter = await db.get(Reciter, reciter_id)
    if not reciter:
        raise HTTPException(status_code=404, detail="Reciter not found")

    audio_url = str(raw.get("audio_url") or "").strip()
    audio_file = raw.get("audio_file") if is_form else None
    if audio_file and hasattr(audio_file, "file") and getattr(audio_file, "filename", None):
        audio_url = upload_uploadfile_to_key(
            audio_file, quran_audio_key(reciter.name, surah_number, audio_file.filename), content_type_fallback="audio/mpeg"
        )
    if not audio_url:
        raise HTTPException(status_code=400, detail="Audio file or stream URL is required")

    duration = int(raw["duration_seconds"]) if raw.get("duration_seconds") not in (None, "") else None
    entry = SurahAudio(
        surah_number=surah_number, reciter_id=reciter_id, audio_url=audio_url, duration_seconds=duration
    )
    db.add(entry)
    await db.commit()
    await db.refresh(entry)
    return entry


@router.put("/audio/{audio_id}", response_model=SurahAudioResponse)
@router.put("/audio/{audio_id}/", response_model=SurahAudioResponse, include_in_schema=False)
@router.patch("/audio/{audio_id}", response_model=SurahAudioResponse)
@router.patch("/audio/{audio_id}/", response_model=SurahAudioResponse, include_in_schema=False)
async def update_surah_audio(
    audio_id: int,
    request: Request,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    entry = await db.get(SurahAudio, audio_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Audio entry not found")

    raw, is_form = await _parse_request_payload(request)
    audio_file = raw.pop("audio_file", None) if is_form else None

    if "surah_number" in raw and raw["surah_number"] is not None:
        entry.surah_number = int(raw["surah_number"])
    if "reciter_id" in raw and raw["reciter_id"] is not None:
        entry.reciter_id = int(raw["reciter_id"])
    if "duration_seconds" in raw:
        entry.duration_seconds = int(raw["duration_seconds"]) if raw["duration_seconds"] not in (None, "") else None
    if audio_file and hasattr(audio_file, "file") and getattr(audio_file, "filename", None):
        reciter = await db.get(Reciter, entry.reciter_id)
        if entry.audio_url:
            delete_s3_url(entry.audio_url)
        entry.audio_url = upload_uploadfile_to_key(
            audio_file,
            quran_audio_key(reciter.name if reciter else "qari", entry.surah_number, audio_file.filename),
            content_type_fallback="audio/mpeg",
        )
    elif "audio_url" in raw and str(raw["audio_url"] or "").strip():
        entry.audio_url = str(raw["audio_url"]).strip()

    await db.commit()
    await db.refresh(entry)
    return entry


@router.delete("/audio/{audio_id}", status_code=status.HTTP_204_NO_CONTENT)
@router.delete("/audio/{audio_id}/", status_code=status.HTTP_204_NO_CONTENT, include_in_schema=False)
async def delete_surah_audio(
    audio_id: int,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    entry = await db.get(SurahAudio, audio_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Audio entry not found")
    if entry.audio_url:
        delete_s3_url(entry.audio_url)
    await db.delete(entry)
    await db.commit()


@router.get("/settings", response_model=QuranSettingsResponse)
@router.get("/settings/", response_model=QuranSettingsResponse, include_in_schema=False)
async def get_quran_settings(db: AsyncSession = Depends(get_db)):
    return await ensure_default_quran_data(db)


@router.put("/settings", response_model=QuranSettingsResponse)
@router.put("/settings/", response_model=QuranSettingsResponse, include_in_schema=False)
@router.patch("/settings", response_model=QuranSettingsResponse)
@router.patch("/settings/", response_model=QuranSettingsResponse, include_in_schema=False)
async def update_quran_settings(
    data: QuranSettingsUpdate,
    current_user=Depends(require_permission("quran.manage")),
    db: AsyncSession = Depends(get_db),
):
    s = await ensure_default_quran_data(db)
    payload = data.model_dump(exclude_unset=True)
    if "default_reciter_id" in payload and payload["default_reciter_id"] is not None:
        rec = await db.get(Reciter, payload["default_reciter_id"])
        if not rec:
            raise HTTPException(status_code=404, detail="Selected default reciter not found")
        await _sync_default_reciter(db, rec.id)
    for k, v in payload.items():
        setattr(s, k, v)
    await db.commit()
    await db.refresh(s)
    return s
