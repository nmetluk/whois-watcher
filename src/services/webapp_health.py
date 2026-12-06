"""Bounded public WebApp smoke check; never uses real Telegram credentials."""

from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import aiohttp

from src.config.limits import Limits


class _Entry(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.root = False
        self.scripts: list[str] = []
        self.styles: list[str] = []

    def handle_starttag(self, tag: str, attributes: list[tuple[str, str | None]]) -> None:
        attrs = dict(attributes)
        self.root |= tag == "div" and attrs.get("id") == "root"
        if tag == "script" and attrs.get("type") == "module" and attrs.get("src"):
            self.scripts.append(str(attrs["src"]))
        if tag == "link" and attrs.get("rel") == "stylesheet" and attrs.get("href"):
            self.styles.append(str(attrs["href"]))


async def check_webapp(url: str, limits: Limits) -> str | None:
    """Return a stable failure stage (without URLs/response data), or None."""
    stage = "entrypoint"
    timeout = aiohttp.ClientTimeout(total=limits.webapp_health_timeout_seconds)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as client:
            async with client.get(url, allow_redirects=False) as response:
                if response.status != 200 or response.content_type != "text/html":
                    return stage
                body = bytearray()
                async for chunk in response.content.iter_chunked(8192):
                    body.extend(chunk)
                    if len(body) > limits.webapp_health_max_html_bytes:
                        return stage
            entry = _Entry()
            entry.feed(body.decode("utf-8"))
            if not entry.root or not entry.scripts or not entry.styles:
                return stage
            assets = [(src, "script") for src in entry.scripts] + [
                (src, "stylesheet") for src in entry.styles
            ]
            if len(assets) > limits.webapp_health_max_assets:
                return stage
            for source, stage in assets:
                asset = urljoin(url, source)
                parsed = urlsplit(asset)
                if parsed.netloc != urlsplit(url).netloc or parsed.scheme != urlsplit(url).scheme:
                    return stage
                async with client.get(asset, allow_redirects=False) as response:
                    allowed = (
                        {"application/javascript", "text/javascript"}
                        if stage == "script"
                        else {"text/css"}
                    )
                    if response.status != 200 or response.content_type not in allowed:
                        return stage
                    if not await response.content.read(1):
                        return stage
            stage = "api_auth"
            api = urljoin(url, "/api/webapp/domains")
            async with client.get(api, allow_redirects=False) as response:
                if response.status != 401 or response.content_type != "application/json":
                    return stage
    except (aiohttp.ClientError, TimeoutError, UnicodeError, ValueError):
        return stage
    return None
