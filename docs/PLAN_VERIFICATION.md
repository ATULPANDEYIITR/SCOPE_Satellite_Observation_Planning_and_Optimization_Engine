# Independent plan verification

## Purpose

`scope-plan verify` checks a saved SCOPE plan-result JSON document against the exact source mission used to generate it. The verifier is a separate validation pass; it does not call the optimizer or trust the solver's claim that its own output is correct.

## Usage

    scope-plan plan examples/mission.json --output plan.json --quiet
    scope-plan verify examples/mission.json plan.json
    scope-plan verify examples/mission.json plan.json --format json

The source mission is parsed using the same strict mission input boundary as normal planning. The plan result is read as JSON and checked semantically.

## Checks performed

- Mission horizon matches the plan horizon.
- Every scheduled request and satellite exists in the source mission; requests are scheduled at most once.
- Target, priority and mandatory fields match the source request.
- Start/end timestamps are timezone-aware, use whole-second precision, remain inside the horizon, and match the requested duration.
- The selected satellite, time interval and opportunity metrics match at least one supplied opportunity window for that request.
- Elevation, cloud-cover and static slew constraints are respected.
- Utility score matches the documented SCOPE score formula.
- Satellite observations do not overlap and satisfy turnaround time.
- Requests for the same target satisfy the pairwise revisit interval.
- Satellite observation count, cumulative observation-time and energy budgets are respected.
- Scheduled and unplanned request lists are complete and disjoint.
- Summary counts, total scheduled seconds, objective score and fleet utilization match the schedule.
- Solver mandatory-feasibility, search-budget and optimality flags are internally consistent.
- Per-satellite utilization and remaining-resource summaries match the schedule.

The verifier returns stable finding objects with `code`, `path`, and `message` fields. Consumers should use codes for machine decisions and treat messages as explanatory text.

## Exit codes

| Code | Meaning |
|---:|---|
| 0 | Verification passed |
| 2 | Input JSON, mission validation or file access error |
| 5 | Plan document failed one or more semantic checks |

## Interpretation and limitations

A valid result establishes internal consistency between the plan document and the supplied mission. It does not establish that the optimizer found the global optimum, that opportunity windows accurately represent orbital visibility, that external inputs are authentic or current, or that a spacecraft can physically execute the schedule.

Always run verification with the exact mission source used for planning. Changing the mission after planning can legitimately make a formerly valid result fail verification. The verifier only understands the Python CLI plan-result contract; it is not a parser for the separate native C++ demonstration output.
