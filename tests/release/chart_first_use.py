"""Owned-only real existing ARQ chart job; no renderer substitute or prepared cache."""

from __future__ import annotations

import asyncio
import logging
import math
import os
import sys
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from aiogram.types import BufferedInputFile
from arq import create_pool
from arq.connections import RedisSettings
from arq.worker import create_worker

from scripts.release_lib.contracts import ChartProof, ReleaseError, canonical, digest, require
from src.config.settings import get_settings
from src.tasks.arq_config import WorkerSettings

PREFIX = "OWNED_CHART_FIRST_USE:"
ERROR_PREFIX = "OWNED_CHART_FIRST_USE_ERROR:"


@dataclass
class Observation:
    queue: str
    job: str
    started: float | None = None
    elapsed_ms: int | None = None
    cold: bool = False
    photos: int = 0
    png: tuple[str, int, int, int] | None = None
    chat: int | None = None
    caption: str | None = None
    task_error: str | None = None
    worker_error: str | None = None


_active: Observation | None = None


def stage(name: str) -> None:
    # Fixed stage token only; no payload, settings, job IDs or arbitrary errors.
    print("OWNED_CHART_STAGE:" + name, flush=True)
    print(
        "OWNED_CHART_TIMING:"
        + canonical(
            {
                "version": 1,
                "stage": name,
                "monotonic_ns": time.monotonic_ns(),
                "cpu_ns": time.process_time_ns(),
            }
        ).decode(),
        flush=True,
    )


def current() -> Observation:
    require(_active is not None, "unplanned_offline_photo")
    assert _active is not None
    return _active


class TaskFailureObserver(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if record.exc_info and record.exc_info[0] is not None:
            if record.name.startswith("arq."):
                current().worker_error = record.exc_info[0].__name__
            else:
                current().task_error = record.exc_info[0].__name__


async def job_start(ctx: dict[str, object]) -> None:
    value = current()
    require(ctx["job_id"] == value.job and value.started is None, "chart_first_job")
    require(
        "matplotlib" not in sys.modules and "matplotlib.pyplot" not in sys.modules,
        "chart_preloaded",
    )
    require(
        not any(
            os.environ.get(key) for key in ("MPLCONFIGDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME")
        ),
        "chart_cache_environment",
    )
    require(
        not any(
            Path(path).exists() for path in ("/app/.config/matplotlib", "/app/.cache/matplotlib")
        ),
        "chart_prepared_cache",
    )
    value.started, value.cold = time.monotonic(), True
    stage("job_start")


def decoded(photo: BufferedInputFile) -> tuple[str, int, int, int]:
    from PIL import Image

    data = photo.data
    require(1000 <= len(data) <= 16 * 1024**2, "chart_png_bytes")
    with Image.open(BytesIO(data)) as image:
        require(
            image.format == "PNG" and 1000 <= image.width <= 4096 and 700 <= image.height <= 4096,
            "chart_normal_png",
        )
        image.load()  # Real decode; the small fallback cannot pass these dimensions.
        return digest(data), len(data), image.width, image.height


async def record_photo(
    photo: BufferedInputFile, chat: int | str, caption: str | None
) -> tuple[int, int]:
    value = current()
    require(
        value.started is not None and value.photos == 0 and isinstance(photo, BufferedInputFile),
        "chart_expected_photo",
    )
    require(
        chat == -100123 and caption == "📈 Daily graphs (last 14 days, 21:00 MSK)",
        "chart_expected_send",
    )
    value.png = await asyncio.to_thread(decoded, photo)
    value.photos += 1
    stage("photo_decoded")
    value.chat, value.caption = int(chat), caption
    return value.png[2], value.png[3]


async def job_end(ctx: dict[str, object]) -> None:
    value = current()
    require(ctx["job_id"] == value.job and value.started is not None, "chart_job_end")
    assert value.started is not None
    value.elapsed_ms = math.ceil((time.monotonic() - value.started) * 1000)
    require(value.photos == 1 and value.png is not None, "chart_missing_send")
    require(value.task_error is None and value.worker_error is None, "chart_task_failed")
    require(0 < value.elapsed_ms <= 60000, "chart_first_use_budget")
    stage("job_end")


def run(queue_name: str, job_id: str) -> None:
    global _active
    stage("driver_enter")
    require(_active is None, "chart_duplicate_driver")
    require(get_settings().admin_channel_id == -100123, "chart_admin_eligibility")
    require(queue_name == "arq:queue", "chart_queue")
    _active = Observation(queue_name, job_id)
    # All real functions/cron objects AND the default queue are retained. The
    # fresh owned Redis has no consumers/business fixture yet; one oldest queued
    # chart job and max_burst_jobs1 bound this synthetic execution.
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    stage("worker_create")
    worker = create_worker(
        WorkerSettings,
        burst=True,
        max_burst_jobs=1,
        on_job_start=job_start,
        on_job_end=job_end,
    )
    stage("worker_created")
    require(worker.job_timeout_s == 60 and WorkerSettings.job_timeout == 60, "chart_job_timeout")

    async def enqueue() -> None:
        pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
        try:
            require(await pool.zcard(queue_name) == 0, "chart_queue_not_empty")
            job = await pool.enqueue_job(
                "daily_graph_report", _queue_name=queue_name, _job_id=job_id
            )
            require(job is not None and job.job_id == job_id, "chart_enqueue")
            stage("queued")
        finally:
            await pool.aclose()

    handler = TaskFailureObserver()
    logger = logging.getLogger("src.tasks.daily_graph_report")
    logger.addHandler(handler)
    worker_logger = logging.getLogger("arq.worker")
    worker_logger.addHandler(handler)
    try:
        worker.loop.run_until_complete(enqueue())
        stage("worker_run")
        worker.run()  # Actual Worker.run/close, existing callable, real collector/renderer/send.
        stage("worker_return")
        value = current()
        require(
            value.png is not None
            and value.elapsed_ms is not None
            and value.chat is not None
            and value.caption is not None,
            "chart_missing_proof",
        )
        assert value.png is not None and value.elapsed_ms is not None
        assert value.chat is not None and value.caption is not None
        proof = ChartProof(
            1,
            job_id,
            queue_name,
            value.cold,
            int(worker.job_timeout_s * 1000),
            value.elapsed_ms,
            worker.jobs_complete,
            worker.jobs_failed,
            value.photos,
            "PNG",
            *value.png,
            value.chat,
            value.caption,
        )
        proof.validate()
        print(PREFIX + canonical(proof.data()).decode(), flush=True)
        stage("proof_written")
    except BaseException as error:
        value = current()
        print(
            ERROR_PREFIX
            + canonical(
                {
                    "kind": type(error).__name__,
                    "code": str(error) if isinstance(error, ReleaseError) else None,
                    "taskError": value.task_error,
                    "workerError": value.worker_error,
                    "completed": worker.jobs_complete,
                    "failed": worker.jobs_failed,
                    "timeoutMs": int(worker.job_timeout_s * 1000),
                    "photos": value.photos,
                    "elapsedMs": value.elapsed_ms,
                    "cold": value.cold,
                }
            ).decode(),
            flush=True,
        )
        raise
    finally:
        logger.removeHandler(handler)
        worker_logger.removeHandler(handler)
        _active = None
        worker.loop.close()
        asyncio.set_event_loop(None)
        stage("loop_closed")
