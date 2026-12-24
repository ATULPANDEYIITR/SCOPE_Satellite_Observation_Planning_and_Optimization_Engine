"""Deterministic, bounded exact observation scheduling."""

from __future__ import annotations

from dataclasses import dataclass
import math
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import Mission, ObservationRequest, Opportunity, Satellite


@dataclass(frozen=True)
class _Candidate:
    request: ObservationRequest
    opportunity: Opportunity
    satellite: Satellite
    score: float


@dataclass(frozen=True)
class _Scheduled:
    request: ObservationRequest
    satellite: Satellite
    start: datetime
    end: datetime
    opportunity: Opportunity
    score: float


def _score(request: ObservationRequest, opportunity: Opportunity) -> float:
    """Stable utility function; inputs are normalized by mission validation."""
    raw = (
        request.priority * 100.0
        + opportunity.quality * 25.0
        + opportunity.elevation_deg * 0.2
        - opportunity.cloud_cover * 20.0
        - opportunity.slew_deg * 0.05
    )
    # Match std::round for positive utilities in the native implementation.
    return math.floor(raw * 1_000_000.0 + 0.5) / 1_000_000.0


def _time_text(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class ObservationPlanner:
    """Maximize total request utility while respecting resource constraints."""

    def plan(self, mission: Mission) -> dict[str, Any]:
        satellites = {sat.id: sat for sat in mission.satellites}
        candidates: dict[str, list[_Candidate]] = {}
        reasons: dict[str, str] = {}

        for request in mission.requests:
            eligible: list[_Candidate] = []
            for opportunity in request.opportunities:
                satellite = satellites[opportunity.satellite_id]
                if opportunity.end - opportunity.start < timedelta(seconds=request.duration_seconds):
                    continue
                if opportunity.elevation_deg < request.min_elevation_deg:
                    continue
                if opportunity.cloud_cover > request.max_cloud_cover:
                    continue
                if satellite.max_slew_deg is not None and opportunity.slew_deg > satellite.max_slew_deg:
                    continue
                eligible.append(_Candidate(request, opportunity, satellite, _score(request, opportunity)))
            eligible.sort(key=lambda item: (-item.score, item.opportunity.start, item.satellite.id))
            candidates[request.id] = eligible
            if not eligible:
                if not request.opportunities:
                    reasons[request.id] = "no_opportunity_windows"
                else:
                    reasons[request.id] = "opportunities_failed_static_constraints"

        # Constrained-first order is a traversal heuristic only. The search branches over
        # every remaining request at each level, so a flexible high-value task cannot
        # lock a narrow opportunity merely because it was visited first.
        ordered = sorted(
            mission.requests,
            key=lambda request: (
                len(candidates[request.id]),
                -max((item.score for item in candidates[request.id]), default=0.0),
                -request.priority,
                request.id,
            ),
        )
        best_by_request = {
            request.id: max((item.score for item in candidates[request.id]), default=0.0)
            for request in ordered
        }
        mandatory_ids = {request.id for request in mission.requests if request.mandatory}
        best_score = -1.0 if mandatory_ids else 0.0
        best_schedule: tuple[_Scheduled, ...] = ()
        best_valid = not mandatory_ids
        nodes = 0
        truncated = False
        limit = mission.max_search_nodes

        def earliest_slot(candidate: _Candidate, schedule: tuple[_Scheduled, ...]) -> datetime | None:
            request = candidate.request
            opportunity = candidate.opportunity
            satellite = candidate.satellite
            start = opportunity.start
            duration = timedelta(seconds=request.duration_seconds)
            same_satellite = sorted(
                (item for item in schedule if item.satellite.id == satellite.id),
                key=lambda item: item.start,
            )
            same_target = [item for item in schedule if item.request.target_id == request.target_id]

            # Find the first gap. Target revisit adjustments can move a task into a
            # satellite reservation, so repeat until both constraint sets are stable.
            for _ in range(len(schedule) + 2):
                previous = start
                for reserved in same_satellite:
                    gap = timedelta(seconds=satellite.turnaround_seconds)
                    if reserved.start - start >= duration + gap:
                        break
                    if start - reserved.end >= gap:
                        continue
                    try:
                        start = reserved.end + gap
                    except OverflowError:
                        return None
                for reserved in same_target:
                    revisit = max(request.min_revisit_seconds, reserved.request.min_revisit_seconds)
                    if revisit and abs((start - reserved.start).total_seconds()) < revisit:
                        try:
                            start = reserved.start + timedelta(seconds=revisit)
                        except OverflowError:
                            return None
                if start == previous:
                    return start if opportunity.end - start >= duration else None
                if opportunity.end - start < duration:
                    return None
            return None

        def schedule_key(items: tuple[_Scheduled, ...]) -> tuple[tuple[str, str, str], ...]:
            return tuple(sorted((_time_text(item.start), item.request.id, item.satellite.id) for item in items))

        def visit(pending: tuple[ObservationRequest, ...], score: float, schedule: tuple[_Scheduled, ...]) -> None:
            nonlocal nodes, truncated, best_score, best_schedule, best_valid
            if truncated:
                return
            if nodes >= limit:
                truncated = True
                return
            nodes += 1

            selected_now = {item.request.id for item in schedule}
            mandatory_satisfied = mandatory_ids.issubset(selected_now)
            if mandatory_satisfied and (score > best_score + 1e-9 or (
                abs(score - best_score) <= 1e-9
                and (len(schedule) > len(best_schedule)
                     or (len(schedule) == len(best_schedule) and schedule_key(schedule) < schedule_key(best_schedule)))
            )):
                best_score = score
                best_schedule = schedule
                best_valid = True

            upper_bound = score + sum(best_by_request[item.id] for item in pending)
            if upper_bound < best_score - 1e-9:
                return

            for pending_index, request in enumerate(pending):
                next_pending = pending[:pending_index] + pending[pending_index + 1:]
                for candidate in candidates[request.id]:
                    satellite_items = [item for item in schedule if item.satellite.id == candidate.satellite.id]
                    if candidate.satellite.max_observations is not None and len(satellite_items) >= candidate.satellite.max_observations:
                        continue
                    used_seconds = sum(item.request.duration_seconds for item in satellite_items)
                    if (candidate.satellite.max_observation_seconds is not None
                            and used_seconds + request.duration_seconds > candidate.satellite.max_observation_seconds):
                        continue
                    used_energy = sum(item.opportunity.energy_units for item in satellite_items)
                    if (candidate.satellite.max_energy_units is not None
                            and used_energy + candidate.opportunity.energy_units > candidate.satellite.max_energy_units + 1e-9):
                        continue
                    start = earliest_slot(candidate, schedule)
                    if start is None:
                        continue
                    end = start + timedelta(seconds=request.duration_seconds)
                    scheduled = _Scheduled(request, candidate.satellite, start, end, candidate.opportunity, candidate.score)
                    visit(next_pending, score + candidate.score, schedule + (scheduled,))
                    if truncated:
                        return

        visit(tuple(ordered), 0.0, ())

        selected_ids = {item.request.id for item in best_schedule}
        output_schedule = sorted(best_schedule, key=lambda item: (item.start, item.satellite.id, item.request.id))
        scheduled_rows = [
            {
                "request_id": item.request.id,
                "target_id": item.request.target_id,
                "satellite_id": item.satellite.id,
                "start": _time_text(item.start),
                "end": _time_text(item.end),
                "duration_seconds": item.request.duration_seconds,
                "priority": item.request.priority,
                "elevation_deg": item.opportunity.elevation_deg,
                "cloud_cover": item.opportunity.cloud_cover,
                "slew_deg": item.opportunity.slew_deg,
                "quality": item.opportunity.quality,
                "energy_units": item.opportunity.energy_units,
                "mandatory": item.request.mandatory,
                "utility_score": item.score,
            }
            for item in output_schedule
        ]

        unplanned: list[dict[str, str]] = []
        for request in sorted(mission.requests, key=lambda item: item.id):
            if request.id in selected_ids:
                continue
            reason = reasons.get(request.id)
            if reason is None:
                reason = "search_budget_exhausted" if truncated else "resource_or_revisit_conflict"
            unplanned.append({"request_id": request.id, "target_id": request.target_id,
                              "mandatory": request.mandatory, "reason": reason})

        total_seconds = sum(item.request.duration_seconds for item in best_schedule)
        horizon_seconds = (mission.end - mission.start).total_seconds()
        fleet_capacity_seconds = horizon_seconds * len(mission.satellites)
        utilization = {
            satellite.id: {
                "observations": sum(item.satellite.id == satellite.id for item in best_schedule),
                "scheduled_seconds": sum(item.request.duration_seconds for item in best_schedule if item.satellite.id == satellite.id),
                "time_utilization_ratio": round(sum(item.request.duration_seconds for item in best_schedule if item.satellite.id == satellite.id) / horizon_seconds, 6) if horizon_seconds else 0.0,
                "max_observation_seconds": satellite.max_observation_seconds,
                "remaining_observation_seconds": (None if satellite.max_observation_seconds is None else
                    satellite.max_observation_seconds - sum(item.request.duration_seconds for item in best_schedule if item.satellite.id == satellite.id)),
                "energy_units": round(sum(item.opportunity.energy_units for item in best_schedule if item.satellite.id == satellite.id), 6),
                "max_energy_units": satellite.max_energy_units,
                "remaining_energy_units": (None if satellite.max_energy_units is None else round(satellite.max_energy_units - sum(item.opportunity.energy_units for item in best_schedule if item.satellite.id == satellite.id), 6)),
                "energy_utilization_ratio": (None if satellite.max_energy_units is None else round(sum(item.opportunity.energy_units for item in best_schedule if item.satellite.id == satellite.id) / satellite.max_energy_units, 6)),
            }
            for satellite in sorted(mission.satellites, key=lambda item: item.id)
        }
        return {
            "engine": "SCOPE",
            "engine_version": "1.1.0",
            "status": ("unknown" if truncated else "infeasible") if not best_valid else ("feasible" if truncated else "optimal"),
            "horizon": {"start": _time_text(mission.start), "end": _time_text(mission.end)},
            "summary": {
                "requests_received": len(mission.requests),
                "observations_scheduled": len(scheduled_rows),
                "requests_unplanned": len(unplanned),
                "total_scheduled_seconds": total_seconds,
                "horizon_utilization_ratio": round(total_seconds / fleet_capacity_seconds, 6) if fleet_capacity_seconds else 0.0,
                "objective_score": round(max(0.0, best_score), 6),
                "eligible_opportunity_windows": sum(len(items) for items in candidates.values()),
                "requests_with_eligible_windows": sum(bool(items) for items in candidates.values()),
                "requests_without_eligible_windows": sum(not items for items in candidates.values()),
            },
            "solver": {
                "algorithm": "bounded_ordering_branch_and_bound",
                "optimality_proven": not truncated,
                "mandatory_requests_satisfied": best_valid,
                "mandatory_requests": len(mandatory_ids),
                "search_nodes": nodes,
                "max_search_nodes": limit,
                "budget_exhausted": truncated,
                "search_budget_utilization_ratio": round(nodes / limit, 6),
            },
            "satellite_utilization": utilization,
            "schedule": scheduled_rows,
            "unplanned": unplanned,
        }
