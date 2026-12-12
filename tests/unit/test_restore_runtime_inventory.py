"""Read-only owned-role metadata boundary; no Docker or SSH execution here."""

from unittest.mock import create_autospec

import pytest

from scripts.release_lib.native import Native
from scripts.release_lib.owned import OwnedSandbox
from tests.release.restore_runtime_inventory import VERSION, collect, packages, validate_effective
from tests.release_helpers import bundle


@pytest.mark.parametrize("foreign", ["id", "owner", "project", "image"])
def test_unknown_or_swapped_role_never_reaches_exec(tmp_path, foreign):
    artifact = bundle(tmp_path)
    owner = create_autospec(OwnedSandbox, instance=True)
    adapter = create_autospec(Native, instance=True)
    owner.owner, owner.project = "1" * 32, "own-project"
    identity = "a" * 64
    owner.recorded = {identity: "bot"}
    item = {
        "Id": identity,
        "Image": artifact.manifest.runtime_identity.id,
        "Config": {
            "Labels": {
                "ww.release.sandbox": owner.owner,
                "com.docker.compose.project": owner.project,
            }
        },
        "State": {"Running": True},
    }
    if foreign == "id":
        item["Id"] = "b" * 64
    elif foreign == "owner":
        item["Config"]["Labels"]["ww.release.sandbox"] = "2" * 32
    elif foreign == "project":
        item["Config"]["Labels"]["com.docker.compose.project"] = "foreign"
    else:
        item["Image"] = "sha256:" + "b" * 64
    adapter.containers.return_value = [item]
    with pytest.raises(ValueError, match="package_role_identity"):
        collect(owner, adapter, artifact, required=True)
    owner.command.assert_not_called()


def test_package_metadata_roundtrip_and_duplicate_truncated_unsupported_arch_controls():
    sample = (
        b"libssl3:amd64\t3.0.17-1~deb12u3\tamd64\nopenssh-client\t"
        + VERSION.encode()
        + b"\tamd64\n"
    )
    assert packages(sample)["openssh-client"]["version"] == VERSION
    for wrong in (sample + sample, sample[:-7], sample.replace(b"amd64", b"arm64"), b"not-a-row\n"):
        with pytest.raises(ValueError):
            packages(wrong)


def test_effective_policy_accepts_disabled_metadata_and_rejects_missing_or_enabled_option():
    # OpenSSH9.2 readconf.c dump_client_config: multistate TTY/canonicalization
    # emit false; ordinary flag values emit yes/no. Debian adds GSSAPI KEX.
    raw = b"""batchmode yes
identitiesonly yes
identityagent none
preferredauthentications publickey
passwordauthentication no
kbdinteractiveauthentication no
stricthostkeychecking true
updatehostkeys no
verifyhostkeydns no
clearallforwardings yes
forwardagent no
forwardx11 no
compression no
gssapiauthentication no
gssapikeyexchange no
gssapidelegatecredentials no
hostbasedauthentication no
enablesshkeysign no
hostkeyalgorithms ssh-ed25519
pubkeyacceptedalgorithms ssh-ed25519
requesttty false
canonicalizehostname false
permitlocalcommand no
"""
    assert validate_effective(raw).startswith("sha256:")
    for wrong in (
        raw.replace(b"compression no\n", b""),
        raw.replace(b"compression no", b"compression yes"),
        raw + b"compression no\n",
    ):
        with pytest.raises(ValueError):
            validate_effective(wrong)
