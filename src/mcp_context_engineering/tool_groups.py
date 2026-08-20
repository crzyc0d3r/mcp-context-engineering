"""Logical tool groups for a web-data MCP server.

The core idea of context engineering for MCP servers is that a client dumps
*every* advertised tool definition into the model's context window when it
connects. A server that exposes 30-60+ tools can burn 10k+ tokens on
definitions the agent will never call, which both wastes money and distracts
the model into mis-selecting or hallucinating tools.

Organising tools into coarse, purpose-driven groups lets an operator load only
the capabilities a given agent actually needs. A "social media agent" loads the
``social`` group; a "price monitor" hand-picks two or three e-commerce tools.

This module is the single source of truth for group membership. It is pure
Python (no third-party imports) so it can be used by the offline token report
and the unit tests without installing the MCP SDK.

The group layout mirrors the open-source Bright Data MCP server, which
popularised this pattern:
    https://github.com/brightdata/brightdata-mcp
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Set

# ``base_tools`` are generic capabilities that are useful no matter which
# vertical you scope to, so every group includes them. Keeping this list small
# is deliberate: they are the sensible default when no scoping is configured.
BASE_TOOLS: List[str] = [
    "search_engine",
    "scrape_as_markdown",
    "discover",
]


@dataclass(frozen=True)
class ToolGroup:
    """A named, purpose-driven bundle of tool names."""

    id: str
    name: str
    description: str
    # Group-specific tools; ``BASE_TOOLS`` are merged in by ``tools``.
    extra_tools: List[str] = field(default_factory=list)

    @property
    def tools(self) -> List[str]:
        """All tool names in this group (base tools first, de-duplicated)."""
        seen: Set[str] = set()
        ordered: List[str] = []
        for name in [*BASE_TOOLS, *self.extra_tools]:
            if name not in seen:
                seen.add(name)
                ordered.append(name)
        return ordered


# Ordered mapping of group id -> ToolGroup. The ids are what an operator passes
# via the ``GROUPS`` environment variable (comma separated, case-insensitive).
GROUPS: Dict[str, ToolGroup] = {
    "ecommerce": ToolGroup(
        id="ecommerce",
        name="E-commerce",
        description="Retail and marketplace datasets for product intel.",
        extra_tools=[
            "web_data_amazon_product",
            "web_data_amazon_product_reviews",
            "web_data_walmart_product",
            "web_data_ebay_product",
            "web_data_homedepot_products",
            "web_data_google_shopping",
        ],
    ),
    "social": ToolGroup(
        id="social",
        name="Social Media",
        description="Social networks, UGC platforms and creator insights.",
        extra_tools=[
            "web_data_linkedin_person_profile",
            "web_data_linkedin_company_profile",
            "web_data_instagram_profiles",
            "web_data_tiktok_posts",
            "web_data_facebook_posts",
            "web_data_x_posts",
            "web_data_youtube_videos",
            "web_data_reddit_posts",
        ],
    ),
    "business": ToolGroup(
        id="business",
        name="Business Intelligence",
        description="Company, review and location intelligence datasets.",
        extra_tools=[
            "web_data_crunchbase_company",
            "web_data_google_maps_reviews",
            "web_data_zillow_properties_listing",
        ],
    ),
    "research": ToolGroup(
        id="research",
        name="Research",
        description="Developer, news and reference data feeds.",
        extra_tools=[
            "web_data_github_repository_file",
            "web_data_reuter_news",
        ],
    ),
    "finance": ToolGroup(
        id="finance",
        name="Finance Intelligence",
        description="Company financials, market trends and financial news.",
        extra_tools=[
            "web_data_yahoo_finance_business",
        ],
    ),
    "app_stores": ToolGroup(
        id="app_stores",
        name="App Stores",
        description="iOS App Store and Google Play metadata.",
        extra_tools=[
            "web_data_google_play_store",
            "web_data_apple_app_store",
        ],
    ),
    "browser": ToolGroup(
        id="browser",
        name="Browser Automation",
        description="Scraping-browser automation suite for JS-heavy sites.",
        extra_tools=[
            "scraping_browser_navigate",
            "scraping_browser_click",
            "scraping_browser_get_text",
            "scraping_browser_screenshot",
        ],
    ),
    "advanced_scraping": ToolGroup(
        id="advanced_scraping",
        name="Advanced Scraping",
        description="Batch operations and high-throughput scraping utilities.",
        extra_tools=[
            "search_engine_batch",
            "scrape_batch",
            "extract",
            "session_stats",
        ],
    ),
}


def all_group_ids() -> List[str]:
    """Return every configurable group id, in declaration order."""
    return list(GROUPS.keys())


def all_tool_names() -> List[str]:
    """Return the full, de-duplicated catalog of tool names across all groups."""
    seen: Set[str] = set()
    ordered: List[str] = []
    for group in GROUPS.values():
        for name in group.tools:
            if name not in seen:
                seen.add(name)
                ordered.append(name)
    return ordered


def total_tool_count() -> int:
    """Total number of distinct tools the server *could* expose."""
    return len(all_tool_names())
