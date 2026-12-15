"""Load the supplied Valencia ICV mesh and measure corridor proximity."""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

METERS_PER_DEGREE = 111_320.0
CORRIDOR_ID = "valencian_lav_icv_mesh"
SOURCE_NOTE = "ICV geometric distance; not operational Adif kilometrage"


@dataclass(frozen=True)
class ValencianCorridor:
    coordinates: tuple[tuple[float, float], ...]
    distances_m: tuple[float, ...]
    source_path: Path
    source_sha256: str
    source_references: tuple[str, ...]

    @classmethod
    def from_csv(cls, path: Path) -> "ValencianCorridor":
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        coordinates: list[tuple[float, float]] = []
        distances: list[float] = []
        references: set[str] = set()
        previous_id: int | None = None
        previous_distance: float | None = None

        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, delimiter=";")
            required = {
                "id",
                "distancia_geometrica_m",
                "latitud",
                "longitud",
                "referencia",
            }
            fields = {field.strip() for field in (reader.fieldnames or [])}
            if required - fields:
                raise ValueError(f"El CSV no contiene columnas requeridas: {sorted(required - fields)}")

            for row_number, row in enumerate(reader, start=2):
                try:
                    point_id = int((row.get("id") or "").strip())
                    distance = float((row.get("distancia_geometrica_m") or "").strip())
                    latitude = float((row.get("latitud") or "").strip())
                    longitude = float((row.get("longitud") or "").strip())
                except (TypeError, ValueError) as error:
                    raise ValueError(f"Valores inválidos en la fila {row_number}: {error}") from error

                if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                    raise ValueError(f"Coordenadas fuera de rango en la fila {row_number}")
                if previous_id is not None and point_id <= previous_id:
                    raise ValueError(f"La columna id no es estrictamente creciente en fila {row_number}")
                if previous_distance is not None and distance <= previous_distance:
                    raise ValueError(
                        f"distancia_geometrica_m no es estrictamente creciente en fila {row_number}"
                    )

                coordinates.append((longitude, latitude))
                distances.append(distance)
                reference = (row.get("referencia") or "").strip()
                if reference:
                    references.add(reference)
                previous_id = point_id
                previous_distance = distance

        if len(coordinates) < 2:
            raise ValueError("El CSV debe contener al menos dos puntos")
        return cls(
            coordinates=tuple(coordinates),
            distances_m=tuple(distances),
            source_path=path,
            source_sha256=digest,
            source_references=tuple(sorted(references)),
        )

    @property
    def length_m(self) -> float:
        return self.distances_m[-1] - self.distances_m[0]

    def to_geojson(self) -> dict[str, Any]:
        return {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "id": CORRIDOR_ID,
                    "properties": {
                        "corridor_id": CORRIDOR_ID,
                        "source": "user_supplied_icv_10m_mesh",
                        "source_file": self.source_path.name,
                        "source_sha256": self.source_sha256,
                        "sample_count": len(self.coordinates),
                        "geometric_length_m": self.length_m,
                        "distance_reference": "; ".join(self.source_references) or SOURCE_NOTE,
                        "operational_track_match": False,
                    },
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [list(coordinate) for coordinate in self.coordinates],
                    },
                }
            ],
        }

    def nearest_sample_distance_m(self, latitude: float, longitude: float) -> float:
        """Approximate distance to the 10 m sample points in a local projection."""
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Coordenadas fuera de rango")
        mean_latitude = math.radians(sum(lat for _, lat in self.coordinates) / len(self.coordinates))
        x_scale = METERS_PER_DEGREE * math.cos(mean_latitude)
        y_scale = METERS_PER_DEGREE
        return min(
            math.hypot((longitude - point_lon) * x_scale, (latitude - point_lat) * y_scale)
            for point_lon, point_lat in self.coordinates
        )

    def enrich(
        self, observations: list[dict[str, Any]], *, proximity_radius_m: float = 250
    ) -> dict[str, Any]:
        if proximity_radius_m <= 0:
            raise ValueError("proximity_radius_m debe ser mayor que cero")
        statuses: Counter[str] = Counter()
        near_service_classes: Counter[str] = Counter()
        distances: list[float] = []
        for observation in observations:
            latitude = observation.get("latitude")
            longitude = observation.get("longitude")
            observation["corridor_id"] = CORRIDOR_ID
            observation["corridor_distance_reference"] = "ICV geometry sample; not Adif PK"
            if latitude is None or longitude is None:
                observation["corridor_distance_m"] = None
                observation["corridor_proximity"] = "unknown"
                statuses["unknown"] += 1
                continue

            distance = self.nearest_sample_distance_m(latitude, longitude)
            status = "within_buffer" if distance <= proximity_radius_m else "outside_buffer"
            observation["corridor_distance_m"] = round(distance, 1)
            observation["corridor_proximity"] = status
            observation["corridor_proximity_radius_m"] = proximity_radius_m
            distances.append(distance)
            statuses[status] += 1
            if status == "within_buffer":
                near_service_classes[observation.get("service_class") or "unknown"] += 1

        return {
            "corridor_id": CORRIDOR_ID,
            "source_file": self.source_path.name,
            "source_sha256": self.source_sha256,
            "sample_count": len(self.coordinates),
            "geometric_length_m": self.length_m,
            "proximity_radius_m": proximity_radius_m,
            "proximity_counts": dict(sorted(statuses.items())),
            "within_buffer_service_class_counts": dict(sorted(near_service_classes.items())),
            "nearest_distance_m": min(distances) if distances else None,
            "farther_distance_m": max(distances) if distances else None,
            "interpretation": "proximity to sampled geometry; does not confirm route or physical track",
        }


def extract_geojson_context(
    geojson_path: Path,
    corridor: ValencianCorridor,
    *,
    buffer_m: float = 2_000,
) -> dict[str, Any]:
    """Select nearby line features by buffered corridor bounding box for map context."""
    if buffer_m < 0:
        raise ValueError("buffer_m no puede ser negativo")
    source = json.loads(geojson_path.read_text(encoding="utf-8"))
    if source.get("type") != "FeatureCollection" or not isinstance(source.get("features"), list):
        raise ValueError("El GeoJSON debe ser una FeatureCollection")

    longitudes = [point[0] for point in corridor.coordinates]
    latitudes = [point[1] for point in corridor.coordinates]
    mid_latitude = math.radians((min(latitudes) + max(latitudes)) / 2)
    lat_buffer = buffer_m / METERS_PER_DEGREE
    lon_buffer = buffer_m / (METERS_PER_DEGREE * max(math.cos(mid_latitude), 0.01))
    west, east = min(longitudes) - lon_buffer, max(longitudes) + lon_buffer
    south, north = min(latitudes) - lat_buffer, max(latitudes) + lat_buffer

    selected: list[dict[str, Any]] = []
    for feature in source["features"]:
        geometry = feature.get("geometry") or {}
        if geometry.get("type") not in {"LineString", "MultiLineString"}:
            continue
        lines = [geometry.get("coordinates", [])]
        if geometry.get("type") == "MultiLineString":
            lines = geometry.get("coordinates", [])
        points = [point for line in lines for point in line if len(point) >= 2]
        if not points:
            continue
        xs = [point[0] for point in points]
        ys = [point[1] for point in points]
        if max(xs) < west or min(xs) > east or max(ys) < south or min(ys) > north:
            continue
        selected.append(feature)

    return {
        "type": "FeatureCollection",
        "name": "valencian_corridor_context",
        "metadata": {
            "source_file": geojson_path.name,
            "source_sha256": hashlib.sha256(geojson_path.read_bytes()).hexdigest(),
            "selection": "feature bounding box intersects buffered corridor bounding box",
            "buffer_m": buffer_m,
            "selected_feature_count": len(selected),
            "source_feature_count": len(source["features"]),
            "source_provenance": "user-provided GeoJSON export; not verified as operational Adif data",
        },
        "features": selected,
    }
