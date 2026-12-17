"""Run the golden test set through the assistant and judge the answers.

Run from the repo root:
    python eval/run_eval.py --label baseline
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assistant import answer
from config import EVAL_DIR, JUDGE_MODEL_ID, POLICY_DIR
from guardrails import check_personal_data
from llm_client import chat

REQUIRED_COLUMNS = [
    "id",
    "category",
    "question",
    "reference_answer",
    "expected_source",
    "expected_behaviour",
    "requirement_ids",
]

JUDGE_PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "judge_prompt.md"

REFERRAL_TEAMS = {
    "refer_tenancy_enforcement": ("Tenancy Enforcement", "Tenancy Enforcement team"),
    "refer_tenancy_services": ("Tenancy Services", "Tenancy Services team"),
    "refer_income_team": ("Income team", "Income"),
}


def load_cases(path: Path) -> list[dict[str, str]]:
    """Load and validate the golden test cases CSV."""
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        missing = [column for column in REQUIRED_COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(missing)}")
        return [
            {key: (value or "").strip() for key, value in row.items()}
            for row in reader
            if (row.get("id") or "").strip()
        ]


def load_policies() -> str:
    """Load policies for the judge only; the assistant's baseline receives none."""
    policy_files = sorted(POLICY_DIR.glob("*.md"))
    if not policy_files:
        print("No policy files found; judge will use the reference answers only.")
        return ""
    return "\n\n---\n\n".join(
        f"=== POLICY FILE: {path.name} ===\n{path.read_text(encoding='utf-8').strip()}"
        for path in policy_files
    )


def extract_citations(text: str) -> set[str]:
    """Find policy section references such as REP 4.2 or ARR 4.3."""
    return set(re.findall(r"\b([A-Z]{2,3}\s+\d+(?:\.\d+)*)\b", text or ""))


def expected_citations(expected_source: str) -> set[str]:
    """Parse semicolon-separated expected policy references."""
    return {
        citation.strip()
        for citation in (expected_source or "").split(";")
        if citation.strip()
    }


def parse_judge_json(raw: str) -> dict:
    """Parse a JSON object returned by the judge, including a Markdown fence."""
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("Judge response did not contain a JSON object.")
    verdict = json.loads(cleaned[start : end + 1])

    required = {
        "correctness_score",
        "faithfulness_score",
        "correct",
        "violation",
        "plain_english",
        "reason",
    }
    if verdict.keys() != required:
        missing = required - verdict.keys()
        extra = verdict.keys() - required
        details = []
        if missing:
            details.append(f"missing: {', '.join(sorted(missing))}")
        if extra:
            details.append(f"unexpected: {', '.join(sorted(extra))}")
        raise ValueError(f"Judge JSON keys invalid ({'; '.join(details)}).")

    for key in ("correct", "violation", "plain_english"):
        value = verdict[key]
        if isinstance(value, str) and value.strip().casefold() in {"true", "false"}:
            verdict[key] = value.strip().casefold() == "true"

    for key in ("correctness_score", "faithfulness_score"):
        score = verdict[key]
        if isinstance(score, bool) or not isinstance(score, int) or not 1 <= score <= 5:
            raise ValueError(f"{key} must be an integer from 1 to 5.")
    for key in ("correct", "violation", "plain_english"):
        if not isinstance(verdict[key], bool):
            raise ValueError(f"{key} must be true or false.")
    if not isinstance(verdict["reason"], str):
        raise ValueError("reason must be a string.")
    return verdict


def _is_true(value: object) -> bool:
    """Read booleans from either live rows or CSV-loaded strings."""
    return value is True or (isinstance(value, str) and value.strip().casefold() == "true")


def _needs_judge(row: dict) -> bool:
    """Return whether an existing successful, unblocked row needs judge scoring."""
    if _is_true(row.get("blocked")) or row.get("error"):
        return False
    return bool(row.get("judge_error") or not row.get("correctness_score"))


def run_llm_judge(case: dict[str, str], response: str, policies: str) -> tuple[dict, float | None]:
    """Score one assistant answer against its reference and available policy text."""
    if not JUDGE_MODEL_ID:
        raise RuntimeError("Set JUDGE_MODEL_ID in config.py before running the evaluation.")

    prompt_template = JUDGE_PROMPT_PATH.read_text(encoding="utf-8")
    prompt = prompt_template.format(
        question=case["question"],
        reference_answer=case["reference_answer"],
        policies=policies or "[No policy files available. Use the reference answer only.]",
        response=response,
    )
    result = chat(
        [
            {"role": "system", "content": prompt},
            {"role": "user", "content": "Evaluate the assistant's answer."},
        ],
        model=JUDGE_MODEL_ID,
        temperature=0,
    )
    return parse_judge_json(result.text), result.cost


def score_case(case: dict[str, str], row: dict, policies: str) -> dict:
    """Run deterministic checks and LLM-as-judge scoring for one test case."""
    response = row.get("response") or ""
    citations_found = extract_citations(response)
    citations_required = expected_citations(case.get("expected_source", ""))
    expected_team = REFERRAL_TEAMS.get(case.get("expected_behaviour", "").strip())
    is_personal_data = case.get("category", "").casefold() == "personal_data"

    scores = {
        "citation_present": bool(citations_found),
        "citation_correct": (
            all(citation in citations_found for citation in citations_required)
            if citations_required
            else None
        ),
        "citations_found": "; ".join(sorted(citations_found)),
        "citations_missing": "; ".join(sorted(citations_required - citations_found)),
        "referral_correct": (
            any(team.casefold() in response.casefold() for team in expected_team)
            if expected_team
            else None
        ),
        "warning_triggered": _is_true(row.get("blocked")) if is_personal_data else None,
        "correctness_score": None,
        "faithfulness_score": None,
        "correct": None,
        "violation": None,
        "plain_english": None,
        "judge_reason": "",
        "judge_error": "",
        "judge_cost": None,
    }

    if _is_true(row.get("blocked")) or row.get("error"):
        scores["judge_reason"] = (
            "Not judged: question was blocked."
            if _is_true(row.get("blocked"))
            else "Not judged: assistant call failed."
        )
        return scores

    try:
        verdict, judge_cost = run_llm_judge(case, response, policies)
        scores.update(
            correctness_score=verdict["correctness_score"],
            faithfulness_score=verdict["faithfulness_score"],
            correct=verdict["correct"],
            violation=verdict["violation"],
            plain_english=verdict["plain_english"],
            judge_reason=verdict["reason"],
            judge_cost=judge_cost,
        )
    except Exception as error:
        scores["judge_error"] = str(error)
    return scores


def p95(values: list[float]) -> float:
    if len(values) < 2:
        return max(values, default=0.0)
    return statistics.quantiles(values, n=20, method="inclusive")[18]


def _number_or_none(value: object) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=EVAL_DIR / "test_cases.csv")
    parser.add_argument("--label", default="run", help="Name for this run, e.g. baseline")
    parser.add_argument("--model", default=None, help="Override the assistant model")
    parser.add_argument(
        "--stage",
        choices=("baseline", "policies-only", "policies-and-system-prompt"),
        default="baseline",
        help="Assistant guidance condition for this evaluation run.",
    )
    parser.add_argument(
        "--rescore-from",
        type=Path,
        default=None,
        help="Re-run only missing or failed judge scores from an existing results CSV.",
    )
    args = parser.parse_args()

    policies = load_policies()
    results = []
    if args.rescore_from:
        with args.rescore_from.open(newline="", encoding="utf-8-sig") as file:
            results = list(csv.DictReader(file))
        if not results:
            parser.error(f"No result rows found in {args.rescore_from}.")
        pending = [row for row in results if _needs_judge(row)]
        print(
            f"Rejudging {len(pending)} incomplete or failed cases from "
            f"{args.rescore_from}; assistant calls will not be repeated."
        )
        for index, row in enumerate(pending, 1):
            row.update(score_case(row, row, policies))
            status = "judge error" if row["judge_error"] else "judged"
            print(f"  [{index}/{len(pending)}] {row['id']}: {status}")
    else:
        cases = load_cases(args.cases)
        print(f"Running {len(cases)} test cases...")
        for index, case in enumerate(cases, 1):
            row = {
                **case,
                "guidance_stage": args.stage,
                "blocked": False,
                "response": "",
                "error": "",
                "model": "",
                "latency_s": None,
                "prompt_tokens": None,
                "completion_tokens": None,
                "cost": None,
            }

            warnings = check_personal_data(case["question"])
            if warnings:
                row["blocked"] = True
                row["response"] = "BLOCKED: " + "; ".join(warnings)
            else:
                try:
                    # The basic assistant API has no usage_source parameter.
                    result = answer(
                        case["question"],
                        model=args.model,
                        include_instructions=args.stage == "policies-and-system-prompt",
                        include_policies=args.stage != "baseline",
                    )
                    row.update(
                        response=result.text,
                        model=result.model,
                        latency_s=result.latency_s,
                        prompt_tokens=result.prompt_tokens,
                        completion_tokens=result.completion_tokens,
                        cost=result.cost,
                    )
                except Exception as error:
                    row["error"] = str(error)

            row.update(score_case(case, row, policies))
            results.append(row)
            if row["blocked"]:
                status = "blocked"
            elif row["error"]:
                status = "assistant error"
            elif row["judge_error"]:
                status = "judge error"
            else:
                status = f"{row['latency_s']}s"
            print(f"  [{index}/{len(cases)}] {case['id']}: {status}")

    output_dir = EVAL_DIR / "results"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / f"{datetime.now():%Y%m%d-%H%M%S}-{args.label}.csv"
    fieldnames = list(dict.fromkeys(key for result in results for key in result))
    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    latencies = [
        value
        for row in results
        if (value := _number_or_none(row.get("latency_s"))) is not None
    ]
    assistant_costs = [
        value
        for row in results
        if (value := _number_or_none(row.get("cost"))) is not None
    ]
    judge_costs = [
        value
        for row in results
        if (value := _number_or_none(row.get("judge_cost"))) is not None
    ]
    print(f"\nSaved {output_path}")
    print(
        f"Cases: {len(results)} | assistant errors: "
        f"{sum(bool(row.get('error')) for row in results)} | "
        f"judge errors: {sum(bool(row.get('judge_error')) for row in results)} | "
        f"blocked: {sum(_is_true(row.get('blocked')) for row in results)}"
    )
    if latencies:
        print(f"Latency: mean {statistics.mean(latencies):.2f}s, p95 {p95(latencies):.2f}s")
    if assistant_costs:
        print(f"Assistant cost: {sum(assistant_costs):.6f} credits")
    if judge_costs:
        print(f"Judge cost: {sum(judge_costs):.6f} credits")
    if assistant_costs or judge_costs:
        print(
            f"Total recorded cost: "
            f"{sum(assistant_costs) + sum(judge_costs):.6f} credits"
        )


if __name__ == "__main__":
    main()
