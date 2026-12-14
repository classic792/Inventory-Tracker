from app.routers import auth, categories, items, locations, suppliers, transaction, uploads, users
from app.services.file_storage import PHOTO_DIR, PHOTO_PREFIX
from fastapi.staticfiles import StaticFiles
from fastapi import FastAPI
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
