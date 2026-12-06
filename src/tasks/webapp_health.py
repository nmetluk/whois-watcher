"""Public entrypoint/assets/API smoke check with deduplicated admin alerts."""

from typing import Any

from src.config.limits import get_limits
from src.config.settings import get_settings
from src.services.alerts import AlertService
from src.services.webapp_health import check_webapp


async def webapp_health_check(ctx: dict[str, Any]) -> None:
    settings = get_settings()
    if not settings.webapp_health_enabled:
        return
    limits = get_limits()
    failure = await check_webapp(settings.webapp_url, limits)
    if failure is None:
        return
    bot = ctx.get("bot")
    redis = ctx.get("sync_redis") or ctx.get("redis")
    if bot is None or redis is None:
        return
    alerter = AlertService(bot=bot, redis=redis, settings=settings, limits=limits)
    await alerter.send_critical("WebApp smoke check failed", f"Failed stage: {failure}")
