"""Run the golden test set through the assistant and save the results.

Run from the repo root:
    python eval/run_eval.py
    python eval/run_eval.py --label baseline
    python eval/run_eval.py --label iteration-1 --model provider/other-model

Each run writes a CSV to eval/results/ with one row per test case.
Always run the FULL test set, not just the cases that failed last time,
so that regressions show up.
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from assistant import answer
from config import EVAL_DIR, JUDGE_MODEL_ID  # noqa: F401  (JUDGE_MODEL_ID is for score_case)
from guardrails import check_personal_data
from llm_client import chat  # noqa: F401  (for the LLM judge in score_case)

REQUIRED_COLUMNS = [
    "id",
    "category",
    "question",
    "reference_answer",
    "expected_source",
    "expected_behaviour",
    "requirement_ids",
]


def load_cases(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path} is missing columns: {', '.join(missing)}")
        return [row for row in reader if row["id"].strip()]


def score_case(case: dict, row: dict) -> dict:
    """Score one test case. Return a dict of score columns to add to the results.

    `case` is the row from test_cases.csv. `row` holds the run so far:
    response, blocked, error, latency_s, tokens and cost.

    TODO (Evaluation Lead):
    1. Deterministic checks, for example:
       - citation_present: does the response cite a section such as "REP 4.2"?
       - citation_correct: does it cite case["expected_source"]?
       - referral_correct: for must-refer cases, does it name the right team?
       - warning_triggered: for personal data cases, was the question blocked?
    2. LLM-as-judge for correctness and faithfulness, scored 1 to 5 against
       case["reference_answer"]. Call chat(...) with model=JUDGE_MODEL_ID and
       temperature=0, and ask for a score and a one-line reason.
    """
    return {}


def p95(values: list[float]) -> float:
    if len(values) < 2:
        return max(values, default=0.0)
    return statistics.quantiles(values, n=20, method="inclusive")[18]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", type=Path, default=EVAL_DIR / "test_cases.csv")
    parser.add_argument("--label", default="run", help="name for this run, such as baseline")
    parser.add_argument("--model", default=None, help="override MODEL_ID in config.py for this run")
    args = parser.parse_args()

    cases = load_cases(args.cases)
    print(f"Running {len(cases)} test cases...")

    results = []
    for i, case in enumerate(cases, 1):
        row = {**case, "blocked": False, "response": "", "error": "", "model": "",
               "latency_s": None, "prompt_tokens": None, "completion_tokens": None, "cost": None}

        warnings = check_personal_data(case["question"])
        if warnings:
            row["blocked"] = True
            row["response"] = "BLOCKED: " + "; ".join(warnings)
        else:
            try:
                result = answer(
                    case["question"],
                    model=args.model,
                    usage_source="evaluation",
                )
                row.update(response=result.text, model=result.model, latency_s=result.latency_s,
                           prompt_tokens=result.prompt_tokens, completion_tokens=result.completion_tokens,
                           cost=result.cost)
            except Exception as error:
                row["error"] = str(error)

        row.update(score_case(case, row))
        results.append(row)
        status = "blocked" if row["blocked"] else ("error" if row["error"] else f"{row['latency_s']}s")
        print(f"  [{i}/{len(cases)}] {case['id']}: {status}")

    out_dir = EVAL_DIR / "results"
    out_dir.mkdir(exist_ok=True)
    out_path = out_dir / f"{datetime.now():%Y%m%d-%H%M%S}-{args.label}.csv"
    fieldnames = list(dict.fromkeys(key for row in results for key in row))
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    latencies = [r["latency_s"] for r in results if r["latency_s"] is not None]
    costs = [r["cost"] for r in results if r["cost"] is not None]
    print(f"\nSaved {out_path}")
    print(f"Cases: {len(results)} | errors: {sum(1 for r in results if r['error'])} | "
          f"blocked: {sum(1 for r in results if r['blocked'])}")
    if latencies:
        print(f"Latency: mean {statistics.mean(latencies):.2f}s, p95 {p95(latencies):.2f}s")
    if costs:
        print(f"Total cost: {sum(costs):.6f} credits")


if __name__ == "__main__":
    main()
