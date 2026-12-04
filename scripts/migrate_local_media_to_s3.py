"""Upload existing local media files to AWS S3 using the exact bucket structure.
Usage: python scripts/migrate_local_media_to_s3.py [--dry-run] [--delete-local]
"""
import argparse, asyncio, mimetypes, os, sys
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
from app.services.s3_paths import (
    bulletin_pdf_key, bulletin_thumbnail_key, donation_gallery_key,
    event_cover_key, event_gallery_key, event_guest_key, khutba_imam_key, user_avatar_key,
)


def resolve_local(url: str) -> Path | None:
    if not url or url.startswith(("http://", "https://")):
        return None
    rel = url.lstrip("/")
    cands = [Path(rel)]
    if rel.startswith("static/bulletins/"):
        cands.insert(0, Path("FRIDAY_BULETIN") / rel.removeprefix("static/bulletins/"))
    return next((p for p in cands if p.is_file()), None)


def upload_key(path: Path, key: str, dry_run: bool) -> str:
    if dry_run:
        print(f"  [DRY-RUN] {path} -> s3://{key}")
        return f"DRY_RUN://{key}"
    ctype = mimetypes.guess_type(key)[0] or "application/octet-stream"
    with open(path, "rb") as f:
        url = upload_file_to_s3(f, key, content_type=ctype)
    print(f"  [UPLOADED] {path} -> {url}")
    return url


def move_attr(row, attr: str, key_fn, dry_run: bool, to_delete: list[Path]) -> int:
    val = getattr(row, attr, None)
    local = resolve_local(str(val or ""))
    if not local:
        return 0
    url = upload_key(local, key_fn(local.name), dry_run)
    if not dry_run:
        setattr(row, attr, url)
        to_delete.append(local)
    return 1


async def main(dry_run: bool, delete_local: bool):
    to_delete: list[Path] = []
    total = 0
    async with AsyncSessionLocal() as db:
        for b in (await db.execute(select(FridayBulletin))).scalars().all():
            total += move_attr(b, "pdf_path", lambda n, b=b: bulletin_pdf_key(b.issue_number, n, b.id), dry_run, to_delete)
            total += move_attr(b, "cover_image_path", lambda n, b=b: bulletin_thumbnail_key(b.issue_number, n, b.id), dry_run, to_delete)
        ev_map = {e.id: e for e in (await db.execute(select(Event))).scalars().all()}
        for e in ev_map.values():
            total += move_attr(e, "cover_image", lambda n, e=e: event_cover_key(e.title, e.id, n), dry_run, to_delete)
            total += move_attr(e, "guest_photo", lambda n, e=e: event_guest_key(e.title, e.id, n), dry_run, to_delete)
        for img in (await db.execute(select(EventImage))).scalars().all():
            ev = ev_map.get(img.event_id)
            if ev:
                total += move_attr(img, "image", lambda n, ev=ev: event_gallery_key(ev.title, ev.id, n), dry_run, to_delete)
        for k in (await db.execute(select(JumaKhutba))).scalars().all():
            total += move_attr(k, "imam_photo", khutba_imam_key, dry_run, to_delete)
        for u in (await db.execute(select(User))).scalars().all():
            total += move_attr(u, "profile_image_url", lambda n, u=u: user_avatar_key(u.email, u.id, n), dry_run, to_delete)
        for d in (await db.execute(select(Donation))).scalars().all():
            changed, updated = False, []
            for u_url in list(d.image_urls or []):
                local = resolve_local(str(u_url))
                if local:
                    new_u = upload_key(local, donation_gallery_key(d.title, d.id, local.name), dry_run)
                    updated.append(u_url if dry_run else new_u)
                    if not dry_run:
                        to_delete.append(local)
                        changed = True
                    total += 1
                else:
                    updated.append(u_url)
            if changed:
                d.image_urls = updated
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
