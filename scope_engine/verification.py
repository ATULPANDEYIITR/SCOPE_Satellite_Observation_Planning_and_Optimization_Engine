"""Independent semantic verification of SCOPE plan result documents.

The verifier checks a serialized result against the validated source mission. It
is intentionally separate from the optimizer and never re-runs the search.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import math
from typing import Any

from .models import Mission, MissionValidationError, ObservationRequest, Satellite, parse_time


@dataclass(frozen=True)
class _Slot:
    request: ObservationRequest
    satellite: Satellite
    start: datetime
    end: datetime
    energy_units: float
    row_index: int


def _finite_number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        result = float(value)
    except OverflowError:
        return None
    return result if math.isfinite(result) else None


def _close(left: float, right: float, tolerance: float = 1e-6) -> bool:
    return abs(left - right) <= tolerance


def _expected_score(request: ObservationRequest, metrics: dict[str, float]) -> float:
    raw = (
        request.priority * 100.0
        + metrics["quality"] * 25.0
        + metrics["elevation_deg"] * 0.2
        - metrics["cloud_cover"] * 20.0
        - metrics["slew_deg"] * 0.05
    )
    return math.floor(raw * 1_000_000.0 + 0.5) / 1_000_000.0


def verify_plan(mission: Mission, plan: Any) -> dict[str, Any]:
    """Check a plan document against mission, opportunity, and resource rules.

    A valid report establishes internal consistency with the supplied mission.
    It does not prove optimizer optimality, orbit accuracy, or flight readiness.
    """
    errors: list[dict[str, str]] = []

    def add_error(code: str, path: str, message: str) -> None:
        errors.append({"code": code, "path": path, "message": message})

    if not isinstance(plan, dict):
        add_error("invalid_document", "$", "Plan result must be a JSON object.")
        return {
            "engine": "SCOPE",
            "verification_version": 1,
            "status": "invalid",
            "valid": False,
            "summary": {"errors": 1, "scheduled_observations": 0, "unplanned_requests": 0},
            "errors": errors,
        }

    requests = {request.id: request for request in mission.requests}
    satellites = {satellite.id: satellite for satellite in mission.satellites}
    status = plan.get("status")
    if not isinstance(status, str) or status not in {"optimal", "feasible", "infeasible", "unknown"}:
        add_error("invalid_status", "status", "Plan status must be optimal, feasible, infeasible, or unknown.")

    schedule_value = plan.get("schedule")
    if not isinstance(schedule_value, list):
        add_error("invalid_schedule", "schedule", "Plan schedule must be an array.")
        schedule: list[Any] = []
    else:
        schedule = schedule_value

    unplanned_value = plan.get("unplanned")
    if not isinstance(unplanned_value, list):
        add_error("invalid_unplanned", "unplanned", "Plan unplanned field must be an array.")
        unplanned: list[Any] = []
    else:
        unplanned = unplanned_value

    slots: list[_Slot] = []
    scheduled_ids: set[str] = set()
    score_values: list[float] = []
    total_seconds = 0

    numeric_fields = ("elevation_deg", "cloud_cover", "slew_deg", "quality", "energy_units", "utility_score")
    for index, row in enumerate(schedule):
        path = f"schedule[{index}]"
        if not isinstance(row, dict):
            add_error("invalid_schedule_row", path, "Schedule row must be an object.")
            continue

        request_id = row.get("request_id")
        target_id = row.get("target_id")
        satellite_id = row.get("satellite_id")
        request = requests.get(request_id) if isinstance(request_id, str) else None
        satellite = satellites.get(satellite_id) if isinstance(satellite_id, str) else None

        if not isinstance(request_id, str) or not request_id:
            add_error("invalid_request_id", f"{path}.request_id", "Scheduled request ID must be a non-empty string.")
        elif request is None:
            add_error("unknown_request", f"{path}.request_id", f"Request {request_id!r} is not present in the mission.")
        elif request_id in scheduled_ids:
            add_error("duplicate_request", f"{path}.request_id", f"Request {request_id!r} is scheduled more than once.")
        else:
            scheduled_ids.add(request_id)

        if not isinstance(satellite_id, str) or not satellite_id:
            add_error("invalid_satellite_id", f"{path}.satellite_id", "Satellite ID must be a non-empty string.")
        elif satellite is None:
            add_error("unknown_satellite", f"{path}.satellite_id", f"Satellite {satellite_id!r} is not present in the mission.")

        if request is not None:
            if target_id != request.target_id:
                add_error("target_mismatch", f"{path}.target_id", "Scheduled target ID does not match the mission request.")
            if row.get("priority") != request.priority or isinstance(row.get("priority"), bool):
                add_error("priority_mismatch", f"{path}.priority", "Scheduled priority does not match the mission request.")
            if row.get("mandatory") is not request.mandatory:
                add_error("mandatory_mismatch", f"{path}.mandatory", "Scheduled mandatory flag does not match the mission request.")

        start: datetime | None = None
        end: datetime | None = None
        for field, target in (("start", "start"), ("end", "end")):
            value = row.get(field)
            if not isinstance(value, str):
                add_error("invalid_timestamp", f"{path}.{field}", "Timestamp must be a timezone-aware ISO 8601 string.")
                continue
            try:
                parsed = parse_time(value, f"{path}.{field}")
            except MissionValidationError as exc:
                add_error("invalid_timestamp", f"{path}.{field}", str(exc))
                continue
            if target == "start":
                start = parsed
            else:
                end = parsed

        if start is not None and end is not None:
            if end <= start:
                add_error("invalid_interval", path, "Scheduled end must be later than scheduled start.")
            if start < mission.start or end > mission.end:
                add_error("outside_horizon", path, "Scheduled interval must remain inside the mission horizon.")
            if request is not None:
                if end - start != timedelta(seconds=request.duration_seconds):
                    add_error("duration_mismatch", path, "Scheduled interval length does not equal the request duration.")

        duration_value = row.get("duration_seconds")
        if request is not None and (
            isinstance(duration_value, bool)
            or not isinstance(duration_value, int)
            or duration_value != request.duration_seconds
        ):
            add_error("duration_mismatch", f"{path}.duration_seconds", "duration_seconds does not match the mission request.")

        metrics: dict[str, float] = {}
        for field in numeric_fields:
            number = _finite_number(row.get(field))
            if number is None:
                add_error("invalid_metric", f"{path}.{field}", f"{field} must be a finite number.")
            else:
                metrics[field] = number

        if request is not None and satellite is not None and start is not None and end is not None:
            matched_opportunity = False
            if all(field in metrics for field in numeric_fields[:-1]):
                for opportunity in request.opportunities:
                    if opportunity.satellite_id != satellite.id:
                        continue
                    if start < opportunity.start or end > opportunity.end:
                        continue
                    expected_metrics = {
                        "elevation_deg": opportunity.elevation_deg,
                        "cloud_cover": opportunity.cloud_cover,
                        "slew_deg": opportunity.slew_deg,
                        "quality": opportunity.quality,
                        "energy_units": opportunity.energy_units,
                    }
                    if all(_close(metrics[field], expected) for field, expected in expected_metrics.items()):
                        matched_opportunity = True
                        break

            if not matched_opportunity:
                add_error(
                    "opportunity_mismatch",
                    path,
                    "Scheduled satellite, interval, and opportunity metrics do not match any supplied opportunity window.",
                )

            if "elevation_deg" in metrics and metrics["elevation_deg"] < request.min_elevation_deg:
                add_error("elevation_constraint", path, "Scheduled elevation is below the request minimum.")
            if "cloud_cover" in metrics and metrics["cloud_cover"] > request.max_cloud_cover:
                add_error("cloud_constraint", path, "Scheduled cloud cover exceeds the request maximum.")
            if (satellite.max_slew_deg is not None and "slew_deg" in metrics
                    and metrics["slew_deg"] > satellite.max_slew_deg):
                add_error("slew_constraint", path, "Scheduled slew exceeds the satellite maximum.")

            if all(field in metrics for field in ("quality", "elevation_deg", "cloud_cover", "slew_deg")):
                expected = _expected_score(request, metrics)
                if "utility_score" in metrics:
                    if not _close(metrics["utility_score"], expected):
                        add_error("score_mismatch", f"{path}.utility_score", "Utility score does not match the documented SCOPE scoring formula.")
                    score_values.append(metrics["utility_score"])

            if end > start:
                energy = metrics.get("energy_units", 0.0)
                slots.append(_Slot(request, satellite, start, end, energy, index))
                total_seconds += request.duration_seconds

    # Resource and sequence checks are performed independently of the planner.
    for satellite in mission.satellites:
        selected = sorted(
            (slot for slot in slots if slot.satellite.id == satellite.id),
            key=lambda slot: (slot.start, slot.end, slot.request.id),
        )
        if satellite.max_observations is not None and len(selected) > satellite.max_observations:
            add_error("observation_count_budget", "schedule", f"Satellite {satellite.id!r} exceeds max_observations.")
        used_seconds = sum(slot.request.duration_seconds for slot in selected)
        if (satellite.max_observation_seconds is not None
                and used_seconds > satellite.max_observation_seconds):
            add_error("observation_time_budget", "schedule", f"Satellite {satellite.id!r} exceeds max_observation_seconds.")
        used_energy = sum(slot.energy_units for slot in selected)
        if (satellite.max_energy_units is not None
                and used_energy > satellite.max_energy_units + 1e-9):
            add_error("energy_budget", "schedule", f"Satellite {satellite.id!r} exceeds max_energy_units.")

        for position, earlier in enumerate(selected):
            required_end = earlier.end + timedelta(seconds=satellite.turnaround_seconds)
            for later in selected[position + 1:]:
                if later.start < required_end:
                    add_error(
                        "satellite_turnaround_conflict",
                        f"schedule[{later.row_index}]",
                        f"Satellite {satellite.id!r} has overlapping observations or insufficient turnaround after request {earlier.request.id!r}.",
                    )

    by_target: dict[str, list[_Slot]] = {}
    for slot in slots:
        by_target.setdefault(slot.request.target_id, []).append(slot)
    for target_id, target_slots in sorted(by_target.items()):
        ordered = sorted(target_slots, key=lambda slot: (slot.start, slot.request.id))
        for position, earlier in enumerate(ordered):
            for later in ordered[position + 1:]:
                revisit = max(
                    earlier.request.min_revisit_seconds,
                    later.request.min_revisit_seconds,
                )
                if revisit and abs((later.start - earlier.start).total_seconds()) < revisit:
                    add_error(
                        "target_revisit_conflict",
                        f"schedule[{later.row_index}]",
                        f"Target {target_id!r} violates the minimum revisit interval between requests {earlier.request.id!r} and {later.request.id!r}.",
                    )

    unplanned_ids: set[str] = set()
    for index, item in enumerate(unplanned):
        path = f"unplanned[{index}]"
        if not isinstance(item, dict):
            add_error("invalid_unplanned_row", path, "Unplanned entry must be an object.")
            continue
        request_id = item.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            add_error("invalid_unplanned_request_id", f"{path}.request_id", "Unplanned request ID must be a non-empty string.")
            continue
        if request_id not in requests:
            add_error("unknown_unplanned_request", f"{path}.request_id", f"Request {request_id!r} is not present in the mission.")
        if request_id in unplanned_ids:
            add_error("duplicate_unplanned_request", f"{path}.request_id", f"Request {request_id!r} appears more than once in unplanned.")
        unplanned_ids.add(request_id)
        if request_id in scheduled_ids:
            add_error("scheduled_and_unplanned", f"{path}.request_id", f"Request {request_id!r} is both scheduled and unplanned.")

    expected_unplanned = set(requests) - scheduled_ids
    for request_id in sorted(expected_unplanned - unplanned_ids):
        add_error("missing_unplanned_request", "unplanned", f"Unscheduled request {request_id!r} is missing from unplanned.")
    for request_id in sorted(unplanned_ids - expected_unplanned):
        if request_id in requests:
            add_error("unexpected_unplanned_request", "unplanned", f"Scheduled request {request_id!r} is unexpectedly marked unplanned.")

    summary = plan.get("summary")
    if not isinstance(summary, dict):
        add_error("invalid_summary", "summary", "Plan summary must be an object.")
        summary = {}
    expected_summary = {
        "requests_received": len(mission.requests),
        "observations_scheduled": len(schedule),
        "requests_unplanned": len(expected_unplanned),
        "total_scheduled_seconds": total_seconds,
    }
    for field, expected in expected_summary.items():
        value = summary.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value != expected:
            add_error("summary_mismatch", f"summary.{field}", f"Summary {field} must equal {expected}.")

    objective_score = _finite_number(summary.get("objective_score"))
    if objective_score is None:
        add_error("invalid_objective_score", "summary.objective_score", "Summary objective_score must be a finite number.")
    elif len(score_values) == len(schedule) and not _close(objective_score, sum(score_values)):
        add_error("summary_score_mismatch", "summary.objective_score", "Summary objective score does not equal the sum of scheduled utility scores.")

    horizon = plan.get("horizon")
    if not isinstance(horizon, dict):
        add_error("invalid_horizon", "horizon", "Plan horizon must be an object.")
    else:
        for field, expected_time in (("start", mission.start), ("end", mission.end)):
            value = horizon.get(field)
            if not isinstance(value, str):
                add_error("horizon_mismatch", f"horizon.{field}", "Plan horizon timestamp is missing or invalid.")
                continue
            try:
                if parse_time(value, f"horizon.{field}") != expected_time:
                    add_error("horizon_mismatch", f"horizon.{field}", "Plan horizon does not match the source mission.")
            except MissionValidationError as exc:
                add_error("horizon_mismatch", f"horizon.{field}", str(exc))

    fleet_capacity = (mission.end - mission.start).total_seconds() * len(mission.satellites)
    expected_fleet_ratio = total_seconds / fleet_capacity if fleet_capacity else 0.0
    fleet_ratio = _finite_number(summary.get("horizon_utilization_ratio"))
    if fleet_ratio is None or not _close(fleet_ratio, expected_fleet_ratio):
        add_error("fleet_utilization_mismatch", "summary.horizon_utilization_ratio", "Fleet utilization ratio does not match the verified schedule.")

    solver = plan.get("solver")
    if not isinstance(solver, dict):
        add_error("invalid_solver", "solver", "Plan solver metadata must be an object.")
        solver = {}

    mandatory_ids = {request.id for request in mission.requests if request.mandatory}
    mandatory_satisfied = mandatory_ids.issubset(scheduled_ids)
    if solver.get("mandatory_requests_satisfied") is not mandatory_satisfied:
        add_error("mandatory_solver_mismatch", "solver.mandatory_requests_satisfied", "Solver mandatory-feasibility flag does not match the schedule.")

    budget_exhausted = solver.get("budget_exhausted")
    if not isinstance(budget_exhausted, bool):
        add_error("invalid_budget_flag", "solver.budget_exhausted", "Solver budget_exhausted must be a boolean.")
        budget_exhausted = False

    optimality_proven = solver.get("optimality_proven")
    if not isinstance(optimality_proven, bool):
        add_error("invalid_optimality_flag", "solver.optimality_proven", "Solver optimality_proven must be a boolean.")
    elif optimality_proven == budget_exhausted:
        add_error("optimality_budget_mismatch", "solver", "optimality_proven must be the inverse of budget_exhausted.")

    expected_status = (
        ("unknown" if budget_exhausted else "infeasible")
        if not mandatory_satisfied
        else ("feasible" if budget_exhausted else "optimal")
    )
    if status != expected_status:
        add_error("status_mismatch", "status", f"Status must be {expected_status!r} for the verified mandatory and search-budget state.")

    if solver.get("mandatory_requests") != len(mandatory_ids):
        add_error("mandatory_count_mismatch", "solver.mandatory_requests", "Solver mandatory request count does not match the mission.")

    search_nodes = solver.get("search_nodes")
    max_search_nodes = solver.get("max_search_nodes")
    if (isinstance(search_nodes, bool) or not isinstance(search_nodes, int) or search_nodes < 0):
        add_error("invalid_search_nodes", "solver.search_nodes", "search_nodes must be a non-negative integer.")
    if (isinstance(max_search_nodes, bool) or not isinstance(max_search_nodes, int)
            or max_search_nodes < 1 or max_search_nodes > 5_000_000):
        add_error("invalid_search_limit", "solver.max_search_nodes", "max_search_nodes must be an integer from 1 to 5,000,000.")
    elif isinstance(search_nodes, int) and not isinstance(search_nodes, bool) and search_nodes > max_search_nodes:
        add_error("search_nodes_exceed_limit", "solver.search_nodes", "search_nodes cannot exceed max_search_nodes.")

    utilization = plan.get("satellite_utilization")
    if not isinstance(utilization, dict):
        add_error("invalid_satellite_utilization", "satellite_utilization", "Satellite utilization must be an object.")
        utilization = {}
    if set(utilization) != set(satellites):
        add_error("satellite_utilization_keys", "satellite_utilization", "Satellite utilization keys must exactly match mission satellite IDs.")

    horizon_seconds = (mission.end - mission.start).total_seconds()
    for satellite in mission.satellites:
        item = utilization.get(satellite.id)
        path = f"satellite_utilization.{satellite.id}"
        if not isinstance(item, dict):
            add_error("missing_satellite_utilization", path, "Satellite utilization entry is missing or invalid.")
            continue
        selected = [slot for slot in slots if slot.satellite.id == satellite.id]
        used_seconds = sum(slot.request.duration_seconds for slot in selected)
        used_energy = sum(slot.energy_units for slot in selected)
        expected_values = {
            "observations": len(selected),
            "scheduled_seconds": used_seconds,
            "time_utilization_ratio": round(used_seconds / horizon_seconds, 6) if horizon_seconds else 0.0,
            "max_observation_seconds": satellite.max_observation_seconds,
            "remaining_observation_seconds": (
                None if satellite.max_observation_seconds is None
                else satellite.max_observation_seconds - used_seconds
            ),
            "energy_units": round(used_energy, 6),
            "max_energy_units": satellite.max_energy_units,
            "remaining_energy_units": (
                None if satellite.max_energy_units is None
                else round(satellite.max_energy_units - used_energy, 6)
            ),
            "energy_utilization_ratio": (
                None if satellite.max_energy_units is None
                else round(used_energy / satellite.max_energy_units, 6)
            ),
        }
        for field, expected in expected_values.items():
            actual = item.get(field)
            if expected is None:
                if actual is not None:
                    add_error("satellite_utilization_mismatch", f"{path}.{field}", f"{field} must be null for an unlimited resource.")
            elif isinstance(expected, float):
                number = _finite_number(actual)
                if number is None or not _close(number, expected):
                    add_error("satellite_utilization_mismatch", f"{path}.{field}", f"{field} does not match the verified schedule.")
            elif isinstance(actual, bool) or actual != expected:
                add_error("satellite_utilization_mismatch", f"{path}.{field}", f"{field} does not match the verified schedule.")

    return {
        "engine": "SCOPE",
        "verification_version": 1,
        "status": "valid" if not errors else "invalid",
        "valid": not errors,
        "summary": {
            "mission_requests": len(mission.requests),
            "scheduled_observations": len(schedule),
            "unplanned_requests": len(expected_unplanned),
            "mandatory_requests": len(mandatory_ids),
            "mandatory_requests_scheduled": len(mandatory_ids.intersection(scheduled_ids)),
            "errors": len(errors),
        },
        "errors": errors,
        "limitations": [
            "Verification checks internal consistency against the supplied mission and opportunity windows.",
            "Verification does not re-run optimization or prove that a valid schedule is globally optimal.",
            "Verification cannot establish orbital visibility, physical spacecraft feasibility, or flight readiness.",
        ],
    }
