"""Canned model responses for the sample files, used by the tests."""

import json

BIDS = {
    "vendor_a.txt": {
        "vendor": "Kestrel Power Systems", "vendor_quote": "KESTREL POWER SYSTEMS",
        "base_price": 605000, "price_quote": "Our lump sum price for the scope below is $605,000.",
        "items": [
            {"scope_id": "SG-01", "status": "included", "price": None, "quote": "One 480Y/277V switchgear lineup, 4000A main"},
            {"scope_id": "SG-02", "status": "included", "price": None, "quote": "Witnessed factory acceptance test at our plant"},
            {"scope_id": "SG-03", "status": "included", "price": None, "quote": "Freight to jobsite, delivered, with offloading by our crew"},
            {"scope_id": "SG-04", "status": "included", "price": None, "quote": "Startup and commissioning support, 5 days on site"},
            {"scope_id": "SG-05", "status": "optional", "price": 7800, "quote": "Recommended spare parts kit: add $7,800"},
            {"scope_id": "SG-06", "status": "included", "price": None, "quote": "Arc flash and coordination study by our engineering group"},
            {"scope_id": "SG-07", "status": "included", "price": None, "quote": "Owner training, 8 hours on site"}],
        "conditions": [
            {"type": "validity", "summary": "Firm for 60 days", "quote": "Prices are firm and valid for 60 days"},
            {"type": "schedule", "summary": "38 weeks after approved submittals", "quote": "Lead time: 38 weeks after receipt of approved submittals."}]},
    "vendor_b.txt": {
        "vendor": "Harbor Line Electric", "vendor_quote": "Harbor Line Electric",
        "base_price": 574500, "price_quote": "for the total net price of $574,500",
        "items": [
            {"scope_id": "SG-01", "status": "included", "price": None, "quote": "480Y/277V low voltage switchgear lineup with 4000A main breaker"},
            {"scope_id": "SG-02", "status": "optional", "price": None, "quote": "Witnessed factory testing is available at an additional cost."},
            {"scope_id": "SG-03", "status": "excluded", "price": None, "quote": "Freight, rigging and offloading by others."},
            {"scope_id": "SG-04", "status": "included", "price": None, "quote": "Startup and commissioning: five (5) days of field service engineer time."},
            {"scope_id": "SG-05", "status": "not_mentioned", "price": None, "quote": ""},
            {"scope_id": "SG-06", "status": "optional", "price": 16500, "quote": "Arc flash study: add $16,500."},
            {"scope_id": "SG-07", "status": "included", "price": None, "quote": "Owner training session, eight (8) hours."}],
        "conditions": [
            {"type": "exclusion", "summary": "Freight and offloading excluded", "quote": "Prices are FCA factory. Freight, rigging and offloading by others."},
            {"type": "escalation", "summary": "Copper and steel price adjustment at release", "quote": "Copper and steel prices are subject to adjustment at time of release to manufacturing"},
            {"type": "validity", "summary": "Valid 30 days", "quote": "This proposal is valid for 30 days."}]},
    "vendor_c.txt": {
        "vendor": "Ridgeback Switchgear Co.", "vendor_quote": "RIDGEBACK SWITCHGEAR CO.",
        "base_price": 596000, "price_quote": "Base bid: $596,000",
        "items": [
            {"scope_id": "SG-01", "status": "included", "price": None, "quote": "480Y/277V, 3 phase 4 wire switchgear lineup"},
            {"scope_id": "SG-02", "status": "optional", "price": 14000, "quote": "Witnessed factory acceptance test ............ add $14,000"},
            {"scope_id": "SG-03", "status": "optional", "price": 19500, "quote": "Freight to jobsite with offloading ........... add $19,500"},
            {"scope_id": "SG-04", "status": "included", "price": None, "quote": "Field startup and commissioning support, 5 days"},
            {"scope_id": "SG-05", "status": "optional", "price": 8400, "quote": "Spare parts kit (recommended list) ........... add $8,400"},
            {"scope_id": "SG-06", "status": "included", "price": None, "quote": "Arc flash hazard analysis and protective device coordination study"},
            {"scope_id": "SG-07", "status": "not_mentioned", "price": None, "quote": ""}],
        "conditions": [{"type": "validity", "summary": "Valid 45 days", "quote": "Quote valid 45 days."}]},
}

SPEC = {"requirements": [
    {"req_id": "R1", "clause": "1.6.A", "parameter": "Warranty period", "kind": "min", "value": 24, "unit": "months", "quote": "not less than 24 months from substantial completion"},
    {"req_id": "R2", "clause": "2.1.A", "parameter": "System voltage", "kind": "text", "value": "480Y/277V, 3 phase, 4 wire, 60 Hz", "unit": "", "quote": "System voltage: 480Y/277V, 3 phase, 4 wire, 60 Hz."},
    {"req_id": "R3", "clause": "2.1.B", "parameter": "Main bus rating", "kind": "min", "value": 4000, "unit": "A", "quote": "Main bus continuous current rating: not less than 4000 A."},
    {"req_id": "R4", "clause": "2.1.C", "parameter": "Short circuit rating", "kind": "min", "value": 65, "unit": "kA", "quote": "Short circuit withstand rating: not less than 65 kA symmetrical."},
    {"req_id": "R5", "clause": "2.2.A", "parameter": "Bus material and plating", "kind": "text", "value": "copper, silver plated joints", "unit": "", "quote": "Bus material: copper with silver plated joints."},
    {"req_id": "R6", "clause": "2.2.B", "parameter": "Enclosure", "kind": "text", "value": "NEMA 1 indoor", "unit": "", "quote": "Enclosure: NEMA 1, indoor, front and rear accessible."},
    {"req_id": "R7", "clause": "2.3.A", "parameter": "UL listing", "kind": "text", "value": "UL 1558", "unit": "", "quote": "Switchgear shall be listed to UL 1558."},
    {"req_id": "R8", "clause": "2.3.B", "parameter": "Arc resistant construction", "kind": "text", "value": "IEEE C37.20.7 Type 2B", "unit": "", "quote": "tested to IEEE C37.20.7, accessibility Type 2B"},
    {"req_id": "R9", "clause": "2.4.A", "parameter": "Breaker type", "kind": "text", "value": "draw-out, electrically operated", "unit": "", "quote": "Power circuit breakers shall be draw-out type, electrically operated."},
    {"req_id": "R10", "clause": "2.5.A", "parameter": "Meter communication", "kind": "text", "value": "Modbus TCP", "unit": "", "quote": "communicating over Modbus TCP to the building management system"},
    {"req_id": "R11", "clause": "3.1.A", "parameter": "Ambient rating", "kind": "min", "value": 40, "unit": "°C", "quote": "continuous operation at ambient temperatures up to 40 °C"}]}

SUBMITTAL = {"answers": [
    {"req_id": "R1", "found": True, "offered_value": 18, "unit": "months", "quote": "18 months from date of shipment", "text_verdict": "deviates"},
    {"req_id": "R2", "found": True, "offered_value": "480Y/277V, 3PH, 4W, 60 Hz", "unit": "", "quote": "System: 480Y/277V, 3PH, 4W, 60 Hz", "text_verdict": "complies"},
    {"req_id": "R3", "found": True, "offered_value": 4000, "unit": "A", "quote": "Main bus rating: 4000 A", "text_verdict": "complies"},
    {"req_id": "R4", "found": True, "offered_value": 65, "unit": "kA", "quote": "Short circuit rating: 65 kA symmetrical at 480V", "text_verdict": "complies"},
    {"req_id": "R5", "found": True, "offered_value": "copper, tin plated joints", "unit": "", "quote": "Bus: copper, tin plated joints", "text_verdict": "deviates"},
    {"req_id": "R6", "found": True, "offered_value": "NEMA 1 indoor", "unit": "", "quote": "Enclosure: NEMA 1 indoor, front and rear access", "text_verdict": "complies"},
    {"req_id": "R7", "found": True, "offered_value": "UL 1558 listed", "unit": "", "quote": "UL 1558 listed", "text_verdict": "complies"},
    {"req_id": "R8", "found": False, "offered_value": "", "unit": "", "quote": "", "text_verdict": "unclear"},
    {"req_id": "R9", "found": True, "offered_value": "draw-out, electrically operated", "unit": "", "quote": "Breakers: draw-out power circuit breakers, electrically operated", "text_verdict": "complies"},
    {"req_id": "R10", "found": True, "offered_value": "Modbus RTU over RS-485", "unit": "", "quote": "Modbus RTU over RS-485", "text_verdict": "deviates"},
    {"req_id": "R11", "found": True, "offered_value": 40, "unit": "°C", "quote": "Rated ambient: 40 °C", "text_verdict": "complies"}]}


def fake_chat(messages):
    prompt = messages[1]["content"]
    if "Scope items:" in prompt:
        for name, answer in BIDS.items():
            if f"--- {name}," in prompt:
                return json.dumps(answer), 900, 400
    if prompt.startswith("Spec:"):
        return json.dumps(SPEC), 800, 700
    if prompt.startswith("Requirements:"):
        return json.dumps(SUBMITTAL), 700, 600
    raise AssertionError("fake model got a prompt it does not know")
