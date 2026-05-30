"""
Test suite for the lead scoring and prioritisation pipeline.

All tests reflect correct behaviour per the business specification.
Run with:
    pytest tests/ -v
    pytest tests/ -v --tb=short    # compact tracebacks
"""

from __future__ import annotations

import copy
from datetime import date, timedelta

import pytest

from lead_scoring import (
    HIGH_PRIORITY_THRESHOLD,
    INDUSTRY_SCORES,
    MEDIUM_PRIORITY_THRESHOLD,
    SOURCE_SCORES,
    assign_priority,
    calculate_score,
    normalize_lead,
    process_lead,
    process_leads,
)

# ---------------------------------------------------------------------------
# Relative test dates — always correct regardless of when the suite runs
# ---------------------------------------------------------------------------

TODAY = date.today()
DATE_3_DAYS_AGO = (TODAY - timedelta(days=3)).strftime("%Y-%m-%d")    # within 7 days  → +15
DATE_15_DAYS_AGO = (TODAY - timedelta(days=15)).strftime("%Y-%m-%d")  # within 30 days → +10
DATE_45_DAYS_AGO = (TODAY - timedelta(days=45)).strftime("%Y-%m-%d")  # older than 30  → +0


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def full_lead() -> dict:
    """A lead that exercises every scoring dimension."""
    return {
        "company": "Acme Construction",
        "employees": "75",
        "annual_revenue": "1500000",
        "industry": "construction",
        "source": "referral",
        "requested_demo": True,
        "last_activity_date": DATE_3_DAYS_AGO,
    }


@pytest.fixture
def minimal_lead() -> dict:
    return {"company": "Minimal Corp"}


# ---------------------------------------------------------------------------
# Output format
# ---------------------------------------------------------------------------


class TestOutputFormat:
    def test_required_keys_present(self, full_lead):
        result = process_lead(full_lead)
        assert "company" in result
        assert "score" in result
        assert "priority" in result
        assert "reasons" in result

    def test_no_extra_keys(self, full_lead):
        result = process_lead(full_lead)
        assert set(result.keys()) == {"company", "score", "priority", "reasons"}

    def test_company_is_string(self, full_lead):
        result = process_lead(full_lead)
        assert isinstance(result["company"], str)

    def test_score_is_int(self, full_lead):
        result = process_lead(full_lead)
        assert isinstance(result["score"], int)

    def test_priority_is_valid_string(self, full_lead):
        result = process_lead(full_lead)
        assert result["priority"] in ("high", "medium", "low")

    def test_reasons_is_list(self, full_lead):
        result = process_lead(full_lead)
        assert isinstance(result["reasons"], list)

    def test_reasons_elements_are_strings(self, full_lead):
        result = process_lead(full_lead)
        assert all(isinstance(r, str) for r in result["reasons"])


# ---------------------------------------------------------------------------
# Demo scoring
# ---------------------------------------------------------------------------


class TestScoreDemo:
    def test_demo_true_adds_30(self):
        no_demo = process_lead({"company": "X"})
        with_demo = process_lead({"company": "X", "requested_demo": True})
        assert with_demo["score"] - no_demo["score"] == 30

    def test_demo_false_adds_nothing(self):
        no_demo = process_lead({"company": "X"})
        false_demo = process_lead({"company": "X", "requested_demo": False})
        assert no_demo["score"] == false_demo["score"]

    def test_demo_missing_treated_as_false(self):
        without_key = process_lead({"company": "X"})
        with_none = process_lead({"company": "X", "requested_demo": None})
        assert without_key["score"] == with_none["score"]

    def test_demo_string_true_coerced(self):
        bool_result = process_lead({"requested_demo": True})
        str_result = process_lead({"requested_demo": "True"})
        assert bool_result["score"] == str_result["score"]

    def test_demo_string_false_coerced(self):
        bool_result = process_lead({"requested_demo": False})
        str_result = process_lead({"requested_demo": "false"})
        assert bool_result["score"] == str_result["score"]


# ---------------------------------------------------------------------------
# Employee scoring
# ---------------------------------------------------------------------------


class TestScoreEmployees:
    def _score(self, n) -> int:
        return process_lead({"employees": n})["score"]

    def test_zero_employees_scores_0(self):
        assert self._score(0) == 0

    def test_employees_1_scores_5(self):
        assert self._score(1) == 5

    def test_employees_10_scores_5(self):
        assert self._score(10) == 5

    def test_employees_11_scores_10(self):
        assert self._score(11) == 10

    def test_employees_50_scores_10(self):
        assert self._score(50) == 10

    def test_employees_51_scores_20(self):
        assert self._score(51) == 20

    def test_employees_200_scores_20(self):
        assert self._score(200) == 20

    def test_employees_201_scores_30(self):
        assert self._score(201) == 30

    def test_employees_string_coerced(self):
        assert self._score("75") == 20

    def test_employees_invalid_string_scores_0(self):
        assert self._score("many") == 0

    def test_employees_none_scores_0(self):
        assert self._score(None) == 0


# ---------------------------------------------------------------------------
# Revenue scoring
# ---------------------------------------------------------------------------


class TestScoreRevenue:
    def _score(self, r) -> int:
        return process_lead({"annual_revenue": r})["score"]

    def test_revenue_missing_scores_0(self):
        assert self._score(None) == 0

    def test_revenue_invalid_string_scores_0(self):
        assert self._score("N/A") == 0

    def test_revenue_99999_scores_5(self):
        assert self._score(99_999) == 5

    def test_revenue_exactly_100k_scores_15(self):
        assert self._score(100_000) == 15

    def test_revenue_mid_range_scores_15(self):
        assert self._score(500_000) == 15

    def test_revenue_999999_scores_15(self):
        assert self._score(999_999) == 15

    def test_revenue_exactly_1m_scores_25(self):
        assert self._score(1_000_000) == 25

    def test_revenue_above_1m_scores_25(self):
        assert self._score(1_500_000) == 25

    def test_revenue_string_coerced(self):
        assert self._score("500000") == 15


# ---------------------------------------------------------------------------
# Industry scoring
# ---------------------------------------------------------------------------


class TestScoreIndustry:
    def _score(self, ind) -> int:
        return process_lead({"industry": ind})["score"]

    def test_construction_scores_25(self):
        assert self._score("construction") == 25

    def test_real_estate_scores_20(self):
        assert self._score("real estate") == 20

    def test_finance_scores_15(self):
        assert self._score("finance") == 15

    def test_unknown_industry_scores_0(self):
        assert self._score("retail") == 0

    def test_missing_industry_scores_0(self):
        assert self._score(None) == 0

    def test_empty_string_scores_0(self):
        assert self._score("") == 0

    def test_industry_case_insensitive(self):
        assert self._score("CONSTRUCTION") == self._score("construction")
        assert self._score("Real Estate") == self._score("real estate")

    def test_construction_score_matches_constant(self):
        assert self._score("construction") == INDUSTRY_SCORES["construction"]

    def test_finance_score_matches_constant(self):
        assert self._score("finance") == INDUSTRY_SCORES["finance"]


# ---------------------------------------------------------------------------
# Source scoring
# ---------------------------------------------------------------------------


class TestScoreSource:
    def _score(self, s) -> int:
        return process_lead({"source": s})["score"]

    def test_referral_scores_20(self):
        assert self._score("referral") == 20

    def test_inbound_scores_15(self):
        assert self._score("inbound") == 15

    def test_outbound_scores_5(self):
        assert self._score("outbound") == 5

    def test_unknown_source_scores_0(self):
        assert self._score("cold_call") == 0

    def test_missing_source_scores_0(self):
        assert self._score(None) == 0

    def test_empty_string_scores_0(self):
        assert self._score("") == 0

    def test_referral_score_matches_constant(self):
        assert self._score("referral") == SOURCE_SCORES["referral"]

    def test_inbound_score_matches_constant(self):
        assert self._score("inbound") == SOURCE_SCORES["inbound"]

    def test_outbound_score_matches_constant(self):
        assert self._score("outbound") == SOURCE_SCORES["outbound"]


# ---------------------------------------------------------------------------
# Activity date scoring
# ---------------------------------------------------------------------------


class TestScoreActivity:
    def test_activity_within_7_days_scores_15(self):
        result = process_lead({"last_activity_date": DATE_3_DAYS_AGO})
        assert result["score"] == 15

    def test_activity_within_30_days_scores_10(self):
        result = process_lead({"last_activity_date": DATE_15_DAYS_AGO})
        assert result["score"] == 10

    def test_activity_older_than_30_days_scores_0(self):
        result = process_lead({"last_activity_date": DATE_45_DAYS_AGO})
        assert result["score"] == 0

    def test_missing_activity_date_key_scores_0(self):
        assert process_lead({})["score"] == 0

    def test_none_activity_date_scores_0(self):
        assert process_lead({"last_activity_date": None})["score"] == 0

    def test_activity_at_7_day_boundary_scores_15(self):
        exactly_7 = (TODAY - timedelta(days=7)).strftime("%Y-%m-%d")
        result = process_lead({"last_activity_date": exactly_7})
        assert result["score"] == 15

    def test_activity_at_8_days_scores_10(self):
        eight_days = (TODAY - timedelta(days=8)).strftime("%Y-%m-%d")
        result = process_lead({"last_activity_date": eight_days})
        assert result["score"] == 10

    def test_activity_at_30_day_boundary_scores_10(self):
        exactly_30 = (TODAY - timedelta(days=30)).strftime("%Y-%m-%d")
        result = process_lead({"last_activity_date": exactly_30})
        assert result["score"] == 10

    def test_activity_at_31_days_scores_0(self):
        thirty_one = (TODAY - timedelta(days=31)).strftime("%Y-%m-%d")
        result = process_lead({"last_activity_date": thirty_one})
        assert result["score"] == 0


# ---------------------------------------------------------------------------
# Priority assignment
# ---------------------------------------------------------------------------


class TestAssignPriority:
    def test_score_0_is_low(self):
        assert assign_priority(0) == "low"

    def test_score_49_is_low(self):
        assert assign_priority(49) == "low"

    def test_score_50_is_medium(self):
        assert assign_priority(50) == "medium"

    def test_score_79_is_medium(self):
        assert assign_priority(79) == "medium"

    def test_score_80_is_high(self):
        assert assign_priority(80) == "high"

    def test_score_100_is_high(self):
        assert assign_priority(100) == "high"

    def test_high_threshold_constant_respected(self):
        assert assign_priority(HIGH_PRIORITY_THRESHOLD) == "high"

    def test_medium_threshold_constant_respected(self):
        assert assign_priority(MEDIUM_PRIORITY_THRESHOLD) == "medium"

    def test_one_below_medium_threshold_is_low(self):
        assert assign_priority(MEDIUM_PRIORITY_THRESHOLD - 1) == "low"

    def test_one_below_high_threshold_is_medium(self):
        assert assign_priority(HIGH_PRIORITY_THRESHOLD - 1) == "medium"


# ---------------------------------------------------------------------------
# Composite / integration scoring
# ---------------------------------------------------------------------------


class TestCompositeScore:
    def test_maximum_possible_score(self):
        """
        Expected breakdown:
          requested_demo=True    → +30
          employees=250          → +30  (201+ bracket)
          annual_revenue=5000000 → +25  ($1M+ bracket)
          industry=construction  → +25
          source=referral        → +20
          activity 3 days ago    → +15  (within 7 days)
          Total                  = 145
        """
        lead = {
            "company": "BigCo",
            "employees": 250,
            "annual_revenue": 5_000_000,
            "industry": "construction",
            "source": "referral",
            "requested_demo": True,
            "last_activity_date": DATE_3_DAYS_AGO,
        }
        result = process_lead(lead)
        assert result["score"] == 145
        assert result["priority"] == "high"

    def test_spec_example_lead(self):
        """
        The example from the project specification.
          employees=75    → +20  (51–200)
          revenue=1500000 → +25  ($1M+)
          construction    → +25
          referral        → +20
          demo=True       → +30
          activity 3d     → +15
          Total           = 135
        """
        lead = {
            "company": "Acme Construction",
            "employees": "75",
            "annual_revenue": "1500000",
            "industry": "construction",
            "source": "referral",
            "requested_demo": True,
            "last_activity_date": DATE_3_DAYS_AGO,
        }
        result = process_lead(lead)
        assert result["score"] == 135
        assert result["priority"] == "high"

    def test_zero_score_lead(self):
        result = process_lead({"company": "Ghost Inc"})
        assert result["score"] == 0
        assert result["priority"] == "low"

    def test_reasons_populated_for_scored_lead(self, full_lead):
        result = process_lead(full_lead)
        assert len(result["reasons"]) > 0

    def test_reasons_empty_for_zero_score_lead(self):
        result = process_lead({"company": "Ghost Inc"})
        assert result["reasons"] == []

    def test_company_name_preserved(self, full_lead):
        result = process_lead(full_lead)
        assert result["company"] == "Acme Construction"


# ---------------------------------------------------------------------------
# Normalisation edge cases
# ---------------------------------------------------------------------------


class TestNormalization:
    def test_missing_company_defaults_to_unknown(self):
        result = process_lead({})
        assert result["company"] == "Unknown"

    def test_none_company_defaults_to_unknown(self):
        result = process_lead({"company": None})
        assert result["company"] == "Unknown"

    def test_empty_string_company_defaults_to_unknown(self):
        result = process_lead({"company": ""})
        assert result["company"] == "Unknown"

    def test_string_employees_coerced_to_int(self):
        from_str = process_lead({"employees": "50"})
        from_int = process_lead({"employees": 50})
        assert from_str["score"] == from_int["score"]

    def test_string_revenue_coerced(self):
        from_str = process_lead({"annual_revenue": "1000000"})
        from_num = process_lead({"annual_revenue": 1_000_000})
        assert from_str["score"] == from_num["score"]

    def test_invalid_revenue_string_treated_as_missing(self):
        invalid = process_lead({"annual_revenue": "not-a-number"})
        missing = process_lead({})
        assert invalid["score"] == missing["score"]

    def test_invalid_employees_string_treated_as_zero(self):
        invalid = process_lead({"employees": "many"})
        zero = process_lead({"employees": 0})
        assert invalid["score"] == zero["score"]

    def test_industry_normalised_to_lowercase(self):
        upper = process_lead({"industry": "FINANCE"})
        lower = process_lead({"industry": "finance"})
        assert upper["score"] == lower["score"]

    def test_industry_leading_trailing_whitespace_stripped(self):
        spaced = process_lead({"industry": "  construction  "})
        clean = process_lead({"industry": "construction"})
        assert spaced["score"] == clean["score"]

    def test_empty_string_industry_scores_0(self):
        empty = process_lead({"industry": ""})
        missing = process_lead({})
        assert empty["score"] == missing["score"]

    def test_empty_string_source_scores_0(self):
        empty = process_lead({"source": ""})
        missing = process_lead({})
        assert empty["score"] == missing["score"]


# ---------------------------------------------------------------------------
# Boundary value parametrised tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("employees, expected_score", [
    (0,   0),
    (1,   5),
    (10,  5),
    (11,  10),
    (50,  10),
    (51,  20),
    (200, 20),
    (201, 30),
])
def test_employee_score_boundaries(employees, expected_score):
    assert process_lead({"employees": employees})["score"] == expected_score


@pytest.mark.parametrize("revenue, expected_score", [
    (99_999,    5),
    (100_000,   15),
    (999_999,   15),
    (1_000_000, 25),
    (1_500_000, 25),
])
def test_revenue_score_boundaries(revenue, expected_score):
    assert process_lead({"annual_revenue": revenue})["score"] == expected_score


@pytest.mark.parametrize("score, expected_priority", [
    (0,   "low"),
    (49,  "low"),
    (50,  "medium"),
    (79,  "medium"),
    (80,  "high"),
    (100, "high"),
])
def test_priority_score_boundaries(score, expected_priority):
    assert assign_priority(score) == expected_priority


# ---------------------------------------------------------------------------
# Sorting behaviour
# ---------------------------------------------------------------------------


class TestSorting:
    def _make_high(self, company: str) -> dict:
        return {
            "company": company,
            "employees": 201,
            "annual_revenue": 2_000_000,
            "industry": "construction",
            "source": "referral",
            "requested_demo": True,
            "last_activity_date": DATE_3_DAYS_AGO,
        }

    def _make_medium(self, company: str) -> dict:
        return {
            "company": company,
            "employees": 51,
            "industry": "finance",
            "source": "inbound",
        }

    def _make_low(self, company: str) -> dict:
        return {"company": company}

    def test_high_before_medium(self):
        leads = [self._make_medium("MediumCo"), self._make_high("HighCo")]
        results = process_leads(leads)
        assert results[0]["company"] == "HighCo"

    def test_high_before_low(self):
        leads = [self._make_low("LowCo"), self._make_high("HighCo")]
        results = process_leads(leads)
        assert results[0]["company"] == "HighCo"
        assert results[-1]["company"] == "LowCo"

    def test_medium_before_low(self):
        leads = [self._make_low("LowCo"), self._make_medium("MediumCo")]
        results = process_leads(leads)
        assert results[0]["company"] == "MediumCo"
        assert results[-1]["company"] == "LowCo"

    def test_full_priority_order_high_medium_low(self):
        leads = [
            self._make_low("LowCo"),
            self._make_high("HighCo"),
            self._make_medium("MediumCo"),
        ]
        results = process_leads(leads)
        priorities = [r["priority"] for r in results]
        assert priorities[0] == "high"
        assert priorities[1] == "medium"
        assert priorities[2] == "low"

    def test_same_priority_sorted_by_score_descending(self):
        """Within a tier, the lead with a higher score must come first."""
        leads = [
            {"company": "LowerScore", "employees": 11},   # score = 10 (low priority)
            {"company": "HigherScore", "employees": 51},  # score = 20 (low priority)
        ]
        results = process_leads(leads)
        assert results[0]["company"] == "HigherScore"
        assert results[1]["company"] == "LowerScore"

    def test_three_leads_descending_score_within_priority(self):
        leads = [
            {"company": "Score10", "employees": 11},    # +10
            {"company": "Score30", "employees": 201},   # +30
            {"company": "Score20", "employees": 51},    # +20
        ]
        results = process_leads(leads)
        assert results[0]["company"] == "Score30"
        assert results[1]["company"] == "Score20"
        assert results[2]["company"] == "Score10"

    def test_empty_input_returns_empty_list(self):
        assert process_leads([]) == []

    def test_single_lead_list(self, full_lead):
        results = process_leads([copy.deepcopy(full_lead)])
        assert len(results) == 1
        assert results[0]["priority"] == "high"

    def test_stable_ordering_with_equal_scores(self):
        """Repeated calls on identical data must produce the same order."""
        leads = [
            {"company": "Alpha", "employees": 11},
            {"company": "Beta", "employees": 11},
            {"company": "Gamma", "employees": 11},
        ]
        r1 = process_leads(copy.deepcopy(leads))
        r2 = process_leads(copy.deepcopy(leads))
        assert [r["company"] for r in r1] == [r["company"] for r in r2]


# ---------------------------------------------------------------------------
# Input safety
# ---------------------------------------------------------------------------


class TestInputSafety:
    def test_process_lead_does_not_mutate_input_dict(self):
        original = {
            "company": "SafeCo",
            "employees": "50",
            "annual_revenue": "500000",
            "industry": "construction",
            "source": "referral",
            "requested_demo": True,
            "last_activity_date": DATE_3_DAYS_AGO,
        }
        snapshot = copy.deepcopy(original)
        process_lead(original)
        assert original == snapshot, "process_lead must not modify the caller's dict"

    def test_process_leads_does_not_reorder_input_list(self):
        leads = [
            {
                "company": "Zebra Inc",
                "employees": 201,
                "annual_revenue": 2_000_000,
                "industry": "construction",
                "source": "referral",
                "requested_demo": True,
                "last_activity_date": DATE_3_DAYS_AGO,
            },
            {"company": "Alpha LLC"},
        ]
        original_order = [lead["company"] for lead in leads]
        process_leads(leads)
        assert [lead["company"] for lead in leads] == original_order, (
            "process_leads must not reorder the caller's list"
        )

    def test_process_leads_does_not_mutate_input_dicts(self):
        leads = [
            {"company": "SafeCo", "employees": "75", "annual_revenue": "500000"},
        ]
        snapshot = copy.deepcopy(leads)
        process_leads(leads)
        assert leads == snapshot, "process_leads must not modify the caller's dicts"
