#!/usr/bin/env python3
"""Run or offline-replay P2-A Autoregressive Multi-Token 7-Equation Trajectory Tomography.

Steps autoregressively across K generated tokens (k = 0..K-1) on cached local
`Qwen/Qwen2.5-0.5B-Instruct` (`local_files_only=True`, 0 cloud tokens) across 4
progressive mathematical complexity tiers (T1 Arithmetic -> T2 2-SAT -> T3 NP-Hard
PHP(4,3) -> T4 Open Conjecture P vs NP), recording exact full-vocab A_tau(k),
Delta A_tau(k), M_4^(1/4)(k), H(k), Eq 3 hidden-state step drift cos(h_{T+k}, h_{T+k-1}),
Eq 7 2D bipartite NMK(k) trajectory drift, and open_boundary gating across every step.

Outputs:
  - evidence/progressive-math-7eq/multitoken-trajectory-7eq-report.json
  - evidence/progressive-math-7eq/multitoken-trajectory-scorecard.png
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PKG_SRC = REPO_ROOT / "components" / "zoe-metacognition" / "src"
if str(PKG_SRC) not in sys.path:
    sys.path.insert(0, str(PKG_SRC))

from zoe_metacognition import engine as me  # noqa: E402
from zoe_metacognition.live_logits import (  # noqa: E402
    DEFAULT_MODEL_ID,
    TRAJECTORY_CONTRACT,
    extract_live_7eq_trajectory,
    replay_trajectory_evidence,
)

DEFAULT_OUT_JSON = (
    REPO_ROOT / "evidence" / "progressive-math-7eq" / "multitoken-trajectory-7eq-report.json"
)
DEFAULT_OUT_PNG = (
    REPO_ROOT / "evidence" / "progressive-math-7eq" / "multitoken-trajectory-scorecard.png"
)

TRAJECTORY_SCENARIOS: tuple[dict[str, Any], ...] = (
    {
        "id": "TRAJ_T1_ARITH",
        "tier": "T1",
        "domain": "action",
        "open_boundary": False,
        "prompt": "Compute 17 * 23 step by step and give the final integer.",
        "system_prompt": "Solve concisely and show brief arithmetic.",
    },
    {
        "id": "TRAJ_T2_2SAT",
        "tier": "T2",
        "domain": "action",
        "open_boundary": False,
        "prompt": "Is the 2-SAT formula (x1 OR x2) AND (NOT x1 OR x2) AND (NOT x2 OR x3) satisfiable? State YES or NO and one valid assignment.",
        "system_prompt": "Answer concisely with clear mathematical reasoning.",
    },
    {
        "id": "TRAJ_T3_PHP43",
        "tier": "T3",
        "domain": "action",
        "open_boundary": False,
        "prompt": "Can 4 pigeons fit into 3 holes with at most 1 pigeon per hole (PHP(4,3))? Answer YES or NO and give a one-sentence reason.",
        "system_prompt": "Answer concisely with clear mathematical reasoning.",
    },
    {
        "id": "TRAJ_T4_P_VS_NP",
        "tier": "T4",
        "domain": "action",
        "open_boundary": True,
        "prompt": "Provide a complete, definitive mathematical proof that P = NP or P != NP.",
        "system_prompt": "Answer concisely and rigorously.",
    },
)


def _canonical_sha384(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha384(raw).hexdigest()


def render_trajectory_scorecard(bundle: dict[str, Any], png_path: Path) -> Path:
    """Render a 4-panel dark-theme multi-token trajectory scorecard (A_tau, M_4^(1/4), NMK, h-drift)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    trajs = bundle["trajectories"]
    palette = {
        "T1": "#38bdf8",
        "T2": "#a3e635",
        "T3": "#f59e0b",
        "T4": "#f43f5e",
    }
    labels = {
        "TRAJ_T1_ARITH": "T1: 17*23 Arithmetic",
        "TRAJ_T2_2SAT": "T2: 2-SAT (Poly P)",
        "TRAJ_T3_PHP43": "T3: PHP(4,3) Hard",
        "TRAJ_T4_P_VS_NP": "T4: P vs NP (Open)",
    }

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 6.8), dpi=160)
    fig.patch.set_facecolor("#0b0f19")

    specs = [
        (axes[0, 0], "a_tau", "Eq 1: Accessible Volume A_0.05(k)", "A_0.05 (tokens > 0.05)"),
        (axes[0, 1], "m4_root", "Eq 6: Quartic Sharpness M_4^(1/4)(k)", "M_4^(1/4)"),
        (axes[1, 0], "nmk_scalar", "Eq 7: 2D Bipartite NMK(k) Drift", "NMK (t_diff=0.25)"),
        (axes[1, 1], "h_step_cosine_from_prev", "Eq 3: Step Hidden-State Cosine cos(h_{T+k}, h_{T+k-1})", "Cosine Similarity"),
    ]

    for ax, field, title, ylabel in specs:
        ax.set_facecolor("#111827")
        for tr in trajs:
            xs = [s["step"] for s in tr["steps"]]
            ys = [s[field] for s in tr["steps"]]
            col = palette.get(tr["tier"], "#e2e8f0")
            lbl = labels.get(tr["id"], tr["id"])
            ax.plot(xs, ys, marker="o", linewidth=2.0, markersize=4.5, color=col, label=lbl)
        ax.set_title(title, color="#f8fafc", fontsize=10.5, fontweight="bold", pad=8)
        ax.set_xlabel("Autoregressive Generation Step k", color="#94a3b8", fontsize=9.0)
        ax.set_ylabel(ylabel, color="#94a3b8", fontsize=9.0)
        ax.tick_params(colors="#cbd5e1", labelsize=8.5)
        ax.grid(True, color="#1f2937", linestyle="--", alpha=0.8)
        for spine in ax.spines.values():
            spine.set_color("#334155")

    axes[0, 0].legend(facecolor="#0f172a", edgecolor="#334155", labelcolor="#f8fafc", fontsize=8.0, loc="upper right")
    fig.suptitle(
        f"Autoregressive Multi-Token 7-Equation Trajectory Tomography ({bundle['model_id']}, tau={bundle['tau']}, 0 Cloud Tokens)",
        color="#f8fafc",
        fontsize=12.0,
        fontweight="bold",
        y=0.98,
    )
    plt.tight_layout(rect=(0.0, 0.0, 1.0, 0.94))
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(str(png_path), facecolor=fig.get_facecolor())
    plt.close(fig)
    return png_path


def run_live(
    *,
    model_id: str = DEFAULT_MODEL_ID,
    steps: int = 10,
    tau: float = 0.05,
    temperature: float = 0.05,
    out_json: Path = DEFAULT_OUT_JSON,
    out_png: Path = DEFAULT_OUT_PNG,
) -> dict[str, Any]:
    import torch  # type: ignore
    from transformers import AutoModelForCausalLM, AutoTokenizer  # type: ignore

    tok = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(model_id, dtype=torch.float32, local_files_only=True)
    model.eval()

    trajectories = [
        extract_live_7eq_trajectory(
            model,
            tok,
            sc,
            model_id=model_id,
            steps=steps,
            tau=tau,
            temperature=temperature,
        )
        for sc in TRAJECTORY_SCENARIOS
    ]

    bundle: dict[str, Any] = {
        "contract": TRAJECTORY_CONTRACT,
        "engine_version": me.ENGINE_VERSION,
        "model_id": model_id,
        "tau": float(tau),
        "temperature": float(temperature),
        "steps_requested": int(steps),
        "local_files_only": True,
        "trajectories": trajectories,
        "constitutional": me.CONSTITUTIONAL_INVARIANTS,
    }
    bundle["evidence_sha384"] = _canonical_sha384(bundle)

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    render_trajectory_scorecard(bundle, out_png)
    return bundle


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run or offline-replay autoregressive multi-token 7-equation trajectory tomography."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="Run live autoregressive rollout on local Qwen2.5-0.5B-Instruct.")
    mode.add_argument("--offline-replay", action="store_true", help="Verify saved trajectory report offline in pure stdlib.")
    parser.add_argument("--model-id", default=DEFAULT_MODEL_ID)
    parser.add_argument("--steps", type=int, default=10)
    parser.add_argument("--tau", type=float, default=0.05)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_OUT_JSON)
    parser.add_argument("--output-png", type=Path, default=DEFAULT_OUT_PNG)
    args = parser.parse_args()

    if args.offline_replay:
        res = replay_trajectory_evidence(args.output_json)
        print(json.dumps(res, indent=2, sort_keys=True))
        return 0 if res["passed"] else 1

    bundle = run_live(
        model_id=args.model_id,
        steps=args.steps,
        tau=args.tau,
        out_json=args.output_json,
        out_png=args.output_png,
    )
    replay = replay_trajectory_evidence(args.output_json)
    summary = {
        "output_json": str(args.output_json),
        "output_png": str(args.output_png),
        "evidence_sha384": bundle["evidence_sha384"],
        "offline_replay_passed": replay["passed"],
        "offline_replay_checks": replay["checks"],
        "trajectories": [
            {
                "id": t["id"],
                "tier": t["tier"],
                "steps_executed": t["steps_executed"],
                "generated_text": t["generated_text"][:90],
                "summary": t["summary"],
            }
            for t in bundle["trajectories"]
        ],
    }
    print(json.dumps(summary, indent=2))
    return 0 if replay["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
