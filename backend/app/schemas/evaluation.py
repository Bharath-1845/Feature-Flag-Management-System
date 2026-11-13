from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class EvaluationRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=255, description="End-user identifier evaluated against targeting & rollouts")
    custom_attributes: Optional[Dict[str, Any]] = Field(default=None, description="Optional user metadata (country, plan, app_version, etc.)")


class EvaluationResponse(BaseModel):
    flag_key: str
    enabled: bool
    value: Any
    reason: str = Field(..., description="Evaluation decision reason: 'KILL_SWITCH', 'RULE_MATCH', 'ROLLOUT_MATCH', or 'DEFAULT_FALLBACK'")
    matched_rule_id: Optional[int] = None
    rollout_bucket: Optional[int] = Field(None, description="Deterministic hash bucket (0-99)")

