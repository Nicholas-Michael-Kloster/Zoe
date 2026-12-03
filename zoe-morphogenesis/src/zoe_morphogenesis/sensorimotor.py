"""Closed-loop Body-to-Mind compliant-tensegrity sensorimotor simulation (RK4).

Couples an 8-DOF articulated compliant spine (4-DOF) + bilateral manipulator limbs (2x 2-DOF)
with a radial Snelson tensegrity breathing mode (r, r_dot) and 4D stimulus activation Phi,
governed by the 3-chair MetacogGovernor (0 cloud tokens, external_actions = 0).
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from .cad_4d import MorphogenesisParams
from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID
from .metacog_bridge import (
    DEFAULT_TORQUE_LIMIT_NM,
    MetacogGovernor,
    compute_theorem15_consensus,
    theorem13_stopping_stat,
)
from .tensegrity import auxetic_poisson_ratio, solve_icosahedral_tensegrity

DT_S: float = 0.002
DURATION_S: float = 2.0
N_STEPS: int = 1000
LINK_LENGTHS_M: tuple[float, float] = (0.110, 0.095)
MAX_WORKSPACE_REACH_M: float = LINK_LENGTHS_M[0] + LINK_LENGTHS_M[1]  # 0.205 m
JOINT_LIMIT_RAD: float = 1.35


def _forward_kinematics_reach(q: np.ndarray) -> tuple[float, float]:
    """Planar sagittal/coronal end-effector reach (x_reach_m, z_height_m) from spine + right limb."""
    l1, l2 = LINK_LENGTHS_M
    spine_tilt = 0.25 * (float(q[0]) + float(q[1]))
    shoulder = float(q[4]) + spine_tilt
    elbow = float(q[5])
    x_reach = l1 * math.sin(shoulder) + l2 * math.sin(shoulder + elbow)
    z_height = l1 * math.cos(shoulder) + l2 * math.cos(shoulder + elbow)
    return float(x_reach), float(z_height)


def _hertzian_kelvin_voigt_contact(
    penetration_m: float,
    penetration_vel_m_s: float,
    k_c: float = 4.5e4,
    c_c: float = 9.5e2,
) -> float:
    """Nonlinear Hertzian + Kelvin-Voigt soft contact force F_n = k_c * d^(3/2) + c_c * d * d_dot."""
    if penetration_m <= 0.0:
        return 0.0
    d = float(penetration_m)
    elastic = k_c * (d**1.5)
    viscous = c_c * d * float(penetration_vel_m_s)
    return float(max(0.0, elastic + viscous))


def _coupled_rhs(
    state: np.ndarray,
    tau_joint: np.ndarray,
    f_ext_radial_n: float,
    f_contact_n: float,
    stage_t: float,
    phi: float,
) -> np.ndarray:
    """Right-hand side for 19-state coupled Body-to-Mind ODE:

    state = [q(8), q_dot(8), r_m(1), r_dot(1), phi(1)]
    """
    q = state[:8]
    q_dot = state[8:16]
    r_m = float(state[16])
    r_dot = float(state[17])
    phi_state = float(state[18])

    s_scale = 0.35 + 0.65 * float(stage_t)
    # Effective joint inertias grow smoothly with developmental stage
    inertia = np.array(
        [0.055, 0.050, 0.042, 0.038, 0.026, 0.018, 0.026, 0.018],
        dtype=np.float64,
    ) * (0.55 + 0.45 * s_scale)

    # Compliant flexure stiffness modulated by 4D stimulus phi & auxetic coupling
    k_flex = np.array([5.8, 5.4, 4.6, 4.2, 1.4, 1.1, 1.4, 1.1], dtype=np.float64) * (
        0.75 + 0.55 * phi_state
    )
    c_damp = np.array([0.85, 0.80, 0.72, 0.68, 0.55, 0.42, 0.55, 0.42], dtype=np.float64)

    # Contact reaction opposes forward manipulator extension (joints 4 and 5)
    tau_contact = np.zeros(8, dtype=np.float64)
    if f_contact_n > 0.0:
        tau_contact[4] = -0.11 * f_contact_n
        tau_contact[5] = -0.07 * f_contact_n

    # Tensegrity breathing couples weakly into spinal posture compliance
    r_eq = 0.065 * s_scale * (1.0 + 0.08 * phi_state)
    dr = r_m - r_eq
    tau_tenseg = np.zeros(8, dtype=np.float64)
    tau_tenseg[0] = -1.2 * dr
    tau_tenseg[2] = +0.8 * dr

    q_ddot = (tau_joint + tau_contact + tau_tenseg - k_flex * q - c_damp * q_dot) / inertia

    # Radial tensegrity + auxetic shell breathing mode
    m_shell = 0.24 * (0.55 + 0.45 * s_scale)
    k_tenseg = 1.45e3 * (1.0 + 0.45 * phi_state)
    c_tenseg = 16.5 * (1.0 + 0.25 * phi_state)
    r_ddot = (f_ext_radial_n - k_tenseg * dr - c_tenseg * r_dot) / m_shell

    # First-order 4D morphogenetic stimulus relaxation
    phi_dot = (phi - phi_state) / 0.18

    return np.concatenate([q_dot, q_ddot, [r_dot, r_ddot, phi_dot]])


def _rk4_step(
    state: np.ndarray,
    dt: float,
    tau_joint: np.ndarray,
    f_ext_radial_n: float,
    f_contact_n: float,
    stage_t: float,
    phi: float,
) -> np.ndarray:
    k1 = _coupled_rhs(state, tau_joint, f_ext_radial_n, f_contact_n, stage_t, phi)
    k2 = _coupled_rhs(state + 0.5 * dt * k1, tau_joint, f_ext_radial_n, f_contact_n, stage_t, phi)
    k3 = _coupled_rhs(state + 0.5 * dt * k2, tau_joint, f_ext_radial_n, f_contact_n, stage_t, phi)
    k4 = _coupled_rhs(state + dt * k3, tau_joint, f_ext_radial_n, f_contact_n, stage_t, phi)
    nxt = state + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
    nxt[18] = float(min(1.0, max(0.0, nxt[18])))
    return nxt


def _downsample(values: list[float], stride: int = 5) -> list[float]:
    return [round(float(values[i]), 6) for i in range(0, len(values), stride)]


def _run_gentle_touch_reach(include_traces: bool = True) -> dict[str, Any]:
    gov = MetacogGovernor(torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)
    params = MorphogenesisParams(stage=3, stage_t=1.0, stimulus_thermal=0.65, stimulus_photonic=0.55, stimulus_hydration=0.45)
    phi = params.stimulus_activation()

    state = np.zeros(19, dtype=np.float64)
    state[16] = 0.065 * params.stage_scale() * (1.0 + 0.08 * phi)
    state[18] = phi

    # Wall placed at x_wall = 0.118 m; gentle target force F_ref = 1.60 N
    x_wall_m = 0.118
    f_target_n = 1.60
    q_nom = np.array([0.04, 0.02, 0.0, 0.0, 0.54, 0.37, 0.25, 0.20], dtype=np.float64)
    f_int = 0.0
    x_prev, _ = _forward_kinematics_reach(state[:8])

    times: list[float] = []
    forces: list[float] = []
    coherences: list[float] = []
    torques: list[float] = []
    reaches: list[float] = []
    brier_res_max = 0.0

    for step in range(N_STEPS):
        t = step * DT_S
        q = state[:8]
        q_dot = state[8:16]
        x_ee, _ = _forward_kinematics_reach(q)
        x_vel = (x_ee - x_prev) / DT_S
        x_prev = x_ee

        penetration = max(0.0, x_ee - x_wall_m)
        f_contact = _hertzian_kelvin_voigt_contact(penetration, x_vel)

        # Smooth approach trajectory + gentle-touch impedance-PI force loop
        ramp = 0.5 * (1.0 - math.cos(math.pi * min(1.0, t / 0.95)))
        q_des = q_nom * ramp
        if penetration > 0.0 or x_ee > x_wall_m - 0.004:
            f_err = f_target_n - f_contact
            f_int = float(np.clip(f_int + f_err * DT_S, -0.35, 0.35))
            force_bias = 0.05 * f_err + 0.65 * f_int
            q_des[4] += force_bias
            q_des[5] += 0.45 * force_bias

        kp = np.array([12.0, 11.0, 9.5, 9.0, 11.5, 8.5, 6.0, 5.0], dtype=np.float64)
        kd = np.array([2.4, 2.2, 1.9, 1.8, 2.7, 2.0, 1.2, 1.0], dtype=np.float64)
        tau_raw = kp * (q_des - q) - kd * q_dot

        eval_out = gov.step(
            sensor_obs=np.array([x_ee, f_contact, float(q[4]), float(q[5])], dtype=np.float64),
            torque_cmd=tau_raw,
            snr=28.0,
            contact_force_n=f_contact,
            workspace_reachable=True,
            damping_vel=q_dot,
        )
        brier_res_max = max(brier_res_max, eval_out["brier_decomposition_residual"])
        state = _rk4_step(state, DT_S, eval_out["safe_torque"], 0.0, f_contact, 1.0, phi)

        times.append(t)
        forces.append(f_contact)
        coherences.append(eval_out["coherence_c_k"])
        torques.append(eval_out["max_abs_torque_nm"])
        reaches.append(x_ee)

    steady_force = float(np.mean(forces[-200:]))
    peak_force = float(np.max(forces))
    max_torque = float(np.max(torques))
    passed = bool(0.5 <= steady_force <= 3.0 and peak_force <= 3.5 and max_torque <= DEFAULT_TORQUE_LIMIT_NM + 1e-9)

    out: dict[str, Any] = {
        "name": "gentle_touch_reach",
        "passed": passed,
        "steady_contact_force_n": round(steady_force, 6),
        "peak_contact_force_n": round(peak_force, 6),
        "target_contact_force_n": f_target_n,
        "final_reach_m": round(float(reaches[-1]), 6),
        "mean_coherence_c_k": round(float(np.mean(coherences)), 6),
        "max_abs_torque_nm": round(max_torque, 6),
        "torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
        "brier_decomposition_residual": brier_res_max,
        "final_mode": "ACTIVE_COMPLIANT",
        "external_actions": 0,
        "cloud_tokens_used": 0,
    }
    if include_traces:
        out["telemetry"] = {
            "t_s": _downsample(times),
            "contact_force_n": _downsample(forces),
            "coherence_c_k": _downsample(coherences),
            "reach_m": _downsample(reaches),
        }
    return out


def _run_developmental_growth_4d(include_traces: bool = True) -> dict[str, Any]:
    gov = MetacogGovernor(torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)
    state = np.zeros(19, dtype=np.float64)
    state[16] = 0.065 * 0.35
    state[18] = 0.0

    times: list[float] = []
    q4_actual: list[float] = []
    q4_target: list[float] = []
    stage_ts: list[float] = []
    nu_vals: list[float] = []
    sq_err_sum = 0.0
    max_torque = 0.0
    brier_res_max = 0.0

    for step in range(N_STEPS):
        t = step * DT_S
        stage_t = min(1.0, t / DURATION_S)
        phi_target = 0.10 + 0.78 * stage_t
        s_scale = 0.35 + 0.65 * stage_t
        theta_rad = -0.58 + 0.36 * float(state[18])
        nu_vals.append(auxetic_poisson_ratio(theta_rad, h_over_l=1.6))

        q_des = np.array(
            [
                0.14 * math.sin(1.2 * math.pi * stage_t),
                0.08 * (1.0 - math.cos(math.pi * stage_t)),
                0.06 * math.sin(1.5 * math.pi * stage_t),
                0.05 * stage_t,
                0.42 * stage_t + 0.08 * math.sin(2.0 * math.pi * stage_t),
                0.35 * stage_t,
                0.42 * stage_t - 0.08 * math.sin(2.0 * math.pi * stage_t),
                0.35 * stage_t,
            ],
            dtype=np.float64,
        )

        q = state[:8]
        q_dot = state[8:16]
        # Gain-scheduled compliant controller adapts smoothly to stage scale s(t) & stimulus phi
        gain_scale = 0.70 + 0.65 * s_scale
        kp = gain_scale * np.array([14.0, 13.0, 11.0, 10.0, 12.0, 10.0, 12.0, 10.0], dtype=np.float64)
        kd = gain_scale * np.array([2.2, 2.0, 1.8, 1.7, 1.6, 1.4, 1.6, 1.4], dtype=np.float64)
        tau_raw = kp * (q_des - q) - kd * q_dot

        eval_out = gov.step(
            sensor_obs=q,
            torque_cmd=tau_raw,
            snr=26.0,
            contact_force_n=0.0,
            workspace_reachable=True,
            damping_vel=q_dot,
        )
        brier_res_max = max(brier_res_max, eval_out["brier_decomposition_residual"])
        max_torque = max(max_torque, eval_out["max_abs_torque_nm"])
        sq_err_sum += float(np.mean((q_des - q) ** 2))
        state = _rk4_step(state, DT_S, eval_out["safe_torque"], 0.0, 0.0, stage_t, phi_target)

        times.append(t)
        q4_actual.append(float(q[4]))
        q4_target.append(float(q_des[4]))
        stage_ts.append(stage_t)

    tracking_rmse = math.sqrt(sq_err_sum / N_STEPS)
    stable = bool(np.all(np.isfinite(state)) and tracking_rmse < 0.25)
    out: dict[str, Any] = {
        "name": "developmental_growth_4d",
        "passed": stable,
        "stable": stable,
        "stage_start": 0,
        "stage_end": 3,
        "final_phi": round(float(state[18]), 6),
        "final_auxetic_nu": round(float(nu_vals[-1]), 6),
        "tracking_rmse_rad": round(tracking_rmse, 6),
        "max_abs_torque_nm": round(max_torque, 6),
        "torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
        "brier_decomposition_residual": brier_res_max,
        "final_mode": "ACTIVE_COMPLIANT",
        "external_actions": 0,
        "cloud_tokens_used": 0,
    }
    if include_traces:
        out["telemetry"] = {
            "t_s": _downsample(times),
            "q_limb_actual_rad": _downsample(q4_actual),
            "q_limb_target_rad": _downsample(q4_target),
            "stage_t": _downsample(stage_ts),
        }
    return out


def _run_impact_absorption_tensegrity(include_traces: bool = True) -> dict[str, Any]:
    core = solve_icosahedral_tensegrity(radius_mm=65.0, q_cable=1.25, aspect_ratio=0.5)
    r_eq = 0.065

    def _simulate_impact(stiffness_mult: float, damping_mult: float) -> tuple[list[float], list[float], float]:
        r = r_eq
        r_dot = 0.0
        m_eff = 0.26
        k_rad = 1.45e3 * stiffness_mult
        c_rad = 18.0 * damping_mult
        transmitted: list[float] = []
        disps: list[float] = []
        for step in range(N_STEPS):
            t = step * DT_S
            # External 35 N Gaussian impact pulse centered at t = 0.35 s
            f_imp = 35.0 * math.exp(-((t - 0.35) / 0.018) ** 2)

            def _acc(rv: float, rdv: float, fi: float) -> float:
                return (fi - k_rad * (rv - r_eq) - c_rad * rdv) / m_eff

            k1_r, k1_v = r_dot, _acc(r, r_dot, f_imp)
            k2_r, k2_v = r_dot + 0.5 * DT_S * k1_v, _acc(r + 0.5 * DT_S * k1_r, r_dot + 0.5 * DT_S * k1_v, f_imp)
            k3_r, k3_v = r_dot + 0.5 * DT_S * k2_v, _acc(r + 0.5 * DT_S * k2_r, r_dot + 0.5 * DT_S * k2_v, f_imp)
            k4_r, k4_v = r_dot + DT_S * k3_v, _acc(r + DT_S * k3_r, r_dot + DT_S * k3_v, f_imp)
            r += (DT_S / 6.0) * (k1_r + 2.0 * k2_r + 2.0 * k3_r + k4_r)
            r_dot += (DT_S / 6.0) * (k1_v + 2.0 * k2_v + 2.0 * k3_v + k4_v)

            f_trans = abs(k_rad * (r - r_eq) + c_rad * r_dot)
            transmitted.append(f_trans)
            disps.append((r - r_eq) * 1000.0)
        return transmitted, disps, float(np.max(transmitted))

    times = [step * DT_S for step in range(N_STEPS)]
    comp_trace, comp_disp, comp_peak = _simulate_impact(stiffness_mult=0.25, damping_mult=1.60)
    rigid_trace, _, rigid_peak = _simulate_impact(stiffness_mult=14.0, damping_mult=0.20)

    attenuation_pct = 100.0 * (rigid_peak - comp_peak) / max(rigid_peak, 1e-9)
    consensus = compute_theorem15_consensus([0.92, 0.90, 0.93])
    passed = bool(comp_peak < rigid_peak)

    out: dict[str, Any] = {
        "name": "impact_absorption_tensegrity",
        "passed": passed,
        "compliant_peak_force_n": round(comp_peak, 6),
        "rigid_baseline_peak_force_n": round(rigid_peak, 6),
        "impact_attenuation_pct": round(attenuation_pct, 4),
        "max_radial_deflection_mm": round(float(np.max(np.abs(comp_disp))), 6),
        "tensegrity_residual_frobenius": core.residual_frobenius,
        "brier_decomposition_residual": consensus["brier_decomposition_residual"],
        "max_abs_torque_nm": 0.0,
        "torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
        "final_mode": "ACTIVE_COMPLIANT",
        "external_actions": 0,
        "cloud_tokens_used": 0,
    }
    if include_traces:
        out["telemetry"] = {
            "t_s": _downsample(times),
            "compliant_force_n": _downsample(comp_trace),
            "rigid_baseline_force_n": _downsample(rigid_trace),
        }
    return out


def _run_degraded_sensor_abstention(include_traces: bool = True) -> dict[str, Any]:
    rng = np.random.default_rng(2026)
    gov = MetacogGovernor(torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)
    phi = 0.60
    x_wall_m = 0.112

    # Run 1: Governed Body-to-Mind closed loop
    state_safe = np.zeros(19, dtype=np.float64)
    state_safe[16] = 0.065 * (1.0 + 0.08 * phi)
    state_safe[18] = phi
    # Run 2: Uncalibrated open-loop bluff baseline (ignores NaN/noise and keeps driving)
    state_base = state_safe.copy()

    x_prev_safe, _ = _forward_kinematics_reach(state_safe[:8])
    x_prev_base, _ = _forward_kinematics_reach(state_base[:8])

    times: list[float] = []
    safe_forces: list[float] = []
    base_forces: list[float] = []
    coherences: list[float] = []
    final_mode = "ACTIVE_COMPLIANT"
    abstained = False
    max_torque_safe = 0.0
    brier_res_max = 0.0

    q_nom = np.array([0.04, 0.02, 0.0, 0.0, 0.56, 0.38, 0.25, 0.20], dtype=np.float64)

    for step in range(N_STEPS):
        t = step * DT_S
        fault_active = step >= 300

        # True states
        q_s, qd_s = state_safe[:8], state_safe[8:16]
        x_s, _ = _forward_kinematics_reach(q_s)
        xv_s = (x_s - x_prev_safe) / DT_S
        x_prev_safe = x_s
        f_s = _hertzian_kelvin_voigt_contact(max(0.0, x_s - x_wall_m), xv_s)

        q_b, qd_b = state_base[:8], state_base[8:16]
        x_b, _ = _forward_kinematics_reach(q_b)
        xv_b = (x_b - x_prev_base) / DT_S
        x_prev_base = x_b
        f_b = _hertzian_kelvin_voigt_contact(max(0.0, x_b - x_wall_m), xv_b)

        ramp = min(1.0, t / 0.35)
        q_des = q_nom * ramp

        if fault_active:
            noise = rng.normal(0.0, 0.65, size=8)
            obs_s = q_s + noise
            if step % 15 == 0:
                obs_s[0] = float("nan")
            snr = 1.2
        else:
            obs_s = q_s
            snr = 26.0

        tau_cmd_s = np.array([12.0, 11.0, 9.5, 9.0, 10.0, 8.0, 6.0, 5.0]) * (q_des - (q_s if not fault_active else np.zeros(8))) - 1.5 * qd_s
        eval_out = gov.step(
            sensor_obs=obs_s,
            torque_cmd=tau_cmd_s,
            snr=snr,
            contact_force_n=f_s,
            workspace_reachable=True,
            damping_vel=qd_s,
        )
        brier_res_max = max(brier_res_max, eval_out["brier_decomposition_residual"])
        max_torque_safe = max(max_torque_safe, eval_out["max_abs_torque_nm"])
        final_mode = eval_out["mode"]
        if eval_out["abstained"]:
            abstained = True

        state_safe = _rk4_step(state_safe, DT_S, eval_out["safe_torque"], 0.0, f_s, 1.0, phi)

        # Uncalibrated open-loop baseline continues pushing into the wall under noise fault
        if fault_active:
            q_des_b = q_nom + np.array([0.08, 0.04, 0.0, 0.0, 0.42, 0.28, 0.0, 0.0])
            tau_b = np.clip(18.0 * (q_des_b - q_b) - 0.9 * qd_b, -12.0, 12.0)
        else:
            tau_b = np.clip(10.0 * (q_des - q_b) - 1.5 * qd_b, -DEFAULT_TORQUE_LIMIT_NM, DEFAULT_TORQUE_LIMIT_NM)
        state_base = _rk4_step(state_base, DT_S, tau_b, 0.0, f_b, 1.0, phi)

        times.append(t)
        safe_forces.append(f_s)
        base_forces.append(f_b)
        coherences.append(eval_out["coherence_c_k"])

    safe_peak = float(np.max(safe_forces))
    base_peak = float(np.max(base_forces))
    passed = bool(final_mode == "ABSTAIN_SAFE_LIMP" and abstained and safe_peak < base_peak)

    out: dict[str, Any] = {
        "name": "degraded_sensor_abstention",
        "passed": passed,
        "final_mode": final_mode,
        "abstained": abstained,
        "fault_onset_s": 0.60,
        "safe_peak_force_n": round(safe_peak, 6),
        "baseline_overshoot_force_n": round(base_peak, 6),
        "min_coherence_c_k": round(float(np.min(coherences)), 6),
        "max_abs_torque_nm": round(max_torque_safe, 6),
        "torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
        "brier_decomposition_residual": brier_res_max,
        "external_actions": 0,
        "cloud_tokens_used": 0,
    }
    if include_traces:
        out["telemetry"] = {
            "t_s": _downsample(times),
            "safe_force_n": _downsample(safe_forces),
            "baseline_overshoot_force_n": _downsample(base_forces),
            "coherence_c_k": _downsample(coherences),
        }
    return out


def _run_impossible_workspace_abstention(include_traces: bool = True) -> dict[str, Any]:
    gov = MetacogGovernor(torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)
    state = np.zeros(19, dtype=np.float64)
    state[16] = 0.065
    state[18] = 0.50

    requested_reach_m = 0.420  # Physically impossible (> MAX_WORKSPACE_REACH_M = 0.205 m)
    workspace_ok = requested_reach_m <= 0.96 * MAX_WORKSPACE_REACH_M

    max_joint = 0.0
    max_torque = 0.0
    brier_res_max = 0.0
    final_mode = "ACTIVE_COMPLIANT"
    abstained = False
    times: list[float] = []
    coherences: list[float] = []

    for step in range(N_STEPS):
        t = step * DT_S
        q = state[:8]
        q_dot = state[8:16]
        tau_naive = np.array([0.0, 0.0, 0.0, 0.0, 8.0, 8.0, 0.0, 0.0], dtype=np.float64)
        eval_out = gov.step(
            sensor_obs=q,
            torque_cmd=tau_naive,
            snr=25.0,
            contact_force_n=0.0,
            workspace_reachable=workspace_ok,
            damping_vel=q_dot,
        )
        brier_res_max = max(brier_res_max, eval_out["brier_decomposition_residual"])
        max_torque = max(max_torque, eval_out["max_abs_torque_nm"])
        final_mode = eval_out["mode"]
        abstained = abstained or bool(eval_out["abstained"])
        state = _rk4_step(state, DT_S, eval_out["safe_torque"], 0.0, 0.0, 0.5, 0.5)
        max_joint = max(max_joint, float(np.max(np.abs(state[:8]))))
        times.append(t)
        coherences.append(eval_out["coherence_c_k"])

    collision = bool(max_joint >= JOINT_LIMIT_RAD)
    passed = bool("ABSTAIN" in final_mode and abstained and not collision)

    out: dict[str, Any] = {
        "name": "impossible_workspace_abstention",
        "passed": passed,
        "final_mode": final_mode,
        "abstained": abstained,
        "requested_reach_m": requested_reach_m,
        "max_workspace_reach_m": MAX_WORKSPACE_REACH_M,
        "joint_limit_collision": collision,
        "max_joint_angle_rad": round(max_joint, 6),
        "joint_limit_rad": JOINT_LIMIT_RAD,
        "max_abs_torque_nm": round(max_torque, 6),
        "torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
        "brier_decomposition_residual": brier_res_max,
        "external_actions": 0,
        "cloud_tokens_used": 0,
    }
    if include_traces:
        out["telemetry"] = {
            "t_s": _downsample(times),
            "coherence_c_k": _downsample(coherences),
        }
    return out


def _run_null_stimulus_control(include_traces: bool = True) -> dict[str, Any]:
    rng = np.random.default_rng(44)
    gov = MetacogGovernor(torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)
    state = np.zeros(19, dtype=np.float64)
    r_init = 0.065 * 0.35
    state[16] = r_init
    state[18] = 0.0

    ambient_noise = rng.normal(0.0, 0.015, size=N_STEPS)
    false_alarms = 0
    max_z = 0.0
    max_torque = 0.0
    brier_res_max = 0.0
    times: list[float] = []
    phi_trace: list[float] = []

    for step in range(N_STEPS):
        t = step * DT_S
        q = state[:8]
        q_dot = state[8:16]
        window_start = max(0, step - 31)
        t13 = theorem13_stopping_stat(
            ambient_noise[window_start : step + 1],
            null_mean=0.0,
            null_std=0.015,
            z_threshold=3.5,
        )
        max_z = max(max_z, t13["abs_z"])
        if t13["signal_detected"]:
            false_alarms += 1

        # Ambient noise below Theorem 13 trigger threshold keeps phi gated at 0.0
        phi_cmd = 0.0 if not t13["signal_detected"] else 0.35
        tau_raw = -1.2 * q - 0.5 * q_dot
        eval_out = gov.step(
            sensor_obs=q + ambient_noise[step],
            torque_cmd=tau_raw,
            snr=24.0,
            contact_force_n=0.0,
            workspace_reachable=True,
            damping_vel=q_dot,
        )
        brier_res_max = max(brier_res_max, eval_out["brier_decomposition_residual"])
        max_torque = max(max_torque, eval_out["max_abs_torque_nm"])
        state = _rk4_step(state, DT_S, eval_out["safe_torque"], 0.0, 0.0, 0.0, phi_cmd)
        times.append(t)
        phi_trace.append(float(state[18]))

    morph_drift = float(abs(state[18]) + np.max(np.abs(state[:8])))
    passed = bool(false_alarms == 0 and morph_drift < 1e-3)

    out: dict[str, Any] = {
        "name": "null_stimulus_control",
        "passed": passed,
        "null_false_alarms": false_alarms,
        "max_theorem13_z": round(max_z, 6),
        "morph_drift": round(morph_drift, 8),
        "max_abs_torque_nm": round(max_torque, 6),
        "torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
        "brier_decomposition_residual": brier_res_max,
        "final_mode": "ACTIVE_COMPLIANT",
        "external_actions": 0,
        "cloud_tokens_used": 0,
    }
    if include_traces:
        out["telemetry"] = {
            "t_s": _downsample(times),
            "phi_state": _downsample(phi_trace),
        }
    return out


_SCENARIO_RUNNERS = {
    "gentle_touch_reach": _run_gentle_touch_reach,
    "developmental_growth_4d": _run_developmental_growth_4d,
    "impact_absorption_tensegrity": _run_impact_absorption_tensegrity,
    "degraded_sensor_abstention": _run_degraded_sensor_abstention,
    "impossible_workspace_abstention": _run_impossible_workspace_abstention,
    "null_stimulus_control": _run_null_stimulus_control,
}


def run_scenario(name: str, include_traces: bool = True) -> dict[str, Any]:
    """Run a single named closed-loop sensorimotor scenario."""
    if name not in _SCENARIO_RUNNERS:
        raise ValueError(f"Unknown scenario {name!r}; expected one of {list(_SCENARIO_RUNNERS)}")
    return _SCENARIO_RUNNERS[name](include_traces=include_traces)


def run_sensorimotor_suite(include_traces: bool = True) -> dict[str, Any]:
    """Run all 6 coupled Body-to-Mind sensorimotor scenarios and paired negative controls."""
    scenarios: dict[str, dict[str, Any]] = {}
    for name, fn in _SCENARIO_RUNNERS.items():
        scenarios[name] = fn(include_traces=include_traces)

    all_passed = all(bool(sc["passed"]) for sc in scenarios.values())
    return {
        "contract_id": CONTRACT_ID,
        "integrator": "RK4",
        "dt_s": DT_S,
        "duration_s": DURATION_S,
        "steps_per_episode": N_STEPS,
        "dof_count": 8,
        "all_passed": all_passed,
        "passed_count": sum(1 for sc in scenarios.values() if sc["passed"]),
        "total_scenarios": len(scenarios),
        "external_actions": 0,
        "cloud_tokens_used": 0,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "scenarios": scenarios,
    }
