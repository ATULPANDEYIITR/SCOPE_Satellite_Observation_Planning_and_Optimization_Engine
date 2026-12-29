"""Command-line interface for validating and planning SCOPE missions."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from typing import Any

from .artifacts import write_run_manifest, write_schedule_csv
from .comparison import compare_plans
from .dashboard import write_dashboard
from .diagnostics import diagnose_mission
from .models import MissionValidationError, load_mission
from .planner import ObservationPlanner
from .verification import verify_plan


def _read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as stream:
            return json.load(stream)
    except json.JSONDecodeError as exc:
        raise MissionValidationError(f"invalid JSON in {path}: {exc.msg} (line {exc.lineno}, column {exc.colno})") from exc
    except OSError as exc:
        raise MissionValidationError(f"cannot read {path}: {exc}") from exc


def _write_json_atomic(path: Path, document: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", suffix=".tmp", delete=False) as stream:
            temporary_name = stream.name
            json.dump(document, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, path)
    except OSError as exc:
        if temporary_name:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
        raise MissionValidationError(f"cannot write {path}: {exc}") from exc


def _ensure_distinct_outputs(mission_path: Path, output_paths: list[Path | None]) -> None:
    input_path = mission_path.resolve()
    resolved = [path.resolve() for path in output_paths if path is not None]
    if input_path in resolved:
        raise MissionValidationError("output paths must not overwrite an input file")
    if len(set(resolved)) != len(resolved):
        raise MissionValidationError("JSON, CSV and manifest output paths must be different")


def _render_table(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        f"SCOPE  {result['status'].upper()}  |  {summary['observations_scheduled']}/{summary['requests_received']} requests scheduled",
        f"Objective score: {summary['objective_score']:.2f}  |  Search nodes: {result['solver']['search_nodes']}  |  Optimality proven: {result['solver']['optimality_proven']}",
        "",
        "START (UTC)          END (UTC)            SATELLITE  REQUEST       TARGET       SCORE",
        "-" * 92,
    ]
    for item in result["schedule"]:
        lines.append(
            f"{item['start']:<20} {item['end']:<20} {item['satellite_id']:<10} "
            f"{item['request_id']:<13} {item['target_id']:<12} {item['utility_score']:>7.2f}"
        )
    if not result["schedule"]:
        lines.append("No observations scheduled.")
    if result["unplanned"]:
        lines.extend(["", "UNPLANNED"])
        for item in result["unplanned"]:
            lines.append(f"  {item['request_id']} ({item['target_id']}): {item['reason']}")
    if result["status"] != "optimal":
        if result["status"] == "feasible":
            lines.extend(["", "WARNING: Search budget reached; the schedule is feasible but optimality is not proven."])
        elif result["status"] == "unknown":
            lines.extend(["", "ERROR: Search budget ended before a mandatory-compliant schedule was found."])
        elif result["status"] == "infeasible":
            lines.extend(["", "ERROR: No schedule can satisfy every mandatory observation under the supplied constraints."])
    return "\n".join(lines)


def _render_diagnostics_table(result: dict[str, Any]) -> str:
    summary = result["summary"]
    lines = [
        f"SCOPE PREFLIGHT  {result['status'].upper()}",
        f"Requests: {summary['requests_received']}  |  Eligible windows: "
        f"{summary['eligible_opportunity_windows']}/{summary['opportunity_windows_received']}  |  "
        f"Mandatory blockers: {summary['mandatory_requests_blocked']}",
        "",
        "REQUEST        REQUIRED  STATUS    ELIGIBLE WINDOWS  BLOCKING REASONS",
        "-" * 86,
    ]
    for item in result["requests"]:
        reasons = ", ".join(item["blocking_reasons"]) or "-"
        lines.append(
            f"{item['request_id']:<14} {str(item['mandatory']):<9} "
            f"{item['status']:<9} {item['eligible_opportunity_windows']:<17} {reasons}"
        )
    if result["status"] == "blocked":
        lines.extend(["", "A mandatory request has no statically eligible opportunity window."])
    lines.extend(["", "Note: preflight does not prove global schedule feasibility. Run plan after reviewing blockers."])
    return "\n".join(lines)


def _render_comparison_table(result: dict[str, Any]) -> str:
    summary = result["comparison"]
    lines = [
        "SCOPE PLAN COMPARISON",
        f"Status: {summary['baseline_status']} -> {summary['candidate_status']}",
        f"Objective score: {summary['baseline_objective_score']:.2f} -> "
        f"{summary['candidate_objective_score']:.2f} "
        f"(delta {summary['objective_score_delta']:+.2f})",
        f"Scheduled observations: {summary['baseline_observations']} -> "
        f"{summary['candidate_observations']} "
        f"(delta {summary['observation_count_delta']:+d})",
        "",
        f"Added: {', '.join(result['scheduled_requests_added']) or '-'}",
        f"Removed: {', '.join(result['scheduled_requests_removed']) or '-'}",
        f"Changed assignments: {len(result['changed_assignments'])}",
        f"Unchanged requests: {len(result['unchanged_requests'])}",
    ]
    for item in result["changed_assignments"]:
        lines.append(
            f"  {item['request_id']}: {item['baseline']['satellite_id']} "
            f"-> {item['candidate']['satellite_id']}"
        )
    return "\n".join(lines)


def _render_verification_table(result: dict[str, Any]) -> str:
    summary = result["summary"]
    mandatory_scheduled = summary["mandatory_requests_scheduled"]
    mandatory_total = summary["mandatory_requests"]
    lines = [
        f"SCOPE PLAN VERIFICATION  {result['status'].upper()}",
        f"Scheduled: {summary['scheduled_observations']}  |  Unplanned: {summary['unplanned_requests']}  |  "
        f"Mandatory: {mandatory_scheduled}/{mandatory_total}  |  Errors: {summary['errors']}",
    ]
    if result["errors"]:
        lines.append("")
        lines.append("FINDINGS")
        for item in result["errors"]:
            lines.append(f"  [{item['code']}] {item['path']}: {item['message']}")
    else:
        lines.extend(["", "All checked result, opportunity, timing, revisit, and resource invariants are consistent."])
    lines.extend(["", "Verification does not prove global optimality or physical/orbital feasibility."])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="scope-plan",
        description="Plan satellite observations from validated, precomputed opportunity windows.",
        epilog="SCOPE does not propagate orbits. Supply visibility/opportunity windows from a trusted upstream source.",
    )
    parser.add_argument("--version", action="version", version="SCOPE Satellite Planner 1.3.0")
    subparsers = parser.add_subparsers(dest="command", required=True)
    plan = subparsers.add_parser("plan", help="optimize a mission JSON file")
    plan.add_argument("mission", type=Path, help="path to mission JSON")
    plan.add_argument("--output", type=Path, help="write the full plan JSON to this path")
    plan.add_argument("--csv-output", type=Path, help="write scheduled observations as CSV")
    plan.add_argument("--manifest-output", type=Path, help="write a SHA-256 run provenance manifest")
    plan.add_argument("--format", choices=("table", "json"), default="table", help="stdout format (default: table)")
    plan.add_argument("--max-search-nodes", type=int, help="override search budget (1 to 5,000,000)")
    plan.add_argument("--quiet", action="store_true", help="suppress stdout when any output file is written")
    validate = subparsers.add_parser("validate", help="validate mission JSON without planning")
    validate.add_argument("mission", type=Path, help="path to mission JSON")
    diagnose = subparsers.add_parser("diagnose", help="screen opportunity windows before running the optimizer")
    diagnose.add_argument("mission", type=Path, help="path to mission JSON")
    diagnose.add_argument("--format", choices=("table", "json"), default="table", help="diagnostic output format")
    compare = subparsers.add_parser("compare", help="compare two previously generated plan JSON files")
    compare.add_argument("baseline", type=Path, help="baseline plan JSON")
    compare.add_argument("candidate", type=Path, help="candidate plan JSON")
    compare.add_argument("--format", choices=("table", "json"), default="table", help="comparison output format")
    compare.add_argument("--output", type=Path, help="write comparison JSON to this path")
    verify = subparsers.add_parser("verify", help="independently verify a plan against its source mission")
    verify.add_argument("mission", type=Path, help="source mission JSON")
    verify.add_argument("plan", type=Path, help="generated plan result JSON")
    verify.add_argument("--format", choices=("table", "json"), default="table", help="verification output format")
    dashboard = subparsers.add_parser("dashboard", help="generate a verified, interactive offline mission dashboard")
    dashboard.add_argument("mission", type=Path, help="source mission JSON")
    dashboard.add_argument("plan", type=Path, help="generated plan result JSON")
    dashboard.add_argument("--output", type=Path, required=True, help="destination HTML file")
    dashboard.add_argument("--title", default="SCOPE Mission Control", help="dashboard heading (maximum 120 characters)")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "dashboard":
            _ensure_distinct_outputs(args.mission, [args.output])
            if args.output.resolve() == args.plan.resolve():
                raise MissionValidationError("dashboard output must not overwrite the plan input")
            mission_payload = _read_json(args.mission)
            plan_document = _read_json(args.plan)
            write_dashboard(mission_payload, plan_document, args.output, args.title)
            print(f"Created verified offline dashboard: {args.output}")
            print("No network requests, remote assets or telemetry are used.")
            return 0

        if args.command == "compare":
            if args.output:
                _ensure_distinct_outputs(args.baseline, [args.output])
                if args.output.resolve() == args.candidate.resolve():
                    raise MissionValidationError("comparison output must not overwrite either plan input")
            comparison = compare_plans(_read_json(args.baseline), _read_json(args.candidate))
            if args.output:
                _write_json_atomic(args.output, comparison)
            if not args.output or args.format == "json":
                if args.format == "json":
                    print(json.dumps(comparison, indent=2, sort_keys=True, allow_nan=False))
                elif not args.output:
                    print(_render_comparison_table(comparison))
            else:
                print(_render_comparison_table(comparison))
            return 0

        if args.command == "verify":
            mission = load_mission(_read_json(args.mission))
            report = verify_plan(mission, _read_json(args.plan))
            if args.format == "json":
                print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
            else:
                print(_render_verification_table(report))
            return 0 if report["valid"] else 5

        payload = _read_json(args.mission)
        if args.command == "validate":
            mission = load_mission(payload)
            print(f"Valid mission: {len(mission.satellites)} satellites, {len(mission.requests)} requests")
            return 0
        if args.command == "diagnose":
            diagnostics = diagnose_mission(load_mission(payload))
            if args.format == "json":
                print(json.dumps(diagnostics, indent=2, sort_keys=True, allow_nan=False))
            else:
                print(_render_diagnostics_table(diagnostics))
            return 3 if diagnostics["status"] == "blocked" else 0

        _ensure_distinct_outputs(args.mission, [args.output, args.csv_output, args.manifest_output])
        env_limit = os.getenv("SCOPE_MAX_SEARCH_NODES")
        if args.max_search_nodes is not None:
            search_limit = args.max_search_nodes
        elif env_limit:
            try:
                search_limit = int(env_limit)
            except ValueError as exc:
                raise MissionValidationError("SCOPE_MAX_SEARCH_NODES must be an integer") from exc
        else:
            search_limit = None
        mission = load_mission(payload, max_search_nodes=search_limit)
        result = ObservationPlanner().plan(mission)
        if args.output:
            _write_json_atomic(args.output, result)
        if args.csv_output:
            write_schedule_csv(result, args.csv_output)
        if args.manifest_output:
            write_run_manifest(payload, result, args.manifest_output)
        has_file_output = any((args.output, args.csv_output, args.manifest_output))
        if not args.quiet or not has_file_output:
            if args.format == "json":
                print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
            else:
                print(_render_table(result))
        if result["status"] == "infeasible":
            return 3
        if result["status"] == "unknown":
            return 4
        return 0
    except (MissionValidationError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
