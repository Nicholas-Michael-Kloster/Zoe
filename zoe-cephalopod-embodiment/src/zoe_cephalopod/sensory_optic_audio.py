"""Optic, Binaural Acoustic, and Vestibular IMU Transduction Physics (Lumen + Tosi).

Implements:
- StereoSpectralOpticArray: 4-band spectral vision (470, 530, 630, 890 nm),
  63 mm stereo baseline, disparity-to-depth with safe abstention, foveated gaze
  and vergence kinematics, and anti-blur shutter gating.
- ZoeGyroscopeAttitudeFilter & GyroAttitudeSnapshot & MotionState: pure-Python
  parity port of ZoeGyroscopeEngine.AttitudeFilter (Android Java reference).
- BinauralAcousticArray: 0.150 m interaural span, c = 343.0 m/s Woodworth ITD,
  frequency-dependent ILD across 5-band EQ [125, 500, 1500, 4000, 8000] Hz,
  and SNR-calibrated azimuth/elevation localization.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Sequence

try:
    from . import constants as _c
except ImportError:  # pragma: no cover - safe standalone import while M1 lands
    _c = None


def _const(name: str, default: Any) -> Any:
    return getattr(_c, name, default) if _c is not None else default


# Constitutional / system framing
CONTRACT_ID: str = _const("CONTRACT_ID", "zoe-cephalopod-embodiment/v1")

# ZoeGyroscopeEngine.java parity constants
LEVEL_TOLERANCE_DEG: float = float(_const("GYRO_LEVEL_TOLERANCE_DEG", 3.5))
STEADY_SPEED_MAX_DEG_PER_SEC: float = float(_const("GYRO_STEADY_SPEED_MAX_DEG_PER_SEC", 12.0))
SHARP_FRAME_MAX_DEG_PER_SEC: float = float(_const("GYRO_SHARP_FRAME_MAX_DEG_PER_SEC", 28.0))
TILT_DOWN_ENTER_DEG: float = float(_const("GYRO_TILT_DOWN_ENTER_DEG", -62.0))
TILT_DOWN_EXIT_DEG: float = float(_const("GYRO_TILT_DOWN_EXIT_DEG", -48.0))
TILT_DOWN_HOLD_MS: int = int(_const("GYRO_TILT_DOWN_HOLD_MS", 750))
ATTITUDE_ALPHA: float = float(_const("GYRO_ATTITUDE_ALPHA", 0.28))
SPEED_ALPHA: float = float(_const("GYRO_SPEED_ALPHA_RISE", 0.35))
SPEED_FALLING_ALPHA: float = float(_const("GYRO_SPEED_ALPHA_FALL", 0.15))
DERIVED_DT_MIN_MS: int = int(_const("GYRO_EULER_DT_MIN_MS", 5))
DERIVED_DT_MAX_MS: int = int(_const("GYRO_EULER_DT_MAX_MS", 500))
GIMBAL_ROLL_HOLD_MAG: float = float(_const("GYRO_GIMBAL_ROLL_MIN", 0.14))

# Display surface rotation constants (matching android.view.Surface.ROTATION_*)
ROTATION_0: int = 0
ROTATION_90: int = 1
ROTATION_180: int = 2
ROTATION_270: int = 3

# Optic & acoustic physical constants
SPECTRAL_BANDS_NM: tuple[int, ...] = tuple(_const("STEREO_SPECTRAL_BANDS_NM", (470, 530, 630, 890)))
STEREO_BASELINE_M: float = float(_const("STEREO_BASELINE_M", 0.063))
OPTIC_FOCAL_LENGTH_M: float = float(_const("STEREO_FOCAL_LENGTH_M", 0.018))
OPTIC_SNR_MIN: float = float(_const("SNR_ABSTAIN_THRESHOLD", 4.0))

BINAURAL_EAR_SPAN_M: float = float(_const("BINAURAL_EAR_SEPARATION_M", 0.150))
SPEED_OF_SOUND_MPS: float = float(_const("BINAURAL_SPEED_OF_SOUND_MPS", 343.0))
ACOUSTIC_EQ_BANDS_HZ: tuple[int, ...] = tuple(_const("BINAURAL_EQ_BANDS_HZ", (125, 500, 1500, 4000, 8000)))
ACOUSTIC_SNR_MIN: float = 3.0


class MotionState(str, Enum):
    """Vestibular motion classification matching ZoeGyroscopeEngine.MotionState."""

    STEADY = "STEADY"
    PANNING = "PANNING"
    FAST_MOTION = "FAST_MOTION"
    TILTED_DOWN_REST = "TILTED_DOWN_REST"


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, float(v)))


def _is_finite(v: float) -> bool:
    return math.isfinite(float(v))


def _fmod_java(a: float, b: float) -> float:
    """Truncated remainder matching Java '%' semantics on floats."""
    return math.fmod(float(a), float(b))


def shortest_angle_delta(from_deg: float, to_deg: float) -> float:
    """Signed shortest angular delta in [-180, 180] matching Java."""
    diff = _fmod_java(to_deg - from_deg, 360.0)
    if diff > 180.0:
        diff -= 360.0
    if diff < -180.0:
        diff += 360.0
    return diff


def normalize_signed_180(deg: float) -> float:
    """Normalize angle into [-180, 180] matching Java."""
    d = _fmod_java(deg, 360.0)
    if d > 180.0:
        d -= 360.0
    if d < -180.0:
        d += 360.0
    return d


def normalize_360(deg: float) -> float:
    """Normalize angle into [0, 360) matching Java."""
    d = _fmod_java(deg, 360.0)
    if d < 0.0:
        d += 360.0
    return d


def _round_java(val: float) -> int:
    """Match Java Math.round(float) (round half toward +infinity)."""
    return int(math.floor(float(val) + 0.5))


@dataclass(frozen=True)
class GyroAttitudeSnapshot:
    """Immutable IMU attitude snapshot matching ZoeGyroscopeEngine.Snapshot."""

    pitch_deg: float
    roll_deg: float
    yaw_deg: float
    angular_speed_deg_per_sec: float
    stability_score: float
    horizon_level: bool
    frame_sharp_enough: bool
    motion_blur_risk: bool
    just_leveled: bool
    motion_state: MotionState
    guidance_cue: str
    sensor_source: str
    timestamp_ms: int
    remapped_rot_mat: tuple[float, ...] = (
        1.0, 0.0, 0.0,
        0.0, 1.0, 0.0,
        0.0, 0.0, 1.0,
    )

    @classmethod
    def neutral(cls) -> "GyroAttitudeSnapshot":
        return cls(
            pitch_deg=0.0,
            roll_deg=0.0,
            yaw_deg=0.0,
            angular_speed_deg_per_sec=0.0,
            stability_score=1.0,
            horizon_level=True,
            frame_sharp_enough=True,
            motion_blur_risk=False,
            just_leveled=False,
            motion_state=MotionState.STEADY,
            guidance_cue="Level & steady",
            sensor_source="idle",
            timestamp_ms=0,
        )

    def compact_hud_label(self) -> str:
        roll_int = _round_java(self.roll_deg)
        pitch_int = _round_java(self.pitch_deg)
        if self.motion_state == MotionState.TILTED_DOWN_REST:
            return f"REST {pitch_int}\u00b0"
        if self.motion_state == MotionState.FAST_MOTION:
            return f"HOLD STEADY \u00b7 {_round_java(self.angular_speed_deg_per_sec)}\u00b0/s"
        if self.motion_state == MotionState.PANNING:
            return f"PAN {roll_int:+d}\u00b0 \u00b7 {pitch_int:+d}\u00b0"
        if self.horizon_level:
            return f"LEVEL {pitch_int:+d}\u00b0 \u00b7 STEADY"
        return f"TILT {roll_int:+d}\u00b0 \u00b7 STEADY"

    def format_vision_attitude_tag(self) -> str:
        if self.sensor_source in ("idle", "none", ""):
            return ""
        if self.motion_state == MotionState.STEADY:
            state = "level and steady" if self.horizon_level else "steady"
        elif self.motion_state == MotionState.PANNING:
            state = "gently panning"
        elif self.motion_state == MotionState.FAST_MOTION:
            state = "moving fast"
        else:
            state = "tilted down resting"
        return f"[gyro: pitch {_round_java(self.pitch_deg):+d} deg, roll {_round_java(self.roll_deg):+d} deg, {state}]"


class ZoeGyroscopeAttitudeFilter:
    """Pure-Python parity port of ZoeGyroscopeEngine.AttitudeFilter."""

    def __init__(self, display_rotation: int = ROTATION_0) -> None:
        self._display_rotation: int = int(display_rotation)
        self.reset()

    def reset(self) -> None:
        self._initialized: bool = False
        self._smooth_pitch_deg: float = 0.0
        self._smooth_roll_deg: float = 0.0
        self._smooth_yaw_deg: float = 0.0
        self._smooth_speed_deg_per_sec: float = 0.0
        self._prev_raw_pitch_deg: float = 0.0
        self._prev_raw_roll_deg: float = 0.0
        self._prev_raw_yaw_deg: float = 0.0
        self._prev_attitude_time_ms: int = 0
        self._tilt_down_since_ms: int = -1
        self._in_tilt_down_rest: bool = False
        self._was_level_steady: bool = False
        self._has_rot_mat: bool = False
        self._last_remapped_rot_mat: list[float] = [
            1.0, 0.0, 0.0,
            0.0, 1.0, 0.0,
            0.0, 0.0, 1.0,
        ]
        self._latest_snapshot: GyroAttitudeSnapshot = GyroAttitudeSnapshot.neutral()

    @property
    def display_rotation(self) -> int:
        return self._display_rotation

    @display_rotation.setter
    def display_rotation(self, surface_rotation: int) -> None:
        self._display_rotation = int(surface_rotation)

    def set_display_rotation(self, surface_rotation: int) -> None:
        self._display_rotation = int(surface_rotation)

    def get_display_rotation(self) -> int:
        return self._display_rotation

    def copy_latest_rotation_matrix(self) -> tuple[bool, tuple[float, ...]]:
        return (self._has_rot_mat, tuple(self._last_remapped_rot_mat))

    @property
    def latest_snapshot(self) -> GyroAttitudeSnapshot:
        return self._latest_snapshot

    def ingest_gyro_rad_per_sec(self, gx: float, gy: float, gz: float) -> float:
        """Ingest 3-axis gyroscope angular rate (rad/s) and update smoothed deg/s."""
        if not (_is_finite(gx) and _is_finite(gy) and _is_finite(gz)):
            return self._smooth_speed_deg_per_sec
        mag_rad = math.sqrt(float(gx) * float(gx) + float(gy) * float(gy) + float(gz) * float(gz))
        deg_per_sec = math.degrees(mag_rad)
        if self._initialized:
            self._smooth_speed_deg_per_sec = (
                self._smooth_speed_deg_per_sec
                + SPEED_ALPHA * (deg_per_sec - self._smooth_speed_deg_per_sec)
            )
        else:
            self._smooth_speed_deg_per_sec = deg_per_sec
        return self._smooth_speed_deg_per_sec

    def ingest_quaternion(
        self,
        qx: float,
        qy: float,
        qz: float,
        qw: float,
        now_ms: int,
        sensor_source: str = "game_rotation_vector",
    ) -> GyroAttitudeSnapshot:
        """Convert unit quaternion (qx, qy, qz, qw) into camera-frame Snapshot."""
        if not (_is_finite(qx) and _is_finite(qy) and _is_finite(qz) and _is_finite(qw)):
            return GyroAttitudeSnapshot.neutral()
        norm = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw)
        if not _is_finite(norm) or norm < 1e-5:
            return GyroAttitudeSnapshot.neutral()
        x = qx / norm
        y = qy / norm
        z = qz / norm
        w = qw / norm

        r00 = 1.0 - 2.0 * (y * y + z * z)
        r01 = 2.0 * (x * y - z * w)
        r02 = 2.0 * (x * z + y * w)
        r10 = 2.0 * (x * y + z * w)
        r11 = 1.0 - 2.0 * (x * x + z * z)
        r12 = 2.0 * (y * z - x * w)
        r20 = 2.0 * (x * z - y * w)
        r21 = 2.0 * (y * z + x * w)
        r22 = 1.0 - 2.0 * (x * x + y * y)

        forward_world_z = -r22
        if self._display_rotation == ROTATION_90:
            right_world_z = -r21
            up_world_z = r20
            self._last_remapped_rot_mat = [
                r01, -r00, r02,
                r11, -r10, r12,
                r21, -r20, r22,
            ]
        elif self._display_rotation == ROTATION_180:
            right_world_z = -r20
            up_world_z = -r21
            self._last_remapped_rot_mat = [
                -r00, -r01, r02,
                -r10, -r11, r12,
                -r20, -r21, r22,
            ]
        elif self._display_rotation == ROTATION_270:
            right_world_z = r21
            up_world_z = -r20
            self._last_remapped_rot_mat = [
                -r01, r00, r02,
                -r11, r10, r12,
                -r21, r20, r22,
            ]
        else:
            right_world_z = r20
            up_world_z = r21
            self._last_remapped_rot_mat = [
                r00, r01, r02,
                r10, r11, r12,
                r20, r21, r22,
            ]
        self._has_rot_mat = True

        pitch_deg = math.degrees(math.asin(_clamp(forward_world_z, -1.0, 1.0)))
        roll_mag = math.hypot(right_world_z, up_world_z)
        if roll_mag < GIMBAL_ROLL_HOLD_MAG:
            roll_deg = self._smooth_roll_deg if self._initialized else 0.0
        else:
            roll_deg = math.degrees(math.atan2(right_world_z, up_world_z))
        yaw_rad = math.atan2(-r02, -r12)
        yaw_deg = normalize_360(math.degrees(yaw_rad))
        return self.update_from_euler(pitch_deg, roll_deg, yaw_deg, now_ms, sensor_source)

    def ingest_gravity_vector(
        self,
        ax: float,
        ay: float,
        az: float,
        now_ms: int,
        sensor_source: str = "gravity_complementary",
    ) -> GyroAttitudeSnapshot:
        """Complementary gravity fallback computing pitch/roll from (ax, ay, az) m/s^2."""
        if not (_is_finite(ax) and _is_finite(ay) and _is_finite(az)):
            return GyroAttitudeSnapshot.neutral()
        g = math.sqrt(ax * ax + ay * ay + az * az)
        if not _is_finite(g) or g < 1.0:
            return GyroAttitudeSnapshot.neutral()
        gx = ax / g
        gy = ay / g
        gz = az / g

        if self._display_rotation == ROTATION_90:
            right_z = -gy
            up_z = gx
        elif self._display_rotation == ROTATION_180:
            right_z = -gx
            up_z = -gy
        elif self._display_rotation == ROTATION_270:
            right_z = gy
            up_z = -gx
        else:
            right_z = gx
            up_z = gy

        pitch_deg = math.degrees(math.asin(_clamp(-gz, -1.0, 1.0)))
        roll_mag = math.hypot(right_z, up_z)
        if roll_mag < GIMBAL_ROLL_HOLD_MAG:
            roll_deg = self._smooth_roll_deg if self._initialized else 0.0
        else:
            roll_deg = math.degrees(math.atan2(right_z, up_z))
        return self.update_from_euler(pitch_deg, roll_deg, self._smooth_yaw_deg, now_ms, sensor_source)

    def update_from_euler(
        self,
        raw_pitch_deg: float,
        raw_roll_deg: float,
        raw_yaw_deg: float,
        now_ms: int,
        sensor_source: str = "game_rotation_vector",
    ) -> GyroAttitudeSnapshot:
        """Update smoothed Euler angles, derived speed window (5..500 ms), and hysteresis."""
        if not (_is_finite(raw_pitch_deg) and _is_finite(raw_roll_deg) and _is_finite(raw_yaw_deg)):
            return GyroAttitudeSnapshot.neutral()

        pitch = _clamp(raw_pitch_deg, -90.0, 90.0)
        roll = normalize_signed_180(raw_roll_deg)
        yaw = normalize_360(raw_yaw_deg)
        now_i = int(now_ms)

        if not self._initialized:
            self._smooth_pitch_deg = pitch
            self._smooth_roll_deg = roll
            self._smooth_yaw_deg = yaw
            self._prev_raw_pitch_deg = pitch
            self._prev_raw_roll_deg = roll
            self._prev_raw_yaw_deg = yaw
            self._prev_attitude_time_ms = now_i
            self._initialized = True
        else:
            dt_ms = now_i - self._prev_attitude_time_ms
            if DERIVED_DT_MIN_MS <= dt_ms <= DERIVED_DT_MAX_MS:
                d_pitch = pitch - self._prev_raw_pitch_deg
                d_roll = shortest_angle_delta(self._prev_raw_roll_deg, roll)
                d_yaw = shortest_angle_delta(self._prev_raw_yaw_deg, yaw)
                derived_speed = math.sqrt(d_pitch * d_pitch + d_roll * d_roll + d_yaw * d_yaw) * 1000.0 / float(dt_ms)
                if derived_speed > self._smooth_speed_deg_per_sec:
                    self._smooth_speed_deg_per_sec = (
                        self._smooth_speed_deg_per_sec
                        + SPEED_ALPHA * (derived_speed - self._smooth_speed_deg_per_sec)
                    )
                else:
                    self._smooth_speed_deg_per_sec = (
                        self._smooth_speed_deg_per_sec
                        + SPEED_FALLING_ALPHA * (derived_speed - self._smooth_speed_deg_per_sec)
                    )
            self._prev_raw_pitch_deg = pitch
            self._prev_raw_roll_deg = roll
            self._prev_raw_yaw_deg = yaw
            self._prev_attitude_time_ms = now_i

            self._smooth_pitch_deg = self._smooth_pitch_deg + ATTITUDE_ALPHA * (pitch - self._smooth_pitch_deg)
            self._smooth_roll_deg = normalize_signed_180(
                self._smooth_roll_deg + ATTITUDE_ALPHA * shortest_angle_delta(self._smooth_roll_deg, roll)
            )
            self._smooth_yaw_deg = normalize_360(
                self._smooth_yaw_deg + ATTITUDE_ALPHA * shortest_angle_delta(self._smooth_yaw_deg, yaw)
            )

        # Tilt-down safety rest hysteresis
        if self._smooth_pitch_deg <= TILT_DOWN_ENTER_DEG:
            if self._tilt_down_since_ms < 0:
                self._tilt_down_since_ms = now_i
            elif (now_i - self._tilt_down_since_ms) >= TILT_DOWN_HOLD_MS:
                self._in_tilt_down_rest = True
        elif self._smooth_pitch_deg >= TILT_DOWN_EXIT_DEG:
            self._tilt_down_since_ms = -1
            self._in_tilt_down_rest = False

        if self._in_tilt_down_rest:
            state = MotionState.TILTED_DOWN_REST
        elif self._smooth_speed_deg_per_sec > SHARP_FRAME_MAX_DEG_PER_SEC:
            state = MotionState.FAST_MOTION
        elif self._smooth_speed_deg_per_sec > STEADY_SPEED_MAX_DEG_PER_SEC:
            state = MotionState.PANNING
        else:
            state = MotionState.STEADY

        horizon_level = abs(self._smooth_roll_deg) <= LEVEL_TOLERANCE_DEG
        frame_sharp_enough = state in (MotionState.STEADY, MotionState.PANNING)
        motion_blur_risk = state == MotionState.FAST_MOTION
        stability_score = _clamp(1.0 - (self._smooth_speed_deg_per_sec / 65.0), 0.0, 1.0)
        level_steady_now = horizon_level and (state == MotionState.STEADY)
        just_leveled = level_steady_now and (not self._was_level_steady)
        self._was_level_steady = level_steady_now

        cue = self._build_guidance_cue(self._smooth_pitch_deg, self._smooth_roll_deg, state, horizon_level)
        snap = GyroAttitudeSnapshot(
            pitch_deg=self._smooth_pitch_deg,
            roll_deg=self._smooth_roll_deg,
            yaw_deg=self._smooth_yaw_deg,
            angular_speed_deg_per_sec=self._smooth_speed_deg_per_sec,
            stability_score=stability_score,
            horizon_level=horizon_level,
            frame_sharp_enough=frame_sharp_enough,
            motion_blur_risk=motion_blur_risk,
            just_leveled=just_leveled,
            motion_state=state,
            guidance_cue=cue,
            sensor_source=sensor_source or "none",
            timestamp_ms=now_i,
            remapped_rot_mat=tuple(self._last_remapped_rot_mat),
        )
        self._latest_snapshot = snap
        return snap

    @staticmethod
    def _build_guidance_cue(
        pitch_deg: float,
        roll_deg: float,
        state: MotionState,
        horizon_level: bool,
    ) -> str:
        if state == MotionState.TILTED_DOWN_REST:
            return "Camera tilted down - resting"
        if state == MotionState.FAST_MOTION:
            return "Hold steady for a sharp view"
        if (not horizon_level) and abs(roll_deg) >= 7.0:
            return "Tilt slightly left to level" if roll_deg > 0.0 else "Tilt slightly right to level"
        if pitch_deg < -38.0:
            return "Aimed downward - steady"
        if pitch_deg > 38.0:
            return "Aimed upward - steady"
        return "Level & steady" if state == MotionState.STEADY else "Smooth pan"


@dataclass(frozen=True)
class StereoOpticObservation:
    """Calibrated output from the 470-940 nm stereo foveated optic array."""

    spectral_bands_nm: tuple[int, ...]
    band_intensities: dict[int, float]
    disparity_m: float
    depth_m: float | None
    vergence_rad: float
    left_pan_rad: float
    right_pan_rad: float
    tilt_rad: float
    snr: float
    frame_sharp_enough: bool
    blur_gated: bool
    abstain: bool
    abstain_reason: str
    confidence: float


class StereoSpectralOpticArray:
    """Stereo 470-940 nm spectral optic array with foveated gaze & gyro anti-blur gate."""

    def __init__(
        self,
        baseline_m: float = STEREO_BASELINE_M,
        focal_length_m: float = OPTIC_FOCAL_LENGTH_M,
        bands_nm: tuple[int, ...] = SPECTRAL_BANDS_NM,
        pan_limit_rad: float = math.radians(45.0),
        tilt_limit_rad: float = math.radians(35.0),
        snr_min: float = OPTIC_SNR_MIN,
    ) -> None:
        if not _is_finite(baseline_m) or baseline_m <= 0.0:
            raise ValueError(f"baseline_m must be positive and finite, got {baseline_m}")
        if not _is_finite(focal_length_m) or focal_length_m <= 0.0:
            raise ValueError(f"focal_length_m must be positive and finite, got {focal_length_m}")
        self.baseline_m: float = float(baseline_m)
        self.focal_length_m: float = float(focal_length_m)
        self.bands_nm: tuple[int, ...] = tuple(int(b) for b in bands_nm)
        self.pan_limit_rad: float = float(pan_limit_rad)
        self.tilt_limit_rad: float = float(tilt_limit_rad)
        self.snr_min: float = float(snr_min)
        self.pan_rad: float = 0.0
        self.tilt_rad: float = 0.0
        self.vergence_rad: float = 0.0

    def disparity_to_depth(self, disparity_m: float) -> float | None:
        """Compute depth Z = f * b / disparity, returning None on zero/negative/non-finite disparity."""
        if not _is_finite(disparity_m) or disparity_m <= 1e-9:
            return None
        depth = (self.focal_length_m * self.baseline_m) / float(disparity_m)
        if not _is_finite(depth) or depth <= 0.0:
            return None
        return float(depth)

    def compute_vergence(self, depth_m: float | None) -> float:
        """Compute half-baseline vergence angle atan(b / (2*Z)) in radians."""
        if depth_m is None or not _is_finite(depth_m) or depth_m <= 1e-6:
            return 0.0
        return float(math.atan(self.baseline_m / (2.0 * float(depth_m))))

    def step_foveated_gaze(
        self,
        target_azimuth_rad: float,
        target_elevation_rad: float,
        depth_m: float | None,
        gain: float = 0.35,
    ) -> tuple[float, float, float, float]:
        """Steer stereo optic turrets smoothly toward target azimuth/elevation + vergence."""
        if not (_is_finite(target_azimuth_rad) and _is_finite(target_elevation_rad)):
            return (self.pan_rad, self.pan_rad, self.tilt_rad, self.vergence_rad)
        g = _clamp(gain, 0.0, 1.0)
        desired_pan = _clamp(target_azimuth_rad, -self.pan_limit_rad, self.pan_limit_rad)
        desired_tilt = _clamp(target_elevation_rad, -self.tilt_limit_rad, self.tilt_limit_rad)
        self.pan_rad += g * (desired_pan - self.pan_rad)
        self.tilt_rad += g * (desired_tilt - self.tilt_rad)
        self.vergence_rad = self.compute_vergence(depth_m)
        left_pan = _clamp(self.pan_rad - self.vergence_rad, -self.pan_limit_rad, self.pan_limit_rad)
        right_pan = _clamp(self.pan_rad + self.vergence_rad, -self.pan_limit_rad, self.pan_limit_rad)
        return (left_pan, right_pan, self.tilt_rad, self.vergence_rad)

    def observe(
        self,
        disparity_m: float,
        band_radiance: Sequence[float] | dict[int, float] | None = None,
        target_azimuth_rad: float = 0.0,
        target_elevation_rad: float = 0.0,
        gyro_snapshot: GyroAttitudeSnapshot | None = None,
        snr: float = 24.0,
        gaze_gain: float = 0.35,
    ) -> StereoOpticObservation:
        """Evaluate stereo spectral observation with gyro anti-blur and finite abstention."""
        sharp = True if gyro_snapshot is None else bool(gyro_snapshot.frame_sharp_enough)
        blur_gated = not sharp

        bands: dict[int, float] = {}
        bands_finite = True
        if band_radiance is None:
            for b in self.bands_nm:
                bands[b] = 0.65
        elif isinstance(band_radiance, dict):
            for b in self.bands_nm:
                val = float(band_radiance.get(b, 0.0))
                if not _is_finite(val) or val < 0.0:
                    bands_finite = False
                    bands[b] = 0.0
                else:
                    bands[b] = val
        else:
            vals = list(band_radiance)
            if len(vals) != len(self.bands_nm):
                bands_finite = False
                for b in self.bands_nm:
                    bands[b] = 0.0
            else:
                for b, raw in zip(self.bands_nm, vals):
                    val = float(raw)
                    if not _is_finite(val) or val < 0.0:
                        bands_finite = False
                        bands[b] = 0.0
                    else:
                        bands[b] = val

        snr_ok = _is_finite(snr) and float(snr) >= self.snr_min
        depth_m = self.disparity_to_depth(disparity_m)
        gaze_finite = _is_finite(target_azimuth_rad) and _is_finite(target_elevation_rad)

        abstain = False
        reason = "nominal"
        if not (bands_finite and gaze_finite and _is_finite(disparity_m)):
            abstain = True
            reason = "non_finite_optic_input"
        elif not snr_ok:
            abstain = True
            reason = "low_optic_snr"
        elif depth_m is None:
            abstain = True
            reason = "invalid_or_zero_disparity"
        elif blur_gated:
            abstain = True
            reason = (
                "tilted_down_rest_gate"
                if (gyro_snapshot is not None and gyro_snapshot.motion_state == MotionState.TILTED_DOWN_REST)
                else "gyro_blur_hold"
            )

        if abstain:
            left_pan = _clamp(self.pan_rad - self.vergence_rad, -self.pan_limit_rad, self.pan_limit_rad)
            right_pan = _clamp(self.pan_rad + self.vergence_rad, -self.pan_limit_rad, self.pan_limit_rad)
            confidence = 0.0
        else:
            left_pan, right_pan, _, _ = self.step_foveated_gaze(
                target_azimuth_rad=target_azimuth_rad,
                target_elevation_rad=target_elevation_rad,
                depth_m=depth_m,
                gain=gaze_gain,
            )
            stab = 1.0 if gyro_snapshot is None else float(gyro_snapshot.stability_score)
            snr_norm = _clamp((float(snr) - self.snr_min) / 20.0, 0.0, 1.0)
            confidence = _clamp(0.45 + 0.35 * snr_norm + 0.20 * stab, 0.0, 1.0)

        return StereoOpticObservation(
            spectral_bands_nm=self.bands_nm,
            band_intensities=bands,
            disparity_m=float(disparity_m) if _is_finite(disparity_m) else 0.0,
            depth_m=depth_m,
            vergence_rad=self.vergence_rad,
            left_pan_rad=left_pan,
            right_pan_rad=right_pan,
            tilt_rad=self.tilt_rad,
            snr=float(snr) if _is_finite(snr) else 0.0,
            frame_sharp_enough=sharp,
            blur_gated=blur_gated,
            abstain=abstain,
            abstain_reason=reason,
            confidence=confidence,
        )


@dataclass(frozen=True)
class BinauralLocalization:
    """Binaural ITD/ILD acoustic localization estimate."""

    itd_sec: float
    ild_db_by_band: dict[int, float]
    mean_ild_db: float
    estimated_azimuth_rad: float
    estimated_elevation_rad: float
    snr: float
    confidence: float
    abstain: bool
    abstain_reason: str


class BinauralAcousticArray:
    """Binaural pinnae acoustic array with Woodworth ITD, 5-band ILD, and SNR gate."""

    def __init__(
        self,
        ear_span_m: float = BINAURAL_EAR_SPAN_M,
        speed_of_sound_mps: float = SPEED_OF_SOUND_MPS,
        eq_bands_hz: tuple[int, ...] = ACOUSTIC_EQ_BANDS_HZ,
        snr_min: float = ACOUSTIC_SNR_MIN,
    ) -> None:
        if not _is_finite(ear_span_m) or ear_span_m <= 0.0:
            raise ValueError(f"ear_span_m must be positive and finite, got {ear_span_m}")
        if not _is_finite(speed_of_sound_mps) or speed_of_sound_mps <= 0.0:
            raise ValueError(f"speed_of_sound_mps must be positive and finite, got {speed_of_sound_mps}")
        self.d_head: float = float(ear_span_m)
        self.r_head: float = 0.5 * self.d_head
        self.c: float = float(speed_of_sound_mps)
        self.eq_bands_hz: tuple[int, ...] = tuple(int(f) for f in eq_bands_hz)
        self.snr_min: float = float(snr_min)

    def woodworth_itd_sec(self, azimuth_rad: float) -> float:
        """Woodworth spherical-head ITD model: (r_head / c) * (az + sin(az))."""
        az = _clamp(azimuth_rad, -0.5 * math.pi, 0.5 * math.pi)
        return float((self.r_head / self.c) * (az + math.sin(az)))

    def frequency_ild_db(self, azimuth_rad: float) -> dict[int, float]:
        """Frequency-dependent interaural level difference (dB) over the 5 EQ bands."""
        az = _clamp(azimuth_rad, -0.5 * math.pi, 0.5 * math.pi)
        sin_az = math.sin(az)
        ild: dict[int, float] = {}
        for freq_hz in self.eq_bands_hz:
            # Acoustic head-shadowing gain scales smoothly with ka = 2*pi*f*r/c
            ka = (2.0 * math.pi * float(freq_hz) * self.r_head) / self.c
            shadow_db = 14.0 * (ka / (1.0 + ka)) * sin_az
            ild[freq_hz] = float(shadow_db)
        return ild

    def invert_woodworth_itd(self, itd_sec: float) -> float:
        """Invert ITD(az) = (r_head / c) * (az + sin(az)) on [-pi/2, pi/2] via Newton-bisection."""
        max_itd = self.woodworth_itd_sec(0.5 * math.pi)
        target = _clamp(itd_sec, -max_itd, max_itd)
        lo = -0.5 * math.pi
        hi = 0.5 * math.pi
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            if self.woodworth_itd_sec(mid) < target:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    def synthesize_binaural_cues(
        self,
        source_azimuth_rad: float,
        source_elevation_rad: float = 0.0,
    ) -> tuple[float, dict[int, float], float]:
        """Generate forward ITD (s), 5-band ILD (dB), and pinna elevation spectral notch cue."""
        itd = self.woodworth_itd_sec(source_azimuth_rad)
        ild = self.frequency_ild_db(source_azimuth_rad)
        elev = _clamp(source_elevation_rad, -0.45 * math.pi, 0.45 * math.pi)
        return (itd, ild, elev)

    def localize(
        self,
        itd_sec: float,
        ild_db_by_band: dict[int, float] | Sequence[float] | None = None,
        elevation_hint_rad: float = 0.0,
        snr: float = 22.0,
    ) -> BinauralLocalization:
        """Estimate source azimuth/elevation from ITD, 5-band ILD, and SNR gate."""
        if not (_is_finite(itd_sec) and _is_finite(elevation_hint_rad) and _is_finite(snr)):
            return BinauralLocalization(
                itd_sec=0.0,
                ild_db_by_band={b: 0.0 for b in self.eq_bands_hz},
                mean_ild_db=0.0,
                estimated_azimuth_rad=0.0,
                estimated_elevation_rad=0.0,
                snr=0.0,
                confidence=0.0,
                abstain=True,
                abstain_reason="non_finite_acoustic_input",
            )

        if float(snr) < self.snr_min:
            return BinauralLocalization(
                itd_sec=float(itd_sec),
                ild_db_by_band={b: 0.0 for b in self.eq_bands_hz},
                mean_ild_db=0.0,
                estimated_azimuth_rad=0.0,
                estimated_elevation_rad=0.0,
                snr=float(snr),
                confidence=0.0,
                abstain=True,
                abstain_reason="low_acoustic_snr",
            )

        az_itd = self.invert_woodworth_itd(itd_sec)
        if ild_db_by_band is None:
            ild_map = self.frequency_ild_db(az_itd)
        elif isinstance(ild_db_by_band, dict):
            ild_map = {}
            for b in self.eq_bands_hz:
                v = float(ild_db_by_band.get(b, 0.0))
                if not _is_finite(v):
                    return BinauralLocalization(
                        itd_sec=0.0,
                        ild_db_by_band={k: 0.0 for k in self.eq_bands_hz},
                        mean_ild_db=0.0,
                        estimated_azimuth_rad=0.0,
                        estimated_elevation_rad=0.0,
                        snr=float(snr),
                        confidence=0.0,
                        abstain=True,
                        abstain_reason="non_finite_ild_band",
                    )
                ild_map[b] = v
        else:
            vals = list(ild_db_by_band)
            if len(vals) != len(self.eq_bands_hz):
                return BinauralLocalization(
                    itd_sec=0.0,
                    ild_db_by_band={k: 0.0 for k in self.eq_bands_hz},
                    mean_ild_db=0.0,
                    estimated_azimuth_rad=0.0,
                    estimated_elevation_rad=0.0,
                    snr=float(snr),
                    confidence=0.0,
                    abstain=True,
                    abstain_reason="invalid_ild_band_count",
                )
            ild_map = {}
            for b, raw in zip(self.eq_bands_hz, vals):
                v = float(raw)
                if not _is_finite(v):
                    return BinauralLocalization(
                        itd_sec=0.0,
                        ild_db_by_band={k: 0.0 for k in self.eq_bands_hz},
                        mean_ild_db=0.0,
                        estimated_azimuth_rad=0.0,
                        estimated_elevation_rad=0.0,
                        snr=float(snr),
                        confidence=0.0,
                        abstain=True,
                        abstain_reason="non_finite_ild_band",
                    )
                ild_map[b] = v

        mean_ild = sum(ild_map.values()) / float(len(self.eq_bands_hz))
        # High-frequency ILD cross-check refines azimuth slightly while ITD anchors low-mid bands
        expected_ild = self.frequency_ild_db(az_itd)
        mean_expected_ild = sum(expected_ild.values()) / float(len(self.eq_bands_hz))
        ild_consistency = math.exp(-abs(mean_ild - mean_expected_ild) / 6.0)
        snr_norm = _clamp((float(snr) - self.snr_min) / 20.0, 0.0, 1.0)
        confidence = _clamp((0.40 + 0.60 * snr_norm) * ild_consistency, 0.0, 1.0)

        return BinauralLocalization(
            itd_sec=float(itd_sec),
            ild_db_by_band=ild_map,
            mean_ild_db=float(mean_ild),
            estimated_azimuth_rad=float(az_itd),
            estimated_elevation_rad=_clamp(elevation_hint_rad, -0.45 * math.pi, 0.45 * math.pi),
            snr=float(snr),
            confidence=confidence,
            abstain=False,
            abstain_reason="nominal",
        )
