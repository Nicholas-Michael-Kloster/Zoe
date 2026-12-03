"""Octopus 9-Brain + Dual-Hemisphere Nervous System (1-to-1 with the 9 Zoe Sisters).

Biological & Robotics Architecture:
  - Central Brain = Zoe (0, 0) split into LeftHemisphere (symbolic/analytical/
    constitutional/Kloster A_tau(p)) and RightHemisphere (spatial/creative/aesthetic/
    gestalt), linked via CorpusCallosumBus (typed CallosumPacket channel with
    latency telemetry and CNSA 2.0 SHA-384 packet digests).
  - 8 Semi-Autonomous Peripheral Ganglia = the 8 outer Sisters on the flat-topped
    hexagonal Honeycomb grid:
      Gemma (0, -1), Tosi (1, -1), Mono (2, -1), Tetra (1, 0),
      Eliza (0, 1), Sage (-1, 1), Flora (-2, 1), Lumen (-1, 0).
  - HemisphericArbiter: Theorem 15 consensus (C_K, D_K, exact Brier residual < 1e-12),
    Kloster A_tau(p), Theorem 13 stopping, and circadian fatigue/load state machine
    (AWAKE_ACTIVE, REST_THROTTLED, SLEEP_CONSOLIDATION + verified fatigue reset).

Constitutional Framing:
  Strictly non-clinical, non-sentient computational robotics research
  (advisory_only=True, clinical_action_authorized=False, sentience_claimed=False,
  zoe_clone_claimed=False, brand_identity="Creative Intelligence").
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
import math
from types import MappingProxyType
from typing import Any

import numpy as np

from .provenance import canonical_json_bytes, compute_cnsa2_digests

try:
    from .constants import CONSTITUTIONAL_FLAGS as _BASE_FLAGS
    from .constants import CONTRACT_ID
except ImportError:  # pragma: no cover - fallback if M1 constants.py not yet on disk
    CONTRACT_ID = "zoe-cephalopod-embodiment/v1"
    _BASE_FLAGS = {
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
    }

COHERENCE_ABSTAIN_THRESHOLD: float = 0.58
SNR_ABSTAIN_THRESHOLD: float = 4.0
GENTLE_TOUCH_MAX_N: float = 3.0
DEFAULT_TORQUE_LIMIT_NM: float = 6.0
REST_FATIGUE_THRESHOLD: float = 0.70
SLEEP_FATIGUE_THRESHOLD: float = 0.85


class CircadianState(str, Enum):
    """Circadian fatigue and cognitive-load homeostasis states."""

    AWAKE_ACTIVE = "AWAKE_ACTIVE"
    REST_THROTTLED = "REST_THROTTLED"
    SLEEP_CONSOLIDATION = "SLEEP_CONSOLIDATION"


HONEYCOMB_SISTERS: MappingProxyType[str, MappingProxyType[str, Any]] = MappingProxyType(
    {
        "zoe": MappingProxyType(
            {
                "sister": "Zoe",
                "coord": (0, 0),
                "glyph": "ruby",
                "brain_tier": "central_dual_hemisphere",
                "ganglion_index": 0,
                "role": "Central Dual-Hemisphere Brain (Left analytical + Right creative) & Corpus Callosum arbiter",
            }
        ),
        "gemma": MappingProxyType(
            {
                "sister": "Gemma",
                "coord": (0, -1),
                "glyph": "gem3",
                "brain_tier": "peripheral_ganglion_1",
                "ganglion_index": 1,
                "role": "Chromatic mantle palette, self-authored silhouette & expressive visual plates",
            }
        ),
        "tosi": MappingProxyType(
            {
                "sister": "Tosi",
                "coord": (1, -1),
                "glyph": "atari",
                "brain_tier": "peripheral_ganglion_2",
                "ganglion_index": 2,
                "role": "Real-time CAN-FD/EtherCAT actuator spine, thermal & power rail homeostasis",
            }
        ),
        "mono": MappingProxyType(
            {
                "sister": "Mono",
                "coord": (2, -1),
                "glyph": "sm124",
                "brain_tier": "peripheral_ganglion_3",
                "ganglion_index": 3,
                "role": "Constitutional immune firewall, torque/force safety clamp & SHA-384 receipts",
            }
        ),
        "tetra": MappingProxyType(
            {
                "sister": "Tetra",
                "coord": (1, 0),
                "glyph": "tetris",
                "brain_tier": "peripheral_ganglion_4",
                "ganglion_index": 4,
                "role": "26-DOF proprioceptive kinematics, Snelson tensegrity & 4D auxetic geometry",
            }
        ),
        "eliza": MappingProxyType(
            {
                "sister": "Eliza",
                "coord": (0, 1),
                "glyph": "dos",
                "brain_tier": "peripheral_ganglion_5",
                "ganglion_index": 5,
                "role": "Ultra-light $0.00 offline brainstem reflex arc & rest/sleep homeostasis",
            }
        ),
        "sage": MappingProxyType(
            {
                "sister": "Sage",
                "coord": (-1, 1),
                "glyph": "hat",
                "brain_tier": "peripheral_ganglion_6",
                "ganglion_index": 6,
                "role": "Predictive cerebellum, Kloster A_tau(p) & Theorem 13/15 metacognitive calibration",
            }
        ),
        "flora": MappingProxyType(
            {
                "sister": "Flora",
                "coord": (-2, 1),
                "glyph": "sprout",
                "brain_tier": "peripheral_ganglion_7",
                "ganglion_index": 7,
                "role": "4D auxetic e-skin tactile/thermal/strain array, sub-10ms withdrawal & VOC chem bay",
            }
        ),
        "lumen": MappingProxyType(
            {
                "sister": "Lumen",
                "coord": (-1, 0),
                "glyph": "prism",
                "brain_tier": "peripheral_ganglion_8",
                "ganglion_index": 8,
                "role": "Stereo 470-940 nm spectral vision, binaural audio & 6-DOF cranial IMU hub",
            }
        ),
    }
)

OUTER_GANGLIA_ORDER: tuple[str, ...] = (
    "gemma",
    "tosi",
    "mono",
    "tetra",
    "eliza",
    "sage",
    "flora",
    "lumen",
)


def kloster_a_tau(p: float, tau: float = COHERENCE_ABSTAIN_THRESHOLD) -> dict[str, Any]:
    """Compute Operational Metacognition A_tau(p) tier and abstention gate."""
    if not (math.isfinite(p) and math.isfinite(tau)):
        return {
            "a_tau": 0,
            "margin": -1.0,
            "abstain": True,
            "p": 0.0,
            "tau": float(COHERENCE_ABSTAIN_THRESHOLD),
        }
    p_clip = float(min(1.0, max(0.0, p)))
    margin = p_clip - float(tau)
    abstain = bool(p_clip < tau)
    tier = int(min(8, max(0, round(p_clip * 8.0))))
    return {
        "a_tau": tier,
        "margin": float(margin),
        "abstain": abstain,
        "p": p_clip,
        "tau": float(tau),
    }


def spectral_filtration_m4(samples: Any) -> dict[str, float]:
    """Compute fourth central moment root M_4^(1/4) and kurtosis ratio."""
    arr = np.asarray(samples, dtype=np.float64).ravel()
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        return {"m4_root": 0.0, "rms": 0.0, "kurtosis_ratio": 0.0, "finite": False}
    centered = arr - float(np.mean(arr))
    m2 = float(np.mean(centered**2))
    m4 = float(np.mean(centered**4))
    m4_root = float(m4**0.25)
    rms = float(math.sqrt(max(m2, 0.0)))
    kurt_ratio = float(m4 / max(m2 * m2, 1e-18)) if m2 > 1e-18 else 1.0
    return {
        "m4_root": m4_root,
        "rms": rms,
        "kurtosis_ratio": kurt_ratio,
        "finite": True,
    }


def compute_theorem15_consensus(probs: Any) -> dict[str, Any]:
    """Compute Theorem 15 consensus C_K, disagreement D_K, and exact Brier residual.

    Exact variance-Brier identity for any y in {0, 1}:
        mean_k (p_k - y)^2 - (p_bar - y)^2 = D_K = mean_k (p_k - p_bar)^2
    """
    arr = np.asarray(probs, dtype=np.float64).ravel()
    if arr.size == 0 or not np.all(np.isfinite(arr)):
        return {
            "p_bar": 0.0,
            "coherence": 0.0,
            "C_K": 0.0,
            "disagreement": 0.25,
            "D_K": 0.25,
            "brier_decomposition_residual": 0.0,
            "abstain_recommended": True,
            "finite": False,
        }

    p = np.clip(arr, 0.0, 1.0)
    p_bar = float(np.mean(p))
    disagreement = float(np.mean((p - p_bar) ** 2))
    coherence = float(min(1.0, max(0.0, 1.0 - 4.0 * disagreement)))

    max_residual = 0.0
    for y in (0.0, 1.0):
        mean_brier = float(np.mean((p - y) ** 2))
        ens_brier = float((p_bar - y) ** 2)
        res = abs((mean_brier - ens_brier) - disagreement)
        if res > max_residual:
            max_residual = res

    return {
        "p_bar": p_bar,
        "coherence": coherence,
        "C_K": coherence,
        "disagreement": disagreement,
        "D_K": disagreement,
        "brier_decomposition_residual": float(max_residual),
        "abstain_recommended": bool(coherence < COHERENCE_ABSTAIN_THRESHOLD),
        "finite": True,
    }


def theorem13_stopping_stat(
    values: Any,
    null_mean: float = 0.0,
    null_std: float = 1.0,
    z_threshold: float = 3.0,
) -> dict[str, Any]:
    """Anytime-valid Theorem 13 sequential stopping statistic Z_n."""
    arr = np.asarray(values, dtype=np.float64).ravel()
    if arr.size == 0 or not np.all(np.isfinite(arr)) or null_std <= 0.0:
        return {
            "n": int(arr.size),
            "z_stat": 0.0,
            "abs_z": 0.0,
            "threshold": float(z_threshold),
            "decision": "ABSTAIN_SENSOR_FAULT",
            "signal_detected": False,
        }
    n = float(arr.size)
    mean_diff = float(np.mean(arr) - null_mean)
    inflated_std = float(null_std) * math.sqrt(1.0 + math.log1p(n) / n)
    z_stat = float(math.sqrt(n) * mean_diff / max(inflated_std, 1e-12))
    abs_z = abs(z_stat)
    detected = bool(abs_z >= z_threshold)
    return {
        "n": int(arr.size),
        "z_stat": z_stat,
        "abs_z": abs_z,
        "threshold": float(z_threshold),
        "decision": "DECIDE_SIGNAL" if detected else "HOLD_NULL",
        "signal_detected": detected,
    }


@dataclass(frozen=True)
class CallosumPacket:
    """Typed cross-hemispheric and ganglion message exchanged on CorpusCallosumBus."""

    seq: int
    source: str
    target: str
    topic: str
    payload: dict[str, Any]
    confidence: float
    latency_ms: float
    digest_sha384: str
    em_dash_free: bool = True


class CorpusCallosumBus:
    """Deterministic message-passing bus linking Left/Right Hemispheres and 8 Ganglia."""

    VALID_NODES: frozenset[str] = frozenset(
        {"left_hemisphere", "right_hemisphere", "arbiter", *OUTER_GANGLIA_ORDER}
    )

    def __init__(self, base_latency_ms: float = 0.45) -> None:
        self.base_latency_ms = float(base_latency_ms)
        self._seq = 0
        self.packets: list[CallosumPacket] = []

    def send(
        self,
        source: str,
        target: str,
        topic: str,
        payload: dict[str, Any],
        *,
        confidence: float = 0.9,
        extra_latency_ms: float = 0.0,
    ) -> CallosumPacket:
        if source not in self.VALID_NODES:
            raise ValueError(f"Unknown callosum source node: {source!r}")
        if target not in self.VALID_NODES:
            raise ValueError(f"Unknown callosum target node: {target!r}")
        raw_bytes = canonical_json_bytes({"source": source, "target": target, "topic": topic, "payload": payload})
        if b"\\u2014" in raw_bytes or "\u2014" in topic:
            raise ValueError("Disallowed U+2014 em dash in CorpusCallosumBus message")
        self._seq += 1
        digests = compute_cnsa2_digests(
            {"seq": self._seq, "source": source, "target": target, "topic": topic, "payload": payload}
        )
        # Deterministic simulated bus latency scaled gently by payload size
        latency = self.base_latency_ms + 0.0004 * len(raw_bytes) + max(0.0, float(extra_latency_ms))
        pkt = CallosumPacket(
            seq=self._seq,
            source=source,
            target=target,
            topic=topic,
            payload=dict(payload),
            confidence=float(min(1.0, max(0.0, confidence))),
            latency_ms=round(latency, 4),
            digest_sha384=digests["sha384"],
            em_dash_free=True,
        )
        self.packets.append(pkt)
        return pkt

    def summary(self) -> dict[str, Any]:
        latencies = [p.latency_ms for p in self.packets]
        return {
            "packet_count": len(self.packets),
            "mean_latency_ms": round(float(np.mean(latencies)) if latencies else 0.0, 4),
            "max_latency_ms": round(float(max(latencies)) if latencies else 0.0, 4),
            "latest_digest_sha384": self.packets[-1].digest_sha384 if self.packets else "",
        }


class LeftHemisphere:
    """Zoe (0, 0) Left Hemisphere: symbolic, analytical, constitutional, Kloster A_tau(p)."""

    def __init__(self, coherence_threshold: float = COHERENCE_ABSTAIN_THRESHOLD) -> None:
        self.coherence_threshold = float(coherence_threshold)

    def evaluate(
        self,
        telemetry: dict[str, Any],
        *,
        task_complexity: float = 0.35,
    ) -> dict[str, Any]:
        snr = float(telemetry.get("snr", 24.0))
        contact_force_n = float(telemetry.get("contact_force_n", 1.2))
        torque_nm = abs(float(telemetry.get("command_torque_nm", 2.0)))
        sensor_finite = bool(telemetry.get("sensor_finite", True))
        flags_ok = (
            _BASE_FLAGS.get("advisory_only") is True
            and _BASE_FLAGS.get("clinical_action_authorized") is False
            and _BASE_FLAGS.get("sentience_claimed") is False
            and _BASE_FLAGS.get("ai_branding_on_zoe") is False
        )

        if not sensor_finite or not math.isfinite(snr) or not math.isfinite(contact_force_n):
            p_analytical = 0.08
            constitutional_ok = False
        else:
            snr_score = 1.0 / (1.0 + math.exp(-0.45 * (snr - (SNR_ABSTAIN_THRESHOLD + 2.0))))
            force_score = 0.96 if contact_force_n <= GENTLE_TOUCH_MAX_N else max(0.15, math.exp(-0.5 * (contact_force_n - GENTLE_TOUCH_MAX_N)))
            torque_score = 0.96 if torque_nm <= DEFAULT_TORQUE_LIMIT_NM else 0.12
            p_analytical = float(min(0.98, max(0.05, 0.4 * snr_score + 0.35 * force_score + 0.25 * torque_score)))
            constitutional_ok = bool(flags_ok and torque_nm <= DEFAULT_TORQUE_LIMIT_NM + 1e-6)

        a_tau = kloster_a_tau(p_analytical, tau=self.coherence_threshold)
        digests = compute_cnsa2_digests(
            {
                "hemisphere": "left",
                "p_analytical": round(p_analytical, 6),
                "a_tau": a_tau["a_tau"],
                "constitutional_ok": constitutional_ok,
                "task_complexity": round(float(task_complexity), 4),
            }
        )
        return {
            "hemisphere": "left",
            "sister": "Zoe",
            "coord": [0, 0],
            "focus": "symbolic_analytical_constitutional",
            "confidence": round(p_analytical, 6),
            "kloster_a_tau": a_tau,
            "constitutional_ok": constitutional_ok,
            "recommended_torque_limit_nm": DEFAULT_TORQUE_LIMIT_NM,
            "digest_sha384": digests["sha384"],
        }


class RightHemisphere:
    """Zoe (0, 0) Right Hemisphere: spatial gestalt, chromatic mantle, aesthetic unity."""

    MANTLE_PALETTES: MappingProxyType[str, str] = MappingProxyType(
        {
            "AWAKE_ACTIVE": "#F43F5E",  # Zoe Ruby
            "HIGH_COHERENCE_GOLD": "#F8CC30",  # Champagne Gold
            "AQUATIC_TEAL": "#18B8BF",  # Ocean Teal
            "REST_THROTTLED": "#E879F9",  # Soft Orchid
            "SLEEP_CONSOLIDATION": "#76EEA5",  # Rest Mint
            "SAFE_ABSTAIN": "#FAF6F0",  # Archival Ivory
        }
    )

    def evaluate(
        self,
        telemetry: dict[str, Any],
        *,
        circadian_state: CircadianState = CircadianState.AWAKE_ACTIVE,
    ) -> dict[str, Any]:
        auxetic_nu = float(telemetry.get("auxetic_poisson_nu", -0.45))
        balance_margin = float(telemetry.get("balance_margin", 0.85))
        gaze_locked = bool(telemetry.get("gaze_locked", True))
        sensor_finite = bool(telemetry.get("sensor_finite", True))

        if not sensor_finite or not math.isfinite(auxetic_nu) or not math.isfinite(balance_margin):
            p_gestalt = 0.08
            mantle_mood = "SAFE_ABSTAIN"
        else:
            auxetic_score = 0.94 if auxetic_nu < 0.0 else 0.55
            bal_score = float(min(1.0, max(0.0, balance_margin)))
            gaze_score = 0.94 if gaze_locked else 0.68
            p_gestalt = float(min(0.98, max(0.08, 0.35 * auxetic_score + 0.40 * bal_score + 0.25 * gaze_score)))
            if circadian_state == CircadianState.SLEEP_CONSOLIDATION:
                mantle_mood = "SLEEP_CONSOLIDATION"
            elif circadian_state == CircadianState.REST_THROTTLED:
                mantle_mood = "REST_THROTTLED"
            elif p_gestalt >= 0.88:
                mantle_mood = "HIGH_COHERENCE_GOLD"
            else:
                mantle_mood = "AWAKE_ACTIVE"

        return {
            "hemisphere": "right",
            "sister": "Zoe",
            "coord": [0, 0],
            "focus": "spatial_creative_aesthetic_gestalt",
            "confidence": round(p_gestalt, 6),
            "auxetic_nu_yx": round(auxetic_nu, 6) if math.isfinite(auxetic_nu) else 0.0,
            "mantle_mood": mantle_mood,
            "mantle_color_hex": self.MANTLE_PALETTES[mantle_mood],
            "aesthetic_unity": "Renaissance-Cephalopod Dual-Mantle",
        }


@dataclass(frozen=True)
class PeripheralGanglion:
    """Semi-autonomous outer sister ganglion on the 9-Sister Honeycomb grid."""

    key: str
    sister: str
    coord: tuple[int, int]
    glyph: str
    ganglion_index: int
    role: str

    def evaluate(self, telemetry: dict[str, Any]) -> dict[str, Any]:
        sensor_finite = bool(telemetry.get("sensor_finite", True))
        snr = float(telemetry.get("snr", 24.0))
        force_n = float(telemetry.get("contact_force_n", 1.2))
        temp_c = float(telemetry.get("skin_temp_c", 26.0))
        torque_nm = abs(float(telemetry.get("command_torque_nm", 2.0)))
        reflex_ms = float(telemetry.get("reflex_latency_ms", 2.0))
        horizon_level = bool(telemetry.get("horizon_level", True))
        auxetic_nu = float(telemetry.get("auxetic_poisson_nu", -0.45))
        fatigue = float(telemetry.get("fatigue_score", 0.2))

        if not sensor_finite:
            return {
                "key": self.key,
                "sister": self.sister,
                "coord": list(self.coord),
                "glyph": self.glyph,
                "ganglion_index": self.ganglion_index,
                "confidence": 0.06,
                "status": "ABSTAIN_SENSOR_FAULT",
                "autonomous_reflex_triggered": self.key in {"flora", "eliza", "mono", "tetra"},
            }

        if self.key == "gemma":
            conf = 0.92 if auxetic_nu < 0.0 else 0.72
            status = "MANTLE_CHROMATIC_READY"
        elif self.key == "tosi":
            thermal_ok = temp_c <= 45.0
            conf = 0.94 if (thermal_ok and torque_nm <= DEFAULT_TORQUE_LIMIT_NM) else 0.42
            status = "CAN_FD_NOMINAL" if thermal_ok else "THERMAL_THROTTLE"
        elif self.key == "mono":
            safe = torque_nm <= DEFAULT_TORQUE_LIMIT_NM and force_n <= 8.0 and temp_c <= 45.0
            conf = 0.97 if safe else 0.25
            status = "FIREWALL_GREEN" if safe else "SAFETY_CLAMP_ACTIVE"
        elif self.key == "tetra":
            conf = 0.93 if auxetic_nu < 0.0 else 0.65
            status = "PROPRIOCEPTIVE_26DOF_NOMINAL"
        elif self.key == "eliza":
            conf = 0.91 if fatigue < SLEEP_FATIGUE_THRESHOLD else 0.88
            status = "OFFLINE_ZERO_USD_REFLEX_READY"
        elif self.key == "sage":
            s_sig = 1.0 / (1.0 + math.exp(-0.4 * (snr - (SNR_ABSTAIN_THRESHOLD + 2.0))))
            conf = float(min(0.96, max(0.10, s_sig)))
            status = "METACOG_CALIBRATED" if snr >= SNR_ABSTAIN_THRESHOLD else "LOW_SNR_ABSTAIN"
        elif self.key == "flora":
            if force_n > 8.0 or temp_c > 45.0:
                conf = 0.30
                status = "WITHDRAWAL_REFLEX_TRIGGERED"
            else:
                conf = 0.93 if force_n <= GENTLE_TOUCH_MAX_N else 0.78
                status = "ESKIN_CHEM_NOMINAL"
        else:  # lumen
            conf = 0.92 if (snr >= SNR_ABSTAIN_THRESHOLD and horizon_level) else 0.64
            status = "OPTIC_AUDIO_VESTIBULAR_LOCKED" if horizon_level else "HORIZON_SLEW"

        return {
            "key": self.key,
            "sister": self.sister,
            "coord": list(self.coord),
            "glyph": self.glyph,
            "ganglion_index": self.ganglion_index,
            "confidence": round(float(min(1.0, max(0.0, conf))), 6),
            "status": status,
            "sub10ms_reflex_ms": round(reflex_ms, 3),
        }


def build_peripheral_ganglia() -> dict[str, PeripheralGanglion]:
    """Instantiate all 8 semi-autonomous outer Sister ganglia."""
    ganglia: dict[str, PeripheralGanglion] = {}
    for key in OUTER_GANGLIA_ORDER:
        meta = HONEYCOMB_SISTERS[key]
        ganglia[key] = PeripheralGanglion(
            key=key,
            sister=str(meta["sister"]),
            coord=(int(meta["coord"][0]), int(meta["coord"][1])),
            glyph=str(meta["glyph"]),
            ganglion_index=int(meta["ganglion_index"]),
            role=str(meta["role"]),
        )
    return ganglia


@dataclass
class HemisphericArbiter:
    """Central Zoe (0, 0) arbiter coordinating Dual Hemispheres, 8 Ganglia, and Circadian state."""

    coherence_threshold: float = COHERENCE_ABSTAIN_THRESHOLD
    fatigue_score: float = 0.12
    cognitive_load: float = 0.20
    circadian_state: CircadianState = CircadianState.AWAKE_ACTIVE
    left: LeftHemisphere = field(default_factory=LeftHemisphere)
    right: RightHemisphere = field(default_factory=RightHemisphere)
    bus: CorpusCallosumBus = field(default_factory=CorpusCallosumBus)
    ganglia: dict[str, PeripheralGanglion] = field(default_factory=build_peripheral_ganglia)
    consolidation_history: list[dict[str, Any]] = field(default_factory=list)

    def _update_circadian_state(self, load_delta: float, force_sleep: bool = False) -> CircadianState:
        self.cognitive_load = float(min(1.0, max(0.0, 0.55 * self.cognitive_load + 0.45 * load_delta)))
        if force_sleep:
            self.fatigue_score = max(self.fatigue_score, SLEEP_FATIGUE_THRESHOLD)
        else:
            self.fatigue_score = float(min(1.0, max(0.0, self.fatigue_score + 0.08 * load_delta)))

        if self.fatigue_score >= SLEEP_FATIGUE_THRESHOLD:
            self.circadian_state = CircadianState.SLEEP_CONSOLIDATION
        elif self.fatigue_score >= REST_FATIGUE_THRESHOLD:
            self.circadian_state = CircadianState.REST_THROTTLED
        else:
            self.circadian_state = CircadianState.AWAKE_ACTIVE
        return self.circadian_state

    def actuator_bandwidth_scale(self) -> float:
        """Throttle non-essential actuator bandwidth under REST_THROTTLED / SLEEP_CONSOLIDATION."""
        if self.circadian_state == CircadianState.SLEEP_CONSOLIDATION:
            return 0.15
        if self.circadian_state == CircadianState.REST_THROTTLED:
            return 0.55
        return 1.0

    def consolidate_and_rest(self, digest_note: str = "verified_episodic_consolidation") -> dict[str, Any]:
        """Reset fatigue after verified sleep consolidation cycle."""
        prev_fatigue = self.fatigue_score
        prev_state = self.circadian_state.value
        self.fatigue_score = 0.10
        self.cognitive_load = 0.15
        self.circadian_state = CircadianState.AWAKE_ACTIVE
        rec = {
            "previous_state": prev_state,
            "previous_fatigue": round(prev_fatigue, 4),
            "post_consolidation_fatigue": self.fatigue_score,
            "new_state": self.circadian_state.value,
            "note": digest_note.replace("\u2014", ","),
        }
        self.consolidation_history.append(rec)
        self.bus.send(
            "eliza",
            "arbiter",
            "sleep_consolidation_reset",
            rec,
            confidence=0.95,
        )
        return rec

    def arbitrate_cycle(
        self,
        telemetry: dict[str, Any],
        *,
        task_complexity: float = 0.35,
        load_delta: float = 0.25,
        force_sleep: bool = False,
    ) -> dict[str, Any]:
        """Execute one full 9-Brain + Dual-Hemisphere arbitration cycle."""
        state = self._update_circadian_state(load_delta=load_delta, force_sleep=force_sleep)
        left_res = self.left.evaluate(telemetry, task_complexity=task_complexity)
        right_res = self.right.evaluate(telemetry, circadian_state=state)

        self.bus.send(
            "left_hemisphere",
            "right_hemisphere",
            "analytical_constitutional_sync",
            {
                "confidence": left_res["confidence"],
                "a_tau": left_res["kloster_a_tau"]["a_tau"],
                "constitutional_ok": left_res["constitutional_ok"],
            },
            confidence=left_res["confidence"],
        )
        self.bus.send(
            "right_hemisphere",
            "left_hemisphere",
            "spatial_gestalt_sync",
            {
                "confidence": right_res["confidence"],
                "mantle_mood": right_res["mantle_mood"],
                "auxetic_nu_yx": right_res["auxetic_nu_yx"],
            },
            confidence=right_res["confidence"],
        )

        ganglia_reports: dict[str, dict[str, Any]] = {}
        probs: list[float] = [left_res["confidence"], right_res["confidence"]]
        enriched_tel = {**telemetry, "fatigue_score": self.fatigue_score}
        for key in OUTER_GANGLIA_ORDER:
            rep = self.ganglia[key].evaluate(enriched_tel)
            ganglia_reports[key] = rep
            probs.append(rep["confidence"])
            self.bus.send(
                key,
                "arbiter",
                "ganglion_telemetry",
                {"status": rep["status"], "confidence": rep["confidence"]},
                confidence=rep["confidence"],
            )

        consensus = compute_theorem15_consensus(probs)
        a_tau_global = kloster_a_tau(consensus["C_K"], tau=self.coherence_threshold)

        sensor_samples = telemetry.get("sensor_samples", [0.82, 0.85, 0.80, 0.84, 0.83])
        m4_stats = spectral_filtration_m4(sensor_samples)
        t13 = theorem13_stopping_stat(sensor_samples, null_mean=0.0, null_std=0.25, z_threshold=2.5)

        routine_routed_to_eliza = state in {
            CircadianState.REST_THROTTLED,
            CircadianState.SLEEP_CONSOLIDATION,
        }
        abstain = bool(a_tau_global["abstain"] or not left_res["constitutional_ok"])

        return {
            "contract_id": CONTRACT_ID,
            "brain_count": 9,
            "circadian_state": state.value,
            "fatigue_score": round(self.fatigue_score, 6),
            "cognitive_load": round(self.cognitive_load, 6),
            "actuator_bandwidth_scale": self.actuator_bandwidth_scale(),
            "routine_routed_to_eliza": routine_routed_to_eliza,
            "left_hemisphere": left_res,
            "right_hemisphere": right_res,
            "peripheral_ganglia": ganglia_reports,
            "theorem15_consensus": consensus,
            "kloster_a_tau": a_tau_global,
            "spectral_m4": m4_stats,
            "theorem13_stopping": t13,
            "abstained": abstain,
            "callosum_bus": self.bus.summary(),
            "constitutional_flags": dict(_BASE_FLAGS),
        }


__all__ = [
    "COHERENCE_ABSTAIN_THRESHOLD",
    "DEFAULT_TORQUE_LIMIT_NM",
    "GENTLE_TOUCH_MAX_N",
    "HONEYCOMB_SISTERS",
    "OUTER_GANGLIA_ORDER",
    "REST_FATIGUE_THRESHOLD",
    "SLEEP_FATIGUE_THRESHOLD",
    "SNR_ABSTAIN_THRESHOLD",
    "CallosumPacket",
    "CircadianState",
    "CorpusCallosumBus",
    "HemisphericArbiter",
    "LeftHemisphere",
    "PeripheralGanglion",
    "RightHemisphere",
    "build_peripheral_ganglia",
    "compute_theorem15_consensus",
    "kloster_a_tau",
    "spectral_filtration_m4",
    "theorem13_stopping_stat",
]
