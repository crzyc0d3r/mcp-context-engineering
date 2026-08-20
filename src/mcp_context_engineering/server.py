"""A context-engineered MCP server (stdio transport).

The server advertises **only** the tools selected by the active configuration
(see :mod:`context_config`) and, for tools that return free-form Markdown,
strips token-wasting formatting from the result before returning it.

Run it directly:

    python -m mcp_context_engineering.server            # default base tools
    GROUPS=social python -m mcp_context_engineering.server
    TOOLS=web_data_amazon_product python -m mcp_context_engineering.server
    PRO_MODE=true python -m mcp_context_engineering.server   # everything

It speaks the Model Context Protocol over stdio, so it can be dropped into any
MCP client (Claude Desktop, Cursor, etc.) via the example configs in
``examples/``. All tool handlers return canned offline data - no API key and no
network access are required. Built on the official MCP Python SDK:
https://github.com/modelcontextprotocol/python-sdk
"""

from __future__ import annotations

import os
import sys
from typing import List, Optional, Tuple

import mcp.types as types
from mcp.server.lowlevel import Server

from .context_config import ResolvedContext, resolve_context
from .strip_markdown import strip_markdown
from .tool_catalog import CATALOG, MARKDOWN_TOOLS, get_specs

SERVER_NAME = "mcp-context-engineering"


def _strip_enabled() -> bool:
    """Output optimisation is on unless STRIP_MARKDOWN is explicitly false."""
    return str(os.environ.get("STRIP_MARKDOWN", "true")).strip().lower() != "false"


def build_server(
    context: Optional[ResolvedContext] = None,
) -> Tuple[Server, ResolvedContext]:
    """Create a :class:`Server` wired to the resolved tool set.

    Returns the server and the :class:`ResolvedContext` it was built from, so
    callers (and tests) can introspect exactly which tools are exposed without
    starting the stdio loop.
    """
    ctx = context if context is not None else resolve_context()
    scoped_specs = get_specs(ctx.tool_names)
    strip_on = _strip_enabled()

    server: Server = Server(SERVER_NAME)

    @server.list_tools()
    async def list_tools() -> List[types.Tool]:
        # Only the scoped specs are advertised, so only these definitions ever
        # reach the model's context window.
        return [
            types.Tool(
                name=spec.name,
                description=spec.description,
                inputSchema=spec.input_schema,
            )
            for spec in scoped_specs
        ]

    @server.call_tool()
    async def call_tool(name: str, arguments: dict) -> List[types.TextContent]:
        spec = CATALOG.get(name)
        if spec is None or name not in ctx.tool_names:
            # Never execute a tool that was not advertised in this scope.
            raise ValueError(f"Unknown or out-of-scope tool: {name!r}")

        output = spec.handler(arguments or {})
        if strip_on and name in MARKDOWN_TOOLS:
            output = strip_markdown(output)
        return [types.TextContent(type="text", text=output)]

    return server, ctx


def _log_startup(ctx: ResolvedContext) -> None:
    """Print a human-readable summary to stderr (never stdout, which is MCP)."""
    print(
        f"[{SERVER_NAME}] mode={ctx.mode} "
        f"tools={ctx.tool_count} "
        f"strip_markdown={_strip_enabled()}",
        file=sys.stderr,
    )
    if ctx.unknown_groups:
        print(f"[{SERVER_NAME}] WARNING unknown groups ignored: "
              f"{ctx.unknown_groups}", file=sys.stderr)
    if ctx.unknown_tools:
        print(f"[{SERVER_NAME}] WARNING unknown tools ignored: "
              f"{ctx.unknown_tools}", file=sys.stderr)
    print(f"[{SERVER_NAME}] exposing: {', '.join(ctx.tool_names)}",
          file=sys.stderr)


async def _run() -> None:
    from mcp.server.stdio import stdio_server

    server, ctx = build_server()
    _log_startup(ctx)
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main() -> None:
    import anyio

    anyio.run(_run)


if __name__ == "__main__":
    main()
