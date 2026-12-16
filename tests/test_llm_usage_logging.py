import sqlite3
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from llm_client import chat


class LLMUsageLoggingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.response = SimpleNamespace(
            model="provider/model",
            usage=SimpleNamespace(
                prompt_tokens=8000,
                completion_tokens=30,
                cost=0.00015,
            ),
            choices=[
                SimpleNamespace(message=SimpleNamespace(content="A policy answer."))
            ],
        )
        self.client = Mock()
        self.client.chat.completions.create.return_value = self.response

    def test_records_usage_metadata_without_message_content(self) -> None:
        messages = [{"role": "user", "content": "Do not persist this question."}]
        with (
            patch("llm_client.get_client", return_value=self.client),
            patch("llm_client.record_api_usage") as record_usage,
        ):
            result = chat(messages, model="provider/model", usage_source="app")

        self.assertEqual(result.text, "A policy answer.")
        record_usage.assert_called_once()
        self.assertEqual(
            record_usage.call_args.kwargs,
            {
                "source": "app",
                "model": "provider/model",
                "latency_s": result.latency_s,
                "prompt_tokens": 8000,
                "completion_tokens": 30,
                "cost": 0.00015,
            },
        )
        self.assertNotIn("messages", record_usage.call_args.kwargs)

    def test_reports_when_usage_could_not_be_saved_after_model_response(self) -> None:
        with (
            patch("llm_client.get_client", return_value=self.client),
            patch(
                "llm_client.record_api_usage",
                side_effect=sqlite3.OperationalError("database unavailable"),
            ),
        ):
            with self.assertRaisesRegex(RuntimeError, "may have completed and been charged"):
                chat([{"role": "user", "content": "A test question."}], model="provider/model")


if __name__ == "__main__":
    unittest.main()
