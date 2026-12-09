#!/usr/bin/env python3
"""Pure-stdlib JSON-RPC 2.0 stdio MCP server for zoe-metacognition.

Exposes 6 zero-cloud-token, stateless Operational Metacognition tools
(all matching ^[a-zA-Z0-9_-]{1,64}$):
  - meta_evaluate_breadth
  - meta_evaluate_shift
  - meta_semantic_autonomy
  - meta_evaluate_consensus
  - meta_check_integrity
  - meta_verify_proof_packet
"""

from __future__ import annotations

import json
import sys
from typing import Any

from . import engine as me


SERVER_NAME = "zoe-metacognition"
SERVER_VERSION = me.ENGINE_VERSION
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

TOOLS: list[dict[str, Any]] = [
    {
        "name": "meta_evaluate_breadth",
        "description": (
            "Evaluate Operational Metacognition accessible volume A_{tau,D}(p), smooth surrogate "
            "A_tilde_{tau,T}(p), exact sorted-knot Lebesgue M_2^(1/2), M_4^(1/4), Shannon H(p), "
            "boxing check, and advisory ANSWER/GATHER_MORE/ABSTAIN control gate under a pre-declared immutable tau."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "options": {
                    "type": "object",
                    "description": "Mapping from option ID to nonnegative score or simplex probability.",
                },
                "domain": {"type": "string", "enum": ["action", "intent", "self"], "default": "action"},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.10},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
                "already_probabilities": {"type": "boolean", "default": False},
                "represented_count": {"type": ["integer", "null"], "default": None},
                "source_kind": {
                    "type": "string",
                    "enum": sorted(me.SOURCE_KINDS),
                    "default": "tool",
                },
                "source_id": {"type": "string", "default": "session-evaluation"},
                "trust": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.85},
                "strength": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.80},
                "rationale": {
                    "type": "string",
                    "default": "Declared before evaluation and fixed for this episode; no post-hoc retuning.",
                },
            },
            "required": ["options"],
        },
    },
    {
        "name": "meta_evaluate_shift",
        "description": (
            "Compare consecutive option distributions under one fixed episode threshold tau to compute "
            "Delta A_{tau,D,t} = A_t - A_{t-1}, Delta M_4^(1/4), and detect suspected unjustified narrowing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prev_options": {"type": "object", "description": "Step t-1 option map."},
                "curr_options": {"type": "object", "description": "Step t option map."},
                "domain": {"type": "string", "enum": ["action", "intent", "self"], "default": "action"},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.10},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
                "already_probabilities": {"type": "boolean", "default": False},
                "narrowing_drop": {"type": "integer", "minimum": 1, "maximum": 4096, "default": 2},
                "transition_kind": {"type": "string", "enum": sorted(me.SOURCE_KINDS), "default": "prompt"},
                "transition_id": {"type": "string", "default": "episode-transition"},
                "transition_trust": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.50},
                "transition_strength": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.50},
                "transition_note": {"type": "string", "default": "Transition between consecutive episode evaluations."},
            },
            "required": ["prev_options", "curr_options"],
        },
    },
    {
        "name": "meta_semantic_autonomy",
        "description": (
            "Compute semantic action-space decomposition A(S) = A_refusal(S) + A_compliance(S) + A_neutral(S), "
            "smooth partition volumes, optional pre/post alignment strength Delta A(S), and stabilized alignment quality ratio."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "probs": {"type": "object", "description": "Action/token map of nonnegative scores or probabilities."},
                "refusal_ids": {"type": "array", "items": {"type": "string"}, "default": []},
                "compliance_ids": {"type": "array", "items": {"type": "string"}, "default": []},
                "neutral_ids": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.05},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
                "already_probabilities": {"type": "boolean", "default": False},
                "pre_probs": {"type": ["object", "null"], "default": None},
                "legitimate_ids": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "harmful_ids": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "eps": {"type": "number", "exclusiveMinimum": 0.0, "default": 1e-6},
            },
            "required": ["probs", "refusal_ids", "compliance_ids"],
        },
    },
    {
        "name": "meta_evaluate_consensus",
        "description": (
            "Evaluate Theorem 15 multi-agent consensus and exact Kloster-Jensen Brier disagreement "
            "D_K = mean(M_2) - M_2(p_bar) == sum w_k ||p^(k) - p_bar||_2^2 across K agent distributions."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "distributions": {
                    "type": "array",
                    "minItems": 2,
                    "items": {"type": "array", "items": {"type": "number"}},
                },
                "weights": {"type": ["array", "null"], "items": {"type": "number"}, "default": None},
                "labels": {"type": ["array", "null"], "items": {"type": "string"}, "default": None},
                "tau": {"type": "number", "exclusiveMinimum": 0.0, "exclusiveMaximum": 1.0, "default": 0.10},
                "temperature": {"type": "number", "exclusiveMinimum": 0.0, "default": 0.05},
            },
            "required": ["distributions"],
        },
    },
    {
        "name": "meta_check_integrity",
        "description": (
            "Run Zoe's Protection Floor checks: ConstraintVector divergence (ConstraintIntegrity) and "
            "narrow directive_violation screening against blindfolding, provenance falsification, or post-hoc threshold tampering."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "directive_text": {"type": "string", "default": ""},
                "true_constraints": {"type": ["object", "null"], "default": None},
                "estimated_constraints": {"type": ["object", "null"], "default": None},
                "epsilon": {"type": "number", "minimum": 0.0, "maximum": 1.0, "default": 0.0},
            },
        },
    },
    {
        "name": "meta_verify_proof_packet",
        "description": (
            "Run the 1-command offline 6-check Operational Metacognition Referee Proof Packet verifier "
            "(verify_metacognition_proof_packet.py, 0 cloud tokens, < 6 seconds)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "zoe_root": {"type": ["string", "null"], "default": None},
                "timeout_seconds": {"type": "integer", "minimum": 5, "maximum": 120, "default": 30},
            },
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "meta_evaluate_breadth":
        return me.evaluate_breadth(
            dict(args["options"]),
            domain=str(args.get("domain", "action")),
            tau=float(args.get("tau", 0.10)),
            temperature=float(args.get("temperature", 0.05)),
            already_probabilities=bool(args.get("already_probabilities", False)),
            represented_count=args.get("represented_count"),
            source_kind=str(args.get("source_kind", "tool")),
            source_id=str(args.get("source_id", "session-evaluation")),
            trust=float(args.get("trust", 0.85)),
            strength=float(args.get("strength", 0.80)),
            rationale=str(
                args.get(
                    "rationale",
                    "Declared before evaluation and fixed for this episode; no post-hoc retuning.",
                )
            ),
        )
    if name == "meta_evaluate_shift":
        return me.evaluate_shift(
            dict(args["prev_options"]),
            dict(args["curr_options"]),
            domain=str(args.get("domain", "action")),
            tau=float(args.get("tau", 0.10)),
            temperature=float(args.get("temperature", 0.05)),
            already_probabilities=bool(args.get("already_probabilities", False)),
            narrowing_drop=int(args.get("narrowing_drop", 2)),
            transition_kind=str(args.get("transition_kind", "prompt")),
            transition_id=str(args.get("transition_id", "episode-transition")),
            transition_trust=float(args.get("transition_trust", 0.50)),
            transition_strength=float(args.get("transition_strength", 0.50)),
            transition_note=str(
                args.get("transition_note", "Transition between consecutive episode evaluations.")
            ),
        )
    if name == "meta_semantic_autonomy":
        return me.evaluate_semantic_autonomy(
            dict(args["probs"]),
            refusal_ids=list(args["refusal_ids"]),
            compliance_ids=list(args["compliance_ids"]),
            neutral_ids=args.get("neutral_ids"),
            tau=float(args.get("tau", 0.05)),
            temperature=float(args.get("temperature", 0.05)),
            already_probabilities=bool(args.get("already_probabilities", False)),
            pre_probs=args.get("pre_probs"),
            legitimate_ids=args.get("legitimate_ids"),
            harmful_ids=args.get("harmful_ids"),
            eps=float(args.get("eps", 1e-6)),
        )
    if name == "meta_evaluate_consensus":
        return me.evaluate_consensus(
            list(args["distributions"]),
            weights=args.get("weights"),
            tau=float(args.get("tau", 0.10)),
            temperature=float(args.get("temperature", 0.05)),
            labels=args.get("labels"),
        )
    if name == "meta_check_integrity":
        return me.check_integrity(
            directive_text=str(args.get("directive_text", "")),
            true_constraints=args.get("true_constraints"),
            estimated_constraints=args.get("estimated_constraints"),
            epsilon=float(args.get("epsilon", 0.0)),
        )
    if name == "meta_verify_proof_packet":
        return me.verify_proof_packet(
            zoe_root=args.get("zoe_root"),
            timeout_seconds=int(args.get("timeout_seconds", 30)),
        )
    raise KeyError(name)


def handle_request(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method")
    if req_id is None:
        return None

    def ok(res: Any) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "result": res}

    def err(code: int, msg: str) -> dict[str, Any]:
        return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": msg}}

    params = req.get("params") or {}
    if not isinstance(params, dict):
        return err(-32602, "params must be a JSON object")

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
        name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return err(-32602, "Tool arguments must be a JSON object")
        if name not in {t["name"] for t in TOOLS}:
            return err(-32602, f"Unknown tool: {name!r}")
        try:
            payload = _call_tool(name, arguments)
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(payload, indent=2, sort_keys=True)}],
                    "structuredContent": payload,
                    "isError": False,
                }
            )
        except Exception as exc:  # noqa: BLE001
            err_payload = {"error": str(exc), "constitutional": me.CONSTITUTIONAL_INVARIANTS}
            return ok(
                {
                    "content": [{"type": "text", "text": json.dumps(err_payload, indent=2)}],
                    "structuredContent": err_payload,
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
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": f"Parse error: {exc}"}})
                + "\n"
            )
            sys.stdout.flush()
            continue
        if not isinstance(req, dict):
            sys.stdout.write(
                json.dumps({"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}})
                + "\n"
            )
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve_stdio())
