# Amber Crew

Four procurement specialists that Amber can call, built for the Kaya AI Grand Challenge, Track 03 (Vertical Agents).

Team: diddygang
Division: Students
Members: Himaghn Gupta (IIT Bombay), Pranav Jaju (IIT Bombay), Siddhant Patankar (IIT Bombay)

## What it does

Buying a major equipment package goes through the same four questions every time:

1. **Which bid is really the cheapest?** Bids never cover the same scope. One leaves out freight, another wants extra for factory testing.
2. **Does the vendor's submittal meet the spec?** Someone has to read both documents side by side, line by line.
3. **When will it actually arrive?** The vendor's promise and reality are often far apart.
4. **Which orders will hold up the job?** Warning signs are spread across the schedule and the purchase orders.

Amber Crew has one specialist for each question. Each one works on its own, and each one's output feeds the next.

| Specialist | Input | Output | Uses an LLM? |
|---|---|---|---|
| `bid_leveling` | scope list (JSON) + bid documents (txt, md, pdf) | leveled totals on one scope, hidden exclusions and conditions, award recommendation | Yes, to read the bids |
| `spec_compliance` | spec section + supplier submittal | every requirement marked complies, deviates, missing or needs review, citing both documents | Yes, to read the documents |
| `lead_time` | equipment category, rating, order date + order history (CSV) | P10 / P50 / P90 delivery range in weeks and dates, plus what drives it | No, statistics only |
| `delivery_risk` | schedule (CSV) + purchase orders (CSV) + order history | open orders ranked critical / high / medium / low with suggested actions | No, rules only. Calls `lead_time` for unconfirmed dates |

How they chain on one package:

```
bid_leveling  --(winning vendor)-->  spec_compliance
      |
      +--(award date)-->  lead_time  --(predicted arrival)-->  delivery_risk
```

## How we keep it honest

The model reads, code decides.

- **Every fact has a quote.** The model must copy the exact words from the document. Code then searches for that quote in the file. If it is not there, the finding is thrown out and flagged for a person. This is how made up facts get caught.
- **Numbers are compared by code, not by the model.** "18 months vs at least 24 months" is a Python comparison.
- **Every answer cites its source:** document, page, line, or CSV row.
- **Every answer has a confidence score.** Below 0.7, or when something could not be checked, the result says `needs_human_review: true` and lists the reasons.
- **No built in answers.** Nothing about the sample files is coded into the agents. Point them at new files and they work the same way.
- **Ranges, not single guesses,** for lead times.

## Setup

Needs Python 3.10 or newer.

```bash
git clone https://github.com/Himaghn/amber-crew.git
cd amber-crew
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then put your API key in .env
```

`lead_time` and `delivery_risk` need no API key at all.

## Run it

**Tests** (no API key needed, the tests use a stand-in for the model):

```bash
pytest -q
```

**The full chain on the sample package:**

```bash
python pipeline.py
```

Prints a short summary of all four steps and writes `output/package_report.json` with every source.

**One specialist at a time:**

```bash
python cli.py bids --scope data/sample/scope.json --bids data/sample/bids/*.txt
python cli.py compliance --spec data/sample/spec/26_23_00_lv_switchgear.txt --submittal data/sample/submittals/vendor_a.txt
python cli.py leadtime --category switchgear_lv --rating 4000A --order-date 2026-12-07
python cli.py risk --today 2026-12-05
```

**As an MCP server** (this is how Amber calls it):

```bash
python server.py            # stdio
python server.py --http     # HTTP at http://127.0.0.1:8000/mcp
```

To try it in Claude Desktop or any MCP client, add this to the client's MCP config:

```json
{
  "mcpServers": {
    "amber-crew": {
      "command": "/full/path/to/amber-crew/.venv/bin/python",
      "args": ["/full/path/to/amber-crew/server.py"],
      "cwd": "/full/path/to/amber-crew"
    }
  }
}
```

Or inspect the tools with `npx @modelcontextprotocol/inspector python server.py`.

## Running fully offline

All LLM calls go through one function (`chat` in `specialists/common.py`) that talks to any OpenAI compatible endpoint. To keep every document on your own machine, run a local open-weight model with Ollama and point the agents at it:

```bash
ollama pull qwen2.5:14b
# in .env
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=qwen2.5:14b
```

Two of the four specialists never call a model at all.

## Output format (shared by all four)

```json
{
  "agent": "spec_compliance",
  "schema_version": "1.0",
  "result": { "...": "specialist specific" },
  "sources": [{"doc": "vendor_a.txt", "page": 1, "line": 24, "quote": "18 months from date of shipment"}],
  "confidence": 0.83,
  "needs_human_review": false,
  "review_reasons": [],
  "run": {"model": "gpt-4o-mini", "llm_calls": 2, "input_tokens": 0, "output_tokens": 0,
          "est_cost_usd": 0.0, "seconds": 0.0}
}
```

Sources from CSV files use `row` (the row number in the file, header is row 1) in place of `page` and `line`.

## Models, cost and speed

| Specialist | Model | LLM calls per run | Cost per run | Time per run (measured) |
|---|---|---|---|---|
| bid_leveling (3 bids) | `gemini-3-flash-preview` (free tier); any OpenAI compatible model works | 1 per bid | $0 on the free tier (~2,000 in / 2,000 out tokens) | ~20 s |
| spec_compliance | same | 2 | $0 on the free tier (~1,300 in / 3,300 out tokens) | ~30 s |
| lead_time | none | 0 | $0 | under 0.1 s |
| delivery_risk | none | 0 | $0 | under 0.1 s |

Full package: about 50 s and roughly 8,600 tokens. On the free tier, back-to-back runs can be slowed by rate limits (we saw up to ~3.5 min); that is waiting on the provider, not compute.
To use a paid model, set `PRICE_IN_PER_M` / `PRICE_OUT_PER_M` in `.env` and the cost fills in automatically.

Every result reports its own token count, estimated cost and time in the `run` block, so these numbers come straight from `output/package_report.json`.

## Data

All data in `data/sample/` was made by our team. No client data is used. All company names, vendor names and model numbers in the sample files are made up.

- **Bids, spec and submittal:** written by us to look like real documents for a 480V switchgear package on a data center job. The spec follows the usual CSI section layout (26 23 00). We planted the kinds of traps that cause real problems: freight excluded in fine print, a price escalation clause, an item that is not mentioned at all, a tin plated bus where silver is specified, the wrong metering protocol.
- **Lead time history:** synthetic, made by `scripts/make_lead_time_history.py` with a fixed seed. The typical lead times in that script are our own planning assumptions, not measured market data. Replace the CSV with real order history before trusting a prediction.
- **Schedule and purchase orders:** written by us for the same sample project.

## Project layout

```
specialists/
  common.py          documents, quote checking, LLM call, output envelope
  bid_leveling.py
  compliance.py
  lead_time.py
  delivery_risk.py
server.py            MCP server, one tool per specialist
cli.py               run any specialist from the terminal
pipeline.py          all four on one package
data/sample/         sample project files
scripts/             makes the sample lead time history
tests/               tests, with a stand-in for the model
```

## Limits and next steps

- Bid leveling assumes one currency and lump sum bids. Unit price bids are next.
- Units are matched by a small lookup table. A unit the table does not know is sent to a person, not guessed.
- Scanned PDFs need OCR first. Text PDFs work as they are.
- Next specialists to add: product discovery (feeds on compliance deviations and critical delivery risks) and vendor pre-qualification.
