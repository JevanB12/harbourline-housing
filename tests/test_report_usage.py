import contextlib
import io
import sys
import unittest
from unittest.mock import patch

from scripts import report_usage
from usage_tracking import UsageRecord


class UsageReportTests(unittest.TestCase):
    def test_projects_four_week_costs_for_both_adviser_scenarios(self) -> None:
        record = UsageRecord(
            timestamp_utc="2026-12-01T12:00:00+00:00",
            source="app",
            model="provider/model",
            latency_s=0.9,
            prompt_tokens=8000,
            completion_tokens=30,
            reported_cost_credits=0.0001,
        )
        output = io.StringIO()

        with (
            patch.object(report_usage, "load_usage_records", return_value=[record]),
            patch.object(sys, "argv", ["report_usage.py", "--gbp-per-credit", "0.79"]),
            contextlib.redirect_stdout(output),
        ):
            report_usage.main()

        report = output.getvalue()
        self.assertIn("pilot: 3,200 requests, 0.32000000 credits", report)
        self.assertIn("25-adviser scale: 10,000 requests, 1.00000000 credits", report)
        self.assertIn("£0.25", report)
        self.assertIn("£0.79", report)


if __name__ == "__main__":
    unittest.main()
