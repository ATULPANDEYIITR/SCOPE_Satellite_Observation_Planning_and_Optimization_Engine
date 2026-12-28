# Operations guide

## Before a planning run

1. Obtain opportunity windows from an approved orbit/access analysis source.
2. Confirm source revision, generation time, UTC conversion, target identifiers, and horizon consistency.
3. Reconcile satellite slew, turnaround, observation-count, cumulative observation-time, and energy limits with authoritative mission constraints. Mark non-negotiable requests as mandatory.
4. Validate the input file with scope-plan validate mission.json.
5. Run scope-plan diagnose mission.json and resolve any mandatory blockers.
6. Generate a plan and inspect status, unplanned reasons, objective, and solver metadata.
7. Export CSV and provenance artifacts where downstream review or records management requires them.
8. Have the responsible mission planner review the plan before any operational decision.

## Preflight interpretation

Preflight counts static rejection causes for each opportunity. Counts are non-exclusive because one opportunity can fail multiple criteria. A ready status means only that every mandatory request has at least one statically eligible opportunity. It does not establish that all mandatory requests can be scheduled together.

## Planning artifacts

Use separate output paths for JSON, CSV and manifest files. Output files are atomically replaced and must not resolve to the mission input. The manifest fingerprints canonical parsed JSON and the plan result; it does not contain mission content, prove supplier identity, or establish physical validity. Keep all artifacts under the mission's access-control and retention rules.

## Scenario comparison

Compare baseline and candidate plan JSON documents using scope-plan compare. Use the same SCOPE version and mission baseline for a like-for-like interpretation. The report identifies schedule changes and score deltas; it does not validate the source mission or explain causal trade-offs.

## Search budget

The default maximum is 100,000 search nodes. Override it with SCOPE_MAX_SEARCH_NODES or the per-command --max-search-nodes option. The valid range is 1 to 5,000,000.

optimal means all mandatory requests were scheduled and the objective optimum was proven. feasible means all mandatory requests were scheduled, but the node budget stopped the search before optimality was proven. infeasible means completed search proved no schedule can include every mandatory request. unknown means the search budget ended before a mandatory-compliant schedule was found.

## Container and failure handling

The Docker image runs the CLI as a non-root user. Mount input folders read-only and output folders writable. Do not bake operational mission files into an image. Validation and I/O failures return exit code 2; a mandatory preflight blocker or proven mandatory infeasibility returns 3; unresolved mandatory feasibility after search-budget exhaustion returns 4.

## Safety boundary

The optimizer is not an orbit propagator, weather model, attitude controller, command system, or flight-certified component. The quality and physical validity of supplied opportunity windows and constraints must be independently confirmed. Never execute a generated schedule without the required mission review and authorization.
