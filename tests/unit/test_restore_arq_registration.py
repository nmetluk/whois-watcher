"""Installed ARQ0.28 constructor, including same-name cron overwrite semantics."""

from arq.worker import Worker, func

from src.tasks.arq_config import WorkerSettings
from src.tasks.backup_postgres import backup_postgres
from src.tasks.restore_drill import restore_drill


async def test_actual_direct_and_cron_registry_and_all_job_marker_coupling():
    direct = {func(f).name: func(f) for f in WorkerSettings.functions}
    cron = {job.name: job for job in WorkerSettings.cron_jobs}
    for mapping in (direct, cron):
        assert mapping["backup_postgres"].coroutine is backup_postgres
        assert mapping["backup_postgres"].timeout_s == 660
        assert mapping["restore_drill"].coroutine is restore_drill
        assert mapping["restore_drill"].timeout_s == 960
        assert mapping["restore_drill"].max_tries == 1
    assert cron["backup_postgres"].minute == {0}
    assert cron["restore_drill"].hour == 2 and cron["restore_drill"].minute == 30
    assert cron["restore_drill"].run_at_startup is False
    assert WorkerSettings.job_timeout == 60
    for name, function in direct.items():
        if name not in ("backup_postgres", "restore_drill"):
            assert function.timeout_s is None
    worker = Worker(
        WorkerSettings.functions,
        cron_jobs=WorkerSettings.cron_jobs,
        queue_name="owned-metadata-only",
        job_timeout=WorkerSettings.job_timeout,
        handle_signals=False,
    )
    assert worker.functions["backup_postgres"] is cron["backup_postgres"]
    assert worker.functions["restore_drill"] is cron["restore_drill"]
    # This applies to ALL jobs even default-off; it is not unchanged old70s
    # crash recovery. No Redis connection, Worker.main or cron dispatch here.
    assert worker.in_progress_timeout_s == 970
    assert worker._pool is None
