# Security policy

## Supported versions

Security fixes are applied to the current default branch.

## Reporting a vulnerability

Do not publish exploit details, mission data, credentials, or sensitive telemetry in a public issue. Use GitHub's private vulnerability reporting feature for this repository when available. Include the affected revision, environment, reproducible impact, and a suggested mitigation.

## Operational security

- SCOPE accepts mission inputs as local JSON files and does not require network access or credentials.
- Treat mission files, target identifiers, visibility windows, and generated schedules as potentially sensitive operational data.
- Do not commit real mission plans, secrets, credentials, or controlled technical data.
- Use least privilege for any upstream system that creates opportunity-window files.
- Validate input provenance and freshness outside SCOPE; the optimizer cannot establish that an opportunity is physically valid.
- Review generated plans before any operational use. This software is not flight-certified.
