import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from usage_tracking import load_usage_records, record_api_usage


class UsageTrackingTests(unittest.TestCase):
    def test_records_usage_metadata_without_content_or_identity(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "usage.sqlite3"
            now = datetime.now(timezone.utc)

            record_api_usage(
                source="app",
                model="provider/model",
                latency_s=0.9,
                prompt_tokens=8000,
                completion_tokens=30,
                cost=0.00015,
                db_path=db_path,
            )
            records = load_usage_records(
                now - timedelta(minutes=1),
                now + timedelta(minutes=1),
                db_path,
            )

            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].source, "app")
            self.assertEqual(records[0].model, "provider/model")
            self.assertEqual(records[0].reported_cost_credits, 0.00015)

            connection = sqlite3.connect(db_path)
            try:
                columns = {
                    row[1] for row in connection.execute("PRAGMA table_info(api_usage)")
                }
            finally:
                connection.close()

            self.assertNotIn("question", columns)
            self.assertNotIn("answer", columns)
            self.assertNotIn("adviser_id", columns)

    def test_returns_no_records_when_database_does_not_exist(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            records = load_usage_records(
                datetime.now(timezone.utc) - timedelta(days=1),
                datetime.now(timezone.utc),
                Path(directory) / "missing.sqlite3",
            )

        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
