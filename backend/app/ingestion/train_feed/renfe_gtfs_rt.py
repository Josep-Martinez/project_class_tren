"""Capture and normalize Renfe's public GTFS-Realtime vehicle positions."""

from __future__ import annotations

import hashlib
import json
import math
import urllib.request
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Mapping

DEFAULT_FEED_URL = "https://gtfsrt.renfe.com/vehicle_positions_LD.json"
USER_AGENT = "project-class-tren/0.1 (public GTFS-RT research prototype)"
STALE_AFTER_SECONDS = 60


@dataclass(frozen=True)
class CaptureResult:
    raw_path: Path
    metadata_path: Path
    normalized_path: Path
    inspection: dict[str, Any]


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _utc_iso(value: datetime) -> str:
    return _as_utc(value).isoformat().replace("+00:00", "Z")


def _epoch_to_utc(value: Any) -> str | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat().replace(
            "+00:00", "Z"
        )
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def _relative_ref(path: Path) -> str:
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return str(path.resolve())


def _write_new(path: Path, content: bytes) -> None:
    """Create a file without ever replacing an earlier capture."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()


def parse_vehicle_positions(
    payload: bytes,
    *,
    received_at: datetime | None = None,
    raw_ref: str = "",
    source_url: str = DEFAULT_FEED_URL,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return normalized observations and a compact quality inspection."""
    try:
        document = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError(f"El feed no contiene JSON válido: {error}") from error

    if not isinstance(document, dict):
        raise ValueError("El documento GTFS-RT debe ser un objeto JSON")

    header = document.get("header")
    if not isinstance(header, dict):
        header = {}
    entities = document.get("entity")
    if not isinstance(entities, list):
        raise ValueError("El documento GTFS-RT no contiene una lista 'entity'")

    received_at = received_at or datetime.now(timezone.utc)
    received_at_utc = _utc_iso(received_at)
    feed_timestamp = _epoch_to_utc(header.get("timestamp"))
    feed_age_seconds: float | None = None
    freshness = "unknown"
    if feed_timestamp:
        feed_age_seconds = round(
            (_as_utc(received_at) - datetime.fromisoformat(
                feed_timestamp.replace("Z", "+00:00")
            )).total_seconds(),
            3,
        )
        if feed_age_seconds < 0:
            freshness = "clock_skew"
        elif feed_age_seconds > STALE_AFTER_SECONDS:
            freshness = "stale"
        else:
            freshness = "fresh"
    observations: list[dict[str, Any]] = []
    entity_ids: Counter[str] = Counter()
    fields_present: set[str] = set()
    missing_trip_id = 0
    missing_coordinates = 0
    invalid_coordinates = 0

    for entity in entities:
        if not isinstance(entity, dict):
            continue
        entity_id_value = entity.get("id")
        entity_id = str(entity_id_value) if entity_id_value is not None else ""
        if entity_id:
            entity_ids[entity_id] += 1
            fields_present.add("entity.id")

        vehicle_position = entity.get("vehicle")
        if not isinstance(vehicle_position, dict):
            vehicle_position = {}
        trip = vehicle_position.get("trip")
        trip = trip if isinstance(trip, dict) else {}
        position = vehicle_position.get("position")
        position = position if isinstance(position, dict) else {}
        vehicle = vehicle_position.get("vehicle")
        vehicle = vehicle if isinstance(vehicle, dict) else {}

        trip_id_value = trip.get("tripId")
        trip_id = str(trip_id_value) if trip_id_value is not None else None
        vehicle_id_value = vehicle.get("id")
        vehicle_id = str(vehicle_id_value) if vehicle_id_value is not None else None
        latitude = _number(position.get("latitude"))
        longitude = _number(position.get("longitude"))

        flags: list[str] = ["service_class_unresolved"]
        if not trip_id:
            missing_trip_id += 1
            flags.append("missing_trip_id")

        if latitude is None or longitude is None:
            missing_coordinates += 1
            flags.append("missing_coordinates")
        elif not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            invalid_coordinates += 1
            latitude = None
            longitude = None
            flags.append("invalid_coordinate")

        if not feed_timestamp:
            flags.append("missing_feed_timestamp")
        elif freshness == "stale":
            flags.append("stale_feed")
        elif freshness == "clock_skew":
            flags.append("feed_timestamp_in_future")

        field_sources = (
            ("vehicle.trip.tripId", trip, "tripId"),
            ("vehicle.trip.routeId", trip, "routeId"),
            ("vehicle.position.latitude", position, "latitude"),
            ("vehicle.position.longitude", position, "longitude"),
            ("vehicle.position.speed", position, "speed"),
            ("vehicle.timestamp", vehicle_position, "timestamp"),
            ("vehicle.currentStatus", vehicle_position, "currentStatus"),
            ("vehicle.stopId", vehicle_position, "stopId"),
            ("vehicle.vehicle.id", vehicle, "id"),
            ("vehicle.vehicle.label", vehicle, "label"),
        )
        for field_name, source, key in field_sources:
            if source.get(key) is not None:
                fields_present.add(field_name)

        speed = _number(position.get("speed"))
        observation = {
            "source": "renfe_gtfs_rt",
            "source_url": source_url,
            "feed_timestamp_utc": feed_timestamp,
            "received_at_utc": received_at_utc,
            "vehicle_timestamp_utc": _epoch_to_utc(vehicle_position.get("timestamp")),
            "entity_id": entity_id,
            "trip_id": trip_id,
            "vehicle_id": vehicle_id,
            "service_class": "unknown",
            "service_class_method": None,
            "service_class_confidence": None,
            "latitude": latitude,
            "longitude": longitude,
            "speed_mps": speed,
            "status": vehicle_position.get("currentStatus"),
            "stop_id": vehicle_position.get("stopId"),
            "raw_ref": raw_ref,
            "quality_flags": flags,
        }
        observations.append(observation)

    duplicates = sorted(item for item, count in entity_ids.items() if count > 1)
    inspection = {
        "gtfs_realtime_version": header.get("gtfsRealtimeVersion"),
        "feed_timestamp_utc": feed_timestamp,
        "received_at_utc": received_at_utc,
        "feed_age_seconds": feed_age_seconds,
        "freshness": freshness,
        "stale_after_seconds": STALE_AFTER_SECONDS,
        "entity_count": len(entities),
        "normalized_observation_count": len(observations),
        "missing_trip_id_count": missing_trip_id,
        "missing_coordinates_count": missing_coordinates,
        "invalid_coordinates_count": invalid_coordinates,
        "duplicate_entity_ids": duplicates,
        "fields_present": sorted(fields_present),
        "service_classified_count": 0,
        "service_class_unknown_count": len(observations),
    }
    return observations, inspection


def capture_payload(
    payload: bytes,
    *,
    output_dir: Path,
    processed_dir: Path,
    source_url: str = DEFAULT_FEED_URL,
    received_at: datetime | None = None,
    http_status: int | None = None,
    response_headers: Mapping[str, str] | None = None,
    gtfs_resolver: Any | None = None,
    gtfs_static_ref: str | None = None,
    corridor_enricher: Any | None = None,
    corridor_proximity_radius_m: float = 250,
) -> CaptureResult:
    """Archive original bytes and write metadata plus normalized observations."""
    received_at = received_at or datetime.now(timezone.utc)
    received_at = _as_utc(received_at)
    received_at_utc = _utc_iso(received_at)
    digest = hashlib.sha256(payload).hexdigest()
    timestamp = received_at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    stem = f"vehicle_positions_{timestamp}_{digest[:12]}"
    raw_path = output_dir / f"{stem}.json"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    if raw_path.exists():
        stem = f"{stem}_{uuid.uuid4().hex[:8]}"
        raw_path = output_dir / f"{stem}.json"
    _write_new(raw_path, payload)

    raw_ref = _relative_ref(raw_path)
    try:
        observations, inspection = parse_vehicle_positions(
            payload,
            received_at=received_at,
            raw_ref=raw_ref,
            source_url=source_url,
        )
        if gtfs_resolver is not None:
            inspection["gtfs_resolution"] = gtfs_resolver.enrich(observations)
            inspection["gtfs_static_ref"] = gtfs_static_ref
            classified_count = sum(
                inspection["gtfs_resolution"]["service_class_counts"].values()
            )
            inspection["service_classified_count"] = classified_count
            inspection["service_class_unknown_count"] = len(observations) - classified_count
        else:
            inspection["gtfs_resolution"] = {
                "status_counts": {"not_configured": len(observations)},
                "service_class_counts": {},
                "static_trip_count": 0,
                "static_route_count": 0,
            }
            inspection["gtfs_static_ref"] = None
        if corridor_enricher is not None:
            inspection["corridor_resolution"] = corridor_enricher.enrich(
                observations, proximity_radius_m=corridor_proximity_radius_m
            )
    except ValueError as error:
        metadata = {
            "source_url": source_url,
            "received_at_utc": received_at_utc,
            "http_status": http_status,
            "sha256": digest,
            "payload_bytes": len(payload),
            "inspection_error": str(error),
        }
        _write_new(
            raw_path.with_suffix(".meta.json"),
            (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
        )
        raise

    normalized_path = processed_dir / f"{stem}.normalized.json"
    metadata_path = raw_path.with_suffix(".meta.json")
    headers = response_headers or {}
    last_modified = headers.get("Last-Modified") or headers.get("last-modified")
    last_modified_utc = None
    last_modified_age_seconds = None
    if last_modified:
        try:
            parsed_last_modified = parsedate_to_datetime(last_modified)
            if parsed_last_modified.tzinfo is None:
                parsed_last_modified = parsed_last_modified.replace(tzinfo=timezone.utc)
            parsed_last_modified = parsed_last_modified.astimezone(timezone.utc)
            last_modified_utc = _utc_iso(parsed_last_modified)
            last_modified_age_seconds = round(
                (_as_utc(received_at) - parsed_last_modified).total_seconds(), 3
            )
        except (TypeError, ValueError, OverflowError):
            last_modified_utc = None

    timestamp_consistency = "not_comparable"
    if last_modified_age_seconds is not None:
        feed_age_seconds = inspection["feed_age_seconds"]
        if (
            feed_age_seconds is not None
            and feed_age_seconds > STALE_AFTER_SECONDS
            and 0 <= last_modified_age_seconds <= STALE_AFTER_SECONDS
        ):
            timestamp_consistency = "header_stale_http_recent"
        elif feed_age_seconds is not None and abs(
            feed_age_seconds - last_modified_age_seconds
        ) <= STALE_AFTER_SECONDS:
            timestamp_consistency = "consistent"
        else:
            timestamp_consistency = "discrepant"
    inspection["http_last_modified_utc"] = last_modified_utc
    inspection["http_last_modified_age_seconds"] = last_modified_age_seconds
    inspection["timestamp_consistency"] = timestamp_consistency

    metadata = {
        "source_url": source_url,
        "received_at_utc": received_at_utc,
        "http_status": http_status,
        "etag": headers.get("ETag") or headers.get("etag"),
        "last_modified": last_modified,
        "sha256": digest,
        "payload_bytes": len(payload),
        "inspection": inspection,
        "gtfs_static_ref": gtfs_static_ref,
        "normalized_path": _relative_ref(normalized_path),
    }
    normalized_document = {
        "source_url": source_url,
        "raw_ref": raw_ref,
        "inspection": inspection,
        "observations": observations,
    }

    _write_new(
        metadata_path,
        (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )
    _write_new(
        normalized_path,
        (json.dumps(normalized_document, ensure_ascii=False, indent=2) + "\n").encode(
            "utf-8"
        ),
    )
    return CaptureResult(raw_path, metadata_path, normalized_path, inspection)


def fetch_and_capture(
    *,
    output_dir: Path = Path("data/raw/trains"),
    processed_dir: Path = Path("data/processed/trains"),
    source_url: str = DEFAULT_FEED_URL,
    timeout_seconds: float = 20,
    gtfs_resolver: Any | None = None,
    gtfs_static_ref: str | None = None,
    corridor_enricher: Any | None = None,
    corridor_proximity_radius_m: float = 250,
) -> CaptureResult:
    request = urllib.request.Request(
        source_url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        payload = response.read()
        return capture_payload(
            payload,
            output_dir=output_dir,
            processed_dir=processed_dir,
            source_url=source_url,
            http_status=response.status,
            response_headers=response.headers,
            gtfs_resolver=gtfs_resolver,
            gtfs_static_ref=gtfs_static_ref,
            corridor_enricher=corridor_enricher,
            corridor_proximity_radius_m=corridor_proximity_radius_m,
        )
