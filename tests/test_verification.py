import json
from pathlib import Path
import subprocess
import sys

import pytest

from scope_engine.models import load_mission
from scope_engine.planner import ObservationPlanner
from scope_engine.verification import verify_plan

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "mission.json"


def _sample():
    payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
    mission = load_mission(payload)
    return payload, mission, ObservationPlanner().plan(mission)


def _two_request_mission(max_observation_seconds=None):
    satellite = {"id": "SAT-1", "turnaround_seconds": 30}
    if max_observation_seconds is not None:
        satellite["max_observation_seconds"] = max_observation_seconds
    return {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T01:00:00Z"},
        "satellites": [satellite],
        "requests": [
            {
                "id": request_id,
                "target_id": target_id,
                "priority": priority,
                "duration_seconds": 60,
                "opportunities": [{
                    "satellite_id": "SAT-1",
                    "start": "2026-12-24T00:00:00Z",
                    "end": "2026-12-24T00:30:00Z",
                    "elevation_deg": 60,
                }],
            }
            for request_id, target_id, priority in (("REQ-A", "TARGET-A", 5), ("REQ-B", "TARGET-B", 4))
        ],
    }


def test_sample_plan_passes_independent_verification():
    _, mission, plan = _sample()
    report = verify_plan(mission, plan)
    assert report["valid"] is True
    assert report["status"] == "valid"
    assert report["summary"]["errors"] == 0


def test_verifier_rejects_non_object_plan_document():
    report = verify_plan(load_mission(_sample()[0]), [])
    assert report["valid"] is False
    assert report["errors"][0]["code"] == "invalid_document"


def test_verifier_rejects_unknown_satellite_and_unmatched_opportunity():
    _, mission, plan = _sample()
    plan["schedule"][0]["satellite_id"] = "SATELLITE-NOT-IN-MISSION"
    report = verify_plan(mission, plan)
    codes = {item["code"] for item in report["errors"]}
    assert "unknown_satellite" in codes


def test_verifier_rejects_duration_tampering():
    _, mission, plan = _sample()
    plan["schedule"][0]["duration_seconds"] += 1
    report = verify_plan(mission, plan)
    assert report["valid"] is False
    assert "duration_mismatch" in {item["code"] for item in report["errors"]}


def test_verifier_rejects_changed_target_and_score():
    _, mission, plan = _sample()
    plan["schedule"][0]["target_id"] = "TARGET-TAMPERED"
    plan["schedule"][0]["utility_score"] += 10
    report = verify_plan(mission, plan)
    codes = {item["code"] for item in report["errors"]}
    assert "target_mismatch" in codes
    assert "score_mismatch" in codes


def test_verifier_detects_turnaround_conflict_even_when_windows_allow_it():
    payload = _two_request_mission()
    mission = load_mission(payload)
    plan = ObservationPlanner().plan(mission)
    assert len(plan["schedule"]) == 2
    first = plan["schedule"][0]
    second = plan["schedule"][1]
    second["start"] = first["start"]
    second["end"] = "2026-12-24T00:01:00Z"
    report = verify_plan(mission, plan)
    assert "satellite_turnaround_conflict" in {item["code"] for item in report["errors"]}


def test_verifier_detects_cumulative_satellite_time_budget_violation():
    payload = _two_request_mission(max_observation_seconds=90)
    mission = load_mission(payload)
    plan = ObservationPlanner().plan(mission)
    assert len(plan["schedule"]) == 1
    existing = plan["schedule"][0]
    second = dict(existing)
    second.update({
        "request_id": "REQ-B",
        "target_id": "TARGET-B",
        "priority": 4,
        "start": "2026-12-24T00:02:00Z",
        "end": "2026-12-24T00:03:00Z",
        "mandatory": False,
    })
    plan["schedule"].append(second)
    plan["unplanned"] = []
    plan["summary"]["observations_scheduled"] = 2
    plan["summary"]["requests_unplanned"] = 0
    plan["summary"]["total_scheduled_seconds"] = 120
    plan["summary"]["objective_score"] = round(
        sum(item["utility_score"] for item in plan["schedule"]), 6
    )
    report = verify_plan(mission, plan)
    assert "observation_time_budget" in {item["code"] for item in report["errors"]}


def test_verifier_detects_target_revisit_violation():
    payload = _two_request_mission()
    payload["requests"][0]["target_id"] = "SHARED-TARGET"
    payload["requests"][0]["min_revisit_seconds"] = 300
    payload["requests"][1]["target_id"] = "SHARED-TARGET"
    mission = load_mission(payload)
    plan = ObservationPlanner().plan(mission)
    assert len(plan["schedule"]) == 2
    plan["schedule"][1]["start"] = plan["schedule"][0]["start"]
    plan["schedule"][1]["end"] = "2026-12-24T00:01:00Z"
    report = verify_plan(mission, plan)
    assert "target_revisit_conflict" in {item["code"] for item in report["errors"]}


def test_verify_cli_accepts_plan_and_returns_nonzero_for_tampering(tmp_path):
    payload, _, _ = _sample()
    mission_path = tmp_path / "mission.json"
    plan_path = tmp_path / "plan.json"
    mission_path.write_text(json.dumps(payload), encoding="utf-8")
    produced = subprocess.run(
        [sys.executable, "-m", "scope_engine", "plan", str(mission_path), "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert produced.returncode == 0
    plan_path.write_text(produced.stdout, encoding="utf-8")

    accepted = subprocess.run(
        [sys.executable, "-m", "scope_engine", "verify", str(mission_path), str(plan_path), "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert accepted.returncode == 0
    assert json.loads(accepted.stdout)["valid"] is True

    document = json.loads(plan_path.read_text(encoding="utf-8"))
    document["schedule"][0]["utility_score"] += 100
    plan_path.write_text(json.dumps(document), encoding="utf-8")
    rejected = subprocess.run(
        [sys.executable, "-m", "scope_engine", "verify", str(mission_path), str(plan_path), "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert rejected.returncode == 5
    assert json.loads(rejected.stdout)["valid"] is False
