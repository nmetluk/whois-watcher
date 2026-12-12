"""Full stream/descriptor/config proof controls with real bounded child processes."""

import io
import json
import sys
import tarfile
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import runtime
from scripts.release_lib.bundle import _object
from scripts.release_lib.contracts import ADAPTER, ReleaseError
from tests.release_helpers import SOURCE, bundle


def changed_archive(data, *, remove=None, mutate=None, extra=None):
    out = io.BytesIO()
    with (
        tarfile.open(fileobj=io.BytesIO(data)) as original,
        tarfile.open(fileobj=out, mode="w") as target,
    ):
        for member in original:
            if member.name == remove:
                continue
            body = original.extractfile(member).read()
            if member.name == mutate:
                body = bytes([body[0] ^ 1]) + body[1:]
            target.addfile(member, io.BytesIO(body))
        if extra is not None:
            item = tarfile.TarInfo(extra)
            item.size = 1
            target.addfile(item, io.BytesIO(b"x"))
    return out.getvalue()


def test_readback_complete_positive_and_swapped_missing_layer_trailing_controls(tmp_path):
    artifact = bundle(tmp_path, compressed=True)
    image = artifact.oci
    data = (artifact.root / "backend.oci.tar").read_bytes()
    proof = runtime.readback(io.BytesIO(data), image)
    assert proof[2:] == (image.manifest, image.config)
    manifest = _object(image.manifest_bytes)
    compressed = manifest["layers"][0]["digest"]
    assert compressed != _object(image.config_bytes)["rootfs"]["diff_ids"][0]
    layer = "blobs/sha256/" + compressed[7:]
    for blob in image.blobs:
        with pytest.raises(ReleaseError, match="readback_members"):
            runtime.readback(io.BytesIO(changed_archive(data, remove=blob.name)), image)
        with pytest.raises(ReleaseError, match="readback_blob"):
            runtime.readback(io.BytesIO(changed_archive(data, mutate=blob.name)), image)
    assert layer in {b.name for b in image.blobs}
    for broken, code in (
        (data + b"x" * 512, "archive_trailing"),
        (data[:100], "archive_truncated"),
        (changed_archive(data, extra="../escape"), "unsafe_path"),
        (changed_archive(data, extra=layer), "archive_duplicate"),
    ):
        with pytest.raises(ReleaseError, match=code):
            runtime.readback(io.BytesIO(broken), image)
    with pytest.raises(ReleaseError, match="archive_cap"):
        runtime.readback(io.BytesIO(data), image, cap=len(data) - 1)


def inspect_value(artifact):
    image = artifact.oci
    return {
        "Id": image.manifest,
        "Descriptor": {
            "digest": image.manifest,
            "size": len(image.manifest_bytes),
            "mediaType": "application/vnd.oci.image.manifest.v1+json",
        },
        "Os": "linux",
        "Architecture": "amd64",
        "Config": {
            "Labels": {
                "org.opencontainers.image.revision": SOURCE,
                "ww.release.payload": artifact.manifest.payload.identity,
                "ww.release.runtime-adapter": ADAPTER,
            }
        },
        "RootFS": _object(image.config_bytes)["rootfs"]
        | {"Layers": _object(image.config_bytes)["rootfs"]["diff_ids"]},
    }


@pytest.mark.parametrize(
    "field", ["id", "descriptor", "size", "type", "os", "source", "payload", "adapter", "diffids"]
)
def test_descriptor_and_config_are_distinct_with_valid_control(tmp_path, monkeypatch, field):
    artifact = bundle(tmp_path, compressed=True)
    good = inspect_value(artifact)
    command = create_autospec(runtime.command, return_value=[good])
    monkeypatch.setattr(runtime, "command", command)
    assert (
        runtime.inspect(artifact.oci, SOURCE, artifact.manifest.payload.identity)["Id"]
        == artifact.oci.manifest
    )
    bad = json.loads(json.dumps(good))
    if field == "id":
        bad["Id"] = artifact.oci.config
    elif field == "descriptor":
        bad["Descriptor"]["digest"] = artifact.oci.config
    elif field == "size":
        bad["Descriptor"]["size"] += 1
    elif field == "type":
        bad["Descriptor"]["mediaType"] = "application/vnd.oci.image.index.v1+json"
    elif field == "os":
        bad["Os"] = "outside"
    elif field == "diffids":
        bad["RootFS"]["Layers"] = [_object(artifact.oci.manifest_bytes)["layers"][0]["digest"]]
    else:
        name = {
            "source": "org.opencontainers.image.revision",
            "payload": "ww.release.payload",
            "adapter": "ww.release.runtime-adapter",
        }[field]
        bad["Config"]["Labels"][name] = "changed"
    command.return_value = [bad]
    with pytest.raises(ReleaseError, match="runtime_"):
        runtime.inspect(artifact.oci, SOURCE, artifact.manifest.payload.identity)


def test_actual_child_readback_positive_zero_output_deadline_exit_cancel_and_stderr(tmp_path):
    artifact = bundle(tmp_path)
    source = artifact.root / "backend.oci.tar"
    emit = "import sys;from pathlib import Path;sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes());sys.stdout.flush();"
    with runtime.ProcessStream([sys.executable, "-c", emit, str(source)], 5) as process:
        proof = runtime.readback(process, artifact.oci)
        process.finish()
    assert proof[2:] == (artifact.oci.manifest, artifact.oci.config)
    assert process.process.poll() == 0
    for program, expected in (
        ("import signal;signal.pause()", "readback_timeout"),
        (emit + "raise SystemExit(7)", "readback_exit"),
        (
            "import sys;sys.stderr.buffer.write(b'x'*100000);sys.stderr.flush();import signal;signal.pause()",
            "readback_stderr_cap",
        ),
    ):
        with (
            pytest.raises(ReleaseError, match=expected),
            runtime.ProcessStream([sys.executable, "-c", program, str(source)], 0.3) as process,
        ):
            runtime.readback(process, artifact.oci)
            process.finish()
        assert process.process.poll() is not None
    with (
        pytest.raises(KeyboardInterrupt),
        runtime.ProcessStream([sys.executable, "-c", "import signal;signal.pause()"], 5) as process,
    ):
        raise KeyboardInterrupt
    assert process.process.poll() is not None


def test_unknown_store_rejects_before_readback_with_actual_metadata_positive(monkeypatch):
    version = {
        "Version": "29.10.1",
        "ApiVersion": "1.52",
        "MinAPIVersion": "1.44",
        "GitCommit": "observed",
        "Os": "linux",
        "Arch": "amd64",
    }
    info = {
        "DriverStatus": [["driver-type", "io.containerd.snapshotter.v1"]],
        "SecurityOptions": ["name=rootless"],
    }
    command = create_autospec(runtime.command, side_effect=[version, info])
    monkeypatch.setattr(runtime, "command", command)
    assert runtime.engine().version == "29.10.1"
    command.side_effect = [version, {**info, "DriverStatus": [["driver-type", "unknown"]]}]
    with pytest.raises(ReleaseError, match="unsupported_store"):
        runtime.engine()


def rewrite_graph(data, *, configuration=None, index_change=None):
    from scripts.release_lib.contracts import canonical, digest

    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        content = {item.name: archive.extractfile(item).read() for item in archive}
    index = json.loads(content["index.json"])
    old_manifest = "blobs/sha256/" + index["manifests"][0]["digest"][7:]
    manifest = json.loads(content.pop(old_manifest))
    old_config = "blobs/sha256/" + manifest["config"]["digest"][7:]
    config = json.loads(content.pop(old_config))
    if configuration:
        configuration(config)
    raw = canonical(config)
    content["blobs/sha256/" + digest(raw)[7:]] = raw
    manifest["config"].update(digest=digest(raw), size=len(raw))
    raw = canonical(manifest)
    content["blobs/sha256/" + digest(raw)[7:]] = raw
    index["manifests"][0].update(digest=digest(raw), size=len(raw))
    if index_change:
        index_change(index)
    content["index.json"] = canonical(index)
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w") as archive:
        for name, value in content.items():
            info = tarfile.TarInfo(name)
            info.size = len(value)
            archive.addfile(info, io.BytesIO(value))
    return out.getvalue()


@pytest.mark.parametrize(
    "kind", ["source", "payload", "adapter", "platform", "diffid", "nested", "multi"]
)
def test_source_graph_guards_after_rehashing_otherwise_valid_blobs(tmp_path, kind):
    from scripts.release_lib.bundle import inspect_oci

    artifact = bundle(tmp_path, compressed=True)
    source = artifact.root / "backend.oci.tar"
    assert (
        inspect_oci(source, "linux/amd64", artifact.manifest.payload.identity, SOURCE)
        == artifact.oci
    )

    def configuration(value):
        if kind == "platform":
            value["architecture"] = "arm64"
        elif kind == "diffid":
            value["rootfs"]["diff_ids"] = ["sha256:" + "0" * 64]
        elif kind in ("source", "payload", "adapter"):
            name = {
                "source": "org.opencontainers.image.revision",
                "payload": "ww.release.payload",
                "adapter": "ww.release.runtime-adapter",
            }[kind]
            value["config"]["Labels"][name] = "changed"

    def index_change(value):
        if kind == "multi":
            value["manifests"].append(value["manifests"][0].copy())
        elif kind == "nested":
            value["manifests"][0]["mediaType"] = "application/vnd.oci.image.index.v1+json"

    changed = tmp_path / "changed.tar"
    changed.write_bytes(
        rewrite_graph(source.read_bytes(), configuration=configuration, index_change=index_change)
    )
    expected = {
        "source": "oci_identity",
        "payload": "oci_identity",
        "adapter": "oci_identity",
        "platform": "oci_platform",
        "diffid": "oci_diffids",
        "nested": "oci_descriptor",
        "multi": "oci_direct_manifest",
    }[kind]
    with pytest.raises(ReleaseError, match=expected):
        inspect_oci(changed, "linux/amd64", artifact.manifest.payload.identity, SOURCE)
