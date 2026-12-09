import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.api import admin, auth, matches, notifications, organizations, recovery, reports, verifications, ws
from app.core.config import get_settings
from app.database.seed import seed_database
from app.database.session import SessionLocal, get_db, init_db
from app.models import FoundItem, LostItem, Match, Organization, RecoveryCase
from app.security.rate_limit import RateLimitMiddleware

settings = get_settings()
logger = logging.getLogger(__name__)


_initialized = False


def ensure_initialized():
    global _initialized
    if _initialized:
        return
    if settings.ENVIRONMENT.lower() == "production" and "dev-secret-key" in settings.JWT_SECRET_KEY:
        logger.warning("SECURITY WARNING: Default JWT_SECRET_KEY is active in production mode.")
    init_db()
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    _initialized = True


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_initialized()
    yield


app = FastAPI(
    title=f"{settings.APP_NAME} API",
    description="AI-Powered Lost & Found Management Platform with Autonomous Multi-Agent Coordination",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(RateLimitMiddleware)
_cors_origins = settings.cors_origins_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials="*" not in _cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _lazy_init_middleware(request, call_next):
    ensure_initialized()
    return await call_next(request)

upload_path = Path(settings.UPLOAD_DIR)
upload_path.mkdir(parents=True, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=str(upload_path)), name="uploads")

app.include_router(auth.router)
app.include_router(reports.router)
app.include_router(matches.router)
app.include_router(verifications.router)
app.include_router(recovery.router)
app.include_router(notifications.router)
app.include_router(organizations.router)
app.include_router(admin.router)
app.include_router(ws.router)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "database_dialect": "postgresql+pgvector" if settings.is_postgres else "sqlite",
        "gemini_configured": settings.has_gemini,
        "cloudinary_configured": settings.has_cloudinary,
    }


@app.get("/api/public/stats")
def public_platform_stats(response: Response, db: Session = Depends(get_db)):
    response.headers["Cache-Control"] = "public, max-age=15"
    lost_count = db.query(LostItem).count()
    found_count = db.query(FoundItem).count()
    matches_count = db.query(Match).count()
    recovered_count = db.query(RecoveryCase).filter(RecoveryCase.recovery_status == "Case Closed").count()
    org_count = db.query(Organization).count()
    return {
        "total_reports": lost_count + found_count,
        "lost_reports": lost_count,
        "found_reports": found_count,
        "ai_matches_identified": matches_count,
        "items_recovered": recovered_count,
        "partner_organizations": org_count,
    }
