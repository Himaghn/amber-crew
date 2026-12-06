"""Generate data/sample/lead_time_history.csv.

Synthetic data with a fixed seed. Lead time assumptions are ours, not market data.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(42)
AS_OF = date(2026, 11, 30)  # only orders delivered by this date are in the history

# category: (typical weeks in early 2023, weeks added per year, ratings with extra weeks)
CATEGORIES = {
    "switchgear_lv": (36, 2.5, {"2000A": 0, "3000A": 2, "4000A": 4}),
    "transformer_pad": (52, 4.0, {"1500kVA": 0, "2500kVA": 6}),
    "generator_diesel": (40, 2.0, {"1500kW": 0, "2000kW": 4}),
    "ups": (24, 1.5, {"500kVA": 0, "1000kVA": 3}),
    "chiller": (30, 1.5, {"500TR": 0, "1000TR": 4}),
    "busway": (18, 1.0, {"3000A": 0, "4000A": 2}),
}
SUPPLIERS = {"SUP-01": 1.0, "SUP-02": 1.15, "SUP-03": 0.95}  # SUP-02 is slower on average

rows, rid = [], 1
for cat, (base, per_year, ratings) in CATEGORIES.items():
    for _ in range(60):
        order = date(2023, 1, 2) + timedelta(days=random.randint(0, 1400))
        rating = random.choice(list(ratings))
        supplier = random.choice(list(SUPPLIERS))
        years = (order - date(2023, 1, 1)).days / 365
        typical = (base + per_year * years + ratings[rating]) * SUPPLIERS[supplier]
        weeks = max(4, random.gauss(typical, typical * 0.12))
        delivered = order + timedelta(days=round(weeks * 7))
        if delivered > AS_OF:
            continue  # still on order, so not part of the history
        rows.append({"record_id": f"H{rid:04d}", "category": cat, "rating": rating, "vendor": supplier,
                     "order_date": order.isoformat(), "delivery_date": delivered.isoformat(),
                     "source": "synthetic, scripts/make_lead_time_history.py"})
        rid += 1

out = Path(__file__).resolve().parent.parent / "data" / "sample" / "lead_time_history.csv"
with open(out, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print(f"Wrote {len(rows)} records to {out}")
