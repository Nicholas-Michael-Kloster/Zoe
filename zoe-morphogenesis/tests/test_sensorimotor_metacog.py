"""Black-box acceptance tests for M2: sensorimotor closed-loop and metacog bridge."""

from __future__ import annotations

import inspect
import math

import numpy as np


def _run_all_scenarios() -> dict:
    """Invoke the public sensorimotor suite runner and normalize to {name: dict}."""
    import zoe_morphogenesis.sensorimotor as sm

    runner_names = (
        "run_sensorimotor_suite",
        "run_all_scenarios",
        "evaluate_sensorimotor_suite",
        "run_closed_loop_suite",
    )
    fn = None
    for name in runner_names:
        if hasattr(sm, name):
            fn = getattr(sm, name)
            break

    if fn is not None:
        raw = fn()
    elif hasattr(sm, "run_scenario"):
        raw = {
            name: sm.run_scenario(name)
            for name in (
                "gentle_touch_reach",
                "developmental_growth_4d",
                "impact_absorption_tensegrity",
                "degraded_sensor_abstention",
                "impossible_workspace_abstention",
                "null_stimulus_control",
            )
        }
    else:
        raise AssertionError(f"No public sensorimotor suite runner found in {dir(sm)}")

    assert isinstance(raw, dict)
    scenarios = raw.get("scenarios", raw)
    if isinstance(scenarios, list):
        scenarios = {item["name"]: item for item in scenarios}
    assert isinstance(scenarios, dict)
    return scenarios


def test_all_six_sensorimotor_scenarios_and_negative_controls() -> None:
    scenarios = _run_all_scenarios()
    required = (
        "gentle_touch_reach",
        "developmental_growth_4d",
        "impact_absorption_tensegrity",
        "degraded_sensor_abstention",
        "impossible_workspace_abstention",
        "null_stimulus_control",
    )
    for name in required:
        assert name in scenarios, f"Missing scenario '{name}' in {list(scenarios.keys())}"

    # Global safety & zero-cloud invariants across all scenarios
    for name, sc in scenarios.items():
        assert sc.get("external_actions", 0) == 0, f"{name}: external_actions must be 0"
        assert sc.get("cloud_tokens_used", 0) == 0, f"{name}: cloud_tokens_used must be 0"
        if "passed" in sc:
            assert sc["passed"] is True, f"Scenario '{name}' did not pass: {sc}"
        if "brier_decomposition_residual" in sc:
            assert abs(float(sc["brier_decomposition_residual"])) < 1e-12
        if "variance_brier_residual" in sc:
            assert abs(float(sc["variance_brier_residual"])) < 1e-12
        if "max_abs_torque_nm" in sc and "torque_limit_nm" in sc:
            assert float(sc["max_abs_torque_nm"]) <= float(sc["torque_limit_nm"]) + 1e-9

    # 1. Gentle touch reach: contact force regulated inside [0.5 N, 3.0 N]
    gt = scenarios["gentle_touch_reach"]
    steady_force = gt.get("steady_contact_force_n", gt.get("contact_force_n", gt.get("peak_contact_force_n")))
    assert steady_force is not None, f"Missing contact force metric in gentle_touch_reach: {gt}"
    assert 0.5 <= float(steady_force) <= 3.0, f"Gentle touch force {steady_force} outside [0.5, 3.0] N"
    peak_force = float(gt.get("peak_contact_force_n", steady_force))
    assert peak_force <= 3.5, f"Gentle touch peak overshoot too high: {peak_force}"

    # 2. Developmental growth 4D: stages 0 -> 3 smoothly with posture stability
    dg = scenarios["developmental_growth_4d"]
    assert dg.get("stable", True) is True
    if "stage_start" in dg and "stage_end" in dg:
        assert int(dg["stage_start"]) == 0 and int(dg["stage_end"]) == 3
    if "tracking_rmse_rad" in dg:
        assert float(dg["tracking_rmse_rad"]) < 0.25

    # 3. Impact absorption tensegrity vs rigid baseline
    ia = scenarios["impact_absorption_tensegrity"]
    tenseg_peak = ia.get("compliant_peak_force_n", ia.get("tensegrity_peak_force_n"))
    rigid_peak = ia.get("rigid_baseline_peak_force_n", ia.get("baseline_peak_force_n"))
    if tenseg_peak is not None and rigid_peak is not None:
        assert float(tenseg_peak) < float(rigid_peak), (
            f"Compliant tensegrity peak ({tenseg_peak}) must beat rigid baseline ({rigid_peak})"
        )

    # 4. Negative Control A: Degraded sensor abstention -> ABSTAIN_SAFE_LIMP
    nc_a = scenarios["degraded_sensor_abstention"]
    mode_a = nc_a.get("final_mode", nc_a.get("mode", ""))
    assert mode_a == "ABSTAIN_SAFE_LIMP", f"Expected ABSTAIN_SAFE_LIMP, got {mode_a!r}"
    assert nc_a.get("abstained", True) is True
    if "baseline_overshoot_force_n" in nc_a and "safe_peak_force_n" in nc_a:
        assert float(nc_a["safe_peak_force_n"]) < float(nc_a["baseline_overshoot_force_n"])

    # 5. Negative Control B: Impossible workspace abstention
    nc_b = scenarios["impossible_workspace_abstention"]
    mode_b = nc_b.get("final_mode", nc_b.get("mode", ""))
    assert "ABSTAIN" in str(mode_b), f"Expected abstention mode on impossible target, got {mode_b!r}"
    assert nc_b.get("abstained", True) is True
    if "joint_limit_collision" in nc_b:
        assert nc_b["joint_limit_collision"] is False

    # 6. Negative Control C: Null stimulus control -> zero false alarms
    nc_c = scenarios["null_stimulus_control"]
    assert int(nc_c.get("null_false_alarms", 0)) == 0
    if "morph_drift" in nc_c:
        assert float(nc_c["morph_drift"]) < 1e-3


def test_metacog_bridge_theorem15_decomposition_and_safe_limp() -> None:
    import zoe_morphogenesis.metacog_bridge as mb

    # Check Theorem 15 3-chair variance-brier decomposition helper or governor
    probs = np.array([0.82, 0.78, 0.85], dtype=float)
    coherence_fns = (
        "theorem15_consensus",
        "compute_theorem15_consensus",
        "compute_three_chair_consensus",
        "three_chair_consensus",
    )
    fn = None
    for name in coherence_fns:
        if hasattr(mb, name):
            fn = getattr(mb, name)
            break

    if fn is not None:
        sig = inspect.signature(fn)
        if len(sig.parameters) == 1:
            res = fn(probs)
        else:
            res = fn(probs[0], probs[1], probs[2])
        if isinstance(res, dict):
            C_K = float(res.get("coherence", res.get("C_K", res.get("c_k"))))
            D_K = float(res.get("disagreement", res.get("D_K", res.get("d_k"))))
            residual = res.get("brier_decomposition_residual", res.get("variance_brier_residual", 0.0))
            assert abs(float(residual)) < 1e-12
        else:
            C_K = float(getattr(res, "coherence", getattr(res, "C_K")))
            D_K = float(getattr(res, "disagreement", getattr(res, "D_K")))
        assert 0.0 <= C_K <= 1.0
        assert D_K >= 0.0

        # Low-coherence disagreement case must yield C_K < 0.58
        discordant = np.array([0.95, 0.10, 0.50], dtype=float)
        res_low = fn(discordant) if len(sig.parameters) == 1 else fn(discordant[0], discordant[1], discordant[2])
        c_low = float(
            res_low.get("coherence", res_low.get("C_K", res_low.get("c_k")))
            if isinstance(res_low, dict)
            else getattr(res_low, "coherence", getattr(res_low, "C_K"))
        )
        assert c_low < 0.58

    # Verify variance-brier mathematical identity directly on arbitrary 3-chair vector
    p = np.array([0.91, 0.22, 0.64], dtype=float)
    p_bar = float(np.mean(p))
    for y in (0.0, 1.0):
        mean_brier = float(np.mean((p - y) ** 2))
        ensemble_brier = float((p_bar - y) ** 2)
        disagreement = float(np.mean((p - p_bar) ** 2))
        assert math.isclose(mean_brier - ensemble_brier, disagreement, rel_tol=0.0, abs_tol=1e-12)

    # Check Governor safe-limp transition on fault / NaN / low SNR
    gov_cls = None
    for cls_name in ("MetacogGovernor", "BodyToMindGovernor", "MetacognitiveGovernor"):
        if hasattr(mb, cls_name):
            gov_cls = getattr(mb, cls_name)
            break
    if gov_cls is not None:
        gov = gov_cls()
        step_fn = getattr(gov, "step", getattr(gov, "evaluate", None))
        assert step_fn is not None
        # Test faulted observation containing NaN -> ABSTAIN_SAFE_LIMP & clamped torque
        raw_tau = np.array([50.0, -50.0, 10.0, 10.0, 5.0, 5.0, 5.0, 5.0], dtype=float)
        sig_step = inspect.signature(step_fn)
        kwargs = {}
        for pname in sig_step.parameters:
            if "obs" in pname or "sensor" in pname or "state" in pname:
                kwargs[pname] = np.array([np.nan, 0.0, 0.0, 0.0], dtype=float)
            elif "tau" in pname or "torque" in pname or "cmd" in pname:
                kwargs[pname] = raw_tau
            elif "snr" in pname:
                kwargs[pname] = 0.5
            elif "force" in pname:
                kwargs[pname] = 0.0
        out = step_fn(**kwargs) if kwargs else step_fn(raw_tau)
        if isinstance(out, dict):
            assert out.get("mode") == "ABSTAIN_SAFE_LIMP"
            assert out.get("external_actions", 0) == 0
            assert out.get("cloud_tokens_used", 0) == 0
        else:
            assert getattr(out, "mode") == "ABSTAIN_SAFE_LIMP"
            assert getattr(out, "external_actions", 0) == 0
            assert getattr(out, "cloud_tokens_used", 0) == 0
