import json
import subprocess
import sys
from pathlib import Path

import pytest

from scope_engine.comparison import compare_plans

ROOT = Path(__file__).resolve().parents[1]


def _plan(status, score, rows):
    return {
        "status": status,
        "summary": {"objective_score": score, "observations_scheduled": len(rows)},
        "schedule": rows,
    }


def _row(request_id, satellite, start):
    return {
        "request_id": request_id,
        "target_id": f"TARGET-{request_id}",
        "satellite_id": satellite,
        "start": start,
        "end": "2026-12-24T00:02:00Z",
        "duration_seconds": 120,
    }


def test_comparison_reports_added_removed_changed_and_unchanged():
    baseline = _plan("optimal", 100.0, [
        _row("A", "SAT-1", "2026-12-24T00:00:00Z"),
        _row("B", "SAT-1", "2026-12-24T00:03:00Z"),
        _row("C", "SAT-2", "2026-12-24T00:06:00Z"),
    ])
    candidate = _plan("feasible", 125.5, [
        _row("A", "SAT-2", "2026-12-24T00:01:00Z"),
        _row("B", "SAT-1", "2026-12-24T00:03:00Z"),
        _row("D", "SAT-1", "2026-12-24T00:06:00Z"),
    ])
    result = compare_plans(baseline, candidate)
    assert result["scheduled_requests_added"] == ["D"]
    assert result["scheduled_requests_removed"] == ["C"]
    assert result["changed_assignments"][0]["request_id"] == "A"
    assert result["unchanged_requests"] == ["B"]
    assert result["comparison"]["objective_score_delta"] == 25.5
    assert result["comparison"]["observation_count_delta"] == 0


def test_comparison_rejects_duplicate_scheduled_request_ids():
    duplicate = _plan("optimal", 1.0, [
        _row("A", "SAT-1", "2026-12-24T00:00:00Z"),
        _row("A", "SAT-2", "2026-12-24T00:03:00Z"),
    ])
    with pytest.raises(ValueError, match="duplicate scheduled request"):
        compare_plans(duplicate, _plan("optimal", 1.0, []))


def test_comparison_rejects_non_finite_objective_score():
    with pytest.raises(ValueError, match="finite number"):
        compare_plans(_plan("optimal", float("nan"), []), _plan("optimal", 0.0, []))


def test_compare_cli_writes_json_and_reports_score_delta(tmp_path):
    baseline = _plan("optimal", 10.0, [_row("A", "SAT-1", "2026-12-24T00:00:00Z")])
    candidate = _plan("optimal", 15.0, [_row("A", "SAT-2", "2026-12-24T00:00:00Z")])
    before = tmp_path / "before.json"
    after = tmp_path / "after.json"
    output = tmp_path / "comparison.json"
    before.write_text(json.dumps(baseline), encoding="utf-8")
    after.write_text(json.dumps(candidate), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "compare", str(before), str(after),
         "--output", str(output), "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["comparison"]["objective_score_delta"] == 5.0
