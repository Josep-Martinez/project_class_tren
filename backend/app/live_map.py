"""Serve the national rail map and refresh Renfe AV positions in the background."""

from __future__ import annotations

import argparse
import json
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .ingestion.track_network.ign_railwaylink import download_railwaylink, latest_railwaylink
from .ingestion.train_feed.gtfs_static import GTFSTripResolver, download_static_gtfs
from .ingestion.train_feed.renfe_gtfs_rt import fetch_and_capture


DEFAULT_GTFS_PATH = Path("data/raw/gtfs/renfe_av_ld_md_gtfs.zip")
MAP_HTML = Path(__file__).with_name("live_map.html")


class FeedState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.document: dict[str, Any] | None = None
        self.captured_monotonic: float | None = None
        self.fetch_error: str | None = None

    def update(self, document: dict[str, Any]) -> None:
        with self.lock:
            self.document = document
            self.captured_monotonic = time.monotonic()
            self.fetch_error = None

    def set_error(self, error: Exception) -> None:
        with self.lock:
            self.fetch_error = f"{type(error).__name__}: {error}"

    def snapshot(self) -> dict[str, Any]:
        with self.lock:
            document = self.document
            captured_monotonic = self.captured_monotonic
            fetch_error = self.fetch_error

        if document is None:
            return {
                "status": "unavailable",
                "fetch_error": fetch_error,
                "trains": [],
                "av_count": 0,
            }

        result = dict(document)
        source_age = result.get("feed_age_seconds")
        if isinstance(source_age, (int, float)) and captured_monotonic is not None:
            source_age = max(0, source_age + time.monotonic() - captured_monotonic)
        result["feed_age_seconds"] = source_age
        if source_age is None:
            result["freshness"] = "unknown"
        elif source_age > 60:
            result["freshness"] = "stale"
        else:
            result["freshness"] = "fresh"
        result["fetch_error"] = fetch_error
        result["status"] = "error" if fetch_error else result["freshness"]
        return result


def _capture_loop(
    state: FeedState,
    resolver: GTFSTripResolver,
    gtfs_path: Path,
    interval_seconds: float,
    stop: threading.Event,
) -> None:
    while not stop.is_set():
        started = time.monotonic()
        try:
            capture = fetch_and_capture(
                gtfs_resolver=resolver,
                gtfs_static_ref=str(gtfs_path),
            )
            normalized = json.loads(capture.normalized_path.read_text(encoding="utf-8"))
            inspection = normalized.get("inspection") or {}
            observations = normalized.get("observations") or []
            av_trains = [
                {
                    "vehicle_id": item.get("vehicle_id"),
                    "trip_id": item.get("trip_id"),
                    "route_short_name": item.get("gtfs_route_short_name"),
                    "latitude": item.get("latitude"),
                    "longitude": item.get("longitude"),
                    "status": item.get("status"),
                    "feed_timestamp_utc": item.get("feed_timestamp_utc"),
                    "received_at_utc": item.get("received_at_utc"),
                    "service_class_method": item.get("service_class_method"),
                }
                for item in observations
                if item.get("service_class") == "AV"
                and item.get("latitude") is not None
                and item.get("longitude") is not None
            ]
            state.update(
                {
                    "trains": av_trains,
                    "av_count": len(av_trains),
                    "entity_count": inspection.get("entity_count", len(observations)),
                    "service_class_counts": (
                        (inspection.get("gtfs_resolution") or {}).get("service_class_counts", {})
                    ),
                    "unknown_count": inspection.get("service_class_unknown_count", 0),
                    "feed_timestamp_utc": inspection.get("feed_timestamp_utc"),
                    "received_at_utc": inspection.get("received_at_utc"),
                    "feed_age_seconds": inspection.get("feed_age_seconds"),
                    "freshness": inspection.get("freshness", "unknown"),
                    "timestamp_consistency": inspection.get(
                        "timestamp_consistency", "not_comparable"
                    ),
                    "http_last_modified_utc": inspection.get("http_last_modified_utc"),
                    "http_last_modified_age_seconds": inspection.get(
                        "http_last_modified_age_seconds"
                    ),
                    "quality_flags": {
                        "duplicate_entity_ids": len(inspection.get("duplicate_entity_ids", [])),
                        "missing_coordinates": inspection.get("missing_coordinates_count", 0),
                        "invalid_coordinates": inspection.get("invalid_coordinates_count", 0),
                    },
                }
            )
            print(
                f"[{datetime.now(timezone.utc).isoformat()}] feed recibido: "
                f"{len(av_trains)} AV; frescura={inspection.get('freshness', 'unknown')}"
            )
        except Exception as error:  # Keep the last good capture visible with an error state.
            state.set_error(error)
            print(f"Error al actualizar feed Renfe: {error}")
        stop.wait(max(0.0, interval_seconds - (time.monotonic() - started)))


def _handler_for(network_path: Path, state: FeedState) -> type[BaseHTTPRequestHandler]:
    class LiveMapHandler(BaseHTTPRequestHandler):
        server_version = "ProjectClassTren/0.1"

        def _send(self, status: int, content_type: str, payload: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            if path == "/api/trains":
                payload = json.dumps(state.snapshot(), ensure_ascii=False).encode("utf-8")
                self._send(200, "application/json; charset=utf-8", payload)
                return
            if path == "/api/network":
                try:
                    payload = network_path.read_bytes()
                except OSError as error:
                    self._send(503, "text/plain; charset=utf-8", str(error).encode("utf-8"))
                    return
                self._send(200, "application/geo+json; charset=utf-8", payload)
                return
            if path in {"/", "/index.html"}:
                self._send(200, "text/html; charset=utf-8", MAP_HTML.read_bytes())
                return
            self._send(404, "text/plain; charset=utf-8", b"Not found")

        def log_message(self, format: str, *args: Any) -> None:
            print(f"HTTP {self.address_string()} - {format % args}")

    return LiveMapHandler


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Interfaz de escucha local")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--interval", type=float, default=15, help="Segundos entre capturas")
    parser.add_argument("--network-geojson", type=Path)
    parser.add_argument("--gtfs-zip", type=Path, default=DEFAULT_GTFS_PATH)
    args = parser.parse_args()

    network_path = args.network_geojson or latest_railwaylink()
    if network_path is None:
        print("Descargando la colección nacional IGN/IDEE RailwayLink...")
        network_path, metadata = download_railwaylink()
        print(
            f"Red descargada: {metadata['normalized_feature_count']:,} tramos "
            f"({metadata['source_payload_bytes'] / 1_000_000:.1f} MB originales)"
        )
    if not network_path.is_file():
        parser.error(f"No existe la capa ferroviaria: {network_path}")

    gtfs_path = args.gtfs_zip
    if not gtfs_path.is_file():
        print("Descargando GTFS estático de Renfe para clasificar los viajes AV...")
        gtfs_path = download_static_gtfs().path
    resolver = GTFSTripResolver.from_zip(gtfs_path)
    state = FeedState()
    stop = threading.Event()
    poller = threading.Thread(
        target=_capture_loop,
        args=(state, resolver, gtfs_path, max(5.0, args.interval), stop),
        daemon=True,
        name="renfe-av-feed-poller",
    )
    poller.start()

    server = ThreadingHTTPServer(
        (args.host, args.port), _handler_for(network_path, state)
    )
    print(f"Mapa nacional: http://{args.host}:{args.port}/")
    print(f"Red ferroviaria: {network_path}")
    print(f"Captura AV cada {max(5.0, args.interval):g} s; Ctrl+C para cerrar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Cerrando el mapa...")
    finally:
        stop.set()
        server.server_close()
        poller.join(timeout=3)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
