import logging
import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, engine, SessionLocal
from app.api.v1 import auth, datasets, estimations, reports, analytics, image_processing

# ── Logging ──────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ── Startup ──────────────────────────────────────────────────────────────────
def create_tables():
    Base.metadata.create_all(bind=engine)


def create_default_admin():
    """Create default admin user if not exists."""
    from app.models.user import User, UserRole
    from app.core.security import get_password_hash

    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == "admin@dataprep.ai").first()
        if not existing:
            admin = User(
                email="admin@dataprep.ai",
                full_name="Admin User",
                hashed_password=get_password_hash("admin123"),
                role=UserRole.admin,
                is_active=True,
            )
            db.add(admin)
            db.commit()
            logger.info("Default admin user created: admin@dataprep.ai / admin123")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting AI DataPrep Platform...")
    create_tables()
    create_default_admin()
    for d in [settings.UPLOAD_DIR, settings.OUTPUT_DIR, settings.TEMP_DIR, settings.LOG_DIR]:
        os.makedirs(d, exist_ok=True)
    logger.info("Ready.")
    yield
    logger.info("Shutting down.")


# ── App ───────────────────────────────────────────────────────────────────────
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-Enhanced Data Preparation, Estimation & Report Writing Platform",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ───────────────────────────────────────────────────────────────────
PREFIX = "/api/v1"
app.include_router(auth.router,        prefix=PREFIX)
app.include_router(datasets.router,    prefix=PREFIX)
app.include_router(estimations.router, prefix=PREFIX)
app.include_router(reports.router,     prefix=PREFIX)
app.include_router(analytics.router,        prefix=PREFIX)
app.include_router(image_processing.router, prefix=PREFIX)


@app.get("/health")
def health():
    return {"status": "ok", "version": settings.APP_VERSION}


@app.get("/")
def root():
    return {"message": f"Welcome to {settings.APP_NAME}", "docs": "/docs"}
