import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Self

from pydantic import BaseModel, Field, field_validator, model_validator


class SaleCreate(BaseModel):
    medicine_id: uuid.UUID
    quantity: int = Field(gt=0)
    customer_name: str | None = Field(default=None, max_length=255)

    @field_validator("customer_name")
    @classmethod
    def blank_to_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip() or None


class SaleResponse(BaseModel):
    id: uuid.UUID
    medicine_id: uuid.UUID
    medicine_name: str
    user_id: uuid.UUID
    quantity: int
    customer_name: str | None
    total_price: Decimal
    sold_at: datetime


class SaleListParams(BaseModel):
    medicine_id: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None

    @model_validator(mode="after")
    def validate_date_range(self) -> Self:
        if self.date_from and self.date_to and self.date_from > self.date_to:
            raise ValueError("date_from must not be after date_to")
        return self
