# Mission input contract

The canonical machine-readable contract is [`schemas/mission.schema.json`](../schemas/mission.schema.json). The Python validator applies additional cross-field checks that JSON Schema alone cannot express.

## Top-level properties

| Property | Required | Meaning |
|---|---|---|
| `horizon` | yes | Object containing `start` and `end` timestamps. |
| `satellites` | yes | 1 to 100 unique satellite definitions. |
| `requests` | yes | Up to 250 observation requests. |
| `max_search_nodes` | no | Search limit, default 100,000; range 1 to 5,000,000. |

## Satellite properties

- `id`: non-empty unique string.
- `max_slew_deg`: optional maximum slew angle from 0 to 180 degrees. Omit for no SCOPE-level slew cap.
- `turnaround_seconds`: optional non-negative separation between observations on the same satellite.
- `max_observations`: optional positive count cap for the planning horizon.

## Request properties

- `id`, `target_id`: non-empty identifiers; request IDs must be unique.
- `priority`: integer 1 to 5 (5 is highest).
- `duration_seconds`: positive whole seconds.
- `min_elevation_deg`: optional 0 to 90.
- `max_cloud_cover`: optional fraction 0 to 1.
- `min_revisit_seconds`: optional non-negative start-to-start target separation.
- `opportunities`: up to 200 candidate visibility windows.

Each opportunity requires `satellite_id`, `start`, `end`, and `elevation_deg`. Optional `cloud_cover`, `slew_deg`, and `quality` default to 0, 0, and 1. Their ranges are 0-1, 0-180 degrees, and 0-1 respectively.

## Time and interval semantics

Timestamps must be ISO 8601 and carry an explicit timezone (prefer UTC `Z`). The validator normalizes timestamps to UTC and requires whole-second precision. The horizon end must follow the horizon start. Opportunity windows must be non-empty and fully contained within the horizon. An observation fits if its scheduled end is no later than the opportunity end.

## Validation boundaries

The input validator also ensures all opportunity satellite IDs exist, rejects unknown object properties and duplicate IDs, and validates metric types without accepting booleans as numbers. It does not establish the physical truth of an opportunity window; upstream provenance remains the operator's responsibility.


## Advanced mission controls

- `mandatory`: optional boolean on a request, default `false`. Every mandatory request must be scheduled for a successful plan. If no complete schedule exists and the search completes, status is `infeasible`; if the search budget ends before finding a mandatory-compliant schedule, status is `unknown`.
- `max_observation_seconds`: optional cumulative imaging-time budget per satellite across the planning horizon.
- `max_energy_units`: optional cumulative energy budget per satellite. It must be positive when supplied.
- `energy_units`: optional per-opportunity energy cost, default `1`. A satellite energy budget is enforced against the sum of selected opportunity costs.

The solver distinguishes four outcomes:
- `optimal`: all mandatory requests are scheduled and the search proves the best objective for the input model.
- `feasible`: all mandatory requests are scheduled, but the configured search budget was exhausted before optimality was proven.
- `infeasible`: the search completed and no schedule satisfied every mandatory request.
- `unknown`: the search budget was exhausted before a mandatory-compliant schedule was found.

CLI exit codes are `0` for optimal/feasible results, `3` for proven mandatory infeasibility, and `4` for an unresolved mandatory result. Input or I/O errors continue to use exit code `2`.
