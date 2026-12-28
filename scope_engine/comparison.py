"""Deterministic comparison of two SCOPE plan result documents."""

from __future__ import annotations

import math
from typing import Any


def _plan_index(plan: Any, label: str) -> tuple[dict[str, dict[str, Any]], float]:
    if not isinstance(plan, dict):
        raise ValueError(f"{label} plan must be a JSON object")
    schedule = plan.get("schedule")
    summary = plan.get("summary")
    if not isinstance(schedule, list) or not isinstance(summary, dict):
        raise ValueError(f"{label} plan must contain schedule and summary objects")
    score = summary.get("objective_score")
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not math.isfinite(score):
        raise ValueError(f"{label} plan objective_score must be a finite number")

    indexed: dict[str, dict[str, Any]] = {}
    required = ("request_id", "target_id", "satellite_id", "start", "end", "duration_seconds")
    for position, row in enumerate(schedule):
        if not isinstance(row, dict) or any(not isinstance(row.get(key), str) or not row[key] for key in required[:5]):
            raise ValueError(f"{label} plan schedule[{position}] has missing or invalid identifiers/timestamps")
        request_id = row["request_id"]
        if request_id in indexed:
            raise ValueError(f"{label} plan contains duplicate scheduled request {request_id!r}")
        duration = row["duration_seconds"]
        if isinstance(duration, bool) or not isinstance(duration, int) or duration <= 0:
            raise ValueError(f"{label} plan schedule[{position}].duration_seconds must be a positive integer")
        indexed[request_id] = {key: row[key] for key in required}
    return indexed, float(score)


def compare_plans(baseline: Any, candidate: Any) -> dict[str, Any]:
    """Compare scheduled work, assignment changes and objective score."""
    before, before_score = _plan_index(baseline, "baseline")
    after, after_score = _plan_index(candidate, "candidate")

    before_ids = set(before)
    after_ids = set(after)
    added = sorted(after_ids - before_ids)
    removed = sorted(before_ids - after_ids)
    common = before_ids & after_ids
    changed: list[dict[str, Any]] = []
    unchanged: list[str] = []

    for request_id in sorted(common):
        if before[request_id] == after[request_id]:
            unchanged.append(request_id)
        else:
            changed.append({
                "request_id": request_id,
                "baseline": before[request_id],
                "candidate": after[request_id],
            })

    return {
        "engine": "SCOPE",
        "comparison": {
            "baseline_status": baseline.get("status"),
            "candidate_status": candidate.get("status"),
            "baseline_objective_score": round(before_score, 6),
            "candidate_objective_score": round(after_score, 6),
            "objective_score_delta": round(after_score - before_score, 6),
            "baseline_observations": len(before),
            "candidate_observations": len(after),
            "observation_count_delta": len(after) - len(before),
        },
        "scheduled_requests_added": added,
        "scheduled_requests_removed": removed,
        "changed_assignments": changed,
        "unchanged_requests": unchanged,
    }
