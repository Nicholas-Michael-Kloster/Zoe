#!/usr/bin/env python3
"""Pure-stdlib JSON-RPC 2.0 stdio MCP server for Zoe Cognitive Stem-Layering.

Exposes four focused tools on stdio (newline-delimited JSON-RPC; logs to stderr):
  - route_cognitive_stem
  - build_antigravity_sdk_config
  - eliza_studio_status
  - run_local_stem_turn
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List
from urllib import error as urlerror, request as urlrequest

_REPO_ROOT = Path(__file__).resolve().parents[1]
_ZOE_AUTONOMY_SRC = _REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
if _ZOE_AUTONOMY_SRC.is_dir() and str(_ZOE_AUTONOMY_SRC) not in sys.path:
    sys.path.insert(0, str(_ZOE_AUTONOMY_SRC))

from zoe_autonomy.stem_layering import (  # noqa: E402
    DEFAULT_ELIZA_STUDIO_URL,
    DEFAULT_LOCAL_QWEN_MODEL,
    DEFAULT_LOCAL_QWEN_URL,
    DEFAULT_OLLAMA_URL,
    DEFAULT_ROME_URL,
    DEFAULT_TAU,
    _assert_loopback_url,
    build_sdk_descriptor,
    constitutional_flags,
    probe_local_endpoints,
    probe_local_qwen,
    route_stem,
)
from zoe_autonomy.zoe_eliza import LocalLLMBridge, ZoeElizaEngine  # noqa: E402

SERVER_NAME = "zoe-stem-layering"
SERVER_VERSION = "0.1.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
ELIZA_STUDIO_URL = DEFAULT_ELIZA_STUDIO_URL

TOOLS: List[Dict[str, Any]] = [
    {
        "name": "route_cognitive_stem",
        "description": (
            "Route a task across Zoe's 5 Cognitive Stem-Layering tiers "
            "(gear1_eliza, local_qwen, flash_lite, flash, pro + /teamwork) "
            "using Kloster Operational Metacognition A_tau(p)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Task or prompt to route."},
                "offline_only": {"type": "boolean", "default": False},
                "privacy_sensitive": {"type": "boolean", "default": False},
                "files_count": {"type": "integer", "minimum": 0, "default": 1},
                "multi_file": {"type": "boolean", "default": False},
                "probe_local": {"type": "boolean", "default": False},
                "local_qwen_available": {"type": ["boolean", "null"], "default": None},
                "local_qwen_url": {"type": "string", "default": DEFAULT_LOCAL_QWEN_URL},
                "tau": {"type": "number", "default": DEFAULT_TAU},
                "quorum_distributions": {"type": ["array", "null"], "default": None},
                "quorum_weights": {"type": ["array", "null"], "default": None},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "build_antigravity_sdk_config",
        "description": (
            "Construct or validate an Antigravity SDK config descriptor "
            "(GeminiModelOptions with ThinkingLevel or LocalOpenAIAgentConfig.lightweight() "
            "for Qwen2.5-3B on 127.0.0.1:8080). Lazy-imports google.antigravity if installed."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "tier": {
                    "type": "string",
                    "enum": ["gear1_eliza", "local_qwen", "flash_lite", "flash", "pro"],
                },
                "thinking_level": {
                    "type": ["string", "null"],
                    "enum": ["minimal", "low", "medium", "high", "xhigh", None],
                    "default": None,
                },
            },
            "required": ["tier"],
        },
    },
    {
        "name": "eliza_studio_status",
        "description": (
            "Loopback health probe of local llama-server (127.0.0.1:8080/v1/models), "
            "Eliza-GEM Studio (127.0.0.1:8765/api/status), Browser Rome (127.0.0.1:8774/api/health), "
            "and local Ollama (127.0.0.1:11434/api/tags)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "llama_url": {"type": "string", "default": DEFAULT_LOCAL_QWEN_URL},
                "studio_url": {"type": "string", "default": DEFAULT_ELIZA_STUDIO_URL},
                "rome_url": {"type": "string", "default": DEFAULT_ROME_URL},
                "ollama_url": {"type": "string", "default": DEFAULT_OLLAMA_URL},
            },
        },
    },
    {
        "name": "run_local_stem_turn",
        "description": (
            "Execute a strictly loopback zero-cloud-token conversational turn via "
            "LocalLLMBridge (127.0.0.1:8080) or ZoeElizaEngine Gear 1 fallback."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "User message for local execution."},
                "gear": {
                    "type": "string",
                    "enum": ["auto", "gear1", "gear2", "local_qwen"],
                    "default": "auto",
                },
                "state_dir": {
                    "type": ["string", "null"],
                    "description": "Optional override directory for Zoe Eliza session state.",
                    "default": None,
                },
            },
            "required": ["prompt"],
        },
    },
]


def _get_loopback_json(url: str, timeout_sec: float = 0.8) -> Dict[str, Any]:
    clean_url = _assert_loopback_url(url)
    req = urlrequest.Request(clean_url, method="GET", headers={"Accept": "application/json"})
    try:
        with urlrequest.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return {"available": True, "url": clean_url, "data": data}
    except (urlerror.URLError, TimeoutError, ValueError, OSError) as exc:
        return {"available": False, "url": clean_url, "reason": str(exc)}


def tool_route_cognitive_stem(args: Dict[str, Any]) -> Dict[str, Any]:
    prompt = str(args.get("prompt") or "")
    raw_fc = args.get("files_count", 1)
    if isinstance(raw_fc, bool):
        raise ValueError("files_count must be a nonnegative integer, not bool")
    files_count = int(raw_fc)
    local_qwen_available = args.get("local_qwen_available", None)
    if local_qwen_available is not None and not isinstance(local_qwen_available, bool):
        raise ValueError("local_qwen_available must be boolean or null")
    raw_tau = args.get("tau", DEFAULT_TAU)
    if isinstance(raw_tau, bool):
        raise ValueError("tau must be a number in (0, 1), not bool")
    tau = float(raw_tau)
    quorum_distributions = args.get("quorum_distributions", None)
    quorum_weights = args.get("quorum_weights", None)
    local_qwen_url = _assert_loopback_url(str(args.get("local_qwen_url") or DEFAULT_LOCAL_QWEN_URL))
    decision = route_stem(
        prompt,
        offline_only=bool(args.get("offline_only", False)),
        privacy_sensitive=bool(args.get("privacy_sensitive", False)),
        files_count=files_count,
        multi_file=bool(args.get("multi_file", False)),
        local_qwen_available=local_qwen_available,
        probe_local=bool(args.get("probe_local", False)),
        local_qwen_url=local_qwen_url,
        tau=tau,
        quorum_distributions=quorum_distributions,
        quorum_weights=quorum_weights,
    )
    return decision.to_dict()


def tool_build_antigravity_sdk_config(args: Dict[str, Any]) -> Dict[str, Any]:
    tier = str(args.get("tier") or "")
    thinking_level = args.get("thinking_level")
    if isinstance(thinking_level, str):
        normalized_level = thinking_level.strip().lower()
        alias_map = {
            "extra_high": "xhigh",
            "x_high": "xhigh",
        }
        thinking_level = alias_map.get(normalized_level, normalized_level)
    descriptor = build_sdk_descriptor(tier, thinking_level=thinking_level)

    sdk_installed = False
    sdk_payload: Dict[str, Any] | None = None
    try:
        from google.antigravity.connections.local.local_openai_connection_config import (  # type: ignore[import-not-found]
            LocalOpenAIAgentConfig,
        )
        from google.antigravity.models import GeminiModelOptions, ThinkingLevel  # type: ignore[import-not-found]

        sdk_installed = True
        if tier == "local_qwen":
            cfg = LocalOpenAIAgentConfig(
                model=DEFAULT_LOCAL_QWEN_MODEL,
                base_url=f"{DEFAULT_LOCAL_QWEN_URL}/v1",
            ).lightweight()
            sdk_payload = {"constructed_type": type(cfg).__name__, "model": cfg.model, "base_url": cfg.base_url}
        elif tier in {"flash_lite", "flash", "pro"}:
            lvl_str = descriptor["thinking_level"]
            opts = GeminiModelOptions(thinking_level=ThinkingLevel(lvl_str))
            sdk_payload = {"constructed_type": type(opts).__name__, "thinking_level": str(opts.thinking_level)}
        else:
            sdk_payload = {"constructed_type": "ZoeElizaEngine", "gear": "gear1"}
    except ImportError:
        sdk_installed = False

    return {
        "sdk_installed": sdk_installed,
        "sdk_payload": sdk_payload,
        "config_descriptor": descriptor,
        "constitutional": constitutional_flags(cloud_tokens_used=0),
    }


def tool_eliza_studio_status(args: Dict[str, Any]) -> Dict[str, Any]:
    llama_url = str(args.get("llama_url") or DEFAULT_LOCAL_QWEN_URL)
    studio_url = str(args.get("studio_url") or ELIZA_STUDIO_URL)
    rome_url = str(args.get("rome_url") or DEFAULT_ROME_URL)
    ollama_url = str(args.get("ollama_url") or DEFAULT_OLLAMA_URL)
    status = probe_local_endpoints(
        llama_url=llama_url,
        studio_url=studio_url,
        rome_url=rome_url,
        ollama_url=ollama_url,
        timeout_sec=0.8,
    )
    if "cached_local_models" not in status:
        status["cached_local_models"] = []
    return status


def tool_run_local_stem_turn(args: Dict[str, Any]) -> Dict[str, Any]:
    prompt = str(args.get("prompt") or "").strip()
    if not prompt:
        raise ValueError("prompt must not be empty")
    gear_arg = str(args.get("gear") or "auto").lower()
    if gear_arg not in {"auto", "gear1", "gear2", "local_qwen"}:
        raise ValueError(f"invalid gear {gear_arg!r}; expected auto|gear1|gear2|local_qwen")

    preferred_model = DEFAULT_LOCAL_QWEN_MODEL
    if gear_arg == "gear1":
        resolved_gear = "gear1"
    else:
        qwen = probe_local_qwen(DEFAULT_LOCAL_QWEN_URL, timeout_sec=0.6)
        advertised = [str(m) for m in (qwen.get("models") or []) if m]
        if qwen.get("available"):
            if advertised:
                preferred_model = advertised[0]
            resolved_gear = "gear2"
        else:
            resolved_gear = "gear1" if gear_arg == "auto" else "gear2"

    state_dir = args.get("state_dir") or os.environ.get("ZOE_ELIZA_STATE_DIR")
    bridge = LocalLLMBridge(llama_server_url=DEFAULT_LOCAL_QWEN_URL, preferred_model=preferred_model)
    engine = ZoeElizaEngine(
        _REPO_ROOT,
        state_dir=state_dir,
        default_gear=resolved_gear,
        llm_bridge=bridge,
    )
    res = engine.respond(prompt, gear=resolved_gear)
    return {
        "reply": res["reply"],
        "mode": res["mode"],
        "gear_requested": res["gear_requested"],
        "gear_used": res["gear_used"],
        "gear2_note": res.get("gear2_note"),
        "selected_local_model": preferred_model if res["gear_used"] == "gear2" else "local-eliza-gear1",
        "latency_ms": res["latency_ms"],
        "metacognition": res["metacognition"],
        "citations": [{"citation": c["citation"], "score": c["score"]} for c in res.get("citations", [])],
        "cloud_tokens_used": 0,
        "external_actions": 0,
        "constitutional": constitutional_flags(cloud_tokens_used=0),
    }


_TOOL_DISPATCH = {
    "route_cognitive_stem": tool_route_cognitive_stem,
    "build_antigravity_sdk_config": tool_build_antigravity_sdk_config,
    "eliza_studio_status": tool_eliza_studio_status,
    "run_local_stem_turn": tool_run_local_stem_turn,
}


def handle_request(req: Dict[str, Any]) -> Dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")

    # Notifications have no id and expect no response.
    if req_id is None:
        return None

    def ok(result: Any) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": result}

    def err(code: int, message: str) -> Dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}

    raw_params = req.get("params")
    if raw_params is None:
        params: Dict[str, Any] = {}
    elif not isinstance(raw_params, dict):
        return err(-32602, "params must be a JSON object")
    else:
        params = raw_params

    if method == "initialize":
        proto = str(params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION)
        return ok(
            {
                "protocolVersion": proto,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            }
        )
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name")
        raw_arguments = params.get("arguments")
        arguments = {} if raw_arguments is None else raw_arguments
        if name not in _TOOL_DISPATCH:
            return err(-32602, f"Unknown tool: {name!r}")
        if not isinstance(arguments, dict):
            return err(-32602, "Tool arguments must be a JSON object")
        try:
            payload = _TOOL_DISPATCH[name](arguments)
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2, sort_keys=True)}],
                    "structuredContent": payload,
                    "isError": False,
                }
            )
        except Exception as exc:  # noqa: BLE001
            error_payload = {"error": str(exc)}
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(error_payload, indent=2)}],
                    "structuredContent": error_payload,
                    "isError": True,
                }
            )
    return err(-32601, f"Method not found: {method!r}")


def serve_stdio() -> int:
    while True:
        line = sys.stdin.readline()
        if not line:
            break
        raw = line.strip()
        if not raw:
            continue
        try:
            req = json.loads(raw)
        except json.JSONDecodeError as exc:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        if not isinstance(req, dict):
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
            continue
        try:
            resp = handle_request(req)
        except Exception as exc:  # noqa: BLE001
            req_id = req.get("id")
            if req_id is not None:
                resp = {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32603, "message": f"Internal error: {exc}"}}
            else:
                resp = None
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    print(f"[{SERVER_NAME}] starting stdio MCP server", file=sys.stderr)
    raise SystemExit(serve_stdio())
