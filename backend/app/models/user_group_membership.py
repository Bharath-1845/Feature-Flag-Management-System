from typing import TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.user_group import UserGroup


class UserGroupMembership(Base):
    __tablename__ = "user_group_memberships"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "group_id",
            name="uq_user_group_membership",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, index=True
    )

    user_id: Mapped[str] = mapped_column(
        String(255), nullable=False, index=True
    )

    group_id: Mapped[int] = mapped_column(
        ForeignKey("user_groups.id"), nullable=False, index=True
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    group: Mapped["UserGroup"] = relationship(
        "UserGroup",
        back_populates="memberships",
    )
