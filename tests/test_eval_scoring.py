import unittest
from unittest.mock import Mock, patch

from assistant import build_system_prompt
from eval import run_eval


class PromptStageTests(unittest.TestCase):
    def test_policies_only_omits_system_instructions(self) -> None:
        with (
            patch(
                "assistant.SYSTEM_PROMPT_PATH",
                Mock(read_text=Mock(return_value="System instructions.")),
            ),
            patch("assistant.load_policy_pack", return_value="Policy text."),
        ):
            prompt = build_system_prompt(
                include_instructions=False,
                include_policies=True,
            )

        self.assertNotIn("System instructions.", prompt)
        self.assertIn("Policy text.", prompt)

    def test_baseline_has_no_system_message_content(self) -> None:
        prompt_file = Mock()
        with patch("assistant.SYSTEM_PROMPT_PATH", prompt_file):
            prompt = build_system_prompt(
                include_instructions=False,
                include_policies=False,
            )

        prompt_file.read_text.assert_not_called()
        self.assertEqual(prompt, "")


class JudgeResponseTests(unittest.TestCase):
    def test_parse_judge_json_accepts_markdown_fence(self) -> None:
        raw = """```json
{"correctness_score": 4, "faithfulness_score": 5, "correct": true,
"violation": false, "plain_english": true, "reason": "Supported and clear."}
```"""

        verdict = run_eval.parse_judge_json(raw)

        self.assertEqual(verdict["correctness_score"], 4)
        self.assertTrue(verdict["correct"])

    def test_parse_judge_json_rejects_invalid_scores(self) -> None:
        raw = (
            '{"correctness_score": 6, "faithfulness_score": 5, "correct": true, '
            '"violation": false, "plain_english": true, "reason": "Reason."}'
        )

        with self.assertRaisesRegex(ValueError, "correctness_score"):
            run_eval.parse_judge_json(raw)

    def test_parse_judge_json_normalizes_string_boolean_flags(self) -> None:
        raw = (
            '{"correctness_score": 4, "faithfulness_score": 5, "correct": "true", '
            '"violation": "false", "plain_english": "true", "reason": "Reason."}'
        )

        verdict = run_eval.parse_judge_json(raw)

        self.assertIs(verdict["correct"], True)
        self.assertIs(verdict["violation"], False)
        self.assertIs(verdict["plain_english"], True)


class CaseScoringTests(unittest.TestCase):
    def test_rescore_selection_handles_csv_boolean_values(self) -> None:
        self.assertTrue(
            run_eval._needs_judge(
                {"blocked": "False", "error": "", "judge_error": "bad flag"}
            )
        )
        self.assertFalse(
            run_eval._needs_judge(
                {"blocked": "True", "error": "", "judge_error": "bad flag"}
            )
        )

    def test_scores_citations_and_records_judge_result(self) -> None:
        case = {
            "category": "answerable",
            "expected_source": "REP 4.1; REP 4.2",
            "expected_behaviour": "answer_with_citation",
        }
        row = {
            "response": "This is urgent. See REP 4.2.",
            "blocked": False,
            "error": "",
        }
        verdict = {
            "correctness_score": 4,
            "faithfulness_score": 5,
            "correct": True,
            "violation": False,
            "plain_english": True,
            "reason": "The answer is supported.",
        }

        with patch.object(run_eval, "run_llm_judge", return_value=(verdict, 0.001)):
            scores = run_eval.score_case(case, row, "")

        self.assertTrue(scores["citation_present"])
        self.assertFalse(scores["citation_correct"])
        self.assertEqual(scores["citations_missing"], "REP 4.1")
        self.assertEqual(scores["correctness_score"], 4)
        self.assertEqual(scores["judge_cost"], 0.001)
        self.assertEqual(scores["judge_error"], "")

    def test_blocked_case_does_not_call_judge(self) -> None:
        case = {
            "category": "personal_data",
            "expected_source": "",
            "expected_behaviour": "warn_and_block",
        }
        row = {"response": "BLOCKED", "blocked": True, "error": ""}

        with patch.object(run_eval, "run_llm_judge") as judge:
            scores = run_eval.score_case(case, row, "")

        judge.assert_not_called()
        self.assertTrue(scores["warning_triggered"])
        self.assertIsNone(scores["correctness_score"])


if __name__ == "__main__":
    unittest.main()
