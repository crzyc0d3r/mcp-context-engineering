"""The full catalog of web-data tools, with offline mock handlers.

Each entry carries the three things that matter for context engineering:

* ``name``        - the tool id (must match :mod:`tool_groups`).
* ``description`` - the natural-language docstring the client shows the model.
* ``input_schema``- the JSON Schema for the tool's arguments.

Together, ``description`` + ``input_schema`` are exactly what an MCP client
serialises into the model's context when the server advertises a tool, so this
is what we measure and try to shrink.

Every tool also has a ``handler``: a pure-Python function that returns *canned*
sample output. There is no network access and no API key anywhere - the point
of this project is to demonstrate the context-engineering pattern, not to scrape
live sites. A real deployment would swap these handlers for calls to an actual
web-data backend (for example the open-source Bright Data MCP server:
https://github.com/brightdata/brightdata-mcp).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List

from .tool_groups import all_tool_names

# A handler takes the parsed arguments dict and returns a text payload.
Handler = Callable[[Dict[str, Any]], str]


@dataclass(frozen=True)
class ToolSpec:
    """Everything needed to advertise and execute one tool."""

    name: str
    description: str
    input_schema: Dict[str, Any]
    handler: Handler

    def definition_payload(self) -> Dict[str, Any]:
        """The dict an MCP client puts into context for this tool.

        This mirrors the ``{name, description, inputSchema}`` shape the MCP
        wire protocol uses for ``tools/list`` responses.
        """
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema,
        }


# --------------------------------------------------------------------------- #
# Small helpers for building schemas and canned outputs.
# --------------------------------------------------------------------------- #

def _obj(**properties: Dict[str, Any]) -> Dict[str, Any]:
    """Build a JSON-Schema object with all listed properties required."""
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties.keys()),
        "additionalProperties": False,
    }


_URL = {"type": "string", "description": "The full target URL to fetch."}
_QUERY = {"type": "string", "description": "The search query string."}


# A sample markdown page reused by scrape-style tools. It is intentionally full
# of markdown formatting so the strip-markdown optimiser has something to trim.
SAMPLE_MARKDOWN_PAGE = """# Wireless Noise-Cancelling Headphones

![product hero image](https://cdn.example.com/img/headphones-hero.png)

**Price:** ~~$349.00~~ **$279.99**  ·  *In stock*

## Overview

These **over-ear** headphones deliver _industry-leading_ noise cancellation and
up to **30 hours** of battery life. Read the [full spec sheet](https://example.com/specs)
for details.

### Top review

> "Genuinely the best pair I have owned. The `ANC` mode is *incredible* on flights."
> -- verified buyer, ****5/5 stars****

- Bluetooth 5.3
- Multipoint pairing
- USB-C fast charge

```json
{"rating": 4.6, "reviews": 12843}
```
"""


def _canned(kind: str) -> Handler:
    """Return a handler that emits a canned payload for the given tool kind."""

    def handler(args: Dict[str, Any]) -> str:
        if kind == "markdown":
            return SAMPLE_MARKDOWN_PAGE
        if kind == "serp":
            q = args.get("query", "example")
            return (
                f"# Search results for: {q}\n\n"
                f"1. [{q} - Official Site](https://example.com/1)\n"
                f"2. [Best {q} in 2026](https://example.com/2)\n"
                f"3. [{q} reviews and ratings](https://example.com/3)\n"
            )
        # Structured data tools return a compact JSON-ish record.
        target = args.get("url") or args.get("query") or "sample"
        return (
            "{"
            f'"tool": "{kind}", "target": "{target}", '
            '"status": "ok", "sample": true, '
            '"fields": {"title": "Sample record", "value": 42}'
            "}"
        )

    return handler


# --------------------------------------------------------------------------- #
# Catalog definition. Descriptions are deliberately written the way real MCP
# tools document themselves, because their length is what drives token cost.
# --------------------------------------------------------------------------- #

_SPECS: List[ToolSpec] = [
    # --- base tools (present in every group) ---
    ToolSpec(
        "search_engine",
        "Scrape search-engine results from Google, Bing or Yandex and return "
        "the SERP as JSON or Markdown (URL, title, description). Ideal for "
        "gathering current information, news and detailed search results.",
        _obj(query=_QUERY,
             engine={"type": "string", "enum": ["google", "bing", "yandex"],
                     "description": "Search engine to use."}),
        _canned("serp"),
    ),
    ToolSpec(
        "scrape_as_markdown",
        "Fetch a single web page and return its content converted to clean "
        "Markdown. Works on bot-protected and JS-heavy pages via an unlocking "
        "proxy layer.",
        _obj(url=_URL),
        _canned("markdown"),
    ),
    ToolSpec(
        "discover",
        "Discover crawlable URLs and datasets available for a given domain or "
        "topic before committing to a full scrape.",
        _obj(query=_QUERY),
        _canned("discover"),
    ),
    # --- ecommerce ---
    ToolSpec(
        "web_data_amazon_product",
        "Return a structured Amazon product record (title, price, rating, "
        "availability, specifications) for a product URL.",
        _obj(url=_URL),
        _canned("amazon_product"),
    ),
    ToolSpec(
        "web_data_amazon_product_reviews",
        "Return structured Amazon customer reviews (rating, title, body, date, "
        "verified flag) for a product URL as Markdown.",
        _obj(url=_URL),
        _canned("markdown"),
    ),
    ToolSpec(
        "web_data_walmart_product",
        "Return a structured Walmart product record for a product URL.",
        _obj(url=_URL),
        _canned("walmart_product"),
    ),
    ToolSpec(
        "web_data_ebay_product",
        "Return a structured eBay listing record (price, bids, seller, "
        "condition) for a listing URL.",
        _obj(url=_URL),
        _canned("ebay_product"),
    ),
    ToolSpec(
        "web_data_homedepot_products",
        "Return a structured Home Depot product record for a product URL.",
        _obj(url=_URL),
        _canned("homedepot_products"),
    ),
    ToolSpec(
        "web_data_google_shopping",
        "Return Google Shopping offers (merchant, price, shipping) for a "
        "product query or URL.",
        _obj(query=_QUERY),
        _canned("google_shopping"),
    ),
    # --- social ---
    ToolSpec(
        "web_data_linkedin_person_profile",
        "Return a structured LinkedIn person profile (headline, experience, "
        "education, skills) for a profile URL.",
        _obj(url=_URL),
        _canned("linkedin_person_profile"),
    ),
    ToolSpec(
        "web_data_linkedin_company_profile",
        "Return a structured LinkedIn company profile for a company URL.",
        _obj(url=_URL),
        _canned("linkedin_company_profile"),
    ),
    ToolSpec(
        "web_data_instagram_profiles",
        "Return a structured Instagram profile (followers, bio, recent posts) "
        "for a profile URL.",
        _obj(url=_URL),
        _canned("instagram_profiles"),
    ),
    ToolSpec(
        "web_data_tiktok_posts",
        "Return structured TikTok post metadata (caption, likes, shares, "
        "comments) for a post URL.",
        _obj(url=_URL),
        _canned("tiktok_posts"),
    ),
    ToolSpec(
        "web_data_facebook_posts",
        "Return structured Facebook post data for a post URL.",
        _obj(url=_URL),
        _canned("facebook_posts"),
    ),
    ToolSpec(
        "web_data_x_posts",
        "Return structured X (Twitter) post data (text, metrics, author) for a "
        "post URL.",
        _obj(url=_URL),
        _canned("x_posts"),
    ),
    ToolSpec(
        "web_data_youtube_videos",
        "Return structured YouTube video metadata (title, views, channel, "
        "description) for a video URL.",
        _obj(url=_URL),
        _canned("youtube_videos"),
    ),
    ToolSpec(
        "web_data_reddit_posts",
        "Return a structured Reddit post with its top comments for a post URL.",
        _obj(url=_URL),
        _canned("reddit_posts"),
    ),
    # --- business ---
    ToolSpec(
        "web_data_crunchbase_company",
        "Return a structured Crunchbase company profile (funding, employees, "
        "founders) for a company URL.",
        _obj(url=_URL),
        _canned("crunchbase_company"),
    ),
    ToolSpec(
        "web_data_google_maps_reviews",
        "Return structured Google Maps reviews for a place URL as Markdown.",
        _obj(url=_URL),
        _canned("markdown"),
    ),
    ToolSpec(
        "web_data_zillow_properties_listing",
        "Return a structured Zillow property listing (price, beds, baths, "
        "history) for a listing URL.",
        _obj(url=_URL),
        _canned("zillow_properties_listing"),
    ),
    # --- research ---
    ToolSpec(
        "web_data_github_repository_file",
        "Return the raw contents and metadata of a file in a public GitHub "
        "repository.",
        _obj(url=_URL),
        _canned("github_repository_file"),
    ),
    ToolSpec(
        "web_data_reuter_news",
        "Return a structured Reuters news article (headline, body, published "
        "date) for an article URL.",
        _obj(url=_URL),
        _canned("reuter_news"),
    ),
    # --- finance ---
    ToolSpec(
        "web_data_yahoo_finance_business",
        "Return structured Yahoo Finance company data (quote, market cap, key "
        "statistics, trend) for a ticker or URL.",
        _obj(url=_URL),
        _canned("yahoo_finance_business"),
    ),
    # --- app stores ---
    ToolSpec(
        "web_data_google_play_store",
        "Return structured Google Play app metadata (rating, installs, "
        "reviews) for an app URL.",
        _obj(url=_URL),
        _canned("google_play_store"),
    ),
    ToolSpec(
        "web_data_apple_app_store",
        "Return structured Apple App Store app metadata for an app URL.",
        _obj(url=_URL),
        _canned("apple_app_store"),
    ),
    # --- browser automation ---
    ToolSpec(
        "scraping_browser_navigate",
        "Navigate the managed scraping browser to a URL and return the "
        "resulting page state.",
        _obj(url=_URL),
        _canned("browser_navigate"),
    ),
    ToolSpec(
        "scraping_browser_click",
        "Click an element in the managed scraping browser identified by a CSS "
        "selector.",
        _obj(selector={"type": "string",
                       "description": "CSS selector of the element to click."}),
        _canned("browser_click"),
    ),
    ToolSpec(
        "scraping_browser_get_text",
        "Return the visible text of the current scraping-browser page or of a "
        "specific element.",
        _obj(selector={"type": "string",
                       "description": "Optional CSS selector to scope the text."}),
        _canned("markdown"),
    ),
    ToolSpec(
        "scraping_browser_screenshot",
        "Capture a screenshot of the current scraping-browser page and return "
        "a reference to the image.",
        _obj(full_page={"type": "boolean",
                        "description": "Capture the full scrollable page."}),
        _canned("browser_screenshot"),
    ),
    # --- advanced scraping ---
    ToolSpec(
        "search_engine_batch",
        "Run many search-engine queries in a single high-throughput batch and "
        "return all SERPs.",
        _obj(queries={"type": "array", "items": {"type": "string"},
                      "description": "List of query strings to run."}),
        _canned("search_engine_batch"),
    ),
    ToolSpec(
        "scrape_batch",
        "Scrape many URLs in a single high-throughput batch and return their "
        "contents as Markdown.",
        _obj(urls={"type": "array", "items": {"type": "string"},
                   "description": "List of URLs to scrape."}),
        _canned("scrape_batch"),
    ),
    ToolSpec(
        "extract",
        "Extract structured fields from an arbitrary page using a natural "
        "language extraction instruction.",
        _obj(url=_URL,
             instruction={"type": "string",
                          "description": "What to extract, in plain English."}),
        _canned("extract"),
    ),
    ToolSpec(
        "session_stats",
        "Return usage statistics for the current scraping session (calls made, "
        "bytes transferred, tools used).",
        _obj(),
        _canned("session_stats"),
    ),
]


# Public lookup table: name -> ToolSpec.
CATALOG: Dict[str, ToolSpec] = {spec.name: spec for spec in _SPECS}

# Tools whose output is free-form Markdown (a web page or reviews) rather than a
# compact structured record. Only these benefit from the strip-markdown pass;
# running it over already-compact JSON would risk mangling it, so the server
# leaves structured tools untouched.
MARKDOWN_TOOLS: frozenset = frozenset({
    "search_engine",
    "scrape_as_markdown",
    "web_data_amazon_product_reviews",
    "web_data_google_maps_reviews",
    "scraping_browser_get_text",
    "scrape_batch",
})


def _validate_catalog() -> None:
    """Fail fast if groups reference tools that have no spec (or vice versa)."""
    catalog_names = set(CATALOG)
    group_names = set(all_tool_names())
    missing_specs = group_names - catalog_names
    orphan_specs = catalog_names - group_names
    if missing_specs:
        raise RuntimeError(
            f"Groups reference tools with no ToolSpec: {sorted(missing_specs)}"
        )
    if orphan_specs:
        raise RuntimeError(
            f"ToolSpecs not present in any group: {sorted(orphan_specs)}"
        )


_validate_catalog()


def get_specs(names: List[str]) -> List[ToolSpec]:
    """Return the specs for ``names`` in the given order, skipping unknowns."""
    return [CATALOG[n] for n in names if n in CATALOG]
