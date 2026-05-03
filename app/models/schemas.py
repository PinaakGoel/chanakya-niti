from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Transaction(BaseModel):
    model_config = ConfigDict(json_encoders={Decimal: lambda value: float(value)})

    date: date
    merchant: str
    amount: Decimal
    type: Literal["debit", "credit", "unknown"]
    category: str


class MerchantSpend(BaseModel):
    model_config = ConfigDict(json_encoders={Decimal: lambda value: float(value)})

    merchant: str
    total_spend: Decimal
    transaction_count: int


class CategorySpend(BaseModel):
    model_config = ConfigDict(json_encoders={Decimal: lambda value: float(value)})

    category: str
    total_spend: Decimal
    transaction_count: int
    spend_share_percent: int


class Insights(BaseModel):
    model_config = ConfigDict(json_encoders={Decimal: lambda value: float(value)})

    total_spend: Decimal
    category_breakdown: dict[str, Decimal]
    top_categories: list[CategorySpend]
    top_merchants: list[MerchantSpend]
    average_daily_spend: Decimal
    actionable_insights: list[str]


class UploadResponse(BaseModel):
    count: int
    transactions: list[Transaction]
    insights: Insights
