#!/usr/bin/env python3
"""Nuclide Research - Offline Desktop Calibration Weight Exporter (Shim 2).

Fits deterministic RBF-SVM + Platt sigmoid + exact PAVA isotonic calibration
knots on `(FOK, JOL, A_tilde_tau, M4_root, C_K)` monitoring vectors, computes
the canonical `payload_sha256`, verifies strict `< 64 KB` (`< 65536` bytes)
payload ceiling, and writes `zoe-metacog-calibration/v1` JSON for zero-bloat
edge inference in `zoe_autonomy.shims.lightweight_infer` and `aza_core/`.

Runs in 100% pure Python stdlib by default (zero dependency crashes anywhere);
pass `--use-sklearn` on Desktop to fit with scikit-learn SVC + LogisticRegression
+ IsotonicRegression while exporting the exact same `< 64 KB` JSON contract.

Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import sys
from typing import Any, Sequence


EPISTEMIC_FIREWALL: str = "measurement != evidence != belief update != action"

CONSTITUTIONAL_INVARIANTS: dict[str, bool] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

CALIBRATION_SCHEMA: str = "zoe-metacog-calibration/v1"
MAX_CALIBRATION_BYTES: int = 65536
FEATURE_NAMES: tuple[str, ...] = ("fok", "jol", "a_tilde_tau", "m4_root", "c_k")


def default_output_path() -> Path:
    repo_root = Path(__file__).resolve().parent.parent
    return (
        repo_root
        / "components"
        / "Zoe-Autonomy"
        / "src"
        / "zoe_autonomy"
        / "shims"
        / "metacog_calibration.v1.json"
    )


def compute_payload_sha256(payload: dict[str, Any]) -> str:
    body = {k: v for k, v in payload.items() if k != "payload_sha256"}
    canonical = json.dumps(
        body,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _sigmoid(x: float) -> float:
    if x >= 35.0:
        return 1.0 / (1.0 + math.exp(-35.0))
    if x <= -35.0:
        return 1.0 / (1.0 + math.exp(35.0))
    if x >= 0.0:
        return 1.0 / (1.0 + math.exp(-x))
    ex = math.exp(x)
    return ex / (1.0 + ex)


def generate_synthetic_calibration_dataset(
    n_samples: int = 360,
    *,
    seed: int = 20260306,
) -> tuple[list[list[float]], list[int]]:
    """Generate deterministic `(FOK, JOL, A_tilde_tau, M4_root, C_K)` calibration data.

    Models realistic overconfident verbalized FOK/JOL clustering near 0.85-0.98
    where white-box sharpness (`M4_root`), normalized accessible volume
    (`A_tilde_tau`), and coherence (`C_K`) separate reliable answers from bluffs.
    """
    rng = random.Random(seed)
    xs: list[list[float]] = []
    ys: list[int] = []

    for idx in range(n_samples):
        regime = idx % 4
        if regime == 0:
            # Well-calibrated high-confidence sharp answer
            fok = rng.uniform(0.75, 0.99)
            jol = rng.uniform(0.78, 0.99)
            a_tilde = rng.uniform(0.01, 0.14)
            m4_root = rng.uniform(0.68, 0.98)
            c_k = rng.uniform(0.65, 0.97)
        elif regime == 1:
            # Overconfident bluff: high verbal FOK/JOL, flat/diffuse distribution
            fok = rng.uniform(0.80, 0.98)
            jol = rng.uniform(0.82, 0.98)
            a_tilde = rng.uniform(0.35, 0.85)
            m4_root = rng.uniform(0.08, 0.38)
            c_k = rng.uniform(0.05, 0.42)
        elif regime == 2:
            # Ambiguous mid-band polysemy
            fok = rng.uniform(0.40, 0.82)
            jol = rng.uniform(0.38, 0.84)
            a_tilde = rng.uniform(0.12, 0.45)
            m4_root = rng.uniform(0.35, 0.72)
            c_k = rng.uniform(0.35, 0.78)
        else:
            # Low-confidence uncertain query
            fok = rng.uniform(0.08, 0.55)
            jol = rng.uniform(0.08, 0.58)
            a_tilde = rng.uniform(0.40, 0.92)
            m4_root = rng.uniform(0.05, 0.42)
            c_k = rng.uniform(0.05, 0.50)

        logit = (
            1.25 * (fok - 0.55)
            + 1.65 * (jol - 0.55)
            - 3.40 * (a_tilde - 0.25)
            + 3.60 * (m4_root - 0.50)
            + 2.10 * (c_k - 0.50)
            - 1.80 * max(0.0, jol - m4_root - 0.35)
        )
        prob_true = _sigmoid(logit)
        label = 1 if rng.random() < prob_true else 0
        xs.append([fok, jol, a_tilde, m4_root, c_k])
        ys.append(label)

    return xs, ys


def _standardize_fit(xs: Sequence[Sequence[float]]) -> tuple[list[float], list[float], list[list[float]]]:
    n = len(xs)
    d = len(xs[0])
    means = [math.fsum(row[j] for row in xs) / float(n) for j in range(d)]
    scales: list[float] = []
    for j in range(d):
        var = math.fsum((row[j] - means[j]) ** 2 for row in xs) / float(max(1, n))
        scales.append(math.sqrt(var) if var > 1e-12 else 1.0)
    z = [[(row[j] - means[j]) / scales[j] for j in range(d)] for row in xs]
    return means, scales, z


def _standardize_apply(
    xs: Sequence[Sequence[float]],
    means: Sequence[float],
    scales: Sequence[float],
) -> list[list[float]]:
    d = len(means)
    return [[(row[j] - means[j]) / scales[j] for j in range(d)] for row in xs]


def _rbf_kernel(u: Sequence[float], v: Sequence[float], gamma: float) -> float:
    sq = math.fsum((a - b) ** 2 for a, b in zip(u, v))
    return math.exp(-gamma * sq)


def _select_stratified_prototypes(
    z_train: Sequence[Sequence[float]],
    y_train: Sequence[int],
    n_sv: int,
) -> list[int]:
    """Deterministically pick balanced farthest-first positive/negative prototype indices."""
    pos_idx = [i for i, y in enumerate(y_train) if y == 1]
    neg_idx = [i for i, y in enumerate(y_train) if y == 0]
    half = max(1, n_sv // 2)

    def _farthest_subset(indices: list[int], k: int) -> list[int]:
        if len(indices) <= k:
            return list(indices)
        chosen = [indices[0]]
        remaining = list(indices[1:])
        while len(chosen) < k and remaining:
            best_i = remaining[0]
            best_dist = -1.0
            for cand in remaining:
                min_d = min(
                    math.fsum((z_train[cand][d] - z_train[c][d]) ** 2 for d in range(len(z_train[0])))
                    for c in chosen
                )
                if min_d > best_dist:
                    best_dist = min_d
                    best_i = cand
            chosen.append(best_i)
            remaining.remove(best_i)
        return chosen

    selected = _farthest_subset(pos_idx, half) + _farthest_subset(neg_idx, n_sv - half)
    return selected


def _fit_pure_python_rbf_svm(
    z_train: Sequence[Sequence[float]],
    y_train: Sequence[int],
    *,
    gamma: float = 0.45,
    n_sv: int = 24,
    c_reg: float = 1.5,
    epochs: int = 45,
) -> tuple[float, float, list[dict[str, Any]]]:
    """Fit a compact primal-dual RBF-SVM over selected support prototypes in pure Python."""
    proto_indices = _select_stratified_prototypes(z_train, y_train, n_sv=n_sv)
    m = len(proto_indices)
    protos = [z_train[i] for i in proto_indices]
    proto_signs = [1.0 if y_train[i] == 1 else -1.0 for i in proto_indices]

    # Precompute kernel matrix K[n_train, m]
    k_mat = [
        [_rbf_kernel(row, protos[j], gamma) for j in range(m)]
        for row in z_train
    ]
    n_train = len(z_train)
    # Parameterize signed weights w_j = alpha_j * y_proto_j with alpha_j >= 0
    alphas = [0.25 for _ in range(m)]
    bias = 0.0
    l2_reg = 1.0 / (c_reg * float(max(1, n_train)))

    for ep in range(epochs):
        lr = 0.35 / (1.0 + 0.08 * ep)
        grad_a = [0.0] * m
        grad_b = 0.0
        for i in range(n_train):
            yi = 1.0 if y_train[i] == 1 else -1.0
            k_row = k_mat[i]
            margin = bias + math.fsum(alphas[j] * proto_signs[j] * k_row[j] for j in range(m))
            # Smooth squared-hinge loss max(0, 1 - y_i * margin)^2
            hinge = 1.0 - yi * margin
            if hinge > 0.0:
                factor = -2.0 * hinge * yi / float(n_train)
                grad_b += factor
                for j in range(m):
                    grad_a[j] += factor * proto_signs[j] * k_row[j]
        bias -= lr * grad_b
        for j in range(m):
            updated = alphas[j] - lr * (grad_a[j] + 2.0 * l2_reg * alphas[j])
            # Keep strictly positive dual weights on active prototypes
            alphas[j] = min(c_reg, max(1e-4, updated))

    support_vectors: list[dict[str, Any]] = []
    for j in range(m):
        support_vectors.append(
            {
                "alpha": round(alphas[j], 6),
                "y": int(1 if proto_signs[j] > 0.0 else -1),
                "sv": [round(v, 6) for v in protos[j]],
            }
        )
    return gamma, round(bias, 6), support_vectors


def _eval_rbf_margin(
    z_vec: Sequence[float],
    gamma: float,
    bias: float,
    support_vectors: Sequence[dict[str, Any]],
) -> float:
    total = bias
    for entry in support_vectors:
        coef = float(entry["alpha"]) * float(entry["y"])
        total += coef * _rbf_kernel(z_vec, entry["sv"], gamma)
    return total


def _fit_platt_scaling(margins: Sequence[float], labels: Sequence[int]) -> tuple[float, float]:
    """Fit Platt logistic parameters (a, b) via damped Newton-Raphson (Lin-Lin-Weng smoothing)."""
    n_pos = sum(1 for y in labels if y == 1)
    n_neg = len(labels) - n_pos
    t_pos = (n_pos + 1.0) / (n_pos + 2.0)
    t_neg = 1.0 / (n_neg + 2.0)
    targets = [t_pos if y == 1 else t_neg for y in labels]

    a = 1.0
    b = 0.0
    ridge = 1e-4

    for _ in range(40):
        g_a = ridge * a
        g_b = ridge * b
        h_aa = ridge
        h_ab = 0.0
        h_bb = ridge
        for f_i, t_i in zip(margins, targets):
            p = _sigmoid(a * f_i + b)
            diff = p - t_i
            w = max(1e-9, p * (1.0 - p))
            g_a += diff * f_i
            g_b += diff
            h_aa += w * f_i * f_i
            h_ab += w * f_i
            h_bb += w
        det = h_aa * h_bb - h_ab * h_ab
        if abs(det) <= 1e-15:
            break
        step_a = (h_bb * g_a - h_ab * g_b) / det
        step_b = (-h_ab * g_a + h_aa * g_b) / det
        a -= step_a
        b -= step_b
        if max(abs(step_a), abs(step_b)) < 1e-9:
            break

    # Ensure positive orientation
    if a <= 0.0:
        a = abs(a) if abs(a) > 1e-3 else 1.0
    return round(a, 6), round(b, 6)


def fit_pava_isotonic(xs: Sequence[float], ys: Sequence[float]) -> list[list[float]]:
    """Exact Pool Adjacent Violators Algorithm (PAVA) producing monotone knots in [0, 1]."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("PAVA requires at least 2 aligned (x, y) calibration samples")

    pairs = sorted(zip((float(x) for x in xs), (float(y) for y in ys)), key=lambda item: item[0])
    # Each block: [x_min, x_max, weighted_sum, weight_count]
    blocks: list[list[float]] = []
    for x_val, y_val in pairs:
        blocks.append([x_val, x_val, y_val, 1.0])
        while len(blocks) >= 2:
            prev_mean = blocks[-2][2] / blocks[-2][3]
            curr_mean = blocks[-1][2] / blocks[-1][3]
            if prev_mean <= curr_mean + 1e-15:
                break
            b_curr = blocks.pop()
            b_prev = blocks[-1]
            b_prev[1] = b_curr[1]
            b_prev[2] += b_curr[2]
            b_prev[3] += b_curr[3]

    # Convert PAVA blocks into compact monotonic knots anchored cleanly over [0.0, 1.0]
    knots: list[list[float]] = []
    for x_lo, x_hi, w_sum, w_cnt in blocks:
        val = min(1.0, max(0.0, w_sum / w_cnt))
        mid_x = 0.5 * (x_lo + x_hi)
        if not knots:
            knots.append([round(min(0.0, x_lo), 6), round(val, 6)])
        if mid_x > knots[-1][0] + 1e-6:
            knots.append([round(mid_x, 6), round(val, 6)])
        else:
            knots[-1][1] = round(max(knots[-1][1], val), 6)

    if knots[-1][0] < 1.0:
        knots.append([1.0, knots[-1][1]])

    # Guarantee strict non-decreasing invariants after rounding
    for i in range(1, len(knots)):
        if knots[i][0] < knots[i - 1][0]:
            knots[i][0] = knots[i - 1][0]
        if knots[i][1] < knots[i - 1][1]:
            knots[i][1] = knots[i - 1][1]
    return knots


def _fit_with_sklearn(
    z_train: Sequence[Sequence[float]],
    y_train: Sequence[int],
    z_cal: Sequence[Sequence[float]],
    y_cal: Sequence[int],
    *,
    max_sv: int = 32,
) -> tuple[float, float, list[dict[str, Any]], float, float, list[list[float]]]:
    """Optional Desktop sklearn path (`--use-sklearn`), lazily imported only when requested."""
    from sklearn.isotonic import IsotonicRegression
    from sklearn.svm import SVC

    svc = SVC(kernel="rbf", gamma="scale", C=1.0, probability=False)
    svc.fit(z_train, y_train)
    gamma = float(svc._gamma)
    bias = float(svc.intercept_[0])
    dual_coefs = [float(c) for c in svc.dual_coef_[0]]
    sv_coords = [[float(v) for v in row] for row in svc.support_vectors_]

    ranked = sorted(
        zip(dual_coefs, sv_coords),
        key=lambda item: abs(item[0]),
        reverse=True,
    )[:max_sv]
    support_vectors = [
        {
            "alpha": round(abs(coef), 6),
            "y": 1 if coef >= 0.0 else -1,
            "sv": [round(v, 6) for v in sv],
        }
        for coef, sv in ranked
        if abs(coef) > 1e-9
    ]

    cal_margins = [_eval_rbf_margin(z, gamma, bias, support_vectors) for z in z_cal]
    platt_a, platt_b = _fit_platt_scaling(cal_margins, y_cal)
    cal_platt = [_sigmoid(platt_a * m + platt_b) for m in cal_margins]

    iso = IsotonicRegression(y_min=0.0, y_max=1.0, out_of_bounds="clip")
    iso.fit(cal_platt, y_cal)
    knots = fit_pava_isotonic(cal_platt, [float(v) for v in iso.predict(cal_platt)])
    return round(gamma, 6), round(bias, 6), support_vectors, platt_a, platt_b, knots


def build_calibration_payload(
    *,
    n_samples: int = 360,
    seed: int = 20260306,
    n_support_vectors: int = 24,
    use_sklearn: bool = False,
) -> dict[str, Any]:
    """Fit full Platt + RBF-SVM + PAVA isotonic payload with canonical SHA-256."""
    xs, ys = generate_synthetic_calibration_dataset(n_samples=n_samples, seed=seed)
    n_train = int(0.60 * len(xs))
    n_cal = int(0.85 * len(xs))
    x_train, y_train = xs[:n_train], ys[:n_train]
    x_cal, y_cal = xs[n_train:n_cal], ys[n_train:n_cal]
    x_val, y_val = xs[n_cal:], ys[n_cal:]

    means, scales, z_train = _standardize_fit(x_train)
    z_cal = _standardize_apply(x_cal, means, scales)
    z_val = _standardize_apply(x_val, means, scales)

    if use_sklearn:
        gamma, bias, support_vectors, platt_a, platt_b, knots = _fit_with_sklearn(
            z_train,
            y_train,
            z_cal,
            y_cal,
            max_sv=n_support_vectors,
        )
        backend = "sklearn"
    else:
        gamma, bias, support_vectors = _fit_pure_python_rbf_svm(
            z_train,
            y_train,
            gamma=0.45,
            n_sv=n_support_vectors,
        )
        cal_margins = [_eval_rbf_margin(z, gamma, bias, support_vectors) for z in z_cal]
        platt_a, platt_b = _fit_platt_scaling(cal_margins, y_cal)
        cal_platt = [_sigmoid(platt_a * m + platt_b) for m in cal_margins]
        knots = fit_pava_isotonic(cal_platt, [float(y) for y in y_cal])
        backend = "pure_python_stdlib"

    # Compute held-out validation metrics (honest measurement)
    val_correct = 0
    val_brier_sum = 0.0
    for z, y in zip(z_val, y_val):
        m = _eval_rbf_margin(z, gamma, bias, support_vectors)
        p_platt = _sigmoid(platt_a * m + platt_b)
        # Piecewise-linear knot lookup
        if p_platt <= knots[0][0]:
            p_cal = knots[0][1]
        elif p_platt >= knots[-1][0]:
            p_cal = knots[-1][1]
        else:
            p_cal = knots[-1][1]
            for idx in range(1, len(knots)):
                if p_platt <= knots[idx][0]:
                    x0, y0 = knots[idx - 1]
                    x1, y1 = knots[idx]
                    span = x1 - x0
                    p_cal = y1 if span <= 1e-15 else y0 + ((p_platt - x0) / span) * (y1 - y0)
                    break
        pred = 1 if p_cal >= 0.5 else 0
        if pred == y:
            val_correct += 1
        val_brier_sum += (p_cal - float(y)) ** 2

    val_acc = val_correct / float(max(1, len(y_val)))
    val_brier = val_brier_sum / float(max(1, len(y_val)))

    payload: dict[str, Any] = {
        "schema": CALIBRATION_SCHEMA,
        "organization": "Nuclide Research",
        "epistemic_firewall": EPISTEMIC_FIREWALL,
        "constitutional_invariants": dict(CONSTITUTIONAL_INVARIANTS),
        "exporter_backend": backend,
        "seed": int(seed),
        "feature_names": list(FEATURE_NAMES),
        "feature_mean": [round(m, 6) for m in means],
        "feature_scale": [round(s, 6) for s in scales],
        "decision_threshold": 0.5,
        "platt": {
            "a": platt_a,
            "b": platt_b,
        },
        "rbf_svm": {
            "gamma": gamma,
            "bias": bias,
            "support_vectors": support_vectors,
        },
        "isotonic_knots": knots,
        "validation_summary": {
            "n_train": len(y_train),
            "n_cal": len(y_cal),
            "n_val": len(y_val),
            "val_accuracy": round(val_acc, 6),
            "val_brier": round(val_brier, 6),
        },
    }
    payload["payload_sha256"] = compute_payload_sha256(payload)
    return payload


def export_calibration_artifact(
    output_path: str | Path | None = None,
    *,
    n_samples: int = 360,
    seed: int = 20260306,
    n_support_vectors: int = 24,
    use_sklearn: bool = False,
) -> dict[str, Any]:
    """Build, size-check (`< 64 KB`), and write the SHA-256-verified JSON table."""
    target = default_output_path() if output_path is None else Path(output_path)
    payload = build_calibration_payload(
        n_samples=n_samples,
        seed=seed,
        n_support_vectors=n_support_vectors,
        use_sklearn=use_sklearn,
    )
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )
    if len(encoded) >= MAX_CALIBRATION_BYTES:
        raise ValueError(
            f"Exported calibration payload exceeds 64 KB budget: {len(encoded)} >= {MAX_CALIBRATION_BYTES}"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encoded + b"\n")
    return {
        "output_path": str(target),
        "bytes": len(encoded) + 1,
        "max_bytes": MAX_CALIBRATION_BYTES,
        "schema": payload["schema"],
        "payload_sha256": payload["payload_sha256"],
        "n_support_vectors": len(payload["rbf_svm"]["support_vectors"]),
        "n_isotonic_knots": len(payload["isotonic_knots"]),
        "validation_summary": payload["validation_summary"],
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Export Nuclide Research <64 KB SHA-256-verified metacognition calibration weights."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=default_output_path(),
        help="Destination path for metacog_calibration.v1.json",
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

    summary = export_calibration_artifact(
        output_path=args.output,
        n_samples=args.n_samples,
        seed=args.seed,
        n_support_vectors=args.n_support_vectors,
        use_sklearn=args.use_sklearn,
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
