import uuid

from datetime import datetime, timezone

from sqlalchemy import (
    String,
    Integer,
    Float,
    DateTime,
    Text
)

from sqlalchemy.dialects.postgresql import UUID, JSONB

from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base


class Analysis(Base):

    __tablename__ = "analyses"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    filename: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    total_rows: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    total_columns: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    total_anomalies: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    affected_rows: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    quality_score: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False
    )

    profiling: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )

    scoring: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False
    )

    ai_analysis: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    anomalies: Mapped[list["Anomaly"]] = relationship(
        back_populates="analysis",
        cascade="all, delete-orphan"
    )
