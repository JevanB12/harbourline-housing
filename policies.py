"""Loads the Harbourline policy pack from the configured policy directory."""

from __future__ import annotations

from pathlib import Path

from config import POLICY_DIR


def list_policy_files(policy_dir: Path = POLICY_DIR) -> list[Path]:
    return sorted(policy_dir.glob("*.md"))


def load_policy_pack(policy_dir: Path = POLICY_DIR) -> str:
    """Return all six policies as one string, each marked with its file name.

    Each policy's sections are numbered with its document ID (for example,
    "REP 4.2"), which the assistant can use when citing its sources.
    """
    parts = []
    for path in list_policy_files(policy_dir):
        parts.append(f"=== POLICY FILE: {path.name} ===\n{path.read_text(encoding='utf-8').strip()}")
    if not parts:
        raise FileNotFoundError(f"No policy files found in {policy_dir}")
    return "\n\n".join(parts)


if __name__ == "__main__":
    pack = load_policy_pack()
    print(f"{len(list_policy_files())} policies, {len(pack):,} characters, about {len(pack) // 4:,} tokens")
