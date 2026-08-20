"""Context engineering for MCP servers.

A small, self-contained project that demonstrates two techniques for keeping an
MCP server's footprint in the model's context window small:

1. **Tool scoping** - only advertise the tools an agent actually needs, chosen
   by logical group or by hand, instead of dumping the entire catalog.
2. **Output optimisation** - strip token-wasting Markdown formatting from tool
   results before they enter the context.

Public API re-exports the pieces most callers need.
"""

from .context_config import (
    PRESETS,
    ResolvedContext,
    build_allowed_tools,
    resolve_context,
)
from .strip_markdown import StripResult, strip_markdown, strip_markdown_report
from .token_utils import definition_tokens, estimate_tokens, pct_reduction
from .tool_catalog import CATALOG, ToolSpec, get_specs
from .tool_groups import (
    BASE_TOOLS,
    GROUPS,
    ToolGroup,
    all_group_ids,
    all_tool_names,
    total_tool_count,
)

__all__ = [
    "PRESETS",
    "ResolvedContext",
    "build_allowed_tools",
    "resolve_context",
    "StripResult",
    "strip_markdown",
    "strip_markdown_report",
    "definition_tokens",
    "estimate_tokens",
    "pct_reduction",
    "CATALOG",
    "ToolSpec",
    "get_specs",
    "BASE_TOOLS",
    "GROUPS",
    "ToolGroup",
    "all_group_ids",
    "all_tool_names",
    "total_tool_count",
]

__version__ = "0.1.0"
