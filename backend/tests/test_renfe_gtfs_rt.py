import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from backend.app.ingestion.train_feed.renfe_gtfs_rt import (
    capture_payload,
    parse_vehicle_positions,
)


class ParseVehiclePositionsTests(unittest.TestCase):
    def test_normalizes_optional_fields_and_keeps_service_unknown(self):
        payload = {
            "header": {"gtfsRealtimeVersion": "2.0", "timestamp": "1797348581"},
            "entity": [
                {
                    "id": "VP_123",
                    "vehicle": {
                        "trip": {"tripId": "1232026-12-15"},
                        "position": {"latitude": 40.4, "longitude": -3.7},
                        "currentStatus": "IN_TRANSIT_TO",
                        "vehicle": {"id": "123"},
                    },
                }
            ],
        }
        received_at = datetime(2026, 12, 15, 16, 0, tzinfo=timezone.utc)

        observations, inspection = parse_vehicle_positions(
            json.dumps(payload).encode(), received_at=received_at, raw_ref="raw.json"
        )

        self.assertEqual(len(observations), 1)
        observation = observations[0]
        self.assertEqual(observation["trip_id"], "1232026-12-15")
        self.assertEqual(observation["vehicle_id"], "123")
        self.assertEqual(observation["service_class"], "unknown")
        self.assertIsNone(observation["speed_mps"])
        self.assertIn("service_class_unresolved", observation["quality_flags"])
        self.assertEqual(inspection["entity_count"], 1)
        self.assertEqual(inspection["missing_trip_id_count"], 0)
        self.assertEqual(inspection["freshness"], "stale")
        self.assertIn("stale_feed", observation["quality_flags"])

    def test_flags_missing_and_invalid_coordinates_and_duplicate_ids(self):
        payload = {
            "header": {},
            "entity": [
                {"id": "duplicate", "vehicle": {"position": {}}},
                {
                    "id": "duplicate",
                    "vehicle": {
                        "position": {"latitude": 91, "longitude": 0},
                        "trip": {},
                    },
                },
            ],
        }

        observations, inspection = parse_vehicle_positions(json.dumps(payload).encode())

        self.assertEqual(inspection["duplicate_entity_ids"], ["duplicate"])
        self.assertEqual(inspection["missing_trip_id_count"], 2)
        self.assertEqual(inspection["missing_coordinates_count"], 1)
        self.assertEqual(inspection["invalid_coordinates_count"], 1)
        self.assertIn("missing_feed_timestamp", observations[0]["quality_flags"])
        self.assertIn("invalid_coordinate", observations[1]["quality_flags"])

    def test_rejects_non_feed_payload(self):
        with self.assertRaisesRegex(ValueError, "lista 'entity'"):
            parse_vehicle_positions(b'{"header": {}}')


class CapturePayloadTests(unittest.TestCase):
    def test_archives_original_and_writes_normalized_output(self):
        payload = json.dumps(
            {
                "header": {"timestamp": "1797348581"},
                "entity": [{"id": "VP_1", "vehicle": {"position": {"latitude": 1, "longitude": 2}}}],
            }
        ).encode()
        received_at = datetime(2026, 12, 15, 16, 0, tzinfo=timezone.utc)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            result = capture_payload(
                payload,
                output_dir=root / "raw",
                processed_dir=root / "processed",
                received_at=received_at,
                response_headers={"Last-Modified": "Tue, 15 Dec 2026 15:59:58 GMT"},
            )

            self.assertEqual(result.raw_path.read_bytes(), payload)
            self.assertTrue(result.metadata_path.exists())
            self.assertEqual(result.inspection["timestamp_consistency"], "header_stale_http_recent")
            self.assertEqual(result.inspection["http_last_modified_age_seconds"], 2.0)
            normalized = json.loads(result.normalized_path.read_text())
            self.assertEqual(
                Path(normalized["observations"][0]["raw_ref"]).resolve(),
                result.raw_path.resolve(),
            )

    def test_repeated_capture_never_overwrites_a_snapshot(self):
        payload = b'{"header": {"timestamp": "1797348581"}, "entity": []}'
        received_at = datetime(2026, 12, 15, 16, 0, tzinfo=timezone.utc)

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            first = capture_payload(
                payload,
                output_dir=root / "raw",
                processed_dir=root / "processed",
                received_at=received_at,
            )
            second = capture_payload(
                payload,
                output_dir=root / "raw",
                processed_dir=root / "processed",
                received_at=received_at,
            )

            self.assertNotEqual(first.raw_path, second.raw_path)
            self.assertNotEqual(first.normalized_path, second.normalized_path)
            self.assertEqual(first.raw_path.read_bytes(), payload)
            self.assertEqual(second.raw_path.read_bytes(), payload)


if __name__ == "__main__":
    unittest.main()
