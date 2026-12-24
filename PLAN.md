# SCOPE delivery plan

## Definition of done

- [x] Preserve the original repository state before changing the default branch.
- [x] Replace initialization-only Python and C++ entry points with a usable planning engine.
- [x] Validate timestamps, IDs, constraints, references, opportunity windows, and search budgets.
- [x] Enforce satellite occupancy, turnaround, slew, observation count, cumulative imaging-time, energy, mandatory-request, and target revisit constraints.
- [x] Provide deterministic utility scoring, bounded optimization, and explicit optimality status.
- [x] Add a documented mission JSON contract, schema, and reproducible example.
- [x] Add Python and C++ regression tests.
- [x] Add installable Python packaging, CMake native build, container definition, and CI workflow.
- [x] Document architecture, input model, usage, operations, security, and contributions.
- [ ] Verify the pushed GitHub Actions workflow is green on the default branch.
- [ ] Create the requested backup tag and a release tag (requires a tag-creation capability not exposed in this session).
- [ ] Deploy a live service (not applicable: this repository is a CLI/library and has no configured hosting target).

## Milestones

1. **Core engine** — validated mission models, candidate filtering, scheduling constraints, deterministic scoring, bounded branch-and-bound.
2. **Interfaces** — Python module/CLI, native C++17 library/demo, machine-readable JSON.
3. **Quality** — Python and C++ tests, JSON Schema, repeatable sample mission, CI.
4. **Operations** — installation, container, configuration, security, and troubleshooting documentation.
5. **Release gate** — confirm remote CI; create version/backup tags only when the GitHub connection exposes safe tag creation; deploy only if an existing supported runtime is configured.

## Explicit design decisions

- Opportunity windows are supplied inputs. Orbital propagation and access prediction are separate upstream responsibilities and are not approximated here.
- The Python CLI is the complete supported JSON workflow; the native library is a typed integration path and demo.
- Search is deliberately bounded. Hitting the node budget returns a feasible plan and never claims optimality.
- No external runtime dependency, credential, paid service, repository visibility change, license change, or production resource is introduced.
