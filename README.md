# SCOPE | Satellite Observation Planning and Optimization Engine

**Version 1.3.0**

SCOPE is a deterministic, bounded satellite observation scheduler. It converts supplied satellite opportunity windows and observation requests into a resource-feasible mission plan. The repository includes a Python command-line application, a C++17 scheduling library and demo, mission and plan-result JSON Schemas, a sample mission, automated tests, and a container image definition.

> **Scope boundary:** SCOPE schedules visibility/opportunity windows that are already available. It does not propagate orbits, calculate ephemerides, predict access windows, model attitude dynamics, or connect to a spacecraft. Supply windows from a separately validated orbit/mission analysis system. SCOPE is a planning aid and is not flight-certified software.

## Capabilities

- Strict mission JSON validation, timezone checks, numeric bounds and reference validation.
- Preflight opportunity diagnostics with per-request static rejection counts.
- Deterministic branch-and-bound planning with mandatory tasks, slew, elevation, cloud, turnaround, revisit and satellite resource constraints.
- Reproducible planning artifacts: JSON results, CSV schedule export and SHA-256 provenance manifest.
- Baseline-versus-candidate plan comparison with additions, removals, changed assignments and score deltas.
- Independent plan-result verification against the source mission, supplied opportunity windows, schedule timing, objective score, and satellite/target constraints.
- Versioned JSON Schemas for mission inputs and Python planner result documents.
- Interactive responsive offline dashboard with coverage and resource charts, satellite timeline, searchable request/schedule registers, CSV export, theme switching and plan assurance.
- Python CLI and independent C++17 scheduling API.
- Python, C++ and Docker quality checks in GitHub Actions.

## Repository layout

    .
    |-- .github/workflows/ci.yml
    |-- docs/                    Architecture, schema, operations, diagnostics, artifacts, dashboard and verification guides
    |-- examples/mission.json
    |-- include/scope/           Public C++ API
    |-- schemas/                 Mission and plan-result JSON Schemas
    |-- scope_engine/            Python models, diagnostics, planner, verification, dashboard, exports and CLI
    |   |-- web/                 Bundled dashboard CSS and JavaScript (offline assets)
    |-- src/                     C++17 implementation
    |-- tests/                   Python and C++ tests
    |-- CMakeLists.txt
    |-- Dockerfile
    |-- main.py
    |-- main.cpp
    |-- pyproject.toml

## Requirements and installation

- Python 3.10 or later.
- CMake 3.20+ and a C++17 compiler for the native library.
- Docker Engine only for container use.
- No runtime Python dependencies; pytest and jsonschema with non-GPL date-time format support are development-only dependencies.

    python -m venv .venv
    # Linux/macOS
    . .venv/bin/activate
    # Windows PowerShell
    # .venv\Scripts\Activate.ps1
    python -m pip install -e ".[dev]"

## Mission workflow

    scope-plan validate examples/mission.json
    scope-plan diagnose examples/mission.json
    scope-plan plan examples/mission.json

Preflight diagnostics identify statically ineligible opportunity windows and mandatory requests without any eligible candidate. A ready preflight does not prove global schedulability. See docs/DIAGNOSTICS.md.

### Export and verify planning artifacts

    scope-plan plan examples/mission.json --output output/plan.json --csv-output output/schedule.csv --manifest-output output/manifest.json --quiet
    scope-plan verify examples/mission.json output/plan.json

The verifier checks the saved plan independently against the source mission before downstream use. It validates mission/request mapping, opportunity-window membership, schedule duration, objective-score consistency, mandatory-task status, satellite turnaround, target revisit, and cumulative satellite resource limits. It does not re-run optimization or prove global optimality. See docs/PLAN_VERIFICATION.md.

The CSV file contains scheduled observation rows. The manifest records canonical SHA-256 fingerprints for the mission and plan, solver configuration/results, engine version and generation time. See docs/ARTIFACTS.md.

### Interactive mission dashboard

Generate a portable HTML dashboard from a source mission and a saved plan:

    scope-plan plan examples/mission.json --output output/plan.json --quiet
    scope-plan dashboard examples/mission.json output/plan.json --output output/mission-dashboard.html

Open `output/mission-dashboard.html` in a modern browser. The dashboard includes request coverage, satellite capacity and priority visualizations, a UTC satellite timeline with filtering, searchable request and schedule registers, sortable schedule columns, CSV schedule export, light/dark themes and an independent assurance view. Dashboard generation runs the semantic verifier and refuses a plan that does not pass.

The HTML file is self-contained: no hosted web server, remote fonts, CDN, external scripts or network calls are used. It embeds the source mission and plan data, so store and share the report using the same access controls as the original files. See [docs/DASHBOARD.md](docs/DASHBOARD.md).

### Compare scenarios

    scope-plan compare baseline-plan.json candidate-plan.json
    scope-plan compare baseline-plan.json candidate-plan.json --format json --output comparison.json

Scenario comparison reports added/removed requests, changed assignments, unchanged requests and objective/observation deltas. See docs/SCENARIO_COMPARISON.md.

### Search budget

Use --max-search-nodes to override the solver budget (1 to 5,000,000), or set SCOPE_MAX_SEARCH_NODES. A feasible result has mandatory requests scheduled but lacks an optimality proof. An infeasible result means completed search proved mandatory constraints cannot all be satisfied. Unknown means the search budget ended before a mandatory-compliant plan was found.

## CLI exit codes

| Code | Meaning |
|---:|---|
| 0 | Command succeeded; plan verification found no consistency errors |
| 2 | Invalid input, file I/O, or command configuration error |
| 3 | Mandatory preflight blocker or proven mandatory infeasibility |
| 4 | Search budget ended before mandatory feasibility was established |
| 5 | Plan verification found one or more consistency errors |

## Native C++17 library

    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build --config Release --parallel
    ctest --test-dir build --output-on-failure
    ./build/scope-demo --demo

On Windows, the executable is typically build/Release/scope-demo.exe. The public header is include/scope/scheduler.hpp and the CMake target is scope_core.

## Container

    docker build -t scope-planner:local .
    docker run --rm scope-planner:local validate /app/examples/mission.json
    docker run --rm scope-planner:local plan /app/examples/mission.json

The image runs as a non-root user and exposes the one-shot CLI. It is not a web service.

## Testing

    python -m pip install -e ".[dev]"
    python -m pytest -q
    cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
    cmake --build build --config Release --parallel
    ctest --test-dir build --output-on-failure

GitHub Actions runs Python 3.10-3.13, C++17 and Docker checks. The Python suite includes independent plan verification, CLI, result-schema, dashboard output, Content Security Policy and escaping tests. CI also checks that the dashboard assets ship in the wheel and that the installed wheel and Docker image can generate a dashboard. The CLI does not require a database, API keys, credentials, telemetry, or network access.

## Operational and safety boundary

SCOPE is a planning aid, not flight-certified software. Validate opportunity-window source and freshness, reconcile model constraints with authoritative mission rules, and require mission-operator review before operational use. A manifest hash proves identity of the canonical input/result document, not origin authenticity or physical validity. Keep mission files and generated plans under appropriate access controls.

See docs/OPERATIONS.md, docs/DASHBOARD.md and SECURITY.md.
