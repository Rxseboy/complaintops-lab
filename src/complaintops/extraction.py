"""Qwen2.5-1.5B-Instruct GGUF extraction prompt/parse/verify + scripted reference annotator."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from .normalize import normalize_narrative
from .redaction import scrub_text
from .schemas import Extraction
from .spaneval import (
    CATEGORIES,
    RELIEF_TYPES,
    normalize_amount,
    normalize_company,
    normalize_date,
    verify_extraction,
)

SYSTEM_PROMPT = (
    "You extract verifiable evidence from a consumer complaint narrative. "
    "Return ONLY one JSON object (no markdown, no commentary) with exactly these keys:\n"
    '{"alleged_issue_summary": string <= 120 chars, '
    '"alleged_issue_category": one of "credit_reporting","debt_collection","credit_card",'
    '"checking_savings","money_transfer","other", '
    '"dates": [{"value": "YYYY-MM-DD or YYYY-MM or YYYY", "span_text": "exact quote"}], '
    '"amounts": [{"value": number, "currency": "USD", "span_text": "exact quote"}], '
    '"companies_mentioned": [{"value": "company name", "span_text": "exact quote"}], '
    '"relief_requested": [{"value": "correction|deletion|refund|investigation|response|other", '
    '"span_text": "exact quote"}], '
    '"chronology": [{"value": "short event", "span_text": "exact quote"}]}\n'
    "Rules:\n"
    "- span_text MUST be copied character-for-character from the narrative, preserving exact capitalization and punctuation; "
    "never paraphrase, merge, or add words. If you cannot copy an exact substring, omit that item.\n"
    "- dates: only explicit calendar dates that contain a 4-digit year (e.g. 03/14/2024, March 14, 2024, March 2024, 2024). "
    "If the narrative has no 4-digit year next to a month or in a full date, return dates: []. "
    "Never use 'recently', durations ('2 years'), ages, or bare numbers. value must match span_text.\n"
    "- amounts: only monetary amounts written with '$'; value is a JSON number equal to the amount in span_text.\n"
    "- companies_mentioned: span_text must be the company/bank text exactly as written in the narrative with the same capitalization; "
    "value is the canonical name.\n"
    "- relief_requested: only when the narrative explicitly asks for a remedy; span_text must contain words like "
    "'remove', 'delete', 'correct', 'update', 'refund', 'reimburse', 'investigate', 'validate', 'respond', or 'explain'. "
    "Otherwise return [].\n"
    "- chronology: always return [].\n"
    "- Use [] for every empty list; never invent facts; no extra keys.\n"
    'Example narrative: "On 03/14/2024 I disputed a $120.00 charge with Acme Bank and asked them to remove it."\n'
    'Example output: {"alleged_issue_summary":"Dispute over a $120.00 charge with Acme Bank",'
    '"alleged_issue_category":"credit_card",'
    '"dates":[{"value":"2024-03-14","span_text":"03/14/2024"}],'
    '"amounts":[{"value":120.0,"currency":"USD","span_text":"$120.00"}],'
    '"companies_mentioned":[{"value":"Acme Bank","span_text":"Acme Bank"}],'
    '"relief_requested":[{"value":"deletion","span_text":"remove"}],'
    '"chronology":[]}'
)


def build_messages(narrative: str) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "Narrative:\n" + narrative},
    ]


def extract_json_object(text: str) -> dict[str, Any] | None:
    s = (text or "").strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s)
        s = re.sub(r"\s*```$", "", s)
    start = s.find("{")
    end = s.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        obj = json.loads(s[start : end + 1])
    except json.JSONDecodeError:
        return None
    return obj if isinstance(obj, dict) else None


def validate_extraction_obj(obj: dict[str, Any]) -> tuple[bool, str, dict[str, Any] | None]:
    """Strict fixed-schema validation (extra keys/invalid enum/types fail)."""
    try:
        model = Extraction.model_validate(obj)
    except ValidationError as exc:
        return False, str(exc.errors()[:2]), None
    data = model.model_dump()
    return True, "", data


def canonicalize_extraction(extraction: dict[str, Any], narrative: str) -> dict[str, Any]:
    """Normalize dates/amounts then filter via exact-span + value-consistency verification."""
    out = dict(extraction)
    for field in ("dates", "amounts", "companies_mentioned", "relief_requested", "chronology"):
        items = []
        for item in extraction.get(field) or []:
            it = dict(item)
            if field == "dates":
                it["value"] = normalize_date(str(it.get("value", ""))) or str(it.get("value", ""))
            if field == "amounts":
                it["currency"] = str(it.get("currency", "USD")).upper()
            items.append(it)
        out[field] = items
    return verify_extraction(out, narrative)


def scrub_gold(extraction: dict[str, Any]) -> dict[str, Any]:
    """Scrub PII patterns from gold string fields before persisting gold labels."""
    out = dict(extraction)
    out["alleged_issue_summary"] = scrub_text(str(out.get("alleged_issue_summary", "")))
    for field in ("dates", "amounts", "companies_mentioned", "relief_requested", "chronology"):
        items = []
        for item in out.get(field) or []:
            it = dict(item)
            for key, val in it.items():
                if isinstance(val, str):
                    it[key] = scrub_text(val)
            items.append(it)
        out[field] = items
    out["evidence_spans"] = [scrub_text(str(s)) for s in (out.get("evidence_spans") or [])]
    return out


# ---------------------------------------------------------------------------
# Scripted reference annotator (single-annotator builder rule-assisted labels)
# ---------------------------------------------------------------------------

_DATE_PATTERNS = [
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{4}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}\b",
        re.IGNORECASE,
    ),
]
_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        [
            "january",
            "february",
            "march",
            "april",
            "may",
            "june",
            "july",
            "august",
            "september",
            "october",
            "november",
            "december",
        ]
    )
}
_AMOUNT_RE = re.compile(r"\$\s?\d[\d,]*(?:\.\d{1,2})?")
_COMPANIES = [
    "Equifax",
    "Experian",
    "TransUnion",
    "Bank of America",
    "Chase",
    "JPMorgan",
    "Wells Fargo",
    "Citibank",
    "Citi",
    "Capital One",
    "Synchrony",
    "Discover",
    "American Express",
    "Amex",
    "Navient",
    "Nelnet",
    "Sallie Mae",
    "Portfolio Recovery",
    "Midland Credit",
    "Resurgent",
    "LVNV",
    "Credit Karma",
    "LexisNexis",
    "USAA",
    "Navy Federal",
    "Ally",
    "Barclays",
    "U.S. Bank",
    "PNC",
    "Truist",
    "OneMain",
    "Affirm",
    "Klarna",
    "SoFi",
    "Upstart",
    "Prosper",
    "LendingClub",
]
_COMPANY_PATTERNS = [(c, re.compile(r"\b" + re.escape(c) + r"\b", re.IGNORECASE)) for c in _COMPANIES]
_CATEGORY_CUES = {
    "credit_reporting": [
        "credit report",
        "credit bureau",
        "credit reporting",
        "equifax",
        "experian",
        "transunion",
        "dispute",
        "inquir",
        "credit file",
    ],
    "debt_collection": [
        "debt collector",
        "collection",
        "collector",
        "validate the debt",
        "validation of debt",
        "garnish",
        "creditor",
    ],
    "credit_card": ["credit card", "chargeback", "card issuer", "billing statement", "card account"],
    "checking_savings": [
        "checking",
        "savings",
        "bank account",
        "overdraft",
        "ach",
        "deposit",
        "wire transfer",
        "debit card",
    ],
    "money_transfer": [
        "money transfer",
        "zelle",
        "western union",
        "moneygram",
        "cash app",
        "venmo",
        "remittance",
        "send money",
    ],
}
_RELIEF_CUES = {
    "deletion": ["delete", "deletion", "remove", "removal", "suppress", "erase"],
    "correction": ["correct", "correction", "fix", "update", "accurate", "amend"],
    "refund": ["refund", "reimburse", "money back", "recredit", "credit back"],
    "investigation": ["investigate", "investigation", "verify", "verification", "validation"],
    "response": ["respond", "response", "explain", "explanation", "letter"],
}


def _norm_date_span(span: str) -> str:
    s = span.strip().replace(",", "")
    for fmt in ("%m/%d/%Y", "%Y-%m-%d", "%B %d %Y", "%B %Y"):
        try:
            import datetime as dt

            return dt.datetime.strptime(" ".join(s.split()), fmt).strftime(
                "%Y-%m-%d" if "%d" in fmt else "%Y-%m"
            )
        except ValueError:
            continue
    m = re.match(r"([A-Za-z]+)\s+(\d{4})", s)
    if m and m.group(1).lower() in _MONTHS:
        return f"{m.group(2)}-{_MONTHS[m.group(1).lower()]:02d}"
    return normalize_date(span) or span


def annotate_reference(narrative: str) -> dict[str, Any]:
    """Deterministic rule-assisted reference annotation (single-annotator limitation disclosed)."""
    text = narrative
    low = text.lower()
    # category by cue counts (ties -> enum order)
    best_cat, best_hits = "other", 0
    for cat in CATEGORIES[:-1]:
        hits = sum(low.count(c) for c in _CATEGORY_CUES.get(cat, []))
        if hits > best_hits:
            best_cat, best_hits = cat, hits
    dates: list[dict[str, str]] = []
    seen_dates: set[str] = set()
    for pat in _DATE_PATTERNS:
        for date_match in pat.finditer(text):
            span = date_match.group(0)
            val = _norm_date_span(span)
            if val and val not in seen_dates:
                seen_dates.add(val)
                dates.append({"value": val, "span_text": span})
            if len(dates) >= 8:
                break
        if len(dates) >= 8:
            break
    amounts: list[dict[str, Any]] = []
    seen_amt: set[str] = set()
    for amt_match in _AMOUNT_RE.finditer(text):
        span = amt_match.group(0)
        amount_val = float(span.replace("$", "").replace(",", "").strip())
        key = normalize_amount(amount_val)
        if key not in seen_amt:
            seen_amt.add(key)
            amounts.append({"value": round(amount_val, 2), "currency": "USD", "span_text": span})
        if len(amounts) >= 8:
            break
    companies: list[dict[str, str]] = []
    seen_comp: set[str] = set()
    for name, pat in _COMPANY_PATTERNS:
        comp_match = pat.search(text)
        if comp_match:
            norm = normalize_company(name)
            if norm and norm not in seen_comp:
                seen_comp.add(norm)
                companies.append({"value": name, "span_text": comp_match.group(0)})
        if len(companies) >= 8:
            break
    relief: list[dict[str, str]] = []
    seen_relief: set[str] = set()
    for label, cues in _RELIEF_CUES.items():
        for cue in cues:
            relief_match = re.search(r"\b" + re.escape(cue) + r"\w*", text, re.IGNORECASE)
            if relief_match and label not in seen_relief:
                seen_relief.add(label)
                relief.append({"value": label, "span_text": relief_match.group(0)})
                break
        if len(relief) >= 5:
            break
    summary = scrub_text(" ".join(text.split())[:160])
    return {
        "alleged_issue_summary": summary,
        "alleged_issue_category": best_cat,
        "dates": dates,
        "amounts": amounts,
        "companies_mentioned": companies,
        "relief_requested": relief,
        "chronology": [],
    }


def regex_baseline(narrative: str) -> dict[str, Any]:
    """Simple keyword/regex baseline on the same schema for comparison with the LLM."""
    text = narrative
    low = text.lower()
    cat = "other"
    for c, cues in _CATEGORY_CUES.items():
        if any(k in low for k in cues):
            cat = c
            break
    dates, amounts, companies, relief = [], [], [], []
    for pat in _DATE_PATTERNS:
        m = pat.search(text)
        if m:
            dates.append({"value": _norm_date_span(m.group(0)), "span_text": m.group(0)})
            break
    m = _AMOUNT_RE.search(text)
    if m:
        span = m.group(0)
        amounts.append(
            {
                "value": round(float(span.replace("$", "").replace(",", "").strip()), 2),
                "currency": "USD",
                "span_text": span,
            }
        )
    for name, pat in _COMPANY_PATTERNS:
        mm = pat.search(text)
        if mm:
            companies.append({"value": name, "span_text": mm.group(0)})
            break
    for label, cues in _RELIEF_CUES.items():
        for cue in cues:
            mm = re.search(r"\b" + re.escape(cue) + r"\w*", text, re.IGNORECASE)
            if mm:
                relief.append({"value": label, "span_text": mm.group(0)})
                break
        if relief:
            break
    return {
        "alleged_issue_summary": " ".join(text.split())[:160],
        "alleged_issue_category": cat,
        "dates": dates,
        "amounts": amounts,
        "companies_mentioned": companies,
        "relief_requested": relief,
        "chronology": [],
    }


__all__ = [
    "RELIEF_TYPES",
    "SYSTEM_PROMPT",
    "annotate_reference",
    "build_messages",
    "canonicalize_extraction",
    "extract_json_object",
    "normalize_narrative",
    "regex_baseline",
    "validate_extraction_obj",
]
