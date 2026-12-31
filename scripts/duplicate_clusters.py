"""Near-duplicate reviewed pair construction, exact/TF-IDF/MiniLM comparison, and advisory clusters."""

from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import adjusted_rand_score, f1_score, precision_score, recall_score

from complaintops.config import artifact_dir, load_config
from complaintops.data import load_base
from complaintops.duplicates import cluster_size_summary, clusters_from_edges
from complaintops.normalize import normalize_narrative

MODELS_DIR = artifact_dir() / "models"
METRICS_DIR = artifact_dir() / "metrics"
GOLD_DIR = Path("data/gold")
SLICES_DIR = artifact_dir() / "slices"


def _template(text: str) -> str:
    t = normalize_narrative(text)
    t = re.sub(r"\d+", "#", t)
    t = re.sub(r"x{2,}", "#", t)
    t = re.sub(r"[^a-z0-9# ]+", " ", t)
    return " ".join(t.split())


def _shingles(text: str, k: int = 3) -> set[tuple[str, ...]]:
    toks = re.findall(r"[a-z0-9]+", normalize_narrative(text))
    if len(toks) < k:
        return {tuple(toks)} if toks else set()
    return {tuple(toks[i : i + k]) for i in range(len(toks) - k + 1)}


def _jaccard(a: set[Any], b: set[Any]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _f1_boot_ci(
    y: np.ndarray, pred_a: np.ndarray, pred_b: np.ndarray, n_resamples: int = 1000, seed_val: int = 20251231
) -> dict[str, Any]:
    rng = np.random.default_rng(seed_val)
    n = len(y)
    deltas = np.empty(n_resamples)
    fa = np.empty(n_resamples)
    for i in range(n_resamples):
        idx = rng.integers(0, n, size=n)
        yy = y[idx]
        fa[i] = f1_score(yy, pred_a[idx], zero_division=0)
        fb = f1_score(yy, pred_b[idx], zero_division=0)
        deltas[i] = fa[i] - fb
    lo, hi = np.percentile(deltas, 2.5), np.percentile(deltas, 97.5)
    p = min(
        1.0,
        2.0
        * min((np.sum(deltas <= 0) + 1) / (n_resamples + 1), (np.sum(deltas >= 0) + 1) / (n_resamples + 1)),
    )
    return {
        "hybrid_f1_mean": float(fa.mean()),
        "delta_mean": float(deltas.mean()),
        "ci_low": float(lo),
        "ci_high": float(hi),
        "ci_excludes_zero": bool(lo > 0 or hi < 0),
        "p_value_two_sided": float(p),
        "n_resamples": n_resamples,
        "seed": seed_val,
    }


def _build_pairs(
    split: str,
    df_split: pd.DataFrame,
    key_to_idx: dict[str, int],
    emb: np.ndarray,
    rng: np.random.Generator,
    target_pos: int,
    target_neg: int,
) -> list[dict[str, Any]]:
    hashes = df_split["group_key"].to_numpy()
    texts = df_split["Consumer complaint narrative"].astype(str).to_numpy()
    products = df_split["Product"].to_numpy()
    issues = df_split["Issue"].to_numpy()
    tmpl = df_split["template"].to_numpy()
    hash_to_rows: dict[str, list[int]] = defaultdict(list)
    for i, h in enumerate(hashes):
        hash_to_rows[h].append(i)

    pairs: list[dict[str, Any]] = []
    seen: set[tuple[int, int]] = set()

    def add(i: int, j: int, label: int, method: str) -> bool:
        if i == j:
            return False
        a, b = (i, j) if i < j else (j, i)
        if (a, b) in seen:
            return False
        seen.add((a, b))
        sim = float(np.dot(emb[key_to_idx[hashes[a]]], emb[key_to_idx[hashes[b]]]))
        pairs.append(
            {
                "split": split,
                "key_a": hashes[a].split(":", 1)[1],
                "key_b": hashes[b].split(":", 1)[1],
                "label": label,
                "label_method": method,
                "same_hash": bool(hashes[a] == hashes[b]),
                "template_equal": bool(tmpl[a] == tmpl[b]),
                "cosine_similarity": round(sim, 6),
                "jaccard_shingles": round(_jaccard(_shingles(texts[a]), _shingles(texts[b])), 6),
                "same_product": bool(products[a] == products[b]),
                "same_issue": bool(issues[a] == issues[b]),
                "reviewer": "builder_rule_assisted_single_annotator",
            }
        )
        return True

    # exact-hash positives
    exact_groups = [rows for rows in hash_to_rows.values() if len(rows) >= 2]
    rng.shuffle(exact_groups)
    n_exact_added = 0
    quota_exact = target_pos // 2
    for rows in exact_groups:
        for k in range(1, min(len(rows), 6)):
            if add(rows[0], rows[k], 1, "exact_normalized_hash_group"):
                n_exact_added += 1
            if n_exact_added >= quota_exact:
                break
        if n_exact_added >= quota_exact:
            break

    # template-equal near-duplicate positives (distinct normalized hashes)
    tmpl_groups: dict[str, list[int]] = defaultdict(list)
    for i, t in enumerate(tmpl):
        tmpl_groups[t].append(i)
    near_candidates: list[tuple[int, int]] = []
    for rows in tmpl_groups.values():
        distinct_hash_rows: dict[str, int] = {}
        for r in rows:
            distinct_hash_rows.setdefault(hashes[r], r)
        reps = list(distinct_hash_rows.values())
        if len(reps) >= 2:
            for k in range(1, min(len(reps), 8)):
                near_candidates.append((reps[0], reps[k]))
    rng.shuffle(near_candidates)
    n_near_added = 0
    for a, b in near_candidates:
        if add(a, b, 1, "template_equal_distinct_hash"):
            n_near_added += 1
        if n_exact_added + n_near_added >= target_pos:
            break

    # prefix/token-jaccard near positives if still short
    if n_exact_added + n_near_added < target_pos:
        buckets: dict[tuple[str, str], list[int]] = defaultdict(list)
        for i in range(len(df_split)):
            buckets[(products[i], tmpl[i][:90])].append(i)
        for rows in buckets.values():
            if 2 <= len(rows) <= 60:
                for x in range(len(rows)):
                    for y in range(x + 1, len(rows)):
                        if hashes[rows[x]] != hashes[rows[y]]:
                            jac = _jaccard(_shingles(texts[rows[x]]), _shingles(texts[rows[y]]))
                            if jac >= 0.8 and add(rows[x], rows[y], 1, "high_token_jaccard_distinct_hash"):
                                n_near_added += 1
                        if n_exact_added + n_near_added >= target_pos:
                            break
                    if n_exact_added + n_near_added >= target_pos:
                        break
            if n_exact_added + n_near_added >= target_pos:
                break

    # negatives: mix random and same product+issue hard negatives
    n_neg = 0
    attempts = 0
    n = len(df_split)
    while n_neg < target_neg and attempts < target_neg * 40:
        attempts += 1
        i = int(rng.integers(0, n))
        if n_neg % 2 == 0:
            j = int(rng.integers(0, n))
        else:
            same = np.flatnonzero((products == products[i]) & (issues == issues[i]))
            if len(same) == 0:
                continue
            j = int(same[int(rng.integers(0, len(same)))])
        if i == j:
            continue
        if hashes[i] == hashes[j] or tmpl[i] == tmpl[j]:
            continue
        if add(i, j, 0, "random_different_hash" if n_neg % 2 == 0 else "same_product_issue_different_hash"):
            n_neg += 1
    return pairs


def _select_threshold(y: np.ndarray, score: np.ndarray) -> tuple[float, float]:
    best_t, best_f1 = 0.5, -1.0
    for t in np.round(np.arange(0.3, 0.996, 0.005), 3):
        pred = (score >= float(t)).astype(np.int64)
        f1 = f1_score(y, pred, zero_division=0)
        if f1 > best_f1 + 1e-12:
            best_f1 = f1
            best_t = float(t)
    return best_t, float(best_f1)


def _pair_metrics(y: np.ndarray, pred: np.ndarray) -> dict[str, float]:
    return {
        "precision": float(precision_score(y, pred, zero_division=0)),
        "recall": float(recall_score(y, pred, zero_division=0)),
        "f1": float(f1_score(y, pred, zero_division=0)),
        "n_pairs": int(len(y)),
        "n_positive": int(y.sum()),
    }


def main() -> int:
    t0 = time.time()
    cfg = load_config()
    b_seed = int(cfg["evaluation"]["bootstrap_seed"])
    rng = np.random.default_rng(b_seed)

    keys = json.loads((MODELS_DIR / "embedding_minilm_keys.json").read_text(encoding="utf-8"))
    emb = np.load(MODELS_DIR / "embedding_minilm_embeddings.npy").astype(np.float32)
    key_to_idx = {k: i for i, k in enumerate(keys)}

    cols = [
        "Date received",
        "Product",
        "Issue",
        "Consumer complaint narrative",
        "y",
        "has_narrative",
        "split",
        "group_key",
    ]
    df = load_base(columns=cols)
    df = df[(df["y"] >= 0) & df["has_narrative"]].copy()
    df["template"] = df["Consumer complaint narrative"].astype(str).map(_template)
    df = df.reset_index(drop=True)

    val = df[df["split"] == "validation"].reset_index(drop=True)
    test = df[df["split"] == "test"].reset_index(drop=True)
    train = df[df["split"] == "train"].reset_index(drop=True)

    pairs_val = _build_pairs("validation", val, key_to_idx, emb, rng, target_pos=110, target_neg=120)
    pairs_test = _build_pairs("test", test, key_to_idx, emb, rng, target_pos=170, target_neg=190)
    print(
        f"pairs val={len(pairs_val)} pos={sum(p['label'] for p in pairs_val)} "
        f"test={len(pairs_test)} pos={sum(p['label'] for p in pairs_test)}",
        flush=True,
    )

    # B5 TF-IDF word baseline fitted on narrative train only
    vec = TfidfVectorizer(
        ngram_range=(1, 2), min_df=5, max_features=30000, sublinear_tf=True, dtype=np.float32
    )
    vec.fit(train["Consumer complaint narrative"].astype(str))
    key_text = (
        df.drop_duplicates("group_key")
        .set_index("group_key")["Consumer complaint narrative"]
        .astype(str)
        .to_dict()
    )

    def tfidf_cos(pairs: list[dict[str, Any]]) -> np.ndarray:
        texts_a = [key_text["narr:" + p["key_a"]] for p in pairs]
        texts_b = [key_text["narr:" + p["key_b"]] for p in pairs]
        A = vec.transform(texts_a)
        B = vec.transform(texts_b)
        return np.asarray(A.multiply(B).sum(axis=1)).ravel()

    y_val = np.array([p["label"] for p in pairs_val])
    y_test = np.array([p["label"] for p in pairs_test])
    score_tfidf_val = tfidf_cos(pairs_val)
    score_tfidf_test = tfidf_cos(pairs_test)
    t_tfidf, _ = _select_threshold(y_val, score_tfidf_val)
    tfidf_test_metrics = _pair_metrics(y_test, (score_tfidf_test >= t_tfidf).astype(int))

    same_val = np.array([p["same_hash"] for p in pairs_val])
    same_test = np.array([p["same_hash"] for p in pairs_test])
    cos_val = np.array([p["cosine_similarity"] for p in pairs_val])
    cos_test = np.array([p["cosine_similarity"] for p in pairs_test])
    hybrid_val = np.where(same_val, 1.0, cos_val)
    hybrid_test = np.where(same_test, 1.0, cos_test)

    exact_val_metrics = _pair_metrics(y_val, same_val.astype(int))
    exact_test_metrics = _pair_metrics(y_test, same_test.astype(int))
    t_hybrid, hybrid_val_f1 = _select_threshold(y_val, hybrid_val)
    hybrid_pred_test = (hybrid_test >= t_hybrid).astype(int)
    hybrid_test_metrics = _pair_metrics(y_test, hybrid_pred_test)
    boot = _f1_boot_ci(y_test, hybrid_pred_test, same_test.astype(int), n_resamples=1000, seed_val=b_seed)

    # ---- Advisory clusters on test narrative group keys ----
    uniq = test.drop_duplicates("group_key").reset_index(drop=True)
    ukeys = uniq["group_key"].tolist()
    key_pos = {k: i for i, k in enumerate(ukeys)}
    edges: list[tuple[int, int]] = []
    # exact hash clusters represented by single unique group key already; template-equal edges
    for _, rows in uniq.groupby("template"):
        idxs = [key_pos[k] for k in rows["group_key"].tolist()]
        for k in range(1, len(idxs)):
            edges.append((idxs[0], idxs[k]))
    # prefix-bucket cosine edges above hybrid threshold
    buckets: dict[tuple[str, str], list[int]] = defaultdict(list)
    for i in range(len(uniq)):
        r = uniq.iloc[i]
        buckets[(str(r["Product"]), str(r["template"])[:90])].append(i)
    for bucket_rows in buckets.values():
        if 2 <= len(bucket_rows) <= 80:
            for x in range(len(bucket_rows)):
                for y in range(x + 1, len(bucket_rows)):
                    ia, ib = key_pos[ukeys[bucket_rows[x]]], key_pos[ukeys[bucket_rows[y]]]
                    ea, eb = key_to_idx[ukeys[bucket_rows[x]]], key_to_idx[ukeys[bucket_rows[y]]]
                    cos = float(np.dot(emb[ea], emb[eb]))
                    if cos >= t_hybrid:
                        edges.append((ia, ib))
    labels = clusters_from_edges(len(ukeys), edges)
    sizes = pd.Series(labels).value_counts().to_dict()
    cluster_map: dict[str, dict[str, Any]] = {}
    for i, k in enumerate(ukeys):
        cl = int(labels[i])
        cluster_map[k] = {"cluster_id": f"cluster-{cl:05d}", "cluster_size": int(sizes[cl])}
    stats = cluster_size_summary(labels)
    stats["unique_hashes"] = int(len(ukeys))
    stats["rows_covered"] = int(len(test))
    stats["clustered_rows"] = int(test["group_key"].map(lambda k: cluster_map[k]["cluster_size"] >= 2).sum())
    stats["note"] = (
        "Advisory blocked clusters: exact-hash + template-equal + prefix-bucket MiniLM cosine >= validation threshold; no auto-rejection."
    )

    # ARI agreement of cluster co-membership with reviewed test pair labels
    pred_cluster_dup = np.array(
        [
            1
            if cluster_map.get("narr:" + p["key_a"], {}).get("cluster_id")
            == cluster_map.get("narr:" + p["key_b"], {}).get("cluster_id")
            and cluster_map.get("narr:" + p["key_a"], {}).get("cluster_size", 1) >= 2
            else 0
            for p in pairs_test
        ]
    )
    ari = float(adjusted_rand_score(y_test, pred_cluster_dup))

    # Save redacted labels (no raw text)
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    (GOLD_DIR / "reviewed_pairs.json").write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "seed": b_seed,
                "annotation": "Builder rule-assisted adjudication, single annotator (exact normalized hash = duplicate; template-equal distinct hash / token-Jaccard>=0.8 = near duplicate; random/same-issue different hash = non-duplicate). No raw narratives stored.",
                "validation": pairs_val,
                "test": pairs_test,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    out = {
        "schema_version": "1.0",
        "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "pair_counts": {
            "validation": exact_val_metrics["n_pairs"],
            "validation_positive": exact_val_metrics["n_positive"],
            "test": exact_test_metrics["n_pairs"],
            "test_positive": exact_test_metrics["n_positive"],
            "requirement": {
                "val_min_total": 200,
                "val_min_pos": 80,
                "test_min_total": 300,
                "test_min_pos": 100,
            },
        },
        "label_sources": pd.crosstab(
            pd.Series([p["label"] for p in pairs_val + pairs_test]),
            pd.Series([p["label_method"] for p in pairs_val + pairs_test]),
        ).to_dict(),
        "exact_hash_baseline": {"validation": exact_val_metrics, "test": exact_test_metrics},
        "tfidf_cosine_baseline_B5": {
            "threshold_on_validation": t_tfidf,
            "test": tfidf_test_metrics,
        },
        "hybrid_exact_minilm": {
            "threshold_on_validation": t_hybrid,
            "validation_f1_at_threshold": hybrid_val_f1,
            "test": hybrid_test_metrics,
            "embedding_id": "sentence-transformers/all-MiniLM-L6-v2",
        },
        "comparison_hybrid_minus_exact": boot,
        "gate_g5": {
            "f1_delta_hybrid_minus_exact": hybrid_test_metrics["f1"] - exact_test_metrics["f1"],
            "hybrid_precision": hybrid_test_metrics["precision"],
            "min_f1_delta": 0.10,
            "min_precision": 0.85,
            "threshold_from_validation_only": True,
        },
        "clusters": stats,
        "cluster_agreement_ari_vs_reviewed_test_pairs": ari,
    }
    METRICS_DIR.mkdir(parents=True, exist_ok=True)
    (METRICS_DIR / "duplicates.json").write_text(
        json.dumps(out, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8"
    )
    (MODELS_DIR / "near_dup_clusters.json").write_text(
        json.dumps(cluster_map, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    # bootstrap section
    bp = METRICS_DIR / "bootstrap.json"
    cur = json.loads(bp.read_text(encoding="utf-8")) if bp.exists() else {}
    cur["duplicates"] = {"g5_hybrid_vs_exact": boot}
    bp.write_text(json.dumps(cur, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    # ablation A7
    ap = METRICS_DIR / "ablations.json"
    acur = json.loads(ap.read_text(encoding="utf-8")) if ap.exists() else {}
    acur["A7_duplicate_detector"] = {
        "exact_only_test_f1": exact_test_metrics["f1"],
        "hybrid_exact_minilm_test_f1": hybrid_test_metrics["f1"],
        "delta_f1": hybrid_test_metrics["f1"] - exact_test_metrics["f1"],
        "hybrid_precision": hybrid_test_metrics["precision"],
        "tfidf_cosine_test_f1": tfidf_test_metrics["f1"],
        "thresholds_selected_on_validation": {"tfidf": t_tfidf, "hybrid": t_hybrid},
    }
    ap.write_text(json.dumps(acur, indent=2, sort_keys=True, default=str) + "\n", encoding="utf-8")
    print(json.dumps(out["gate_g5"], indent=2))
    print(f"done in {time.time() - t0:.1f}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
