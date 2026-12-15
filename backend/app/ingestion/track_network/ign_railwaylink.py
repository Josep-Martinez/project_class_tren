"""Download and normalize the national IGN/IDEE railway-link collection."""

from __future__ import annotations

import hashlib
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


COLLECTION_URL = "https://api-features.idee.es/collections/railwaylink"
ITEMS_URL = f"{COLLECTION_URL}/items"
PAGE_SIZE = 10_000
USER_AGENT = "project-class-tren/0.1 (public railway map prototype)"
LICENSE_URL = "https://www.ign.es/resources/licencia/Condiciones_licenciaUso_IGN.pdf"


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _write_new(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path = path.with_name(f"{path.stem}_{uuid.uuid4().hex[:8]}{path.suffix}")
    with path.open("xb") as stream:
        stream.write(payload)
        stream.flush()


def _fetch_page(offset: int, timeout_seconds: float) -> tuple[bytes, dict[str, str], int]:
    query = urllib.parse.urlencode({"offset": offset, "limit": PAGE_SIZE, "f": "json"})
    url = f"{ITEMS_URL}?{query}"
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/geo+json, application/json",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
                payload = response.read()
                headers = {
                    key.lower(): value
                    for key, value in response.headers.items()
                }
                return payload, headers, response.status
        except (TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("No se pudo descargar una página de RailwayLink")


def _coordinates_2d(geometry: dict[str, Any]) -> dict[str, Any] | None:
    geometry_type = geometry.get("type")
    if geometry_type not in {"LineString", "MultiLineString"}:
        return None

    def line(points: Any) -> list[list[float]]:
        if not isinstance(points, list):
            return []
        result = []
        for point in points:
            if not isinstance(point, list) or len(point) < 2:
                continue
            longitude, latitude = point[:2]
            if (
                isinstance(longitude, bool)
                or isinstance(latitude, bool)
                or not isinstance(longitude, (int, float))
                or not isinstance(latitude, (int, float))
                or not math.isfinite(longitude)
                or not math.isfinite(latitude)
                or not (-180 <= longitude <= 180)
                or not (-90 <= latitude <= 90)
            ):
                continue
            result.append([longitude, latitude])
        return result

    if geometry_type == "LineString":
        coordinates = line(geometry.get("coordinates"))
        return {"type": geometry_type, "coordinates": coordinates} if len(coordinates) >= 2 else None

    segments = [
        coordinates
        for coordinates in (line(part) for part in geometry.get("coordinates", []))
        if len(coordinates) >= 2
    ]
    return {"type": geometry_type, "coordinates": segments} if segments else None


def _map_feature(feature: dict[str, Any]) -> dict[str, Any] | None:
    geometry = feature.get("geometry")
    if not isinstance(geometry, dict):
        return None
    geometry = _coordinates_2d(geometry)
    if geometry is None:
        return None
    source_properties = feature.get("properties") or {}
    property_keys = (
        "id_tramo",
        "fictitious",
        "nominalgaugecategory",
        "nominalgauge",
        "nominalgauge_uom",
        "numberoftracks",
        "electrified",
        "fecha_alta",
    )
    properties = {
        key: source_properties[key]
        for key in property_keys
        if source_properties.get(key) is not None
    }
    return {
        "type": "Feature",
        "id": feature.get("id") or source_properties.get("localid"),
        "properties": properties,
        "geometry": geometry,
    }


def download_railwaylink(
    *,
    raw_dir: Path = Path("data/raw/tracks"),
    processed_dir: Path = Path("data/processed/tracks"),
    timeout_seconds: float = 120,
) -> tuple[Path, dict[str, Any]]:
    """Fetch every OGC API Features page; preserve raw pages and write slim GeoJSON."""
    started_at = _utc_now()
    stamp = started_at.strftime("%Y%m%dT%H%M%SZ")
    features: list[dict[str, Any]] = []
    source_hashes: list[str] = []
    source_bytes = 0
    expected_total: int | None = None
    offset = 0
    page_number = 0

    while True:
        page_number += 1
        payload, headers, status = _fetch_page(offset, timeout_seconds)
        digest = hashlib.sha256(payload).hexdigest()
        source_hashes.append(digest)
        source_bytes += len(payload)
        raw_path = raw_dir / f"ign_railwaylink_{stamp}_page_{page_number:03d}_{digest[:12]}.json"
        _write_new(raw_path, payload)

        document = json.loads(payload)
        if document.get("type") != "FeatureCollection" or not isinstance(
            document.get("features"), list
        ):
            raise ValueError(f"Respuesta GeoJSON inválida en offset {offset}")
        number_matched = document.get("numberMatched")
        if isinstance(number_matched, int):
            if expected_total is None:
                expected_total = number_matched
            elif expected_total != number_matched:
                raise ValueError("El total de RailwayLink cambió durante la descarga paginada")

        page_features = document["features"]
        mapped = [_map_feature(feature) for feature in page_features]
        features.extend(feature for feature in mapped if feature is not None)
        offset += len(page_features)
        total_label = str(expected_total) if expected_total is not None else "desconocido"
        print(f"RailwayLink: {min(offset, expected_total or offset):,}/{total_label} elementos consultados")
        if not page_features or len(page_features) < PAGE_SIZE or (
            expected_total is not None and offset >= expected_total
        ):
            break
        time.sleep(0.1)

    if expected_total is not None and offset != expected_total:
        raise ValueError(
            f"Descarga incompleta de RailwayLink: {offset} de {expected_total} elementos"
        )
    if not features:
        raise ValueError("La colección RailwayLink no devolvió geometrías ferroviarias")

    normalized_document = {
        "type": "FeatureCollection",
        "name": "IGN/IDEE TN-RA RailwayLink",
        "source": COLLECTION_URL,
        "license_url": LICENSE_URL,
        "features": features,
    }
    processed_payload = json.dumps(
        normalized_document, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    normalized_hash = hashlib.sha256(processed_payload).hexdigest()
    processed_path = processed_dir / f"ign_railwaylink_{normalized_hash[:12]}.geojson"
    _write_new(processed_path, processed_payload)

    metadata = {
        "source_url": ITEMS_URL,
        "collection_url": COLLECTION_URL,
        "downloaded_at_utc": _utc_iso(_utc_now()),
        "http_status": status,
        "etag": headers.get("etag"),
        "last_modified": headers.get("last-modified"),
        "source_sha256_by_page": source_hashes,
        "source_payload_bytes": source_bytes,
        "source_feature_count": expected_total if expected_total is not None else offset,
        "normalized_feature_count": len(features),
        "normalized_sha256": normalized_hash,
        "license_url": LICENSE_URL,
        "raw_pages_directory": str(raw_dir),
        "normalized_path": str(processed_path),
    }
    metadata_path = processed_path.with_suffix(".meta.json")
    _write_new(
        metadata_path,
        (json.dumps(metadata, ensure_ascii=False, indent=2) + "\n").encode("utf-8"),
    )
    return processed_path, metadata


def latest_railwaylink(processed_dir: Path = Path("data/processed/tracks")) -> Path | None:
    matches = sorted(processed_dir.glob("ign_railwaylink_*.geojson"), key=lambda path: path.stat().st_mtime)
    return matches[-1] if matches else None


def main() -> int:
    path, metadata = download_railwaylink()
    print(json.dumps({"network": str(path), **metadata}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
