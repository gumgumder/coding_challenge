# Lead Scoring Pipeline — Debugging Challenge

A 50-minute debugging exercise for mid-level software engineers.

The test suite is correct. The implementation in `src/lead_scoring.py` contains
intentional bugs. Your job is to read the tests, understand the business rules,
and fix the code until all tests pass.

---

## Business Context

A sales team receives leads from multiple channels. Before a rep picks up the
phone, each lead must be scored, prioritised, and ranked. This pipeline handles
that work:

1. **Normalise** raw lead data (coerce types, fill defaults)
2. **Score** each lead across six dimensions
3. **Assign priority** based on the total score
4. **Sort** leads so the most valuable ones appear first

---

## Scoring Rules

### Demo request
| Condition | Points |
|---|---|
| `requested_demo = True` | +30 |

### Employee count
| Range | Points |
|---|---|
| 1–10 | +5 |
| 11–50 | +10 |
| 51–200 | +20 |
| 201+ | +30 |

### Annual revenue
| Range | Points |
|---|---|
| Missing / invalid | +0 |
| < $100,000 | +5 |
| $100,000–$999,999 | +15 |
| $1,000,000+ | +25 |

### Industry
| Industry | Points |
|---|---|
| construction | +25 |
| real estate | +20 |
| finance | +15 |
| other / missing | +0 |

### Lead source
| Source | Points |
|---|---|
| referral | +20 |
| inbound | +15 |
| outbound | +5 |
| unknown / missing | +0 |

### Recent activity
| Condition | Points |
|---|---|
| Within last 7 days | +15 |
| Within last 30 days | +10 |
| Older than 30 days | +0 |
| Missing | +0 |

---

## Priority Tiers

| Score | Priority |
|---|---|
| ≥ 80 | high |
| 50–79 | medium |
| < 50 | low |

---

## Output Format

Each processed lead must be returned as:

```python
{
    "company":  str,
    "score":    int,
    "priority": "high" | "medium" | "low",
    "reasons":  list[str],
}
```

Leads are sorted: **high → medium → low**, then by **score descending** within
each tier.

---

## Setup

```bash
# Create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# Install dev dependencies
pip install -e ".[dev]"
```

## Running the Tests

```bash
# Run all tests
pytest

# Verbose output (recommended during debugging)
pytest -v

# Stop after the first failure
pytest -x

# Compact tracebacks
pytest -v --tb=short

# Coverage report
pytest --cov=lead_scoring --cov-report=term-missing
```

---

## Example

```python
from lead_scoring import process_leads

leads = [
    {
        "company": "Acme Construction",
        "employees": "75",
        "annual_revenue": "1500000",
        "industry": "construction",
        "source": "referral",
        "requested_demo": True,
        "last_activity_date": "2026-05-27",
    },
    {
        "company": "Small Shop LLC",
        "employees": "8",
        "source": "outbound",
    },
]

results = process_leads(leads)
for lead in results:
    print(lead["company"], lead["priority"], lead["score"])
```

---

## Challenge Workflow

1. Run the test suite and note which tests fail.
2. Read the failing test to understand the expected behaviour.
3. Find the corresponding code in `src/lead_scoring.py`.
4. Fix the bug and re-run.
5. Repeat until all tests pass.

A complete solution reference is in `SOLUTION.md` — don't peek until you're done.

**Target time: 50 minutes.**
# coding_challenge
