# Optimization model

## Decision model

SCOPE selects at most one opportunity window for each request. Each selected observation occupies one satellite for its requested duration. The selected interval must fit wholly inside its chosen opportunity window.

The Python planner and C++ library use the same utility coefficients:

`score = priority × 100 + quality × 25 + elevation_deg × 0.2 − cloud_cover × 20 − slew_deg × 0.05`

The mission objective is the sum of selected request scores. The validated priority range keeps candidate scores positive. A tie prefers more scheduled observations and then a stable chronological/identifier ordering.

## Hard constraints

A candidate is eligible only when its window is long enough, elevation meets the request floor, cloud cover stays under the request ceiling, and its slew angle does not exceed the satellite limit.

A completed schedule must also obey:

- No overlapping observations on one satellite, including the configured turnaround separation.
- Optional per-satellite maximum observation count.
- Optional cumulative observation-time budget over the mission horizon.
- Optional cumulative energy budget, using the energy cost on each selected opportunity.
- Same-target minimum revisit separation, using the stricter of the two participating request values.
- Every request marked `mandatory: true` must be selected.

Mandatory constraints are not represented as large bonuses. This prevents a high-priority optional request from displacing a required mission task.

## Search strategy

The planner prefilters and scores request/opportunity candidates, then orders requests by constrainedness and candidate value as a traversal heuristic. The bounded search explores candidate assignments in alternative request orders. It updates the best valid incumbent only when all mandatory requests have been selected.

The branch bound adds the maximum candidate score for every pending request to the current score. It is an optimistic upper bound because it ignores future resource conflicts and therefore cannot underestimate the best achievable objective. The configured node cap protects the process from unbounded search.

## Outcome contract

| Status | Meaning | `optimality_proven` |
|---|---|---:|
| `optimal` | Mandatory requests are satisfied and the full search proves the objective optimum. | true |
| `feasible` | Mandatory requests are satisfied, but the node cap ended search before proof. | false |
| `infeasible` | Search completed without any schedule satisfying all mandatory requests. | true |
| `unknown` | Search cap ended before a mandatory-compliant schedule was found. | false |

A caller must not use a partial non-mandatory schedule as an executable mission when the status is `infeasible` or `unknown`.

## Diagnostics

The JSON result reports eligible opportunity-window counts, requests with/without eligible windows, search-node count, node-budget consumption, mandatory satisfaction, and per-satellite observation/energy use and remaining budgets. Unplanned requests retain a reason code.

## Complexity and limits

The request-order search is combinatorial. Runtime depends on request count, candidate windows, overlap structure, and the search-node cap. The configured default is 100,000 nodes and the accepted maximum is 5,000,000. Hitting the cap is surfaced explicitly; the engine does not silently claim optimality.

SCOPE is a discrete scheduler. It does not perform orbit propagation, visibility calculation, attitude-transition dynamics, downlink planning, thermal simulation, power-generation prediction, or weather forecasting. The supplied opportunity windows and resource values must be generated and reviewed by authoritative upstream tools.
