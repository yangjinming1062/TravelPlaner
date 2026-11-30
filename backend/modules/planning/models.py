from datetime import date, datetime

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.common.model import ModelBase, utc_now

from .enums import Status


class PlanningTask(ModelBase):
    __tablename__ = "planning_tasks"
    __table_args__ = (
        CheckConstraint("planning_type IN ('single', 'route', 'multi', 'smart')", name="ck_planning_tasks_type"),
        CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')", name="ck_planning_tasks_status"
        ),
        Index("ix_planning_tasks_user_created", "user_id", "created_at", "id"),
        Index("ix_planning_tasks_claim", "status", "lease_until", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    planning_type: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16), default=Status.PENDING)
    title: Mapped[str] = mapped_column(String(128))
    source: Mapped[str] = mapped_column(String(128))
    target: Mapped[str] = mapped_column(String(128), default="")
    departure_date: Mapped[date] = mapped_column(Date())
    return_date: Mapped[date] = mapped_column(Date())
    group_size: Mapped[int]
    transport_mode: Mapped[str] = mapped_column(String(16))
    request_data: Mapped[dict] = mapped_column(JSON())
    result: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    is_favorite: Mapped[bool] = mapped_column(default=False)
    error_code: Mapped[str | None] = mapped_column(String(32))
    error: Mapped[str | None] = mapped_column(String(512))
    claim_token: Mapped[str | None] = mapped_column(String(36))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
