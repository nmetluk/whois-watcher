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
