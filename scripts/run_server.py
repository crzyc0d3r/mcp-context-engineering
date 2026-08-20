#!/usr/bin/env python3
"""Launch the context-engineered MCP server over stdio.

A thin wrapper so the server can be started from a checkout without installing
the package. Configuration is read from the environment (see README):

    GROUPS=social python scripts/run_server.py
    TOOLS=web_data_amazon_product,web_data_ebay_product python scripts/run_server.py
    PRO_MODE=true python scripts/run_server.py

This is the command an MCP client (e.g. Claude Desktop) invokes; see the
example configs in ``examples/``.
"""

from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_SRC = os.path.join(os.path.dirname(_HERE), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from mcp_context_engineering.server import main

if __name__ == "__main__":
    main()
