"""Lead time ranges (P10/P50/P90) from past order history."""

import time
from pathlib import Path
from datetime import timedelta
from statistics import median, quantiles

from .common import cite, envelope, new_usage, parse_date, read_csv

MIN_RECORDS = 5


def _weeks(r):
    return (parse_date(r["delivery_date"]) - parse_date(r["order_date"])).days / 7


def predict_lead_time(category, history_path, rating=None, order_date=None):
    """Predict a delivery range for one piece of equipment from past orders."""
    started = time.time()
    usage = new_usage(uses_llm=False)
    review, notes = [], []

    rows = [r for r in read_csv(history_path)
            if r["category"].strip().lower() == category.strip().lower()
            and r.get("delivery_date") and r.get("order_date")]

    if rating:
        same = [r for r in rows if r.get("rating", "").strip().lower() == str(rating).strip().lower()]
        if len(same) >= MIN_RECORDS:
            rows = same
            notes.append(f"Used only past orders with rating {rating}")
        else:
            notes.append(f"Too few past orders with rating {rating}, used the whole category")

    # prefer the last 3 years
    if rows:
        latest = max(parse_date(r["order_date"]) for r in rows)
        recent = [r for r in rows if parse_date(r["order_date"]) >= latest - timedelta(days=3 * 365)]
        if len(recent) >= 8:
            rows = recent

    n = len(rows)
    sources = [cite(Path(history_path).name, row=r["_row"]) for r in rows]

    if n < MIN_RECORDS:
        review.append(f"Only {n} past orders for '{category}', not enough to predict")
        result = {"category": category, "rating": rating, "records_used": n, "weeks": None}
        return envelope("lead_time", result, sources, 0.2, review, usage, started)

    weeks = sorted(_weeks(r) for r in rows)
    deciles = quantiles(weeks, n=10, method="inclusive")
    p10, p50, p90 = round(deciles[0], 1), round(median(weeks), 1), round(deciles[8], 1)

    drivers = []
    by_vendor = {}
    for r in rows:
        by_vendor.setdefault(r["vendor"], []).append(_weeks(r))
    vendor_medians = {v: round(median(w), 1) for v, w in by_vendor.items() if len(w) >= 3}
    if len(vendor_medians) > 1:
        slow = max(vendor_medians, key=vendor_medians.get)
        fast = min(vendor_medians, key=vendor_medians.get)
        drivers.append(f"Supplier matters: {fast} typically {vendor_medians[fast]} weeks, "
                       f"{slow} typically {vendor_medians[slow]} weeks")
    latest = max(parse_date(r["order_date"]) for r in rows)
    last_year = [_weeks(r) for r in rows if parse_date(r["order_date"]) >= latest - timedelta(days=365)]
    earlier = [_weeks(r) for r in rows if parse_date(r["order_date"]) < latest - timedelta(days=365)]
    if len(last_year) >= 3 and len(earlier) >= 3:
        change = median(last_year) - median(earlier)
        if abs(change) >= 2:
            drivers.append(f"Trend: orders in the last 12 months took {abs(change):.1f} weeks "
                           f"{'longer' if change > 0 else 'shorter'} than before")
    if p90 / max(p10, 0.1) > 2:
        drivers.append("Wide spread between fast and slow cases, plan for the slow case")

    result = {"category": category, "rating": rating, "records_used": n,
              "weeks": {"p10": p10, "p50": p50, "p90": p90},
              "vendor_medians_weeks": vendor_medians, "drivers": drivers, "notes": notes}

    if order_date:
        start = parse_date(order_date)
        result["order_date"] = order_date
        result["expected_delivery"] = {k: str(start + timedelta(weeks=v)) for k, v in result["weeks"].items()}

    confidence = 0.9 if n >= 20 else 0.75 if n >= 10 else 0.55
    return envelope("lead_time", result, sources, confidence, review, usage, started)
