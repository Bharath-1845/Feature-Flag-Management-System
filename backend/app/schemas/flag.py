from datetime import datetime
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


class FlagType(str, Enum):
    BOOLEAN = "boolean"
    STRING = "string"
    NUMBER = "number"
    JSON = "json"


def validate_flag_value_type(flag_type: str, value: Any) -> Any:
    """Validates that a default_value matches the declared flag type."""
    flag_type = flag_type.lower()
    if flag_type == FlagType.BOOLEAN.value:
        if not isinstance(value, bool):
            raise ValueError(
                f"Value for type 'boolean' must be a boolean (True/False), got {type(value).__name__}."
            )
    elif flag_type == FlagType.NUMBER.value:
        # In Python, bool is a subclass of int, so explicitly exclude bool
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(
                f"Value for type 'number' must be an integer or float, got {type(value).__name__}."
            )
    elif flag_type == FlagType.STRING.value:
        if not isinstance(value, str):
            raise ValueError(
                f"Value for type 'string' must be a string, got {type(value).__name__}."
            )
    elif flag_type == FlagType.JSON.value:
        # JSON should typically be a dict or list or primitive
        if not isinstance(value, (dict, list, str, int, float, bool)):
            raise ValueError(
                f"Value for type 'json' must be a valid JSON structure (object or array), got {type(value).__name__}."
            )
    else:
        raise ValueError(
            f"Invalid flag type '{flag_type}'. Supported types: boolean, string, number, json."
        )
    return value


class FlagCreate(BaseModel):
    key: str = Field(
        ...,
        min_length=1,
        max_length=150,
        description="Unique alphanumeric key for the flag (e.g., 'new_checkout_flow')",
        pattern=r"^[a-zA-Z0-9_\-\.]+$",
    )
    type: FlagType = Field(
        default=FlagType.BOOLEAN,
        description="Flag data type: boolean, string, number, or json",
    )
    default_value: Any = Field(
        ...,
        description="Default fallback value corresponding to the specified flag type",
    )
    enabled: bool = Field(
        default=False,
        description="Initial operational status of the flag (active/inactive)",
    )
    rollout_percentage: int = Field(
        default=0,
        ge=0,
        le=100,
        description="Deterministic percentage rollout allocation (0-100)",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Human-readable explanation of what this flag controls",
    )
    environment_id: int = Field(
        ...,
        gt=0,
        description="ID of the environment in which this flag is configured",
    )
    owner_team: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Team responsible for maintaining this flag",
    )

    @field_validator("key")
    @classmethod
    def clean_key(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Flag key cannot be empty or whitespace only.")
        return cleaned

    @model_validator(mode="after")
    def validate_type_and_value(self):
        validate_flag_value_type(self.type.value, self.default_value)
        return self


class FlagUpdate(BaseModel):
    key: Optional[str] = Field(
        default=None,
        min_length=1,
        max_length=150,
        description="Updated flag key",
        pattern=r"^[a-zA-Z0-9_\-\.]+$",
    )
    type: Optional[FlagType] = Field(
        default=None,
        description="Updated flag type (boolean, string, number, json)",
    )
    default_value: Optional[Any] = Field(
        default=None,
        description="Updated default value",
    )
    enabled: Optional[bool] = Field(
        default=None,
        description="Toggle flag enabled status",
    )
    rollout_percentage: Optional[int] = Field(
        default=None,
        ge=0,
        le=100,
        description="Updated percentage rollout allocation (0-100)",
    )
    description: Optional[str] = Field(
        default=None,
        max_length=1000,
        description="Updated flag description",
    )
    environment_id: Optional[int] = Field(
        default=None,
        gt=0,
        description="Move flag to another environment",
    )
    owner_team: Optional[str] = Field(
        default=None,
        max_length=100,
        description="Updated owner team",
    )

    @field_validator("key")
    @classmethod
    def clean_key(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            cleaned = v.strip()
            if not cleaned:
                raise ValueError("Flag key cannot be empty or whitespace only.")
            return cleaned
        return v

    @model_validator(mode="after")
    def validate_type_and_value(self):
        if self.type is not None and self.default_value is not None:
            validate_flag_value_type(self.type.value, self.default_value)
        return self


class FlagResponse(BaseModel):
    id: int
    environment_id: int
    key: str
    type: str
    default_value: Any
    enabled: bool
    rollout_percentage: int = 0
    description: Optional[str] = None
    owner_team: Optional[str] = None
    created_by: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
