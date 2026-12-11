"""Ordinary owned loopback HTTP smoke, separate from actual native Nginx proof."""

import json
import shutil
import threading
import time
from contextlib import contextmanager, suppress
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.smoke import Smoke
from scripts.release_lib.state import Store
from tests.release_helpers import bundle
from tests.unit.test_release_portable import target


@contextmanager
def endpoint(artifact):
    seen = []
    mode = {"closed": True, "asset_fallback": False, "api_no_store": True}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def respond(self):
            seen.append((self.command, self.path))
            if self.path == "/controlled-stall":
                time.sleep(0.2)
            headers = {}
            if mode["closed"]:
                status, body = 503, b"maintenance"
                headers["Retry-After"] = "5"
            elif self.path == "/app/":
                status, body = 200, (artifact.root / "frontend/index.html").read_bytes()
                headers.update(
                    {
                        "Content-Type": "text/html",
                        "Cache-Control": "no-cache",
                        "Content-Security-Policy": "default-src 'self'",
                    }
                )
            elif self.path == "/app/assets/app.js":
                status, body = 200, (artifact.root / "frontend/assets/app.js").read_bytes()
                headers["Content-Type"] = "application/javascript"
            elif self.path == "/api/webapp/portfolio":
                status, body = 401, b'{"error":"unauthorized","reason":"init_data is empty"}'
                headers["Content-Type"] = "application/json"
                if mode["api_no_store"]:
                    headers["Cache-Control"] = "no-store"
            else:
                status, body = (
                    (200, b"wrong SPA fallback") if mode["asset_fallback"] else (404, b"missing")
                )
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            for key, value in headers.items():
                self.send_header(key, value)
            self.end_headers()
            if self.command != "HEAD":
                with suppress(BrokenPipeError):
                    self.wfile.write(body)

    for method in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"):
        setattr(Handler, "do_" + method, Handler.respond)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", mode, seen
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        assert not thread.is_alive()


def test_real_loopback_all_ingress_methods_pair_bytes_and_persisted_budget(tmp_path):
    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    profile = replace(target(tmp_path), webhook_path="/owned-custom-webhook")
    shutil.copytree(artifact.root / "frontend", profile.static)
    with endpoint(artifact) as (url, mode, seen):
        smoke = Smoke(replace(profile, public_url=url, private_url=url), artifact, store, "a" * 32)
        smoke.maintenance()
        assert seen == [
            *(
                (method, "/api/webapp/portfolio")
                for method in ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE")
            ),
            ("POST", "/api/webapp/import"),
            ("GET", "/api/webapp/export"),
            ("HEAD", "/api/webapp/export"),
            ("POST", "/owned-custom-webhook"),
        ]
        mode["closed"] = False
        smoke.assets()
        smoke.opened()
        opened = json.loads((store.runs / ("a" * 32 + "-open.json")).read_bytes())
        assert opened == {
            "release": artifact.manifest.release,
            "index": artifact.manifest.payload.index,
            "auth": 401,
        }
        assert len(seen) == 14
        smoke.request(url, "/missing")
        smoke.request(url, "/missing", "HEAD")
        with pytest.raises(ReleaseError, match="smoke_budget"):
            smoke.request(url, "/must-not-arrive")
        assert len(seen) == 16 and json.loads(smoke.path.read_bytes())["count"] == 16


def test_real_401_json_without_no_store_cannot_create_open_proof(tmp_path):
    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    with endpoint(artifact) as (url, mode, seen):
        mode["closed"] = False
        profile = replace(target(tmp_path), public_url=url, private_url=url)
        positive = Smoke(profile, artifact, store, "d" * 32)
        positive.opened()  # Same real401 JSON with no-store is a valid independent control.
        assert (store.runs / ("d" * 32 + "-open.json")).exists()
        mode["api_no_store"] = False  # ONLY this header differs, no unrelated mismatch.
        negative = Smoke(profile, artifact, store, "e" * 32)
        with pytest.raises(ReleaseError, match="public_auth"):
            negative.opened()
        assert not (store.runs / ("e" * 32 + "-open.json")).exists()
        assert seen[-1] == ("GET", "/api/webapp/portfolio")
        assert json.loads(negative.path.read_bytes())["count"] == 3


def test_real_loopback_spa_asset_fallback_never_creates_open_proof(tmp_path):
    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    with endpoint(artifact) as (url, mode, _):
        mode.update(closed=False, asset_fallback=True)
        smoke = Smoke(
            replace(target(tmp_path), public_url=url, private_url=url), artifact, store, "b" * 32
        )
        with pytest.raises(ReleaseError, match="asset_spa_fallback"):
            smoke.opened()
        assert not (store.runs / ("b" * 32 + "-open.json")).exists()


def test_real_stalled_http_consumes_slot_without_success_or_replay(tmp_path):
    artifact = bundle(tmp_path)
    store = Store(tmp_path / "private")
    with endpoint(artifact) as (url, _, seen):
        smoke = Smoke(
            replace(target(tmp_path), public_url=url, private_url=url), artifact, store, "c" * 32
        )
        with pytest.raises(ReleaseError, match="smoke_timeout"):
            smoke.request(url, "/controlled-stall", timeout=0.05)
        assert seen == [("GET", "/controlled-stall")]
        assert json.loads(smoke.path.read_bytes())["count"] == 1
        assert not (store.runs / ("c" * 32 + "-open.json")).exists()
