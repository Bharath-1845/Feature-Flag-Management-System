import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from app.routers.auth import router as auth_router
from app.routers.flags import router as flags_router
from app.routers.environments import router as environments_router
from app.routers.rules import router as rules_router
from app.routers.groups import router as groups_router

app = FastAPI(
    title="Feature Flag Management System",
    description=(
        "Backend API for managing environments, feature flags, targeting rules, user groups, and authentication. "
        "Provides robust JWT-protected CRUD endpoints with PostgreSQL persistence."
    ),
    version="1.0.0",
)

# CORS configuration for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(auth_router, prefix="/api")
app.include_router(flags_router, prefix="/api/v1")
app.include_router(environments_router, prefix="/api/v1")
app.include_router(rules_router, prefix="/api/v1")
app.include_router(groups_router, prefix="/api/v1")

# Mount frontend production build if available
frontend_dist = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist")
)
assets_path = os.path.join(frontend_dist, "assets")
if os.path.isdir(assets_path):
    app.mount("/assets", StaticFiles(directory=assets_path), name="frontend_assets")


@app.get("/", tags=["Dashboard / Root"])
def root():
    index_html = os.path.join(frontend_dist, "index.html")
    if os.path.isfile(index_html):
        return FileResponse(index_html)
    return {
        "message": "Feature Flag Management System API is running",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "healthy"}
