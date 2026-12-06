"""Spec vs submittal compliance.

Numeric requirements are compared in code; text requirements use the model verdict.
"""

import re
import time

from .common import ask_json, doc_text, envelope, find_quote, load_doc, new_usage

SYSTEM_SPEC = """You read construction specifications.
List every requirement a supplier's product data must meet.
Rules:
- One requirement per measurable or checkable item.
- kind is "min" (at least), "max" (at most), "equal" (exact number) or "text" (anything else).
- For min, max and equal, value is a number and unit is its unit.
- quote is copied exactly from the spec.
Reply with JSON only."""

SPEC_FORMAT = """{"requirements": [{"req_id": "R1", "clause": "2.1.B", "parameter": "",
  "kind": "min|max|equal|text", "value": "", "unit": "", "quote": ""}]}"""

SYSTEM_SUB = """You read supplier submittals (product data sheets) for construction equipment.
For each requirement, find what the submittal offers.
Rules:
- If the submittal does not say anything about it, found is false. Never assume.
- quote is copied exactly from the submittal.
- For number requirements give offered_value as a number and its unit.
- For text requirements give text_verdict: complies, deviates or unclear.
Reply with JSON only."""

SUB_FORMAT = """{"answers": [{"req_id": "R1", "found": true, "offered_value": "", "unit": "",
  "quote": "", "text_verdict": "complies|deviates|unclear"}]}"""

UNITS = {"amps": "a", "amp": "a", "amperes": "a", "volts": "v", "month": "months", "mo": "months",
         "°c": "c", "deg c": "c", "degc": "c", "kiloamperes": "ka", "kaic": "ka",
         "ph": "phase", "phases": "phase", "w": "wire", "wires": "wire", "hertz": "hz"}


def _unit(u):
    u = str(u or "").strip().lower()
    return UNITS.get(u, u)


def _number(v):
    m = re.search(r"-?\d+(\.\d+)?", str(v).replace(",", ""))
    return float(m.group(0)) if m else None


def _number_and_unit(quote, want_unit):
    """Find the number in a quote that carries the unit we need (e.g. '3PH', '60 Hz')."""
    want = _unit(want_unit)
    found = re.findall(r"(-?\d+(?:\.\d+)?)\s*(°?[a-zA-Z%]+)?", str(quote or "").replace(",", ""))
    for num, unit in found:
        if _unit(unit) == want:
            return float(num), unit
    return None, None


def _compare(req, ans):
    """Return (status, confidence, note)."""
    if req["kind"] == "text":
        verdict = ans.get("text_verdict")
        if verdict in ("complies", "deviates"):
            return verdict, 0.75, "judged by the model from the quoted text"
        return "needs_review", 0.4, "model could not decide"

    need, offered = _number(req.get("value")), _number(ans.get("offered_value"))
    offered_unit = ans.get("unit")
    if offered is None or not offered_unit:
        # fall back to the verified quote
        q_num, q_unit = _number_and_unit(ans.get("quote"), req.get("unit"))
        offered = offered if offered is not None else q_num
        offered_unit = offered_unit or q_unit
    if need is None or offered is None:
        return "needs_review", 0.4, "could not read a number"
    if _unit(req.get("unit")) != _unit(offered_unit):
        return "needs_review", 0.4, f"units differ ({req.get('unit')} vs {ans.get('unit')})"
    ok = {"min": offered >= need, "max": offered <= need, "equal": abs(offered - need) < 1e-9}[req["kind"]]
    return ("complies" if ok else "deviates"), 0.95, "compared by code"


def check_compliance(spec_path, submittal_path):
    """Check a submittal against a spec section, line by line."""
    started = time.time()
    usage = new_usage()
    spec, sub = load_doc(spec_path), load_doc(submittal_path)
    sources, review = [], []

    # requirements
    reqs = []
    data = ask_json(SYSTEM_SPEC, f"Spec:\n{doc_text(spec)}\n\nReturn JSON in this format:\n{SPEC_FORMAT}", usage)
    for r in data.get("requirements", []):
        src = find_quote(r.get("quote"), spec)
        if src is None:
            review.append(f"Requirement '{r.get('parameter')}' was not found word for word in the spec, skipped")
            continue
        if r.get("kind") not in ("min", "max", "equal", "text"):
            r["kind"] = "text"
        r["source"] = src
        reqs.append(r)
        sources.append(src)

    # submittal answers
    req_list = "\n".join(f"{r['req_id']} ({r['kind']}): {r['parameter']}, required {r['value']} {r.get('unit') or ''}"
                         for r in reqs)
    data = ask_json(SYSTEM_SUB, f"Requirements:\n{req_list}\n\nSubmittal:\n{doc_text(sub)}\n\n"
                                f"Return JSON in this format:\n{SUB_FORMAT}", usage)
    answers = {a.get("req_id"): a for a in data.get("answers", [])}

    # compare
    rows = []
    for r in reqs:
        a = answers.get(r["req_id"], {"found": False})
        sub_src = find_quote(a.get("quote"), sub) if a.get("found") else None
        if not a.get("found"):
            status, conf, note = "missing", 0.8, "submittal does not address this"
        elif sub_src is None:
            status, conf, note = "needs_review", 0.3, "quoted text not found in the submittal"
        else:
            status, conf, note = _compare(r, a)
            sources.append(sub_src)
        if status == "needs_review":
            review.append(f"{r['clause']} {r['parameter']}: {note}")
        rows.append({
            "req_id": r["req_id"], "clause": r.get("clause"), "parameter": r.get("parameter"),
            "required": f"{r.get('value')} {r.get('unit') or ''}".strip(),
            "offered": (f"{a.get('offered_value') or ''} {a.get('unit') or ''}".strip()
                        or (sub_src["quote"] if sub_src else None)),
            "status": status, "confidence": conf, "note": note,
            "spec_source": r["source"], "submittal_source": sub_src,
        })

    counts = {s: sum(1 for x in rows if x["status"] == s) for s in ("complies", "deviates", "missing", "needs_review")}
    if counts["deviates"] or counts["missing"]:
        verdict = "revise and resubmit"
        if counts["needs_review"]:
            verdict += f" ({counts['needs_review']} item(s) also need a person)"
    elif counts["needs_review"]:
        verdict = "needs a person to finish the review"
    else:
        verdict = "no exceptions taken"
    confidence = sum(x["confidence"] for x in rows) / len(rows) if rows else 0.0
    if not rows:
        review.append("No requirements could be read from the spec")

    result = {"spec": spec[0]["doc"], "submittal": sub[0]["doc"], "verdict": verdict,
              "counts": counts, "items": rows}
    return envelope("spec_compliance", result, sources, confidence, review, usage, started)
