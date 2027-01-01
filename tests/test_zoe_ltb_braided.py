"""Verification tests for Zoe Cycle 26: Layered + Threaded + Braided (LTB) 16.78T->100.66T Engine."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from desktop import zoe_desktop  # noqa: E402
from proofs.verify_zoe_ltb_braided_theorems import run_all as run_ltb_theorems  # noqa: E402
from zoe_cli.ltb_braided import (  # noqa: E402
    build_ltb_status,
    run_ltb_engine,
    verify_ltb_isa_parity,
)


def test_sympy_theorems_b41_to_b44_all_proved() -> None:
    payload = run_ltb_theorems()
    assert payload["all_proved"] is True
    assert payload["architecture_name"] == "Trillion Helix Performance Braiding"
    assert payload["passed"] == 4
    assert payload["total"] == 4
    b41, b42, b43, b44 = payload["theorems"]
    assert b41["braid_involution_verified"] is True
    assert b41["commutation_collapse_trap_proved"] is True
    assert b41["monarch_witness_kronecker_rank"] == 2
    assert b42["gain_at_d4096"] == 64
    assert b42["arbitrary_4x4_t2_symbolic_residual"] == 0
    assert b42["shannon_conserved"] is True
    assert b43["layer1_virtual_params"] == 16_777_216_000_000
    assert b43["stack6_virtual_params"] == 100_663_296_000_000
    assert b43["l2_resident_under_5mib"] is True
    assert b44["l0_base_djs_drift"] == 0


def test_c99_ltb_16t_f19_closure_64mib_oracle_and_aags() -> None:
    rep = run_ltb_engine(layers=1, e_stage=100, sweep=256, threads=4)
    assert rep["ok"] is True
    assert rep["architecture_name"] == "Trillion Helix Performance Braiding"
    assert rep["stack"]["virtual_params_total"] == 16_777_216_000_000
    f19 = rep["f19_braiding_closure"]
    assert f19["passed"] is True
    assert f19["cross_block_broken_ok"] is True
    assert f19["braided_t1_cross_resid"] < 1e-10
    assert f19["universal_t8_exact_ok"] is True
    assert f19["braided_iso_resid_ladder"]["T8_universal"] < 1e-10
    assert f19["braided_powerlaw_resid_ladder"]["T4"] < 0.01
    ora = rep["dense_oracle_64mib"]
    assert ora["passed"] is True
    assert ora["max_abs_err"] < 1e-4
    aags = rep["aags_loop"]
    assert aags["passed"] is True
    assert aags["monotone_descent_ok"] is True
    assert aags["poison_blocked_ok"] is True
    assert aags["l0_zero_drift_ok"] is True
    assert aags["crc32c_tamper_rejected"] is True
    assert aags["contraction_ratio_x"] > 10_000.0
    assert rep["constitutional"]["advisory_only"] is True
    assert rep["constitutional"]["clinical_action_authorized"] is False


def test_ltb_avx512_vs_iso_c99_scalar_bit_exact_crc32c_parity() -> None:
    par = verify_ltb_isa_parity(sweep=256, threads=4)
    assert par["ok"] is True
    assert par["crc_bit_exact"] is True
    assert par["digest_avx"] == par["digest_scalar"]


def test_cli_braided_and_check() -> None:
    for subcmd in ("braided", "helix"):
        proc = subprocess.run(
            [sys.executable, "-m", "zoe_cli.cli", subcmd, "--layers", "1", "--e-stage", "8", "--sweep", "64", "--skip-oracle", "--json"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        data = json.loads(proc.stdout)
        assert data["ok"] is True
        assert data["architecture_name"] == "Trillion Helix Performance Braiding"
        assert data["f19_braiding_closure"]["universal_t8_exact_ok"] is True

    chk = subprocess.run(
        [sys.executable, "-m", "zoe_cli.cli", "check", "--json"],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert chk.returncode == 0, chk.stderr
    cdata = json.loads(chk.stdout)
    assert cdata["ltb_braided_engine_ready"] is True


def test_desktop_8770_ltb_handlers() -> None:
    code, st = zoe_desktop.handle_zoe_ltb_status(repo_root=REPO_ROOT)
    assert code == 200
    assert st["ok"] is True
    assert st["avx512_binary_ready"] is True
    assert st["safety_invariants"]["advisory_only"] is True
    assert st["safety_invariants"]["clinical_action_authorized"] is False

    code2, run_res = zoe_desktop.handle_zoe_ltb_run(
        {"layers": 1, "e_stage": 8, "sweep": 64, "threads": 2, "skip_oracle": True},
        repo_root=REPO_ROOT,
    )
    assert code2 == 200
    assert run_res["ok"] is True
    assert run_res["f19_braiding_closure"]["universal_t8_exact_ok"] is True

    code3, par_res = zoe_desktop.handle_zoe_ltb_run(
        {"parity": True, "sweep": 128, "threads": 2},
        repo_root=REPO_ROOT,
    )
    assert code3 == 200
    assert par_res["ok"] is True
    assert par_res["crc_bit_exact"] is True
    assert build_ltb_status()["last_sealed_receipt"] is not None
