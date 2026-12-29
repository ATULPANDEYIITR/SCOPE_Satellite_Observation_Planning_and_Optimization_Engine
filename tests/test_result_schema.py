import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from scope_engine.models import load_mission
from scope_engine.planner import ObservationPlanner

ROOT = Path(__file__).resolve().parents[1]
MISSION_PATH = ROOT / "examples" / "mission.json"
SCHEMA_PATH = ROOT / "schemas" / "plan-result.schema.json"


def _documents():
    mission_payload = json.loads(MISSION_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    plan = ObservationPlanner().plan(load_mission(mission_payload))
    return schema, plan


def test_plan_result_schema_is_valid_and_accepts_planner_output():
    schema, plan = _documents()
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    assert list(validator.iter_errors(plan)) == []


def test_plan_result_schema_rejects_unknown_top_level_fields():
    schema, plan = _documents()
    plan["unreviewed_field"] = True
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = list(validator.iter_errors(plan))
    assert any(error.validator == "additionalProperties" for error in errors)


def test_plan_result_schema_rejects_invalid_timestamp_and_solver_limit():
    schema, plan = _documents()
    plan["horizon"]["start"] = "not-a-date"
    plan["solver"]["max_search_nodes"] = 0
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    error_paths = {tuple(error.absolute_path) for error in validator.iter_errors(plan)}
    assert ("horizon", "start") in error_paths
    assert ("solver", "max_search_nodes") in error_paths
