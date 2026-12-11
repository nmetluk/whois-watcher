"""Sixteen-request loopback Nginx budget across the whole cutover, no replay."""

from __future__ import annotations

import http.client
import json
import signal
import socket
import threading
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from scripts.release_lib.bundle import Bundle, file_hash
from scripts.release_lib.contracts import ReleaseError, digest, require
from scripts.release_lib.profile import Target
from scripts.release_lib.state import Store, atomic


@contextmanager
def request_deadline(seconds: float):
    # Native agent/sandbox entry only; never wraps product async I/O or Windows control.
    require(threading.current_thread() is threading.main_thread(), "smoke_thread")
    require(0 < seconds <= 5, "smoke_deadline")
    require(signal.getitimer(signal.ITIMER_REAL)[0] == 0, "smoke_existing_timer")

    def expired(signum: int, frame: object) -> None:
        raise ReleaseError("smoke_timeout")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class References(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: list[str] = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and value and value.startswith("/app/assets/"):
                self.paths.append(value.removeprefix("/app/"))


class Smoke:
    def __init__(self, target: Target, bundle: Bundle, store: Store, run: str) -> None:
        self.target, self.bundle, self.store, self.run = target, bundle, store, run
        self.path = store.runs / (run + "-http.json")

    def request(
        self, base: str, path: str, method: str = "GET", timeout: float = 5
    ) -> tuple[int, dict[str, str], bytes]:
        with request_deadline(timeout):
            return self._request(base, path, method)

    def _request(self, base: str, path: str, method: str) -> tuple[int, dict[str, str], bytes]:
        value = (
            json.loads(self.path.read_bytes()) if self.path.exists() else {"count": 0, "bytes": 0}
        )
        require(value["count"] < 16 and value["bytes"] < 16 * 1024**2, "smoke_budget")
        value["count"] += 1
        atomic(self.path, value)  # Unknown request outcome still spends its slot.
        connection = None
        try:
            if base.startswith("unix:"):
                connection = http.client.HTTPConnection("localhost", timeout=5)
                connection.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                connection.sock.settimeout(5)
                connection.sock.connect(base[5:])
                connection.request(method, path, headers={"Host": "localhost"})
                response = connection.getresponse()
            else:
                opener = build_opener(NoRedirect(), ProxyHandler({}))
                try:
                    response = opener.open(
                        Request(base.rstrip("/") + path, method=method), timeout=5
                    )
                except HTTPError as exc:
                    response = exc
            with response:
                data = response.read(16 * 1024**2 - value["bytes"] + 1)
                value["bytes"] += len(data)
                atomic(self.path, value)
                require(value["bytes"] <= 16 * 1024**2, "smoke_budget")
                result = response.status, {k.lower(): v for k, v in response.headers.items()}, data
            return result

        finally:
            if connection is not None:
                connection.close()

    def maintenance(self) -> None:
        checks = [
            ("/api/webapp/portfolio", m) for m in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE")
        ]
        checks += [
            ("/api/webapp/import", "POST"),
            ("/api/webapp/export", "GET"),
            ("/api/webapp/export", "HEAD"),
            (self.target.webhook_path, "POST"),
        ]
        for path, method in checks:
            status, headers, _ = self.request(self.target.public_url, path, method)
            require(
                status == 503
                and headers.get("retry-after", "").isdigit()
                and int(headers["retry-after"]) > 0,
                "ingress_not_closed",
            )
        atomic(
            self.store.runs / (self.run + "-gate.json"),
            {"closed": True, "checks": len(checks), "release": self.bundle.manifest.release},
        )

    def assets(self) -> None:
        root = self.bundle.root / "frontend"
        index = (root / "index.html").read_bytes()
        require(
            file_hash(Path(self.target.static) / "index.html")
            == self.bundle.manifest.payload.index,
            "index_pair",
        )
        refs = References()
        refs.feed(index.decode("utf-8"))
        paths = list(dict.fromkeys(refs.paths))
        font = next((f.path for f in self.bundle.manifest.payload.files if f.mime == "font"), None)
        if font is not None and font not in paths:
            paths.append(font)
        require(0 < len(paths) <= 3, "smoke_asset_budget")
        files = {f.path: f for f in self.bundle.manifest.payload.files}
        for path in paths:
            require(path in files, "asset_reference")
            file = files[path]
            status, headers, data = self.request(self.target.private_url, "/app/" + path)
            require(status == 200 and digest(data) == file.sha256, "asset_bytes")
            content = headers.get("content-type", "").split(";", 1)[0]
            expected = {
                "javascript": ("application/javascript", "text/javascript"),
                "css": ("text/css",),
                "font": ("font/woff2", "font/woff", "font/ttf", "application/font-woff"),
            }
            require(content in expected.get(file.mime, ()), "asset_mime")

    def opened(self) -> None:
        status, headers, data = self.request(self.target.public_url, "/app/")
        require(
            status == 200
            and digest(data) == self.bundle.manifest.payload.index
            and "text/html" in headers.get("content-type", "")
            and "no-cache" in headers.get("cache-control", "")
            and bool(headers.get("content-security-policy")),
            "public_index",
        )
        status, _, _ = self.request(
            self.target.public_url, "/app/assets/ww-release-does-not-exist.js"
        )
        require(status == 404, "asset_spa_fallback")
        status, headers, data = self.request(self.target.public_url, "/api/webapp/portfolio")
        require(
            status == 401
            and "application/json" in headers.get("content-type", "")
            and "no-store" in headers.get("cache-control", "")
            and isinstance(json.loads(data), dict),
            "public_auth",
        )
        atomic(
            self.store.runs / (self.run + "-open.json"),
            {
                "release": self.bundle.manifest.release,
                "index": self.bundle.manifest.payload.index,
                "auth": status,
            },
        )
