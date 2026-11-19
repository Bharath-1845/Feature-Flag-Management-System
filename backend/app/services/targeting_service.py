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

    rule_type_val = rule_in.rule_type.value if hasattr(rule_in.rule_type, "value") else str(rule_in.rule_type)
    operator_val = rule_in.operator.value if hasattr(rule_in.operator, "value") else str(rule_in.operator)

    new_rule = TargetingRule(
        flag_id=flag_id,
        rule_type=rule_type_val,
        operator=operator_val,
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


def get_targeting_rule_by_id(db: Session, rule_id: int) -> TargetingRule:
    """Retrieves a single targeting rule by its ID."""
    rule = db.execute(select(TargetingRule).where(TargetingRule.id == rule_id)).scalar_one_or_none()
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Targeting rule with ID {rule_id} not found.",
        )
    return rule


def update_targeting_rule(db: Session, rule_id: int, rule_in: TargetingRuleUpdate) -> TargetingRule:
    """Updates an existing targeting rule."""
    rule = db.execute(select(TargetingRule).where(TargetingRule.id == rule_id)).scalar_one_or_none()
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Targeting rule with ID {rule_id} not found.",
        )

    if rule_in.rule_type is not None:
        rule.rule_type = rule_in.rule_type.value if hasattr(rule_in.rule_type, "value") else str(rule_in.rule_type)
    if rule_in.operator is not None:
        rule.operator = rule_in.operator.value if hasattr(rule_in.operator, "value") else str(rule_in.operator)
    if rule_in.attribute is not None:
        rule.attribute = rule_in.attribute.strip()
    if rule_in.value is not None:
        rule.value = rule_in.value
    if rule_in.result is not None:
        rule.result = rule_in.result
    if rule_in.priority is not None:
        rule.priority = rule_in.priority
    if rule_in.is_active is not None:
        rule.is_active = rule_in.is_active

    db.commit()
    db.refresh(rule)
    return rule


def delete_targeting_rule_by_id(db: Session, rule_id: int) -> dict:
    """Deletes a targeting rule by its ID directly."""
    rule = db.execute(select(TargetingRule).where(TargetingRule.id == rule_id)).scalar_one_or_none()
    if not rule:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Targeting rule with ID {rule_id} not found.",
        )
    flag_id = rule.flag_id
    db.delete(rule)
    db.commit()
    return {"success": True, "deleted_rule_id": rule_id, "flag_id": flag_id}


def delete_targeting_rule(db: Session, rule_id: int, flag_id: int) -> dict:
    """Deletes a targeting rule by its ID and flag ID."""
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
    return {"success": True, "deleted_rule_id": rule_id, "flag_id": flag_id}
