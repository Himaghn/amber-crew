"""Command line entry point for each specialist.

    python cli.py bids --scope data/sample/scope.json --bids data/sample/bids/*.txt
    python cli.py compliance --spec data/sample/spec/26_23_00_lv_switchgear.txt --submittal data/sample/submittals/vendor_a.txt
    python cli.py leadtime --category switchgear_lv --rating 4000A --order-date 2026-12-07
    python cli.py risk --today 2026-12-05
"""

import argparse
import json

from specialists import assess_delivery_risk, check_compliance, level_bids, predict_lead_time

S = "data/sample/"
p = argparse.ArgumentParser(description="Amber Crew specialists")
sub = p.add_subparsers(dest="cmd", required=True)

b = sub.add_parser("bids", help="bid leveling")
b.add_argument("--scope", required=True)
b.add_argument("--bids", nargs="+", required=True)

c = sub.add_parser("compliance", help="spec and submittal compliance")
c.add_argument("--spec", required=True)
c.add_argument("--submittal", required=True)

l = sub.add_parser("leadtime", help="lead time prediction")
l.add_argument("--category", required=True)
l.add_argument("--history", default=S + "lead_time_history.csv")
l.add_argument("--rating")
l.add_argument("--order-date")

r = sub.add_parser("risk", help="schedule and delivery risk")
r.add_argument("--schedule", default=S + "schedule.csv")
r.add_argument("--pos", default=S + "purchase_orders.csv")
r.add_argument("--history", default=S + "lead_time_history.csv")
r.add_argument("--buffer-days", type=int, default=7)
r.add_argument("--today")

a = p.parse_args()
if a.cmd == "bids":
    out = level_bids(a.scope, a.bids)
elif a.cmd == "compliance":
    out = check_compliance(a.spec, a.submittal)
elif a.cmd == "leadtime":
    out = predict_lead_time(a.category, a.history, a.rating, a.order_date)
else:
    out = assess_delivery_risk(a.schedule, a.pos, a.history, a.buffer_days, a.today)
print(json.dumps(out, indent=2))
