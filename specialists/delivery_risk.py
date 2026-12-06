"""Delivery risk for open purchase orders.

critical: delay exceeds float   high: late within float
medium: slow case late or vendor stale   low: on time
"""

import time
from datetime import timedelta
from pathlib import Path

from .common import cite, envelope, new_usage, parse_date, read_csv, to_date
from .lead_time import predict_lead_time

STALE_DAYS = 21
ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
ACTIONS = {
    "critical": ["Ask the vendor for a recovery schedule and an expedite quote",
                 "Look for an equivalent product with a shorter lead time",
                 "Check with the scheduler if the install can be resequenced"],
    "high": ["Ask the vendor to confirm the ship date in writing",
             "Tell the scheduler this item is eating float"],
    "medium": ["Get a fresh status update from the vendor"],
    "low": [],
}


def assess_delivery_risk(schedule_path, po_path, history_path=None, buffer_days=7, today=None):
    """Rank open purchase orders by how likely they are to hold up the project."""
    started = time.time()
    usage = new_usage(uses_llm=False)
    today = to_date(today)
    schedule = read_csv(schedule_path)
    pos = read_csv(po_path)
    sched_name, po_name = Path(schedule_path).name, Path(po_path).name

    items, sources, review = [], [], []
    for po in pos:
        if po.get("status", "").strip().lower() == "delivered":
            continue
        tag = po["equipment_tag"].strip()
        po_src = cite(po_name, row=po["_row"])
        acts = [a for a in schedule if a["equipment_tag"].strip() == tag]
        if not acts:
            review.append(f"{po['po_number']} ({tag}): no schedule activity uses this equipment")
            continue
        act = min(acts, key=lambda a: parse_date(a["start_date"]))
        act_src = cite(sched_name, row=act["_row"])
        sources += [po_src, act_src]

        need_by = parse_date(act["start_date"]) - timedelta(days=buffer_days)
        total_float = int(act.get("total_float_days") or 0)
        promised = parse_date(po.get("promised_delivery"))
        confirmed = po.get("vendor_confirmed", "").strip().lower() == "yes"
        notes, conf = [], 0.9

        slow_case = None
        if confirmed and promised:
            expected, basis = promised, "vendor confirmed date"
        else:
            pred = None
            if history_path and po.get("category") and po.get("order_date"):
                pred = predict_lead_time(po["category"], history_path, rating=po.get("rating") or None,
                                         order_date=po["order_date"])
            if pred and pred["result"].get("expected_delivery"):
                expected = parse_date(pred["result"]["expected_delivery"]["p50"])
                slow_case = parse_date(pred["result"]["expected_delivery"]["p90"])
                basis = f"predicted from {pred['result']['records_used']} past orders (vendor date not confirmed)"
                conf = pred["confidence"] * 0.9
                if promised:
                    notes.append(f"Vendor said {promised} but has not confirmed it")
            elif promised:
                expected, basis, conf = promised, "unconfirmed vendor date", 0.5
            else:
                review.append(f"{po['po_number']} ({tag}): no delivery date and no history to predict one")
                continue

        late_days = (expected - need_by).days
        delay = max(0, late_days - total_float)
        if delay > 0:
            level = "critical"
        elif late_days > 0:
            level = "high"
        elif slow_case and slow_case > need_by:
            level = "medium"
        else:
            level = "low"

        if slow_case and slow_case > need_by:
            notes.append(f"Slow case arrival {slow_case} is after the need date")

        last_update = parse_date(po.get("last_vendor_update"))
        if last_update and (today - last_update).days > STALE_DAYS:
            notes.append(f"No vendor update for {(today - last_update).days} days")
            conf -= 0.15
            if level == "low":
                level = "medium"

        items.append({
            "po_number": po["po_number"], "equipment_tag": tag, "description": po.get("description"),
            "vendor": po.get("vendor"), "activity": act["activity"], "need_on_site": str(need_by),
            "expected_delivery": str(expected), "basis": basis,
            "slow_case_delivery": str(slow_case) if slow_case else None,
            "days_late": late_days, "float_days": total_float, "project_delay_days": delay,
            "risk": level, "actions": ACTIONS[level], "notes": notes,
            "confidence": round(max(conf, 0.1), 2), "sources": [po_src, act_src],
        })

    items.sort(key=lambda x: (ORDER[x["risk"]], -x["project_delay_days"], -x["days_late"]))
    confidence = sum(i["confidence"] for i in items) / len(items) if items else 0.0
    result = {"as_of": str(today), "buffer_days": buffer_days,
              "summary": {lvl: sum(1 for i in items if i["risk"] == lvl) for lvl in ORDER},
              "items": items}
    return envelope("delivery_risk", result, sources, confidence, review, usage, started)
