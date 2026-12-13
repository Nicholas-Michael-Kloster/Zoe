#!/usr/bin/env python3
"""Poetry-to-SID Living Music Box engine (pure Python stdlib + creative_common).

Maps any poem's syllable cadence, Kloster A_tau(p) accessible volume, Shannon
entropy, and per-word surprisal directly into:
  1. A 3-voice MOS 6581 SID chiptune (Lead, Arp, Bass) with PAL/NTSC 16-bit
     frequency registers, 24-bit phase accumulators, Triangle (Ring Mod),
     Sawtooth, 12-bit Pulse, 23-bit LFSR Noise (0x7FFFF8), Hard Sync, ADSR, and
     a 2x oversampled Chamberlin SVF, exported as 16-bit mono PCM RIFF .WAV.
  2. Deluxe Paint Kaleidoscope mandala geometry + pure-stdlib RGBA PNG.
  3. A 72-column 2x4 Unicode Braille broadside (U+2800..U+28FF).
  4. Epistemic metadata (executed=False, sentience_claimed=False,
     cure_claim=False, tokens_used=0) and SHA-256 tamper-evidence seal.
"""

from __future__ import annotations

import argparse
from collections import Counter
import io
import json
import math
from pathlib import Path
import re
import struct
import sys
import unicodedata
from typing import Any
import wave

import creative_common as cc

SID_CLOCK_PAL = 985248.0
SID_CLOCK_NTSC = 1022727.0
LFSR_SEED = 0x7FFFF8
VALID_WAVEFORMS = ("triangle", "sawtooth", "pulse", "noise", "off")
VALID_FILTER_MODES = ("LP", "BP", "HP", "NOTCH", "OFF")

_SCALE_BANK: tuple[tuple[str, tuple[int, ...]], ...] = (
    ("C_minor", (0, 2, 3, 5, 7, 8, 10)),
    ("D_dorian", (0, 2, 3, 5, 7, 9, 10)),
    ("A_minor_pentatonic", (0, 3, 5, 7, 10)),
    ("F_lydian", (0, 2, 4, 6, 7, 9, 11)),
)

_KALEIDO_CLUT: tuple[str, ...] = (
    "#070c17",  # 0: backdrop
    "#38bdf8",  # 1: cyan
    "#34d399",  # 2: mint
    "#eab34b",  # 3: gold
    "#f35670",  # 4: ruby
    "#c084fc",  # 5: violet
    "#fb923c",  # 6: amber
    "#2dd4bf",  # 7: teal
    "#f8fafc",  # 8: pearl
    "#f01a2a",  # 9: crimson
    "#00a859",  # 10: emerald
    "#36e0f4",  # 11: sky
    "#48ff84",  # 12: phosphor
    "#f8cc30",  # 13: saffron
    "#76eea5",  # 14: sage
    "#d946ef",  # 15: prism
)

_TOKEN_RE = re.compile(r"([^\W_]+(?:['’][^\W_]+)*)([^\w\s]*)", flags=re.UNICODE)
_VOWEL_GROUP_RE = re.compile(r"[aeiouy]+")


def _norm_zero(val: float) -> float:
    f = float(val)
    return 0.0 if f == 0.0 else f


def _round_clean(val: float, digits: int) -> float:
    r = round(float(val), digits)
    return 0.0 if r == 0.0 else r


def _strip_accents_ascii(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return "".join(ch for ch in stripped.lower() if "a" <= ch <= "z")


def _normalize_token(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    alnum = "".join(ch for ch in stripped.lower() if ("a" <= ch <= "z") or ("0" <= ch <= "9"))
    return alnum if alnum else text.lower()


def count_syllables(word: str) -> int:
    """Deterministic syllable count (>= 1) with NFKD folding and non-ASCII fallback."""
    if not isinstance(word, str):
        raise TypeError(f"word must be str, got {type(word).__name__}")
    nfc_lower = unicodedata.normalize("NFC", word).strip().lower()
    alpha = _strip_accents_ascii(word)
    if not alpha:
        alnum_count = sum(1 for ch in word if ch.isalnum())
        return max(1, min(3, (alnum_count + 1) // 2)) if alnum_count > 0 else 1

    groups = _VOWEL_GROUP_RE.findall(alpha)
    count = len(groups)
    if count == 0:
        return max(1, min(3, (len(alpha) + 2) // 3))

    if len(alpha) > 2 and alpha.endswith("e") and not nfc_lower.endswith(("é", "è", "ê", "ë")):
        if not (len(alpha) >= 3 and alpha.endswith("le") and alpha[-3] not in "aeiouy"):
            if count > 1:
                count -= 1

    if len(alpha) > 3 and alpha.endswith("ed"):
        if alpha[-3] not in "td" and count > 1:
            count -= 1
    elif len(alpha) > 3 and alpha.endswith("es"):
        if not (alpha[-3] in "sxz" or alpha.endswith(("ches", "shes"))) and count > 1:
            count -= 1

    return max(1, count)


def analyze_poem(poem_text: str, *, tau: float = 0.08) -> dict[str, Any]:
    """Parse poem into lines/stanzas/words and compute Kloster A_tau(p) & surprise."""
    if not isinstance(poem_text, str):
        raise TypeError(f"poem_text must be str, got {type(poem_text).__name__}")
    if isinstance(tau, bool) or not isinstance(tau, (int, float)) or not math.isfinite(float(tau)):
        raise ValueError("tau must be a finite number in (0, 1]")
    tau_f = float(tau)
    if tau_f <= 0.0 or tau_f > 1.0:
        raise ValueError("tau must be in (0, 1]")

    raw_lines = poem_text.splitlines()
    tokens: list[dict[str, Any]] = []
    cadence_by_line: list[int] = []
    non_empty_lines = 0
    stanza_idx = 0
    saw_line_in_stanza = False

    for line_idx, raw_line in enumerate(raw_lines):
        stripped = raw_line.strip()
        if not stripped:
            if saw_line_in_stanza:
                stanza_idx += 1
                saw_line_in_stanza = False
            continue
        line_matches = list(_TOKEN_RE.finditer(stripped))
        if not line_matches:
            continue
        saw_line_in_stanza = True
        non_empty_lines += 1
        line_syllables = 0
        for m in line_matches:
            word = m.group(1)
            punct = m.group(2) or ""
            norm = _normalize_token(word)
            syl = count_syllables(word)
            line_syllables += syl
            tokens.append(
                {
                    "index": len(tokens),
                    "raw": word,
                    "norm": norm,
                    "syllables": syl,
                    "line": line_idx,
                    "stanza": stanza_idx,
                    "punct": punct,
                }
            )
        cadence_by_line.append(line_syllables)

    total_words = len(tokens)
    if total_words == 0:
        raise ValueError("Poem contains no words or tokens to synthesize")

    counts = Counter(tok["norm"] for tok in tokens)
    ordered_items = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    if len(ordered_items) > 4096:
        head = ordered_items[:4095]
        tail_count = sum(cnt for _, cnt in ordered_items[4095:])
        folded_counts = dict(head)
        folded_counts["<tail>"] = folded_counts.get("<tail>", 0) + tail_count
    else:
        folded_counts = dict(ordered_items)

    probs = [cnt / total_words for cnt in folded_counts.values()]
    diff = 1.0 - math.fsum(probs)
    if abs(diff) > 1e-12:
        total_p = math.fsum(probs)
        probs = [max(0.0, min(1.0, p / total_p)) for p in probs]

    a_tau = cc.accessible_volume(probs, tau=tau_f)
    entropy_nats = _norm_zero(cc.shannon_entropy(probs))
    entropy_bits = _norm_zero(entropy_nats / math.log(2.0))

    token_records: list[dict[str, Any]] = []
    for tok in tokens:
        p_tok = counts[tok["norm"]] / total_words
        s_nats = cc.word_surprise(p_tok)
        s_bits = cc.word_surprise_bits(p_tok)
        rec = dict(tok)
        rec["prob"] = _round_clean(p_tok, 8)
        rec["surprise_nats"] = _round_clean(s_nats, 6)
        rec["surprise_bits"] = _round_clean(s_bits, 6)
        token_records.append(rec)

    total_syllables = sum(t["syllables"] for t in token_records)
    surprises = [t["surprise_nats"] for t in token_records]
    mean_surprise = math.fsum(surprises) / total_words
    max_surprise = max(surprises)
    stanza_count = max(t["stanza"] for t in token_records) + 1
    unique_words = len(counts)
    ttr = unique_words / total_words

    sister_idx = (a_tau + non_empty_lines + total_syllables) % len(cc.CANONICAL_SISTERS)
    dominant_sister = cc.CANONICAL_SISTERS[sister_idx]["id"]

    return {
        "total_words": total_words,
        "unique_words": unique_words,
        "type_token_ratio": _round_clean(ttr, 6),
        "line_count": non_empty_lines,
        "stanza_count": stanza_count,
        "total_syllables": total_syllables,
        "mean_syllables": _round_clean(total_syllables / total_words, 6),
        "cadence_by_line": cadence_by_line,
        "tau": _norm_zero(tau_f),
        "a_tau": a_tau,
        "entropy_nats": _round_clean(entropy_nats, 6),
        "entropy_bits": _round_clean(entropy_bits, 6),
        "mean_surprise_nats": _round_clean(mean_surprise, 6),
        "max_surprise_nats": _round_clean(max_surprise, 6),
        "dominant_sister": dominant_sister,
        "vocab_bins": len(probs),
        "tokens": token_records,
    }


def resolve_clock_hz(clock: str) -> tuple[str, float]:
    if not isinstance(clock, str):
        raise ValueError(f"clock must be 'pal' or 'ntsc', got {type(clock).__name__}")
    key = clock.strip().lower()
    if key == "pal":
        return "pal", SID_CLOCK_PAL
    if key == "ntsc":
        return "ntsc", SID_CLOCK_NTSC
    raise ValueError(f"Unsupported SID clock {clock!r}; expected 'pal' or 'ntsc'")


def freq_to_sid_reg(freq_hz: float, clock_hz: float = SID_CLOCK_PAL) -> int:
    """Convert frequency in Hz to 16-bit MOS 6581 Fn register."""
    if isinstance(clock_hz, bool) or not isinstance(clock_hz, (int, float)) or not math.isfinite(float(clock_hz)) or float(clock_hz) <= 0.0:
        raise ValueError("clock_hz must be a finite positive number")
    if isinstance(freq_hz, bool) or not isinstance(freq_hz, (int, float)) or not math.isfinite(float(freq_hz)):
        raise ValueError("freq_hz must be a finite number")
    f = float(freq_hz)
    clk = float(clock_hz)
    if f <= 0.0:
        return 0
    if f >= clk / 256.0:
        return 0xFFFF
    fn = int(round((f * 16777216.0) / clk))
    return max(0, min(0xFFFF, fn))


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((float(midi) - 69.0) / 12.0))


def _clamp(val: float, lo: float, hi: float) -> float:
    return lo if val < lo else hi if val > hi else val


def _build_sid_score(
    analysis: dict[str, Any],
    *,
    clock: str = "pal",
    bpm: float | None = None,
) -> dict[str, Any]:
    clock_name, clock_hz = resolve_clock_hz(clock)
    frame_hz = 50.0 if clock_name == "pal" else 60.0

    a_tau = int(analysis["a_tau"])
    entropy_nats = float(analysis["entropy_nats"])
    mean_syl = float(analysis["mean_syllables"])
    mean_surp = float(analysis["mean_surprise_nats"])
    max_surp = max(0.01, float(analysis["max_surprise_nats"]))
    tokens: list[dict[str, Any]] = list(analysis["tokens"])

    scale_idx = (a_tau + int(round(entropy_nats * 10.0))) % len(_SCALE_BANK)
    scale_name, scale_intervals = _SCALE_BANK[scale_idx]

    if bpm is None:
        bpm_val = 112.0 + min(48.0, mean_syl * 14.0 + a_tau * 2.0)
    else:
        if isinstance(bpm, bool) or not isinstance(bpm, (int, float)) or not math.isfinite(float(bpm)) or float(bpm) <= 0.0:
            raise ValueError("bpm must be a finite positive number")
        bpm_val = _clamp(float(bpm), 40.0, 240.0)

    raw_step_s = (60.0 / bpm_val) / 2.0
    frames_per_step = max(2, int(round(raw_step_s * frame_hz)))
    step_s = frames_per_step / frame_hz

    root_midi = 48 + ((a_tau * 2 + int(analysis["total_syllables"])) % 12)
    step_events: list[dict[str, Any]] = []

    def _scale_midi(base_midi: int, degree: int) -> int:
        n = len(scale_intervals)
        octv, idx = divmod(degree, n)
        return int(_clamp(base_midi + octv * 12 + scale_intervals[idx], 24, 96))

    for tok in tokens:
        syl = int(tok["syllables"])
        surp = float(tok["surprise_nats"])
        norm_surp = _clamp(surp / max(3.5, max_surp), 0.0, 1.0)
        deg_base = int(round(surp * 2.4)) + syl + int(tok["stanza"]) * 2
        n_sub = max(1, min(4, syl))
        for sub in range(n_sub):
            deg = deg_base + (sub if sub % 2 == 0 else -1)
            lead_midi = _scale_midi(root_midi + 12, deg)
            arp_deg = deg + (sub * 2) % 5
            arp_midi = _scale_midi(root_midi, arp_deg)
            bass_deg = int(tok["line"]) + int(tok["stanza"]) * 2
            bass_midi = _scale_midi(root_midi - 12, bass_deg if sub % 2 == 0 else bass_deg + 4)

            lead_wf = "pulse"
            arp_wf = "sawtooth" if norm_surp > 0.45 else "triangle"
            bass_wf = "triangle"
            use_ring = norm_surp > 0.72 and (sub % 2 == 1)
            use_sync = norm_surp > 0.85 and sub == 0
            pw = _round_clean(_clamp(0.24 + 0.30 * norm_surp, 0.12, 0.88), 4)

            is_punct_accent = any(ch in tok["punct"] for ch in ("!", "?", "—"))
            if sub == n_sub - 1 and is_punct_accent:
                bass_wf = "noise"

            step_events.append(
                {
                    "word": tok["raw"],
                    "syllable_step": sub + 1,
                    "dur_s": _norm_zero(step_s),
                    "voices": [
                        {
                            "midi": lead_midi,
                            "freq_hz": _round_clean(midi_to_hz(lead_midi), 3),
                            "sid_reg": freq_to_sid_reg(midi_to_hz(lead_midi), clock_hz),
                            "waveform": lead_wf,
                            "pw": pw,
                            "ring_mod": False,
                            "sync": use_sync,
                            "gain": 0.40 if not is_punct_accent else 0.46,
                        },
                        {
                            "midi": arp_midi,
                            "freq_hz": _round_clean(midi_to_hz(arp_midi), 3),
                            "sid_reg": freq_to_sid_reg(midi_to_hz(arp_midi), clock_hz),
                            "waveform": arp_wf,
                            "pw": 0.5,
                            "ring_mod": use_ring,
                            "sync": False,
                            "gain": 0.28,
                        },
                        {
                            "midi": bass_midi,
                            "freq_hz": _round_clean(midi_to_hz(bass_midi), 3),
                            "sid_reg": freq_to_sid_reg(midi_to_hz(bass_midi), clock_hz),
                            "waveform": bass_wf,
                            "pw": 0.5,
                            "ring_mod": False,
                            "sync": False,
                            "gain": 0.32 if bass_wf != "noise" else 0.22,
                        },
                    ],
                }
            )

        if any(ch in tok["punct"] for ch in (".", ";", "!", "?")):
            cadence_midi = _scale_midi(root_midi + 12, deg_base + 2)
            step_events.append(
                {
                    "word": tok["raw"],
                    "syllable_step": 0,
                    "dur_s": _norm_zero(step_s),
                    "voices": [
                        {
                            "midi": cadence_midi,
                            "freq_hz": _round_clean(midi_to_hz(cadence_midi), 3),
                            "sid_reg": freq_to_sid_reg(midi_to_hz(cadence_midi), clock_hz),
                            "waveform": "triangle",
                            "pw": 0.5,
                            "ring_mod": False,
                            "sync": False,
                            "gain": 0.24,
                        },
                        {
                            "midi": _scale_midi(root_midi, deg_base + 4),
                            "freq_hz": _round_clean(midi_to_hz(_scale_midi(root_midi, deg_base + 4)), 3),
                            "sid_reg": freq_to_sid_reg(midi_to_hz(_scale_midi(root_midi, deg_base + 4)), clock_hz),
                            "waveform": "triangle",
                            "pw": 0.5,
                            "ring_mod": False,
                            "sync": False,
                            "gain": 0.20,
                        },
                        {
                            "midi": root_midi - 12,
                            "freq_hz": _round_clean(midi_to_hz(root_midi - 12), 3),
                            "sid_reg": freq_to_sid_reg(midi_to_hz(root_midi - 12), clock_hz),
                            "waveform": "noise",
                            "pw": 0.5,
                            "ring_mod": False,
                            "sync": False,
                            "gain": 0.16,
                        },
                    ],
                }
            )

    # Guarantee even a 1-word poem produces a rich multi-step non-silent phrase (>= 0.7s).
    base_len = len(step_events)
    step_idx = 0
    while len(step_events) < 4 or sum(ev["dur_s"] for ev in step_events) < 0.70:
        src = step_events[step_idx % base_len]
        arp_shift = (step_idx % 4) * 2
        m0 = _scale_midi(src["voices"][0]["midi"], arp_shift)
        m1 = _scale_midi(src["voices"][1]["midi"], arp_shift + 2)
        m2 = src["voices"][2]["midi"]
        step_events.append(
            {
                "word": src["word"],
                "syllable_step": step_idx + 1,
                "dur_s": _norm_zero(step_s),
                "voices": [
                    {
                        "midi": m0,
                        "freq_hz": _round_clean(midi_to_hz(m0), 3),
                        "sid_reg": freq_to_sid_reg(midi_to_hz(m0), clock_hz),
                        "waveform": "pulse",
                        "pw": src["voices"][0]["pw"],
                        "ring_mod": False,
                        "sync": False,
                        "gain": 0.36,
                    },
                    {
                        "midi": m1,
                        "freq_hz": _round_clean(midi_to_hz(m1), 3),
                        "sid_reg": freq_to_sid_reg(midi_to_hz(m1), clock_hz),
                        "waveform": "sawtooth",
                        "pw": 0.5,
                        "ring_mod": False,
                        "sync": False,
                        "gain": 0.26,
                    },
                    {
                        "midi": m2,
                        "freq_hz": _round_clean(midi_to_hz(m2), 3),
                        "sid_reg": freq_to_sid_reg(midi_to_hz(m2), clock_hz),
                        "waveform": "triangle",
                        "pw": 0.5,
                        "ring_mod": False,
                        "sync": False,
                        "gain": 0.30,
                    },
                ],
            }
        )
        step_idx += 1

    # Cap total steps for crisp, fast synthesis while preserving full musical contour.
    if len(step_events) > 96:
        step_events = step_events[:96]

    filter_mode = "BP" if (mean_surp > 2.4 and a_tau >= 5) else "LP"
    cutoff_hz = _round_clean(_clamp(950.0 + mean_surp * 650.0 + a_tau * 120.0, 350.0, 4600.0), 2)
    resonance = _round_clean(_clamp(0.22 + 0.06 * a_tau, 0.05, 0.78), 4)

    return {
        "chip": "MOS_6581_SID",
        "clock": clock_name,
        "clock_hz": _norm_zero(clock_hz),
        "frame_hz": _norm_zero(frame_hz),
        "bpm": _round_clean(bpm_val, 2),
        "scale": scale_name,
        "step_duration_s": _round_clean(step_s, 6),
        "total_steps": len(step_events),
        "total_duration_s": _round_clean(sum(ev["dur_s"] for ev in step_events), 4),
        "filter_mode": filter_mode,
        "cutoff_hz": cutoff_hz,
        "resonance": resonance,
        "voices": ["lead_pulse", "arp_saw_tri", "bass_tri_noise"],
        "events": step_events,
    }


def _osc_sample(
    waveform: str,
    acc: int,
    pw12: int,
    mod_msb: int,
    ring_mod: bool,
    lfsr: int,
) -> float:
    if waveform == "off":
        return 0.0
    if waveform == "sawtooth":
        return ((acc >> 12) / 2047.5) - 1.0
    if waveform == "triangle":
        msb = (acc >> 23) & 1
        if ring_mod:
            msb ^= mod_msb
        tri12 = (acc >> 11) & 0xFFF
        if msb:
            tri12 = 0xFFF - tri12
        return (tri12 / 2047.5) - 1.0
    if waveform == "pulse":
        return 1.0 if ((acc >> 12) < pw12) else -1.0
    if waveform == "noise":
        return ((lfsr >> 11) / 2047.5) - 1.0
    raise ValueError(f"Unknown SID waveform: {waveform!r}")


def render_sid_pcm(
    score: dict[str, Any],
    *,
    sample_rate: int = 22050,
    adsr: tuple[float, float, float, float] = (0.008, 0.08, 0.55, 0.06),
    master_gain: float = 0.85,
) -> list[int]:
    """Synthesize 3-voice MOS 6581 SID PCM samples using pure Python stdlib."""
    if isinstance(sample_rate, bool) or not isinstance(sample_rate, int) or sample_rate < 8000:
        raise ValueError("sample_rate must be an integer >= 8000")

    clock_hz = float(score["clock_hz"])
    events: list[dict[str, Any]] = score["events"]
    if not events:
        raise ValueError("SID score contains no events")

    filter_mode = str(score.get("filter_mode", "LP")).upper()
    if filter_mode not in VALID_FILTER_MODES:
        raise ValueError(f"Invalid filter mode: {filter_mode!r}")

    fc = _clamp(float(score.get("cutoff_hz", 2200.0)), 20.0, sample_rate * 0.45)
    res = _clamp(float(score.get("resonance", 0.35)), 0.0, 0.99)
    svf_f = min(2.0 * math.sin(math.pi * fc / (2.0 * sample_rate)), 0.90)
    svf_q = max(0.05, 1.0 - res * 0.95)

    a_s, d_s, sus_lvl, r_s = (
        max(0.0, float(adsr[0])),
        max(0.0, float(adsr[1])),
        _clamp(float(adsr[2]), 0.0, 1.0),
        max(0.0, float(adsr[3])),
    )
    a_step = (1.0 / (a_s * sample_rate)) if a_s > 0.0 else 1.0
    d_coef = (1.0 - math.exp(-1.0 / (d_s * sample_rate))) if d_s > 0.0 else 1.0
    r_mult = math.exp(-1.0 / (r_s * sample_rate)) if r_s > 0.0 else 0.0

    acc = [0, 0, 0]
    lfsr = [LFSR_SEED, LFSR_SEED, LFSR_SEED]
    prev_bit19 = [0, 0, 0]
    env_state = [0, 0, 0]  # 0=IDLE, 1=ATTACK, 2=DECAY, 3=SUSTAIN, 4=RELEASE
    env_val = [0.0, 0.0, 0.0]

    lp = 0.0
    bp = 0.0
    out_pcm: list[int] = []

    for ev in events:
        n_samp = max(1, int(round(float(ev["dur_s"]) * sample_rate)))
        gate_off_samp = max(1, int(round(n_samp * 0.84)))
        voices = ev["voices"]
        incs = []
        pws = []
        wfs = []
        rings = []
        syncs = []
        gains = []

        for i in range(3):
            v = voices[i]
            fn = int(v["sid_reg"])
            eff_freq = (fn * clock_hz) / 16777216.0
            inc = int(round((eff_freq * 16777216.0) / sample_rate))
            incs.append(inc)
            pws.append(max(0, min(4095, int(round(float(v.get("pw", 0.5)) * 4095.0)))))
            wf = str(v["waveform"])
            if wf not in VALID_WAVEFORMS:
                raise ValueError(f"Unsupported waveform {wf!r}")
            wfs.append(wf)
            rings.append(bool(v.get("ring_mod", False)))
            syncs.append(bool(v.get("sync", False)))
            gains.append(float(v.get("gain", 0.33)))
            env_state[i] = 1  # Gate ON -> ATTACK

        for s_idx in range(n_samp):
            gate = s_idx < gate_off_samp
            wrapped = [False, False, False]

            for i in range(3):
                raw_next = acc[i] + incs[i]
                wrapped[i] = raw_next >= 0x1000000
                acc[i] = raw_next & 0xFFFFFF
                bit19 = (acc[i] >> 19) & 1
                if bit19 == 1 and prev_bit19[i] == 0:
                    fb = ((lfsr[i] >> 22) ^ (lfsr[i] >> 17)) & 1
                    nxt = ((lfsr[i] << 1) | fb) & 0x7FFFFF
                    lfsr[i] = nxt if nxt != 0 else LFSR_SEED
                prev_bit19[i] = bit19

            for i in range(3):
                mod_i = (i - 1) % 3
                if syncs[i] and wrapped[mod_i]:
                    acc[i] = 0

            mix_val = 0.0
            for i in range(3):
                if not gate and env_state[i] in (1, 2, 3):
                    env_state[i] = 4

                st = env_state[i]
                if st == 1:
                    if a_s <= 0.0:
                        env_val[i] = 1.0
                        env_state[i] = 2
                    else:
                        env_val[i] += a_step
                        if env_val[i] >= 1.0:
                            env_val[i] = 1.0
                            env_state[i] = 2
                elif st == 2:
                    if d_s <= 0.0:
                        env_val[i] = sus_lvl
                        env_state[i] = 3
                    else:
                        env_val[i] += (sus_lvl - env_val[i]) * d_coef
                        if abs(env_val[i] - sus_lvl) < 1e-4:
                            env_val[i] = sus_lvl
                            env_state[i] = 3
                elif st == 3:
                    env_val[i] = sus_lvl
                elif st == 4:
                    if r_s <= 0.0:
                        env_val[i] = 0.0
                        env_state[i] = 0
                    else:
                        env_val[i] *= r_mult
                        if env_val[i] < 1e-5:
                            env_val[i] = 0.0
                            env_state[i] = 0

                mod_i = (i - 1) % 3
                mod_msb = (acc[mod_i] >> 23) & 1
                raw_osc = _osc_sample(wfs[i], acc[i], pws[i], mod_msb, rings[i], lfsr[i])
                mix_val += raw_osc * env_val[i] * gains[i]

            if filter_mode == "OFF":
                filtered = mix_val
            else:
                notch = mix_val
                hp = mix_val
                for _ in range(2):
                    lp += svf_f * bp
                    hp = mix_val - lp - svf_q * bp
                    bp += svf_f * hp
                    notch = lp + hp
                if not (math.isfinite(lp) and math.isfinite(bp)):
                    lp = 0.0
                    bp = 0.0
                    filtered = mix_val
                elif filter_mode == "LP":
                    filtered = lp
                elif filter_mode == "BP":
                    filtered = bp
                elif filter_mode == "HP":
                    filtered = hp
                else:
                    filtered = notch

            scaled = _clamp(filtered * master_gain, -1.0, 1.0)
            out_pcm.append(int(round(scaled * 32767.0)))

    return out_pcm


def pcm_to_wav_bytes(samples: list[int], *, sample_rate: int = 22050) -> bytes:
    """Encode signed 16-bit mono PCM samples into RIFF/WAVE bytes via Python wave stdlib."""
    if not samples:
        raise ValueError("samples must not be empty")
    clamped = [max(-32767, min(32767, int(s))) for s in samples]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(clamped)}h", *clamped))
    return buf.getvalue()


def synthesize_poem_sid(
    poem_text: str,
    *,
    clock: str = "pal",
    sample_rate: int = 22050,
    bpm: float | None = None,
    tau: float = 0.08,
) -> tuple[bytes, dict[str, Any]]:
    """Analyze a poem and synthesize its 3-voice MOS 6581 SID WAV bytes + score."""
    analysis = analyze_poem(poem_text, tau=tau)
    score = _build_sid_score(analysis, clock=clock, bpm=bpm)
    samples = render_sid_pcm(score, sample_rate=sample_rate)
    wav_bytes = pcm_to_wav_bytes(samples, sample_rate=sample_rate)
    return wav_bytes, {"analysis": analysis, "score": score}


def build_kaleidoscope_mandala(analysis: dict[str, Any]) -> dict[str, Any]:
    """Generate Deluxe Paint Kaleidoscope symmetry, 16-color CLUT, and normalized strokes."""
    a_tau = int(analysis["a_tau"])
    line_count = int(analysis["line_count"])
    ttr = float(analysis["type_token_ratio"])
    max_surp = max(0.01, float(analysis["max_surprise_nats"]))
    tokens: list[dict[str, Any]] = list(analysis["tokens"])

    sector_options = (4, 6, 8, 12, 16)
    sectors = sector_options[(a_tau + line_count) % len(sector_options)]
    mirror = ttr >= 0.25 or len(tokens) < 4

    shift = a_tau % 15
    rotated = _KALEIDO_CLUT[1:]
    palette = [_KALEIDO_CLUT[0], *(rotated[shift:] + rotated[:shift])]

    strokes: list[dict[str, Any]] = []
    n_tok = len(tokens)
    for idx, tok in enumerate(tokens):
        t0 = idx / max(1, n_tok)
        t1 = (idx + 1) / max(1, n_tok)
        surp = float(tok["surprise_nats"])
        norm_s = _clamp(surp / max(3.0, max_surp), 0.0, 1.0)
        syl = int(tok["syllables"])

        r0 = 0.10 + 0.78 * t0
        r1 = _clamp(0.12 + 0.78 * t1 + 0.08 * math.sin(syl * 1.3 + idx * 0.6), 0.08, 0.94)
        a0 = t0 * 2.1 + (syl - 1) * 0.24
        a1 = a0 + 0.28 + 0.55 * norm_s
        color_idx = 1 + ((idx + syl + int(round(surp * 3.0))) % 15)
        width = _round_clean(1.8 + 1.6 * norm_s, 2)
        strokes.append(
            {
                "r0": _round_clean(r0, 5),
                "a0": _round_clean(a0, 5),
                "r1": _round_clean(r1, 5),
                "a1": _round_clean(a1, 5),
                "color_idx": color_idx,
                "color_hex": palette[color_idx],
                "width": width,
            }
        )

    # Ensure single-word poems also produce rich multi-petal strokes.
    while len(strokes) < 6:
        k = len(strokes)
        t0 = k / 6.0
        t1 = (k + 1) / 6.0
        color_idx = 1 + (k % 15)
        strokes.append(
            {
                "r0": _round_clean(0.15 + 0.68 * t0, 5),
                "a0": _round_clean(t0 * 1.8, 5),
                "r1": _round_clean(0.18 + 0.70 * t1, 5),
                "a1": _round_clean(t1 * 2.2, 5),
                "color_idx": color_idx,
                "color_hex": palette[color_idx],
                "width": 2.4,
            }
        )

    return {
        "sectors": sectors,
        "mirror": mirror,
        "palette": palette,
        "strokes": strokes,
    }


def _hex_to_rgba(hex_color: str) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 255


def _draw_thick_line_rgba(
    buf: bytearray,
    width: int,
    height: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    rgba: tuple[int, int, int, int],
    thickness: float,
) -> None:
    dx = x1 - x0
    dy = y1 - y0
    steps = max(1, int(math.ceil(max(abs(dx), abs(dy)) * 1.5)))
    rad = max(0.5, thickness * 0.5)
    r_int = int(math.ceil(rad))
    r_sq = rad * rad + 0.15
    rc, gc, bc, ac = rgba
    for i in range(steps + 1):
        t = i / steps
        px = int(round(x0 + dx * t))
        py = int(round(y0 + dy * t))
        for oy in range(-r_int, r_int + 1):
            yy = py + oy
            if not (0 <= yy < height):
                continue
            for ox in range(-r_int, r_int + 1):
                if ox * ox + oy * oy <= r_sq:
                    xx = px + ox
                    if 0 <= xx < width:
                        idx = (yy * width + xx) * 4
                        buf[idx] = rc
                        buf[idx + 1] = gc
                        buf[idx + 2] = bc
                        buf[idx + 3] = ac


def render_mandala_png(
    mandala: dict[str, Any],
    *,
    width: int = 256,
    height: int = 256,
) -> bytes:
    """Render Deluxe Paint Kaleidoscope mandala to pure-stdlib RGBA PNG bytes."""
    if isinstance(width, bool) or not isinstance(width, int) or width < 16:
        raise ValueError("width must be >= 16")
    if isinstance(height, bool) or not isinstance(height, int) or height < 16:
        raise ValueError("height must be >= 16")

    palette = mandala["palette"]
    bg_r, bg_g, bg_b, bg_a = _hex_to_rgba(palette[0])
    rgba = bytearray([bg_r, bg_g, bg_b, bg_a] * (width * height))

    cx = width * 0.5
    cy = height * 0.5
    scale = min(width, height) * 0.46
    sectors = int(mandala["sectors"])
    mirror = bool(mandala["mirror"])

    guide_rgba = (56, 189, 248, 255)
    for s in range(sectors):
        ang = (2.0 * math.pi * s) / sectors
        _draw_thick_line_rgba(
            rgba,
            width,
            height,
            cx,
            cy,
            cx + scale * math.cos(ang),
            cy + scale * math.sin(ang),
            (guide_rgba[0] // 4, guide_rgba[1] // 4, guide_rgba[2] // 4, 255),
            1.0,
        )

    for st in mandala["strokes"]:
        dx0 = float(st["r0"]) * scale * math.cos(float(st["a0"]))
        dy0 = float(st["r0"]) * scale * math.sin(float(st["a0"]))
        dx1 = float(st["r1"]) * scale * math.cos(float(st["a1"]))
        dy1 = float(st["r1"]) * scale * math.sin(float(st["a1"]))
        col = _hex_to_rgba(st["color_hex"])
        thick = max(1.0, float(st["width"]) * (width / 420.0) * 1.4)
        for s in range(sectors):
            ang = (2.0 * math.pi * s) / sectors
            c = math.cos(ang)
            sn = math.sin(ang)
            _draw_thick_line_rgba(
                rgba,
                width,
                height,
                cx + dx0 * c - dy0 * sn,
                cy + dx0 * sn + dy0 * c,
                cx + dx1 * c - dy1 * sn,
                cy + dx1 * sn + dy1 * c,
                col,
                thick,
            )
            if mirror:
                _draw_thick_line_rgba(
                    rgba,
                    width,
                    height,
                    cx + dx0 * c + dy0 * sn,
                    cy + dx0 * sn - dy0 * c,
                    cx + dx1 * c + dy1 * sn,
                    cy + dx1 * sn - dy1 * c,
                    col,
                    thick,
                )

    return cc.encode_rgba_png(width, height, rgba)


def render_braille_broadside(
    poem_text: str,
    analysis: dict[str, Any] | None = None,
    mandala: dict[str, Any] | None = None,
    score: dict[str, Any] | None = None,
    *,
    border: bool = True,
) -> str:
    """Render a 72-column 2x4 Unicode Braille broadside combining mandala + surprise bars."""
    if analysis is None:
        analysis = analyze_poem(poem_text)
    if mandala is None:
        mandala = build_kaleidoscope_mandala(analysis)

    canvas = cc.BrailleCanvas(cols=72, rows_chars=24)  # 144 x 96 subpixels
    cx, cy, rad = 46.0, 48.0, 40.0
    canvas.draw_circle(cx, cy, rad, fill=False, on=True)
    canvas.draw_circle(cx, cy, rad * 0.48, fill=False, on=True)

    sectors = int(mandala["sectors"])
    mirror = bool(mandala["mirror"])
    for st in mandala["strokes"][:36]:
        dx0 = float(st["r0"]) * rad * math.cos(float(st["a0"]))
        dy0 = float(st["r0"]) * rad * math.sin(float(st["a0"]))
        dx1 = float(st["r1"]) * rad * math.cos(float(st["a1"]))
        dy1 = float(st["r1"]) * rad * math.sin(float(st["a1"]))
        for s in range(sectors):
            ang = (2.0 * math.pi * s) / sectors
            c = math.cos(ang)
            sn = math.sin(ang)
            canvas.draw_line(
                cx + dx0 * c - dy0 * sn,
                cy + dx0 * sn + dy0 * c,
                cx + dx1 * c - dy1 * sn,
                cy + dx1 * sn + dy1 * c,
                on=True,
                thickness=1.0,
            )
            if mirror:
                canvas.draw_line(
                    cx + dx0 * c + dy0 * sn,
                    cy + dx0 * sn - dy0 * c,
                    cx + dx1 * c + dy1 * sn,
                    cy + dx1 * sn - dy1 * c,
                    on=True,
                    thickness=1.0,
                )

    # Right panel (x=96..141): Word-surprise spectrum & syllable bars
    canvas.draw_line(94, 4, 94, 91, on=True)
    canvas.draw_line(94, 91, 141, 91, on=True)
    toks = analysis["tokens"]
    max_s = max(1.0, float(analysis["max_surprise_nats"]))
    bars = toks[:22]
    for i, tok in enumerate(bars):
        bx = 97 + i * 2
        if bx >= 141:
            break
        h_surp = int(round((float(tok["surprise_nats"]) / max_s) * 74.0))
        canvas.draw_line(bx, 89, bx, max(8, 89 - h_surp), on=True)

    tau_y = max(8, min(88, 89 - int(round((-math.log(float(analysis["tau"]) + 1e-15) / max_s) * 74.0))))
    for tx in range(96, 141, 3):
        canvas.set_pixel(tx, tau_y, on=True)

    clock_tag = str(score["clock"]).upper() if score else "PAL"
    title = f"LIVING MUSIC BOX | A_tau={analysis['a_tau']} | {clock_tag}"
    grid_str = canvas.render(border=border, title=title if border else None)

    if not border:
        return grid_str

    # Keep all plain-text telemetry strictly outside the │...│ Braille grid rows.
    first_words = " ".join(t["raw"] for t in toks[:8])
    if len(toks) > 8:
        first_words += " ..."
    footer_lines = [
        f"Poem: {first_words}",
        (
            f"Words={analysis['total_words']} Unique={analysis['unique_words']} "
            f"Syllables={analysis['total_syllables']} A_tau({analysis['tau']})={analysis['a_tau']} "
            f"H={analysis['entropy_nats']:.3f} nats"
        ),
        (
            f"Sister={analysis['dominant_sister']} Sectors={sectors} "
            f"executed=False sentience_claimed=False cure_claim=False tokens_used=0"
        ),
    ]
    return grid_str + "\n" + "\n".join(footer_lines)


def compose_music_box(
    poem_text: str,
    *,
    clock: str = "pal",
    sample_rate: int = 22050,
    bpm: float | None = None,
    tau: float = 0.08,
) -> dict[str, Any]:
    """Run full Poetry-to-SID Living Music Box pipeline and attach SHA-256 epistemic seal."""
    wav_bytes, synth_bundle = synthesize_poem_sid(
        poem_text, clock=clock, sample_rate=sample_rate, bpm=bpm, tau=tau
    )
    analysis = synth_bundle["analysis"]
    score = synth_bundle["score"]
    mandala = build_kaleidoscope_mandala(analysis)
    braille = render_braille_broadside(
        poem_text, analysis=analysis, mandala=mandala, score=score, border=True
    )
    png_bytes = render_mandala_png(mandala, width=256, height=256)

    payload = {
        "contract": "zoe-living-music-box/v1",
        "analysis": analysis,
        "sid_score": score,
        "mandala": mandala,
        "braille_cols": 72,
        "wav_bytes_len": len(wav_bytes),
        "png_bytes_len": len(png_bytes),
        **cc.epistemic_metadata(),
    }
    sealed = cc.sha256_seal(payload)
    return {
        "metadata": sealed,
        "wav_bytes": wav_bytes,
        "png_bytes": png_bytes,
        "braille": braille,
    }


def _resolve_out_path(flag_val: str | None, out_dir: Path, default_name: str) -> Path | None:
    if flag_val is None:
        return None
    if flag_val == "__AUTO__":
        return out_dir / default_name
    p = Path(flag_val)
    return p if p.is_absolute() else (out_dir / p if p.parent == Path(".") else p)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Poetry-to-SID Living Music Box (pure Python stdlib + creative_common)."
    )
    src_group = parser.add_mutually_exclusive_group()
    src_group.add_argument("--poem-file", "--input", "--file", dest="poem_file", help="Path to UTF-8 poem text file.")
    src_group.add_argument("--poem", "--text", dest="poem_text", help="Inline poem text.")
    parser.add_argument("--out-dir", "--outdir", "--output-dir", dest="out_dir", default=".", help="Output directory.")
    parser.add_argument("--wav", "--wav-out", nargs="?", const="__AUTO__", default=None, help="Output .wav path.")
    parser.add_argument("--braille", "--braille-out", nargs="?", const="__AUTO__", default=None, help="Output 72-col Braille .txt path.")
    parser.add_argument("--json", "--json-out", "--meta", nargs="?", const="__AUTO__", default=None, help="Output JSON telemetry path.")
    parser.add_argument("--png", "--png-out", nargs="?", const="__AUTO__", default=None, help="Output mandala .png path.")
    parser.add_argument("--clock", "--system", dest="clock", choices=("pal", "ntsc"), default="pal", help="MOS 6581 clock standard.")
    parser.add_argument("--bpm", type=float, default=None, help="Override tempo in BPM.")
    parser.add_argument("--tau", type=float, default=0.08, help="Kloster A_tau(p) threshold in (0, 1].")
    parser.add_argument("--sample-rate", type=int, default=22050, help="WAV sample rate (Hz, >= 8000).")
    parser.add_argument("--all", action="store_true", help="Write WAV, Braille, JSON, and PNG outputs.")

    args = parser.parse_args(argv)

    if args.poem_file is not None:
        poem_path = Path(args.poem_file)
        if not poem_path.is_file():
            print(f"Error: poem file not found: {poem_path}", file=sys.stderr)
            return 2
        poem = poem_path.read_text(encoding="utf-8")
    elif args.poem_text is not None:
        poem = args.poem_text
    elif not sys.stdin.isatty():
        poem = sys.stdin.read()
    else:
        print("Error: provide --poem-file or --poem", file=sys.stderr)
        return 2

    try:
        result = compose_music_box(
            poem,
            clock=args.clock,
            sample_rate=args.sample_rate,
            bpm=args.bpm,
            tau=args.tau,
        )
    except (ValueError, TypeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    explicit_any = any(x is not None for x in (args.wav, args.braille, args.json, args.png))
    write_all = bool(args.all) or not explicit_any

    wav_path = _resolve_out_path(args.wav, out_dir, "music_box.wav") or (out_dir / "music_box.wav" if write_all else None)
    braille_path = _resolve_out_path(args.braille, out_dir, "music_box_braille.txt") or (out_dir / "music_box_braille.txt" if write_all else None)
    json_path = _resolve_out_path(args.json, out_dir, "music_box.json") or (out_dir / "music_box.json" if write_all else None)
    png_path = _resolve_out_path(args.png, out_dir, "music_box_mandala.png") or (out_dir / "music_box_mandala.png" if write_all else None)

    written: dict[str, str] = {}
    if wav_path is not None:
        wav_path.parent.mkdir(parents=True, exist_ok=True)
        wav_path.write_bytes(result["wav_bytes"])
        written["wav"] = wav_path.name
    if braille_path is not None:
        braille_path.parent.mkdir(parents=True, exist_ok=True)
        braille_path.write_text(result["braille"] + "\n", encoding="utf-8")
        written["braille"] = braille_path.name
    if png_path is not None:
        png_path.parent.mkdir(parents=True, exist_ok=True)
        png_path.write_bytes(result["png_bytes"])
        written["png"] = png_path.name
    if json_path is not None:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps(result["metadata"], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        written["json"] = json_path.name

    summary = {
        "status": "ok",
        "a_tau": result["metadata"]["analysis"]["a_tau"],
        "total_words": result["metadata"]["analysis"]["total_words"],
        "total_syllables": result["metadata"]["analysis"]["total_syllables"],
        "clock": result["metadata"]["sid_score"]["clock"],
        "outputs": written,
        "sha256": result["metadata"]["sha256"],
        **cc.epistemic_metadata(),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
