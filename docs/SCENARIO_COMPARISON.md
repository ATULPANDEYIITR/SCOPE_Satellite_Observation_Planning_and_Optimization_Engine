# Scenario comparison

Scenario comparison evaluates two already-generated plan JSON documents. Create the baseline and candidate plans with the same SCOPE version when a like-for-like solver comparison is required.

The comparison matches scheduled observations by request identifier and reports:

- Requests newly scheduled in the candidate.
- Requests no longer scheduled in the candidate.
- Changed satellite assignments, intervals or durations.
- Unchanged scheduled requests.
- Objective-score and scheduled-observation deltas.

The utility validates the result-document structure and rejects duplicate request IDs and non-finite objective scores. It does not recompute either plan, validate mission inputs, or establish that a schedule is safe for spacecraft execution.
