from __future__ import annotations

from uuid import UUID, uuid4

from sqlalchemy import Enum as SQLEnum, ForeignKey, Index, Integer, String, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import TestCaseStatus


class TestCase(Base):
    __tablename__ = "test_cases"

    __table_args__ = (
        Index("ix_test_cases_test_run_id", "test_run_id"),
    )

    id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )

    test_run_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("test_runs.id", ondelete="CASCADE"),
        nullable=False,
    )

    endpoint: Mapped[str] = mapped_column(String(2048), nullable=False)
    method: Mapped[str] = mapped_column(String(10), nullable=False)
    scenario: Mapped[str] = mapped_column(String(1000), nullable=False)
    category: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="GENERAL",
    )

    status: Mapped[TestCaseStatus] = mapped_column(
        SQLEnum(
            TestCaseStatus,
            name="test_case_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=TestCaseStatus.PENDING,
    )

    query_parameters: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
    )

    expected_status: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    assertions: Mapped[list] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )

    test_run: Mapped[TestRun] = relationship(back_populates="test_cases")

    results: Mapped[list[TestResult]] = relationship(
        back_populates="test_case",
        cascade="all, delete-orphan",
    )