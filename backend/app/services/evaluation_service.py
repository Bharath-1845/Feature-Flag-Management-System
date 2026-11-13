import hashlib
from typing import Any, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.flag import Flag
from app.models.targeting_rule import TargetingRule
from app.models.user_group import UserGroup
from app.models.user_group_membership import UserGroupMembership
from app.schemas.evaluation import EvaluationResponse


def get_user_rollout_bucket(user_id: str, flag_key: str) -> int:
    """
    Computes a deterministic integer bucket from 0 to 99 using SHA-256 hash.
    Ensures that the exact same user_id and flag_key always evaluate to the identical bucket.
    """
    hash_input = f"{user_id}:{flag_key}".encode("utf-8")
    digest = hashlib.sha256(hash_input).hexdigest()
    # Take first 8 hex characters (32-bit int) and modulo 100
    bucket = int(digest[:8], 16) % 100
    return bucket


def evaluate_rule_operator(operator: str, attribute_val: Any, target_val: Any) -> bool:
    """Evaluates whether an attribute value satisfies the rule operator condition."""
    op = operator.upper()
    if op == "EQUALS":
        return str(attribute_val).strip().lower() == str(target_val).strip().lower()

    if op == "IN":
        if isinstance(target_val, list):
            target_list = [str(x).strip().lower() for x in target_val]
        else:
            target_list = [x.strip().lower() for x in str(target_val).split(",") if x.strip()]
        return str(attribute_val).strip().lower() in target_list

    if op == "NOT_IN":
        if isinstance(target_val, list):
            target_list = [str(x).strip().lower() for x in target_val]
        else:
            target_list = [x.strip().lower() for x in str(target_val).split(",") if x.strip()]
        return str(attribute_val).strip().lower() not in target_list

    if op == "CONTAINS":
        return str(target_val).strip().lower() in str(attribute_val).strip().lower()

    return False


def evaluate_feature_flag(
    db: Session,
    flag_id: int,
    user_id: str,
    custom_attributes: Optional[Dict[str, Any]] = None,
) -> EvaluationResponse:
    """
    Core Evaluation Engine:
    Precedence Order:
      1. Kill Switch: if flag.enabled == False, immediate return (KILL_SWITCH).
      2. Targeting Rules: evaluated sequentially by priority (RULE_MATCH).
      3. Percentage Rollout: deterministic SHA-256 hashing bucket < rollout_percentage (ROLLOUT_MATCH).
      4. Default Fallback: fallback to flag default_value (DEFAULT_FALLBACK).
    """
    flag = db.execute(select(Flag).where(Flag.id == flag_id)).scalar_one_or_none()
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag with ID {flag_id} not found.",
        )

    user_clean_id = user_id.strip()
    custom_attrs = custom_attributes or {}
    bucket = get_user_rollout_bucket(user_clean_id, flag.key)

    # 1. Kill Switch Override
    if not flag.enabled:
        return EvaluationResponse(
            flag_key=flag.key,
            enabled=False,
            value=flag.default_value,
            reason="KILL_SWITCH",
            rollout_bucket=bucket,
        )

    # 2. Targeting Rules in Priority Order
    rules_stmt = (
        select(TargetingRule)
        .where(TargetingRule.flag_id == flag_id, TargetingRule.is_active.is_(True))
        .order_by(TargetingRule.priority.asc(), TargetingRule.id.asc())
    )
    rules = db.execute(rules_stmt).scalars().all()

    for rule in rules:
        matched = False
        r_type = rule.rule_type.lower()

        if r_type == "user":
            matched = evaluate_rule_operator(rule.operator, user_clean_id, rule.value)

        elif r_type == "group":
            # Check if user is in the group specified by rule.value
            target_group_name = str(rule.value).strip()
            # Find group by name or id
            group_check = db.execute(
                select(UserGroupMembership.id)
                .join(UserGroup, UserGroupMembership.group_id == UserGroup.id)
                .where(
                    UserGroup.name == target_group_name,
                    UserGroupMembership.user_id == user_clean_id,
                )
            ).scalar_one_or_none()

            user_is_member = group_check is not None
            if rule.operator.upper() in ("EQUALS", "IN"):
                matched = user_is_member
            elif rule.operator.upper() in ("NOT_IN",):
                matched = not user_is_member

        elif r_type == "attribute":
            attr_key = rule.attribute.strip()
            if attr_key in custom_attrs:
                matched = evaluate_rule_operator(rule.operator, custom_attrs[attr_key], rule.value)

        if matched:
            result_bool = rule.result if isinstance(rule.result, bool) else bool(rule.result)
            return EvaluationResponse(
                flag_key=flag.key,
                enabled=result_bool,
                value=rule.result,
                reason="RULE_MATCH",
                matched_rule_id=rule.id,
                rollout_bucket=bucket,
            )

    # 3. Deterministic Percentage Rollout
    rollout_pct = flag.rollout_percentage or 0
    if rollout_pct > 0:
        if bucket < rollout_pct:
            return EvaluationResponse(
                flag_key=flag.key,
                enabled=True,
                value=True if flag.type == "boolean" else flag.default_value,
                reason="ROLLOUT_MATCH",
                rollout_bucket=bucket,
            )

    # 4. Default Fallback
    fallback_bool = flag.default_value if isinstance(flag.default_value, bool) else False
    return EvaluationResponse(
        flag_key=flag.key,
        enabled=fallback_bool,
        value=flag.default_value,
        reason="DEFAULT_FALLBACK",
        rollout_bucket=bucket,
    )

