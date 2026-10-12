
from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class FlagVersion(Base):
    __tablename__ = "flag_versions"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, index=True
    )

    flag_id: Mapped[int] = mapped_column(
        ForeignKey("flags.id"), nullable=False, index=True
    )

    version_number: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    configuration: Mapped[dict] = mapped_column(
        JSONB, nullable=False
    )

    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), nullable=True
    )

    created_at: Mapped[DateTime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
