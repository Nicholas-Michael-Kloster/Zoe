"""Tests for the root installable `zoe` CLI and pure-stdlib white-box gate."""

from __future__ import annotations

import json
from pathlib import Path

from zoe_cli import CONSTITUTIONAL_INVARIANTS, __version__
from zoe_cli.cli import main
from zoe_cli.gate import (
    accessible_volume,
    build_preset,
    evaluate_whitebox_gate,
    quartic_sharpness,
    theorem15_consensus,
    topk_bounds,
)
from zoe_cli.sisters import SISTERS, route_task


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
    repo_root = Path(__file__).resolve().parents[1]
    for rel in (
        "pyproject.toml",
        "install.sh",
        "zoe_cli/__init__.py",
        "zoe_cli/gate.py",
        "zoe_cli/sisters.py",
        "zoe_cli/cli.py",
    ):
        text = (repo_root / rel).read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found U+2014 in {rel}"
        assert "/home/cowboy" not in text, f"Found personal path in {rel}"
    assert accessible_volume([0.5, 0.3, 0.2], tau=0.25) == 2
    assert round(quartic_sharpness([1.0]), 6) == 1.0
    assert route_task("design svg gem layout")["council"]["lead"]["name"] == "gemma"
