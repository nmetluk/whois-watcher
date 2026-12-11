"""One read-only historical CI inventory. Never deletes/signals/enters a namespace."""

from __future__ import annotations

import ast
import json
import os
import re
from datetime import datetime
from pathlib import Path

SOURCE = "8d6848fb7da4f3c27cecc2ba735b9eeae09daa26"
START = datetime.fromisoformat("2026-12-11T06:49:12+00:00").timestamp()
END = datetime.fromisoformat("2026-12-11T07:09:30+00:00").timestamp()
KIT_HASH = "9a7693963bf3f3e8b77a6077ede843f7b6d77a5cad2d6cf35da116731d440aeb"


def small(path: Path, root: Path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 65536:
        return None
    if any(p.is_symlink() for p in path.parents if p.is_relative_to(root)):
        return None
    with path.open("rb") as source:
        value = source.read(65537)
    return value if len(value) <= 65536 else None


def source_matches(root: Path) -> bool:
    candidates = list(root.glob("pytest/test_owned_real_image*/app-bundle/manifest.json"))
    candidates += list(
        root.glob("pytest/test_owned_real_image*/ww-build-*/source/src/_build_info.py")
    )
    if len(candidates) > 8:
        raise ValueError("historical_metadata_cap")
    for path in candidates:
        raw = small(path, root)
        if raw is None:
            continue
        if path.name == "manifest.json":
            value = json.loads(raw)
            if value.get("payload", {}).get("source") == SOURCE:
                return True
        else:
            for node in ast.parse(raw).body:
                if (
                    isinstance(node, ast.Assign)
                    and any(isinstance(v, ast.Name) and v.id == "GIT_COMMIT" for v in node.targets)
                    and ast.literal_eval(node.value) == SOURCE
                ):
                    return True
    return False


def inspect(parent: Path) -> None:
    count = matched = 0
    for root in parent.iterdir():
        if not re.fullmatch(r"ww-release-[a-zA-Z0-9_]{8}", root.name):
            continue
        count += 1
        if count > 64:
            print("Historical CI inventory truncated; absence is not proved", flush=True)
            break
        if root.is_symlink() or not root.is_dir() or root.stat().st_uid != os.getuid():
            continue
        file = root / "namespace.json"
        raw = small(file, root)
        if raw is None or not START <= file.stat().st_mtime <= END:
            continue
        metadata = json.loads(raw)
        if metadata.get("kit_hash") != KIT_HASH or not re.fullmatch(
            r"[0-9a-f]{32}", metadata.get("nonce", "")
        ):
            continue
        if not source_matches(root):
            continue
        ready = small(root / "namespace-ready.json", root)
        namespace = json.loads(ready).get("pidns") if ready else None
        pids, unchecked, scanned = [], 0, 0
        if isinstance(namespace, str) and re.fullmatch(r"pid:\[[0-9]+\]", namespace):
            for proc in Path("/proc").iterdir():
                if not proc.name.isdecimal():
                    continue
                scanned += 1
                if scanned > 4096:
                    unchecked += 1
                    break
                try:
                    if os.readlink(proc / "ns/pid") == namespace:
                        pids.append(int(proc.name))
                except OSError:
                    unchecked += 1
        matched += 1
        print(
            "Historical CI read-only metadata:",
            json.dumps(
                {
                    "source": SOURCE,
                    "directory": root.name,
                    "namespace": namespace,
                    "namespace_clean_marker": (root / "namespace-clean.json").is_file(),
                    "allocation_registry": any(
                        (root / "sandboxes").glob("sandbox-*/allocation.json")
                    ),
                    "namespace_pids_observed": pids,
                    "proc_entries_unchecked": unchecked,
                    "deleted": False,
                    "signalled": False,
                },
                sort_keys=True,
            ),
            flush=True,
        )
    print(
        "Historical CI source/window matched roots:",
        matched,
        "(read-only; no absence guarantee)",
        flush=True,
    )
