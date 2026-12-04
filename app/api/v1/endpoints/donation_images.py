import re
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.repositories.donation_repo import DonationRepository
from app.services.aws import upload_uploadfile_to_s3, delete_s3_url

router = APIRouter()


def _safe_title(title: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", (title or "campaign").strip()).strip("_")[:60] or "campaign"


@router.post("/{id_or_slug}/images")
@router.post("/{id_or_slug}/images/")
async def upload_donation_images(
    id_or_slug: str,
    request: Request,
    current_user=Depends(require_permission("drives.manage")),
    db: AsyncSession = Depends(get_db),
):
    d = await DonationRepository(db).get_by_id_or_slug(id_or_slug)
    if not d:
        raise HTTPException(status_code=404, detail="Donation campaign not found")

    form = await request.form()
    uploads = []
    for key in ("uploaded_images", "files", "image", "file"):
        for item in form.getlist(key):
            if hasattr(item, "filename") and item.filename:
                uploads.append(item)
        if uploads:
            break

    if not uploads:
        raise HTTPException(status_code=400, detail="No image files provided")

    folder = f"donations_gallery/{_safe_title(d.title)}"
    ts = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    existing = list(d.image_urls or [])
    added = []
    for idx, f in enumerate(uploads):
        try:
            url = upload_uploadfile_to_s3(
                f, folder=folder, prefix=f"{ts}_{idx}", ext_fallback=".jpg", content_type_fallback="image/jpeg"
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to upload image to S3: {e}")
        existing.append(url)
        added.append(url)

    d.image_urls = existing
    await db.commit()
    return {"donation_id": str(d.id), "added": added, "image_urls": d.image_urls}


@router.delete("/{id_or_slug}/images")
@router.delete("/{id_or_slug}/images/")
async def delete_donation_image(
    id_or_slug: str,
    image_url: str = Query(...),
    current_user=Depends(require_permission("drives.manage")),
    db: AsyncSession = Depends(get_db),
):
    d = await DonationRepository(db).get_by_id_or_slug(id_or_slug)
    if not d:
        raise HTTPException(status_code=404, detail="Donation campaign not found")

    urls = [u for u in (d.image_urls or []) if u != image_url]
    d.image_urls = urls
    delete_s3_url(image_url)
    await db.commit()
    return {"donation_id": str(d.id), "image_urls": d.image_urls}
