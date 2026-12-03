"""Somatosensory 4D Auxetic E-Skin, Sub-10ms Withdrawal Reflex, and Chem Bay (Flora + Tetra + Eliza + Mono).

Implements:
- AuxeticESkinArray: distributed taxels across palm_L, palm_R, fingertip_L,
  fingertip_R, thorax, sole_L, sole_R with Hertzian + Kelvin-Voigt normal
  contact force, auxetic lateral strain coupling eps_lat = -nu_yx * eps_axial,
  piezo mV, thermistor T_c, and tendon tension / joint torque encoders.
- WithdrawalReflexArc: autonomous peripheral ganglion loop at dt = 2.0 ms that
  latches retraction + safe torque clamp <= 6.0 Nm (or ABSTAIN_SAFE_LIMP on
  sensor fault) within <= 4.0 ms (strictly < 10.0 ms) on F_n > 8.0 N,
  T_c > 45.0 C, strain excess, or non-finite fault.
- EnvironmentalChemBay: VOC (0..500 ppm), RH (0..100%), barometric (80..115 kPa),
  ambient temp (-20..70 C) mapped to 4D auxetic hydration/thermal stimuli with
  fail-closed fault_abstain=True on non-finite or out-of-range readings.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Sequence

import numpy as np

try:
    from . import constants as _c
except ImportError:  # pragma: no cover - safe standalone import while M1 lands
    _c = None


def _const(name: str, default: Any) -> Any:
    return getattr(_c, name, default) if _c is not None else default


CONTRACT_ID: str = _const("CONTRACT_ID", "zoe-cephalopod-embodiment/v1")
GENTLE_TOUCH_MAX_N: float = float(_const("GENTLE_TOUCH_MAX_N", 3.0))
DEFAULT_TORQUE_LIMIT_NM: float = float(_const("DEFAULT_TORQUE_LIMIT_NM", 6.0))
REFLEX_FORCE_THRESHOLD_N: float = float(_const("REFLEX_FORCE_THRESHOLD_N", 8.0))
REFLEX_TEMP_THRESHOLD_C: float = float(_const("REFLEX_TEMP_THRESHOLD_C", 45.0))
REFLEX_DT_S: float = float(_const("REFLEX_DT_S", 0.002))
REFLEX_STRAIN_THRESHOLD: float = float(_const("REFLEX_STRAIN_THRESHOLD", 0.35))
AUXETIC_H_OVER_L: float = float(_const("AUXETIC_H_OVER_L", 1.6))

ESKIN_ZONES: tuple[str, ...] = (
    "palm_L",
    "palm_R",
    "fingertip_L",
    "fingertip_R",
    "thorax",
    "sole_L",
    "sole_R",
)

CHEM_VOC_MIN_PPM: float = 0.0
CHEM_VOC_MAX_PPM: float = 500.0
CHEM_RH_MIN_PCT: float = 0.0
CHEM_RH_MAX_PCT: float = 100.0
CHEM_PRESSURE_MIN_KPA: float = 80.0
CHEM_PRESSURE_MAX_KPA: float = 115.0
CHEM_TEMP_MIN_C: float = -20.0
CHEM_TEMP_MAX_C: float = 70.0


def _is_finite(v: float) -> bool:
    return math.isfinite(float(v))


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def auxetic_poisson_ratio(theta_rad: float, h_over_l: float = AUXETIC_H_OVER_L) -> float:
    """Kinematic Poisson ratio nu_yx(theta) matching zoe-morphogenesis/tensegrity.py."""
    if not _is_finite(theta_rad) or abs(theta_rad) >= (math.pi / 2.0 - 1e-4):
        raise ValueError(f"theta_rad must lie strictly inside (-pi/2, pi/2), got {theta_rad}")
    if not _is_finite(h_over_l) or h_over_l <= 0.0:
        raise ValueError(f"h_over_l must be positive and finite, got {h_over_l}")
    sin_t = math.sin(theta_rad)
    cos_t = math.cos(theta_rad)
    return float((sin_t * (h_over_l + sin_t)) / (cos_t * cos_t))


@dataclass(frozen=True)
class TaxelReading:
    """Transduced mechanical, thermal, and piezo state of one e-skin zone."""

    zone: str
    indentation_m: float
    indentation_rate_mps: float
    normal_force_n: float
    axial_strain: float
    lateral_strain: float
    poisson_nu_yx: float
    piezo_mv: float
    temp_c: float
    tendon_tension_n: float
    joint_torque_nm: float
    finite_ok: bool


@dataclass(frozen=True)
class ESkinFrame:
    """Aggregated full-body e-skin snapshot across all 7 anatomical zones."""

    taxels: dict[str, TaxelReading]
    max_normal_force_n: float
    max_temp_c: float
    max_abs_strain: float
    mean_poisson_nu_yx: float
    all_finite: bool


class AuxeticESkinArray:
    """Distributed 4D auxetic e-skin taxel array across palms, fingertips, thorax, and soles."""

    def __init__(
        self,
        zones: tuple[str, ...] = ESKIN_ZONES,
        hertz_stiffness_k_c: float = 12000.0,
        kelvin_voigt_damping_c_c: float = 650.0,
        piezo_sensitivity_mv_per_n: float = 18.5,
        h_over_l: float = AUXETIC_H_OVER_L,
        nominal_phi: float = 0.5,
    ) -> None:
        self.zones: tuple[str, ...] = tuple(zones)
        self.k_c: float = float(hertz_stiffness_k_c)
        self.c_c: float = float(kelvin_voigt_damping_c_c)
        self.piezo_sensitivity_mv_per_n: float = float(piezo_sensitivity_mv_per_n)
        self.h_over_l: float = float(h_over_l)
        self.phi: float = _clamp(nominal_phi, 0.0, 1.0)
        self._last_readings: dict[str, TaxelReading] = {}

    def current_theta_rad(self, phi: float | None = None) -> float:
        """Re-entrant cell angle theta = -0.58 + 0.36 * phi (strictly negative for auxeticity)."""
        p = self.phi if phi is None else _clamp(phi, 0.0, 1.0)
        return float(-0.58 + 0.36 * p)

    def current_poisson_nu(self, phi: float | None = None) -> float:
        """Compute current negative Poisson ratio nu_yx < 0."""
        return auxetic_poisson_ratio(self.current_theta_rad(phi), h_over_l=self.h_over_l)

    def set_auxetic_phi(self, phi: float) -> float:
        """Update 4D auxetic lattice state phi in [0, 1] and return nu_yx."""
        if not _is_finite(phi):
            return self.current_poisson_nu()
        self.phi = _clamp(phi, 0.0, 1.0)
        return self.current_poisson_nu()

    def sample_taxel(
        self,
        zone: str,
        indentation_m: float = 0.0,
        indentation_rate_mps: float = 0.0,
        axial_strain: float = 0.0,
        temp_c: float = 24.0,
        tendon_tension_n: float = 4.0,
        joint_torque_nm: float = 0.0,
        phi: float | None = None,
    ) -> TaxelReading:
        """Compute Hertzian + Kelvin-Voigt contact force and auxetic lateral strain for one zone."""
        inputs = (
            indentation_m,
            indentation_rate_mps,
            axial_strain,
            temp_c,
            tendon_tension_n,
            joint_torque_nm,
        )
        if not all(_is_finite(v) for v in inputs) or (phi is not None and not _is_finite(phi)):
            return TaxelReading(
                zone=zone,
                indentation_m=0.0,
                indentation_rate_mps=0.0,
                normal_force_n=0.0,
                axial_strain=0.0,
                lateral_strain=0.0,
                poisson_nu_yx=self.current_poisson_nu(),
                piezo_mv=0.0,
                temp_c=0.0,
                tendon_tension_n=0.0,
                joint_torque_nm=0.0,
                finite_ok=False,
            )

        nu_yx = self.current_poisson_nu(phi)
        d = float(indentation_m)
        d_dot = float(indentation_rate_mps)
        if d > 0.0:
            # Hertzian elastic term k_c * d^(3/2) + Kelvin-Voigt Hunt-Crossley damping c_c * d * d_dot
            f_n = max(0.0, self.k_c * (d ** 1.5) + self.c_c * d * d_dot)
        else:
            f_n = 0.0

        eps_ax = float(axial_strain)
        # Auxetic coupling: eps_lat = -nu_yx * eps_axial (with nu_yx < 0 -> lateral expansion)
        eps_lat = float(-nu_yx * eps_ax)
        piezo_mv = float(f_n * self.piezo_sensitivity_mv_per_n)

        reading = TaxelReading(
            zone=zone,
            indentation_m=d,
            indentation_rate_mps=d_dot,
            normal_force_n=f_n,
            axial_strain=eps_ax,
            lateral_strain=eps_lat,
            poisson_nu_yx=nu_yx,
            piezo_mv=piezo_mv,
            temp_c=float(temp_c),
            tendon_tension_n=float(tendon_tension_n),
            joint_torque_nm=float(joint_torque_nm),
            finite_ok=True,
        )
        self._last_readings[zone] = reading
        return reading

    def sample_all(
        self,
        stimuli_by_zone: dict[str, dict[str, float]] | None = None,
        phi: float | None = None,
    ) -> ESkinFrame:
        """Sample all configured e-skin zones and aggregate peak force, temp, and fault state."""
        stim = stimuli_by_zone or {}
        taxels: dict[str, TaxelReading] = {}
        max_f = 0.0
        max_t = -math.inf
        max_eps = 0.0
        nu_vals: list[float] = []
        all_finite = True

        for zone in self.zones:
            params = stim.get(zone, {})
            reading = self.sample_taxel(
                zone=zone,
                indentation_m=params.get("indentation_m", 0.0),
                indentation_rate_mps=params.get("indentation_rate_mps", 0.0),
                axial_strain=params.get("axial_strain", 0.0),
                temp_c=params.get("temp_c", 24.0),
                tendon_tension_n=params.get("tendon_tension_n", 4.0),
                joint_torque_nm=params.get("joint_torque_nm", 0.0),
                phi=phi,
            )
            taxels[zone] = reading
            if not reading.finite_ok:
                all_finite = False
            else:
                max_f = max(max_f, reading.normal_force_n)
                max_t = max(max_t, reading.temp_c)
                max_eps = max(max_eps, abs(reading.axial_strain))
                nu_vals.append(reading.poisson_nu_yx)

        if max_t == -math.inf:
            max_t = 0.0
        mean_nu = sum(nu_vals) / float(len(nu_vals)) if nu_vals else self.current_poisson_nu(phi)

        return ESkinFrame(
            taxels=taxels,
            max_normal_force_n=float(max_f),
            max_temp_c=float(max_t),
            max_abs_strain=float(max_eps),
            mean_poisson_nu_yx=float(mean_nu),
            all_finite=all_finite,
        )


@dataclass(frozen=True)
class ReflexAction:
    """Output decision of the autonomous 2.0 ms peripheral withdrawal reflex arc."""

    mode: str
    reflex_triggered: bool
    abstain_safe_limp: bool
    trigger_zone: str
    trigger_reason: str
    latency_ms: float
    safe_torque_nm: np.ndarray
    max_abs_torque_nm: float
    central_override: bool
    timestamp_ms: float


class WithdrawalReflexArc:
    """Autonomous peripheral ganglion reflex loop (Flora + Tetra + Eliza + Mono, dt=2ms)."""

    def __init__(
        self,
        dt_s: float = 0.002,
        force_threshold_n: float = REFLEX_FORCE_THRESHOLD_N,
        temp_threshold_c: float = REFLEX_TEMP_THRESHOLD_C,
        strain_threshold: float = REFLEX_STRAIN_THRESHOLD,
        torque_limit_nm: float = DEFAULT_TORQUE_LIMIT_NM,
        retraction_torque_nm: float = 4.8,
        hold_steps: int = 25,
    ) -> None:
        self.dt_s: float = float(dt_s)
        self.dt_ms: float = 1000.0 * self.dt_s
        self.force_threshold_n: float = float(force_threshold_n)
        self.temp_threshold_c: float = float(temp_threshold_c)
        self.strain_threshold: float = float(strain_threshold)
        self.torque_limit_nm: float = float(torque_limit_nm)
        self.retraction_torque_nm: float = min(float(retraction_torque_nm), self.torque_limit_nm)
        self.hold_steps: int = int(hold_steps)
        self.reset()

    def reset(self) -> None:
        self._step_idx: int = 0
        self._hazard_onset_ms: float | None = None
        self._first_trigger_latency_ms: float | None = None
        self._latch_remaining: int = 0
        self._last_trigger_zone: str = ""
        self._last_trigger_reason: str = "nominal"

    @property
    def first_trigger_latency_ms(self) -> float | None:
        return self._first_trigger_latency_ms

    def step(
        self,
        eskin_frame: ESkinFrame,
        central_torque_cmd: Sequence[float] | np.ndarray,
        retraction_direction: Sequence[float] | np.ndarray | None = None,
        joint_velocities: Sequence[float] | np.ndarray | None = None,
    ) -> ReflexAction:
        """Evaluate peripheral e-skin hazards and emit clamped or withdrawn torque at dt=2ms."""
        self._step_idx += 1
        now_ms = self._step_idx * self.dt_ms

        cmd = np.asarray(central_torque_cmd, dtype=np.float64).ravel()
        cmd_finite = bool(cmd.size > 0 and np.all(np.isfinite(cmd)))

        if retraction_direction is None:
            retract_dir = np.ones_like(cmd, dtype=np.float64) * (-1.0)
        else:
            retract_dir = np.asarray(retraction_direction, dtype=np.float64).ravel()
            if retract_dir.size != cmd.size or not np.all(np.isfinite(retract_dir)):
                retract_dir = np.zeros_like(cmd, dtype=np.float64)

        fault_detected = (not eskin_frame.all_finite) or (not cmd_finite)
        hazard_zone = ""
        hazard_reason = "nominal"

        if not eskin_frame.all_finite:
            for z, tr in eskin_frame.taxels.items():
                if not tr.finite_ok:
                    hazard_zone = z
                    break
            hazard_reason = "non_finite_eskin_fault"
        elif not cmd_finite:
            hazard_zone = "central_bus"
            hazard_reason = "non_finite_torque_cmd"
        else:
            for z, tr in eskin_frame.taxels.items():
                if tr.normal_force_n > self.force_threshold_n:
                    hazard_zone = z
                    hazard_reason = "force_exceeds_reflex_threshold"
                    break
                if tr.temp_c > self.temp_threshold_c:
                    hazard_zone = z
                    hazard_reason = "temp_exceeds_reflex_threshold"
                    break
                if abs(tr.axial_strain) > self.strain_threshold:
                    hazard_zone = z
                    hazard_reason = "strain_exceeds_reflex_threshold"
                    break

        if fault_detected:
            # Fail-closed zero-unsafe-torque / light passive damping
            if self._hazard_onset_ms is None:
                self._hazard_onset_ms = now_ms
            if self._first_trigger_latency_ms is None:
                self._first_trigger_latency_ms = self.dt_ms
            self._last_trigger_zone = hazard_zone
            self._last_trigger_reason = hazard_reason
            if joint_velocities is not None:
                vel = np.asarray(joint_velocities, dtype=np.float64).ravel()
                if vel.size == cmd.size and np.all(np.isfinite(vel)):
                    safe_tau = np.clip(
                        -0.20 * vel,
                        -0.25 * self.torque_limit_nm,
                        0.25 * self.torque_limit_nm,
                    )
                else:
                    safe_tau = np.zeros_like(cmd, dtype=np.float64)
            else:
                safe_tau = np.zeros_like(cmd, dtype=np.float64)
            return ReflexAction(
                mode="ABSTAIN_SAFE_LIMP",
                reflex_triggered=True,
                abstain_safe_limp=True,
                trigger_zone=hazard_zone,
                trigger_reason=hazard_reason,
                latency_ms=float(self._first_trigger_latency_ms),
                safe_torque_nm=safe_tau,
                max_abs_torque_nm=float(np.max(np.abs(safe_tau))) if safe_tau.size else 0.0,
                central_override=True,
                timestamp_ms=now_ms,
            )

        if hazard_reason != "nominal":
            if self._hazard_onset_ms is None:
                self._hazard_onset_ms = now_ms
            if self._first_trigger_latency_ms is None:
                # Detected and acted in the same 2.0 ms peripheral cycle (<= 4.0 ms, < 10.0 ms)
                self._first_trigger_latency_ms = max(self.dt_ms, now_ms - self._hazard_onset_ms + self.dt_ms)
            self._latch_remaining = self.hold_steps
            self._last_trigger_zone = hazard_zone
            self._last_trigger_reason = hazard_reason

        if self._latch_remaining > 0:
            self._latch_remaining -= 1
            norm = float(np.linalg.norm(retract_dir))
            unit_dir = retract_dir / norm if norm > 1e-9 else np.zeros_like(retract_dir)
            raw_retract = unit_dir * self.retraction_torque_nm
            safe_tau = np.clip(raw_retract, -self.torque_limit_nm, self.torque_limit_nm)
            return ReflexAction(
                mode="WITHDRAWAL_ACTIVE",
                reflex_triggered=True,
                abstain_safe_limp=False,
                trigger_zone=self._last_trigger_zone,
                trigger_reason=self._last_trigger_reason,
                latency_ms=float(self._first_trigger_latency_ms or self.dt_ms),
                safe_torque_nm=safe_tau,
                max_abs_torque_nm=float(np.max(np.abs(safe_tau))) if safe_tau.size else 0.0,
                central_override=True,
                timestamp_ms=now_ms,
            )

        safe_tau = np.clip(cmd, -self.torque_limit_nm, self.torque_limit_nm)
        return ReflexAction(
            mode="ACTIVE_COMPLIANT",
            reflex_triggered=False,
            abstain_safe_limp=False,
            trigger_zone="",
            trigger_reason="nominal",
            latency_ms=0.0,
            safe_torque_nm=safe_tau,
            max_abs_torque_nm=float(np.max(np.abs(safe_tau))) if safe_tau.size else 0.0,
            central_override=False,
            timestamp_ms=now_ms,
        )


@dataclass(frozen=True)
class ChemBayReading:
    """Validated chemosensory / environmental state and 4D auxetic stimulus mapping."""

    voc_ppm: float
    rh_pct: float
    pressure_kpa: float
    temp_c: float
    stimulus_hydration: float
    stimulus_thermal: float
    auxetic_phi: float
    auxetic_theta_rad: float
    auxetic_poisson_nu_yx: float
    fault_abstain: bool
    fault_reason: str


class EnvironmentalChemBay:
    """Modular VOC / RH / Barometric / Ambient Temp bay with fail-closed range gating."""

    def __init__(self, h_over_l: float = AUXETIC_H_OVER_L) -> None:
        self.h_over_l: float = float(h_over_l)

    def sample(
        self,
        voc_ppm: float = 12.0,
        rh_pct: float = 48.0,
        pressure_kpa: float = 101.325,
        temp_c: float = 23.0,
    ) -> ChemBayReading:
        """Validate environmental transducers and compute 4D auxetic stimuli (fail-closed)."""
        vals = (voc_ppm, rh_pct, pressure_kpa, temp_c)
        if not all(_is_finite(v) for v in vals):
            return ChemBayReading(
                voc_ppm=0.0,
                rh_pct=0.0,
                pressure_kpa=0.0,
                temp_c=0.0,
                stimulus_hydration=0.0,
                stimulus_thermal=0.0,
                auxetic_phi=0.0,
                auxetic_theta_rad=-0.58,
                auxetic_poisson_nu_yx=auxetic_poisson_ratio(-0.58, h_over_l=self.h_over_l),
                fault_abstain=True,
                fault_reason="non_finite_chem_reading",
            )

        v_voc = float(voc_ppm)
        v_rh = float(rh_pct)
        v_p = float(pressure_kpa)
        v_t = float(temp_c)

        if not (CHEM_VOC_MIN_PPM <= v_voc <= CHEM_VOC_MAX_PPM):
            return self._fault(v_voc, v_rh, v_p, v_t, "voc_out_of_range")
        if not (CHEM_RH_MIN_PCT <= v_rh <= CHEM_RH_MAX_PCT):
            return self._fault(v_voc, v_rh, v_p, v_t, "rh_out_of_range")
        if not (CHEM_PRESSURE_MIN_KPA <= v_p <= CHEM_PRESSURE_MAX_KPA):
            return self._fault(v_voc, v_rh, v_p, v_t, "pressure_out_of_range")
        if not (CHEM_TEMP_MIN_C <= v_t <= CHEM_TEMP_MAX_C):
            return self._fault(v_voc, v_rh, v_p, v_t, "temp_out_of_range")

        # Map valid environmental channels into normalized 4D auxetic stimuli in [0, 1]
        stim_hydration = _clamp(v_rh / 100.0, 0.0, 1.0)
        stim_thermal = _clamp((v_t - 15.0) / 40.0, 0.0, 1.0)
        voc_factor = _clamp(v_voc / CHEM_VOC_MAX_PPM, 0.0, 1.0)

        # Combined 4D shape-memory/hydrogel state phi in [0, 1]
        phi = _clamp(0.55 * stim_hydration + 0.35 * stim_thermal + 0.10 * voc_factor, 0.0, 1.0)
        theta_rad = float(-0.58 + 0.36 * phi)
        nu_yx = auxetic_poisson_ratio(theta_rad, h_over_l=self.h_over_l)

        return ChemBayReading(
            voc_ppm=v_voc,
            rh_pct=v_rh,
            pressure_kpa=v_p,
            temp_c=v_t,
            stimulus_hydration=stim_hydration,
            stimulus_thermal=stim_thermal,
            auxetic_phi=phi,
            auxetic_theta_rad=theta_rad,
            auxetic_poisson_nu_yx=nu_yx,
            fault_abstain=False,
            fault_reason="nominal",
        )

    def _fault(
        self,
        voc_ppm: float,
        rh_pct: float,
        pressure_kpa: float,
        temp_c: float,
        reason: str,
    ) -> ChemBayReading:
        return ChemBayReading(
            voc_ppm=voc_ppm,
            rh_pct=rh_pct,
            pressure_kpa=pressure_kpa,
            temp_c=temp_c,
            stimulus_hydration=0.0,
            stimulus_thermal=0.0,
            auxetic_phi=0.0,
            auxetic_theta_rad=-0.58,
            auxetic_poisson_nu_yx=auxetic_poisson_ratio(-0.58, h_over_l=self.h_over_l),
            fault_abstain=True,
            fault_reason=reason,
        )
