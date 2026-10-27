from app.routers.auth import router as auth_router
from app.routers.flags import router as flags_router
from app.routers.environments import router as environments_router

__all__ = ["auth_router", "flags_router", "environments_router"]

