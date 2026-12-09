"""Validated WebApp list contract, separate from bot /list semantics."""

from collections.abc import Mapping
from contextlib import suppress
from dataclasses import dataclass

import idna

from src.utils.group_fields import valid_id
from src.utils.idn import to_punycode

FILTERS = frozenset(
    {
        "all",
        "soon",
        "crit",
        "expired",
        "nodata",
        "problem",
        "silent",
        "wish",
        "ssl_near",
        "no_dmarc",
    }
)
SORTS = frozenset({"expiry", "name", "added", "health"})


class PortfolioQueryError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class PortfolioQuery:
    q: str = ""
    filter: str = "all"
    sort: str = "expiry"
    limit: int = 50
    offset: int = 0
    group: int | None = None

    @classmethod
    def parse(
        cls, values: Mapping[str, str], max_chars: int, *, wishlist: bool = False
    ) -> "PortfolioQuery":
        q = values.get("q", "").strip()
        if len(q) > max_chars:
            raise PortfolioQueryError("query_too_long")
        filter_name = "wish" if wishlist else values.get("filter", "all").lower()
        sort = values.get("sort", "added" if wishlist else "expiry").lower()
        if filter_name not in FILTERS:
            raise PortfolioQueryError("invalid_filter")
        if sort not in SORTS:
            raise PortfolioQueryError("invalid_sort")
        numbers = []
        for key, default, low, high in [("limit", "50", 1, 200), ("offset", "0", 0, (1 << 63) - 1)]:
            value = values.get(key, default)
            if not value.isascii() or not value.isdecimal() or len(value) > 19:
                raise PortfolioQueryError("invalid_pagination")
            number = int(value)
            if not low <= number <= high:
                raise PortfolioQueryError("invalid_pagination")
            numbers.append(number)
        group = None
        if "group" in values:
            raw = values["group"]
            if not raw.isascii() or not raw.isdecimal() or len(raw) > 19 or not valid_id(int(raw)):
                raise PortfolioQueryError("not found")
            group = int(raw)
        return cls(q, filter_name, sort, numbers[0], numbers[1], group)


def search_terms(query: str) -> set[str]:
    """Full Unicode labels/FQDN can match canonical storage; arbitrary partial IDN cannot."""
    terms = {query.lower()}
    with suppress(idna.IDNAError):
        terms.add(to_punycode(query))
    return terms
