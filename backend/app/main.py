from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
