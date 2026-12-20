
from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum as SQLEnum,
    Index,
    Integer,
    String,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import TestRunStatus


class TestRun(Base):
    __tablename__ = "test_runs"

    __table_args__ = (
        CheckConstraint(
            "total_tests >= 0",
            name="ck_test_runs_total_tests",
        ),
        CheckConstraint(
            "passed_tests >= 0",
            name="ck_test_runs_passed_tests",
        ),
        CheckConstraint(
            "failed_tests >= 0",
            name="ck_test_runs_failed_tests",
        ),
        CheckConstraint(
            "passed_tests + failed_tests <= total_tests",
            name="ck_test_runs_result_counts",
        ),
        Index(
            "ix_test_runs_created_at",
            "created_at",
        ),
        Index(
            "uq_test_runs_single_active",
            text("(1)"),
            unique=True,
            postgresql_where=text(
                "status IN ('PENDING', 'RUNNING')"
            ),
            sqlite_where=text(
                "status IN ('PENDING', 'RUNNING')"
            ),
        ),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    api_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )

    base_url: Mapped[str] = mapped_column(
        String(2048),
        nullable=False,
    )

    status: Mapped[TestRunStatus] = mapped_column(
        SQLEnum(
            TestRunStatus,
            name="test_run_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=TestRunStatus.PENDING,
    )

    total_tests: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    passed_tests: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    failed_tests: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
    )

    report: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
    )

    error: Mapped[str | None] = mapped_column(
        String,
        nullable=True,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    test_cases: Mapped[list[TestCase]] = relationship(
        back_populates="test_run",
        cascade="all, delete-orphan",
    )

    agent_activities: Mapped[list[AgentActivity]] = relationship(
        back_populates="test_run",
        cascade="all, delete-orphan",
    )
