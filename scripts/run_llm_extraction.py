"""Gold-set Qwen2.5-1.5B-Instruct GGUF extraction with exact-span verification and failure taxonomy."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from complaintops.config import artifact_dir, seed
from complaintops.data import load_base
from complaintops.extraction import (
    annotate_reference,
    build_messages,
    canonicalize_extraction,
    extract_json_object,
    regex_baseline,
    validate_extraction_obj,
)
from complaintops.redaction import pii_counts, redact_for_demo, scrub_text
from complaintops.spaneval import F1_FIELDS, field_scores

MODELS_DIR = artifact_dir() / "models"
METRICS_DIR = artifact_dir() / "metrics"
GOLD_DIR = Path("data/gold")
GGUF_REPO = "Qwen/Qwen2.5-1.5B-Instruct-GGUF"
GGUF_REV = "91cad51170dc346986eccefdc2dd33a9da36ead9"
GGUF_FILE = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_ID = "Qwen/Qwen2.5-1.5B-Instruct"
MODEL_REV = "989aa7980e4cf806f80c7fef2b1adb7bc71aa306"
MAX_INPUT_TOKENS = 1500
MAX_NEW_TOKENS = 520


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _update_json(path: Path, section: str, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    cur: dict[str, Any] = {}
    if path.exists():
        cur = json.loads(path.read_text(encoding="utf-8"))
    cur[section] = data
    path.write_text(json.dumps(cur, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")


def _empty_extraction() -> dict[str, Any]:
    return {
        "alleged_issue_summary": "",
        "alleged_issue_category": "other",
        "dates": [],
        "amounts": [],
        "companies_mentioned": [],
        "relief_requested": [],
        "chronology": [],
    }


def _truncate_tokens(llm: Any, text: str, max_tokens: int) -> tuple[str, int]:
    tokens = llm.tokenize(text.encode("utf-8"), add_bos=False)
    if len(tokens) <= max_tokens:
        return text, len(tokens)
    cut = llm.detokenize(tokens[:max_tokens])
    out = cut.decode("utf-8", errors="ignore") if isinstance(cut, (bytes, bytearray)) else str(cut)
    return out, max_tokens


def _sample_gold(df_test: Any, n: int) -> Any:
    rng = np.random.default_rng(seed())
    sub = df_test.copy()
    sub["length_bin"] = np.where(
        sub["Consumer complaint narrative"].str.len() < 200,
        "<200",
        np.where(
            sub["Consumer complaint narrative"].str.len() < 500,
            "200-500",
            np.where(sub["Consumer complaint narrative"].str.len() < 1000, "500-1000", ">1000"),
        ),
    )
    vc = df_test["group_key"].value_counts()
    sub["dup_flag"] = np.where(sub["group_key"].map(vc) > 1, "exact_duplicate", "unique")
    products = sub["Product"].value_counts()
    top_products = list(products.index[:5])
    sub["prod_group"] = np.where(sub["Product"].isin(top_products), sub["Product"], "other")
    strata = sub.groupby(["prod_group", "length_bin"], observed=True)
    picks: list[int] = []
    strata_keys = sorted(strata.groups.keys(), key=str)
    # allocate proportional with min 3, then fill
    total = len(sub)
    for key in strata_keys:
        idx = strata.groups[key]
        want = max(3, int(round(n * len(idx) / total)))
        k = min(want, len(idx), max(0, n - len(picks)))
        if k > 0:
            picks.extend(rng.choice(idx.to_numpy(), size=k, replace=False).tolist())
        if len(picks) >= n:
            break
    if len(picks) < n:
        pool = sub.loc[~sub.index.isin(picks)]
        k = min(n - len(picks), len(pool))
        picks.extend(rng.choice(pool.index.to_numpy(), size=k, replace=False).tolist())
    return sub.loc[picks[:n]].copy()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=160)
    parser.add_argument("--samples", type=int, default=0, help="limit extraction to first N for smoke tests")
    parser.add_argument("--threads", type=int, default=10)
    parser.add_argument("--max-new-tokens", type=int, default=MAX_NEW_TOKENS)
    args = parser.parse_args()
    t0 = time.time()

    from llama_cpp import Llama

    gguf_path = MODELS_DIR / "gguf" / GGUF_FILE
    if not gguf_path.exists():
        raise FileNotFoundError(f"GGUF missing at {gguf_path}; download pinned model first")
    llm = Llama(
        model_path=str(gguf_path),
        n_ctx=4096,
        n_threads=args.threads,
        n_threads_batch=args.threads,
        seed=seed(),
        verbose=False,
    )

    cols = [
        "Date received",
        "Product",
        "Consumer complaint narrative",
        "y",
        "split",
        "group_key",
        "has_narrative",
    ]
    base = load_base(columns=cols)
    test = base[(base["y"] >= 0) & base["has_narrative"] & (base["split"] == "test")].reset_index(drop=True)
    sample = _sample_gold(test, args.n)
    if args.samples:
        sample = sample.head(args.samples)
    print(f"gold sample rows={len(sample)} (from test narrative binary rows={len(test)})", flush=True)

    vc = test["group_key"].value_counts()
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    cases: list[dict[str, Any]] = []
    gold_ann = []
    preds: list[dict[str, Any]] = []
    base_preds: list[dict[str, Any]] = []
    latencies: list[float] = []
    failure_counts: dict[str, int] = {
        "invalid_json_or_schema": 0,
        "wrong_enum": 0,
        "missing_field": 0,
        "extra_or_misread_value": 0,
        "ungrounded_span": 0,
        "value_contradicts_span": 0,
        "timeout_or_refusal": 0,
    }
    failure_examples: dict[str, list[dict[str, str]]] = {k: [] for k in failure_counts}
    outputs_for_demo: dict[str, Any] = {}
    total_fields = 0
    total_grounded = 0
    total_ungrounded = 0
    schema_valid_count = 0
    repair_attempts = 0
    repair_successes = 0

    def add_example(cat: str, case_id: str, excerpt: str, reason: str) -> None:
        if len(failure_examples[cat]) < 8:
            failure_examples[cat].append(
                {"case_id": case_id, "reason": reason, "narrative_excerpt_redacted": excerpt}
            )

    for pos, (_, row) in enumerate(sample.iterrows()):
        case_id = f"g-{pos + 1:03d}"
        full_text = str(row["Consumer complaint narrative"])
        text, n_tokens = _truncate_tokens(llm, full_text, MAX_INPUT_TOKENS)
        excerpt = redact_for_demo(text, 200)
        gold = annotate_reference(text)
        gold_ver = canonicalize_extraction(gold, text)
        gold_canon = gold_ver["extraction"]
        gold_ann.append(
            {
                "case_id": case_id,
                "row_index": int(sample.index[pos]),
                "group_key": str(row["group_key"]),
                "product": str(row["Product"]),
                "date_received": str(row["Date received"]),
                "split": "test",
                "input_tokens": int(n_tokens),
                "duplicate_flag": "exact" if int(vc.get(row["group_key"], 1)) > 1 else "none",
                "narrative_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                "narrative_excerpt_redacted": excerpt,
                "gold": gold_canon,
                "annotation_method": "builder_rule_assisted_single_annotator",
            }
        )
        base_preds.append(canonicalize_extraction(regex_baseline(text), text)["extraction"])

        # ---- Qwen extract with one bounded repair attempt ----
        parsed: dict[str, Any] | None = None
        valid = False
        err_msg = ""
        raw_text = ""
        attempts = 0
        t_req = time.time()
        for attempt in range(2):
            attempts = attempt + 1
            if attempt == 1:
                repair_attempts += 1
            messages = build_messages(text)
            if attempt == 1:
                messages = messages + [
                    {
                        "role": "assistant",
                        "content": raw_text[:1200],
                    },
                    {
                        "role": "user",
                        "content": "Your previous output failed validation ("
                        + err_msg[:300]
                        + "). Return only the corrected JSON object with exactly the required keys. Every list item needs span_text copied exactly from the narrative.",
                    },
                ]
            try:
                try:
                    resp = llm.create_chat_completion(
                        messages=messages,
                        temperature=0.0,
                        top_p=0.9,
                        max_tokens=args.max_new_tokens,
                        response_format={"type": "json_object"},
                    )
                except TypeError:
                    resp = llm.create_chat_completion(
                        messages=messages, temperature=0.0, top_p=0.9, max_tokens=args.max_new_tokens
                    )
                raw_text = str(resp["choices"][0]["message"]["content"])
            except Exception as exc:  # timeout/runtime errors
                err_msg = f"exception:{type(exc).__name__}"
                failure_counts["timeout_or_refusal"] += 1
                add_example("timeout_or_refusal", case_id, excerpt, err_msg)
                continue
            obj = extract_json_object(raw_text)
            if obj is None:
                err_msg = "invalid_json"
                valid = False
                parsed = None
                continue
            valid, err_msg, parsed = validate_extraction_obj(obj)
            if valid:
                if attempt == 1:
                    repair_successes += 1
                break
        latency_ms = (time.time() - t_req) * 1000.0
        latencies.append(latency_ms)

        if not valid or parsed is None:
            if not err_msg.startswith("exception:"):
                failure_counts["invalid_json_or_schema"] += 1
                add_example("invalid_json_or_schema", case_id, excerpt, err_msg)
            schema_valid = False
            extraction = _empty_extraction()
            grounding = {
                "fields_total": 0,
                "grounded": 0,
                "ungrounded": 0,
                "span_grounding_rate": 0.0,
                "unsupported_fields": [],
            }
            unsupported = []
        else:
            schema_valid = True
            schema_valid_count += 1
            if parsed["alleged_issue_category"] not in {
                "credit_reporting",
                "debt_collection",
                "credit_card",
                "checking_savings",
                "money_transfer",
                "other",
            }:
                failure_counts["wrong_enum"] += 1
            canon = canonicalize_extraction(parsed, text)
            extraction = canon["extraction"]
            grounding = {
                k: canon[k]
                for k in (
                    "fields_total",
                    "grounded",
                    "ungrounded",
                    "span_grounding_rate",
                    "unsupported_fields",
                )
            }
            unsupported = canon["unsupported_fields"]
            total_fields += int(grounding["fields_total"])
            total_grounded += int(grounding["grounded"])
            total_ungrounded += int(grounding["ungrounded"])
            for u in unsupported:
                if u["reason"] == "ungrounded_span":
                    failure_counts["ungrounded_span"] += 1
                    add_example("ungrounded_span", case_id, excerpt, f"field={u.get('field')}")
                else:
                    failure_counts["value_contradicts_span"] += 1
                    add_example("value_contradicts_span", case_id, excerpt, f"field={u.get('field')}")
        preds.append(extraction)

        # failure taxonomy vs gold
        gold_vals = {f: {str(x) for x in []} for f in F1_FIELDS}
        _ = gold_vals
        gs = field_scores([gold_canon], [extraction])
        if gs["per_field"]["alleged_issue_category"]["f1"] < 1.0:
            failure_counts["wrong_enum"] += 0
        if any(extraction.get(f) is None or len(extraction.get(f, [])) == 0 for f in ()):
            pass
        # missing fields: gold non-empty value not matched
        from complaintops.spaneval import extraction_value_sets

        gset = extraction_value_sets(gold_canon)
        pset = extraction_value_sets(extraction)
        missed = sum(
            len(gset[f] - pset[f]) for f in ("dates", "amounts", "companies_mentioned", "relief_requested")
        )
        extra = sum(
            len(pset[f] - gset[f]) for f in ("dates", "amounts", "companies_mentioned", "relief_requested")
        )
        if missed > 0:
            failure_counts["missing_field"] += 1
            add_example("missing_field", case_id, excerpt, f"missed_values={missed}")
        if extra > 0:
            failure_counts["extra_or_misread_value"] += 1
            add_example("extra_or_misread_value", case_id, excerpt, f"extra_values={extra}")

        cases.append(
            {
                "case_id": case_id,
                "schema_valid": schema_valid,
                "attempts": attempts,
                "latency_ms": round(latency_ms, 1),
                "input_tokens": int(n_tokens),
                "grounding": {
                    "fields_total": int(grounding["fields_total"]),
                    "grounded": int(grounding["grounded"]),
                    "ungrounded": int(grounding["ungrounded"]),
                    "span_grounding_rate": float(grounding["span_grounding_rate"]),
                },
                "unsupported_count": len(unsupported),
                "gold_relief": [g["value"] for g in gold_canon.get("relief_requested", [])],
                "pred_relief": [p["value"] for p in extraction.get("relief_requested", [])],
                "gold_category": gold_canon["alleged_issue_category"],
                "pred_category": extraction["alleged_issue_category"],
            }
        )
        # store for demo (only items whose spans contain no scrubbed PII patterns)
        safe_extraction = {}
        for f in ("dates", "amounts", "companies_mentioned", "relief_requested", "chronology"):
            safe_items = []
            for item in extraction.get(f, []):
                span = str(item.get("span_text", ""))
                cnt = pii_counts(span)
                if sum(cnt[k] for k in ("email", "url", "ssn", "phone", "long_digit", "account")) == 0:
                    safe_items.append(item)
            safe_extraction[f] = safe_items
        outputs_for_demo[case_id] = {
            "group_key": str(row["group_key"]),
            "schema_valid": schema_valid,
            "grounding": {
                "fields_total": int(grounding["fields_total"]),
                "grounded": int(grounding["grounded"]),
                "ungrounded": int(grounding["ungrounded"]),
            },
            "extraction": {
                **{k: safe_extraction[k] for k in safe_extraction},
                "alleged_issue_summary": scrub_text(extraction.get("alleged_issue_summary", ""))[:300],
                "alleged_issue_category": extraction.get("alleged_issue_category", "other"),
            },
            "unsupported_fields": [
                {"field": u.get("field"), "reason": u.get("reason")}
                for u in unsupported
                if sum(
                    pii_counts(str(u.get("value", "")))[k]
                    for k in ("email", "url", "ssn", "phone", "long_digit", "account")
                )
                == 0
            ],
        }
        if (pos + 1) % 10 == 0 or pos == 0:
            print(
                f"[{pos + 1}/{len(sample)}] schema_valid={schema_valid_share(schema_valid_count, pos + 1):.3f} mean_latency_ms={np.mean(latencies):.0f}",
                flush=True,
            )

    n = len(cases)
    gold_list = [g["gold"] for g in gold_ann]
    scores_gold = field_scores(gold_list, preds)
    scores_base = field_scores(gold_list, base_preds)
    lat = np.asarray(latencies, dtype=np.float64)
    grounding_rate = (total_grounded / total_fields) if total_fields else 0.0
    unsupported_rate = (total_ungrounded / total_fields) if total_fields else 0.0
    schema_valid_rate = schema_valid_count / n if n else 0.0
    g6 = {
        "gold_set_size": n,
        "schema_valid_rate": schema_valid_rate,
        "field_micro_f1": scores_gold["field_micro_f1"],
        "field_micro_precision": scores_gold["field_micro_precision"],
        "field_micro_recall": scores_gold["field_micro_recall"],
        "span_grounding_rate": grounding_rate,
        "unsupported_rate": unsupported_rate,
        "latency_ms": {
            "mean": float(np.mean(lat)),
            "p50": float(np.percentile(lat, 50)),
            "p95": float(np.percentile(lat, 95)),
            "max": float(np.max(lat)),
        },
        "thresholds": {
            "min_schema_valid_rate": 0.99,
            "min_field_micro_f1": 0.80,
            "min_span_grounding_rate": 0.95,
            "max_unsupported_rate": 0.05,
        },
        "gold_set_requirement": [150, 200],
    }
    report = {
        "schema_version": "1.0",
        "generated_at": dt.datetime.now(dt.UTC).isoformat(),
        "model": {
            "id": MODEL_ID,
            "gguf_repo": GGUF_REPO,
            "gguf_revision": GGUF_REV,
            "gguf_file": GGUF_FILE,
            "quantization": "Q4_K_M",
            "license": "Apache-2.0",
            "gguf_bytes": gguf_path.stat().st_size,
            "gguf_sha256": _sha256(gguf_path),
            "llama_cpp_version": __import__("llama_cpp").__version__,
            "n_ctx": 4096,
            "max_input_tokens": MAX_INPUT_TOKENS,
            "max_new_tokens": args.max_new_tokens,
            "temperature": 0.0,
            "json_mode": "response_format json_object (GBNF)",
        },
        "annotation": {
            "method": "builder_rule_assisted_single_annotator",
            "description": "Gold labels generated by deterministic high-recall rule reference annotator over the same token-truncated narrative input; builder spot-check only. No second independent annotator. Date/amount/company/relief values normalized; spans verified exact.",
            "seed": seed(),
            "sampling": "test narrative binary cohort stratified by top-5 product group + other x length bin, fixed seed",
            "sample_size": n,
            "sample_ids_file": "data/gold/gold_annotations.jsonl",
        },
        "g6": g6,
        "per_field": scores_gold["per_field"],
        "regex_baseline": {
            "field_micro_f1": scores_base["field_micro_f1"],
            "field_micro_precision": scores_base["field_micro_precision"],
            "field_micro_recall": scores_base["field_micro_recall"],
            "per_field": scores_base["per_field"],
            "note": "Different simpler keyword/regex extractor than reference annotator; not an independent gold standard.",
        },
        "failure_taxonomy": {
            "counts": failure_counts,
            "examples_redacted": failure_examples,
            "schema_invalid_cases": int(n - schema_valid_count),
            "repair_attempts": repair_attempts,
            "repair_successes": repair_successes,
        },
        "latency_samples_cases": [round(x, 1) for x in latencies],
        "cases": cases,
    }
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / "gold.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8"
    )
    (GOLD_DIR / "gold_annotations.jsonl").write_text(
        "\n".join(json.dumps(g, sort_keys=True) for g in gold_ann) + "\n", encoding="utf-8"
    )
    (MODELS_DIR / "llm_gold_outputs.json").write_text(
        json.dumps(
            {"generated_at": report["generated_at"], "outputs": outputs_for_demo}, indent=2, sort_keys=True
        )
        + "\n",
        encoding="utf-8",
    )
    (MODELS_DIR / "gold_sample_keys.json").write_text(
        json.dumps(
            {
                "cases": [
                    {
                        "case_id": g["case_id"],
                        "row_index": g["row_index"],
                        "group_key": g["group_key"],
                        "product": g["product"],
                        "duplicate_flag": g["duplicate_flag"],
                    }
                    for g in gold_ann
                ]
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    # models manifest
    mp = Path("data/manifests/models.json")
    cur = json.loads(mp.read_text(encoding="utf-8")) if mp.exists() else {}
    cur["extractor"] = {
        "id": MODEL_ID,
        "gguf_repo": GGUF_REPO,
        "gguf_revision": GGUF_REV,
        "license": "Apache-2.0",
        "quantization": "Q4_K_M",
        "gguf_file": GGUF_FILE,
        "gguf_bytes": gguf_path.stat().st_size,
        "gguf_sha256": report["model"]["gguf_sha256"],
        "role": "bounded evidence extraction; gold-set + live /extract only",
    }
    mp.parent.mkdir(parents=True, exist_ok=True)
    mp.write_text(json.dumps(cur, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # ablation A6 / A8 note
    ap = METRICS_DIR / "ablations.json"
    acur = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else {}
    acur["A6_llm_fields"] = {
        "status": "not_evaluated_underpowered",
        "gold_set_size": n,
        "required_minimum_for_structured_llm_ablation": 1000,
        "reason": "LLM extraction ran only on the gold sample (CPU timebox); structured+LLM GBDT ablation not trained/evaluated; G4b reported PARTIAL/not evaluated.",
    }
    acur.setdefault("A8_removal", {})["remove_llm_fields_from_best_pipeline"] = "not_evaluated_g4b_partial"
    ap.write_text(json.dumps(acur, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    print(json.dumps(g6, indent=2), flush=True)
    print(f"total seconds={time.time() - t0:.1f}", flush=True)
    return 0


def schema_valid_share(ok: int, total: int) -> float:
    return ok / total if total else 0.0


if __name__ == "__main__":
    raise SystemExit(main())
