"""Private operator inventory, never artifact-supplied commands or credentials."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from scripts.release_lib.contracts import Record, hash_value, require


@dataclass(frozen=True)
class Target(Record):
    format: int
    id: str
    state: str
    compose: str
    project: str
    static: str
    gate: str
    nginx_config: str
    nginx_container: str | None
    public_url: str
    private_url: str
    webhook_path: str
    docker_root: str
    database_service: str
    agent_source: str
    agent_hash: str
    ssh: str | None
    agent: str

    def validate(self) -> None:
        require(self.format == 1, "target_format")
        require(bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,62}", self.id)), "target_id")
        require(bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,62}", self.project)), "compose_project")
        require(
            self.nginx_container is None
            or bool(re.fullmatch(r"[a-z][a-z0-9_-]{0,100}", self.nginx_container)),
            "nginx_container",
        )
        require(self.database_service == "postgres", "database_service")
        for path in (
            self.state,
            self.compose,
            self.static,
            self.gate,
            self.nginx_config,
            self.docker_root,
            self.agent,
        ):
            require(PurePosixPath(path).is_absolute() and "\0" not in path, "target_path")
        require(
            bool(re.fullmatch(r"/[A-Za-z0-9/_.-]{1,255}", self.webhook_path))
            and ".." not in self.webhook_path.split("/"),
            "webhook_probe_path",
        )
        urls = [self.public_url]
        if self.private_url.startswith("unix:"):
            require(
                PurePosixPath(self.private_url[5:]).is_absolute() and "\0" not in self.private_url,
                "probe_loopback_only",
            )
        else:
            urls.append(self.private_url)
        for url in urls:
            value = urlsplit(url)
            require(
                value.scheme == "http"
                and value.hostname == "127.0.0.1"
                and value.username is None
                and value.password is None
                and value.port is not None
                and 0 < value.port < 65536
                and value.path in ("", "/")
                and not value.query
                and not value.fragment,
                "probe_loopback_only",
            )
        require(
            self.ssh is None or bool(re.fullmatch(r"[A-Za-z0-9_.-]+@[A-Za-z0-9_.-]+", self.ssh)),
            "ssh_target",
        )
        require(bool(re.fullmatch(r"/[A-Za-z0-9_./-]+", self.agent)), "agent_path")
        from scripts.release_lib.contracts import source_sha

        source_sha(self.agent_source)
        hash_value(self.agent_hash)
