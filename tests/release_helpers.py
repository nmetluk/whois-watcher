"""Small structurally valid OCI artifact for contract tests, not native execution proof."""

import io
import json
import tarfile
from dataclasses import replace
from pathlib import Path

from scripts.release_lib.bundle import Bundle, file_hash, schema_history, tree
from scripts.release_lib.contracts import (
    Frontend,
    History,
    Manifest,
    Payload,
    Toolchain,
    Verification,
    canonical,
    digest,
)

SOURCE = "a" * 40


def bundle(tmp_path: Path) -> Bundle:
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
    payload = Payload(
        1,
        SOURCE,
        digest(b"uv"),
        digest(b"node"),
        head,
        history[head],
        (head,),
        (head,),
        (History(head, history[head]),),
        "ww-intents1-freshness1",
        files,
        (
            Frontend(
                SOURCE,
                index,
                "webapp-v1",
                "https://github.com/nmetluk/whois-watcher/actions/runs/1",
            ),
        ),
        1,
        1,
        1,
        1,
    )
    layer = io.BytesIO()
    with tarfile.open(fileobj=layer, mode="w") as archive:
        member = tarfile.TarInfo("synthetic")
        member.size = 1
        archive.addfile(member, io.BytesIO(b"x"))
    layer_bytes = layer.getvalue()
    config = canonical(
        {
            "os": "linux",
            "architecture": "amd64",
            "config": {
                "Labels": {
                    "org.opencontainers.image.revision": SOURCE,
                    "ww.release.payload": payload.identity,
                }
            },
            "rootfs": {"type": "layers", "diff_ids": [digest(layer_bytes)]},
        }
    )
    image = canonical(
        {
            "schemaVersion": 2,
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
            "config": {"digest": digest(config), "size": len(config)},
            "layers": [{"digest": digest(layer_bytes), "size": len(layer_bytes)}],
        }
    )
    index_bytes = canonical(
        {"schemaVersion": 2, "manifests": [{"digest": digest(image), "size": len(image)}]}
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
        canonical({"toolchain": toolchain.data(), "source": SOURCE, "payload": payload.identity})
    )
    (root / "payload.json").write_bytes(canonical(payload.data()))
    manifest = Manifest(
        1,
        payload,
        toolchain,
        file_hash(root / "backend.oci.tar"),
        (root / "backend.oci.tar").stat().st_size,
        1,
        digest(image),
        digest(config),
        file_hash(root / "provenance/build.json"),
        "2026-12-11T12:00:00Z",
        digest(b"temporary"),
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
    )
