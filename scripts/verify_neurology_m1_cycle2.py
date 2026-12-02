#!/usr/bin/env python3
"""Standalone Fresh-Process Verifier for Zoe Neurology Milestone 1 Cycle 2.

Verifies `evidence/neurology-m1/cycle2-report.json` by re-executing the full
zero-cloud Neurology M1 Cycle 2 pipeline (`neurology_m1_cycle2.py`) in a fresh
process and enforcing:
  - Double SHA-256 integrity (`core_sha256` & `report_sha256`) and max_delta <= 1e-6
  - Stage A: 3D MRI longitudinal diff, asymmetric resampling, Dorothy 512-sweep cross-check,
    Negative Control 1a (identity scan) & 1b (uniform blank scan)
  - Stage B: Polypharmacy CYP450/transporter HIGH_REVIEW clashes, Negative Control 2a
    (benign non-interacting pair) & 2b (QT-negation guard)
  - Stage C: 36 C27 + C28 r_gyr + 12 ChEMBL Phase-4 hits + clash demotion + Kloster A_tau(p),
    Negative Control 3a (greedy vs Zoe 0 leaks), 3b (permutation p < 0.01), 3c (incomplete decoy)
  - Stage D & Constitutional flags, zero U+2014 em dashes, 8-build registry lock,
    47/47 `SHA256SUMS.orbit` seal integrity, and R3 path isolation.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any


TOL = 1e-6


def _ensure_paths(root: Path) -> None:
    for rel in ("guiai-lab", "components/Zoe-Autonomy/src", "medical-research/neuro-suite"):
        p = str(root / rel)
        if p in sys.path:
            sys.path.remove(p)
        sys.path.insert(0, p)


def _sha256_obj(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _all_finite(obj: Any) -> bool:
    if isinstance(obj, float):
        return math.isfinite(obj)
    if isinstance(obj, dict):
        return all(_all_finite(v) for v in obj.values())
    if isinstance(obj, (list, tuple)):
        return all(_all_finite(v) for v in obj)
    return True


def _max_numeric_delta(a: Any, b: Any) -> float:
    if isinstance(a, bool) or isinstance(b, bool):
        return 0.0 if a is b else 1.0
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b))
    if isinstance(a, dict) and isinstance(b, dict):
        keys = set(a.keys()) | set(b.keys())
        if keys != set(a.keys()) or keys != set(b.keys()):
            return float("inf")
        return max((_max_numeric_delta(a[k], b[k]) for k in keys), default=0.0)
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return float("inf")
        return max((_max_numeric_delta(x, y) for x, y in zip(a, b)), default=0.0)
    return 0.0


def run_verification(root: Path, report_path: Path) -> dict[str, Any]:
    _ensure_paths(root)
    from neuro_suite.builds import SISTERS_BUILD_REGISTRY
    from neuro_suite.builds.neurology_m1_cycle2 import CONTRACT, run_neurology_m1_cycle2

    checks: list[dict[str, Any]] = []

    def check(cid: str, ok: bool, detail: Any) -> None:
        checks.append({"id": cid, "passed": bool(ok), "detail": detail})

    raw_text = report_path.read_text(encoding="utf-8")
    rep = json.loads(raw_text)
    exp_core = _sha256_obj({k: v for k, v in rep.items() if k not in {"core_sha256", "report_sha256"}})
    exp_rep = _sha256_obj({k: v for k, v in rep.items() if k != "report_sha256"})

    check(
        "01_report_contract_and_double_sha256",
        rep.get("contract") == CONTRACT
        and rep.get("zoe_root") == "."
        and rep.get("cycle2_verified") is True
        and _all_finite(rep)
        and "\u2014" not in raw_text
        and rep.get("core_sha256") == exp_core
        and rep.get("report_sha256") == exp_rep,
        {
            "contract": rep.get("contract"),
            "core_match": rep.get("core_sha256") == exp_core,
            "report_match": rep.get("report_sha256") == exp_rep,
            "zero_em_dash": "\u2014" not in raw_text,
        },
    )

    fresh = run_neurology_m1_cycle2(zoe_root=root, output_path=None)
    max_delta = _max_numeric_delta(
        {k: v for k, v in rep.items() if k not in {"core_sha256", "report_sha256"}},
        {k: v for k, v in fresh.items() if k not in {"core_sha256", "report_sha256"}},
    )
    check(
        "02_fresh_process_zero_drift_and_sha256_match",
        fresh.get("cycle2_verified") is True
        and max_delta <= TOL
        and fresh.get("core_sha256") == rep.get("core_sha256")
        and fresh.get("report_sha256") == rep.get("report_sha256"),
        {
            "max_delta": max_delta,
            "core_match": fresh.get("core_sha256") == rep.get("core_sha256"),
            "report_match": fresh.get("report_sha256") == rep.get("report_sha256"),
        },
    )

    sa = fresh["stage_a_mri"]
    prog = sa["progressive_scan_diff"]
    asym = sa["asymmetric_resampling_diff"]
    nc1a = sa["negative_control_1a_identity"]
    nc1b = sa["negative_control_1b_uniform_blank"]
    bio = sa["dorothy_biomechanics_crosscheck"]
    check(
        "03_stage_a_mri_diff_resampling_dorothy_and_neg_controls",
        sa["passed"] is True
        and prog["zero_variance"] is False
        and prog["volume_delta_ml"] > 0.0
        and asym["followup"]["resampled_to_baseline"] is True
        and nc1a["passed"] is True
        and nc1a["dice"] == 1.0
        and nc1a["volume_delta_ml"] == 0.0
        and nc1a["zero_variance"] is False
        and nc1b["passed"] is True
        and nc1b["zero_variance"] is True
        and nc1b["dice"] == 0.0
        and nc1b["volume_delta_ml"] == 0.0
        and bio["total_sweeps"] == 512
        and bio["midline_shift_threshold_mm"] == 3.0
        and bio["icp_threshold_mmhg"] == 20.0,
        {
            "delta_ml": prog["volume_delta_ml"],
            "dice": prog["dice"],
            "nc1a_dice": nc1a["dice"],
            "nc1b_zero_variance": nc1b["zero_variance"],
            "dorothy_sweeps": bio["total_sweeps"],
        },
    )

    sb = fresh["stage_b_clash"]
    nc2a = sb["negative_control_2a_benign_pair"]
    nc2b = sb["negative_control_2b_qt_negation_guard"]
    check(
        "04_stage_b_polypharmacy_cyp450_and_neg_controls",
        sb["passed"] is True
        and sb["sample_fda_audit_summary"]["high_review_count"] >= 3
        and sb["offline_fixture_audit"]["high_review_count"] >= 3
        and nc2a["passed"] is True
        and nc2a["pairwise_clashes"] == []
        and nc2b["passed"] is True
        and "QT Prolongation / Arrhythmia" not in nc2b["direct_scan_flags"]
        and "QT Prolongation / Arrhythmia" not in nc2b["rimegepant_risk_flags"],
        {
            "sample_high": sb["sample_fda_audit_summary"]["high_review_count"],
            "offline_high": sb["offline_fixture_audit"]["high_review_count"],
            "nc2a_clashes": len(nc2a["pairwise_clashes"]),
            "nc2b_passed": nc2b["passed"],
        },
    )

    sc = fresh["stage_c_bbb"]
    nc3a = sc["negative_control_3a_unfiltered_greedy"]
    nc3b = sc["negative_control_3b_permutation_null"]
    nc3c = sc["negative_control_3c_incomplete_decoy"]
    ksr = sc["kloster_selective_ranking"]
    check(
        "05_stage_c_c27_c28_chembl_pains_clash_and_neg_controls",
        sc["passed"] is True
        and sc["c27_compounds_evaluated"] == 36
        and sc["chembl_phase4_hits_evaluated"] == 12
        and sc["total_unified_candidates"] == 48
        and sc["c28_3d_compactness"]["spotlight_r_gyr_max_delta_angstrom"] <= 1e-3
        and ksr["tau"] == 0.08
        and ksr["chembl_clash_demoted_count"] > 0
        and nc3a["passed"] is True
        and nc3a["zoe_trap_leaks"] == 0
        and nc3a["control_trap_leaks"] > 0
        and nc3b["passed"] is True
        and nc3b["n_perm"] >= 200
        and nc3b["p_value"] < 0.01
        and nc3c["passed"] is True
        and nc3c["bbb_class"] == "INCOMPLETE_PROPS"
        and nc3c["zoe_score"] == 0.0,
        {
            "total_candidates": sc["total_unified_candidates"],
            "zoe_leaks": nc3a["zoe_trap_leaks"],
            "ctrl_leaks": nc3a["control_trap_leaks"],
            "perm_p": nc3b["p_value"],
            "decoy_class": nc3c["bbb_class"],
            "chembl_demoted": ksr["chembl_clash_demoted_count"],
        },
    )

    ep = fresh["epistemic_boundaries"]
    check(
        "06_strict_constitutional_boundaries_and_registry_lock",
        len(SISTERS_BUILD_REGISTRY) == 8
        and ep.get("advisory_only") is True
        and ep.get("clinical_action_authorized") is False
        and ep.get("cure_claim") is False
        and ep.get("wet_lab_validation_required") is True
        and ep.get("sentience_claimed") is False
        and ep.get("zoe_clone_claimed") is False
        and ep.get("l5_agi_qualified") is False
        and ep.get("cloud_tokens_used") == 0
        and ep.get("external_actions") == 0,
        {"registry_builds": len(SISTERS_BUILD_REGISTRY), **ep},
    )

    # Orbit seal check (47/47 OK) + R3 path isolation outside neuro-suite
    orbit_path = root / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
    orbit_lines = [
        ln.strip()
        for ln in orbit_path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    orbit_matched = 0
    orbit_mismatched: list[str] = []
    for line in orbit_lines:
        expected_hex, rel_path = line.split(None, 1)
        fp = root / rel_path
        if fp.is_file() and _sha256_file(fp) == expected_hex:
            orbit_matched += 1
        else:
            orbit_mismatched.append(rel_path)

    isolated_marker = "db7253a0-be67-4b37-9657-d0490f0a4425/scratch/zoe_docs"
    checked_m2_files = (
        root / "medical-research/neuro-suite/neuro_suite/builds/neurology_m1_cycle2.py",
        root / "medical-research/neuro-suite/tests/test_neurology_m1_cycle2.py",
        report_path,
    )
    isolation_leaks = [
        str(p.relative_to(root))
        for p in checked_m2_files
        if isolated_marker in p.read_text(encoding="utf-8") or "zoe_docs" in p.read_text(encoding="utf-8")
    ]
    check(
        "07_orbit_seal_47_of_47_and_r3_isolation",
        len(orbit_lines) == 47
        and orbit_matched == 47
        and not orbit_mismatched
        and not isolation_leaks,
        {
            "orbit_verified": orbit_matched,
            "orbit_total": len(orbit_lines),
            "orbit_mismatched": orbit_mismatched,
            "isolation_leaks": isolation_leaks,
        },
    )

    passed_count = sum(1 for c in checks if c["passed"])
    return {
        "verifier": "verify_neurology_m1_cycle2",
        "all_passed": passed_count == len(checks),
        "passed": passed_count,
        "total": len(checks),
        "max_delta": max_delta,
        "checks": checks,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify Zoe Neurology Milestone 1 Cycle 2 report.")
    parser.add_argument("--zoe-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--report", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root = args.zoe_root.expanduser().resolve()
    report_path = (
        args.report
        if args.report is not None
        else (root / "evidence" / "neurology-m1" / "cycle2-report.json")
    )
    result = run_verification(root, report_path)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(
            f"verify_neurology_m1_cycle2: {result['passed']}/{result['total']} PASSED "
            f"(max_delta={result['max_delta']:.2e})"
        )
        for c in result["checks"]:
            if not c["passed"]:
                print(f"  [FAIL] {c['id']}: {c['detail']}")
    return 0 if result["all_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
