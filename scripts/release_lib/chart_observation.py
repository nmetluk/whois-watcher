"""Bounded observations only: captured result bytes never acknowledge a child."""

from __future__ import annotations

from typing import TypedDict

from scripts.release_lib.contracts import ChartProof, probe_packet
from src.release_ipc import exact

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
    timings: list[Timing]


def chart_observation(
    raw: bytes, job: str, queue: str, started_ns: int, finished_ns: int, acknowledged: bool
) -> ChartObservation:
    value: ChartObservation = {
        "version": 1,
        "runner_acknowledged": acknowledged,
        "controller_elapsed_ms": max(0, finished_ns - started_ns) // 1_000_000,
        "final_record": "missing",
        "timings": [],
    }
    if len(raw) > 16 * 1024**2:
        value["final_record"] = "capture_oversize"
        return value
    prefix = b"OWNED_CHART_FIRST_USE:"
    records = []
    first_ns: int | None = None
    for line in raw.splitlines():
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
