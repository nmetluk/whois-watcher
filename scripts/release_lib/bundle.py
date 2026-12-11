"""Sealed bytes and OCI graph validation; never extract a container rootfs on host."""

from __future__ import annotations

import ast
import gzip
import hashlib
import json
import os
import shutil
import tarfile
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from scripts.release_lib.contracts import (
    MAX_JSON,
    File,
    Manifest,
    canonical,
    digest,
    relative,
    require,
    unique,
)

BUNDLE_JSON_CAP = MAX_JSON


def stream_hash(source: BinaryIO) -> str:
    value = hashlib.sha256()
    while chunk := source.read(1024 * 1024):
        value.update(chunk)
    return "sha256:" + value.hexdigest()


def file_hash(path: Path) -> str:
    before = path.lstat()
    require(path.is_file() and not path.is_symlink(), "unsafe_file")
    with path.open("rb") as source:
        value = stream_hash(source)
        after = os.fstat(source.fileno())
    require(
        (before.st_ino, before.st_dev, before.st_size, before.st_mtime_ns)
        == (after.st_ino, after.st_dev, after.st_size, after.st_mtime_ns)
        and after.st_size == path.stat().st_size,
        "file_changed",
    )
    return value


def small_file(path: Path) -> bytes:
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= BUNDLE_JSON_CAP,
        "bundle_json_cap",
    )
    with path.open("rb") as source:
        value = source.read(BUNDLE_JSON_CAP + 1)
    require(len(value) <= BUNDLE_JSON_CAP, "bundle_json_cap")
    return value


def tree(root: Path) -> tuple[File, ...]:
    files = []
    total = 0
    for count, path in enumerate(root.rglob("*"), 1):
        require(count <= 16384, "static_cap")
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "unsafe_file")
        if path.is_file():
            total += path.stat().st_size
            require(len(files) < 8192 and total <= 1024**3, "static_cap")
            name = relative(path.relative_to(root).as_posix())
            suffix = path.suffix.lower()
            mime = {
                ".html": "html",
                ".js": "javascript",
                ".css": "css",
                ".woff": "font",
                ".woff2": "font",
                ".ttf": "font",
            }.get(suffix, "binary")
            files.append(
                File.read(
                    {
                        "path": name,
                        "size": path.stat().st_size,
                        "sha256": file_hash(path),
                        "mime": mime,
                    }
                )
            )
    require(len(files) <= 8192 and sum(f.size for f in files) <= 1024**3, "static_cap")
    return tuple(sorted(files, key=lambda value: value.path))


def schema_history(root: Path) -> dict[str, str]:
    """Literal revision headers, not importing/executing migration modules."""
    nodes: dict[str, tuple[str | None, Path]] = {}
    shared = [root / "alembic.ini", root / "migrations/env.py", root / "migrations/script.py.mako"]
    for path in sorted((root / "migrations/versions").glob("*.py")):
        values = {}
        for statement in ast.parse(path.read_text()).body:
            if isinstance(statement, ast.Assign):
                for target in statement.targets:
                    if isinstance(target, ast.Name) and target.id in ("revision", "down_revision"):
                        values[target.id] = ast.literal_eval(statement.value)
            elif (
                isinstance(statement, ast.AnnAssign)
                and isinstance(statement.target, ast.Name)
                and statement.target.id in ("revision", "down_revision")
            ):
                values[statement.target.id] = ast.literal_eval(statement.value)
        if "revision" not in values:
            continue
        revision, parent = values["revision"], values["down_revision"]
        require(
            isinstance(revision, str)
            and (parent is None or isinstance(parent, str))
            and revision not in nodes,
            "migration_graph",
        )
        nodes[revision] = (parent, path)
    heads = set(nodes) - {v[0] for v in nodes.values()}
    require(len(heads) == 1, "migration_heads")
    result = {}
    for head in nodes:
        paths = list(shared)
        seen = set()
        cursor = head
        while cursor is not None:
            require(cursor in nodes and cursor not in seen, "migration_graph")
            seen.add(cursor)
            parent, path = nodes[cursor]
            paths.append(path)
            cursor = parent
        result[head] = digest(
            canonical({p.relative_to(root).as_posix(): file_hash(p) for p in sorted(paths)})
        )
    result["head"] = next(iter(heads))
    return result


def _object(raw: bytes) -> dict[str, object]:
    require(len(raw) <= MAX_JSON, "oci_json_cap")
    value = json.loads(raw, object_pairs_hook=unique)
    require(isinstance(value, dict), "oci_object")
    return value


@dataclass(frozen=True)
class Blob:
    name: str
    size: int
    sha256: str


@dataclass(frozen=True)
class OCI:
    manifest: str
    config: str
    platform: str
    unpacked: int
    manifest_bytes: bytes = b""
    config_bytes: bytes = b""
    blobs: tuple[Blob, ...] = ()


class Slice:
    def __init__(self, source: BinaryIO, size: int) -> None:
        self.source, self.remaining = source, size

    def read(self, size: int = -1) -> bytes:
        size = min(self.remaining, size) if size >= 0 else self.remaining
        data = self.source.read(size)
        self.remaining -= len(data)
        return data


class Expanded:
    def __init__(self, source, remaining: int) -> None:
        self.source, self.remaining = source, remaining
        self.total = 0
        self.hash = hashlib.sha256()

    def read(self, size: int) -> bytes:
        require(size >= 0 and size <= MAX_JSON, "layer_metadata_cap")
        data = self.source.read(min(size, self.remaining + 1))
        self.remaining -= len(data)
        self.total += len(data)
        require(self.remaining >= 0, "oci_expansion")
        self.hash.update(data)
        return data


class LayerInfo(tarfile.TarInfo):
    # CPython3.11/3.12 TarInfo hooks bound extended metadata before tarfile
    # allocates a complete PAX/long-name body. No extraction API is called.
    def _proc_pax(self, archive):
        require(self.size <= MAX_JSON, "layer_metadata_cap")
        return super()._proc_pax(archive)

    def _proc_gnulong(self, archive):
        require(self.size <= MAX_JSON, "layer_metadata_cap")
        return super()._proc_gnulong(archive)


def inspect_oci(path: Path, platform: str, payload: str, source: str) -> OCI:
    from scripts.release_lib.archive import scan
    from scripts.release_lib.contracts import ADAPTER, hash_value

    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 16 * 1024**3,
        "oci_archive",
    )
    with path.open("rb") as file:
        before = os.fstat(file.fileno())
        members, metadata, _, _ = scan(
            file, visitor=lambda name, size: name in ("index.json", "oci-layout")
        )
        require(
            _object(metadata.get("oci-layout", b"{}")).get("imageLayoutVersion") == "1.0.0",
            "oci_layout",
        )
        index = _object(metadata.get("index.json", b"{}"))
        require(
            index.get("schemaVersion") == 2
            and index.get("mediaType") in (None, "application/vnd.oci.image.index.v1+json"),
            "oci_index",
        )
        entries = index.get("manifests")
        require(isinstance(entries, list) and len(entries) == 1, "oci_direct_manifest")
        expected = {"index.json", "oci-layout"}

        def descriptor(value: object, media: tuple[str, ...]) -> tuple[str, str, int]:
            require(isinstance(value, dict), "oci_descriptor")
            identity, size = value.get("digest"), value.get("size")
            require(
                isinstance(identity, str)
                and isinstance(size, int)
                and not isinstance(size, bool)
                and value.get("mediaType") in media,
                "oci_descriptor",
            )
            hash_value(identity)
            name = "blobs/sha256/" + identity[7:]
            require(
                name in members and members[name].size == size and members[name].sha256 == identity,
                "oci_digest",
            )
            expected.add(name)
            return identity, name, size

        def read(name: str) -> bytes:
            member = members[name]
            require(member.size <= MAX_JSON, "oci_descriptor")
            file.seek(member.offset)
            raw = file.read(member.size)
            require(len(raw) == member.size, "oci_truncated")
            return raw

        manifest_id, manifest_name, _ = descriptor(
            entries[0], ("application/vnd.oci.image.manifest.v1+json",)
        )
        manifest_bytes = read(manifest_name)
        manifest = _object(manifest_bytes)
        require(
            manifest.get("schemaVersion") == 2
            and manifest.get("mediaType") == "application/vnd.oci.image.manifest.v1+json",
            "oci_manifest",
        )
        config_id, config_name, _ = descriptor(
            manifest.get("config"), ("application/vnd.oci.image.config.v1+json",)
        )
        config_bytes = read(config_name)
        config = _object(config_bytes)
        require(
            str(config.get("os")) + "/" + str(config.get("architecture")) == platform,
            "oci_platform",
        )
        settings = config.get("config")
        require(isinstance(settings, dict), "oci_config")
        labels = settings.get("Labels")
        require(
            isinstance(labels, dict)
            and labels.get("org.opencontainers.image.revision") == source
            and labels.get("ww.release.payload") == payload
            and labels.get("ww.release.runtime-adapter") == ADAPTER,
            "oci_identity",
        )
        layers = manifest.get("layers")
        rootfs = config.get("rootfs")
        require(
            isinstance(layers, list)
            and isinstance(rootfs, dict)
            and rootfs.get("type") == "layers",
            "oci_layers",
        )
        differences = rootfs.get("diff_ids")
        require(isinstance(differences, list) and len(differences) == len(layers), "oci_diffids")
        expanded = declared = 0
        for layer, difference in zip(layers, differences, strict=True):
            _, name, size = descriptor(
                layer,
                (
                    "application/vnd.oci.image.layer.v1.tar+gzip",
                    "application/vnd.oci.image.layer.v1.tar",
                ),
            )
            file.seek(members[name].offset)
            raw = Slice(file, size)
            compressed = layer["mediaType"].endswith("+gzip")
            uncompressed = gzip.GzipFile(fileobj=raw) if compressed else raw
            view = Expanded(uncompressed, 32 * 1024**3 - expanded)
            with tarfile.open(fileobj=view, mode="r|", tarinfo=LayerInfo) as archive:
                for number, item in enumerate(archive):
                    declared += item.size
                    require(
                        number < 1_000_000
                        and item.size >= 0
                        and declared <= 32 * 1024**3
                        and not item.issparse(),
                        "oci_expansion",
                    )
            while view.read(1024 * 1024):
                pass
            if compressed:
                uncompressed.close()
            expanded += view.total
            require(
                isinstance(difference, str) and "sha256:" + view.hash.hexdigest() == difference,
                "oci_diffids",
            )
            require(raw.remaining == 0, "oci_layer_trailing")
        require(set(members) == expected, "oci_unreferenced_blob")
        after = os.fstat(file.fileno())
        require(
            (before.st_ino, before.st_dev, before.st_size, before.st_mtime_ns)
            == (after.st_ino, after.st_dev, after.st_size, after.st_mtime_ns),
            "file_changed",
        )
        blobs = tuple(
            Blob(name, item.size, item.sha256)
            for name, item in sorted(members.items())
            if name.startswith("blobs/sha256/")
        )
        return OCI(
            manifest_id,
            config_id,
            platform,
            max(expanded, declared),
            manifest_bytes,
            config_bytes,
            blobs,
        )


@dataclass(frozen=True)
class Bundle:
    root: Path
    manifest: Manifest
    oci: OCI

    @classmethod
    def open(cls, root: Path) -> Bundle:
        from scripts.release_lib.contracts import load_json

        require(not root.is_symlink(), "unsafe_bundle")
        manifest = Manifest.read(load_json(root / "manifest.json"))
        expected = {"manifest.json", "payload.json", "backend.oci.tar", "provenance/build.json"}
        expected |= {"frontend/" + f.path for f in manifest.payload.files}
        actual, cases = set(), set()
        for count, file in enumerate(root.rglob("*"), 1):
            require(count <= 16384, "bundle_member_cap")
            require(not file.is_symlink() and (file.is_dir() or file.is_file()), "unsafe_bundle")
            name = relative(file.relative_to(root).as_posix())
            require(name.casefold() not in cases, "bundle_case_collision")
            cases.add(name.casefold())
            if file.is_file():
                actual.add(name)
        require(actual == expected, "bundle_members")
        require(
            small_file(root / "payload.json") == canonical(manifest.payload.data()),
            "payload_bytes",
        )
        require(
            (root / "backend.oci.tar").stat().st_size == manifest.archive_size
            and file_hash(root / "backend.oci.tar") == manifest.archive,
            "archive_binding",
        )
        provenance_bytes = small_file(root / "provenance/build.json")
        require(digest(provenance_bytes) == manifest.provenance, "provenance_binding")
        provenance = _object(provenance_bytes)
        require(
            canonical(provenance)
            == canonical(
                {
                    "toolchain": manifest.toolchain.data(),
                    "source": manifest.payload.source,
                    "payload": manifest.payload.identity,
                }
            ),
            "provenance_fields",
        )
        require(tree(root / "frontend") == manifest.payload.files, "frontend_binding")
        oci = inspect_oci(
            root / "backend.oci.tar",
            manifest.toolchain.platform,
            manifest.payload.identity,
            manifest.payload.source,
        )
        require(
            (oci.manifest, oci.config, oci.unpacked)
            == (manifest.oci_manifest, manifest.image_config, manifest.unpacked_size),
            "image_binding",
        )
        require(len(oci.manifest_bytes) == manifest.oci_manifest_size, "oci_manifest_size")
        return cls(root, manifest, oci)

    def stage(self, destination: Path) -> None:
        require(not destination.exists(), "stage_exists")
        shutil.copytree(self.root, destination, symlinks=False)
        Bundle.open(destination)
        # STAGED must survive a host restart, not merely be visible in page cache.
        directories = []
        for directory, _, filenames in os.walk(destination):
            directories.append(Path(directory))
            for filename in filenames:
                with (Path(directory) / filename).open("rb") as source:
                    os.fsync(source.fileno())
        for directory in reversed(directories):
            fd = os.open(directory, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


@dataclass(frozen=True)
class Preview:
    """Sealed manifest for readonly plan/pre-backup gates; not artifact validation."""

    root: Path
    manifest: Manifest

    @property
    def oci(self) -> OCI:
        return OCI(
            self.manifest.oci_manifest,
            self.manifest.image_config,
            self.manifest.toolchain.platform,
            self.manifest.unpacked_size,
        )
