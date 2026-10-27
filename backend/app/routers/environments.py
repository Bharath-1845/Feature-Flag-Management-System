from typing import List, Optional
from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.environment import (
    EnvironmentCreate,
    EnvironmentResponse,
    EnvironmentUpdate,
)
from app.schemas.flag import FlagResponse
from app.services.environment_service import (
    create_environment,
    delete_environment,
    get_environment_by_id,
    get_environment_flags,
    get_environments,
    update_environment,
)

router = APIRouter(prefix="/environments", tags=["Environments"])


@router.post(
    "",
    response_model=EnvironmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an environment",
    description="Creates a new deployment environment (e.g. Development, Staging, Production).",
)
def create_new_environment(
    env_in: EnvironmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new environment (requires JWT Bearer authentication)."""
    return create_environment(db=db, env_in=env_in)


@router.get(
    "",
    response_model=List[EnvironmentResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve all environments",
    description="Retrieves a list of all environments with associated flags count and optional search.",
)
def list_environments(
    search: Optional[str] = Query(
        None, description="Search keyword matching environment name or description"
    ),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of items to return"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve all environments (requires JWT Bearer authentication)."""
    return get_environments(db=db, search=search, skip=skip, limit=limit)


@router.get(
    "/{environment_id}",
    response_model=EnvironmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve one environment",
    description="Retrieves detailed configuration of a specific environment by its ID.",
)
def retrieve_environment(
    environment_id: int = Path(..., gt=0, description="Unique primary ID of the environment"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve one environment by ID (requires JWT Bearer authentication)."""
    return get_environment_by_id(db=db, environment_id=environment_id)


@router.put(
    "/{environment_id}",
    response_model=EnvironmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Update environment details",
    description="Updates environment name or description with collision checks.",
)
def update_existing_environment(
    env_in: EnvironmentUpdate,
    environment_id: int = Path(..., gt=0, description="Unique primary ID of the environment to update"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update environment details (requires JWT Bearer authentication)."""
    return update_environment(db=db, environment_id=environment_id, env_in=env_in)


@router.delete(
    "/{environment_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete an environment when safe",
    description="Deletes an environment if safe (rejects deletion while referenced by flags, unless force=true).",
)
def delete_existing_environment(
    environment_id: int = Path(..., gt=0, description="Unique primary ID of the environment to delete"),
    force: bool = Query(
        False, description="Set to true to force deletion even if flags exist"
    ),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an environment when safe (requires JWT Bearer authentication)."""
    return delete_environment(db=db, environment_id=environment_id, force=force)


@router.get(
    "/{environment_id}/flags",
    response_model=List[FlagResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve flags for an environment",
    description="Retrieves all feature flags associated with a specific environment.",
)
def list_environment_flags(
    environment_id: int = Path(..., gt=0, description="Unique primary ID of the environment"),
    enabled: Optional[bool] = Query(None, description="Filter flags by enabled/disabled state"),
    flag_type: Optional[str] = Query(None, description="Filter flags by type (boolean, string, number, json)"),
    search: Optional[str] = Query(None, description="Search keyword matching key, description, or owner"),
    skip: int = Query(0, ge=0, description="Number of items to skip"),
    limit: int = Query(100, ge=1, le=500, description="Maximum number of items to return"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve flags for an environment (requires JWT Bearer authentication)."""
    return get_environment_flags(
        db=db,
        environment_id=environment_id,
        enabled=enabled,
        flag_type=flag_type,
        search=search,
        skip=skip,
        limit=limit,
    )
