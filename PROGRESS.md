# SCOPE progress

Updated: 2026-12-24

## Completed

- Confirmed repository ownership and administrator/push access for the connected GitHub account.
- Confirmed `main` is the default branch and is not protected.
- Created the `backup-before-agent` branch at the original commit `4c1475fa2ad7e744af1240d005ea3d527488876c`.
- Replaced the print-only Python program with a dependency-free, installable Python mission validation and scheduling package.
- Added deterministic opportunity filtering, bounded request-order branch-and-bound search, resource/revisit constraints, solver status and JSON/table output.
- Added a C++17 scheduler API, implementation, demo and CTest regression target.
- Added mission schema and sample input, Python tests, package metadata, and user-facing documentation.
- Added CI for Python 3.10-3.13, native C++ build/tests, and Docker build/smoke test.
- Added a non-root, one-shot CLI Docker image; no server or external service is assumed.

## Local verification

- Python suite: 27 tests passed in the local working copy.
- C++17 Release build and CTest: passed in the local working copy.
- README workflow: package install, sample validation, sample plan, clean-copy Python tests and native rebuild passed locally.
- Sample mission: 4 of 4 requests scheduled; local tested planner reported an optimal result after 113 search nodes.
- Secret scan was a manual source/config review; a dedicated secret-scanning binary was not available.

- Added mandatory request hard constraints with `optimal`, `feasible`, `infeasible`, and `unknown` outcomes.
- Added cumulative per-satellite observation-time and energy budgets, per-opportunity energy usage, and remaining-budget diagnostics.
- Extended Python/C++ models, JSON Schema, CLI exit codes, examples, documentation, and regression tests for the advanced controls.
- Bumped the software version to 1.1.0.

## Current remote state

- Core implementation pushed to `main` using fast-forward Git Data API updates.
- Commit currently in progress: the documentation/CI/container commit is being assembled after the core commit.
- GitHub Actions verification has not yet been observed.
- Direct `git clone` from the execution container was blocked by unavailable DNS/network access. GitHub reads and writes were completed through the connected GitHub integration instead.
- Docker was not installed in the execution container; the new hosted CI job is responsible for image build and smoke verification.

## Pending / blocked

- Inspect the GitHub Actions run triggered by the completed push and fix any CI failures.
- The GitHub integration exposed branch and Git-object operations but no tag creation operation. The backup branch is preserved; the requested `backup-before-agent` tag and release tag are not created.
- No live URL is expected: this is a command-line application and C++ library, not a web service, and no deployment target was configured.
