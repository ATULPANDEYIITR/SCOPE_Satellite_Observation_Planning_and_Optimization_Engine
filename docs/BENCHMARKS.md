# Performance benchmark

The benchmark runner measures repeated executions of the SCOPE planner against a validated mission file. It reports mission size, wall-clock samples, min/median/max duration, solver nodes, solver status, Python version and platform metadata.

## Run against the sample mission

    python benchmarks/benchmark_planner.py examples/mission.json --repeats 5

Write a JSON report:

    python benchmarks/benchmark_planner.py examples/mission.json --repeats 10 --output benchmark-report.json

The default mission is examples/mission.json. Repetition count must be between 1 and 100. The tool uses the same parsed mission for each repetition and does not modify the mission or plan. Output paths must not resolve to the mission input. Reports are written through a temporary file and atomically replaced. It does not generate synthetic spacecraft data or claim that a small sample predicts operational-scale performance.

## Interpreting results

Compare benchmark reports only when the mission content, SCOPE revision, Python version, hardware and runtime conditions are comparable. The measured wall-clock values are environment-specific. Search-node counts and optimality flags provide solver-work context but do not replace elapsed-time measurements.
