from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_db, require_permission
from app.repositories.donation_repo import DonationRepository
from app.services.aws import upload_uploadfile_to_key, delete_s3_url
from app.services.s3_paths import donation_gallery_key

router = APIRouter()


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

    existing = list(d.image_urls or [])
    added = []
    for f in uploads:
        try:
            s3_key = donation_gallery_key(d.title, d.id, f.filename)
            url = upload_uploadfile_to_key(f, s3_key, content_type_fallback="image/png")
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

    d.image_urls = [u for u in (d.image_urls or []) if u != image_url]
    delete_s3_url(image_url)
    await db.commit()
    return {"donation_id": str(d.id), "image_urls": d.image_urls}
