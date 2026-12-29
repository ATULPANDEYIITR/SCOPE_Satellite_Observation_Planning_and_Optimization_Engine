import base64
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

from scope_engine.dashboard import build_dashboard_html
from scope_engine.models import load_mission
from scope_engine.planner import ObservationPlanner

ROOT = Path(__file__).resolve().parents[1]
MISSION_PATH = ROOT / "examples" / "mission.json"
WEB_PATH = ROOT / "scope_engine" / "web"


def _sample():
    payload = json.loads(MISSION_PATH.read_text(encoding="utf-8"))
    plan = ObservationPlanner().plan(load_mission(payload))
    return payload, plan


def _run_cli(*arguments):
    return subprocess.run(
        [sys.executable, str(ROOT / "main.py"), *arguments],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )


def test_dashboard_is_self_contained_verified_and_offline():
    mission, plan = _sample()
    html = build_dashboard_html(mission, plan)
    css = (WEB_PATH / "dashboard.css").read_text(encoding="utf-8")
    javascript = (WEB_PATH / "dashboard.js").read_text(encoding="utf-8")
    style_hash = base64.b64encode(hashlib.sha256(css.encode("utf-8")).digest()).decode("ascii")
    script_hash = base64.b64encode(hashlib.sha256(javascript.encode("utf-8")).digest()).decode("ascii")
    assert "<title>SCOPE Mission Control</title>" in html
    assert "connect-src &#x27;none&#x27;" in html
    assert f"sha256-{style_hash}" in html and f"sha256-{script_hash}" in html
    assert 'id="timeline-chart"' in html and 'id="schedule-table-body"' in html
    assert 'id="download-csv"' in html
    assert "https://cdn." not in html and "fonts.googleapis.com" not in html
    assert "<script src=" not in html and "onerror=" not in html and "onclick=" not in html


def test_dashboard_payload_is_encoded_and_contains_verification_report():
    mission, plan = _sample()
    html = build_dashboard_html(mission, plan)
    match = re.search(r'<script id="scope-data" type="application/octet-stream">(.*?)</script>', html, re.S)
    assert match is not None
    payload = json.loads(base64.b64decode(match.group(1)).decode("utf-8"))
    assert payload["verification"]["valid"] is True
    assert payload["preflight"]["status"] == "ready"
    assert payload["plan"]["summary"]["observations_scheduled"] == 4


def test_dashboard_escapes_heading_and_embeds_untrusted_mission_text_as_data():
    mission, _ = _sample()
    mission["requests"][0]["target_id"] = "</script><script>alert('target')</script>"
    plan = ObservationPlanner().plan(load_mission(mission))
    html = build_dashboard_html(mission, plan, "Ops </title><script>alert('heading')</script>")
    assert "&lt;script&gt;alert(&#x27;heading&#x27;)&lt;/script&gt;" in html
    assert "</script><script>alert('target')" not in html
    match = re.search(r'<script id="scope-data" type="application/octet-stream">(.*?)</script>', html, re.S)
    embedded = json.loads(base64.b64decode(match.group(1)).decode("utf-8"))
    assert embedded["mission"]["requests"][0]["target_id"] == mission["requests"][0]["target_id"]


def test_dashboard_cli_writes_html_and_cannot_overwrite_inputs(tmp_path):
    plan_path = tmp_path / "plan.json"
    output = tmp_path / "reports" / "mission-dashboard.html"
    generated = _run_cli("plan", str(MISSION_PATH), "--output", str(plan_path), "--quiet")
    assert generated.returncode == 0
    result = _run_cli("dashboard", str(MISSION_PATH), str(plan_path), "--output", str(output))
    assert result.returncode == 0, result.stderr
    assert output.exists() and "<title>SCOPE Mission Control</title>" in output.read_text(encoding="utf-8")
    overwrite = _run_cli("dashboard", str(MISSION_PATH), str(plan_path), "--output", str(plan_path))
    assert overwrite.returncode == 2 and "must not overwrite" in overwrite.stderr


def test_dashboard_cli_rejects_tampered_plan_without_writing(tmp_path):
    mission, plan = _sample()
    mission_path = tmp_path / "mission.json"
    plan_path = tmp_path / "plan.json"
    output = tmp_path / "dashboard.html"
    mission_path.write_text(json.dumps(mission), encoding="utf-8")
    plan["schedule"][0]["utility_score"] += 99
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    result = _run_cli("dashboard", str(mission_path), str(plan_path), "--output", str(output))
    assert result.returncode == 2 and "score_mismatch" in result.stderr
    assert not output.exists()



def test_dashboard_tabs_support_keyboard_navigation_and_accessible_progress():
    javascript = (WEB_PATH / "dashboard.js").read_text(encoding="utf-8")
    css = (WEB_PATH / "dashboard.css").read_text(encoding="utf-8")
    assert "ArrowRight" in javascript
    assert "ArrowLeft" in javascript
    assert 'event.key === "Home"' in javascript
    assert 'event.key === "End"' in javascript
    assert "other.tabIndex = active ? 0 : -1" in javascript
    assert "prefers-reduced-motion: reduce" in css
    assert "progress::-webkit-progress-value" in css



def test_dashboard_uses_snapshot_language_and_flags_non_optimal_plans():
    template = (ROOT / "scope_engine" / "dashboard.py").read_text(encoding="utf-8")
    javascript = (WEB_PATH / "dashboard.js").read_text(encoding="utf-8")
    assert "An interactive snapshot of mission coverage" in template
    assert 'plan.status !== "optimal"' in javascript



def test_schedule_register_has_accessible_sort_controls_and_stable_sort_logic():
    html = build_dashboard_html(*_sample())
    javascript = (WEB_PATH / "dashboard.js").read_text(encoding="utf-8")
    assert 'data-schedule-sort="start"' in html
    assert 'data-schedule-sort="utility"' in html
    assert 'aria-sort="ascending"' in html
    assert "scheduleSortDirection" in javascript
    assert "updateScheduleSortState" in javascript
    assert "localeCompare" in javascript
