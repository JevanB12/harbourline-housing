"""Builds the prompt and asks the model a question.

The Streamlit app and the evaluation runner both call answer(), so the
system you evaluate is the same system advisers would use.
"""

from __future__ import annotations

from config import SYSTEM_PROMPT_PATH
from llm_client import ChatResult, chat
from policies import load_policy_pack


def build_system_prompt() -> str:
    """Return the instructions and complete policy pack sent with every question."""
    instructions = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
    policy_pack = load_policy_pack()
    return f"{instructions}\n\n## Harbourline policy pack\n\n{policy_pack}"


def answer(
    question: str,
    history: list[dict] | None = None,
    model: str | None = None,
    usage_source: str = "app",
) -> ChatResult:
    """Answer an adviser's question, with optional earlier turns of the conversation."""
    messages: list[dict] = []
    system_prompt = build_system_prompt()
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history or [])
    messages.append({"role": "user", "content": question})
    return chat(messages, model=model, usage_source=usage_source)