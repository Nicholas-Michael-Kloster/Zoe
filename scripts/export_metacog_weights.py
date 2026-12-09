#!/usr/bin/env python3
"""
Desktop Offline Metacognitive Calibration Weight Exporter Wrapper (Shim 2).

Delegates to canonical `tools/export_metacog_weights.py` (`zoe-metacog-calibration/v1`
schema, `< 64 KB` SHA-256-verified JSON with RBF-SVM + Platt sigmoid + PAVA isotonic
knots) and supports multi-target `--out` writes with `IsotonicRbfCalibrator`
round-trip verification.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
import sys
from typing import Any, Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
AUTONOMY_SRC = REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
TOOLS_EXPORTER = REPO_ROOT / "tools" / "export_metacog_weights.py"

if str(AUTONOMY_SRC) not in sys.path:
    sys.path.insert(0, str(AUTONOMY_SRC))

from zoe_autonomy.shims.lightweight_infer import IsotonicRbfCalibrator  # noqa: E402


def _load_canonical_exporter():
    spec = importlib.util.spec_from_file_location("zoe_tools_export_metacog_weights", TOOLS_EXPORTER)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load canonical exporter at {TOOLS_EXPORTER}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_calibration_artifact(
    *,
    n_samples: int = 360,
    seed: int = 20260306,
    n_support_vectors: int = 24,
    use_sklearn: bool = False,
) -> dict[str, Any]:
    exporter = _load_canonical_exporter()
    return exporter.build_calibration_payload(
        n_samples=n_samples,
        seed=seed,
        n_support_vectors=n_support_vectors,
        use_sklearn=use_sklearn,
    )


def export_artifact(
    targets: list[Path],
    *,
    n_samples: int = 360,
    seed: int = 20260306,
    n_support_vectors: int = 24,
    use_sklearn: bool = False,
) -> dict[str, Any]:
    exporter = _load_canonical_exporter()
    if not targets:
        raise ValueError("targets must contain at least one output path")
    summaries = []
    for target in targets:
        summary = exporter.export_calibration_artifact(
            output_path=target,
            n_samples=n_samples,
            seed=seed,
            n_support_vectors=n_support_vectors,
            use_sklearn=use_sklearn,
        )
        IsotonicRbfCalibrator.from_json_file(target)
        summaries.append(summary)
    first = summaries[0]
    return {
        "schema": first["schema"],
        "bytes": first["bytes"],
        "max_bytes": first["max_bytes"],
        "payload_sha256": first["payload_sha256"],
        "n_support_vectors": first["n_support_vectors"],
        "n_isotonic_knots": first["n_isotonic_knots"],
        "validation_summary": first["validation_summary"],
        "targets": [s["output_path"] for s in summaries],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export < 64 KB SHA-256 metacognitive calibration weights (delegates to tools/export_metacog_weights.py)."
    )
    parser.add_argument(
        "--out",
        "--output",
        action="append",
        dest="outputs",
        help="Output JSON path (may be passed multiple times).",
    )
    parser.add_argument("--seed", type=int, default=20260306, help="Deterministic RNG seed")
    parser.add_argument("--n-samples", type=int, default=360, help="Synthetic calibration sample count")
    parser.add_argument(
        "--n-support-vectors",
        type=int,
        default=24,
        help="Maximum RBF-SVM support vectors to retain",
    )
    parser.add_argument(
        "--use-sklearn",
        action="store_true",
        help="Use scikit-learn SVC + IsotonicRegression instead of pure Python stdlib fitter",
    )
    args = parser.parse_args(argv)

    if args.outputs:
        targets = [Path(p) for p in args.outputs]
    else:
        default_pkg_weight = (
            REPO_ROOT
            / "components"
            / "Zoe-Autonomy"
            / "src"
            / "zoe_autonomy"
            / "shims"
            / "metacog_calibration.v1.json"
        )
        targets = [default_pkg_weight]
        aza_weight_dir = Path("/home/cowboy/zoe-aza/aza-terminal/aza_core/weights")
        if aza_weight_dir.is_dir():
            targets.append(aza_weight_dir / "metacog_calibration.v1.json")

    summary = export_artifact(
        targets,
        n_samples=args.n_samples,
        seed=args.seed,
        n_support_vectors=args.n_support_vectors,
        use_sklearn=args.use_sklearn,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
