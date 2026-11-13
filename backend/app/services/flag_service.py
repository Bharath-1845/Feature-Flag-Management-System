from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.environment import Environment
from app.models.flag import Flag
from app.schemas.flag import FlagCreate, FlagUpdate, validate_flag_value_type


def create_flag(
    db: Session,
    flag_in: FlagCreate,
    current_user_id: Optional[int] = None,
) -> Flag:
    """Creates a new feature flag in the specified environment."""
    # 1. Verify target environment exists
    env = db.execute(
        select(Environment).where(Environment.id == flag_in.environment_id)
    ).scalar_one_or_none()
    if not env:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment with ID {flag_in.environment_id} does not exist.",
        )

    # 2. Check for duplicate flag key within the environment
    existing_flag = db.execute(
        select(Flag).where(
            Flag.environment_id == flag_in.environment_id,
            Flag.key == flag_in.key,
        )
    ).scalar_one_or_none()
    if existing_flag:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"A flag with key '{flag_in.key}' already exists in environment "
                f"'{env.name}' (ID: {flag_in.environment_id})."
            ),
        )

    # 3. Create flag record
    new_flag = Flag(
        environment_id=flag_in.environment_id,
        key=flag_in.key,
        type=flag_in.type.value,
        default_value=flag_in.default_value,
        enabled=flag_in.enabled,
        rollout_percentage=flag_in.rollout_percentage,
        description=flag_in.description,
        owner_team=flag_in.owner_team,
        created_by=current_user_id,
    )

    try:
        db.add(new_flag)
        db.commit()
        db.refresh(new_flag)
        return new_flag
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Conflict: A flag with key '{flag_in.key}' already exists in this environment.",
        )


def get_flags(
    db: Session,
    environment_id: Optional[int] = None,
    enabled: Optional[bool] = None,
    flag_type: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Flag]:
    """Retrieves feature flags with optional filtering and pagination."""
    query = select(Flag)

    if environment_id is not None:
        query = query.where(Flag.environment_id == environment_id)

    if enabled is not None:
        query = query.where(Flag.enabled == enabled)

    if flag_type is not None:
        query = query.where(Flag.type == flag_type.lower())

    if search:
        search_pattern = f"%{search.strip()}%"
        query = query.where(
            or_(
                Flag.key.ilike(search_pattern),
                Flag.description.ilike(search_pattern),
                Flag.owner_team.ilike(search_pattern),
            )
        )

    query = query.order_by(Flag.id.asc()).offset(skip).limit(limit)
    return list(db.execute(query).scalars().all())


def get_flag_by_id(db: Session, flag_id: int) -> Flag:
    """Retrieves a single feature flag by its primary ID."""
    flag = db.execute(
        select(Flag).where(Flag.id == flag_id)
    ).scalar_one_or_none()
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag with ID {flag_id} not found.",
        )
    return flag


def update_flag(
    db: Session,
    flag_id: int,
    flag_in: FlagUpdate,
) -> Flag:
    """Updates an existing feature flag configuration."""
    flag = get_flag_by_id(db, flag_id)

    target_env_id = (
        flag_in.environment_id if flag_in.environment_id is not None else flag.environment_id
    )
    target_key = flag_in.key if flag_in.key is not None else flag.key

    # If environment_id is changing, verify that the target environment exists
    if flag_in.environment_id is not None and flag_in.environment_id != flag.environment_id:
        target_env = db.execute(
            select(Environment).where(Environment.id == flag_in.environment_id)
        ).scalar_one_or_none()
        if not target_env:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Target environment with ID {flag_in.environment_id} does not exist.",
            )

    # If key or environment_id is changing, check for duplicate conflicts
    if (flag_in.key is not None and flag_in.key != flag.key) or (
        flag_in.environment_id is not None and flag_in.environment_id != flag.environment_id
    ):
        duplicate_check = db.execute(
            select(Flag).where(
                Flag.environment_id == target_env_id,
                Flag.key == target_key,
                Flag.id != flag_id,
            )
        ).scalar_one_or_none()
        if duplicate_check:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another flag with key '{target_key}' already exists in environment ID {target_env_id}.",
            )

    # Validate type and default_value compatibility
    resolved_type = flag_in.type.value if flag_in.type is not None else flag.type
    resolved_value = (
        flag_in.default_value if flag_in.default_value is not None else flag.default_value
    )
    try:
        validate_flag_value_type(resolved_type, resolved_value)
    except ValueError as val_err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Type validation failed: {str(val_err)}",
        )

    # Apply updates
    if flag_in.key is not None:
        flag.key = flag_in.key
    if flag_in.type is not None:
        flag.type = flag_in.type.value
    if flag_in.default_value is not None:
        flag.default_value = flag_in.default_value
    if flag_in.enabled is not None:
        flag.enabled = flag_in.enabled
    if flag_in.rollout_percentage is not None:
        flag.rollout_percentage = flag_in.rollout_percentage
    if flag_in.description is not None:
        flag.description = flag_in.description
    if flag_in.environment_id is not None:
        flag.environment_id = flag_in.environment_id
    if flag_in.owner_team is not None:
        flag.owner_team = flag_in.owner_team

    try:
        db.commit()
        db.refresh(flag)
        return flag
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflict updating flag: A flag with this key and environment already exists.",
        )


def delete_flag(db: Session, flag_id: int) -> dict:
    """Deletes a feature flag by ID."""
    flag = get_flag_by_id(db, flag_id)
    key = flag.key

    db.delete(flag)
    db.commit()

    return {
        "success": True,
        "message": f"Feature flag '{key}' (ID: {flag_id}) deleted successfully.",
        "deleted_flag_id": flag_id,
    }
