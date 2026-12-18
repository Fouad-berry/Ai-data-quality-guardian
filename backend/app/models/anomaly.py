import uuid

from sqlalchemy import (
    String,
    Integer,
    Text,
    ForeignKey
)

from sqlalchemy.dialects.postgresql import UUID

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


class Anomaly(Base):

    __tablename__ = "anomalies"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analyses.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    row_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    column: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    anomaly_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    severity: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    message: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    analysis: Mapped["Analysis"] = relationship(
        back_populates="anomalies"
    )
