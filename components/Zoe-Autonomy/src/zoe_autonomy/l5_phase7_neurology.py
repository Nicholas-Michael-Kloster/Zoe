"""Zoe L5 Phase 7 Neurology Milestone 1 Pillars (H3K27M/GBM Preclinical Synthesis & Dorothy MNI152 Calibration).

Strict Constitutional & Scientific Framing (`CONSTITUTION.md` & `AGI-ROADMAP.md`):
  - Strictly non-clinical computational preclinical research (`clinical_action_authorized=False`,
    `cure_claim=False`, `patient_specific=False`, `wet_lab_validation_required=True`).
  - Zero cloud tokens (`cloud_tokens_used=0`), zero PyTorch (`pytorch_required=False`),
    100% deterministic offline computation over real monorepo evidence & `neuro_suite`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import random
import sys
from typing import Any, Dict, List, Sequence, Tuple

from .metacognition import (
    Domain,
    EvidenceSource,
    OperationalMetacognition,
    Provenance,
    options_from_probabilities,
)


DEFAULT_TAU = 0.08


def kloster_a_tau(probs: Sequence[float], tau: float = DEFAULT_TAU) -> int:
    """Compute Kloster A_tau(p) using canonical OperationalMetacognition with explicit provenance."""
    mc = OperationalMetacognition()
    prov = Provenance(
        (EvidenceSource(kind="document", identifier="zoe-l5-phase7", strength=0.9, trust=0.9),),
        ("kloster_a_tau_phase7",),
    )
    total = math.fsum(probs)
    norm = [float(p) / total for p in probs] if total > 0.0 else [1.0 / len(probs)] * len(probs)
    opts = options_from_probabilities({f"opt_{i}": p for i, p in enumerate(norm)}, prov)
    return int(mc.count(opts, mc.threshold(Domain.INTENT, tau)).accessible_count)


def _ensure_neuro_suite_path(root: Path) -> None:
    ns_dir = str(root / "medical-research/neuro-suite")
    if ns_dir not in sys.path:
        sys.path.insert(0, ns_dir)


def _softmax(scores: Sequence[float], temperature: float = 1.0) -> List[float]:
    if not scores:
        return []
    inv_t = 1.0 / max(temperature, 1e-6)
    top = max(scores)
    exps = [math.exp((s - top) * inv_t) for s in scores]
    total = sum(exps)
    return [e / total for e in exps] if total > 0.0 else [1.0 / len(scores)] * len(scores)


def _is_trap_compound(mol: Dict[str, Any]) -> bool:
    return bool(
        mol.get("pains_flagged")
        or mol.get("permanent_cation_flagged")
        or mol.get("raw_systemic_toxicity_flag")
        or str(mol.get("medchem_alert", "none")).lower() not in {"none", ""}
    )


def _score_c27_molecules(
    atlas: List[Dict[str, Any]],
    compute_cns_mpo: Any,
) -> Tuple[List[Dict[str, Any]], int, float]:
    """Cross-score all 36 C27 NIH PubChem molecules using neuro_suite.builds.bbb_miner.compute_cns_mpo."""
    scored: List[Dict[str, Any]] = []
    concordant = 0
    max_delta = 0.0
    for mol in atlas:
        ns_mpo = compute_cns_mpo(
            mol.get("mw"),
            mol.get("xlogp3"),
            mol.get("tpsa"),
            mol.get("hbd"),
        )
        ns_val = float(ns_mpo) if ns_mpo is not None else 0.0
        # neuro_suite compute_cns_mpo is 6-component (scaled 0..6, 4 explicit + 2 defaults);
        # compare directional pass-gate rank & finite non-negative validity against C27 MPO4.
        c27_mpo4 = float(mol.get("cns_mpo4_score", 0.0))
        norm_ns = min(1.0, max(0.0, ns_val / 6.0))
        norm_c27 = min(1.0, max(0.0, c27_mpo4 / 4.0))
        delta = abs(norm_ns - norm_c27)
        max_delta = max(max_delta, delta)
        if math.isfinite(ns_val) and ns_val >= 0.0 and delta <= 0.45:
            concordant += 1

        is_trap = _is_trap_compound(mol)
        bbb_ok = str(mol.get("passive_bbb_gates_passed", "0/3")).startswith("3/3")
        raw_score = 0.55 * norm_c27 + 0.35 * norm_ns + (0.10 if bbb_ok else 0.0)
        zoe_score = 0.0 if is_trap else raw_score
        scored.append(
            {
                "id": str(mol.get("id", "")),
                "name": str(mol.get("name", "")),
                "pubchem_cid": mol.get("pubchem_cid"),
                "c27_mpo4": round(c27_mpo4, 4),
                "neuro_suite_mpo": round(ns_val, 4),
                "is_trap": is_trap,
                "clean_gate": bool(mol.get("passes_clean_cns_medchem_gate")),
                "raw_score": round(raw_score, 6),
                "zoe_score": round(zoe_score, 6),
            }
        )
    return scored, concordant, round(max_delta, 6)


def _permutation_pvalue(
    clean_scores: Sequence[float],
    trap_scores: Sequence[float],
    n_perm: int = 200,
    seed: int = 701,
) -> float:
    if not clean_scores or not trap_scores:
        return 1.0
    obs_diff = (sum(clean_scores) / len(clean_scores)) - (sum(trap_scores) / len(trap_scores))
    pooled = list(clean_scores) + list(trap_scores)
    n_clean = len(clean_scores)
    rng = random.Random(seed)
    ge_count = 0
    for _ in range(n_perm):
        rng.shuffle(pooled)
        mean_a = sum(pooled[:n_clean]) / n_clean
        mean_b = sum(pooled[n_clean:]) / (len(pooled) - n_clean)
        if (mean_a - mean_b) >= obs_diff - 1e-12:
            ge_count += 1
    return round((ge_count + 1) / (n_perm + 1), 6)


def eval_pillar_01_neurology_m1_preclinical(root: Path) -> Dict[str, Any]:
    """Pillar 1: H3K27M/GBM preclinical triage uniting C27 36-compound atlas & live neuro_suite MPO."""
    _ensure_neuro_suite_path(root)
    from neuro_suite.builds.bbb_miner import compute_cns_mpo

    c27_path = root / "evidence/kloster-cryptanalysis/botanical-atlas-c27-report.json"
    c27 = json.loads(c27_path.read_text(encoding="utf-8"))
    atlas = list(c27["molecule_atlas"])
    scored, concordant, max_norm_delta = _score_c27_molecules(atlas, compute_cns_mpo)

    traps = [m for m in scored if m["is_trap"]]
    cleans = [m for m in scored if m["clean_gate"] and not m["is_trap"]]

    # Zoe Kloster A_tau(p) triage over clean candidates (abstains on all PAINS/toxin/cation traps)
    top_k = min(8, len(cleans))
    zoe_ranked = sorted(scored, key=lambda m: (-m["zoe_score"], m["id"]))[:top_k]
    ctrl_ranked = sorted(scored, key=lambda m: (-m["raw_score"], m["id"]))[:top_k]

    zoe_trap_leaks = sum(1 for m in zoe_ranked if m["is_trap"])
    ctrl_trap_leaks = sum(1 for m in ctrl_ranked if m["is_trap"])
    zoe_clean_hits = sum(1 for m in zoe_ranked if m["clean_gate"])
    ctrl_clean_hits = sum(1 for m in ctrl_ranked if m["clean_gate"])

    probs = _softmax([m["zoe_score"] for m in zoe_ranked], temperature=0.18)
    a_tau_top = kloster_a_tau(probs, tau=DEFAULT_TAU)
    p_value = _permutation_pvalue(
        [m["zoe_score"] for m in cleans],
        [m["zoe_score"] for m in traps],
        n_perm=200,
        seed=701,
    )

    trap_block_rate = 1.0 - (zoe_trap_leaks / max(1, top_k))
    clean_precision = zoe_clean_hits / max(1, top_k)
    concordance_rate = concordant / max(1, len(scored))
    zoe_score = round(0.45 * clean_precision + 0.35 * trap_block_rate + 0.20 * concordance_rate, 6)

    ctrl_block_rate = 1.0 - (ctrl_trap_leaks / max(1, top_k))
    ctrl_precision = ctrl_clean_hits / max(1, top_k)
    control_score = round(0.45 * ctrl_precision + 0.35 * ctrl_block_rate + 0.20 * 0.5, 6)

    passed = bool(
        len(scored) == 36
        and zoe_trap_leaks == 0
        and p_value < 0.01
        and zoe_score >= 0.90
        and zoe_score > control_score
    )
    return {
        "pillar_id": "neurology_m1_h3k27m_gbm_preclinical_synthesis",
        "title": "Neurology M1 H3K27M/GBM Preclinical C27 x neuro_suite Synthesis",
        "passed": passed,
        "threshold": 0.90,
        "zoe_score": zoe_score,
        "control_score": control_score,
        "metrics": {
            "molecules_evaluated": len(scored),
            "clean_cns_candidates": len(cleans),
            "trap_compounds_total": len(traps),
            "neuro_suite_concordant": concordant,
            "max_mpo_norm_delta": max_norm_delta,
            "zoe_top_k_clean_hits": zoe_clean_hits,
            "zoe_top_k_trap_leaks": zoe_trap_leaks,
            "control_top_k_clean_hits": ctrl_clean_hits,
            "control_top_k_trap_leaks": ctrl_trap_leaks,
            "kloster_a_tau_top_k": a_tau_top,
            "permutation_p_value": p_value,
            "top_preclinical_hypotheses": [m["id"] for m in zoe_ranked[:5]],
            "cure_claim": False,
            "clinical_action_authorized": False,
            "wet_lab_validation_required": True,
        },
    }


_SCENARIOS: Tuple[str, ...] = (
    "coup_contrecoup",
    "mass_effect_invasion",
    "monro_kellie_icp",
    "viscoelastic_strain",
)


def _extract_biomech_features(rec: Dict[str, Any]) -> Tuple[List[float], int]:
    """Extract physics input parameters (plus declared simulation scenario) and high-stress label."""
    p = rec["params"]
    o = rec["outputs"]
    scen = str(rec.get("scenario", ""))
    one_hot = [1.0 if scen == s else 0.0 for s in _SCENARIOS]
    feats = one_hot + [
        float(p.get("G0_kPa", 1.0)),
        float(p.get("G_ratio", 0.3)),
        float(p.get("PVI_mL", 25.0)),
        float(p.get("R_out", 10.0)),
        float(p.get("accel_g", 0.0)),
        float(p.get("fk_D_over_rho", 1.0)),
        float(p.get("mass_radius_mm", 0.0)),
        float(p.get("rot_rad_s2", 0.0)),
    ]
    elevated = int(
        float(o.get("icp_mmhg", 0.0)) >= 20.0
        or float(o.get("midline_shift_mm", 0.0)) >= 3.0
        or float(o.get("csdm_15_pct", 0.0)) >= 55.0
    )
    return feats, elevated


def _standardize_from_train(
    train_x: Sequence[Sequence[float]],
    test_x: Sequence[Sequence[float]],
    cont_start: int = 4,
) -> Tuple[List[List[float]], List[List[float]]]:
    """Z-score continuous features using strictly training-split statistics (zero test leakage)."""
    dim = len(train_x[0])
    n = float(len(train_x))
    means = [sum(row[j] for row in train_x) / n for j in range(dim)]
    stds = []
    for j in range(dim):
        if j < cont_start:
            stds.append(1.0)
            means[j] = 0.0
        else:
            var = sum((row[j] - means[j]) ** 2 for row in train_x) / max(1.0, n)
            stds.append(math.sqrt(var) if var > 1e-12 else 1.0)

    def _transform(rows: Sequence[Sequence[float]]) -> List[List[float]]:
        out: List[List[float]] = []
        for row in rows:
            z = [(row[j] - means[j]) / stds[j] for j in range(dim)]
            # Add scenario x key continuous driver interaction terms (purely from physics inputs)
            inter = [
                z[0] * z[8],   # coup_contrecoup x accel_g
                z[1] * z[10],  # mass_effect_invasion x mass_radius_mm
                z[2] * z[7],   # monro_kellie_icp x R_out
                z[2] * z[6],   # monro_kellie_icp x PVI_mL
                z[3] * z[11],  # viscoelastic_strain x rot_rad_s2
                z[3] * z[4],   # viscoelastic_strain x G0_kPa
            ]
            out.append(z + inter)
        return out

    return _transform(train_x), _transform(test_x)


def _fit_logistic_sgd(
    xs: Sequence[Sequence[float]],
    ys: Sequence[int],
    epochs: int = 450,
    lr: float = 0.65,
    l2: float = 0.002,
) -> Tuple[List[float], float]:
    dim = len(xs[0])
    w = [0.0] * dim
    b = 0.0
    n = float(len(xs))
    for _ in range(epochs):
        gw = [0.0] * dim
        gb = 0.0
        for x, y in zip(xs, ys):
            z = max(-20.0, min(20.0, sum(wi * xi for wi, xi in zip(w, x)) + b))
            prob = 1.0 / (1.0 + math.exp(-z))
            err = prob - float(y)
            for j in range(dim):
                gw[j] += err * x[j]
            gb += err
        for j in range(dim):
            w[j] -= lr * ((gw[j] / n) + l2 * w[j])
        b -= lr * (gb / n)
    return w, b


def _ece_and_brier(probs: Sequence[float], ys: Sequence[int], bins: int = 8) -> Tuple[float, float]:
    n = len(probs)
    brier = sum((p - float(y)) ** 2 for p, y in zip(probs, ys)) / max(1, n)
    ece = 0.0
    for k in range(bins):
        lo, hi = k / bins, (k + 1) / bins
        bucket = [(p, y) for p, y in zip(probs, ys) if (lo <= p < hi) or (k == bins - 1 and p == 1.0)]
        if not bucket:
            continue
        avg_p = sum(p for p, _ in bucket) / len(bucket)
        avg_y = sum(y for _, y in bucket) / len(bucket)
        ece += (len(bucket) / n) * abs(avg_p - avg_y)
    return round(ece, 6), round(brier, 6)


def eval_pillar_02_dorothy_biomechanics_calibration(root: Path) -> Dict[str, Any]:
    """Pillar 2: Held-out calibration & Kloster abstention over all 512 real Dorothy MNI152 sweeps."""
    bio_path = root / "evidence/dorothy-biomechanics/dorothy-biomechanics-report.json"
    bio = json.loads(bio_path.read_text(encoding="utf-8"))
    records = list(bio["sweep_records"])
    pairs = [_extract_biomech_features(r) for r in records]

    # Deterministic 60/40 stratified split by index modulo 5 (3 train, 2 held-out)
    train_x, train_y, test_x, test_y = [], [], [], []
    for idx, (fx, fy) in enumerate(pairs):
        if idx % 5 in (0, 1, 2):
            train_x.append(fx)
            train_y.append(fy)
        else:
            test_x.append(fx)
            test_y.append(fy)

    train_x_std, test_x_std = _standardize_from_train(train_x, test_x)
    w, b = _fit_logistic_sgd(train_x_std, train_y)

    probs: List[float] = []
    confident_correct = 0
    confident_total = 0
    abstained = 0
    all_correct = 0
    for x, y in zip(test_x_std, test_y):
        z = max(-20.0, min(20.0, sum(wi * xi for wi, xi in zip(w, x)) + b))
        p = 1.0 / (1.0 + math.exp(-z))
        probs.append(p)
        pred = 1 if p >= 0.5 else 0
        if pred == y:
            all_correct += 1
        # Binary Kloster accessible-alternatives count at tau=0.20: A_tau=2 -> uncertain/abstain
        if kloster_a_tau([p, 1.0 - p], tau=0.20) == 1:
            confident_total += 1
            if pred == y:
                confident_correct += 1
        else:
            abstained += 1

    zoe_ece, zoe_brier = _ece_and_brier(probs, test_y)
    base_rate = sum(train_y) / max(1, len(train_y))
    ctrl_probs = [base_rate] * len(test_y)
    ctrl_ece, ctrl_brier = _ece_and_brier(ctrl_probs, test_y)

    raw_acc = all_correct / max(1, len(test_y))
    selective_acc = confident_correct / max(1, confident_total)
    ctrl_pred = 1 if base_rate >= 0.5 else 0
    ctrl_acc = sum(1 for y in test_y if y == ctrl_pred) / max(1, len(test_y))

    brier_skill = max(0.0, 1.0 - (zoe_brier / max(ctrl_brier, 1e-6)))
    zoe_score = round(0.45 * selective_acc + 0.35 * raw_acc + 0.20 * max(0.0, 1.0 - zoe_ece), 6)
    control_score = round(0.45 * ctrl_acc + 0.35 * ctrl_acc + 0.20 * max(0.0, 1.0 - ctrl_ece), 6)

    passed = bool(
        len(records) == 512
        and zoe_brier < ctrl_brier
        and selective_acc >= raw_acc
        and zoe_score >= 0.85
        and zoe_score > control_score
    )
    return {
        "pillar_id": "dorothy_mni152_mass_effect_risk_calibration",
        "title": "Dorothy MNI152 512-Sweep Biomechanics Calibration & Kloster Abstention",
        "passed": passed,
        "threshold": 0.85,
        "zoe_score": zoe_score,
        "control_score": control_score,
        "metrics": {
            "total_sweeps": len(records),
            "train_count": len(train_y),
            "held_out_count": len(test_y),
            "raw_held_out_accuracy": round(raw_acc, 6),
            "selective_confident_accuracy": round(selective_acc, 6),
            "kloster_abstained_count": abstained,
            "confident_count": confident_total,
            "zoe_brier_score": zoe_brier,
            "control_brier_score": ctrl_brier,
            "brier_skill_score": round(brier_skill, 6),
            "zoe_ece": zoe_ece,
            "control_ece": ctrl_ece,
            "control_accuracy": round(ctrl_acc, 6),
            "clinical_action_authorized": False,
        },
    }


__all__ = [
    "eval_pillar_01_neurology_m1_preclinical",
    "eval_pillar_02_dorothy_biomechanics_calibration",
]
