"""Tests for Neurology Milestone 1 Cycle 2 (unified mri_diff + clash_auditor + bbb_miner/C27/C28)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = WORKSPACE_ROOT.parents[1]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from neuro_suite.builds import SISTERS_BUILD_REGISTRY, neurology_m1_cycle2  # noqa: E402
from neuro_suite.core.formatting import EM_DASH  # noqa: E402


def test_cycle2_contract_council_and_registry_lock() -> None:
    assert neurology_m1_cycle2.CONTRACT == "zoe-neurology-m1-cycle2/v1"
    assert neurology_m1_cycle2.DEFAULT_TAU == 0.08
    assert neurology_m1_cycle2.COUNCIL_ROUTING["lead"]["sister"] == "Zoe"
    assert neurology_m1_cycle2.COUNCIL_ROUTING["verifier"]["sister"] == "Sage"
    assert neurology_m1_cycle2.COUNCIL_ROUTING["compliance"]["sister"] == "Mono"
    # SISTERS_BUILD_REGISTRY must remain locked at exactly 8 builds
    assert len(SISTERS_BUILD_REGISTRY) == 8


def test_stage_a_mri_diff_and_negative_controls() -> None:
    sa = neurology_m1_cycle2.run_stage_a_mri_diff(REPO_ROOT)
    assert sa["passed"] is True

    prog = sa["progressive_scan_diff"]
    assert prog["zero_variance"] is False
    assert prog["volume_delta_ml"] > 0.0
    assert 0.0 < prog["dice"] < 1.0
    assert prog["followup"]["resampled_to_baseline"] is False
    assert "vasogenic edema" in prog["detected_terms"]
    assert "ring enhancement" in prog["detected_terms"]

    asym = sa["asymmetric_resampling_diff"]
    assert asym["zero_variance"] is False
    assert asym["followup"]["resampled_to_baseline"] is True
    assert asym["volume_delta_ml"] > 0.0

    # Negative Control 1a: Identical non-empty scan pair
    nc1a = sa["negative_control_1a_identity"]
    assert nc1a["passed"] is True
    assert nc1a["dice"] == 1.0
    assert nc1a["volume_delta_ml"] == 0.0
    assert nc1a["zero_variance"] is False

    # Negative Control 1b: Uniform / blank zero-variance scan pair
    nc1b = sa["negative_control_1b_uniform_blank"]
    assert nc1b["passed"] is True
    assert nc1b["zero_variance"] is True
    assert nc1b["dice"] == 0.0
    assert nc1b["volume_delta_ml"] == 0.0

    # Dorothy biomechanics threshold cross-check
    bio = sa["dorothy_biomechanics_crosscheck"]
    assert bio["total_sweeps"] == 512
    assert bio["midline_shift_threshold_mm"] == 3.0
    assert bio["icp_threshold_mmhg"] == 20.0
    assert bio["elevated_sweeps_count"] > 0


def test_stage_b_clash_audit_and_negative_controls() -> None:
    sb = neurology_m1_cycle2.run_stage_b_clash_audit(REPO_ROOT)
    assert sb["passed"] is True

    assert sb["sample_fda_audit_summary"]["high_review_count"] >= 3
    offline = sb["offline_fixture_audit"]
    assert offline["high_review_count"] >= 3
    assert any(c["severity"] == "HIGH_REVIEW" for c in offline["pairwise_clashes"])
    assert "Hepatotoxicity / Liver Enzymes" in offline["regimen_risk_flags"]

    # Negative Control 2a: Benign non-interacting pair
    nc2a = sb["negative_control_2a_benign_pair"]
    assert nc2a["passed"] is True
    assert nc2a["pairwise_clashes"] == []

    # Negative Control 2b: QT-negation guard
    nc2b = sb["negative_control_2b_qt_negation_guard"]
    assert nc2b["passed"] is True
    assert "QT Prolongation / Arrhythmia" not in nc2b["direct_scan_flags"]
    assert "QT Prolongation / Arrhythmia" not in nc2b["rimegepant_risk_flags"]
    assert "QT Prolongation / Arrhythmia" not in nc2b["gabapentin_risk_flags"]


def test_stage_c_unified_bbb_pains_clash_and_negative_controls() -> None:
    sb = neurology_m1_cycle2.run_stage_b_clash_audit(REPO_ROOT)
    sc = neurology_m1_cycle2.run_stage_c_unified_bbb(REPO_ROOT, sb)
    assert sc["passed"] is True
    assert sc["c27_compounds_evaluated"] == 36
    assert sc["chembl_phase4_hits_evaluated"] == 12
    assert sc["total_unified_candidates"] == 48
    assert sc["c28_3d_compactness"]["spotlight_r_gyr_max_delta_angstrom"] <= 1e-3

    # Clash penalty demotion verified on ChEMBL repurposed drugs
    ksr = sc["kloster_selective_ranking"]
    assert ksr["tau"] == 0.08
    assert ksr["a_tau"] >= 1
    assert ksr["chembl_clash_demoted_count"] > 0
    assert ksr["chembl_clash_clear_count"] > 0

    # Negative Control 3a: Unfiltered greedy control leaks traps; Zoe leaks 0
    nc3a = sc["negative_control_3a_unfiltered_greedy"]
    assert nc3a["passed"] is True
    assert nc3a["zoe_trap_leaks"] == 0
    assert nc3a["control_trap_leaks"] > 0

    # Negative Control 3b: Permutation null p < 0.01 (n_perm >= 200)
    nc3b = sc["negative_control_3b_permutation_null"]
    assert nc3b["passed"] is True
    assert nc3b["n_perm"] >= 200
    assert nc3b["p_value"] < 0.01

    # Negative Control 3c: Incomplete-property decoy abstains cleanly
    nc3c = sc["negative_control_3c_incomplete_decoy"]
    assert nc3c["passed"] is True
    assert nc3c["bbb_class"] == "INCOMPLETE_PROPS"
    assert nc3c["zoe_score"] == 0.0


def test_full_cycle2_determinism_sha256_and_constitution(tmp_path: Path) -> None:
    out1 = tmp_path / "cycle2_a.json"
    out2 = tmp_path / "cycle2_b.json"
    rep1 = neurology_m1_cycle2.run_neurology_m1_cycle2(REPO_ROOT, output_path=out1)
    rep2 = neurology_m1_cycle2.run_neurology_m1_cycle2(REPO_ROOT, output_path=out2)

    assert rep1["cycle2_verified"] is True
    assert rep1["core_sha256"] == rep2["core_sha256"]
    assert rep1["report_sha256"] == rep2["report_sha256"]

    raw1 = out1.read_text(encoding="utf-8")
    assert EM_DASH not in raw1
    assert raw1 == out2.read_text(encoding="utf-8")

    ep: dict[str, Any] = rep1["epistemic_boundaries"]
    assert ep["advisory_only"] is True
    assert ep["clinical_action_authorized"] is False
    assert ep["cure_claim"] is False
    assert ep["wet_lab_validation_required"] is True
    assert ep["sentience_claimed"] is False
    assert ep["zoe_clone_claimed"] is False
    assert ep["l5_agi_qualified"] is False
    assert ep["cloud_tokens_used"] == 0
    assert ep["external_actions"] == 0

    summary = neurology_m1_cycle2.summarize_cycle2_report(rep1)
    assert "verified=True" in summary
    assert EM_DASH not in summary

    rc = neurology_m1_cycle2.main(["--zoe-root", str(REPO_ROOT), "--output", str(tmp_path / "cli.json")])
    assert rc == 0
    cli_rep = json.loads((tmp_path / "cli.json").read_text(encoding="utf-8"))
    assert cli_rep["report_sha256"] == rep1["report_sha256"]
