import re
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import anyio
from fastapi import HTTPException, UploadFile
from PIL import Image

PHOTO_DIR = Path(__file__).resolve().parents[2] / "uploads" / "batch-dates"
PHOTO_PREFIX = "/uploads/batch-dates"
MAX_SIZE = 5 * 1024 * 1024
FORMATS = {"image/jpeg": ("JPEG", "jpg"), "image/png": ("PNG", "png"),
           "image/webp": ("WEBP", "webp")}


def photo_path(name: str) -> Path:
    path = PHOTO_DIR / name
    if (not re.fullmatch(r"[a-f0-9-]{36}\.(jpg|png|webp)", name)
            or path.is_symlink() or not path.is_file()):
        raise HTTPException(404, "Batch photo not found")
    return path


def validate_image(data: bytes, format_name: str) -> None:
    try:
        with Image.open(BytesIO(data), formats=[format_name]) as image:
            if image.width * image.height > 25_000_000:
                raise HTTPException(413, "Maximum image resolution is 25 megapixels")
            image.verify()
        with Image.open(BytesIO(data), formats=[format_name]) as image:
            image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise HTTPException(400, "Invalid image content") from exc


async def save_photo(file: UploadFile) -> str:
    if file.content_type not in FORMATS:
        raise HTTPException(400, "Expected JPEG, PNG or WebP")
    data = await file.read(MAX_SIZE + 1)
    if len(data) > MAX_SIZE:
        raise HTTPException(413, "Maximum image size is 5 MB")
    format_name, extension = FORMATS[file.content_type]
    await anyio.to_thread.run_sync(validate_image, data, format_name)
    name = f"{uuid4()}.{extension}"
    path = anyio.Path(PHOTO_DIR / name)
    try:
        await path.write_bytes(data)
    except BaseException:
        with anyio.CancelScope(shield=True):
            await path.unlink(missing_ok=True)
        raise
    return f"{PHOTO_PREFIX}/{name}"
