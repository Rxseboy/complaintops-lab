"""Regression test: gold summary scrubbing removes PII patterns before persistence."""

from __future__ import annotations

from complaintops.extraction import scrub_gold
from complaintops.redaction import pii_counts


def test_scrub_gold_removes_pii_from_summary_and_fields():
    raw = {
        "alleged_issue_summary": "Email alice@example.com, SSN 123-45-6789, account 12345678901.",
        "alleged_issue_category": "other",
        "dates": [{"value": "2025-12-01", "span_text": "December 1, 2025"}],
        "amounts": [{"value": 100.0, "currency": "USD", "span_text": "$100.00"}],
        "companies_mentioned": [{"value": "Bank", "span_text": "Bank"}],
        "relief_requested": [],
        "chronology": [],
        "evidence_spans": ["alice@example.com"],
    }
    cleaned = scrub_gold(raw)
    assert "[REDACTED]" in cleaned["alleged_issue_summary"]
    counts = pii_counts(cleaned["alleged_issue_summary"])
    assert not any(counts.values()), counts
    assert "alice@example.com" not in cleaned["alleged_issue_summary"]
    assert "123-45-6789" not in cleaned["alleged_issue_summary"]
    assert "12345678901" not in cleaned["alleged_issue_summary"]
    assert "alice@example.com" not in str(cleaned)
