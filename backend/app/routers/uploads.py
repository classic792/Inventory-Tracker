from fastapi.responses import FileResponse
from fastapi import APIRouter, Depends, UploadFile

from app.routers.deps import get_current_user
from app.services.file_storage import PHOTO_PREFIX, photo_path, save_photo

router = APIRouter(prefix="/api/uploads", tags=["uploads"])


@router.post("/batch-photo", status_code=201, dependencies=[Depends(get_current_user)])
async def upload_batch_photo(file: UploadFile) -> dict[str, str]:
    return {"photo_url": await save_photo(file)}

photos = APIRouter(prefix=PHOTO_PREFIX, tags=["uploads"], dependencies=[Depends(get_current_user)])


@photos.get("/{name}")
def view_batch_photo(name: str):
    return FileResponse(photo_path(name), headers={
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    })
