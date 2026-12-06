"""Run all four specialists on one package.

    python pipeline.py    # writes output/package_report.json
"""

import argparse
import json
from pathlib import Path

from specialists import assess_delivery_risk, check_compliance, level_bids, predict_lead_time

p = argparse.ArgumentParser()
p.add_argument("--data", default="data/sample")
p.add_argument("--category", default="switchgear_lv")
p.add_argument("--rating", default="4000A")
p.add_argument("--award-date", default="2026-12-07")
p.add_argument("--today", default="2026-12-05")
a = p.parse_args()
d = Path(a.data)


def line(title):
    print(f"\n{'-' * 70}\n{title}\n{'-' * 70}")


def review_note(r):
    if r["needs_human_review"]:
        print(f"  >> Needs a person: {', '.join(r['review_reasons']) or 'low confidence'}")
    print(f"  confidence {r['confidence']} | model {r['run']['model']} | "
          f"{r['run']['seconds']}s | ~${r['run']['est_cost_usd']}")


report = {}

# 1. bid leveling
line("1. BID LEVELING")
bids = level_bids(d / "scope.json", sorted((d / "bids").glob("*")))
report["bid_leveling"] = bids
for b in bids["result"]["bids"]:
    total = f"{b['leveled_total']:,.0f}" if b["leveled_total"] else "n/a"
    print(f"  {b['vendor']:<28} bid {b['base_price']:>10,.0f}   leveled {total:>10}")
rec = bids["result"]["recommendation"]
if rec:
    print(f"\n  Recommend: {rec['award_to']}")
    for reason in rec["reasons"]:
        print(f"   - {reason}")
review_note(bids)

# 2. compliance
line("2. SPEC COMPLIANCE (recommended vendor's submittal)")
spec = next((d / "spec").glob("*"))
submittal = d / "submittals" / rec["file"] if rec else None
if submittal and submittal.exists():
    comp = check_compliance(spec, submittal)
    report["spec_compliance"] = comp
    for it in comp["result"]["items"]:
        if it["status"] != "complies":
            src = it["submittal_source"]
            where = f"{src['doc']} line {src['line']}" if src else "not in submittal"
            print(f"  {it['status'].upper():<12} {it['clause']:<6} {it['parameter']}: "
                  f"needs {it['required']}, offered {it['offered'] or 'nothing'} ({where})")
    print(f"\n  Counts: {comp['result']['counts']}")
    print(f"  Verdict: {comp['result']['verdict']}")
    review_note(comp)
else:
    print("  No submittal on file for the recommended vendor yet, skipped")

# 3. lead time
line("3. LEAD TIME (this package)")
lt = predict_lead_time(a.category, str(d / "lead_time_history.csv"), a.rating, a.award_date)
report["lead_time"] = lt
w = lt["result"]["weeks"]
if w:
    e = lt["result"]["expected_delivery"]
    print(f"  {a.category} {a.rating}, ordered {a.award_date}, from {lt['result']['records_used']} past orders")
    print(f"  fast {w['p10']} wk ({e['p10']}) | typical {w['p50']} wk ({e['p50']}) | slow {w['p90']} wk ({e['p90']})")
    for drv in lt["result"]["drivers"]:
        print(f"   - {drv}")
review_note(lt)

# 4. delivery risk
line("4. DELIVERY RISK (all open orders on the project)")
risk = assess_delivery_risk(str(d / "schedule.csv"), str(d / "purchase_orders.csv"),
                            str(d / "lead_time_history.csv"), today=a.today)
report["delivery_risk"] = risk
for it in risk["result"]["items"]:
    print(f"  {it['risk'].upper():<9} {it['po_number']} {it['equipment_tag']:<7} need {it['need_on_site']}  "
          f"expected {it['expected_delivery']}  {'late' if it['days_late'] > 0 else 'early'} {abs(it['days_late']):>3}d  "
          f"project delay {it['project_delay_days']}d")
    for act in it["actions"][:1] + it["notes"]:
        print(f"            - {act}")
review_note(risk)

Path("output").mkdir(exist_ok=True)
Path("output/package_report.json").write_text(json.dumps(report, indent=2, default=str))
total_cost = sum(r["run"]["est_cost_usd"] for r in report.values())
total_time = sum(r["run"]["seconds"] for r in report.values())
line(f"Done. Full JSON with every source in output/package_report.json  (~${total_cost:.4f}, {total_time:.1f}s)")
