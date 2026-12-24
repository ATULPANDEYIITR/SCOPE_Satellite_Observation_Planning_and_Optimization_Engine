import json
from pathlib import Path

import pytest

from scope_engine.models import MissionValidationError, load_mission
from scope_engine.planner import ObservationPlanner

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "mission.json"


def read_sample():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))


def test_sample_mission_is_valid_and_optimal():
    mission = load_mission(read_sample())
    result = ObservationPlanner().plan(mission)
    assert result["status"] == "optimal"
    assert result["solver"]["optimality_proven"] is True
    assert result["summary"]["observations_scheduled"] == 4


def test_unknown_fields_are_rejected():
    data = read_sample()
    data["surprise"] = True
    with pytest.raises(MissionValidationError, match="unsupported field"):
        load_mission(data)


def test_timezone_is_required():
    data = read_sample()
    data["horizon"]["start"] = "2026-12-24T00:00:00"
    with pytest.raises(MissionValidationError, match="timezone"):
        load_mission(data)


def test_duplicate_satellite_ids_are_rejected():
    data = read_sample()
    data["satellites"].append(dict(data["satellites"][0]))
    with pytest.raises(MissionValidationError, match="duplicate satellite"):
        load_mission(data)


def test_unknown_satellite_reference_is_rejected():
    data = read_sample()
    data["requests"][0]["opportunities"][0]["satellite_id"] = "NOT-DEFINED"
    with pytest.raises(MissionValidationError, match="unknown satellite"):
        load_mission(data)


def test_search_budget_is_reported_as_feasible_not_optimal():
    data = read_sample()
    data["requests"][0]["mandatory"] = False
    mission = load_mission(data, max_search_nodes=1)
    result = ObservationPlanner().plan(mission)
    assert result["status"] == "feasible"
    assert result["solver"]["optimality_proven"] is False
    assert result["solver"]["search_nodes"] == 1


def test_narrow_window_is_not_lost_to_flexible_request():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT", "turnaround_seconds": 0}],
        "requests": [
            {"id": "FLEX", "target_id": "A", "priority": 5, "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:02:00Z", "elevation_deg": 60}]},
            {"id": "NARROW", "target_id": "B", "priority": 4, "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:01:00Z", "elevation_deg": 60}]},
        ],
    }
    result = ObservationPlanner().plan(load_mission(data))
    assert [row["request_id"] for row in result["schedule"]] == ["NARROW", "FLEX"]
