from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.auth import router as auth_router
from app.routers.flags import router as flags_router

app = FastAPI(
    title="Feature Flag Management System",
    description=(
        "Backend API for managing feature flags, targeting rules, and authentication. "
        "Provides robust JWT-protected CRUD endpoints with PostgreSQL persistence."
    ),
    version="1.0.0",
)

# CORS configuration for future frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from sqlalchemy import select
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.models.environment import Environment
from fastapi import Depends

# Include Routers
app.include_router(auth_router, prefix="/api")
app.include_router(flags_router, prefix="/api/v1")


@app.get("/api/v1/environments", tags=["Environments"])
def list_environments(db: Session = Depends(get_db)):
    """Retrieve all available environments."""
    envs = db.execute(select(Environment).order_by(Environment.id.asc())).scalars().all()
    return [{"id": e.id, "name": e.name, "description": e.description} for e in envs]


@app.get("/", tags=["Health"])
def root():
    return {
        "message": "Feature Flag Management System API is running",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy"}
