import mimetypes
import os
import re
import uuid
from typing import Optional
from urllib.parse import urlparse
import boto3
from app.core.config import settings


def get_s3_client():
    if not settings.AWS_ACCESS_KEY_ID or not settings.AWS_SECRET_ACCESS_KEY:
        return None
    return boto3.client(
        "s3",
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        region_name=settings.AWS_S3_REGION_NAME,
    )


def _safe_filename(name: str, ext_fallback: str) -> str:
    base, ext = os.path.splitext(os.path.basename(name or ""))
    clean_base = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("_")[:60] or "file"
    clean_ext = re.sub(r"[^a-zA-Z0-9.]", "", ext) or ext_fallback
    return f"{clean_base}{clean_ext}"


def upload_file_to_s3(file_obj, object_name: str, content_type: Optional[str] = None) -> str:
    """Uploads a file-like object directly to AWS S3 and returns the public URL."""
    s3_client = get_s3_client()
    if not s3_client:
        raise ValueError("AWS credentials not configured (AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY)")

    if hasattr(file_obj, "seek"):
        try:
            file_obj.seek(0)
        except Exception:
            pass

    bucket = settings.AWS_STORAGE_BUCKET_NAME
    extra_args = {"ContentType": content_type} if content_type else {}
    s3_client.upload_fileobj(file_obj, bucket, object_name, ExtraArgs=extra_args)
    return f"https://{bucket}.s3.amazonaws.com/{object_name}"


def upload_uploadfile_to_s3(
    upload,
    folder: str,
    prefix: str = "",
    ext_fallback: str = ".jpg",
    content_type_fallback: Optional[str] = None,
) -> str:
    """Uploads a FastAPI/Starlette UploadFile directly to S3 under <folder>/."""
    raw_name = getattr(upload, "filename", "") or ""
    safe_name = _safe_filename(raw_name, ext_fallback)
    uid = uuid.uuid4().hex[:12]
    stem = f"{prefix}_{uid}_{safe_name}" if prefix else f"{uid}_{safe_name}"
    object_name = f"{folder.strip('/')}/{stem}" if folder else stem
    ctype = (
        getattr(upload, "content_type", None)
        or mimetypes.guess_type(safe_name)[0]
        or content_type_fallback
    )
    return upload_file_to_s3(upload.file, object_name, content_type=ctype)


def extract_s3_key(url: Optional[str]) -> Optional[str]:
    if not url or not isinstance(url, str):
        return None
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    bucket = settings.AWS_STORAGE_BUCKET_NAME.lower()
    if host.startswith(f"{bucket}.s3.") and host.endswith("amazonaws.com"):
        return parsed.path.lstrip("/")
    return None


def delete_file_from_s3(object_name: str) -> bool:
    s3_client = get_s3_client()
    if not s3_client:
        return False
    try:
        s3_client.delete_object(Bucket=settings.AWS_STORAGE_BUCKET_NAME, Key=object_name)
        return True
    except Exception as e:
        print(f"Error deleting {object_name} from S3: {e}")
        return False


def delete_s3_url(url: Optional[str]) -> bool:
    key = extract_s3_key(url)
    return delete_file_from_s3(key) if key else False
