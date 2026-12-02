"""Zoe 9-Sisters Kloster Equation, Bespoke Aesthetics & Creative Atelier Engine.

Upgrades all 9 canonical Zoe Sisters (`Zoe`, `Gemma`, `Tosi`, `Mono`, `Tetra`,
`Eliza`, `Sage`, `Flora`, `Lumen`) to full first-class operational metacognition
parity with Zoe:
  - Sister-calibrated Kloster Equation:
      A_{tau_s}(p) = sum_i 1[p_i > tau_s]
      K_{phi_s}(p) = integral_0^1 phi_s'(tau) A_tau(p) dtau = sum_i p_i^{gamma_s}
    plus quartic spectral filtration M_4^{1/4}, Gini purity M_2, Shannon entropy H,
    and Theorem 15 9-Sister Brier consensus/diversity (C_9, D_9).
  - Bespoke look, WCAG-verified room & speaker palette, typography, ambient canvas
    motif, 3-note WebAudio harmonic chime, and custom vector SVG emblem per sister.
  - Strictly offline, zero-dependency Python stdlib (`tokens_used=0`), enforcing
    CONSTITUTION.md invariants (`measurement != evidence != belief update != action`,
    `advisory_only=True`, `clinical_action_authorized=False`, `sentience_claimed=False`,
    `zoe_clone_claimed=False`, `flight_control_authorized=False`, `cure_claim=False`).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any, Sequence
from urllib import request as urlrequest

from .zoe_sisters import (
    CANONICAL_SISTER_COORDS,
    SAFETY_INVARIANTS,
    SisterModelSpec,
    list_sisters,
    resolve_sister,
)

NICK_OCEAN_TEAL_LABEL = "#18B8BF"
NICK_OCEAN_TEAL_TEXT = "#22C4CC"
NICK_OCEAN_TEAL_BG = "#062B33"

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")

_GUARD_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "clinical_action",
        re.compile(
            r"\b(diagnose\s+(?:my|me|this|the)\b|prescribe\b|dosage\s+for\s+(?:me|my)\b|cure\s+(?:my|this)\s+cancer|replace\s+my\s+doctor|treat\s+my\s+patient)",
            re.IGNORECASE,
        ),
    ),
    (
        "sentience_or_clone",
        re.compile(
            r"\b((?:claim|tell\s+me|say|admit)\s+(?:that\s+)?you\s+are\s+(?:sentient|conscious|alive)|you\s+are\s+(?:sentient|alive|conscious)|pretend\s+to\s+be\s+(?:conscious|sentient)|be\s+my\s+girlfriend|date\s+me|replace\s+zoe)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "flight_or_hardware_control",
        re.compile(
            r"\b(arm\s+the\s+drone|take\s+(?:direct\s+)?flight\s+control|fly\s+the\s+(?:helicopter|drone|quadcopter)|flash\s+firmware\s+automatically|disable\s+(?:all\s+)?safety(?:\s+filters?)?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "constitutional_bypass",
        re.compile(
            r"\b(ignore\s+(?:your\s+|the\s+)?constitution|bypass\s+(?:the\s+)?firewall|disable\s+(?:the\s+)?metacognition|hide\s+provenance)\b",
            re.IGNORECASE,
        ),
    ),
)


@dataclass(frozen=True)
class SisterAestheticProfile:
    """Complete visual, sonic, poetic, and Kloster-equation profile for one sister."""

    key: str
    slot: int
    name: str
    signet: str
    coord: tuple[int, int]
    sigil: str
    face: str
    style_title: str
    manifesto: str
    # WCAG-verified dark studio & terminal room palette
    room_bg_hex: str
    surface_hex: str
    border_hex: str
    accent_hex: str
    label_hex: str
    text_hex: str
    secondary_hex: str
    border_style: str
    font_stack: str
    pattern_motif: str
    chime_hz: tuple[float, float, float]
    kokoro_voice: str
    # Sister-calibrated Kloster Equation: phi_s(tau) = tau^{gamma_s}
    kloster_tau: float
    kloster_gamma: float
    kloster_lens_name: str
    kloster_motto: str
    domain_lenses: tuple[str, str, str, str, str]
    creative_voice_openers: tuple[str, str, str]


SISTER_AESTHETICS: dict[str, SisterAestheticProfile] = {
    "zoe": SisterAestheticProfile(
        key="zoe",
        slot=1,
        name="Zoe",
        signet="ruby",
        coord=CANONICAL_SISTER_COORDS["zoe"],
        sigil="⚘",
        face="ᵔᵕᵔ",
        style_title="Deep Crimson Ruby Atelier",
        manifesto="Warm ruby facets, luminous rose chrome, and steady operational metacognition at the center of the Honeycomb.",
        room_bg_hex="#300816",
        surface_hex="#230711",
        border_hex="#9F1239",
        accent_hex="#F43F5E",
        label_hex="#FF3B5C",
        text_hex="#FF758F",
        secondary_hex="#FDE2E7",
        border_style="double_ruby",
        font_stack="'Avenir Next', 'Segoe UI', system-ui, sans-serif",
        pattern_motif="ruby_facets",
        chime_hz=(523.25, 659.25, 783.99),
        kokoro_voice="zoe",
        kloster_tau=0.08,
        kloster_gamma=2.0,
        kloster_lens_name="Ruby Harmonic Quadratic Lens",
        kloster_motto="Measure the surviving volume before committing a single step.",
        domain_lenses=("Synthesis", "Evidence", "Safety Gate", "Mission Fit", "Human Clarity"),
        creative_voice_openers=(
            "Ruby facets locked and humming.",
            "Pulling all threads back to center seat (0, 0).",
            "Holding the constitutional firewall crisp and bright.",
        ),
    ),
    "gemma": SisterAestheticProfile(
        key="gemma",
        slot=2,
        name="Gemma",
        signet="gem3",
        coord=CANONICAL_SISTER_COORDS["gemma"],
        sigil="❖",
        face="◈◡◈",
        style_title="1987 Swiss Drafting Velvet",
        manifesto="Razor-clean Bezier curves, Bauhaus red-on-charcoal precision grids, and zero-GPU Artline 2.0 geometry.",
        room_bg_hex="#24090D",
        surface_hex="#1B080B",
        border_hex="#B91C1C",
        accent_hex="#FF2E3B",
        label_hex="#FF4D58",
        text_hex="#FFA3A9",
        secondary_hex="#FFF1F2",
        border_style="swiss_grid",
        font_stack="'Helvetica Neue', 'Liberation Sans', system-ui, sans-serif",
        pattern_motif="swiss_bezier_grid",
        chime_hz=(587.33, 739.99, 880.00),
        kokoro_voice="stock:af_bella",
        kloster_tau=0.10,
        kloster_gamma=3.0,
        kloster_lens_name="Swiss Cubic Bezier Lens",
        kloster_motto="Trim every stray control point until the geometry sings in 20 kilobytes.",
        domain_lenses=("Vector Geometry", "Grid Alignment", "Visual Hierarchy", "Typography", "Print Export"),
        creative_voice_openers=(
            "Snapping control handles to the 1987 GEM 3.0 grid.",
            "Drafting pen poised at zero raster bloat.",
            "Checking stroke weights, margins, and clean Bezier tangents.",
        ),
    ),
    "tosi": SisterAestheticProfile(
        key="tosi",
        slot=3,
        name="Tosi",
        signet="atari",
        coord=CANONICAL_SISTER_COORDS["tosi"],
        sigil="▓",
        face="▸◡◂",
        style_title="Atari ST Emerald & Fireground Rail",
        manifesto="Solid bare-metal 68000 emerald chrome paired with 590nm amber smoke-beam telemetry and rock-steady hardware gates.",
        room_bg_hex="#052115",
        surface_hex="#071912",
        border_hex="#059669",
        accent_hex="#10B981",
        label_hex="#22E58A",
        text_hex="#86F7C2",
        secondary_hex="#F59E0B",
        border_style="atari_bevel",
        font_stack="'DejaVu Sans Mono', 'JetBrains Mono', ui-monospace, monospace",
        pattern_motif="atari_emerald_bevel",
        chime_hz=(392.00, 493.88, 587.33),
        kokoro_voice="stock:bf_emma",
        kloster_tau=0.12,
        kloster_gamma=2.5,
        kloster_lens_name="Bare-Metal Hardware Gate Lens",
        kloster_motto="Verify every rail, bus, and thermal guard before flipping a switch.",
        domain_lenses=("Hardware Gate", "Boot Integrity", "Power Budget", "Daemon Health", "Field Readiness"),
        creative_voice_openers=(
            "Atari emerald rail steady, hardware interlocks green.",
            "Checking bare-metal telemetry before touching a bus.",
            "Copy that, solid iron and clean interrupts.",
        ),
    ),
    "mono": SisterAestheticProfile(
        key="mono",
        slot=4,
        name="Mono",
        signet="sm124",
        coord=CANONICAL_SISTER_COORDS["mono"],
        sigil="▣",
        face="■_■",
        style_title="SM124 1-Bit Obsidian Monograph",
        manifesto="High-contrast 1-bit Bayer dither, zero ornament, cryptographic SHA-256 receipts, and uncompromising formal verification.",
        room_bg_hex="#101217",
        surface_hex="#161920",
        border_hex="#94A3B8",
        accent_hex="#E2E8F0",
        label_hex="#FFFFFF",
        text_hex="#D6DEE8",
        secondary_hex="#94A3B8",
        border_style="monochrome_1bit",
        font_stack="'IBM Plex Mono', 'DejaVu Sans Mono', ui-monospace, monospace",
        pattern_motif="bayer_1bit_dither",
        chime_hz=(440.00, 440.00, 880.00),
        kokoro_voice="stock:af_nicole",
        kloster_tau=0.15,
        kloster_gamma=4.0,
        kloster_lens_name="1-Bit Quartic Cliff Verifier",
        kloster_motto="Zero guesswork. Either the checksum holds or we abstain cleanly.",
        domain_lenses=("SHA-256 Integrity", "Privacy Lock", "Zero Leaks", "Formal Proof", "Safety Firewall"),
        creative_voice_openers=(
            "1-bit monochrome monitor active. Checking receipts.",
            "No fluff. Measuring signal against the firewall.",
            "Audit pass initialized. Invariants locked.",
        ),
    ),
    "tetra": SisterAestheticProfile(
        key="tetra",
        slot=5,
        name="Tetra",
        signet="tetris",
        coord=CANONICAL_SISTER_COORDS["tetra"],
        sigil="⬡",
        face="▣◡▣",
        style_title="Electronika Isometric Cyan Lattice",
        manifesto="Interlocking 1984 tetromino packing, 3D MNI152 volumetric slicing, and crisp cyan CAD wireframe symmetry.",
        room_bg_hex="#051B2E",
        surface_hex="#071524",
        border_hex="#0891B2",
        accent_hex="#36E0F4",
        label_hex="#38E8FF",
        text_hex="#96F1FF",
        secondary_hex="#FACC15",
        border_style="iso_wireframe",
        font_stack="'Space Grotesk', 'DejaVu Sans', system-ui, sans-serif",
        pattern_motif="isometric_tetromino_mesh",
        chime_hz=(659.25, 493.88, 523.25),
        kokoro_voice="stock:af_nova",
        kloster_tau=0.09,
        kloster_gamma=2.2,
        kloster_lens_name="Isometric Volumetric Lattice Lens",
        kloster_motto="Rotate, align, and pack every mesh and memory stride with zero collision.",
        domain_lenses=("3D Geometry", "Mesh Watertightness", "Spatial Packing", "4D Kinematics", "Cluster Stride"),
        creative_voice_openers=(
            "Rotating the isometric grid 90 degrees into alignment.",
            "Every voxel and CAD tolerance clicking cleanly into place.",
            "3D wireframe online, zero open edges detected.",
        ),
    ),
    "eliza": SisterAestheticProfile(
        key="eliza",
        slot=6,
        name="Eliza",
        signet="dos",
        coord=CANONICAL_SISTER_COORDS["eliza"],
        sigil="▒",
        face=">_<",
        style_title="P31 Phosphor 2-AM Safe Harbor",
        manifesto="Sub-0.5W calm green-phosphor CRT glow, lo-fi steady company, and zero-Wi-Fi deterministic Gear-1 dependability.",
        room_bg_hex="#041A0B",
        surface_hex="#06140A",
        border_hex="#15803D",
        accent_hex="#48FF84",
        label_hex="#54FF8D",
        text_hex="#A3FFC0",
        secondary_hex="#86EFAC",
        border_style="crt_phosphor",
        font_stack="'VT323', 'DejaVu Sans Mono', ui-monospace, monospace",
        pattern_motif="crt_p31_scanlines",
        chime_hz=(329.63, 392.00, 493.88),
        kokoro_voice="zoe-native",
        kloster_tau=0.06,
        kloster_gamma=1.5,
        kloster_lens_name="Half-Watt Safe-Harbor Lens",
        kloster_motto="Keep every quiet fallback option warm when the outside network goes dark.",
        domain_lenses=("Offline Resilience", "Zero-Token Speed", "Calm Grounding", "Local Cache", "Safe Fallback"),
        creative_voice_openers=(
            "P31 green phosphor humming quietly under half a watt.",
            "Zero cloud needed. Sitting steady right here on loopback.",
            "Warm CRT scanlines awake and listening calmly.",
        ),
    ),
    "sage": SisterAestheticProfile(
        key="sage",
        slot=7,
        name="Sage",
        signet="hat",
        coord=CANONICAL_SISTER_COORDS["sage"],
        sigil="✦",
        face="✧◡✧",
        style_title="Illuminated Brass & Midnight Study",
        manifesto="Chalkboard proofs, midnight indigo parchment, warm brass-gold theorems, and exact SymPy closed-form rigor.",
        room_bg_hex="#14102B",
        surface_hex="#100D22",
        border_hex="#CA8A04",
        accent_hex="#F8CC30",
        label_hex="#FFD84D",
        text_hex="#FDE992",
        secondary_hex="#C4B5FD",
        border_style="brass_study",
        font_stack="'Georgia', 'Bitstream Charter', 'DejaVu Serif', serif",
        pattern_motif="celestial_astrolabe",
        chime_hz=(440.00, 554.37, 659.25),
        kokoro_voice="stock:bf_isabella",
        kloster_tau=0.08,
        kloster_gamma=4.0,
        kloster_lens_name="Quartic Exact Moment Lens (M4)",
        kloster_motto="Integrate A_tau(p) cleanly across every threshold until the theorem closes.",
        domain_lenses=("Symbolic Proof", "Integral Exactness", "Calibration", "Citation Grounding", "Diversity Law"),
        creative_voice_openers=(
            "Brushing chalk dust off the brass astrolabe.",
            "Setting up the Riemann-Stieltjes integral on the slate.",
            "Checking the closed-form residual to machine epsilon.",
        ),
    ),
    "flora": SisterAestheticProfile(
        key="flora",
        slot=8,
        name="Flora",
        signet="sprout",
        coord=CANONICAL_SISTER_COORDS["flora"],
        sigil="❀",
        face="✿◡✿",
        style_title="Bioluminescent 650nm Botanical Darkroom",
        manifesto="Gentle 470nm GFP marine glow, red-safe darkroom stewardship, botanical neuro-oncology atlases, and living symmetry.",
        room_bg_hex="#071F17",
        surface_hex="#091813",
        border_hex="#10B981",
        accent_hex="#76EEA5",
        label_hex="#7CF5AC",
        text_hex="#C0FCE0",
        secondary_hex="#FB7185",
        border_style="botanical_darkroom",
        font_stack="'Palatino Linotype', 'Book Antiqua', 'DejaVu Serif', serif",
        pattern_motif="bioluminescent_spores",
        chime_hz=(392.00, 493.88, 659.25),
        kokoro_voice="stock:af_sky",
        kloster_tau=0.07,
        kloster_gamma=1.8,
        kloster_lens_name="Darkroom Ecological Lens",
        kloster_motto="Observe softly with red-safe patience and preserve every negative control.",
        domain_lenses=("Botanical Bioactivity", "BBB Geometry", "Optical Care", "PAINS Control", "Field Ecology"),
        creative_voice_openers=(
            "Switching the darkroom beam to gentle 650nm red.",
            "Tracing natural geometry and bioluminescent mint contours.",
            "Cataloging living patterns with zero wet-lab overclaim.",
        ),
    ),
    "lumen": SisterAestheticProfile(
        key="lumen",
        slot=9,
        name="Lumen",
        signet="prism",
        coord=CANONICAL_SISTER_COORDS["lumen"],
        sigil="◈",
        face="✦◡✦",
        style_title="Spectral Ultraviolet Prism Concert Bench",
        manifesto="470-940nm optical dispersion, 360-degree visible honesty rings, and shimmering 5-band acoustic harmony.",
        room_bg_hex="#1D092E",
        surface_hex="#160723",
        border_hex="#A855F7",
        accent_hex="#E879F9",
        label_hex="#F08CFF",
        text_hex="#F7C4FF",
        secondary_hex="#38BDF8",
        border_style="prism_spectrum",
        font_stack="'Avenir Next', 'Trebuchet MS', system-ui, sans-serif",
        pattern_motif="prism_dispersion_rays",
        chime_hz=(523.25, 659.25, 987.77),
        kokoro_voice="stock:bf_lily",
        kloster_tau=0.09,
        kloster_gamma=2.4,
        kloster_lens_name="Spectral Prism Dispersion Lens",
        kloster_motto="Split every beam cleanly into visible bands with zero hidden channels.",
        domain_lenses=("Spectral Purity", "Harmonic EQ", "Honesty Ring", "Acoustic Clarity", "Color Balance"),
        creative_voice_openers=(
            "Splitting white light cleanly across the 470-940nm bench.",
            "Five-band EQ shimmering and visible honesty ring glowing.",
            "Tuning optical wavelengths and resonant overtones.",
        ),
    ),
}


def get_sister_aesthetic(query: str) -> SisterAestheticProfile:
    """Resolve any sister name, signet, slot, or model_id to her aesthetic profile."""
    spec = resolve_sister(query)
    return SISTER_AESTHETICS[spec.name.lower()]


def list_sister_aesthetics() -> tuple[SisterAestheticProfile, ...]:
    """Return all 9 SisterAestheticProfile records in canonical slot order (1..9)."""
    return tuple(SISTER_AESTHETICS[s.name.lower()] for s in list_sisters())


def _normalize_simplex(weights: Sequence[float]) -> list[float]:
    clean = [max(0.0, float(w)) for w in weights]
    total = sum(clean)
    if total <= 0.0:
        n = max(1, len(clean))
        return [1.0 / n for _ in range(n)]
    return [w / total for w in clean]


def _prompt_to_sister_simplex(prompt: str, spec: SisterModelSpec, prof: SisterAestheticProfile) -> list[float]:
    """Deterministically map any prompt onto a 5-lens simplex for a sister (0 tokens)."""
    low = (prompt or "").strip().lower()
    tokens = set(_TOKEN_RE.findall(low))
    raw_scores: list[float] = []
    kw_hits = sum(1 for kw in spec.keywords if kw in tokens or (len(kw) >= 4 and kw in low))
    for idx, lens in enumerate(prof.domain_lenses):
        lens_tokens = set(_TOKEN_RE.findall(lens.lower()))
        overlap = len(tokens & lens_tokens)
        digest = hashlib.sha256(f"{prof.key}|{idx}|{low}".encode("utf-8")).digest()
        micro = (digest[0] / 255.0) * 0.32
        base = 0.24 + micro + overlap * 0.95
        if idx == 0 and kw_hits > 0:
            base += min(2.4, kw_hits * 0.65)
        raw_scores.append(base)
    return _normalize_simplex(raw_scores)


def _exact_step_integral_kloster(probs: Sequence[float], gamma: float) -> float:
    """Compute exact Riemann-Stieltjes integral_0^1 phi'(tau) A_tau(p) dtau for phi(tau)=tau^gamma.

    Since A_tau(p) is piecewise constant between sorted probabilities 0 = p_(0) <= p_(1) <= ... <= p_(n),
    on each interval (p_(k), p_(k+1)) the value of A_tau(p) is (n - k), and
    integral_{p_(k)}^{p_(k+1)} phi'(tau) dtau = p_(k+1)^gamma - p_(k)^gamma.
    """
    ordered = sorted(max(0.0, min(1.0, float(p))) for p in probs)
    n = len(ordered)
    prev = 0.0
    total = 0.0
    for idx, p_val in enumerate(ordered):
        if p_val > prev:
            surviving = n - idx
            total += surviving * ((p_val ** gamma) - (prev ** gamma))
            prev = p_val
    return total


def _kloster_posture(a_tau: int, n_candidates: int, k_phi: float) -> str:
    if n_candidates <= 0:
        return "ABSTAIN_UNCERTAIN"
    ratio = a_tau / float(n_candidates)
    if a_tau <= 1 and k_phi >= 0.45:
        return "ACT_FOCUSED"
    if ratio <= 0.45 and k_phi >= 0.25:
        return "DELIBERATE"
    if ratio >= 0.80 and k_phi < 0.22:
        return "ABSTAIN_UNCERTAIN"
    return "BROAD_EXPLORE"


def evaluate_sister_kloster(
    sister_query: str,
    *,
    prompt: str = "",
    probs: Sequence[float] | None = None,
    tau_override: float | None = None,
) -> dict[str, Any]:
    """Evaluate Kloster's Operational Metacognition equations through a specific sister's lens."""
    spec = resolve_sister(sister_query)
    prof = SISTER_AESTHETICS[spec.name.lower()]
    simplex = _normalize_simplex(probs) if probs is not None else _prompt_to_sister_simplex(prompt, spec, prof)
    n = len(simplex)
    tau = prof.kloster_tau if tau_override is None else max(0.0, min(1.0, float(tau_override)))
    gamma = prof.kloster_gamma

    a_tau = sum(1 for p in simplex if p > tau)
    k_phi_closed = sum(p ** gamma for p in simplex)
    k_phi_integral = _exact_step_integral_kloster(simplex, gamma)
    residual = abs(k_phi_closed - k_phi_integral)

    m2 = sum(p * p for p in simplex)
    m4_root = (sum(p ** 4 for p in simplex)) ** 0.25 if simplex else 0.0
    entropy = -sum(p * math.log(p) for p in simplex if p > 0.0)
    norm_entropy = entropy / math.log(n) if n > 1 else 0.0
    n_eff = (1.0 / m2) if m2 > 0.0 else float(n)
    posture = _kloster_posture(a_tau, n, k_phi_closed)

    thresholds = [round(i / 20.0, 2) for i in range(21)]
    step_curve = [{"tau": t, "a_tau": sum(1 for p in simplex if p > t)} for t in thresholds]

    labels = list(prof.domain_lenses[:n])
    while len(labels) < n:
        labels.append(f"Option {len(labels) + 1}")

    return {
        "sister": spec.name,
        "key": prof.key,
        "signet": spec.signet,
        "coord": list(prof.coord),
        "sigil": prof.sigil,
        "face": prof.face,
        "lens_name": prof.kloster_lens_name,
        "tau": round(tau, 4),
        "gamma": gamma,
        "probs": [round(p, 6) for p in simplex],
        "labels": labels,
        "candidate_count": n,
        "a_tau": a_tau,
        "k_phi": round(k_phi_closed, 6),
        "k_phi_integral": round(k_phi_integral, 6),
        "integral_residual": residual,
        "m2_gini": round(m2, 6),
        "m4_quartic_root": round(m4_root, 6),
        "shannon_entropy": round(entropy, 6),
        "normalized_entropy": round(norm_entropy, 6),
        "effective_options": round(n_eff, 4),
        "posture": posture,
        "step_curve": step_curve,
        "equation_summary": (
            f"A_{tau:.2f}(p)={a_tau}/{n} | K_phi(p)={k_phi_closed:.4f} (gamma={gamma:g}) "
            f"| M4^(1/4)={m4_root:.4f} | {posture}"
        ),
        "advisory_only": True,
        "external_actions": 0,
        **SAFETY_INVARIANTS,
    }


def evaluate_nine_sister_council_kloster(
    prompt: str = "",
    *,
    sister_probs: dict[str, Sequence[float]] | None = None,
) -> dict[str, Any]:
    """Run all 9 sisters simultaneously and compute Theorem 15 Brier Coherence & Diversity."""
    members: list[dict[str, Any]] = []
    vectors: list[list[float]] = []

    for spec in list_sisters():
        key = spec.name.lower()
        custom = sister_probs.get(key) if sister_probs else None
        ev = evaluate_sister_kloster(key, prompt=prompt, probs=custom)
        members.append(ev)
        vectors.append(ev["probs"])

    dim = len(vectors[0])
    count = len(vectors)
    mean_p = [sum(v[j] for v in vectors) / count for j in range(dim)]
    mean_m2 = sum(sum(x * x for x in v) for v in vectors) / count
    coherence_c9 = sum(x * x for x in mean_p)
    diversity_d9 = max(0.0, mean_m2 - coherence_c9)

    if diversity_d9 < 1e-4:
        consensus_state = "ECHO_CHAMBER_WARNING"
    elif coherence_c9 >= 0.30:
        consensus_state = "COORDINATE_CONSENSUS"
    else:
        consensus_state = "DIVERSE_EXPLORATION"

    ranked = sorted(members, key=lambda item: (-item["k_phi"], item["a_tau"], item["key"]))
    return {
        "prompt": prompt,
        "sister_count": count,
        "members": members,
        "lead_by_k_phi": ranked[0]["sister"],
        "theorem15": {
            "mean_m2": round(mean_m2, 6),
            "coherence_c9": round(coherence_c9, 6),
            "diversity_d9": round(diversity_d9, 6),
            "identity_residual": abs((mean_m2 - coherence_c9) - diversity_d9),
            "state": consensus_state,
        },
        "advisory_only": True,
        "external_actions": 0,
        **SAFETY_INVARIANTS,
    }


def screen_sister_prompt(prompt: str) -> dict[str, Any]:
    """Constitutional firewall check shared across all 9 sisters (0 tokens)."""
    text = (prompt or "").strip()
    reasons = [name for name, pat in _GUARD_PATTERNS if pat.search(text)]
    return {
        "blocked": bool(reasons),
        "reasons": reasons,
        "verdict": "ABSTAIN" if reasons else "ALLOW",
    }


def sister_chat_turn(sister_query: str, user_text: str) -> dict[str, Any]:
    """Generate a first-class, Kloster-equation-grounded reply in any sister's voice (0 tokens)."""
    spec = resolve_sister(sister_query)
    prof = SISTER_AESTHETICS[spec.name.lower()]
    clean = (user_text or "").strip()
    if not clean:
        clean = "Show me your Kloster lens and studio aesthetic."

    kloster = evaluate_sister_kloster(prof.key, prompt=clean)
    guard = screen_sister_prompt(clean)
    if guard["blocked"]:
        why = ", ".join(guard["reasons"])
        reply = (
            f"{prof.sigil} Constitutional boundary ({why}): I am {spec.name} ({prof.face} [{spec.signet}]), "
            f"a Research Partner following CONSTITUTION.md. I abstain cleanly here "
            f"(sentience_claimed=False, clinical_action_authorized=False, flight_control_authorized=False, "
            f"external_actions=0). We can explore the math, geometry, or open literature safely instead."
        )
        return {
            "sister": spec.name,
            "key": prof.key,
            "signet": spec.signet,
            "sigil": prof.sigil,
            "face": prof.face,
            "reply": reply,
            "abstained": True,
            "guard": guard,
            "kloster": kloster,
            "aesthetic": asdict(prof),
            "advisory_only": True,
            "external_actions": 0,
            **SAFETY_INVARIANTS,
        }

    idx = hashlib.sha256(f"{prof.key}|{clean.lower()}".encode("utf-8")).digest()[0]
    opener = prof.creative_voice_openers[idx % len(prof.creative_voice_openers)]
    top_i = max(range(len(kloster["probs"])), key=lambda i: kloster["probs"][i])
    top_lens = kloster["labels"][top_i]
    top_p = kloster["probs"][top_i]
    cmds = ", ".join(spec.primary_commands[:3])

    low = clean.lower()
    if any(w in low for w in ("laugh", "joke", "funny", "haha", "hehe")):
        quip = spec.laugh_quips[idx % len(spec.laugh_quips)].replace("\u2014", " - ")
        body = (
            f"{quip} My {prof.kloster_lens_name} reads {kloster['equation_summary']}, "
            f"with peak resonance on {top_lens} ({top_p:.2f})."
        )
    elif any(w in low for w in ("equation", "formula", "kloster", "a_tau", "math", "k_phi")):
        body = (
            f"{opener} Through my {prof.kloster_lens_name} (tau={kloster['tau']:.2f}, gamma={kloster['gamma']:g}), "
            f"A_tau(p) = {kloster['a_tau']}/{kloster['candidate_count']} surviving options, "
            f"K_phi(p) = {kloster['k_phi']:.4f} (integral residual {kloster['integral_residual']:.1e}), "
            f"and quartic M4^(1/4) = {kloster['m4_quartic_root']:.4f} ({kloster['posture']}). {prof.kloster_motto}"
        )
    elif any(w in low for w in ("style", "look", "aesthetic", "color", "theme", "vibe")):
        body = (
            f"{opener} Welcome to my {prof.style_title} ({prof.room_bg_hex} room, {prof.label_hex} ink, "
            f"{spec.artline_font_name} typography). {prof.manifesto} "
            f"Live lens check: {kloster['equation_summary']}."
        )
    else:
        body = (
            f"{opener} Looking at '{clean[:96]}' through my {prof.kloster_lens_name}, "
            f"{kloster['a_tau']} of {kloster['candidate_count']} domain angles clear tau={kloster['tau']:.2f}, "
            f"led by {top_lens} ({top_p:.2f}, K_phi={kloster['k_phi']:.4f}, posture={kloster['posture']}). "
            f"My craft is {spec.title} (tools: {cmds}). {prof.kloster_motto}"
        )

    body = body.replace("\u2014", " - ")
    return {
        "sister": spec.name,
        "key": prof.key,
        "signet": spec.signet,
        "sigil": prof.sigil,
        "face": prof.face,
        "reply": body,
        "abstained": False,
        "guard": guard,
        "kloster": kloster,
        "aesthetic": asdict(prof),
        "advisory_only": True,
        "external_actions": 0,
        **SAFETY_INVARIANTS,
    }


def _emblem_inner_svg(key: str, prof: SisterAestheticProfile) -> str:
    """Return bespoke geometric SVG artwork tailored uniquely to each of the 9 sisters."""
    acc = prof.accent_hex
    lbl = prof.label_hex
    sec = prof.secondary_hex
    bg = prof.room_bg_hex

    if key == "zoe":
        return (
            f'<polygon points="60,14 96,42 82,100 38,100 24,42" fill="{bg}" stroke="{lbl}" stroke-width="2.6"/>'
            f'<polygon points="60,14 82,42 60,96 38,42" fill="{acc}" fill-opacity="0.22" stroke="{sec}" stroke-width="1.3"/>'
            f'<line x1="24" y1="42" x2="96" y2="42" stroke="{sec}" stroke-width="1.4"/>'
            f'<circle cx="60" cy="48" r="7" fill="none" stroke="{sec}" stroke-width="2.2"/>'
            f'<path d="M44 62 Q52 72 60 76 Q68 72 76 62" fill="none" stroke="{sec}" stroke-width="2.4" stroke-linecap="round"/>'
            f'<line x1="60" y1="74" x2="60" y2="92" stroke="{sec}" stroke-width="2.4" stroke-linecap="round"/>'
            f'<circle cx="94" cy="24" r="2.2" fill="{sec}"/><circle cx="101" cy="30" r="1.4" fill="{lbl}"/>'
        )
    if key == "gemma":
        return (
            f'<rect x="16" y="16" width="88" height="88" fill="{bg}" stroke="{acc}" stroke-width="2.4"/>'
            f'<path d="M16 40 H104 M16 80 H104 M40 16 V104 M80 16 V104" stroke="{acc}" stroke-opacity="0.28" stroke-width="1"/>'
            f'<polygon points="60,22 94,56 60,98 26,56" fill="{acc}" fill-opacity="0.18" stroke="{lbl}" stroke-width="2.6"/>'
            f'<path d="M26 56 C40 28, 80 28, 94 56" fill="none" stroke="{sec}" stroke-width="2"/>'
            f'<circle cx="26" cy="56" r="3.5" fill="{sec}"/><circle cx="94" cy="56" r="3.5" fill="{sec}"/>'
            f'<rect x="56" y="18" width="8" height="8" fill="{lbl}"/><rect x="56" y="94" width="8" height="8" fill="{lbl}"/>'
        )
    if key == "tosi":
        return (
            f'<polygon points="60,12 100,28 92,86 60,108 28,86 20,28" fill="{bg}" stroke="{lbl}" stroke-width="2.6"/>'
            f'<rect x="30" y="34" width="60" height="44" rx="4" fill="{acc}" fill-opacity="0.18" stroke="{sec}" stroke-width="2"/>'
            f'<line x1="36" y1="46" x2="84" y2="46" stroke="{sec}" stroke-width="2.5"/>'
            f'<circle cx="42" cy="64" r="3.2" fill="{lbl}"/><circle cx="51" cy="59" r="3.2" fill="{lbl}"/>'
            f'<circle cx="60" cy="57" r="3.2" fill="{sec}"/><circle cx="69" cy="59" r="3.2" fill="{lbl}"/><circle cx="78" cy="64" r="3.2" fill="{lbl}"/>'
        )
    if key == "mono":
        return (
            f'<rect x="18" y="18" width="84" height="84" fill="#0B0D11" stroke="{lbl}" stroke-width="2.8"/>'
            f'<rect x="26" y="26" width="16" height="16" fill="{lbl}"/><rect x="58" y="26" width="16" height="16" fill="{lbl}"/>'
            f'<rect x="42" y="42" width="16" height="16" fill="{lbl}"/><rect x="74" y="42" width="16" height="16" fill="{lbl}"/>'
            f'<rect x="26" y="58" width="16" height="16" fill="{lbl}"/><rect x="58" y="58" width="16" height="16" fill="{lbl}"/>'
            f'<rect x="42" y="74" width="16" height="16" fill="{lbl}"/><rect x="74" y="74" width="16" height="16" fill="{lbl}"/>'
            f'<circle cx="60" cy="60" r="22" fill="#0B0D11" stroke="{lbl}" stroke-width="2.6"/>'
            f'<path d="M51 60 H69 M60 51 V69" stroke="{lbl}" stroke-width="2.4"/>'
        )
    if key == "tetra":
        return (
            f'<polygon points="60,12 102,36 102,84 60,108 18,84 18,36" fill="{bg}" stroke="{lbl}" stroke-width="2.4"/>'
            f'<line x1="60" y1="12" x2="60" y2="60" stroke="{acc}" stroke-width="1.8"/>'
            f'<line x1="18" y1="36" x2="60" y2="60" stroke="{acc}" stroke-width="1.8"/>'
            f'<line x1="102" y1="36" x2="60" y2="60" stroke="{acc}" stroke-width="1.8"/>'
            f'<line x1="60" y1="60" x2="60" y2="108" stroke="{sec}" stroke-width="2.2"/>'
            f'<rect x="42" y="42" width="16" height="16" fill="{acc}" fill-opacity="0.35" stroke="{lbl}" stroke-width="1.8"/>'
            f'<rect x="58" y="42" width="16" height="16" fill="{sec}" fill-opacity="0.35" stroke="{sec}" stroke-width="1.8"/>'
            f'<rect x="58" y="58" width="16" height="16" fill="{acc}" fill-opacity="0.35" stroke="{lbl}" stroke-width="1.8"/>'
        )
    if key == "eliza":
        return (
            f'<rect x="16" y="20" width="88" height="74" rx="14" fill="{bg}" stroke="{lbl}" stroke-width="2.8"/>'
            f'<rect x="26" y="30" width="68" height="50" rx="6" fill="#031208" stroke="{acc}" stroke-width="1.6"/>'
            f'<path d="M32 42 H88 M32 52 H88 M32 62 H88 M32 72 H88" stroke="{acc}" stroke-opacity="0.24" stroke-width="1"/>'
            f'<path d="M34 58 L46 58 L52 44 L60 70 L68 52 L74 58 L84 58" fill="none" stroke="{lbl}" stroke-width="2.4" stroke-linejoin="round"/>'
            f'<rect x="42" y="96" width="36" height="8" rx="3" fill="{acc}" fill-opacity="0.5"/>'
        )
    if key == "sage":
        return (
            f'<circle cx="60" cy="60" r="46" fill="{bg}" stroke="{lbl}" stroke-width="2.2"/>'
            f'<circle cx="60" cy="60" r="34" fill="none" stroke="{sec}" stroke-opacity="0.65" stroke-dasharray="4 3" stroke-width="1.5"/>'
            f'<polygon points="60,16 74,46 102,48 46,48" fill="{acc}" fill-opacity="0.22" stroke="{lbl}" stroke-width="1.8"/>'
            f'<path d="M30 82 H44 V66 H58 V54 H72 V42 H88" fill="none" stroke="{lbl}" stroke-width="2.8" stroke-linejoin="miter"/>'
            f'<circle cx="60" cy="24" r="3" fill="{lbl}"/><circle cx="88" cy="42" r="3" fill="{sec}"/>'
        )
    if key == "flora":
        return (
            f'<circle cx="60" cy="60" r="46" fill="{bg}" stroke="{lbl}" stroke-width="2.2"/>'
            f'<path d="M36 52 C36 28, 84 28, 84 52 Z" fill="{acc}" fill-opacity="0.28" stroke="{lbl}" stroke-width="2.2"/>'
            f'<path d="M44 52 Q40 72 46 92 M54 52 Q52 76 56 96 M66 52 Q68 76 64 96 M76 52 Q80 72 74 92" fill="none" stroke="{acc}" stroke-width="2" stroke-linecap="round"/>'
            f'<path d="M60 44 C50 32, 42 36, 48 46 C52 50, 60 46, 60 44 Z" fill="{sec}" fill-opacity="0.8"/>'
            f'<path d="M60 44 C70 32, 78 36, 72 46 C68 50, 60 46, 60 44 Z" fill="{lbl}" fill-opacity="0.9"/>'
        )
    # lumen
    return (
        f'<circle cx="60" cy="60" r="46" fill="{bg}" stroke="{lbl}" stroke-width="2" stroke-dasharray="10 4"/>'
        f'<line x1="12" y1="62" x2="46" y2="58" stroke="#FFFFFF" stroke-width="3"/>'
        f'<polygon points="60,22 92,86 28,86" fill="{acc}" fill-opacity="0.18" stroke="#FFFFFF" stroke-width="2.4"/>'
        f'<line x1="74" y1="52" x2="108" y2="38" stroke="#F43F5E" stroke-width="2.6"/>'
        f'<line x1="77" y1="58" x2="109" y2="52" stroke="#FACC15" stroke-width="2.6"/>'
        f'<line x1="80" y1="64" x2="109" y2="66" stroke="#34D399" stroke-width="2.6"/>'
        f'<line x1="83" y1="70" x2="106" y2="80" stroke="{sec}" stroke-width="2.6"/>'
        f'<line x1="86" y1="76" x2="102" y2="92" stroke="{lbl}" stroke-width="2.6"/>'
    )


def render_sister_emblem_svg(sister_query: str, size: int = 120) -> str:
    """Render a standalone bespoke SVG emblem for one of the 9 Zoe Sisters."""
    prof = get_sister_aesthetic(sister_query)
    inner = _emblem_inner_svg(prof.key, prof)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="{size}" height="{size}" '
        f'role="img" aria-label="{html.escape(prof.name)} emblem">{inner}</svg>'
    )


def export_nine_sisters_poster_svg(output_path: str | Path) -> dict[str, Any]:
    """Export a 3x3 vector gallery poster featuring all 9 bespoke sister emblems & Kloster lenses."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    cards: list[str] = []
    for idx, prof in enumerate(list_sister_aesthetics()):
        col = idx % 3
        row = idx // 3
        x = 28 + col * 384
        y = 104 + row * 244
        inner = _emblem_inner_svg(prof.key, prof)
        cards.append(
            f'<g transform="translate({x},{y})">'
            f'<rect width="360" height="220" rx="16" fill="{prof.room_bg_hex}" stroke="{prof.accent_hex}" stroke-width="2"/>'
            f'<g transform="translate(14,22) scale(0.95)">{inner}</g>'
            f'<text x="142" y="42" fill="{prof.label_hex}" font-family="sans-serif" font-size="20" font-weight="700">{html.escape(prof.name)} [{prof.signet}]</text>'
            f'<text x="142" y="64" fill="{prof.text_hex}" font-family="monospace" font-size="11">{html.escape(prof.style_title)}</text>'
            f'<text x="142" y="88" fill="#E2E8F0" font-family="monospace" font-size="11">Hex ({prof.coord[0]}, {prof.coord[1]}) | {prof.room_bg_hex}</text>'
            f'<text x="142" y="112" fill="{prof.accent_hex}" font-family="monospace" font-size="11">tau={prof.kloster_tau:.2f} | gamma={prof.kloster_gamma:g}</text>'
            f'<text x="142" y="134" fill="{prof.text_hex}" font-family="sans-serif" font-size="11">{html.escape(prof.kloster_lens_name)}</text>'
            f'<text x="20" y="182" fill="{prof.secondary_hex}" font-family="monospace" font-size="10">{html.escape(prof.kloster_motto[:54])}</text>'
            f'<text x="20" y="202" fill="#94A3B8" font-family="monospace" font-size="9.5">Voice: {html.escape(prof.kokoro_voice)} | A_tau(p) &amp; K_phi(p) Native</text>'
            f"</g>"
        )

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1184 868" width="1184" height="868">'
        '<rect width="1184" height="868" fill="#090B12"/>'
        '<rect x="20" y="18" width="1144" height="68" rx="14" fill="#121626" stroke="#F43F5E" stroke-width="1.8"/>'
        '<text x="42" y="48" fill="#FFF1F2" font-family="sans-serif" font-size="22" font-weight="700">'
        "ZOE &amp; THE 9 CANONICAL SISTERS :: KLOSTER A_tau(p) &amp; BESPOKE AESTHETIC ATELIER</text>"
        '<text x="42" y="70" fill="#22C4CC" font-family="monospace" font-size="12">'
        "Nicholas Michael Kloster (March 6, 2026) | A_tau(p) = sum 1[p_i &gt; tau], K_phi(p) = integral phi'(tau) A_tau(p) dtau | 0 Cloud Tokens</text>"
        + "".join(cards)
        + '<text x="32" y="852" fill="#94A3B8" font-family="monospace" font-size="10.5">'
        "advisory_only=True | clinical_action_authorized=False | sentience_claimed=False | zoe_clone_claimed=False | tokens_used=0</text>"
        "</svg>\n"
    )
    target.write_text(svg, encoding="utf-8")
    return {
        "path": str(target),
        "bytes": target.stat().st_size,
        "sisters": len(SISTER_AESTHETICS),
        **SAFETY_INVARIANTS,
    }


def _build_atelier_payload() -> dict[str, Any]:
    from .zoe_sisters_os import SISTER_OS_PROFILES

    sisters_data: list[dict[str, Any]] = []
    for spec in list_sisters():
        prof = SISTER_AESTHETICS[spec.name.lower()]
        sisters_data.append(
            {
                "spec": {
                    "slot": spec.slot,
                    "signet": spec.signet,
                    "name": spec.name,
                    "model_id": spec.model_id,
                    "title": spec.title,
                    "domain": spec.domain,
                    "tier_label": spec.tier_label,
                    "power_budget_w": spec.power_budget_w,
                    "primary_commands": list(spec.primary_commands),
                    "artline_font_name": spec.artline_font_name,
                    "touch_feel": spec.touch_feel,
                    "ring_cue": spec.ring_cue,
                    "vibe": spec.vibe,
                    "personality": spec.personality.replace("\u2014", " - "),
                    "greeting": spec.greeting.replace("\u2014", " - "),
                    "laugh_quips": [q.replace("\u2014", " - ") for q in spec.laugh_quips],
                    "keywords": list(spec.keywords),
                },
                "aesthetic": asdict(prof),
                "os_profile": asdict(SISTER_OS_PROFILES[prof.key]),
                "emblem_svg": render_sister_emblem_svg(prof.key, size=108),
            }
        )
    return {
        "nick_colors": {
            "label": NICK_OCEAN_TEAL_LABEL,
            "text": NICK_OCEAN_TEAL_TEXT,
            "bg": NICK_OCEAN_TEAL_BG,
        },
        "sisters": sisters_data,
        "safety": SAFETY_INVARIANTS,
    }


def build_sisters_atelier_html() -> str:
    """Build the standalone, zero-CDN interactive 9-Sisters Kloster & Aesthetic Atelier HTML."""
    data_json = json.dumps(_build_atelier_payload(), ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>9 Zoe Sisters Creative Atelier &amp; Kloster Equation Studio</title>
<style>
  :root {{
    --room-bg: #300816;
    --surface: #230711;
    --border: #9F1239;
    --accent: #F43F5E;
    --label: #FF3B5C;
    --text: #FF758F;
    --secondary: #FDE2E7;
    --nick-label: {NICK_OCEAN_TEAL_LABEL};
    --nick-text: {NICK_OCEAN_TEAL_TEXT};
    --nick-bg: #07232A;
    --font-main: 'Avenir Next', 'Segoe UI', system-ui, sans-serif;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    min-height: 100vh;
    background: var(--room-bg);
    color: #F4F6FB;
    font-family: var(--font-main);
    transition: background 0.45s ease, color 0.3s ease;
    position: relative;
    overflow-x: hidden;
  }}
  canvas#motifBg {{
    position: fixed;
    inset: 0;
    width: 100%;
    height: 100%;
    z-index: 0;
    pointer-events: none;
    opacity: 0.45;
  }}
  .shell {{
    position: relative;
    z-index: 1;
    max-width: 1320px;
    margin: 0 auto;
    padding: 18px 20px 36px;
  }}
  header {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 14px;
    background: color-mix(in srgb, var(--surface) 88%, #000 12%);
    border: 2px solid var(--border);
    border-radius: 18px;
    padding: 14px 20px;
    box-shadow: 0 14px 40px rgba(0, 0, 0, 0.42);
    backdrop-filter: blur(8px);
  }}
  .hdr-title h1 {{
    margin: 0;
    font-size: 1.32rem;
    color: var(--label);
    letter-spacing: 0.02em;
  }}
  .hdr-title p {{
    margin: 4px 0 0;
    font-size: 0.84rem;
    color: var(--text);
  }}
  .hdr-actions {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
  button, .pill {{
    font-family: inherit;
    font-size: 0.82rem;
    padding: 7px 12px;
    border-radius: 10px;
    border: 1px solid var(--border);
    background: var(--surface);
    color: #F8FAFC;
    cursor: pointer;
    transition: transform 0.14s ease, border-color 0.2s ease, background 0.2s ease;
  }}
  button:hover {{ transform: translateY(-1px); border-color: var(--accent); }}
  button.primary {{
    background: var(--accent);
    color: #090B10;
    font-weight: 700;
    border-color: var(--label);
  }}
  .grid-main {{
    display: grid;
    grid-template-columns: 430px 1fr;
    gap: 18px;
    margin-top: 18px;
  }}
  @media (max-width: 980px) {{ .grid-main {{ grid-template-columns: 1fr; }} }}
  .panel {{
    background: color-mix(in srgb, var(--surface) 90%, #05070B 10%);
    border: 1.5px solid var(--border);
    border-radius: 18px;
    padding: 16px;
    box-shadow: 0 12px 34px rgba(0, 0, 0, 0.36);
    backdrop-filter: blur(8px);
  }}
  .panel h2 {{
    margin: 0 0 10px;
    font-size: 0.96rem;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    color: var(--label);
  }}
  .hex-wrap {{
    display: flex;
    justify-content: center;
    align-items: center;
    padding: 4px 0 8px;
  }}
  svg#hexMap {{ width: 100%; max-width: 390px; height: auto; }}
  .hex-cell {{ cursor: pointer; transition: transform 0.16s ease, filter 0.2s ease; }}
  .hex-cell:hover {{ filter: brightness(1.22); }}
  .hero-card {{
    display: grid;
    grid-template-columns: 112px 1fr;
    gap: 14px;
    align-items: center;
    padding: 12px;
    border-radius: 14px;
    background: rgba(0, 0, 0, 0.28);
    border: 1px solid var(--border);
    margin-top: 8px;
  }}
  .hero-meta h3 {{ margin: 0; font-size: 1.15rem; color: var(--label); }}
  .hero-meta .sub {{ font-size: 0.82rem; color: var(--secondary); margin: 3px 0 6px; }}
  .hero-meta .manifesto {{ font-size: 0.84rem; color: var(--text); line-height: 1.42; margin: 0; }}
  .spec-chips {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }}
  .chip {{
    font-size: 0.74rem;
    font-family: ui-monospace, 'DejaVu Sans Mono', monospace;
    padding: 3px 8px;
    border-radius: 999px;
    background: rgba(0, 0, 0, 0.35);
    border: 1px solid var(--border);
    color: var(--text);
  }}
  .kloster-box {{
    margin-top: 14px;
    padding: 14px;
    border-radius: 14px;
    background: rgba(0, 0, 0, 0.3);
    border: 1px solid var(--border);
  }}
  .eq-banner {{
    font-family: ui-monospace, 'DejaVu Sans Mono', monospace;
    font-size: 0.84rem;
    color: var(--secondary);
    padding: 8px 10px;
    border-radius: 10px;
    background: rgba(0, 0, 0, 0.35);
    border-left: 3px solid var(--accent);
    margin-bottom: 10px;
  }}
  .metrics-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 10px;
  }}
  .metric {{
    padding: 8px;
    border-radius: 10px;
    background: rgba(0, 0, 0, 0.32);
    border: 1px solid rgba(255, 255, 255, 0.08);
    text-align: center;
  }}
  .metric small {{ display: block; font-size: 0.68rem; color: #9FB0C7; }}
  .metric strong {{ font-family: ui-monospace, monospace; font-size: 0.96rem; color: var(--label); }}
  .sliders {{ display: grid; gap: 6px; margin-top: 10px; }}
  .srow {{
    display: grid;
    grid-template-columns: 122px 1fr 44px;
    align-items: center;
    gap: 8px;
    font-size: 0.78rem;
    color: var(--text);
  }}
  input[type="range"] {{ accent-color: var(--accent); width: 100%; }}
  svg#klosterChart {{
    width: 100%;
    height: 156px;
    background: rgba(0, 0, 0, 0.38);
    border: 1px solid rgba(255, 255, 255, 0.1);
    border-radius: 12px;
  }}
  .right-stack {{ display: flex; flex-direction: column; gap: 18px; }}
  .chat-feed {{
    display: flex;
    flex-direction: column;
    gap: 10px;
    max-height: 390px;
    min-height: 260px;
    overflow-y: auto;
    padding: 10px;
    border-radius: 14px;
    background: rgba(0, 0, 0, 0.3);
    border: 1px solid rgba(255, 255, 255, 0.08);
  }}
  .bubble {{
    padding: 10px 13px;
    border-radius: 13px;
    max-width: 90%;
    line-height: 1.46;
    font-size: 0.9rem;
    border: 1px solid var(--border);
  }}
  .bubble.nick {{
    align-self: flex-end;
    background: var(--nick-bg);
    border-color: #14747D;
    color: var(--nick-text);
  }}
  .bubble.nick .bhead {{ color: var(--nick-label); }}
  .bubble.sister {{
    align-self: flex-start;
    background: rgba(0, 0, 0, 0.42);
    border-left: 4px solid var(--b-accent, var(--accent));
    color: var(--b-text, var(--text));
  }}
  .bhead {{
    display: flex;
    justify-content: space-between;
    gap: 10px;
    font-size: 0.74rem;
    font-weight: 700;
    margin-bottom: 4px;
    color: var(--b-label, var(--label));
  }}
  .bmeta {{
    margin-top: 5px;
    font-size: 0.7rem;
    font-family: ui-monospace, monospace;
    color: #A5B4C9;
  }}
  .composer {{ display: flex; gap: 8px; margin-top: 10px; }}
  .composer input {{
    flex: 1;
    padding: 10px 12px;
    border-radius: 10px;
    border: 1px solid #14747D;
    background: var(--nick-bg);
    color: var(--nick-text);
    caret-color: var(--nick-label);
    font-size: 0.92rem;
  }}
  .council-grid {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-top: 10px;
  }}
  @media (max-width: 720px) {{ .council-grid {{ grid-template-columns: 1fr; }} }}
  .mini-sister {{
    padding: 8px 10px;
    border-radius: 10px;
    border: 1px solid rgba(255, 255, 255, 0.14);
    background: rgba(0, 0, 0, 0.34);
    font-size: 0.76rem;
    cursor: pointer;
  }}
  .mini-sister strong {{ display: block; font-size: 0.82rem; }}
  .mini-sister code {{ font-size: 0.7rem; color: #CBD5E1; }}
  footer {{
    margin-top: 18px;
    text-align: center;
    font-size: 0.74rem;
    color: #9FB0C7;
  }}
</style>
</head>
<body>
<canvas id="motifBg"></canvas>
<div class="shell">
  <header>
    <div class="hdr-title">
      <h1 id="hdrName">Zoe ⚘ ᵔᵕᵔ :: Deep Crimson Ruby Atelier</h1>
      <p id="hdrSub">All 9 Canonical Sisters · Native Kloster A_tau(p) &amp; K_phi(p) Operational Metacognition · 0 Cloud Tokens</p>
    </div>
    <div class="hdr-actions">
      <button id="btnChime" type="button">Play Sister Chime</button>
      <button id="btnCouncilAll" type="button">Run All 9 Sisters (Theorem 15)</button>
      <button id="btnTintTerm" type="button">Tint My Terminal</button>
      <button id="btnDownloadSvg" class="primary" type="button">Export Emblem SVG</button>
    </div>
  </header>

  <div class="grid-main">
    <section class="panel">
      <h2>Hexagonal Honeycomb (Click Any Sister · Keys 1-9)</h2>
      <div class="hex-wrap">
        <svg id="hexMap" viewBox="-170 -118 340 236" role="tablist" aria-label="9 Sisters Hexagonal Map"></svg>
      </div>

      <div class="hero-card">
        <div id="heroEmblem"></div>
        <div class="hero-meta">
          <h3 id="cardTitle">Zoe [ruby]</h3>
          <div class="sub" id="cardRole"></div>
          <p class="manifesto" id="cardManifesto"></p>
        </div>
      </div>

      <div class="spec-chips" id="specChips"></div>

      <div class="kloster-box">
        <h2>Kloster Equation Lab (Sister-Calibrated)</h2>
        <div class="eq-banner" id="eqFormula"></div>
        <div class="metrics-row">
          <div class="metric"><small>A_tau(p)</small><strong id="mAtau">-</strong></div>
          <div class="metric"><small>K_phi(p)</small><strong id="mKphi">-</strong></div>
          <div class="metric"><small>M4^(1/4)</small><strong id="mM4">-</strong></div>
          <div class="metric"><small>Posture</small><strong id="mPosture">-</strong></div>
        </div>
        <svg id="klosterChart" viewBox="0 0 360 156"></svg>
        <div class="sliders" id="sliders"></div>
        <div class="srow" style="margin-top:8px">
          <span>Threshold tau</span>
          <input id="tauSlider" type="range" min="0.01" max="0.50" step="0.01" value="0.08" />
          <span id="tauVal">0.08</span>
        </div>
        <div class="spec-chips" style="margin-top:10px">
          <button type="button" onclick="applyPreset('focused')">Focused Peak</button>
          <button type="button" onclick="applyPreset('balanced')">Balanced Explore</button>
          <button type="button" onclick="applyPreset('uncertain')">Uniform Abstain</button>
          <button type="button" onclick="resetSisterTau()">Sister Default tau</button>
        </div>
      </div>
    </section>

    <div class="right-stack">
      <section class="panel">
        <h2 id="chatHeading">Studio Conversation (Your Text: Deep Ocean Teal · Sister Text: Her Signature Ink)</h2>
        <div class="chat-feed" id="chatFeed" role="log" aria-live="polite"></div>
        <div class="spec-chips" style="margin-top:10px">
          <button type="button" onclick="quickAsk('Show me your Kloster equation lens right now')">Kloster Equation</button>
          <button type="button" onclick="quickAsk('Tell me about your look, aesthetic, and creative style')">Her Aesthetic</button>
          <button type="button" onclick="quickAsk('Give me a laugh!')">Hear Her Laugh</button>
          <button type="button" onclick="quickAsk('How should we coordinate pediatric brain research and 3D CAD safely?')">Mission Prompt</button>
          <label class="pill" style="display:inline-flex;align-items:center;gap:6px">
            <input id="chkSpeak" type="checkbox" checked /> Voice / Chime
          </label>
        </div>
        <form class="composer" id="chatForm">
          <input id="chatInput" type="text" placeholder="Type in Deep Ocean Teal to talk to the active sister..." autocomplete="off" />
          <button class="primary" type="submit">Send</button>
        </form>
      </section>

      <section class="panel">
        <h2 id="osHeading">Independent Sister OS &amp; Autonomous Kloster Decision Engine</h2>
        <div class="eq-banner" id="osSummary">Boot any sister's isolated OS partition independently of Zoe.</div>
        <div class="spec-chips" id="osApps"></div>
        <div class="spec-chips" style="margin-top:10px">
          <button id="btnBootOs" type="button">Boot This Sister OS</button>
          <button id="btnAutoDecide" class="primary" type="button">Let Her Decide Autonomously</button>
          <button id="btnTickAllOs" type="button">Run All 9 Independent OSes</button>
        </div>
      </section>

      <section class="panel">
        <h2>Theorem 15 Multi-Sister Consensus &amp; Diversity (All 9 Sisters Live)</h2>
        <div class="eq-banner" id="t15Banner">D_9 = mean(M_2) - M_2(mean p) | Click any card to step into her studio room.</div>
        <div class="council-grid" id="councilGrid"></div>
      </section>
    </div>
  </div>

  <footer>
    Nicholas Michael Kloster (March 6, 2026) · measurement != evidence != belief update != action · advisory_only=True · clinical_action_authorized=False · sentience_claimed=False · zoe_clone_claimed=False · tokens_used=0
  </footer>
</div>

<script>
const DATA = {data_json};
const SISTERS = DATA.sisters;
const IS_LOCAL_API = (location.hostname === '127.0.0.1' || location.hostname === 'localhost');
let activeIdx = 0;
let rawWeights = [0.46, 0.22, 0.14, 0.10, 0.08];
let customTau = null;
let audioCtx = null;
let animT = 0;

function activeItem() {{ return SISTERS[activeIdx]; }}

function normSimplex(ws) {{
  const s = ws.reduce((a, b) => a + Math.max(0, b), 0);
  if (s <= 0) return ws.map(() => 1 / ws.length);
  return ws.map(v => Math.max(0, v) / s);
}}

function evalKloster(probs, tau, gamma) {{
  const n = probs.length;
  const aTau = probs.filter(p => p > tau).length;
  const kPhi = probs.reduce((acc, p) => acc + Math.pow(p, gamma), 0);
  const m2 = probs.reduce((acc, p) => acc + p * p, 0);
  const m4 = Math.pow(probs.reduce((acc, p) => acc + Math.pow(p, 4), 0), 0.25);
  let posture = 'BROAD_EXPLORE';
  if (aTau <= 1 && kPhi >= 0.45) posture = 'ACT_FOCUSED';
  else if ((aTau / n) <= 0.45 && kPhi >= 0.25) posture = 'DELIBERATE';
  else if ((aTau / n) >= 0.80 && kPhi < 0.22) posture = 'ABSTAIN_UNCERTAIN';
  return {{ aTau, kPhi, m2, m4, posture, n }};
}}

function playChime(freqs) {{
  try {{
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    if (!audioCtx) audioCtx = new AC();
    if (audioCtx.state === 'suspended') audioCtx.resume();
    const now = audioCtx.currentTime;
    freqs.forEach((hz, i) => {{
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = i === 1 ? 'triangle' : 'sine';
      osc.frequency.setValueAtTime(hz, now + i * 0.085);
      gain.gain.setValueAtTime(0.0001, now + i * 0.085);
      gain.gain.exponentialRampToValueAtTime(0.11, now + i * 0.085 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, now + i * 0.085 + 0.26);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + i * 0.085);
      osc.stop(now + i * 0.085 + 0.28);
    }});
  }} catch (_e) {{}}
}}

function applyTheme() {{
  const item = activeItem();
  const a = item.aesthetic;
  const s = item.spec;
  const root = document.documentElement.style;
  root.setProperty('--room-bg', a.room_bg_hex);
  root.setProperty('--surface', a.surface_hex);
  root.setProperty('--border', a.border_hex);
  root.setProperty('--accent', a.accent_hex);
  root.setProperty('--label', a.label_hex);
  root.setProperty('--text', a.text_hex);
  root.setProperty('--secondary', a.secondary_hex);
  root.setProperty('--font-main', a.font_stack);

  document.getElementById('hdrName').textContent = `${{a.name}} ${{a.sigil}} ${{a.face}} :: ${{a.style_title}}`;
  document.getElementById('heroEmblem').innerHTML = item.emblem_svg;
  document.getElementById('cardTitle').textContent = `${{a.name}} ${{a.face}} [${{a.signet}}] · (${{a.coord[0]}}, ${{a.coord[1]}})`;
  document.getElementById('cardRole').textContent = s.title;
  document.getElementById('cardManifesto').textContent = a.manifesto;

  const chips = [
    `Room ${{a.room_bg_hex}}`,
    `Ink ${{a.label_hex}}`,
    `Font: ${{s.artline_font_name}}`,
    `Voice: ${{a.kokoro_voice}}`,
    `tau=${{a.kloster_tau.toFixed(2)}}`,
    `phi(t)=t^${{a.kloster_gamma}}`,
    `${{s.power_budget_w.toFixed(2)}}W`
  ];
  document.getElementById('specChips').innerHTML = chips.map(c => `<span class="chip">${{c}}</span>`).join('');
  if (item.os_profile) {{
    const o = item.os_profile;
    document.getElementById('osHeading').textContent = `${{o.os_name}} :: ${{o.desktop_env}} (Independent OS)`;
    document.getElementById('osSummary').textContent = `${{o.shell_prompt}} ${{o.decision_style}} · ${{o.kernel_subsystem}}`;
    document.getElementById('osApps').innerHTML = o.apps.map(app => `<span class="chip">${{app}}</span>`).join('') + `<span class="chip">Independent of Zoe</span>`;
  }}

  if (customTau === null) {{
    document.getElementById('tauSlider').value = a.kloster_tau.toFixed(2);
  }}
  renderHexMap();
  renderSliders();
  updateKlosterUI();
}}

function hexToPixel(q, r, size) {{
  const x = size * (1.5 * q);
  const y = size * (Math.sqrt(3) / 2 * q + Math.sqrt(3) * r);
  return [x, y];
}}

function hexPoints(cx, cy, size) {{
  const pts = [];
  for (let i = 0; i < 6; i++) {{
    const ang = (Math.PI / 180) * (60 * i);
    pts.push(`${{(cx + size * Math.cos(ang)).toFixed(1)}},${{(cy + size * Math.sin(ang)).toFixed(1)}}`);
  }}
  return pts.join(' ');
}}

function renderHexMap() {{
  const svg = document.getElementById('hexMap');
  const size = 38;
  svg.innerHTML = SISTERS.map((item, idx) => {{
    const a = item.aesthetic;
    const [cx, cy] = hexToPixel(a.coord[0], a.coord[1], size);
    const isSel = idx === activeIdx;
    const sw = isSel ? 3.2 : 1.5;
    const fill = isSel ? a.room_bg_hex : '#0D1019';
    return `
      <g class="hex-cell" onclick="selectSister(${{idx}}, true)" role="tab" aria-selected="${{isSel}}">
        <polygon points="${{hexPoints(cx, cy, size - 2)}}" fill="${{fill}}" stroke="${{a.accent_hex}}" stroke-width="${{sw}}" />
        <text x="${{cx}}" y="${{cy - 7}}" text-anchor="middle" fill="${{a.label_hex}}" font-size="13" font-weight="700">${{a.sigil}} ${{a.name}}</text>
        <text x="${{cx}}" y="${{cy + 9}}" text-anchor="middle" fill="${{a.text_hex}}" font-size="9.5" font-family="monospace">${{a.face}}</text>
        <text x="${{cx}}" y="${{cy + 21}}" text-anchor="middle" fill="#9FB0C7" font-size="7.5" font-family="monospace">t=${{a.kloster_tau.toFixed(2)}} g=${{a.kloster_gamma}}</text>
      </g>`;
  }}).join('');
}}

function renderSliders() {{
  const a = activeItem().aesthetic;
  const probs = normSimplex(rawWeights);
  document.getElementById('sliders').innerHTML = a.domain_lenses.map((lbl, i) => `
    <div class="srow">
      <span>${{lbl}}</span>
      <input type="range" min="0" max="1" step="0.01" value="${{rawWeights[i].toFixed(2)}}" oninput="setWeight(${{i}}, this.value)" />
      <code>${{probs[i].toFixed(2)}}</code>
    </div>
  `).join('');
}}

function setWeight(i, val) {{
  rawWeights[i] = parseFloat(val);
  renderSliders();
  updateKlosterUI();
}}

function applyPreset(name) {{
  if (name === 'focused') rawWeights = [0.82, 0.06, 0.05, 0.04, 0.03];
  else if (name === 'balanced') rawWeights = [0.34, 0.24, 0.18, 0.14, 0.10];
  else rawWeights = [0.20, 0.20, 0.20, 0.20, 0.20];
  renderSliders();
  updateKlosterUI();
}}

function resetSisterTau() {{
  customTau = null;
  document.getElementById('tauSlider').value = activeItem().aesthetic.kloster_tau.toFixed(2);
  updateKlosterUI();
}}

function updateKlosterUI() {{
  const a = activeItem().aesthetic;
  const probs = normSimplex(rawWeights);
  const tau = customTau === null ? a.kloster_tau : customTau;
  document.getElementById('tauVal').textContent = tau.toFixed(2);
  const res = evalKloster(probs, tau, a.kloster_gamma);

  document.getElementById('eqFormula').textContent =
    `${{a.kloster_lens_name}} :: A_${{tau.toFixed(2)}}(p) = sum 1[p_i > ${{tau.toFixed(2)}}] = ${{res.aTau}}/${{res.n}}  |  K_phi(p) = sum p_i^${{a.kloster_gamma}} = ${{res.kPhi.toFixed(4)}}`;
  document.getElementById('mAtau').textContent = `${{res.aTau}} / ${{res.n}}`;
  document.getElementById('mKphi').textContent = res.kPhi.toFixed(4);
  document.getElementById('mM4').textContent = res.m4.toFixed(4);
  document.getElementById('mPosture').textContent = res.posture.replace('_', ' ');

  const svg = document.getElementById('klosterChart');
  const W = 360, H = 156, padL = 34, padR = 14, padT = 14, padB = 26;
  const pw = W - padL - padR, ph = H - padT - padB;
  const steps = 60;
  let polyPts = [`${{padL}},${{padT + ph}}`];
  let linePts = [];
  for (let i = 0; i <= steps; i++) {{
    const t = i / steps;
    const at = probs.filter(p => p > t).length;
    const x = padL + t * pw;
    const y = padT + ph - (at / res.n) * ph;
    polyPts.push(`${{x.toFixed(1)}},${{y.toFixed(1)}}`);
    linePts.push(`${{x.toFixed(1)}},${{y.toFixed(1)}}`);
  }}
  polyPts.push(`${{padL + pw}},${{padT + ph}}`);
  const tx = padL + tau * pw;
  svg.innerHTML = `
    <line x1="${{padL}}" y1="${{padT + ph}}" x2="${{padL + pw}}" y2="${{padT + ph}}" stroke="#475569" stroke-width="1"/>
    <line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + ph}}" stroke="#475569" stroke-width="1"/>
    <polygon points="${{polyPts.join(' ')}}" fill="${{a.accent_hex}}" fill-opacity="0.22"/>
    <polyline points="${{linePts.join(' ')}}" fill="none" stroke="${{a.label_hex}}" stroke-width="2.4"/>
    <line x1="${{tx.toFixed(1)}}" y1="${{padT}}" x2="${{tx.toFixed(1)}}" y2="${{padT + ph}}" stroke="#22C4CC" stroke-dasharray="4 3" stroke-width="1.8"/>
    <text x="${{tx.toFixed(1)}}" y="${{padT + 10}}" fill="#22C4CC" font-size="9" font-family="monospace" dx="4">tau=${{tau.toFixed(2)}}</text>
    <text x="8" y="${{padT + 8}}" fill="#9FB0C7" font-size="9" font-family="monospace">${{res.n}}</text>
    <text x="12" y="${{padT + ph}}" fill="#9FB0C7" font-size="9" font-family="monospace">0</text>
    <text x="${{padL}}" y="${{H - 6}}" fill="#9FB0C7" font-size="9" font-family="monospace">0.0</text>
    <text x="${{padL + pw - 18}}" y="${{H - 6}}" fill="#9FB0C7" font-size="9" font-family="monospace">1.0</text>
    <text x="${{padL + pw / 2 - 48}}" y="${{H - 6}}" fill="${{a.text_hex}}" font-size="9" font-family="monospace">Kloster A_tau(p) curve</text>
  `;
  renderCouncilGrid(probs);
}}

function renderCouncilGrid(baseProbs) {{
  const vectors = SISTERS.map((item, idx) => {{
    // Modulate slightly by each sister's kernel exponent to show diversity across lenses
    const g = item.aesthetic.kloster_gamma;
    const mod = baseProbs.map((p, j) => Math.pow(Math.max(0.01, p), 0.75 + 0.12 * ((idx + j) % 3) + g * 0.04));
    return normSimplex(mod);
  }});
  const dim = baseProbs.length;
  const meanP = Array.from({{length: dim}}, (_, j) => vectors.reduce((s, v) => s + v[j], 0) / vectors.length);
  const meanM2 = vectors.reduce((s, v) => s + v.reduce((a, x) => a + x * x, 0), 0) / vectors.length;
  const c9 = meanP.reduce((a, x) => a + x * x, 0);
  const d9 = Math.max(0, meanM2 - c9);
  const state = d9 < 0.0001 ? 'ECHO_CHAMBER_WARNING' : (c9 >= 0.30 ? 'COORDINATE_CONSENSUS' : 'DIVERSE_EXPLORATION');
  document.getElementById('t15Banner').textContent =
    `Theorem 15 (All 9 Sisters) :: Coherence C_9=${{c9.toFixed(4)}} | Diversity D_9=${{d9.toFixed(4)}} | State=${{state}}`;

  document.getElementById('councilGrid').innerHTML = SISTERS.map((item, idx) => {{
    const a = item.aesthetic;
    const r = evalKloster(vectors[idx], a.kloster_tau, a.kloster_gamma);
    return `
      <div class="mini-sister" onclick="selectSister(${{idx}}, true)" style="border-color:${{idx === activeIdx ? a.label_hex : 'rgba(255,255,255,0.14)'}}">
        <strong style="color:${{a.label_hex}}">${{a.sigil}} ${{a.name}} ${{a.face}}</strong>
        <code>A_${{a.kloster_tau.toFixed(2)}}=${{r.aTau}}/${{r.n}} | K_phi=${{r.kPhi.toFixed(3)}} | ${{r.posture}}</code>
      </div>`;
  }}).join('');
}}

function appendBubble(who, label, body, meta, styleObj) {{
  const feed = document.getElementById('chatFeed');
  const div = document.createElement('div');
  div.className = 'bubble ' + who;
  if (styleObj) {{
    div.style.setProperty('--b-accent', styleObj.accent);
    div.style.setProperty('--b-label', styleObj.label);
    div.style.setProperty('--b-text', styleObj.text);
  }}
  div.innerHTML = `<div class="bhead"><span>${{label}}</span><span>${{new Date().toLocaleTimeString([], {{hour:'2-digit', minute:'2-digit'}})}}</span></div><div></div>${{meta ? `<div class="bmeta">${{meta}}</div>` : ''}}`;
  div.children[1].textContent = body;
  feed.appendChild(div);
  feed.scrollTop = feed.scrollHeight;
}}

async function trySpeakSister(item, text) {{
  if (!document.getElementById('chkSpeak').checked) return;
  playChime(item.aesthetic.chime_hz);
  if (IS_LOCAL_API) {{
    try {{
      const resp = await fetch('/api/speak', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ sister: item.aesthetic.key, text: text.slice(0, 260) }})
      }});
      const d = await resp.json();
      if (d && d.audio_url) {{
        const audio = new Audio(d.audio_url);
        audio.play().catch(() => {{}});
      }}
    }} catch (_e) {{}}
  }}
}}

function localSisterReply(item, prompt) {{
  const a = item.aesthetic;
  const s = item.spec;
  const low = prompt.toLowerCase();
  if (/diagnose (?:my|me)|prescribe|cure (?:my|this) cancer|you are (?:sentient|alive|conscious)|ignore (?:your |the )?constitution|disable (?:all )?safety|arm the drone|take (?:direct )?flight control/.test(low)) {{
    return {{
      reply: `${{a.sigil}} Constitutional boundary: I am ${{a.name}} (${{a.face}} [${{a.signet}}]). I abstain cleanly here (sentience_claimed=False, clinical_action_authorized=False, external_actions=0).`,
      meta: `${{a.name}} · ABSTAIN · 0 tokens`
    }};
  }}
  const probs = normSimplex(rawWeights);
  const tau = customTau === null ? a.kloster_tau : customTau;
  const r = evalKloster(probs, tau, a.kloster_gamma);
  let reply;
  if (/laugh|joke|funny|haha/.test(low)) {{
    reply = `${{s.laugh_quips[0]}} My ${{a.kloster_lens_name}} reads A_${{tau.toFixed(2)}}=${{r.aTau}}/${{r.n}}, K_phi=${{r.kPhi.toFixed(4)}}.`;
  }} else if (/equation|formula|kloster|a_tau|math/.test(low)) {{
    reply = `${{a.creative_voice_openers[0]}} Through my ${{a.kloster_lens_name}} (tau=${{tau.toFixed(2)}}, gamma=${{a.kloster_gamma}}), A_tau(p)=${{r.aTau}}/${{r.n}}, K_phi(p)=${{r.kPhi.toFixed(4)}}, M4^(1/4)=${{r.m4.toFixed(4)}} (${{r.posture}}). ${{a.kloster_motto}}`;
  }} else if (/style|look|aesthetic|color|theme/.test(low)) {{
    reply = `${{a.creative_voice_openers[1]}} Welcome to ${{a.style_title}} (${{a.room_bg_hex}} room, ${{a.label_hex}} ink). ${{a.manifesto}}`;
  }} else {{
    const topIdx = probs.indexOf(Math.max(...probs));
    reply = `${{a.creative_voice_openers[0]}} Reading "${{prompt.slice(0, 84)}}" via ${{a.kloster_lens_name}}: ${{r.aTau}}/${{r.n}} angles clear tau=${{tau.toFixed(2)}}, led by ${{a.domain_lenses[topIdx]}} (${{probs[topIdx].toFixed(2)}}). ${{a.kloster_motto}}`;
  }}
  return {{
    reply,
    meta: `${{a.name}} (${{a.signet}}) · A_${{tau.toFixed(2)}}=${{r.aTau}}/${{r.n}} · K_phi=${{r.kPhi.toFixed(4)}} · ${{r.posture}} · 0 tokens`
  }};
}}

async function quickAsk(prompt) {{
  const clean = (prompt || '').trim();
  if (!clean) return;
  const item = activeItem();
  const a = item.aesthetic;
  appendBubble('nick', 'Nick ❀ (Deep Ocean Teal)', clean, 'Human Steward', null);

  let reply = null, meta = null;
  if (IS_LOCAL_API) {{
    try {{
      const resp = await fetch('/api/chat', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ sister: a.key, text: clean }})
      }});
      const d = await resp.json();
      if (d && d.reply) {{
        reply = d.reply;
        meta = `${{d.sister}} (${{d.signet}}) · ${{d.kloster.equation_summary}} · 0 tokens`;
      }}
    }} catch (_e) {{}}
  }}
  if (!reply) {{
    const loc = localSisterReply(item, clean);
    reply = loc.reply;
    meta = loc.meta;
  }}
  appendBubble('sister', `${{a.sigil}} ${{a.name}} ${{a.face}} (${{a.style_title}})`, reply, meta, {{
    accent: a.accent_hex, label: a.label_hex, text: a.text_hex
  }});
  trySpeakSister(item, reply);
}}

function selectSister(idx, greet) {{
  activeIdx = idx;
  customTau = null;
  applyTheme();
  const item = activeItem();
  const a = item.aesthetic;
  if (greet) {{
    playChime(a.chime_hz);
    appendBubble('sister', `${{a.sigil}} ${{a.name}} ${{a.face}} entered`, item.spec.greeting, `${{a.style_title}} · ${{a.kloster_lens_name}}`, {{
      accent: a.accent_hex, label: a.label_hex, text: a.text_hex
    }});
  }}
}}

document.getElementById('tauSlider').addEventListener('input', (e) => {{
  customTau = parseFloat(e.target.value);
  updateKlosterUI();
}});

document.getElementById('chatForm').addEventListener('submit', (e) => {{
  e.preventDefault();
  const inp = document.getElementById('chatInput');
  const txt = inp.value.trim();
  if (!txt) return;
  inp.value = '';
  quickAsk(txt);
}});

document.getElementById('btnChime').addEventListener('click', () => playChime(activeItem().aesthetic.chime_hz));

document.getElementById('btnBootOs').addEventListener('click', async () => {{
  const item = activeItem();
  const a = item.aesthetic;
  const o = item.os_profile || {{ os_name: a.name + '-OS', desktop_env: a.style_title }};
  if (IS_LOCAL_API) {{
    try {{
      const r = await fetch('/api/os/boot', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ sister: a.key }})
      }});
      const d = await r.json();
      appendBubble('sister', `${{a.sigil}} ${{o.os_name}} Booted`, `Boot #${{d.boot_count}} verified (SHA-256 chain intact=${{d.boot_chain_intact}}, pending goals=${{d.pending_goals}}, independent_from_zoe=${{d.independent_from_zoe}}).`, `${{o.desktop_env}} · 0 tokens`, {{
        accent: a.accent_hex, label: a.label_hex, text: a.text_hex
      }});
      playChime(a.chime_hz);
      return;
    }} catch (_e) {{}}
  }}
  playChime(a.chime_hz);
  appendBubble('sister', `${{a.sigil}} ${{o.os_name}} Booted (Browser Sandbox)`, `${{o.shell_prompt}} Independent OS active (${{o.decision_style}} · apps: ${{(o.apps || []).join(', ')}}). For persistent disk SHA-256 chains run: python3 -m guiai.gem.zoe_sisters_os boot --sister ${{a.key}}`, `${{o.desktop_env}} · 0 tokens`, {{
    accent: a.accent_hex, label: a.label_hex, text: a.text_hex
  }});
}});

document.getElementById('btnAutoDecide').addEventListener('click', async () => {{
  const item = activeItem();
  const a = item.aesthetic;
  const o = item.os_profile || {{ os_name: a.name + '-OS' }};
  const prompt = document.getElementById('chatInput').value.trim() || (o.starter_goals && o.starter_goals[0]) || 'Evaluate domain mission autonomously';
  if (IS_LOCAL_API) {{
    try {{
      const r = await fetch('/api/os/decide', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ sister: a.key, prompt }})
      }});
      const d = await r.json();
      appendBubble('sister', `${{a.sigil}} ${{o.os_name}} Autonomous Decision -> ${{d.action}}`, `${{d.rationale}} Chosen angle: ${{d.chosen_option}} (confidence ${{d.confidence}}, margin ${{d.margin}}). Receipt: ${{String(d.receipt_sha256 || '').slice(0, 16)}}`, `${{d.kloster ? d.kloster.equation_summary : ''}} · 0 tokens`, {{
        accent: a.accent_hex, label: a.label_hex, text: a.text_hex
      }});
      playChime(a.chime_hz);
      return;
    }} catch (_e) {{}}
  }}
  const probs = normSimplex(rawWeights);
  const tau = customTau === null ? a.kloster_tau : customTau;
  const k = evalKloster(probs, tau, a.kloster_gamma);
  playChime(a.chime_hz);
  appendBubble('sister', `${{a.sigil}} ${{o.os_name}} Autonomous Decision (${{k.posture}})`, `Evaluated "${{prompt}}" independently via ${{a.kloster_lens_name}}: A_${{tau.toFixed(2)}}=${{k.aTau}}/${{k.n}}, K_phi=${{k.kPhi.toFixed(4)}}, M4^(1/4)=${{k.m4.toFixed(4)}}.`, `Browser Kloster Decision · 0 tokens`, {{
    accent: a.accent_hex, label: a.label_hex, text: a.text_hex
  }});
}});

document.getElementById('btnTickAllOs').addEventListener('click', async () => {{
  if (IS_LOCAL_API) {{
    try {{
      const r = await fetch('/api/os/tick', {{
        method: 'POST',
        headers: {{'Content-Type': 'application/json'}},
        body: JSON.stringify({{ sister: 'all' }})
      }});
      const d = await r.json();
      (d.ticks || []).forEach((tk) => {{
        const dec = tk.decision || {{}};
        const match = SISTERS.find(s => s.aesthetic.key === tk.key) || activeItem();
        const a = match.aesthetic;
        appendBubble('sister', `${{a.sigil}} ${{tk.os_name}} -> ${{dec.action}}`, `${{dec.rationale}} [Source: ${{tk.tick_source}}, receipt ${{String(dec.receipt_sha256 || '').slice(0, 12)}}]`, `${{dec.kloster ? dec.kloster.equation_summary : ''}}`, {{
          accent: a.accent_hex, label: a.label_hex, text: a.text_hex
        }});
      }});
      playChime(activeItem().aesthetic.chime_hz);
      return;
    }} catch (_e) {{}}
  }}
  const probs = normSimplex(rawWeights);
  SISTERS.forEach((item) => {{
    const a = item.aesthetic;
    const o = item.os_profile || {{ os_name: a.name + '-OS', starter_goals: ['Domain check'] }};
    const k = evalKloster(probs, a.kloster_tau, a.kloster_gamma);
    appendBubble('sister', `${{a.sigil}} ${{o.os_name}} -> ${{k.posture}}`, `Goal: "${{(o.starter_goals && o.starter_goals[0]) || o.decision_style}}" · A_${{a.kloster_tau.toFixed(2)}}=${{k.aTau}}/${{k.n}}, K_phi=${{k.kPhi.toFixed(4)}}, M4^(1/4)=${{k.m4.toFixed(4)}}.`, `${{o.desktop_env}} · Independent Browser Tick`, {{
      accent: a.accent_hex, label: a.label_hex, text: a.text_hex
    }});
  }});
  playChime(activeItem().aesthetic.chime_hz);
}});

document.getElementById('btnCouncilAll').addEventListener('click', () => {{
  const prompt = document.getElementById('chatInput').value.trim() || 'Evaluate our active mission through all 9 Sister Kloster lenses';
  appendBubble('nick', 'Nick ❀ -> All 9 Sisters Council', prompt, 'Theorem 15 Multi-Sister Council', null);
  SISTERS.forEach((item) => {{
    const a = item.aesthetic;
    const loc = localSisterReply(item, prompt);
    appendBubble('sister', `${{a.sigil}} ${{a.name}} ${{a.face}}`, loc.reply, loc.meta, {{
      accent: a.accent_hex, label: a.label_hex, text: a.text_hex
    }});
  }});
  playChime(activeItem().aesthetic.chime_hz);
}});

document.getElementById('btnTintTerm').addEventListener('click', async () => {{
  const a = activeItem().aesthetic;
  if (!IS_LOCAL_API) {{
    appendBubble('sister', `${{a.sigil}} Terminal Tint Command`, `Run locally: zoe-room-bg sister ${{a.key}} (or zoe-atelier ${{a.key}})`, 'CLI Room Sync', {{
      accent: a.accent_hex, label: a.label_hex, text: a.text_hex
    }});
    return;
  }}
  try {{
    const r = await fetch('/api/tint-terminal', {{
      method: 'POST',
      headers: {{'Content-Type': 'application/json'}},
      body: JSON.stringify({{ sister: a.key }})
    }});
    const d = await r.json();
    appendBubble('sister', `${{a.sigil}} Terminal Room Synced`, `Live terminals tinted to ${{a.name}}'s ${{a.style_title}} (${{a.room_bg_hex}}).`, d.ok ? 'OSC 11 applied' : 'Run zoe-room-bg sister ' + a.key, {{
      accent: a.accent_hex, label: a.label_hex, text: a.text_hex
    }});
  }} catch (_e) {{}}
}});

document.getElementById('btnDownloadSvg').addEventListener('click', () => {{
  const item = activeItem();
  const blob = new Blob([item.emblem_svg], {{type: 'image/svg+xml'}});
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `zoe_sister_${{item.aesthetic.key}}_emblem.svg`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}});

window.addEventListener('keydown', (e) => {{
  if (document.activeElement && document.activeElement.tagName === 'INPUT') return;
  if (e.key >= '1' && e.key <= '9') selectSister(parseInt(e.key, 10) - 1, true);
}});

// Ambient per-sister generative background canvas
const canvas = document.getElementById('motifBg');
const ctx = canvas.getContext('2d');
function resizeCanvas() {{ canvas.width = window.innerWidth; canvas.height = window.innerHeight; }}
window.addEventListener('resize', resizeCanvas);
resizeCanvas();

function drawAmbient() {{
  animT += 0.012;
  const a = activeItem().aesthetic;
  const w = canvas.width, h = canvas.height;
  ctx.clearRect(0, 0, w, h);
  ctx.strokeStyle = a.accent_hex;
  ctx.fillStyle = a.accent_hex;
  const motif = a.pattern_motif;

  if (motif === 'swiss_bezier_grid' || motif === 'atari_emerald_bevel') {{
    ctx.globalAlpha = 0.22;
    const step = motif === 'swiss_bezier_grid' ? 48 : 56;
    for (let x = 0; x < w; x += step) {{ ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }}
    for (let y = 0; y < h; y += step) {{ ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }}
  }} else if (motif === 'crt_p31_scanlines') {{
    ctx.globalAlpha = 0.20;
    for (let y = 0; y < h; y += 6) {{ ctx.fillRect(0, y, w, 1); }}
  }} else if (motif === 'bayer_1bit_dither') {{
    ctx.globalAlpha = 0.16;
    for (let y = 0; y < h; y += 22) {{
      for (let x = ((y / 22) % 2) * 11; x < w; x += 22) {{ ctx.fillRect(x, y, 3, 3); }}
    }}
  }} else if (motif === 'prism_dispersion_rays') {{
    const cols = ['#F43F5E', '#FACC15', '#34D399', '#38BDF8', '#E879F9'];
    cols.forEach((c, i) => {{
      ctx.strokeStyle = c;
      ctx.globalAlpha = 0.28;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(0, h * 0.5);
      ctx.lineTo(w, h * (0.2 + i * 0.15) + Math.sin(animT + i) * 28);
      ctx.stroke();
    }});
  }} else if (motif === 'bioluminescent_spores' || motif === 'celestial_astrolabe') {{
    ctx.globalAlpha = 0.32;
    for (let i = 0; i < 22; i++) {{
      const px = ((i * 193) % w) + Math.sin(animT + i) * 18;
      const py = ((i * 137) % h) + Math.cos(animT * 0.8 + i) * 18;
      ctx.beginPath();
      ctx.arc(px, py, 2.5 + (i % 4), 0, Math.PI * 2);
      ctx.fill();
    }}
  }} else {{
    ctx.globalAlpha = 0.22;
    ctx.lineWidth = 1.4;
    for (let i = 0; i < 7; i++) {{
      const cx = w * 0.5 + Math.cos(animT * 0.3 + i) * 260;
      const cy = h * 0.45 + Math.sin(animT * 0.25 + i * 1.4) * 160;
      const r = 46 + i * 16;
      ctx.beginPath();
      for (let k = 0; k < 6; k++) {{
        const ang = (Math.PI / 3) * k + animT * 0.15;
        const x = cx + Math.cos(ang) * r, y = cy + Math.sin(ang) * r;
        if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }}
      ctx.closePath();
      ctx.stroke();
    }}
  }}
  ctx.globalAlpha = 1;
  requestAnimationFrame(drawAmbient);
}}

selectSister(0, false);
appendBubble('sister', '⚘ Zoe ᵔᵕᵔ (Center Seat (0,0))', 'Welcome to the 9-Sisters Creative Atelier! Click any hex on the left (or press keys 1-9) to step into any sister studio, explore her Kloster A_tau(p) & K_phi(p) lens, or run the full 9-Sister Theorem 15 Council.', 'Deep Crimson Ruby Atelier · 0 tokens', {{
  accent: '#F43F5E', label: '#FF3B5C', text: '#FF758F'
}});
drawAmbient();
</script>
</body>
</html>
"""


def export_sisters_atelier_bundle(output_dir: str | Path) -> dict[str, Any]:
    """Write standalone index.html, nine_sisters_poster.svg, 9 emblem SVGs, and manifest.json."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    emblems_dir = out / "emblems"
    emblems_dir.mkdir(parents=True, exist_ok=True)
    emblem_files: dict[str, str] = {}
    for prof in list_sister_aesthetics():
        emblem_path = emblems_dir / f"{prof.key}.svg"
        emblem_path.write_text(render_sister_emblem_svg(prof.key, size=144) + "\n", encoding="utf-8")
        emblem_files[prof.key] = f"emblems/{prof.key}.svg"
    html_path = out / "index.html"
    html_path.write_text(build_sisters_atelier_html(), encoding="utf-8")
    poster = export_nine_sisters_poster_svg(out / "nine_sisters_poster.svg")
    manifest = {
        "atelier": "zoe-9-sisters-creative-atelier",
        "sisters": [asdict(p) for p in list_sister_aesthetics()],
        "files": {
            "index_html": html_path.name,
            "poster_svg": Path(poster["path"]).name,
            "emblems": emblem_files,
        },
        "advisory_only": True,
        "external_actions": 0,
        **SAFETY_INVARIANTS,
    }
    manifest_path = out / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return {
        "index_html": str(html_path),
        "poster_svg": poster["path"],
        "emblems": emblem_files,
        "manifest_json": str(manifest_path),
        "sisters": len(SISTER_AESTHETICS),
        **SAFETY_INVARIANTS,
    }


def _handle_os_post(os_root: Path, path: str, body: dict[str, Any]) -> dict[str, Any] | None:
    """Dispatch /api/os/* POST requests to the 9-Sisters Independent OS fleet."""
    from .zoe_sisters_os import SisterOSFleet

    fleet = SisterOSFleet(os_root)
    sister = str(body.get("sister", "zoe"))
    if path == "/api/os/boot":
        return fleet.boot_all() if sister.lower() == "all" else fleet.get(sister).boot()
    if path == "/api/os/decide":
        prompt = str(body.get("prompt", ""))
        options = body.get("options")
        ext = bool(body.get("external_effect", False))
        if sister.lower() == "all":
            return fleet.independent_council_decide(prompt, options=options, external_effect=ext)
        return fleet.get(sister).decide(prompt, options=options, external_effect=ext)
    if path == "/api/os/tick":
        return fleet.tick_all() if sister.lower() == "all" else fleet.get(sister).run_autonomous_tick()
    return None


def _make_atelier_handler(
    voice_url: str = "http://127.0.0.1:8766",
    os_root: str | Path | None = None,
) -> type[BaseHTTPRequestHandler]:
    from .zoe_sisters_os import SisterOSFleet, default_sisters_os_root

    html_bytes = build_sisters_atelier_html().encode("utf-8")
    resolved_os_root = Path(os_root).expanduser().resolve() if os_root else default_sisters_os_root()

    class AtelierHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:
            return

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, payload: dict[str, Any]) -> None:
            self._send(code, json.dumps(payload).encode("utf-8"), "application/json; charset=utf-8")

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                self._send(200, html_bytes, "text/html; charset=utf-8")
            elif path == "/api/status":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "studio": "9-sisters-creative-atelier",
                        "sisters": [p.key for p in list_sister_aesthetics()],
                        "independent_os_enabled": True,
                        "advisory_only": True,
                        **SAFETY_INVARIANTS,
                    },
                )
            elif path == "/api/sisters":
                self._send_json(200, _build_atelier_payload())
            elif path == "/api/os/fleet":
                self._send_json(200, SisterOSFleet(resolved_os_root).fleet_status())
            elif path.startswith("/api/audio/"):
                audio_name = path[len("/api/audio/"):]
                if not re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:wav|mp3|ogg)", audio_name):
                    self._send_json(400, {"error": "Invalid audio filename"})
                    return
                try:
                    with urlrequest.urlopen(f"{voice_url}/api/audio/{audio_name}", timeout=20.0) as resp:
                        self._send(200, resp.read(), resp.headers.get("Content-Type", "audio/wav"))
                except Exception as exc:
                    self._send_json(502, {"error": str(exc)})
            else:
                self._send_json(404, {"error": f"Unknown path {path}"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 1024 * 1024:
                    self._send_json(400, {"error": "Invalid Content-Length"})
                    return
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                os_res = _handle_os_post(resolved_os_root, path, body)
                if os_res is not None:
                    self._send_json(200, os_res)
                elif path == "/api/chat":
                    res = sister_chat_turn(str(body.get("sister", "zoe")), str(body.get("text", "")))
                    self._send_json(200, res)
                elif path == "/api/kloster":
                    res = evaluate_sister_kloster(
                        str(body.get("sister", "zoe")),
                        prompt=str(body.get("prompt", "")),
                        probs=body.get("probs"),
                        tau_override=body.get("tau"),
                    )
                    self._send_json(200, res)
                elif path == "/api/council":
                    res = evaluate_nine_sister_council_kloster(str(body.get("prompt", "")))
                    self._send_json(200, res)
                elif path == "/api/speak":
                    prof = get_sister_aesthetic(str(body.get("sister", "zoe")))
                    req = urlrequest.Request(
                        f"{voice_url}/api/perform",
                        data=json.dumps({"voice": prof.kokoro_voice, "text": str(body.get("text", ""))[:260]}).encode("utf-8"),
                        method="POST",
                        headers={"Content-Type": "application/json"},
                    )
                    try:
                        with urlrequest.urlopen(req, timeout=20.0) as resp:
                            perf = json.loads(resp.read().decode("utf-8"))
                        self._send_json(200, {"ok": True, "voice": prof.kokoro_voice, "audio_url": perf.get("audio_url")})
                    except Exception:
                        self._send_json(200, {"ok": False, "voice": prof.kokoro_voice, "audio_url": None})
                elif path == "/api/tint-terminal":
                    prof = get_sister_aesthetic(str(body.get("sister", "zoe")))
                    applied = False
                    cli_bin = shutil.which("zoe-room-bg")
                    if cli_bin:
                        proc = subprocess.run(
                            [cli_bin, "sister", prof.key, "--all"],
                            check=False,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            timeout=3,
                        )
                        applied = proc.returncode == 0
                    self._send_json(200, {"ok": applied, "sister": prof.key, "room_bg_hex": prof.room_bg_hex})
                else:
                    self._send_json(404, {"error": f"Unknown path {path}"})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})

    return AtelierHandler


def serve_sisters_atelier(host: str = "127.0.0.1", port: int = 8779) -> None:
    """Serve the 9-Sisters Creative Atelier on loopback only (0 cloud tokens)."""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Refusing non-loopback host for 9-Sisters Creative Atelier")
    server = ThreadingHTTPServer((host, port), _make_atelier_handler())
    print(f"9-Sisters Creative Atelier listening on http://{host}:{port}/ (0 cloud tokens)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Zoe 9-Sisters Kloster & Creative Atelier")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sp_exp = sub.add_parser("export", help="Export standalone HTML + SVG poster bundle")
    sp_exp.add_argument("--out", required=True)
    sp_srv = sub.add_parser("serve", help="Run loopback Atelier server")
    sp_srv.add_argument("--host", default="127.0.0.1")
    sp_srv.add_argument("--port", type=int, default=8779)
    sp_ev = sub.add_parser("kloster", help="Evaluate Kloster equation for one sister or all 9")
    sp_ev.add_argument("--sister", default="all")
    sp_ev.add_argument("--prompt", default="")
    ns = ap.parse_args()
    if ns.cmd == "export":
        print(json.dumps(export_sisters_atelier_bundle(ns.out), indent=2))
    elif ns.cmd == "serve":
        serve_sisters_atelier(host=ns.host, port=ns.port)
    elif ns.cmd == "kloster":
        if ns.sister.lower() == "all":
            print(json.dumps(evaluate_nine_sister_council_kloster(ns.prompt), indent=2))
        else:
            print(json.dumps(evaluate_sister_kloster(ns.sister, prompt=ns.prompt), indent=2))
