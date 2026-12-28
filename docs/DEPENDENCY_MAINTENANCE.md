# Dependency and workflow maintenance

Dependabot is configured to check the Python package metadata, GitHub Actions references, and Docker base-image references weekly. Updates are delivered as pull requests for review rather than being applied directly to the default branch.

The CI workflow uses read-only repository-content permissions, disables persisted checkout credentials, applies job timeouts, and runs native C++ tests on Linux, macOS and Windows. The application has no runtime Python dependencies; development dependencies are kept separate in pyproject.toml.

Review dependency-update pull requests and workflow changes before merging. A successful static or CI check is not a substitute for reviewing changes, mission-input provenance, or operational safety constraints.
