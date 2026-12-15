"""Render a standalone map for one Valencia corridor capture."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
from typing import Any


def _latest(pattern: str) -> Path:
    matches = sorted(Path().glob(pattern), key=lambda path: path.stat().st_mtime)
    if not matches:
        raise FileNotFoundError(f"No se encontraron archivos para: {pattern}")
    return matches[-1]


def _safe_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def build_map_model(
    normalized_path: Path,
    corridor_path: Path,
    context_geojson_path: Path | None = None,
) -> dict[str, Any]:
    normalized = json.loads(normalized_path.read_text(encoding="utf-8"))
    corridor = json.loads(corridor_path.read_text(encoding="utf-8"))
    features = corridor.get("features") or []
    if not features or features[0].get("geometry", {}).get("type") != "LineString":
        raise ValueError("La capa del corredor debe contener un LineString")

    observations = normalized.get("observations") or []
    nearby: list[dict[str, Any]] = []
    valid: list[dict[str, Any]] = []
    for observation in observations:
        latitude = observation.get("latitude")
        longitude = observation.get("longitude")
        distance = observation.get("corridor_distance_m")
        if latitude is None or longitude is None or distance is None:
            continue
        item = {
            "latitude": latitude,
            "longitude": longitude,
            "trip_id": observation.get("trip_id"),
            "vehicle_id": observation.get("vehicle_id"),
            "service_class": observation.get("service_class", "unknown"),
            "route_short_name": observation.get("gtfs_route_short_name"),
            "status": observation.get("status"),
            "distance_m": distance,
            "corridor_proximity": observation.get("corridor_proximity"),
        }
        valid.append(item)
        if observation.get("corridor_proximity") == "within_buffer":
            nearby.append(item)

    nearest = min(valid, key=lambda item: item["distance_m"]) if valid else None
    freshness = normalized.get("inspection", {})
    context_geojson = None
    if context_geojson_path:
        context_source = json.loads(context_geojson_path.read_text(encoding="utf-8"))
        context_geojson = {
            "type": "FeatureCollection",
            "features": context_source.get("features") or [],
        }
    return {
        "corridor": features[0],
        "observations_total": len(observations),
        "nearby_count": len(nearby),
        "buffer_m": (normalized.get("inspection", {}).get("corridor_resolution") or {}).get(
            "proximity_radius_m", 250
        ),
        "nearest": nearest,
        "trains": nearby,
        "context_geojson": context_geojson,
        "feed_timestamp_utc": freshness.get("feed_timestamp_utc"),
        "received_at_utc": freshness.get("received_at_utc"),
        "feed_age_seconds": freshness.get("feed_age_seconds"),
        "freshness": freshness.get("freshness", "unknown"),
        "http_last_modified_utc": freshness.get("http_last_modified_utc"),
        "http_last_modified_age_seconds": freshness.get("http_last_modified_age_seconds"),
        "timestamp_consistency": freshness.get("timestamp_consistency", "not_comparable"),
    }


def render_html(model: dict[str, Any]) -> str:
    train_markers = []
    for train in model["trains"]:
        train_markers.append(
            {
                "lat": train["latitude"],
                "lon": train["longitude"],
                "tripId": train.get("trip_id"),
                "vehicleId": train.get("vehicle_id"),
                "serviceClass": train.get("service_class") or "unknown",
                "route": train.get("route_short_name"),
                "status": train.get("status"),
                "distanceM": train.get("distance_m"),
                "withinBuffer": train.get("corridor_proximity") == "within_buffer",
            }
        )

    line_feature = model["corridor"]
    line_coords = line_feature["geometry"]["coordinates"]
    properties = line_feature.get("properties") or {}
    buffer_m = model["buffer_m"]
    nearest = model.get("nearest")
    nearest_text = (
        f"El tren más cercano está a {nearest['distance_m'] / 1000:.1f} km y no se muestra."
        if nearest and not model["nearby_count"]
        else f"{model['nearby_count']} observación(es) dentro de {buffer_m} m de la malla."
    )

    timestamp_warning = model["timestamp_consistency"] != "consistent"
    warning_html = ""
    if timestamp_warning:
        warning_html = (
            '<div class="warning"><strong>Frescura incierta.</strong> '
            f"El timestamp GTFS tiene {model['feed_age_seconds'] or 0:.0f} s de antigüedad; "
            f"Last-Modified tiene {model['http_last_modified_age_seconds'] or 0:.0f} s. "
            "Las posiciones podrían no representar el momento actual.</div>"
        )

    status_text = (
        f"{model['nearby_count']} observación(es) dentro de {buffer_m} m de la malla. "
        if model["nearby_count"]
        else "No hay observaciones dentro del búfer de la malla. "
    ) + nearest_text

    payload = {
        "line": line_coords,
        "trains": train_markers,
        "bufferM": buffer_m,
        "feedTimestamp": model["feed_timestamp_utc"],
        "receivedAt": model["received_at_utc"],
        "geometryLengthM": properties.get("geometric_length_m"),
        "geometrySource": properties.get("source"),
        "distanceReference": properties.get("distance_reference"),
        "sampleCount": properties.get("sample_count"),
        "contextGeoJSON": model.get("context_geojson"),
    }
    data_json = _safe_json(payload)
    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Trenes del corredor valenciano · vista España</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
  <style>
    :root {{ color-scheme: light; font-family: Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; }}
    body {{ margin: 0; background: #f3f5f7; color: #17212b; }}
    header {{ padding: 18px 22px 14px; background: #fff; border-bottom: 1px solid #dfe5eb; }}
    h1 {{ margin: 0 0 5px; font-size: 20px; }}
    .subtitle {{ color: #5a6672; font-size: 13px; }}
    .summary {{ display: flex; gap: 18px; flex-wrap: wrap; margin-top: 12px; font-size: 14px; }}
    .summary strong {{ color: #102a43; }}
    .warning {{ margin-top: 12px; padding: 10px 12px; border-left: 4px solid #b45309; background: #fff4e5; color: #7c3e00; font-size: 13px; }}
    #map {{ height: calc(100vh - 180px); min-height: 460px; }}
    footer {{ padding: 10px 22px; color: #54616d; font-size: 12px; background: #fff; border-top: 1px solid #dfe5eb; }}
    .legend {{ background: white; padding: 10px 12px; border-radius: 6px; box-shadow: 0 1px 5px #0002; line-height: 1.65; }}
    .dot {{ display: inline-block; width: 10px; height: 10px; border-radius: 50%; margin-right: 7px; }}
    .line {{ color: #1769aa; font-weight: bold; }}
    .leaflet-popup-content {{ line-height: 1.5; }}
  </style>
</head>
<body>
  <header>
    <h1>Trenes en el corredor valenciano · vista de España</h1>
    <div class="subtitle">Proximidad a la geometría suministrada · no representa ocupación confirmada de vía</div>
    <div class="summary"><span id="result"></span><span><strong>Última descarga:</strong> {html.escape(str(model['received_at_utc']))}</span><span><strong>Timestamp GTFS:</strong> {html.escape(str(model['feed_timestamp_utc']))}</span></div>
    {warning_html}
  </header>
  <div id="map"></div>
  <footer>La malla declara distancia geométrica ICV y no PK operativo Adif. Un tren cerca de la línea puede circular por otra vía; un tren fuera del búfer no se muestra como presente en este corredor.</footer>
  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const data = {data_json};
    const map = L.map('map', {{ scrollWheelZoom: true }});
    L.tileLayer('https://a.tile.openstreetmap.fr/osmfr/{{z}}/{{x}}/{{y}}.png', {{
      maxZoom: 19,
      attribution: '&copy; OpenStreetMap contributors'
    }}).addTo(map);
    const lineLatLngs = data.line.map(([lon, lat]) => [lat, lon]);
    const corridor = L.polyline(lineLatLngs, {{ color: '#1769aa', weight: 5, opacity: 0.9 }}).addTo(map);
    L.polyline(lineLatLngs, {{ color: '#ffffff', weight: 1, opacity: 0.8, dashArray: '3 8' }}).addTo(map);
    const esc = (value) => String(value ?? '—').replace(/[&<>"']/g, ch => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[ch]));
    const contextLayer = data.contextGeoJSON ? L.geoJSON(data.contextGeoJSON, {{
      style: {{ color: '#667788', weight: 2, opacity: 0.65 }},
      onEachFeature: (feature, layer) => {{
        const p = feature.properties || {{}};
        layer.bindPopup(`<strong>Geometría contextual (fuente no verificada)</strong><br>ID: ${{esc(feature.id || p['@id'])}}<br>Referencia: ${{esc(p.ref)}}<br>Operador: ${{esc(p.operator)}}<br>Ancho: ${{esc(p.gauge)}}`);
      }}
    }}) : null;
    for (const train of data.trains) {{
      const color = train.withinBuffer ? '#075985' : '#c2410c';
      const marker = L.circleMarker([train.lat, train.lon], {{
        radius: 8, color, weight: 2, fillColor: color, fillOpacity: 0.9
      }}).addTo(map);
      const label = train.withinBuffer ? 'Dentro del búfer; no confirma vía física' : 'Fuera del búfer; no está en la línea';
      marker.bindPopup(`<strong>${{esc(train.serviceClass)}} · ${{esc(train.route)}}</strong><br>Tren: ${{esc(train.vehicleId)}}<br>Viaje: ${{esc(train.tripId)}}<br>Estado fuente: ${{esc(train.status)}}<br>Distancia a la malla: ${{(train.distanceM / 1000).toFixed(2)}} km<br>${{label}}`);
    }}
    document.getElementById('result').innerHTML = `<strong>${{esc({json.dumps(status_text, ensure_ascii=False)})}}</strong>`;
    const legend = L.control({{position: 'topright'}});
    legend.onAdd = function() {{
      const div = L.DomUtil.create('div', 'legend');
      div.innerHTML = '<div><span class="dot" style="background:#1769aa"></span>Malla ICV</div>' +
        (data.trains.length ? `<div><span class="dot" style="background:${{data.trains[0].withinBuffer ? '#075985' : '#c2410c'}}"></span>${{data.trains[0].withinBuffer ? 'Observación cercana' : 'Tren más cercano, fuera del búfer'}}</div>` : '<div>Sin observaciones de tren</div>');
      return div;
    }};
    legend.addTo(map);
    const overlays = {{}};
    if (contextLayer) overlays['GeoJSON contextual · fuente no verificada'] = contextLayer;
    L.control.layers(null, overlays, {{collapsed: false}}).addTo(map);
    const viewControl = L.control({{position: 'topright'}});
    viewControl.onAdd = function() {{
      const div = L.DomUtil.create('div', 'legend');
      div.innerHTML = '<button type="button" id="view-spain">Vista España</button> ' +
        '<button type="button" id="view-corridor">Zoom línea valenciana</button>';
      L.DomEvent.disableClickPropagation(div);
      return div;
    }};
    viewControl.addTo(map);
    document.getElementById('view-spain').addEventListener('click', () => map.fitBounds([[27.5, -18.5], [44.5, 5.5]]));
    document.getElementById('view-corridor').addEventListener('click', () => map.fitBounds(corridor.getBounds().pad(0.08)));
    map.fitBounds([[27.5, -18.5], [44.5, 5.5]]);
  </script>
</body>
</html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--normalized", type=Path)
    parser.add_argument("--corridor-geojson", type=Path)
    parser.add_argument("--context-geojson", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/processed/maps/valencia-trains.html"))
    args = parser.parse_args()

    normalized_path = args.normalized or _latest("data/processed/trains/*.normalized.json")
    corridor_path = args.corridor_geojson or _latest(
        "data/processed/tracks/valencian_centerline_*.geojson"
    )
    context_path = args.context_geojson
    if context_path is None:
        try:
            context_path = _latest("data/processed/tracks/valencian_context_*.geojson")
        except FileNotFoundError:
            context_path = None
    model = build_map_model(normalized_path, corridor_path, context_path)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(render_html(model), encoding="utf-8")
    print(
        json.dumps(
            {
                "map": str(args.output),
                "observations": model["observations_total"],
                "within_buffer": model["nearby_count"],
                "nearest_distance_m": (model.get("nearest") or {}).get("distance_m"),
                "freshness": model["freshness"],
                "timestamp_consistency": model["timestamp_consistency"],
                "context_features": len((model.get("context_geojson") or {}).get("features", [])),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
