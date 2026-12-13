"""The native oracle must prove a cold real send, exact helper identity and old caps."""

import json
from unittest.mock import create_autospec

import pytest

from scripts.release_lib import runner
from scripts.release_lib.contracts import ChartProof, ReleaseError, canonical
from scripts.release_lib.native import Native
from scripts.release_lib.owned import OwnedSandbox
from scripts.release_lib.state import Store
from tests.release_helpers import bundle
from tests.unit.test_release_portable import target


@pytest.mark.parametrize("observation_output_lost", [False, True])
@pytest.mark.parametrize(
    "broken",
    [
        None,
        "cpu",
        "memory",
        "pids",
        "foreign",
        "image",
        "running",
        "exit",
        "no_photo",
        "late",
        "placeholder",
        "foreign_job",
        "missing",
        "stages_only",
        "cache",
    ],
)
def test_native_first_chart_checks_real_outcome_and_never_removes_unproven_helper(
    tmp_path, monkeypatch, broken, observation_output_lost
):
    if observation_output_lost:
        import builtins

        original_print = builtins.print

        def print_observation(*args, **kwargs):
            if args and args[0] == "Owned chart observation:":
                raise BrokenPipeError("controlled closed observation sink")
            return original_print(*args, **kwargs)

        monkeypatch.setattr(builtins, "print", print_observation)
    artifact = bundle(tmp_path)
    adapter = Native(target(tmp_path), Store(tmp_path / "private"))
    monkeypatch.setattr(
        adapter, "compose", create_autospec(adapter.compose, return_value=["docker", "compose"])
    )
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.run_ids = "a" * 32, "own-project", set()
    saved, values = [], {}
    sandbox._save = create_autospec(
        sandbox._save, side_effect=lambda: saved.append(tuple(sandbox.run_ids))
    )

    def execute(args, operation, timeout, *, container=None, **kwargs):
        assert len(saved) == 1 and len(saved[0]) == 1
        [run] = saved[0]
        assert operation == "chart_first" and timeout == 120
        assert container == "ww-release-" + run + "-chart_first"
        assert args[args.index("-e") + 1] == "ADMIN_CHANNEL_ID=-100123"
        proof = ChartProof(
            1,
            args[-1],
            args[-2],
            True,
            60000,
            1234,
            1,
            0,
            1,
            "PNG",
            "sha256:" + "b" * 64,
            50000,
            1400,
            900,
            -100123,
            "📈 Daily graphs (last 14 days, 21:00 MSK)",
        ).data()
        values["item"] = {
            "Id": "c" * 64,
            "Name": "/" + container,
            "Image": artifact.manifest.runtime_identity.id,
            "State": {"Running": False, "ExitCode": 0},
            "Config": {
                "Labels": {
                    "ww.release.run": run,
                    "ww.release.sandbox": sandbox.owner,
                    "com.docker.compose.project": sandbox.project,
                    "com.docker.compose.service": "worker",
                    "com.docker.compose.oneoff": "True",
                },
                "Env": ["ADMIN_CHANNEL_ID=-100123"],
            },
            "HostConfig": {"NanoCpus": 250000000, "Memory": 384 * 1024**2, "PidsLimit": 128},
        }
        item = values["item"]
        if broken == "cpu":
            item["HostConfig"]["NanoCpus"] = 1000000000
        if broken == "memory":
            item["HostConfig"]["Memory"] = 512 * 1024**2
        if broken == "pids":
            item["HostConfig"]["PidsLimit"] = 256
        if broken == "foreign":
            item["Config"]["Labels"]["ww.release.run"] = "foreign"
        if broken == "image":
            item["Image"] = "sha256:" + "d" * 64
        if broken == "running":
            item["State"]["Running"] = True
        if broken == "exit":
            item["State"]["ExitCode"] = 1
        if broken == "cache":
            item["Config"]["Env"].append("MPLCONFIGDIR=/prepared")
        if broken == "no_photo":
            proof["photos"] = 0  # ARQ completed1 is insufficient.
        if broken == "late":
            proof["elapsed_ms"] = 60001
        if broken == "placeholder":
            proof["width"], proof["height"] = 640, 480
        if broken == "foreign_job":
            proof["job"] = "ww-chart-" + "e" * 32
            proof["queue"] = "arq:queue"
        if broken == "missing":
            return b"ARQ success None\n"
        if broken == "stages_only":
            return b"OWNED_CHART_STAGE:worker_return\n"
        return b"OWNED_CHART_FIRST_USE:" + canonical(proof)

    constructor = create_autospec(runner.Runner)
    constructor.return_value.execute.side_effect = execute
    monkeypatch.setattr(runner, "Runner", constructor)

    def command(args, timeout=120):
        if args[:2] == ["docker", "inspect"]:
            return json.dumps([values["item"]]).encode()
        assert args == ["docker", "rm", "c" * 64]
        return ("c" * 64).encode()

    sandbox.command = create_autospec(sandbox.command, side_effect=command)
    if broken is None:
        result = sandbox.first_chart(adapter, artifact)
        assert result.photos == 1 and result.completed == 1 and result.elapsed_ms == 1234
        assert sandbox.command.call_args_list[-1].args[0] == ["docker", "rm", "c" * 64]
    else:
        codes = {
            "cpu": "chart_helper_caps",
            "memory": "chart_helper_caps",
            "pids": "chart_helper_caps",
            "foreign": "chart_helper_identity",
            "image": "chart_helper_identity",
            "running": "chart_helper_identity",
            "exit": "chart_helper_identity",
            "no_photo": "chart_send",
            "late": "chart_first_use_budget",
            "placeholder": "chart_normal_png",
            "foreign_job": "chart_job_binding",
            "missing": "chart_missing_proof",
            "stages_only": "chart_missing_proof",
            "cache": "chart_cache_environment",
        }
        with pytest.raises(ReleaseError, match=codes[broken]):
            sandbox.first_chart(adapter, artifact)
        assert all(call.args[0][1] != "rm" for call in sandbox.command.call_args_list)
    constructor.return_value.execute.assert_called_once()


async def test_real_photo_transport_failure_after_reception_cannot_pass_oracle(monkeypatch):
    import asyncio
    import logging
    import sys
    import time

    from src.config.settings import Settings
    from src.tasks import daily_graph_report as report
    from tests.release import chart_first_use as driver
    from tests.release.offline_entry import create_bot

    monkeypatch.setitem(sys.modules, "chart_first_use", driver)
    observation = driver.Observation(
        "arq:queue", "ww-chart-" + "a" * 32, started=time.monotonic(), cold=False
    )
    monkeypatch.setattr(driver, "_active", observation)
    observer = driver.TaskFailureObserver()
    logger = logging.getLogger("src.tasks.daily_graph_report")
    logger.addHandler(observer)
    monkeypatch.setattr(
        report,
        "get_settings",
        create_autospec(
            report.get_settings, return_value=Settings(_env_file=None, admin_channel_id=-100123)
        ),
    )
    monkeypatch.setattr(
        report,
        "_collect_daily_series",
        create_autospec(
            report._collect_daily_series,
            return_value={key: [] for key in ("lookups", "active", "new_domains", "notifications")},
        ),
    )
    bot = create_bot("123456:owned-release-synthetic-token")
    original = bot.session.make_request

    async def transport(bot, method, timeout=None):
        value = await original(bot, method, timeout)
        if method.__api_method__ == "sendPhoto":
            raise ConnectionError("controlled failure after actual typed photo reception")
        return value

    monkeypatch.setattr(
        bot.session, "make_request", create_autospec(original, side_effect=transport)
    )
    try:
        await report.daily_graph_report(
            {"bot": bot}
        )  # Existing task catches Exception/returns None.
        assert observation.photos == 1 and observation.png is not None  # Real decoded PNG arrived.
        assert observation.task_error == "ConnectionError"
        with pytest.raises(ReleaseError, match="chart_task_failed"):
            await driver.job_end({"job_id": observation.job})
    finally:
        logger.removeHandler(observer)
        await bot.session.close()
    await asyncio.sleep(0)


@pytest.mark.parametrize("final", ["missing", "valid", "invalid", "multiple"])
def test_unknown_chart_operation_reports_only_fixed_stages_and_preserves_failure(
    tmp_path, monkeypatch, capsys, final
):
    artifact = bundle(tmp_path)
    adapter = Native(target(tmp_path), Store(tmp_path / "private"))
    monkeypatch.setattr(
        adapter, "compose", create_autospec(adapter.compose, return_value=["docker", "compose"])
    )
    sandbox = object.__new__(OwnedSandbox)
    sandbox.owner, sandbox.project, sandbox.run_ids = "a" * 32, "own-project", set()
    sandbox._save = create_autospec(sandbox._save)
    failure = ReleaseError("native_outcome_unknown")

    def execute(args, operation, timeout, *, container=None, **kwargs):
        [run] = sandbox.run_ids
        assert timeout == 120 and operation == "chart_first"
        notes = [
            b"OWNED_CHART_STAGE:driver_enter",
            b"OWNED_CHART_STAGE:job_start",
            b"OWNED_CHART_STAGE:private-sentinel",
            b"unstructured-private-sentinel",
        ]
        notes.extend([b"OWNED_CHART_STAGE:job_start"] * 20)
        if final != "missing":
            proof = ChartProof(
                1,
                args[-1],
                args[-2],
                True,
                60000,
                30000,
                1,
                0,
                1,
                "PNG",
                "sha256:" + "b" * 64,
                50000,
                1400,
                900,
                -100123,
                "📈 Daily graphs (last 14 days, 21:00 MSK)",
            )
            record = b"OWNED_CHART_FIRST_USE:" + (
                canonical(proof.data()) if final != "invalid" else b"{}"
            )
            notes.extend([record] * (2 if final == "multiple" else 1))
        (adapter.store.runs / (run + "-chart_first.stdout")).write_bytes(b"\n".join(notes) + b"\n")
        raise failure

    constructor = create_autospec(runner.Runner)
    constructor.return_value.execute.side_effect = execute
    monkeypatch.setattr(runner, "Runner", constructor)
    sandbox.command = create_autospec(
        sandbox.command, side_effect=RuntimeError("controlled metadata unavailable")
    )
    with pytest.raises(ReleaseError) as caught:
        sandbox.first_chart(adapter, artifact)
    assert caught.value is failure
    output = capsys.readouterr().out
    assert "OWNED_CHART_STAGE:driver_enter" in output
    assert "OWNED_CHART_STAGE:job_start" in output
    assert "private-sentinel" not in output
    observation = json.loads(output.split("Owned chart observation: ", 1)[1].splitlines()[0])
    assert observation["runner_acknowledged"] is False
    assert observation["final_record"] == ("valid_bound" if final == "valid" else final)
    assert output.count("Owned chart captured stage:") == 16
    assert sandbox.command.call_count == 1
    assert sandbox.command.call_args.args[0][:2] == ["docker", "inspect"]
