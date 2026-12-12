"""Independent valid controls before each guard; actual OCI/Compose tests are separate."""

from dataclasses import replace

import pytest

from scripts.release_lib.bundle import Bundle, tree
from scripts.release_lib.contracts import (
    Manifest,
    ReleaseError,
    Verification,
    digest,
    load_json,
    relative,
)
from scripts.release_lib.gates import verification
from tests.release_helpers import SOURCE, bundle, receipt, wire


@pytest.mark.parametrize(
    "bad",
    [
        "extra",
        "missing",
        "boolean_size",
        "bad_hash",
        "platform",
        "release",
        "history",
        "mixed",
        "path",
    ],
)
def test_manifest_closed_guards(tmp_path, bad):
    good = bundle(tmp_path)
    raw = wire(good.manifest)
    assert Manifest.read(raw) == good.manifest
    if bad == "extra":
        raw["ignored"] = 1
    if bad == "missing":
        del raw["payload"]["profile"]
    if bad == "boolean_size":
        raw["archive_size"] = True
    if bad == "bad_hash":
        raw["archive"] = "sha256:no"
    if bad == "platform":
        raw["toolchain"]["platform"] = "windows/amd64"
    if bad == "release":
        raw["release"] = digest(b"wrong")
    if bad == "history":
        raw["payload"]["histories"] = []
    if bad == "mixed":
        raw["payload"]["freshness_writer"] = 0
    if bad == "path":
        raw["payload"]["files"][0]["path"] = "../escape"
    with pytest.raises(ReleaseError):
        Manifest.read(raw)


@pytest.mark.parametrize(
    "path",
    [
        "../x",
        "/x",
        "C:/x",
        "\\server\\x",
        "./x",
        "a/../x",
        "a//x",
        "NUL",
        "a/COM1.txt",
        "x.",
        "x\0y",
    ],
)
def test_portable_paths(path):
    assert relative("assets/app-abc.js") == "assets/app-abc.js"
    with pytest.raises(ReleaseError, match="unsafe_path"):
        relative(path)


def test_json_duplicates_and_nonfinite(tmp_path):
    p = tmp_path / "record.json"
    p.write_text('{"a":1,"a":2}')
    with pytest.raises(ReleaseError, match="duplicate_key"):
        load_json(p)
    p.write_text('{"a":NaN}')
    with pytest.raises(ReleaseError, match="nonfinite"):
        load_json(p)


@pytest.mark.parametrize(
    "field",
    ["release", "payload", "archive", "index", "platform", "profile", "control_source", "results"],
)
def test_actual_receipt_binding(tmp_path, field):
    good = bundle(tmp_path)
    evidence = receipt(good)
    verification(good, Verification.read(wire(evidence)), SOURCE)
    value = {
        "results": ("oci",),
        "platform": "linux/arm64",
        "profile": "wrong",
        "control_source": "b" * 40,
    }.get(field, digest(b"changed"))
    broken = replace(evidence, **{field: value})
    with pytest.raises(ReleaseError):
        verification(good, Verification.read(wire(broken)), SOURCE)


@pytest.mark.parametrize(
    "file", ["frontend/assets/app.js", "payload.json", "provenance/build.json", "backend.oci.tar"]
)
def test_sealed_bytes(tmp_path, file):
    good = bundle(tmp_path)
    p = good.root / file
    p.write_bytes(p.read_bytes() + b"changed")
    with pytest.raises((ReleaseError, ValueError)):
        Bundle.open(good.root)


def test_inventory_symlink_case_and_size_are_not_ignored(tmp_path):
    good = bundle(tmp_path)
    (good.root / "frontend/assets/extra.js").write_text("extra")
    with pytest.raises(ReleaseError, match="bundle_members"):
        Bundle.open(good.root)
    (good.root / "frontend/assets/extra.js").unlink()
    (good.root / "frontend/assets/link.js").symlink_to("app.js")
    with pytest.raises(ReleaseError, match="unsafe_file"):
        tree(good.root / "frontend")


@pytest.mark.parametrize("bad", ["missing_roles", "duplicate_container", "role_source", "schema"])
def test_verified_receipt_binds_actual_roles_and_schema_with_valid_control(tmp_path, bad):
    from scripts.release_lib.contracts import Verification
    from tests.release_helpers import bundle, receipt, wire

    artifact = bundle(tmp_path)
    observed = wire(receipt(artifact))
    Verification.read(observed).matches(artifact.manifest, artifact.manifest.payload.source)
    if bad == "missing_roles":
        del observed["roles"]
        code = "record_fields"
    elif bad == "duplicate_container":
        observed["roles"][1]["container"] = observed["roles"][0]["container"]
        code = "verification_roles"
    elif bad == "role_source":
        observed["roles"][1]["source"] = "f" * 40
        code = "verification_role_binding"
    else:
        observed["database"]["head"] = "other_schema"
        for role in observed["roles"]:
            role["schema"] = "other_schema"
        code = "verification_schema"
    with pytest.raises(ReleaseError, match=code):
        Verification.read(observed).matches(artifact.manifest, artifact.manifest.payload.source)


@pytest.mark.parametrize("member", ["payload.json", "provenance/build.json"])
def test_bundle_small_metadata_cap_with_valid_public_reader_control(tmp_path, monkeypatch, member):
    from scripts.release_lib import bundle as reader
    from tests.release_helpers import bundle

    artifact = bundle(tmp_path)
    monkeypatch.setattr(reader, "BUNDLE_JSON_CAP", 4096)
    assert reader.Bundle.open(artifact.root).manifest == artifact.manifest
    (artifact.root / member).write_bytes(b"x" * 4097)
    with pytest.raises(ReleaseError, match="bundle_json_cap"):
        reader.Bundle.open(artifact.root)


def test_compatibility_cannot_drop_an_older_still_reachable_frontend(tmp_path):
    from dataclasses import replace

    from scripts.release_lib.contracts import Frontend

    artifact = bundle(tmp_path)
    payload = artifact.manifest.payload
    oldest = Frontend(
        "b" * 40,
        digest(b"old-index"),
        "webapp-v1",
        "https://github.com/nmetluk/whois-watcher/actions/runs/2",
    )
    previous = replace(payload, retained=(*payload.retained, oldest))
    previous.validate()
    candidate = replace(payload, retained=previous.retained)
    candidate.validate()
    candidate.retains(previous)
    # Current/N-1 contract is present; only the older reachable contract is lost.
    with pytest.raises(ReleaseError, match="retained_contract_missing"):
        payload.retains(previous)
    with pytest.raises(ReleaseError, match="retained_contract_missing"):
        replace(
            candidate,
            retained=(
                *payload.retained,
                replace(oldest, evidence="https://github.com/nmetluk/whois-watcher/actions/runs/3"),
            ),
        ).retains(previous)
