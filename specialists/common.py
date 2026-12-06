"""Document loading, quote lookup, LLM calls and the shared output envelope."""

import csv
import json
import os
import re
import time
from datetime import date, datetime
from difflib import SequenceMatcher
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

REVIEW_THRESHOLD = float(os.getenv("REVIEW_THRESHOLD", "0.7"))


def load_doc(path):
    """Read a document and return a list of pages: {"doc", "page", "lines"}."""
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader
        texts = [p.extract_text() or "" for p in PdfReader(str(path)).pages]
    else:
        texts = [path.read_text(encoding="utf-8")]
    return [{"doc": path.name, "page": i + 1, "lines": t.splitlines()} for i, t in enumerate(texts)]


def doc_text(pages):
    """Plain text of a document with a header per page, for the model to read."""
    parts = []
    for p in pages:
        parts.append(f"--- {p['doc']}, page {p['page']} ---")
        parts.append("\n".join(p["lines"]))
    return "\n".join(parts)


def read_csv(path):
    """Read a CSV. Each row gets "_row", its row number in the file (header is row 1)."""
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for i, r in enumerate(rows, start=2):
        r["_row"] = i
    return rows


def parse_date(value):
    if not value or not str(value).strip():
        return None
    return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()


def to_date(value):
    """Accept a date, an ISO string, or None (meaning today)."""
    if value is None:
        return date.today()
    if isinstance(value, date):
        return value
    return parse_date(value)


def cite(doc, page=None, line=None, row=None, quote=None):
    """One source reference. Only the fields that apply are kept."""
    s = {"doc": doc, "page": page, "line": line, "row": row, "quote": quote}
    return {k: v for k, v in s.items() if v is not None}


def _norm(text):
    return re.sub(r"\s+", " ", str(text)).strip().lower()


def find_quote(quote, pages, min_ratio=0.85):
    """Return a citation for the quote, or None if it is not in the document.

    Exact match (case and whitespace insensitive) first, then a fuzzy match
    over windows of 1-3 lines with ratio >= min_ratio.
    """
    q = _norm(quote or "")
    if len(q) < 3:
        return None
    best_ratio, best_at = 0.0, None
    for p in pages:
        lines = p["lines"]
        for i in range(len(lines)):
            for width in (1, 2, 3):  # quotes can wrap over a line break
                chunk = _norm(" ".join(lines[i:i + width]))
                if not chunk:
                    continue
                if q in chunk:
                    return cite(p["doc"], page=p["page"], line=i + 1, quote=quote)
                ratio = SequenceMatcher(None, q, chunk).ratio()
                if ratio > best_ratio:
                    best_ratio, best_at = ratio, (p, i)
    if best_ratio >= min_ratio:
        p, i = best_at
        return cite(p["doc"], page=p["page"], line=i + 1, quote=quote)
    return None


MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini")
PRICE_IN = float(os.getenv("PRICE_IN_PER_M", "0.15"))    # USD per million input tokens
PRICE_OUT = float(os.getenv("PRICE_OUT_PER_M", "0.60"))  # USD per million output tokens


def new_usage(uses_llm=True):
    return {"model": MODEL if uses_llm else None, "calls": 0, "in": 0, "out": 0}


def chat(messages):
    """Call an OpenAI compatible endpoint. Returns (text, in_tokens, out_tokens)."""
    from openai import OpenAI
    client = OpenAI(
        base_url=os.getenv("LLM_BASE_URL") or None,
        api_key=os.getenv("LLM_API_KEY", "not-needed-for-local"),
    )
    resp = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0,
        response_format={"type": "json_object"},
    )
    u = resp.usage
    return resp.choices[0].message.content, (u.prompt_tokens if u else 0), (u.completion_tokens if u else 0)


def ask_json(system, user, usage, retries=1):
    """Ask the model for a JSON object. Retries once if the reply is not valid JSON."""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    for attempt in range(retries + 1):
        text, tin, tout = chat(messages)
        usage["calls"] += 1
        usage["in"] += tin
        usage["out"] += tout
        try:
            match = re.search(r"\{.*\}", text, re.S)
            return json.loads(match.group(0) if match else text)
        except (json.JSONDecodeError, AttributeError):
            if attempt == retries:
                raise ValueError("Model did not return valid JSON")
            messages.append({"role": "assistant", "content": text})
            messages.append({"role": "user", "content": "That was not valid JSON. Reply with the JSON object only."})


def envelope(agent, result, sources, confidence, review_reasons, usage, started):
    """The shape every specialist returns, so one agent's output can feed another."""
    cost = (usage["in"] * PRICE_IN + usage["out"] * PRICE_OUT) / 1_000_000
    confidence = max(0.0, min(1.0, confidence))
    return {
        "agent": agent,
        "schema_version": "1.0",
        "result": result,
        "sources": sources,
        "confidence": round(confidence, 2),
        "needs_human_review": confidence < REVIEW_THRESHOLD or bool(review_reasons),
        "review_reasons": review_reasons,
        "run": {
            "model": usage["model"] or "none (rules and statistics only)",
            "llm_calls": usage["calls"],
            "input_tokens": usage["in"],
            "output_tokens": usage["out"],
            "est_cost_usd": round(cost, 5),
            "seconds": round(time.time() - started, 2),
        },
    }
