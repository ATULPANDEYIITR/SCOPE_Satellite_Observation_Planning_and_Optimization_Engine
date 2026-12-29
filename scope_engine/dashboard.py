"""Build a self-contained, offline SCOPE mission dashboard."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from pathlib import Path
from typing import Any
from html import escape

from .artifacts import write_text_atomic
from .diagnostics import diagnose_mission
from .models import MissionValidationError, load_mission
from .verification import verify_plan


_ASSET_DIR = Path(__file__).with_name("web")
_MAX_DASHBOARD_PAYLOAD = 16 * 1024 * 1024


def build_dashboard_html(
    mission_payload: Any,
    plan: Any,
    title: str = "SCOPE Mission Control",
) -> str:
    """Render a portable HTML dashboard after independently verifying a plan.

    Assets and data are embedded in the HTML. The generated page makes no
    network requests, loads no remote fonts/scripts, and stores no data.
    """
    if not isinstance(title, str) or not title.strip():
        raise MissionValidationError("dashboard title must be a non-empty string")
    title = title.strip()
    if len(title) > 120:
        raise MissionValidationError("dashboard title cannot exceed 120 characters")

    mission = load_mission(mission_payload)
    verification = verify_plan(mission, plan)
    if not verification["valid"]:
        first = verification["errors"][0]
        raise MissionValidationError(
            "plan failed independent verification "
            f"({first['code']} at {first['path']}): {first['message']}"
        )

    payload = {
        "mission": mission_payload,
        "plan": plan,
        "verification": verification,
        "preflight": diagnose_mission(mission),
    }
    try:
        serialized = json.dumps(
            payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise MissionValidationError(f"dashboard data cannot be serialized: {exc}") from exc
    if len(serialized) > _MAX_DASHBOARD_PAYLOAD:
        raise MissionValidationError(
            f"dashboard data exceeds the {_MAX_DASHBOARD_PAYLOAD // (1024 * 1024)} MiB safety limit"
        )

    try:
        css = (_ASSET_DIR / "dashboard.css").read_text(encoding="utf-8")
        javascript = (_ASSET_DIR / "dashboard.js").read_text(encoding="utf-8")
    except OSError as exc:
        raise MissionValidationError(f"cannot load dashboard assets: {exc}") from exc

    style_hash = base64.b64encode(hashlib.sha256(css.encode("utf-8")).digest()).decode("ascii")
    script_hash = base64.b64encode(hashlib.sha256(javascript.encode("utf-8")).digest()).decode("ascii")
    payload_b64 = base64.b64encode(serialized).decode("ascii")
    content_security_policy = (
        "default-src 'none'; "
        f"style-src 'sha256-{style_hash}'; "
        f"script-src 'sha256-{script_hash}'; "
        "img-src data:; connect-src 'none'; object-src 'none'; "
        "base-uri 'none'; form-action 'none'"
    )

    document = """<!doctype html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="color-scheme" content="dark light">
  <meta http-equiv="Content-Security-Policy" content="__CSP__">
  <meta name="description" content="Offline SCOPE satellite observation mission dashboard">
  <title>__TITLE__</title>
  <style>__CSS__</style>
</head>
<body>
  <script id="scope-data" type="application/octet-stream">__PAYLOAD__</script>
  <div class="ambient ambient-a" aria-hidden="true"></div>
  <div class="ambient ambient-b" aria-hidden="true"></div>
  <div class="app-shell">
    <header class="topbar">
      <a class="brand" href="#overview" aria-label="SCOPE Mission Control home">
        <span class="brand-mark" aria-hidden="true"><span></span><span></span><span></span></span>
        <span class="brand-copy"><strong>SCOPE</strong><small>MISSION CONTROL</small></span>
      </a>
      <div class="topbar-right">
        <span class="offline-indicator"><span class="pulse-dot"></span> LOCAL WORKSPACE</span>
        <button class="icon-button" id="theme-toggle" type="button" aria-label="Switch to light theme" title="Toggle theme">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v2m0 14v2M3 12h2m14 0h2M5.64 5.64l1.42 1.42m9.88 9.88 1.42 1.42m0-12.72-1.42 1.42m-9.88 9.88-1.42 1.42M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8Z"/></svg>
        </button>
      </div>
    </header>

    <main class="main-content">
      <section class="hero" aria-labelledby="page-title">
        <div class="hero-copy">
          <div class="eyebrow"><span class="eyebrow-line"></span> SATELLITE OBSERVATION / PLANNING SUITE</div>
          <h1 id="page-title">__TITLE__</h1>
          <p class="hero-subtitle">An interactive snapshot of mission coverage, satellite capacity and observation priorities.</p>
          <div class="hero-tags">
            <span class="tag tag-version" id="engine-version">SCOPE</span>
            <span class="tag" id="horizon-label">MISSION WINDOW</span>
            <span class="tag tag-outline">OFFLINE • NO TELEMETRY</span>
          </div>
        </div>
        <div class="hero-orbit" aria-hidden="true">
          <div class="orbit orbit-one"></div><div class="orbit orbit-two"></div>
          <div class="orbit-core"><span></span></div>
          <i class="orbit-satellite satellite-a"></i><i class="orbit-satellite satellite-b"></i>
        </div>
      </section>

      <section class="status-strip" id="status-strip" aria-live="polite">
        <span class="status-icon" aria-hidden="true">✓</span>
        <div><strong id="status-title">PLAN VERIFIED</strong><p id="status-description">The saved plan is consistent with the supplied mission.</p></div>
        <span class="status-side" id="status-side">INDEPENDENT CHECK</span>
      </section>

      <nav class="tabbar" role="tablist" aria-label="Mission dashboard sections">
        <button class="tab-button active" type="button" role="tab" aria-selected="true" aria-controls="panel-overview" id="tab-overview" data-tab="overview"><span>01</span> Overview</button>
        <button class="tab-button" type="button" role="tab" aria-selected="false" aria-controls="panel-timeline" id="tab-timeline" data-tab="timeline"><span>02</span> Timeline</button>
        <button class="tab-button" type="button" role="tab" aria-selected="false" aria-controls="panel-requests" id="tab-requests" data-tab="requests"><span>03</span> Requests</button>
        <button class="tab-button" type="button" role="tab" aria-selected="false" aria-controls="panel-assurance" id="tab-assurance" data-tab="assurance"><span>04</span> Assurance</button>
      </nav>

      <section class="tab-panel active" role="tabpanel" id="panel-overview" aria-labelledby="tab-overview">
        <div class="section-heading">
          <div><div class="eyebrow">MISSION SNAPSHOT</div><h2>At a glance</h2></div>
          <span class="updated-label" id="plan-status">OPTIMAL PLAN</span>
        </div>
        <div class="metric-grid">
          <article class="metric-card metric-accent">
            <div class="metric-top"><span>REQUEST COVERAGE</span><span class="metric-symbol">◉</span></div>
            <div class="metric-value" id="metric-coverage">—</div>
            <div class="metric-foot"><span id="metric-coverage-detail">—</span><span class="mini-track"><progress id="coverage-track" max="100" value="0" aria-label="Request coverage"></progress></span></div>
          </article>
          <article class="metric-card">
            <div class="metric-top"><span>OBJECTIVE SCORE</span><span class="metric-symbol">✳</span></div>
            <div class="metric-value" id="metric-score">—</div>
            <div class="metric-foot"><span>Validated plan utility</span><span class="metric-trend">SCORE</span></div>
          </article>
          <article class="metric-card">
            <div class="metric-top"><span>FLEET UTILIZATION</span><span class="metric-symbol">⌁</span></div>
            <div class="metric-value" id="metric-utilization">—</div>
            <div class="metric-foot"><span>Scheduled time / fleet capacity</span><span class="metric-trend">TIME</span></div>
          </article>
          <article class="metric-card">
            <div class="metric-top"><span>SEARCH EFFORT</span><span class="metric-symbol">⌘</span></div>
            <div class="metric-value" id="metric-search">—</div>
            <div class="metric-foot"><span id="metric-search-detail">—</span><span class="metric-trend">NODES</span></div>
          </article>
        </div>

        <div class="visual-grid">
          <article class="panel-card coverage-card">
            <div class="card-heading"><div><div class="eyebrow">EXECUTION OUTLOOK</div><h3>Request coverage</h3></div><span class="card-index">01 / 04</span></div>
            <div class="donut-layout">
              <div class="donut-wrap" id="coverage-donut" aria-label="Request coverage chart"></div>
              <div class="legend-stack" id="coverage-legend"></div>
            </div>
          </article>
          <article class="panel-card resource-card">
            <div class="card-heading"><div><div class="eyebrow">CAPACITY PROFILE</div><h3>Satellite resources</h3></div><span class="card-index">02 / 04</span></div>
            <div id="resource-chart" class="chart-wrap"></div>
            <p class="chart-note">Time and energy ratios are shown only where mission limits are defined.</p>
          </article>
          <article class="panel-card priority-card">
            <div class="card-heading"><div><div class="eyebrow">MISSION DEMAND</div><h3>Priority distribution</h3></div><span class="card-index">03 / 04</span></div>
            <div id="priority-chart" class="chart-wrap"></div>
            <p class="chart-note">Counts include every observation request in the input mission.</p>
          </article>
          <article class="panel-card preflight-card">
            <div class="card-heading"><div><div class="eyebrow">INPUT SCREENING</div><h3>Preflight readiness</h3></div><span class="card-index">04 / 04</span></div>
            <div class="preflight-state" id="preflight-state"></div>
            <div class="preflight-stats" id="preflight-stats"></div>
            <p class="chart-note">Static screening only. A ready result does not prove joint schedulability.</p>
          </article>
        </div>

        <article class="panel-card highlights-card">
          <div class="card-heading"><div><div class="eyebrow">FLEET OVERVIEW</div><h3>Satellite roster</h3></div><span class="card-index" id="satellite-count">—</span></div>
          <div class="satellite-grid" id="satellite-roster"></div>
        </article>
      </section>

      <section class="tab-panel" role="tabpanel" id="panel-timeline" aria-labelledby="tab-timeline" hidden>
        <div class="section-heading"><div><div class="eyebrow">SCHEDULE VISUALIZATION</div><h2>Observation timeline</h2></div><span class="updated-label">UTC</span></div>
        <article class="panel-card timeline-card">
          <div class="toolbar"><div><h3>Satellite allocation</h3><p>Each bar represents one scheduled observation.</p></div><label class="select-wrap">SATELLITE <select id="timeline-satellite" aria-label="Filter timeline by satellite"><option value="all">All satellites</option></select></label></div>
          <div id="timeline-chart" class="timeline-chart"></div>
          <div class="timeline-legend"><span><i class="legend-dot legend-scheduled"></i> Scheduled observation</span><span><i class="legend-dot legend-mandatory"></i> Mandatory request</span></div>
        </article>
        <article class="panel-card schedule-register">
          <div class="toolbar table-toolbar">
            <div><h3>Schedule register</h3><p id="schedule-summary">Scheduled observations</p></div>
            <div class="toolbar-controls">
              <label class="search-wrap"><span aria-hidden="true">⌕</span><input id="schedule-search" type="search" placeholder="Find request, target or satellite…" autocomplete="off" aria-label="Search scheduled observations"></label>
              <button class="action-button" id="download-csv" type="button">↓ Export CSV</button>
            </div>
          </div>
          <div class="table-scroll"><table><thead><tr>
            <th scope="col" aria-sort="ascending"><button type="button" class="table-sort" data-schedule-sort="start" data-sort-label="start time" data-sort-indicator="↑" aria-pressed="true">START (UTC)</button></th>
            <th scope="col" aria-sort="none"><button type="button" class="table-sort" data-schedule-sort="request" data-sort-label="request" data-sort-indicator="" aria-pressed="false">REQUEST / TARGET</button></th>
            <th scope="col" aria-sort="none"><button type="button" class="table-sort" data-schedule-sort="satellite" data-sort-label="satellite" data-sort-indicator="" aria-pressed="false">SATELLITE</button></th>
            <th scope="col" aria-sort="none"><button type="button" class="table-sort" data-schedule-sort="duration" data-sort-label="duration" data-sort-indicator="" aria-pressed="false">DURATION</button></th>
            <th scope="col" aria-sort="none"><button type="button" class="table-sort" data-schedule-sort="utility" data-sort-label="utility score" data-sort-indicator="" aria-pressed="false">UTILITY</button></th>
            <th scope="col" aria-sort="none"><button type="button" class="table-sort" data-schedule-sort="type" data-sort-label="requirement type" data-sort-indicator="" aria-pressed="false">TYPE</button></th>
          </tr></thead><tbody id="schedule-table-body"></tbody></table></div>
          <div class="table-foot"><span id="schedule-table-count">—</span><span>Filtered by the satellite selector above</span></div>
        </article>
        <div class="timeline-insight" id="timeline-insight"></div>
      </section>

      <section class="tab-panel" role="tabpanel" id="panel-requests" aria-labelledby="tab-requests" hidden>
        <div class="section-heading"><div><div class="eyebrow">MISSION TASK REGISTER</div><h2>Observation requests</h2></div><span class="updated-label" id="request-count">—</span></div>
        <article class="panel-card table-card">
          <div class="toolbar table-toolbar">
            <div><h3>Request register</h3><p>Search and filter the mission's complete request set.</p></div>
            <div class="toolbar-controls">
              <label class="search-wrap"><span aria-hidden="true">⌕</span><input id="request-search" type="search" placeholder="Find request or target…" autocomplete="off" aria-label="Search requests"></label>
              <label class="select-wrap">STATUS <select id="request-status"><option value="all">All requests</option><option value="scheduled">Scheduled</option><option value="unplanned">Unplanned</option></select></label>
            </div>
          </div>
          <div class="table-scroll"><table><thead><tr><th>REQUEST / TARGET</th><th>PRIORITY</th><th>REQUIREMENT</th><th>STATUS</th><th>SATELLITE / REASON</th></tr></thead><tbody id="request-table-body"></tbody></table></div>
          <div class="table-foot"><span id="request-table-count">—</span><span>Sorted by request identifier</span></div>
        </article>
      </section>

      <section class="tab-panel" role="tabpanel" id="panel-assurance" aria-labelledby="tab-assurance" hidden>
        <div class="section-heading"><div><div class="eyebrow">TRUST & TRACEABILITY</div><h2>Plan assurance</h2></div><span class="updated-label">LOCAL VALIDATION</span></div>
        <div class="assurance-grid">
          <article class="panel-card assurance-primary">
            <div class="eyebrow">INDEPENDENT VERIFIER</div><div class="assurance-status" id="assurance-status"></div>
            <p id="assurance-summary"></p><div class="assurance-numbers" id="assurance-numbers"></div>
          </article>
          <article class="panel-card">
            <div class="eyebrow">SEARCH CERTAINTY</div><h3 id="solver-status">—</h3><p id="solver-detail" class="muted-copy"></p>
            <progress class="solver-meter" id="solver-meter" max="1" value="0" aria-label="Search budget utilization"></progress>
          </article>
        </div>
        <article class="panel-card findings-card"><div class="card-heading"><div><div class="eyebrow">UNPLANNED WORK</div><h3>Requests needing attention</h3></div><span class="card-index" id="unplanned-count">—</span></div><div id="unplanned-list" class="findings-list"></div></article>
        <article class="panel-card limitations-card"><div class="eyebrow">ENGINEERING BOUNDARY</div><h3>What this verification establishes</h3><p>A passing result is internally consistent with the supplied mission and opportunity windows. It does not prove optimizer global optimality, orbital visibility, authenticity of external opportunity data, spacecraft physical feasibility, or flight readiness.</p><p class="muted-copy">SCOPE is an offline planning aid. Mission-operator review and authoritative upstream validation remain required.</p></article>
      </section>
    </main>
    <footer class="footer"><span><b>SCOPE</b> / SATELLITE OBSERVATION PLANNING ENGINE</span><span>GENERATED OFFLINE • NO TRACKING • NO NETWORK CALLS</span></footer>
  </div>
  <div id="toast" class="toast" role="status" aria-live="polite"></div>
  <noscript><div class="noscript">JavaScript is required for interactive charts and filtering. The source mission and plan were verified before this offline dashboard was generated.</div></noscript>
  <script>__JS__</script>
</body>
</html>
"""
    replacements = {
        "CSP": escape(content_security_policy, quote=True),
        "TITLE": escape(title, quote=True),
        "CSS": css,
        "PAYLOAD": payload_b64,
        "JS": javascript,
    }
    return re.sub(r"__(CSP|TITLE|CSS|PAYLOAD|JS)__", lambda match: replacements[match.group(1)], document)


def write_dashboard(
    mission_payload: Any,
    plan: Any,
    output: Path,
    title: str = "SCOPE Mission Control",
) -> None:
    """Verify and atomically write a self-contained dashboard HTML file."""
    html = build_dashboard_html(mission_payload, plan, title)
    try:
        write_text_atomic(output, html)
    except OSError as exc:
        raise MissionValidationError(f"cannot write dashboard {output}: {exc}") from exc
