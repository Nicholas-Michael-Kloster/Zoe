"""Clean-room Poetic Resonance R(w) and Accessible-Volume Functional R_tau(w).

Implements:
- Token/sequence resonance R(w) with Goldilocks surprisal peak S* = 6.8
- Chill Peak detection
- Upgraded Accessible-Volume Poetic Functional R_tau(w)
- N400 Leap (zero arbitrary cutoffs via A_{p_t(w_t)}(p_t))
- Fast-Map Crossover detection (Delta A_tau contraction + high-tau crystallization)
- Polysemy vs Word Salad vs Cliche regime classification
- Pure-stdlib deterministic raw-text resonance scorer
"""

from __future__ import annotations

from bisect import bisect_right
from dataclasses import asdict, dataclass
import hashlib
import math
import re
import sys
from typing import Any, Sequence

from zoe_swellmark.engine import (
    accessible_volume,
    a_tau_from_logits,
    constitutional_metadata,
    normalize_probs,
)

S_STAR_DEFAULT = 6.8
LAMBDA_METER_DEFAULT = 1.0
GAMMA_VOICE_DEFAULT = 0.45

_FUNCTION_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "have",
        "he",
        "her",
        "his",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "our",
        "she",
        "that",
        "the",
        "their",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "we",
        "were",
        "with",
        "you",
        "your",
    }
)

_CLICHE_WORDS = frozenset(
    {
        "best",
        "better",
        "good",
        "great",
        "amazing",
        "awesome",
        "nice",
        "very",
        "really",
        "just",
        "thing",
        "things",
        "stuff",
        "solution",
        "solutions",
        "product",
        "service",
        "quality",
        "value",
        "fast",
        "easy",
        "simple",
    }
)

_SONORANTS = frozenset("lmnrwy")
_FRICATIVES = frozenset("fvszh")
_VOWELS = frozenset("aeiouy")


@dataclass(frozen=True)
class WordStepState:
    """Per-step distribution state for R_tau(w) evaluation."""

    word: str = ""
    probs_prev: Sequence[float] | None = None
    probs_curr: Sequence[float] | None = None
    logits_prev: Sequence[float] | None = None
    logits_curr: Sequence[float] | None = None
    chosen_index: int | None = None
    chosen_prob: float | None = None
    h_meter: float = 0.25
    phi_voice: float = 0.5


def compute_token_resonance(
    surprisal: float,
    h_meter: float,
    delta_h_sem: float,
    phi_voice: float,
    *,
    s_star: float = S_STAR_DEFAULT,
    lam: float = LAMBDA_METER_DEFAULT,
    gamma: float = GAMMA_VOICE_DEFAULT,
) -> float:
    """Compute R(w) = exp(-lam * H_meter) * [S * exp(1 - S / S*)] * DeltaH_sem * (1 + gamma * Phi_voice)."""
    for name, val in (
        ("surprisal", surprisal),
        ("h_meter", h_meter),
        ("delta_h_sem", delta_h_sem),
        ("phi_voice", phi_voice),
        ("s_star", s_star),
        ("lam", lam),
        ("gamma", gamma),
    ):
        if not math.isfinite(val):
            raise ValueError(f"{name} must be finite, got {val!r}")
    if s_star <= 0.0:
        raise ValueError(f"s_star must be > 0.0, got {s_star!r}")
    if lam < 0.0 or gamma < 0.0:
        raise ValueError("lam and gamma must be >= 0.0")
    if surprisal < 0.0 or h_meter < 0.0 or delta_h_sem < 0.0 or phi_voice < 0.0:
        raise ValueError("surprisal, h_meter, delta_h_sem, and phi_voice must be >= 0.0")

    meter_factor = math.exp(-lam * h_meter)
    goldilocks = surprisal * math.exp(1.0 - surprisal / s_star)
    voice_factor = 1.0 + gamma * phi_voice
    return meter_factor * goldilocks * delta_h_sem * voice_factor


def resonance_100(
    resonance: float,
    *,
    s_star: float = S_STAR_DEFAULT,
    gamma: float = GAMMA_VOICE_DEFAULT,
) -> float:
    """Readable 0-100 scaled score alongside raw R(w)."""
    if not math.isfinite(resonance) or not math.isfinite(s_star) or not math.isfinite(gamma):
        raise ValueError("resonance, s_star, and gamma must be finite")
    if s_star <= 0.0 or gamma < 0.0:
        raise ValueError("s_star must be > 0 and gamma >= 0")
    denom = s_star * (1.0 + gamma)
    return max(0.0, min(100.0, 100.0 * resonance / denom))


def is_chill_peak(
    resonance: float,
    h_meter: float,
    delta_h_sem: float,
    surprisal: float,
    *,
    s_star: float = S_STAR_DEFAULT,
    resonance_threshold: float = 5.0,
    max_h_meter: float = 0.45,
    min_delta_h: float = 0.55,
) -> bool:
    """Detect whether a lexical step achieves a Goldilocks Chill Peak."""
    return (
        (0.45 * s_star <= surprisal <= 1.65 * s_star)
        and (h_meter <= max_h_meter)
        and (delta_h_sem >= min_delta_h)
        and (resonance >= resonance_threshold)
    )


def n400_leap(
    probs: Sequence[float],
    chosen_index: int | None = None,
    *,
    chosen_prob: float | None = None,
) -> dict[str, Any]:
    """Evaluate exact integer N400 Leap A_{p_t(w_t)}(p_t) with zero arbitrary cutoffs."""
    if (chosen_index is None) == (chosen_prob is None):
        raise ValueError("Provide exactly one of chosen_index or chosen_prob")
    p = [float(v) for v in probs]
    if not p:
        raise ValueError("probs must be non-empty")
    if chosen_index is not None:
        if not (0 <= chosen_index < len(p)):
            raise ValueError(f"chosen_index {chosen_index} out of range [0, {len(p)})")
        chosen_p = p[chosen_index]
    else:
        assert chosen_prob is not None
        if not math.isfinite(chosen_prob) or not (0.0 <= chosen_prob <= 1.0):
            raise ValueError(f"chosen_prob must be finite in [0, 1], got {chosen_prob!r}")
        chosen_p = float(chosen_prob)

    leap = accessible_volume(p, chosen_p)
    if leap == 0:
        regime = "cliche"
    elif leap < 5:
        regime = "conventional_pivot"
    elif leap <= 50:
        regime = "sweet_spot_poetic_turn"
    else:
        regime = "high_divergence"
    return {
        "leap": leap,
        "chosen_prob": chosen_p,
        "regime": regime,
        "recoverable": leap <= 50,
    }


def detect_fast_map_crossover(
    p_prev: Sequence[float],
    p_curr: Sequence[float],
    *,
    tau_low: float = 0.02,
    tau_high: float = 0.25,
) -> dict[str, Any]:
    """Detect Fast-Map Crossover: low-tau contraction + high-tau crystallization (0 -> >=1)."""
    if not (math.isfinite(tau_low) and math.isfinite(tau_high)):
        raise ValueError("tau_low and tau_high must be finite")
    if not (0.0 <= tau_low < tau_high <= 1.0):
        raise ValueError(f"Require 0 <= tau_low < tau_high <= 1, got ({tau_low}, {tau_high})")

    a_low_prev = accessible_volume(p_prev, tau_low)
    a_low_curr = accessible_volume(p_curr, tau_low)
    delta_a_low = a_low_prev - a_low_curr
    a_high_prev = accessible_volume(p_prev, tau_high)
    a_high_curr = accessible_volume(p_curr, tau_high)
    crystallized = a_high_prev == 0 and a_high_curr >= 1
    crossover = delta_a_low > 0 and crystallized
    return {
        "tau_low": tau_low,
        "tau_high": tau_high,
        "a_low_prev": a_low_prev,
        "a_low_curr": a_low_curr,
        "delta_a_low": delta_a_low,
        "a_high_prev": a_high_prev,
        "a_high_curr": a_high_curr,
        "crystallized": crystallized,
        "crossover": crossover,
    }


def classify_semantic_regime(
    probs: Sequence[float],
    *,
    tau: float = 0.02,
) -> dict[str, Any]:
    """Separate Word Salad (0), Cliche (1), Focused Duality (2), Polysemy (3..15), and Diffuse (>15)."""
    if not math.isfinite(tau) or not (0.0 < tau <= 1.0):
        raise ValueError(f"tau must be finite in (0, 1], got {tau!r}")
    a_tau = accessible_volume(probs, tau)
    markov_cap = math.ceil(1.0 / tau) - 1
    if a_tau > markov_cap:
        raise AssertionError(f"Markov envelope violated: A_tau={a_tau} > {markov_cap}")
    if a_tau == 0:
        regime = "word_salad"
    elif a_tau == 1:
        regime = "cliche"
    elif a_tau == 2:
        regime = "focused_duality"
    elif a_tau <= 15:
        regime = "polysemy"
    else:
        regime = "diffuse_field"
    return {
        "tau": tau,
        "a_tau": a_tau,
        "markov_cap": markov_cap,
        "regime": regime,
    }


def _eval_curr_logits_single_pass(
    logits: Sequence[float],
    taus: Sequence[float],
    chosen_index: int,
) -> tuple[list[int], float, int]:
    """Compute A_tau counts, surprisal S_t (bits), and N400 leap in one exp() pass."""
    vec = [float(v) for v in logits]
    if not vec:
        raise ValueError("logits must be non-empty")
    if not (0 <= chosen_index < len(vec)):
        raise ValueError(f"chosen_index {chosen_index} out of range [0, {len(vec)})")
    for idx, val in enumerate(vec):
        if not math.isfinite(val):
            raise ValueError(f"logits[{idx}] must be finite, got {val!r}")
    m = max(vec)
    z = [val - m for val in vec]
    min_z = min(z)
    ex = [math.exp(zx) for zx in z]
    pos_exp = sum(1 for ev in ex if ev > 0.0)
    ln_z = math.log(math.fsum(ex))
    z_chosen = z[chosen_index]
    surprisal_bits = max(0.0, (ln_z - z_chosen) / math.log(2.0))
    leap = sum(1 for zx in z if zx > z_chosen)
    z_sorted = sorted(z)
    n = len(z_sorted)
    counts: list[int] = []
    for tau in taus:
        if tau == 0.0:
            counts.append(pos_exp)
        elif tau >= 1.0:
            counts.append(0)
        elif min_z == 0.0:
            counts.append(0 if tau >= 1.0 / n else n)
        else:
            ln_tau = math.log(tau)
            thresh = ln_z + ln_tau
            cnt = n - bisect_right(z_sorted, thresh)
            markov_cap = math.ceil(1.0 / tau) - 1
            if cnt > markov_cap:
                cnt = markov_cap
            counts.append(cnt)
    return counts, surprisal_bits, leap


def compute_r_tau_step(
    state: WordStepState,
    *,
    tau: float = 0.02,
    tau_high: float = 0.25,
    s_star: float = S_STAR_DEFAULT,
    lam: float = LAMBDA_METER_DEFAULT,
    gamma: float = GAMMA_VOICE_DEFAULT,
) -> dict[str, Any]:
    """Evaluate one time step of R_tau(w) in either probability space or logit space."""
    if not (math.isfinite(tau) and math.isfinite(tau_high)):
        raise ValueError("tau and tau_high must be finite")
    if not (0.0 <= tau < tau_high <= 1.0):
        raise ValueError(f"Require 0 <= tau < tau_high <= 1, got ({tau}, {tau_high})")
    if not (math.isfinite(s_star) and s_star > 0.0):
        raise ValueError(f"s_star must be finite and > 0, got {s_star!r}")
    if not (math.isfinite(lam) and lam >= 0.0 and math.isfinite(gamma) and gamma >= 0.0):
        raise ValueError("lam and gamma must be finite and >= 0")
    if not (math.isfinite(state.h_meter) and state.h_meter >= 0.0):
        raise ValueError(f"h_meter must be finite and >= 0, got {state.h_meter!r}")
    if not (math.isfinite(state.phi_voice) and state.phi_voice >= 0.0):
        raise ValueError(f"phi_voice must be finite and >= 0, got {state.phi_voice!r}")

    if state.logits_prev is not None and state.logits_curr is not None:
        if state.chosen_index is None:
            raise ValueError("chosen_index is required in logit mode")
        counts_prev = a_tau_from_logits(state.logits_prev, [tau, tau_high])
        assert isinstance(counts_prev, list)
        a_low_prev, a_high_prev = counts_prev
        counts_curr, surprisal, leap = _eval_curr_logits_single_pass(
            state.logits_curr, [tau, tau_high], state.chosen_index
        )
        a_low_curr, a_high_curr = counts_curr
        mode = "logit"
    elif state.probs_prev is not None and state.probs_curr is not None:
        a_low_prev = accessible_volume(state.probs_prev, tau)
        a_low_curr = accessible_volume(state.probs_curr, tau)
        a_high_prev = accessible_volume(state.probs_prev, tau_high)
        a_high_curr = accessible_volume(state.probs_curr, tau_high)
        leap_info = n400_leap(
            state.probs_curr,
            chosen_index=state.chosen_index,
            chosen_prob=state.chosen_prob,
        )
        chosen_p = float(leap_info["chosen_prob"])
        surprisal = -math.log2(max(chosen_p, 1e-300))
        leap = int(leap_info["leap"])
        mode = "probability"
    else:
        raise ValueError("WordStepState must provide either (logits_prev, logits_curr) or (probs_prev, probs_curr)")

    delta_a_low = a_low_prev - a_low_curr
    crystallize_bonus = 1 if a_high_curr >= 1 else 0
    crossover_gain = max(0, delta_a_low + crystallize_bonus)
    crystallized = a_high_prev == 0 and a_high_curr >= 1
    fast_map_crossover = delta_a_low > 0 and crystallized
    goldilocks = surprisal * math.exp(-surprisal / s_star)
    r_tau_val = (
        math.exp(-lam * state.h_meter)
        * goldilocks
        * float(crossover_gain)
        * (1.0 + gamma * state.phi_voice)
    )
    return {
        "word": state.word,
        "mode": mode,
        "surprisal": surprisal,
        "goldilocks_kernel": goldilocks,
        "h_meter": state.h_meter,
        "phi_voice": state.phi_voice,
        "a_low_prev": a_low_prev,
        "a_low_curr": a_low_curr,
        "delta_a_low": delta_a_low,
        "a_high_prev": a_high_prev,
        "a_high_curr": a_high_curr,
        "crossover_gain": crossover_gain,
        "crystallized": crystallized,
        "fast_map_crossover": fast_map_crossover,
        "n400_leap": leap,
        "r_tau": r_tau_val,
    }


def compute_r_tau_sequence(
    steps: Sequence[WordStepState],
    *,
    tau: float = 0.02,
    tau_high: float = 0.25,
    s_star: float = S_STAR_DEFAULT,
    lam: float = LAMBDA_METER_DEFAULT,
    gamma: float = GAMMA_VOICE_DEFAULT,
) -> dict[str, Any]:
    """Compute R_tau(w) summed across a sequence of WordStepState transitions."""
    step_reports = [
        compute_r_tau_step(
            st,
            tau=tau,
            tau_high=tau_high,
            s_star=s_star,
            lam=lam,
            gamma=gamma,
        )
        for st in steps
    ]
    r_tau_total = math.fsum(item["r_tau"] for item in step_reports)
    return {
        "tau": tau,
        "tau_high": tau_high,
        "s_star": s_star,
        "lam": lam,
        "gamma": gamma,
        "step_count": len(step_reports),
        "r_tau_total": r_tau_total,
        "fast_map_crossovers": [
            idx for idx, item in enumerate(step_reports) if item["fast_map_crossover"]
        ],
        "steps": step_reports,
        "constitutional": constitutional_metadata(),
    }


def _estimate_syllables(word: str) -> int:
    clean = re.sub(r"[^a-z]", "", word.lower())
    if not clean:
        return 1
    if len(clean) <= 3:
        return 1
    groups = re.findall(r"[aeiouy]+", clean)
    count = len(groups)
    if clean.endswith("e") and not clean.endswith("le") and count > 1:
        count -= 1
    return max(1, count)


def _phonetic_texture(word: str, prev_word: str | None, line_end_rhyme_match: bool) -> float:
    low = re.sub(r"[^a-z]", "", word.lower())
    if not low:
        return 0.0
    sonorant_ratio = sum(1 for ch in low if ch in _SONORANTS) / len(low)
    fricative_ratio = sum(1 for ch in low if ch in _FRICATIVES) / len(low)
    vowel_ratio = sum(1 for ch in low if ch in _VOWELS) / len(low)
    allit = 0.22 if (prev_word and prev_word[:1].lower() == low[:1] and len(low) > 2) else 0.0
    rhyme = 0.25 if line_end_rhyme_match else 0.0
    score = 0.65 * sonorant_ratio + 0.35 * fricative_ratio + 0.30 * vowel_ratio + allit + rhyme
    return max(0.0, min(1.0, score))


def _rhyme_tail(word: str) -> str:
    low = re.sub(r"[^a-z]", "", word.lower())
    if len(low) < 2:
        return low
    m = re.search(r"[aeiouy][a-z]*$", low)
    return m.group(0) if m else low[-2:]


def _synthetic_candidate_field(
    word: str,
    idx: int,
    total_words: int,
    is_line_end: bool,
) -> tuple[list[float], list[float], int, float]:
    """Deterministic clean-room candidate distributions (p_prev, p_curr, chosen_idx, delta_h_sem)."""
    vocab_size = 64
    low = word.lower()
    digest = hashlib.sha256(f"{low}:{idx}".encode("utf-8")).digest()
    jitter = (digest[0] / 255.0) * 0.45

    if low in _FUNCTION_WORDS:
        chosen_idx = 0
        # Routine grammatical continuation: high concentration, low surprisal.
        raw_curr = [4.0] + [1.0 / (k + 1.5) for k in range(1, vocab_size)]
        raw_prev = [2.2] + [1.0 / (k + 1.2) for k in range(1, vocab_size)]
        delta_h_sem = 0.18
    elif low in _CLICHE_WORDS:
        chosen_idx = 0
        raw_curr = [5.2] + [0.4 / (k + 1.0) for k in range(1, vocab_size)]
        raw_prev = [3.8] + [0.6 / (k + 1.0) for k in range(1, vocab_size)]
        delta_h_sem = 0.22
    else:
        # Vivid lexical choice: sits in recoverable N400 sweet spot or crystallizes at phrase end.
        sylls = _estimate_syllables(low)
        richness = min(1.0, (len(low) + sylls) / 11.0 + 0.25 * jitter)
        if is_line_end or idx == total_words - 1:
            chosen_idx = 0
            # Open field of 16 active candidates (~0.06 each > tau=0.02, all < tau_high=0.25)
            # that contracts sharply as meaning crystallizes onto the anchor word.
            raw_prev = [0.06 if k < 16 else 0.001 for k in range(vocab_size)]
            raw_curr = [4.8] + [0.65 / ((k + 1) ** 1.15) for k in range(1, vocab_size)]
            delta_h_sem = 0.72 + 0.22 * richness
        else:
            chosen_idx = 6 + (digest[1] % 7)  # 6..12 candidates strictly ahead -> sweet-spot N400 leap
            raw_prev = [1.0 / ((k + 1) ** 0.42) for k in range(vocab_size)]
            # Build Zipfian curve and assign chosen word near Goldilocks surprisal (~6.0-7.4 bits).
            raw_curr = [1.0 / ((k + 1) ** 0.85) for k in range(vocab_size)]
            base_sum = sum(raw_curr) - raw_curr[chosen_idx]
            target_p = 2.0 ** (-(5.8 + 1.4 * richness))
            target_p = max(0.004, min(0.035, target_p))
            raw_curr[chosen_idx] = (target_p * base_sum) / (1.0 - target_p)
            delta_h_sem = 0.58 + 0.30 * richness

    p_prev = normalize_probs(raw_prev)
    p_curr = normalize_probs(raw_curr)
    return p_prev, p_curr, chosen_idx, delta_h_sem


def score_text_resonance(
    text: str,
    *,
    tau: float = 0.02,
    tau_high: float = 0.25,
    s_star: float = S_STAR_DEFAULT,
    lam: float = LAMBDA_METER_DEFAULT,
    gamma: float = GAMMA_VOICE_DEFAULT,
) -> dict[str, Any]:
    """Score raw text for Poetic Resonance R(w), R_tau(w), Chill Peaks, and N400/Crossover telemetry."""
    if not (math.isfinite(tau) and math.isfinite(tau_high)):
        raise ValueError("tau and tau_high must be finite")
    if not (0.0 <= tau < tau_high <= 1.0):
        raise ValueError(f"Require 0 <= tau < tau_high <= 1, got ({tau}, {tau_high})")

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if not lines and text.strip():
        lines = [text.strip()]

    lexemes_with_line: list[tuple[str, int, bool]] = []
    for line_idx, line in enumerate(lines):
        found = re.findall(r"[A-Za-z0-9]+(?:'[A-Za-z0-9]+)?", line)
        for pos, lex in enumerate(found):
            lexemes_with_line.append((lex, line_idx, pos == len(found) - 1))

    if not lexemes_with_line:
        return {
            "empty_input": True,
            "word_count": 0,
            "r_total": 0.0,
            "r_mean": 0.0,
            "r_mean_100": 0.0,
            "r_tau_total": 0.0,
            "chill_peaks": [],
            "fast_map_crossovers": [],
            "words": [],
            "constitutional": constitutional_metadata(),
        }

    # Precompute line-end rhymes for subtle phonetic bonus.
    line_ends: dict[int, str] = {}
    for lex, line_idx, is_end in lexemes_with_line:
        if is_end:
            line_ends[line_idx] = _rhyme_tail(lex)
    rhyme_counts: dict[str, int] = {}
    for tail in line_ends.values():
        if tail:
            rhyme_counts[tail] = rhyme_counts.get(tail, 0) + 1

    syllable_counts = [_estimate_syllables(lex) for lex, _, _ in lexemes_with_line]
    mean_syll = sum(syllable_counts) / len(syllable_counts)

    step_states: list[WordStepState] = []
    word_entries: list[dict[str, Any]] = []
    chill_peaks: list[dict[str, Any]] = []

    for idx, (lex, line_idx, is_end) in enumerate(lexemes_with_line):
        prev_lex = lexemes_with_line[idx - 1][0] if idx > 0 else None
        if len(lexemes_with_line) == 1:
            h_meter = 0.25
        else:
            syll = syllable_counts[idx]
            h_meter = min(0.95, 0.12 + 0.14 * abs(syll - mean_syll))
            if is_end:
                h_meter = max(0.08, h_meter - 0.05)

        tail = _rhyme_tail(lex)
        rhyme_match = is_end and tail != "" and rhyme_counts.get(tail, 0) >= 2
        phi_voice = _phonetic_texture(lex, prev_lex, rhyme_match)

        p_prev, p_curr, chosen_idx, delta_h_sem = _synthetic_candidate_field(
            lex, idx, len(lexemes_with_line), is_end
        )
        chosen_p = p_curr[chosen_idx]
        surprisal = -math.log2(max(chosen_p, 1e-15))
        r_val = compute_token_resonance(
            surprisal,
            h_meter,
            delta_h_sem,
            phi_voice,
            s_star=s_star,
            lam=lam,
            gamma=gamma,
        )
        r100 = resonance_100(r_val, s_star=s_star, gamma=gamma)
        chill = is_chill_peak(r_val, h_meter, delta_h_sem, surprisal, s_star=s_star)

        state = WordStepState(
            word=lex,
            probs_prev=p_prev,
            probs_curr=p_curr,
            chosen_index=chosen_idx,
            h_meter=h_meter,
            phi_voice=phi_voice,
        )
        step_states.append(state)
        r_tau_step = compute_r_tau_step(
            state, tau=tau, tau_high=tau_high, s_star=s_star, lam=lam, gamma=gamma
        )
        leap_info = n400_leap(p_curr, chosen_index=chosen_idx)
        regime_info = classify_semantic_regime(p_curr, tau=tau)

        entry = {
            "index": idx,
            "word": lex,
            "line_index": line_idx,
            "surprisal": surprisal,
            "h_meter": h_meter,
            "delta_h_sem": delta_h_sem,
            "phi_voice": phi_voice,
            "r_w": r_val,
            "r_w_100": r100,
            "chill_peak": chill,
            "r_tau": r_tau_step["r_tau"],
            "n400_leap": leap_info["leap"],
            "n400_regime": leap_info["regime"],
            "fast_map_crossover": False if len(lexemes_with_line) == 1 else r_tau_step["fast_map_crossover"],
            "semantic_regime": regime_info["regime"],
        }
        word_entries.append(entry)
        if chill:
            chill_peaks.append(
                {
                    "index": idx,
                    "word": lex,
                    "r_w": r_val,
                    "r_w_100": r100,
                    "surprisal": surprisal,
                }
            )

    r_total = math.fsum(w["r_w"] for w in word_entries)
    r_mean = r_total / len(word_entries)
    r_tau_total = math.fsum(w["r_tau"] for w in word_entries)
    crossovers = (
        []
        if len(word_entries) == 1
        else [w["index"] for w in word_entries if w["fast_map_crossover"]]
    )
    return {
        "empty_input": False,
        "word_count": len(word_entries),
        "r_total": r_total,
        "r_mean": r_mean,
        "r_mean_100": resonance_100(r_mean, s_star=s_star, gamma=gamma),
        "r_tau_total": r_tau_total,
        "chill_peaks": chill_peaks,
        "fast_map_crossovers": crossovers,
        "words": word_entries,
        "constitutional": constitutional_metadata(),
    }
