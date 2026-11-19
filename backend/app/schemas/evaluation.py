from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=255, description="End-user identifier evaluated against targeting & rollouts")
    environment: Optional[str] = Field(default=None, description="Target environment name (e.g. 'production', 'development', 'staging')")
    environment_id: Optional[int] = Field(default=None, description="Target environment ID")
    custom_attributes: Optional[Dict[str, Any]] = Field(default=None, description="Optional user metadata (country, plan, app_version, etc.)")


class EvaluationResponse(BaseModel):
    flag_key: str
    enabled: bool
    value: Any
    reason: str = Field(
        ...,
        description="Machine-readable evaluation reason: 'FLAG_DISABLED', 'USER_RULE_MATCH', 'GROUP_RULE_MATCH', 'PERCENTAGE_ROLLOUT', or 'DEFAULT_VALUE'",
    )
    matched_rule_id: Optional[int] = None
    rollout_bucket: Optional[int] = Field(None, description="Deterministic hash bucket (0-99)")
