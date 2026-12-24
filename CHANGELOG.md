# Changelog

All notable changes are documented here.

## 1.1.0 - 2026-12-24

- Added mandatory observation requests with explicit infeasible and unknown solver outcomes.
- Added cumulative per-satellite observation-time and energy budgets.
- Added per-opportunity energy costs and remaining-budget diagnostics.
- Added deterministic schedule tie-breaking and distinct CLI exit codes for mandatory feasibility.

## Unreleased

- Replaced initialization-only Python/C++ programs with a satellite observation scheduling engine.
- Added strict mission input validation and a JSON Schema contract.
- Added deterministic utility scoring and bounded order-search optimization with explicit optimality reporting.
- Added constraints for opportunity duration, satellite assignment, slew, elevation, cloud cover, turnaround, observation count, and target revisit separation.
- Added terminal table/JSON output, atomic result writing, and a safe CLI.
- Added a C++17 library and demo, Python/C++ tests, packaging, Dockerfile, and GitHub Actions CI.
- Added architecture, input, operations, security, contribution, plan, and progress documentation.
