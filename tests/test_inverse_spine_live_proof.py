"""Unit & seal-verification tests for tools/run_inverse_spine_live_proof.py."""
from __future__ import annotations

from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.run_inverse_spine_live_proof import (  # noqa: E402
    DEFAULT_EVIDENCE_DIR,
    main as proof_main,
    run_proof_suite,
    verify_sealed_evidence,
    write_sealed_evidence,
)


def test_offline_proof_suite_passes_all_deterministic_assertions() -> None:
    report = run_proof_suite(live=False)
    assert report["contract"] == "zoe-inverse-spine-live-proof/v1"
    assert report["all_deterministic_assertions_passed"] is True
    assert report["constitutional"]["advisory_only"] is True
    assert report["constitutional"]["clinical_action_authorized"] is False
    assert report["constitutional"]["cure_claim"] is False
    assert report["constitutional"]["sentience_claimed"] is False

    p1 = report["proof_1_straight_line_mrk"]
    assert p1["leighton_mrk_fold"]["exact_match"] is True
    assert p1["leighton_mrk_fold"]["value"] == "43460687281220041731982"
    assert p1["leighton_mrk_fold"]["tokens_used"] == 0

    p2 = report["proof_2_firmware_cfg_compression"]
    assert p2["estimated_token_reduction_pct"] > 50.0
    assert p2["book3_leighton"]["retiming_min_slowdown_k"] is not None

    p3 = report["proof_3_cross_family_and_fault_injection"]
    assert p3["cosnard_mattern_normal"]["consistent_cut_valid"] is True
    assert p3["fault_injection_a_causal_cut"]["attack_caught"] is True
    assert p3["fault_injection_b_erasure_recovery"]["byte_exact_recovery"] is True

    p4 = report["proof_4_hromkovic_cut_asymmetry"]
    assert p4["recommend_interactive_2round"] is True
    assert p4["bits_saved_by_interactive"] >= 1

    p5 = report["proof_5_zuse_complexity_and_scale"]
    assert p5["piwo_tie_disambiguated"] is True
    assert p5["paper27_a_tau_ratio_extensive"] is True
    assert p5["paper27_gist_ordinal_mean_barred"] is True
    assert p5["bache_9_axioms_vinap_pd"] is True

    p6 = report["proof_6_crc_ch18_sparse_support_and_pip"]
    assert p6["ambiguous_16tok_basis_crash"]["verified"] is True
    assert p6["alg8_fool_6step_dfa"]["verified"] is True
    assert p6["thm18_22_srinivasan_pip_12x3"]["feasible_original_A"] is True

    p7 = report["proof_7_crc_ch34_membrane_and_otis"]
    assert p7["ch3_hostile_infinite_import_caught"] is True
    assert p7["ch3_milano_2_pow_1000"]["exact_match"] is True
    assert p7["ch3_active_membranes_2_pow_8"]["exact_2n_bijection"] is True
    assert p7["ch4_thm4_1_256proc_2otis"]["verified_exact"] is True
    assert p7["ch4_thm4_4_16x16_transpose"]["exact_match"] is True


def test_write_and_verify_sealed_evidence_roundtrip(tmp_path: Path) -> None:
    report = run_proof_suite(live=False)
    hashes = write_sealed_evidence(report, tmp_path)
    assert "LIVE_PROOF_REPORT.json" in hashes
    assert "LIVE_PROOF_REPORT.md" in hashes
    ok, msgs = verify_sealed_evidence(tmp_path)
    assert ok is True, msgs
    assert proof_main(["--verify", "--out-dir", str(tmp_path)]) == 0

    # Tampering must be caught by SHA-384 verification
    (tmp_path / "LIVE_PROOF_REPORT.md").write_text("tampered\n", encoding="utf-8")
    ok_bad, _ = verify_sealed_evidence(tmp_path)
    assert ok_bad is False


def test_archived_live_evidence_seal_and_hygiene() -> None:
    if not (DEFAULT_EVIDENCE_DIR / "SHA384SUMS.proof").is_file():
        return
    ok, msgs = verify_sealed_evidence(DEFAULT_EVIDENCE_DIR)
    assert ok is True, msgs
    for name in ("LIVE_PROOF_REPORT.json", "LIVE_PROOF_REPORT.md"):
        text = (DEFAULT_EVIDENCE_DIR / name).read_text(encoding="utf-8")
        assert "\u2014" not in text
