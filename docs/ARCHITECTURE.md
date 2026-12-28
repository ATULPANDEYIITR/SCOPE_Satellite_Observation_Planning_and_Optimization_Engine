# Architecture

## Components

1. **Input boundary (scope_engine.models)** parses untrusted JSON values into immutable dataclasses. It rejects unknown properties, duplicate identifiers, missing timezone offsets, unsupported precision, numeric boundary violations, unknown satellite references, and opportunity windows outside the planning horizon.
2. **Preflight diagnostics (scope_engine.diagnostics)** screens every request/opportunity pair against static duration, elevation, cloud, slew and individual satellite time/energy limits. It identifies mandatory requests with no statically eligible window without invoking the optimizer.
3. **Planner (scope_engine.planner)** filters candidates using elevation, cloud, slew and duration constraints, then applies hard mandatory-request rules and cumulative satellite time/energy budgets. It searches request orderings with bounded branch-and-bound and selects a resource-feasible schedule.
4. **CLI (scope_engine.cli)** offers validation-only, preflight and planning commands, human-readable and JSON output, per-run limits and atomic output file creation. It never overwrites its input mission.
5. **Native API (scope::ObservationPlanner)** exposes the scheduling domain through C++17 value types and returns a schedule, unplanned request IDs, objective, node count, optimality flag, and mandatory-feasibility flag.
6. **Quality boundary** consists of Python regression tests, CTest, an input JSON Schema and a sample mission. GitHub Actions runs Python, C++ and container jobs.

## Scheduling lifecycle

    Mission JSON
       |
       v
    Strict validation and normalization
       |
       v
    Opportunity preflight screening
       |
       +--> Rejection counts and mandatory blockers
       |
       v
    Candidate scoring and bounded request-order search
       |
       +--> Candidate slot and resource checks
       |
       v
    Best feasible schedule
       |
       +--> Optimality proven
       |
       +--> Search budget exhausted (feasible only)
       |
       v
    Table / JSON result

## Objective and constraints

Candidate score:

    priority * 100 + quality * 25 + elevation_deg * 0.2 - cloud_cover * 20 - slew_deg * 0.05

The planner maximizes total selected score. It observes request durations, window bounds, satellite availability, optional per-satellite slew, count, cumulative observation-seconds and energy limits, opportunity energy costs, mandatory-request feasibility, turnaround separation, and same-target revisit separation. A constrained-first ordering is a traversal heuristic; the search branches over remaining request orderings to avoid giving a flexible request irreversible priority merely because of input order.

A node budget bounds compute. Exhausting the budget returns feasible when all mandatory requests have been scheduled, or unknown otherwise. A completed search with no mandatory-compliant schedule returns infeasible. The optimality_proven and mandatory_requests_satisfied fields make this distinction explicit.

## Deliberate boundaries

SCOPE does not propagate orbits, calculate visibility, predict weather, model downlink/storage/power, perform attitude dynamics, issue spacecraft commands, or provide an API server. An upstream system must supply valid opportunity windows and resource inputs. The Python CLI is the full JSON workflow; C++ is a typed native scheduling API.
