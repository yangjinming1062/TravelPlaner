from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
PreferenceName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1200)]
Stars = Annotated[int, Field(ge=1, le=5)]
Money = Annotated[int, Field(ge=0, le=10_000_000)]
GroupSize = Annotated[int, Field(ge=1, le=100)]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class PlanningPreferences(Schema):
    preferred_transport_modes: list[PreferenceName] | None = Field(default=None, max_length=12)
    accommodation_level: list[Stars] | None = Field(default=None, max_length=5)
    activity_preferences: list[PreferenceName] | None = Field(default=None, max_length=20)
    attraction_categories: list[PreferenceName] | None = Field(default=None, max_length=20)
    travel_style: LongText | None = None
    budget_min: Money | None = None
    budget_max: Money | None = None
    budget_flexibility: LongText | None = None
    dietary_restrictions: LongText | None = None
    group_travel_preference: ShortText | None = None
    custom_preferences: LongText | None = None

    @model_validator(mode="after")
    def check_budget(self) -> Self:
        if self.budget_min is not None and self.budget_max is not None and self.budget_min > self.budget_max:
            raise ValueError("最低预算不能高于最高预算")
        return self
