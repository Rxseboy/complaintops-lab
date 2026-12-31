"""Duplicate analysis: exact/normalized counts, template stats, union-find clustering."""

from __future__ import annotations

from collections import Counter
from typing import Any

import numpy as np
import pandas as pd

from .normalize import narrative_hash
from .redaction import redact_for_demo


def exact_duplicate_stats(narratives: pd.Series) -> dict[str, Any]:
    """Exact-string duplicate stats over non-empty narratives."""
    s = narratives[narratives.str.strip() != ""]
    counts = s.value_counts()
    n = int(len(s))
    distinct = int(counts.size)
    excess = n - distinct
    ge2 = int((counts >= 2).sum())
    top = counts.head(10)
    return {
        "narrative_rows": n,
        "distinct_exact": distinct,
        "duplicate_excess": excess,
        "duplicate_excess_share": round(excess / n, 6) if n else 0.0,
        "strings_ge2": ge2,
        "max_repeat": int(counts.max()) if len(counts) else 0,
        "top_repeats": [
            {
                "count": int(c),
                "chars": int(len(str(t))),
                "preview_redacted": redact_for_demo(str(t), 160),
            }
            for t, c in top.items()
        ],
    }


def normalized_duplicate_stats(narratives: pd.Series) -> dict[str, Any]:
    """Normalized-hash duplicate stats over non-empty narratives."""
    s = narratives[narratives.str.strip() != ""]
    hashes = s.map(narrative_hash)
    counts = hashes.value_counts()
    n = int(len(s))
    distinct = int(counts.size)
    excess = n - distinct
    return {
        "narrative_rows": n,
        "distinct_normalized": distinct,
        "duplicate_excess": excess,
        "duplicate_excess_share": round(excess / n, 6) if n else 0.0,
        "strings_ge2": int((counts >= 2).sum()),
        "max_repeat": int(counts.max()) if len(counts) else 0,
    }


class UnionFind:
    def __init__(self, n: int) -> None:
        self.parent = list(range(n))
        self.rank = [0] * n

    def find(self, x: int) -> int:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra == rb:
            return
        if self.rank[ra] < self.rank[rb]:
            ra, rb = rb, ra
        self.parent[rb] = ra
        if self.rank[ra] == self.rank[rb]:
            self.rank[ra] += 1


def clusters_from_edges(n_nodes: int, edges: list[tuple[int, int]]) -> np.ndarray:
    """Connected components as integer cluster labels."""
    uf = UnionFind(n_nodes)
    for a, b in edges:
        uf.union(int(a), int(b))
    roots = [uf.find(i) for i in range(n_nodes)]
    remap = {r: i for i, r in enumerate(sorted(set(roots)))}
    return np.array([remap[r] for r in roots], dtype=np.int64)


def cluster_size_summary(labels: np.ndarray) -> dict[str, Any]:
    sizes = Counter(labels.tolist())
    vals = sorted(sizes.values(), reverse=True)
    return {
        "cluster_count": int(len(sizes)),
        "singleton_clusters": int(sum(1 for v in vals if v == 1)),
        "largest_cluster": int(vals[0]) if vals else 0,
        "clusters_ge2": int(sum(1 for v in vals if v >= 2)),
    }
