"""Exact-span verification, extraction schema validation, and field-level F1."""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

from .normalize import normalize_ws

CATEGORIES = (
    "credit_reporting",
    "debt_collection",
    "credit_card",
    "checking_savings",
    "money_transfer",
    "other",
)
RELIEF_TYPES = ("correction", "deletion", "refund", "investigation", "response", "other")


def span_grounded(span: str, narrative: str) -> bool:
    """True iff span is an exact substring after whitespace normalization only."""
    s = normalize_ws(span)
    if not s:
        return False
    return s in normalize_ws(narrative)


def _value_supported(field: str, item: dict[str, Any]) -> bool:
    """Lightweight span/value consistency check (date, amount, company, relief)."""
    span = normalize_ws(str(item.get("span_text", ""))).lower()
    if not span:
        return False
    if field == "amounts":
        try:
            val = float(item.get("value", 0.0))
        except (TypeError, ValueError):
            return False
        mnum = re.search(r"-?\d[\d,]*(?:\.\d+)?", span)
        if not mnum:
            return False
        try:
            parsed = float(mnum.group(0).replace(",", ""))
        except ValueError:
            return False
        return abs(parsed - val) <= 0.01 + 1e-9
    if field == "dates":
        v = normalize_date(str(item.get("value", ""))) or str(item.get("value", ""))
        parts = v.split("-")
        months = {
            "01": "january",
            "02": "february",
            "03": "march",
            "04": "april",
            "05": "may",
            "06": "june",
            "07": "july",
            "08": "august",
            "09": "september",
            "10": "october",
            "11": "november",
            "12": "december",
        }
        if len(parts) == 3:
            yy, mm, dd = parts
            has_m = mm in span or months.get(mm, mm) in span or str(int(mm)) in span
            has_d = dd in span or str(int(dd)) in span
            return yy in span and has_m and has_d
        if len(parts) == 2:
            yy, mm = parts
            return yy in span and (mm in span or months.get(mm, mm) in span or str(int(mm)) in span)
        return v in span
    if field == "companies_mentioned":
        toks = [t for t in normalize_company(str(item.get("value", ""))).split() if len(t) >= 3]
        return any(t in span for t in toks)
    if field == "relief_requested":
        v = str(item.get("value", "")).strip().lower()
        cues = {
            "deletion": ("delet", "remov", "suppress", "purge", "erase"),
            "correction": ("correct", "fix", "update", "accurate", "dispute", "amend"),
            "refund": ("refund", "reimburse", "money back", "recredit", "credit back"),
            "investigation": ("investigat", "verif", "validation", "validate"),
            "response": ("respond", "response", "answer", "letter", "explain"),
            "other": (),
        }
        if v == "other":
            return True
        return any(c in span for c in cues.get(v, ()))
    return True


def verify_extraction(extraction: dict[str, Any], narrative: str) -> dict[str, Any]:
    """Filter extraction fields against the narrative; return grounded copy + counts.

    Ungrounded or value-inconsistent items are removed and recorded in unsupported_fields.
    Does not mutate input.
    """
    out: dict[str, Any] = {
        "alleged_issue_summary": extraction.get("alleged_issue_summary", ""),
        "alleged_issue_category": extraction.get("alleged_issue_category", "other"),
        "dates": [],
        "amounts": [],
        "companies_mentioned": [],
        "relief_requested": [],
        "chronology": [],
    }
    unsupported: list[dict[str, Any]] = []
    fields_total = 0
    grounded = 0
    list_fields = ("dates", "amounts", "companies_mentioned", "relief_requested", "chronology")
    for fname in list_fields:
        items = extraction.get(fname) or []
        for item in items:
            if not isinstance(item, dict):
                unsupported.append({"field": fname, "reason": "not_object"})
                continue
            span = str(item.get("span_text", ""))
            fields_total += 1
            if not span_grounded(span, narrative):
                unsupported.append({"field": fname, "value": item.get("value"), "reason": "ungrounded_span"})
            elif not _value_supported(fname, item):
                unsupported.append(
                    {"field": fname, "value": item.get("value"), "reason": "value_contradicts_span"}
                )
            else:
                grounded += 1
                out[fname].append(item)
    return {
        "extraction": out,
        "fields_total": fields_total,
        "grounded": grounded,
        "ungrounded": fields_total - grounded,
        "span_grounding_rate": grounded / fields_total if fields_total else 1.0,
        "unsupported_fields": unsupported,
    }


def normalize_date(value: str) -> str | None:
    """Canonical date at annotated granularity: YYYY-MM-DD, YYYY-MM, or YYYY."""
    v = str(value or "").strip()
    if not v:
        return None
    for fmt, out in (
        ("%Y-%m-%d", "%Y-%m-%d"),
        ("%m/%d/%Y", "%Y-%m-%d"),
        ("%m/%d/%y", "%Y-%m-%d"),
        ("%Y/%m/%d", "%Y-%m-%d"),
    ):
        try:
            return dt.datetime.strptime(v, fmt).strftime(out)
        except ValueError:
            continue
    m = re.fullmatch(r"(\d{4})-(\d{2})", v)
    if m:
        return f"{m.group(1)}-{m.group(2)}"
    m = re.fullmatch(r"(\d{4})", v)
    if m:
        return m.group(1)
    mm = re.fullmatch(r"(\d{1,2})/(\d{4})", v)
    if mm:
        return f"{mm.group(2)}-{int(mm.group(1)):02d}"
    return v.lower()


def normalize_amount(value: Any, currency: str = "USD") -> str:
    try:
        num = round(float(value), 2)
    except (TypeError, ValueError):
        num = 0.0
    return f"{num:.2f} {str(currency or 'USD').upper()}"


def normalize_company(value: str) -> str:
    s = re.sub(r"[^a-z0-9 ]+", " ", str(value or "").lower())
    s = re.sub(r"\b(inc|llc|corp|corporation|company|co|na|n a)\b", " ", s)
    return " ".join(s.split())


def _values_for_match(field: str, item: dict[str, Any]) -> list[str]:
    if field == "dates":
        v = normalize_date(str(item.get("value", "")))
        return [v] if v else []
    if field == "amounts":
        return [normalize_amount(item.get("value"), str(item.get("currency", "USD")))]
    if field == "companies_mentioned":
        v = normalize_company(str(item.get("value", "")))
        return [v] if v else []
    if field == "relief_requested":
        v = str(item.get("value", "")).strip().lower()
        return [v] if v else []
    return []


def extraction_value_sets(extraction: dict[str, Any]) -> dict[str, set[str]]:
    sets: dict[str, set[str]] = {
        "alleged_issue_category": {str(extraction.get("alleged_issue_category", "other")).strip().lower()},
        "dates": set(),
        "amounts": set(),
        "companies_mentioned": set(),
        "relief_requested": set(),
    }
    for field in ("dates", "amounts", "companies_mentioned", "relief_requested"):
        for item in extraction.get(field) or []:
            if isinstance(item, dict):
                for v in _values_for_match(field, item):
                    sets[field].add(v)
    return sets


F1_FIELDS = ("alleged_issue_category", "dates", "amounts", "companies_mentioned", "relief_requested")


def field_scores(gold_list: list[dict[str, Any]], pred_list: list[dict[str, Any]]) -> dict[str, Any]:
    """Micro field-level P/R/F1 against gold extractions (aligned lists)."""
    counts = {f: {"tp": 0, "fp": 0, "fn": 0} for f in F1_FIELDS}
    for gold, pred in zip(gold_list, pred_list, strict=True):
        gs = extraction_value_sets(gold)
        ps = extraction_value_sets(pred)
        for f in F1_FIELDS:
            g = gs[f]
            p = ps[f]
            tp = len(g & p)
            counts[f]["tp"] += tp
            counts[f]["fp"] += len(p - g)
            counts[f]["fn"] += len(g - p)
    per_field: dict[str, dict[str, float]] = {}
    tot_tp = tot_fp = tot_fn = 0
    for f in F1_FIELDS:
        tp, fp, fn = counts[f]["tp"], counts[f]["fp"], counts[f]["fn"]
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        per_field[f] = {
            "precision": prec,
            "recall": rec,
            "f1": f1,
            "tp": float(tp),
            "fp": float(fp),
            "fn": float(fn),
            "support": float(tp + fn),
        }
        tot_tp += tp
        tot_fp += fp
        tot_fn += fn
    micro_p = tot_tp / (tot_tp + tot_fp) if tot_tp + tot_fp else 0.0
    micro_r = tot_tp / (tot_tp + tot_fn) if tot_tp + tot_fn else 0.0
    micro_f1 = 2 * micro_p * micro_r / (micro_p + micro_r) if micro_p + micro_r else 0.0
    return {
        "field_micro_f1": micro_f1,
        "field_micro_precision": micro_p,
        "field_micro_recall": micro_r,
        "per_field": per_field,
    }
