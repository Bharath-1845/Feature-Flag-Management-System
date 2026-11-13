from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user_group import UserGroup
from app.models.user_group_membership import UserGroupMembership
from app.schemas.user_group import UserGroupCreate, UserGroupResponse


def create_group(db: Session, group_in: UserGroupCreate) -> UserGroupResponse:
    """Creates a new user group."""
    existing = db.execute(select(UserGroup).where(UserGroup.name == group_in.name.strip())).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User group with name '{group_in.name}' already exists.",
        )
    group = UserGroup(
        name=group_in.name.strip(),
        description=group_in.description,
    )
    db.add(group)
    db.commit()
    db.refresh(group)
    return UserGroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        created_at=group.created_at,
        member_count=0,
    )


def get_groups(db: Session) -> List[UserGroupResponse]:
    """Retrieves all user groups with active member counts."""
    groups = db.execute(select(UserGroup).order_by(UserGroup.id.asc())).scalars().all()
    result = []
    for g in groups:
        count = db.execute(
            select(func.count(UserGroupMembership.id)).where(UserGroupMembership.group_id == g.id)
        ).scalar() or 0
        result.append(
            UserGroupResponse(
                id=g.id,
                name=g.name,
                description=g.description,
                created_at=g.created_at,
                member_count=count,
            )
        )
    return result


def add_member_to_group(db: Session, group_id: int, user_id: str) -> dict:
    """Adds a user to a group."""
    group = db.execute(select(UserGroup).where(UserGroup.id == group_id)).scalar_one_or_none()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User group with ID {group_id} not found.",
        )
    # Check if user already in group
    existing = db.execute(
        select(UserGroupMembership).where(
            UserGroupMembership.group_id == group_id,
            UserGroupMembership.user_id == user_id.strip(),
        )
    ).scalar_one_or_none()
    if existing:
        return {"success": True, "message": "User already a member of this group."}

    membership = UserGroupMembership(
        group_id=group_id,
        user_id=user_id.strip(),
    )
    db.add(membership)
    db.commit()
    return {"success": True, "group_id": group_id, "user_id": user_id.strip()}


def delete_group(db: Session, group_id: int) -> dict:
    """Deletes a user group and its memberships."""
    group = db.execute(select(UserGroup).where(UserGroup.id == group_id)).scalar_one_or_none()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User group with ID {group_id} not found.",
        )
    db.delete(group)
    db.commit()
    return {"success": True, "deleted_group_id": group_id}

