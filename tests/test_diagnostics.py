import json
import subprocess
import sys
from pathlib import Path

from scope_engine.diagnostics import diagnose_mission
from scope_engine.models import load_mission

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "mission.json"


def test_sample_preflight_is_ready_and_accounts_for_every_window():
    payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
    result = diagnose_mission(load_mission(payload))
    assert result["status"] == "ready"
    assert result["summary"]["opportunity_windows_received"] == sum(
        len(request["opportunities"]) for request in payload["requests"]
    )
    assert result["summary"]["eligible_opportunity_windows"] > 0
    assert result["summary"]["mandatory_requests_blocked"] == 0


def test_preflight_reports_independent_rejection_reasons():
    payload = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT", "max_slew_deg": 10, "max_observation_seconds": 30,
                        "max_energy_units": 0.5}],
        "requests": [{
            "id": "REQ", "target_id": "TARGET", "priority": 3, "mandatory": True,
            "duration_seconds": 60, "min_elevation_deg": 40, "max_cloud_cover": 0.2,
            "opportunities": [{
                "satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                "end": "2026-12-24T00:00:30Z", "elevation_deg": 20,
                "cloud_cover": 0.8, "slew_deg": 20, "energy_units": 0.75,
            }],
        }],
    }
    result = diagnose_mission(load_mission(payload))
    report = result["requests"][0]
    assert result["status"] == "blocked"
    assert report["eligible_opportunity_windows"] == 0
    assert report["rejection_counts"] == {
        "window_too_short": 1,
        "minimum_elevation_not_met": 1,
        "maximum_cloud_cover_exceeded": 1,
        "satellite_slew_limit_exceeded": 1,
        "satellite_observation_budget_too_small": 1,
        "satellite_energy_budget_too_small": 1,
    }
    assert result["mandatory_blockers"] == ["REQ"]


def test_preflight_distinguishes_missing_windows_from_rejected_windows():
    payload = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT"}],
        "requests": [{
            "id": "EMPTY", "target_id": "TARGET", "priority": 1, "mandatory": True,
            "duration_seconds": 60, "opportunities": [],
        }],
    }
    result = diagnose_mission(load_mission(payload))
    assert result["requests"][0]["blocking_reasons"] == ["no_opportunity_windows"]
    assert result["status"] == "blocked"


def test_cli_diagnose_json_and_exit_code_for_blocked_mandatory_request(tmp_path):
    payload = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT"}],
        "requests": [{
            "id": "MUST", "target_id": "TARGET", "priority": 1, "mandatory": True,
            "duration_seconds": 60, "opportunities": [],
        }],
    }
    mission_path = tmp_path / "mission.json"
    mission_path.write_text(json.dumps(payload), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "diagnose", str(mission_path), "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 3
    report = json.loads(result.stdout)
    assert report["status"] == "blocked"
    assert report["mandatory_blockers"] == ["MUST"]


def test_cli_diagnose_ready_sample_returns_zero():
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "diagnose", str(SAMPLE), "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert json.loads(result.stdout)["status"] == "ready"
