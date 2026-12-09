"""Cross-language mathematical, ABI, multi-arch FFI, shim, and drift-guard tests (G-01, G-06, G-07, G-09, G-14)."""

from __future__ import annotations

import importlib
import math
from pathlib import Path
import types

import pytest

from zoe_autonomy import kloster_calculus as kc
from zoe_autonomy import shims
from zoe_autonomy.shims.edge_ffi import EdgeFFIBridge, _default_lib_candidates


REPO_ROOT = Path(__file__).resolve().parents[3]


def test_g06_kkt_tau_max_one_peaked_residual_zero() -> None:
    res = kc.solve_bandpass_kkt([100.0, 0.0, 0.0], alpha=2.0, lam=1.0, tau_max=1.0)
    assert math.isclose(res["p_star"][0], 1.0, abs_tol=1e-12)
    assert res["p_star"][1] == 0.0 and res["p_star"][2] == 0.0
    assert res["kkt_residual"] < 1e-12

    p_t, _mu_t, kkt_t = kc.solve_bandpass_kkt_tuple([100.0, 0.0, 0.0], alpha=2.0, lam=1.0, tau_max=1.0)
    assert math.isclose(p_t[0], 1.0, abs_tol=1e-12)
    assert kkt_t < 1e-12


def test_g06_gam1_exact_and_reverse_torque_limits_python_and_c99() -> None:
    base_kwargs = dict(
        q_knee=0.9,
        q_ankle=0.9,
        q_hip=0.9,
        q_arm=0.9,
        success=1.0,
        duration_s=4.0,
        t_ref_s=5.0,
        comfort_fatigue_pain=0.8,
        mtc_m=0.03,
        torque_limit_nm=60.0,
    )
    py_eq = kc.gam1_safety_score(**base_kwargs, torque_nm=60.0)
    py_neg = kc.gam1_safety_score(**base_kwargs, torque_nm=-80.0)
    py_under = kc.gam1_safety_score(**base_kwargs, torque_nm=-59.9)
    assert math.isclose(py_eq["g_safety"], 0.80, abs_tol=1e-15)
    assert math.isclose(py_neg["g_safety"], 0.80, abs_tol=1e-15)
    assert math.isclose(py_under["g_safety"], 1.00, abs_tol=1e-15)

    bridge = EdgeFFIBridge()
    c_eq = bridge.gam1_safety_score(**base_kwargs, torque_nm=60.0)
    c_neg = bridge.gam1_safety_score(**base_kwargs, torque_nm=-80.0)
    assert math.isclose(c_eq["g_safety"], py_eq["g_safety"], abs_tol=1e-15)
    assert math.isclose(c_neg["g_safety"], py_neg["g_safety"], abs_tol=1e-15)
    assert math.isclose(c_neg["p_rehab"], py_neg["p_rehab"], abs_tol=1e-12)


def test_g01_edge_ffi_arch_suffixed_candidates_priority() -> None:
    arm_cands = _default_lib_candidates(prefer_backend="c99", machine="aarch64")
    names = [p.name for p in arm_cands[:4]]
    assert names[0] == "libzoe_edge.aarch64.so"
    assert names[1] == "libzoe_edge.so"

    rust_cands = _default_lib_candidates(prefer_backend="rust", machine="x86_64")
    assert rust_cands[0].name == "libzoe_edge_core.x86_64.so"
    assert rust_cands[1].name == "libzoe_edge_core.so"


def test_g07_rust_cdylib_full_12_symbol_c_abi_parity() -> None:
    rust_so = Path("/tmp/zoe_rust_ws/release/libzoe_edge_core.so")
    if not rust_so.is_file():
        rust_so = REPO_ROOT / "edge_core" / "rust" / "target" / "release" / "libzoe_edge_core.so"
    if not rust_so.is_file():
        pytest.skip("Rust cdylib not built in release target")

    r_bridge = EdgeFFIBridge(lib_path=rust_so)
    assert r_bridge.ffi_mode == "rust_ctypes"

    p = [0.42, 0.25, 0.14, 0.09, 0.06, 0.04]
    assert math.isclose(r_bridge.fsum([1.0, 1e16, 1.0, -1e16]), 2.0, abs_tol=1e-12)
    assert math.isclose(r_bridge.erf_f64(1.0), kc.cody_erf_f64(1.0), abs_tol=1e-13)
    assert r_bridge.accessible_volume(p, 0.05) == kc.accessible_volume(p, 0.05)
    assert math.isclose(r_bridge.m4_sharpness(p), kc.m4_lipschitz_norm(p), abs_tol=1e-14)
    assert r_bridge.int8_dot([10, -20, 30, -40], [2, 3, -4, -5]) == 40

    q_std = [2.5, 2.2, 1.4, 0.5, -1.0, -3.5]
    r_kkt = r_bridge.solve_bandpass_kkt(q_std, alpha=1.5, lam=0.8, tau_max=0.35)
    py_kkt = kc.solve_bandpass_kkt(q_std, alpha=1.5, lam=0.8, tau_max=0.35)
    assert max(abs(a - b) for a, b in zip(r_kkt["p_star"], py_kkt["p_star"])) < 1e-12
    assert r_kkt["kkt_residual"] < 1e-12

    r_peak = r_bridge.solve_bandpass_kkt([100.0, 0.0, 0.0], alpha=2.0, lam=1.0, tau_max=1.0)
    assert math.isclose(r_peak["p_star"][0], 1.0, abs_tol=1e-12)
    assert r_peak["kkt_residual"] < 1e-12

    r_gam = r_bridge.gam1_safety_score(
        q_knee=0.9,
        q_ankle=0.9,
        q_hip=0.9,
        q_arm=0.9,
        success=1.0,
        duration_s=4.0,
        t_ref_s=5.0,
        comfort_fatigue_pain=0.8,
        mtc_m=0.03,
        torque_nm=-80.0,
        torque_limit_nm=60.0,
    )
    assert math.isclose(r_gam["g_safety"], 0.80, abs_tol=1e-15)


def test_g09_kevlar_tool_gate_no_submodule_shadowing() -> None:
    from zoe_autonomy.shims import kevlar_tool_gate, kevlar_tool_gate_decorator, kevlar_tool_gate_module

    # Both module access AND decorator call must work simultaneously.
    assert isinstance(kevlar_tool_gate, types.ModuleType)
    assert callable(kevlar_tool_gate)
    assert callable(kevlar_tool_gate_decorator)
    assert isinstance(kevlar_tool_gate_module, types.ModuleType)
    assert hasattr(kevlar_tool_gate, "safe_subprocess_run")
    assert hasattr(kevlar_tool_gate, "KevlarGateBlockedError")
    assert kevlar_tool_gate.safe_subprocess_run is shims.safe_subprocess_run

    # Verify decorator invocation works through the callable module proxy.
    @kevlar_tool_gate(domain="action", reversible=True, external=False)
    def sample_tool(value: int, *, gate_ctx=None) -> int:
        return value + 1

    ctx = kevlar_tool_gate.KevlarGateContext()
    assert sample_tool(41, gate_ctx=ctx) == 42

    # Direct submodule import also resolves cleanly.
    mod = importlib.import_module("zoe_autonomy.shims.kevlar_tool_gate")
    assert mod.safe_subprocess_run is shims.safe_subprocess_run
