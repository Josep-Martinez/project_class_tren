import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from backend.app.ingestion.train_feed.gtfs_static import GTFSTripResolver
from backend.app.ingestion.train_feed.renfe_gtfs_rt import capture_payload


class GTFSTripResolverTests(unittest.TestCase):
    def make_gtfs(self, path: Path) -> None:
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr(
                "routes.txt",
                "route_id,route_short_name,route_type\n"
                "r_ave,AVE,2\n"
                "r_regional,Regional,2\n"
                "r_intercity,Intercity,2\n"
                "r_unknown,NewProduct,2\n",
            )
            archive.writestr(
                "trips.txt",
                "route_id,service_id,trip_id\n"
                "r_ave,s1,t_ave\n"
                "r_regional,s1,t_regional\n"
                "r_intercity,s1,t_intercity\n"
                "r_unknown,s1,t_unknown\n"
                "r_ave,s1,t_duplicate\n"
                "r_regional,s1,t_duplicate\n",
            )

    def test_exact_route_labels_classify_and_unknown_labels_stay_unknown(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            gtfs_path = Path(temp_dir) / "fixture.zip"
            self.make_gtfs(gtfs_path)
            resolver = GTFSTripResolver.from_zip(gtfs_path)

            self.assertEqual(resolver.resolve("t_ave")["service_class"], "AV")
            self.assertEqual(resolver.resolve("t_intercity")["service_class"], "LD")
            self.assertEqual(resolver.resolve("t_regional")["service_class"], "MD")
            self.assertEqual(resolver.resolve("t_unknown")["status"], "unknown")
            self.assertEqual(resolver.resolve("missing")["status"], "unmatched")
            self.assertEqual(resolver.resolve("t_duplicate")["status"], "ambiguous")

    def test_capture_enriches_observations_and_reports_resolution(self):
        payload = json.dumps(
            {
                "header": {"timestamp": "1797348581"},
                "entity": [
                    {
                        "id": "vp_1",
                        "vehicle": {
                            "trip": {"tripId": "t_ave"},
                            "position": {"latitude": 39.5, "longitude": -0.4},
                        },
                    },
                    {
                        "id": "vp_2",
                        "vehicle": {
                            "trip": {"tripId": "missing"},
                            "position": {"latitude": 39.5, "longitude": -0.4},
                        },
                    },
                ],
            }
        ).encode()

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            gtfs_path = root / "fixture.zip"
            self.make_gtfs(gtfs_path)
            result = capture_payload(
                payload,
                output_dir=root / "raw",
                processed_dir=root / "processed",
                gtfs_resolver=GTFSTripResolver.from_zip(gtfs_path),
                gtfs_static_ref="fixture.zip",
            )
            normalized = json.loads(result.normalized_path.read_text())

            self.assertEqual(normalized["observations"][0]["service_class"], "AV")
            self.assertEqual(normalized["observations"][1]["service_class"], "unknown")
            self.assertEqual(
                result.inspection["gtfs_resolution"]["status_counts"],
                {"matched": 1, "unmatched": 1},
            )
            self.assertEqual(result.inspection["service_classified_count"], 1)
            self.assertEqual(result.inspection["service_class_unknown_count"], 1)


if __name__ == "__main__":
    unittest.main()
