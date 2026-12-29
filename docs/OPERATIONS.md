# Operations guide

## Before a planning run

1. Obtain opportunity windows from an approved orbit/access analysis source.
2. Confirm source revision, generation time, UTC conversion, target identifiers, and horizon consistency.
3. Reconcile satellite slew, turnaround, observation-count, cumulative observation-time, and energy limits with authoritative mission constraints. Mark non-negotiable requests as mandatory.
4. Validate the input file with `scope-plan validate mission.json`.
5. Run `scope-plan diagnose mission.json` and resolve any mandatory blockers.
6. Generate a plan and inspect its status, unplanned reasons, objective, and solver metadata.
7. Export CSV and provenance artifacts where downstream review or records management requires them.
8. Run `scope-plan verify mission.json plan.json` against the exact mission used to create the plan. Resolve every verification finding and regenerate/re-verify the plan after a change.
9. Have the responsible mission planner review the verified plan before any operational decision.

## Preflight interpretation

Preflight counts static rejection causes for each opportunity. Counts are non-exclusive because one opportunity can fail multiple criteria. A ready status means only that every mandatory request has at least one statically eligible opportunity. It does not establish that all mandatory requests can be scheduled together.

## Plan verification

The independent verifier checks the saved plan against the supplied mission. It validates request and satellite identifiers, opportunity-window membership, timestamp/horizon consistency, duration, source opportunity metrics, utility-score calculation, mandatory flags, summary totals, solver feasibility/budget flags, satellite turnaround, target revisit, cumulative observation-time and energy budgets, and utilization summaries.

A valid verification report means that the result is internally consistent with the mission file provided to the verifier. It does not re-run the optimizer, prove global optimality, authenticate the opportunity source, or establish physical/orbital feasibility. Always verify with the exact source mission used for planning.

The CLI returns exit code 0 for a valid result, 5 when semantic verification finds one or more errors, and 2 for invalid JSON or file-access errors.

## Planning artifacts

Use separate output paths for JSON, CSV and manifest files. Output files are atomically replaced and must not resolve to the mission input. The manifest fingerprints canonical parsed JSON and the plan result; it does not contain mission content, prove supplier identity, or establish physical validity. Keep all artifacts under the mission's access-control and retention rules.

## Interactive offline dashboard

After generating a plan, produce a portable local HTML report:

    scope-plan dashboard mission.json plan.json --output reports/mission-dashboard.html

Open the HTML file directly in a modern browser. It provides a mission overview, coverage and resource charts, a UTC observation timeline, per-satellite filtering, searchable request and schedule registers, CSV export, theme switching and an assurance panel.

Dashboard generation independently verifies the plan against the exact source mission and refuses to write the report when semantic verification fails. The HTML embeds the mission, plan, preflight and verification report with bundled CSS and JavaScript. No web server, internet connection, CDN, remote font or telemetry endpoint is needed.

**Data handling:** the HTML contains a copy of the supplied mission and plan. Apply the same retention, classification, access and sharing rules as the source mission. Do not publish operational plans on public sites or unapproved file-sharing services. The offline design and CSP reduce network and script-injection risks but do not encrypt the report.

## Scenario comparison

Compare baseline and candidate plan JSON documents using `scope-plan compare`. Use the same SCOPE version and mission baseline for a like-for-like interpretation. The report identifies schedule changes and score deltas; it does not validate the source mission or explain causal trade-offs.

## Search budget

The default maximum is 100,000 search nodes. Override it with `SCOPE_MAX_SEARCH_NODES` or the per-command `--max-search-nodes` option. The valid range is 1 to 5,000,000.

`optimal` means all mandatory requests were scheduled and the objective optimum was proven. `feasible` means all mandatory requests were scheduled, but the node budget stopped the search before optimality was proven. `infeasible` means completed search proved no schedule can include every mandatory request. `unknown` means the search budget ended before a mandatory-compliant schedule was found.

## Container and failure handling

The Docker image runs the CLI as a non-root user. Mount input folders read-only and output folders writable. Do not bake operational mission files into an image. Validation and I/O failures return exit code 2; a mandatory preflight blocker or proven mandatory infeasibility returns 3; unresolved mandatory feasibility after search-budget exhaustion returns 4; failed plan verification returns 5.

## Safety boundary

The optimizer is not an orbit propagator, weather model, attitude controller, command system, or flight-certified component. The quality and physical validity of supplied opportunity windows and constraints must be independently confirmed. Never execute a generated schedule without the required mission review and authorization.
