from typing import List
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.user_group import AddMemberRequest, UserGroupCreate, UserGroupResponse
from app.services.group_service import (
    add_member_to_group,
    create_group,
    delete_group,
    get_group_by_id,
    get_groups,
    remove_member_from_group,
)

router = APIRouter(prefix="/groups", tags=["User Groups"])


@router.post(
    "",
    response_model=UserGroupResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create user group",
    description="Creates a new named user group (e.g. 'internal_team', 'beta_users') for targeting rules.",
)
def create_user_group(
    group_in: UserGroupCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a user group (requires Admin JWT Bearer authentication)."""
    return create_group(db=db, group_in=group_in)


@router.get(
    "",
    response_model=List[UserGroupResponse],
    status_code=status.HTTP_200_OK,
    summary="List user groups",
    description="Retrieves all user groups with active member counts and user memberships.",
)
def list_user_groups(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user groups (requires Admin JWT Bearer authentication)."""
    return get_groups(db=db)


@router.get(
    "/{group_id}",
    response_model=UserGroupResponse,
    status_code=status.HTTP_200_OK,
    summary="Get user group by ID",
    description="Retrieves details for a specific user group including members.",
)
def get_user_group(
    group_id: int = Path(..., gt=0, description="Unique primary ID of the group"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a user group by ID (requires Admin JWT Bearer authentication)."""
    return get_group_by_id(db=db, group_id=group_id)


@router.post(
    "/{group_id}/members",
    status_code=status.HTTP_201_CREATED,
    summary="Add member to group",
    description="Adds an end-user identifier to a user group segment.",
)
def add_group_member(
    request: AddMemberRequest,
    group_id: int = Path(..., gt=0, description="Unique primary ID of the group"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add member to group (requires Admin JWT Bearer authentication)."""
    return add_member_to_group(db=db, group_id=group_id, user_id=request.user_id)


@router.delete(
    "/{group_id}/members/{user_id}",
    status_code=status.HTTP_200_OK,
    summary="Remove member from group",
    description="Removes an end-user identifier from a user group segment.",
)
def remove_group_member(
    group_id: int = Path(..., gt=0, description="Unique primary ID of the group"),
    user_id: str = Path(..., min_length=1, description="End-user identifier to remove"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Remove member from group (requires Admin JWT Bearer authentication)."""
    return remove_member_from_group(db=db, group_id=group_id, user_id=user_id)


@router.delete(
    "/{group_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete user group",
    description="Deletes a user group and all of its associated memberships.",
)
def remove_group(
    group_id: int = Path(..., gt=0, description="Unique primary ID of the group"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete user group (requires Admin JWT Bearer authentication)."""
    return delete_group(db=db, group_id=group_id)
