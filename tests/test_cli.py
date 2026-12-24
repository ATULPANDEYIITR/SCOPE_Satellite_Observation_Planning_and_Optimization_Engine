import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MISSION = ROOT / "examples" / "mission.json"


def run_cli(*arguments):
    return subprocess.run([sys.executable, str(ROOT / "main.py"), *arguments],
                          cwd=ROOT, capture_output=True, text=True, check=False)


def test_validate_command():
    result = run_cli("validate", str(MISSION))
    assert result.returncode == 0
    assert "Valid mission" in result.stdout


def test_plan_json_output():
    result = run_cli("plan", str(MISSION), "--format", "json")
    assert result.returncode == 0
    payload = json.loads(result.stdout)
    assert payload["engine"] == "SCOPE"
    assert payload["summary"]["observations_scheduled"] == 4


def test_output_file_is_written_atomically(tmp_path):
    output = tmp_path / "nested" / "plan.json"
    result = run_cli("plan", str(MISSION), "--output", str(output), "--quiet")
    assert result.returncode == 0
    assert "schedule" in json.loads(output.read_text(encoding="utf-8"))


def test_input_file_cannot_be_overwritten():
    result = run_cli("plan", str(MISSION), "--output", str(MISSION))
    assert result.returncode == 2
    assert "must not overwrite" in result.stderr


def test_invalid_json_has_clear_error(tmp_path):
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{broken", encoding="utf-8")
    result = run_cli("validate", str(invalid))
    assert result.returncode == 2
    assert "invalid JSON" in result.stderr


def test_version_flag():
    result = run_cli("--version")
    assert result.returncode == 0
    assert "1.1.0" in result.stdout


def test_infeasible_mandatory_mission_returns_distinct_exit_code(tmp_path):
    payload = {
        "horizon": {"start": "2026-12-24T00:00:00Z", "end": "2026-12-24T00:05:00Z"},
        "satellites": [{"id": "SAT"}],
        "requests": [
            {"id": "A", "target_id": "A", "priority": 1, "mandatory": True,
             "duration_seconds": 300,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 40}]},
            {"id": "B", "target_id": "B", "priority": 5, "mandatory": True,
             "duration_seconds": 300,
             "opportunities": [{"satellite_id": "SAT", "start": "2026-12-24T00:00:00Z",
                                "end": "2026-12-24T00:05:00Z", "elevation_deg": 40}]}
        ]
    }
    mission = tmp_path / "mandatory.json"
    mission.write_text(json.dumps(payload), encoding="utf-8")
    result = run_cli("plan", str(mission), "--format", "json")
    assert result.returncode == 3
    assert json.loads(result.stdout)["status"] == "infeasible"
