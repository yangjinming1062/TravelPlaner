from datetime import date, datetime
from typing import Annotated

from pydantic import Field, NaiveDatetime, StringConstraints, field_validator

from backend.common.schema import Name, Schema

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=800)]


class VisitDraft(Schema):
    stop_id: int
    poi_id: Name
    start: NaiveDatetime
    end: NaiveDatetime
    description: Text

    @field_validator("start", "end")
    @classmethod
    def check_time(cls, value: datetime) -> datetime:
        if value.second or value.microsecond:
            raise ValueError("请按分钟安排活动")
        return value


class TravelDraft(Schema):
    leg_id: int
    start: NaiveDatetime
    end: NaiveDatetime

    @field_validator("start", "end")
    @classmethod
    def check_time(cls, value: datetime) -> datetime:
        if value.second or value.microsecond:
            raise ValueError("请按分钟安排交通")
        return value


class LodgeDraft(Schema):
    stop_id: int
    poi_id: Name
    description: Text


class DayDraft(Schema):
    date: date
    visits: list[VisitDraft]
    lodging: LodgeDraft | None = None
    notes: Text


class ExpenseDraft(Schema):
    evidence_id: Name
    price_quote: Text
    quantity: float = Field(gt=0, le=100_000, allow_inf_nan=False)


class BudgetDraft(Schema):
    transport: list[ExpenseDraft] | None = None
    accommodation: list[ExpenseDraft] | None = None
    meals_and_local_transport: list[ExpenseDraft] | None = None
    activities: list[ExpenseDraft] | None = None


class TripDraft(Schema):
    description: Text
    days: list[DayDraft]
    travel: list[TravelDraft]
    budget: BudgetDraft
    tips: list[Text] = Field(default_factory=list)
    evidence_ids: list[Name] = Field(default_factory=list)


class Candidate(Schema):
    name: Name
    reasons: list[Text] = Field(min_length=1)
    evidence_ids: list[Name] = Field(min_length=1)


class DestinationIdeas(Schema):
    candidates: list[Candidate]


class WaypointIdeas(Schema):
    poi_ids: list[Name]
