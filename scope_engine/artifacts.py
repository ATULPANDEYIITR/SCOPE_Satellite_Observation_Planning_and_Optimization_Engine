"""Reproducible planning artifacts: CSV schedules and provenance manifests."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
from typing import Any


CSV_FIELDS = (
    "request_id",
    "target_id",
    "satellite_id",
    "start_utc",
    "end_utc",
    "duration_seconds",
    "priority",
    "elevation_deg",
    "cloud_cover",
    "slew_deg",
    "quality",
    "energy_units",
    "mandatory",
    "utility_score",
)

_CANONICALIZATION = "UTF-8 JSON; sorted keys; compact separators; no non-finite numbers"


def _canonical_json_bytes(document: Any) -> bytes:
    return json.dumps(
        document,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _sha256(document: Any) -> str:
    return hashlib.sha256(_canonical_json_bytes(document)).hexdigest()


def render_schedule_csv(result: dict[str, Any]) -> str:
    """Render the schedule using a stable, documented column order."""
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=CSV_FIELDS, extrasaction="raise")
    writer.writeheader()
    for item in result["schedule"]:
        row = {
            "request_id": item["request_id"],
            "target_id": item["target_id"],
            "satellite_id": item["satellite_id"],
            "start_utc": item["start"],
            "end_utc": item["end"],
            "duration_seconds": item["duration_seconds"],
            "priority": item["priority"],
            "elevation_deg": item["elevation_deg"],
            "cloud_cover": item["cloud_cover"],
            "slew_deg": item["slew_deg"],
            "quality": item["quality"],
            "energy_units": item["energy_units"],
            "mandatory": str(bool(item["mandatory"])).lower(),
            "utility_score": item["utility_score"],
        }
        writer.writerow(row)
    return output.getvalue()


def build_run_manifest(mission_payload: Any, result: dict[str, Any]) -> dict[str, Any]:
    """Build a compact manifest that fingerprints canonical input and plan data."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    solver = result.get("solver", {})
    summary = result.get("summary", {})
    return {
        "manifest_version": 1,
        "engine": result.get("engine", "SCOPE"),
        "engine_version": result.get("engine_version", "unknown"),
        "generated_at_utc": now.isoformat().replace("+00:00", "Z"),
        "fingerprints": {
            "algorithm": "sha256",
            "canonicalization": _CANONICALIZATION,
            "mission_sha256": _sha256(mission_payload),
            "plan_sha256": _sha256(result),
        },
        "result": {
            "status": result.get("status"),
            "objective_score": summary.get("objective_score"),
            "requests_received": summary.get("requests_received"),
            "observations_scheduled": summary.get("observations_scheduled"),
            "requests_unplanned": summary.get("requests_unplanned"),
        },
        "solver": {
            "algorithm": solver.get("algorithm"),
            "search_nodes": solver.get("search_nodes"),
            "max_search_nodes": solver.get("max_search_nodes"),
            "optimality_proven": solver.get("optimality_proven"),
            "mandatory_requests_satisfied": solver.get("mandatory_requests_satisfied"),
        },
    }


def _write_text_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as stream:
            temporary_name = stream.name
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_name, path)
    except OSError:
        if temporary_name:
            try:
                os.unlink(temporary_name)
            except OSError:
                pass
        raise


def write_schedule_csv(result: dict[str, Any], path: Path) -> None:
    """Atomically write the schedule CSV."""
    _write_text_atomic(path, render_schedule_csv(result))


def write_run_manifest(mission_payload: Any, result: dict[str, Any], path: Path) -> None:
    """Atomically write a provenance manifest without copying mission contents."""
    manifest = build_run_manifest(mission_payload, result)
    serialized = json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n"
    _write_text_atomic(path, serialized)
