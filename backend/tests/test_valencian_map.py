import json
import tempfile
import unittest
from pathlib import Path

from backend.app.ingestion.train_feed.render_valencian_map import (
    build_map_model,
    render_html,
)


class ValencianMapTests(unittest.TestCase):
    def test_map_marks_nearest_train_outside_buffer_and_shows_data_warning(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            normalized_path = root / "normalized.json"
            normalized_path.write_text(
                json.dumps(
                    {
                        "inspection": {
                            "corridor_resolution": {"proximity_radius_m": 250},
                            "feed_timestamp_utc": "2026-12-15T16:00:00Z",
                            "received_at_utc": "2026-12-15T17:00:00Z",
                            "feed_age_seconds": 3600,
                            "freshness": "stale",
                            "http_last_modified_utc": "2026-12-15T16:59:50Z",
                            "http_last_modified_age_seconds": 10,
                            "timestamp_consistency": "header_stale_http_recent",
                        },
                        "observations": [
                            {
                                "latitude": 39.5,
                                "longitude": -0.5,
                                "trip_id": "trip-1",
                                "vehicle_id": "vehicle-1",
                                "service_class": "AV",
                                "gtfs_route_short_name": "AVE",
                                "status": "IN_TRANSIT_TO",
                                "corridor_distance_m": 7500,
                                "corridor_proximity": "outside_buffer",
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )
            corridor_path = root / "corridor.geojson"
            corridor_path.write_text(
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "properties": {"geometric_length_m": 1000},
                                "geometry": {
                                    "type": "LineString",
                                    "coordinates": [[-1.0, 39.0], [-0.9, 39.1]],
                                },
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            model = build_map_model(normalized_path, corridor_path)
            html = render_html(model)

            self.assertEqual(model["nearby_count"], 0)
            self.assertEqual(model["trains"], [])
            self.assertEqual(model["nearest"]["corridor_proximity"], "outside_buffer")
            self.assertIn("Frescura incierta", html)
            self.assertNotIn("vehicle-1", html)
            self.assertIn("a 7.5 km y no se muestra", html)
            self.assertIn("Vista España", html)
            self.assertIn("Zoom línea valenciana", html)
            self.assertIn("no representa ocupación confirmada de vía", html)
            self.assertIn("https://a.tile.openstreetmap.fr/osmfr/", html)
            self.assertLess(html.index("const esc ="), html.index("const contextLayer ="))


if __name__ == "__main__":
    unittest.main()
