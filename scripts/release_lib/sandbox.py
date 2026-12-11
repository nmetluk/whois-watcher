"""Artifact rehearsal on freshly allocated resources, never on a supplied Target."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import (
    Database,
    Record,
    Verification,
    canonical,
    digest,
    require,
    utc_now,
)
from scripts.release_lib.owned import OwnedSandbox


@dataclass(frozen=True)
class SandboxSpec(Record):
    format: Literal[1]
    previous_bundle: str

    def validate(self) -> None:
        path = Path(self.previous_bundle)
        require(path.is_absolute() and not path.is_symlink(), "sandbox_previous_path")


def verify_artifact(bundle: Bundle, root: Path, spec: SandboxSpec) -> Verification:
    spec.validate()
    previous = Bundle.open(Path(spec.previous_bundle))
    require(previous.manifest.release != bundle.manifest.release, "synthetic_distinct_pair")
    bundle.manifest.payload.retains(previous.manifest.payload)
    require(
        previous.manifest.payload.schema_head in bundle.manifest.payload.compatible_heads
        and any(
            old.source == previous.manifest.payload.source
            and old.index == previous.manifest.payload.index
            for old in bundle.manifest.payload.retained
        ),
        "synthetic_retained_pair",
    )
    # No caller-supplied target, existing Compose project, state directory, alias or
    # SSH destination can enter this interface. OwnedSandbox allocates all of them.
    with OwnedSandbox(root, previous) as target:
        target.bootstrap(bundle)
        target.rollback_after_lost_static_ack(bundle)
        completed, image, roles, metadata = target.cutover_after_lost_schema_ack(bundle)
        from scripts.release_lib.schema import PROFILE_DIGEST

        observed_profile = digest(canonical(metadata["profile"]))
        require(observed_profile == PROFILE_DIGEST, "verification_schema")
        evidence = Verification(
            1,
            bundle.manifest.release,
            bundle.manifest.payload.identity,
            bundle.manifest.archive,
            bundle.manifest.payload.index,
            bundle.manifest.toolchain.platform,
            bundle.manifest.payload.profile,
            completed.plan.control_source,
            target.project,
            utc_now(),
            ("oci", "compose", "nginx", "schema", "roles", "recovery"),
            bundle.manifest.runtime_identity,
            image,
            roles,
            Database.read(metadata["database"]),
            observed_profile,
        )
        evidence.validate()
        evidence.matches(bundle.manifest, completed.plan.control_source)
        return evidence
