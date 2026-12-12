"""One explicit containerd descriptor adapter, with independent streaming readback."""

from __future__ import annotations

import json
import os
import selectors
import subprocess
import threading
import time
from collections.abc import Callable
from typing import BinaryIO

from scripts.release_lib.archive import CAP, scan
from scripts.release_lib.bundle import OCI, _object
from scripts.release_lib.contracts import (
    ADAPTER,
    EngineObservation,
    ImageProof,
    RuntimeIdentity,
    require,
    unique,
)


class ProcessStream:
    """Drain both pipes under an absolute deadline, even with no stdout at all."""

    def __init__(
        self,
        args: list[str],
        timeout: float,
        stderr_cap: int = 65536,
        stderr_observer: Callable[[bytes], None] | None = None,
        cancelled: threading.Event | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        require(timeout > 0, "readback_deadline")
        self.deadline = time.monotonic() + timeout
        self.cancelled = cancelled
        self.process = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
        )
        self.selector = selectors.DefaultSelector()
        require(
            self.process.stdout is not None and self.process.stderr is not None, "readback_pipe"
        )
        self.output, self.error = self.process.stdout, self.process.stderr
        for pipe in (self.output, self.error):
            os.set_blocking(pipe.fileno(), False)
            self.selector.register(pipe, selectors.EVENT_READ)
        self.stderr_cap, self.stderr_size = stderr_cap, 0
        self.stderr_observer = stderr_observer
        self.output_eof = False

    def _events(self):
        while True:
            require(self.cancelled is None or not self.cancelled.is_set(), "readback_cancelled")
            remaining = self.deadline - time.monotonic()
            require(remaining > 0, "readback_timeout")
            events = self.selector.select(min(0.1, remaining) if self.cancelled else remaining)
            if events:
                return events
            require(self.cancelled is not None, "readback_timeout")

    def read(self, size: int) -> bytes:
        require(size >= 0, "readback_unbounded_read")
        if size == 0:
            return b""
        while not self.output_eof:
            events = self._events()
            result = None
            for key, _ in events:
                pipe = key.fileobj
                chunk = os.read(
                    pipe.fileno(), min(size, 1024 * 1024) if pipe is self.output else 4096
                )
                if not chunk:
                    self.selector.unregister(pipe)
                    if pipe is self.output:
                        self.output_eof = True
                    continue
                if pipe is self.error:
                    self.stderr_size += len(chunk)
                    require(self.stderr_size <= self.stderr_cap, "readback_stderr_cap")
                    if self.stderr_observer is not None:
                        self.stderr_observer(chunk)
                else:
                    result = chunk
            if result is not None:
                return result
        return b""

    def finish(self) -> None:
        require(self.output_eof, "readback_incomplete")
        while self.selector.get_map():
            events = self._events()
            for key, _ in events:
                data = os.read(key.fd, 4096)
                if not data:
                    self.selector.unregister(key.fileobj)
                else:
                    self.stderr_size += len(data)
                    require(self.stderr_size <= self.stderr_cap, "readback_stderr_cap")
                    if self.stderr_observer is not None:
                        self.stderr_observer(data)
        while True:
            require(self.cancelled is None or not self.cancelled.is_set(), "readback_cancelled")
            remaining = self.deadline - time.monotonic()
            require(remaining > 0, "readback_timeout")
            try:
                rc = self.process.wait(timeout=min(0.1, remaining) if self.cancelled else remaining)
                require(rc == 0, "readback_exit")
                break
            except subprocess.TimeoutExpired:
                require(self.cancelled is not None, "readback_timeout")

    def close(self) -> None:
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=2)
        self.selector.close()
        self.output.close()
        self.error.close()

    def __enter__(self):
        return self

    def __exit__(self, kind, value, trace):
        self.close()


def command(args: list[str], timeout: float = 30, *, env: dict[str, str] | None = None) -> object:
    require(0 < timeout <= 30, "runtime_metadata_deadline")
    result = subprocess.run(
        args,
        check=True,
        capture_output=True,
        timeout=timeout,
        **({"env": env} if env is not None else {}),
    )
    require(len(result.stdout) <= 16 * 1024**2, "runtime_metadata_cap")
    return json.loads(result.stdout, object_pairs_hook=unique)


def engine(
    *,
    deadline: float | None = None,
    cancelled: threading.Event | None = None,
    env: dict[str, str] | None = None,
) -> EngineObservation:
    def observe(args: list[str]) -> object:
        require(cancelled is None or not cancelled.is_set(), "readback_cancelled")
        # Existing callers keep30s per command; drill propagates its one parent.
        options = {"env": env} if env is not None else {}
        if deadline is None:
            return command(args, **options)
        return command(args, min(30, deadline - time.monotonic()), **options)

    version = observe(["docker", "version", "--format", "{{json .Server}}"])
    info = observe(
        [
            "docker",
            "info",
            "--format",
            '{"DriverStatus":{{json .DriverStatus}},"SecurityOptions":{{json .SecurityOptions}}}',
        ]
    )
    return engine_metadata(version, info)


def engine_metadata(version: object, info: object) -> EngineObservation:
    """Same closed provenance reader for already-owned async CLI observations."""
    require(isinstance(version, dict) and isinstance(info, dict), "engine_provenance")
    status = info.get("DriverStatus")
    require(
        isinstance(status, list) and ["driver-type", "io.containerd.snapshotter.v1"] in status,
        "unsupported_store",
    )
    security = info.get("SecurityOptions")
    require(
        isinstance(security, list) and all(isinstance(s, str) for s in security),
        "engine_provenance",
    )
    return EngineObservation.read(
        {
            "version": version.get("Version"),
            "api": version.get("ApiVersion"),
            "minimum_api": version.get("MinAPIVersion"),
            "build": version.get("GitCommit"),
            "store": "io.containerd.snapshotter.v1",
            "os": version.get("Os"),
            "architecture": version.get("Arch"),
            "rootless": "name=rootless" in security,
        }
    )


def readback(stream: BinaryIO, image: OCI, *, cap: int = CAP) -> tuple[str, int, str, str]:
    required = {b.name: b for b in image.blobs}
    manifest_path = "blobs/sha256/" + image.manifest[7:]
    config_path = "blobs/sha256/" + image.config[7:]
    files, captured, identity, size = scan(
        stream,
        cap=cap,
        visitor=lambda name, length: name
        in ("index.json", "oci-layout", "manifest.json", manifest_path, config_path),
    )
    require(
        set(files)
        in (
            set(required) | {"index.json", "oci-layout"},
            set(required) | {"index.json", "oci-layout", "manifest.json"},
        ),
        "readback_members",
    )
    for name, blob in required.items():
        require(
            name in files and (files[name].size, files[name].sha256) == (blob.size, blob.sha256),
            "readback_blob",
        )
    require(
        captured.get(manifest_path) == image.manifest_bytes
        and captured.get(config_path) == image.config_bytes,
        "readback_raw_blobs",
    )
    require(_object(captured["oci-layout"]).get("imageLayoutVersion") == "1.0.0", "readback_layout")
    index = _object(captured["index.json"])
    entries = index.get("manifests")
    require(isinstance(entries, list) and len(entries) == 1, "readback_index")
    entry = entries[0]
    require(
        isinstance(entry, dict)
        and entry.get("digest") == image.manifest
        and entry.get("size") == len(image.manifest_bytes)
        and entry.get("mediaType") == "application/vnd.oci.image.manifest.v1+json",
        "readback_index",
    )
    if "manifest.json" in captured:
        compatibility = json.loads(captured["manifest.json"], object_pairs_hook=unique)
        require(
            isinstance(compatibility, list) and len(compatibility) == 1, "readback_compatibility"
        )
        item = compatibility[0]
        require(
            isinstance(item, dict)
            and set(item) <= {"Config", "RepoTags", "Layers", "Parent", "LayerSources"},
            "readback_compatibility",
        )
        expected_layers = [
            "blobs/sha256/" + v["digest"][7:] for v in _object(image.manifest_bytes)["layers"]
        ]
        require(
            item.get("Config") == config_path
            and item.get("Layers") == expected_layers
            and (
                item.get("RepoTags") is None
                or isinstance(item["RepoTags"], list)
                and all(isinstance(t, str) and len(t) <= 4096 for t in item["RepoTags"])
            ),
            "readback_compatibility",
        )
    return identity, size, files[manifest_path].sha256, files[config_path].sha256


def inspect(image: OCI, source: str, payload: str) -> dict:
    values = command(["docker", "image", "inspect", "--platform", image.platform, image.manifest])
    require(
        isinstance(values, list) and len(values) == 1 and isinstance(values[0], dict),
        "runtime_inspect",
    )
    value = values[0]
    descriptor = value.get("Descriptor")
    require(
        isinstance(descriptor, dict)
        and value.get("Id") == descriptor.get("digest") == image.manifest
        and descriptor.get("mediaType") == "application/vnd.oci.image.manifest.v1+json"
        and descriptor.get("size") == len(image.manifest_bytes),
        "runtime_descriptor",
    )
    require(
        str(value.get("Os")) + "/" + str(value.get("Architecture")) == image.platform,
        "runtime_platform",
    )
    config = value.get("Config")
    require(isinstance(config, dict), "runtime_config")
    labels = config.get("Labels")
    require(
        isinstance(labels, dict)
        and labels.get("org.opencontainers.image.revision") == source
        and labels.get("ww.release.payload") == payload
        and labels.get("ww.release.runtime-adapter") == ADAPTER,
        "runtime_labels",
    )
    roots = value.get("RootFS")
    require(
        isinstance(roots, dict)
        and roots.get("Layers") == _object(image.config_bytes)["rootfs"]["diff_ids"],
        "runtime_diffids",
    )
    return value


def attest(image: OCI, source: str, payload: str, archive: str, timeout: int = 900) -> ImageProof:
    require(
        bool(image.blobs) and bool(image.manifest_bytes) and bool(image.config_bytes),
        "unvalidated_oci_graph",
    )
    observed_engine = engine()
    require(
        observed_engine.os + "/" + observed_engine.architecture == image.platform, "engine_platform"
    )
    observed = inspect(image, source, payload)
    with ProcessStream(
        ["docker", "image", "save", "--platform", image.platform, observed["Id"]], timeout
    ) as process:
        identity, size, manifest, config = readback(process, image)
        process.finish()
    proof = ImageProof(
        RuntimeIdentity(ADAPTER, observed["Id"]),
        manifest,
        config,
        archive,
        source,
        payload,
        observed["Os"] + "/" + observed["Architecture"],
        observed_engine,
        identity,
        size,
    )
    proof.validate()
    return proof
