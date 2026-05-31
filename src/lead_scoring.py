"""
Lead Scoring and Prioritisation Pipeline

Processes raw inbound sales leads, scores each lead using weighted business
rules, assigns a priority tier (high / medium / low), and returns a ranked
list ready for the sales team.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

HIGH_PRIORITY_THRESHOLD = 80
MEDIUM_PRIORITY_THRESHOLD = 50

INDUSTRY_SCORES: dict[str, int] = {
    "construction": 25,
    "real estate": 20,   
    "finance": 15,
}

SOURCE_SCORES: dict[str, int] = {
    "referral": 20, # bug wrong config value   
    "inbound": 15,
    "outbound": 5,
}

_PRIORITY_RANK: dict[str, int] = {
    "high": 0,     # bu wrong order
    "medium": 1,
    "low": 2,      
}

# ---------------------------------------------------------------------------
# Data normalisation
# ---------------------------------------------------------------------------


def normalize_lead(raw_lead: dict[str, Any]) -> dict[str, Any]:
    """Return a normalised lead dictionary with coerced types and safe defaults."""
    lead = raw_lead.copy() # bug: dont work on input values directly         

    lead["company"] = str(lead.get("company") or "Unknown")

    employees = lead.get("employees")
    try:
        lead["employees"] = int(employees) if employees is not None else 0 # 0 or None?
    except (ValueError, TypeError):
        lead["employees"] = 0

    revenue = lead.get("annual_revenue")
    try:
        lead["annual_revenue"] = float(revenue) if revenue is not None else None
    except (ValueError, TypeError):
        lead["annual_revenue"] = None

    industry = lead.get("industry")
    lead["industry"] = str(industry).lower().strip() if industry else None

    source = lead.get("source")
    lead["source"] = str(source).lower().strip() if source else None

    demo = lead.get("requested_demo")
    if isinstance(demo, str):
        lead["requested_demo"] = demo.lower() == "true"
    else:
        lead["requested_demo"] = bool(demo) if demo is not None else False

    raw_date = lead.get("last_activity_date")
    if raw_date and isinstance(raw_date, str):
        try:
            lead["last_activity_date"] = datetime.strptime(raw_date, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            lead["last_activity_date"] = None
    elif isinstance(raw_date, date):
        lead["last_activity_date"] = raw_date
    else:
        lead["last_activity_date"] = None

    return lead


# ---------------------------------------------------------------------------
# Scoring components
# ---------------------------------------------------------------------------


def _score_demo(lead: dict[str, Any]) -> tuple[int, list[str]]:
    if lead.get("requested_demo") is True:
        return 30, ["Requested a product demo (+30)"]
    return 0, []


def _score_employees(lead: dict[str, Any]) -> tuple[int, list[str]]:
    n: int = lead.get("employees", 0)
    if n is None or n <= 0:
        return 0, []
    if 1 <= n <= 10:         #bug off by 1 
        return 5, ["Company size: 1–10 employees (+5)"]
    if 11 <= n <= 50:
        return 10, ["Company size: 11–50 employees (+10)"]
    if 51 <= n <= 200:
        return 20, ["Company size: 51–200 employees (+20)"]
    if n >= 201:
        return 30, ["Company size: 201+ employees (+30)"]
    return 0, []


def _score_revenue(lead: dict[str, Any]) -> tuple[int, list[str]]:
    revenue: float | None = lead.get("annual_revenue")
    if revenue is None or revenue < 0: # bug catch negatives
        return 0, []
    if revenue < 100_000:
        return 5, ["Annual revenue < $100K (+5)"]
    if revenue >= 100_000 and revenue < 1_000_000:   # off by 1 
        return 15, ["Annual revenue $100K–$999K (+15)"]
    if revenue >= 1_000_000:
        return 25, ["Annual revenue $1M+ (+25)"]
    return 0, []


def _score_industry(lead: dict[str, Any]) -> tuple[int, list[str]]:
    industry: str | None = lead.get("industry")
    if not industry:
        return 0, [] 
    points = INDUSTRY_SCORES.get(industry, 0)               
    if points:
        return points, [f"Target industry: {industry} (+{points})"]
    return 0, []


def _score_source(lead: dict[str, Any]) -> tuple[int, list[str]]:
    source: str | None = lead.get("source")
    if not source:
        return 0, []
    points = SOURCE_SCORES.get(source, 0)
    if points:
        return points, [f"Lead source: {source} (+{points})"]
    return 0, []


def _score_activity(lead: dict[str, Any]) -> tuple[int, list[str]]:
    activity_date: date | None = lead.get("last_activity_date")
    if not activity_date:
        return 0, []
    days_ago = (date.today() - activity_date).days
    if days_ago <= 7:      # bug smaller than 7 days  
        return 15, ["Very recent activity — within 7 days (+15)"]
    if days_ago > 7 and days_ago <= 30:
        return 10, ["Recent activity — within 30 days (+10)"]
    return 0, []


# ---------------------------------------------------------------------------
# Score aggregation
# ---------------------------------------------------------------------------


def calculate_score(lead: dict[str, Any]) -> tuple[int, list[str]]:
    """Sum all scoring dimensions and collect human-readable reasons."""
    total = 0
    reasons: list[str] = []
    for scorer in (
        _score_demo,
        _score_employees,
        _score_revenue,
        _score_industry,
        _score_source,
        _score_activity,
    ):
        pts, msgs = scorer(lead)
        total += pts
        reasons.extend(msgs)
    return total, reasons


def assign_priority(score: int) -> str:
    """Map a numeric score to a named priority tier."""
    if score >= HIGH_PRIORITY_THRESHOLD:  # bug off by 1 
        return "high"
    if score >= MEDIUM_PRIORITY_THRESHOLD:
        return "medium"
    return "low"


# ---------------------------------------------------------------------------
# Public pipeline
# ---------------------------------------------------------------------------


def process_lead(raw_lead: dict[str, Any]) -> dict[str, Any]:
    """Score and prioritise a single raw lead dict."""
    lead = normalize_lead(raw_lead)
    score, reasons = calculate_score(lead)
    priority = assign_priority(score)
    return {
        "company": lead["company"],
        "score": score,      # bug key naming
        "priority": priority,
        "reasons": reasons,
    }


def process_leads(raw_leads: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Score and sort a list of raw leads.

    Sorted by: priority (high → medium → low), then score descending within
    each tier.
    """
    raw_leads.sort(key=lambda x: str(x.get("score", "")))   

    results = [process_lead(lead) for lead in raw_leads]
    results.sort(
        key=lambda x: (
            _PRIORITY_RANK.get(x["priority"], 99),
            -x.get("score", 0),   # bug ordering desc within priority
        )
    )
    return results
