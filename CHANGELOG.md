# Changelog

All notable changes are documented here.

## 1.2.0 - 2026-12-29

- Added independent semantic verification of generated plan JSON against the validated source mission.
- Added the `scope-plan verify` command with structured findings and a distinct verification-failure exit code (5).
- Added a versioned JSON Schema for plan-result documents and development-time schema validation tests.
- Added regression coverage for mission mapping, opportunity windows, score integrity, timing, turnaround, revisit, and cumulative satellite resource limits.
- Upgraded GitHub Actions checkout and Python setup to Node 24-compatible current major releases.

## Unreleased

- Added a preflight diagnostics command with per-opportunity rejection counts and mandatory blocker detection.
- Added stable CSV schedule export and compact SHA-256 provenance manifests.
- Added deterministic plan-to-plan comparison for schedule changes and objective deltas.
- Added a repeatable planner wall-clock benchmark runner.
- Expanded CI with source compilation, preflight and benchmark smoke tests, least-privilege checkout settings, timeouts and Linux/macOS/Windows C++ builds.
- Added weekly Dependabot monitoring for Python packages, GitHub Actions and Docker base images.

## 1.1.0 - 2026-12-24

- Added mandatory observation requests with explicit infeasible and unknown solver outcomes.
- Added cumulative per-satellite observation-time and energy budgets.
- Added per-opportunity energy costs and remaining-budget diagnostics.
- Added deterministic schedule tie-breaking and distinct CLI exit codes for mandatory feasibility.

## Earlier development

- Implemented strict mission input validation, deterministic utility scoring and bounded branch-and-bound optimization.
- Added opportunity-window duration, satellite assignment, slew, elevation, cloud, turnaround, observation-count and target-revisit constraints.
- Added the C++17 scheduling library, Python CLI, packaging, Dockerfile, tests and GitHub Actions CI.
