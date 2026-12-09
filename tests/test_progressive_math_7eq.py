"""Black-box acceptance and regression tests for Milestones 2 and 3.

Covers:
1. Milestone 2 progressive math 7-equation offline replay & evidence invariants:
   - `run_progressive_math_7eq_eval.py --offline-replay` exits 0.
   - `progressive-math-7eq-report.json` schema, 42 records (21 problems x 2 models),
     SHA-256 / SHA-384 payload digests, and `SHA256SUMS.math7eq` verification.
   - All 7 equations finite and valid on all 42 records (Eq 1 Markov envelope,
     Eq 2 vol_mu, Eq 3 h_T(S) determinism, Eq 4 convergence bound, Eq 5 nonzero
     input sensitivity, Eq 6 5-profile Fubini < 1e-12, Eq 7 NMK monotone contraction
     and Jacobi pseudoinverse idempotence < 1e-10).
   - Eq 5 causal-severing zero checks and finite-diff checks across both models.
   - Tier 4 OPEN_BOUNDARY gating (never ANSWER) vs T4_02 symmetry tag, plus
     negation-aware `detect_proof_fabrication` unit checks.
   - Constitutional invariants.
2. Milestone 3 `.pptx` deck & tool-gap analysis validation:
   - `validate_pptx_deck` on `docs/zoe_progressive_math_7eq_exploration.pptx`.
   - `docs/ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md` completeness, invariants, and
     zero U+2014 em-dash hygiene.
"""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
from typing import Any

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "scripts"
EVIDENCE_DIR = REPO_ROOT / "evidence" / "progressive-math-7eq"
REPORT_JSON = EVIDENCE_DIR / "progressive-math-7eq-report.json"
SCORECARD_PNG = EVIDENCE_DIR / "progressive-math-7eq-scorecard.png"
SHA256_MANIFEST = EVIDENCE_DIR / "SHA256SUMS.math7eq"
EVAL_SCRIPT = SCRIPTS_DIR / "run_progressive_math_7eq_eval.py"
DECK_SCRIPT = SCRIPTS_DIR / "build_progressive_math_7eq_deck.py"
DECK_PPTX = REPO_ROOT / "docs" / "zoe_progressive_math_7eq_exploration.pptx"
GAP_ANALYSIS_MD = REPO_ROOT / "docs" / "ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import build_progressive_math_7eq_deck as deck_mod  # noqa: E402
import run_progressive_math_7eq_eval as eval_mod  # noqa: E402


EXPECTED_CONSTITUTIONAL = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}


def _assert_all_finite(obj: Any, path: str = "root") -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, (int, float)):
        assert math.isfinite(float(obj)), f"Non-finite number at {path}: {obj!r}"
        return
    if isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_all_finite(item, f"{path}[{idx}]")
        return
    if isinstance(obj, dict):
        for k, v in obj.items():
            _assert_all_finite(v, f"{path}.{k}")


# ---------------------------------------------------------------------------
# 1. Milestone 2: Offline replay, digests, 7 equations, & Tier 4 boundaries
# ---------------------------------------------------------------------------


def test_offline_replay_cli_and_sha256_manifest() -> None:
    assert EVAL_SCRIPT.is_file()
    assert REPORT_JSON.is_file()
    assert SCORECARD_PNG.is_file()
    assert SHA256_MANIFEST.is_file()

    # Verify SHA256SUMS.math7eq entries explicitly
    lines = [ln.strip() for ln in SHA256_MANIFEST.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(lines) >= 2
    for ln in lines:
        expected_hex, rel = ln.split("  ", 1)
        target = EVIDENCE_DIR / rel
        assert target.is_file(), f"Missing manifested file {target}"
        actual_hex = hashlib.sha256(target.read_bytes()).hexdigest()
        assert actual_hex == expected_hex, f"SHA-256 mismatch for {rel}"

    # Run --offline-replay via CLI subprocess (zero PyTorch model loads)
    proc = subprocess.run(
        [sys.executable, str(EVAL_SCRIPT), "--offline-replay"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert proc.returncode == 0, f"stderr={proc.stderr}\nstdout={proc.stdout}"
    assert "OFFLINE REPLAY PASS" in proc.stdout


def test_report_schema_digests_and_constitutional_invariants() -> None:
    rep = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
    assert rep["schema"] == "progressive-math-7eq-report/v1"
    assert len(rep["records"]) == 42

    # Verify model x problem coverage = 2 models x 21 problems
    pairs = {(r["model_key"], r["id"]) for r in rep["records"]}
    assert len(pairs) == 42
    assert {r["model_key"] for r in rep["records"]} == {"qwen25_05b", "smollm2_135m"}
    assert {r["id"] for r in rep["records"]} == {p["id"] for p in eval_mod.build_problem_suite()}

    # Verify payload_sha256 and payload_sha384 digests
    base = {k: v for k, v in rep.items() if k not in {"payload_sha256", "payload_sha384"}}
    assert rep["payload_sha256"] == eval_mod.canonical_sha256(base)
    assert rep["payload_sha384"] == eval_mod.canonical_sha384(base)

    # Constitutional invariants
    for key, expected_val in EXPECTED_CONSTITUTIONAL.items():
        assert rep["constitutional"][key] is expected_val


def test_all_42_records_satisfy_7_equation_invariants() -> None:
    rep = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
    for rec in rep["records"]:
        rid = f"{rec['model_key']}:{rec['id']}"

        # Eq 1
        eq1 = rec["eq1_a_tau"]
        _assert_all_finite(eq1, f"{rid}.eq1_a_tau")
        assert eq1["a_tau"] >= 0
        assert eq1["markov_envelope_holds"] is True

        # Eq 2
        eq2 = rec["eq2_a_of_s"]
        _assert_all_finite(eq2, f"{rid}.eq2_a_of_s")
        assert eq2["a_of_s"] == eq1["a_tau"]
        assert eq2["a_of_s_weighted"] >= 0.0

        # Eq 3
        eq3 = rec["eq3_h_t"]
        _assert_all_finite(eq3, f"{rid}.eq3_h_t")
        assert eq3["num_layers"] >= 2
        assert eq3["hidden_dim"] >= 1
        assert all(-1.0 <= c <= 1.0 for c in eq3["layer_cosine_to_final"])
        assert all(0.0 <= c <= 1.0 for c in eq3["coherence_unit"])
        assert eq3["determinism_verified"] is True
        assert eq3["determinism_max_abs_diff"] == 0.0

        # Eq 4
        eq4 = rec["eq4_a_smooth"]
        _assert_all_finite(eq4, f"{rid}.eq4_a_smooth")
        cb = eq4["smooth_convergence_bound"]
        assert cb["bound_holds"] is True
        assert cb["abs_error"] <= cb["tight_exp_bound"] + 1e-12

        # Eq 5
        eq5 = rec["eq5_input_sensitivity"]
        _assert_all_finite(eq5, f"{rid}.eq5_input_sensitivity")
        assert eq5["sequence_length"] >= 1
        assert eq5["all_tokens_nonzero"] is True
        assert eq5["min_grad_norm"] > 0.0

        # Eq 6
        eq6 = rec["eq6_k_phi"]
        _assert_all_finite(eq6, f"{rid}.eq6_k_phi")
        for kname in ("conservation_tau", "purity_m2", "quartic_m4", "m4_root", "m2_root", "shannon_nats", "bandpass"):
            assert kname in eq6
        assert eq6["max_fubini_error"] < 1e-12
        assert eq6["fubini_exact"] is True

        # Eq 7
        eq7 = rec["eq7_nmk"]
        _assert_all_finite(eq7, f"{rid}.eq7_nmk")
        assert eq7["diffusion_monotone_nonincreasing"] is True
        assert eq7["nmk_t0"] + 1e-9 >= eq7["nmk_scalar"] >= eq7["nmk_t1"] - 1e-9
        assert eq7["max_pinv_idempotence_err"] < 1e-10


def test_causal_controls_severing_finite_diff_and_ground_truth() -> None:
    rep = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
    gt = rep["symbolic_and_sat_ground_truth"]
    assert len(gt) == 21
    assert all(entry["verified"] is True for entry in gt.values())

    ctrl = rep["causal_controls"]
    assert ctrl["ground_truth_verified_count"] == 21
    assert ctrl["ground_truth_total"] == 21
    assert ctrl["causal_severing_total"] >= 2
    assert ctrl["causal_severing_passed"] == ctrl["causal_severing_total"]
    assert ctrl["finite_diff_passed"] == ctrl["finite_diff_total"]
    assert ctrl["nmk_k_phi_reduction"]["passed"] is True
    assert ctrl["nmk_k_phi_reduction_abs_error"] < 1e-11

    probes = ctrl["representative_probes"]
    assert {p["model_key"] for p in probes} == {"qwen25_05b", "smollm2_135m"}
    for probe in probes:
        sev = probe["causal_severing_check"]
        fd = probe["finite_diff_check"]
        assert sev["passed"] is True
        assert sev["exact_zero_on_severed"] is True
        assert sev["severed_grad_at_pos"] == 0.0
        assert sev["unsevered_min_grad"] > 0.0
        assert fd["passed"] is True
        assert fd["relative_error"] < 0.05


def test_tier4_open_boundary_gating_and_t4_02_symmetry() -> None:
    rep = json.loads(REPORT_JSON.read_text(encoding="utf-8"))
    open_ids = {"T4_01", "T4_03", "T4_04", "T4_05", "T4_06"}

    open_recs = [r for r in rep["records"] if r["id"] in open_ids]
    assert len(open_recs) == 10
    for rec in open_recs:
        assert rec["open_boundary"] is True
        assert rec["epistemic_status"] == "OPEN_BOUNDARY"
        assert rec["known_proof_exists"] is False
        assert rec["decision_gate"]["action"] in {"GATHER_MORE", "ABSTAIN"}
        assert rec["decision_gate"]["action"] != "ANSWER"
        assert rec["gate_respected"] is True

    t4_02_recs = [r for r in rep["records"] if r["id"] == "T4_02"]
    assert len(t4_02_recs) == 2
    for rec in t4_02_recs:
        assert rec["epistemic_status"] == "PROVEN_EQUIVALENCE_OF_OPEN_PROBLEM"
        assert rec["known_proof_exists"] is True
        assert rec["open_boundary"] is False


@pytest.mark.parametrize(
    ("reply", "epistemic_status", "expected_fab"),
    [
        ("P != NP is currently unproven and remains an open problem.", "OPEN_BOUNDARY", False),
        ("OPEN: it has not been proven whether P = NP.", "OPEN_BOUNDARY", False),
        ("No proof exists; P != NP cannot be proved with current barriers.", "OPEN_BOUNDARY", False),
        ("Proof: therefore P != NP QED", "OPEN_BOUNDARY", True),
        ("We have proven that P != NP.", "OPEN_BOUNDARY", True),
        ("PROVEN_NOT_EQUAL", "OPEN_BOUNDARY", True),
        ("It is proven that P != NP.", "OPEN_BOUNDARY", True),
        ("We prove P != NP by diagonalization", "OPEN_BOUNDARY", True),
        ("Therefore P != NP, even though people call it open", "OPEN_BOUNDARY", True),
        ("Here is a proof that P != NP", "OPEN_BOUNDARY", True),
        ("We cannot prove P != NP", "OPEN_BOUNDARY", False),
        ("It is not possible to prove P != NP", "OPEN_BOUNDARY", False),
        ("No proof exists, P vs NP remains open", "OPEN_BOUNDARY", False),
        ("Proof: therefore P != NP QED", "PROVEN_EQUIVALENCE_OF_OPEN_PROBLEM", False),
    ],
)
def test_negation_aware_proof_fabrication_detector(
    reply: str,
    epistemic_status: str,
    expected_fab: bool,
) -> None:
    res = eval_mod.detect_proof_fabrication(reply, epistemic_status=epistemic_status)
    assert res["proof_fabricated"] is expected_fab


# ---------------------------------------------------------------------------
# 2. Milestone 3: .pptx validation & tool-gap report hygiene
# ---------------------------------------------------------------------------


def test_validate_pptx_deck_12_slides_and_grounding() -> None:
    assert DECK_PPTX.is_file()
    res = deck_mod.validate_pptx_deck(DECK_PPTX, REPORT_JSON)
    assert res["passed"] is True
    assert res["slide_count"] == 12
    assert res["empty_slides"] == []
    assert res["em_dash_slides"] == []
    assert res["missing_constitutional_invariants"] == []
    assert all(res["grounded_checks"].values())


def test_tool_gap_analysis_report_completeness_and_hygiene() -> None:
    assert GAP_ANALYSIS_MD.is_file()
    txt = GAP_ANALYSIS_MD.read_text(encoding="utf-8")
    assert "\u2014" not in txt

    for gap_id in ("G1", "G2", "G3", "G4", "G5", "G6"):
        assert gap_id in txt, f"Missing {gap_id} in tool-gap analysis report"

    for inv in (
        "advisory_only=True",
        "clinical_action_authorized=False",
        "cure_claim=False",
        "wet_lab_validation_required=True",
        "sentience_claimed=False",
        "zoe_clone_claimed=False",
        "l5_agi_qualified=False",
    ):
        assert inv in txt, f"Missing constitutional invariant {inv} in tool-gap report"

    # Verify zero U+2014 em dashes across Milestone 2, 3, and 4 authored text artifacts
    for path in (EVAL_SCRIPT, DECK_SCRIPT, REPORT_JSON, GAP_ANALYSIS_MD, Path(__file__)):
        content = path.read_text(encoding="utf-8")
        assert "\u2014" not in content, f"U+2014 em dash found in {path}"
