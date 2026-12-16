import unittest

from assistant import build_system_prompt
from policies import load_policy_pack


class BuildSystemPromptTests(unittest.TestCase):
    def test_includes_complete_policy_pack_after_instructions(self) -> None:
        prompt = build_system_prompt()
        policy_pack = load_policy_pack()

        self.assertIn("Use only the six Harbourline policies supplied below.", prompt)
        self.assertIn("Cite the exact policy code and section", prompt)
        self.assertTrue(prompt.endswith(f"## Harbourline policy pack\n\n{policy_pack}"))


if __name__ == "__main__":
    unittest.main()
