from typing import List
from fastapi import APIRouter, Depends, Path, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.user import User
from app.routers.deps import get_current_user
from app.schemas.targeting_rule import TargetingRuleCreate, TargetingRuleResponse
from app.services.targeting_service import (
    create_targeting_rule,
    delete_targeting_rule,
    get_targeting_rules_for_flag,
)

router = APIRouter(prefix="/flags/{flag_id}/rules", tags=["Targeting Rules"])


@router.post(
    "",
    response_model=TargetingRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add targeting rule to flag",
    description="Adds a new user, group, or custom attribute targeting rule to a feature flag.",
)
def add_rule(
    rule_in: TargetingRuleCreate,
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Add a targeting rule (requires JWT Bearer authentication)."""
    return create_targeting_rule(db=db, flag_id=flag_id, rule_in=rule_in)


@router.get(
    "",
    response_model=List[TargetingRuleResponse],
    status_code=status.HTTP_200_OK,
    summary="List targeting rules for flag",
    description="Retrieves all targeting rules for a flag ordered by priority.",
)
def list_rules(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List targeting rules (requires JWT Bearer authentication)."""
    return get_targeting_rules_for_flag(db=db, flag_id=flag_id)


@router.delete(
    "/{rule_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete targeting rule",
    description="Deletes a specific targeting rule from a feature flag.",
)
def remove_rule(
    flag_id: int = Path(..., gt=0, description="Unique primary ID of the flag"),
    rule_id: int = Path(..., gt=0, description="Unique primary ID of the rule to delete"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a targeting rule (requires JWT Bearer authentication)."""
    return delete_targeting_rule(db=db, rule_id=rule_id, flag_id=flag_id)

