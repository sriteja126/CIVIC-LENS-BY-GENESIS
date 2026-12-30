from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import init_db
from .routers import admin, ai, analytics, auth, complaints, location, notifications


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="CivicLens API",
    description="AI-Powered Civic Issue Reporting & Governance Transparency Platform",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [
    settings.FRONTEND_ORIGIN,
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(set(origins)),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(settings.UPLOAD_DIR)), name="uploads")

app.include_router(auth.router)
app.include_router(ai.router)
app.include_router(complaints.router)
app.include_router(analytics.router)
app.include_router(location.router)
app.include_router(notifications.router)
app.include_router(admin.router)


@app.get("/api/health")
def health_check():
    db_url = settings.DATABASE_URL.lower()
    db_mode = (
        "mysql"
        if db_url.startswith("mysql")
        else "postgresql"
        if db_url.startswith("postgres")
        else "local_sqlite"
    )
    return {
        "status": "ok",
        "service": "CivicLens API",
        "database_mode": db_mode,
        "storage_mode": "supabase_storage" if settings.supabase_enabled else "local_uploads",
    }
