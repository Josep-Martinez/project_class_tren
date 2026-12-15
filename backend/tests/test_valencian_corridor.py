import json
import tempfile
import unittest
from pathlib import Path

from backend.app.ingestion.track_network.valencian_corridor import (
    ValencianCorridor,
    extract_geojson_context,
)


class ValencianCorridorTests(unittest.TestCase):
    def write_corridor(self, path: Path) -> None:
        path.write_text(
            "id;distancia_geometrica_m;latitud;longitud;referencia\n"
            '0;0;39.0;-1.0;"ICV geometry; not operational Adif PK"\n'
            '1;10;39.0;-0.9999;"ICV geometry; not operational Adif PK"\n'
            '2;20;39.0;-0.9998;"ICV geometry; not operational Adif PK"\n',
            encoding="utf-8",
        )

    def test_reads_semicolon_csv_and_measures_proximity_without_claiming_track_match(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "corridor.csv"
            self.write_corridor(path)
            corridor = ValencianCorridor.from_csv(path)

            observations = [
                {"latitude": 39.0, "longitude": -1.0},
                {"latitude": 40.0, "longitude": 0.0},
                {"latitude": None, "longitude": None},
            ]
            summary = corridor.enrich(observations, proximity_radius_m=250)

            self.assertEqual(len(corridor.coordinates), 3)
            self.assertAlmostEqual(corridor.length_m, 20)
            self.assertEqual(observations[0]["corridor_proximity"], "within_buffer")
            self.assertEqual(observations[1]["corridor_proximity"], "outside_buffer")
            self.assertEqual(observations[2]["corridor_proximity"], "unknown")
            self.assertFalse(corridor.to_geojson()["features"][0]["properties"]["operational_track_match"])
            self.assertEqual(summary["proximity_counts"], {"outside_buffer": 1, "unknown": 1, "within_buffer": 1})

    def test_extracts_only_geojson_lines_in_buffered_corridor_bbox(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            csv_path = root / "corridor.csv"
            self.write_corridor(csv_path)
            corridor = ValencianCorridor.from_csv(csv_path)
            geojson_path = root / "export.geojson"
            geojson_path.write_text(
                json.dumps(
                    {
                        "type": "FeatureCollection",
                        "features": [
                            {
                                "type": "Feature",
                                "id": "way/1",
                                "properties": {"railway": "rail"},
                                "geometry": {
                                    "type": "LineString",
                                    "coordinates": [[-1.0, 39.0], [-0.999, 39.0]],
                                },
                            },
                            {
                                "type": "Feature",
                                "id": "way/2",
                                "properties": {"railway": "rail"},
                                "geometry": {
                                    "type": "LineString",
                                    "coordinates": [[2.0, 42.0], [2.1, 42.1]],
                                },
                            },
                        ],
                    }
                ),
                encoding="utf-8",
            )

            context = extract_geojson_context(geojson_path, corridor)

            self.assertEqual(context["metadata"]["source_feature_count"], 2)
            self.assertEqual(context["metadata"]["selected_feature_count"], 1)
            self.assertEqual(context["features"][0]["id"], "way/1")


if __name__ == "__main__":
    unittest.main()
