"""Builds the prompt and asks the model a question.

The Streamlit app and the evaluation runner both call answer(), so the
system you evaluate is the same system advisers would use.
"""

from __future__ import annotations

from config import SYSTEM_PROMPT_PATH
from llm_client import ChatResult, chat
from policies import load_policy_pack  # noqa: F401  (you will need this in build_system_prompt)


def build_system_prompt(
    *,
    include_instructions: bool = True,
    include_policies: bool = False,
) -> str:
    """Build the system content from optional instructions and policy text."""
    sections = []
    if include_instructions:
        instructions = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8").strip()
        if instructions:
            sections.append(instructions)
    if include_policies:
        sections.append(f"## Harbourline policy pack\n\n{load_policy_pack()}")
    return "\n\n".join(sections)


def answer(
    question: str,
    history: list[dict] | None = None,
    model: str | None = None,
    *,
    include_instructions: bool = True,
    include_policies: bool = False,
) -> ChatResult:
    """Answer an adviser's question, with optional earlier turns of the conversation."""
    messages: list[dict] = []
    system_prompt = build_system_prompt(
        include_instructions=include_instructions,
        include_policies=include_policies,
    )
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(history or [])
    messages.append({"role": "user", "content": question})
    return chat(messages, model=model)
