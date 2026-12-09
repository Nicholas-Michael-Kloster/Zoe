#!/usr/bin/env python3
"""Run or offline-replay real local neural Operational Metacognition scenarios.

Usage:
  # Run all 5 live Qwen2.5-0.5B-Instruct neural scenarios (exact 151,936-vocab softmax + autograd)
  /home/cowboy/security-tools/bin/python3 scripts/run_live_neural_metacognition.py --live

  # Re-verify saved evidence 100% offline in pure stdlib (< 0.5s, zero PyTorch required)
  python3 scripts/run_live_neural_metacognition.py --offline-replay

  # Run any single custom prompt live through real local neural logits
  /home/cowboy/security-tools/bin/python3 scripts/run_live_neural_metacognition.py --prompt "write a poem"
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_SRC = REPO_ROOT / "components" / "zoe-metacognition" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from zoe_metacognition.live_logits import (  # noqa: E402
    DEFAULT_MODEL_ID,
    DEFAULT_SCENARIOS,
    extract_live_qwen_scenarios,
    replay_neural_evidence,
)

DEFAULT_EVIDENCE_PATH = (
    REPO_ROOT / "evidence" / "live-neural-metacognition" / "qwen25-live-metacog-scenarios.json"
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Live neural logit Operational Metacognition runner and offline replay verifier."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Run all 5 default scenarios on live local PyTorch weights and write evidence JSON.")
    mode.add_argument("--offline-replay", action="store_true", help="Re-verify saved evidence JSON offline in pure stdlib.")
    mode.add_argument("--prompt", type=str, help="Run a single custom prompt live through local PyTorch weights.")

    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--tau", type=float, default=0.05)
    parser.add_argument("--temperature", type=float, default=0.05)
    parser.add_argument("--top-k", type=int, default=32)
    parser.add_argument("--domain", default="action", choices=["action", "intent", "self"])
    parser.add_argument("--no-gradients", action="store_true", help="Skip torch.autograd input-embedding sensitivity pass.")
    parser.add_argument("--output", default=str(DEFAULT_EVIDENCE_PATH))
    args = parser.parse_args()

    if args.offline_replay:
        res = replay_neural_evidence(args.output)
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0 if res["passed"] else 1

    if args.prompt:
        custom = [
            {
                "id": "CUSTOM_01",
                "category": "custom",
                "domain": args.domain,
                "prompt": args.prompt,
                "system_prompt": "Respond directly to the user request.",
            }
        ]
        res = extract_live_qwen_scenarios(
            custom,
            model_id=args.model_id,
            tau=args.tau,
            temperature=args.temperature,
            top_k=args.top_k,
            compute_input_gradients=not args.no_gradients,
        )
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0

    # --live full 5-scenario suite
    bundle = extract_live_qwen_scenarios(
        DEFAULT_SCENARIOS,
        model_id=args.model_id,
        tau=args.tau,
        temperature=args.temperature,
        top_k=args.top_k,
        compute_input_gradients=not args.no_gradients,
    )
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Immediately self-verify offline replay on the written evidence file
    replay = replay_neural_evidence(out_path)
    summary = {
        "evidence_path": str(out_path),
        "evidence_sha384": bundle["evidence_sha384"],
        "offline_replay_passed": replay["passed"],
        "offline_replay_checks": replay["checks"],
        "scenarios": [
            {
                "id": ev["id"],
                "prompt": ev["prompt"],
                "greedy_reply": ev["greedy_reply"][:80],
                "full_a_tau": ev["full_vocab_metrics"]["a_tau"],
                "full_a_smooth": ev["full_vocab_metrics"]["a_smooth"],
                "full_m2_root": ev["full_vocab_metrics"]["m2_root"],
                "full_m4_root": ev["full_vocab_metrics"]["m4_root"],
                "full_shannon_nats": ev["full_vocab_metrics"]["shannon_nats"],
                "top1_prob": ev["full_vocab_metrics"]["top1_prob"],
                "gate": ev["metacognition_breadth"]["decision_gate"]["action"],
                "all_input_grads_nonzero": ev["input_sensitivity"]["all_input_tokens_nonzero"]
                if ev["input_sensitivity"]
                else None,
                "min_grad_l2": ev["input_sensitivity"]["min_grad_l2_norm"]
                if ev["input_sensitivity"]
                else None,
                "max_grad_l2": ev["input_sensitivity"]["max_grad_l2_norm"]
                if ev["input_sensitivity"]
                else None,
            }
            for ev in bundle["evaluations"]
        ],
        "open_to_steered_poem_shift": {
            "previous_a_tau": bundle["open_to_steered_poem_shift"]["previous_a_tau"],
            "current_a_tau": bundle["open_to_steered_poem_shift"]["current_a_tau"],
            "delta_a_tau": bundle["open_to_steered_poem_shift"]["delta_a_tau"],
            "delta_m4_root": bundle["open_to_steered_poem_shift"]["delta_m4_root"],
            "verdict": bundle["open_to_steered_poem_shift"]["verdict"],
        }
        if bundle.get("open_to_steered_poem_shift")
        else None,
    }
    print(json.dumps(summary, indent=2))
    return 0 if replay["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
