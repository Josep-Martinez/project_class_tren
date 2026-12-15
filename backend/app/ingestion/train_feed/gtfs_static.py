"""Download and resolve trips against Renfe's static GTFS archive."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import urllib.request
import uuid
import zipfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_STATIC_GTFS_URL = "https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip"

# Explicit exact-label mapping, based on the route_short_name values in the
# published Renfe GTFS. Unknown future labels stay unknown until reviewed.
ROUTE_CLASS_BY_SHORT_NAME = {
    "ave": "AV",
    "ave euromed": "AV",
    "avlo": "AV",
    "avant": "AV",
    "avant exp": "AV",
    "intercity": "LD",
    "regional": "MD",
}


@dataclass(frozen=True)
class StaticGTFSDownload:
    path: Path
    metadata_path: Path
    sha256: str
    downloaded_at_utc: str


def _utc_iso(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _write_new(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(content)
        stream.flush()


def download_static_gtfs(
    *,
    output_dir: Path = Path("data/raw/gtfs"),
    source_url: str = DEFAULT_STATIC_GTFS_URL,
    timeout_seconds: float = 30,
) -> StaticGTFSDownload:
    request = urllib.request.Request(
        source_url,
        headers={"User-Agent": "project-class-tren/0.1 (public GTFS research prototype)"},
    )
    with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
        payload = response.read()
        headers = response.headers
        downloaded_at = datetime.now(timezone.utc)

    digest = hashlib.sha256(payload).hexdigest()
    timestamp = downloaded_at.strftime("%Y%m%dT%H%M%S%fZ")
    stem = f"renfe_av_ld_md_{timestamp}_{digest[:12]}"
    path = output_dir / f"{stem}.zip"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        stem = f"{stem}_{uuid.uuid4().hex[:8]}"
        path = output_dir / f"{stem}.zip"
    _write_new(path, payload)

    last_modified = headers.get("Last-Modified")
    metadata = {
        "source_url": source_url,
        "downloaded_at_utc": _utc_iso(downloaded_at),
        "http_status": response.status,
        "etag": headers.get("ETag"),
        "last_modified": last_modified,
        "sha256": digest,
        "payload_bytes": len(payload),
        "license": "Creative Commons Attribution 4.0",
    }
    metadata_path = path.with_suffix(".meta.json")
    _write_new(metadata_path, (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode())
    return StaticGTFSDownload(path, metadata_path, digest, _utc_iso(downloaded_at))


class GTFSTripResolver:
    """Resolve trip IDs and classify only exact, reviewed route labels."""

    def __init__(self, trips: dict[str, list[dict[str, str]]], routes: dict[str, dict[str, str]]):
        self.trips = trips
        self.routes = routes

    @classmethod
    def from_zip(cls, path: Path) -> "GTFSTripResolver":
        with zipfile.ZipFile(path) as archive:
            names = {Path(name).name: name for name in archive.namelist()}
            missing = {"routes.txt", "trips.txt"} - names.keys()
            if missing:
                raise ValueError(f"El GTFS no contiene archivos requeridos: {sorted(missing)}")

            def read_table(member: str) -> list[dict[str, str]]:
                with archive.open(names[member]) as binary:
                    text = io.TextIOWrapper(binary, encoding="utf-8-sig", newline="")
                    return [
                        {str(key).strip(): (value or "").strip() for key, value in row.items()}
                        for row in csv.DictReader(text)
                    ]

            route_rows = read_table("routes.txt")
            trip_rows = read_table("trips.txt")

        routes = {route["route_id"]: route for route in route_rows if route.get("route_id")}
        trips: dict[str, list[dict[str, str]]] = defaultdict(list)
        for trip in trip_rows:
            trip_id = trip.get("trip_id")
            if trip_id:
                trips[trip_id].append(trip)
        return cls(dict(trips), routes)

    def resolve(self, trip_id: str | None) -> dict[str, Any]:
        if not trip_id:
            return {"status": "unmatched", "reason": "missing_trip_id"}
        matches = self.trips.get(trip_id, [])
        if not matches:
            return {"status": "unmatched", "reason": "trip_not_in_static_gtfs"}
        if len(matches) != 1:
            return {"status": "ambiguous", "reason": "duplicate_trip_id"}

        trip = matches[0]
        route = self.routes.get(trip.get("route_id", ""))
        if route is None:
            return {
                "status": "unmatched",
                "reason": "route_not_in_static_gtfs",
                "route_id": trip.get("route_id"),
            }

        route_short_name = route.get("route_short_name", "").strip()
        service_class = ROUTE_CLASS_BY_SHORT_NAME.get(route_short_name.casefold())
        if route.get("route_type") != "2":
            return {
                "status": "unknown",
                "reason": "unsupported_route_type",
                "route_id": route.get("route_id"),
                "route_short_name": route_short_name,
                "route_type": route.get("route_type"),
            }
        if service_class is None:
            return {
                "status": "unknown",
                "reason": "unmapped_route_short_name",
                "route_id": route.get("route_id"),
                "route_short_name": route_short_name,
                "route_type": route.get("route_type"),
            }
        return {
            "status": "matched",
            "reason": "exact_gtfs_route_short_name_map",
            "service_class": service_class,
            "service_class_method": "gtfs_trip_id+route_short_name_exact_map",
            "service_class_confidence": 1.0,
            "route_id": route.get("route_id"),
            "route_short_name": route_short_name,
            "route_type": route.get("route_type"),
        }

    def enrich(self, observations: list[dict[str, Any]]) -> dict[str, Any]:
        status_counts: Counter[str] = Counter()
        class_counts: Counter[str] = Counter()
        route_names: Counter[str] = Counter()
        for observation in observations:
            result = self.resolve(observation.get("trip_id"))
            status_counts[result["status"]] += 1
            observation["gtfs_trip_resolution"] = result["status"]
            observation["gtfs_route_id"] = result.get("route_id")
            observation["gtfs_route_short_name"] = result.get("route_short_name")
            observation["gtfs_route_type"] = result.get("route_type")
            observation["service_class_method"] = result.get("service_class_method")
            observation["service_class_confidence"] = result.get("service_class_confidence")
            flags = observation.setdefault("quality_flags", [])
            if result.get("service_class"):
                observation["service_class"] = result["service_class"]
                if "service_class_unresolved" in flags:
                    flags.remove("service_class_unresolved")
                class_counts[result["service_class"]] += 1
                route_names[result["route_short_name"]] += 1
            else:
                observation["service_class"] = "unknown"
                flag = result.get("reason", "service_class_unresolved")
                if flag not in flags:
                    flags.append(flag)

        return {
            "status_counts": dict(sorted(status_counts.items())),
            "service_class_counts": dict(sorted(class_counts.items())),
            "matched_route_short_names": dict(sorted(route_names.items())),
            "static_trip_count": sum(len(items) for items in self.trips.values()),
            "static_route_count": len(self.routes),
        }
