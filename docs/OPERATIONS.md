# Operations guide

## Before a planning run

1. Obtain opportunity windows from an approved orbit/access analysis source.
2. Confirm source revision, generation time, UTC conversion, target identifiers, and horizon consistency.
3. Reconcile satellite slew, turnaround, observation-count, cumulative observation-time, and energy limits with authoritative mission constraints. Mark non-negotiable requests as mandatory: true.
4. Validate the input file with scope-plan validate mission.json.
5. Run scope-plan diagnose mission.json and resolve any mandatory blockers. Inspect optional requests with no statically eligible windows as well.
6. Generate a plan and inspect status, unplanned reasons, objective, and solver metadata.
7. Have the responsible mission planner review the plan before any operational decision.

## Preflight interpretation

Preflight counts static rejection causes for each opportunity. Counts are non-exclusive because one opportunity can fail multiple criteria. A ready status means only that every mandatory request has at least one statically eligible opportunity. It does not establish that all mandatory requests can be scheduled together. Temporal overlap, turnaround, target revisit, and cumulative resource interactions are evaluated by the optimizer.

## Search budget

The default maximum is 100,000 search nodes. Override it with SCOPE_MAX_SEARCH_NODES or the per-command --max-search-nodes option. The command-line option takes precedence. The valid range is 1 to 5,000,000.

A result with status=optimal means all mandatory requests were scheduled and the objective optimum was proven for the supplied model. A result with status=feasible means all mandatory requests were scheduled, but the node budget stopped the search before optimality was proven. infeasible means the completed search proved no schedule can include every mandatory request. unknown means the search budget ended before a mandatory-compliant schedule was found. A large search budget can increase runtime and memory use.

## Output handling

Use --output to write the full JSON result. SCOPE creates parent directories, writes a temporary file in the target directory, flushes it, and atomically replaces the destination. It refuses to write over the input file. Store mission input and output under access controls appropriate to their classification.

## Container

The Docker image runs the same CLI as a non-root user and contains the example mission. Mount input folders read-only and output folders writable when processing external missions. Do not bake operational mission files into an image.

## Failure handling

- A validation error returns exit code 2 and an actionable message.
- An I/O failure returns exit code 2; inspect directory permissions, disk space, and path spelling.
- A feasible result is not an optimality proof. infeasible is a proven failure to satisfy mandatory requests. unknown means no mandatory-compliant schedule was found before the search cap, not that infeasibility was proven. Review solver.search_nodes and the mandatory request list before retrying with a larger cap.
- Preflight returns exit code 3 when a mandatory request has no statically eligible opportunity; this is a static blocker, not a substitute for the optimizer's full feasibility result.
- Requests in unplanned include a reason such as no windows, static eligibility failure, resource/revisit conflict, or search budget exhaustion.

## Safety boundary

The optimizer is not an orbit propagator, weather model, attitude controller, command system, or flight-certified component. The quality and physical validity of supplied opportunity windows and constraints must be independently confirmed. Never execute a generated schedule without the required mission review and authorization.
