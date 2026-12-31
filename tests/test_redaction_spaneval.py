"""Redaction, PII hygiene, and span grounding tests."""

from __future__ import annotations

import pytest

from complaintops.extraction import (
    canonicalize_extraction,
    extract_json_object,
    validate_extraction_obj,
)
from complaintops.redaction import has_xxxx, pii_counts, redact_for_demo, scrub_text
from complaintops.spaneval import (
    F1_FIELDS,
    field_scores,
    span_grounded,
    verify_extraction,
)


def test_pii_counts_and_scrub():
    text = "Email me at user@example.com, call 555-123-4567, account number 12345678901, SSN 123-45-6789."
    counts = pii_counts(text)
    assert counts["email"] == 1 and counts["ssn"] == 1 and counts["phone"] >= 1 and counts["account"] == 1
    scrubbed = scrub_text(text)
    for cat in ("email", "ssn", "phone", "long_digit", "account"):
        assert pii_counts(scrubbed)[cat] == 0


def test_redact_for_demo_scubs_and_truncates():
    text = "contact alice@example.com about 9876543210 and 999-88-7777 now " + ("filler " * 300)
    out = redact_for_demo(text, 700)
    assert len(out) <= 700
    assert "alice@example.com" not in out
    assert "999-88-7777" not in out
    assert out.endswith("…")
    assert not has_xxxx(out)
    assert redact_for_demo("short text", 700) == "short text"


def test_span_grounding_whitespace_normalized():
    narr = "I called on December 5, 2025 about a $120.00 fee."
    assert span_grounded("  December 5, 2025  ", narr)
    assert span_grounded("$120.00", narr)
    assert not span_grounded("June 1, 2020", narr)


def test_verify_extraction_filters_ungrounded_and_value_contradiction():
    narr = "On 12/05/2025 I was charged $120.00."
    extraction = {
        "alleged_issue_summary": "fee disputed",
        "alleged_issue_category": "other",
        "dates": [
            {"span_text": "12/05/2025", "value": "2025-12-05"},
            {"span_text": "June 1, 2020", "value": "2020-06-01"},
        ],
        "amounts": [{"span_text": "$120.00", "value": "250.00", "currency": "USD"}],
        "companies_mentioned": [],
        "relief_requested": [],
        "chronology": [],
    }
    out = verify_extraction(extraction, narr)
    assert out["fields_total"] == 3
    assert out["grounded"] == 1
    assert out["ungrounded"] == 2
    assert out["span_grounding_rate"] == pytest.approx(1 / 3)
    reasons = [u["reason"] for u in out["unsupported_fields"]]
    assert reasons == ["ungrounded_span", "value_contradicts_span"]
    assert len(out["extraction"]["dates"]) == 1


def test_canonicalize_normalizes_dates_and_keeps_grounding():
    narr = "I paid on 12/05/2025."
    extraction = {
        "alleged_issue_summary": "payment",
        "alleged_issue_category": "other",
        "dates": [{"span_text": "12/05/2025", "value": "12/05/2025"}],
        "amounts": [],
        "companies_mentioned": [],
        "relief_requested": [],
        "chronology": [],
    }
    out = canonicalize_extraction(extraction, narr)
    assert out["extraction"]["dates"][0]["value"] == "2025-12-05"
    assert out["fields_total"] == 1 and out["grounded"] == 1


def test_strict_schema_validation():
    good = {
        "alleged_issue_summary": "x",
        "alleged_issue_category": "other",
        "dates": [],
        "amounts": [],
        "companies_mentioned": [],
        "relief_requested": [],
        "chronology": [],
    }
    ok, err, parsed = validate_extraction_obj(good)
    assert ok and err == "" and parsed is not None
    ok2, err2, _ = validate_extraction_obj({**good, "sneaky": 1})
    assert not ok2 and "sneaky" in err2
    ok3, err3, _ = validate_extraction_obj({**good, "alleged_issue_category": "not_a_category"})
    assert not ok3 and "category" in err3


def test_extract_json_object_and_f1():
    obj = extract_json_object('Here is the answer:\n```json\n{"a": 1}\n```')
    assert obj == {"a": 1}
    gold = [
        {
            "alleged_issue_category": "other",
            "dates": [],
            "amounts": [{"value": "120.00"}],
            "companies_mentioned": [],
            "relief_requested": [],
        }
    ]
    pred = [
        {
            "alleged_issue_category": "other",
            "dates": [],
            "amounts": [{"value": "120.00"}, {"value": "999.00"}],
            "companies_mentioned": [],
            "relief_requested": [],
        }
    ]
    scores = field_scores(gold, pred)
    assert set(scores["per_field"].keys()) == set(F1_FIELDS)
    assert 0 < scores["field_micro_f1"] < 1
