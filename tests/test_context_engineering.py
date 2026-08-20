"""Offline test suite - no API key, no network required.

Covers the two context-engineering techniques end to end:

* tool scoping (default / group / hand-picked / pro / compose / typos), and
* strip-markdown output optimisation,

plus a smoke test of the actual MCP server wiring (skipped automatically if the
MCP SDK is not installed).

Run with:  python -m unittest discover -s tests -v
"""

from __future__ import annotations

import asyncio
import os
import sys
import unittest

# Make ``src/`` importable without installing the package.
_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(os.path.dirname(_HERE), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from mcp_context_engineering.context_config import (
    PRESETS,
    build_allowed_tools,
    resolve_context,
)
from mcp_context_engineering.strip_markdown import strip_markdown
from mcp_context_engineering.token_utils import (
    definition_tokens,
    estimate_tokens,
    pct_reduction,
)
from mcp_context_engineering.tool_catalog import (
    CATALOG,
    MARKDOWN_TOOLS,
    SAMPLE_MARKDOWN_PAGE,
    get_specs,
)
from mcp_context_engineering.tool_groups import (
    BASE_TOOLS,
    GROUPS,
    all_tool_names,
    total_tool_count,
)


class TestScoping(unittest.TestCase):
    def test_default_is_base_tools(self):
        ctx = resolve_context({})
        self.assertEqual(ctx.mode, "default")
        self.assertEqual(ctx.tool_names, list(BASE_TOOLS))

    def test_pro_mode_loads_everything(self):
        ctx = resolve_context({"PRO_MODE": "true"})
        self.assertEqual(ctx.mode, "pro")
        self.assertEqual(ctx.tool_count, total_tool_count())
        self.assertEqual(set(ctx.tool_names), set(all_tool_names()))

    def test_group_scoping(self):
        ctx = resolve_context({"GROUPS": "ecommerce"})
        self.assertEqual(ctx.mode, "scoped")
        # base tools are always present in a group
        for base in BASE_TOOLS:
            self.assertIn(base, ctx.tool_names)
        self.assertIn("web_data_amazon_product", ctx.tool_names)
        # a social-only tool must NOT leak in
        self.assertNotIn("web_data_tiktok_posts", ctx.tool_names)

    def test_group_scoping_is_smaller_than_pro(self):
        scoped = resolve_context({"GROUPS": "ecommerce"}).tool_count
        full = resolve_context({"PRO_MODE": "true"}).tool_count
        self.assertLess(scoped, full)

    def test_handpicked_tools(self):
        env = {"TOOLS": "web_data_amazon_product,web_data_ebay_product"}
        ctx = resolve_context(env)
        self.assertEqual(ctx.mode, "scoped")
        self.assertEqual(
            set(ctx.tool_names),
            {"web_data_amazon_product", "web_data_ebay_product"},
        )

    def test_groups_and_tools_compose(self):
        env = {"GROUPS": "research", "TOOLS": "web_data_yahoo_finance_business"}
        ctx = resolve_context(env)
        self.assertIn("web_data_github_repository_file", ctx.tool_names)  # group
        self.assertIn("web_data_yahoo_finance_business", ctx.tool_names)  # custom

    def test_case_insensitive_group_ids(self):
        ctx = resolve_context({"GROUPS": " EcOmMeRcE "})
        self.assertEqual(ctx.mode, "scoped")
        self.assertIn("web_data_amazon_product", ctx.tool_names)

    def test_unknown_group_and_tool_reported(self):
        ctx = resolve_context({"GROUPS": "nope", "TOOLS": "not_a_tool"})
        self.assertIn("nope", ctx.unknown_groups)
        self.assertIn("not_a_tool", ctx.unknown_tools)
        # nothing valid selected -> falls back to default base tools
        self.assertEqual(ctx.mode, "default")

    def test_no_duplicate_tools(self):
        ctx = resolve_context({"GROUPS": "ecommerce,social"})
        self.assertEqual(len(ctx.tool_names), len(set(ctx.tool_names)))

    def test_build_allowed_tools_helper(self):
        sel = build_allowed_tools(["ecommerce"], ["web_data_x_posts"])
        self.assertIn("web_data_amazon_product", sel.tool_names)
        self.assertIn("web_data_x_posts", sel.tool_names)
        self.assertEqual(sel.unknown_groups, [])
        self.assertEqual(sel.unknown_tools, [])


class TestTokenSavings(unittest.TestCase):
    def _tokens_for(self, env):
        specs = get_specs(resolve_context(env).tool_names)
        return definition_tokens([s.definition_payload() for s in specs])

    def test_scoping_reduces_definition_tokens(self):
        full = self._tokens_for(PRESETS["pro_mode"])
        one_group = self._tokens_for(PRESETS["ecommerce_group"])
        self.assertGreater(full, one_group)
        # A single group should be a large reduction vs the whole catalog.
        self.assertGreater(pct_reduction(full, one_group), 0.5)

    def test_handpicked_is_the_smallest(self):
        full = self._tokens_for(PRESETS["pro_mode"])
        picked = self._tokens_for(PRESETS["price_monitor"])
        self.assertGreater(pct_reduction(full, picked), 0.8)

    def test_estimate_tokens_monotonic(self):
        self.assertEqual(estimate_tokens(""), 0)
        self.assertLess(estimate_tokens("hello"), estimate_tokens("hello world"))


class TestStripMarkdown(unittest.TestCase):
    def test_removes_common_formatting(self):
        out = strip_markdown(SAMPLE_MARKDOWN_PAGE)
        self.assertNotIn("**", out)          # bold markers gone
        self.assertNotIn("![", out)          # image syntax gone
        self.assertFalse(out.lstrip().startswith("#"))  # heading marker gone
        self.assertNotIn("~~", out)          # strike-through gone

    def test_preserves_words(self):
        out = strip_markdown(SAMPLE_MARKDOWN_PAGE)
        for word in ["Headphones", "noise", "battery", "Bluetooth", "review"]:
            self.assertIn(word, out)
        # image alt text is kept
        self.assertIn("product hero image", out)

    def test_drops_link_urls_by_default(self):
        md = "See the [full spec sheet](https://example.com/specs) now."
        out = strip_markdown(md)
        self.assertIn("full spec sheet", out)
        self.assertNotIn("https://example.com/specs", out)

    def test_keep_link_urls_option(self):
        md = "See the [full spec sheet](https://example.com/specs) now."
        out = strip_markdown(md, keep_link_urls=True)
        self.assertIn("https://example.com/specs", out)

    def test_keeps_code_content(self):
        out = strip_markdown(SAMPLE_MARKDOWN_PAGE)
        self.assertIn("rating", out)   # content of the json code block survives
        self.assertIn("ANC", out)      # inline code content survives
        self.assertNotIn("```", out)   # fences reduced

    def test_reduces_tokens(self):
        before = estimate_tokens(SAMPLE_MARKDOWN_PAGE)
        after = estimate_tokens(strip_markdown(SAMPLE_MARKDOWN_PAGE))
        self.assertLess(after, before)


try:
    import mcp.types as _mcp_types  # noqa: F401
    from mcp_context_engineering.server import build_server
    _HAVE_MCP = True
except Exception:  # pragma: no cover
    _HAVE_MCP = False


@unittest.skipUnless(_HAVE_MCP, "mcp SDK not installed")
class TestServerWiring(unittest.TestCase):
    def _advertised(self, env):
        import mcp.types as t
        server, ctx = build_server(resolve_context(env))
        handler = server.request_handlers[t.ListToolsRequest]
        res = asyncio.run(handler(t.ListToolsRequest(method="tools/list")))
        return [tool.name for tool in res.root.tools], ctx

    def test_server_advertises_only_scoped_tools(self):
        names, ctx = self._advertised({"GROUPS": "ecommerce"})
        self.assertEqual(set(names), set(ctx.tool_names))
        self.assertNotIn("web_data_tiktok_posts", names)

    def test_call_tool_strips_markdown_output(self):
        import mcp.types as t
        server, _ = build_server(resolve_context({"GROUPS": "ecommerce"}))
        handler = server.request_handlers[t.CallToolRequest]
        req = t.CallToolRequest(
            method="tools/call",
            params=t.CallToolRequestParams(
                name="scrape_as_markdown", arguments={"url": "https://x"}),
        )
        res = asyncio.run(handler(req))
        text = res.root.content[0].text
        self.assertNotIn("**", text)
        self.assertIn("Headphones", text)

    def test_call_out_of_scope_tool_is_rejected(self):
        import mcp.types as t
        server, _ = build_server(resolve_context({"GROUPS": "ecommerce"}))
        handler = server.request_handlers[t.CallToolRequest]
        req = t.CallToolRequest(
            method="tools/call",
            params=t.CallToolRequestParams(
                name="web_data_tiktok_posts", arguments={"url": "https://x"}),
        )
        res = asyncio.run(handler(req))
        # The low-level server converts the raised error into an error result.
        self.assertTrue(res.root.isError)

    def test_markdown_tools_subset_of_catalog(self):
        self.assertTrue(MARKDOWN_TOOLS.issubset(set(CATALOG)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
