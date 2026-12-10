"""Bounded shared fixed-window admission; the caller owns the Redis client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from redis.asyncio import Redis


@dataclass(frozen=True, slots=True)
class Budget:
    name: str
    maximum: int
    seconds: int


@dataclass(frozen=True, slots=True)
class Admission:
    retry_after: int = 0


class RateLimitUnavailableError(Exception):
    """Admission could not be established; never run the business handler."""


class ApiRateLimiter(Protocol):
    async def admit(self, user_id: int, budgets: tuple[Budget, ...]) -> Admission: ...


# Redis scripts do not roll back runtime failures: read and validate EVERY key/argument
# before the first write. There are at most two budgets, regardless of payload size.
SCRIPT = """
if #KEYS < 1 or #KEYS > 2 or #ARGV ~= #KEYS * 2 then return {-1, 0} end
local counts, ttls, windows = {}, {}, {}
local retry = 0
for i, key in ipairs(KEYS) do
    local cap = tonumber(ARGV[i * 2 - 1])
    local window = tonumber(ARGV[i * 2])
    if not cap or cap < 1 or cap > 2147483647 or cap ~= math.floor(cap)
        or not window or window < 1 or window > 2147483647
        or window ~= math.floor(window) then return {-1, 0} end
    local kind = redis.call('TYPE', key).ok
    if kind ~= 'none' and kind ~= 'string' then return {-1, 0} end
    local raw = redis.call('GET', key)
    local count, ttl = 0, -2
    if raw then
        if not string.match(raw, '^%d+$') or #raw > 10 then return {-1, 0} end
        count = tonumber(raw)
        ttl = redis.call('PTTL', key)
        if count > 2147483647 or raw ~= tostring(count) or ttl < 0 then return {-1, 0} end
    end
    counts[i], ttls[i], windows[i] = count, ttl, window
    if count >= cap then retry = math.max(retry, ttl, 1) end
end
if retry > 0 then return {0, retry} end
for i, key in ipairs(KEYS) do
    if ttls[i] == -2 then
        redis.call('SET', key, 1, 'PX', windows[i])
    else
        redis.call('INCR', key)
    end
end
return {1, 0}
"""


class RedisApiRateLimiter:
    def __init__(self, redis: Redis[str] | None) -> None:
        self.redis = redis

    async def admit(self, user_id: int, budgets: tuple[Budget, ...]) -> Admission:
        if self.redis is None or not 1 <= len(budgets) <= 2 or user_id < 1:
            raise RateLimitUnavailableError
        names = {"read", "write", "add", "import", "export"}
        if len({budget.name for budget in budgets}) != len(budgets):
            raise RateLimitUnavailableError
        keys: list[str] = []
        args: list[int] = []
        for budget in budgets:
            if (
                budget.name not in names
                or not 1 <= budget.maximum <= 2_147_483_647
                or not 1 <= budget.seconds * 1000 <= 2_147_483_647
            ):
                raise RateLimitUnavailableError
            keys.append(f"webapp:rate:v1:{user_id}:{budget.name}")
            args.extend((budget.maximum, budget.seconds * 1000))
        # EVAL avoids a local script cache/retry path and never replays ambiguous writes.
        result = await self.redis.eval(SCRIPT, len(keys), *keys, *args)  # type: ignore[no-untyped-call]  # redis-py eval lacks annotations; validate its unknown wire result below.
        if (
            not isinstance(result, list)
            or len(result) != 2
            or any(not isinstance(value, int) or isinstance(value, bool) for value in result)
        ):
            raise RateLimitUnavailableError
        admitted, remaining_ms = result
        if admitted == 1 and remaining_ms == 0:
            return Admission()
        if admitted == 0 and 0 < remaining_ms <= 2_147_483_647:
            return Admission((remaining_ms + 999) // 1000)
        raise RateLimitUnavailableError
