"""Upload existing local media files to AWS S3 and rewrite DB paths to S3 URLs.
Usage: python scripts/migrate_local_media_to_s3.py [--dry-run] [--delete-local]
"""
import argparse, asyncio, mimetypes, os, re, sys
from pathlib import Path
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app.models  # noqa: F401
from app.core.database import AsyncSessionLocal
from app.models.bulletins import FridayBulletin
from app.models.donations import Donation
from app.models.events import Event, EventImage
from app.models.khutba import JumaKhutba
from app.models.users import User
from app.services.aws import upload_file_to_s3


def resolve_local(url: str) -> Path | None:
    if not url or url.startswith(("http://", "https://")):
        return None
    rel = url.lstrip("/")
    candidates = [Path(rel)]
    if rel.startswith("static/bulletins/"):
        candidates.insert(0, Path("FRIDAY_BULETIN") / rel.removeprefix("static/bulletins/"))
    return next((p for p in candidates if p.is_file()), None)


def upload_one(path: Path, folder: str, dry_run: bool) -> str:
    key = f"{folder.strip('/')}/{path.name}"
    if dry_run:
        print(f"  [DRY-RUN] {path} -> s3://{key}")
        return f"DRY_RUN://{key}"
    ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        url = upload_file_to_s3(f, key, content_type=ctype)
    print(f"  [UPLOADED] {path} -> {url}")
    return url


async def migrate_field(db, model, field: str, folder: str, dry_run: bool, to_delete: list[Path]) -> int:
    count = 0
    for row in (await db.execute(select(model))).scalars().all():
        val = getattr(row, field, None)
        if not val or str(val).startswith(("http://", "https://")):
            continue
        local = resolve_local(str(val))
        if not local:
            print(f"  [MISSING] {model.__name__}#{row.id}.{field}: {val}")
            continue
        new_url = upload_one(local, folder, dry_run)
        if not dry_run:
            setattr(row, field, new_url)
            to_delete.append(local)
        count += 1
    return count


async def migrate_donations(db, dry_run: bool, to_delete: list[Path]) -> int:
    count = 0
    for d in (await db.execute(select(Donation))).scalars().all():
        safe = re.sub(r"[^a-zA-Z0-9_-]+", "_", (d.title or "campaign")).strip("_")[:60] or "campaign"
        changed, updated = False, []
        for u in list(d.image_urls or []):
            local = resolve_local(str(u))
            if local:
                new_url = upload_one(local, f"donations_gallery/{safe}", dry_run)
                updated.append(u if dry_run else new_url)
                if not dry_run:
                    to_delete.append(local)
                    changed = True
                count += 1
            else:
                updated.append(u)
        if changed:
            d.image_urls = updated
    return count


async def main(dry_run: bool, delete_local: bool):
    to_delete: list[Path] = []
    targets = [
        (FridayBulletin, "pdf_path", "bulletins"), (FridayBulletin, "cover_image_path", "bulletins"),
        (Event, "cover_image", "events"), (Event, "guest_photo", "events"),
        (EventImage, "image", "events"), (JumaKhutba, "imam_photo", "khutba"), (User, "profile_image_url", "avatars"),
    ]
    async with AsyncSessionLocal() as db:
        total = sum([await migrate_field(db, m, f, fld, dry_run, to_delete) for m, f, fld in targets])
        total += await migrate_donations(db, dry_run, to_delete)
        if not dry_run:
            await db.commit()
            if delete_local:
                for p in set(to_delete):
                    if p.exists(): os.remove(p)
                print(f"Deleted {len(set(to_delete))} local file(s).")
    print(f"Done. {'Would migrate' if dry_run else 'Migrated'} {total} file(s).")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--delete-local", action="store_true")
    a = ap.parse_args()
    asyncio.run(main(a.dry_run, a.delete_local))
