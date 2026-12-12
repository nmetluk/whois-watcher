"""One retained-assets/atomic-entry implementation for paired and legacy helpers."""

from __future__ import annotations

import os
import shutil
import uuid
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Literal

from scripts.release_lib.bundle import file_hash
from scripts.release_lib.contracts import (
    MAX_JSON,
    File,
    Manifest,
    Record,
    digest,
    hash_value,
    relative,
    require,
)
from scripts.release_lib.state import sync_directory


class References(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.paths: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if key in ("href", "src") and value and value.startswith("/app/assets/"):
                self.paths.append(value.removeprefix("/app/"))


def validate(source: Path, files: tuple[File, ...]) -> bytes:
    inventory = {item.path: item for item in files}
    require("index.html" in inventory, "static_missing_index")
    require(inventory["index.html"].size <= MAX_JSON, "static_index_cap")
    require(not (source / "index.html").is_symlink(), "static_symlink")
    with (source / "index.html").open("rb") as incoming:
        html = incoming.read(MAX_JSON + 1)
    require(
        len(html) == inventory["index.html"].size
        and len(html) <= MAX_JSON
        and digest(html) == inventory["index.html"].sha256,
        "static_index_hash",
    )
    refs = References()
    refs.feed(html.decode("utf-8"))
    require(any(path.endswith(".js") for path in refs.paths), "static_no_javascript")
    for path in refs.paths:
        require(path in inventory, "static_missing_reference")
    return html


def publish(source: Path, destination: Path, files: tuple[File, ...], activate: bool) -> None:
    html = validate(source, files)
    require(destination.is_dir() and not destination.is_symlink(), "static_root")
    for item in files:
        if item.path == "index.html":
            continue
        incoming, target = source / item.path, destination / item.path
        require(
            not incoming.is_symlink() and file_hash(incoming) == item.sha256, "static_source_hash"
        )
        require(not target.is_symlink(), "static_symlink")
        require(
            all(
                not parent.is_symlink()
                for parent in target.parents
                if parent.is_relative_to(destination)
            ),
            "static_symlink",
        )
        # A private controller umask must not make newly published directories
        # inaccessible to the static server. Existing operator-owned directories
        # are not chmodded, and private ancestors outside destination are untouched.
        missing = []
        folder = target.parent
        while not folder.exists():
            require(folder.is_relative_to(destination), "static_root")
            missing.append(folder)
            folder = folder.parent
        for folder in reversed(missing):
            folder.mkdir()
            folder.chmod(0o755)
        parent = target.parent
        while parent.is_relative_to(destination):
            sync_directory(parent)
            if parent == destination:
                break
            parent = parent.parent
        if target.exists():
            require(file_hash(target) == item.sha256, "static_collision")
            continue
        temporary = target.parent / ("." + target.name + "-" + uuid.uuid4().hex)
        try:
            with temporary.open("xb") as output, incoming.open("rb") as inp:
                shutil.copyfileobj(inp, output)
                output.flush()
                os.fsync(output.fileno())
            require(file_hash(temporary) == item.sha256, "static_source_hash")
            temporary.chmod(0o644)
            os.replace(temporary, target)
            sync_directory(target.parent)
        finally:
            temporary.unlink(missing_ok=True)
    if activate:
        temporary = destination / (".index-" + uuid.uuid4().hex)
        try:
            with temporary.open("xb") as output:
                output.write(html)
                output.flush()
                os.fsync(output.fileno())
            temporary.chmod(0o644)
            os.replace(temporary, destination / "index.html")
            sync_directory(destination)
        finally:
            temporary.unlink(missing_ok=True)


# Final observed data is stored outside the sealed payload; no circular identity.
@dataclass(frozen=True)
class ServedAsset(Record):
    path: str
    sha256: str
    size: int
    content_type: str

    def validate(self) -> None:
        relative(self.path)
        hash_value(self.sha256)
        require(self.size >= 0 and bool(self.content_type), "asset_observation")


def paths(html: bytes, files: tuple[File, ...]) -> tuple[str, ...]:
    refs = References()
    refs.feed(html.decode("utf-8"))
    result = list(dict.fromkeys(refs.paths))
    font = next((item.path for item in files if item.mime == "font"), None)
    if font is not None and font not in result:
        result.append(font)
    require(0 < len(result) <= 3, "smoke_asset_budget")
    return tuple(result)


def mime_types(kind: str) -> tuple[str, ...]:
    return {
        "javascript": ("application/javascript", "text/javascript"),
        "css": ("text/css",),
        "font": ("font/woff2", "font/woff", "font/ttf", "application/font-woff"),
    }.get(kind, ())


@dataclass(frozen=True)
class AssetProof(Record):
    format: Literal[1]
    release: str
    index: str
    assets: tuple[ServedAsset, ...]

    def validate(self) -> None:
        hash_value(self.release)
        hash_value(self.index)
        require(
            0 < len(self.assets) <= 3
            and len({item.path for item in self.assets}) == len(self.assets),
            "asset_observation",
        )

    def matches(self, manifest: Manifest, html: bytes) -> None:
        require(
            self.release == manifest.release
            and self.index == manifest.payload.index
            and digest(html) == self.index,
            "asset_observation_binding",
        )
        require(
            tuple(item.path for item in self.assets) == paths(html, manifest.payload.files),
            "asset_observation_paths",
        )
        inventory = {item.path: item for item in manifest.payload.files}
        for item in self.assets:
            require(item.path in inventory, "asset_observation_paths")
            expected = inventory[item.path]
            require(
                item.sha256 == expected.sha256
                and item.size == expected.size
                and item.content_type in mime_types(expected.mime),
                "asset_observation_bytes",
            )
