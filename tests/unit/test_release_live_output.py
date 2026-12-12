"""Live progress through the actual CI entry argv, with original failure retained."""

from tests.release.live_output import run_control


def test_actual_entry_pytest_reports_stage_before_completion(tmp_path, monkeypatch):
    run_control(tmp_path, monkeypatch)
