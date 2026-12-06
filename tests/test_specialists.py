import copy
import json

import fake_llm
from specialists import assess_delivery_risk, check_compliance, level_bids, predict_lead_time
from specialists.common import find_quote, load_doc

ENVELOPE_KEYS = {"agent", "schema_version", "result", "sources", "confidence",
                 "needs_human_review", "review_reasons", "run"}


def bid_files(data):
    return sorted((data / "bids").glob("*.txt"))


def test_find_quote_exact_and_made_up(data):
    pages = load_doc(data / "bids" / "vendor_b.txt")
    hit = find_quote("freight, rigging and OFFLOADING by others", pages)
    assert hit["doc"] == "vendor_b.txt" and hit["line"] > 1
    assert find_quote("Freight included to site at no charge", pages) is None


def test_bid_leveling_finds_cheapest_after_leveling(fake_model, data):
    out = level_bids(data / "scope.json", bid_files(data))
    assert ENVELOPE_KEYS <= out.keys()
    totals = {b["vendor"]: b["leveled_total"] for b in out["result"]["bids"]}
    assert totals["Kestrel Power Systems"] == 605000 + 7800
    assert totals["Harbor Line Electric"] == 574500 + 14000 + 19500 + 8100 + 16500
    assert totals["Ridgeback Switchgear Co."] == 596000 + 14000 + 19500 + 8400 + 4000
    assert out["result"]["recommendation"]["award_to"] == "Kestrel Power Systems"
    assert all("line" in s for s in out["sources"])


def test_bid_leveling_catches_made_up_quote(fake_model, data, monkeypatch):
    bad = copy.deepcopy(fake_llm.BIDS)
    bad["vendor_b.txt"]["items"][2] = {"scope_id": "SG-03", "status": "included", "price": None,
                                       "quote": "Freight to site is included at no charge"}
    monkeypatch.setattr(fake_llm, "BIDS", bad)
    out = level_bids(data / "scope.json", bid_files(data))
    assert out["needs_human_review"]
    assert any("SG-03" in r for r in out["review_reasons"])
    harbor = next(b for b in out["result"]["bids"] if b["vendor"] == "Harbor Line Electric")
    assert harbor["scope_coverage"]["SG-03"] == "not_mentioned"  # not trusted, so still priced as a gap


def test_compliance_marks_each_requirement(fake_model, data):
    out = check_compliance(data / "spec" / "26_23_00_lv_switchgear.txt", data / "submittals" / "vendor_a.txt")
    status = {i["clause"]: i["status"] for i in out["result"]["items"]}
    assert status["1.6.A"] == "deviates"     # 18 months < 24, decided by code
    assert status["2.1.B"] == "complies"
    assert status["2.3.B"] == "missing"
    assert status["2.5.A"] == "deviates"
    assert out["result"]["verdict"] == "revise and resubmit"
    json.dumps(out)  # must be plain JSON


def test_lead_time_gives_a_range(data):
    out = predict_lead_time("switchgear_lv", str(data / "lead_time_history.csv"), "4000A", "2026-12-07")
    w = out["result"]["weeks"]
    assert w["p10"] < w["p50"] < w["p90"]
    assert out["result"]["expected_delivery"]["p50"] > "2027"
    assert out["run"]["llm_calls"] == 0


def test_lead_time_hands_off_when_no_data(data):
    out = predict_lead_time("cooling_tower", str(data / "lead_time_history.csv"))
    assert out["needs_human_review"] and out["result"]["weeks"] is None


def test_delivery_risk_ranks_transformer_first(data):
    out = assess_delivery_risk(str(data / "schedule.csv"), str(data / "purchase_orders.csv"),
                               str(data / "lead_time_history.csv"), today="2026-12-05")
    items = out["result"]["items"]
    assert items[0]["equipment_tag"] == "TX-1" and items[0]["risk"] == "critical"
    assert items[0]["project_delay_days"] == 45
    assert "PO-2190" not in [i["po_number"] for i in items]  # delivered orders are skipped
    swgr = next(i for i in items if i["equipment_tag"] == "SWGR-1")
    assert "predicted" in swgr["basis"]
