"""MCP server for the Amber Crew specialists.

    python server.py           # stdio
    python server.py --http    # http://127.0.0.1:8000/mcp
"""

import sys

from mcp.server.fastmcp import FastMCP

from specialists import assess_delivery_risk, check_compliance, level_bids, predict_lead_time

mcp = FastMCP("amber-crew")


@mcp.tool()
def bid_leveling(scope_path: str, bid_paths: list[str]) -> dict:
    """Level vendor bids for one package onto the same scope and recommend an award.

    scope_path: JSON file with the package scope items (and optional estimator allowances).
    bid_paths: bid documents (.txt, .md or .pdf), one per vendor.
    Returns leveled totals, scope coverage per vendor, hidden conditions, a recommendation,
    sources for every finding, a confidence score and whether a person should review.
    """
    return level_bids(scope_path, bid_paths)


@mcp.tool()
def spec_compliance(spec_path: str, submittal_path: str) -> dict:
    """Check a supplier submittal against a spec section, requirement by requirement.

    Each requirement is marked complies, deviates, missing or needs_review, citing the
    spec clause and the submittal line. Also gives an overall review verdict.
    """
    return check_compliance(spec_path, submittal_path)


@mcp.tool()
def lead_time(category: str, history_path: str, rating: str = "", order_date: str = "") -> dict:
    """Predict a delivery range (P10, P50, P90 weeks) for equipment from past order history.

    category: equipment category as used in the history file, e.g. switchgear_lv.
    rating: optional size or rating, e.g. 4000A. order_date: optional YYYY-MM-DD, gives dates.
    """
    return predict_lead_time(category, history_path, rating or None, order_date or None)


@mcp.tool()
def delivery_risk(schedule_path: str, po_path: str, history_path: str = "",
                  buffer_days: int = 7, today: str = "") -> dict:
    """Rank open purchase orders by how likely they are to delay the project schedule.

    Uses confirmed vendor dates where they exist and the lead_time specialist where they do not.
    today: optional YYYY-MM-DD to run the check as of a given date.
    """
    return assess_delivery_risk(schedule_path, po_path, history_path or None, buffer_days, today or None)


if __name__ == "__main__":
    mcp.run(transport="streamable-http" if "--http" in sys.argv else "stdio")
