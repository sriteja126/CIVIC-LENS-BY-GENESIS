import uuid
from pathlib import Path
from typing import Tuple
import httpx

from ..config import settings


async def store_image(file_bytes: bytes, original_filename: str, folder: str = "before") -> Tuple[str, str]:
    """
    Stores uploaded image in Supabase Storage if configured, otherwise in local uploads directory.
    Returns (public_or_relative_url, storage_provider).
    """
    ext = Path(original_filename or "image.jpg").suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
        ext = ".jpg"

    object_name = f"{folder}/{uuid.uuid4().hex}{ext}"

    if settings.supabase_enabled:
        upload_url = f"{settings.SUPABASE_URL}/storage/v1/object/{settings.SUPABASE_STORAGE_BUCKET}/{object_name}"
        headers = {
            "Authorization": f"Bearer {settings.SUPABASE_SERVICE_ROLE_KEY}",
            "apikey": settings.SUPABASE_SERVICE_ROLE_KEY,
            "Content-Type": "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg",
            "x-upsert": "true",
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(upload_url, content=file_bytes, headers=headers)
            if resp.status_code in (200, 201):
                public_url = f"{settings.SUPABASE_URL}/storage/v1/object/public/{settings.SUPABASE_STORAGE_BUCKET}/{object_name}"
                return public_url, "supabase_storage"

    # Local fallback storage
    target_dir = settings.UPLOAD_DIR / folder
    target_dir.mkdir(parents=True, exist_ok=True)
    local_path = target_dir / Path(object_name).name
    local_path.write_bytes(file_bytes)
    return f"/uploads/{folder}/{local_path.name}", "local_storage"


def load_image_bytes_from_url(image_url: str) -> bytes | None:
    """Loads bytes from a local /uploads/... path or remote HTTP(S) URL."""
    if not image_url:
        return None
    if image_url.startswith("/uploads/"):
        rel = image_url.removeprefix("/uploads/")
        candidate = settings.UPLOAD_DIR / rel
        if candidate.exists():
            return candidate.read_bytes()
        return None
    if image_url.startswith("http://") or image_url.startswith("https://"):
        try:
            with httpx.Client(timeout=15.0) as client:
                r = client.get(image_url)
                if r.status_code == 200:
                    return r.content
        except Exception:
            return None
    return None
