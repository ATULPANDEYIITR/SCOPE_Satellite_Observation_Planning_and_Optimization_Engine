import json
import subprocess
import sys
from pathlib import Path

from benchmarks.benchmark_planner import run_benchmark

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "mission.json"


def test_benchmark_reports_reproducible_mission_and_solver_metadata():
    report = run_benchmark(SAMPLE, 2)
    assert report["repetitions"] == 2
    assert report["mission_size"]["requests"] == 4
    assert report["duration_seconds"]["minimum"] >= 0
    assert report["planner_result"]["status"] == "optimal"
    assert len(report["duration_seconds"]["samples"]) == 2


def test_benchmark_rejects_out_of_range_repetitions():
    import pytest

    with pytest.raises(ValueError, match="between 1 and 100"):
        run_benchmark(SAMPLE, 0)


def test_benchmark_cli_writes_json_report(tmp_path):
    output = tmp_path / "benchmark.json"
    result = subprocess.run(
        [sys.executable, str(ROOT / "benchmarks" / "benchmark_planner.py"),
         str(SAMPLE), "--repeats", "1", "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["benchmark"] == "scope_planner_wall_clock"


def test_benchmark_output_cannot_overwrite_mission_input(tmp_path):
    mission = tmp_path / "mission.json"
    original = SAMPLE.read_text(encoding="utf-8")
    mission.write_text(original, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(ROOT / "benchmarks" / "benchmark_planner.py"),
         str(mission), "--repeats", "1", "--output", str(mission)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 2
    assert "must not overwrite" in result.stderr
    assert mission.read_text(encoding="utf-8") == original


def test_benchmark_report_write_does_not_leave_partial_file_on_success(tmp_path):
    output = tmp_path / "nested" / "benchmark.json"
    result = subprocess.run(
        [sys.executable, str(ROOT / "benchmarks" / "benchmark_planner.py"),
         str(SAMPLE), "--repeats", "1", "--output", str(output)],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert json.loads(output.read_text(encoding="utf-8"))["benchmark"] == "scope_planner_wall_clock"
    assert not list(output.parent.glob("*.tmp"))
