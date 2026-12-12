"""Approved PG helper identity, not a paired application artifact or tag fallback."""

from __future__ import annotations

import base64
import json
import threading
import time
from pathlib import Path

from scripts.release_lib.bundle import OCI, Blob
from scripts.release_lib.contracts import canonical, digest, require, unique
from scripts.release_lib.runtime import ProcessStream, command, engine, readback

PG_ID = "sha256:d755a91aff87574a57060f86ecc0d55f83ccb51ceec6ec6f904c1210d018d998"
PG_CONFIG = "sha256:76500a7555b1f245546af93974bb208366013cf537fa3038f0bdd493efe0c612"
PG_REFERENCE = "postgres@" + PG_ID


def metadata() -> OCI:
    raw = Path(__file__).with_name("drill_pg_image.json").read_bytes()
    require(len(raw) <= 65536, "pg_metadata_limit")
    value = json.loads(raw, object_pairs_hook=unique)
    require(
        isinstance(value, dict)
        and set(value) == {"format", "platform", "manifest", "config"}
        and isinstance(value["format"], int)
        and not isinstance(value["format"], bool)
        and value["format"] == 1
        and value["platform"] == "linux/amd64",
        "pg_profile",
    )
    manifest = base64.b64decode(value["manifest"], validate=True)
    config = base64.b64decode(value["config"], validate=True)
    require(
        len(manifest) == 3453
        and digest(manifest) == PG_ID
        and len(config) == 10165
        and digest(config) == PG_CONFIG,
        "pg_profile_identity",
    )
    fields = json.loads(manifest, object_pairs_hook=unique)
    require(
        fields["schemaVersion"] == 2
        and fields["mediaType"] == "application/vnd.oci.image.manifest.v1+json"
        and fields["config"]["digest"] == PG_CONFIG,
        "pg_profile_manifest",
    )
    blobs = []
    for row in [fields["config"], *fields["layers"]]:
        require(
            isinstance(row, dict)
            and isinstance(row["size"], int)
            and not isinstance(row["size"], bool)
            and 0 < row["size"] < 1024**3
            and row["mediaType"]
            in (
                "application/vnd.oci.image.config.v1+json",
                "application/vnd.oci.image.layer.v1.tar+gzip",
            ),
            "pg_profile_blob",
        )
        blobs.append(Blob("blobs/sha256/" + row["digest"][7:], row["size"], row["digest"]))
    blobs.append(Blob("blobs/sha256/" + PG_ID[7:], len(manifest), PG_ID))
    # No fabricated uncompressed byte count. Graph/blob readback below is exact;
    # this helper does not masquerade as project Payload/expanded-layer proof.
    return OCI(PG_ID, PG_CONFIG, "linux/amd64", 0, manifest, config, tuple(blobs))


def validate_inspected(values: object, image: OCI) -> None:
    require(isinstance(values, list) and len(values) == 1, "pg_image_missing")
    value = values[0]
    require(isinstance(value, dict), "pg_image_metadata")
    descriptor = value.get("Descriptor")
    require(
        isinstance(descriptor, dict)
        and value.get("Id") == descriptor.get("digest") == PG_ID
        and descriptor.get("size") == 3453
        and descriptor.get("mediaType") == "application/vnd.oci.image.manifest.v1+json"
        and value.get("Os") == "linux"
        and value.get("Architecture") == "amd64",
        "pg_image_identity",
    )
    config = json.loads(image.config_bytes, object_pairs_hook=unique)
    roots = value.get("RootFS")
    require(
        isinstance(roots, dict) and roots.get("Layers") == config["rootfs"]["diff_ids"],
        "pg_image_diffids",
    )
    actual = value.get("Config")
    require(
        isinstance(actual, dict)
        and actual.get("Env") == config["config"]["Env"]
        and actual.get("Entrypoint") == ["docker-entrypoint.sh"]
        and actual.get("Cmd") == ["postgres"]
        and not actual.get("User"),
        "pg_image_config",
    )


def attest(
    timeout: float, cancelled: threading.Event | None = None, env: dict[str, str] | None = None
) -> dict[str, object]:
    require(0 < timeout <= 120, "pg_image_deadline")
    deadline = time.monotonic() + timeout
    image = metadata()
    observed_engine = engine(deadline=deadline, cancelled=cancelled, env=env)
    require(
        observed_engine.os == "linux" and observed_engine.architecture == "amd64",
        "pg_native_platform",
    )
    require(cancelled is None or not cancelled.is_set(), "readback_cancelled")
    values = command(
        ["docker", "image", "inspect", PG_ID], min(30, deadline - time.monotonic()), env=env
    )
    validate_inspected(values, image)
    cap = sum(blob.size for blob in image.blobs) + 16 * 1024**2
    with ProcessStream(
        ["docker", "image", "save", "--platform", "linux/amd64", PG_ID],
        deadline - time.monotonic(),
        cancelled=cancelled,
        env=env,
    ) as stream:
        proof = readback(stream, image, cap=cap)
        stream.finish()
    return {
        "runtimeId": PG_ID,
        "config": PG_CONFIG,
        "engine": observed_engine.data(),
        "graph": digest(canonical(list(proof))),
        "readbackBytes": proof[1],
    }
