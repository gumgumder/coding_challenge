# Solution Reference

This file documents every intentional bug in `src/lead_scoring.py`.

---

## Bug 1

**Location:** `src/lead_scoring.py` → `normalize_lead()`

**Problem:**
```python
lead = raw_lead   # alias, not a copy
```

**Why it is wrong:**
Every subsequent assignment (`lead["company"] = ...`, etc.) writes directly into
the caller's dictionary. `process_lead` silently mutates data the caller still
holds a reference to.

**Failing tests:**
`test_process_lead_does_not_mutate_input_dict`,
`test_process_leads_does_not_mutate_input_dicts`

**Fix:**
```python
# Before
lead = raw_lead

# After
lead = raw_lead.copy()
```

---

## Bug 2

**Location:** `src/lead_scoring.py` → `normalize_lead()`

**Problem:**
```python
lead["last_activity_date"] = datetime.strptime(raw_date, "%Y/%m/%d").date()
```

**Why it is wrong:**
The expected date format is `YYYY-MM-DD` (ISO 8601, hyphen-separated). The
format string uses `/` separators, so every date string raises `ValueError`,
is caught silently, and `last_activity_date` is set to `None`. Activity scoring
never runs.

**Failing tests:**
`test_activity_within_7_days_scores_15`,
`test_activity_within_30_days_scores_10`,
`test_activity_older_than_30_days_scores_0`,
`test_activity_at_7_day_boundary_scores_15`,
`test_activity_at_8_days_scores_10`,
`test_activity_at_30_day_boundary_scores_10`,
`test_activity_at_31_days_scores_0`,
`test_spec_example_lead`, `test_maximum_possible_score`

**Fix:**
```python
# Before
lead["last_activity_date"] = datetime.strptime(raw_date, "%Y/%m/%d").date()

# After
lead["last_activity_date"] = datetime.strptime(raw_date, "%Y-%m-%d").date()
```

---

## Bug 3

**Location:** `src/lead_scoring.py` → `_score_employees()`

**Problem:**
```python
if 1 <= n < 10:
```

**Why it is wrong:**
The 1–10 bracket uses strict `< 10`, so a company with exactly 10 employees
matches no bracket and scores 0 instead of +5.

**Failing tests:**
`test_employees_10_scores_5`,
`test_employee_score_boundaries[10-5]`

**Fix:**
```python
# Before
if 1 <= n < 10:

# After
if 1 <= n <= 10:
```

---

## Bug 4

**Location:** `src/lead_scoring.py` → `_score_revenue()`

**Problem:**
```python
if revenue > 100_000 and revenue < 1_000_000:
```

**Why it is wrong:**
A revenue of exactly $100,000 satisfies `revenue < 100_000 → False` and
`revenue > 100_000 → False`, so it falls through all branches and returns 0
instead of +15.

**Failing tests:**
`test_revenue_exactly_100k_scores_15`,
`test_revenue_score_boundaries[100000-15]`

**Fix:**
```python
# Before
if revenue > 100_000 and revenue < 1_000_000:

# After
if revenue >= 100_000 and revenue < 1_000_000:
```

---

## Bug 5

**Location:** `src/lead_scoring.py` → `_score_industry()`

**Problem:**
```python
if industry == "construction":
    return 20, [...]
```

**Why it is wrong:**
The construction branch ignores `INDUSTRY_SCORES["construction"]` (which is 25)
and hardcodes 20. The configuration constant is defined correctly but not used.

**Failing tests:**
`test_construction_scores_25`,
`test_industry_score_boundaries` (parametrised),
`test_construction_score_matches_constant`,
`test_spec_example_lead`, `test_maximum_possible_score`

**Fix:**
```python
# Before
if industry == "construction":
    return 20, [f"Target industry: {industry} (+20)"]

# After
if industry == "construction":
    points = INDUSTRY_SCORES["construction"]
    return points, [f"Target industry: {industry} (+{points})"]
```

---

## Bug 6

**Location:** `src/lead_scoring.py` → `INDUSTRY_SCORES` constant

**Problem:**
```python
INDUSTRY_SCORES: dict[str, int] = {
    "construction": 25,
    "real_estate": 20,   # underscore
    "finance": 15,
}
```

**Why it is wrong:**
`normalize_lead` lowercases and strips the industry string, producing
`"real estate"` (with a space). The dictionary key `"real_estate"` (underscore)
never matches, so `INDUSTRY_SCORES.get("real estate", 0)` returns 0 and real
estate leads receive no industry score.

**Failing tests:**
`test_real_estate_scores_20`

**Fix:**
```python
# Before
"real_estate": 20,

# After
"real estate": 20,
```

---

## Bug 7

**Location:** `src/lead_scoring.py` → `SOURCE_SCORES` constant

**Problem:**
```python
SOURCE_SCORES: dict[str, int] = {
    "referral": 15,   # wrong value
    ...
}
```

**Why it is wrong:**
The specification awards +20 for referral leads. The constant is defined as 15,
so `_score_source` returns the wrong value for every referral.

**Failing tests:**
`test_referral_scores_20`,
`test_referral_score_matches_constant`,
`test_spec_example_lead`, `test_maximum_possible_score`

**Fix:**
```python
# Before
"referral": 15,

# After
"referral": 20,
```

---

## Bug 8

**Location:** `src/lead_scoring.py` → `_score_activity()`

**Problem:**
```python
if days_ago > 7:
    return 15, [...]
if days_ago <= 30:
    return 10, [...]
```

**Why it is wrong:**
The condition is inverted. Activity from 8–30 days ago (`days_ago > 7`) receives
+15 (the "very recent" bonus), while truly recent activity within 7 days
(`days_ago <= 30` is True but the first branch was False) receives only +10.
Activity older than 30 days also incorrectly falls into the first branch.

**Failing tests:**
`test_activity_within_7_days_scores_15`,
`test_activity_within_30_days_scores_10`,
`test_activity_older_than_30_days_scores_0`,
`test_activity_at_7_day_boundary_scores_15`,
`test_activity_at_8_days_scores_10`,
`test_activity_at_31_days_scores_0`

**Fix:**
```python
# Before
if days_ago > 7:
    return 15, [...]
if days_ago <= 30:
    return 10, [...]

# After
if days_ago <= 7:
    return 15, [...]
if days_ago <= 30:
    return 10, [...]
```

---

## Bug 9

**Location:** `src/lead_scoring.py` → `assign_priority()`

**Problem:**
```python
if score > HIGH_PRIORITY_THRESHOLD:
```

**Why it is wrong:**
A score of exactly 80 should be classified as `"high"` (threshold is inclusive).
The strict `>` operator means score 80 falls into the `medium` branch instead.

**Failing tests:**
`test_score_80_is_high`,
`test_high_threshold_constant_respected`,
`test_priority_score_boundaries[80-high]`

**Fix:**
```python
# Before
if score > HIGH_PRIORITY_THRESHOLD:

# After
if score >= HIGH_PRIORITY_THRESHOLD:
```

---

## Bug 10

**Location:** `src/lead_scoring.py` → `_PRIORITY_RANK` constant

**Problem:**
```python
_PRIORITY_RANK: dict[str, int] = {
    "high": 2,
    "medium": 1,
    "low": 0,
}
```

**Why it is wrong:**
`process_leads` sorts results ascending by this rank. With `high=2` and `low=0`,
low-priority leads (rank 0) sort before high-priority leads (rank 2), producing
the reverse of the required order.

**Failing tests:**
`test_high_before_medium`,
`test_high_before_low`,
`test_medium_before_low`,
`test_full_priority_order_high_medium_low`

**Fix:**
```python
# Before
_PRIORITY_RANK = {"high": 2, "medium": 1, "low": 0}

# After
_PRIORITY_RANK = {"high": 0, "medium": 1, "low": 2}
```

---

## Bug 11

**Location:** `src/lead_scoring.py` → `process_lead()`

**Problem:**
```python
return {
    ...
    "lead_score": score,
    ...
}
```

**Why it is wrong:**
The required output key is `"score"`. Returning `"lead_score"` causes every test
that reads `result["score"]` to raise `KeyError`, and breaks the sort in
`process_leads` (which also references this key — see Bug 13).

**Failing tests:**
`test_required_keys_present`, `test_no_extra_keys`, `test_score_is_int`,
and virtually every test that reads `result["score"]`.

**Fix:**
```python
# Before
"lead_score": score,

# After
"score": score,
```

---

## Bug 12

**Location:** `src/lead_scoring.py` → `process_leads()`

**Problem:**
```python
raw_leads.sort(key=lambda x: str(x.get("company", "")))
```

**Why it is wrong:**
`list.sort()` sorts in-place. This line reorders the caller's list as a side
effect, violating the contract that `process_leads` must not mutate its input.

**Failing tests:**
`test_process_leads_does_not_reorder_input_list`

**Fix:**
Remove the line entirely. The pipeline does not need to pre-sort the input by
company name.

```python
# Before
raw_leads.sort(key=lambda x: str(x.get("company", "")))
results = [process_lead(lead) for lead in raw_leads]

# After
results = [process_lead(lead) for lead in raw_leads]
```

---

## Bug 13

**Location:** `src/lead_scoring.py` → `process_leads()` sort key

**Problem:**
```python
results.sort(
    key=lambda x: (
        _PRIORITY_RANK.get(x["priority"], 99),
        x.get("lead_score", 0),          # ascending; wrong key name
    )
)
```

**Why it is wrong:**
Two issues compound here:

1. After fixing Bug 11 (`"score"` replaces `"lead_score"`), the key
   `x.get("lead_score", 0)` returns 0 for every lead, so score-based ordering
   within a priority tier is lost entirely.

2. Even with the correct key, sorting ascending by score puts the lowest-scoring
   lead first. The spec requires **descending** score order within a tier.

**Failing tests:**
`test_same_priority_sorted_by_score_descending`,
`test_three_leads_descending_score_within_priority`

**Fix:**
```python
# Before
x.get("lead_score", 0),

# After
-x.get("score", 0),
```

The negation reverses the sort direction for the score component while keeping
priority ascending (high=0 first).
