from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum as SQLEnum, ForeignKey, Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import AgentActivityStatus


class AgentActivity(Base):
    __tablename__ = "agent_activities"

    __table_args__ = (
        Index("ix_agent_activities_test_run_id", "test_run_id"),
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

    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    activity_message: Mapped[str] = mapped_column(Text, nullable=False)

    status: Mapped[AgentActivityStatus] = mapped_column(
        SQLEnum(
            AgentActivityStatus,
            name="agent_activity_status",
            native_enum=False,
            create_constraint=True,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        nullable=False,
        default=AgentActivityStatus.PENDING,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    test_run: Mapped[TestRun] = relationship(
        back_populates="agent_activities",
    )