"""Resolve which tools the server should advertise, from configuration.

This is the heart of the context-engineering pattern. Given some configuration
(three environment variables), we decide the exact set of tools whose
definitions get dumped into the model's context.

Configuration inputs (all optional):

* ``PRO_MODE``  - ``"true"`` to expose the entire catalog (the un-scoped
                  baseline / anti-pattern used for comparison).
* ``GROUPS``    - comma-separated group ids, e.g. ``"ecommerce,social"``.
* ``TOOLS``     - comma-separated individual tool names for surgical selection,
                  e.g. ``"web_data_amazon_product,web_data_ebay_product"``.

Resolution order (mirrors the upstream Bright Data MCP server's ``addTool``
decision tree, https://github.com/brightdata/brightdata-mcp):

1. If ``PRO_MODE`` is true  -> expose every tool.
2. Else if ``GROUPS`` and/or ``TOOLS`` select at least one tool
                            -> expose exactly that union.
3. Else                     -> expose only the small default base set.

``GROUPS`` and ``TOOLS`` compose: you can load a whole group *and* add a couple
of extra hand-picked tools in the same config.

This module is pure Python (no MCP SDK import) so the token report and tests
can use it directly.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional

from .tool_groups import BASE_TOOLS, GROUPS, all_tool_names


@dataclass(frozen=True)
class ResolvedContext:
    """The outcome of resolving a configuration into a concrete tool set."""

    mode: str  # "pro" | "scoped" | "default"
    tool_names: List[str]
    requested_groups: List[str]
    requested_tools: List[str]
    unknown_groups: List[str]
    unknown_tools: List[str]

    @property
    def tool_count(self) -> int:
        return len(self.tool_names)


def _split_csv(value: Optional[str]) -> List[str]:
    """Split a comma-separated env value into trimmed, non-empty tokens."""
    if not value:
        return []
    return [tok.strip() for tok in value.split(",") if tok.strip()]


def build_allowed_tools(
    groups: List[str],
    custom_tools: List[str],
) -> "OrderedSelection":
    """Union the tools from ``groups`` with individually named ``custom_tools``.

    Returns an :class:`OrderedSelection` capturing both the resolved names and
    any group/tool ids that did not match, so callers can warn about typos.
    """
    valid_tool_names = set(all_tool_names())
    resolved: List[str] = []
    seen: set = set()
    unknown_groups: List[str] = []
    unknown_tools: List[str] = []

    for group_id in groups:
        key = group_id.strip().lower()
        group = GROUPS.get(key)
        if group is None:
            unknown_groups.append(group_id)
            continue
        for name in group.tools:
            if name not in seen:
                seen.add(name)
                resolved.append(name)

    for name in custom_tools:
        clean = name.strip()
        if clean not in valid_tool_names:
            unknown_tools.append(clean)
            continue
        if clean not in seen:
            seen.add(clean)
            resolved.append(clean)

    return OrderedSelection(resolved, unknown_groups, unknown_tools)


@dataclass(frozen=True)
class OrderedSelection:
    tool_names: List[str]
    unknown_groups: List[str]
    unknown_tools: List[str]


def resolve_context(env: Optional[Mapping[str, str]] = None) -> ResolvedContext:
    """Resolve the active tool set from environment-style configuration."""
    env = os.environ if env is None else env

    pro_mode = str(env.get("PRO_MODE", "")).strip().lower() == "true"
    requested_groups = _split_csv(env.get("GROUPS"))
    requested_tools = _split_csv(env.get("TOOLS"))

    if pro_mode:
        return ResolvedContext(
            mode="pro",
            tool_names=all_tool_names(),
            requested_groups=requested_groups,
            requested_tools=requested_tools,
            unknown_groups=[],
            unknown_tools=[],
        )

    selection = build_allowed_tools(requested_groups, requested_tools)
    if selection.tool_names:
        return ResolvedContext(
            mode="scoped",
            tool_names=selection.tool_names,
            requested_groups=requested_groups,
            requested_tools=requested_tools,
            unknown_groups=selection.unknown_groups,
            unknown_tools=selection.unknown_tools,
        )

    # Nothing selected -> conservative default.
    return ResolvedContext(
        mode="default",
        tool_names=list(BASE_TOOLS),
        requested_groups=requested_groups,
        requested_tools=requested_tools,
        unknown_groups=selection.unknown_groups,
        unknown_tools=selection.unknown_tools,
    )


# Named presets used by the token report and the example client configs. Each
# value is the environment mapping that would produce that scenario.
PRESETS: Dict[str, Dict[str, str]] = {
    "default": {},
    "ecommerce_group": {"GROUPS": "ecommerce"},
    "social_agent": {"GROUPS": "social"},
    "two_groups": {"GROUPS": "social,business"},
    "price_monitor": {
        "TOOLS": "web_data_amazon_product,web_data_ebay_product,"
                 "web_data_google_shopping"
    },
    "group_plus_custom": {
        "GROUPS": "research",
        "TOOLS": "web_data_yahoo_finance_business",
    },
    "pro_mode": {"PRO_MODE": "true"},
}
