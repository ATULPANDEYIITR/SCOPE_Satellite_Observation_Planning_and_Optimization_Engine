# SCOPE Mission Dashboard

## Generate a dashboard

Create a plan, then generate the dashboard from the same source mission:

    scope-plan plan examples/mission.json --output output/plan.json --quiet
    scope-plan dashboard examples/mission.json output/plan.json --output output/mission-dashboard.html

Optional heading:

    scope-plan dashboard mission.json plan.json --output output/dashboard.html --title "Earth Observation Campaign"

The title must contain 1–120 characters. The output path must not overwrite either input. The command returns a non-zero exit code for invalid input, file errors or failed semantic verification.

## Interface

- **Overview:** request coverage, objective score, fleet utilization, solver search effort, request priority distribution, preflight readiness and satellite roster.
- **Timeline:** UTC observation lanes by satellite, satellite selector, searchable schedule register and local CSV export.
- **Requests:** searchable request register with scheduled/unplanned and requirement filters.
- **Assurance:** independent verification status, solver certainty, unplanned requests and the scope/limitations of result verification.

The interface supports dark/light themes, responsive laptop/tablet/mobile layouts, keyboard-operable tabs (arrow keys, Home and End), sortable schedule columns with accessible sort state, visible focus indicators, screen-reader labels for visualizations, and reduced-motion preferences.

## Security and data handling

The generator independently verifies the plan before rendering. It rejects an inconsistent plan rather than producing a dashboard that could imply a failed plan is acceptable.

The document is self-contained. Its CSS and JavaScript are bundled locally and embedded with content hashes in a restrictive Content Security Policy. It makes no CDN, remote font, external script, network API or analytics calls. The mission/plan payload is base64-encoded as inert data; dashboard-created labels use DOM text APIs to avoid treating mission values as markup.

Base64 is an encoding, not encryption. A generated dashboard contains the source mission, plan, preflight and verification report. Protect it like the source mission data and share it only with authorized recipients. The dashboard does not persist user preferences or transmit data.

The dashboard is a presentation and review aid. It does not change the planner, prove optimizer global optimality, validate orbital visibility or establish spacecraft physical feasibility or flight readiness.
