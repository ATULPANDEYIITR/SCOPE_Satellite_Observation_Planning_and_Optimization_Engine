import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MISSION = ROOT / "examples" / "mission.json"


def test_plan_writes_csv_and_provenance_manifest(tmp_path):
    csv_path = tmp_path / "schedule.csv"
    manifest_path = tmp_path / "manifest.json"
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "plan", str(MISSION),
         "--csv-output", str(csv_path), "--manifest-output", str(manifest_path), "--quiet"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    with csv_path.open(encoding="utf-8", newline="") as stream:
        schedule = list(csv.DictReader(stream))
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(schedule) == 4
    assert manifest["result"]["observations_scheduled"] == 4
    assert len(manifest["fingerprints"]["mission_sha256"]) == 64


def test_plan_rejects_duplicate_output_paths(tmp_path):
    output = tmp_path / "same.out"
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "plan", str(MISSION),
         "--csv-output", str(output), "--manifest-output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "must be different" in result.stderr


def test_plan_rejects_output_aliasing_mission(tmp_path):
    result = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), "plan", str(MISSION),
         "--csv-output", str(MISSION)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "must not overwrite" in result.stderr
