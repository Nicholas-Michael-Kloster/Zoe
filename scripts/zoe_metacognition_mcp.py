#!/usr/bin/env python3
"""Pure-stdlib JSON-RPC 2.0 stdio MCP launcher for Zoe Operational Metacognition.

Exposes 7 stateless, 0-cloud-token tools on stdio (newline-delimited JSON-RPC):
  - meta_evaluate_breadth
  - meta_evaluate_shift
  - meta_semantic_autonomy
  - meta_evaluate_consensus
  - meta_check_integrity
  - meta_verify_proof_packet
  - meta_behavioral_tomography
"""

from __future__ import annotations

from pathlib import Path
import sys

_REPO_ROOT = Path(__file__).resolve().parents[1]
_PKG_SRC = _REPO_ROOT / "components" / "zoe-metacognition" / "src"
if _PKG_SRC.is_dir() and str(_PKG_SRC) not in sys.path:
    sys.path.insert(0, str(_PKG_SRC))

from zoe_metacognition.mcp_server import (  # noqa: E402
    DEFAULT_PROTOCOL_VERSION,
    SERVER_NAME,
    SERVER_VERSION,
    TOOLS,
    handle_request,
    serve_stdio,
)

__all__ = [
    "DEFAULT_PROTOCOL_VERSION",
    "SERVER_NAME",
    "SERVER_VERSION",
    "TOOLS",
    "handle_request",
    "serve_stdio",
]


if __name__ == "__main__":
    raise SystemExit(serve_stdio())
