"""Text normalization and hashing helpers.

Normalization for narrative hashing/splitting follows the frozen protocol:
Unicode NFKC -> lowercase -> collapse all whitespace runs to one space -> strip.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata

_WS_RE = re.compile(r"\s+")


def normalize_narrative(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "")
    t = t.lower()
    return _WS_RE.sub(" ", t).strip()


def normalize_ws(text: str) -> str:
    return _WS_RE.sub(" ", text or "").strip()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def narrative_hash(text: str) -> str:
    """SHA-256 of the fully normalized narrative (empty string if blank input)."""
    norm = normalize_narrative(text)
    if not norm:
        return ""
    return sha256_text(norm)


def stable_tiebreak_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()
