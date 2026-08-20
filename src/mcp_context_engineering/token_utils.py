"""A tiny, dependency-free token estimator.

Measuring context cost needs a token count, but pulling in a full BPE
tokenizer (``tiktoken`` and friends) drags in heavy dependencies and downloads
encoding files on first use - neither of which fits a light, fully-offline demo.

Instead we approximate. The estimator splits text into word fragments, runs of
digits, and individual punctuation marks, which tracks real sub-word tokenizers
closely enough to make relative comparisons (the whole point here) trustworthy.
Absolute numbers are approximate; the *ratios* between configurations are what
matter, and those are stable.

If you want exact counts for a specific model, set ``use_tiktoken=True`` and
install ``tiktoken`` - the code will fall back to the heuristic automatically if
it is not available.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

# Word chunks, digit runs, or any single non-space, non-word character.
_TOKEN_RE = re.compile(r"[A-Za-z]+|\d+|[^\sA-Za-z\d]")


def estimate_tokens(text: str, *, use_tiktoken: bool = False) -> int:
    """Estimate the number of tokens in ``text``.

    Heuristic: long alphabetic words are split into ~4-character sub-word
    pieces (mirroring BPE behaviour on rare/long words), while short words,
    numbers and punctuation each count as one token.
    """
    if use_tiktoken:
        try:  # pragma: no cover - exercised only when tiktoken is installed
            import tiktoken

            enc = tiktoken.get_encoding("cl100k_base")
            return len(enc.encode(text))
        except Exception:
            pass  # fall through to the heuristic

    if not text:
        return 0

    tokens = 0
    for match in _TOKEN_RE.findall(text):
        if match.isalpha() and len(match) > 4:
            # Approximate sub-word splitting for longer words.
            tokens += (len(match) + 3) // 4
        else:
            tokens += 1
    return tokens


def definition_tokens(payloads: List[Dict[str, Any]],
                      *, use_tiktoken: bool = False) -> int:
    """Estimate tokens for a list of tool-definition payloads.

    The payloads are serialised to compact JSON first, matching how an MCP
    client ships ``tools/list`` results into the model context.
    """
    if not payloads:
        return 0
    serialised = json.dumps(payloads, separators=(",", ":"), ensure_ascii=False)
    return estimate_tokens(serialised, use_tiktoken=use_tiktoken)


def pct_reduction(baseline: int, value: int) -> float:
    """Return the fractional reduction of ``value`` relative to ``baseline``."""
    if baseline <= 0:
        return 0.0
    return 1.0 - (value / baseline)
