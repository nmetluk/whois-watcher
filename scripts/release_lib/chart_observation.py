"""Bounded observations only: captured result bytes never acknowledge a child."""

from __future__ import annotations

import os
import stat
from pathlib import Path
from typing import TypedDict

from scripts.release_lib.contracts import ChartProof, probe_packet
from scripts.release_lib.probe_observation import exact

TIMING_PREFIX = b"OWNED_CHART_TIMING:"
STAGES = (
    "driver_enter",
    "worker_create",
    "worker_created",
    "queued",
    "worker_run",
    "job_start",
    "photo_decoded",
    "job_end",
    "worker_return",
    "proof_written",
    "loop_closed",
)


class Timing(TypedDict):
    stage: str
    from_controller_ms: int | None
    from_first_helper_ms: int | None
    process_cpu_ms: int


class ChartObservation(TypedDict):
    version: int
    runner_acknowledged: bool
    controller_elapsed_ms: int
    final_record: str
    capture_state: str
    stages: list[str]
    failures: list[dict[str, object]]
    timings: list[Timing]


def chart_observation(
    raw: bytes, job: str, queue: str, started_ns: int, finished_ns: int, acknowledged: bool
) -> ChartObservation:
    value: ChartObservation = {
        "version": 1,
        "runner_acknowledged": acknowledged,
        "controller_elapsed_ms": max(0, finished_ns - started_ns) // 1_000_000,
        "final_record": "missing",
        "capture_state": "read",
        "stages": [],
        "failures": [],
        "timings": [],
    }
    if len(raw) > 16 * 1024**2:
        value["final_record"] = "capture_oversize"
        value["capture_state"] = "oversize"
        return value
    prefix = b"OWNED_CHART_FIRST_USE:"
    records = []
    first_ns: int | None = None
    for line in raw.splitlines():
        if len(value["stages"]) < 16 and line in {
            b"OWNED_CHART_STAGE:" + stage.encode() for stage in STAGES
        }:
            value["stages"].append(line.decode("ascii"))
        if len(value["failures"]) < 2 and line.startswith(b"OWNED_CHART_FIRST_USE_ERROR:"):
            value["failures"].append(
                error_observation(line[len(b"OWNED_CHART_FIRST_USE_ERROR:") :])
            )
        if line.startswith(prefix) and len(records) < 2:
            records.append(line[len(prefix) :])
        if line.startswith(TIMING_PREFIX) and len(line) <= 512 and len(value["timings"]) < 16:
            try:
                packet = probe_packet(line[len(TIMING_PREFIX) :])
                if set(packet) != {"version", "stage", "monotonic_ns", "cpu_ns"}:
                    continue
                ns, cpu = packet["monotonic_ns"], packet["cpu_ns"]
                if not (
                    exact(packet["version"], int)
                    and packet["version"] == 1
                    and packet["stage"] in STAGES
                    and exact(ns, int)
                    and 0 < ns < 2**63
                    and exact(cpu, int)
                    and 0 <= cpu < 2**63
                ):
                    continue
                if first_ns is None:
                    first_ns = ns
                value["timings"].append(
                    {
                        "stage": packet["stage"],
                        # No clock-domain assumption becomes a readiness predicate.
                        "from_controller_ms": (
                            (ns - started_ns) // 1_000_000
                            if started_ns <= ns <= finished_ns
                            else None
                        ),
                        "from_first_helper_ms": (
                            (ns - first_ns) // 1_000_000 if ns >= first_ns else None
                        ),
                        "process_cpu_ms": cpu // 1_000_000,
                    }
                )
            except Exception:
                pass  # Unknown/malformed/arbitrary data is never echoed.
    if len(records) > 1:
        value["final_record"] = "multiple"
    elif records:
        try:
            proof = ChartProof.read(probe_packet(records[0]))
            value["final_record"] = (
                "valid_bound" if proof.job == job and proof.queue == queue else "foreign_binding"
            )
        except Exception:
            value["final_record"] = "invalid"
    return value


def error_observation(raw: bytes) -> dict[str, object]:
    from scripts.release_lib.probe_observation import KINDS

    try:
        if len(raw) > 4096:
            return {"record": "invalid"}
        packet = probe_packet(raw)
        codes = {
            "chart_missing_send",
            "chart_task_failed",
            "chart_first_use_budget",
            "chart_missing_proof",
            "chart_expected_photo",
            "chart_expected_send",
            "chart_job_timeout",
            "chart_enqueue",
            "chart_queue_not_empty",
            "chart_preloaded",
            "chart_cache_environment",
            "chart_prepared_cache",
            "chart_first_job",
            "chart_job_end",
            "chart_duplicate_driver",
            "chart_admin_eligibility",
            "chart_queue",
        }
        result: dict[str, object] = {"record": "present"}
        for key in ("kind", "taskError", "workerError"):
            token = packet[key]
            result[key] = token if token is None or token in KINDS else "other"
        result["code"] = packet["code"] if packet["code"] in codes else "unclassified"
        for key in ("completed", "failed", "timeoutMs", "photos", "elapsedMs"):
            number = packet[key]
            if number is not None and not (exact(number, int) and 0 <= number <= 60000):
                return {"record": "invalid"}
            result[key] = number
        if not exact(packet["cold"], bool):
            return {"record": "invalid"}
        result["cold"] = packet["cold"]
        return result
    except Exception:
        return {"record": "invalid"}


def capture_chart(
    path: Path, job: str, queue: str, started_ns: int, finished_ns: int
) -> ChartObservation:
    """One descriptor and one bounded read; never substitute absent bytes for EOF."""
    value = chart_observation(b"", job, queue, started_ns, finished_ns, False)
    cap = 16 * 1024**2
    fd = -1
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW)
        observed = os.fstat(fd)
        if not stat.S_ISREG(observed.st_mode):
            value.update(capture_state="unreadable", final_record="capture_unavailable")
            return value
        if observed.st_size > cap:
            value.update(capture_state="oversize", final_record="capture_oversize")
            return value
        with os.fdopen(fd, "rb") as source:
            fd = -1  # fdopen owns and closes it, including read/parse errors.
            raw = source.read(cap + 1)
        return chart_observation(raw, job, queue, started_ns, finished_ns, False)
    except FileNotFoundError:
        value.update(capture_state="absent", final_record="capture_unavailable")
        return value
    except Exception:
        value.update(capture_state="unreadable", final_record="capture_unavailable")
        return value
    finally:
        if fd >= 0:
            os.close(fd)
