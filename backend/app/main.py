from app.routers import adjustments, auth, batches, categories, dashboard, items, locations, suppliers, transaction, uploads, users
from app.routers.deps import get_current_user
from app.services.file_storage import PHOTO_DIR, PHOTO_PREFIX
from fastapi.staticfiles import StaticFiles
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Inventory Tracker API",
    description="Backend API for the Inventory Tracker application",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(adjustments.router)
app.include_router(batches.router, dependencies=[Depends(get_current_user)])
app.include_router(dashboard.router)
app.include_router(users.router)
app.include_router(items.router)
app.include_router(categories.router)
app.include_router(locations.router)
app.include_router(suppliers.router)
app.include_router(transaction.router)
app.include_router(uploads.router)
PHOTO_DIR.mkdir(parents=True, exist_ok=True)
app.mount(PHOTO_PREFIX, StaticFiles(directory=PHOTO_DIR), name="batch-photos")


@app.get("/")
def read_root():
    return {"message": "Inventory Tracker API is running"}
