from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.flag import Flag
from app.models.targeting_rule import TargetingRule
from app.schemas.targeting_rule import TargetingRuleCreate, TargetingRuleUpdate


def create_targeting_rule(db: Session, flag_id: int, rule_in: TargetingRuleCreate) -> TargetingRule:
    """Creates a new targeting rule for a specific feature flag."""
    flag = db.execute(select(Flag).where(Flag.id == flag_id)).scalar_one_or_none()
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag with ID {flag_id} not found.",
        )

    new_rule = TargetingRule(
        flag_id=flag_id,
        rule_type=rule_in.rule_type.value,
        operator=rule_in.operator.value,
        attribute=rule_in.attribute.strip(),
        value=rule_in.value,
        result=rule_in.result,
        priority=rule_in.priority,
        is_active=rule_in.is_active,
    )

    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)
    return new_rule


def get_targeting_rules_for_flag(db: Session, flag_id: int) -> List[TargetingRule]:
    """Lists all targeting rules for a feature flag ordered by evaluation priority."""
    flag = db.execute(select(Flag).where(Flag.id == flag_id)).scalar_one_or_none()
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag with ID {flag_id} not found.",
        )
    stmt = (
        select(TargetingRule)
        .where(TargetingRule.flag_id == flag_id)
        .order_by(TargetingRule.priority.asc(), TargetingRule.id.asc())
    )
    return list(db.execute(stmt).scalars().all())


def delete_targeting_rule(db: Session, rule_id: int, flag_id: int) -> dict:
    """Deletes a targeting rule by its ID."""
    rule = db.execute(
        select(TargetingRule).where(
            TargetingRule.id == rule_id,
            TargetingRule.flag_id == flag_id,
        )
    ).scalar_one_or_none()
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Targeting rule with ID {rule_id} not found for flag {flag_id}.",
        )
    db.delete(rule)
    db.commit()
    return {"success": True, "deleted_rule_id": rule_id}

