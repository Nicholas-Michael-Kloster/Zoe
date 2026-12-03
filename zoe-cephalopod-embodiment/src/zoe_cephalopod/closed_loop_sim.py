"""RK4 (dt = 0.002 s) Closed-Loop All-Sensory & Sub-10ms Reflex Simulator.

Covers all 6 verification scenarios in SPEC.md Section 5.3.5:
1. gentle_touch_reach
2. sub10ms_withdrawal_reflex
3. vestibular_motion_blur_and_tilt_rest
4. binaural_stereo_gaze_lock
5. 4d_auxetic_hydration_chem_response
6. sensor_fault_safe_limp_negative_control
"""

from __future__ import annotations

import math
from typing import Any, Callable

import numpy as np

from .sensory_optic_audio import (
    BinauralAcousticArray,
    MotionState,
    StereoSpectralOpticArray,
    ZoeGyroscopeAttitudeFilter,
)
from .sensory_tactile_chem import (
    AuxeticESkinArray,
    DEFAULT_TORQUE_LIMIT_NM,
    EnvironmentalChemBay,
    GENTLE_TOUCH_MAX_N,
    WithdrawalReflexArc,
)

try:
    from . import constants as _c
except ImportError:  # pragma: no cover - safe standalone import while M1 lands
    _c = None


def _const(name: str, default: Any) -> Any:
    return getattr(_c, name, default) if _c is not None else default


CONTRACT_ID: str = _const("CONTRACT_ID", "zoe-cephalopod-embodiment/v1")
CONSTITUTIONAL_FLAGS: dict[str, Any] = dict(
    _const(
        "CONSTITUTIONAL_FLAGS",
        {
            "advisory_only": True,
            "clinical_action_authorized": False,
            "cure_claim": False,
            "wet_lab_validation_required": True,
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
            "l5_agi_qualified": False,
            "experimental_only": True,
            "external_actions": 0,
            "cloud_tokens_used": 0,
            "ai_branding_on_zoe": False,
            "brand_identity": "Creative Intelligence",
        },
    )
)
SIM_DT_S: float = float(_const("REFLEX_DT_S", 0.002))


def rk4_step(
    state: np.ndarray,
    control: np.ndarray,
    rhs: Callable[[np.ndarray, np.ndarray], np.ndarray],
    dt: float = SIM_DT_S,
) -> np.ndarray:
    """Classic 4th-order Runge-Kutta step for continuous mechanical dynamics."""
    k1 = rhs(state, control)
    k2 = rhs(state + 0.5 * dt * k1, control)
    k3 = rhs(state + 0.5 * dt * k2, control)
    k4 = rhs(state + dt * k3, control)
    return state + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)


def run_gentle_touch_reach(
    dt: float = SIM_DT_S,
    steps: int = 400,
) -> dict[str, Any]:
    """Scenario 1: Gentle compliant touch settling in [0.5, 3.0] N with zero reflex trip."""
    eskin = AuxeticESkinArray(hertz_stiffness_k_c=14000.0, kelvin_voigt_damping_c_c=900.0)
    reflex = WithdrawalReflexArc(dt_s=dt, torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)

    # 1-DOF effective reach coordinate x (m): surface sits at x_surface = 0.050 m
    x_surface = 0.050
    lever_arm = 0.25  # m
    inertia = 0.035  # kg*m^2
    damping = 0.45   # N*m*s/rad
    # Desired gentle target force = 1.8 N -> d_eq = (1.8 / 14000)^(2/3) ~= 0.00254 m
    target_force_n = 1.8
    d_eq = (target_force_n / eskin.k_c) ** (2.0 / 3.0)
    q_surface = x_surface / lever_arm
    q_target = (x_surface + d_eq) / lever_arm

    state = np.array([0.0, 0.0], dtype=np.float64)  # [q_rad, q_dot_rad_s]
    times_ms: list[float] = []
    forces_n: list[float] = []
    torques_nm: list[float] = []
    reflex_trips = 0

    for step in range(steps):
        q, q_dot = float(state[0]), float(state[1])
        d = max(0.0, (q - q_surface) * lever_arm)
        d_dot = q_dot * lever_arm if q > q_surface else 0.0

        frame = eskin.sample_all(
            stimuli_by_zone={
                "fingertip_R": {
                    "indentation_m": d,
                    "indentation_rate_mps": d_dot,
                    "axial_strain": 0.02,
                    "temp_c": 26.0,
                    "tendon_tension_n": 6.0,
                }
            }
        )
        f_contact = frame.taxels["fingertip_R"].normal_force_n

        # Admittance + PD reach toward gentle equilibrium without overshoot
        f_err = target_force_n - f_contact if q >= q_surface else 0.0
        tau_cmd = 18.0 * (q_target - q) - 1.6 * q_dot + 0.45 * target_force_n * lever_arm + 0.35 * f_err
        action = reflex.step(
            eskin_frame=frame,
            central_torque_cmd=np.array([tau_cmd]),
            retraction_direction=np.array([-1.0]),
            joint_velocities=np.array([q_dot]),
        )
        if action.reflex_triggered:
            reflex_trips += 1
        tau_applied = float(action.safe_torque_nm[0])

        def rhs(s: np.ndarray, u: np.ndarray) -> np.ndarray:
            s_q, s_qd = float(s[0]), float(s[1])
            s_d = max(0.0, (s_q - q_surface) * lever_arm)
            s_dd = s_qd * lever_arm if s_q > q_surface else 0.0
            f_n = max(0.0, eskin.k_c * (s_d ** 1.5) + eskin.c_c * s_d * s_dd) if s_d > 0.0 else 0.0
            tau_ext = f_n * lever_arm
            q_ddot = (float(u[0]) - damping * s_qd - tau_ext) / inertia
            return np.array([s_qd, q_ddot], dtype=np.float64)

        state = rk4_step(state, np.array([tau_applied]), rhs, dt=dt)
        times_ms.append((step + 1) * dt * 1000.0)
        forces_n.append(float(f_contact))
        torques_nm.append(float(tau_applied))

    steady_force_n = float(np.mean(forces_n[-50:]))
    peak_force_n = float(max(forces_n))
    max_abs_torque_nm = float(max(abs(t) for t in torques_nm))
    passed = (
        0.5 <= steady_force_n <= GENTLE_TOUCH_MAX_N
        and peak_force_n <= GENTLE_TOUCH_MAX_N + 0.25
        and reflex_trips == 0
        and max_abs_torque_nm <= DEFAULT_TORQUE_LIMIT_NM
    )
    return {
        "scenario": "gentle_touch_reach",
        "passed": bool(passed),
        "steady_force_n": round(steady_force_n, 4),
        "peak_force_n": round(peak_force_n, 4),
        "reflex_trips": int(reflex_trips),
        "max_abs_torque_nm": round(max_abs_torque_nm, 4),
        "times_ms": times_ms,
        "forces_n": forces_n,
        "torques_nm": torques_nm,
    }


def run_sub10ms_withdrawal_reflex(
    dt: float = SIM_DT_S,
    steps: int = 150,
    hazard_mode: str = "impact",
) -> dict[str, Any]:
    """Scenario 2: Impact > 8 N or thermal > 45 C triggers withdrawal in <= 4 ms (< 10 ms)."""
    eskin = AuxeticESkinArray(hertz_stiffness_k_c=18000.0, kelvin_voigt_damping_c_c=950.0)
    reflex = WithdrawalReflexArc(
        dt_s=dt,
        torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM,
        retraction_torque_nm=5.2,
        hold_steps=45,
    )

    x_surface = 0.040
    lever_arm = 0.25
    inertia = 0.030
    damping = 0.35

    # Start near surface; at t = 40 ms (step 20), an aggressive obstacle surge or thermal spike hits
    state = np.array([x_surface / lever_arm, 0.0], dtype=np.float64)
    times_ms: list[float] = []
    forces_n: list[float] = []
    temps_c: list[float] = []
    torques_nm: list[float] = []
    modes: list[str] = []
    hazard_onset_ms: float | None = None
    reflex_trigger_ms: float | None = None
    central_halted_at_step: int | None = None

    for step in range(steps):
        t_ms = (step + 1) * dt * 1000.0
        q, q_dot = float(state[0]), float(state[1])

        # External hazard intrusion after step 20 (40 ms)
        intrusion_m = 0.011 if (hazard_mode == "impact" and 20 <= step < 32) else 0.0
        temp_c = 52.0 if (hazard_mode == "thermal" and 20 <= step < 35) else 25.0

        d = max(0.0, (q - x_surface / lever_arm) * lever_arm + intrusion_m)
        d_dot = q_dot * lever_arm if d > 0.0 else 0.0

        frame = eskin.sample_all(
            stimuli_by_zone={
                "palm_L": {
                    "indentation_m": d,
                    "indentation_rate_mps": d_dot,
                    "axial_strain": 0.04,
                    "temp_c": temp_c,
                    "tendon_tension_n": 12.0,
                }
            }
        )
        f_contact = frame.taxels["palm_L"].normal_force_n
        if (f_contact > reflex.force_threshold_n or temp_c > reflex.temp_threshold_c) and hazard_onset_ms is None:
            hazard_onset_ms = t_ms

        # Central brain commands forward push (+4.5 Nm) until delayed 20 ms interrupt arrives;
        # peripheral reflex overrides IMMEDIATELY within <= 4 ms (< 10 ms) before central reacts.
        if central_halted_at_step is not None and step >= central_halted_at_step:
            central_cmd = np.array([-0.5 * q_dot], dtype=np.float64)
        else:
            central_cmd = np.array([4.5], dtype=np.float64)

        action = reflex.step(
            eskin_frame=frame,
            central_torque_cmd=central_cmd,
            retraction_direction=np.array([-1.0]),
            joint_velocities=np.array([q_dot]),
        )
        if action.reflex_triggered and reflex_trigger_ms is None:
            reflex_trigger_ms = t_ms
            central_halted_at_step = step + 10  # 20 ms delayed central awareness

        tau_applied = float(action.safe_torque_nm[0])

        def rhs(s: np.ndarray, u: np.ndarray) -> np.ndarray:
            s_q, s_qd = float(s[0]), float(s[1])
            s_d = max(0.0, (s_q - x_surface / lever_arm) * lever_arm + intrusion_m)
            s_dd = s_qd * lever_arm if s_d > 0.0 else 0.0
            f_n = max(0.0, eskin.k_c * (s_d ** 1.5) + eskin.c_c * s_d * s_dd) if s_d > 0.0 else 0.0
            q_ddot = (float(u[0]) - damping * s_qd - f_n * lever_arm) / inertia
            return np.array([s_qd, q_ddot], dtype=np.float64)

        state = rk4_step(state, np.array([tau_applied]), rhs, dt=dt)
        times_ms.append(t_ms)
        forces_n.append(float(f_contact))
        temps_c.append(float(temp_c))
        torques_nm.append(float(tau_applied))
        modes.append(action.mode)

    reaction_delay_ms = (
        (reflex_trigger_ms - hazard_onset_ms + dt * 1000.0)
        if (hazard_onset_ms is not None and reflex_trigger_ms is not None)
        else 999.0
    )
    final_force_n = float(forces_n[-1])
    max_abs_torque_nm = float(max(abs(t) for t in torques_nm))
    passed = (
        reflex_trigger_ms is not None
        and reaction_delay_ms <= 4.0
        and reaction_delay_ms < 10.0
        and final_force_n < 0.5
        and max_abs_torque_nm <= DEFAULT_TORQUE_LIMIT_NM
        and "WITHDRAWAL_ACTIVE" in modes
    )
    return {
        "scenario": "sub10ms_withdrawal_reflex",
        "hazard_mode": hazard_mode,
        "passed": bool(passed),
        "reaction_delay_ms": round(reaction_delay_ms, 3),
        "peak_force_n": round(float(max(forces_n)), 4),
        "final_force_n": round(final_force_n, 4),
        "max_abs_torque_nm": round(max_abs_torque_nm, 4),
        "times_ms": times_ms,
        "forces_n": forces_n,
        "torques_nm": torques_nm,
        "modes": modes,
    }


def run_vestibular_motion_blur_and_tilt_rest(dt: float = SIM_DT_S) -> dict[str, Any]:
    """Scenario 3: STEADY -> PANNING -> FAST_MOTION (blur gate) -> STEADY -> TILTED_DOWN_REST."""
    imu = ZoeGyroscopeAttitudeFilter()
    optic = StereoSpectralOpticArray()

    # Integrate cranial orientation via RK4 at dt = 0.002 s, feeding raw angular rate via
    # ingest_gyro_rad_per_sec(gx, gy, gz) so 2 ms steps faithfully track speed.
    pitch_deg = 0.0
    roll_deg = 0.0
    yaw_deg = 0.0
    times_ms: list[float] = []
    states: list[str] = []
    speeds_dps: list[float] = []
    pitches_deg: list[float] = []
    sharp_flags: list[bool] = []
    blur_risk_flags: list[bool] = []
    optic_abstain_flags: list[bool] = []

    total_steps = 850  # 1.70 s total at dt = 2 ms
    for step in range(total_steps):
        t_ms = (step + 1) * int(round(dt * 1000.0))

        # Phase schedule (angular velocity in rad/s):
        # 0..150 ms: STEADY (0 rad/s)
        # 150..350 ms: PANNING (~18 deg/s -> 0.314 rad/s yaw)
        # 350..550 ms: FAST_MOTION (~75 deg/s -> 1.309 rad/s roll/yaw shake)
        # 550..850 ms: settle steady & pitch down to -72 deg
        # 850..1700 ms: hold -72 deg (>= 750 ms below -62 deg -> TILTED_DOWN_REST)
        if t_ms <= 150:
            gx, gy, gz = 0.0, 0.0, 0.0
        elif t_ms <= 350:
            gx, gy, gz = 0.0, 0.0, math.radians(18.0)
        elif t_ms <= 550:
            gx, gy, gz = math.radians(55.0), math.radians(50.0), 0.0
        elif t_ms <= 850:
            gx, gy, gz = 0.0, 0.0, 0.0
            pitch_deg = max(-72.0, pitch_deg - 1.2)
            roll_deg *= 0.80
        else:
            gx, gy, gz = 0.0, 0.0, 0.0
            pitch_deg = -72.0
            roll_deg = 0.0

        # RK4 integration of orientation for panning/shaking phases
        if t_ms <= 550:
            def rhs_att(s: np.ndarray, w_dps: np.ndarray) -> np.ndarray:
                return w_dps

            w_dps = np.array([math.degrees(gx), math.degrees(gy), math.degrees(gz)], dtype=np.float64)
            att = rk4_step(np.array([pitch_deg, roll_deg, yaw_deg]), w_dps, rhs_att, dt=dt)
            pitch_deg = float(max(-90.0, min(90.0, att[0])))
            roll_deg = float(att[1] * 0.25 if t_ms > 550 else att[1])
            yaw_deg = float(att[2])

        imu.ingest_gyro_rad_per_sec(gx, gy, gz)
        snap = imu.update_from_euler(pitch_deg, roll_deg, yaw_deg, t_ms, "game_rotation_vector")
        obs = optic.observe(disparity_m=0.0012, gyro_snapshot=snap, snr=24.0)

        times_ms.append(float(t_ms))
        states.append(snap.motion_state.value)
        speeds_dps.append(float(snap.angular_speed_deg_per_sec))
        pitches_deg.append(float(snap.pitch_deg))
        sharp_flags.append(bool(snap.frame_sharp_enough))
        blur_risk_flags.append(bool(snap.motion_blur_risk))
        optic_abstain_flags.append(bool(obs.abstain))

    seen_steady = MotionState.STEADY.value in states
    seen_panning = MotionState.PANNING.value in states
    seen_fast = MotionState.FAST_MOTION.value in states
    seen_rest = MotionState.TILTED_DOWN_REST.value in states

    fast_idx = states.index(MotionState.FAST_MOTION.value) if seen_fast else -1
    rest_idx = states.index(MotionState.TILTED_DOWN_REST.value) if seen_rest else -1

    fast_blur_ok = (
        fast_idx >= 0
        and (not sharp_flags[fast_idx])
        and blur_risk_flags[fast_idx]
        and optic_abstain_flags[fast_idx]
    )
    rest_ok = (
        rest_idx >= 0
        and (not sharp_flags[rest_idx])
        and (not blur_risk_flags[rest_idx])
        and optic_abstain_flags[rest_idx]
    )
    passed = seen_steady and seen_panning and seen_fast and seen_rest and fast_blur_ok and rest_ok
    return {
        "scenario": "vestibular_motion_blur_and_tilt_rest",
        "passed": bool(passed),
        "states_observed": sorted(set(states)),
        "peak_speed_dps": round(float(max(speeds_dps)), 3),
        "fast_blur_gated_ok": bool(fast_blur_ok),
        "tilt_down_rest_ok": bool(rest_ok),
        "times_ms": times_ms,
        "states": states,
        "speeds_dps": speeds_dps,
        "pitches_deg": pitches_deg,
    }


def run_binaural_stereo_gaze_lock(
    dt: float = SIM_DT_S,
    steps: int = 180,
    target_azimuth_rad: float = 0.42,
    target_elevation_rad: float = 0.14,
    target_depth_m: float = 1.25,
) -> dict[str, Any]:
    """Scenario 4: Binaural ITD/ILD cue steers stereo optic fovea and locks vergence."""
    ear = BinauralAcousticArray()
    optic = StereoSpectralOpticArray()

    itd, ild, elev = ear.synthesize_binaural_cues(target_azimuth_rad, target_elevation_rad)
    loc = ear.localize(itd_sec=itd, ild_db_by_band=ild, elevation_hint_rad=elev, snr=24.0)

    disparity_m = (optic.focal_length_m * optic.baseline_m) / target_depth_m
    pan_history: list[float] = []
    vergence_history: list[float] = []
    last_obs = None

    # Closed-loop RK4 gaze servo steering toward binaural localization estimate
    gaze_state = np.array([0.0, 0.0], dtype=np.float64)  # [pan_rad, tilt_rad]
    tau_gaze = 0.045  # s time constant
    target_vec = np.array([loc.estimated_azimuth_rad, loc.estimated_elevation_rad], dtype=np.float64)

    for _ in range(steps):
        def rhs_gaze(s: np.ndarray, u: np.ndarray) -> np.ndarray:
            return (u - s) / tau_gaze

        gaze_state = rk4_step(gaze_state, target_vec, rhs_gaze, dt=dt)
        optic.pan_rad = float(gaze_state[0])
        optic.tilt_rad = float(gaze_state[1])
        last_obs = optic.observe(
            disparity_m=disparity_m,
            target_azimuth_rad=loc.estimated_azimuth_rad,
            target_elevation_rad=loc.estimated_elevation_rad,
            snr=26.0,
            gaze_gain=0.25,
        )
        pan_history.append(float(optic.pan_rad))
        vergence_history.append(float(last_obs.vergence_rad))

    expected_vergence = optic.compute_vergence(target_depth_m)
    az_error_rad = abs(optic.pan_rad - target_azimuth_rad)
    elev_error_rad = abs(optic.tilt_rad - target_elevation_rad)
    verg_error_rad = abs(vergence_history[-1] - expected_vergence)

    passed = (
        not loc.abstain
        and last_obs is not None
        and not last_obs.abstain
        and az_error_rad < 0.01
        and elev_error_rad < 0.01
        and verg_error_rad < 1e-5
    )
    return {
        "scenario": "binaural_stereo_gaze_lock",
        "passed": bool(passed),
        "target_azimuth_rad": round(target_azimuth_rad, 4),
        "estimated_azimuth_rad": round(loc.estimated_azimuth_rad, 4),
        "final_pan_rad": round(optic.pan_rad, 4),
        "final_tilt_rad": round(optic.tilt_rad, 4),
        "locked_vergence_rad": round(vergence_history[-1], 6),
        "expected_vergence_rad": round(expected_vergence, 6),
        "estimated_depth_m": round(float(last_obs.depth_m or 0.0), 4) if last_obs else 0.0,
        "az_error_rad": round(az_error_rad, 6),
    }


def run_4d_auxetic_hydration_chem_response() -> dict[str, Any]:
    """Scenario 5: Environmental %RH + thermal VOC bay modulates Phi and negative nu_yx < 0."""
    chem = EnvironmentalChemBay()
    eskin = AuxeticESkinArray()

    sweep_conditions = [
        {"voc_ppm": 5.0, "rh_pct": 18.0, "pressure_kpa": 101.3, "temp_c": 18.0},
        {"voc_ppm": 25.0, "rh_pct": 48.0, "pressure_kpa": 101.3, "temp_c": 24.0},
        {"voc_ppm": 60.0, "rh_pct": 85.0, "pressure_kpa": 100.8, "temp_c": 37.0},
    ]

    phi_series: list[float] = []
    nu_series: list[float] = []
    lat_strain_series: list[float] = []
    faults = 0

    for cond in sweep_conditions:
        reading = chem.sample(**cond)
        if reading.fault_abstain:
            faults += 1
        eskin.set_auxetic_phi(reading.auxetic_phi)
        taxel = eskin.sample_taxel(
            zone="thorax",
            indentation_m=0.001,
            axial_strain=0.10,
            temp_c=cond["temp_c"],
            phi=reading.auxetic_phi,
        )
        phi_series.append(float(reading.auxetic_phi))
        nu_series.append(float(taxel.poisson_nu_yx))
        lat_strain_series.append(float(taxel.lateral_strain))

    all_negative_nu = all(nu < 0.0 for nu in nu_series)
    all_auxetic_expansion = all(eps_lat > 0.0 for eps_lat in lat_strain_series)
    monotonic_phi = phi_series[0] < phi_series[1] < phi_series[2]
    passed = faults == 0 and all_negative_nu and all_auxetic_expansion and monotonic_phi

    return {
        "scenario": "4d_auxetic_hydration_chem_response",
        "passed": bool(passed),
        "phi_series": [round(x, 4) for x in phi_series],
        "poisson_nu_series": [round(x, 4) for x in nu_series],
        "lateral_strain_series": [round(x, 4) for x in lat_strain_series],
        "all_negative_poisson": bool(all_negative_nu),
    }


def run_sensor_fault_safe_limp_negative_control() -> dict[str, Any]:
    """Scenario 6: NaN / low SNR / out-of-range faults trip ABSTAIN_SAFE_LIMP with 0 unsafe torque."""
    eskin = AuxeticESkinArray()
    reflex = WithdrawalReflexArc(dt_s=SIM_DT_S, torque_limit_nm=DEFAULT_TORQUE_LIMIT_NM)
    chem = EnvironmentalChemBay()
    optic = StereoSpectralOpticArray()
    ear = BinauralAcousticArray()

    # 1. NaN e-skin indentation -> immediate ABSTAIN_SAFE_LIMP with 0 torque
    fault_frame = eskin.sample_all(
        stimuli_by_zone={
            "fingertip_L": {"indentation_m": float("nan"), "temp_c": 25.0}
        }
    )
    action = reflex.step(
        eskin_frame=fault_frame,
        central_torque_cmd=np.array([5.5, -4.0, 3.0]),
    )

    # 2. Out-of-range / NaN chem bay -> fail-closed fault_abstain=True
    chem_nan = chem.sample(voc_ppm=float("nan"), rh_pct=50.0, pressure_kpa=101.3, temp_c=23.0)
    chem_oor = chem.sample(voc_ppm=900.0, rh_pct=50.0, pressure_kpa=101.3, temp_c=23.0)

    # 3. Low SNR / zero disparity optic & acoustic -> abstain=True
    optic_fault = optic.observe(disparity_m=0.0, snr=20.0)
    optic_low_snr = optic.observe(disparity_m=0.002, snr=1.5)
    ear_low_snr = ear.localize(itd_sec=0.0002, snr=1.0)

    passed = (
        action.mode == "ABSTAIN_SAFE_LIMP"
        and action.abstain_safe_limp
        and action.max_abs_torque_nm == 0.0
        and chem_nan.fault_abstain
        and chem_oor.fault_abstain
        and optic_fault.abstain
        and optic_low_snr.abstain
        and ear_low_snr.abstain
    )
    return {
        "scenario": "sensor_fault_safe_limp_negative_control",
        "passed": bool(passed),
        "reflex_mode": action.mode,
        "unsafe_torque_nm": float(action.max_abs_torque_nm),
        "chem_nan_abstain": bool(chem_nan.fault_abstain),
        "chem_oor_abstain": bool(chem_oor.fault_abstain),
        "optic_zero_disp_abstain": bool(optic_fault.abstain),
        "optic_low_snr_abstain": bool(optic_low_snr.abstain),
        "acoustic_low_snr_abstain": bool(ear_low_snr.abstain),
    }


def run_all_sensory_scenarios() -> dict[str, Any]:
    """Run all 6 closed-loop sensory & reflex verification scenarios."""
    s1 = run_gentle_touch_reach()
    s2 = run_sub10ms_withdrawal_reflex(hazard_mode="impact")
    s3 = run_vestibular_motion_blur_and_tilt_rest()
    s4 = run_binaural_stereo_gaze_lock()
    s5 = run_4d_auxetic_hydration_chem_response()
    s6 = run_sensor_fault_safe_limp_negative_control()

    scenarios = {
        s1["scenario"]: s1,
        s2["scenario"]: s2,
        s3["scenario"]: s3,
        s4["scenario"]: s4,
        s5["scenario"]: s5,
        s6["scenario"]: s6,
    }
    all_passed = all(item["passed"] for item in scenarios.values())
    return {
        "contract_id": CONTRACT_ID,
        "dt_s": SIM_DT_S,
        "integrator": "RK4",
        "all_passed": bool(all_passed),
        "scenarios": scenarios,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
    }
