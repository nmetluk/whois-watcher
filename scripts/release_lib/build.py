"""Portable build-once candidate preparation. No target/deployment mutation here."""

from __future__ import annotations

import csv
import dataclasses
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from pathlib import Path

from scripts.release_lib.bundle import Bundle, file_hash, inspect_oci, schema_history, tree
from scripts.release_lib.contracts import (
    ADAPTER,
    Frontend,
    History,
    Manifest,
    Payload,
    RuntimeIdentity,
    Toolchain,
    canonical,
    hash_value,
    relative,
    require,
    source_sha,
    utc_now,
)

BASES = ("python:3.12-slim-bookworm", "ghcr.io/astral-sh/uv:0.11.14", "docker/dockerfile:1.7")


def command(args: list[str], cwd: Path, timeout: int = 1800) -> str:
    log = os.getenv("WW_RELEASE_BUILD_LOG")
    if log:
        name = Path(args[0]).name
        if args[:3] == ["docker", "buildx", "build"]:
            phase = "docker-build"
        elif name in ("git", "node", "npm", "uv", "docker"):
            phase = name
        else:
            phase = "tool"
        print("Owned prepare phase:", phase, flush=True, file=sys.stderr)
    if log and args[:3] == ["docker", "buildx", "build"]:
        from scripts.release_lib.runtime import ProcessStream

        total = 0
        with Path(log).open("wb") as output:

            def record(chunk: bytes) -> None:
                nonlocal total
                total += len(chunk)
                require(total <= 16 * 1024**2, "build_log_cap")
                output.write(chunk)
                output.flush()

            # The context path is explicit, never a shell/cwd-dependent source.
            require(args[-1] == ".", "build_context")
            args = [*args[:-1], str(cwd)]
            with ProcessStream(
                args, timeout, stderr_cap=16 * 1024**2, stderr_observer=record
            ) as process:
                while chunk := process.read(4096):
                    record(chunk)
                process.finish()
        return ""
    return subprocess.run(
        args, cwd=cwd, check=True, capture_output=True, text=True, timeout=timeout
    ).stdout.strip()


def export(root: Path, source: str, destination: Path) -> None:
    source_sha(source)
    require(command(["git", "status", "--porcelain"], root, 30) == "", "dirty_source")
    require(
        command(["git", "rev-parse", source + "^{commit}"], root, 30) == source, "source_commit"
    )
    # Inspect sizes/types BEFORE archive creation. No symlink/submodule/LFS omission.
    listing = command(["git", "ls-tree", "-rlz", source], root, 30)
    count = total = 0
    for entry in listing.split("\0"):
        if not entry:
            continue
        header, name = entry.split("\t", 1)
        mode, kind, _, size = header.split()
        require(mode in ("100644", "100755") and kind == "blob", "source_member")
        relative(name)
        require(name != ".env" and not name.startswith(".git/"), "source_secret_path")
        total += int(size)
        count += 1
    require(total <= 256 * 1024**2 and count <= 8192, "source_cap")
    with tempfile.TemporaryFile() as raw:
        subprocess.run(
            ["git", "archive", "--format=tar", source], cwd=root, stdout=raw, check=True, timeout=30
        )
        raw.seek(0)
        destination.mkdir(mode=0o700)
        with tarfile.open(fileobj=raw, mode="r:") as archive:
            for member in archive:
                name = relative(member.name.rstrip("/"))
                require(member.isfile() or member.isdir(), "source_member")
                target = destination / name
                if member.isdir():
                    target.mkdir(parents=True, exist_ok=True)
                    continue
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.extractfile(member) as content, target.open("xb") as output:
                    prefix = content.read(128)
                    require(
                        not prefix.startswith(b"version https://git-lfs.github.com/spec/"),
                        "source_lfs",
                    )
                    output.write(prefix)
                    shutil.copyfileobj(content, output)
                target.chmod(0o755 if member.mode & 0o111 else 0o644)


def runtime_context(context: Path) -> None:
    """Keep runtime bytes/paths, avoid one full native snapshot per small COPY."""
    folder = context / ".release-runtime"
    require(not folder.exists(), "runtime_context_exists")
    folder.mkdir()
    for name in ("alembic.ini", "migrations", "src", "scripts"):
        incoming = context / name
        if incoming.is_dir():
            shutil.copytree(incoming, folder / name)
        else:
            shutil.copyfile(incoming, folder / name)
    dockerfile = context / "Dockerfile"
    content = dockerfile.read_text()
    original = (
        "COPY alembic.ini ./\nCOPY migrations ./migrations\nCOPY src ./src\nCOPY scripts ./scripts"
    )
    require(content.count(original) == 1, "dockerfile_runtime_layout")
    dockerfile.write_text(content.replace(original, "COPY .release-runtime/ ./", 1))


def resolve(image: str, root: Path) -> str:
    # Resolve before build; the staged Dockerfile references immutable digests only.
    text = command(
        [
            "docker",
            "buildx",
            "imagetools",
            "inspect",
            image,
            "--format",
            "{{json .Manifest.Digest}}",
        ],
        root,
        60,
    )
    value = json.loads(text)
    require(isinstance(value, str), "base_digest")
    hash_value(value)
    return value


def oci_output(path: Path) -> str:
    value = io.StringIO(newline="")
    csv.writer(value).writerow(("type=oci", "dest=" + str(path)))
    return value.getvalue().rstrip("\r\n")


def npm_argv(args: list[str], platform: str | None = None) -> list[str]:
    executable = shutil.which("npm")
    node = shutil.which("node")
    require(executable is not None and node is not None, "node_tooling_missing")
    if (platform or os.name) == "nt":
        cli = Path(executable).parent / "node_modules/npm/bin/npm-cli.js"
        require(cli.is_file(), "npm_cli_missing")
        return [node, str(cli), *args]
    return [executable, *args]


def prepare(
    root: Path,
    source: str,
    output: Path,
    platform: str,
    builder: str,
    previous: tuple[Bundle, ...],
    evidence: str,
) -> Bundle:
    require(not output.exists() and output.parent.is_dir(), "output_exists")
    require(platform in ("linux/amd64", "linux/arm64") and bool(builder), "build_platform")
    source_sha(source)
    Frontend.validate_evidence(evidence)
    with tempfile.TemporaryDirectory(prefix="ww-build-", dir=output.parent) as temp:
        temporary = Path(temp)
        context = temporary / "source"
        export(root, source, context)
        native = sys.version.split()[0]
        node = command(["node", "--version"], context, 30)
        npm = command(npm_argv(["--version"]), context, 30)
        uv = command(["uv", "--version"], context, 30)
        buildx = command(["docker", "buildx", "version"], context, 30)
        resolved = tuple(resolve(image, context) for image in BASES)
        tools = Toolchain(native, node, npm, uv, buildx, platform, resolved)
        tools.validate()
        command(npm_argv(["ci"]), context / "webapp")
        command(npm_argv(["run", "build"]), context / "webapp")
        dist = context / "webapp/dist"
        html = (dist / "index.html").read_text(encoding="utf-8")
        require("</head>" in html and "ww-source-revision" not in html, "frontend_index")
        (dist / "index.html").write_text(
            html.replace(
                "</head>", '<meta name="ww-source-revision" content="' + source + '"></head>'
            ),
            encoding="utf-8",
        )
        files = tree(dist)
        index = next(f.sha256 for f in files if f.path == "index.html")
        history = schema_history(context)
        head = history.pop("head")
        accepted = ("20261210_whois_intents", head)
        require(all(h in history for h in accepted), "compiled_schema_profile")
        retained = [Frontend(source, index, "webapp-v1", evidence)]
        for old in previous:
            require(
                old.manifest.payload.intent_protocol == 1
                and head in old.manifest.payload.compatible_heads,
                "previous_incompatible",
            )
            for item in old.manifest.payload.retained:
                if item not in retained:
                    retained.append(item)
        payload = Payload(
            1,
            source,
            file_hash(context / "uv.lock"),
            file_hash(context / "webapp/package-lock.json"),
            head,
            history[head],
            accepted,
            (head,),
            tuple(History(h, history[h]) for h in accepted),
            "ww-intents1-freshness1",
            files,
            tuple(retained),
            1,
            1,
            1,
            1,
            ADAPTER,
        )
        # Exercise the same closed nested reader as every later consumer BEFORE
        # the heavy image build; dataclass construction alone does not recurse.
        payload = Payload.read(payload.data())
        build = temporary / "bundle"
        build.mkdir()
        shutil.copytree(dist, build / "frontend")
        (build / "payload.json").write_bytes(canonical(payload.data()))
        (context / "src/_release_payload.json").write_bytes(canonical(payload.data()))
        metadata = {
            "APP_VERSION": tomllib.loads((context / "pyproject.toml").read_text())["project"][
                "version"
            ],
            "GIT_COMMIT": source,
            "GIT_COMMIT_SHORT": source[:7],
            "GIT_BRANCH": "sealed",
            "GIT_TAG": "",
            "BUILD_TIME": utc_now(),
            "RELEASE_PAYLOAD": payload.identity,
            "RELEASE_RUNTIME_ADAPTER": ADAPTER,
        }
        (context / "src/_build_info.py").write_text(
            "\n".join(k + " = " + repr(v) for k, v in metadata.items()) + "\n"
        )
        runtime_context(context)
        dockerfile = context / "Dockerfile"
        content = dockerfile.read_text()
        require(content.startswith("# syntax=docker/dockerfile:1.7\n"), "dockerfile_frontend")
        dockerfile.write_text(
            content.replace(
                "# syntax=docker/dockerfile:1.7", "# syntax=" + BASES[2] + "@" + resolved[2], 1
            )
        )
        command(
            [
                "docker",
                "buildx",
                "build",
                "--progress=plain",
                "--builder",
                builder,
                "--platform",
                platform,
                "--provenance=false",
                "--build-arg",
                "PYTHON_IMAGE=" + BASES[0] + "@" + resolved[0],
                "--build-arg",
                "UV_IMAGE=" + BASES[1] + "@" + resolved[1],
                "--label",
                "org.opencontainers.image.revision=" + source,
                "--label",
                "ww.release.payload=" + payload.identity,
                "--label",
                "ww.release.runtime-adapter=" + ADAPTER,
                "--output",
                oci_output(build / "backend.oci.tar"),
                ".",
            ],
            context,
        )
        image = inspect_oci(build / "backend.oci.tar", platform, payload.identity, source)
        (build / "provenance").mkdir()
        (build / "provenance/build.json").write_bytes(
            canonical({"toolchain": tools.data(), "source": source, "payload": payload.identity})
        )
        manifest = Manifest(
            1,
            payload,
            tools,
            file_hash(build / "backend.oci.tar"),
            (build / "backend.oci.tar").stat().st_size,
            image.unpacked,
            image.manifest,
            image.config,
            file_hash(build / "provenance/build.json"),
            utc_now(),
            "",
            RuntimeIdentity(ADAPTER, image.manifest),
            len(image.manifest_bytes),
        )
        manifest = dataclasses.replace(manifest, release=manifest.identity)
        manifest.validate()
        (build / "manifest.json").write_bytes(canonical(manifest.data()))
        Bundle.open(build)
        shutil.move(build, output)
    return Bundle.open(output)
