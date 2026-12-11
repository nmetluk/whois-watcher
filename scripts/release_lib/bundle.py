"""Sealed bytes and OCI graph validation; never extract a container rootfs on host."""

from __future__ import annotations

import ast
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


def tree(root: Path) -> tuple[File, ...]:
    files = []
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "unsafe_file")
        if path.is_file():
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
    return tuple(files)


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
class OCI:
    manifest: str
    config: str
    platform: str
    unpacked: int


def inspect_oci(path: Path, platform: str, payload: str, source: str) -> OCI:
    require(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= 16 * 1024**3,
        "oci_archive",
    )
    with tarfile.open(path, mode="r:*") as archive:
        members = {}
        total = 0
        for member in archive:
            name = relative(member.name.rstrip("/"))
            require(
                not member.issym() and not member.islnk() and (member.isfile() or member.isdir()),
                "oci_member",
            )
            if member.isdir():
                continue
            require(name not in members and 0 <= member.size <= 16 * 1024**3, "oci_member")
            members[name] = member
            total += member.size
            require(total <= 16 * 1024**3, "oci_cap")
            if name.startswith("blobs/sha256/"):
                value = archive.extractfile(member)
                require(value is not None, "oci_blob")
                with value:
                    require(
                        stream_hash(value) == "sha256:" + name.removeprefix("blobs/sha256/"),
                        "oci_digest",
                    )
            else:
                require(name in ("index.json", "oci-layout"), "oci_member")

        def read(name: str) -> dict[str, object]:
            require(name in members and members[name].size <= MAX_JSON, "oci_descriptor")
            value = archive.extractfile(members[name])
            require(value is not None, "oci_blob")
            with value:
                return _object(value.read(MAX_JSON + 1))

        def descriptor(value: object) -> tuple[str, dict[str, object]]:
            require(isinstance(value, dict), "oci_descriptor")
            identity = value.get("digest")
            size = value.get("size")
            require(
                isinstance(identity, str)
                and identity.startswith("sha256:")
                and len(identity) == 71
                and (isinstance(size, int) and not isinstance(size, bool)),
                "oci_descriptor",
            )
            name = "blobs/sha256/" + identity[7:]
            require(name in members and members[name].size == size, "oci_descriptor")
            return identity, read(name)

        require(read("oci-layout").get("imageLayoutVersion") == "1.0.0", "oci_layout")
        index = read("index.json")
        entries = index.get("manifests")
        require(isinstance(entries, list) and 0 < len(entries) <= 8, "oci_index")
        candidates = []
        for entry in entries:
            identity, content = descriptor(entry)
            if content.get("mediaType") in (
                "application/vnd.oci.image.index.v1+json",
                "application/vnd.docker.distribution.manifest.list.v2+json",
            ):
                inner = content.get("manifests")
                require(isinstance(inner, list), "oci_index")
                for item in inner:
                    candidates.append(descriptor(item))
            else:
                candidates.append((identity, content))
        matches = []
        for identity, content in candidates:
            config_id, config = descriptor(content.get("config"))
            actual = str(config.get("os")) + "/" + str(config.get("architecture"))
            if actual != platform:
                continue
            settings = config.get("config")
            require(isinstance(settings, dict), "oci_config")
            labels = settings.get("Labels")
            require(
                isinstance(labels, dict)
                and labels.get("org.opencontainers.image.revision") == source
                and labels.get("ww.release.payload") == payload,
                "oci_identity",
            )
            layers = content.get("layers")
            require(isinstance(layers, list), "oci_layers")
            unpacked = 0
            for layer in layers:
                require(
                    isinstance(layer, dict)
                    and isinstance(layer.get("digest"), str)
                    and (
                        isinstance(layer.get("size"), int)
                        and not isinstance(layer.get("size"), bool)
                    ),
                    "oci_layer",
                )
                name = "blobs/sha256/" + layer["digest"][7:]
                require(name in members and members[name].size == layer["size"], "oci_layer")
                # Bounds on declared uncompressed tar members; no rootfs extraction.
                value = archive.extractfile(members[name])
                require(value is not None, "oci_layer")
                with value, tarfile.open(fileobj=value, mode="r|*") as layer_tar:
                    for member in layer_tar:
                        unpacked += member.size
                        require(unpacked <= 32 * 1024**3, "oci_expansion")
            matches.append(OCI(identity, config_id, actual, unpacked))
        require(len(matches) == 1, "oci_platform")
        return matches[0]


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
        require(
            (root / "payload.json").read_bytes() == canonical(manifest.payload.data()),
            "payload_bytes",
        )
        require(
            file_hash(root / "backend.oci.tar") == manifest.archive
            and (root / "backend.oci.tar").stat().st_size == manifest.archive_size,
            "archive_binding",
        )
        require(
            file_hash(root / "provenance/build.json") == manifest.provenance, "provenance_binding"
        )
        provenance = _object((root / "provenance/build.json").read_bytes())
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
        expected = {"manifest.json", "payload.json", "backend.oci.tar", "provenance/build.json"}
        expected |= {"frontend/" + f.path for f in manifest.payload.files}
        actual = set()
        for file in root.rglob("*"):
            require(not file.is_symlink(), "unsafe_bundle")
            if file.is_file():
                actual.add(file.relative_to(root).as_posix())
        require(actual == expected, "bundle_members")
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
        return cls(root, manifest, oci)

    def stage(self, destination: Path) -> None:
        require(not destination.exists(), "stage_exists")
        shutil.copytree(self.root, destination, symlinks=False)
        Bundle.open(destination)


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
