"""Tests for the root installable `zoe` CLI and pure-stdlib white-box gate."""

from __future__ import annotations

import json
from pathlib import Path
import pytest

from zoe_cli import CONSTITUTIONAL_INVARIANTS, __version__
from zoe_cli.cli import main
from zoe_cli.gate import (
    accessible_volume,
    bicameral_stagnation_gate,
    build_preset,
    evaluate_whitebox_gate,
    get_default_calibrator,
    quartic_sharpness,
    solve_cluster_bandpass_kkt,
    theorem4_clone_amplification,
    theorem15_consensus,
    topk_bounds,
)
from zoe_cli.protocol_gate import run_protocol_verification_demo, verify_cipher_term
from zoe_cli.sisters import SISTERS, route_task
from zoe_cli.spine import run_spine_demo


def test_tail100k_beats_shannon_collapse():
    probs, _ = build_preset("tail100k")
    res = evaluate_whitebox_gate(probs)
    assert res["verdict"] == "COMMIT_LOCAL"
    assert res["a_tau"] == 1
    assert abs(res["phi4"] - 0.85) < 1e-4
    # Shannon entropy inflates > 3 bits from 100k tail dust while Phi_4 and A_0.16 stay sharp.
    assert res["shannon_bits"] > 3.0
    assert res["invariants"] == CONSTITUTIONAL_INVARIANTS


def test_tie3_and_flat_trigger_deliberate_or_abstain():
    tie_res = evaluate_whitebox_gate(build_preset("tie3")[0])
    assert tie_res["verdict"] == "DELIBERATE"
    assert tie_res["a_tau"] == 3

    flat_res = evaluate_whitebox_gate(build_preset("flat")[0])
    assert flat_res["verdict"] == "ABSTAIN_ESCALATE"
    assert flat_res["a_tau"] == 0


def test_topk_pigeonhole_exactness_at_k16():
    # 16 observed tokens summing to 0.90, min observed = 0.01 <= tau=0.16 -> exact A_0.16!
    top16 = [0.75] + [0.01] * 15
    bounds = topk_bounds(top16, tau=0.16)
    assert bounds["exact_at_tau"] is True
    assert bounds["a_tau_min"] == 1
    assert bounds["a_tau_max"] == 1
    assert bounds["phi4_min"] >= 0.749


def test_theorem15_consensus_triggers_deliberate_on_disagreement():
    agree = theorem15_consensus([[0.85, 0.10, 0.05], [0.84, 0.11, 0.05]])
    disagree = theorem15_consensus([[0.90, 0.05, 0.05], [0.05, 0.90, 0.05]])
    assert agree["d_k_normalized"] < 0.02
    assert disagree["d_k_normalized"] > 0.50

    res = evaluate_whitebox_gate([0.90, 0.05, 0.05], peer_probs=[0.05, 0.90, 0.05])
    assert res["verdict"] == "DELIBERATE"


def test_cli_json_commands(capsys):
    assert main(["gate", "--preset", "tail100k", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "COMMIT_LOCAL"
    assert payload["a_tau"] == 1

    assert main(["sisters", "verify", "binary", "security", "--json"]) == 0
    routed = json.loads(capsys.readouterr().out)
    assert routed["cloud_tokens_used"] == 0
    assert routed["council"]["lead"]["name"] == "mono"
    assert len(SISTERS) == 9

    assert main(["check", "--json"]) == 0
    chk = json.loads(capsys.readouterr().out)
    assert chk["version"] == __version__
    assert chk["whitebox_gate_selftest"] == "PASS"
    assert chk["desktop_app_available"] is True


def test_zero_em_dash_and_clean_packaging_files():
    assert __version__ == "1.1.0"
    repo_root = Path(__file__).resolve().parents[1]
    for rel in (
        "pyproject.toml",
        "install.sh",
        "zoe_cli/__init__.py",
        "zoe_cli/gate.py",
        "zoe_cli/protocol_gate.py",
        "zoe_cli/spine.py",
        "zoe_cli/sisters.py",
        "zoe_cli/cli.py",
        "zoe_cli/data/metacog_calibration.v1.json",
    ):
        text = (repo_root / rel).read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found U+2014 in {rel}"
        assert "/home/cowboy" not in text, f"Found personal path in {rel}"
    assert accessible_volume([0.5, 0.3, 0.2], tau=0.25) == 2
    assert round(quartic_sharpness([1.0]), 6) == 1.0
    assert route_task("design svg gem layout")["council"]["lead"]["name"] == "gemma"


def test_v110_math_fixes_calibration_and_new_subcommands(capsys, tmp_path: Path):
    # 1. Negative numbers rejected clearly in gate
    with pytest.raises(ValueError, match="Probabilities must be non-negative"):
        evaluate_whitebox_gate([-0.2, 1.2])

    # 2. K/(K-1) scaling in theorem15_consensus gives 1.0 for 3 orthogonal models
    orth3 = theorem15_consensus([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]])
    assert abs(orth3["d_k_normalized"] - 1.0) < 1e-6

    # 3. top_k_only requires a_tau_min == 1 and a_tau_max == 1 for COMMIT_LOCAL, and normalizes sum > 1.0
    ambig_tail = evaluate_whitebox_gate([0.55, 0.17], tau=0.16, top_k_only=True, vocab_size=100)
    assert ambig_tail["topk_bounds"]["a_tau_min"] == 2 or ambig_tail["verdict"] == "DELIBERATE"
    tail_uncertainty = evaluate_whitebox_gate([0.62, 0.18], tau=0.16, top_k_only=True, vocab_size=100)
    assert tail_uncertainty["verdict"] == "DELIBERATE"
    over_one = evaluate_whitebox_gate([1.70, 0.10, 0.10, 0.10], tau=0.16, top_k_only=True, vocab_size=4)
    assert over_one["p_max"] <= 1.0
    assert over_one["verdict"] == "COMMIT_LOCAL"
    assert over_one["calibrated_confidence"] >= 0.5
    assert get_default_calibrator().schema == "zoe-metacog-calibration/v1"

    # 4. Paper #40 equations & `zoe bandpass --json`
    cb = solve_cluster_bandpass_kkt(
        [4.0, 4.0, 4.0, 4.0, 3.2, 3.1, 3.0, 2.9],
        cluster_ids=["A", "A", "A", "A", "B", "C", "D", "E"],
        alpha=1.75,
        tau_min=0.02,
        tau_max=0.25,
    )
    assert cb["tail_leak"] == 0.0
    assert cb["vendi_score"] >= 1.0 / 0.25 - 1e-6
    assert sum(cb["token_probs"][:4]) <= 0.25 + 1e-5

    t4 = theorem4_clone_amplification(0.60, n_clones=3, distinct_families=1)
    expected_delta = 0.60 * 0.40 * 0.20
    assert abs(t4["majority_minus_base"] - expected_delta) < 1e-6
    assert t4["homogeneous_clone_warning"] is True

    stag = bicameral_stagnation_gate([3, 3, 3], 0.005, eps_bits=0.02)
    assert stag["halt"] is True

    assert main(["bandpass", "--json"]) == 0
    bp_out = json.loads(capsys.readouterr().out)
    assert bp_out["cluster_bandpass_kkt"]["tail_leak"] == 0.0

    # 5. Paper #41 `zoe verify-protocol`
    assert run_protocol_verification_demo()["all_checks_passed"] is True
    c_chk = verify_cipher_term("{Nb}Kab", {"Kab": "SessionKey", "Nb": "Nonce"})
    assert c_chk["strict_peng_eq18_accepts"] is False
    assert c_chk["repaired_galois_kinded_accepts"] is True

    assert main(["verify-protocol", "--demo", "--json"]) == 0
    vp_demo = json.loads(capsys.readouterr().out)
    assert vp_demo["all_checks_passed"] is True

    assert main(["verify-protocol", "--cipher", "{Nb}Kab", "--key-types", "Kab:SessionKey,Nb:Nonce", "--json"]) == 0
    vp_cipher = json.loads(capsys.readouterr().out)
    assert vp_cipher["repaired_galois_kinded_accepts"] is True

    # 6. 8-Book Inverse Spine `zoe spine`
    assert run_spine_demo()["all_checks_passed"] is True
    assert main(["spine", "--demo", "--json"]) == 0
    sp_demo = json.loads(capsys.readouterr().out)
    assert sp_demo["all_checks_passed"] is True

    cfg_file = tmp_path / "sample_cfg.json"
    cfg_file.write_text(
        json.dumps({"nodes": ["e", "m", "x"], "edges": [["e", "m"], ["m", "x"]], "disasm": "add rax, 8\nshl rax, 1"}),
        encoding="utf-8",
    )
    assert main(["spine", "--cfg-json", str(cfg_file), "--json"]) == 0
    sp_cfg = json.loads(capsys.readouterr().out)
    assert sp_cfg["leighton_semiring_fold"]["step_count"] == 2
