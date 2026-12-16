"""Builds the prompt and asks the model a question.

The Streamlit app and the evaluation runner both call answer(), so the
system you evaluate is the same system advisers would use.
"""

from __future__ import annotations

from config import SYSTEM_PROMPT_PATH
from llm_client import ChatResult, chat
from policies import load_policy_pack  # noqa: F401  (you will need this in build_system_prompt)


def build_system_prompt() -> str:
    """Return the system prompt sent with every question.

    At the moment this returns prompts/system_prompt.md, which starts empty.

    TODO (Build sprint 1):
    - Write the system prompt in prompts/system_prompt.md, based on your
      requirements (scope, tone, citations, referrals, what to refuse).
    - Add the policy pack to the prompt here. load_policy_pack() returns all
      six policies as one string.
    """
    return SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()


def answer(question: str, history: list[dict] | None = None, model: str | None = None) -> ChatResult:
    """Answer an adviser's question, with optional earlier turns of the conversation."""
    messages: list[dict] = []
    system_prompt = build_system_prompt()
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history or [])
    messages.append({"role": "user", "content": question})
    return chat(messages, model=model)
