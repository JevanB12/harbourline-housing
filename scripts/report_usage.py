"""Report current-month OpenRouter usage and four-week cost projections.

Run from the repo root:
    python scripts/report_usage.py
    python scripts/report_usage.py --gbp-per-credit 0.79
"""

from __future__ import annotations

import argparse
import math
import statistics
import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from usage_tracking import UsageRecord, load_usage_records

QUERIES_PER_ADVISER_PER_DAY = 20
WORKING_DAYS_IN_FOUR_WEEKS = 20
PILOT_ADVISERS = 8
SCALED_ADVISERS = 25
MONTHLY_CAP_GBP = Decimal("50")


def _next_month(start: datetime) -> datetime:
    if start.month == 12:
        return start.replace(year=start.year + 1, month=1)
    return start.replace(month=start.month + 1)


def _percentile_95(values: list[float]) -> float | None:
    if not values:
        return None
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def _cost_total(records: list[UsageRecord]) -> Decimal:
    return sum(
        (
            Decimal(str(record.reported_cost_credits))
            for record in records
            if record.reported_cost_credits is not None
        ),
        start=Decimal("0"),
    )


def _format_credits(value: Decimal | float) -> str:
    return f"{value:.8f} credits"


def _print_source_totals(records: list[UsageRecord]) -> None:
    sources = sorted({record.source for record in records})
    print("Successful requests by source:")
    for source in sources:
        source_records = [record for record in records if record.source == source]
        priced = sum(
            record.reported_cost_credits is not None for record in source_records
        )
        total = _cost_total(source_records)
        print(
            f"  {source}: {len(source_records)} requests, "
            f"{priced} with reported cost, {_format_credits(total)}"
        )


def _print_projections(
    app_records: list[UsageRecord],
    gbp_per_credit: Decimal | None,
) -> None:
    costs = [
        record.reported_cost_credits
        for record in app_records
        if record.reported_cost_credits is not None
    ]
    if not costs:
        print(
            "\nNo priced app requests recorded this month; "
            "cannot estimate the adviser scenarios yet."
        )
        return

    average_cost = Decimal(str(statistics.mean(costs)))
    p95_value = _percentile_95(costs)
    p95_cost = Decimal(str(p95_value)) if p95_value is not None else None
    request_counts = {
        PILOT_ADVISERS: (
            PILOT_ADVISERS
            * QUERIES_PER_ADVISER_PER_DAY
            * WORKING_DAYS_IN_FOUR_WEEKS
        ),
        SCALED_ADVISERS: (
            SCALED_ADVISERS
            * QUERIES_PER_ADVISER_PER_DAY
            * WORKING_DAYS_IN_FOUR_WEEKS
        ),
    }

    print(
        f"\nFour-week forecast based on {len(costs)} priced app requests "
        f"(average {_format_credits(average_cost)} per request):"
    )
    for advisers, requests in request_counts.items():
        forecast = average_cost * requests
        label = "pilot" if advisers == PILOT_ADVISERS else "25-adviser scale"
        print(f"  {label}: {requests:,} requests, {_format_credits(forecast)}")
        if gbp_per_credit is not None:
            forecast_gbp = forecast * gbp_per_credit
            comparison = "under" if forecast_gbp < MONTHLY_CAP_GBP else "at or above"
            print(
                f"    £{forecast_gbp:.2f} at the supplied conversion; "
                f"{comparison} the £{MONTHLY_CAP_GBP:.0f} cap"
            )

    if p95_cost is not None and len(costs) > 1:
        print(
            "  High-cost scenario (p95 request cost applied to every request; "
            "a stress estimate, not the expected cost):"
        )
        for advisers, requests in request_counts.items():
            stress_cost = p95_cost * requests
            label = "pilot" if advisers == PILOT_ADVISERS else "25-adviser scale"
            print(f"    {label}: {_format_credits(stress_cost)}")
            if gbp_per_credit is not None:
                print(f"      £{stress_cost * gbp_per_credit:.2f}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gbp-per-credit",
        type=Decimal,
        default=None,
        help=(
            "GBP value of one OpenRouter-reported credit, taken from your "
            "actual billing conversion. Without this, reports stay in credits."
        ),
    )
    args = parser.parse_args()
    if args.gbp_per_credit is not None and args.gbp_per_credit <= 0:
        parser.error("--gbp-per-credit must be greater than zero.")

    now = datetime.now(timezone.utc)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    records = load_usage_records(month_start, _next_month(month_start))
    print(f"Usage report for {month_start:%Y-%m} (UTC)")

    if not records:
        print("No successful API usage records this month.")
        print("Make app or evaluation requests, then run this report again.")
        return

    priced_count = sum(
        record.reported_cost_credits is not None for record in records
    )
    print(
        f"Successful requests: {len(records)}; "
        f"requests with reported cost: {priced_count}"
    )
    print(f"Known month-to-date cost: {_format_credits(_cost_total(records))}")
    print(
        f"Prompt tokens: {sum(record.prompt_tokens or 0 for record in records):,}; "
        f"completion tokens: "
        f"{sum(record.completion_tokens or 0 for record in records):,}"
    )
    _print_source_totals(records)
    if args.gbp_per_credit is None:
        print(
            "\nGBP comparison not calculated. Supply --gbp-per-credit using "
            "your account's actual billing conversion; do not assume credits equal GBP."
        )
    else:
        print(f"\nGBP conversion supplied: £{args.gbp_per_credit} per credit")

    app_records = [record for record in records if record.source == "app"]
    _print_projections(app_records, args.gbp_per_credit)
    print(
        "\nForecasts are estimates, not a hard spending limit. Set the actual "
        "provider-side key/account limit separately."
    )


if __name__ == "__main__":
    main()
