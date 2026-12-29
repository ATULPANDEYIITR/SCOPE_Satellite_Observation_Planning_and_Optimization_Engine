# SCOPE engineering roadmap

**Prepared:** 2026-12-29  
**Planning basis:** Repository assessment in [ASSESSMENT.md](ASSESSMENT.md)

This roadmap preserves SCOPE's existing offline Python CLI and C++17 library. Priorities reflect correctness and operational assurance before broader integrations. The list is a pipeline of development opportunities, not a claim that every item is already implemented or that every item should be delivered.

## Priority definitions

- **P0 — assurance:** correctness, result integrity, reproducibility, and release confidence.
- **P1 — planner capability:** richer planning semantics and scale-aware analysis.
- **P2 — integration:** optional interfaces that remain compatible with the offline core.
- **P3 — operational maturity:** packaging, diagnostics, and lifecycle quality.

## Prioritized development opportunities

| ID | Priority | Category | Development opportunity | Expected value |
|---|---|---|---|---|
| R01 | P0 | Reliability / API contract | Independent plan-result verifier and `verify` CLI command | Detect malformed, tampered, or constraint-violating plan files before reuse |
| R02 | P0 | Documentation / API contract | Versioned plan-result JSON Schema and semantic contract guide | Make downstream consumption explicit and testable |
| R03 | P0 | Testing / QA | Shared Python/C++ conformance fixtures for timing, revisit, turnaround, mandatory tasks, and resource budgets | Reduce cross-implementation behavior drift |
| R04 | P0 | Security / DevOps | Add dependency advisory scanning, secret scanning, and static-analysis workflow gates | Detect common supply-chain and source-level risks earlier |
| R05 | P0 | DevOps / release | Generate an SBOM and attach build provenance to tagged artifacts | Improve component inventory and release traceability |
| R06 | P1 | Planner architecture | Sequence-dependent slew transition constraints between successive observations | Model a more realistic satellite task sequence than per-window slew screening alone |
| R07 | P1 | Advanced planning | Configurable reserve/guard-band policies for time and energy | Avoid plans that consume every nominal resource unit |
| R08 | P1 | Robustness / analytics | Scenario stress testing for uncertain opportunity durations, quality, cloud, and resource budgets | Quantify how sensitive a plan is to bounded input changes |
| R09 | P1 | Automation | Multi-scenario parameter sweeps with reproducible experiment manifests | Compare trade-offs without manually editing mission files |
| R10 | P1 | Optimization | Configurable objective profiles with explicit weights and versioned score semantics | Support mission-specific priorities without editing planner code |
| R11 | P1 | Diagnostics | Explain candidate rejection and final non-selection with structured reason codes | Make infeasibility and resource conflicts easier to investigate |
| R12 | P1 | Replanning | Baseline-aware replanning with protected observations and schedule-change budgets | Support controlled updates when new opportunities arrive |
| R13 | P1 | Analytics / reporting | Campaign-level aggregation across multiple mission horizons | Evaluate fleet utilization and request completion across planning cycles |
| R14 | P1 | Performance | Synthetic workload generator and benchmark scaling suite | Establish repeatable behavior for small, medium, and large mission inputs |
| R15 | P1 | Solver architecture | Optional alternative solver backend behind a stable planner interface | Allow comparative optimization strategies without replacing the current solver |
| R16 | P2 | Data integration | Validated adapters for externally generated opportunity-window CSV/JSON formats | Reduce manual conversion while keeping orbit propagation outside SCOPE |
| R17 | P2 | Data governance | Input provenance records: source system, generation time, coordinate/time conventions, and freshness | Improve auditability of externally supplied opportunities |
| R18 | P2 | API / integration | Stable Python library service facade and documented machine interface | Make the planner reusable by other local mission-analysis tools without requiring a hosted server |
| R19 | P2 | Export | Additional schedule interchange formats with explicit time-zone and unit contracts | Support controlled downstream ingestion |
| R20 | P2 | Native integration | Versioned C ABI or optional Python/native binding with parity tests | Reduce integration friction for downstream C++ and Python consumers |
| R21 | P3 | Observability | Structured run diagnostics, phase timings, and resource-consumption summaries | Improve supportability without introducing network telemetry |
| R22 | P3 | Operations | Read-only, non-root, resource-limited container deployment profile | Strengthen the current one-shot container model |
| R23 | P3 | Quality | Sanitizer-enabled C++ CI and platform-specific test reporting | Catch native memory and undefined-behavior defects |
| R24 | P3 | Developer experience | Reproducible development environment and contributor validation command | Reduce differences between local and CI workflows |
| R25 | P3 | Release management | Versioned compatibility policy for mission and result schemas | Allow safe evolution of persisted mission and result documents |

## Completed on the current development branch

- **R01 — independent plan verification:** implemented as `scope_engine.verification` and the `scope-plan verify` command, with adversarial regression tests and a cross-platform CI smoke test.
- **R02 — machine-readable plan-result contract:** implemented as `schemas/plan-result.schema.json`, with Draft 2020-12 schema validation tests and a CI syntax check. Cross-field and source-mission invariants remain the responsibility of the semantic verifier.
- **Offline operator UI:** added a verified mission dashboard with responsive visualizations, satellite timeline, schedule/request filtering, CSV export, dark/light themes and keyboard navigation.

## Delivery sequence

### Milestone A — independent result assurance

- Implement R01.
- Add malformed-result and adversarial constraint regression tests.
- Document result semantics, invariants, and verifier exit behavior.
- Run the complete Python/C++/container CI workflow.

### Milestone B — machine-readable contracts and parity

- Add R02 and R03.
- Validate example plans against the result schema.
- Exercise the same edge-case fixtures against both implementations where supported.

### Milestone C — safety margins and robustness analytics

- Implement R07–R09 after the result contract is stable.
- Preserve base mission inputs and write all experiment artifacts atomically.
- Report uncertainty assumptions explicitly; do not label scenario frequency as a probability unless a calibrated probability model is supplied.

### Milestone D — solver and integration growth

- Evaluate R06, R10–R20 with documented semantics and backwards-compatibility tests.
- Keep external orbit propagation and spacecraft commanding outside the core unless a separate reviewed integration contract is established.

### Milestone E — release and operational maturity

- Deliver R04–R05 and R21–R25.
- Maintain a clean CI gate, security inventory, schema compatibility policy, and operational acceptance checklist.

## Scope guardrails

- Preserve the offline-first architecture and deterministic behavior by default.
- Do not add a database, web frontend, server, authentication provider, or telemetry service without a concrete user and operating requirement.
- Do not claim flight readiness, physical visibility, or spacecraft feasibility from supplied opportunity windows alone.
- Keep mission data local by default and avoid putting real mission inputs or schedules in public CI artifacts.
- Make every new constraint explicit in the schema, Python model, C++ interface (where supported), docs, and tests.
