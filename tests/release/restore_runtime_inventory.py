"""CI-only metadata from already-owned running app roles, never a new helper.

No SSH connection/key generation: -V and -G with /dev/null configuration only.
This does not admit a production endpoint or erase accepted G1-R01/R02 residuals.
"""

import re

from scripts.release_lib.contracts import canonical, digest, require
from src.services.restore_control import COMMAND, OPTIONS

VERSION = "1:9.2p1-2+deb12u10"


def packages(raw):
    require(isinstance(raw, bytes) and 0 < len(raw) <= 65536, "package_inventory_limit")
    result = {}
    for line in raw.decode("ascii").splitlines():
        parts = line.split("\t")
        require(len(parts) == 3, "package_inventory_row")
        name, version, architecture = parts
        require(
            bool(re.fullmatch(r"[a-z0-9][a-z0-9+.-]*(?::[a-z0-9]+)?", name))
            and name not in result
            and 0 < len(version) <= 128
            and all(32 < ord(c) < 127 for c in version)
            and architecture in ("amd64", "all"),
            "package_inventory_identity",
        )
        result[name] = {"version": version, "architecture": architecture}
        require(len(result) <= 2048, "package_inventory_limit")
    return dict(sorted(result.items()))


def validate_effective(raw):
    require(isinstance(raw, bytes) and 0 < len(raw) <= 65536, "ssh_metadata_limit")
    values = {}
    for line in raw.decode("ascii").splitlines():
        name, separator, value = line.partition(" ")
        require(bool(separator), "ssh_metadata_row")
        require(name not in values, "ssh_metadata_duplicate")
        values[name] = value
    expected = {
        "batchmode": "yes",
        "identitiesonly": "yes",
        "identityagent": "none",
        "preferredauthentications": "publickey",
        "passwordauthentication": "no",
        "kbdinteractiveauthentication": "no",
        "stricthostkeychecking": "yes",
        "updatehostkeys": "no",
        "verifyhostkeydns": "no",
        "clearallforwardings": "yes",
        "forwardagent": "no",
        "forwardx11": "no",
        "compression": "no",
        "gssapiauthentication": "no",
        "gssapikeyexchange": "no",
        "gssapidelegatecredentials": "no",
        "hostbasedauthentication": "no",
        "enablesshkeysign": "no",
        "hostkeyalgorithms": "ssh-ed25519",
        "pubkeyacceptedalgorithms": "ssh-ed25519",
        "requesttty": "false",
        "canonicalizehostname": "false",
        "permitlocalcommand": "no",
    }
    for name, value in expected.items():
        actual = values.get(name)
        if actual == "true":
            actual = "yes"
        if actual == "false" and value == "no":
            actual = "no"
        require(actual == value, "ssh_effective_policy")
    return digest(raw)


def collect(owner, adapter, bundle, *, required, proof=None):
    items = adapter.containers("bot")
    require(len(items) == 1, "package_role_identity")
    item = items[0]
    identity = item["Id"]
    labels = item["Config"]["Labels"]
    if proof is None:
        require(owner.recorded.get(identity) == "bot", "package_role_identity")
    else:
        # Cutover recreated the role in the SAME known owned sandbox. Reuse its
        # already returned exact RoleProof, not the bootstrap's stale CID map,
        # label discovery/adoption, another FULL or a relaxed image predicate.
        proof.validate()
        require(
            proof.role == "bot"
            and proof.container == identity
            and proof.runtime_identity == bundle.manifest.runtime_identity
            and proof.release == bundle.manifest.release
            and proof.payload == bundle.manifest.payload.identity
            and proof.source == bundle.manifest.payload.source
            and proof.schema == bundle.manifest.payload.schema_head
            and proof.profile == bundle.manifest.payload.profile,
            "package_role_identity",
        )
    require(
        labels.get("ww.release.sandbox") == owner.owner
        and labels.get("com.docker.compose.project") == owner.project
        and item["Image"] == bundle.manifest.runtime_identity.id
        and item["State"]["Running"] is True,
        "package_role_identity",
    )
    prefix = ["docker", "exec", "--user=1000:1000", identity]
    os_release = owner.command([*prefix, "cat", "/etc/os-release"], 5)
    require(
        len(os_release) <= 4096
        and b"ID=debian\n" in os_release
        and b"VERSION_CODENAME=bookworm\n" in os_release,
        "package_os",
    )
    observed = packages(
        owner.command(
            [*prefix, "dpkg-query", "-W", "-f=${binary:Package}\t${Version}\t${Architecture}\n"], 5
        )
    )
    client = observed.get("openssh-client")
    require(not required or client is not None, "ssh_client_missing")
    version, effective = None, None
    if client is not None:
        require(client["version"] == VERSION, "ssh_package_version")
        version = (
            owner.command([*prefix, "/bin/sh", "-c", "exec /usr/bin/ssh -V 2>&1"], 5)
            .decode("ascii")
            .strip()
        )
        require(
            len(version) <= 512 and version.startswith("OpenSSH_9.2p1 Debian-2+deb12u10,"),
            "ssh_client_version",
        )
        args = [
            "/usr/bin/ssh",
            "-G",
            "-F",
            "/dev/null",
            "-T",
            "-i",
            "/dev/null",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "-o",
            "GlobalKnownHostsFile=/dev/null",
        ]
        for option in OPTIONS:
            args += ["-o", option]
        args += ["-l", "restore", "-p", "22", "--", "owned.invalid", COMMAND]
        effective = validate_effective(owner.command([*prefix, *args], 5))
    result = {
        "format": 1,
        "kind": "restore_client_inventory_v1",
        "source": bundle.manifest.payload.source,
        "runtimeIdentity": bundle.manifest.runtime_identity.data(),
        "config": bundle.manifest.image_config,
        "platform": "linux/amd64",
        "packages": observed,
        "sshVersion": version,
        "effectivePolicy": effective,
        "acceptedResiduals": ["G1-R01", "G1-R02"],
    }
    require(len(canonical(result)) <= 65536, "package_inventory_limit")
    return result
