"""Static mission preflight diagnostics.

This module screens each supplied opportunity against request and satellite
constraints before the combinatorial planner is invoked. It deliberately does
not claim that a mission is globally schedulable.
"""

from __future__ import annotations

from typing import Any

from .models import Mission

_REJECTION_RULES = (
    ("window_too_short", "Opportunity window is shorter than the requested observation."),
    ("minimum_elevation_not_met", "Opportunity elevation is below the request minimum."),
    ("maximum_cloud_cover_exceeded", "Opportunity cloud cover exceeds the request maximum."),
    ("satellite_slew_limit_exceeded", "Opportunity slew exceeds the satellite limit."),
    ("satellite_observation_budget_too_small", "Satellite cumulative observation budget is shorter than this request."),
    ("satellite_energy_budget_too_small", "Satellite energy budget is smaller than this opportunity cost."),
)


def diagnose_mission(mission: Mission) -> dict[str, Any]:
    """Return deterministic, per-request static eligibility diagnostics."""
    satellites = {satellite.id: satellite for satellite in mission.satellites}
    request_reports: list[dict[str, Any]] = []
    total_windows = 0
    eligible_windows = 0
    blocked_requests = 0
    mandatory_blockers: list[str] = []

    for request in sorted(mission.requests, key=lambda item: item.id):
        rejection_counts = {code: 0 for code, _ in _REJECTION_RULES}
        eligible_for_request = 0
        for opportunity in request.opportunities:
            total_windows += 1
            satellite = satellites[opportunity.satellite_id]
            failed: list[str] = []
            if (opportunity.end - opportunity.start).total_seconds() < request.duration_seconds:
                failed.append("window_too_short")
            if opportunity.elevation_deg < request.min_elevation_deg:
                failed.append("minimum_elevation_not_met")
            if opportunity.cloud_cover > request.max_cloud_cover:
                failed.append("maximum_cloud_cover_exceeded")
            if satellite.max_slew_deg is not None and opportunity.slew_deg > satellite.max_slew_deg:
                failed.append("satellite_slew_limit_exceeded")
            if (satellite.max_observation_seconds is not None
                    and request.duration_seconds > satellite.max_observation_seconds):
                failed.append("satellite_observation_budget_too_small")
            if (satellite.max_energy_units is not None
                    and opportunity.energy_units > satellite.max_energy_units + 1e-9):
                failed.append("satellite_energy_budget_too_small")
            if not failed:
                eligible_for_request += 1
                eligible_windows += 1
            for code in failed:
                rejection_counts[code] += 1

        rejection_counts = {
            code: count for code, count in rejection_counts.items() if count
        }
        has_candidates = eligible_for_request > 0
        if not has_candidates:
            blocked_requests += 1
            if request.mandatory:
                mandatory_blockers.append(request.id)

        if not request.opportunities:
            blocking_reasons = ["no_opportunity_windows"]
        elif not has_candidates:
            blocking_reasons = list(rejection_counts)
        else:
            blocking_reasons = []

        request_reports.append({
            "request_id": request.id,
            "target_id": request.target_id,
            "mandatory": request.mandatory,
            "status": "eligible" if has_candidates else "blocked",
            "opportunity_windows_received": len(request.opportunities),
            "eligible_opportunity_windows": eligible_for_request,
            "rejection_counts": rejection_counts,
            "blocking_reasons": blocking_reasons,
        })

    return {
        "engine": "SCOPE",
        "diagnostic_scope": "static_candidate_screening_only",
        "status": "blocked" if mandatory_blockers else "ready",
        "summary": {
            "requests_received": len(mission.requests),
            "opportunity_windows_received": total_windows,
            "eligible_opportunity_windows": eligible_windows,
            "requests_with_eligible_opportunities": len(mission.requests) - blocked_requests,
            "requests_without_eligible_opportunities": blocked_requests,
            "mandatory_requests_blocked": len(mandatory_blockers),
        },
        "mandatory_blockers": mandatory_blockers,
        "requests": request_reports,
        "limitations": [
            "Preflight screening does not solve temporal conflicts between requests.",
            "Cumulative resource interactions, turnaround, and target revisit conflicts require a planning run.",
            "A ready result means mandatory requests have at least one statically eligible opportunity, not that a feasible schedule is guaranteed.",
        ],
    }
