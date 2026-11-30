#!/usr/bin/env python3
"""CLI wrapper for Cognitive Stem-Layering (`zoe_autonomy.stem_layering`)."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

_REPO_ROOT = Path(__file__).resolve().parents[3]
_ZOE_ENV = os.environ.get("ZOE_ROOT")
for _candidate in (
    _REPO_ROOT / "components" / "Zoe-Autonomy" / "src",
    Path(_ZOE_ENV).expanduser().resolve() / "components" / "Zoe-Autonomy" / "src" if _ZOE_ENV else None,
):
    if _candidate is not None and _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))

from zoe_autonomy.stem_layering import (  # noqa: E402
    DEFAULT_LOCAL_QWEN_URL,
    DEFAULT_TAU,
    _assert_loopback_url,
    probe_local_endpoints,
    route_stem,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe_stem_router.py",
        description="Route a task across Zoe's Cognitive Stem-Layering tiers using Kloster A_tau(p).",
    )
    parser.add_argument("--prompt", required=False, default=None, help="Task or prompt text to route.")
    parser.add_argument("--status", action="store_true", help="Probe local loopback endpoints (:8080, :8765, :8774, :11434) and exit.")
    parser.add_argument("--local-qwen-url", default=DEFAULT_LOCAL_QWEN_URL, help=f"Loopback Qwen/llama-server URL (default: {DEFAULT_LOCAL_QWEN_URL}).")
    parser.add_argument("--offline-only", action="store_true", help="Restrict routing to offline local tiers (0 cloud tokens).")
    parser.add_argument("--privacy-sensitive", action="store_true", help="Restrict routing to loopback local tiers only.")
    parser.add_argument("--files-count", type=int, default=1, help="Estimated number of files involved (default: 1).")
    parser.add_argument("--multi-file", action="store_true", help="Indicate multi-file scope.")
    parser.add_argument("--probe-local", action="store_true", help="Probe loopback 127.0.0.1:8080/v1/models for Qwen2.5-3B.")
    parser.add_argument("--tau", type=float, default=DEFAULT_TAU, help=f"Kloster threshold tau in (0, 1) (default: {DEFAULT_TAU}).")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit full StemDecision JSON.")
    return parser


def _print_status(local_qwen_url: str, *, as_json: bool) -> int:
    status = probe_local_endpoints(llama_url=local_qwen_url)
    if as_json:
        print(json.dumps(status, indent=2, sort_keys=True))
    else:
        print(f"loopback_only={status['loopback_only']} any_llm_live={status['any_llm_live']} cloud_tokens_used=0")
        for name, info in status["endpoints"].items():
            state = "ONLINE" if info.get("available") else "offline"
            print(f"  {name}: {state} ({info.get('endpoint')})")
    return 0


def _format_text_decision(doc: Mapping[str, Any]) -> list[str]:
    plan = doc.get("teamwork_plan") or {}
    lines = [
        (
            f"tier={doc['selected_tier']} model={doc['antigravity_model']} "
            f"thinking={doc['thinking_level']} teamwork={doc['teamwork_recommended']} "
            f"offline_teamwork={doc.get('offline_teamwork_available', False)} "
            f"A_tau({doc['tau']})={doc['a_tau']} fallback={doc['fallback_tier']} "
            f"(applied={doc['fallback_applied']})"
        ),
        "probabilities: " + ", ".join(f"{k}={v:.4f}" for k, v in doc["probabilities"].items()),
    ]
    if plan:
        route_str = "->".join(str(c) for c in plan.get("hex_route") or ())
        lines.append(
            f"teamwork_plan: mode={plan.get('mode')} lead={plan.get('lead_sister')} "
            f"support={plan.get('support_sister')} verifier={plan.get('verifier_sister')} "
            f"hex_route={route_str}"
        )
    if doc.get("fallback_reason"):
        lines.append(f"fallback_reason: {doc['fallback_reason']}")
    return lines


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        local_qwen_url = _assert_loopback_url(args.local_qwen_url)
        if args.status:
            return _print_status(local_qwen_url, as_json=args.as_json)
        if not args.prompt:
            parser.error("--prompt is required unless --status is passed")
        decision = route_stem(
            args.prompt,
            offline_only=args.offline_only,
            privacy_sensitive=args.privacy_sensitive,
            files_count=args.files_count,
            multi_file=args.multi_file,
            probe_local=args.probe_local,
            local_qwen_url=local_qwen_url,
            tau=args.tau,
        )
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    doc = decision.to_dict()
    if args.as_json:
        print(json.dumps(doc, indent=2, sort_keys=True))
    else:
        for line in _format_text_decision(doc):
            print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
