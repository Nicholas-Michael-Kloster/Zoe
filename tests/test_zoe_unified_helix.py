"""Unified verification tests for Trillion Helix Performance Braiding x Bio-Helix (Cycles 25-27)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop import zoe_desktop  # noqa: E402
from proofs.verify_zoe_helix_suite_b37_b48 import run_all as run_b37_b48  # noqa: E402
from zoe_cli.unified_helix import (  # noqa: E402
    build_unified_helix_status,
    evaluate_bio_helix_cooperation,
    run_unified_helix_verification,
)


def test_unified_sympy_suite_b37_to_b48_all_12_proved() -> None:
    payload = run_b37_b48()
    assert payload["all_proved"] is True
    assert payload["passed"] == 12
    assert payload["total"] == 12
    assert payload["counterexamples_proved"] == ["F19", "F20"]
    assert len(payload["receipt_sha384"]) == 96


def test_unified_helix_verification_and_cooperation_gate() -> None:
    st = build_unified_helix_status()
    assert st["ok"] is True
    assert st["all_engines_ready"] is True
    assert st["highlights"]["bio_helix_single_layer_experts"] == 10**12
    assert st["highlights"]["thpb_6layer_virtual_params"] == 100_663_296_000_000

    # Diverse helpers -> COOPERATIVE_QUATERNARY_RECRUIT, 0.25 canalization
    g_div = evaluate_bio_helix_cooperation(stimulus=12.0, theta=2.0, peer_cosines=[0.0, 0.0, 0.0], error_corr_rho=0.0, loop_gain=0.50)
    assert g_div["regime"] == "COOPERATIVE_QUATERNARY_RECRUIT"
    assert abs(g_div["canalization_var_ratio"] - 0.25) < 1e-6
    assert g_div["f20_correlated_collapse_warning"] is False
    assert g_div["f20_hill_chatter_warning"] is False

    # Correlated clones + high gain -> F20 warning fires cleanly
    g_f20 = evaluate_bio_helix_cooperation(stimulus=12.0, theta=2.0, peer_cosines=[1.0, 1.0, 1.0], error_corr_rho=0.95, loop_gain=1.0)
    assert g_f20["regime"] == "F20_GUARD_DAMP_OR_DIVERSIFY"
    assert g_f20["f20_correlated_collapse_warning"] is True
    assert g_f20["f20_hill_chatter_warning"] is True
    assert g_f20["clone_suppression_ratio"] < 0.25

    rep = run_unified_helix_verification(fast=True, threads=4, include_parity=True)
    assert rep["ok"] is True
    assert rep["isa_parity"]["scale10t"]["crc_bit_exact"] is True
    assert rep["isa_parity"]["thpb"]["crc_bit_exact"] is True
    assert rep["isa_parity"]["bio_helix"]["crc_bit_exact"] is True


def test_unified_cli_desktop_and_zoe_mode_bio_helix() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "helix", "--unified", "--status", "--json"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["all_engines_ready"] is True

    code, st = zoe_desktop.handle_zoe_unified_helix_status(repo_root=REPO_ROOT)
    assert code == 200 and st["ok"] is True

    code2, coop = zoe_desktop.handle_zoe_unified_helix_run(
        {"cooperation_only": True, "stimulus": 10.0, "theta": 2.0, "error_corr_rho": 0.0},
        repo_root=REPO_ROOT,
    )
    assert code2 == 200 and coop["regime"] == "COOPERATIVE_QUATERNARY_RECRUIT"

    zm = subprocess.run(
        ["/home/cowboy/bin/zoe-mode", "bio-helix", "--stimulus", "12.0", "--rho", "0.0", "--json"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert zm.returncode == 0, zm.stderr
    zdata = json.loads(zm.stdout)
    assert zdata["cooperation"]["regime"] == "COOPERATIVE_QUATERNARY_RECRUIT"
