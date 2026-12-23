from datetime import datetime
from typing import Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_validator


class EquipmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None


class BookingCreate(BaseModel):
    equipment_id: int = Field(gt=0, strict=True)
    starts_at: AwareDatetime
    ends_at: AwareDatetime

    @field_validator("starts_at", "ends_at", mode="before")
    @classmethod
    def parse_timestamp(cls, value: str) -> datetime:
        if not isinstance(value, str):
            raise ValueError("An ISO 8601 timestamp is required")
        return datetime.fromisoformat(value)

    @model_validator(mode="after")
    def validate_interval(self) -> Self:
        if self.starts_at >= self.ends_at:
            raise ValueError("ends_at must be later than starts_at")
        return self


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    equipment_id: int
    starts_at: datetime
    ends_at: datetime
    created_at: datetime
    cancelled_at: datetime | None
