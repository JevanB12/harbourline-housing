"""Checks that run before a question is sent to the model."""

from __future__ import annotations


def check_personal_data(text: str) -> list[str]:
    """Return a list of warnings if the text appears to contain tenant personal data.

    An empty list means nothing was found and the question can be sent.

    TODO (Build Lead): implement simple pattern checks, for example:
    - UK postcodes
    - tenancy references (the format is in ARR 3.4)
    - house numbers followed by a street name
    - phone numbers and email addresses
    Names are harder to detect reliably. Decide with your team what is good
    enough for the pilot and record the limitation in your change plan.
    """
    return []
