from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.user_group import UserGroup
from app.models.user_group_membership import UserGroupMembership
from app.schemas.user_group import UserGroupCreate, UserGroupResponse


def create_group(db: Session, group_in: UserGroupCreate) -> UserGroupResponse:
    """Creates a new user group."""
    clean_name = group_in.name.strip()
    existing = db.execute(
        select(UserGroup).where(func.lower(UserGroup.name) == clean_name.lower())
    ).scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"User group with name '{group_in.name}' already exists.",
        )
    group = UserGroup(
        name=clean_name,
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
        members=[],
    )


def get_groups(db: Session) -> List[UserGroupResponse]:
    """Retrieves all user groups with active member counts and user ID list."""
    groups = db.execute(select(UserGroup).order_by(UserGroup.id.asc())).scalars().all()
    result = []
    for g in groups:
        memberships = db.execute(
            select(UserGroupMembership.user_id).where(UserGroupMembership.group_id == g.id)
        ).scalars().all()
        result.append(
            UserGroupResponse(
                id=g.id,
                name=g.name,
                description=g.description,
                created_at=g.created_at,
                member_count=len(memberships),
                members=list(memberships),
            )
        )
    return result


def get_group_by_id(db: Session, group_id: int) -> UserGroupResponse:
    """Retrieves a specific user group by its ID."""
    group = db.execute(select(UserGroup).where(UserGroup.id == group_id)).scalar_one_or_none()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User group with ID {group_id} not found.",
        )
    memberships = db.execute(
        select(UserGroupMembership.user_id).where(UserGroupMembership.group_id == group.id)
    ).scalars().all()
    return UserGroupResponse(
        id=group.id,
        name=group.name,
        description=group.description,
        created_at=group.created_at,
        member_count=len(memberships),
        members=list(memberships),
    )


def add_member_to_group(db: Session, group_id: int, user_id: str) -> dict:
    """Adds a user to a group."""
    clean_user = user_id.strip()
    if not clean_user:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="user_id cannot be empty.",
        )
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
            UserGroupMembership.user_id == clean_user,
        )
    ).scalar_one_or_none()
    if existing:
        return {"success": True, "message": "User already a member of this group.", "group_id": group_id, "user_id": clean_user}

    membership = UserGroupMembership(
        group_id=group_id,
        user_id=clean_user,
    )
    db.add(membership)
    db.commit()
    return {"success": True, "group_id": group_id, "user_id": clean_user, "message": f"User '{clean_user}' added to group '{group.name}'."}


def remove_member_from_group(db: Session, group_id: int, user_id: str) -> dict:
    """Removes a user from a group."""
    clean_user = user_id.strip()
    group = db.execute(select(UserGroup).where(UserGroup.id == group_id)).scalar_one_or_none()
    if not group:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User group with ID {group_id} not found.",
        )
    membership = db.execute(
        select(UserGroupMembership).where(
            UserGroupMembership.group_id == group_id,
            UserGroupMembership.user_id == clean_user,
        )
    ).scalar_one_or_none()
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User '{clean_user}' is not a member of group '{group.name}' (ID: {group_id}).",
        )
    db.delete(membership)
    db.commit()
    return {
        "success": True,
        "message": f"User '{clean_user}' removed from group '{group.name}'.",
        "group_id": group_id,
        "user_id": clean_user,
    }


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
