from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.auth import router as auth_router

app = FastAPI(
    title="Feature Flag Management System",
    description="Backend API for managing feature flags, environments, targeting rules, and authentication.",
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

# Include Authentication Router
app.include_router(auth_router, prefix="/api")


@app.get("/")
def root():
    return {
        "message": "Feature Flag Management System API is running",
        "docs": "/docs",
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
