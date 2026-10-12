
from sqlalchemy import (
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.connection import Base


class EvaluationStats(Base):
    __tablename__ = "evaluation_stats"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, index=True
    )

    flag_id: Mapped[int] = mapped_column(
        ForeignKey("flags.id"), nullable=False, index=True
    )

    environment_id: Mapped[int] = mapped_column(
        ForeignKey("environments.id"), nullable=False, index=True
    )

    date: Mapped[Date] = mapped_column(
        Date, nullable=False
    )

    hour: Mapped[int] = mapped_column(
        Integer, nullable=False
    )

    evaluation_count: Mapped[int] = mapped_column(
        BigInteger, default=0, nullable=False
    )
