from typing import TYPE_CHECKING
from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    JSON,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base

if TYPE_CHECKING:
    from app.models.flag import Flag


class TargetingRule(Base):
    __tablename__ = "targeting_rules"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, index=True
    )

    flag_id: Mapped[int] = mapped_column(
        ForeignKey("flags.id"), nullable=False, index=True
    )

    rule_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    operator: Mapped[str] = mapped_column(
        String(50), nullable=False
    )

    attribute: Mapped[str] = mapped_column(
        String(100), nullable=False
    )

    value: Mapped[object] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"), nullable=False
    )

    result: Mapped[object] = mapped_column(
        JSONB().with_variant(JSON, "sqlite"), nullable=False
    )

    priority: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, nullable=False
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    flag: Mapped["Flag"] = relationship(
        "Flag", back_populates="targeting_rules"
    )
