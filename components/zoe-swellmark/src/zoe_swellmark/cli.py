"""Zero-token CLI for Zoe Swellmark."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any, Sequence

from zoe_swellmark.director import (
    generate_design_critique,
    get_council_manifest,
    lint_hype_qualifiers,
)
from zoe_swellmark.engine import (
    CANONICAL_EQUATIONS,
    accessible_volume,
    a_tau_from_logits,
    bandpass_tsallis_entropy,
    check_abstain_gate,
    constitutional_metadata,
    k_band,
    normalize_probs,
    run_pareto_benchmark,
    run_trajectory,
    softmax_from_logits,
    solve_capped_tsallis,
    tail_leak,
)
from zoe_swellmark.resonance import (
    GAMMA_VOICE_DEFAULT,
    LAMBDA_METER_DEFAULT,
    S_STAR_DEFAULT,
    score_text_resonance,
)


def parse_float_vector(raw: str) -> list[float]:
    """Parse either comma-separated floats or a JSON array of floats."""
    stripped = raw.strip()
    if not stripped:
        raise ValueError("Vector string cannot be empty")
    if stripped.startswith("["):
        try:
            loaded = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON vector: {exc}") from exc
        if not isinstance(loaded, list) or not loaded:
            raise ValueError("JSON vector must be a non-empty list of finite numbers")
        vals: list[float] = []
        for item in loaded:
            if isinstance(item, bool) or not isinstance(item, (int, float)):
                raise ValueError(f"Vector element must be numeric, got {item!r}")
            val = float(item)
            if not math.isfinite(val):
                raise ValueError(f"Vector element must be finite, got {val!r}")
            vals.append(val)
        return vals

    parts = [p.strip() for p in stripped.split(",")]
    if any(p == "" for p in parts):
        raise ValueError(f"Malformed comma-separated vector: {raw!r}")
    vals = []
    for part in parts:
        try:
            val = float(part)
        except ValueError as exc:
            raise ValueError(f"Non-numeric vector element {part!r}") from exc
        if not math.isfinite(val):
            raise ValueError(f"Vector element must be finite, got {val!r}")
        vals.append(val)
    return vals


def _emit(payload: dict[str, Any], as_json: bool, text_fallback: str) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, allow_nan=False))
    else:
        print(text_fallback)


def _load_spec_json(raw: str) -> dict[str, Any]:
    stripped = raw.strip()
    if stripped.startswith("{"):
        data = json.loads(stripped)
    else:
        path = Path(stripped)
        if not path.is_file():
            raise ValueError(f"--spec-json file not found: {raw!r}")
        data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("--spec-json must decode to a JSON object")
    return data


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe-swellmark",
        description="Zoe Swellmark 0-token Bandpass Creativity, Resonance, and Creative Director CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # 1. bandpass
    p_band = sub.add_parser("bandpass", help="Evaluate Bandpass A_tau, K_band, and Capped-Tsallis p*")
    p_band.add_argument("--q", type=str, default=None, help="Evidence scores Q (CSV or JSON array)")
    p_band.add_argument("--probs", type=str, default=None, help="Probability vector (CSV or JSON array)")
    p_band.add_argument("--logits", type=str, default=None, help="Logits vector (CSV or JSON array)")
    p_band.add_argument("--alpha", type=float, default=1.75)
    p_band.add_argument("--lam", type=float, default=0.35)
    p_band.add_argument("--tau-min", type=float, default=0.02)
    p_band.add_argument("--tau-max", type=float, default=0.25)
    p_band.add_argument("--json", action="store_true")

    # 2. trajectory
    p_traj = sub.add_parser("trajectory", help="Run closed-loop Diverge -> Crystallize trajectory")
    p_traj.add_argument("--q", type=str, required=True, help="Evidence scores Q (CSV or JSON array)")
    p_traj.add_argument("--steps", type=int, default=None, help="Alias for --t-horizon")
    p_traj.add_argument("--t-bridge", type=int, default=3)
    p_traj.add_argument("--t-horizon", type=int, default=6)
    p_traj.add_argument("--k-target", type=int, default=5)
    p_traj.add_argument("--rho", type=float, default=0.08)
    p_traj.add_argument("--verification-margin", type=float, default=0.35)
    p_traj.add_argument("--craft-floor", type=float, default=None)
    p_traj.add_argument("--json", action="store_true")

    # 3. benchmark
    p_bench = sub.add_parser("benchmark", help="Run Zipfian Pareto benchmark across 5 policies")
    p_bench.add_argument("--tau-min", type=float, default=0.018)
    p_bench.add_argument("--tau-max", type=float, default=0.22)
    p_bench.add_argument("--alpha", type=float, default=1.75)
    p_bench.add_argument("--lam", type=float, default=0.35)
    p_bench.add_argument("--rho", type=float, default=0.08)
    p_bench.add_argument("--json", action="store_true")

    # 4. resonance
    p_res = sub.add_parser("resonance", help="Score text for R(w), R_tau(w), Chill Peaks, and N400 Leap")
    p_res.add_argument("--text", type=str, default=None)
    p_res.add_argument("--file", type=str, default=None)
    p_res.add_argument("--tau", type=float, default=0.02)
    p_res.add_argument("--tau-high", type=float, default=0.25)
    p_res.add_argument("--s-star", type=float, default=S_STAR_DEFAULT)
    p_res.add_argument("--lam", type=float, default=LAMBDA_METER_DEFAULT)
    p_res.add_argument("--gamma", type=float, default=GAMMA_VOICE_DEFAULT)
    p_res.add_argument("--json", action="store_true")

    # 5. critique
    p_crit = sub.add_parser("critique", help="Generate Zoe 4-Part Design Critique Master Template")
    p_crit.add_argument("--title", type=str, default=None)
    p_crit.add_argument("--text", type=str, default=None)
    p_crit.add_argument("--spec-json", type=str, default=None)
    p_crit.add_argument("--mode", choices=["luxury", "editorial", "utility"], default=None)
    p_crit.add_argument("--scope", choices=["screen", "page"], default=None)
    p_crit.add_argument("--stage", choices=["concept", "draft", "polish"], default=None)
    p_crit.add_argument("--chunks", type=int, default=None)
    p_crit.add_argument("--line-length-ch", type=float, default=None)
    p_crit.add_argument("--line-height", type=float, default=None)
    p_crit.add_argument("--min-target-px", type=float, default=None)
    p_crit.add_argument("--contrast-ratio", type=float, default=None)
    p_crit.add_argument("--focal-points", type=int, default=None)
    p_crit.add_argument("--h1-body-ratio", type=float, default=None)
    p_crit.add_argument("--type-levels", type=int, default=None)
    p_crit.add_argument("--unnecessary-elements", type=int, default=None)
    p_crit.add_argument("--group-gap-px", type=float, default=None)
    p_crit.add_argument("--item-gap-px", type=float, default=None)
    p_crit.add_argument("--token-inconsistencies", type=int, default=None)
    p_crit.add_argument("--primary-cta-count", type=int, default=None)
    p_crit.add_argument("--json", action="store_true")

    # 6. lint
    p_lint = sub.add_parser("lint", help="Run Measured-Confidence hype-qualifier and em-dash linter")
    p_lint.add_argument("--text", type=str, default="")
    p_lint.add_argument("--file", type=str, default=None)
    p_lint.add_argument("--no-em-dash-check", action="store_true")
    p_lint.add_argument("--strict", action="store_true")
    p_lint.add_argument("--json", action="store_true")

    # 7. council
    p_council = sub.add_parser("council", help="Show 9-Sister Honeycomb Council routing and canonical equations")
    p_council.add_argument("--json", action="store_true")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "bandpass":
            supplied = sum(x is not None for x in (args.q, args.probs, args.logits))
            if supplied != 1:
                raise ValueError("Specify exactly one of --q, --probs, or --logits")
            if args.q is not None:
                q_vec = parse_float_vector(args.q)
                pol = solve_capped_tsallis(q_vec, alpha=args.alpha, lam=args.lam, tau_max=args.tau_max)
                probs = pol.probs
                payload: dict[str, Any] = {
                    "input_kind": "q",
                    "policy": pol.to_dict(),
                    "k_band": k_band(probs, args.tau_min, args.tau_max),
                    "tail_leak": tail_leak(probs, args.tau_min),
                    "a_tau_min": accessible_volume(probs, args.tau_min),
                    "a_tau_max": accessible_volume(probs, args.tau_max),
                    "abstain_gate": check_abstain_gate(probs, args.tau_min).to_dict(),
                    "equation": CANONICAL_EQUATIONS["ascii"],
                    "constitutional": constitutional_metadata(),
                }
            elif args.probs is not None:
                probs = normalize_probs(parse_float_vector(args.probs))
                payload = {
                    "input_kind": "probs",
                    "probs": probs,
                    "k_band": k_band(probs, args.tau_min, args.tau_max),
                    "bandpass_tsallis_entropy": bandpass_tsallis_entropy(
                        probs, alpha=args.alpha, tau_max=args.tau_max
                    ),
                    "tail_leak": tail_leak(probs, args.tau_min),
                    "a_tau_min": accessible_volume(probs, args.tau_min),
                    "a_tau_max": accessible_volume(probs, args.tau_max),
                    "abstain_gate": check_abstain_gate(probs, args.tau_min).to_dict(),
                    "equation": CANONICAL_EQUATIONS["ascii"],
                    "constitutional": constitutional_metadata(),
                }
            else:
                assert args.logits is not None
                logits = parse_float_vector(args.logits)
                counts = a_tau_from_logits(logits, [args.tau_min, args.tau_max])
                probs = softmax_from_logits(logits)
                assert isinstance(counts, list)
                payload = {
                    "input_kind": "logits",
                    "probs": probs,
                    "a_tau_min": counts[0],
                    "a_tau_max": counts[1],
                    "k_band": k_band(probs, args.tau_min, args.tau_max),
                    "tail_leak": tail_leak(probs, args.tau_min),
                    "abstain_gate": check_abstain_gate(probs, args.tau_min).to_dict(),
                    "equation": CANONICAL_EQUATIONS["ascii"],
                    "constitutional": constitutional_metadata(),
                }
            summary = (
                f"{CANONICAL_EQUATIONS['ascii']}\n"
                f"K_band={payload['k_band']:.6f}  A_tau_min={payload['a_tau_min']}  "
                f"tail_leak={payload['tail_leak']:.6f}"
            )
            _emit(payload, args.json, summary)
            return 0

        if args.command == "trajectory":
            q_vec = parse_float_vector(args.q)
            t_horizon = args.steps if args.steps is not None else args.t_horizon
            payload = run_trajectory(
                q_vec,
                t_bridge=args.t_bridge,
                t_horizon=t_horizon,
                k_target=args.k_target,
                rho=args.rho,
                verification_margin=args.verification_margin,
                craft_floor=args.craft_floor,
            )
            summary = (
                f"Trajectory t_bridge={payload['t_bridge']} t_horizon={payload['t_horizon']} "
                f"final_stage={payload['final_stage']} E[Q]={payload['final_expected_q']:.4f} "
                f"abstained={payload['abstained']}"
            )
            _emit(payload, args.json, summary)
            return 0

        if args.command == "benchmark":
            payload = run_pareto_benchmark(
                tau_min=args.tau_min,
                tau_max=args.tau_max,
                alpha=args.alpha,
                lam=args.lam,
                rho=args.rho,
            )
            lines = [CANONICAL_EQUATIONS["ascii"], "Pareto Benchmark (|X|=60 Zipfian Q):"]
            for name, m in payload["policies"].items():
                lines.append(
                    f"  {name:18s} E[Q]={m['expected_q']:.4f}  K_band={m['k_band']:.4f}  "
                    f"tail_leak={m['tail_leak_pct']:.2f}%  p_max={m['p_max']:.4f}"
                )
            _emit(payload, args.json, "\n".join(lines))
            return 0

        if args.command == "resonance":
            if (args.text is None) == (args.file is None):
                raise ValueError("Specify exactly one of --text or --file")
            if args.file is not None:
                p = Path(args.file)
                if not p.is_file():
                    raise ValueError(f"--file not found: {args.file!r}")
                text = p.read_text(encoding="utf-8")
            else:
                text = args.text or ""
            payload = score_text_resonance(
                text,
                tau=args.tau,
                tau_high=args.tau_high,
                s_star=args.s_star,
                lam=args.lam,
                gamma=args.gamma,
            )
            summary = (
                f"words={payload['word_count']}  R_total={payload['r_total']:.4f}  "
                f"R_tau_total={payload['r_tau_total']:.4f}  chill_peaks={len(payload['chill_peaks'])}"
            )
            _emit(payload, args.json, summary)
            return 0

        if args.command == "critique":
            brief: dict[str, Any] = {}
            if args.spec_json is not None:
                brief.update(_load_spec_json(args.spec_json))
            overrides = {
                "title": args.title,
                "text": args.text,
                "mode": args.mode,
                "scope": args.scope,
                "stage": args.stage,
                "chunks": args.chunks,
                "line_length_ch": args.line_length_ch,
                "line_height": args.line_height,
                "min_target_px": args.min_target_px,
                "contrast_ratio": args.contrast_ratio,
                "focal_points": args.focal_points,
                "h1_body_ratio": args.h1_body_ratio,
                "type_levels": args.type_levels,
                "unnecessary_elements": args.unnecessary_elements,
                "group_gap_px": args.group_gap_px,
                "item_gap_px": args.item_gap_px,
                "token_inconsistencies": args.token_inconsistencies,
                "primary_cta_count": args.primary_cta_count,
            }
            for key, val in overrides.items():
                if val is not None:
                    brief[key] = val
            payload = generate_design_critique(brief)
            _emit(payload, args.json, payload["markdown"])
            return 0

        if args.command == "lint":
            if args.file is not None:
                p = Path(args.file)
                if not p.is_file():
                    raise ValueError(f"--file not found: {args.file!r}")
                text = p.read_text(encoding="utf-8")
            else:
                text = args.text
            payload = lint_hype_qualifiers(text, check_em_dashes=not args.no_em_dash_check)
            summary = (
                f"clean={payload['clean']}  violations={payload['violation_count']}  "
                f"em_dashes={payload['em_dash_count']}"
            )
            _emit(payload, args.json, summary)
            if args.strict and not payload["clean"]:
                return 1
            return 0

        if args.command == "council":
            payload = get_council_manifest()
            roles = payload["council"]["role_assignments"]
            summary = (
                f"Lead: {roles['lead']['name']} {tuple(roles['lead']['coords'])} | "
                f"Support: {roles['support']['name']} {tuple(roles['support']['coords'])} | "
                f"Verifier: {roles['verifier']['name']} {tuple(roles['verifier']['coords'])}\n"
                f"{CANONICAL_EQUATIONS['ascii']}"
            )
            _emit(payload, args.json, summary)
            return 0

    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
