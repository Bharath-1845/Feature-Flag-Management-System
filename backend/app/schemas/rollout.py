from pydantic import BaseModel, Field


class RolloutUpdate(BaseModel):
    rollout_percentage: int = Field(
        ...,
        ge=0,
        le=100,
        description="Percentage of end users enabled for this feature flag (0-100)",
    )

