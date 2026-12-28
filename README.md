# SCOPE | Satellite Observation Planning and Optimization Engine

**Version 1.1.0**

SCOPE is a deterministic, bounded satellite observation scheduler. It converts supplied satellite opportunity windows and observation requests into a resource-feasible mission plan. The repository includes a Python command-line application, a C++17 scheduling library and demo, a JSON Schema, a sample mission, automated tests, and a container image definition.

> **Scope boundary:** SCOPE schedules visibility/opportunity windows that are already available. It does not propagate orbits, calculate ephemerides, predict access windows, model attitude dynamics, or connect to a spacecraft. Supply windows from a separately validated orbit/mission analysis system. SCOPE is a planning aid and is not flight-certified software.

## Capabilities

- Validates mission JSON, timestamp offsets, identifiers, numeric ranges, references, and resource constraints before planning.
- Screens every opportunity window with a dedicated preflight command and reports per-request static rejection reasons.
- Schedules observations against satellite windows and enforces duration, slew, elevation, cloud-cover, turnaround, revisit, per-satellite observation-count, observation-time, and energy limits.
- Maximizes a documented deterministic utility score with a bounded branch-and-bound ordering search.
- Supports mandatory requests and reports optimal, feasible, infeasible, or unknown results with search and resource diagnostics.
- Emits a readable terminal schedule or stable machine-readable JSON.
- Writes output through a temporary file and atomic replacement, and refuses to overwrite the input mission.
- Provides an independent C++17 API and native demonstration executable.
- Runs Python, C++ and container checks in GitHub Actions.

## Repository layout

    .
    |-- .github/workflows/ci.yml
    |-- docs/                    Architecture, schema, operations and diagnostics guides
    |-- examples/mission.json    Reproducible example mission
    |-- include/scope/           Public C++ API
    |-- schemas/                 JSON Schema for mission files
    |-- scope_engine/            Python models, validation, diagnostics, planner and CLI
    |-- src/                     C++17 implementation
    |-- tests/                   Python and C++ tests
    |-- CMakeLists.txt
    |-- Dockerfile
    |-- PLAN.md
    |-- PROGRESS.md
    |-- main.py                  Compatibility CLI entry point
    |-- main.cpp                 Native scheduler demo
    |-- pyproject.toml

## Requirements

- Python 3.10 or later for the CLI.
- CMake 3.20 or later and a C++17 compiler for the native library.
- Docker Engine only when building/running the container.
- Runtime Python dependencies: none. Pytest is installed only for development and CI.

## Install and run

From the repository root:

    python -m venv .venv
    # Linux/macOS:
    . .venv/bin/activate
    # Windows PowerShell:
    # .venv\Scripts\Activate.ps1

    python -m pip install -e ".[dev]"
    python -m scope_engine validate examples/mission.json
    python -m scope_engine diagnose examples/mission.json
    python -m scope_engine plan examples/mission.json

The equivalent compatibility entry point is python main.py. After installation, the scope-plan command is available.

## Preflight diagnostics

Run static eligibility screening before optimization:

    scope-plan diagnose examples/mission.json
    scope-plan diagnose examples/mission.json --format json

The diagnostic report identifies opportunities rejected by duration, elevation, cloud-cover, slew and individual satellite observation-time/energy limits. It reports mandatory requests without statically eligible windows. See docs/DIAGNOSTICS.md for exit codes and limitations. Preflight does not prove global schedule feasibility; run the optimizer after reviewing blockers.

## Plan output

Human-readable schedule:

    scope-plan plan examples/mission.json

Machine-readable JSON to stdout:

    scope-plan plan examples/mission.json --format json

Write a JSON plan to a file without printing it:

    scope-plan plan examples/mission.json --output plan-output.json --quiet

Validate input only:

    scope-plan validate examples/mission.json

Override the solver budget for one invocation:

    scope-plan plan examples/mission.json --max-search-nodes 250000

Exit code 0 indicates successful validation or a mandatory-compliant plan. Exit code 2 indicates invalid input or an I/O error. Exit code 3 indicates proven mandatory infeasibility (or a preflight mandatory blocker); exit code 4 means the search budget ended before a mandatory-compliant plan was found.

## Mission input

The full schema is in schemas/mission.schema.json, with field semantics in docs/INPUT_SCHEMA.md. The example uses UTC timestamps.

A mission has:
- horizon.start and horizon.end: ISO 8601 timestamps with timezone offsets. Whole-second precision is required.
- satellites: unique satellite IDs and optional slew, turnaround, observation-count, cumulative observation-time, and energy limits.
- requests: unique request IDs, target IDs, priority (1 to 5), required duration, optional mandatory flag and environmental constraints, and one or more opportunity windows.
- Optional max_search_nodes: search limit, from 1 to 5,000,000.

Each opportunity contains a satellite ID, a non-empty start/end window inside the mission horizon, elevation, cloud cover, slew angle, quality, and an optional energy cost. Values are normalized to UTC. Opportunity intervals are treated as half-open for scheduling: the observation's end must be no later than the window end.

## Optimization model

For each eligible request/opportunity pair, SCOPE calculates:

    priority * 100 + quality * 25 + elevation_deg * 0.2 - cloud_cover * 20 - slew_deg * 0.05

The deterministic search explores request orderings and candidate windows. It enforces resource occupancy and configured constraints, then selects the highest total utility score. A tie prefers more scheduled observations and then a stable chronological identifier ordering.

Mandatory requests are hard constraints, not high-priority preferences. A capped search returns feasible only when all mandatory requests are scheduled; otherwise it returns unknown. A completed search with no mandatory-compliant schedule returns infeasible. Increase the budget for a harder mission only after considering the time and memory cost.

## Advanced mission controls

| Field | Location | Meaning |
|---|---|---|
| mandatory | Request | Hard requirement. Every request marked true must be scheduled. |
| max_observation_seconds | Satellite | Cumulative imaging-time budget for that satellite over the mission horizon. |
| max_energy_units | Satellite | Maximum cumulative energy units consumed by selected observations. |
| energy_units | Opportunity | Energy cost of selecting that opportunity; defaults to 1. |

The result exposes each satellite's used and remaining observation-time and energy budget. It also reports eligible opportunity-window counts and search-budget utilization. See docs/OPTIMIZATION.md for the objective, hard constraints, search strategy, and solver contract.

## Native C++17 library

Build and test using CMake:

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build --config Release --parallel
    ctest --test-dir build --output-on-failure

Run the native demo:

    ./build/scope-demo --demo

On Windows, the executable is typically build/Release/scope-demo.exe with multi-configuration generators. The public header is include/scope/scheduler.hpp; link consumer applications against the scope_core CMake target. The Python CLI is the supported complete JSON workflow.

## Container

Build the image:

    docker build -t scope-planner:local .

Validate and plan the included sample:

    docker run --rm scope-planner:local validate /app/examples/mission.json
    docker run --rm scope-planner:local plan /app/examples/mission.json

The image runs as a non-root user. It is a one-shot CLI container, not a web service.

## Configuration

| Setting | Default | Meaning |
|---|---:|---|
| SCOPE_MAX_SEARCH_NODES | 100000 | Default maximum search nodes. A CLI --max-search-nodes value takes precedence. |
| --max-search-nodes | environment/default | Per-run solver budget (1 to 5,000,000). |

See .env.example. The application does not require API keys, credentials, a database, telemetry, or network access.

## Tests and quality gates

    python -m pip install -e ".[dev]"
    python -m pytest -q
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build --config Release --parallel
    ctest --test-dir build --output-on-failure

GitHub Actions runs the Python suite on Python 3.10 through 3.13, builds/tests the C++17 project, and builds/runs a Docker smoke test on pushes to main, pull requests, and manual dispatch.

## Troubleshooting

- No module named scope_engine: run commands from the repository root or install the package with python -m pip install -e ".[dev]".
- Timestamp validation error: use ISO 8601 with a timezone, for example 2026-12-24T00:00:00Z; fractional seconds are intentionally rejected.
- Unknown satellite reference: each opportunity's satellite_id must exactly match one declared satellite ID.
- No eligible opportunities: run scope-plan diagnose mission.json and inspect the rejection counts.
- Feasible rather than optimal: search stopped at its node budget. Review solver.search_nodes and raise the cap deliberately.
- CMake cannot find a compiler: install a C++17 toolchain and CMake 3.20+, then rerun configuration.

## Operational and safety notes

Review docs/OPERATIONS.md before using generated schedules operationally. Validate the source and freshness of opportunity windows, check time bases, reconcile spacecraft constraints with authoritative mission rules, and require mission-operator review before execution. SCOPE does not establish real-world visibility or guarantee that supplied inputs represent a physically achievable trajectory.

Security reporting: see SECURITY.md. Contribution guidance: see CONTRIBUTING.md.
