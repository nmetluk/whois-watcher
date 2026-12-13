"""Offline shipping metadata, independent workflow inventory and public consumers."""

from dataclasses import replace
from pathlib import Path
from unittest.mock import create_autospec, patch

import pytest
import yaml

from scripts.release_lib import drill_authorization
from scripts.release_lib.contracts import ReleaseError
from scripts.release_lib.engine import Engine
from scripts.release_lib.gates import CORE_CHECKS, SourceGate
from tests.release_helpers import SOURCE, bundle
from tests.unit.test_release_state import controls

# Deliberately independent of the production policy: deleting a policy entry must fail.
REQUIRED = (
    "Lint, type-check, tests",
    "WebApp build",
    "WebApp browser scenarios",
    "Release contract",
    "Restore drill contract",
    "Validate handoff tasks",
)
NEW = ("WebApp browser scenarios", "Restore drill contract")


def check(name, identifier, **changes):
    return {
        "id": identifier,
        "name": name,
        "head_sha": SOURCE,
        "app": {"slug": "github-actions"},
        "status": "completed",
        "conclusion": "success",
        **changes,
    }


def successes():
    return [check(name, i + 1) for i, name in enumerate(REQUIRED)]


def page(rows, total=None):
    return {"total_count": len(rows) if total is None else total, "check_runs": rows}


def gate_with(monkeypatch, *pages):
    gate = SourceGate()
    api = create_autospec(
        gate.api,
        side_effect=[
            {"status": "ahead"},
            [{"merged_at": "recorded", "base": {"ref": "main"}}],
            *pages,
        ],
    )
    monkeypatch.setattr(gate, "api", api)
    return gate, api


def test_policy_matches_actual_unconditional_workflow_jobs():
    root = Path(__file__).resolve().parents[2]
    actual = set()
    for filename in ("ci.yml", "handoff-validate.yml"):
        workflow = yaml.safe_load((root / ".github/workflows" / filename).read_text())
        for job in workflow["jobs"].values():
            if "if" not in job:
                assert isinstance(job["name"], str) and "${{" not in job["name"]
                actual.add(job["name"])
    assert actual == set(REQUIRED)
    assert set(CORE_CHECKS) == actual


def test_all_six_required_but_conditional_vds_failure_is_independent(monkeypatch):
    gate, _ = gate_with(
        monkeypatch, page([*successes(), check("VDS smoke", 90, conclusion="failure")])
    )
    gate.shipping(SOURCE)


@pytest.mark.parametrize("name", [None, "", " \t", 7, [], {}])
def test_unclassifiable_name_cannot_certify_complete_inventory(monkeypatch, name):
    gate, _ = gate_with(monkeypatch, page([*successes(), check(name, 100)]))
    with pytest.raises(ReleaseError, match="source_checks"):
        gate.shipping(SOURCE)


def test_missing_name_cannot_certify_complete_inventory(monkeypatch):
    row = check("unrelated", 100)
    del row["name"]
    gate, _ = gate_with(monkeypatch, page([*successes(), row]))
    with pytest.raises(ReleaseError, match="source_checks"):
        gate.shipping(SOURCE)


@pytest.mark.parametrize("name", NEW)
@pytest.mark.parametrize("outcome", ["missing", "queued", "in_progress", "cancelled", "failure"])
def test_each_new_result_is_mandatory(monkeypatch, name, outcome):
    rows = [row for row in successes() if row["name"] != name]
    if outcome != "missing":
        rows.append(
            check(
                name,
                100,
                status=outcome if outcome in ("queued", "in_progress") else "completed",
                conclusion=None if outcome in ("queued", "in_progress") else outcome,
            )
        )
    gate, _ = gate_with(monkeypatch, page(rows))
    with pytest.raises(ReleaseError, match="source_checks"):
        gate.shipping(SOURCE)


@pytest.mark.parametrize("name", NEW)
@pytest.mark.parametrize("latest", ["success", "failure", "cancelled", "pending"])
def test_latest_id_wins_independent_of_response_order(monkeypatch, name, latest):
    rows = [check(name, 90, conclusion="failure"), *successes()]
    rows.insert(
        0,
        check(
            name,
            100,
            conclusion=None if latest == "pending" else latest,
            status="in_progress" if latest == "pending" else "completed",
        ),
    )
    gate, _ = gate_with(monkeypatch, page(rows))
    if latest == "success":
        gate.shipping(SOURCE)
    else:
        with pytest.raises(ReleaseError, match="source_checks"):
            gate.shipping(SOURCE)


@pytest.mark.parametrize("name", NEW)
@pytest.mark.parametrize(
    "changes", [{"head_sha": "b" * 40}, {"app": {"slug": "other"}}, {"id": True}, {"id": "7"}]
)
def test_required_result_identity_cannot_be_substituted(monkeypatch, name, changes):
    rows = [
        check(row["name"], row["id"], **changes) if row["name"] == name else row
        for row in successes()
    ]
    gate, _ = gate_with(monkeypatch, page(rows))
    with pytest.raises(ReleaseError, match="source_check_identity"):
        gate.shipping(SOURCE)


@pytest.mark.parametrize("latest", ["success", "failure"])
def test_second_page_is_read_even_when_first_has_all_names(monkeypatch, latest):
    first = successes() + [check("unrelated", i) for i in range(10, 104)]
    gate, api = gate_with(
        monkeypatch, page(first, 101), page([check(NEW[0], 200, conclusion=latest)], 101)
    )
    if latest == "success":
        gate.shipping(SOURCE)
    else:
        with pytest.raises(ReleaseError, match="source_checks"):
            gate.shipping(SOURCE)
    assert api.call_args_list[-2].args == (
        f"commits/{SOURCE}/check-runs?filter=all&per_page=100&page=1",
    )
    assert api.call_args_list[-1].args == (
        f"commits/{SOURCE}/check-runs?filter=all&per_page=100&page=2",
    )


@pytest.mark.parametrize(
    "response",
    [
        page(successes(), 101),
        page(successes(), 1001),
        {"check_runs": successes()},
        page(successes(), True),
        page(successes(), -1),
        page([], 0),
    ],
)
def test_incomplete_or_unbounded_metadata_fails_closed(monkeypatch, response):
    gate, _ = gate_with(monkeypatch, response)
    with pytest.raises(ReleaseError, match="source_checks"):
        gate.shipping(SOURCE)


@pytest.mark.parametrize(
    "second",
    [page([], 101), page([check("unrelated", 10)], 101), page([check("unrelated", 200)], 102)],
)
def test_missing_repeated_or_moving_page_fails_closed(monkeypatch, second):
    first = successes() + [check("unrelated", i) for i in range(10, 104)]
    gate, _ = gate_with(monkeypatch, page(first, 101), second)
    with pytest.raises(ReleaseError, match="source_checks"):
        gate.shipping(SOURCE)


@pytest.mark.parametrize("missing", [None, *NEW])
def test_restore_authorization_entry_uses_actual_policy(monkeypatch, missing):
    rows = [row for row in successes() if row["name"] != missing]
    gate, api = gate_with(monkeypatch, page(rows))
    # Keep the actual constructor/shipping implementation; replace only external IO.
    with patch.object(SourceGate, "api", autospec=True, side_effect=lambda self, path: api(path)):
        monkeypatch.setattr(drill_authorization.sys, "argv", ["authorization", SOURCE])
        if missing is None:
            assert drill_authorization.main() == 0
        else:
            with pytest.raises(ReleaseError, match="source_checks"):
                drill_authorization.main()


@pytest.mark.parametrize("entry", ["begin", "resume", "rollback"])
@pytest.mark.parametrize("denied_source", [SOURCE, "b" * 40, None])
def test_public_consumers_gate_both_sources_before_target_changes(
    tmp_path, monkeypatch, entry, denied_source
):
    artifact, store, plan, proof, snapshot, ops, rehearsal_gate = controls(tmp_path, monkeypatch)
    # A NEW synthetic Store can rehearse pre-merge without shipping approval.
    rehearsal_gate.shipping.side_effect = AssertionError("rehearsal must not call shipping")
    run = Engine(store, ops, rehearsal_gate)._begin(plan, snapshot, artifact)
    rehearsal_gate.shipping.assert_not_called()
    plan = replace(plan, control_source="b" * 40)
    run = replace(run, plan=plan)
    ops.reset_mock()
    gate = SourceGate()

    def api_response(path):
        if path.startswith("compare/"):
            return {"status": "ahead"}
        if path.endswith("/pulls"):
            return [{"merged_at": "recorded", "base": {"ref": "main"}}]
        source = path.split("/")[1]
        rows = [dict(row, head_sha=source) for row in successes()]
        if source == denied_source:
            rows = [row for row in rows if row["name"] != "Restore drill contract"]
        return page(rows)

    api = create_autospec(gate.api, side_effect=api_response)
    monkeypatch.setattr(gate, "api", api)
    controller = Engine(store, ops, gate)
    # Isolate target continuation, keeping the real public entry and metadata policy.
    continuation_name = {"begin": "_begin_verified", "resume": "_resume", "rollback": "_rollback"}[
        entry
    ]
    continuation = create_autospec(getattr(controller, continuation_name), return_value=run)
    monkeypatch.setattr(controller, continuation_name, continuation)
    if entry == "rollback":
        monkeypatch.setattr(store, "bundle", create_autospec(store.bundle, return_value=artifact))
    before = {
        p.relative_to(store.root): p.read_bytes() for p in store.root.rglob("*") if p.is_file()
    }

    def invoke():
        if entry == "begin":
            return controller.begin(plan, proof, snapshot, artifact)
        if entry == "resume":
            return controller.resume(run, artifact, "PREPARED")
        return controller.rollback(run, artifact, plan.previous)

    if denied_source is None:
        assert invoke() is run
        continuation.assert_called_once()
    else:
        with pytest.raises(ReleaseError, match="source_checks"):
            invoke()
        continuation.assert_not_called()
    compared = [call.args[0] for call in api.call_args_list if call.args[0].startswith("compare/")]
    assert compared == [f"compare/{SOURCE}...main"] + (
        [] if denied_source == SOURCE else [f"compare/{plan.control_source}...main"]
    )
    assert {
        p.relative_to(store.root): p.read_bytes() for p in store.root.rglob("*") if p.is_file()
    } == before
    if denied_source is None and entry == "begin":
        ops.preflight.assert_called_once_with(artifact)
        assert len(ops.mock_calls) == 1
    else:
        assert ops.mock_calls == []


def test_new_mandatory_result_can_be_found_after_first_page(monkeypatch):
    first = [row for row in successes() if row["name"] != NEW[1]]
    first.extend(check("unrelated", i) for i in range(10, 105))
    gate, _ = gate_with(monkeypatch, page(first, 101), page([check(NEW[1], 200)], 101))
    gate.shipping(SOURCE)


@pytest.mark.parametrize("denied_source", [None, "b" * 40, "c" * 40])
def test_rollback_admits_retained_previous_and_tools_not_current(
    tmp_path, monkeypatch, denied_source
):
    current, store, plan, _, snapshot, ops, rehearsal_gate = controls(tmp_path, monkeypatch)
    previous = bundle(tmp_path / "previous", source="c" * 40)
    directory = store.root / "bundles"
    directory.mkdir()
    previous.stage(directory / previous.manifest.release[7:])
    plan = replace(plan, previous=previous.manifest.release, control_source="b" * 40)
    snapshot = replace(snapshot, plan=plan.identity, previous=plan.previous)
    store.update_current(replace(store.current(), release=plan.previous))
    run = Engine(store, ops, rehearsal_gate)._begin(plan, snapshot, current)
    ops.reset_mock()
    gate = SourceGate()

    def api_response(path):
        if path.startswith("compare/"):
            return {"status": "ahead"}
        if path.endswith("/pulls"):
            return [{"merged_at": "recorded", "base": {"ref": "main"}}]
        source = path.split("/")[1]
        rows = [dict(row, head_sha=source) for row in successes()]
        # Current is intentionally ineligible: its SHA must not replace previous.
        if source in (SOURCE, denied_source):
            rows = [row for row in rows if row["name"] != "Restore drill contract"]
        return page(rows)

    api = create_autospec(gate.api, side_effect=api_response)
    monkeypatch.setattr(gate, "api", api)
    controller = Engine(store, ops, gate)
    continuation = create_autospec(controller._rollback, return_value=run)
    monkeypatch.setattr(controller, "_rollback", continuation)
    before = {
        p.relative_to(store.root): p.read_bytes() for p in store.root.rglob("*") if p.is_file()
    }
    if denied_source is None:
        assert controller.rollback(run, current, previous.manifest.release) is run
        continuation.assert_called_once_with(run, current, previous.manifest.release)
    else:
        with pytest.raises(ReleaseError, match="source_checks"):
            controller.rollback(run, current, previous.manifest.release)
        continuation.assert_not_called()
    expected = [f"compare/{previous.manifest.payload.source}...main"]
    if denied_source != previous.manifest.payload.source:
        expected.append(f"compare/{plan.control_source}...main")
    assert [
        call.args[0] for call in api.call_args_list if call.args[0].startswith("compare/")
    ] == expected
    assert {
        p.relative_to(store.root): p.read_bytes() for p in store.root.rglob("*") if p.is_file()
    } == before
    assert ops.mock_calls == []


def test_complete_inventory_at_page_cap_has_valid_control(monkeypatch):
    rows = successes() + [check("unrelated", i) for i in range(10, 1004)]
    assert len(rows) == 1000
    gate, api = gate_with(
        monkeypatch, *(page(rows[i : i + 100], 1000) for i in range(0, 1000, 100))
    )
    gate.shipping(SOURCE)
    assert api.call_count == 12


@pytest.mark.parametrize(
    "metadata,error",
    [({"status": "behind"}, "source_not_main"), ([], "source_not_approved_merged")],
)
def test_original_main_and_merged_pr_guards_remain(monkeypatch, metadata, error):
    gate, api = gate_with(monkeypatch, page(successes()))
    api.side_effect = [metadata] if error == "source_not_main" else [{"status": "ahead"}, metadata]
    with pytest.raises(ReleaseError, match=error):
        gate.shipping(SOURCE)
