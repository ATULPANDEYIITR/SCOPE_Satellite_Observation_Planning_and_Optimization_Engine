# Mission preflight diagnostics

The preflight command screens opportunity windows against request-level and satellite-level static constraints before the branch-and-bound search runs.

## Run

    python -m scope_engine diagnose examples/mission.json
    python -m scope_engine diagnose examples/mission.json --format json

The command validates the mission first and reports, per request:

- Total opportunity windows and statically eligible windows.
- Counts of windows rejected for insufficient duration, elevation, cloud cover, slew limit, observation-time budget, or energy budget.
- Mandatory requests without any statically eligible window.
- A readiness status for the static screening stage.

Exit codes:

- 0: every mandatory request has at least one statically eligible opportunity.
- 2: invalid mission input or input I/O failure.
- 3: at least one mandatory request has no statically eligible opportunity.

## Interpretation

Rejection counts are non-exclusive: one opportunity can fail more than one rule, so the counts can sum to more than the total number of windows. The report is a preflight aid, not a proof of global feasibility. It does not resolve overlap, turnaround, same-target revisit interactions, or cumulative resource interactions between selected requests. Run plan after reviewing the report.
