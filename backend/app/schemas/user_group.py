from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class UserGroupCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Unique group identifier name (e.g., 'beta_testers')")
    description: Optional[str] = Field(default=None, max_length=1000, description="Description of the group")


class AddMemberRequest(BaseModel):
    user_id: str = Field(..., min_length=1, max_length=255, description="User identifier to add to group")


class GroupMemberResponse(BaseModel):
    id: int
    group_id: int
    user_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class UserGroupResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    created_at: datetime
    member_count: int = 0

    class Config:
        from_attributes = True

