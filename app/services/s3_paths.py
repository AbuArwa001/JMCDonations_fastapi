import os
import re
import uuid


def slugify(text: str, max_len: int = 40, fallback: str = "item") -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", (text or "").strip().lower()).strip("_")
    return s[:max_len] or fallback


def short_id(raw_id) -> str:
    s = str(raw_id or "").replace("-", "").strip()
    if s.isdigit():
        return s.zfill(5)[-5:]
    return (s[:5] or uuid.uuid4().hex[:5]).lower()


def clean_filename(name: str, ext_fallback: str = ".jpg") -> str:
    base, ext = os.path.splitext(os.path.basename(name or ""))
    clean_base = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("_")[:60] or "file"
    clean_ext = re.sub(r"[^a-zA-Z0-9.]", "", ext).lower() or ext_fallback
    return f"{clean_base}{clean_ext}"


def file_ext(name: str, ext_fallback: str = ".jpg") -> str:
    _, ext = os.path.splitext(os.path.basename(name or ""))
    return re.sub(r"[^a-zA-Z0-9.]", "", ext).lower() or ext_fallback


def bulletin_folder(issue_number: str | None, fallback_id=None) -> str:
    raw = re.sub(r"^issue[\s_#-]*", "", str(issue_number or "").strip(), flags=re.IGNORECASE)
    tag = slugify(raw, max_len=24, fallback=short_id(fallback_id))
    return f"friday_bulletin/issue_{tag}"


def bulletin_pdf_key(issue_number: str | None, filename: str, fallback_id=None) -> str:
    return f"{bulletin_folder(issue_number, fallback_id)}/{clean_filename(filename, '.pdf')}"


def bulletin_thumbnail_key(issue_number: str | None, filename: str, fallback_id=None) -> str:
    return f"{bulletin_folder(issue_number, fallback_id)}/thumbnail{file_ext(filename, '.jpeg')}"


def event_folder(title: str, event_id) -> str:
    return f"events/{slugify(title, 36, 'event')}_{short_id(event_id)}"


def event_cover_key(title: str, event_id, filename: str) -> str:
    return f"{event_folder(title, event_id)}/cover_image{file_ext(filename, '.jpeg')}"


def event_guest_key(title: str, event_id, filename: str) -> str:
    return f"{event_folder(title, event_id)}/guest_photo{file_ext(filename, '.jpeg')}"


def event_gallery_key(title: str, event_id, filename: str) -> str:
    return f"{event_folder(title, event_id)}/gallery/{clean_filename(filename, '.jpg')}"


def khutba_imam_key(filename: str) -> str:
    return f"khutba/imam_photo/{clean_filename(filename, '.png')}"


def donation_gallery_key(title: str, donation_id, filename: str) -> str:
    folder = f"donations/{slugify(title, 36, 'donation')}_{short_id(donation_id)}/gallery"
    return f"{folder}/{clean_filename(filename, '.png')}"


def user_avatar_key(email: str | None, user_id, filename: str) -> str:
    safe_email = re.sub(r"[^a-zA-Z0-9@._+-]+", "_", (email or "").strip().lower())
    folder = safe_email or str(user_id)
    return f"{folder}/profile_photo{file_ext(filename, '.png')}"


def itikaf_folder(season: str, full_name: str, reg_id) -> str:
    s = slugify(season, 20, "1448_2027")
    return f"itikaf/{s}/{slugify(full_name, 36, 'applicant')}_{short_id(reg_id)}"


def itikaf_passport_key(season: str, full_name: str, reg_id, filename: str) -> str:
    return f"{itikaf_folder(season, full_name, reg_id)}/passport_photo{file_ext(filename, '.jpg')}"


def itikaf_id_doc_key(season: str, full_name: str, reg_id, filename: str) -> str:
    return f"{itikaf_folder(season, full_name, reg_id)}/id_document{file_ext(filename, '.jpg')}"


def quran_reciter_photo_key(name: str, reciter_id, filename: str) -> str:
    return f"quran/reciters/{slugify(name, 36, 'reciter')}_{short_id(reciter_id)}/photo{file_ext(filename, '.jpg')}"


def quran_audio_key(reciter_name: str, surah_number: int, filename: str) -> str:
    return f"quran/audio/{slugify(reciter_name, 36, 'reciter')}/surah_{int(surah_number):03d}_{clean_filename(filename, '.mp3')}"
