# Planning artifacts and provenance

SCOPE can emit a machine-readable schedule, a flat CSV schedule, and a compact run manifest from one planning invocation.

## Generate artifacts

    scope-plan plan examples/mission.json --output output/plan.json --csv-output output/schedule.csv --manifest-output output/manifest.json --quiet

All requested paths must be distinct and must not resolve to the mission input file. Each output is written through a temporary file in the destination directory and atomically replaced.

## CSV contract

The CSV export has a stable header and one row per scheduled observation. It includes request/target/satellite identifiers, UTC interval, duration, priority, elevation, cloud cover, slew, quality, energy, mandatory flag, and utility score. An empty schedule still produces a header-only CSV.

## Run manifest

The manifest records:

- SCOPE engine/version and UTC generation time.
- SHA-256 fingerprints of the canonicalized decoded mission and plan result.
- Solver algorithm, actual and maximum search-node counts, optimality proof and mandatory feasibility.
- A compact result summary.

The fingerprints use UTF-8 JSON with sorted keys, compact separators, and non-finite numbers rejected. The mission fingerprint is independent of whitespace and object-key order in the input file. It identifies the parsed mission document, not the exact original file bytes.

The manifest intentionally does not copy mission contents, target coordinates, opportunity windows, or schedule rows. Store manifests alongside plans under the same access controls as the operational artifacts. A hash demonstrates content identity; it does not authenticate who supplied the mission or prove its physical validity.

## Plan comparison

Compare two generated JSON plans:

    scope-plan compare baseline-plan.json candidate-plan.json
    scope-plan compare baseline-plan.json candidate-plan.json --format json --output comparison.json

The comparison reports scheduled requests added or removed, changed assignments, unchanged requests, objective-score delta and observation-count delta. Both inputs must be SCOPE-style plan JSON with unique scheduled request identifiers and finite objective scores. This is a reporting utility; it does not validate mission feasibility or infer why a request changed.
