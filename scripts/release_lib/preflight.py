"""Conservative device-grouped space gate; no allocation/exhaustion experiment."""

import shutil
from pathlib import Path

from scripts.release_lib.bundle import Bundle
from scripts.release_lib.contracts import require


def disk(bundle: Bundle, paths: tuple[Path, ...]) -> None:
    static = sum(f.size for f in bundle.manifest.payload.files)
    amounts = (
        bundle.manifest.archive_size,
        bundle.manifest.archive_size,
        static * 2,
        bundle.manifest.archive_size + bundle.oci.unpacked,
    )
    grouped: dict[int, tuple[Path, int]] = {}
    for path, amount in zip(paths, amounts, strict=True):
        require(path.is_dir() and not path.is_symlink(), "space_path")
        device = path.stat().st_dev
        prior = grouped.get(device, (path, 0))
        grouped[device] = (path, prior[1] + amount)
    for path, amount in grouped.values():
        require(
            shutil.disk_usage(path).free >= (amount * 6 + 4) // 5 + 2 * 1024**3,
            "space_insufficient",
        )
