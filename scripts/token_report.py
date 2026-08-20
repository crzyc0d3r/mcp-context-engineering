#!/usr/bin/env python3
"""Offline demo: quantify the two context-engineering wins.

No API key, no network. Run it to see:

1. How many tool definitions (and estimated tokens) each configuration puts
   into the model context, and the reduction versus loading everything.
2. How much a scraped Markdown page shrinks once formatting is stripped.

Usage:
    python scripts/token_report.py
    python scripts/token_report.py --json
    python scripts/token_report.py --tiktoken   # exact counts if installed
"""

from __future__ import annotations

import argparse
import json
import os
import sys

# Make ``src/`` importable when run straight from a checkout (no install needed).
_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(os.path.dirname(_HERE), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from mcp_context_engineering.context_config import PRESETS, resolve_context
from mcp_context_engineering.strip_markdown import strip_markdown_report
from mcp_context_engineering.token_utils import (
    definition_tokens,
    estimate_tokens,
    pct_reduction,
)
from mcp_context_engineering.tool_catalog import SAMPLE_MARKDOWN_PAGE, get_specs
from mcp_context_engineering.tool_groups import total_tool_count


def _preset_rows(use_tiktoken: bool):
    """Compute one row of stats per preset configuration."""
    rows = []
    # The baseline is the un-scoped "load everything" configuration.
    baseline_specs = get_specs(resolve_context(PRESETS["pro_mode"]).tool_names)
    baseline_payloads = [s.definition_payload() for s in baseline_specs]
    baseline_tokens = definition_tokens(baseline_payloads,
                                        use_tiktoken=use_tiktoken)

    for preset_name, env in PRESETS.items():
        ctx = resolve_context(env)
        specs = get_specs(ctx.tool_names)
        payloads = [s.definition_payload() for s in specs]
        tokens = definition_tokens(payloads, use_tiktoken=use_tiktoken)
        rows.append({
            "preset": preset_name,
            "config": env or {"(none)": ""},
            "mode": ctx.mode,
            "tools": ctx.tool_count,
            "def_tokens": tokens,
            "reduction_vs_all": round(pct_reduction(baseline_tokens, tokens), 4),
        })
    return rows, baseline_tokens


def _strip_stats(use_tiktoken: bool):
    """Compute strip-markdown token savings on the sample page."""
    result = strip_markdown_report(SAMPLE_MARKDOWN_PAGE)
    before = estimate_tokens(SAMPLE_MARKDOWN_PAGE, use_tiktoken=use_tiktoken)
    after = estimate_tokens(result.text, use_tiktoken=use_tiktoken)
    return {
        "chars_before": result.original_len,
        "chars_after": result.stripped_len,
        "tokens_before": before,
        "tokens_after": after,
        "token_reduction": round(pct_reduction(before, after), 4),
    }


def _print_human(rows, baseline_tokens, strip, total_tools):
    print("=" * 72)
    print("  CONTEXT ENGINEERING FOR MCP SERVERS - token report (offline)")
    print("=" * 72)
    print(f"\nFull catalog: {total_tools} tools "
          f"= ~{baseline_tokens} tokens of tool definitions dumped into context"
          f"\nwhen the server is loaded un-scoped (PRO_MODE).\n")

    print("1) TOOL SCOPING")
    print("-" * 72)
    header = f"{'preset':<18}{'mode':<9}{'tools':>6}{'def tokens':>12}{'saved':>9}"
    print(header)
    print("-" * 72)
    for r in rows:
        print(f"{r['preset']:<18}{r['mode']:<9}{r['tools']:>6}"
              f"{r['def_tokens']:>12}{r['reduction_vs_all'] * 100:>8.0f}%")
    print("-" * 72)
    print("'saved' = reduction in tool-definition tokens vs. loading everything.\n")

    print("2) OUTPUT OPTIMISATION (strip-markdown on a scraped page)")
    print("-" * 72)
    print(f"chars : {strip['chars_before']:>6}  ->  {strip['chars_after']:<6}")
    print(f"tokens: {strip['tokens_before']:>6}  ->  {strip['tokens_after']:<6}"
          f"   ({strip['token_reduction'] * 100:.0f}% fewer tokens)")
    print("-" * 72)
    print("\nTakeaway: scope the tools you advertise, and trim the output they")
    print("return. Both shrink the context the model has to pay for and reason")
    print("over.\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true",
                        help="Emit machine-readable JSON instead of a table.")
    parser.add_argument("--tiktoken", action="store_true",
                        help="Use tiktoken for exact counts if installed.")
    args = parser.parse_args()

    rows, baseline_tokens = _preset_rows(args.tiktoken)
    strip = _strip_stats(args.tiktoken)
    total_tools = total_tool_count()

    if args.json:
        print(json.dumps({
            "full_catalog_tools": total_tools,
            "full_catalog_def_tokens": baseline_tokens,
            "scoping": rows,
            "output_optimisation": strip,
        }, indent=2))
    else:
        _print_human(rows, baseline_tokens, strip, total_tools)


if __name__ == "__main__":
    main()
