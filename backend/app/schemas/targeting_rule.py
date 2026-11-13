from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class RuleType(str, Enum):
    USER = "user"
    GROUP = "group"
    ATTRIBUTE = "attribute"


class RuleOperator(str, Enum):
    EQUALS = "EQUALS"
    IN = "IN"
    NOT_IN = "NOT_IN"
    CONTAINS = "CONTAINS"


class TargetingRuleCreate(BaseModel):
    rule_type: RuleType = Field(default=RuleType.USER, description="Type of targeting rule")
    operator: RuleOperator = Field(default=RuleOperator.EQUALS, description="Matching operator")
    attribute: str = Field(..., min_length=1, max_length=100, description="Attribute name (e.g., 'user_id', 'group', 'country')")
    value: Any = Field(..., description="Target value or array of values to match")
    result: Any = Field(..., description="Flag value to serve if rule matches")
    priority: int = Field(default=0, ge=0, description="Evaluation priority (lower numbers evaluate first)")
    is_active: bool = Field(default=True, description="Whether rule is currently active")


class TargetingRuleUpdate(BaseModel):
    rule_type: Optional[RuleType] = None
    operator: Optional[RuleOperator] = None
    attribute: Optional[str] = None
    value: Optional[Any] = None
    result: Optional[Any] = None
    priority: Optional[int] = None
    is_active: Optional[bool] = None


class TargetingRuleResponse(BaseModel):
    id: int
    flag_id: int
    rule_type: str
    operator: str
    attribute: str
    value: Any
    result: Any
    priority: int
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True

