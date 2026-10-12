
from fastapi import FastAPI

app = FastAPI(
    title="Feature Flag Management System",
    description="Backend API for managing feature flags, environments, and targeting rules.",
    version="1.0.0",
)


@app.get("/")
def root():
    return {
        "message": "Feature Flag Management System API is running"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}
