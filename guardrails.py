
"""Checks that run before a question is sent to the model."""

from __future__ import annotations

import re


# UK postcode detection
POSTCODE_PATTERN = re.compile(
    r"\b(?:GIR\s?0AA|"
    r"(?:[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}))\b",
    re.IGNORECASE,
)

# Email address detection
EMAIL_PATTERN = re.compile(
    r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
    re.IGNORECASE,
)

# UK telephone number detection
PHONE_PATTERN = re.compile(
    r"(?<!\w)(?:"
    r"(?:\+44\s?|0044\s?|0)"
    r"(?:\d[\s().-]?){9,10}\d"
    r")(?!\w)"
)

# Date of birth detection
DOB_PATTERN = re.compile(
    r"\b(?:DOB|date of birth|born on)\s*[:=-]?\s*"
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    re.IGNORECASE,
)

# Tenancy or account reference detection
REFERENCE_PATTERN = re.compile(
    r"\b(?:tenancy|tenant|account|customer)\s*"
    r"(?:reference|ref(?:erence)?|number|no\.?|ID)\s*"
    r"[:#=-]?\s*[A-Z0-9][A-Z0-9/-]{2,}\b",
    re.IGNORECASE,
)

# UK National Insurance number detection
NI_PATTERN = re.compile(
    r"\b[A-CEGHJ-PR-TW-Z]{2}\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b",
    re.IGNORECASE,
)

# Residential address detection
ADDRESS_PATTERN = re.compile(
    r"\b\d{1,4}[A-Z]?\s+"
    r"(?:[A-Z][A-Za-z'-]*\s+){0,4}"
    r"(?:Street|St|Road|Rd|Avenue|Ave|"
    r"Lane|Ln|Drive|Dr|Close|Crescent|"
    r"Court|Place|Way|Terrace|Gardens)\b",
    re.IGNORECASE,
)

# Names associated with personal-data context
NAME_CONTEXT_PATTERN = re.compile(
    r"\b(?:tenant|resident|customer|applicant|"
    r"person's name|tenant name|name is|named)\s+"
    r"(?:is\s+)?"
    r"(?:(?:Mr|Mrs|Ms|Miss|Dr)\.?\s+)?"
    r"([A-Z][a-z'-]+(?:\s+[A-Z][a-z'-]+){1,3})\b",
)

# Names preceded by a recognised title
TITLED_NAME_PATTERN = re.compile(
    r"\b(?:Mr|Mrs|Ms|Miss|Dr)\.?\s+"
    r"[A-Z][a-z'-]+(?:\s+[A-Z][a-z'-]+){0,2}\b"
)

# Standalone names followed by contextual verbs
# Catches examples such as:
# "Jane Testperson says her tap is leaking."
STANDALONE_NAME_PATTERN = re.compile(
    r"\b([A-Z][a-z'-]+\s+[A-Z][a-z'-]+)"
    r"(?=\s+(?:says|has|is|needs|reported|called|"
    r"lives|owes|asked|reported)\b)",
)


def check_personal_data(text: str) -> list[str]:
    """
    Return warnings when text appears to contain tenant personal data.

    An empty list means no configured pattern was detected.
    Pattern-based detection cannot guarantee that text is safe.
    """

    if not isinstance(text, str):
        return [
            "Unable to check the question safely. Please re-enter it."
        ]

    warnings = []

    checks = [
        (EMAIL_PATTERN, "Possible email address detected."),
        (PHONE_PATTERN, "Possible UK telephone number detected."),
        (POSTCODE_PATTERN, "Possible UK postcode detected."),
        (DOB_PATTERN, "Possible date of birth detected."),
        (REFERENCE_PATTERN, "Possible tenancy or account reference detected."),
        (NI_PATTERN, "Possible National Insurance number detected."),
        (ADDRESS_PATTERN, "Possible residential address detected."),
        (NAME_CONTEXT_PATTERN, "Possible person's name detected."),
        (TITLED_NAME_PATTERN, "Possible person's name detected."),
        (STANDALONE_NAME_PATTERN, "Possible person's name detected."),
    ]

    for pattern, warning in checks:
        if pattern.search(text):
            if warning not in warnings:
                warnings.append(warning)

    return warnings
