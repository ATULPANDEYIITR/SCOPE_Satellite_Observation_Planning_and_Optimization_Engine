import csv
import hashlib
import io
import json
from pathlib import Path

from scope_engine.artifacts import build_run_manifest, render_schedule_csv, write_run_manifest, write_schedule_csv
from scope_engine.models import load_mission
from scope_engine.planner import ObservationPlanner

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "mission.json"


def _inputs():
    payload = json.loads(SAMPLE.read_text(encoding="utf-8"))
    result = ObservationPlanner().plan(load_mission(payload))
    return payload, result


def test_csv_export_has_stable_header_and_matches_schedule():
    payload, result = _inputs()
    parsed = list(csv.DictReader(io.StringIO(render_schedule_csv(result))))
    assert len(parsed) == len(result["schedule"])
    assert parsed[0]["request_id"] == result["schedule"][0]["request_id"]
    assert parsed[0]["start_utc"] == result["schedule"][0]["start"]
    assert parsed[0]["mandatory"] in {"true", "false"}


def test_csv_export_is_atomically_written(tmp_path):
    _, result = _inputs()
    output = tmp_path / "nested" / "schedule.csv"
    write_schedule_csv(result, output)
    assert output.is_file()
    assert len(list(csv.DictReader(output.open(encoding="utf-8", newline="")))) == len(result["schedule"])


def test_manifest_fingerprints_canonical_input_and_plan():
    payload, result = _inputs()
    manifest = build_run_manifest(payload, result)
    expected_mission_hash = hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    assert manifest["fingerprints"]["mission_sha256"] == expected_mission_hash
    assert manifest["fingerprints"]["plan_sha256"]
    assert len(manifest["fingerprints"]["plan_sha256"]) == 64
    assert manifest["result"]["status"] == "optimal"


def test_mission_fingerprint_is_independent_of_json_whitespace():
    payload, result = _inputs()
    reordered = json.loads(json.dumps(payload, indent=4))
    assert build_run_manifest(payload, result)["fingerprints"]["mission_sha256"] == (
        build_run_manifest(reordered, result)["fingerprints"]["mission_sha256"]
    )


def test_manifest_export_is_valid_json(tmp_path):
    payload, result = _inputs()
    output = tmp_path / "manifest.json"
    write_run_manifest(payload, result, output)
    stored = json.loads(output.read_text(encoding="utf-8"))
    assert stored["manifest_version"] == 1
    assert stored["solver"]["optimality_proven"] is True
