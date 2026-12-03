"""Unit and Closed-Loop Verification Tests for Milestone M2 (Lumen + Flora + Tosi).

Covers:
1. ZoeGyroscopeAttitudeFilter exact parity with ZoeGyroscopeEngineTest.java
2. StereoSpectralOpticArray (470-940 nm bands, 63 mm baseline, Z = f*b/d, vergence, blur gate)
3. BinauralAcousticArray (0.150 m span, Woodworth ITD, 5-band ILD, SNR abstention)
4. AuxeticESkinArray & WithdrawalReflexArc (Hertz+Kelvin-Voigt, nu_yx < 0, <= 4 ms / < 10 ms reflex)
5. EnvironmentalChemBay (VOC/RH/Pressure/Temp -> 4D auxetic stimuli + fail-closed abstention)
6. All 6 closed-loop RK4 (dt = 0.002 s) scenarios in closed_loop_sim.py
7. Zero U+2014 em dashes & constitutional non-sentient framing
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from zoe_cephalopod.closed_loop_sim import (
    run_4d_auxetic_hydration_chem_response,
    run_all_sensory_scenarios,
    run_binaural_stereo_gaze_lock,
    run_gentle_touch_reach,
    run_sensor_fault_safe_limp_negative_control,
    run_sub10ms_withdrawal_reflex,
    run_vestibular_motion_blur_and_tilt_rest,
)
from zoe_cephalopod.sensory_optic_audio import (
    ACOUSTIC_EQ_BANDS_HZ,
    BinauralAcousticArray,
    MotionState,
    ROTATION_0,
    ROTATION_90,
    ROTATION_180,
    ROTATION_270,
    SPECTRAL_BANDS_NM,
    StereoSpectralOpticArray,
    ZoeGyroscopeAttitudeFilter,
)
from zoe_cephalopod.sensory_tactile_chem import (
    AuxeticESkinArray,
    DEFAULT_TORQUE_LIMIT_NM,
    ESKIN_ZONES,
    EnvironmentalChemBay,
    WithdrawalReflexArc,
    auxetic_poisson_ratio,
)


# ---------------------------------------------------------------------------
# 1. ZoeGyroscopeAttitudeFilter parity with ZoeGyroscopeEngineTest.java
# ---------------------------------------------------------------------------

def test_gyro_upright_level_quaternion_steady() -> None:
    flt = ZoeGyroscopeAttitudeFilter()
    s = math.sin(math.pi / 4.0)
    c = math.cos(math.pi / 4.0)
    snap = flt.ingest_quaternion(s, 0.0, 0.0, c, 1000, "game_rotation_vector")

    assert snap.pitch_deg == pytest.approx(0.0, abs=0.8)
    assert snap.roll_deg == pytest.approx(0.0, abs=0.8)
    assert snap.horizon_level is True
    assert snap.frame_sharp_enough is True
    assert snap.motion_blur_risk is False
    assert snap.motion_state == MotionState.STEADY
    assert snap.just_leveled is True
    assert "level and steady" in snap.format_vision_attitude_tag()

    has_mat, mat = flt.copy_latest_rotation_matrix()
    assert has_mat is True
    assert (mat[0] ** 2 + mat[1] ** 2 + mat[2] ** 2) == pytest.approx(1.0, abs=1e-4)


def test_gyro_fast_motion_blur_gate_and_recovery() -> None:
    flt = ZoeGyroscopeAttitudeFilter()
    flt.update_from_euler(2.0, 1.0, 90.0, 1000, "game_rotation_vector")
    for _ in range(6):
        flt.ingest_gyro_rad_per_sec(0.9, 0.8, 0.0)
    shaking = flt.update_from_euler(4.0, 12.0, 105.0, 1060, "game_rotation_vector")

    assert shaking.motion_state == MotionState.FAST_MOTION
    assert shaking.frame_sharp_enough is False
    assert shaking.motion_blur_risk is True
    assert "HOLD STEADY" in shaking.compact_hud_label()

    # Recover back to steady via low gyro rate samples
    for i in range(25):
        flt.ingest_gyro_rad_per_sec(0.0, 0.0, 0.0)
        settled = flt.update_from_euler(0.0, 0.0, 105.0, 1100 + (i + 1) * 20, "game_rotation_vector")
    assert settled.motion_state == MotionState.STEADY
    assert settled.frame_sharp_enough is True
    assert settled.motion_blur_risk is False


def test_gyro_tilt_down_safety_rest_hysteresis() -> None:
    flt = ZoeGyroscopeAttitudeFilter()
    s0 = flt.update_from_euler(-72.0, 0.0, 0.0, 1000, "game_rotation_vector")
    assert s0.motion_state != MotionState.TILTED_DOWN_REST

    # 400 ms dip must NOT trigger rest
    s1 = flt.update_from_euler(-72.0, 0.0, 0.0, 1400, "game_rotation_vector")
    assert s1.motion_state != MotionState.TILTED_DOWN_REST

    # >= 750 ms enters TILTED_DOWN_REST (frame_sharp_enough=False, motion_blur_risk=False)
    s2 = flt.update_from_euler(-72.0, 0.0, 0.0, 1850, "game_rotation_vector")
    assert s2.motion_state == MotionState.TILTED_DOWN_REST
    assert s2.frame_sharp_enough is False
    assert s2.motion_blur_risk is False
    assert "REST" in s2.compact_hud_label()

    # Slight lift to -55 deg stays in rest due to hysteresis (-48 deg exit)
    s3 = flt.update_from_euler(-55.0, 0.0, 0.0, 2000, "game_rotation_vector")
    assert s3.motion_state == MotionState.TILTED_DOWN_REST

    # Raise back to 0 deg exits rest cleanly
    s4 = s3
    for i in range(12):
        s4 = flt.update_from_euler(0.0, 0.0, 0.0, 2100 + i * 40, "game_rotation_vector")
    assert s4.motion_state != MotionState.TILTED_DOWN_REST


def test_gyro_gravity_fallback_rotations_and_gimbal_pole() -> None:
    flt = ZoeGyroscopeAttitudeFilter(ROTATION_0)
    portrait = flt.ingest_gravity_vector(0.0, 9.81, 0.0, 1000, "gravity_complementary")
    assert portrait.pitch_deg == pytest.approx(0.0, abs=1.0)
    assert portrait.roll_deg == pytest.approx(0.0, abs=1.0)
    assert portrait.horizon_level is True

    for rot, grav in (
        (ROTATION_90, (9.81, 0.0, 0.0)),
        (ROTATION_180, (0.0, -9.81, 0.0)),
        (ROTATION_270, (-9.81, 0.0, 0.0)),
    ):
        flt.reset()
        flt.set_display_rotation(rot)
        snap = flt.ingest_gravity_vector(grav[0], grav[1], grav[2], 2000, "gravity_complementary")
        assert snap.pitch_deg == pytest.approx(0.0, abs=1.0)
        assert snap.roll_deg == pytest.approx(0.0, abs=1.0)
        assert snap.horizon_level is True

    # Flat on desk nadir pole with tiny x/y noise holds roll at 0 deg
    flt.reset()
    flat = flt.ingest_gravity_vector(0.18, 0.21, 9.80, 3000, "gravity_complementary")
    assert flat.pitch_deg < -85.0
    assert flat.roll_deg == pytest.approx(0.0, abs=0.5)


def test_gyro_derived_speed_5ms_to_500ms_window() -> None:
    flt = ZoeGyroscopeAttitudeFilter()
    flt.update_from_euler(0.0, 0.0, 0.0, 1000, "euler")
    # dt_ms = 2 ms (< 5 ms) MUST NOT update derived speed
    s_fast_dt = flt.update_from_euler(0.0, 0.0, 10.0, 1002, "euler")
    assert s_fast_dt.angular_speed_deg_per_sec == pytest.approx(0.0, abs=1e-6)

    # dt_ms = 100 ms (in [5, 500]) DOES blend derived speed (0.35 rising alpha)
    s_valid_dt = flt.update_from_euler(0.0, 0.0, 20.0, 1102, "euler")
    assert s_valid_dt.angular_speed_deg_per_sec > 20.0


# ---------------------------------------------------------------------------
# 2. Stereo Spectral Optics & Binaural Acoustic Array
# ---------------------------------------------------------------------------

def test_stereo_optic_array_bands_depth_vergence_and_abstention() -> None:
    optic = StereoSpectralOpticArray()
    assert optic.bands_nm == SPECTRAL_BANDS_NM == (470, 530, 630, 890)
    assert all(470 <= b <= 940 for b in optic.bands_nm)

    depth = optic.disparity_to_depth(0.001134)
    assert depth is not None
    assert depth == pytest.approx(1.0, rel=1e-3)

    obs = optic.observe(
        disparity_m=0.001134,
        band_radiance={470: 0.5, 530: 0.7, 630: 0.8, 890: 0.6},
        target_azimuth_rad=0.25,
        target_elevation_rad=0.10,
        snr=22.0,
    )
    assert obs.abstain is False
    assert obs.depth_m == pytest.approx(1.0, rel=1e-3)
    assert obs.vergence_rad == pytest.approx(math.atan(0.063 / 2.0), rel=1e-5)

    # Zero, negative, and NaN disparity abstain safely
    for bad_disp in (0.0, -0.002, float("nan")):
        bad_obs = optic.observe(disparity_m=bad_disp, snr=22.0)
        assert bad_obs.abstain is True
        assert bad_obs.confidence == 0.0


def test_binaural_acoustic_woodworth_itd_ild_and_snr() -> None:
    ear = BinauralAcousticArray()
    assert ear.d_head == pytest.approx(0.150)
    assert ear.c == pytest.approx(343.0)
    assert ear.eq_bands_hz == ACOUSTIC_EQ_BANDS_HZ == (125, 500, 1500, 4000, 8000)

    az_true = -0.37
    itd, ild, elev = ear.synthesize_binaural_cues(az_true, 0.08)
    # High frequencies exhibit stronger ILD magnitude than low frequencies
    assert abs(ild[8000]) > abs(ild[125])
    loc = ear.localize(itd_sec=itd, ild_db_by_band=ild, elevation_hint_rad=elev, snr=20.0)
    assert loc.abstain is False
    assert loc.estimated_azimuth_rad == pytest.approx(az_true, abs=1e-4)

    low_snr = ear.localize(itd_sec=itd, ild_db_by_band=ild, snr=1.0)
    assert low_snr.abstain is True
    assert low_snr.confidence == 0.0


# ---------------------------------------------------------------------------
# 3. 4D Auxetic E-Skin, Withdrawal Reflex, and Environmental Chem Bay
# ---------------------------------------------------------------------------

def test_eskin_all_zones_hertz_kelvin_voigt_and_auxetic_coupling() -> None:
    eskin = AuxeticESkinArray()
    assert eskin.zones == ESKIN_ZONES
    assert len(ESKIN_ZONES) == 7

    nu = auxetic_poisson_ratio(-0.40, h_over_l=1.6)
    assert nu < 0.0

    frame = eskin.sample_all(
        stimuli_by_zone={
            "palm_L": {"indentation_m": 0.002, "indentation_rate_mps": 0.05, "axial_strain": 0.08, "temp_c": 28.0},
            "sole_R": {"indentation_m": 0.003, "indentation_rate_mps": 0.0, "axial_strain": 0.05, "temp_c": 24.0},
        },
        phi=0.5,
    )
    assert frame.all_finite is True
    assert frame.mean_poisson_nu_yx < 0.0
    palm = frame.taxels["palm_L"]
    assert palm.normal_force_n > 0.0
    assert palm.piezo_mv == pytest.approx(palm.normal_force_n * eskin.piezo_sensitivity_mv_per_n)
    # Negative Poisson ratio couples positive axial strain to positive lateral expansion
    assert palm.lateral_strain > 0.0
    assert palm.lateral_strain == pytest.approx(-palm.poisson_nu_yx * palm.axial_strain)


def test_withdrawal_reflex_sub4ms_on_force_temp_strain_and_nan() -> None:
    eskin = AuxeticESkinArray()

    # Force > 8.0 N
    reflex = WithdrawalReflexArc(dt_s=0.002)
    f_frame = eskin.sample_all({"fingertip_L": {"indentation_m": 0.012, "temp_c": 25.0}})
    assert f_frame.max_normal_force_n > 8.0
    act_f = reflex.step(f_frame, central_torque_cmd=np.array([5.0, 4.0]))
    assert act_f.reflex_triggered is True
    assert act_f.mode == "WITHDRAWAL_ACTIVE"
    assert act_f.latency_ms <= 4.0
    assert act_f.max_abs_torque_nm <= DEFAULT_TORQUE_LIMIT_NM

    # Thermal > 45.0 C
    reflex.reset()
    t_frame = eskin.sample_all({"palm_R": {"indentation_m": 0.0005, "temp_c": 49.5}})
    act_t = reflex.step(t_frame, central_torque_cmd=np.array([3.0]))
    assert act_t.reflex_triggered is True
    assert act_t.trigger_reason == "temp_exceeds_reflex_threshold"
    assert act_t.latency_ms <= 4.0

    # Strain excess
    reflex.reset()
    s_frame = eskin.sample_all({"thorax": {"axial_strain": 0.42, "temp_c": 24.0}})
    act_s = reflex.step(s_frame, central_torque_cmd=np.array([2.5]))
    assert act_s.reflex_triggered is True
    assert act_s.trigger_reason == "strain_exceeds_reflex_threshold"
    assert act_s.latency_ms <= 4.0

    # Non-finite sensor fault -> ABSTAIN_SAFE_LIMP
    reflex.reset()
    nan_frame = eskin.sample_all({"sole_L": {"indentation_m": float("nan")}})
    act_nan = reflex.step(nan_frame, central_torque_cmd=np.array([5.0, -5.0]))
    assert act_nan.mode == "ABSTAIN_SAFE_LIMP"
    assert act_nan.abstain_safe_limp is True
    assert act_nan.max_abs_torque_nm == 0.0


def test_environmental_chem_bay_valid_and_fail_closed() -> None:
    chem = EnvironmentalChemBay()
    ok = chem.sample(voc_ppm=40.0, rh_pct=75.0, pressure_kpa=101.2, temp_c=32.0)
    assert ok.fault_abstain is False
    assert 0.0 <= ok.stimulus_hydration <= 1.0
    assert 0.0 <= ok.stimulus_thermal <= 1.0
    assert ok.auxetic_poisson_nu_yx < 0.0

    for bad in (
        {"voc_ppm": -1.0},
        {"voc_ppm": 650.0},
        {"rh_pct": 105.0},
        {"pressure_kpa": 70.0},
        {"temp_c": 95.0},
        {"temp_c": float("nan")},
    ):
        res = chem.sample(**bad)
        assert res.fault_abstain is True


# ---------------------------------------------------------------------------
# 4. All 6 Closed-Loop RK4 Scenarios + Hygiene
# ---------------------------------------------------------------------------

def test_closed_loop_all_six_scenarios() -> None:
    s1 = run_gentle_touch_reach()
    assert s1["passed"] is True
    assert 0.5 <= s1["steady_force_n"] <= 3.0
    assert s1["reflex_trips"] == 0

    s2_impact = run_sub10ms_withdrawal_reflex(hazard_mode="impact")
    assert s2_impact["passed"] is True
    assert s2_impact["reaction_delay_ms"] <= 4.0
    assert s2_impact["reaction_delay_ms"] < 10.0

    s2_thermal = run_sub10ms_withdrawal_reflex(hazard_mode="thermal")
    assert s2_thermal["passed"] is True
    assert s2_thermal["reaction_delay_ms"] <= 4.0

    s3 = run_vestibular_motion_blur_and_tilt_rest()
    assert s3["passed"] is True
    assert set(["STEADY", "PANNING", "FAST_MOTION", "TILTED_DOWN_REST"]).issubset(set(s3["states_observed"]))

    s4 = run_binaural_stereo_gaze_lock()
    assert s4["passed"] is True
    assert s4["az_error_rad"] < 0.01

    s5 = run_4d_auxetic_hydration_chem_response()
    assert s5["passed"] is True
    assert s5["all_negative_poisson"] is True

    s6 = run_sensor_fault_safe_limp_negative_control()
    assert s6["passed"] is True
    assert s6["unsafe_torque_nm"] == 0.0

    suite = run_all_sensory_scenarios()
    assert suite["all_passed"] is True
    flags = suite["constitutional_flags"]
    assert flags["advisory_only"] is True
    assert flags["clinical_action_authorized"] is False
    assert flags["sentience_claimed"] is False
    assert flags["ai_branding_on_zoe"] is False


def test_m2_files_contain_zero_em_dashes() -> None:
    pkg_root = Path(__file__).resolve().parents[1]
    owned = [
        pkg_root / "src" / "zoe_cephalopod" / "sensory_optic_audio.py",
        pkg_root / "src" / "zoe_cephalopod" / "sensory_tactile_chem.py",
        pkg_root / "src" / "zoe_cephalopod" / "closed_loop_sim.py",
        pkg_root / "tests" / "test_sensory_and_reflexes.py",
    ]
    for path in owned:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Found U+2014 em dash in {path}"
