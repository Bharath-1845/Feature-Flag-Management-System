from typing import List, Optional
from fastapi import APIRouter, Depends, Path, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.flag import FlagCreate, FlagResponse, FlagUpdate
from app.schemas.rollout import RolloutUpdate
from app.schemas.evaluation import EvaluationRequest, EvaluationResponse
from app.services.flag_service import (
    create_flag,
    delete_flag,
    get_flag_by_id,
    get_flags,
    update_flag,
)
from app.services.evaluation_service import evaluate_feature_flag

router = APIRouter(prefix="/flags", tags=["Feature Flags"])


@router.post(
    "",
    response_model=FlagResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a feature flag",
    description="Creates a new feature flag in a specific environment with type and value validation.",
)
def create_feature_flag(
    flag_in: FlagCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new feature flag (requires JWT Bearer authentication)."""
    return create_flag(db=db, flag_in=flag_in, current_user_id=current_user.id)


@router.get(
    "",
    response_model=List[FlagResponse],
    status_code=status.HTTP_200_OK,
    summary="Retrieve all feature flags",
    description="Lists feature flags with optional filtering by environment, enabled state, type, and keyword search.",
)
def list_feature_flags(
    environment_id: Optional[int] = Query(None, gt=0, description="Filter by environment ID"),
    enabled: Optional[bool] = Query(None, description="Filter by enabled status"),
    type: Optional[str] = Query(None, description="Filter by flag type (boolean, string, number, json)"),
    search: Optional[str] = Query(None, description="Filter by keyword in key, description, or owner team"),
    skip: int = Query(0, ge=0, description="Pagination offset"),
    limit: int = Query(100, ge=1, le=500, description="Pagination limit"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List feature flags (requires JWT Bearer authentication)."""
    return get_flags(
        db=db,
        environment_id=environment_id,
        enabled=enabled,
        flag_type=type,
        search=search,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{flag_id}",
    response_model=FlagResponse,
    status_code=status.HTTP_200_OK,
    summary="Retrieve flag by ID",
    description="Fetches full configuration details for a specific feature flag by its ID.",
)
def get_feature_flag(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve a specific flag by ID (requires JWT Bearer authentication)."""
    return get_flag_by_id(db=db, flag_id=flag_id)


@router.put(
    "/{flag_id}",
    response_model=FlagResponse,
    status_code=status.HTTP_200_OK,
    summary="Update flag configuration",
    description="Updates one or more configuration fields of a feature flag with data validation.",
)
def update_feature_flag(
    flag_in: FlagUpdate,
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag to update"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update flag configuration (requires JWT Bearer authentication)."""
    return update_flag(db=db, flag_id=flag_id, flag_in=flag_in)


@router.put(
    "/{flag_id}/toggle",
    response_model=FlagResponse,
    status_code=status.HTTP_200_OK,
    summary="Toggle flag enabled status",
    description="Emergency kill switch or toggle for a feature flag.",
)
def toggle_flag(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    flag_in: Optional[FlagUpdate] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Toggle flag enabled state (requires Admin JWT Bearer authentication)."""
    flag = get_flag_by_id(db=db, flag_id=flag_id)
    if flag_in is not None and flag_in.enabled is not None:
        flag.enabled = flag_in.enabled
    else:
        flag.enabled = not flag.enabled
    db.commit()
    db.refresh(flag)
    return flag


@router.delete(
    "/{flag_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a feature flag",
    description="Deletes a feature flag from the database by its ID.",
)
def delete_feature_flag(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag to delete"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a feature flag (requires JWT Bearer authentication)."""
    return delete_flag(db=db, flag_id=flag_id)


@router.put(
    "/{flag_id}/rollout",
    response_model=FlagResponse,
    status_code=status.HTTP_200_OK,
    summary="Set flag rollout percentage",
    description="Configures the deterministic percentage rollout allocation for a feature flag (0-100%).",
)
@router.patch(
    "/{flag_id}/rollout",
    response_model=FlagResponse,
    status_code=status.HTTP_200_OK,
    summary="Update flag rollout percentage",
    description="Configures the deterministic percentage rollout allocation for a feature flag (0-100%).",
)
def update_flag_rollout(
    rollout_in: RolloutUpdate,
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update rollout percentage (requires Admin JWT Bearer authentication)."""
    flag = get_flag_by_id(db=db, flag_id=flag_id)
    flag.rollout_percentage = rollout_in.rollout_percentage
    db.commit()
    db.refresh(flag)
    return flag


@router.post(
    "/{flag_id}/evaluate",
    response_model=EvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate flag for a user",
    description="Evaluates a feature flag in real time using kill switches, targeting rules, and deterministic rollout hashing.",
)
def evaluate_flag(
    request: EvaluationRequest,
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    environment: Optional[str] = Query(None, description="Optional target environment name override"),
    environment_id: Optional[int] = Query(None, description="Optional target environment ID override"),
    db: Session = Depends(get_db),
):
    """Evaluate flag for a user (SDK/trusted service endpoint; does not require admin token)."""
    target_env = request.environment or environment
    target_env_id = request.environment_id or environment_id
    return evaluate_feature_flag(
        db=db,
        flag_id=flag_id,
        user_id=request.user_id,
        environment=target_env,
        environment_id=target_env_id,
        custom_attributes=request.custom_attributes,
    )
