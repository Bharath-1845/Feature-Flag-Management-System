from typing import Any, Dict, List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models.environment import Environment
from app.models.flag import Flag
from app.schemas.environment import EnvironmentCreate, EnvironmentUpdate


def create_environment(db: Session, env_in: EnvironmentCreate) -> Environment:
    """Creates a new environment with unique name validation."""
    existing_env = (
        db.query(Environment)
        .filter(func.lower(Environment.name) == env_in.name.lower())
        .first()
    )
    if existing_env:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Environment with name '{env_in.name}' already exists (ID: {existing_env.id}).",
        )

    env = Environment(
        name=env_in.name,
        description=env_in.description,
    )
    db.add(env)
    db.commit()
    db.refresh(env)
    setattr(env, "flags_count", 0)
    return env


def get_environments(
    db: Session,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Environment]:
    """Retrieves all environments with associated flags count and optional search."""
    query = (
        db.query(Environment, func.count(Flag.id).label("flags_count"))
        .outerjoin(Flag, Flag.environment_id == Environment.id)
        .group_by(Environment.id)
    )

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Environment.name.ilike(search_filter),
                Environment.description.ilike(search_filter),
            )
        )

    results = (
        query.order_by(Environment.id.asc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    environments = []
    for env, count in results:
        setattr(env, "flags_count", count)
        environments.append(env)

    return environments


def get_environment_by_id(db: Session, environment_id: int) -> Environment:
    """Retrieves a single environment by ID with flags count."""
    result = (
        db.query(Environment, func.count(Flag.id).label("flags_count"))
        .outerjoin(Flag, Flag.environment_id == Environment.id)
        .filter(Environment.id == environment_id)
        .group_by(Environment.id)
        .first()
    )

    if not result:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment with ID {environment_id} not found.",
        )

    env, count = result
    setattr(env, "flags_count", count)
    return env


def update_environment(
    db: Session,
    environment_id: int,
    env_in: EnvironmentUpdate,
) -> Environment:
    """Updates environment name and/or description with collision protection."""
    env = db.query(Environment).filter(Environment.id == environment_id).first()
    if not env:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment with ID {environment_id} not found.",
        )

    if env_in.name is not None:
        duplicate = (
            db.query(Environment)
            .filter(
                func.lower(Environment.name) == env_in.name.lower(),
                Environment.id != environment_id,
            )
            .first()
        )
        if duplicate:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Another environment with name '{env_in.name}' already exists (ID: {duplicate.id}).",
            )
        env.name = env_in.name

    if env_in.description is not None:
        env.description = env_in.description

    db.commit()
    db.refresh(env)

    flags_count = (
        db.query(func.count(Flag.id))
        .filter(Flag.environment_id == environment_id)
        .scalar()
        or 0
    )
    setattr(env, "flags_count", flags_count)
    return env


def delete_environment(
    db: Session,
    environment_id: int,
    force: bool = False,
) -> Dict[str, Any]:
    """
    Deletes an environment safely.
    Prevents deletion while referenced by feature flags unless force=True.
    """
    env = db.query(Environment).filter(Environment.id == environment_id).first()
    if not env:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment with ID {environment_id} not found.",
        )

    flags_count = (
        db.query(func.count(Flag.id))
        .filter(Flag.environment_id == environment_id)
        .scalar()
        or 0
    )

    if flags_count > 0 and not force:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Cannot delete environment '{env.name}' (ID: {environment_id}) "
                f"because it contains {flags_count} associated feature flag(s). "
                "Please delete or reassign the flags first."
            ),
        )

    if flags_count > 0 and force:
        # If explicitly forced, delete child flags first
        db.query(Flag).filter(Flag.environment_id == environment_id).delete()

    env_name = env.name
    db.delete(env)
    db.commit()

    return {
        "success": True,
        "message": f"Environment '{env_name}' (ID: {environment_id}) deleted successfully.",
        "deleted_environment_id": environment_id,
    }


def get_environment_flags(
    db: Session,
    environment_id: int,
    enabled: Optional[bool] = None,
    flag_type: Optional[str] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
) -> List[Flag]:
    """Retrieves all flags associated with a specific environment."""
    env = db.query(Environment).filter(Environment.id == environment_id).first()
    if not env:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Environment with ID {environment_id} does not exist.",
        )

    query = db.query(Flag).filter(Flag.environment_id == environment_id)

    if enabled is not None:
        query = query.filter(Flag.enabled == enabled)

    if flag_type is not None:
        query = query.filter(Flag.type == flag_type.lower())

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Flag.key.ilike(search_filter),
                Flag.description.ilike(search_filter),
                Flag.owner_team.ilike(search_filter),
            )
        )

    return query.order_by(Flag.id.asc()).offset(skip).limit(limit).all()
