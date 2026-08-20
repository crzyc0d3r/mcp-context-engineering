"""Shrink scraped Markdown before it enters the model context.

Selecting the right *tools* is only half of context engineering. The other half
is optimising what those tools *return*. Raw scraped Markdown is full of syntax
the model does not need in order to reason about the content:

* ``**bold**`` / ``*italic*``           -> the words, without the markers.
* ``![alt](image.png)``                 -> the alt text (or nothing).
* ``### Heading``                       -> the heading text, without ``#``.
* ```` ```code``` ````                  -> the code, with the fences reduced.
* ``[text](https://long/url)``          -> ``text`` (optionally keep the URL).

Dropping this markup typically removes a meaningful fraction of tokens on a
scraped page while preserving every word the model actually reads.

The upstream Bright Data MCP server does this in JavaScript with ``remark`` plus
``strip-markdown`` (keeping link and code nodes). This module is a dependency-
free Python re-implementation of the same idea, controllable via ``keep``:

* ``keep_link_urls=False`` (default) -> ``[text](url)`` becomes ``text``.
* ``keep_link_urls=True``            -> links are preserved as ``[text](url)``
                                        (this matches the upstream default,
                                        ``keep: ['link']``).

It is a pragmatic regex pass, not a full CommonMark parser, which is exactly the
right trade-off for trimming token cost on already-scraped text.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# --- pre-compiled patterns -------------------------------------------------- #

_FENCE_RE = re.compile(r"```[^\n`]*\n(.*?)```", re.DOTALL)  # fenced code blocks
_IMAGE_RE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")            # ![alt](url)
_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")           # [text](url)
_HEADING_RE = re.compile(r"^\s{0,3}#{1,6}\s*", re.MULTILINE)  # ### heading
_BLOCKQUOTE_RE = re.compile(r"^\s{0,3}>\s?", re.MULTILINE)    # > quote
_LIST_BULLET_RE = re.compile(r"^(\s*)[-*+]\s+", re.MULTILINE)  # - item
_ORDERED_LIST_RE = re.compile(r"^(\s*)\d+\.\s+", re.MULTILINE)  # 1. item
_HR_RE = re.compile(r"^\s{0,3}([-*_])(?:\s*\1){2,}\s*$", re.MULTILINE)  # ---
# Emphasis: **bold**, __bold__, *italic*, _italic_, ~~strike~~.
_BOLD_RE = re.compile(r"(\*\*|__)(.+?)\1", re.DOTALL)
_ITALIC_RE = re.compile(r"(?<![\*_])([*_])(?!\s)(.+?)(?<!\s)\1(?![\*_])",
                        re.DOTALL)
_STRIKE_RE = re.compile(r"~~(.+?)~~", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
_MULTI_BLANK_RE = re.compile(r"\n[ \t]*\n[ \t]*(\n[ \t]*)+")
_TRAILING_WS_RE = re.compile(r"[ \t]+$", re.MULTILINE)


@dataclass(frozen=True)
class StripResult:
    """The stripped text plus a little bookkeeping for reporting."""

    text: str
    original_len: int
    stripped_len: int

    @property
    def char_reduction(self) -> float:
        if self.original_len == 0:
            return 0.0
        return 1.0 - (self.stripped_len / self.original_len)


def strip_markdown(
    text: str,
    *,
    keep_link_urls: bool = False,
) -> str:
    """Return ``text`` with token-wasting Markdown formatting removed.

    The *content* of code blocks and inline code is always preserved (only the
    backticks / fences are reduced), matching the upstream ``strip-markdown``
    configuration ``keep: ['code', 'inlineCode']``.

    Parameters
    ----------
    text:
        The raw Markdown to shrink.
    keep_link_urls:
        If ``True``, links stay as ``[text](url)``; otherwise only the anchor
        text is kept. Defaults to ``False`` (maximises token savings).
    """
    if not text:
        return ""

    result = text

    # Code fences: keep the inner content, drop the ``` fences and language tag.
    result = _FENCE_RE.sub(lambda m: m.group(1).rstrip("\n") + "\n", result)

    # Images: keep alt text only.
    result = _IMAGE_RE.sub(lambda m: m.group(1), result)

    # Links: keep anchor text (optionally with the URL).
    if keep_link_urls:
        pass  # leave [text](url) intact
    else:
        result = _LINK_RE.sub(lambda m: m.group(1), result)

    # Emphasis and strike-through.
    result = _BOLD_RE.sub(lambda m: m.group(2), result)
    result = _ITALIC_RE.sub(lambda m: m.group(2), result)
    result = _STRIKE_RE.sub(lambda m: m.group(1), result)

    # Inline code: keep the code text, drop the surrounding backticks.
    result = _INLINE_CODE_RE.sub(lambda m: m.group(1), result)

    # Block structure markers.
    result = _HR_RE.sub("", result)
    result = _HEADING_RE.sub("", result)
    result = _BLOCKQUOTE_RE.sub("", result)
    result = _LIST_BULLET_RE.sub(lambda m: m.group(1), result)
    result = _ORDERED_LIST_RE.sub(lambda m: m.group(1), result)

    # Whitespace clean-up.
    result = _TRAILING_WS_RE.sub("", result)
    result = _MULTI_BLANK_RE.sub("\n\n", result)

    return result.strip() + "\n"


def strip_markdown_report(text: str, **kwargs) -> StripResult:
    """Strip ``text`` and return a :class:`StripResult` for reporting."""
    stripped = strip_markdown(text, **kwargs)
    return StripResult(
        text=stripped,
        original_len=len(text),
        stripped_len=len(stripped),
    )
