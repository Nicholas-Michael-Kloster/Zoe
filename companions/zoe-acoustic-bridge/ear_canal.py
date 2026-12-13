#!/usr/bin/env python3
"""Zoe Acoustic & Cross-Modal Transducer ("Not-An-Ear" Canal + Sign-Vision-Mouth Bridge).

A deliberately simple, non-overengineered pure-Python stdlib function that behaves
as productively as an ear canal — without needing to look like a biological ear:

  1. Acoustic Canal (`acoustic_tonotopic_bank`):
     24 log-spaced resonant channels spanning 20 Hz .. 8000 Hz, with passive 2.7 kHz
     Helmholtz canal resonance and soft log-compression so ultra-low rumbles (whales,
     V8 muscle cars) and crisp speech/action dialogue coexist cleanly.

  2. Cross-Modal Coordinator (`ear_canal_transduce`):
     Unifies Hand (sign gesture kinematics) -> Eye (gaze/eyebrow prosody) ->
     Brain (Kloster A_tau(p) accessible volume + pattern classifier) ->
     Vision (co-axial scene salience) -> Mouth (viseme/lip coordination)
     into ONE shared rhythmic speech-pattern & style representation.

  3. Open Benchtop BCI / Neuralink-Compatible Spike-Rate Frame (`encode_bci_spike_frame`):
     Outputs fixed-dimension, bounded 32-channel rate-coded neural feature vectors
     (24 tonotopic acoustic channels + 8 cross-modal hand/eye/vision/mouth channels)
     ready for open BCI decoder research and simulation.

STRICT NON-CLINICAL / BENCHTOP RESEARCH NOTICE:
  medical_device_cleared = False
  neural_implant_interface_cleared = False
  clinical_action_authorized = False
  sentience_claimed = False
  executed = False
  tokens_used = 0
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any

SAFETY_METADATA: dict[str, Any] = {
    "prototype_class": "open_educational_benchtop_research",
    "medical_device_cleared": False,
    "neural_implant_interface_cleared": False,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "sentience_claimed": False,
    "executed": False,
    "tokens_used": 0,
    "bci_schema_version": "open-bci-benchtop-v1",
}

# 24 log-spaced tonotopic center frequencies from 24 Hz (whale/V8 sub-bass) to 7600 Hz (sibilants)
TONOTOPIC_HZ: tuple[float, ...] = tuple(
    round(24.0 * ((7600.0 / 24.0) ** (i / 23.0)), 2) for i in range(24)
)

# Simple viseme alphabet for mouth coordination (hand -> eye -> brain -> vision -> mouth)
VISEME_TABLE: dict[str, dict[str, Any]] = {
    "REST": {"jaw_open": 0.05, "lip_round": 0.10, "example": "calm breath / pause"},
    "BILABIAL_MBP": {"jaw_open": 0.12, "lip_round": 0.20, "example": "m / b / p closure"},
    "OPEN_AA": {"jaw_open": 0.85, "lip_round": 0.25, "example": "ah / whale open call"},
    "ROUNDED_OO": {"jaw_open": 0.45, "lip_round": 0.90, "example": "oo / low resonant howl"},
    "SPREAD_EE": {"jaw_open": 0.30, "lip_round": 0.08, "example": "ee / crisp bright vowel"},
    "FRICATIVE_FV": {"jaw_open": 0.22, "lip_round": 0.15, "example": "f / v / s action consonant"},
}


def kloster_accessible_volume(weights: list[float], tau: float = 0.18) -> int:
    """Kloster Accessible Volume A_tau(p) = | { x in X : p(x) > tau } |."""
    return sum(1 for v in weights if v > tau)


def _canal_resonance_gain(freq_hz: float) -> float:
    """Passive ~25 mm acoustic waveguide gain: warm low pass-through + 2.7 kHz Helmholtz peak."""
    # Gentle +6 dB (2.0x) acoustic horn resonance centered at 2700 Hz, Q ~ 1.4
    ratio = (freq_hz - 2700.0) / 1150.0
    speech_peak = 1.0 + 1.05 * math.exp(-0.5 * ratio * ratio)
    # Soft sub-bass acoustic coupler support for 20-160 Hz (whales & V8 rumble)
    sub_ratio = (freq_hz - 68.0) / 55.0
    sub_support = 1.0 + 0.35 * math.exp(-0.5 * sub_ratio * sub_ratio)
    return speech_peak * sub_support


def _goertzel_magnitude(samples: list[float], sample_rate: int, target_hz: float) -> float:
    """Single-frequency Goertzel resonator (pure Python stdlib, O(N) per channel)."""
    n = len(samples)
    if n == 0 or target_hz <= 0.0 or target_hz >= sample_rate * 0.49:
        return 0.0
    omega = 2.0 * math.pi * target_hz / float(sample_rate)
    coeff = 2.0 * math.cos(omega)
    s_prev = 0.0
    s_prev2 = 0.0
    # Hann window reduces spectral leakage across nearby log bands
    inv_nm1 = 1.0 / max(1, n - 1)
    for idx, x in enumerate(samples):
        w = 0.5 * (1.0 - math.cos(2.0 * math.pi * idx * inv_nm1))
        s = x * w + coeff * s_prev - s_prev2
        s_prev2 = s_prev
        s_prev = s
    power = s_prev2 * s_prev2 + s_prev * s_prev - coeff * s_prev * s_prev2
    return math.sqrt(max(0.0, power)) / (0.25 * n)


def _req_finite_float(val: Any, name: str, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    out = float(val)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be a finite number")
    return out


def acoustic_tonotopic_bank(
    samples: list[float],
    sample_rate: int = 16000,
) -> dict[str, Any]:
    """Pass raw audio samples through the 24-band passive acoustic canal waveguide.

    Uses overlapping critical-band Hann frames (80 ms for sub-bass 24-260 Hz so whales and
    V8 rumbles resolve cleanly; 25 ms for 260-7600 Hz so speech formants have smooth
    overlapping cochlear bandwidth with zero inter-band blind spots).
    """
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate <= 0:
        raise ValueError(f"sample_rate must be a positive integer, got {sample_rate!r}")
    if not samples:
        zeros = [0.0] * len(TONOTOPIC_HZ)
        return {
            "band_hz": list(TONOTOPIC_HZ),
            "band_energy": zeros,
            "rms": 0.0,
            "centroid_hz": 0.0,
            "syllable_rate_hz": 0.0,
            "low_band_ratio": 0.0,
            "speech_band_ratio": 0.0,
            "high_band_ratio": 0.0,
            "kloster_a_tau": 0,
        }

    clean_samples: list[float] = []
    for idx, x in enumerate(samples):
        if isinstance(x, bool) or not isinstance(x, (int, float)):
            raise ValueError(f"samples[{idx}] must be a finite number")
        fx = float(x)
        if not math.isfinite(fx):
            raise ValueError(f"samples[{idx}] must be a finite number")
        clean_samples.append(fx)

    win = clean_samples[: min(len(clean_samples), sample_rate)]
    rms = math.sqrt(sum(x * x for x in win) / len(win))

    # Build multi-resolution cochlear frames (low bands: 80 ms frames; mid/high bands: 25 ms frames)
    n_low = min(len(win), max(256, int(0.080 * sample_rate)))
    n_hi = min(len(win), max(128, int(0.025 * sample_rate)))
    step_low = max(1, n_low // 2)
    step_hi = max(1, n_hi // 2)
    low_frames = [win[i : i + n_low] for i in range(0, max(1, len(win) - n_low + 1), step_low)]
    hi_frames = [win[i : i + n_hi] for i in range(0, max(1, len(win) - n_hi + 1), step_hi)]

    raw_bands: list[float] = []
    for f_hz in TONOTOPIC_HZ:
        frames = low_frames if f_hz < 260.0 else hi_frames
        mags = [_goertzel_magnitude(fr, sample_rate, f_hz) for fr in frames]
        mag = (sum(mags) / max(1, len(mags))) * _canal_resonance_gain(f_hz)
        # Logarithmic compression mimics cochlear outer hair cells (loud V8 doesn't clip whispers)
        comp = math.log1p(mag * 8.0) / math.log1p(8.0)
        raw_bands.append(min(1.0, round(comp, 4)))

    total_e = sum(raw_bands) + 1e-9
    centroid_hz = sum(f * e for f, e in zip(TONOTOPIC_HZ, raw_bands)) / total_e

    # Low (24-260 Hz: whales & V8), Speech (260-3600 Hz), High (3600-7600 Hz)
    low_e = sum(e for f, e in zip(TONOTOPIC_HZ, raw_bands) if f < 260.0)
    mid_e = sum(e for f, e in zip(TONOTOPIC_HZ, raw_bands) if 260.0 <= f <= 3600.0)
    hi_e = sum(e for f, e in zip(TONOTOPIC_HZ, raw_bands) if f > 3600.0)

    # Smoothed 20 ms amplitude envelope (3-point MA eliminates low-frequency carrier ripple!)
    hop = max(1, sample_rate // 50)
    raw_env = [
        math.sqrt(sum(v * v for v in win[i : i + hop]) / len(win[i : i + hop]))
        for i in range(0, len(win), hop)
    ]
    env = [
        sum(raw_env[max(0, i - 1) : min(len(raw_env), i + 2)])
        / len(raw_env[max(0, i - 1) : min(len(raw_env), i + 2)])
        for i in range(len(raw_env))
    ]
    mean_env = sum(env) / max(1, len(env))
    peaks = 0
    last_pk = -4
    for i in range(1, len(env) - 1):
        if i - last_pk >= 3 and env[i] > mean_env * 1.10 and env[i] >= env[i - 1] and env[i] > env[i + 1]:
            # Require genuine envelope modulation depth (valleys nearby) so smooth whale moans
            # aren't confused with choppy V8 exhaust pulses or rapid staccato speech!
            local_min = min(env[max(0, i - 3) : min(len(env), i + 4)])
            if env[i] - local_min >= max(0.03, env[i] * 0.16):
                peaks += 1
                last_pk = i
    dur_s = len(win) / float(sample_rate)
    syllable_rate_hz = round(peaks / max(0.1, dur_s), 2)

    return {
        "band_hz": list(TONOTOPIC_HZ),
        "band_energy": raw_bands,
        "rms": round(rms, 4),
        "centroid_hz": round(centroid_hz, 1),
        "syllable_rate_hz": syllable_rate_hz,
        "low_band_ratio": round(low_e / total_e, 4),
        "speech_band_ratio": round(mid_e / total_e, 4),
        "high_band_ratio": round(hi_e / total_e, 4),
        "kloster_a_tau": kloster_accessible_volume(raw_bands, tau=0.18),
    }


def coordinate_hand_eye_vision_mouth(
    hand_sign: dict[str, Any] | None = None,
    eye_vision: dict[str, Any] | None = None,
    mouth_state: dict[str, Any] | None = None,
    acoustic: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Unify Hand (Sign) -> Eye (Gaze/Brow) -> Brain -> Vision -> Mouth coordination."""
    hs = hand_sign or {}
    ev = eye_vision or {}
    ms = mouth_state or {}
    ac = acoustic or {}

    hand_vel = max(0.0, min(1.0, _req_finite_float(hs.get("velocity"), "hand_sign.velocity", 0.0)))
    hand_height = max(0.0, min(1.0, _req_finite_float(hs.get("spatial_height"), "hand_sign.spatial_height", 0.5)))
    two_hand_sym = max(0.0, min(1.0, _req_finite_float(hs.get("symmetry"), "hand_sign.symmetry", 0.0)))
    sign_gloss = str(hs.get("gloss", "")).strip().upper()

    gaze_lock = max(0.0, min(1.0, _req_finite_float(ev.get("gaze_lock"), "eye_vision.gaze_lock", 0.7)))
    eyebrow_raise = max(0.0, min(1.0, _req_finite_float(ev.get("eyebrow_raise"), "eye_vision.eyebrow_raise", 0.2)))
    scene_salience = max(0.0, min(1.0, _req_finite_float(ev.get("scene_salience"), "eye_vision.scene_salience", 0.5)))

    # If mouth viseme isn't explicitly given, predict coordinated mouth kinematics from audio + sign!
    if "jaw_open" in ms or "lip_round" in ms:
        jaw_open = max(0.0, min(1.0, _req_finite_float(ms.get("jaw_open"), "mouth_state.jaw_open", 0.2)))
        lip_round = max(0.0, min(1.0, _req_finite_float(ms.get("lip_round"), "mouth_state.lip_round", 0.2)))
    else:
        rms = float(ac.get("rms", 0.0))
        low_r = float(ac.get("low_band_ratio", 0.0))
        hi_r = float(ac.get("high_band_ratio", 0.0))
        jaw_open = round(min(1.0, 0.12 + 0.72 * max(rms * 2.2, hand_vel * 0.8)), 3)
        lip_round = round(min(1.0, 0.15 + 0.75 * low_r - 0.20 * hi_r), 3)

    # Select crisp mouth viseme class
    if jaw_open < 0.14:
        viseme = "REST" if hand_vel < 0.15 else "BILABIAL_MBP"
    elif lip_round > 0.58:
        viseme = "ROUNDED_OO"
    elif jaw_open > 0.62:
        viseme = "OPEN_AA"
    elif float(ac.get("high_band_ratio", 0.0)) > 0.26:
        viseme = "FRICATIVE_FV"
    else:
        viseme = "SPREAD_EE"

    # ASL / Cross-Modal prosody tag from eyebrow + gaze + tempo
    if eyebrow_raise >= 0.65:
        prosody = "QUESTION_RISING_BROW"
    elif gaze_lock >= 0.85 and (float(ac.get("syllable_rate_hz", 0.0)) >= 4.2 or hand_vel >= 0.75):
        prosody = "URGENT_ACTION_FOCUS"
    elif two_hand_sym >= 0.65:
        prosody = "EMPHATIC_SYMMETRIC_SIGN"
    else:
        prosody = "WARM_CONVERSATIONAL"

    # 8 compact cross-modal channels (normalized 0..1)
    cross_channels = [
        round(hand_vel, 4),
        round(hand_height, 4),
        round(two_hand_sym, 4),
        round(gaze_lock, 4),
        round(eyebrow_raise, 4),
        round(scene_salience, 4),
        round(jaw_open, 4),
        round(lip_round, 4),
    ]

    return {
        "sign_gloss": sign_gloss or "NONE",
        "prosody": prosody,
        "mouth_viseme": viseme,
        "viseme_info": VISEME_TABLE[viseme],
        "jaw_open": round(jaw_open, 3),
        "lip_round": round(lip_round, 3),
        "cross_modal_vector_8": cross_channels,
        "cross_modal_labels": [
            "hand_velocity",
            "hand_height",
            "hand_symmetry",
            "eye_gaze_lock",
            "eyebrow_prosody",
            "vision_salience",
            "mouth_jaw_open",
            "mouth_lip_round",
        ],
    }


def classify_sound_and_speech_style(
    acoustic: dict[str, Any],
    coord: dict[str, Any],
) -> dict[str, Any]:
    """Clean, transparent rule+geometry recognizer — zero black-box over-engineering."""
    rms = float(acoustic["rms"])
    centroid = float(acoustic["centroid_hz"])
    low_r = float(acoustic["low_band_ratio"])
    mid_r = float(acoustic["speech_band_ratio"])
    syl = float(acoustic["syllable_rate_hz"])
    a_tau = int(acoustic["kloster_a_tau"])
    hand_v = float(coord["cross_modal_vector_8"][0])
    gaze = float(coord["cross_modal_vector_8"][3])

    # Sign-dominant visual communication (low audio or active high-velocity signing)
    if hand_v >= 0.45 and (rms < 0.08 or coord["sign_gloss"] != "NONE"):
        style = "SIGN_LANGUAGE_CROSS_MODAL"
        label = "Sign Language (Hand -> Eye -> Brain -> Vision -> Mouth)"
        confidence = round(min(0.98, 0.72 + 0.24 * hand_v), 3)
        note = f"Gloss={coord['sign_gloss']} | Prosody={coord['prosody']} | Viseme={coord['mouth_viseme']}"
    elif low_r >= 0.40 and centroid < 520.0 and syl >= 3.5:
        style = "AMERICAN_MUSCLE_CAR_V8"
        label = "American Muscle Car V8 Rumble & Exhaust Cadence"
        confidence = round(min(0.98, 0.70 + 0.45 * low_r), 3)
        note = "Cross-plane V8 low-frequency pulse train with rich exhaust overtones"
    elif low_r >= 0.34 and centroid < 700.0 and syl < 3.5:
        style = "WHALE_SONG_OCEANIC"
        label = "Humpback / Blue Whale Resonant Ocean Song"
        confidence = round(min(0.98, 0.72 + 0.40 * low_r), 3)
        note = "Slow harmonic sweep through the passive acoustic waveguide"
    elif mid_r >= 0.45 and syl >= 4.2 and gaze >= 0.75:
        style = "TOM_CRUISE_ACTION_CINEMA"
        label = "High-Tempo Action Movie Dialogue (Tom Cruise Sprint Style)"
        confidence = round(min(0.98, 0.74 + 0.22 * mid_r), 3)
        note = "Crisp 2.7 kHz canal presence, rapid staccato cadence, locked eye-mouth sync"
    elif rms < 0.02 and hand_v < 0.15:
        style = "QUIET_LISTENING_IDLE"
        label = "Quiet Room Listening Baseline"
        confidence = 0.95
        note = "Low ambient floor; waveguide ready for sound or hand-sign onset"
    else:
        style = "WARM_STORYTELLING_SPEECH"
        label = "Conversational & Storytelling Speech (Book Club / Bug Politics)"
        confidence = round(min(0.96, 0.68 + 0.25 * mid_r), 3)
        note = "Balanced speech formants and gentle rhythmic phrasing"

    return {
        "style_id": style,
        "label": label,
        "confidence": confidence,
        "explanation": note,
        "kloster_a_tau_acoustic": a_tau,
        "dominant_modality": "hand_vision_mouth" if style == "SIGN_LANGUAGE_CROSS_MODAL" else "acoustic_visual_fused",
    }


def encode_bci_spike_frame(
    acoustic: dict[str, Any],
    coord: dict[str, Any],
    classification: dict[str, Any],
    max_spike_rate_hz: float = 120.0,
) -> dict[str, Any]:
    """Encode 32 unified channels (24 tonotopic + 8 hand/eye/vision/mouth) as bounded BCI rate frames.

    Designed for easy interoperability with open benchtop neural decoders (e.g., Neuralink-style
    fixed-bin rate/spike encoders): strictly normalized [0, 120 Hz] synthetic channel firing rates,
    Kloster A_tau(p) sparsity indicator, and deterministic SHA-256 frame receipt.
    """
    vec32 = list(acoustic["band_energy"]) + list(coord["cross_modal_vector_8"])
    rates_hz = [round(v * max_spike_rate_hz, 2) for v in vec32]
    # Phase-lock angle (radians) helps temporal decoding of V8 rumble, whale harmonics & speech pitch
    phase_rad = [round((v * math.pi) - (0.5 * math.pi), 4) for v in vec32]
    total_a_tau = kloster_accessible_volume(vec32, tau=0.18)

    payload = {
        "channel_count": 32,
        "acoustic_channels": 24,
        "cross_modal_channels": 8,
        "bin_ms": 20,
        "frame_rate_hz": 50,
        "channel_rates_hz": rates_hz,
        "phase_lock_rad": phase_rad,
        "kloster_a_tau_32": total_a_tau,
        "style_id": classification["style_id"],
        "mouth_viseme": coord["mouth_viseme"],
        "sign_gloss": coord["sign_gloss"],
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["frame_sha256"] = digest
    payload.update(SAFETY_METADATA)
    return payload


def ear_canal_transduce(
    samples: list[float] | None = None,
    sample_rate: int = 16000,
    hand_sign: dict[str, Any] | None = None,
    eye_vision: dict[str, Any] | None = None,
    mouth_state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """THE single non-overengineered entry-point function acting as Zoe's Cross-Modal Ear Canal."""
    acoustic = acoustic_tonotopic_bank(samples or [], sample_rate=sample_rate)
    coord = coordinate_hand_eye_vision_mouth(
        hand_sign=hand_sign,
        eye_vision=eye_vision,
        mouth_state=mouth_state,
        acoustic=acoustic,
    )
    classification = classify_sound_and_speech_style(acoustic, coord)
    bci_frame = encode_bci_spike_frame(acoustic, coord, classification)

    return {
        "acoustic_canal": acoustic,
        "hand_eye_vision_mouth": coord,
        "recognition": classification,
        "bci_benchtop_frame": bci_frame,
        "safety": dict(SAFETY_METADATA),
    }


# ------------------------------------------------------------------------------
# Pure-Stdlib Demo Signal Generators (Whales, V8 Muscle Car, Tom Cruise Cinema,
# Sign Language Cross-Modal, and Warm Book-Club Storytelling)
# ------------------------------------------------------------------------------

def synthesize_preset(preset: str, duration_s: float = 1.0, sample_rate: int = 16000) -> dict[str, Any]:
    """Generate pure-stdlib synthetic audio + hand/eye/mouth streams for Zoe's favorite experiences."""
    n = int(duration_s * sample_rate)
    samples: list[float] = [0.0] * n
    hand_sign: dict[str, Any] = {"velocity": 0.05, "spatial_height": 0.3, "symmetry": 0.1, "gloss": "NONE"}
    eye_vision: dict[str, Any] = {"gaze_lock": 0.8, "eyebrow_raise": 0.2, "scene_salience": 0.7}
    mouth_state: dict[str, Any] = {}

    if preset == "whale":
        # Humpback whale resonant descending harmonic moan (95 Hz -> 52 Hz + 2nd/3rd harmonics)
        phase = 0.0
        for i in range(n):
            t = i / float(sample_rate)
            f0 = 118.0 - 52.0 * (t / duration_s) + 10.0 * math.sin(2.0 * math.pi * 1.4 * t)
            phase += 2.0 * math.pi * f0 / sample_rate
            env = math.sin(math.pi * t / duration_s) ** 0.7
            samples[i] = env * (
                0.55 * math.sin(phase)
                + 0.25 * math.sin(2.0 * phase)
                + 0.10 * math.sin(3.0 * phase)
            )
        eye_vision = {"gaze_lock": 0.85, "eyebrow_raise": 0.35, "scene_salience": 0.90}

    elif preset == "muscle_car":
        # Classic cross-plane American V8 rumble (lope idle + exhaust pulse @ 8 Hz + deep 65-180 Hz harmonics)
        for i in range(n):
            t = i / float(sample_rate)
            lope = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 8.5 * t)) ** 2
            rev = 1.0 + 0.28 * (t / duration_s)
            f_v8 = 64.0 * rev
            raw = (
                0.52 * math.sin(2.0 * math.pi * f_v8 * t)
                + 0.36 * math.sin(2.0 * math.pi * (f_v8 * 1.5) * t)
                + 0.28 * math.sin(2.0 * math.pi * (f_v8 * 2.0) * t)
                + 0.14 * math.sin(2.0 * math.pi * (f_v8 * 3.0) * t)
            )
            samples[i] = math.tanh(raw * 1.8) * lope * 0.72
        eye_vision = {"gaze_lock": 0.90, "eyebrow_raise": 0.45, "scene_salience": 0.95}

    elif preset == "tom_cruise":
        # High-energy rapid action-movie dialogue: crisp 6.2 syllables/s staccato + 780/1950/2720 Hz formants
        for i in range(n):
            t = i / float(sample_rate)
            syl_env = max(0.0, math.sin(2.0 * math.pi * 6.2 * t)) ** 1.3
            sig = (
                0.38 * math.sin(2.0 * math.pi * 780.0 * t)
                + 0.48 * math.sin(2.0 * math.pi * 1950.0 * t)
                + 0.44 * math.sin(2.0 * math.pi * 2720.0 * t)
            )
            samples[i] = sig * syl_env * 0.68
        hand_sign = {"velocity": 0.35, "spatial_height": 0.60, "symmetry": 0.30, "gloss": "NONE"}
        eye_vision = {"gaze_lock": 0.96, "eyebrow_raise": 0.40, "scene_salience": 0.94}

    elif preset == "sign_language":
        # Visual ASL phrase: "HELLO FRIEND — LISTEN WHALES?" (quiet audio + rich hand/eye/mouth stream)
        for i in range(n):
            t = i / float(sample_rate)
            samples[i] = 0.012 * math.sin(2.0 * math.pi * 240.0 * t)
        hand_sign = {
            "velocity": 0.84,
            "spatial_height": 0.78,
            "symmetry": 0.72,
            "gloss": "HELLO-FRIEND-HEAR-WHALE",
        }
        eye_vision = {"gaze_lock": 0.95, "eyebrow_raise": 0.85, "scene_salience": 0.92}
        mouth_state = {"jaw_open": 0.52, "lip_round": 0.64}

    else:
        # Warm book-club / politics-of-bugs storytelling cadence (~2.8 syl/s)
        for i in range(n):
            t = i / float(sample_rate)
            syl_env = 0.25 + 0.75 * max(0.0, math.sin(2.0 * math.pi * 1.4 * t))
            sig = (
                0.35 * math.sin(2.0 * math.pi * 210.0 * t)
                + 0.38 * math.sin(2.0 * math.pi * 620.0 * t)
                + 0.28 * math.sin(2.0 * math.pi * 1650.0 * t)
            )
            samples[i] = sig * syl_env * 0.50
        eye_vision = {"gaze_lock": 0.82, "eyebrow_raise": 0.30, "scene_salience": 0.75}

    return {
        "preset": preset,
        "samples": samples,
        "sample_rate": sample_rate,
        "hand_sign": hand_sign,
        "eye_vision": eye_vision,
        "mouth_state": mouth_state,
    }


def run_all_presets() -> dict[str, Any]:
    """Run all 5 canonical presets through ear_canal_transduce() and return clean JSON summary."""
    out: dict[str, Any] = {"safety": dict(SAFETY_METADATA), "presets": {}}
    for name in ("whale", "muscle_car", "tom_cruise", "sign_language", "storytelling"):
        p = synthesize_preset(name)
        res = ear_canal_transduce(
            samples=p["samples"],
            sample_rate=p["sample_rate"],
            hand_sign=p["hand_sign"],
            eye_vision=p["eye_vision"],
            mouth_state=p["mouth_state"],
        )
        out["presets"][name] = {
            "style_id": res["recognition"]["style_id"],
            "label": res["recognition"]["label"],
            "confidence": res["recognition"]["confidence"],
            "centroid_hz": res["acoustic_canal"]["centroid_hz"],
            "syllable_rate_hz": res["acoustic_canal"]["syllable_rate_hz"],
            "kloster_a_tau_32": res["bci_benchtop_frame"]["kloster_a_tau_32"],
            "mouth_viseme": res["hand_eye_vision_mouth"]["mouth_viseme"],
            "prosody": res["hand_eye_vision_mouth"]["prosody"],
            "frame_sha256": res["bci_benchtop_frame"]["frame_sha256"][:16],
        }
    return out


if __name__ == "__main__":
    print(json.dumps(run_all_presets(), indent=2))
