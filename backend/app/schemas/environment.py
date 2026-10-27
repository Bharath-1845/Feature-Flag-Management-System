from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class EnvironmentBase(BaseModel):
    name: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Unique name of the environment (e.g. 'Development', 'Staging', 'Production')",
        pattern=r"^[a-zA-Z0-9_\-\s]+$",
    )
    description: Optional[str] = Field(
        None,
        max_length=1000,
        description="Optional human-readable description of the environment",
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Environment name cannot be empty or whitespace only.")
        return trimmed


class EnvironmentCreate(EnvironmentBase):
    """Schema for creating a new environment."""
    pass


class EnvironmentUpdate(BaseModel):
    """Schema for updating an existing environment."""
    name: Optional[str] = Field(
        None,
        min_length=1,
        max_length=100,
        description="Updated name of the environment",
        pattern=r"^[a-zA-Z0-9_\-\s]+$",
    )
    description: Optional[str] = Field(
        None,
        max_length=1000,
        description="Updated description of the environment",
    )

    @field_validator("name")
    @classmethod
    def validate_optional_name(cls, value: Optional[str]) -> Optional[str]:
        if value is not None:
            trimmed = value.strip()
            if not trimmed:
                raise ValueError("Environment name cannot be empty or whitespace only.")
            return trimmed
        return value


class EnvironmentResponse(BaseModel):
    """Response schema representing an environment."""
    id: int
    name: str
    description: Optional[str] = None
    created_at: datetime
    flags_count: Optional[int] = Field(
        default=0,
        description="Number of feature flags associated with this environment",
    )

    model_config = ConfigDict(from_attributes=True)
