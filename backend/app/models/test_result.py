from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    DateTime,
    Enum as SQLEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import TestResultStatus


class TestResult(Base):
    __tablename__ = "test_results"

    __table_args__ = (
        Index("ix_test_results_test_case_id", "test_case_id"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    test_case_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_cases.id", ondelete="CASCADE"),
        nullable=False,
    )

    status: Mapped[TestResultStatus] = mapped_column(
        SQLEnum(
            TestResultStatus,
            name="test_result_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
    )

    actual_status_code: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    response_time_ms: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
    )

    response_body: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    response_json: Mapped[dict | list | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    response_headers: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    assertion_results: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    error_message: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    test_case: Mapped[TestCase] = relationship(back_populates="results")