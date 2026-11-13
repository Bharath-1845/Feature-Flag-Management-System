from typing import TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.environment import Environment
    from app.models.targeting_rule import TargetingRule


class Flag(Base):
    __tablename__ = "flags"

    __table_args__ = (
        UniqueConstraint(
            "environment_id",
            "key",
            name="uq_flags_environment_key",
        ),
    )

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, index=True
    )

    environment_id: Mapped[int] = mapped_column(
        ForeignKey("environments.id"), nullable=False, index=True
    )

    environment: Mapped["Environment"] = relationship(
        "Environment", back_populates="flags"
    )

    key: Mapped[str] = mapped_column(
        String(150), nullable=False
    )

    type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )

    default_value: Mapped[object] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"), nullable=False
    )

    enabled: Mapped[bool] = mapped_column(
        Boolean, default=False, nullable=False
    )

    rollout_percentage: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text, nullable=True
    )

    owner_team: Mapped[str | None] = mapped_column(
        String(100), nullable=True
    )

    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    targeting_rules: Mapped[list["TargetingRule"]] = relationship(
        "TargetingRule",
        back_populates="flag",
        cascade="all, delete-orphan",
        order_by="TargetingRule.priority",
    )
