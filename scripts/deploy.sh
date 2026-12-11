#!/usr/bin/env bash
# Legacy convenience wrapper. The mandatory cross-platform path is release.py.
set -euo pipefail
exec python3 "$(dirname "$0")/release.py" "$@"
