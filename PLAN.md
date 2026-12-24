# SCOPE delivery plan

## Definition of done

- [x] Preserve the original repository state before changing the default branch.
- [x] Replace initialization-only Python and C++ entry points with a usable planning engine.
- [x] Validate timestamps, IDs, constraints, references, opportunity windows, and search budgets.
- [x] Enforce satellite occupancy, turnaround, slew, observation count, cumulative imaging-time, energy, mandatory-request, and target revisit constraints.
- [x] Provide deterministic utility scoring, bounded optimization, and explicit optimality/infeasibility status.
- [x] Add a documented mission JSON contract, schema, and reproducible example.
- [x] Add Python and C++ regression tests, including mandatory feasibility and resource budgets.
- [x] Add installable Python packaging, CMake native build, container definition, and CI workflow.
- [x] Document architecture, optimization, input model, usage, operations, security, and contributions.
- [ ] Verify the advanced 1.1.0 GitHub Actions run is green on the default branch.
- [ ] Run a fresh clone/install/build/test locally (blocked by unavailable GitHub DNS in this execution environment).
- [ ] Create the requested backup tag and a release tag (the connected GitHub tool exposes no tag-creation operation).
- [x] Decide deployment scope: no live service is appropriate because this project is a CLI/library with no existing hosting configuration.

## Milestones

1. **Core engine** — validated mission models, candidate filtering, scheduling constraints, deterministic scoring, bounded branch-and-bound.
2. **Interfaces** — Python module/CLI, native C++17 library/demo, machine-readable JSON.
3. **Advanced mission controls** — hard mandatory requests, cumulative satellite observation-time and energy budgets, budget diagnostics, and distinct feasibility outcomes.
4. **Quality** — Python and C++ regression tests, JSON Schema, reproducible example, and GitHub Actions.
5. **Operations** — installation, container, configuration, security, optimization, and troubleshooting documentation.
6. **Release gate** — confirm remote CI; create version/backup tags only when safe tag creation is available.

## Explicit design decisions

- Opportunity windows are supplied inputs. Orbital propagation and access prediction are separate upstream responsibilities and are not approximated here.
- The Python CLI is the complete supported JSON workflow; the native library is a typed integration path and demo.
- Mandatory requests are hard constraints. A completed search without a mandatory-compliant schedule returns `infeasible`; a capped search before finding one returns `unknown`.
- Search is deliberately bounded. A capped search that already satisfies all mandatory requests returns `feasible` and never claims optimality.
- No external runtime dependency, credential, paid service, repository visibility change, license change, or production resource is introduced.
