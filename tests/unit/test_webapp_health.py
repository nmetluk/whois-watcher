"""Exercise real HTTP status/MIME/HTML handling without external requests."""

from unittest.mock import create_autospec, patch

import pytest
from aiogram import Bot
from aiohttp import web
from aiohttp.test_utils import TestServer
from redis.asyncio import Redis

from src.config.limits import Limits
from src.config.settings import Settings
from src.services.alerts import AlertService
from src.services.webapp_health import check_webapp
from src.tasks.webapp_health import webapp_health_check


@pytest.mark.parametrize(
    "mode,expected",
    [
        ("healthy", None),
        ("js_missing", "script"),
        ("js_html", "script"),
        ("css_missing", "stylesheet"),
        ("no_root", "entrypoint"),
        ("redirect", "entrypoint"),
        ("external_script", "script"),
        ("api_public", "api_auth"),
        ("api_html", "api_auth"),
        ("oversized", "entrypoint"),
    ],
)
async def test_public_webapp_smoke(mode, expected):
    requests = []

    async def handler(request):
        requests.append(request.path)
        if request.path == "/app/":
            if mode == "redirect":
                raise web.HTTPFound("https://example.com/")
            if mode == "oversized":
                return web.Response(text="x" * 2048, content_type="text/html")
            script = (
                "https://example.com/remote.js"
                if mode == "external_script"
                else "/app/assets/app.js"
            )
            root = "" if mode == "no_root" else '<div id="root"></div>'
            return web.Response(
                text=root
                + f'<script type="module" src="{script}"></script><link rel="stylesheet" href="/app/assets/app.css">',
                content_type="text/html",
            )
        if request.path.endswith(".js"):
            if mode == "js_html":
                return web.Response(text="<html>SPA fallback</html>", content_type="text/html")
            return web.Response(
                text="void 0",
                content_type="text/javascript",
                status=404 if mode == "js_missing" else 200,
            )
        if request.path.endswith(".css"):
            return web.Response(
                text="body {}",
                content_type="text/css",
                status=404 if mode == "css_missing" else 200,
            )
        if mode == "api_html":
            return web.Response(text="oops", status=401, content_type="text/html")
        return web.json_response(
            {"error": "unauthorized"}, status=200 if mode == "api_public" else 401
        )

    app = web.Application()
    app.router.add_get("/{tail:.*}", handler)
    async with TestServer(app) as server:
        result = await check_webapp(
            str(server.make_url("/app/")), Limits(webapp_health_max_html_bytes=1024)
        )
    assert result == expected
    assert all(path.startswith(("/app/", "/api/webapp/")) for path in requests)


@pytest.mark.parametrize("enabled,failure", [(False, "script"), (True, None), (True, "script")])
async def test_cron_is_opt_in_and_uses_existing_deduplicated_alerts(enabled, failure):
    settings = Settings(webapp_health_enabled=enabled)
    alerter = create_autospec(AlertService, instance=True)
    with (
        patch("src.tasks.webapp_health.get_settings", autospec=True, return_value=settings),
        patch("src.tasks.webapp_health.check_webapp", autospec=True, return_value=failure) as probe,
        patch("src.tasks.webapp_health.AlertService", autospec=True, return_value=alerter),
    ):
        await webapp_health_check(
            {
                "bot": create_autospec(Bot, instance=True),
                "sync_redis": create_autospec(Redis, instance=True),
            }
        )
    if enabled:
        probe.assert_awaited_once()
    else:
        probe.assert_not_awaited()
    if enabled and failure:
        alerter.send_critical.assert_awaited_once_with(
            "WebApp smoke check failed", "Failed stage: script"
        )
    else:
        alerter.send_critical.assert_not_awaited()
