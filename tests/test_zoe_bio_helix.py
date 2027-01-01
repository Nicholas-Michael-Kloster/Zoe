"""Verification tests for Zoe Cycle 27: Bio-Helix 1-Trillion-Expert Single-Layer Braiding."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop import zoe_desktop  # noqa: E402
from proofs.verify_zoe_bio_helix_theorems import run_all as run_bh_theorems  # noqa: E402
from zoe_cli.bio_helix import (  # noqa: E402
    build_bio_helix_status,
    run_bio_helix_engine,
    verify_bio_helix_isa_parity,
)


def test_sympy_theorems_b45_to_b48_all_proved() -> None:
    payload = run_bh_theorems()
    assert payload["all_proved"] is True
    assert payload["passed"] == 4
    assert payload["total"] == 4
    b45, b46, b47, b48 = payload["theorems"]
    assert b45["experts_in_one_layer"] == 10**12
    assert b45["flop_and_bw_cut_exact_x"] == 128
    assert b45["homeostatic_4stage_var_at_unit_rownorm"] == 1
    assert b46["sgn_pi8"] == 1
    assert b46["symbolic_4stage_zero_materialization_residual"] == 0
    assert b47["lateral_inhibition_clone_suppression_proved"] is True
    assert b48["counterexample_id"] == "F20"
    assert b48["l0_germline_djs_drift"] == 0


def test_c99_bio_helix_1t_single_layer_helpers_canalization_and_f20() -> None:
    rep = run_bio_helix_engine(e_stage=1000, sweep=512, threads=4)
    assert rep["ok"] is True
    assert rep["single_layer"]["experts_in_one_layer"] == 10**12
    assert rep["single_layer"]["flop_cut_exact_x"] == 128
    ora = rep["dense_oracle_64mib"]
    assert ora["passed"] is True
    assert ora["max_abs_err"] < 1e-4
    assert 0.5 < ora["homeostasis_out_over_in_norm"] < 2.0
    co = rep["cooperative_helpers"]
    assert co["passed"] is True
    assert co["clone_suppressed_ok"] is True
    assert co["poison_blocked_ok"] is True
    assert co["l0_germline_zero_drift_ok"] is True
    assert co["crc32c_tamper_rejected"] is True
    assert co["contraction_ratio_x"] > 10_000.0
    f20 = rep["canalization_and_f20"]
    assert f20["passed"] is True
    assert f20["canalization_ok"] is True
    assert f20["knockout_resilient_ok"] is True
    assert f20["f20_correlated_collapse_confirmed"] is True
    assert f20["f20_hill_chatter_confirmed"] is True
    assert rep["constitutional"]["advisory_only"] is True
    assert rep["constitutional"]["clinical_action_authorized"] is False


def test_bio_helix_avx512_vs_iso_c99_scalar_bit_exact_crc32c_parity() -> None:
    par = verify_bio_helix_isa_parity(sweep=256, threads=4)
    assert par["ok"] is True
    assert par["crc_bit_exact"] is True
    assert par["digest_avx"] == par["digest_scalar"]


def test_cli_bio_helix_and_check() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "bio-helix", "--e-stage", "8", "--sweep", "64", "--skip-oracle", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["canalization_and_f20"]["f20_correlated_collapse_confirmed"] is True

    chk = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "check", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert chk.returncode == 0, chk.stderr
    cdata = json.loads(chk.stdout)
    assert cdata["bio_helix_1t_layer_ready"] is True


def test_desktop_8770_bio_helix_handlers() -> None:
    code, st = zoe_desktop.handle_zoe_bio_helix_status(repo_root=REPO_ROOT)
    assert code == 200
    assert st["ok"] is True
    assert st["avx512_binary_ready"] is True
    assert st["single_layer_spec"]["experts_in_one_layer"] == 10**12
    assert st["safety_invariants"]["advisory_only"] is True
    assert st["safety_invariants"]["clinical_action_authorized"] is False

    code2, run_res = zoe_desktop.handle_zoe_bio_helix_run(
        {"e_stage": 8, "sweep": 64, "threads": 2, "skip_oracle": True},
        repo_root=REPO_ROOT,
    )
    assert code2 == 200
    assert run_res["ok"] is True
    assert run_res["cooperative_helpers"]["clone_suppressed_ok"] is True

    code3, par_res = zoe_desktop.handle_zoe_bio_helix_run(
        {"parity": True, "sweep": 128, "threads": 2},
        repo_root=REPO_ROOT,
    )
    assert code3 == 200
    assert par_res["ok"] is True
    assert par_res["crc_bit_exact"] is True
    assert build_bio_helix_status()["last_sealed_receipt"] is not None
