"""Conservative PII scanning, scrubbing, and demo excerpt truncation.

No raw narratives are ever logged or written by these helpers; callers get counts
and scrubbed excerpts only.
"""

from __future__ import annotations

import re
from typing import Any

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)
_SSN_RE = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?(?:\(\d{3}\)|\d{3})[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)")
_LONG_DIGIT_RE = re.compile(r"(?<!\d)\d{7,}(?!\d)")
_ACCOUNT_RE = re.compile(
    r"(?i)\b(?:account|acct|routing|iban|card)\s*(?:number|no\.?|#)?\s*[:#-]?\s*[A-Za-z0-9-]{4,}"
)
_ZIP5_RE = re.compile(r"(?<!\d)\d{5}(?:-\d{4})?(?!\d)")
_MASK_RE = re.compile(r"X{2,}")

SCRUB_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("email", _EMAIL_RE),
    ("url", _URL_RE),
    ("ssn", _SSN_RE),
    ("phone", _PHONE_RE),
    ("long_digit", _LONG_DIGIT_RE),
    ("account", _ACCOUNT_RE),
)

PII_CATEGORIES = ("email", "url", "ssn", "phone", "long_digit", "account", "zip5", "xxxx")


def pii_counts(text: str) -> dict[str, int]:
    """Return per-category match counts for one narrative (no text returned)."""
    t = text or ""
    return {
        "email": len(_EMAIL_RE.findall(t)),
        "url": len(_URL_RE.findall(t)),
        "ssn": len(_SSN_RE.findall(t)),
        "phone": len(_PHONE_RE.findall(t)),
        "long_digit": len(_LONG_DIGIT_RE.findall(t)),
        "account": len(_ACCOUNT_RE.findall(t)),
        "zip5": len(_ZIP5_RE.findall(t)),
        "xxxx": len(_MASK_RE.findall(t)),
    }


def has_xxxx(text: str) -> bool:
    return "XXXX" in (text or "")


def scrub_text(text: str) -> str:
    """Replace detectable PII patterns with [REDACTED]; leaves CFPB XXXX masks intact."""
    out = text or ""
    for _name, pattern in SCRUB_PATTERNS:
        out = pattern.sub("[REDACTED]", out)
    return out


def redact_for_demo(text: str, max_chars: int = 700) -> str:
    """Scrub PII, collapse whitespace, truncate to <= max_chars at a word boundary."""
    scrubbed = scrub_text(text or "")
    compact = " ".join(scrubbed.split())
    if len(compact) <= max_chars:
        return compact
    cut = compact[: max_chars - 1]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip() + "…"


def scan_excerpt_for_pii(excerpt: str) -> dict[str, int]:
    """Scan a scrubbed excerpt; used by tests to verify demo/fixture hygiene."""
    return pii_counts(excerpt)


def summarize_scan(counts_by_category: dict[str, int], total_texts: int) -> dict[str, Any]:
    return {
        "texts_scanned": total_texts,
        "category_totals": counts_by_category,
        "texts_with_any": None,
    }
