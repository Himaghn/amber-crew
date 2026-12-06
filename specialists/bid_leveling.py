"""Bid leveling.

Gap pricing order: vendor adder, median of other bidders, scope allowance, else unpriced.
"""

import json
import time
from pathlib import Path
from statistics import median

from .common import ask_json, doc_text, envelope, find_quote, load_doc, new_usage

CLOSE_CALL_PCT = 3.0

SYSTEM = """You read construction bids for a procurement team.
Rules:
- Report only what the bid text says. Never guess.
- Every fact needs a quote copied exactly from the bid (a short phrase is fine).
- For each scope item pick one status:
  included = covered by the base price
  optional = offered for an extra charge (give the price if the bid states it)
  excluded = the bid says it is not provided or is by others
  not_mentioned = the bid does not talk about it
- List every condition that changes cost or risk: exclusions, price escalation,
  price validity, payment terms, schedule terms.
Reply with JSON only."""

FORMAT = """{
  "vendor": "name as written in the bid",
  "vendor_quote": "exact text",
  "base_price": 0,
  "price_quote": "exact text where the base price appears",
  "items": [{"scope_id": "", "status": "included|optional|excluded|not_mentioned", "price": null, "quote": ""}],
  "conditions": [{"type": "exclusion|escalation|validity|payment|schedule|other", "summary": "", "quote": ""}]
}"""


def _read_bid(scope, path, usage):
    pages = load_doc(path)
    scope_lines = "\n".join(f"{s['id']}: {s['description']}" for s in scope["items"])
    user = f"Scope items:\n{scope_lines}\n\nBid:\n{doc_text(pages)}\n\nReturn JSON in this format:\n{FORMAT}"
    data = ask_json(SYSTEM, user, usage)
    return pages, data


def level_bids(scope_path, bid_paths):
    """Level vendor bids against one scope and recommend an award."""
    started = time.time()
    usage = new_usage()
    scope = json.loads(Path(scope_path).read_text(encoding="utf-8"))
    scope_ids = [s["id"] for s in scope["items"]]
    allowance = {s["id"]: s.get("allowance") for s in scope["items"]}

    sources, review = [], []
    bids = []

    # read bids, verify quotes
    for path in bid_paths:
        pages, data = _read_bid(scope, path, usage)
        bid = {"file": Path(path).name, "vendor": data.get("vendor"), "base_price": data.get("base_price"),
               "items": {}, "conditions": [], "unverified": 0}

        price_src = find_quote(data.get("price_quote"), pages)
        if price_src is None or not isinstance(bid["base_price"], (int, float)):
            review.append(f"{bid['file']}: base price could not be confirmed in the document")
            bid["base_price"] = None
        else:
            sources.append(price_src)

        for item in data.get("items", []):
            sid = item.get("scope_id")
            if sid not in scope_ids:
                continue
            src = None
            if item.get("status") != "not_mentioned":
                src = find_quote(item.get("quote"), pages)
                if src is None:
                    bid["unverified"] += 1
                    review.append(f"{bid['vendor']}: quote for {sid} not found in the bid, treated as not mentioned")
                    item = {"scope_id": sid, "status": "not_mentioned", "price": None}
                else:
                    sources.append(src)
            bid["items"][sid] = {"status": item.get("status"), "price": item.get("price"), "source": src}

        for sid in scope_ids:
            bid["items"].setdefault(sid, {"status": "not_mentioned", "price": None, "source": None})

        for c in data.get("conditions", []):
            src = find_quote(c.get("quote"), pages)
            if src:
                sources.append(src)
                bid["conditions"].append({"type": c.get("type"), "summary": c.get("summary"), "source": src})
            else:
                bid["unverified"] += 1
        bids.append(bid)

    # peer adder prices
    market = {sid: [] for sid in scope_ids}
    for b in bids:
        for sid, it in b["items"].items():
            if it["status"] == "optional" and isinstance(it["price"], (int, float)):
                market[sid].append(it["price"])

    # level
    leveled = []
    for b in bids:
        adjustments, unpriced, plugs_from_allowance = [], [], 0
        for sid in scope_ids:
            it = b["items"][sid]
            if it["status"] == "included":
                continue
            if it["status"] == "optional" and isinstance(it["price"], (int, float)):
                amount, basis = it["price"], "vendor's own adder price"
            elif [p for p in market[sid] if p is not None]:
                amount, basis = median(market[sid]), "median of other bidders' prices"
            elif allowance.get(sid) is not None:
                amount, basis = allowance[sid], "estimator allowance from scope file"
                plugs_from_allowance += 1
            else:
                unpriced.append(sid)
                continue
            adjustments.append({"scope_id": sid, "status": it["status"], "amount": amount, "basis": basis})

        total = None if b["base_price"] is None else b["base_price"] + sum(a["amount"] for a in adjustments)
        if unpriced:
            review.append(f"{b['vendor']}: no way to price {', '.join(unpriced)}")
        conf = 0.95 - 0.15 * b["unverified"] - 0.05 * plugs_from_allowance - (0.3 if unpriced else 0)
        leveled.append({
            "vendor": b["vendor"], "file": b["file"], "base_price": b["base_price"],
            "adjustments": adjustments, "leveled_total": total, "unpriced_items": unpriced,
            "scope_coverage": {sid: b["items"][sid]["status"] for sid in scope_ids},
            "conditions": b["conditions"], "confidence": round(max(conf, 0.1), 2),
        })

    # rank
    ranked = sorted([l for l in leveled if l["leveled_total"] is not None], key=lambda l: l["leveled_total"])
    recommendation, confidence = None, 0.0
    if ranked:
        top = ranked[0]
        reasons = [f"Lowest leveled total: {top['leveled_total']:,.0f} (bid shows {top['base_price']:,.0f})"]
        lowest_headline = min(ranked, key=lambda l: l["base_price"])
        if lowest_headline is not top:
            gap = lowest_headline["leveled_total"] - lowest_headline["base_price"]
            reasons.append(f"{lowest_headline['vendor']} has the lowest headline price but adds "
                           f"{gap:,.0f} of missing scope once leveled")
        for l in ranked:
            risky = [c["summary"] for c in l["conditions"] if c["type"] == "escalation"]
            if risky:
                reasons.append(f"Price risk in {l['vendor']}'s bid: " + ", ".join(risky))
        confidence = top["confidence"]
        if len(ranked) > 1:
            gap_pct = 100 * (ranked[1]["leveled_total"] - top["leveled_total"]) / top["leveled_total"]
            reasons.append(f"Next best is {ranked[1]['vendor']}, {gap_pct:.1f}% higher")
            if gap_pct < CLOSE_CALL_PCT:
                confidence -= 0.2
                review.append(f"Close call: top two bids are within {CLOSE_CALL_PCT}%")
        recommendation = {"award_to": top["vendor"], "file": top["file"], "reasons": reasons}
    else:
        review.append("No bid could be leveled")

    result = {"package": scope.get("package"), "ranking": [l["vendor"] for l in ranked],
              "recommendation": recommendation, "bids": leveled}
    return envelope("bid_leveling", result, sources, confidence, review, usage, started)
