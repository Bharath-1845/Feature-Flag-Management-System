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
    get_groups,
)

router = APIRouter(prefix="/groups", tags=["User Groups"])


@router.post(
    "",
    response_model=UserGroupResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create user group",
    description="Creates a new named user group for targeting rule assignment.",
)
def create_user_group(
    group_in: UserGroupCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a user group (requires JWT Bearer authentication)."""
    return create_group(db=db, group_in=group_in)


@router.get(
    "",
    response_model=List[UserGroupResponse],
    status_code=status.HTTP_200_OK,
    summary="List user groups",
    description="Retrieves all user groups with current membership count.",
)
def list_user_groups(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List user groups (requires JWT Bearer authentication)."""
    return get_groups(db=db)


@router.post(
    "/{group_id}/members",
    status_code=status.HTTP_201_CREATED,
    summary="Add member to group",
    description="Adds an end-user identifier to a user group.",
)
def add_group_member(
    request: AddMemberRequest,
    group_id: int = Path(..., gt=0, description="Unique primary ID of the group"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add member to group (requires JWT Bearer authentication)."""
    return add_member_to_group(db=db, group_id=group_id, user_id=request.user_id)


@router.delete(
    "/{group_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete user group",
    description="Deletes a user group and all of its memberships.",
)
def remove_group(
    group_id: int = Path(..., gt=0, description="Unique primary ID of the group"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete user group (requires JWT Bearer authentication)."""
    return delete_group(db=db, group_id=group_id)

