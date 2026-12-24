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


def test_mandatory_request_cannot_be_silently_dropped():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T00:10:00Z"},
        "satellites": [{"id": "SAT"}],
        "requests": [
            {"id": "REQUIRED-A", "target_id": "A", "priority": 1, "mandatory": True,
             "duration_seconds": 300,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 50}]},
            {"id": "REQUIRED-B", "target_id": "B", "priority": 5, "mandatory": True,
             "duration_seconds": 300,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 50}]},
        ],
    }
    result = ObservationPlanner().plan(load_mission(data))
    assert result["status"] == "infeasible"
    assert result["solver"]["optimality_proven"] is True
    assert result["solver"]["mandatory_requests_satisfied"] is False
    assert result["summary"]["observations_scheduled"] == 0


def test_mandatory_request_takes_precedence_over_optional_utility():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T00:10:00Z"},
        "satellites": [{"id": "SAT"}],
        "requests": [
            {"id": "OPTIONAL-HIGH", "target_id": "A", "priority": 5,
             "duration_seconds": 300,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 50}]},
            {"id": "MANDATORY-LOW", "target_id": "B", "priority": 1, "mandatory": True,
             "duration_seconds": 300,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 50}]},
        ],
    }
    result = ObservationPlanner().plan(load_mission(data))
    assert result["status"] == "optimal"
    assert [row["request_id"] for row in result["schedule"]] == ["MANDATORY-LOW"]
    assert result["solver"]["mandatory_requests_satisfied"] is True


def test_budget_exhaustion_before_mandatory_plan_is_unknown():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T00:10:00Z"},
        "satellites": [{"id": "SAT"}],
        "requests": [
            {"id": "REQUIRED", "target_id": "A", "priority": 5, "mandatory": True,
             "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 50}]}
        ],
    }
    result = ObservationPlanner().plan(load_mission(data, max_search_nodes=1))
    assert result["status"] == "unknown"
    assert result["solver"]["optimality_proven"] is False
    assert result["solver"]["mandatory_requests_satisfied"] is False


def test_satellite_observation_and_energy_budgets_are_enforced():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT", "max_observation_seconds": 100, "max_energy_units": 2.0}],
        "requests": [
            {"id": "A", "target_id": "A", "priority": 5, "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:10:00Z", "elevation_deg": 60,
                                "energy_units": 0.75}]},
            {"id": "B", "target_id": "B", "priority": 4, "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:10:00Z",
                                "end": "2026-12-24T00:20:00Z", "elevation_deg": 60,
                                "energy_units": 0.75}]},
        ],
    }
    result = ObservationPlanner().plan(load_mission(data))
    assert result["summary"]["observations_scheduled"] == 1
    usage = result["satellite_utilization"]["SAT"]
    assert usage["scheduled_seconds"] == 60
    assert usage["remaining_observation_seconds"] == 40
    assert usage["energy_units"] == 0.75
    assert usage["remaining_energy_units"] == 1.25


def test_satellite_energy_budget_is_enforced_independently():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT", "max_energy_units": 1.0}],
        "requests": [
            {"id": "ENERGY-A", "target_id": "A", "priority": 5, "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:10:00Z", "elevation_deg": 60,
                                "energy_units": 0.75}]},
            {"id": "ENERGY-B", "target_id": "B", "priority": 4, "duration_seconds": 60,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:10:00Z",
                                "end": "2026-12-24T00:20:00Z", "elevation_deg": 60,
                                "energy_units": 0.75}]},
        ],
    }
    result = ObservationPlanner().plan(load_mission(data))
    assert result["summary"]["observations_scheduled"] == 1
    usage = result["satellite_utilization"]["SAT"]
    assert usage["energy_units"] == 0.75
    assert usage["remaining_energy_units"] == 0.25


def test_invalid_mandatory_type_is_rejected():
    data = read_sample()
    data["requests"][0]["mandatory"] = "yes"
    with pytest.raises(MissionValidationError, match="mandatory must be a boolean"):
        load_mission(data)


def test_invalid_satellite_energy_budget_is_rejected():
    data = read_sample()
    data["satellites"][0]["max_energy_units"] = 0
    with pytest.raises(MissionValidationError, match="max_energy_units"):
        load_mission(data)


def test_fleet_time_utilization_ratio_is_bounded_by_total_capacity():
    data = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [{"id": "SAT-A"}, {"id": "SAT-B"}],
        "requests": [
            {"id": "A", "target_id": "A", "priority": 1, "duration_seconds": 1800,
             "opportunities": [{"satellite_id": "SAT-A", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T01:00:00Z", "elevation_deg": 50}]},
            {"id": "B", "target_id": "B", "priority": 1, "duration_seconds": 1800,
             "opportunities": [{"satellite_id": "SAT-B", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T01:00:00Z", "elevation_deg": 50}]},
        ],
    }
    result = ObservationPlanner().plan(load_mission(data))
    assert result["summary"]["observations_scheduled"] == 2
    assert result["summary"]["horizon_utilization_ratio"] == 0.5
    assert result["satellite_utilization"]["SAT-A"]["time_utilization_ratio"] == 0.5
