"""Verification tests for Zoe Cycle 25: 1B -> 1T -> 10T Compositional Kronecker-CSK4 Engine & AAGS."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop import zoe_desktop  # noqa: E402
from proofs.verify_zoe_10t_theorems import run_all as run_10t_theorems  # noqa: E402
from zoe_cli.ten_trillion import (  # noqa: E402
    build_scale10t_status,
    run_10t_engine,
    verify_isa_parity,
)


def test_sympy_theorems_b37_to_b40_all_proved() -> None:
    payload = run_10t_theorems()
    assert payload["all_proved"] is True
    assert payload["passed"] == 4
    assert payload["total"] == 4
    b37 = payload["theorems"][0]
    assert b37["rungs"]["rung1_1B"]["p_virtual"] == 10**9
    assert b37["rungs"]["rung2_1T"]["p_virtual"] == 10**12
    assert b37["rungs"]["rung3_10T"]["p_virtual"] == 10**13
    assert b37["l2_resident_under_5mib"] is True
    b38 = payload["theorems"][1]
    assert b38["max_symbolic_residual"] == 0
    b39 = payload["theorems"][2]
    assert b39["counterexample_id"] == "F19"
    assert b39["van_loan_pitsianis_isometry_residual"] == 0
    assert b39["rung3_full_kronecker_matrix_rank"] == 2500
    b40 = payload["theorems"][3]
    assert b40["l0_base_djs_drift"] == 0


def test_c99_10t_ladder_dense_oracle_aags_and_f19() -> None:
    rep = run_10t_engine(rung="ladder", sweep=512, threads=4)
    assert rep["ok"] is True
    assert len(rep["rungs"]) == 3
    vparams = [r["virtual_params"] for r in rep["rungs"]]
    assert vparams == [10**9, 10**12, 10**13]
    for r in rep["rungs"]:
        assert r["status"] == "PASS"
        assert r["router"]["exact_target_hit"] is True
        assert r["router"]["flat_noise_abstain"] is True
        assert r["dense_oracle"]["passed"] is True
        assert r["dense_oracle"]["max_abs_err"] < 1e-4
        assert r["aags_loop"]["passed"] is True
        assert r["aags_loop"]["monotone_descent_ok"] is True
        assert r["aags_loop"]["poison_blocked_ok"] is True
        assert r["aags_loop"]["l0_zero_drift_ok"] is True
        assert r["aags_loop"]["crc32c_tamper_rejected"] is True
        assert r["aags_loop"]["contraction_ratio_x"] > 1000.0
    assert rep["counterexample_f19"]["confirmed"] is True
    assert rep["counterexample_f19"]["isotropic_residual_sq_frac"] > 0.94
    assert rep["counterexample_f19"]["structured_residual_sq_frac"] < 1e-5
    assert rep["constitutional"]["advisory_only"] is True
    assert rep["constitutional"]["clinical_action_authorized"] is False


def test_avx512_vs_iso_c99_scalar_bit_exact_crc32c_parity() -> None:
    par = verify_isa_parity(sweep=512, threads=4)
    assert par["ok"] is True
    assert par["crc_bit_exact"] is True
    assert par["digest_avx"] == par["digest_scalar"]


def test_cli_scale10t_and_check() -> None:
    proc = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "scale10t", "--rung", "1B", "--sweep", "256", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["ok"] is True
    assert data["rungs"][0]["virtual_params"] == 10**9

    chk = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "check", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert chk.returncode == 0, chk.stderr
    cdata = json.loads(chk.stdout)
    assert cdata["scale10t_engine_ready"] is True


def test_desktop_8770_scale10t_handlers() -> None:
    code, st = zoe_desktop.handle_zoe_scale10t_status(repo_root=REPO_ROOT)
    assert code == 200
    assert st["ok"] is True
    assert st["avx512_binary_ready"] is True
    assert st["safety_invariants"]["advisory_only"] is True
    assert st["safety_invariants"]["clinical_action_authorized"] is False

    code2, run_res = zoe_desktop.handle_zoe_scale10t_run(
        {"rung": "1B", "sweep": 128, "threads": 2}, repo_root=REPO_ROOT
    )
    assert code2 == 200
    assert run_res["ok"] is True
    assert run_res["rungs"][0]["virtual_params"] == 10**9

    code3, par_res = zoe_desktop.handle_zoe_scale10t_run(
        {"parity": True, "sweep": 256, "threads": 2}, repo_root=REPO_ROOT
    )
    assert code3 == 200
    assert par_res["ok"] is True
    assert par_res["crc_bit_exact"] is True
    assert build_scale10t_status()["last_sealed_receipt"] is not None
