"""Tour calendar and staffing requests with explicit units."""
from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Code = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9-]{1,31}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Stop(Input):
    stop_code: Code
    venue: Name
    starts_on: date
    ends_on: date

    @model_validator(mode="after")
    def dates_are_bounded(self):
        if not 0 <= (self.ends_on - self.starts_on).days <= 60:
            raise ValueError("A stop must cover between 1 and 61 calendar days")
        return self


class WashDay(Input):
    is_open: bool
    closure_note: Name | None = None

    @model_validator(mode="after")
    def explain_closure(self):
        if self.is_open == (self.closure_note is not None):
            raise ValueError("Supply a closure note for closed days only")
        return self


class ArrivalCount(Input):
    received_sleeves: int = Field(ge=0, le=1000)


class Correction(Input):
    received_sleeves: int = Field(ge=0, le=1000)
    correction_code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None = None


class EstimateRequest(Input):
    target_on: date


class Station(Input):
    station_code: Code
    sleeve_batch_size: int = Field(ge=1, le=50)
    minutes_per_batch: int = Field(ge=5, le=240)
    shift_minutes: int = Field(ge=5, le=720)

    @model_validator(mode="after")
    def shift_covers_a_batch(self):
        if self.shift_minutes < self.minutes_per_batch:
            raise ValueError("The station shift must cover at least one full batch")
        return self


class QuotaPlan(Input):
    estimate_id: int = Field(gt=0)


class Reservation(Input):
    sleeves: int = Field(ge=0, le=7200)
