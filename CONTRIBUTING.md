# Contributing

## Development setup

Use Python 3.10+ and, for native changes, CMake 3.20+ with a C++17 compiler.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build --config Release --parallel
ctest --test-dir build --output-on-failure
```

## Change expectations

- Keep Python and C++ scheduling semantics aligned where the same constraint is implemented.
- Add regression tests for every behavior change and edge case.
- Do not weaken tests or mark a truncated search as optimal.
- Keep input validation strict and error messages actionable.
- Update README/docs, PLAN.md, PROGRESS.md and CHANGELOG.md when behavior or operations change.
- Keep runtime dependencies minimal. Never commit credentials, real mission data, or generated build output.
- Use Conventional Commit messages, for example `feat: add daylight constraint` or `fix: reject malformed opportunity windows`.

## Pull requests

Describe the motivation, behavior change, validation performed, limitations, and any compatibility impact. Include Python and C++ test results where applicable.
