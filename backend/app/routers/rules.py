from typing import List
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.targeting_rule import (
    TargetingRuleCreate,
    TargetingRuleResponse,
    TargetingRuleUpdate,
)
from app.services.targeting_service import (
    create_targeting_rule,
    delete_targeting_rule,
    delete_targeting_rule_by_id,
    get_targeting_rule_by_id,
    get_targeting_rules_for_flag,
    update_targeting_rule,
)

router = APIRouter(tags=["Targeting Rules"])


@router.post(
    "/flags/{flag_id}/rules",
    response_model=TargetingRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a targeting rule",
    description="Creates a new targeting rule (user, group, or attribute) attached to a specific flag.",
)
def add_rule(
    rule_in: TargetingRuleCreate,
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a targeting rule (requires Admin JWT Bearer authentication)."""
    return create_targeting_rule(db=db, flag_id=flag_id, rule_in=rule_in)


@router.get(
    "/flags/{flag_id}/rules",
    response_model=List[TargetingRuleResponse],
    status_code=status.HTTP_200_OK,
    summary="List targeting rules for flag",
    description="Retrieves all targeting rules for a flag ordered by priority (lower numeric priority first).",
)
def list_rules(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List rules for a flag (requires Admin JWT Bearer authentication)."""
    return get_targeting_rules_for_flag(db=db, flag_id=flag_id)


@router.get(
    "/rules/{rule_id}",
    response_model=TargetingRuleResponse,
    status_code=status.HTTP_200_OK,
    summary="Get targeting rule by ID",
    description="Retrieves a specific targeting rule by its ID.",
)
def get_rule(
    rule_id: int = Path(..., gt=0, description="Unique primary ID of the rule"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a targeting rule by ID (requires Admin JWT Bearer authentication)."""
    return get_targeting_rule_by_id(db=db, rule_id=rule_id)


@router.put(
    "/rules/{rule_id}",
    response_model=TargetingRuleResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a targeting rule",
    description="Updates an existing targeting rule's condition, values, priority, or active status.",
)
def update_rule(
    rule_in: TargetingRuleUpdate,
    rule_id: int = Path(..., gt=0, description="Unique primary ID of the rule to update"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update a targeting rule (requires Admin JWT Bearer authentication)."""
    return update_targeting_rule(db=db, rule_id=rule_id, rule_in=rule_in)


@router.delete(
    "/rules/{rule_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a targeting rule",
    description="Deletes a specific targeting rule by its primary ID.",
)
def remove_rule_by_id(
    rule_id: int = Path(..., gt=0, description="Unique primary ID of the rule to delete"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a targeting rule (requires Admin JWT Bearer authentication)."""
    return delete_targeting_rule_by_id(db=db, rule_id=rule_id)


@router.delete(
    "/flags/{flag_id}/rules/{rule_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete targeting rule for flag",
    description="Deletes a specific targeting rule scoped to a feature flag.",
)
def remove_rule_scoped(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    rule_id: int = Path(..., gt=0, description="Unique primary ID of the rule to delete"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a targeting rule scoped to flag (requires Admin JWT Bearer authentication)."""
    return delete_targeting_rule(db=db, rule_id=rule_id, flag_id=flag_id)
