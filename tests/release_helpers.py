"""Small structurally valid OCI artifact for contract tests, not native execution proof."""

import gzip
import io
import json
import tarfile
from dataclasses import replace
from pathlib import Path

from scripts.release_lib.bundle import Bundle, file_hash, schema_history, tree
from scripts.release_lib.contracts import (
    ADAPTER,
    Database,
    EngineObservation,
    Frontend,
    History,
    ImageProof,
    Manifest,
    Payload,
    RoleProof,
    RuntimeIdentity,
    Toolchain,
    Verification,
    canonical,
    digest,
)
from scripts.release_lib.schema import PROFILE_DIGEST

SOURCE = "a" * 40


def bundle(
    tmp_path: Path,
    compressed: bool = False,
    *,
    source: str = SOURCE,
    predecessors: tuple[str, ...] | None = None,
) -> Bundle:
    root = tmp_path / "bundle"
    (root / "frontend/assets").mkdir(parents=True)
    (root / "frontend/index.html").write_text(
        '<div id="root"></div><script type="module" src="/app/assets/app.js"></script>'
    )
    (root / "frontend/assets/app.js").write_text('"synthetic"')
    files = tree(root / "frontend")
    index = next(f.sha256 for f in files if f.path == "index.html")
    history = schema_history(Path(__file__).resolve().parents[1])
    head = history.pop("head")
    predecessors = (head,) if predecessors is None else tuple(dict.fromkeys((*predecessors, head)))
    payload = Payload(
        1,
        source,
        digest(b"uv"),
        digest(b"node"),
        head,
        history[head],
        predecessors,
        (head,),
        tuple(History(revision, history[revision]) for revision in predecessors),
        "ww-intents1-freshness1",
        files,
        (
            Frontend(
                source,
                index,
                "webapp-v1",
                "https://github.com/nmetluk/whois-watcher/actions/runs/1",
            ),
        ),
        1,
        1,
        1,
        1,
        ADAPTER,
    )
    layer = io.BytesIO()
    with tarfile.open(fileobj=layer, mode="w") as archive:
        member = tarfile.TarInfo("synthetic")
        member.size = 1
        archive.addfile(member, io.BytesIO(b"x"))
    layer_uncompressed = layer.getvalue()
    layer_bytes = gzip.compress(layer_uncompressed, mtime=0) if compressed else layer_uncompressed
    config = canonical(
        {
            "os": "linux",
            "architecture": "amd64",
            "config": {
                "Labels": {
                    "org.opencontainers.image.revision": source,
                    "ww.release.payload": payload.identity,
                    "ww.release.runtime-adapter": ADAPTER,
                }
            },
            "rootfs": {"type": "layers", "diff_ids": [digest(layer_uncompressed)]},
        }
    )
    image = canonical(
        {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {
                "digest": digest(config),
                "size": len(config),
                "mediaType": "application/vnd.oci.image.config.v1+json",
            },
            "layers": [
                {
                    "digest": digest(layer_bytes),
                    "size": len(layer_bytes),
                    "mediaType": (
                        "application/vnd.oci.image.layer.v1.tar+gzip"
                        if compressed
                        else "application/vnd.oci.image.layer.v1.tar"
                    ),
                }
            ],
        }
    )
    index_bytes = canonical(
        {
            "schemaVersion": 2,
            "manifests": [
                {
                    "digest": digest(image),
                    "size": len(image),
                    "mediaType": "application/vnd.oci.image.manifest.v1+json",
                }
            ],
        }
    )
    with tarfile.open(root / "backend.oci.tar", "w") as archive:
        for name, contents in [
            ("oci-layout", b'{"imageLayoutVersion":"1.0.0"}'),
            ("index.json", index_bytes),
            *[("blobs/sha256/" + digest(v)[7:], v) for v in (config, image, layer_bytes)],
        ]:
            member = tarfile.TarInfo(name)
            member.size = len(contents)
            archive.addfile(member, io.BytesIO(contents))
    toolchain = Toolchain(
        "3.12.13", "22.23.5", "10.9.9", "0.11.14", "0.39.1", "linux/amd64", (digest(b"base"),)
    )
    (root / "provenance").mkdir()
    (root / "provenance/build.json").write_bytes(
        canonical({"toolchain": toolchain.data(), "source": source, "payload": payload.identity})
    )
    (root / "payload.json").write_bytes(canonical(payload.data()))
    manifest = Manifest(
        1,
        payload,
        toolchain,
        file_hash(root / "backend.oci.tar"),
        (root / "backend.oci.tar").stat().st_size,
        len(layer_uncompressed),
        digest(image),
        digest(config),
        file_hash(root / "provenance/build.json"),
        "2026-12-11T12:00:00Z",
        digest(b"temporary"),
        RuntimeIdentity(ADAPTER, digest(image)),
        len(image),
    )
    manifest = replace(manifest, release=manifest.identity)
    (root / "manifest.json").write_bytes(canonical(manifest.data()))
    return Bundle.open(root)


def wire(record):
    return json.loads(canonical(record.data()))


def receipt(artifact: Bundle):
    m = artifact.manifest
    return Verification(
        1,
        m.release,
        m.payload.identity,
        m.archive,
        m.payload.index,
        m.toolchain.platform,
        m.payload.profile,
        SOURCE,
        "synthetic-owned",
        "2026-12-11T12:00:00Z",
        ("oci", "compose", "nginx", "schema", "roles", "recovery"),
        m.runtime_identity,
        ImageProof(
            m.runtime_identity,
            m.oci_manifest,
            m.image_config,
            m.archive,
            SOURCE,
            m.payload.identity,
            m.toolchain.platform,
            EngineObservation(
                "29.10.1",
                "1.52",
                "1.44",
                "synthetic",
                "io.containerd.snapshotter.v1",
                "linux",
                "amd64",
                True,
            ),
            digest(b"unit-readback"),
            10240,
        ),
        tuple(
            RoleProof(
                role,
                digit * 64,
                m.runtime_identity,
                m.release,
                m.payload.identity,
                SOURCE,
                m.payload.schema_head,
                m.payload.profile,
                number + 10,
                "00000000-0000-0000-0000-000000000000:1",
                digit * 32,
                None if role == "bot" else f"ww:release:{m.release}:{role}:{digit * 32}",
                None if role == "bot" else 1000,
                role != "bot",
                True,
            )
            for number, (role, digit) in enumerate(
                (("bot", "1"), ("worker", "2"), ("scheduler", "3"))
            )
        ),
        Database("123456", "synthetic", m.payload.schema_head),
        PROFILE_DIGEST,
    )
