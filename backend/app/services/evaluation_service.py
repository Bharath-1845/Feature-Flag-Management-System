import hashlib
from typing import Any, Dict, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.environment import Environment
from app.models.flag import Flag
from app.models.targeting_rule import TargetingRule
from app.models.user_group import UserGroup
from app.models.user_group_membership import UserGroupMembership
from app.schemas.evaluation import EvaluationResponse


def get_user_rollout_bucket(user_id: str, flag_key: str) -> int:
    """
    Computes a deterministic integer bucket from 0 to 99 using SHA-256 hash.
    Ensures that the exact same user_id and flag_key always evaluate to the identical bucket.
    Example: a user with bucket 12 is excluded at 5% and included at 25%, 50% and 100%.
    """
    hash_input = f"{user_id}:{flag_key}".encode("utf-8")
    digest = hashlib.sha256(hash_input).hexdigest()
    # Take first 8 hex characters (32-bit unsigned int) and modulo 100
    bucket = int(digest[:8], 16) % 100
    return bucket


def evaluate_rule_operator(operator: str, attribute_val: Any, target_val: Any) -> bool:
    """Evaluates whether an attribute value satisfies the rule operator condition."""
    op = operator.upper()
    str_attr = str(attribute_val).strip().lower()

    if op == "EQUALS":
        return str_attr == str(target_val).strip().lower()

    if op == "IN":
        if isinstance(target_val, list):
            target_list = [str(x).strip().lower() for x in target_val]
        else:
            target_list = [x.strip().lower() for x in str(target_val).split(",") if x.strip()]
        return str_attr in target_list

    if op == "NOT_IN":
        if isinstance(target_val, list):
            target_list = [str(x).strip().lower() for x in target_val]
        else:
            target_list = [x.strip().lower() for x in str(target_val).split(",") if x.strip()]
        return str_attr not in target_list

    if op == "CONTAINS":
        return str(target_val).strip().lower() in str_attr

    return False


def evaluate_feature_flag(
    db: Session,
    flag_id: int,
    user_id: str,
    environment: Optional[str] = None,
    environment_id: Optional[int] = None,
    custom_attributes: Optional[Dict[str, Any]] = None,
) -> EvaluationResponse:
    """
    Core Evaluation Engine implementing Milestone 3 precedence and environment isolation:
    Precedence Order:
      1. Resolve exact requested environment (No silent fallback).
      2. Kill Switch: If flag.enabled == False, immediately return OFF (reason: FLAG_DISABLED).
      3. User Targeting Rules: Evaluated by priority ASC, id ASC (reason: USER_RULE_MATCH).
      4. Group Targeting Rules: Evaluated by priority ASC, id ASC (reason: GROUP_RULE_MATCH).
      5. Attribute Rules: Evaluated by priority ASC, id ASC (reason: RULE_MATCH).
      6. Percentage Rollout: Deterministic SHA-256 bucket < rollout_percentage (reason: PERCENTAGE_ROLLOUT).
      7. Default Value: Fallback to flag default_value (reason: DEFAULT_VALUE).
    """
    # 1. Resolve flag
    flag = db.execute(select(Flag).where(Flag.id == flag_id)).scalar_one_or_none()
    if not flag:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Feature flag with ID {flag_id} not found.",
        )

    # 1b. Environment Isolation: Validate exact requested environment
    if environment_id is not None:
        target_env = db.execute(select(Environment).where(Environment.id == environment_id)).scalar_one_or_none()
        if not target_env:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Environment with ID {environment_id} not found.",
            )
        if flag.environment_id != environment_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Flag '{flag.key}' does not belong to requested environment ID {environment_id}.",
            )

    if environment is not None and environment.strip():
        clean_env_name = environment.strip()
        target_env = db.execute(
            select(Environment).where(func.lower(Environment.name) == clean_env_name.lower())
        ).scalar_one_or_none()
        if not target_env:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Environment '{clean_env_name}' not found.",
            )
        if flag.environment_id != target_env.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Flag '{flag.key}' is not configured for environment '{clean_env_name}'. Environment isolation enforced.",
            )

    user_clean_id = user_id.strip()
    custom_attrs = custom_attributes or {}
    bucket = get_user_rollout_bucket(user_clean_id, flag.key)

    # 2. Kill Switch: A globally disabled flag always returns OFF immediately
    if not flag.enabled:
        return EvaluationResponse(
            flag_key=flag.key,
            enabled=False,
            value=False if flag.type == "boolean" else flag.default_value,
            reason="FLAG_DISABLED",
            rollout_bucket=bucket,
        )

    # 3. Specific User Targeting Rules (Active only, ordered by priority ASC, id ASC)
    user_rules = db.execute(
        select(TargetingRule)
        .where(
            TargetingRule.flag_id == flag_id,
            TargetingRule.is_active.is_(True),
            func.lower(TargetingRule.rule_type) == "user",
        )
        .order_by(TargetingRule.priority.asc(), TargetingRule.id.asc())
    ).scalars().all()

    for rule in user_rules:
        if evaluate_rule_operator(rule.operator, user_clean_id, rule.value):
            result_bool = rule.result if isinstance(rule.result, bool) else bool(rule.result)
            return EvaluationResponse(
                flag_key=flag.key,
                enabled=result_bool,
                value=rule.result,
                reason="USER_RULE_MATCH",
                matched_rule_id=rule.id,
                rollout_bucket=bucket,
            )

    # 4. Group Targeting Rules (Active only, ordered by priority ASC, id ASC)
    group_rules = db.execute(
        select(TargetingRule)
        .where(
            TargetingRule.flag_id == flag_id,
            TargetingRule.is_active.is_(True),
            func.lower(TargetingRule.rule_type) == "group",
        )
        .order_by(TargetingRule.priority.asc(), TargetingRule.id.asc())
    ).scalars().all()

    if group_rules:
        # Fetch all user groups that the current user belongs to
        user_memberships = db.execute(
            select(UserGroup.id, UserGroup.name)
            .join(UserGroupMembership, UserGroupMembership.group_id == UserGroup.id)
            .where(UserGroupMembership.user_id == user_clean_id)
        ).all()
        user_group_names = [m.name.strip().lower() for m in user_memberships]
        user_group_ids = [str(m.id) for m in user_memberships]

        for rule in group_rules:
            target_val = rule.value
            target_list = []
            if isinstance(target_val, list):
                target_list = [str(x).strip().lower() for x in target_val]
            else:
                target_list = [x.strip().lower() for x in str(target_val).split(",") if x.strip()]

            user_matches_group = any(g in target_list for g in user_group_names) or any(
                gid in target_list for gid in user_group_ids
            )

            op = rule.operator.upper()
            matched = False
            if op in ("EQUALS", "IN"):
                matched = user_matches_group
            elif op in ("NOT_IN",):
                matched = not user_matches_group
            elif op == "CONTAINS":
                matched = any(any(t in g for g in user_group_names) for t in target_list)

            if matched:
                result_bool = rule.result if isinstance(rule.result, bool) else bool(rule.result)
                return EvaluationResponse(
                    flag_key=flag.key,
                    enabled=result_bool,
                    value=rule.result,
                    reason="GROUP_RULE_MATCH",
                    matched_rule_id=rule.id,
                    rollout_bucket=bucket,
                )

    # 5. Custom Attribute Targeting Rules (Active only, ordered by priority ASC, id ASC)
    attr_rules = db.execute(
        select(TargetingRule)
        .where(
            TargetingRule.flag_id == flag_id,
            TargetingRule.is_active.is_(True),
            func.lower(TargetingRule.rule_type) == "attribute",
        )
        .order_by(TargetingRule.priority.asc(), TargetingRule.id.asc())
    ).scalars().all()

    for rule in attr_rules:
        attr_key = rule.attribute.strip()
        if attr_key in custom_attrs:
            if evaluate_rule_operator(rule.operator, custom_attrs[attr_key], rule.value):
                result_bool = rule.result if isinstance(rule.result, bool) else bool(rule.result)
                return EvaluationResponse(
                    flag_key=flag.key,
                    enabled=result_bool,
                    value=rule.result,
                    reason="RULE_MATCH",
                    matched_rule_id=rule.id,
                    rollout_bucket=bucket,
                )

    # 6. Deterministic Percentage Rollout
    rollout_pct = flag.rollout_percentage or 0
    if rollout_pct > 0 and bucket < rollout_pct:
        return EvaluationResponse(
            flag_key=flag.key,
            enabled=True,
            value=True if flag.type == "boolean" else flag.default_value,
            reason="PERCENTAGE_ROLLOUT",
            rollout_bucket=bucket,
        )

    # 7. Default Fallback
    fallback_bool = flag.default_value if isinstance(flag.default_value, bool) else False
    return EvaluationResponse(
        flag_key=flag.key,
        enabled=fallback_bool,
        value=flag.default_value,
        reason="DEFAULT_VALUE",
        rollout_bucket=bucket,
    )
