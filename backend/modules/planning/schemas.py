import re
from datetime import date, datetime
from typing import Annotated, Literal, Self

from pydantic import BeforeValidator, Field, field_validator, model_validator

from backend.common.schema import (
    GroupSize,
    Name,
    PlanningPreferences,
    PreferenceName,
    Schema,
    ShortText,
)

from .enums import PlanningType, RoutePreference, Status, Transport


def read_calendar_date(value: object) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str) and re.match(r"^\d{4}-\d{2}-\d{2}(?:[T ]|$)", value):
        return datetime.fromisoformat(value).date()
    raise ValueError("请提供 YYYY-MM-DD 或 ISO 8601 日期时间")


CalendarDate = Annotated[date, BeforeValidator(read_calendar_date)]


class TripRequest(PlanningPreferences):
    title: ShortText = ""
    source: Name
    departure_date: CalendarDate
    return_date: CalendarDate
    group_size: GroupSize | None = None
    transport_mode: Transport | None = None

    @property
    def days(self) -> int:
        return (self.return_date - self.departure_date).days + 1

    @model_validator(mode="after")
    def check_dates(self) -> Self:
        if not 1 <= self.days <= 30:
            raise ValueError("返程日期须在出发日期当日或之后，行程最长 30 天")
        return self


class SingleRequest(TripRequest):
    target: Name


class RouteRequest(SingleRequest):
    max_stopovers: int = Field(default=3, ge=0, le=10)
    max_stopover_duration: int = Field(default=2, ge=0, le=24, description="每个停留点的游览时间上限（小时）")
    route_preference: RoutePreference = RoutePreference.BALANCED
    max_detour_distance: int = Field(
        default=100, ge=0, le=1500, description="去程路线相对直达路线的总绕行上限（公里）"
    )
    preferred_stop_types: list[PreferenceName] = Field(default_factory=list, max_length=16)

    @model_validator(mode="after")
    def check_target(self) -> Self:
        if self.source.casefold() == self.target.casefold():
            raise ValueError("沿途游玩的出发地和目的地须不同")
        return self


class NodeSchedule(Schema):
    location: Name
    arrival_date: CalendarDate
    departure_date: CalendarDate


class MultiRequest(TripRequest):
    nodes_schedule: list[NodeSchedule] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def check_nodes(self) -> Self:
        previous = self.departure_date
        for node in self.nodes_schedule:
            if not previous <= node.arrival_date <= node.departure_date <= self.return_date:
                raise ValueError("节点须按行程顺序填写，节点日期须在旅行日期内，相邻节点可在同一天交接")
            previous = node.departure_date
        return self


class SmartRequest(TripRequest):
    max_travel_distance: int = Field(default=1000, ge=0, le=10_000, description="可接受的单程行驶距离（公里）")
    preferred_environment: ShortText = ""
    avoid_regions: list[PreferenceName] = Field(default_factory=list, max_length=24)


class RouteLeg(Schema):
    from_location: str
    from_time: str
    to_location: str
    to_time: str
    transport_type: str
    description: str
    total_distance: float = Field(ge=0)
    estimated_time: str
    cost: float | None = Field(default=None, ge=0)
    data_source: str
    evidence_ids: list[str] = Field(default_factory=list)


class Accommodation(Schema):
    name: str
    type: str
    price_range: str
    description: str
    source_url: str | None = None


class Activity(Schema):
    time: str
    name: str
    description: str
    location: str
    source_url: str


class Highlight(Schema):
    name: str
    description: str
    best_visit_time: str = ""
    source_url: str


class DayPlan(Schema):
    date: date
    accommodation: Accommodation
    activities: list[Activity]
    route_plan: list[RouteLeg]
    notes: str


class Waypoint(Schema):
    name: str
    description: str
    estimated_visit_time: str
    visit_minutes: int = Field(gt=0)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    notes: str = ""
    source_url: str


class BudgetBreakdown(Schema):
    transport: int | None = Field(default=None, ge=0)
    accommodation: int | None = Field(default=None, ge=0)
    meals_and_local_transport: int | None = Field(default=None, ge=0)
    activities: int | None = Field(default=None, ge=0)


class Evidence(Schema):
    id: str
    provider: str
    title: str
    url: str


class PlanResult(Schema):
    id: int
    plan_title: str
    plan_description: str
    total_days: int = Field(gt=0)
    estimated_budget: int | None = Field(default=None, ge=0)
    is_favorite: bool = False
    currency: Literal["CNY"] = "CNY"
    budget_breakdown: BudgetBreakdown
    planning_notes: list[str]
    data_sources: list[str]
    evidence: list[Evidence]


class SingleResult(PlanResult):
    daily_plan: list[DayPlan]
    highlights: list[Highlight]
    tips: list[str]


class RouteResult(PlanResult):
    daily_plan: list[DayPlan]
    route_plan: list[RouteLeg]
    waypoints: list[Waypoint]
    estimated_detour_distance: float = Field(ge=0)


class NodeDetails(Schema):
    location: str
    daily_plan: list[DayPlan]


class MultiResult(PlanResult):
    nodes_details: list[NodeDetails]
    daily_plan: list[DayPlan]
    route_plan: list[RouteLeg]
    highlights: list[Highlight]


class SmartResult(PlanResult):
    destination: str
    travel_distance_km: float = Field(ge=0)
    recommendation_reasons: list[str] = Field(min_length=1)
    destination_highlights: list[Highlight]
    daily_plan: list[DayPlan]


class TaskStatus(Schema):
    task_id: int
    task_type: PlanningType
    status: Status
    has_result: bool
    title: str
    created_at: datetime
    error_code: str | None
    error: str | None


class FavoriteRequest(Schema):
    is_favorite: bool


class TaskFilter(Schema):
    title: ShortText | None = None
    source: ShortText | None = None
    target: ShortText | None = None
    planning_type: PlanningType | None = None
    status: Status | None = None
    departure_date: CalendarDate | None = None
    return_date: CalendarDate | None = None
    group_size: GroupSize | None = None
    transport_mode: Transport | None = None
    created_at: CalendarDate | None = None
    is_favorite: bool | None = None


class TaskListRequest(Schema):
    page: int = Field(default=0, ge=0, le=1_000_000)
    size: int = Field(default=20, ge=1, le=1000)
    query: TaskFilter | None = None
    sort: list[str] = Field(default_factory=lambda: ["-created_at"], max_length=8)

    @field_validator("sort")
    @classmethod
    def check_sort(cls, values: list[str]) -> list[str]:
        sortable = {"id", *TaskFilter.model_fields}
        if any(value.removeprefix("-") not in sortable for value in values):
            raise ValueError("排序字段无效")
        return values


class TaskItem(Schema):
    id: int
    planning_type: PlanningType
    status: Status
    title: str
    source: str
    target: str
    departure_date: date
    return_date: date
    group_size: int
    transport_mode: Transport
    created_at: datetime
    is_favorite: bool


class TaskList(Schema):
    total: int
    data: list[TaskItem]


class PlanningStats(Schema):
    total_plans: int
    favorited_plans: int
    mode_distribution: dict[PlanningType, int]
