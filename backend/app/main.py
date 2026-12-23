
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import (
    auth,
    adjustments,
    batches,
    categories,
    items,
    locations,
    requests,
    reports,
    suppliers,
    transaction,
    transfers,
    users,
)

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
app.include_router(batches.router)
app.include_router(transaction.router)
app.include_router(transfers.router)
app.include_router(adjustments.router)
app.include_router(requests.router)
app.include_router(reports.router)


@app.get("/")
def read_root():
    return {"message": "Inventory Tracker API is running"}
