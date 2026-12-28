"""Repeatable wall-clock benchmark for an existing SCOPE mission."""

from __future__ import annotations

import argparse
import json
import os
import platform
from pathlib import Path
import statistics
import sys
import tempfile
import time
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scope_engine.models import load_mission
from scope_engine.planner import ObservationPlanner


def run_benchmark(mission_path: Path, repeats: int) -> dict[str, Any]:
    """Run the planner repeatedly against one validated mission document."""
    if repeats < 1 or repeats > 100:
        raise ValueError("repeats must be between 1 and 100")
    try:
        with mission_path.open("r", encoding="utf-8") as stream:
            payload = json.load(stream)
    except json.JSONDecodeError as exc:
        raise ValueError(f"invalid mission JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}") from exc
    except OSError as exc:
        raise ValueError(f"cannot read mission file: {exc}") from exc

    mission = load_mission(payload)
    planner = ObservationPlanner()
    durations: list[float] = []
    result: dict[str, Any] | None = None
    for _ in range(repeats):
        started = time.perf_counter()
        result = planner.plan(mission)
        durations.append(time.perf_counter() - started)

    assert result is not None
    opportunity_count = sum(len(request.opportunities) for request in mission.requests)
    return {
        "benchmark": "scope_planner_wall_clock",
        "mission_size": {
            "satellites": len(mission.satellites),
            "requests": len(mission.requests),
            "opportunity_windows": opportunity_count,
        },
        "repetitions": repeats,
        "duration_seconds": {
            "samples": [round(value, 9) for value in durations],
            "minimum": round(min(durations), 9),
            "median": round(statistics.median(durations), 9),
            "maximum": round(max(durations), 9),
        },
        "planner_result": {
            "status": result["status"],
            "objective_score": result["summary"]["objective_score"],
            "observations_scheduled": result["summary"]["observations_scheduled"],
            "search_nodes": result["solver"]["search_nodes"],
            "max_search_nodes": result["solver"]["max_search_nodes"],
            "optimality_proven": result["solver"]["optimality_proven"],
        },
        "environment": {
            "python_version": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor() or "unspecified",
        },
        "interpretation": (
            "Wall-clock measurements are environment-specific. Compare runs only with "
            "the same mission input and comparable hardware/runtime settings."
        ),
    }


def _write_report_atomic(path: Path, content: str) -> None:
    """Write a benchmark report without leaving a partial destination file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_name = stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, path)
    except OSError:
        if temporary_name:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark SCOPE using a validated mission JSON file.")
    parser.add_argument("mission", nargs="?", type=Path, default=ROOT / "examples" / "mission.json")
    parser.add_argument("--repeats", type=int, default=5, help="number of planner executions (1 to 100)")
    parser.add_argument("--output", type=Path, help="optional JSON report output path")
    args = parser.parse_args(argv)
    try:
        if args.output and args.output.resolve() == args.mission.resolve():
            raise ValueError("benchmark output path must not overwrite the mission input file")
        report = run_benchmark(args.mission, args.repeats)
        serialized = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            _write_report_atomic(args.output, serialized)
        else:
            print(serialized, end="")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
