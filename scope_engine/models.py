"""Validated mission input models for SCOPE."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any


class MissionValidationError(ValueError):
    """Raised when a mission document is invalid or internally inconsistent."""


def _mapping(value: Any, path: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MissionValidationError(f"{path} must be an object")
    return value


def _list(value: Any, path: str) -> list[Any]:
    if not isinstance(value, list):
        raise MissionValidationError(f"{path} must be an array")
    return value


def _only_keys(data: dict[str, Any], allowed: set[str], path: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise MissionValidationError(f"{path} contains unsupported field(s): {', '.join(unknown)}")


def _string(value: Any, path: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MissionValidationError(f"{path} must be a non-empty string")
    return value.strip()


def _number(value: Any, path: str, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise MissionValidationError(f"{path} must be a number")
    try:
        result = float(value)
    except OverflowError as exc:
        raise MissionValidationError(f"{path} is outside the supported numeric range") from exc
    if not math.isfinite(result) or result < minimum or (maximum is not None and result > maximum):
        bound = f" between {minimum} and {maximum}" if maximum is not None else f" at least {minimum}"
        raise MissionValidationError(f"{path} must be finite and{bound}")
    return result


def _integer(value: Any, path: str, minimum: int, maximum: int | None = None) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise MissionValidationError(f"{path} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        bound = f" between {minimum} and {maximum}" if maximum is not None else f" at least {minimum}"
        raise MissionValidationError(f"{path} must be{bound}")
    return value


def parse_time(value: Any, path: str) -> datetime:
    raw = _string(value, path)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise MissionValidationError(f"{path} must be an ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise MissionValidationError(f"{path} must include a timezone (prefer UTC, ending in Z)")
    if parsed.microsecond != 0:
        raise MissionValidationError(f"{path} must use whole-second precision")
    try:
        return parsed.astimezone(timezone.utc)
    except (OverflowError, ValueError) as exc:
        raise MissionValidationError(f"{path} is outside the supported UTC timestamp range") from exc


@dataclass(frozen=True)
class Satellite:
    id: str
    max_slew_deg: float | None
    turnaround_seconds: int
    max_observations: int | None
    max_observation_seconds: int | None
    max_energy_units: float | None


@dataclass(frozen=True)
class Opportunity:
    satellite_id: str
    start: datetime
    end: datetime
    elevation_deg: float
    cloud_cover: float
    slew_deg: float
    quality: float
    energy_units: float


@dataclass(frozen=True)
class ObservationRequest:
    id: str
    target_id: str
    priority: int
    duration_seconds: int
    min_elevation_deg: float
    max_cloud_cover: float
    min_revisit_seconds: int
    mandatory: bool
    opportunities: tuple[Opportunity, ...]


@dataclass(frozen=True)
class Mission:
    start: datetime
    end: datetime
    satellites: tuple[Satellite, ...]
    requests: tuple[ObservationRequest, ...]
    max_search_nodes: int


def load_mission(payload: Any, max_search_nodes: int | None = None) -> Mission:
    """Validate and convert a decoded mission JSON value into immutable models."""
    root = _mapping(payload, "mission")
    _only_keys(root, {"horizon", "satellites", "requests", "max_search_nodes"}, "mission")
    horizon = _mapping(root.get("horizon"), "horizon")
    _only_keys(horizon, {"start", "end"}, "horizon")
    horizon_start = parse_time(horizon.get("start"), "horizon.start")
    horizon_end = parse_time(horizon.get("end"), "horizon.end")
    if horizon_end <= horizon_start:
        raise MissionValidationError("horizon.end must be later than horizon.start")

    satellites_raw = _list(root.get("satellites"), "satellites")
    if not satellites_raw:
        raise MissionValidationError("satellites must contain at least one satellite")
    if len(satellites_raw) > 100:
        raise MissionValidationError("satellites cannot contain more than 100 entries")
    satellites: list[Satellite] = []
    satellite_ids: set[str] = set()
    for index, item in enumerate(satellites_raw):
        path = f"satellites[{index}]"
        data = _mapping(item, path)
        _only_keys(data, {"id", "max_slew_deg", "turnaround_seconds", "max_observations",
                          "max_observation_seconds", "max_energy_units"}, path)
        satellite_id = _string(data.get("id"), f"{path}.id")
        if satellite_id in satellite_ids:
            raise MissionValidationError(f"duplicate satellite id: {satellite_id}")
        satellite_ids.add(satellite_id)
        max_slew = _number(data["max_slew_deg"], f"{path}.max_slew_deg", 0, 180) if "max_slew_deg" in data else None
        max_observations = _integer(data["max_observations"], f"{path}.max_observations", 1) if "max_observations" in data else None
        max_observation_seconds = (_integer(data["max_observation_seconds"], f"{path}.max_observation_seconds", 1, 400_000_000_000)
                                   if "max_observation_seconds" in data else None)
        max_energy_units = (_number(data["max_energy_units"], f"{path}.max_energy_units", 0.000001, 1_000_000_000)
                            if "max_energy_units" in data else None)
        turnaround = _integer(data.get("turnaround_seconds", 0), f"{path}.turnaround_seconds", 0, 400_000_000_000)
        satellites.append(Satellite(
            id=satellite_id,
            max_slew_deg=max_slew,
            turnaround_seconds=turnaround,
            max_observations=max_observations,
            max_observation_seconds=max_observation_seconds,
            max_energy_units=max_energy_units,
        ))

    requests_raw = _list(root.get("requests"), "requests")
    if len(requests_raw) > 250:
        raise MissionValidationError("requests cannot contain more than 250 entries")
    request_ids: set[str] = set()
    requests: list[ObservationRequest] = []
    for index, item in enumerate(requests_raw):
        path = f"requests[{index}]"
        data = _mapping(item, path)
        _only_keys(data, {"id", "target_id", "priority", "duration_seconds", "min_elevation_deg",
                          "max_cloud_cover", "min_revisit_seconds", "mandatory", "opportunities"}, path)
        request_id = _string(data.get("id"), f"{path}.id")
        if request_id in request_ids:
            raise MissionValidationError(f"duplicate request id: {request_id}")
        request_ids.add(request_id)
        target_id = _string(data.get("target_id"), f"{path}.target_id")
        priority = _integer(data.get("priority"), f"{path}.priority", 1, 5)
        duration = _integer(data.get("duration_seconds"), f"{path}.duration_seconds", 1, 400_000_000_000)
        min_elevation = _number(data.get("min_elevation_deg", 0), f"{path}.min_elevation_deg", 0, 90)
        max_cloud = _number(data.get("max_cloud_cover", 1), f"{path}.max_cloud_cover", 0, 1)
        revisit = _integer(data.get("min_revisit_seconds", 0), f"{path}.min_revisit_seconds", 0, 400_000_000_000)
        mandatory = data.get("mandatory", False)
        if not isinstance(mandatory, bool):
            raise MissionValidationError(f"{path}.mandatory must be a boolean")
        opportunities_raw = _list(data.get("opportunities"), f"{path}.opportunities")
        if len(opportunities_raw) > 200:
            raise MissionValidationError(f"{path}.opportunities cannot contain more than 200 entries")
        opportunities: list[Opportunity] = []
        for op_index, raw_op in enumerate(opportunities_raw):
            op_path = f"{path}.opportunities[{op_index}]"
            op = _mapping(raw_op, op_path)
            _only_keys(op, {"satellite_id", "start", "end", "elevation_deg", "cloud_cover", "slew_deg", "quality", "energy_units"}, op_path)
            satellite_id = _string(op.get("satellite_id"), f"{op_path}.satellite_id")
            if satellite_id not in satellite_ids:
                raise MissionValidationError(f"{op_path}.satellite_id references unknown satellite {satellite_id!r}")
            start = parse_time(op.get("start"), f"{op_path}.start")
            end = parse_time(op.get("end"), f"{op_path}.end")
            if start < horizon_start or end > horizon_end or end <= start:
                raise MissionValidationError(f"{op_path} must be a non-empty window inside the planning horizon")
            opportunities.append(Opportunity(
                satellite_id=satellite_id,
                start=start,
                end=end,
                elevation_deg=_number(op.get("elevation_deg"), f"{op_path}.elevation_deg", 0, 90),
                cloud_cover=_number(op.get("cloud_cover", 0), f"{op_path}.cloud_cover", 0, 1),
                slew_deg=_number(op.get("slew_deg", 0), f"{op_path}.slew_deg", 0, 180),
                quality=_number(op.get("quality", 1), f"{op_path}.quality", 0, 1),
                energy_units=_number(op.get("energy_units", 1), f"{op_path}.energy_units", 0, 1_000_000_000),
            ))
        requests.append(ObservationRequest(
            id=request_id,
            target_id=target_id,
            priority=priority,
            duration_seconds=duration,
            min_elevation_deg=min_elevation,
            max_cloud_cover=max_cloud,
            min_revisit_seconds=revisit,
            mandatory=mandatory,
            opportunities=tuple(opportunities),
        ))

    if max_search_nodes is None:
        max_search_nodes = _integer(root.get("max_search_nodes", 100_000), "max_search_nodes", 1, 5_000_000)
    else:
        max_search_nodes = _integer(max_search_nodes, "max_search_nodes", 1, 5_000_000)

    return Mission(
        start=horizon_start,
        end=horizon_end,
        satellites=tuple(satellites),
        requests=tuple(requests),
        max_search_nodes=max_search_nodes,
    )
