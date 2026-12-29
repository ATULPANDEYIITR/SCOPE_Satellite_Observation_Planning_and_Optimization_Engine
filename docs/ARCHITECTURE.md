# Architecture

## Components

1. **Input boundary (scope_engine.models)** parses untrusted JSON values into immutable dataclasses and enforces mission constraints.
2. **Preflight diagnostics (scope_engine.diagnostics)** screens each request/opportunity against static duration, elevation, cloud, slew and individual satellite time/energy constraints.
3. **Planner (scope_engine.planner)** applies mandatory-request and cumulative resource rules, then searches request orderings with bounded branch-and-bound.
4. **Artifact services (scope_engine.artifacts)** serialize schedule CSV and compact SHA-256 provenance manifests using atomic file replacement.
5. **Scenario comparison (scope_engine.comparison)** compares two result documents by request ID and reports schedule deltas without re-running the optimizer.
6. **Independent verifier (scope_engine.verification)** validates a serialized plan against its source mission, candidate opportunity windows, objective formula, time intervals, revisit constraints, and satellite resources. It does not call the planner.
7. **Result contract (schemas/plan-result.schema.json)** specifies the Python planner's machine-readable result shape. Schema validation checks document structure and primitive bounds; the semantic verifier checks mission-dependent and cross-field invariants.
8. **Dashboard generator (scope_engine.dashboard)** independently verifies the mission/plan pair, creates a bounded base64 payload, embeds locally bundled CSS/JavaScript, and writes a portable HTML report with a restrictive Content Security Policy.
9. **CLI (scope_engine.cli)** offers validation, preflight, planning, comparison, plan verification and dashboard generation.
10. **Native API (scope::ObservationPlanner)** exposes the scheduling domain through C++17 value types.
11. **Quality boundary** consists of Python tests, CTest, JSON Schemas, dashboard security/packaging tests, sample mission and GitHub Actions CI.

## Scheduling and verification lifecycle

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
       +--> JSON result / CSV schedule / provenance manifest
       |
       +--> Scenario comparison is a separate post-planning operation
       |
       v
    Result JSON Schema validation
       |
       v
    Independent plan verification (explicit CLI command)
       |
       +--> Validate plan semantics against the original mission
       +--> Return structured findings and verification exit code

## Objective and constraints

Candidate score:

    priority * 100 + quality * 25 + elevation_deg * 0.2 - cloud_cover * 20 - slew_deg * 0.05

The planner maximizes total selected score while enforcing interval, satellite availability, slew, observation count, cumulative observation time, energy, mandatory-task, turnaround and target-revisit constraints.

## Independent verification

The verifier consumes a validated mission model and a decoded plan-result document. It checks that each scheduled request is unique and belongs to the mission; the assigned satellite exists; the row matches a supplied opportunity; the interval duration and horizon are correct; and opportunity metrics and utility score match the mission and documented scoring formula.

It independently checks satellite turnaround, target revisit intervals, per-satellite observation count, cumulative observation time and energy. It also reconciles scheduled/unplanned request sets, summary totals, solver mandatory/budget flags, fleet utilization, satellite utilization, and the plan horizon.

A valid report means the result is internally consistent with the supplied mission. It does not prove the optimizer's global optimality, source data authenticity, orbital visibility, physical spacecraft feasibility, or flight readiness.

## Offline operator dashboard

The dashboard is an optional reporting layer over the existing offline planning engine. It does not start a web server, add a network API or change optimization behavior. The generator accepts the original mission JSON and plan result, runs the independent semantic verifier, and refuses to write a report if verification fails.

CSS and JavaScript are packaged under `scope_engine/web` and embedded in the generated HTML. The mission/plan payload is base64-encoded and placed in inert script data. A restrictive Content Security Policy permits only the generated inline script and style hashes and denies network connections, remote images, objects, forms and base URLs. Dynamic labels are inserted using DOM text APIs.

The UI provides keyboard-operable tabs, visible focus indicators, reduced-motion support, responsive layouts, dark/light themes, satellite/time filters and local CSV export. It does not persist preferences or transmit mission data. The generated report itself contains mission information and must be protected accordingly.

## Machine-readable result contract

The versioned [plan-result JSON Schema](../schemas/plan-result.schema.json) describes required result properties, status and solver enums, schedule/unplanned row structures, date-time fields, numeric ranges, and satellite utilization records. It is validated by the Python test suite. JSON Schema cannot express all cross-field semantics (for example, whether a request was actually present in the source mission); use the independent verifier for those checks.

The mission input contract remains in [mission.schema.json](../schemas/mission.schema.json).

## Artifact integrity

The run manifest fingerprints canonicalized decoded mission JSON and the complete plan result with SHA-256. Canonicalization sorts object keys, removes insignificant whitespace, encodes UTF-8 and rejects non-finite numbers. The manifest omits mission contents and is not a digital signature or source-authentication mechanism.

## Deliberate boundaries

SCOPE does not propagate orbits, calculate visibility, predict weather, model downlink/storage/power, perform attitude dynamics, issue spacecraft commands, or provide an API server. An upstream system must supply validated opportunity windows and resource inputs.
