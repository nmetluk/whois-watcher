"""Explicit read DTOs and strict Calendar/Alerts input contracts."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

from src.services.freshness import FreshnessDTO
from src.utils.portfolio_query import PortfolioQuery, PortfolioQueryError


class ReadDTO(BaseModel):
    model_config = ConfigDict(strict=True, alias_generator=to_camel, populate_by_name=True)


class RiskDTO(ReadDTO):
    freshness: FreshnessDTO | None = None
    id: int = Field(ge=1)
    name: str
    unicode: str
    registrar: str | None
    no_data: bool
    is_wishlist: Literal[False]
    health: int = Field(ge=0, le=100)
    days_left: int | None


class DistributionDTO(ReadDTO):
    near: int = Field(alias="0-30", ge=0)
    mid: int = Field(alias="30-90", ge=0)
    far: int = Field(alias="90+", ge=0)
    expired: int = Field(ge=0)
    nodata: int = Field(ge=0)


class StatisticsDTO(ReadDTO):
    total_domains: int = Field(ge=0)
    with_expiry: int = Field(ge=0)
    without_expiry: int = Field(ge=0)
    expired: int = Field(ge=0)
    expiring7: int = Field(ge=0)
    expiring30: int = Field(ge=0)
    ssl_near: int = Field(ge=0)
    no_dmarc: int = Field(ge=0)
    silent_whois: int = Field(ge=0)
    wishlist_count: int = Field(ge=0)
    avg_health: int | None = Field(ge=0, le=100)
    renewal_budget: None = None
    distribution: DistributionDTO
    top_risks: list[RiskDTO]


class CalendarEntryDTO(ReadDTO):
    id: int = Field(ge=1)
    domain: str
    date: str
    date_iso: str
    days_left: int


class CalendarDTO(ReadDTO):
    month: str
    heat: dict[str, int]
    agenda: list[CalendarEntryDTO]
    total: int = Field(ge=0)
    limit: int
    offset: int
    day: str | None


class AlertDTO(ReadDTO):
    id: int = Field(ge=1)
    domain_id: int | None = Field(ge=1)
    domain: str
    type: str
    category: Literal["expiry", "ssl", "changes", "other"]
    days_before: int | None
    text: str
    at: str
    at_iso: str
    unread: None = None


class AlertsDTO(ReadDTO):
    items: list[AlertDTO]
    total: int = Field(ge=0)
    limit: int
    offset: int
    filter: str
    read_state_supported: Literal[False] = False
    unread_count: None = None


@dataclass(frozen=True)
class CalendarQuery:
    month: date
    day: date | None
    limit: int = 50
    offset: int = 0

    @classmethod
    def parse(cls, values: Mapping[str, str], now: datetime) -> "CalendarQuery":
        raw = values.get("month", f"{now.astimezone(UTC).year:04}-{now.astimezone(UTC).month:02}")
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}", raw):
                raise ValueError
            month = date.fromisoformat(raw + "-01")
            if not 1 <= month.year <= 9998:
                raise ValueError
        except ValueError:
            raise PortfolioQueryError("invalid_month") from None
        day = None
        if "day" in values:
            try:
                raw_day = values["day"]
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw_day):
                    raise ValueError
                day = date.fromisoformat(raw_day)
                if day.replace(day=1) != month:
                    raise ValueError
            except ValueError:
                raise PortfolioQueryError("invalid_day") from None
        page = PortfolioQuery.parse({k: values[k] for k in ("limit", "offset") if k in values}, 512)
        return cls(month, day, page.limit, page.offset)

    @property
    def end(self) -> date:
        return (
            date(self.month.year + 1, 1, 1)
            if self.month.month == 12
            else date(self.month.year, self.month.month + 1, 1)
        )


@dataclass(frozen=True)
class AlertsQuery:
    filter: str = "all"
    limit: int = 50
    offset: int = 0

    @classmethod
    def parse(cls, values: Mapping[str, str]) -> "AlertsQuery":
        filter_name = values.get("filter", "all")
        if filter_name not in {"all", "expiry", "ssl", "changes"}:
            raise PortfolioQueryError("invalid_filter")
        page = PortfolioQuery.parse({k: values[k] for k in ("limit", "offset") if k in values}, 512)
        return cls(filter_name, page.limit, page.offset)
