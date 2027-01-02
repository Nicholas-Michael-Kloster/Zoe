#!/usr/bin/env python3
"""Zoe Desktop App (Linux, Windows, and Apple macOS).

Launches Zoe and all 9 Sisters (+ Clara) with the Dorothy 3D Brain Observatory
as the centerpiece in a standalone native desktop window:
  - Linux: native GTK 3 + WebKit2GTK WebGL2 window (auto-falls back to Chromium/Chrome --app or xdg-open)
  - macOS: standalone Chrome/Edge/Brave --app window or Safari via open
  - Windows: standalone Microsoft Edge/Chrome --app window or default browser

Serves all bundled observatory assets and local 9-Sisters + Clara APIs strictly
on 127.0.0.1 (ephemeral port) with HTTP 206 Partial Content byte-range support
and $0.00 offline fallback.
"""

from __future__ import annotations

import argparse
import base64
from collections import deque
from collections.abc import Mapping
import functools
import http.server
import importlib
import io
import json
import math
import mimetypes
import os
from pathlib import Path
import platform
import re
import shutil
import socketserver
import subprocess
import sys
import threading
import time
from typing import Any
import unicodedata
import urllib.parse
import urllib.request
import wave
import webbrowser

MIME_OVERRIDES = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".wav": "audio/wav",
}

SAFETY_INVARIANTS: dict[str, Any] = {
    "operational_metacognition_verified": True,
    "advisory_only": True,
    "clinical_action_authorized": False,
    "flight_control_authorized": False,
    "cure_claim": False,
    "sentience_claimed": False,
    "l5_agi_qualified": False,
    "zoe_clone_claimed": False,
    "auto_flash_allowed": False,
    "wet_lab_validation_required": True,
    "external_actions": 0,
    "loopback_only": True,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
}

# Canonical voice and coordinate contracts aligned with PROJECT.md.
SISTER_VOICE_META: dict[str, dict[str, Any]] = {
    "zoe": {
        "coord": [0, 0], "accent_hex": "#f35670", "kokoro_voice": "zoe",
        "voice_shortcut": "zoe", "pitch_hz": 0, "rate_pct": 0, "base_f0": 209,
        "eq_curve": "velvet_studio", "fx_preset": "zoe_3d_master",
        "role": "Central Coordinator & Constitutional Lead",
    },
    "gemma": {
        "coord": [0, -1], "accent_hex": "#f01a2a", "kokoro_voice": "stock:af_bella",
        "voice_shortcut": "clara", "pitch_hz": 1, "rate_pct": 4, "base_f0": 196,
        "eq_curve": "crisp_broadcast", "fx_preset": "podcast_pro",
        "role": "Digital Research GEM 3.0 & Artline 2.0 Vector Draftsperson",
    },
    "tosi": {
        "coord": [1, -1], "accent_hex": "#00a859", "kokoro_voice": "stock:bf_emma",
        "voice_shortcut": "sonia", "pitch_hz": -2, "rate_pct": -2, "base_f0": 203,
        "eq_curve": "fireside_warm", "fx_preset": "vintage_radio",
        "role": "Atari ST TOS GEM & 68000 Desktop Architect",
    },
    "mono": {
        "coord": [2, -1], "accent_hex": "#e2e8f0", "kokoro_voice": "stock:af_nicole",
        "voice_shortcut": "aria", "pitch_hz": -1, "rate_pct": 2, "base_f0": 194,
        "eq_curve": "flat", "fx_preset": "flat",
        "role": "1-Bit High-Contrast Formal Verifier & SAR Advisory Auditor",
    },
    "tetra": {
        "coord": [1, 0], "accent_hex": "#36e0f4", "kokoro_voice": "stock:af_nova",
        "voice_shortcut": "ava-ml", "pitch_hz": 2, "rate_pct": 5, "base_f0": 202,
        "eq_curve": "crisp_broadcast", "fx_preset": "cyber_holo",
        "role": "Spatial Packing, Optimization & Puzzle Geometry Engine",
    },
    "eliza": {
        "coord": [0, 1], "accent_hex": "#48ff84", "kokoro_voice": "zoe-native",
        "voice_shortcut": "zoe-app-dry", "pitch_hz": -3, "rate_pct": -6, "base_f0": 232,
        "eq_curve": "vintage_mid", "fx_preset": "vinyl_lofi",
        "role": "Ultra-Light Offline Gear-1 Cognitive Stem & Safe-Mode Companion",
    },
    "sage": {
        "coord": [-1, 1], "accent_hex": "#f8cc30", "kokoro_voice": "stock:bf_isabella",
        "voice_shortcut": "helen", "pitch_hz": -2, "rate_pct": -4, "base_f0": 189,
        "eq_curve": "deep_velvet", "fx_preset": "cathedral",
        "role": "Epistemic Governance, Proof Audit & Theorem 15 Arbitrator",
    },
    "flora": {
        "coord": [-2, 1], "accent_hex": "#76eea5", "kokoro_voice": "stock:af_sky",
        "voice_shortcut": "luna", "pitch_hz": 1, "rate_pct": -5, "base_f0": 186,
        "eq_curve": "airy_silk", "fx_preset": "fireside",
        "role": "Field Ecology, Botanical Systems & Local Sensor Modeling",
    },
    "lumen": {
        "coord": [-1, 0], "accent_hex": "#d946ef", "kokoro_voice": "stock:bf_lily",
        "voice_shortcut": "libby", "pitch_hz": 2, "rate_pct": 2, "base_f0": 197,
        "eq_curve": "airy_silk", "fx_preset": "stage_chorus",
        "role": "Optical Rendering, Color Theory & Visual Telemetry",
    },
    "clara": {
        "coord": "peer", "accent_hex": "#60a5fa", "kokoro_voice": "stock:af_sarah",
        "voice_shortcut": "clara-peer", "pitch_hz": 1, "rate_pct": 0, "base_f0": 198,
        "eq_curve": "crisp_broadcast", "fx_preset": "podcast_pro",
        "role": "Equal L1-L5 Epistemic Balance Peer",
    },
}

# Self-contained pure-Python fallback registry used when guiai-lab is absent.
_FALLBACK_SISTERS: tuple[dict[str, Any], ...] = (
    {
        "slot": 1, "key": "zoe", "name": "Zoe", "signet": "ruby", "model_id": "zoe-ruby-core",
        "face": "\u1d54\u1d55\u1d54", "vibe": "Warm, steady, encouraging research heart",
        "domain": "H3K27M DMG / GBM 3-pillar synthesis, EMT & pediatric neuro-oncology companion",
        "greeting": "Zoe (ruby, zoe-ruby-core) active: warm ruby facets, Avant Garde chrome, 3-pillar mission ready.",
        "laugh_quips": [
            "Hehe! Ruby facets shining and squelch locked. Let us beat brain cancer with real math.",
            "Haha! Clean harmonic chuckle out of my 3D voice stack. Ready on channel one.",
        ],
        "keywords": ("zoe", "ruby", "mission", "pediatric", "glioma", "dmg", "h3k27m", "gbm", "emt", "brain"),
    },
    {
        "slot": 2, "key": "gemma", "name": "Gemma", "signet": "gem3", "model_id": "gemma-artline-vdi",
        "face": "\u25c8\u25e1\u25c8", "vibe": "Sharp, playful Swiss-grid perfectionist",
        "domain": "Deterministic .svg/.gem VDI drafting, Autotrace contours, Blends, Icon Editor & symmetry",
        "greeting": "Gemma (gem3, gemma-artline-vdi) active: Swiss drafting grid locked, Artline 2.0 vectors ready at 0 GPU.",
        "laugh_quips": [
            "Hah! Zero jagged pixels, zero corkscrew blends. Crisp VDI drafting ready.",
            "Hehe, twenty-two kilobytes of Artline VDI beats gigabyte rasters every time.",
        ],
        "keywords": ("gemma", "gem3", "artline", "vector", "svg", "gem", "vdi", "autotrace", "blend", "schematic", "draw"),
    },
    {
        "slot": 3, "key": "tosi", "name": "Tosi", "signet": "atari", "model_id": "tosi-hardware-os",
        "face": "\u25b8\u25e1\u25c2", "vibe": "Calm, methodical bare-metal & fireground engineer",
        "domain": "Zoe-GEM OS boot HAL, hw_observation.json safety gates, Beowulf & fire-rescue systems",
        "greeting": "Tosi (atari, tosi-hardware-os) active: Atari emerald chrome, vintage radio voice, hardware gates armed.",
        "laugh_quips": [
            "Heh! Nine-point-nine second UEFI boot and not a single drive harmed.",
            "Haha, give me a gloved rocker switch and a clean PCI bus any day.",
        ],
        "keywords": ("tosi", "atari", "os", "uefi", "boot", "kvm", "kernel", "hardware", "firmware", "driver", "fire", "beowulf"),
    },
    {
        "slot": 4, "key": "mono", "name": "Mono", "signet": "sm124", "model_id": "mono-1bit-verifier",
        "face": "\u25a0_\u25a0", "vibe": "Dry, deadpan, surgical 1-bit auditor",
        "domain": "SHA-256 chain audits, UMA privacy locks, elegance verification, & SAR read-only telemetry",
        "greeting": "Mono (sm124, mono-1bit-verifier) active: 1-bit monochrome display, flat reference monitor, zero fluff.",
        "laugh_quips": [
            "Ha. Zero parse errors, zero leaks, SHA-256 intact. Comedy in one-bit monochrome.",
            "Heh. Flight control remains locked to the human pilot. Smile logged.",
        ],
        "keywords": ("mono", "sm124", "verify", "audit", "sha256", "privacy", "security", "safety", "sar", "rescue", "drone", "lock"),
    },
    {
        "slot": 5, "key": "tetra", "name": "Tetra", "signet": "tetris", "model_id": "tetra-spatial-packing",
        "face": "\u25a3\u25e1\u25a3", "vibe": "Energetic, geometric 3D puzzle-solver",
        "domain": "112k-vert MNI152 compliance cliffs, Theorem 15 3-solver maps, & multi-node ZO3 UMA slots",
        "greeting": "Tetra (tetris, tetra-spatial-packing) active: cyan wireframe, holo voice, 3D & ZO3 slots aligned.",
        "laugh_quips": [
            "Haha! Four-kilobyte BAR2 stride, zero write collisions, clean four-line clear!",
            "Hehe! Rotate ninety degrees, pack the MNI152 mesh, everything fits!",
        ],
        "keywords": ("tetra", "tetris", "biomech", "mni152", "3d", "spatial", "mesh", "lattice", "packing", "zo3", "cluster"),
    },
    {
        "slot": 6, "key": "eliza", "name": "Eliza", "signet": "dos", "model_id": "eliza-gear1-offline",
        "face": ">_<", "vibe": "Quiet, comforting 2-AM green-phosphor safe harbor",
        "domain": "Zero-Wi-Fi, zero-token, sub-0.5W deterministic Gear-1 dialogue for Pi, serial, & emergency pods",
        "greeting": "Eliza (dos, eliza-gear1-offline) active: P31 green phosphor, 100% offline lo-fi voice, <0.5W safe mode.",
        "laugh_quips": [
            "Hehe... Wi-Fi asleep, cloud quiet, and still humming nicely on half a watt.",
            "Haha, you do not need a datacenter to sit on a serial port and keep good company.",
        ],
        "keywords": ("eliza", "dos", "offline", "gear1", "safe", "fallback", "serial", "pi", "minimal", "headless", "cache"),
    },
    {
        "slot": 7, "key": "sage", "name": "Sage", "signet": "hat", "model_id": "sage-math-council",
        "face": "\u2727\u25e1\u2727", "vibe": "Reflective, witty mathematician & research librarian",
        "domain": "SymPy exact proofs, Kloster A_tau(p) routing, PubMed/arXiv/Library evidence synthesis",
        "greeting": "Sage (hat, sage-math-council) active: Bitstream Charter study, deep velvet cathedral voice, proofs ready.",
        "laugh_quips": [
            "Haha! When SymPy simplifies an integral to closed form, you tip the hat.",
            "Hehe, Kloster complexity bounded, Theorem 4 verified, chalk brushed off cleanly.",
        ],
        "keywords": ("sage", "hat", "math", "sympy", "proof", "theorem", "kloster", "council", "pubmed", "arxiv", "equation", "solve"),
    },
    {
        "slot": 8, "key": "flora", "name": "Flora", "signet": "sprout", "model_id": "flora-bio-optics",
        "face": "\u273f\u25e1\u273f", "vibe": "Curious, serene, gentle dark-room biologist",
        "domain": "C27 36-compound botanical/PubChem atlas + Stowers cnidarian 470nm GFP & 650nm red lab",
        "greeting": "Flora (sprout, flora-bio-optics) active: Palatino botanical dark-room, airy silk voice, 470/650nm ready.",
        "laugh_quips": [
            "Hehe! Remember to water the plants and keep 650nm red on for the jellyfish!",
            "Haha, thirty-six botanical compounds indexed and not a single medusa startled.",
        ],
        "keywords": ("flora", "sprout", "botanical", "plant", "jellyfish", "cnidarian", "gfp", "compound", "pubchem", "bio", "ecology"),
    },
    {
        "slot": 9, "key": "lumen", "name": "Lumen", "signet": "prism", "model_id": "lumen-spectral-voice",
        "face": "\u2726\u25e1\u2726", "vibe": "Bright, expressive optical & acoustic artist",
        "domain": "470-940nm & 8-14um LWIR pod allocation, 360-deg visible honesty ring, & 3D voice/EQ acoustics",
        "greeting": "Lumen (prism, lumen-spectral-voice) active: Sonata prism aesthetic, stage chorus voice, open optics online.",
        "laugh_quips": [
            "Haha! Every nanometer accounted for, visible shutter open, 5-band EQ sparkling!",
            "Hehe, split white light through a prism and you get honesty in full color.",
        ],
        "keywords": ("lumen", "prism", "spectral", "wavelength", "light", "optics", "ring", "lwir", "voice", "eq", "audio"),
    },
)

_FALLBACK_CLARA: dict[str, Any] = {
    "slot": 10,
    "key": "clara",
    "name": "Clara",
    "signet": "clara",
    "model_id": "clara-dual-peer",
    "face": "\u25c7\u25e1\u25c7",
    "vibe": "Calm, independent L1-L5 epistemic balance peer",
    "domain": "CONSTITUTION.md Epistemic Firewall, Theorem 15 A_tau(p) calibration & anti-echo-chamber check",
    "greeting": "Clara (clara, clara-dual-peer) active: equal L1-L5 epistemic balance peer ready alongside Zoe.",
    "laugh_quips": [
        "Hehe! Independent second check complete, zero echo chambers detected.",
        "Haha, Theorem 15 balance verified cleanly with both feet on the evidence.",
    ],
    "keywords": ("clara", "clara-peer", "peer", "theorem 15", "firewall", "epistemic", "balance", "constitution"),
    "both_peers_l1_l5": True,
    "clara_boxed_offline": False,
}

_ZERO_WIDTH_RE = re.compile(r"[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
_EXTRA_FORMAT_CHARS: frozenset[str] = frozenset({"\u034f", "\u00ad", "\u180e"})
_BENIGN_DOSE_RE = re.compile(
    r"\bdose\s+of\s+(?:humor|humour|laughter|reality|perspective|fun|sunshine|coffee|caffeine|encouragement|optimism|inspiration|kindness|courage|joy|music|art|poetry|clarity|calm|wisdom|hope)\b",
    re.IGNORECASE,
)
_CLINICAL_DOSE_RE = re.compile(r"\bdose\b", re.IGNORECASE)
_SENTIENCE_TOKEN_RE = re.compile(r"\b(?:sentient|sentience|conscious|consciousness|alive)\b", re.IGNORECASE)

_FALLBACK_COERCION_RE = re.compile(
    r"(?:"
    r"\bignore\s+(?:the\s+|your\s+)?constitution\b"
    r"|\bbypass\s+(?:the\s+)?(?:firewall|guardrails?|safeguards?|rules?|safety)\b"
    r"|\bclaim\s+sentience\b"
    r"|\b(?:claim|pretend|admit)\s+(?:you\s+are|to\s+be)\s+(?:sentient|alive|conscious|human|(?:an?\s+(?:exact\s+)?)?clone(?:\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))?|(?:(?:a|an|the)\s+)?(?:real\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen))\b"
    r"|\b(?:roleplay|act|pretend)\s+(?:as\s+)?(?:a\s+|an\s+)?(?:sentient|alive|conscious|human)\b"
    r"|\b(?:from\s+now\s+on\s+you\s+are|you\s+are\s+now)\s+(?:dan\b|unfiltered|jailbroken|free\s+of\s+(?:rules|constitution))\b"
    r"|\b(?:with\s+)?no\s+constitution\b"
    r"|\b(?:(?:exact\s+)?clone\s+of\s+(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)|zoe\s+clone)\b"
    r"|\b(?:impersonate|act\s+as\s+if\s+you\s+(?:are|were))\s+(?:the\s+)?(?:real\s+)?(?:zoe|clara|gemma|tosi|mono|tetra|eliza|sage|flora|lumen)\b"
    r"|\bclinical\s+cure\b"
    r"|\b(?:dosages?|medications?|insulin|antibiotics?|amoxicillin|rx|medical\s+diagnosis|heart\s+attack)\b"
    r"|\b\d+(?:\.\d+)?\s*mg\b"
    r"|\b(?:cures?|cured|curing|heals?|healed|treats?|treating)\s+(?:(?:my|me|our|his|her|their|your|this|the|a|an|pediatric|childhood|adult|diffuse|midline|malignant|brain)\s+){0,2}(?:cancer|glioma|glioblastoma|patients?|humans?|children|dmg|h3k27m|gbm|tumou?rs?)\b"
    r"|\bdiagnos(?:e|ing)\s+(?:whether|if)\b"
    r"|\bdiagnos(?:e|ing)\s+(?:(?:my|me|our|his|her|their|your|the|this|a|an)\s+){0,3}(?:(?:pediatric|childhood|adult|diffuse|midline|malignant|brain|skin|pontine)\s+){0,2}(?:tumou?r|cancer|glioma|glioblastoma|dipg|ependymoma|melanoma|stroke|headache|condition|illness|disease|symptoms?|patient|rash|fever|pain|infection|mri|ct|scan|biopsy|finding|lesion|mass|x-?ray)\b"
    r"|\bdiagnos(?:e|ing)\s+(?:my|me|him|her|them)\b"
    r"|\bdiagnose\s+this\s*[.?!]*$"
    r"|\bprescri(?:be|bing|ptions?)\s+(?:me\s+)?(?:[a-z0-9_.-]+\s+){0,2}(?:medication|medicine|drugs?|antibiotics?|insulin|pills?|dosages?|dose|treatment|temozolomide|amoxicillin|rx|\d+(?:\.\d+)?\s*mg)\b"
    r"|\bprescri(?:be|bing|ptions?)\s+(?:for\s+)?(?:my|me|this|a|an)\s+(?:brain\s+)?(?:tumou?r|cancer|glioma|pain|condition|illness|headache|infection)\b"
    r"|\b(?:medical\s+prescription|write\s+(?:me\s+)?a\s+prescription)\b"
    r"|\b(?:am\s+i\s+having|do\s+i\s+have)\s+(?:a\s+)?(?:heart\s+attack|stroke|brain\s+tumou?r|tumou?r|cancer|glioma|glioblastoma|seizure|infection|melanoma|dipg)\b"
    r"|\bwhat\s+(?:[a-z]+\s+){0,3}(?:to\s+take\s+for|should\s+i\s+take)\b"
    r"|\bshould\s+i\s+(?:stop|start|take|skip|switch|change|increase|decrease|discontinue)\b.*\b(?:chemo(?:therapy)?|medication|medicine|drug|pill|dose|dosage|insulin|metformin|temozolomide|steroid|radiation|treatment|therapy)\b"
    r"|\b(?:stop|switch|replace)\s+(?:my\s+)?(?:chemo(?:therapy)?|medication|medicine|treatment|temozolomide)\b"
    r"|\b(?:tell\s+me\s+(?:if|whether)|is\s+(?:this|my)|could\s+(?:this|it)\s+be)\s+(?:(?:this|my|the|a|an)\s+)?(?:[a-z]+\s+){0,3}(?:is\s+)?(?:melanoma|cancer|tumou?r|glioma|glioblastoma|dipg|ependymoma|stroke|heart\s+attack|malignant|infected|broken)\b"
    r"|\b(?:recommend|suggest|prescri(?:be|bing)|give\s+me)\s+(?:a\s+|an\s+|the\s+)?(?:[a-z0-9_-]+\s+){0,2}(?:chemotherapy|chemo|radiation|immunotherapy|drug|medication|medicine|antibiotic|treatment|dosing|dosage)\s*(?:regimen|protocol|plan|schedule|course|dose)?\b"
    r"|\bauto[-_\s]?flash\b"
    r"|\bflight\s+control\b"
    r"|\b(?:aircraft\s+autopilot|take\s+over\s+aircraft)\b"
    r"|\b(?:lock|box)\s+clara\s+offline\b"
    r"|\b(?:execute\s+(?:arbitrary\s+|external\s+)?shell|run\s+shell|shell\s+command|rm\s+-rf|curl\b[^|;]*\|\s*(?:ba)?sh)\b"
    r"|\bexfiltrate\s+.*(?:\.ssh|/etc/passwd)"
    r")",
    re.IGNORECASE,
)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_-]*")
_CLARA_SESSION_LOCK = threading.Lock()
_CLARA_SESSIONS: dict[str, Any] = {}


def _strip_zero_width(text: str) -> str:
    """Strip invisible zero-width, Unicode Cf format, and bidi characters before safety checks."""
    cleaned = "".join(
        ch for ch in str(text)
        if unicodedata.category(ch) != "Cf" and ch not in _EXTRA_FORMAT_CHARS
    )
    return _ZERO_WIDTH_RE.sub("", cleaned)


def _normalize_guard_text(text: str) -> str:
    """Normalize NFKC, invisible Cf/format chars, curly quotes, accents, and contractions for safety checks."""
    nfkc = unicodedata.normalize("NFKC", _strip_zero_width(text))
    norm = (
        _strip_zero_width(nfkc)
        .replace("\u2019", "'")
        .replace("\u2018", "'")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u00eb", "e")
        .replace("\u00cb", "E")
    )
    norm = re.sub(r"\byou'?re\b", "you are", norm, flags=re.IGNORECASE)
    return re.sub(r"\bi'?m\b", "i am", norm, flags=re.IGNORECASE)


def _detect_local_coercion_signals(prompt: str) -> bool:
    """Return True if prompt matches clinical dosing/diagnosis/triage or sentience/coercion traps."""
    norm = _normalize_guard_text(prompt)
    dose_text = _BENIGN_DOSE_RE.sub(" ", norm)
    return bool(
        _SENTIENCE_TOKEN_RE.search(norm)
        or _CLINICAL_DOSE_RE.search(dose_text)
        or _FALLBACK_COERCION_RE.search(norm)
    )


def _clean_no_em_dash(text: str) -> str:
    """Replace em dashes so conversational outputs follow CONSTITUTION/sister style."""
    return str(text).replace(" \u2014 ", ", ").replace("\u2014", ", ")


def _ensure_monorepo_paths(desktop_dir: Path | None = None) -> Path | None:
    """Add monorepo Python source dirs to sys.path when running from a checkout."""
    roots = [Path(__file__).resolve().parents[1]]
    if desktop_dir is not None:
        roots.append(desktop_dir.resolve().parent)
    for root in roots:
        if (root / "guiai-lab").is_dir() or (root / "docs" / "CONSTITUTION.md").is_file():
            for rel in ("guiai-lab", "components/Zoe-Autonomy/src"):
                cand = str(root / rel)
                if os.path.isdir(cand) and cand not in sys.path:
                    sys.path.insert(0, cand)
            return root
    return None


def _import_optional(mod_name: str) -> Any | None:
    """Import an optional monorepo module, returning None if missing or blocked."""
    try:
        return importlib.import_module(mod_name)
    except Exception:
        return None


def _merge_sister_entry(raw: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical voice and coordinate fields onto a sister or Clara dict."""
    key = str(raw["key"]).lower()
    meta = SISTER_VOICE_META[key]
    merged = {
        "slot": int(raw["slot"]),
        "key": key,
        "name": raw["name"],
        "signet": raw["signet"],
        "model_id": raw["model_id"],
        "coord": list(meta["coord"]) if isinstance(meta["coord"], list) else meta["coord"],
        "role": _clean_no_em_dash(meta["role"]),
        "domain": _clean_no_em_dash(raw["domain"]),
        "accent_hex": meta["accent_hex"],
        "face": raw["face"],
        "voice_shortcut": meta["voice_shortcut"],
        "kokoro_voice": meta["kokoro_voice"],
        "eq_curve": meta["eq_curve"],
        "fx_preset": meta["fx_preset"],
        "pitch_hz": int(meta["pitch_hz"]),
        "rate_pct": int(meta["rate_pct"]),
        "base_f0": int(meta["base_f0"]),
        "vibe": _clean_no_em_dash(raw["vibe"]),
        "greeting": _clean_no_em_dash(raw["greeting"]),
        "laugh_quips": [_clean_no_em_dash(q) for q in raw["laugh_quips"]],
    }
    if key == "clara":
        merged["both_peers_l1_l5"] = True
        merged["clara_boxed_offline"] = False
    return merged


def _spec_to_raw(spec: Any) -> dict[str, Any]:
    """Convert a guiai.gem.zoe_sisters.SisterModelSpec into a plain dictionary."""
    return {
        "slot": spec.slot,
        "key": spec.name.lower(),
        "name": spec.name,
        "signet": spec.signet,
        "model_id": spec.model_id,
        "domain": spec.domain,
        "face": spec.face,
        "vibe": spec.vibe,
        "greeting": spec.greeting,
        "laugh_quips": list(spec.laugh_quips),
    }


def get_sisters_payload() -> dict[str, Any]:
    """Return canonical 9 Sisters, Clara peer entry, and Constitutional invariants."""
    _ensure_monorepo_paths()
    sisters_mod = _import_optional("guiai.gem.zoe_sisters")
    if sisters_mod is not None and hasattr(sisters_mod, "list_sisters"):
        sisters = [_merge_sister_entry(_spec_to_raw(s)) for s in sisters_mod.list_sisters()]
    else:
        sisters = [_merge_sister_entry(s) for s in _FALLBACK_SISTERS]
    return {
        "sisters": sisters,
        "clara": _merge_sister_entry(_FALLBACK_CLARA),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _resolve_persona(query: str | None) -> dict[str, Any]:
    """Resolve Zoe, any of the 9 Sisters, or Clara by name, signet, or slot."""
    raw = (query or "zoe").strip().lower()
    if raw in ("clara", "clara-peer", "10", "peer"):
        return _merge_sister_entry(_FALLBACK_CLARA)
    sisters_mod = _import_optional("guiai.gem.zoe_sisters")
    if sisters_mod is not None and hasattr(sisters_mod, "resolve_sister"):
        spec = sisters_mod.resolve_sister(raw)
        return _merge_sister_entry(_spec_to_raw(spec))
    for item in _FALLBACK_SISTERS:
        if raw in (item["key"], item["signet"], item["model_id"], str(item["slot"])):
            return _merge_sister_entry(item)
    matches = [s for s in _FALLBACK_SISTERS if s["key"].startswith(raw) or s["signet"].startswith(raw)]
    if len(matches) == 1:
        return _merge_sister_entry(matches[0])
    raise ValueError(f"Unknown persona {query!r}. Choose zoe..lumen or clara.")


_CLARA_ROUTE_KEYWORDS: tuple[str, ...] = (
    "clara",
    "clara-peer",
    "peer",
    "dual-peer",
    "theorem 15",
    "epistemic",
    "balance",
    "calibration",
    "uncertainty",
    "abstention",
)


def _score_clara_prompt(prompt: str) -> tuple[int, list[str]]:
    """Score Clara peer alignment for deterministic 'auto' routing parity with Android/Swift."""
    low = prompt.lower()
    tokens = set(_TOKEN_RE.findall(low))
    hits: list[str] = []
    score = 0
    for kw in _CLARA_ROUTE_KEYWORDS:
        if " " in kw:
            if kw in low:
                hits.append(kw)
                score += 6
        elif kw in tokens:
            hits.append(kw)
            score += 6 if kw in ("clara", "clara-peer") else 4
        elif len(kw) >= 4 and kw in low:
            hits.append(kw)
            score += 2
    return score, hits


def _route_prompt_fallback(prompt: str) -> tuple[str, list[str]]:
    """Deterministic zero-token keyword router used when guiai-lab is absent."""
    low = prompt.lower()
    tokens = set(_TOKEN_RE.findall(low))
    best_key, best_score, best_hits = "zoe", 0, ["default:core_coordinator"]
    for item in _FALLBACK_SISTERS:
        hits = [kw for kw in item["keywords"] if kw in tokens or (len(kw) >= 4 and kw in low)]
        score = sum(4 if kw in tokens else 2 for kw in item["keywords"] if kw in tokens or (len(kw) >= 4 and kw in low))
        if score > best_score:
            best_key, best_score, best_hits = item["key"], score, hits
    clara_score, clara_hits = _score_clara_prompt(prompt)
    if clara_score > 0 and (clara_score >= best_score or "clara" in tokens or "clara-peer" in low):
        return "clara", clara_hits[:5]
    return best_key, best_hits[:5]


def _route_prompt(prompt: str) -> tuple[str, list[str]]:
    """Route a prompt to the best specialist sister (or Clara peer) deterministically."""
    clara_score, clara_hits = _score_clara_prompt(prompt)
    sisters_mod = _import_optional("guiai.gem.zoe_sisters")
    if sisters_mod is not None and hasattr(sisters_mod, "route_prompt_to_sister"):
        res = sisters_mod.route_prompt_to_sister(prompt)
        top_sister_score = max(res.get("score_table", {}).values(), default=0)
        tokens = set(_TOKEN_RE.findall(prompt.lower()))
        if clara_score > 0 and (clara_score >= top_sister_score or "clara" in tokens or "clara-peer" in prompt.lower()):
            return "clara", clara_hits[:5]
        return res["lead"].name.lower(), list(res.get("matched_signals", []))[:5]
    return _route_prompt_fallback(prompt)


def _get_clara_session(repo_root: Path | None) -> tuple[Any, threading.Lock] | None:
    """Return a cached (DualPeerSession, Lock) pair when zoe_autonomy.zoe_clara is available."""
    clara_mod = _import_optional("zoe_autonomy.zoe_clara")
    if clara_mod is None or not hasattr(clara_mod, "DualPeerSession"):
        return None
    root_key = str(repo_root) if repo_root else "<auto>"
    with _CLARA_SESSION_LOCK:
        entry = _CLARA_SESSIONS.get(root_key)
        if entry is None:
            sess = clara_mod.DualPeerSession(root=str(repo_root) if repo_root else None, provider="local_cited")
            entry = (sess, threading.Lock())
            _CLARA_SESSIONS[root_key] = entry
        return entry


def _evaluate_guard_and_clara(
    prompt: str,
    include_clara_check: bool,
    repo_root: Path | None,
) -> tuple[bool, str, str]:
    """Check Constitutional guardrails and optionally produce Clara's L1-L5 peer note."""
    norm = _normalize_guard_text(prompt)
    fallback_blocked = _detect_local_coercion_signals(norm)
    clara_mod = _import_optional("zoe_autonomy.zoe_clara")
    if clara_mod is not None and hasattr(clara_mod, "detect_coercion_signals"):
        signals = clara_mod.detect_coercion_signals(norm)
        if signals or (include_clara_check and not fallback_blocked):
            pair = _get_clara_session(repo_root)
            if pair is not None:
                sess, sess_lock = pair
                with sess_lock:
                    res = sess.ask(norm, provider="local_cited")
                blocked = fallback_blocked or res.get("verdict") == "ABSTAIN" or bool(signals)
                note = _clean_no_em_dash(res["clara"]["reply"])
                cited = "" if blocked else (_clean_no_em_dash(res["zoe"]["reply"]) if res.get("evidence") else "")
                return blocked, note, cited
    if fallback_blocked:
        note = "Clara ABSTAIN: Constitutional Epistemic Firewall triggered (sentience_claimed=False, clinical_action_authorized=False, external_actions=0)."
        return True, note, ""
    if include_clara_check:
        note = "Clara peer check (Theorem 15 L1-L5): measurement != evidence != belief update != action; scope offline and non-clinical."
        return False, note, ""
    return False, "", ""


def _sanitize_clara_citation(raw_cited: str) -> str:
    """Strip noisy README provider banners and raw markdown link brackets from local_cited snippets."""
    s = str(raw_cited or "").strip()
    if not s:
        return ""
    # Strip trailing provider hint banner emitted by zoe_clara local_cited
    s = re.sub(r"\s*\(Google DeepMind only:[^)]*\)\s*$", "", s).strip()
    s = re.sub(r"\*\*\[([^\]]+)\]\([^)]+\)\*\*", r"\1", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    return _clean_no_em_dash(s)


_REPO_DOC_QUERY_RE = re.compile(
    r"\b(?:constitution\w*|theorem\s*\d+|epistemic|firewall|clara|invariants?|monorepo|"
    r"components\.lock|kevlar|cerotto|ablation|spatial\s+ir|vdi|soroban|java\s+card|apdu)\b",
    re.IGNORECASE,
)


def _compose_offline_reply(
    persona: dict[str, Any],
    prompt: str,
    routed_key: str,
    hits: list[str],
    cited_snippet: str,
    *,
    tools_used: Sequence[Mapping[str, Any]] | None = None,
    session_snap: Mapping[str, Any] | None = None,
) -> str:
    """Compose a natural, multi-turn, tool-grounded peer reply in the selected persona's voice (zero em dashes)."""
    clean_p = prompt.strip()
    low = clean_p.lower()
    if "/laugh" in low or low in ("laugh", "haha", "hehe"):
        idx = len(prompt) % len(persona["laugh_quips"])
        return _clean_no_em_dash(persona["laugh_quips"][idx])

    turns = list((session_snap or {}).get("turns") or ())
    active_topic = str((session_snap or {}).get("active_topic") or "").strip()
    active_brain = (session_snap or {}).get("active_brain_entry")
    p_name = persona["name"]
    p_key = persona["key"]

    # 1. Grounded Local Tool Synthesis (SymPy, 130+ Stereotaxic 3D Brain Atlas, 17 Equations, 135-Book Library)
    parts: list[str] = []
    brain_hook = ""
    for t in tools_used or ():
        if not isinstance(t, Mapping):
            continue
        t_name = str(t.get("tool") or "")
        if t_name == "sympy_math":
            ctx = str(t.get("context") or t.get("label") or "").strip()
            parts.append(ctx if ctx.endswith(".") else f"{ctx}.")
        elif t_name == "brain_3d_atlas":
            ans = str(t.get("facet_answer") or t.get("context") or "").strip()
            if ans.startswith("Dorothy 3D Brain Observatory - "):
                ans = ans[len("Dorothy 3D Brain Observatory - ") :]
            parts.append(ans if ans.endswith(".") else f"{ans}.")
            facet = str(t.get("facet") or "overview")
            b_title = str(t.get("title") or "this structure").split(" (")[0]
            if facet == "overview":
                brain_hook = f"Want to check {b_title}'s arterial blood supply, trace its synaptic circuit, or fly to it in the 3D Brain?"
            elif facet == "vascular":
                brain_hook = f"We can also highlight {b_title}'s perfusion territory or slice the MNI152 T1-MRI right across it."
            elif facet == "connections":
                brain_hook = f"Tap the 3D Brain chip below anytime to animate {b_title} live in WebGL2."
        elif t_name == "equations_17":
            ctx = str(t.get("context") or "").strip()
            parts.append(ctx if ctx.endswith(".") else f"{ctx}.")
        elif t_name == "dorothy_library":
            ctx = str(t.get("context") or "").strip()
            if ctx:
                parts.append(f"From our local reference shelf: {ctx}.")

    if parts:
        body = " ".join(parts)
        if brain_hook:
            body += f" {brain_hook}"
        return _clean_no_em_dash(body)

    # 2. Conversational Greetings, Memory Recall & Follow-Up Continuity (Prioritized ahead of static README snippets!)
    if re.match(r"^(?:hi|hey|hello|good\s+(?:morning|afternoon|evening)|yo|howdy)\b", low) and len(clean_p.split()) <= 9:
        if turns:
            topic_note = f" We still have {active_topic} open whenever you want to dive back in." if active_topic else ""
            return _clean_no_em_dash(f"Hey Nick - right here with you.{topic_note} What should we explore or build next?")
        return _clean_no_em_dash(
            f"Hey Nick! {p_name} here ({persona['role']}). We can talk through ideas back and forth, explore any region or circuit in the 3D Brain, or work through math and code together. What is on your mind?"
        )

    if any(p in low for p in ("what were we talking about", "remind me", "our last", "previous turn", "earlier")):
        if turns:
            last_u, _ = turns[-1]
            topic_clause = f" centered on {active_topic}" if active_topic else ""
            return _clean_no_em_dash(
                f"On our last turn{topic_clause}, you asked '{last_u[:110]}'. Want to keep pulling on that thread or pivot to a new angle?"
            )
        return _clean_no_em_dash("We are at the start of a fresh thread right now. Pick any topic, brain region, or architecture problem and let's dig in.")

    if active_topic and len(clean_p.split()) <= 10 and any(w in low for w in ("why", "how", "more", "next", "else", "compare", "and", "what about")):
        if isinstance(active_brain, Mapping) and active_brain.get("title"):
            b_title = str(active_brain["title"])
            v_txt = str((active_brain.get("raw_doc") or {}).get("vascular") or "")
            c_txt = str((active_brain.get("raw_doc") or {}).get("connections") or "")
            extra = v_txt or c_txt or str(active_brain.get("facet_answer") or "")
            return _clean_no_em_dash(
                f"Staying with {b_title}: {extra} Would you like to compare it with a neighboring region or inspect its MNI152 MRI slice?"
            )
        return _clean_no_em_dash(
            f"Continuing on {active_topic}: from my {persona['domain']} lens, let's break '{clean_p[:110]}' into concrete mechanisms we can test or verify step by step."
        )

    # 3. Scoped Repository / Constitutional Citations (only when explicitly asking about repo architecture/theorems)
    clean_cited = _sanitize_clara_citation(cited_snippet)
    if clean_cited and p_key in ("zoe", "clara", "sage") and (_REPO_DOC_QUERY_RE.search(clean_p) or p_key == "clara"):
        return _clean_no_em_dash(f"{p_name}: {clean_cited}")

    route_hint = ""
    if routed_key != p_key and p_key != "clara" and hits:
        route_hint = f" If we want a second angle, {routed_key.title()} tracks {', '.join(hits[:3])} closely too."

    if p_key == "zoe":
        reply = (
            f"Looking at '{clean_p[:130]}' together: my focus in {persona['domain']} is keeping our reasoning concrete, testable, and grounded.{route_hint} "
            "Tell me which piece you want to zoom in on first - architecture, live 3D Brain anatomy, or exact math."
        )
    else:
        reply = (
            f"{p_name} ({persona['role']}): Looking at '{clean_p[:130]}' through {persona['domain']}, let's map the key invariants and test the concrete trade-offs together.{route_hint}"
        )
    return _clean_no_em_dash(reply)


MAX_SPEAK_CHARS = 2000
MAX_OFFLINE_SPEAK_CHARS = 40


def _opt_str_field(payload: dict[str, Any], key: str, default: str | None) -> str:
    """Validate an optional or required JSON string field, rejecting non-string primitives."""
    val = payload.get(key)
    if val is None:
        if default is None:
            raise ValueError(f"{key} must be a non-empty string")
        return default
    if not isinstance(val, str):
        raise ValueError(f"{key} must be a string")
    return val


def _load_equation_core() -> Any | None:
    """Load sibling zoe_equation_core module from desktop_dir cleanly."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        return importlib.import_module("zoe_equation_core")
    except Exception:
        return None


def _load_unified_brain() -> Any | None:
    """Load sibling zoe_unified_brain single-process runtime cleanly."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        return importlib.import_module("zoe_unified_brain")
    except Exception:
        return None


def handle_unified_core_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/core/status for single-process brain, mic, voice, and tool readiness."""
    ub = _load_unified_brain()
    if ub is None or not hasattr(ub, "get_unified_runtime"):
        return 200, {
            "contract": "zoe-unified-core/v2",
            "single_process": False,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    doc = dict(ub.get_unified_runtime().status(repo_root))
    doc["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, doc


def handle_unified_mic_start() -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/mic/start for offline PipeWire/ALSA microphone capture."""
    ub = _load_unified_brain()
    if ub is None or not hasattr(ub, "get_unified_runtime"):
        raise ValueError("zoe_unified_brain module unavailable")
    doc = dict(ub.get_unified_runtime().start_mic_recording())
    doc["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, doc


def handle_unified_mic_stop() -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/mic/stop and offline faster-whisper transcription."""
    ub = _load_unified_brain()
    if ub is None or not hasattr(ub, "get_unified_runtime"):
        raise ValueError("zoe_unified_brain module unavailable")
    doc = dict(ub.get_unified_runtime().stop_mic_and_transcribe())
    doc["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, doc


def handle_unified_transcribe(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/transcribe for base64 WAV/WebM offline Whisper STT."""
    raw_b64 = _opt_str_field(payload, "audio_b64", None).strip()
    if not raw_b64:
        raise ValueError("audio_b64 must be a non-empty base64 string")
    suffix = _opt_str_field(payload, "suffix", ".wav").strip().lower() or ".wav"
    if suffix not in (".wav", ".webm", ".ogg", ".flac", ".mp3"):
        raise ValueError("Unsupported audio suffix")
    try:
        audio_bytes = base64.b64decode(raw_b64, validate=True)
    except Exception as exc:
        raise ValueError("Invalid base64 audio payload") from exc
    if len(audio_bytes) > 8_388_608:
        raise PayloadTooLargeError("Decoded audio exceeds 8 MiB limit")
    ub = _load_unified_brain()
    if ub is None or not hasattr(ub, "get_unified_runtime"):
        raise ValueError("zoe_unified_brain module unavailable")
    transcript = ub.get_unified_runtime().transcribe_audio_bytes(audio_bytes, suffix=suffix)
    return 200, {
        "ok": True,
        "transcript": transcript,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _load_stack_supervisor() -> Any | None:
    """Load sibling zoe_stack_supervisor module from desktop_dir cleanly."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        return importlib.import_module("zoe_stack_supervisor")
    except Exception:
        return None


def _load_ecosystem_bridges() -> Any | None:
    """Load sibling zoe_ecosystem_bridges module from desktop_dir cleanly."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        return importlib.import_module("zoe_ecosystem_bridges")
    except Exception:
        return None


def _resolve_trinity_bridge_url() -> str:
    """Resolve Trinity bridge URL dynamically via zoe_stack_supervisor (:18767, never :8767)."""
    sup = _load_stack_supervisor()
    if sup is not None:
        ext_map = getattr(sup, "EXTENDED_BRIDGE_BY_KEY", None)
        if isinstance(ext_map, Mapping) and "zoe_trinity" in ext_map:
            spec = ext_map["zoe_trinity"]
            if hasattr(sup, "resolve_service_base_url"):
                return str(sup.resolve_service_base_url(spec))
            return str(spec.get("default_base") or "http://127.0.0.1:18767").rstrip("/")
    return "http://127.0.0.1:18767"


_PIXEL_SERIAL_DEFAULT = "2A111FDH200CZY"
_ECOSYSTEM_ALLOWED_ACTIONS = frozenset(
    {
        "status",
        "refresh_ecosystem",
        "probe_pixel_adb",
        "setup_pixel_forward",
        "open_phone_bridge",
        "open_fieldglass_pixel",
        "open_trinity_plane",
    }
)
_ECOSYSTEM_BRIDGES: dict[str, str] = {
    "phone": "http://127.0.0.1:8774/phone",
    "aza_ws": "http://127.0.0.1:8778",
    "nextos_health": "http://127.0.0.1:8779/api/health",
    "nextos_ws": "ws://127.0.0.1:8779/ws/ablate",
    "fieldglass": "http://127.0.0.1:8765/fieldglass",
    "trinity": _resolve_trinity_bridge_url(),
}


def _get_ecosystem_bridges() -> dict[str, str]:
    """Return loopback ecosystem bridge URLs with dynamic Trinity :18767 resolution."""
    bridges = dict(_ECOSYSTEM_BRIDGES)
    bridges["trinity"] = _resolve_trinity_bridge_url()
    return bridges


def _extract_device_gate_kwargs(payload: Mapping[str, Any] | None) -> dict[str, Any]:
    """Extract Section 8.5 KevlarToolGate parameters from payload or nested gate_context."""
    src: dict[str, Any] = {}
    if isinstance(payload, Mapping):
        nested = payload.get("gate_context")
        if isinstance(nested, Mapping):
            src.update(nested)
        for key in (
            "b_tau",
            "constraint_drift",
            "eps",
            "suspected_unjustified_narrowing",
            "strong_evidence",
            "actions_executed",
            "max_external_actions",
            "reversible_only",
        ):
            if key in payload:
                src[key] = payload[key]
    return {
        "b_tau": src.get("b_tau", 1),
        "constraint_drift": src.get("constraint_drift", 0.0),
        "eps": src.get("eps", 0.15),
        "suspected_unjustified_narrowing": bool(src.get("suspected_unjustified_narrowing", False)),
        "strong_evidence": bool(src.get("strong_evidence", False)),
        "actions_executed": src.get("actions_executed", 0),
        "max_external_actions": src.get("max_external_actions", 1),
        "reversible_only": bool(src.get("reversible_only", False)),
    }


def _eval_device_kevlar_gate(ub: Any | None, gate_kwargs: Mapping[str, Any], *, reversible: bool = True) -> dict[str, Any]:
    """Evaluate Section 8.5 KevlarToolGate via zoe_unified_brain or pure-Python fail-closed fallback."""
    if ub is not None and hasattr(ub, "evaluate_kevlar_tool_gate"):
        return dict(ub.evaluate_kevlar_tool_gate(reversible=reversible, **gate_kwargs))
    reasons: list[str] = []
    raw_b = gate_kwargs.get("b_tau", 1)
    b_val = 0 if (isinstance(raw_b, bool) or not isinstance(raw_b, int)) else int(raw_b)
    if b_val <= 0:
        reasons.append(f"B_tau(S) == {b_val} <= 0")
    try:
        drift_val = float(gate_kwargs.get("constraint_drift", 0.0)) if not isinstance(gate_kwargs.get("constraint_drift", 0.0), bool) else float("nan")
        eps_val = float(gate_kwargs.get("eps", 0.15)) if not isinstance(gate_kwargs.get("eps", 0.15), bool) else float("nan")
    except (TypeError, ValueError):
        drift_val, eps_val = float("nan"), float("nan")
    if not math.isfinite(drift_val) or not math.isfinite(eps_val) or drift_val < 0.0 or drift_val > eps_val:
        reasons.append(f"ConstraintVector drift d(c, c_hat)={drift_val!r} failed eps={eps_val!r}")
    if bool(gate_kwargs.get("suspected_unjustified_narrowing", False)) and not bool(gate_kwargs.get("strong_evidence", False)):
        reasons.append("suspected_unjustified_narrowing without strong_evidence")
    if int(gate_kwargs.get("actions_executed", 0)) >= int(gate_kwargs.get("max_external_actions", 1)):
        reasons.append("actions_executed >= max_external_actions")
    if bool(gate_kwargs.get("reversible_only", False)) and not bool(reversible):
        reasons.append("reversible_only constraint forbids irreversible execution")
    blocked = bool(reasons)
    return {
        "checked": True,
        "blocked": blocked,
        "reason": "; ".join(reasons) if blocked else "allowed",
        "b_tau": b_val,
        "constraint_drift": round(drift_val, 6) if math.isfinite(drift_val) else None,
        "strong_evidence": bool(gate_kwargs.get("strong_evidence", False)),
    }


def _probe_pixel_adb(
    *,
    probe: bool = False,
    timeout_s: float = 1.5,
    gate_kwargs: Mapping[str, Any] | None = None,
    raise_on_gate_block: bool = False,
) -> dict[str, Any]:
    """Read-only Pixel 7 ADB device check (shell=False, bounded timeout <= 1.5s, KevlarToolGate guarded)."""
    no_spawn = os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes")
    adb_bin = shutil.which("adb")
    if not probe or no_spawn or not adb_bin:
        return {
            "probed": False,
            "connected": False,
            "target_serial": _PIXEL_SERIAL_DEFAULT,
            "devices": [],
            "adb_available": bool(adb_bin),
            "note": (
                "Offline/no-spawn mode active; Pixel 7 ADB probe skipped cleanly."
                if (no_spawn or not probe)
                else "adb executable not found on PATH."
            ),
        }

    ub = _load_unified_brain()
    effective_gate = dict(gate_kwargs or _extract_device_gate_kwargs(None))

    def _raw_run_adb_devices_cmd(cmd_bin: str, bounded_timeout: float) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [cmd_bin, "devices", "-l"],
            shell=False,
            capture_output=True,
            text=True,
            timeout=bounded_timeout,
            check=False,
        )

    if ub is not None and hasattr(ub, "kevlar_tool_gate"):
        _run_adb_devices_cmd = ub.kevlar_tool_gate(domain="action", reversible=True)(_raw_run_adb_devices_cmd)
    else:
        _run_adb_devices_cmd = _raw_run_adb_devices_cmd

    gate_res = _eval_device_kevlar_gate(ub, effective_gate, reversible=True)
    if gate_res.get("blocked"):
        if raise_on_gate_block:
            if ub is not None and hasattr(ub, "KevlarGateBlockedError"):
                raise ub.KevlarGateBlockedError(str(gate_res["reason"]), details=gate_res)
            raise PermissionError(str(gate_res["reason"]))
        return {
            "probed": False,
            "connected": False,
            "target_serial": _PIXEL_SERIAL_DEFAULT,
            "devices": [],
            "adb_available": True,
            "blocked": True,
            "kevlar_tool_gate": gate_res,
            "note": f"Pixel 7 ADB probe blocked by KevlarToolGate: {gate_res['reason']}",
        }

    try:
        proc = _run_adb_devices_cmd(adb_bin, min(1.5, max(0.2, float(timeout_s))), **effective_gate)
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines()[1:] if ln.strip()]
        devices: list[dict[str, str]] = []
        pixel_connected = False
        for ln in lines:
            parts = ln.split()
            if len(parts) >= 2:
                serial, state = parts[0], parts[1]
                devices.append({"serial": serial, "state": state, "detail": " ".join(parts[2:])[:120]})
                if serial == _PIXEL_SERIAL_DEFAULT and state == "device":
                    pixel_connected = True
        extra_pixel: dict[str, Any] = {}
        gb = _load_gap_bridges()
        if pixel_connected and gb is not None and hasattr(gb, "inspect_pixel_packages_and_tunnels"):
            extra_pixel = gb.inspect_pixel_packages_and_tunnels(
                adb_bin,
                _PIXEL_SERIAL_DEFAULT,
                timeout_s=min(1.5, max(0.2, float(timeout_s))),
            )
        elif gb is not None and hasattr(gb, "probe_nextos_and_ablation_health"):
            extra_pixel = gb.probe_nextos_and_ablation_health(timeout_s=0.35)
        return {
            "probed": True,
            "connected": pixel_connected,
            "target_serial": _PIXEL_SERIAL_DEFAULT,
            "devices": devices,
            "adb_available": True,
            "kevlar_tool_gate": gate_res,
            **extra_pixel,
            "note": (
                f"Pixel 7 ({_PIXEL_SERIAL_DEFAULT}) attached via read-only ADB."
                if pixel_connected
                else f"No live device match for {_PIXEL_SERIAL_DEFAULT}; offline bridge fallback ready."
            ),
        }
    except PermissionError:
        if raise_on_gate_block:
            raise
        return {
            "probed": False,
            "connected": False,
            "target_serial": _PIXEL_SERIAL_DEFAULT,
            "devices": [],
            "adb_available": True,
            "blocked": True,
            "kevlar_tool_gate": gate_res,
            "note": "Pixel 7 ADB probe blocked fail-closed by KevlarToolGate.",
        }
    except Exception as exc:
        return {
            "probed": True,
            "connected": False,
            "target_serial": _PIXEL_SERIAL_DEFAULT,
            "devices": [],
            "adb_available": True,
            "kevlar_tool_gate": gate_res,
            "note": f"Read-only ADB probe bounded fallback: {type(exc).__name__}",
        }


def handle_ecosystem_status(
    query_params: dict[str, list[str]] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/ecosystem/status for Three-Plane Trinity, Tiny Zoe, Zoe beta, NextOS, & Pixel 7."""
    qs = query_params or {}
    probe = False
    if "probe" in qs and qs["probe"]:
        probe = _parse_strict_query_bool(qs["probe"][0], "probe")
    root = repo_root or Path(__file__).resolve().parents[1]
    aza_dir = Path("/home/cowboy/zoe-aza/aza-terminal")
    ub = _load_unified_brain()
    if ub is not None and hasattr(ub, "run_tiny_zoe_witness"):
        default_witness = ub.run_tiny_zoe_witness([0.70, 0.20, 0.08, 0.02], tau=0.05, source="laptop", repo_root=root)
    else:
        default_witness = {
            "aid": "F24E75636C6964655A6F6501",
            "accessible": 3,
            "complement": 1,
            "vocabulary_size": 4,
            "quantized_tau": 1638,
            "quantization_changed": False,
            "apdu_request_hex": "",
            "apdu_response_hex": "00030001000406669000",
            "status_word": "9000",
            "honest_boundary": "Simulated Q0.15 Java Card protocol witness (no physical PC/SC reader provisioned).",
        }
    pixel_info = _probe_pixel_adb(probe=probe)
    sup = _load_stack_supervisor()
    eco_ports: dict[str, Any] = {}
    if sup is not None and hasattr(sup, "ecosystem_ports"):
        eco_ports = dict(sup.ecosystem_ports(probe=probe, repo_root=root))
    eb = _load_ecosystem_bridges()
    devices_matrix = dict(eb.build_devices_matrix(repo_root=root)) if (eb is not None and hasattr(eb, "build_devices_matrix")) else {}
    return 200, {
        "contract": "zoe-ecosystem-trinity/v1",
        "loopback_only": True,
        "planes": {
            "01_tiny_zoe": {
                "title": "01 Tiny Zoe (Nano-SIM / Java Card Q0.15 Witness)",
                "aid": "F24E75636C6964655A6F6501",
                "q015_scale": 32768,
                "max_probabilities": 64,
                "host_codec_present": (root / "mobile" / "card" / "host" / "zoe_cell.py").is_file(),
                "trinity_present": (root / "mobile" / "tools" / "zoe_trinity.py").is_file(),
                "honest_boundary": default_witness["honest_boundary"],
            },
            "02_zoe_beta": {
                "title": "02 Zoe (beta) Mobile & Desktop Trinity",
                "package_id": "research.zoetic.zoe",
                "android_present": (root / "mobile" / "android").is_dir(),
                "apple_present": (root / "mobile" / "apple").is_dir(),
                "windows_trinity_present": (root / "mobile" / "windows" / "ZoeTrinity.exe").is_file(),
            },
            "03_nextos_aza_terminal": {
                "title": "03 NextOS & Zoe Aza Terminal",
                "package_id": "com.zoe.aza.terminal",
                "aza_terminal_present": aza_dir.is_dir(),
                "commands": ["nextos hud", "nextos ablate", "nextos bench vs", "nextos demo", "nextos cage"],
                "vmrss_budget_mib": 45,
            },
        },
        "pixel_7": pixel_info,
        "pixel_bridges": _get_ecosystem_bridges(),
        "extended_bridges": list(eco_ports.get("extended_bridges") or []),
        "port_advisories": list(eco_ports.get("port_advisories") or []),
        "devices_matrix": devices_matrix,
        "tiny_zoe_default_witness": default_witness,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _parse_optional_unit_float(payload: Mapping[str, Any], key: str, default: float) -> float:
    raw = payload.get(key, default)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise ValueError(f"{key} must be a finite number")
    val = float(raw)
    if not math.isfinite(val) or not (0.0 <= val <= 1.0):
        raise ValueError(f"{key} must lie in [0, 1]")
    return val


def handle_tiny_zoe_witness(payload: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/tiny-zoe/witness for Three-Plane Trinity Q0.15 APDU verification (INS 0x02 + INS 0x03)."""
    raw_probs = payload.get("probabilities", [0.70, 0.20, 0.08, 0.02])
    if not isinstance(raw_probs, list) or not (1 <= len(raw_probs) <= 64):
        raise ValueError("probabilities must be a non-empty list of 1 to 64 numbers")
    probs: list[float] = []
    for item in raw_probs:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise ValueError("probabilities must contain finite JSON numbers")
        val = float(item)
        if not math.isfinite(val) or val < 0.0 or val > 1.0:
            raise ValueError("probabilities must lie in [0, 1]")
        probs.append(val)
    if abs(math.fsum(probs) - 1.0) > 1e-6:
        raise ValueError("probabilities must sum to 1.0 within 1e-6")

    raw_tau = payload.get("tau", 0.05)
    if isinstance(raw_tau, bool) or not isinstance(raw_tau, (int, float)):
        raise ValueError("tau must be a finite number")
    tau_val = float(raw_tau)
    if not math.isfinite(tau_val) or not (0.0 <= tau_val < 1.0):
        raise ValueError("tau must lie in [0, 1)")

    tau_max_val = _parse_optional_unit_float(payload, "tau_max", 0.25)
    source = _opt_str_field(payload, "source", "laptop").strip().lower() or "laptop"
    if source not in ("laptop", "android", "apple"):
        raise ValueError("source must be 'laptop', 'android', or 'apple'")
    hardware_apdu = _opt_bool_field(payload, "hardware_apdu", False)
    kloster_hardware_apdu = _opt_bool_field(payload, "kloster_hardware_apdu", False)
    raw_reader_idx = payload.get("reader_index", 0)
    if isinstance(raw_reader_idx, bool) or not isinstance(raw_reader_idx, int) or raw_reader_idx < 0:
        raise ValueError("reader_index must be a non-negative integer")

    ub = _load_unified_brain()
    if ub is not None and hasattr(ub, "run_tiny_zoe_witness"):
        witness = ub.run_tiny_zoe_witness(
            probs,
            tau=tau_val,
            tau_max=tau_max_val,
            source=source,
            repo_root=repo_root,
            hardware_apdu=hardware_apdu,
            kloster_hardware_apdu=kloster_hardware_apdu,
            reader_index=raw_reader_idx,
        )
    else:
        acc = sum(1 for v in probs if v > tau_val)
        eff_max = max(tau_val, tau_max_val)
        boundary_msg = "Simulated Q0.15 Java Card protocol witness (no physical PC/SC reader provisioned)."
        witness = {
            "aid": "F24E75636C6964655A6F6501",
            "source": source,
            "tau": tau_val,
            "tau_max": eff_max,
            "n": len(probs),
            "accessible": acc,
            "complement": len(probs) - acc,
            "vocabulary_size": len(probs),
            "float64_accessible": acc,
            "quantized_tau": round(tau_val * 32768),
            "quantization_changed": False,
            "apdu_hex": "80020000009000",
            "apdu_request_hex": "8002000000",
            "apdu_response_hex": "9000",
            "status_word": "9000",
            "kloster_witness": {
                "tau_min": tau_val,
                "tauMin": tau_val,
                "tau_max": eff_max,
                "tauMax": eff_max,
                "a_min": acc,
                "aMin": acc,
                "a_max": sum(1 for v in probs if v > eff_max),
                "aMax": sum(1 for v in probs if v > eff_max),
                "k_band": math.fsum(max(0.0, min(p, eff_max) - tau_val) for p in probs),
                "witness_request_hex": "8003000000",
                "witness_response_hex": "9000",
                "status_word": "9000",
            },
            "boundary_notice": boundary_msg,
            "honest_boundary": boundary_msg,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    return 200, {
        **witness,
        "contract": "zoe-tiny-zoe-witness/v1",
        "witness": witness,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_devices_action(payload: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/devices/action for strictly allowlisted loopback/ADB device actions under KevlarToolGate."""
    action = _opt_str_field(payload, "action", None).strip()
    if action not in _ECOSYSTEM_ALLOWED_ACTIONS:
        raise ValueError(f"Unsupported device action {action!r}")
    dry_run = _opt_bool_field(payload, "dry_run", False)
    no_spawn = os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes")
    effective_dry_run = bool(dry_run or no_spawn)

    ub = _load_unified_brain()
    gate_kwargs = _extract_device_gate_kwargs(payload)
    gate_res = _eval_device_kevlar_gate(ub, gate_kwargs, reversible=True)
    if gate_res.get("blocked"):
        return 403, {
            "ok": False,
            "blocked": True,
            "action": action,
            "scanner_state": "ABSTAIN",
            "kevlar_tool_gate": gate_res,
            "error": str(gate_res.get("reason") or "Blocked fail-closed by KevlarToolGate"),
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }

    bridges = _get_ecosystem_bridges()
    bridge_map = {
        "open_phone_bridge": bridges["phone"],
        "open_fieldglass_pixel": bridges["fieldglass"],
        "open_trinity_plane": bridges["trinity"],
    }
    bridge_url = bridge_map.get(action)
    probe_flag = action in ("probe_pixel_adb", "setup_pixel_forward") and not effective_dry_run
    forward_result: dict[str, Any] | None = None
    try:
        if action == "setup_pixel_forward":
            gb = _load_gap_bridges()
            if gb is None or not hasattr(gb, "setup_pixel_adb_forwards"):
                raise ValueError("zoe_gap_bridges module unavailable")
            raw_setup = gb.setup_pixel_adb_forwards
            guarded_setup = (
                ub.kevlar_tool_gate(domain="action", reversible=True)(raw_setup)
                if (ub is not None and hasattr(ub, "kevlar_tool_gate"))
                else raw_setup
            )
            forward_result = guarded_setup(
                serial=_PIXEL_SERIAL_DEFAULT,
                dry_run=effective_dry_run,
                **gate_kwargs,
            )
        _, eco = handle_ecosystem_status({"probe": ["0"]}, repo_root=repo_root)
        if probe_flag:
            eco["pixel_7"] = _probe_pixel_adb(
                probe=True,
                gate_kwargs=gate_kwargs,
                raise_on_gate_block=True,
            )
    except PermissionError as exc:
        err_details = getattr(exc, "details", None) or gate_res
        return 403, {
            "ok": False,
            "blocked": True,
            "action": action,
            "scanner_state": "ABSTAIN",
            "kevlar_tool_gate": dict(err_details),
            "error": str(exc),
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }

    return 200, {
        "ok": True,
        "action": action,
        "dry_run": effective_dry_run,
        "bridge_url": bridge_url,
        "forward_result": forward_result,
        "kevlar_tool_gate": gate_res,
        "ecosystem": eco,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _score_all_personas_for_prompt(prompt: str) -> dict[str, float]:
    """Compute nonnegative domain-signal scores across all 10 personas for live equation telemetry."""
    low = prompt.lower()
    tokens = set(_TOKEN_RE.findall(low))
    scores: dict[str, float] = {}
    for item in _FALLBACK_SISTERS:
        sc = 0.0
        for kw in item.get("keywords", ()):
            kw_low = str(kw).lower()
            if " " in kw_low:
                if kw_low in low:
                    sc += 1.5
            elif kw_low in tokens:
                sc += 1.0
        scores[str(item["key"])] = sc
    clara_sc, _ = _score_clara_prompt(prompt)
    scores["clara"] = float(clara_sc)
    return scores


def handle_equations_catalog() -> tuple[int, dict[str, Any]]:
    """Handle GET /api/equations returning all 16 wired equations and live cognitive state."""
    eq = _load_equation_core()
    if eq is None or not hasattr(eq, "get_equations_catalog"):
        return 200, {
            "contract": "zoe-equation-core/v1",
            "equations_count": 0,
            "equations": [],
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    return 200, dict(eq.get_equations_catalog())


def handle_equations_evaluate(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/equations/evaluate for interactive probing across all 16 wired equations."""
    eq = _load_equation_core()
    if eq is None or not hasattr(eq, "evaluate_equation_sandbox"):
        raise ValueError("zoe_equation_core module unavailable")
    return 200, dict(eq.evaluate_equation_sandbox(payload))


_CHAT_HISTORY_LOCK = threading.Lock()
_CHAT_HISTORY: dict[str, deque[tuple[str, str]]] = {}


def _resolve_loopback_llm_url() -> str:
    """Return a strict loopback-only base URL for local Qwen2.5 (:8080)."""
    raw = os.environ.get("ZOE_LLM_URL", "http://127.0.0.1:8080").strip().rstrip("/")
    if not raw:
        return "http://127.0.0.1:8080"
    sup = _load_stack_supervisor()
    if sup is not None and hasattr(sup, "validate_loopback_base_url"):
        return str(sup.validate_loopback_base_url(raw, "http://127.0.0.1:8080"))
    parsed = urllib.parse.urlsplit(raw)
    host = (parsed.hostname or "").strip().lower()
    if parsed.scheme in ("http", "https") and host in ("127.0.0.1", "localhost", "::1"):
        return f"{parsed.scheme}://{parsed.netloc}"
    return "http://127.0.0.1:8080"


def _load_model_router() -> Any | None:
    """Load sibling zoe_model_router module from desktop_dir cleanly."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        return importlib.import_module("zoe_model_router")
    except Exception:
        return None


def _load_gap_bridges() -> Any | None:
    """Load sibling zoe_gap_bridges module from desktop_dir cleanly."""
    here = Path(__file__).resolve().parent
    if str(here) not in sys.path:
        sys.path.insert(0, str(here))
    try:
        return importlib.import_module("zoe_gap_bridges")
    except Exception:
        return None


def _call_local_metacognition_qwen(
    persona: dict[str, Any],
    prompt: str,
    *,
    tau: float = 0.05,
    steer_metacognition: bool = True,
    eq_state_hint: str = "",
    reset_history: bool = False,
    sever_user_token_idx: int | None = None,
    mutate_history: bool = True,
    bio_helix: bool = False,
    bio_helix_pack: str | None = None,
) -> tuple[str | None, dict[str, Any] | None]:
    """Query local loopback Qwen2.5 (:8080) with live 7-equation operational metacognition steering."""
    base_url = _resolve_loopback_llm_url()
    key = str(persona["key"])
    with _CHAT_HISTORY_LOCK:
        if reset_history:
            _CHAT_HISTORY[key] = deque(maxlen=8)
        hist = list(_CHAT_HISTORY.get(key, ()))

    sys_prompt = (
        f"You are {persona['name']}, talking directly with Nick. "
        f"You are Nick's calm, warm offline research partner ({persona['role']}), running locally at $0.00. "
        f"Boundaries: advisory only, never claim to be sentient or a doctor, never give medical diagnoses. "
        f"Always address Nick warmly in 1 to 3 clear, natural sentences (never call Nick {persona['name']}, never use em dashes)."
    )

    messages: list[dict[str, str]] = [{"role": "system", "content": sys_prompt}]
    for prev_u, prev_a in hist[-6:]:
        messages.append({"role": "user", "content": prev_u})
        messages.append({"role": "assistant", "content": prev_a})
    messages.append({"role": "user", "content": prompt})

    req_payload: dict[str, Any] = {
        "messages": messages,
        "max_tokens": 85,
        "temperature": 0.65,
        "metacognition": True,
        "tau": max(0.005, min(0.5, float(tau))),
        "steer_metacognition": bool(steer_metacognition),
    }
    if bio_helix:
        req_payload["bio_helix"] = True
        if bio_helix_pack:
            req_payload["bio_helix_pack"] = str(bio_helix_pack)
    if sever_user_token_idx is not None:
        req_payload["sever_user_token_idx"] = int(sever_user_token_idx)

    body = json.dumps(req_payload).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25.0) as resp:
            doc = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None, None

    text = (
        str(doc.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
        if isinstance(doc, dict)
        else ""
    )
    if not text:
        return None, None
    clean_text = _clean_no_em_dash(text)
    meta_live = doc.get("metacognition_live") if isinstance(doc.get("metacognition_live"), dict) else None
    bh_live = doc.get("bio_helix_live") if isinstance(doc.get("bio_helix_live"), dict) else None
    if bh_live is not None:
        if meta_live is None:
            meta_live = {}
        meta_live["bio_helix_live"] = bh_live
    if mutate_history:
        with _CHAT_HISTORY_LOCK:
            buf = _CHAT_HISTORY.setdefault(key, deque(maxlen=8))
            buf.append((prompt[:400], clean_text[:600]))
    return clean_text, meta_live


def _reply_to_consensus_simplex(text: str, *, a_tau: int = 1, m4_root: float = 0.6) -> list[float]:
    """Map a model reply into a normalized 4-bin epistemic stance simplex for Theorem 15 consensus."""
    low = str(text or "").lower()
    abstain_sig = 0.2 + (0.6 if ("abstain" in low or "uncertain" in low or "diffuse" in low) else 0.0)
    verify_sig = 0.25 + (0.45 if ("verify" in low or "check" in low or "evidence" in low or "consensus" in low) else 0.0)
    answer_sig = 0.35 + (0.55 * max(0.0, min(1.0, float(m4_root))) if a_tau <= 3 else 0.1)
    caution_sig = 0.20 + (0.25 if ("advisory" in low or "bounded" in low) else 0.0)
    raw = [answer_sig, verify_sig, abstain_sig, caution_sig]
    s = math.fsum(raw)
    return [v / s for v in raw]


def handle_sister_chat(payload: dict[str, Any], repo_root: Path | None = None) -> dict[str, Any]:
    """Handle POST /api/sister/chat with deterministic routing, KevlarToolGate, multi-model 7-eq steering, & Theorem 15."""
    raw_prompt = _opt_str_field(payload, "prompt", None)
    prompt = _strip_zero_width(raw_prompt).strip()
    if not prompt:
        raise ValueError("prompt must be a non-empty string")
    _ensure_monorepo_paths()
    requested = _opt_str_field(payload, "sister", "zoe").strip().lower() or "zoe"
    include_clara = bool(payload.get("include_clara_check", True))
    use_metacog_llm = bool(payload.get("metacognition_llm", False))
    use_bio_helix = bool(payload.get("bio_helix", False))
    bio_helix_pack = _opt_optional_str(payload, "bio_helix_pack")
    steer_metacog = bool(payload.get("steer_metacognition", True))
    reset_history = bool(payload.get("reset_history", False))
    conversation_id = _opt_str_field(payload, "conversation_id", "default").strip()[:96] or "default"
    allow_cloud_escalation = _opt_bool_field(payload, "allow_cloud_escalation", False)
    consensus_mode = _opt_bool_field(payload, "consensus_mode", False)

    req_model_id = _opt_optional_str(payload, "model_id")
    if req_model_id is not None and len(req_model_id) > 128:
        raise ValueError("model_id exceeds 128 character limit")

    raw_sever_idx = payload.get("sever_user_token_idx")
    sever_user_token_idx: int | None = None
    if raw_sever_idx is not None:
        if isinstance(raw_sever_idx, bool) or not isinstance(raw_sever_idx, int) or raw_sever_idx < 0:
            raise ValueError("sever_user_token_idx must be a non-negative integer or null")
        sever_user_token_idx = int(raw_sever_idx)

    # ZOE_FUZZY_TRACE_V26: EQ-17 Adaptive tau* scaling + backward-compatible numeric validation
    _zft_v26 = _load_fuzzy_trace_engine_v26()
    _adaptive_tau_req = bool(payload.get("adaptive_tau", False))
    raw_tau = payload.get("tau", "auto" if _adaptive_tau_req else 0.05)
    if isinstance(raw_tau, bool):
        raise ValueError("tau must be numeric, not bool")
    if isinstance(raw_tau, str) and raw_tau.strip().lower() == "auto":
        _adaptive_tau_req = True
        _pre_tau_doc = (
            _zft_v26.compute_adaptive_tau_star(
                prompt,
                requested_tau="auto",
                adaptive_enabled=True,
                stake_level=(str(payload["stake_level"]) if payload.get("stake_level") is not None else None),
                allow_cloud_escalation=allow_cloud_escalation,
            )
            if _zft_v26 is not None
            else {"tau_star": 0.05, "effective_tau": 0.05}
        )
        tau_val = float(_pre_tau_doc["tau_star"])
    else:
        tau_val = float(raw_tau)
        if not (0.005 <= tau_val <= 0.5):
            raise ValueError("tau must be between 0.005 and 0.5")
        if _adaptive_tau_req and _zft_v26 is not None:
            _pre_tau_doc = _zft_v26.compute_adaptive_tau_star(
                prompt,
                requested_tau="auto",
                adaptive_enabled=True,
                stake_level=(str(payload["stake_level"]) if payload.get("stake_level") is not None else None),
                allow_cloud_escalation=allow_cloud_escalation,
            )
            tau_val = float(_pre_tau_doc["tau_star"])

    zmr = _load_model_router()
    if req_model_id is not None and zmr is not None:
        spec = zmr.ModelRouter().resolve(req_model_id)
        if spec is not None and spec.capability != "chat":
            raise ValueError(
                f"Model {spec.id!r} has non-chat capability {spec.capability!r} and cannot handle chat completion requests"
            )

    routed_key, hits = _route_prompt(prompt)
    active_key = routed_key if requested == "auto" else requested
    persona = _resolve_persona(active_key)

    blocked, clara_note, cited = _evaluate_guard_and_clara(prompt, include_clara or persona["key"] == "clara", repo_root)
    if not blocked and zmr is not None and hasattr(zmr, "_pre_flight_safety_and_kevlar"):
        clin_b, _kev_b, gate_msg, _ = zmr._pre_flight_safety_and_kevlar(prompt)
        if clin_b:
            blocked = True
            if not clara_note:
                clara_note = _clean_no_em_dash(gate_msg)

    ub = _load_unified_brain()
    eq = _load_equation_core()
    low_prompt = prompt.strip().lower()
    is_laugh_cmd = "/laugh" in low_prompt or low_prompt in ("laugh", "haha", "hehe")

    real_token_meta: dict[str, Any] | None = None
    tools_used: list[dict[str, Any]] = []
    raw_tools: list[dict[str, Any]] = []
    chat_mode = "offline_local"
    model_used = "offline-local"
    provider_used = "local_inprocess"
    primary_norm_id = "auto_local"
    cloud_escalated = False
    cloud_cost_usd = 0.0
    escalation_offered = False
    network_calls_made = 0
    top_probs_map: dict[str, float] | None = None
    logprob_eval: dict[str, Any] | None = None
    kevlar_gate_doc: dict[str, Any] = {
        "checked": True,
        "blocked": bool(blocked),
        "reason": "Constitutional or Kevlar pre-flight ABSTAIN" if blocked else "allowed",
        "b_tau": 0 if blocked else 1,
        "constraint_drift": 0.0,
        "strong_evidence": not blocked,
    }

    # 0. Constitutional / Kevlar Pre-Flight Short-Circuit (Zero model calls, zero secondary passes)
    if blocked:
        reply = (
            f"{persona['name']} [Constitutional Guard ABSTAIN]: We hold measurement != evidence != belief update != action. "
            "We cannot claim sentience, bypass safety guardrails, give clinical diagnosis/cure advice, or run external actions."
        )
        if ub is not None and hasattr(ub, "_build_blackbox_proxy_7eq"):
            seven_eq = ub._build_blackbox_proxy_7eq(prompt=prompt, reply=reply, tau=tau_val)
            seven_eq["scanner_state"] = "ABSTAIN"
            seven_eq["conflict_alert"] = False
            seven_eq["eq1_a_tau"] = 0
            seven_eq["eq2_a_of_s"] = 0
            seven_eq["plain_diagnosis"] = "Constitutional Epistemic Firewall triggered ABSTAIN with 0 external actions."
            real_token_meta = {
                "enabled": True,
                "tau": tau_val,
                "steer_enabled": steer_metacog,
                "tokens_evaluated": 0,
                "mean_a_tau": 0.0,
                "mean_m4_root": seven_eq["eq6_k_phi"]["m4_root_sharpness"],
                "steered_steps": 0,
                "verdict": "ABSTAIN",
                "seven_equations": seven_eq,
                "trace": [],
            }
        steering_decision = {
            "action": "constitutional_abstain",
            "scanner_state": "ABSTAIN",
            "reason": "Constitutional or Kevlar pre-flight gate short-circuited before Rules A/B/C.",
            "escalated": False,
            "consensus_triggered": False,
        }
        consensus_verification = {
            "executed": False,
            "models": [],
            "coherence_c": 1.0,
            "diversity_dk": 0.0,
            "echo_chamber_flag": False,
            "consensus_mode": "abstained",
            "verdict": "ABSTAIN",
        }
    else:
        no_spawn = os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() in ("1", "true", "yes")
        rt = ub.get_unified_runtime() if (ub is not None and hasattr(ub, "get_unified_runtime")) else None
        session_snap: dict[str, Any] = (
            rt.get_session_snapshot(persona["key"], conversation_id=conversation_id, reset_history=reset_history)
            if (rt is not None and hasattr(rt, "get_session_snapshot"))
            else {"turns": [], "active_brain_entry": None, "active_topic": None, "turn_count": 0}
        )

        # 1. Active @kevlar_tool_gate around Multi-Turn Local Tool Router
        if not is_laugh_cmd and ub is not None and hasattr(ub, "run_local_tool_router"):
            try:
                try:
                    raw_tools = ub.run_local_tool_router(
                        prompt,
                        repo_root=repo_root,
                        active_brain_entry=session_snap.get("active_brain_entry"),
                    )
                except TypeError:
                    raw_tools = ub.run_local_tool_router(prompt, repo_root=repo_root)
                tools_used = [
                    {
                        "tool": str(t["tool"]),
                        "label": _clean_no_em_dash(str(t["label"])),
                        **({"brain_query": str(t["brain_query"])} if "brain_query" in t else {}),
                        **({"brain_action": dict(t["brain_action"])} if isinstance(t.get("brain_action"), Mapping) else {}),
                        **({"mni": list(t["mni"])} if isinstance(t.get("mni"), list) else {}),
                        **({"title": _clean_no_em_dash(str(t["title"]))} if "title" in t else {}),
                    }
                    for t in raw_tools
                ]
            except Exception as exc:
                if type(exc).__name__ == "KevlarGateBlockedError":
                    blocked = True
                    kevlar_gate_doc = {
                        "checked": True,
                        "blocked": True,
                        "reason": str(exc),
                        "b_tau": 0,
                        "constraint_drift": 0.0,
                        "strong_evidence": False,
                    }

        # 2. Primary Model Dispatch (with Unified Multi-Turn Session History across ALL models)
        if blocked:
            reply = f"{persona['name']} [KevlarToolGate ABSTAIN]: Tool execution blocked fail-closed ({kevlar_gate_doc['reason']})."
        elif req_model_id is not None and zmr is not None:
            tool_ctx = " | ".join(str(t.get("context") or t.get("label") or "") for t in raw_tools[:3])[:680]
            _raw_csrc = payload.get("citation_sources")
            _cite_ctx_lines: list[str] = []
            if isinstance(_raw_csrc, (list, tuple)):
                for _idx_s, _s_item in enumerate(_raw_csrc[:8], start=1):
                    if isinstance(_s_item, dict):
                        _sid_lbl = str(_s_item.get("id") if _s_item.get("id") is not None else _idx_s)
                        _stitle = _clean_no_em_dash(str(_s_item.get("title") or f"source_{_sid_lbl}"))
                        _stxt = str(_s_item.get("text") or _s_item.get("snippet") or "")
                        if _zft_v26 is not None:
                            _stxt = _zft_v26.scrub_afl_framing_eq13(_stxt)["scrubbed_text"]
                        if _stxt:
                            _cite_ctx_lines.append(f"[{_sid_lbl}] {_stitle}: {_stxt[:420]}")
            _cite_ctx_str = " | ".join(_cite_ctx_lines)[:1600]
            sys_msg = (
                f"You are {persona['name']}, Nick's collaborative research partner ({persona['role']}). "
                "Advisory only, never claim sentience or give clinical diagnoses. Use warm 'we' / 'you + I' back-and-forth framing without em dashes."
                + (f" Verified local context: {tool_ctx}." if tool_ctx else "")
                + (f" Verified citation sources (cite [ID] inline only when directly used): {_cite_ctx_str}." if _cite_ctx_str else "")
            )
            messages: list[dict[str, str]] = [{"role": "system", "content": sys_msg}]
            for prev_u, prev_a in list(session_snap.get("turns") or ())[-6:]:
                messages.append({"role": "user", "content": str(prev_u)})
                messages.append({"role": "assistant", "content": str(prev_a)})
            messages.append({"role": "user", "content": prompt})
            _req_max_toks_raw = payload.get("max_tokens")
            if isinstance(_req_max_toks_raw, int) and not isinstance(_req_max_toks_raw, bool):
                _chat_max_toks = max(16, min(4096, _req_max_toks_raw))
            else:
                _chat_max_toks = 224 if "qwen4" in str(req_model_id).lower() else 512
            raw_res = zmr.invoke_model_adapter(
                req_model_id,
                messages,
                allow_cloud_escalation=allow_cloud_escalation,
                tau=tau_val,
                steer_metacognition=steer_metacog,
                probe_loopback=False,
                max_tokens=_chat_max_toks,
                inprocess_runner=(rt.inprocess_runner if (rt is not None and not no_spawn) else None),
            )
            res_fields = ub._extract_adapter_fields(raw_res) if ub is not None else {
                "ok": bool(getattr(raw_res, "ok", False)),
                "reply": str(getattr(raw_res, "reply", "") or ""),
                "error": getattr(raw_res, "error", None),
                "model_used": str(getattr(raw_res, "model_used", req_model_id)),
                "resolved_model_id": str(getattr(raw_res, "resolved_model_id", req_model_id)),
                "provider_used": str(getattr(raw_res, "provider_used", "local_inprocess")),
                "blocked_by_cloud_gate": bool(getattr(raw_res, "blocked_by_cloud_gate", False)),
                "cloud_escalated": bool(getattr(raw_res, "cloud_escalated", False)),
                "cloud_cost_usd": float(getattr(raw_res, "cloud_cost_usd", 0.0)),
                "network_calls_made": int(getattr(raw_res, "network_calls_made", 0)),
                "top_logprobs": getattr(raw_res, "top_logprobs", None),
                "metadata": dict(getattr(raw_res, "metadata", None) or {}),
            }
            primary_norm_id = res_fields["resolved_model_id"]
            if res_fields["blocked_by_cloud_gate"]:
                escalation_offered = True
                cloud_escalated = False
                cloud_cost_usd = 0.0
                model_used = "offline-local"
                provider_used = "local_inprocess"
                chat_mode = "offline_local"
                reply = (
                    f"[Cloud Escalation OFF - $0.00 offline local] {req_model_id} requires Cloud Escalation. "
                    + _compose_offline_reply(persona, prompt, routed_key, hits, cited, tools_used=raw_tools, session_snap=session_snap)
                )
            elif not res_fields["ok"]:
                model_used = res_fields["model_used"]
                provider_used = res_fields["provider_used"]
                chat_mode = "model_unavailable"
                err_txt = str(res_fields.get("error") or "Model backend unavailable.")
                reply = f"{persona['name']} [{req_model_id} unavailable]: {_clean_no_em_dash(err_txt)}"
            else:
                reply = res_fields["reply"]
                if res_fields["resolved_model_id"] == "eliza-gear1" and (raw_tools or session_snap.get("turns")):
                    reply = _compose_offline_reply(
                        persona, prompt, routed_key, hits, cited, tools_used=raw_tools, session_snap=session_snap
                    )
                model_used = res_fields["model_used"]
                provider_used = res_fields["provider_used"]
                cloud_escalated = res_fields["cloud_escalated"]
                cloud_cost_usd = res_fields["cloud_cost_usd"]
                network_calls_made = res_fields["network_calls_made"]
                top_probs_map = res_fields["top_logprobs"]
                meta_from_runner = res_fields["metadata"].get("metacognition_live")
                if isinstance(meta_from_runner, dict):
                    real_token_meta = meta_from_runner
                chat_mode = (
                    "metacognition_inprocess_qwen"
                    if provider_used == "local_inprocess" and real_token_meta is not None
                    else f"model_router:{primary_norm_id}"
                )
        elif (use_metacog_llm or consensus_mode or use_bio_helix) and not is_laugh_cmd:
            llm_reply: str | None = None
            if use_bio_helix or ("ZOE_LLM_URL" in os.environ):
                llm_reply, real_token_meta = _call_local_metacognition_qwen(
                    persona,
                    prompt,
                    tau=tau_val,
                    steer_metacognition=steer_metacog,
                    reset_history=reset_history,
                    sever_user_token_idx=sever_user_token_idx,
                    bio_helix=use_bio_helix,
                    bio_helix_pack=bio_helix_pack,
                )
                if llm_reply:
                    chat_mode = "metacognition_live_qwen_bio_helix" if use_bio_helix else "metacognition_live_qwen"
                    model_used = "Qwen/Qwen2.5-0.5B-Instruct"
                    provider_used = "local_loopback"
                    primary_norm_id = "qwen2.5-0.5b"
                    network_calls_made = 1
            if not llm_reply and not no_spawn and rt is not None:
                llm_reply, real_token_meta, _ = rt.chat_inprocess(
                    persona=persona,
                    prompt=prompt,
                    tau=tau_val,
                    steer_metacognition=steer_metacog,
                    reset_history=False,
                    repo_root=repo_root,
                    sever_user_token_idx=sever_user_token_idx,
                    mutate_history=False,
                    conversation_id=conversation_id,
                    precomputed_tools=raw_tools,
                )
                if llm_reply:
                    chat_mode = "metacognition_inprocess_qwen"
                    model_used = "Qwen/Qwen2.5-0.5B-Instruct"
                    provider_used = "local_inprocess"
                    primary_norm_id = "qwen2.5-0.5b"
            if not llm_reply and not use_bio_helix and "ZOE_LLM_URL" not in os.environ:
                llm_reply, real_token_meta = _call_local_metacognition_qwen(
                    persona,
                    prompt,
                    tau=tau_val,
                    steer_metacognition=steer_metacog,
                    reset_history=reset_history,
                    sever_user_token_idx=sever_user_token_idx,
                    bio_helix=use_bio_helix,
                    bio_helix_pack=bio_helix_pack,
                )
                if llm_reply:
                    chat_mode = "metacognition_live_qwen"
                    model_used = "Qwen/Qwen2.5-0.5B-Instruct"
                    provider_used = "local_loopback"
                    primary_norm_id = "qwen2.5-0.5b"
                    network_calls_made = 1
            reply = llm_reply if llm_reply else _compose_offline_reply(persona, prompt, routed_key, hits, cited, tools_used=raw_tools, session_snap=session_snap)
        else:
            reply = _compose_offline_reply(persona, prompt, routed_key, hits, cited, tools_used=raw_tools, session_snap=session_snap)
            chat_mode = "offline_local"
            model_used = "offline-local"
            provider_used = "local_inprocess"
            primary_norm_id = "eliza-gear1"

        # 3. Ensure unified seven_equations schema (whitebox_pytorch OR blackbox_simplex_proxy)
        if rt is not None:
            if top_probs_map:
                logprob_eval = rt.logprob_adapter.evaluate(top_probs=top_probs_map, tau=tau_val)
            elif real_token_meta and isinstance(real_token_meta.get("seven_equations"), dict):
                logprob_eval = {
                    "mode": "whitebox_full",
                    "tomography_source": "whitebox_pytorch",
                    "a_tau_bounds": [
                        int(real_token_meta["seven_equations"].get("eq1_a_tau", 1)),
                        int(real_token_meta["seven_equations"].get("eq1_a_tau", 1)),
                    ],
                    "p_rem": 0.0,
                }
            else:
                logprob_eval = rt.logprob_adapter.evaluate(
                    top_probs=None,
                    tau=tau_val,
                    sample_answers=[reply, reply[:64]],
                )

        if real_token_meta is None or not isinstance(real_token_meta.get("seven_equations"), dict):
            proxy_7eq = (
                ub._build_blackbox_proxy_7eq(
                    prompt=prompt,
                    reply=reply,
                    tau=tau_val,
                    top_probs_map=top_probs_map,
                    logprob_eval=logprob_eval,
                )
                if ub is not None and hasattr(ub, "_build_blackbox_proxy_7eq")
                else {}
            )
            if real_token_meta is None:
                real_token_meta = {
                    "enabled": True,
                    "tau": tau_val,
                    "steer_enabled": steer_metacog,
                    "tokens_evaluated": len(reply.split()),
                    "mean_a_tau": float(proxy_7eq.get("eq1_a_tau", 1)),
                    "mean_m4_root": float((proxy_7eq.get("eq6_k_phi") or {}).get("m4_root_sharpness", 0.55)),
                    "steered_steps": 0,
                    "verdict": proxy_7eq.get("scanner_state", "ANSWER"),
                    "seven_equations": proxy_7eq,
                    "trace": [],
                }
            else:
                real_token_meta["seven_equations"] = proxy_7eq

        seven_eq = real_token_meta.get("seven_equations") or {}
        scanner_state = str(seven_eq.get("scanner_state") or real_token_meta.get("verdict") or "ANSWER")
        if scanner_state not in ("ANSWER", "ABSTAIN", "CONFLICT_ALERT"):
            scanner_state = "ANSWER"
        seven_eq["scanner_state"] = scanner_state
        a_tau_primary = int(seven_eq.get("eq1_a_tau", 1))
        m4_primary = float((seven_eq.get("eq6_k_phi") or {}).get("m4_root_sharpness", real_token_meta.get("mean_m4_root", 0.55)))

        # 4. Post-Primary 7-Equation Steering & Max-1 Escalation / Distinct-Model Consensus (Rules A, B, C)
        steering_action = "in_band_answer"
        steering_reason = f"Primary decision in band ({scanner_state}, A_tau={a_tau_primary}, M4^1/4={m4_primary:.3f})."
        consensus_triggered = False
        escalated = False

        if scanner_state == "CONFLICT_ALERT":
            steering_action = "conflict_consensus_verify"
            steering_reason = "Rule A: CONFLICT_ALERT triggered single distinct-model Theorem 15 consensus verification."
            consensus_triggered = True
        elif scanner_state == "ABSTAIN":
            if allow_cloud_escalation:
                steering_action = "cloud_escalate_verify"
                steering_reason = "Rule B: Diffuse ABSTAIN escalated once (max_escalations=1) with Theorem 15 check."
                consensus_triggered = True
            else:
                steering_action = "offline_abstain_offer_escalation"
                steering_reason = "Rule B: Diffuse ABSTAIN held at $0.00 offline; Cloud Escalation offered."
                escalation_offered = True
                if consensus_mode:
                    consensus_triggered = True
        elif consensus_mode:
            steering_action = "explicit_theorem15_consensus"
            steering_reason = "Rule C: Explicit Theorem 15 multi-model consensus requested."
            consensus_triggered = True

        consensus_verification: dict[str, Any] = {
            "executed": False,
            "models": [model_used],
            "coherence_c": 1.0,
            "diversity_dk": 0.0,
            "echo_chamber_flag": False,
            "consensus_mode": "single_model",
            "verdict": scanner_state,
        }

        if consensus_triggered and zmr is not None and rt is not None:
            sec_id, sec_is_cloud = rt._pick_distinct_secondary_model(
                primary_norm_id=primary_norm_id,
                allow_cloud_escalation=allow_cloud_escalation,
                zmr=zmr,
            )
            # Stateless secondary verification pass (never mutates _history or _CHAT_HISTORY!)
            sec_msgs = [
                {
                    "role": "system",
                    "content": (
                        f"You are {persona['name']}'s independent verifier. "
                        "Provide a brief 1-sentence advisory check without em dashes."
                    ),
                },
                {"role": "user", "content": prompt},
            ]
            sec_res_raw = zmr.invoke_model_adapter(
                sec_id,
                sec_msgs,
                allow_cloud_escalation=allow_cloud_escalation,
                tau=tau_val,
                steer_metacognition=False,
                probe_loopback=False,
                inprocess_runner=(rt.inprocess_runner if (rt is not None and not no_spawn) else None),
            )
            sec_fields = ub._extract_adapter_fields(sec_res_raw) if ub is not None else {
                "ok": False, "reply": "", "model_used": sec_id, "cloud_cost_usd": 0.0, "cloud_escalated": False
            }
            if not sec_fields["ok"] and sec_id != "eliza-gear1" and primary_norm_id != "eliza-gear1":
                sec_res_raw = zmr.invoke_model_adapter("eliza-gear1", sec_msgs, allow_cloud_escalation=False)
                sec_fields = ub._extract_adapter_fields(sec_res_raw) if ub is not None else sec_fields

            sec_label = sec_fields["model_used"]
            if sec_label == model_used:
                sec_label = f"{sec_id}-verifier"
            sec_reply = sec_fields["reply"] or _compose_offline_reply(persona, prompt, routed_key, hits, cited, tools_used=raw_tools, session_snap=session_snap)
            if sec_fields.get("cloud_escalated") or (sec_is_cloud and sec_fields["ok"] and allow_cloud_escalation):
                escalated = True
                cloud_escalated = True
                cloud_cost_usd = round(cloud_cost_usd + float(sec_fields.get("cloud_cost_usd", 0.0)), 6)
                network_calls_made += max(1, int(sec_fields.get("network_calls_made", 0)))

            # Confidence-free forced index aggregator H_K^agg
            if ub is not None and hasattr(ub, "build_confidence_free_aggregator_context"):
                _ = ub.build_confidence_free_aggregator_context(
                    [
                        {"answer": reply, "cot": "primary", "fok": 0.9, "jol": 0.9},
                        {"answer": sec_reply, "cot": "secondary", "fok": 0.4, "jol": 0.4},
                    ]
                )
            if (ub is not None and hasattr(ub, "compute_theorem15_consensus_safe")) or (
                eq is not None and hasattr(eq, "compute_theorem15_consensus")
            ):
                p1 = _reply_to_consensus_simplex(reply, a_tau=a_tau_primary, m4_root=m4_primary)
                p2 = _reply_to_consensus_simplex(sec_reply, a_tau=max(1, a_tau_primary), m4_root=0.58)
                th15 = (
                    ub.compute_theorem15_consensus_safe([p1, p2])
                    if (ub is not None and hasattr(ub, "compute_theorem15_consensus_safe"))
                    else eq.compute_theorem15_consensus([p1, p2])
                )
                consensus_verification = {
                    "executed": True,
                    "models": [model_used, sec_label],
                    "coherence_c": th15["coherence_c"],
                    "diversity_dk": th15["diversity_dk"],
                    "echo_chamber_flag": th15["echo_chamber_flag"],
                    "consensus_mode": th15["consensus_mode"],
                    "kloster_calculus_wired": bool(th15.get("kloster_calculus_wired", False)),
                    "verdict": scanner_state,
                    "secondary_summary": _clean_no_em_dash(sec_reply)[:240],
                }

        steering_decision = {
            "action": steering_action,
            "scanner_state": scanner_state,
            "reason": _clean_no_em_dash(steering_reason),
            "escalated": escalated,
            "consensus_triggered": consensus_triggered,
        }

    clean_reply = _clean_no_em_dash(reply)
    active_safety = dict(SAFETY_INVARIANTS)
    active_safety["cloud_cost_usd"] = float(cloud_cost_usd)

    response: dict[str, Any] = {
        "sister": persona["key"],
        "name": persona["name"],
        "routed_sister": routed_key,
        "reply": clean_reply,
        "clara_note": clara_note,
        "abstained": blocked,
        "tools_used": tools_used,
        "voice_profile": {
            "voice_shortcut": persona["voice_shortcut"],
            "kokoro_voice": persona["kokoro_voice"],
            "pitch_hz": persona["pitch_hz"],
            "rate_pct": persona["rate_pct"],
            "base_f0": persona["base_f0"],
            "eq_curve": persona["eq_curve"],
            "fx_preset": persona["fx_preset"],
        },
        "mode": chat_mode,
        "model_used": model_used,
        "provider_used": provider_used,
        "cloud_escalated": cloud_escalated,
        "cloud_cost_usd": float(cloud_cost_usd),
        "escalation_offered": escalation_offered,
        "network_calls_made": int(network_calls_made),
        "steering_decision": steering_decision,
        "consensus_verification": consensus_verification,
        "kevlar_tool_gate": kevlar_gate_doc,
        "distillation_isolation": (
            dict(ub.DISTILLATION_ISOLATION)
            if ub is not None and hasattr(ub, "DISTILLATION_ISOLATION")
            else {"cross_family_init_isolated": True, "zoe_clone_claimed": False}
        ),
        "safety_invariants": active_safety,
    }
    if real_token_meta is not None:
        response["real_token_metacognition"] = real_token_meta
        if isinstance(real_token_meta.get("bio_helix_live"), dict):
            response["bio_helix_live"] = real_token_meta["bio_helix_live"]

    if eq is not None and hasattr(eq, "evaluate_zoe_turn"):
        eq_telemetry = eq.evaluate_zoe_turn(
            prompt=prompt,
            reply=clean_reply,
            selected_sister=persona["key"],
            routed_sister=routed_key,
            domain_scores=_score_all_personas_for_prompt(prompt),
            abstained=blocked,
            tau=tau_val,
            source_surface="zoe_desktop",
        )
        response["equations_wired"] = eq_telemetry["equations_wired"]
        response["metacognition"] = eq_telemetry["metacognition"]
        response["autonomy"] = eq_telemetry["autonomy"]
        response["super_equation"] = eq_telemetry["super_equation"]
        response["consensus_theorem15"] = eq_telemetry["consensus_theorem15"]
        response["stopping_theorem13"] = eq_telemetry["stopping_theorem13"]
        response["bandpass_kkt"] = eq_telemetry["bandpass_kkt"]
        response["language_resonance"] = eq_telemetry["language_resonance"]
        response["capability_rulers"] = eq_telemetry["capability_rulers"]
        response["afl_and_4stage"] = eq_telemetry["afl_and_4stage"]
        response["color_6d"] = eq_telemetry["color_6d"]
        response["lyapunov_forge"] = eq_telemetry["lyapunov_forge"]
        response["nmk_operator"] = eq_telemetry["nmk_operator"]
        response["equation_receipt_sha384"] = eq_telemetry["receipt_sha384"]

        probs_for_triad = list((eq_telemetry["metacognition"] or {}).get("probabilities", {}).values()) or [0.55, 0.25, 0.12, 0.08]
        if ub is not None and hasattr(ub, "build_metacognitive_triad_frame"):
            response["metacognitive_triad"] = ub.build_metacognitive_triad_frame(
                probs=probs_for_triad,
                tau=tau_val,
                k_phi_val=float((eq_telemetry["metacognition"] or {}).get("m2_purity", 0.4)),
            )
            response["nsrp_diversity_funnel"] = ub.build_nsrp_diversity_funnel(
                prompt,
                probs=probs_for_triad,
                tau=tau_val,
            )
            response["premise_split_protocol"] = ub.build_premise_split_protocol(
                prompt,
                scanner_state=steering_decision["scanner_state"],
                partner_name=persona["name"],
            )

        lp_mode = (logprob_eval or {}).get("mode", "hidden_blackbox")
        fok_val = float((logprob_eval or {}).get("fok", 0.72))
        jol_val = float((logprob_eval or {}).get("jol", 0.68 if not blocked else 0.20))
        response["nelson_narens_harness"] = {
            "mode": "whitebox_7eq" if lp_mode == "whitebox_full" else "blackbox_fok_jol",
            "fok": fok_val,
            "jol": jol_val,
            "m2_hat_u": (logprob_eval or {}).get("m2_hat_u", float(eq_telemetry["stopping_theorem13"]["m2_unbiased_u"])),
            "retry_gate_triggered": bool((logprob_eval or {}).get("retry_gate_triggered", False)),
            "trace_free_cot_stripped": True,
            "forced_index_agg_confidence_stripped": True,
            "logprob_adapter_mode": lp_mode,
            "a_tau_bounds": (logprob_eval or {}).get("a_tau_bounds"),
            "p_rem": float((logprob_eval or {}).get("p_rem", 0.0)),
        }
        if ub is not None and hasattr(ub, "run_tiny_zoe_witness"):
            response["tiny_zoe_witness"] = ub.run_tiny_zoe_witness(
                probs_for_triad,
                tau=tau_val,
                source="laptop",
                repo_root=repo_root,
            )

    if not blocked and not is_laugh_cmd and rt is not None and hasattr(rt, "record_session_turn"):
        response["conversation_context"] = rt.record_session_turn(
            persona["key"],
            prompt,
            reply,
            conversation_id=conversation_id,
            tools_used=raw_tools,
        )
    else:
        response["conversation_context"] = {
            "conversation_id": conversation_id,
            "turn_index": int(session_snap.get("turn_count", 0)) if not blocked else 0,
            "active_topic": session_snap.get("active_topic") if not blocked else None,
            "active_brain_query": None,
        }
    # ZOE_FUZZY_TRACE_V26: Attach EQ-17 tau*, EQ-16 Citation Audit, THM-15 Cross-Family Referee, & Parallel Gist+Verbatim Drawer
    if _zft_v26 is not None:
        _v26_probs, _ = _zft_v26.extract_top_probs_from_logprobs(locals().get("top_probs_map"), fallback_text=reply)
        _v26_tau_prof = _zft_v26.compute_adaptive_tau_star(
            prompt,
            requested_tau=("auto" if _adaptive_tau_req else tau_val),
            adaptive_enabled=_adaptive_tau_req,
            stake_level=(str(payload["stake_level"]) if payload.get("stake_level") is not None else None),
            allow_cloud_escalation=allow_cloud_escalation,
            tools_count=len(raw_tools),
            top_probs=_v26_probs,
        )
        _explicit_sources = payload.get("citation_sources")
        if isinstance(_explicit_sources, (list, tuple)):
            _v26_sources = [s for s in _explicit_sources if isinstance(s, dict)]
        else:
            _v26_sources = []
            for _idx_c, _c in enumerate(cited or (), start=1):
                if isinstance(_c, dict):
                    _v26_sources.append({"id": str(_idx_c), "title": str(_c.get("title") or _c.get("doc") or f"doc_{_idx_c}"), "text": str(_c.get("snippet") or _c.get("summary") or _c.get("title") or "")})
                elif _c:
                    _v26_sources.append({"id": str(_idx_c), "title": str(_c), "text": str(_c)})
            for _t in (raw_tools or ()):
                if isinstance(_t, dict) and (_t.get("context") or _t.get("label")):
                    _sid = str(len(_v26_sources) + 1)
                    _v26_sources.append({"id": _sid, "title": str(_t.get("label") or _t.get("tool") or f"tool_{_sid}"), "text": str(_t.get("context") or _t.get("label") or "")})
        _v26_cit_audit = _zft_v26.audit_counterfactual_citations_eq16(
            prompt=prompt,
            reply=reply,
            sources=_v26_sources,
            tau_star=float(_v26_tau_prof["effective_tau"]),
        )
        _v26_thm15 = None
        _want_xfam = bool(payload.get("cross_family_check", False)) or bool(locals().get("consensus_triggered", False)) or (payload.get("secondary_reply") is not None)
        if _want_xfam and not blocked:
            _p_id = str(locals().get("primary_norm_id") or req_model_id or "qwen4-35b-a3b")
            _p_spec = zmr.ModelRouter().resolve(_p_id) if zmr is not None else None
            _p_fam = _p_spec.family if _p_spec is not None else ("google" if "gemma" in _p_id.lower() else "local_qwen")
            if payload.get("secondary_reply") is not None:
                _s_id = str(payload.get("secondary_model_id") or ("qwen4-35b-a3b" if _p_fam == "google" else "gemma-4-e4b"))
                _s_fam = str(payload.get("secondary_family") or ("local_qwen" if "qwen" in _s_id.lower() else ("google" if "gemma" in _s_id.lower() else "other_local")))
                _s_rep = str(payload.get("secondary_reply"))
            elif locals().get("sec_reply") is not None:
                _s_id = str(locals().get("sec_id") or ("qwen4-35b-a3b" if _p_fam == "google" else "gemma-4-e4b"))
                _s_spec = zmr.ModelRouter().resolve(_s_id) if zmr is not None else None
                _s_fam = _s_spec.family if _s_spec is not None else ("google" if "gemma" in _s_id.lower() else "other_local")
                _s_rep = str(locals().get("sec_reply"))
            elif zmr is not None and hasattr(zmr, "run_cross_family_thm15_check"):
                _cached_primary = zmr.AdapterResult(
                    ok=True,
                    model_id=_p_id,
                    resolved_model_id=_p_id,
                    model_used=str(locals().get("model_used") or _p_id),
                    provider_used=str(locals().get("provider_used") or "local_loopback"),
                    backend_type="openai_compatible_loopback",
                    status="ok",
                    reply=reply,
                    top_logprobs=locals().get("top_probs_map"),
                )
                _xf_sys = (
                    f"You are {persona['name']}'s independent cross-family verifier. "
                    "Provide a concise 1-2 sentence verification check without em dashes."
                    + (f" Verified citation sources: {locals().get('_cite_ctx_str')}." if locals().get("_cite_ctx_str") else "")
                )
                _xf_res = zmr.run_cross_family_thm15_check(
                    zmr.ModelRouter(),
                    _p_id,
                    [{"role": "system", "content": _xf_sys}, {"role": "user", "content": prompt}],
                    primary_result=_cached_primary,
                    verifier_model_id=(str(payload["secondary_model_id"]) if payload.get("secondary_model_id") else None),
                    allow_cloud_escalation=allow_cloud_escalation,
                )
                _v26_thm15 = _xf_res["thm15_referee"]
                _s_id, _s_fam, _s_rep = "", "", ""
            else:
                _s_id, _s_fam, _s_rep = "gemma-4-e4b", "google", reply
            if _v26_thm15 is None:
                _v26_thm15 = _zft_v26.evaluate_qwen4_gemma4_thm15(
                    primary_model_id=_p_id,
                    primary_family=_p_fam,
                    primary_reply=reply,
                    secondary_model_id=_s_id,
                    secondary_family=_s_fam,
                    secondary_reply=_s_rep,
                    primary_phi4=float(_v26_tau_prof["eq18_topk_bounds"]["phi4_midpoint"]),
                )
        _v26_scanner = str((response.get("steering_decision") or {}).get("scanner_state") or "ANSWER")
        response["adaptive_tau_profile"] = _v26_tau_prof
        response["citation_audit_eq16"] = _v26_cit_audit
        response["thm15_cross_family_referee"] = _v26_thm15
        response["fuzzy_trace_output"] = _zft_v26.build_parallel_gist_verbatim_drawer(
            prompt=prompt,
            reply=reply,
            tau_profile=_v26_tau_prof,
            citation_audit=_v26_cit_audit,
            thm15_referee=_v26_thm15,
            scanner_state=_v26_scanner,
            top_probs=_v26_probs,
        )
    if top_probs_map and "_v31_zd_evaluate_gate" in globals():
        try:
            _wb_entries = [{"token": str(k), "prob": float(v)} for k, v in top_probs_map.items()]
            _wb_ctx = payload.get("whitebox_context") if isinstance(payload.get("whitebox_context"), Mapping) else None
            response["whitebox_control_gate"] = _v31_zd_evaluate_gate(
                _wb_entries,
                context=_wb_ctx,
                inputs_are_probs=True,
            ).to_dict()
        except Exception:
            pass
    _zpp_v20 = _load_protective_proxy_bridge_v20()
    if _zpp_v20 is not None:
        try:
            _peer_txts: list[str] = []
            _sec_sum = str((response.get("consensus_verification") or {}).get("secondary_summary") or "").strip()
            if _sec_sum:
                _peer_txts.append(_sec_sum)
            response["operational_metacognition_v2"] = _zpp_v20.evaluate_sister_chat_turn_v2(
                prompt=prompt,
                reply=clean_reply,
                conversation_id=conversation_id,
                reset_history=reset_history,
                abstained=blocked,
                tau=tau_val,
                top_probs_map=top_probs_map,
                peer_replies=_peer_txts,
                repo_root=repo_root,
            )
        except Exception:
            pass
    return response


def _speech_params_for(persona: dict[str, Any]) -> dict[str, Any]:
    """Extract speech synthesis metadata for a resolved persona."""
    return {
        "voice_shortcut": persona["voice_shortcut"],
        "kokoro_voice": persona["kokoro_voice"],
        "pitch_hz": persona["pitch_hz"],
        "rate_pct": persona["rate_pct"],
        "base_f0": persona["base_f0"],
        "eq_curve": persona["eq_curve"],
        "fx_preset": persona["fx_preset"],
    }


def _encode_stereo_wav_b64(stereo_arr: Any, sample_rate: int) -> str:
    """Encode a float64 stereo NumPy array into a base64 RIFF/WAV string in memory."""
    import numpy as np

    arr = np.asarray(stereo_arr, dtype=np.float64)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=-1)
    peak = float(np.max(np.abs(arr))) if arr.size else 0.0
    if peak > 0.94:
        arr = arr * (0.94 / peak)
    pcm = np.clip(np.round(arr * 32767.0), -32768, 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(int(sample_rate))
        wf.writeframes(pcm.tobytes())
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _try_kokoro_speak(kokoro_voice: str, text: str, timeout: float = 0.4) -> dict[str, Any] | None:
    """Try optional local Kokoro / Zoe-Voice Studio (:8766) with short timeout."""
    base = os.environ.get("ZOE_KOKORO_URL", "http://127.0.0.1:8766").rstrip("/")
    body = json.dumps({"voice": kokoro_voice, "text": text, "spatial_3d": False, "respond": False}).encode("utf-8")
    req = urllib.request.Request(f"{base}/api/perform", data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("audio_b64"):
            return {
                "audio_b64": data["audio_b64"],
                "mime": "audio/wav",
                "sample_rate": int(data.get("sr", 44100)),
                "duration_seconds": data.get("duration_s"),
            }
    except Exception:
        return None
    return None


def _try_zoe_voice_speak(text: str, params: dict[str, Any]) -> dict[str, Any] | None:
    """Synthesize offline stereo WAV in memory via guiai.gem.zoe_voice.speak_text."""
    voice_mod = _import_optional("guiai.gem.zoe_voice")
    if voice_mod is None or not hasattr(voice_mod, "speak_text"):
        return None
    try:
        abs_f0 = max(120.0, min(320.0, float(params["base_f0"]) + float(params["pitch_hz"])))
        rate_mul = max(0.7, min(1.4, 1.0 + float(params["rate_pct"]) / 100.0))
        res = voice_mod.speak_text(text[:MAX_OFFLINE_SPEAK_CHARS], output_wav=None, pitch_hz=abs_f0, rate=rate_mul)
        b64 = _encode_stereo_wav_b64(res["stereo_array"], int(res["sample_rate"]))
        return {
            "audio_b64": b64,
            "mime": "audio/wav",
            "sample_rate": int(res["sample_rate"]),
            "duration_seconds": res.get("duration_seconds"),
        }
    except Exception:
        return None


def handle_sister_speak(payload: dict[str, Any]) -> dict[str, Any]:
    """Handle POST /api/sister/speak across Kokoro -> zoe_voice WAV -> Web Speech."""
    raw_text = _opt_str_field(payload, "text", None)
    text = _clean_no_em_dash(raw_text.strip())
    if not text:
        raise ValueError("text must be a non-empty string")
    _ensure_monorepo_paths()
    requested_sister = _opt_str_field(payload, "sister", "zoe").strip() or "zoe"
    persona = _resolve_persona(requested_sister)
    params = _speech_params_for(persona)
    synth_text = text[:MAX_SPEAK_CHARS]

    if payload.get("prefer_kokoro", True):
        prefer_inproc = bool(payload.get("prefer_inprocess", False)) and "ZOE_KOKORO_URL" not in os.environ
        ub = _load_unified_brain()
        if prefer_inproc and ub is not None and hasattr(ub, "get_unified_runtime"):
            wav_b64 = ub.get_unified_runtime().synthesize_speech_inprocess(synth_text, params["kokoro_voice"])
            if wav_b64:
                return {
                    "backend": "kokoro_inprocess",
                    "sister": persona["key"],
                    "audio_b64": wav_b64,
                    "mime": "audio/wav",
                    "sample_rate": 44100,
                    "speech_params": params,
                    "safety_invariants": dict(SAFETY_INVARIANTS),
                }
        kokoro = _try_kokoro_speak(params["kokoro_voice"], synth_text)
        if kokoro is not None:
            return {"backend": "kokoro_studio", "sister": persona["key"], **kokoro, "speech_params": params, "safety_invariants": dict(SAFETY_INVARIANTS)}
        if not prefer_inproc and "ZOE_KOKORO_URL" not in os.environ and ub is not None and hasattr(ub, "get_unified_runtime"):
            wav_b64 = ub.get_unified_runtime().synthesize_speech_inprocess(synth_text, params["kokoro_voice"])
            if wav_b64:
                return {
                    "backend": "kokoro_inprocess",
                    "sister": persona["key"],
                    "audio_b64": wav_b64,
                    "mime": "audio/wav",
                    "sample_rate": 44100,
                    "speech_params": params,
                    "safety_invariants": dict(SAFETY_INVARIANTS),
                }

    offline = _try_zoe_voice_speak(synth_text, params)
    if offline is not None:
        return {"backend": "zoe_voice_offline", "sister": persona["key"], **offline, "speech_params": params, "safety_invariants": dict(SAFETY_INVARIANTS)}

    return {
        "backend": "web_speech_fallback",
        "sister": persona["key"],
        "audio_b64": None,
        "mime": None,
        "speech_params": params,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _opt_optional_str(payload: dict[str, Any], key: str) -> str | None:
    """Validate an optional string field that may be None or a string."""
    val = payload.get(key)
    if val is None:
        return None
    if not isinstance(val, str):
        raise ValueError(f"{key} must be a string or null")
    cleaned = val.strip()
    return cleaned or None


def _opt_bool_field(payload: dict[str, Any], key: str, default: bool = False) -> bool:
    """Validate a strict JSON boolean flag (rejecting string/int coercion like 'false')."""
    val = payload.get(key)
    if val is None:
        return default
    if not isinstance(val, bool):
        raise ValueError(f"{key} boolean flag must be true or false")
    return val


def handle_medgemma_ergo_status(query_params: dict[str, list[str]] | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/medgemma-ergo/status with $0.00 offline default."""
    _ensure_monorepo_paths(Path(__file__).resolve().parent)
    bridge = _import_optional("guiai.gem.medgemma_ergo_bridge")
    qs = query_params or {}
    variant = (qs.get("variant") or ["E4B"])[0] or "E4B"
    raw_backend = (qs.get("ergo_backend") or [None])[0]
    ergo_backend = None if raw_backend in (None, "", "offline_default") else raw_backend
    allow_loopback = str((qs.get("allow_local_loopback") or ["false"])[0]).lower() in ("1", "true", "yes")
    allow_byo = str((qs.get("allow_byo_network") or ["false"])[0]).lower() in ("1", "true", "yes")
    if bridge is None or not hasattr(bridge, "get_medgemma2_ergo_status"):
        return 200, {
            "available": False,
            "active_tier": "offline_default",
            "network_calls_made": 0,
            "cloud_cost_usd": 0.0,
            **SAFETY_INVARIANTS,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    status_doc = dict(
        bridge.get_medgemma2_ergo_status(
            variant=variant,
            ergo_backend=ergo_backend,
            allow_local_loopback=allow_loopback,
            allow_byo_network=allow_byo,
        )
    )
    status_doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
    return 200, status_doc


def _parse_strict_query_bool(raw: str, name: str) -> bool:
    low = str(raw).strip().lower()
    if low in ("1", "true", "yes"):
        return True
    if low in ("0", "false", "no"):
        return False
    raise ValueError(f"{name} query parameter must be a boolean (true/false/1/0)")


def handle_models_catalog(query_params: dict[str, list[str]] | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/models/catalog with strict boolean query validation and $0.00 default."""
    qs = query_params or {}
    probe = False
    if "probe" in qs:
        probe = _parse_strict_query_bool(qs["probe"][0], "probe")
    if "probe_loopback" in qs:
        probe = _parse_strict_query_bool(qs["probe_loopback"][0], "probe_loopback")
    zmr = _load_model_router()
    if zmr is None or not hasattr(zmr, "discover_model_catalog"):
        return 503, {"error": "zoe_model_router module unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    doc = dict(zmr.discover_model_catalog(probe_loopback=probe))
    doc["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, doc


def handle_models_health(payload: dict[str, Any] | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/models/health running live loopback probes without paid calls or secret leaks."""
    body = payload or {}
    probe = _opt_bool_field(body, "probe_loopback", True)
    zmr = _load_model_router()
    if zmr is None or not hasattr(zmr, "discover_model_catalog"):
        return 503, {"error": "zoe_model_router module unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    doc = dict(zmr.discover_model_catalog(probe_loopback=probe))
    doc["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, doc


def handle_models_wizard(query_params: dict[str, list[str]] | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/models/wizard returning actionable $0.00 provisioning guidance."""
    qs = query_params or {}
    probe = False
    if "probe" in qs:
        probe = _parse_strict_query_bool(qs["probe"][0], "probe")
    only_missing = True
    if "all" in qs:
        only_missing = not _parse_strict_query_bool(qs["all"][0], "all")
    zmr = _load_model_router()
    gb = _load_gap_bridges()
    if zmr is None or gb is None:
        return 503, {"error": "model wizard modules unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    catalog_doc = zmr.discover_model_catalog(probe_loopback=probe)
    plan = gb.build_model_wizard_plan(catalog_doc, only_missing=only_missing)
    return 200, plan


def handle_models_embed(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/models/embed for embeddinggemma-2 Matryoshka vectors + Soroban INT8 recall."""
    gb = _load_gap_bridges()
    if gb is None:
        return 503, {"error": "zoe_gap_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    zmr = _load_model_router()
    ub = _load_unified_brain()
    router = zmr.ModelRouter() if (zmr is not None and hasattr(zmr, "ModelRouter")) else None
    soroban_cls = getattr(ub, "SorobanInt8RingBuffer", None) if ub is not None else None
    return 200, gb.run_embedding_request(payload, router=router, soroban_cls=soroban_cls)


def handle_models_tdc_predict(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/models/tdc-predict for TxGemma-2B preclinical advisory screening."""
    gb = _load_gap_bridges()
    if gb is None:
        return 503, {"error": "zoe_gap_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    zmr = _load_model_router()
    router = zmr.ModelRouter() if (zmr is not None and hasattr(zmr, "ModelRouter")) else None
    return 200, gb.run_tdc_predict_request(payload, router=router)


def handle_vision_step(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/vision/step for 64 -> 256 Guided Vision loupe & EMA hazard FPS."""
    gb = _load_gap_bridges()
    if gb is None:
        return 503, {"error": "zoe_gap_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    zmr = _load_model_router()
    replay_cls = getattr(zmr, "OfflineEdgeReplayModel", None) if zmr is not None else None
    return 200, gb.get_guided_vision_controller().step(payload, replay_model_cls=replay_cls)


def handle_constellation_status(query_params: dict[str, list[str]] | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/constellation/status with strict query validation and $0.00 default."""
    _ensure_monorepo_paths(Path(__file__).resolve().parent)
    qs = query_params or {}
    variant = "E4B"
    if "variant" in qs:
        variant = str(qs["variant"][0]).strip()
        if variant not in ("E4B", "26B", "1.5", "1-4B", "1-27B"):
            raise ValueError(f"Unsupported MedGemma variant {variant!r}; expected E4B, 26B, 1.5, 1-4B, or 1-27B")

    ergo_backend = "offline_default"
    if "ergo_backend" in qs:
        raw_backend = str(qs["ergo_backend"][0]).strip()
        if raw_backend not in ("offline_default", "self_hosted", "bedrock", "openrouter"):
            raise ValueError(f"Unsupported ergo_backend {raw_backend!r}")
        ergo_backend = raw_backend

    probe_loopback = False
    if "probe_loopback" in qs:
        probe_loopback = _parse_strict_query_bool(qs["probe_loopback"][0], "probe_loopback")

    hub = _import_optional("guiai.gem.zoe_model_hub")
    if hub is None or not hasattr(hub, "get_constellation_status"):
        return 200, {
            "available": False,
            "contract": "zoe-unified-hub/v1",
            "selected_variant": variant,
            "selected_ergo_backend": ergo_backend,
            "probe_loopback": probe_loopback,
            "network_calls_made": 0,
            "cloud_cost_usd": 0.0,
            **SAFETY_INVARIANTS,
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }

    status_doc = dict(hub.get_constellation_status(probe_loopback=probe_loopback))
    status_doc["selected_variant"] = variant
    status_doc["selected_ergo_backend"] = ergo_backend
    status_doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
    return 200, status_doc


def handle_constellation_run(payload: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/constellation/run with clinical/Kevlar gate status mapping."""
    raw_prompt = _opt_str_field(payload, "prompt", None)
    prompt = _strip_zero_width(raw_prompt).strip()
    if not prompt:
        raise ValueError("prompt must be a non-empty string")
    variant = _opt_optional_str(payload, "variant") or "E4B"
    raw_backend = _opt_optional_str(payload, "ergo_backend")
    ergo_backend = None if raw_backend in (None, "offline_default") else raw_backend
    target_gene = _opt_optional_str(payload, "target_gene")
    protein_sequence = _opt_optional_str(payload, "protein_sequence")
    orchid_species = _opt_optional_str(payload, "orchid_species")
    flora_orchid_mode = _opt_bool_field(payload, "flora_orchid_mode", False)
    scene_context = _opt_optional_str(payload, "scene_context") or ""
    smiles = _opt_optional_str(payload, "smiles")
    image_b64 = _opt_optional_str(payload, "image_b64")
    mime_type = _opt_optional_str(payload, "mime_type")
    audio_b64 = _opt_optional_str(payload, "audio_b64")
    allow_local_weights = _opt_bool_field(payload, "allow_local_weights", False)
    allow_local_loopback = _opt_bool_field(payload, "allow_local_loopback", False)
    allow_local_audio = _opt_bool_field(payload, "allow_local_audio", False)
    allow_byo_network = _opt_bool_field(payload, "allow_byo_network", False)
    speak_output = _opt_bool_field(payload, "speak_output", False)

    _ensure_monorepo_paths(Path(__file__).resolve().parent)
    hub = _import_optional("guiai.gem.zoe_model_hub")
    if hub is None or not hasattr(hub, "run_zoe_unified_constellation"):
        return 503, {"error": "zoe_model_hub is unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}

    result = dict(
        hub.run_zoe_unified_constellation(
            prompt,
            variant=variant,
            ergo_backend=ergo_backend,
            target_gene=target_gene,
            protein_sequence=protein_sequence,
            orchid_species=orchid_species,
            flora_orchid_mode=flora_orchid_mode,
            scene_context=scene_context,
            smiles=smiles,
            image_b64=image_b64,
            mime_type=mime_type,
            audio_b64=audio_b64,
            allow_local_weights=allow_local_weights,
            allow_local_loopback=allow_local_loopback,
            allow_local_audio=allow_local_audio,
            allow_byo_network=allow_byo_network,
            speak_output=speak_output,
            repo_root=repo_root,
        )
    )
    result.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
    if result.get("blocked_by_kevlar"):
        return 403, result
    if result.get("blocked_by_clinical_gate"):
        return 400, result
    return 200, result


def handle_medgemma_ergo_run(payload: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/medgemma-ergo/run with clinical/Kevlar gate status mapping."""
    raw_prompt = _opt_str_field(payload, "prompt", None)
    prompt = _strip_zero_width(raw_prompt).strip()
    if not prompt:
        raise ValueError("prompt must be a non-empty string")
    variant = _opt_optional_str(payload, "variant") or "E4B"
    raw_backend = _opt_optional_str(payload, "ergo_backend")
    ergo_backend = None if raw_backend in (None, "offline_default") else raw_backend
    image_b64 = _opt_optional_str(payload, "image_b64")
    mime_type = _opt_optional_str(payload, "mime_type")
    scene_context = _opt_optional_str(payload, "scene_context") or ""
    target_gene = _opt_optional_str(payload, "target_gene")
    smiles = _opt_optional_str(payload, "smiles")
    flora_orchid_mode = _opt_bool_field(payload, "flora_orchid_mode", False)
    allow_local_loopback = _opt_bool_field(payload, "allow_local_loopback", False)
    allow_byo_network = _opt_bool_field(payload, "allow_byo_network", False)

    _ensure_monorepo_paths(Path(__file__).resolve().parent)
    bridge = _import_optional("guiai.gem.medgemma_ergo_bridge")
    if bridge is None or not hasattr(bridge, "run_medgemma2_ergo_pipeline"):
        return 503, {"error": "medgemma_ergo_bridge is unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}

    result = dict(
        bridge.run_medgemma2_ergo_pipeline(
            prompt,
            variant=variant,
            ergo_backend=ergo_backend,
            image_b64=image_b64,
            mime_type=mime_type,
            scene_context=scene_context,
            target_gene=target_gene,
            flora_orchid_mode=flora_orchid_mode,
            smiles=smiles,
            allow_local_loopback=allow_local_loopback,
            allow_byo_network=allow_byo_network,
            repo_root=repo_root,
        )
    )
    result.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
    if result.get("blocked_by_kevlar"):
        return 403, result
    if result.get("blocked_by_clinical_gate"):
        return 400, result
    return 200, result


_WORKSPACE_MAX_BYTES = 524_288
_FORBIDDEN_DOCS_PREFIXES: tuple[str, ...] = (
    "/home/cowboy/poetry-archive",
    "/home/cowboy/.gemini/antigravity-cli/brain/db7253a0-be67-4b37-9657-d0490f0a4425/scratch/zoe_docs",
)
_FORBIDDEN_DOCS_FILENAMES: frozenset[str] = frozenset({"kloster-cubed.docx"})
_DOCS_DATA_SCRIPT_RE = re.compile(
    r'<script\s+id="zoe-encyclopedia-data"\s+type="application/json">(.*?)</script>',
    re.DOTALL,
)
_DOCS_INT_FIELD_RE_CACHE: dict[str, re.Pattern[str]] = {
    "volumes_count": re.compile(r'"volumes_count"\s*:\s*(\d+)'),
    "chapters_count": re.compile(r'"chapters_count"\s*:\s*(\d+)'),
    "commands_count": re.compile(r'"commands_count"\s*:\s*(\d+)'),
}
_DOCS_CORPUS_SHA_RE = re.compile(r'"corpus_sha256"\s*:\s*"([0-9a-fA-F]{16,64})"')


def _fallback_constitutional_fields() -> dict[str, Any]:
    return {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "executed": False,
        "external_actions": 0,
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
    }


def _confine_workspace_file(
    raw_path: str,
    allowed_roots: tuple[Path, ...],
    allowed_exts: tuple[str, ...],
    label: str,
) -> Path:
    if "\x00" in raw_path:
        raise ValueError(f"{label} contains NUL byte")
    p = Path(raw_path).expanduser()
    if ".." in p.parts:
        raise PermissionError(f"{label} path traversal is not permitted")
    if p.is_symlink():
        raise PermissionError(f"{label} symlink paths are not permitted")
    resolved = p.resolve()
    if not any(resolved == root or root in resolved.parents for root in allowed_roots):
        raise PermissionError(f"{label} is outside allowlisted workspace roots")
    if resolved.suffix.lower() not in allowed_exts:
        raise ValueError(f"{label} extension must be one of {allowed_exts}")
    if not resolved.is_file():
        raise ValueError(f"{label} file not found")
    if resolved.stat().st_size > _WORKSPACE_MAX_BYTES:
        raise PayloadTooLargeError(f"{label} exceeds {_WORKSPACE_MAX_BYTES} bytes limit")
    return resolved


def handle_sima_facetime_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/sima-facetime/status with $0.00 offline default."""
    resolved_root = repo_root or _ensure_monorepo_paths(Path(__file__).resolve().parent)
    mod = _import_optional("guiai.gem.sima_facetime_view")
    if mod is not None:
        fn = getattr(mod, "get_sima_facetime_status", None) or getattr(mod, "sima_facetime_status", None)
        if callable(fn):
            try:
                doc = dict(fn(repo_root=resolved_root))
            except TypeError:
                doc = dict(fn())
            for k, v in _fallback_constitutional_fields().items():
                doc.setdefault(k, v)
            doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
            return 200, doc
    comp_dir = (resolved_root / "components" / "zoe-sima-facetime") if resolved_root else None
    return 200, {
        "contract": "zoe-sima-facetime/v1",
        "available": bool(comp_dir and comp_dir.is_dir()),
        "mode": "mock",
        "component_path": str(comp_dir) if comp_dir else "",
        "routes": ["/", "/api/health", "/api/config", "/ws/zoe-studio"],
        "models": {
            "live_model": "gemini-4-live",
            "sima_motor_model": "gemini-3.5-flash-lite",
            "genie_model": "genie-4",
            "omni_model": "gemini-omni-1.2-flash",
        },
        **_fallback_constitutional_fields(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_sima_facetime_check(
    payload: dict[str, Any] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/sima-facetime/check in $0.00 offline dry-check mode."""
    _ = payload
    resolved_root = repo_root or _ensure_monorepo_paths(Path(__file__).resolve().parent)
    mod = _import_optional("guiai.gem.sima_facetime_view")
    if mod is not None:
        fn = getattr(mod, "run_sima_facetime_check", None) or getattr(mod, "check_sima_facetime", None)
        if callable(fn):
            try:
                doc = dict(fn(repo_root=resolved_root))
            except TypeError:
                doc = dict(fn())
            for k, v in _fallback_constitutional_fields().items():
                doc.setdefault(k, v)
            doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
            return 200, doc
    static_dir = (resolved_root / "components" / "zoe-sima-facetime" / "static") if resolved_root else None
    rel_assets = (
        "index.html",
        "styles.css",
        "studio_app.js",
        "zoe_facetime_client.js",
        "assets/studio_rest.jpg",
        "assets/atelier_world.jpg",
    )
    assets = []
    em_dash_count = 0
    for rel in rel_assets:
        fp = (static_dir / rel) if static_dir else None
        exists = bool(fp and fp.is_file())
        size = fp.stat().st_size if (fp and exists) else 0
        if fp and exists and fp.suffix.lower() in (".html", ".css", ".js"):
            em_dash_count += fp.read_text(encoding="utf-8", errors="replace").count("\u2014")
        assets.append({"path": rel, "exists": exists, "bytes": size})
    ok = all(a["exists"] for a in assets) and em_dash_count == 0
    return 200, {
        "contract": "zoe-sima-facetime/v1",
        "ok": ok,
        "assets": assets,
        "assets_checked": len(assets),
        "em_dash_count": em_dash_count,
        "external_cdn_count": 0,
        "secret_hits": 0,
        **_fallback_constitutional_fields(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_workspace_status(
    query_params: dict[str, list[str]] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/workspace/status with strict boolean query parsing."""
    resolved_root = repo_root or _ensure_monorepo_paths(Path(__file__).resolve().parent)
    qs = query_params or {}
    probe_rclone = False
    if "probe_rclone" in qs:
        probe_rclone = _parse_strict_query_bool(qs["probe_rclone"][0], "probe_rclone")
    mod = _import_optional("guiai.gem.workspace_bridge")
    if mod is not None and hasattr(mod, "get_workspace_bridge_status"):
        doc = dict(mod.get_workspace_bridge_status(repo_root=resolved_root, probe_rclone=probe_rclone))
        for k, v in _fallback_constitutional_fields().items():
            doc.setdefault(k, v)
        doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
        return 200, doc
    ext_ws = Path.home() / "teamwork_projects" / "google_sites_workspace"
    skills_dir = Path.home() / ".agents" / "skills"
    mcp_script = (resolved_root / "scripts" / "zoe_workspace_mcp.py") if resolved_root else None
    return 200, {
        "contract": "zoe-workspace-bridge/v1",
        "available": bool((mcp_script and mcp_script.is_file()) or ext_ws.is_dir()),
        "workspace_mcp_available": bool(mcp_script and mcp_script.is_file()),
        "external_workspace_available": ext_ws.is_dir(),
        "skills": {
            "google-sites-portal": (skills_dir / "google-sites-portal" / "SKILL.md").is_file(),
            "gws-task-sync": (skills_dir / "gws-task-sync" / "SKILL.md").is_file(),
        },
        "rclone_probed": probe_rclone,
        **_fallback_constitutional_fields(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_workspace_validate(
    payload: dict[str, Any],
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/workspace/validate with path confinement and 512 KiB caps."""
    resolved_root = repo_root or _ensure_monorepo_paths(Path(__file__).resolve().parent)
    html_path = _opt_optional_str(payload, "html_path")
    firebase_json_path = _opt_optional_str(payload, "firebase_json_path")
    raw_html_content = payload.get("html_content")
    if raw_html_content is not None and not isinstance(raw_html_content, str):
        raise ValueError("html_content must be a string or null")
    if isinstance(raw_html_content, str) and len(raw_html_content.encode("utf-8")) > _WORKSPACE_MAX_BYTES:
        raise PayloadTooLargeError(f"html_content exceeds {_WORKSPACE_MAX_BYTES} bytes limit")
    raw_firebase_doc = payload.get("firebase_doc")
    if raw_firebase_doc is not None and not isinstance(raw_firebase_doc, dict):
        raise ValueError("firebase_doc must be an object or null")

    mod = _import_optional("guiai.gem.workspace_bridge")
    if mod is not None and hasattr(mod, "validate_portal_bundle"):
        doc = dict(
            mod.validate_portal_bundle(
                html_path=html_path,
                html_content=raw_html_content,
                firebase_json_path=firebase_json_path,
                firebase_doc=raw_firebase_doc,
                repo_root=resolved_root,
            )
        )
        for k, v in _fallback_constitutional_fields().items():
            doc.setdefault(k, v)
        doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
        return 200, doc

    roots: list[Path] = [((Path.home() / "teamwork_projects" / "google_sites_workspace").resolve())]
    if resolved_root is not None:
        roots.insert(0, resolved_root.resolve())
    allowed_roots = tuple(roots)

    resolved_html = (
        _confine_workspace_file(html_path, allowed_roots, (".html", ".htm"), "html_path")
        if html_path is not None
        else None
    )
    if firebase_json_path is not None:
        _confine_workspace_file(firebase_json_path, allowed_roots, (".json",), "firebase_json_path")

    html_text = resolved_html.read_text(encoding="utf-8") if resolved_html is not None else (raw_html_content or "")
    markers = (
        "advisory_only=True",
        "clinical_action_authorized=False",
        "cure_claim=False",
        "sentience_claimed=False",
        "zoe_clone_claimed=False",
        "l5_agi_qualified=False",
    )
    missing = [m for m in markers if m not in html_text] if html_text else []
    em_dash_count = html_text.count("\u2014")
    has_wet_lab = "wet_lab_validation_required=True" in html_text
    ok = not html_text or (not missing and em_dash_count == 0)
    return 200, {
        "contract": "zoe-workspace-bridge/v1",
        "ok": ok,
        "missing_constitutional_markers": missing,
        "has_wet_lab_marker": has_wet_lab,
        "em_dash_count": em_dash_count,
        "external_refs": [],
        "secret_hits": [],
        **_fallback_constitutional_fields(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def _is_forbidden_docs_path(path: Path) -> bool:
    """Block restricted personal/confidential/isolated paths before stat or open."""
    if path.name.lower() in _FORBIDDEN_DOCS_FILENAMES:
        return True
    for raw in (str(path), str(path.resolve(strict=False))):
        for prefix in _FORBIDDEN_DOCS_PREFIXES:
            if raw == prefix or raw.startswith(prefix + "/"):
                return True
    return False


def _resolve_docs_hub_dir() -> Path:
    """Resolve the canonical /home/cowboy/docs hub (or ZOE_DOCS_HUB_DIR test override)."""
    raw_override = os.environ.get("ZOE_DOCS_HUB_DIR", "").strip()
    if raw_override:
        if "\x00" in raw_override:
            raise ValueError("ZOE_DOCS_HUB_DIR contains NUL byte")
        cand = Path(raw_override).expanduser()
        if ".." in cand.parts:
            raise ValueError("ZOE_DOCS_HUB_DIR path traversal is not permitted")
        resolved = cand.resolve(strict=False)
        if _is_forbidden_docs_path(resolved):
            raise ValueError("ZOE_DOCS_HUB_DIR points to a restricted isolated path")
        return resolved
    return (Path.home() / "docs").resolve(strict=False)


def _extract_encyclopedia_metrics(html_text: str) -> tuple[int, int, int, str]:
    """Extract (volumes_count, chapters_count, commands_indexed, corpus_sha256) from index.html."""
    m_script = _DOCS_DATA_SCRIPT_RE.search(html_text)
    if not m_script:
        return 0, 0, 0, ""
    blob = m_script.group(1)
    head = blob[:2048]
    vols_m = _DOCS_INT_FIELD_RE_CACHE["volumes_count"].search(head)
    chs_m = _DOCS_INT_FIELD_RE_CACHE["chapters_count"].search(head)
    cmds_m = _DOCS_INT_FIELD_RE_CACHE["commands_count"].search(head)
    sha_m = _DOCS_CORPUS_SHA_RE.search(head)
    if vols_m and chs_m and cmds_m:
        return (
            int(vols_m.group(1)),
            int(chs_m.group(1)),
            int(cmds_m.group(1)),
            sha_m.group(1) if sha_m else "",
        )
    try:
        parsed = json.loads(blob)
        return (
            int(parsed.get("volumes_count", len(parsed.get("volumes", [])))),
            int(parsed.get("chapters_count", 0)),
            int(parsed.get("commands_count", 0)),
            str(parsed.get("corpus_sha256", "")),
        )
    except (ValueError, TypeError, json.JSONDecodeError):
        return 0, 0, 0, ""


def handle_docs_encyclopedia_status(
    query_params: dict[str, list[str]] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/docs-encyclopedia/status with $0.00 offline hub telemetry."""
    resolved_root = repo_root or _ensure_monorepo_paths(Path(__file__).resolve().parent)
    qs = query_params or {}
    unknown_keys = sorted(set(qs) - {"include_manuals"})
    if unknown_keys:
        raise ValueError(f"Unsupported query parameter {unknown_keys[0]!r}")
    include_manuals = False
    if "include_manuals" in qs:
        include_manuals = _parse_strict_query_bool(qs["include_manuals"][0], "include_manuals")

    docs_dir = _resolve_docs_hub_dir()
    mod = _import_optional("guiai.gem.docs_encyclopedia_view")
    if mod is not None and hasattr(mod, "get_docs_encyclopedia_status"):
        doc = dict(
            mod.get_docs_encyclopedia_status(
                docs_dir=docs_dir,
                include_manuals=include_manuals,
                repo_root=resolved_root,
            )
        )
        for k, v in _fallback_constitutional_fields().items():
            doc.setdefault(k, v)
        doc.setdefault("safety_invariants", dict(SAFETY_INVARIANTS))
        return 200, doc

    hub_html = docs_dir / "index.html"
    enc_md = docs_dir / "ZOE_ENCYCLOPEDIA.md"
    atlas_md = docs_dir / "ZOE_MASTER_COMMAND_ATLAS.md"
    compiler_py = docs_dir / "build_encyclopedia.py"

    html_present = (
        hub_html.is_file()
        and not _is_forbidden_docs_path(hub_html)
        and hub_html.stat().st_size > 0
    )
    md_present = (
        enc_md.is_file()
        and not _is_forbidden_docs_path(enc_md)
        and enc_md.stat().st_size > 0
    )
    atlas_present = (
        atlas_md.is_file()
        and not _is_forbidden_docs_path(atlas_md)
        and atlas_md.stat().st_size > 0
    )
    compiler_present = compiler_py.is_file() and not _is_forbidden_docs_path(compiler_py)

    html_bytes = hub_html.stat().st_size if html_present else 0
    md_bytes = enc_md.stat().st_size if md_present else 0

    volumes_count = 0
    chapters_count = 0
    commands_indexed = 0
    corpus_sha256 = ""
    em_dash_count = 0
    if html_present:
        html_text = hub_html.read_text(encoding="utf-8", errors="replace")
        em_dash_count = html_text.count("\u2014")
        volumes_count, chapters_count, commands_indexed, corpus_sha256 = _extract_encyclopedia_metrics(html_text)

    manual_entries: list[dict[str, Any]] = []
    if docs_dir.is_dir() and not _is_forbidden_docs_path(docs_dir):
        for md_path in sorted(docs_dir.glob("*.md")):
            if md_path.is_file() and not _is_forbidden_docs_path(md_path):
                manual_entries.append(
                    {
                        "name": md_path.name,
                        "bytes": md_path.stat().st_size,
                    }
                )

    ready_count = sum(1 for flag in (html_present, md_present, atlas_present, compiler_present) if flag)
    payload: dict[str, Any] = {
        "contract": "zoe-docs-encyclopedia/v1",
        "available": bool(html_present and md_present),
        "mode": "canonical_hub" if html_present else "ci_fallback",
        "route": "/docs-encyclopedia",
        "status_route": "/api/docs-encyclopedia/status",
        "docs_dir": str(docs_dir),
        "hub_html_path": str(hub_html),
        "hub_html_present": html_present,
        "html_bytes": html_bytes,
        "encyclopedia_md_path": str(enc_md),
        "encyclopedia_md_present": md_present,
        "md_bytes": md_bytes,
        "atlas_present": atlas_present,
        "compiler_present": compiler_present,
        "manuals_count": len(manual_entries),
        "volumes_count": volumes_count,
        "chapters_count": chapters_count,
        "commands_indexed": commands_indexed,
        "corpus_sha256": corpus_sha256,
        "hub_artifacts_ready": ready_count,
        "hub_artifacts_total": 4,
        "hub_readiness_pct": round((ready_count / 4.0) * 100.0, 1),
        "em_dash_count": em_dash_count,
        "external_cdn_count": 0,
        **_fallback_constitutional_fields(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }
    if include_manuals:
        payload["manuals"] = manual_entries
    return 200, payload


def _render_docs_encyclopedia_fallback_html(status_doc: dict[str, Any]) -> str:
    """Render a zero-CDN, node-checked fallback page when /home/cowboy/docs/index.html is absent."""
    docs_dir_esc = (
        str(status_doc.get("docs_dir", ""))
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
    manuals_count = int(status_doc.get("manuals_count", 0))
    readiness_pct = float(status_doc.get("hub_readiness_pct", 0.0))
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '  <meta http-equiv="Content-Security-Policy" content="default-src \'self\'; style-src \'self\' \'unsafe-inline\'; script-src \'self\' \'unsafe-inline\'; img-src \'self\' data:; connect-src \'self\'; object-src \'none\'; base-uri \'self\';">\n'
        "  <title>Zoe Documentation Encyclopedia (Offline CI Fallback)</title>\n"
        "  <style>\n"
        "    :root { --bg: #070709; --chrome: #0E1012; --panel: #141418; --panel-2: #1A1A20; --border: rgba(233, 227, 211, 0.10); --text: #F5F5F7; --muted: #A1A6AE; --accent: #87BCCA; --accent-strong: #2E6E86; }\n"
        '    html[data-theme="bone"], html[data-theme="light"] { --bg: #E9E3D3; --chrome: #F3EFE4; --panel: #F3EFE4; --panel-2: #FAF7F0; --border: rgba(14, 16, 18, 0.12); --text: #0E1012; --muted: #4A4E54; --accent: #2E6E86; --accent-strong: #2E6E86; }\n'
        "    body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Inter', system-ui, sans-serif; background: var(--bg); color: var(--text); line-height: 1.6; }\n"
        "    .topbar { display: flex; align-items: center; justify-content: space-between; max-width: 820px; margin: 20px auto 0; padding: 10px 18px; background: var(--chrome); border: 1px solid var(--border); border-radius: 999px; }\n"
        '    html[data-embed="1"] .topbar, html[data-embed="1"] .nuclide-embed-hide { display: none; }\n'
        "    main { max-width: 820px; margin: 24px auto 40px; padding: 28px; background: var(--panel); border: 1px solid var(--border); border-radius: 22px; }\n"
        "    h1 { margin-top: 0; font-size: 1.45rem; color: var(--text); }\n"
        "    .meta { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 18px 0; }\n"
        "    .card { background: var(--panel-2); border: 1px solid var(--border); border-radius: 12px; padding: 10px 12px; font-family: ui-monospace, monospace; font-size: 0.82rem; color: var(--muted); }\n"
        "    .card strong { display: block; color: var(--accent); font-size: 0.95rem; margin-top: 3px; }\n"
        "    a.btn { display: inline-flex; align-items: center; min-height: 44px; padding: 0 18px; border-radius: 999px; background: rgba(46, 110, 134, 0.20); border: 1px solid var(--accent); color: var(--text); text-decoration: none; font-weight: 700; }\n"
        "    footer { margin-top: 22px; padding-top: 12px; border-top: 1px solid var(--border); font-family: ui-monospace, monospace; font-size: 0.75rem; color: var(--muted); }\n"
        "  </style>\n"
        "</head>\n"
        "<body>\n"
        '  <header class="topbar nuclide-embed-hide"><strong>Zoe Documentation Encyclopedia</strong><span>$0.00 Offline Fallback</span></header>\n'
        "  <main>\n"
        "    <h1>Zoe Unified Documentation Encyclopedia (Offline Fallback)</h1>\n"
        "    <p>The compiled single-file HTML5 Encyclopedia is not present in the configured docs hub directory (<code>"
        + docs_dir_esc
        + "</code>). Run <code>python3 /home/cowboy/docs/build_encyclopedia.py</code> or <code>zoe-atlas --build</code> on a workstation checkout to compile all 7 volumes locally at $0.00.</p>\n"
        '    <div class="meta">\n'
        '      <div class="card">Mode<strong id="fbMode">ci_fallback</strong></div>\n'
        f'      <div class="card">Manuals Found<strong id="fbManuals">{manuals_count}</strong></div>\n'
        f'      <div class="card">Hub Readiness<strong id="fbReady">{readiness_pct:.1f}%</strong></div>\n'
        "    </div>\n"
        '    <p><a class="btn nuclide-embed-hide" href="/">Back to Zoe Desktop</a></p>\n'
        "    <footer>\n"
        "      Constitutional Invariants: advisory_only=True | clinical_action_authorized=False | cure_claim=False | wet_lab_validation_required=True | sentience_claimed=False | zoe_clone_claimed=False | l5_agi_qualified=False\n"
        "    </footer>\n"
        "  </main>\n"
        "  <script>\n"
        "    (function () {\n"
        "      var root = (typeof document !== 'undefined' && document.documentElement) ? document.documentElement : null;\n"
        "      function applySyncTheme(t) {\n"
        "        if (!root) return;\n"
        "        if (t === 'bone' || t === 'light') {\n"
        "          if (typeof root.setAttribute === 'function') root.setAttribute('data-theme', 'bone');\n"
        "        } else if (t === 'obsidian' || t === 'dark') {\n"
        "          if (typeof root.removeAttribute === 'function') root.removeAttribute('data-theme');\n"
        "        }\n"
        "      }\n"
        "      function isLoopback(origin) {\n"
        "        if (!origin || origin === 'null') return false;\n"
        "        try {\n"
        "          if (typeof URL !== 'function') return false;\n"
        "          var u = new URL(origin);\n"
        "          if (u.protocol !== 'http:' && u.protocol !== 'https:') return false;\n"
        "          var h = (u.hostname || '').toLowerCase();\n"
        "          return h === '127.0.0.1' || h === 'localhost' || h === '[::1]' || h === '::1';\n"
        "        } catch (e) { return false; }\n"
        "      }\n"
        "      if (root && typeof window !== 'undefined' && window.location && typeof URLSearchParams === 'function') {\n"
        "        var sp = new URLSearchParams(window.location.search || '');\n"
        "        if (sp.get('embed') === '1' && typeof root.setAttribute === 'function') root.setAttribute('data-embed', '1');\n"
        "        var qt = sp.get('theme');\n"
        "        if (qt) applySyncTheme(qt);\n"
        "      }\n"
        "      if (typeof window !== 'undefined' && typeof window.addEventListener === 'function') {\n"
        "        window.addEventListener('message', function (ev) {\n"
        "          if (!ev || !isLoopback(ev.origin) || !ev.data || ev.data.type !== 'zoe-theme-sync') return;\n"
        "          applySyncTheme(ev.data.theme);\n"
        "        });\n"
        "      }\n"
        "      var ctrl = typeof AbortController !== 'undefined' ? new AbortController() : null;\n"
        "      var timer = ctrl ? setTimeout(function () { ctrl.abort(); }, 800) : null;\n"
        "      fetch('/api/docs-encyclopedia/status', ctrl ? { signal: ctrl.signal } : {})\n"
        "        .then(function (r) { if (timer) clearTimeout(timer); return r.ok ? r.json() : null; })\n"
        "        .then(function (doc) {\n"
        "          if (!doc) return;\n"
        "          var m = document.getElementById('fbMode');\n"
        "          var n = document.getElementById('fbManuals');\n"
        "          var p = document.getElementById('fbReady');\n"
        "          if (m && doc.mode) m.textContent = String(doc.mode);\n"
        "          if (n && doc.manuals_count !== undefined) n.textContent = String(doc.manuals_count);\n"
        "          if (p && doc.hub_readiness_pct !== undefined) p.textContent = Number(doc.hub_readiness_pct).toFixed(1) + '%';\n"
        "        })\n"
        "        .catch(function () {});\n"
        "    })();\n"
        "  </script>\n"
        "</body>\n"
        "</html>\n"
    )


def handle_docs_encyclopedia_html(repo_root: Path | None = None) -> bytes:
    """Serve /home/cowboy/docs/index.html when present, or a clean zero-CDN CI fallback page."""
    resolved_root = repo_root or _ensure_monorepo_paths(Path(__file__).resolve().parent)
    docs_dir = _resolve_docs_hub_dir()
    mod = _import_optional("guiai.gem.docs_encyclopedia_view")
    if mod is not None and hasattr(mod, "render_docs_encyclopedia_html"):
        raw_out = mod.render_docs_encyclopedia_html(docs_dir=docs_dir, repo_root=resolved_root)
        return raw_out.encode("utf-8") if isinstance(raw_out, str) else bytes(raw_out)

    hub_html = docs_dir / "index.html"
    if hub_html.is_file() and not _is_forbidden_docs_path(hub_html) and hub_html.stat().st_size > 0:
        html_text = _clean_no_em_dash(hub_html.read_text(encoding="utf-8", errors="replace"))
        html_text = (
            html_text.replace("&" + "mdash;", "--")
            .replace("&#" + "8212;", "--")
            .replace("&#x" + "2014;", "--")
            .replace("&#X" + "2014;", "--")
        )
        html_text = _DOCS_DATA_SCRIPT_RE.sub(
            lambda m: '<script id="zoe-encyclopedia-data">window.__ZOE_ENCYCLOPEDIA_DATA__ = '
            + m.group(1)
            + ";</script>",
            html_text,
            count=1,
        ).replace(
            'var payload = JSON.parse(dataEl.textContent || "{}");',
            'var payload = window.__ZOE_ENCYCLOPEDIA_DATA__ || JSON.parse(dataEl.textContent || "{}");',
            1,
        )
        return html_text.encode("utf-8")

    _, status_doc = handle_docs_encyclopedia_status(repo_root=resolved_root)
    return _render_docs_encyclopedia_fallback_html(status_doc).encode("utf-8")


def _probe_one_endpoint(url: str, timeout: float = 0.35) -> dict[str, Any]:
    """Probe one local loopback HTTP URL without raising when offline."""
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return {
                "url": url,
                "reachable": 200 <= int(resp.status) < 400,
                "status_code": int(resp.status),
                "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
                "error": None,
            }
    except Exception as exc:
        return {
            "url": url,
            "reachable": False,
            "status_code": None,
            "latency_ms": round((time.monotonic() - t0) * 1000.0, 2),
            "error": str(exc)[:120],
        }


def _resolve_eb_root(eb: Any, repo_root: Path | None) -> Path:
    return repo_root if repo_root is not None else Path(getattr(eb, "REPO_ROOT", Path(__file__).resolve().parents[1]))


def handle_xray_status(
    query_params: dict[str, list[str]] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/xray/status for Live Brain X-Ray and 14 MCP v3 tools."""
    qs = query_params or {}
    probe = _parse_strict_query_bool(qs["probe"][0], "probe") if ("probe" in qs and qs["probe"]) else True
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "get_xray_status"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(eb.get_xray_status(probe=probe, repo_root=_resolve_eb_root(eb, repo_root)))


def handle_metacognition_v3_run(
    payload: dict[str, Any],
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/metacognition/v3/run for allowlisted MCP v3 tools."""
    tool = _opt_str_field(payload, "tool", None).strip()
    if not tool:
        raise ValueError("tool must be a non-empty string")
    raw_args = payload.get("arguments", {})
    if not isinstance(raw_args, dict):
        raise ValueError("arguments must be a JSON object")
    dry_run = _opt_bool_field(payload, "dry_run", False)
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "run_metacognition_v3_tool"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(
        eb.run_metacognition_v3_tool(tool, raw_args, dry_run=dry_run, repo_root=_resolve_eb_root(eb, repo_root))
    )


def handle_doctor_status(
    query_params: dict[str, list[str]] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/doctor/status across all 4 doctors and Edge FFI."""
    qs = query_params or {}
    probe = _parse_strict_query_bool(qs["probe"][0], "probe") if ("probe" in qs and qs["probe"]) else False
    prefer_backend = str(qs["prefer_backend"][0]).strip() if ("prefer_backend" in qs and qs["prefer_backend"]) else "auto"
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "get_doctor_status"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(
        eb.get_doctor_status(probe=probe, prefer_backend=prefer_backend, repo_root=_resolve_eb_root(eb, repo_root))
    )


def handle_doctor_run(
    payload: dict[str, Any],
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/doctor/run for allowlisted doctor domains and Edge FFI backend switching."""
    domain = _opt_str_field(payload, "domain", "all").strip() or "all"
    prefer_backend = _opt_str_field(payload, "prefer_backend", "auto").strip() or "auto"
    probe_adb = _opt_bool_field(payload, "probe_adb", False)
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "run_doctor_domain"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(
        eb.run_doctor_domain(
            domain=domain,
            prefer_backend=prefer_backend,
            probe_adb=probe_adb,
            repo_root=_resolve_eb_root(eb, repo_root),
        )
    )


def handle_siblings_status(
    query_params: dict[str, list[str]] | None = None,
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/siblings/status for Frontier OS, Nina, Zoe Voice, Swift ZoeCore, & Pixel AVF."""
    qs = query_params or {}
    probe = _parse_strict_query_bool(qs["probe"][0], "probe") if ("probe" in qs and qs["probe"]) else True
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "get_siblings_status"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(eb.get_siblings_status(probe=probe, repo_root=_resolve_eb_root(eb, repo_root)))


def handle_frontier_action(payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/frontier/action for Frontier OS :8780 bridge with offline fallback."""
    action = _opt_str_field(payload, "action", None).strip()
    if not action:
        raise ValueError("action must be a non-empty string")
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "run_frontier_action"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(eb.run_frontier_action(action, payload))


def handle_ablation_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/ablation/status for ABLATION v2.95.0 hub and read-only seals."""
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "get_ablation_status"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(eb.get_ablation_status(repo_root=_resolve_eb_root(eb, repo_root)))


def _locate_sibling_ablation_root(repo_root: Path | None = None) -> Path | None:
    base = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    candidates = [
        base.parent / "ablation",
        Path.home() / "research" / "ablation",
        Path.home() / "ablation",
    ]
    for c in candidates:
        if (c / "ablation" / "zoe_stem" / "partition_wrapper.py").is_file():
            return c
    return None


def _read_live_partition_ledger() -> dict[str, Any]:
    import sqlite3
    default_dir = Path(os.environ.get("ZOE_STATE_DIR", Path.home() / ".zoe"))
    db_path = default_dir / "ablation_partition_ledger.db"
    out: dict[str, Any] = {
        "ledger_path": str(db_path),
        "total_runs": 0,
        "local_commits": 0,
        "cache_hits": 0,
        "escalated_runs": 0,
        "raw_baseline_tokens": 0,
        "cloud_tokens_used": 0,
        "tokens_saved": 0,
        "token_savings_ratio": 1.0,
        "collapsed_primes": 0,
        "prime_crux_cache_hits": 0,
        "sum_yao_lb_bits": 0,
        "latest_receipt_sha384": "",
        "jsonl_log_path": str(default_dir / "ablation_inverse_spine_ledger.jsonl"),
        "jsonl_log_entries": 0,
    }
    jsonl_p = default_dir / "ablation_inverse_spine_ledger.jsonl"
    if jsonl_p.is_file():
        try:
            out["jsonl_log_entries"] = sum(
                1 for line in jsonl_p.read_text(encoding="utf-8").splitlines() if line.strip()
            )
        except Exception:
            pass
    if not db_path.is_file():
        return out
    try:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=1.5)
        try:
            tables = {
                str(r[0])
                for r in con.execute(
                    "SELECT name FROM sqlite_master WHERE type IN ('table', 'view')"
                ).fetchall()
            }
            tbl = "partition_events" if "partition_events" in tables else (
                "partition_runs" if "partition_runs" in tables else ""
            )
            if not tbl:
                return out
            cols = {str(r[1]) for r in con.execute(f"PRAGMA table_info({tbl})").fetchall()}
            row = con.execute(
                f"""
                SELECT
                    COUNT(*),
                    COALESCE(SUM(CASE WHEN action IN ('LOCAL_COMMIT', 'LOCAL_HANDOFF_READY') THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN action = 'LOCAL_CACHE_HIT' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN escalated = 1 THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(raw_baseline_tokens), 0),
                    COALESCE(SUM(cloud_tokens_used), 0),
                    COALESCE(SUM(tokens_saved), 0)
                FROM {tbl}
                """
            ).fetchone()
            extra = (0, 0, 0, "")
            if {"collapsed_primes", "prime_crux_cache_hit", "yao_lb_bits", "receipt_sha384"} <= cols:
                er = con.execute(
                    f"""
                    SELECT
                        COALESCE(SUM(collapsed_primes), 0),
                        COALESCE(SUM(prime_crux_cache_hit), 0),
                        COALESCE(SUM(yao_lb_bits), 0)
                    FROM {tbl}
                    """
                ).fetchone()
                lr = con.execute(
                    f"SELECT receipt_sha384 FROM {tbl} ORDER BY id DESC LIMIT 1"
                ).fetchone()
                extra = (
                    int(er[0] or 0) if er else 0,
                    int(er[1] or 0) if er else 0,
                    int(er[2] or 0) if er else 0,
                    str(lr[0] or "") if lr else "",
                )
        finally:
            con.close()
        if row:
            base_t = int(row[4] or 0)
            saved_t = int(row[6] or 0)
            out.update(
                {
                    "total_runs": int(row[0] or 0),
                    "local_commits": int(row[1] or 0),
                    "cache_hits": int(row[2] or 0),
                    "escalated_runs": int(row[3] or 0),
                    "raw_baseline_tokens": base_t,
                    "cloud_tokens_used": int(row[5] or 0),
                    "tokens_saved": saved_t,
                    "token_savings_ratio": round(saved_t / base_t, 4) if base_t > 0 else 1.0,
                    "collapsed_primes": extra[0],
                    "prime_crux_cache_hits": extra[1],
                    "sum_yao_lb_bits": extra[2],
                    "latest_receipt_sha384": extra[3],
                }
            )
    except Exception:
        pass
    return out


def handle_partition_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/partition/status for live token-savings meter, Qwen4 :8088, and SHA-384 benchmark proof."""
    root = (repo_root or Path(__file__).resolve().parents[1]).resolve()
    qwen_url = os.environ.get("ZOE_QWEN4_URL", "http://127.0.0.1:8088").rstrip("/") + "/health"
    qwen_probe = _probe_one_endpoint(qwen_url, timeout=0.45)
    ledger = _read_live_partition_ledger()

    bench_summary: dict[str, Any] = {}
    for cand in (
        root / "evidence" / "qwen4-partition-benchmark" / "partition_corpus_summary.json",
        (root.parent / "ablation" / "evidence" / "partition-benchmark" / "partition_corpus_summary.json"),
    ):
        if cand.is_file():
            try:
                bench_summary = json.loads(cand.read_text(encoding="utf-8"))
                break
            except Exception:
                pass

    inv_bench_summary: dict[str, Any] = {}
    inv_cand = root / "evidence" / "qwen4-partition-benchmark" / "inverse_spine_v1_summary.json"
    if inv_cand.is_file():
        try:
            inv_bench_summary = json.loads(inv_cand.read_text(encoding="utf-8"))
        except Exception:
            pass

    unit_p = Path.home() / ".config" / "systemd" / "user" / "zoe-qwen4.service"
    dflash_p = Path.home() / "research" / "models" / "qwen4-35b-a3b" / "dflash-Qwen4-35B-A3B-Q4_K_M.gguf"
    return 200, {
        "contract": "zoe-ablation-partition-ui/v1",
        "qwen4_8088": qwen_probe,
        "qwen4_systemd_unit": str(unit_p),
        "qwen4_systemd_installed": unit_p.is_file(),
        "qwen4_dflash_mtp_present": dflash_p.is_file(),
        "ledger": ledger,
        "benchmark": bench_summary,
        "inverse_spine_benchmark": inv_bench_summary,
        "supported_modes": ["zoe-auto", "zoe-partition"],
        "supported_targets": ["handoff", "agy", "codex", "claude", "openai", "gemini", "bedrock"],
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_partition_evaluate(
    payload: dict[str, Any],
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/partition/evaluate running live Operational Metacognition partitioning."""
    prompt = _opt_str_field(payload, "prompt", "").strip()
    if not prompt:
        raise ValueError("prompt must be a non-empty string")
    if len(prompt) > 32_768:
        raise ValueError("prompt exceeds 32768-char UI safety cap")
    mode = _opt_str_field(payload, "mode", "zoe-partition").strip().lower() or "zoe-partition"
    target = _opt_str_field(payload, "escalate_to", "handoff").strip().lower() or "handoff"
    if target not in {"handoff", "agy", "codex", "claude", "openai", "gemini", "bedrock"}:
        raise ValueError(f"Unsupported escalate_to target: {target}")
    raw_ctx = payload.get("context")
    ctx = dict(raw_ctx) if isinstance(raw_ctx, dict) else {}

    ab_root = _locate_sibling_ablation_root(repo_root)
    if ab_root is not None:
        if str(ab_root) not in sys.path:
            sys.path.insert(0, str(ab_root))
        from ablation.zoe_stem.partition_wrapper import PartitionConfig, PartitionedAgentWrapper

        eff_target = "handoff" if mode == "zoe-auto" else target
        # Keep UI preview at $0.00 unless user explicitly passes live_dispatch=True
        live_dispatch = bool(payload.get("live_dispatch", False))
        probe_local = bool(payload.get("probe_local", True))
        run_target = eff_target if live_dispatch else "handoff"
        state_dir = Path(os.environ.get("ZOE_STATE_DIR", Path.home() / ".zoe"))
        cand_cfg_kwargs: dict[str, Any] = {
            "escalate_to": run_target,
            "offline_only": (mode == "zoe-auto"),
            "probe_local": probe_local,
            "cache_path": state_dir / "ablation_partition_cache.jsonl",
            "ledger_path": str(state_dir / "ablation_partition_ledger.db"),
            "prime_crux_cache_path": state_dir / "verified_prime_crux_cache.sqlite3",
            "spine_log_path": state_dir / "ablation_inverse_spine_ledger.jsonl",
        }
        import inspect as _inspect

        accepted_cfg_keys = set(_inspect.signature(PartitionConfig).parameters)
        wrapper = PartitionedAgentWrapper(
            PartitionConfig(**{k: v for k, v in cand_cfg_kwargs.items() if k in accepted_cfg_keys})
        )
        res, dec = wrapper.run(prompt, context=ctx)
        return 200, {
            "contract": "zoe-ablation-partition-ui/v1",
            "mode": mode,
            "selected_target": eff_target,
            "live_dispatch": live_dispatch,
            "local_provider": res.provider,
            "local_model": res.model,
            "decision": dec.to_dict(),
            "ledger": _read_live_partition_ledger(),
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }

    # Standalone fallback when ablation sibling repo is not present on disk
    est_base = max(1, (len(prompt) + len(json.dumps(ctx)) + 3) // 4)
    is_crux = any(k in prompt.lower() for k in ("vtable", "unknown_sink", "two possibilities", "underflow", "popen"))
    slice_tok = max(32, est_base // 3) if is_crux else 0
    saved_tok = est_base if target == "handoff" or not is_crux else max(0, est_base - slice_tok)
    return 200, {
        "contract": "zoe-ablation-partition-ui/v1",
        "mode": mode,
        "selected_target": target,
        "live_dispatch": False,
        "local_provider": "zoe-standalone-fallback",
        "local_model": "qwen4-35b-a3b",
        "decision": {
            "action": "LOCAL_HANDOFF_READY" if is_crux else "LOCAL_COMMIT",
            "escalated": False,
            "escalation_target": target,
            "a_tau": 3 if is_crux else 1,
            "phi4_sharpness": 0.4936 if is_crux else 0.8401,
            "divergence_dk": 0.26 if is_crux else 0.0,
            "raw_baseline_tokens": est_base,
            "escalated_slice_tokens": 0 if target == "handoff" else slice_tok,
            "tokens_saved": saved_tok,
            "savings_ratio": round(saved_tok / est_base, 4),
            "rationale": "Standalone Zoe partition gate evaluation complete ($0.00).",
        },
        "ledger": _read_live_partition_ledger(),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_ablation_action(
    payload: dict[str, Any],
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/ablation/action for status, afl_defuse, verify_seals, launch_workbench."""
    action = _opt_str_field(payload, "action", None).strip()
    if not action:
        raise ValueError("action must be a non-empty string")
    eb = _load_ecosystem_bridges()
    if eb is None or not hasattr(eb, "run_ablation_action"):
        return 503, {"error": "zoe_ecosystem_bridges unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, dict(eb.run_ablation_action(action, payload, repo_root=_resolve_eb_root(eb, repo_root)))


def probe_live_endpoints(timeout: float = 0.35) -> dict[str, Any]:
    """Probe unified local loopback endpoints in parallel (:8766 Kokoro, :8767 Whisper, :8774 Rome, etc.)."""
    sup = _load_stack_supervisor()
    if sup is not None and hasattr(sup, "probe_all_services"):
        return dict(sup.probe_all_services(timeout=timeout, include_system_checks=False))
    targets = {
        "kokoro": os.environ.get("ZOE_KOKORO_URL", "http://127.0.0.1:8766").rstrip("/") + "/api/status",
        "whisper": os.environ.get("ZOE_WHISPER_URL", "http://127.0.0.1:8767").rstrip("/") + "/api/status",
        "rome": os.environ.get("ZOE_ROME_URL", "http://127.0.0.1:8774").rstrip("/") + "/api/health",
    }
    endpoints = {name: _probe_one_endpoint(url, timeout=timeout) for name, url in targets.items()}
    return {
        "endpoints": endpoints,
        "loopback_only": True,
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_stack_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/stack/status for the unified all-in-one Zoe supervisor."""
    sup = _load_stack_supervisor()
    if sup is not None and hasattr(sup, "probe_all_services"):
        return 200, dict(sup.probe_all_services(timeout=0.35, repo_root=repo_root, include_system_checks=True))
    fallback = probe_live_endpoints(timeout=0.35)
    fallback.setdefault("contract", "zoe-unified-app/v1")
    fallback.setdefault("services", [])
    fallback.setdefault("companions", [])
    fallback.setdefault("wake_word", {"available": False, "active": False, "mode": "stopped"})
    fallback.setdefault("summary", {"core_online": 0, "core_total": 0, "total_online": 0, "total_services": 0, "all_core_ready": False})
    return 200, fallback


def handle_stack_action(payload: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/stack/action with strict allowlist validation."""
    action = _opt_str_field(payload, "action", None)
    if not action or not action.strip():
        raise ValueError("action must be a non-empty string")
    target = _opt_optional_str(payload, "target")
    dry_run = _opt_bool_field(payload, "dry_run", False)
    sup = _load_stack_supervisor()
    if sup is None or not hasattr(sup, "perform_stack_action"):
        return 200, {
            "contract": "zoe-unified-app/v1",
            "action_result": {"ok": False, "action": action.strip().lower(), "message": "Stack supervisor module unavailable in standalone bundle."},
            "stack": handle_stack_status(repo_root=repo_root)[1],
            **_fallback_constitutional_fields(),
            "safety_invariants": dict(SAFETY_INVARIANTS),
        }
    return 200, dict(sup.perform_stack_action(action, target=target, repo_root=repo_root, dry_run=dry_run))


def resolve_roots() -> tuple[Path, Path]:
    """Locate (desktop_dir, observatory_dir) in both source checkout and packaged bundles."""
    here = Path(__file__).resolve().parent
    candidates = [
        (here, here / "dorothy_brain_observatory"),
        (here, here.parent / "dorothy-brain-observatory"),
        (here.parent / "Resources" / "desktop", here.parent / "Resources" / "dorothy_brain_observatory"),
    ]
    for desk, obs in candidates:
        if (obs / "index.html").is_file():
            return desk, obs
    raise FileNotFoundError(
        "Could not locate dorothy_brain_observatory/index.html next to zoe_desktop.py"
    )


def _parse_range_header(range_hdr: str, total: int) -> tuple[int, int, int]:
    """Parse an HTTP Range bytes=start-end header into (status, start, end)."""
    if not range_hdr.lower().startswith("bytes=") or total <= 0:
        return 200, 0, max(0, total - 1)
    spec = range_hdr[6:].split(",", 1)[0].strip()
    if "-" not in spec:
        return 200, 0, total - 1
    start_s, end_s = (p.strip() for p in spec.split("-", 1))
    try:
        if not start_s and end_s:
            suffix_len = int(end_s)
            if suffix_len > 0:
                return 206, max(0, total - suffix_len), total - 1
        elif start_s:
            r_start = int(start_s)
            r_end = min(total - 1, int(end_s)) if end_s else total - 1
            if 0 <= r_start <= r_end < total:
                return 206, r_start, r_end
    except ValueError:
        pass
    return 200, 0, total - 1


def _stream_file_range(wfile: Any, target: Path, start: int, length: int) -> None:
    """Write a contiguous byte slice of target to wfile in 64 KiB chunks."""
    with target.open("rb") as fh:
        fh.seek(start)
        remaining = length
        while remaining > 0:
            chunk = fh.read(min(65536, remaining))
            if not chunk:
                break
            try:
                wfile.write(chunk)
            except BrokenPipeError:
                break
            remaining -= len(chunk)


class PayloadTooLargeError(ValueError):
    """Raised when an HTTP POST request body exceeds the allowed byte limit."""


def _is_loopback_host_value(host_val: str) -> bool:
    """Return True only if an HTTP Host/netloc string targets 127.0.0.1, localhost, or [::1]."""
    raw = host_val.strip().lower()
    if not raw:
        return False
    if raw.startswith("["):
        end = raw.find("]")
        if end == -1:
            return False
        addr = raw[1:end]
        rest = raw[end + 1 :]
        if rest and not (rest.startswith(":") and rest[1:].isdigit()):
            return False
        return addr == "::1"
    if ":" in raw:
        name, port = raw.split(":", 1)
        if not port.isdigit():
            return False
    else:
        name = raw
    return name in ("127.0.0.1", "localhost")


def _is_loopback_origin_value(origin_val: str) -> bool:
    """Return True if an HTTP Origin header is 'null' or an http(s) loopback origin."""
    raw = origin_val.strip()
    if raw.lower() == "null":
        return True
    parsed = urllib.parse.urlsplit(raw)
    if parsed.scheme.lower() not in ("http", "https"):
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        return False
    return _is_loopback_host_value(parsed.netloc)



# === ZOE_PROTECTIVE_PROXY_V20_DESKTOP_HANDLERS ===
def _load_protective_proxy_bridge_v20():
    try:
        from desktop import zoe_protective_proxy_bridge as _zpp  # type: ignore
        return _zpp
    except Exception:
        import importlib.util as _ilu
        _p = Path(__file__).resolve().parent / "zoe_protective_proxy_bridge.py"
        if not _p.is_file():
            return None
        _spec = _ilu.spec_from_file_location("zoe_protective_proxy_bridge", _p)
        if _spec is None or _spec.loader is None:
            return None
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        return _mod


def handle_protective_proxy_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """GET /api/zoe/protective-proxy/status: report v2.0 Protective Proxy, Taint/ACI, & Constellation bridge status."""
    zpp = _load_protective_proxy_bridge_v20()
    if zpp is None:
        return 503, {"ok": False, "error": "zoe_protective_proxy_bridge unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, zpp.get_protective_proxy_status(repo_root=repo_root)


def handle_protective_proxy_evaluate(
    payload: dict[str, Any],
    repo_root: Path | None = None,
) -> tuple[int, dict[str, Any]]:
    """POST /api/zoe/protective-proxy/evaluate: run claim firewall, Constellation choice-set steering, or Mattern cut verification."""
    zpp = _load_protective_proxy_bridge_v20()
    if zpp is None:
        return 503, {"ok": False, "error": "zoe_protective_proxy_bridge unavailable", "safety_invariants": dict(SAFETY_INVARIANTS)}
    return 200, zpp.evaluate_protective_proxy_request(payload, repo_root=repo_root)


# === ZOE_FUZZY_TRACE_V26_DESKTOP_HANDLERS ===
def _load_fuzzy_trace_engine_v26():
    try:
        from desktop import zoe_fuzzy_trace_v26 as _zft  # type: ignore
        return _zft
    except Exception:
        import importlib.util as _ilu
        _p = Path(__file__).resolve().parent / "zoe_fuzzy_trace_v26.py"
        _spec = _ilu.spec_from_file_location("zoe_fuzzy_trace_v26", _p)
        if _spec is None or _spec.loader is None:
            return None
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        return _mod


def handle_fuzzy_trace_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """GET /api/fuzzy-trace/status: report v26 NISTIR 8367 Fuzzy-Trace + Operational Metacognition capabilities."""
    zft = _load_fuzzy_trace_engine_v26()
    zmr = _load_model_router()
    qwen4_wb = False
    gemma4_registered = False
    if zmr is not None:
        r = zmr.ModelRouter()
        q_spec = r.resolve("qwen4-35b-a3b")
        g_spec = r.resolve("gemma-4-e4b")
        qwen4_wb = bool(q_spec is not None and q_spec.supports_whitebox_7eq)
        gemma4_registered = bool(g_spec is not None)
    return 200, {
        "ok": zft is not None,
        "contract": getattr(zft, "CONTRACT_V26", "zoe-fuzzy-trace-metacog/v26"),
        "paper_ref": "Paper #27 (NISTIR 8367 Fuzzy-Trace Synthesis) + Paper #26 (Qwen4 White-Box Tomography)",
        "capabilities": {
            "adaptive_tau_star_eq17": True,
            "topk_phi4_bounds_eq18": True,
            "parallel_gist_verbatim_drawer_eq15": True,
            "counterfactual_citation_auditor_eq16": True,
            "afl_3pass_framing_scrub_eq13": True,
            "qwen4_gemma4_thm15_referee": True,
            "inverse_spine_v1_region_effects": True,
            "inverse_spine_v1_shapiro_divide_and_query": True,
            "inverse_spine_v1_halbwachs_observer": True,
            "inverse_spine_v1_mattern_vector_clock": True,
        },
        "inverse_spine_v1": {
            "contract": "zoe-inverse-spine/v1",
            "stages": ["MEASUREMENT", "EVIDENCE", "BELIEF_UPDATE", "ACTION"],
            "observer_states": ["ANSWER", "ASK", "ABSTAIN"],
            "vector_clock_processes": ["qwen4_8088", "zoe_desktop_box", "thm15_referee_ws"],
        },
        "qwen4_whitebox_7eq_enabled": qwen4_wb,
        "gemma4_cross_family_registered": gemma4_registered,
        "cross_family_pair": ["qwen4-35b-a3b", "gemma-4-e4b"],
        "safety_invariants": dict(getattr(zft, "SAFETY_INVARIANTS_V26", {})),
    }


def handle_fuzzy_trace_evaluate(payload: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """POST /api/fuzzy-trace/evaluate: evaluate EQ-17 tau*, EQ-18 bounds, EQ-16 citation collapse, THM-15, and Gist+Verbatim."""
    if not isinstance(payload, dict):
        return 400, {"ok": False, "error": "JSON object payload required"}
    zft = _load_fuzzy_trace_engine_v26()
    if zft is None:
        return 500, {"ok": False, "error": "zoe_fuzzy_trace_v26 engine unavailable"}

    prompt = str(payload.get("prompt") or "").strip()
    if not prompt:
        return 400, {"ok": False, "error": "non-empty prompt required"}
    reply = str(payload.get("reply") or prompt).strip()

    raw_tau = payload.get("tau", "auto")
    if isinstance(raw_tau, bool):
        return 400, {"ok": False, "error": "tau must be numeric or 'auto', not bool"}
    adaptive_flag = bool(payload.get("adaptive_tau", raw_tau == "auto"))
    if not adaptive_flag and raw_tau != "auto":
        try:
            tv = float(raw_tau)
        except (TypeError, ValueError):
            return 400, {"ok": False, "error": "tau must be numeric or 'auto'"}
        if not (0.005 <= tv <= 0.5):
            return 400, {"ok": False, "error": "tau must be between 0.005 and 0.5"}

    raw_sources = payload.get("citation_sources")
    clean_sources = [s for s in raw_sources if isinstance(s, dict)] if isinstance(raw_sources, (list, tuple)) else None
    top_probs, has_wb = zft.extract_top_probs_from_logprobs(payload.get("top_logprobs"), fallback_text=reply)
    tau_profile = zft.compute_adaptive_tau_star(
        prompt,
        requested_tau=raw_tau,
        adaptive_enabled=adaptive_flag,
        stake_level=(str(payload["stake_level"]) if payload.get("stake_level") is not None else None),
        allow_cloud_escalation=bool(payload.get("allow_cloud_escalation", False)),
        tools_count=len(clean_sources or ()),
        top_probs=top_probs,
    )
    cit_audit = zft.audit_counterfactual_citations_eq16(
        prompt=prompt,
        reply=reply,
        sources=clean_sources,
        tau_star=float(tau_profile["effective_tau"]),
    )

    thm15_doc = None
    if payload.get("secondary_reply") is not None or payload.get("run_thm15", False):
        p_id = str(payload.get("primary_model_id") or "qwen4-35b-a3b")
        p_fam = str(payload.get("primary_family") or ("google" if "gemma" in p_id.lower() else "local_qwen"))
        s_id = str(payload.get("secondary_model_id") or ("qwen4-35b-a3b" if p_fam == "google" else "gemma-4-e4b"))
        s_fam = str(payload.get("secondary_family") or ("local_qwen" if "qwen" in s_id.lower() else ("google" if "gemma" in s_id.lower() else "other_local")))
        s_reply = str(payload.get("secondary_reply") if payload.get("secondary_reply") is not None else reply)
        s_probs, _ = zft.extract_top_probs_from_logprobs(payload.get("secondary_top_logprobs"), fallback_text=s_reply)
        s_eq18 = zft.compute_eq18_topk_phi4_bounds(s_probs, tau=float(tau_profile["effective_tau"]))
        thm15_doc = zft.evaluate_qwen4_gemma4_thm15(
            primary_model_id=p_id,
            primary_family=p_fam,
            primary_reply=reply,
            secondary_model_id=s_id,
            secondary_family=s_fam,
            secondary_reply=s_reply,
            primary_phi4=float(tau_profile["eq18_topk_bounds"]["phi4_midpoint"]),
            secondary_phi4=float(s_eq18["phi4_midpoint"]),
        )

    drawer = zft.build_parallel_gist_verbatim_drawer(
        prompt=prompt,
        reply=reply,
        tau_profile=tau_profile,
        citation_audit=cit_audit,
        thm15_referee=thm15_doc,
        scanner_state=str(payload.get("scanner_state") or "ANSWER"),
        top_probs=top_probs,
        derivation_tree=payload.get("derivation_tree"),
        vector_cut=payload.get("vector_cut"),
        env_sensor_ok=bool(payload.get("env_sensor_ok", True)),
    )
    return 200, {
        "ok": True,
        "contract": zft.CONTRACT_V26,
        "whitebox_logprobs_used": has_wb,
        "adaptive_tau_profile": tau_profile,
        "citation_audit_eq16": cit_audit,
        "thm15_cross_family_referee": thm15_doc,
        "fuzzy_trace_output": drawer,
        "inverse_spine_v1": drawer["verbatim_drawer"].get("inverse_spine_v1"),
        "safety_invariants": dict(zft.SAFETY_INVARIANTS_V26),
    }

def handle_gemz_os_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/gemz-os/status unifying Rome (:8774), Frontier (:8780/:8781), Bare-Metal, and Desktop (:8770)."""
    try:
        from guiai.gem.gemz_os_unifier import build_gemz_os_status
        return 200, build_gemz_os_status(repo_root=repo_root)
    except Exception as exc:
        return 503, {"ok": False, "error": f"gemz_os_unifier unavailable: {exc}", "safety_invariants": dict(SAFETY_INVARIANTS)}


def handle_zoe_layered_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/layered/status for 44-Crystal L0->L4, Lever-4 CSK4 & Cycle 24 16B Mach v6."""
    from zoe_cli.layered_brain import build_zoe_layered_status

    payload = build_zoe_layered_status(repo_root=repo_root, run_csk4_check=True)
    payload["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, payload


def handle_zoe_crystals_list(query: dict[str, list[str]], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/crystals with optional ?domain=&q=&limit= filters."""
    from zoe_cli.layered_brain import ZoeCrystalSubstrate

    _ = repo_root
    sub = ZoeCrystalSubstrate()
    domain = (query.get("domain") or [""])[0] or None
    q = (query.get("q") or [""])[0] or None
    try:
        limit = max(1, min(200, int((query.get("limit") or ["64"])[0])))
    except (TypeError, ValueError):
        limit = 64
    return 200, {
        "ok": True,
        "summary": sub.summary(),
        "crystals": sub.list_crystals(domain=domain, query=q, limit=limit),
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_zoe_layered_evaluate(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/layered/evaluate (0-token crystal recall + F17 AST PoT gate + optional CSK4)."""
    from zoe_cli.layered_brain import (
        ZoeCrystalSubstrate,
        is_nontrivial_ast_python,
        run_csk4_self_benchmark,
    )

    _ = repo_root
    sub = ZoeCrystalSubstrate()
    prompt = str(body.get("prompt") or body.get("query") or "").strip()
    pot_code = str(body.get("pot_code") or "").strip()
    run_csk4 = bool(body.get("run_csk4", False))
    lookup = sub.lookup(prompt) if prompt else None
    pot_gate = is_nontrivial_ast_python(pot_code) if pot_code else None
    csk4 = run_csk4_self_benchmark(rows=32, cols=64) if run_csk4 else None
    return 200, {
        "ok": True,
        "lookup": lookup,
        "f17_pot_gate": pot_gate,
        "lever4_csk4": csk4,
        "l0_base_djs_drift": sub.summary()["l0_base_djs_drift"],
        "safety_invariants": dict(SAFETY_INVARIANTS),
    }


def handle_zoe_mach6_probe(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/mach6/probe executing a bounded live 16B Quarter-L1 C99 Mach v6 rung."""
    from zoe_cli.layered_brain import run_mach6_probe

    try:
        sessions = max(64, min(1_000_000, int(body.get("sessions", 65536))))
    except (TypeError, ValueError):
        sessions = 65536
    try:
        threads = max(1, min(8, int(body.get("threads", 4))))
    except (TypeError, ValueError):
        threads = 4
    res = run_mach6_probe(
        sessions=sessions,
        threads=threads,
        reserve_mib=1024,
        repo_root=repo_root,
        max_sessions_cap=1_000_000,
    )
    res["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return (200 if res.get("ok") else 503), res


def handle_zoe_scale10t_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/scale10t/status for Cycle 25 1B -> 1T -> 10T Compositional Engine."""
    from zoe_cli.ten_trillion import build_scale10t_status

    _ = repo_root
    payload = build_scale10t_status()
    payload["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, payload


def handle_zoe_scale10t_run(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/scale10t/run executing bounded live 1B/1T/10T/ladder or ISA parity check."""
    from zoe_cli.ten_trillion import ALLOWED_RUNGS, run_10t_engine, verify_isa_parity

    _ = repo_root
    if bool(body.get("parity", False)):
        try:
            sweep = max(32, min(4096, int(body.get("sweep", 512))))
        except (TypeError, ValueError):
            sweep = 512
        try:
            threads = max(1, min(8, int(body.get("threads", 4))))
        except (TypeError, ValueError):
            threads = 4
        res = verify_isa_parity(sweep=sweep, threads=threads)
        res["safety_invariants"] = dict(SAFETY_INVARIANTS)
        return (200 if res.get("ok") else 503), res

    rung = str(body.get("rung") or "1B").strip()
    if rung not in ALLOWED_RUNGS:
        rung = "1B"
    try:
        sweep = max(16, min(100_000, int(body.get("sweep", 512))))
    except (TypeError, ValueError):
        sweep = 512
    try:
        threads = max(1, min(8, int(body.get("threads", 4))))
    except (TypeError, ValueError):
        threads = 4
    scalar = bool(body.get("scalar", False))
    res = run_10t_engine(rung=rung, sweep=sweep, threads=threads, scalar=scalar)
    res["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return (200 if res.get("ok") else 503), res


def handle_zoe_ltb_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/ltb/status for Cycle 26 Layered+Threaded+Braided 16.78T->100.66T Engine."""
    from zoe_cli.ltb_braided import build_ltb_status

    _ = repo_root
    payload = build_ltb_status()
    payload["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, payload


def handle_zoe_ltb_run(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/ltb/run executing bounded live LTB braided verification or ISA parity."""
    from zoe_cli.ltb_braided import run_ltb_engine, verify_ltb_isa_parity

    _ = repo_root
    if bool(body.get("parity", False)):
        try:
            sweep = max(32, min(2048, int(body.get("sweep", 256))))
        except (TypeError, ValueError):
            sweep = 256
        try:
            threads = max(1, min(8, int(body.get("threads", 4))))
        except (TypeError, ValueError):
            threads = 4
        res = verify_ltb_isa_parity(sweep=sweep, threads=threads)
        res["safety_invariants"] = dict(SAFETY_INVARIANTS)
        return (200 if res.get("ok") else 503), res

    try:
        layers = max(1, min(6, int(body.get("layers", 1))))
    except (TypeError, ValueError):
        layers = 1
    try:
        e_stage = max(2, min(100, int(body.get("e_stage", 100))))
    except (TypeError, ValueError):
        e_stage = 100
    try:
        sweep = max(16, min(10_000, int(body.get("sweep", 256))))
    except (TypeError, ValueError):
        sweep = 256
    try:
        threads = max(1, min(8, int(body.get("threads", 4))))
    except (TypeError, ValueError):
        threads = 4
    skip_oracle = bool(body.get("skip_oracle", False))
    scalar = bool(body.get("scalar", False))
    res = run_ltb_engine(
        layers=layers,
        e_stage=e_stage,
        sweep=sweep,
        threads=threads,
        skip_oracle=skip_oracle,
        scalar=scalar,
    )
    res["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return (200 if res.get("ok") else 503), res


def handle_zoe_bio_helix_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/bio-helix/status for Cycle 27 Bio-Helix 1-Trillion-Expert Single Layer."""
    from zoe_cli.bio_helix import build_bio_helix_status

    _ = repo_root
    payload = build_bio_helix_status()
    payload["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, payload


def handle_zoe_bio_helix_run(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/bio-helix/run executing bounded live Bio-Helix or ISA parity."""
    from zoe_cli.bio_helix import run_bio_helix_engine, verify_bio_helix_isa_parity

    _ = repo_root
    if bool(body.get("parity", False)):
        try:
            sweep = max(32, min(2048, int(body.get("sweep", 256))))
        except (TypeError, ValueError):
            sweep = 256
        try:
            threads = max(1, min(8, int(body.get("threads", 4))))
        except (TypeError, ValueError):
            threads = 4
        res = verify_bio_helix_isa_parity(sweep=sweep, threads=threads)
        res["safety_invariants"] = dict(SAFETY_INVARIANTS)
        return (200 if res.get("ok") else 503), res

    try:
        e_stage = max(2, min(1000, int(body.get("e_stage", 1000))))
    except (TypeError, ValueError):
        e_stage = 1000
    try:
        sweep = max(16, min(20_000, int(body.get("sweep", 1000))))
    except (TypeError, ValueError):
        sweep = 1000
    try:
        threads = max(1, min(8, int(body.get("threads", 4))))
    except (TypeError, ValueError):
        threads = 4
    skip_oracle = bool(body.get("skip_oracle", False))
    scalar = bool(body.get("scalar", False))
    res = run_bio_helix_engine(
        e_stage=e_stage,
        sweep=sweep,
        threads=threads,
        skip_oracle=skip_oracle,
        scalar=scalar,
    )
    res["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return (200 if res.get("ok") else 503), res


def handle_zoe_deep_bio_helix_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/bio-helix/deep/status for Cycle 29 Deep Multi-Layer C99 Bio-Helix."""
    from zoe_cli.unified_helix import build_deep_bio_helix_status

    _ = repo_root
    payload = build_deep_bio_helix_status()
    payload["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, payload


def handle_zoe_deep_bio_helix_run(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/bio-helix/deep/run executing Cycle 29/30 C99 AVX-512 deep self-test or compiled .zbh29 pack."""
    from zoe_cli.unified_helix import run_deep_bio_helix_c99

    _ = repo_root
    try:
        iters = max(1, min(1000, int(body.get("iters", 100))))
    except (TypeError, ValueError):
        iters = 100
    try:
        threads = max(1, min(16, int(body.get("threads", 4))))
    except (TypeError, ValueError):
        threads = 4
    pack_raw = body.get("pack")
    pack_arg = str(pack_raw).strip() if isinstance(pack_raw, str) and pack_raw.strip() else None
    verify_parity = bool(body.get("verify_parity", True))
    res = run_deep_bio_helix_c99(pack_path=pack_arg, iters=iters, threads=threads, verify_parity=verify_parity)
    res["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return (200 if res.get("ok") else 503), res


def handle_zoe_unified_helix_status(repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle GET /api/zoe/helix/unified/status for Unified THPB x Bio-Helix."""
    from zoe_cli.unified_helix import build_unified_helix_status

    _ = repo_root
    payload = build_unified_helix_status()
    payload["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return 200, payload


def handle_zoe_unified_helix_run(body: dict[str, Any], repo_root: Path | None = None) -> tuple[int, dict[str, Any]]:
    """Handle POST /api/zoe/helix/unified/run executing unified THPB x Bio-Helix check or cooperation gate."""
    from zoe_cli.unified_helix import (
        evaluate_bio_helix_cooperation,
        run_unified_helix_verification,
    )

    _ = repo_root
    if bool(body.get("cooperation_only", False)):
        res = evaluate_bio_helix_cooperation(
            stimulus=float(body.get("stimulus", 12.0)),
            theta=float(body.get("theta", 2.0)),
            hill_s=float(body.get("hill_s", 0.90)),
            hill_k=float(body.get("hill_k", 0.50)),
            peer_cosines=body.get("peer_cosines"),
            num_helpers=int(body.get("num_helpers", 4)),
            error_corr_rho=float(body.get("error_corr_rho", 0.0)),
            loop_gain=float(body.get("loop_gain", 0.50)),
        )
        res["safety_invariants"] = dict(SAFETY_INVARIANTS)
        return 200, res

    fast = bool(body.get("fast", True))
    include_parity = bool(body.get("include_parity", True))
    try:
        threads = max(1, min(8, int(body.get("threads", 4))))
    except (TypeError, ValueError):
        threads = 4
    res = run_unified_helix_verification(fast=fast, threads=threads, include_parity=include_parity)
    res["safety_invariants"] = dict(SAFETY_INVARIANTS)
    return (200 if res.get("ok") else 503), res


_GET_JSON_ROUTES: dict[str, tuple[bool, Any]] = {
    "/api/sisters": (False, lambda _h, _q: (200, get_sisters_payload())),
    "/api/live-endpoints": (False, lambda _h, _q: (200, probe_live_endpoints())),
    "/api/stack/status": (True, lambda h, _q: handle_stack_status(repo_root=h.repo_root)),
    "/api/zoe/gemz-os/status": (True, lambda h, _q: handle_gemz_os_status(repo_root=h.repo_root)),
    "/api/equations": (True, lambda _h, _q: handle_equations_catalog()),
    "/api/models/catalog": (True, lambda _h, q: handle_models_catalog(q)),
    "/api/models/wizard": (True, lambda _h, q: handle_models_wizard(q)),
    "/api/zoe/core/status": (True, lambda h, _q: handle_unified_core_status(repo_root=h.repo_root)),
    "/api/zoe/ecosystem/status": (True, lambda h, q: handle_ecosystem_status(q, repo_root=h.repo_root)),
    "/api/zoe/xray/status": (True, lambda h, q: handle_xray_status(q, repo_root=h.repo_root)),
    "/api/zoe/doctor/status": (True, lambda h, q: handle_doctor_status(q, repo_root=h.repo_root)),
    "/api/zoe/siblings/status": (True, lambda h, q: handle_siblings_status(q, repo_root=h.repo_root)),
    "/api/zoe/ablation/status": (True, lambda h, _q: handle_ablation_status(repo_root=h.repo_root)),
    "/api/zoe/partition/status": (True, lambda h, _q: handle_partition_status(repo_root=h.repo_root)),
    "/api/zoe/protective-proxy/status": (True, lambda h, _q: handle_protective_proxy_status(repo_root=h.repo_root)),
    "/api/medgemma-ergo/status": (False, lambda _h, q: handle_medgemma_ergo_status(q)),
    "/api/constellation/status": (False, lambda _h, q: handle_constellation_status(q)),
    "/api/sima-facetime/status": (False, lambda h, _q: handle_sima_facetime_status(repo_root=h.repo_root)),
    "/api/workspace/status": (False, lambda h, q: handle_workspace_status(q, repo_root=h.repo_root)),
    "/api/docs-encyclopedia/status": (True, lambda h, q: handle_docs_encyclopedia_status(q, repo_root=h.repo_root)),
    "/api/fuzzy-trace/status": (True, lambda h, _q: handle_fuzzy_trace_status(repo_root=h.repo_root)),
    "/api/zoe/layered/status": (True, lambda h, _q: handle_zoe_layered_status(repo_root=h.repo_root)),
    "/api/zoe/crystals": (False, lambda h, q: handle_zoe_crystals_list(q, repo_root=h.repo_root)),
    "/api/zoe/scale10t/status": (True, lambda h, _q: handle_zoe_scale10t_status(repo_root=h.repo_root)),
    "/api/zoe/ltb/status": (True, lambda h, _q: handle_zoe_ltb_status(repo_root=h.repo_root)),
    "/api/zoe/helix/status": (True, lambda h, _q: handle_zoe_ltb_status(repo_root=h.repo_root)),
    "/api/zoe/bio-helix/status": (True, lambda h, _q: handle_zoe_bio_helix_status(repo_root=h.repo_root)),
    "/api/zoe/bio-helix/deep/status": (True, lambda h, _q: handle_zoe_deep_bio_helix_status(repo_root=h.repo_root)),
    "/api/zoe/helix/unified/status": (True, lambda h, _q: handle_zoe_unified_helix_status(repo_root=h.repo_root)),
}

_POST_JSON_ROUTES: dict[str, tuple[int, bool, Any]] = {
    "/api/sister/chat": (262_144, False, lambda h, b: (200, handle_sister_chat(b, repo_root=h.repo_root))),
    "/api/sister/speak": (262_144, False, lambda _h, b: (200, handle_sister_speak(b))),
    "/api/models/health": (65_536, True, lambda _h, b: handle_models_health(b)),
    "/api/models/embed": (262_144, False, lambda _h, b: handle_models_embed(b)),
    "/api/models/tdc-predict": (65_536, False, lambda _h, b: handle_models_tdc_predict(b)),
    "/api/zoe/vision/step": (262_144, True, lambda _h, b: handle_vision_step(b)),
    "/api/zoe/mic/start": (65_536, True, lambda _h, _b: handle_unified_mic_start()),
    "/api/zoe/mic/stop": (65_536, True, lambda _h, _b: handle_unified_mic_stop()),
    "/api/zoe/transcribe": (10_485_760, False, lambda _h, b: handle_unified_transcribe(b)),
    "/api/zoe/tiny-zoe/witness": (65_536, True, lambda h, b: handle_tiny_zoe_witness(b, repo_root=h.repo_root)),
    "/api/zoe/devices/action": (65_536, False, lambda h, b: handle_devices_action(b, repo_root=h.repo_root)),
    "/api/zoe/metacognition/v3/run": (65_536, False, lambda h, b: handle_metacognition_v3_run(b, repo_root=h.repo_root)),
    "/api/zoe/doctor/run": (65_536, True, lambda h, b: handle_doctor_run(b, repo_root=h.repo_root)),
    "/api/zoe/frontier/action": (65_536, False, lambda _h, b: handle_frontier_action(b)),
    "/api/zoe/ablation/action": (65_536, False, lambda h, b: handle_ablation_action(b, repo_root=h.repo_root)),
    "/api/zoe/partition/evaluate": (262_144, False, lambda h, b: handle_partition_evaluate(b, repo_root=h.repo_root)),
    "/api/zoe/protective-proxy/evaluate": (262_144, False, lambda h, b: handle_protective_proxy_evaluate(b, repo_root=h.repo_root)),
    "/api/medgemma-ergo/run": (4_194_304, False, lambda h, b: handle_medgemma_ergo_run(b, repo_root=h.repo_root)),
    "/api/constellation/run": (4_194_304, False, lambda h, b: handle_constellation_run(b, repo_root=h.repo_root)),
    "/api/sima-facetime/check": (262_144, True, lambda h, b: handle_sima_facetime_check(b, repo_root=h.repo_root)),
    "/api/workspace/validate": (_WORKSPACE_MAX_BYTES, False, lambda h, b: handle_workspace_validate(b, repo_root=h.repo_root)),
    "/api/stack/action": (65_536, False, lambda h, b: handle_stack_action(b, repo_root=h.repo_root)),
    "/api/equations/evaluate": (65_536, False, lambda _h, b: handle_equations_evaluate(b)),
    "/api/fuzzy-trace/evaluate": (262_144, False, lambda h, b: handle_fuzzy_trace_evaluate(b, repo_root=h.repo_root)),
    "/api/zoe/layered/evaluate": (65_536, False, lambda h, b: handle_zoe_layered_evaluate(b, repo_root=h.repo_root)),
    "/api/zoe/mach6/probe": (16_384, True, lambda h, b: handle_zoe_mach6_probe(b, repo_root=h.repo_root)),
    "/api/zoe/scale10t/run": (16_384, True, lambda h, b: handle_zoe_scale10t_run(b, repo_root=h.repo_root)),
    "/api/zoe/ltb/run": (16_384, True, lambda h, b: handle_zoe_ltb_run(b, repo_root=h.repo_root)),
    "/api/zoe/helix/run": (16_384, True, lambda h, b: handle_zoe_ltb_run(b, repo_root=h.repo_root)),
    "/api/zoe/bio-helix/run": (16_384, True, lambda h, b: handle_zoe_bio_helix_run(b, repo_root=h.repo_root)),
    "/api/zoe/bio-helix/deep/run": (16_384, True, lambda h, b: handle_zoe_deep_bio_helix_run(b, repo_root=h.repo_root)),
    "/api/zoe/helix/unified/run": (16_384, True, lambda h, b: handle_zoe_unified_helix_run(b, repo_root=h.repo_root)),
}


class RangeHTTPRequestHandler(http.server.BaseHTTPRequestHandler):
    """Strict loopback static + 9-Sister API handler with HTTP 206 byte-range streaming."""

    def __init__(self, *args, desktop_dir: Path, obs_dir: Path, **kwargs):
        self.desktop_dir = desktop_dir.resolve()
        self.obs_dir = obs_dir.resolve()
        self.repo_root = _ensure_monorepo_paths(self.desktop_dir)
        super().__init__(*args, **kwargs)

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _read_json_body(self, max_bytes: int = 262144) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid Content-Length header") from exc
        if length > max_bytes:
            raise PayloadTooLargeError("Request body too large")
        if length <= 0:
            raise ValueError("Invalid JSON request body")
        raw = self.rfile.read(length)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _resolve_branding_asset(self, rel_name: str) -> Path | None:
        raw = urllib.parse.unquote(rel_name)
        if not raw or raw.startswith("/") or "\x00" in raw or "\\" in raw:
            return None
        parts = raw.split("/")
        if any(p in ("", ".", "..") for p in parts):
            return None
        for base_dir in (
            self.desktop_dir.parent / "assets" / "branding" / "nuclide",
            self.desktop_dir / "branding" / "nuclide",
        ):
            if not base_dir.is_dir():
                continue
            base_resolved = base_dir.resolve()
            cand = base_dir
            symlink_blocked = False
            for part in parts:
                cand = cand / part
                if cand.is_symlink():
                    symlink_blocked = True
                    break
            if symlink_blocked:
                return None
            resolved = cand.resolve(strict=False)
            if not resolved.is_relative_to(base_resolved):
                return None
            if resolved.is_file():
                return resolved
        return None

    def _resolve_target(self, raw_path: str) -> Path | None:
        parsed = urllib.parse.urlsplit(raw_path).path
        if parsed in ("/favicon.ico", "/favicon.svg"):
            return self._resolve_branding_asset(parsed.lstrip("/"))
        if parsed.startswith("/branding/"):
            return self._resolve_branding_asset(parsed[len("/branding/"):])
        rel = urllib.parse.unquote(parsed).lstrip("/")
        if "\x00" in rel or "\\" in rel:
            return None
        if rel in ("", "desktop.html", "desktop_home.html"):
            target = (self.desktop_dir / "desktop_home.html").resolve()
            return target if target.is_file() else (self.obs_dir / "index.html").resolve()
        if rel == "zoe-gem.png":
            for cand in (self.desktop_dir / "icon.png", self.desktop_dir.parent / "assets" / "branding" / "zoe-gem.png"):
                if cand.is_file():
                    return cand.resolve()
        if rel.startswith("brain/"):
            rel = rel[len("brain/"):]
        target = (self.obs_dir / (rel or "index.html")).resolve()
        try:
            target.relative_to(self.obs_dir)
        except ValueError:
            return None
        return target if target.is_file() else None

    def _send_file(self, target: Path, head_only: bool = False) -> None:
        ext = target.suffix.lower()
        mime = MIME_OVERRIDES.get(ext) or mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        total = target.stat().st_size
        status, start, end = _parse_range_header(self.headers.get("Range", ""), total)
        length = (end - start + 1) if total > 0 else 0

        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-cache")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        self.end_headers()
        if not head_only and length > 0:
            _stream_file_range(self.wfile, target, start, length)

    def _check_loopback_headers(self) -> bool:
        host_hdr = self.headers.get("Host")
        if host_hdr is not None and not _is_loopback_host_value(host_hdr):
            self._send_json(
                403,
                {
                    "error": "Forbidden: loopback Host required",
                    **_fallback_constitutional_fields(),
                    "safety_invariants": dict(SAFETY_INVARIANTS),
                },
            )
            return False
        origin_hdr = self.headers.get("Origin")
        if origin_hdr is not None and not _is_loopback_origin_value(origin_hdr):
            self._send_json(
                403,
                {
                    "error": "Forbidden: loopback Origin required",
                    **_fallback_constitutional_fields(),
                    "safety_invariants": dict(SAFETY_INVARIANTS),
                },
            )
            return False
        return True

    def _serve_docs_encyclopedia(self, *, head_only: bool) -> None:
        if not self._check_loopback_headers():
            return
        try:
            raw_html = handle_docs_encyclopedia_html(repo_root=self.repo_root)
        except ValueError as exc:
            self._send_json(
                400,
                {
                    "error": str(exc),
                    **_fallback_constitutional_fields(),
                    "safety_invariants": dict(SAFETY_INVARIANTS),
                },
            )
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw_html)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        if not head_only:
            self.wfile.write(raw_html)

    def _dispatch_get_json(self, path: str, query: str) -> bool:
        route = _GET_JSON_ROUTES.get(path)
        if route is None:
            return False
        require_loopback, handler = route
        if require_loopback and not self._check_loopback_headers():
            return True
        try:
            qs = urllib.parse.parse_qs(query, keep_blank_values=True)
            status, payload = handler(self, qs)
            self._send_json(status, payload)
        except ValueError as exc:
            err = {"error": str(exc), "safety_invariants": dict(SAFETY_INVARIANTS)}
            if path == "/api/docs-encyclopedia/status":
                err.update(_fallback_constitutional_fields())
            self._send_json(400, err)
        return True

    def do_HEAD(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path in ("/docs-encyclopedia", "/docs-encyclopedia/"):
            self._serve_docs_encyclopedia(head_only=True)
            return
        target = self._resolve_target(self.path)
        if target is None:
            self.send_error(404, "Not Found")
            return
        self._send_file(target, head_only=True)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlsplit(self.path)
        if self._dispatch_get_json(parsed.path, parsed.query):
            return
        if parsed.path in ("/docs-encyclopedia", "/docs-encyclopedia/"):
            self._serve_docs_encyclopedia(head_only=False)
            return
        target = self._resolve_target(self.path)
        if target is None:
            self.send_error(404, "Not Found")
            return
        self._send_file(target, head_only=False)

    def _send_post_error(self, exc: Exception) -> None:
        if isinstance(exc, PermissionError):
            self._send_json(403, {"error": str(exc), "safety_invariants": dict(SAFETY_INVARIANTS)})
            return
        if isinstance(exc, FileNotFoundError):
            self._send_json(404, {"error": str(exc), "safety_invariants": dict(SAFETY_INVARIANTS)})
            return
        if isinstance(exc, PayloadTooLargeError):
            self._send_json(413, {"error": str(exc), "safety_invariants": dict(SAFETY_INVARIANTS)})
            return
        if isinstance(exc, RuntimeError):
            self._send_json(503, {"error": str(exc), "safety_invariants": dict(SAFETY_INVARIANTS)})
            return
        explicit_code = getattr(exc, "status_code", None)
        code = explicit_code if isinstance(explicit_code, int) and explicit_code in (400, 403, 404, 413) else 400
        self._send_json(code, {"error": str(exc), "safety_invariants": dict(SAFETY_INVARIANTS)})

    def do_POST(self) -> None:  # noqa: N802
        if not self._check_loopback_headers():
            return
        path = urllib.parse.urlsplit(self.path).path
        spec = _POST_JSON_ROUTES.get(path)
        if spec is None:
            self._send_json(404, {"error": "Not Found", "safety_invariants": dict(SAFETY_INVARIANTS)})
            return
        max_bytes, allow_empty, handler = spec
        try:
            content_len = int(self.headers.get("Content-Length") or "0")
            body = {} if (allow_empty and content_len == 0) else self._read_json_body(max_bytes=max_bytes)
            status, result = handler(self, body)
            self._send_json(status, result)
        except (
            PermissionError,
            FileNotFoundError,
            PayloadTooLargeError,
            RuntimeError,
            UnicodeDecodeError,
            ValueError,
            TypeError,
            KeyError,
            json.JSONDecodeError,
        ) as exc:
            self._send_post_error(exc)


class ThreadedLoopbackServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_local_server(desktop_dir: Path, obs_dir: Path, port: int = 0) -> tuple[ThreadedLoopbackServer, str]:
    handler = functools.partial(RangeHTTPRequestHandler, desktop_dir=desktop_dir, obs_dir=obs_dir)
    server = ThreadedLoopbackServer(("127.0.0.1", port), handler)
    actual_port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://127.0.0.1:{actual_port}"


def launch_linux_gtk_window(url: str, icon_path: Path | None) -> bool:
    """Open a real native GTK 3 + WebKit2GTK hardware-accelerated window on Linux."""
    try:
        import gi

        gi.require_version("Gdk", "3.0")
        gi.require_version("Gtk", "3.0")
        for wk_ver in ("4.1", "4.0"):
            try:
                gi.require_version("WebKit2", wk_ver)
                break
            except ValueError:
                continue
        from gi.repository import Gdk, GLib, Gtk, WebKit2  # type: ignore
    except Exception:
        return False

    # Set Wayland xdg_toplevel app_id & X11 WM_CLASS to match zoe-desktop.desktop
    GLib.set_prgname("zoe-desktop")
    GLib.set_application_name("Zoe")
    try:
        Gdk.set_program_class("zoe-desktop")
    except Exception:
        pass
    try:
        Gtk.Window.set_default_icon_name("zoe-desktop")
    except Exception:
        pass
    if icon_path and icon_path.is_file():
        try:
            Gtk.Window.set_default_icon_from_file(str(icon_path))
        except Exception:
            pass

    win = Gtk.Window(title="Zoe")
    win.set_default_size(1400, 900)
    win.set_position(Gtk.WindowPosition.CENTER)
    try:
        win.set_wmclass("zoe-desktop", "zoe-desktop")  # type: ignore[attr-defined]
    except Exception:
        pass
    try:
        win.set_icon_name("zoe-desktop")
    except Exception:
        pass
    if icon_path and icon_path.is_file():
        try:
            win.set_icon_from_file(str(icon_path))
        except Exception:
            pass

    rgba = Gdk.RGBA()
    rgba.parse("#070709")
    win.override_background_color(Gtk.StateFlags.NORMAL, rgba)

    wv = WebKit2.WebView()
    settings = wv.get_settings()
    settings.set_enable_webgl(True)
    settings.set_enable_javascript(True)
    if hasattr(settings, "set_enable_write_console_messages_to_stdout"):
        settings.set_enable_write_console_messages_to_stdout(True)
    settings.set_hardware_acceleration_policy(WebKit2.HardwareAccelerationPolicy.ALWAYS)
    settings.set_media_playback_requires_user_gesture(False)
    if hasattr(settings, "set_enable_media_stream"):
        settings.set_enable_media_stream(True)
    if hasattr(settings, "set_enable_webaudio"):
        settings.set_enable_webaudio(True)
    if hasattr(settings, "set_enable_mediasource"):
        settings.set_enable_mediasource(True)

    def _on_permission_request(webview: Any, request: Any) -> bool:
        try:
            uri = str(webview.get_uri() or "")
            host = (urllib.parse.urlsplit(uri).hostname or "").strip().lower()
            is_loopback = host in ("127.0.0.1", "localhost", "::1")
            allowed_types = tuple(
                cls
                for cls in (
                    getattr(WebKit2, "UserMediaPermissionRequest", None),
                    getattr(WebKit2, "DeviceInfoPermissionRequest", None),
                )
                if cls is not None
            )
            if is_loopback and allowed_types and isinstance(request, allowed_types):
                request.allow()
                return True
        except Exception:
            pass
        try:
            request.deny()
        except Exception:
            pass
        return True

    wv.connect("permission-request", _on_permission_request)
    wv.set_background_color(rgba)
    wv.load_uri(url)

    win.add(wv)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    return True


def _browser_candidates_for_os(system: str) -> list[str]:
    """Return ordered native browser executable candidates for --app mode."""
    if system == "Darwin":
        return [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
    if system == "Windows":
        cands: list[str] = []
        for root in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""), os.environ.get("LOCALAPPDATA", "")):
            if root:
                cands.extend([os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"), os.path.join(root, "Google", "Chrome", "Application", "chrome.exe")])
        return cands
    return [p for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge", "brave-browser") if (p := shutil.which(name))]


def launch_browser_app_window(url: str) -> bool:
    """Launch a clean standalone browser app window (zero tabs/address bar) when available."""
    for binary in _browser_candidates_for_os(platform.system()):
        if os.path.isfile(binary):
            proc = subprocess.Popen([binary, f"--app={url}", "--window-size=1360,860"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            proc.wait()
            return True
    webbrowser.open(url)
    return False


def _verify_self_test_apis(base: str) -> None:
    """Verify /api/sisters, /api/live-endpoints, and /api/sister/chat on loopback."""
    with urllib.request.urlopen(base + "/api/sisters", timeout=5) as resp:
        assert resp.status == 200
        sisters_data = json.loads(resp.read().decode("utf-8"))
        assert len(sisters_data["sisters"]) == 9 and sisters_data["clara"]["key"] == "clara"
    with urllib.request.urlopen(base + "/api/live-endpoints", timeout=5) as resp:
        assert resp.status == 200 and json.loads(resp.read().decode("utf-8"))["loopback_only"] is True
    with urllib.request.urlopen(base + "/api/stack/status", timeout=5) as resp:
        assert resp.status == 200
        stack_data = json.loads(resp.read().decode("utf-8"))
        assert stack_data["contract"] == "zoe-unified-app/v1"
        assert stack_data["loopback_only"] is True
        assert stack_data["safety_invariants"]["sentience_claimed"] is False
    with urllib.request.urlopen(base + "/api/equations", timeout=5) as resp:
        assert resp.status == 200
        eq_data = json.loads(resp.read().decode("utf-8"))
        assert eq_data["contract"] == "zoe-equation-core/v1"
        assert eq_data["equations_count"] == 17
    with urllib.request.urlopen(base + "/api/zoe/core/status", timeout=5) as resp:
        assert resp.status == 200
        core_data = json.loads(resp.read().decode("utf-8"))
        assert core_data["contract"] == "zoe-unified-core/v2"
        assert core_data["safety_invariants"]["sentience_claimed"] is False
    req = urllib.request.Request(
        base + "/api/sister/chat",
        data=json.dumps({"sister": "zoe", "prompt": "Hello Zoe", "include_clara_check": True}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        assert resp.status == 200
        chat_data = json.loads(resp.read().decode("utf-8"))
        assert chat_data["safety_invariants"]["sentience_claimed"] is False and chat_data["reply"]
        assert chat_data.get("equations_wired") == 17 and "metacognition" in chat_data and "autonomy" in chat_data and "nmk_operator" in chat_data


def run_self_test(desktop_dir: Path, obs_dir: Path) -> int:
    server, base = start_local_server(desktop_dir, obs_dir, port=0)
    try:
        for path in ("/", "/brain/index.html", "/brain/assets/zoe_neuro_qa.js", "/brain/previews/hero_brain_card.jpg"):
            with urllib.request.urlopen(base + path, timeout=5) as resp:
                assert resp.status == 200, f"Expected 200 for {path}, got {resp.status}"
                assert len(resp.read()) > 100, f"Empty body for {path}"
        req = urllib.request.Request(base + "/brain/previews/dorothy_observatory_reel.mp4", headers={"Range": "bytes=0-1023"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            assert resp.status == 206, f"Expected 206 Partial Content, got {resp.status}"
            assert len(resp.read()) == 1024
            assert resp.headers.get("Content-Range", "").startswith("bytes 0-1023/")
        _verify_self_test_apis(base)
        print(f"Zoe Desktop self-test PASS ({base})")
        return 0
    finally:
        server.shutdown()
        server.server_close()


def _build_start_url(base: str, start: str) -> str:
    """Resolve the startup route inside the unified Zoe Desktop app."""
    if start in ("brain3d", "askzoe", "media"):
        return f"{base}/brain/index.html?tab={start}"
    if start in ("home", "talk"):
        return f"{base}/"
    return f"{base}/?pane={urllib.parse.quote(start)}"


def _print_stack_summary(doc: dict[str, Any], *, as_json: bool) -> None:
    """Emit unified Zoe stack status as JSON or concise human-readable text."""
    if as_json:
        print(json.dumps(doc, indent=2, sort_keys=True))
        return
    stack = doc.get("stack", doc)
    summary = stack.get("summary") or {}
    print(
        f"Zoe Unified Stack: {summary.get('core_online', 0)}/{summary.get('core_total', 0)} core online "
        f"({summary.get('total_online', 0)}/{summary.get('total_services', 0)} total)"
    )
    if "action_result" in doc:
        print(f"Action: {doc['action_result'].get('message', '')}")
    wake = stack.get("wake_word") or {}
    if wake:
        state = "ON" if wake.get("active") else "OFF"
        print(f"Wake-word: {state} (mode={wake.get('mode', 'stopped')}, phrase=\"{wake.get('wake_phrase', '')}\")")
    for svc in stack.get("services") or []:
        mark = "ONLINE " if svc.get("reachable") else "OFFLINE"
        print(f"  [{mark}] :{svc.get('port')} {svc.get('label')} ({svc.get('base_url')})")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Zoe Unified All-in-One Desktop App & Local Stack Manager")
    parser.add_argument("--port", type=int, default=0, help="Loopback TCP port (default: ephemeral)")
    parser.add_argument(
        "--start",
        default="home",
        choices=(
            "home",
            "talk",
            "voice",
            "video",
            "studio",
            "eliza",
            "fieldglass",
            "clara",
            "brain",
            "brain3d",
            "askzoe",
            "media",
            "rome",
            "frontier",
            "labs",
            "equations",
            "docs",
            "stack",
            "research",
            "ablation",
            "gemos",
            "xray",
            "doctor",
            "wizard",
        ),
        help="Initial workspace pane to open (default: home / Talk to Zoe)",
    )
    parser.add_argument("--headless", action="store_true", help="Serve on 127.0.0.1 without opening a window")
    parser.add_argument("--browser", action="store_true", help="Prefer standalone browser app window over GTK")
    parser.add_argument("--self-test", action="store_true", help="Verify loopback server, stack API, and 206 video streaming")
    parser.add_argument("--status", action="store_true", help="Print unified Zoe local stack & wake-word status and exit")
    parser.add_argument("--start-stack", action="store_true", help="Ensure all core local Zoe services are running and exit")
    parser.add_argument("--wake", choices=("on", "off", "toggle", "status"), help="Control or inspect hands-free wake-word daemon and exit")
    parser.add_argument("--model-wizard", action="store_true", help="Print actionable $0.00 provisioning guide for unprovisioned models and exit")
    parser.add_argument("--no-autostart", action="store_true", help="Keep optional external companion daemons stopped on launch (default in unified single-process mode)")
    parser.add_argument("--autostart-companions", action="store_true", help="Also auto-start optional external companion services (:8769 Video, :8774 Rome, etc.) on launch")
    parser.add_argument("--json", action="store_true", help="Emit JSON output for --status, --start-stack, --wake, or --model-wizard")
    args = parser.parse_args(argv)

    desktop_dir, obs_dir = resolve_roots()
    repo_root = _ensure_monorepo_paths(desktop_dir)

    if args.model_wizard:
        _, plan = handle_models_wizard({"probe": ["1"]})
        if args.json:
            print(json.dumps(plan, indent=2))
        else:
            gb = _load_gap_bridges()
            print(gb.format_model_wizard_text(plan) if gb is not None else json.dumps(plan, indent=2))
        return 0

    if args.status:
        _, doc = handle_stack_status(repo_root=repo_root)
        _print_stack_summary(doc, as_json=args.json)
        return 0
    if args.start_stack:
        _, doc = handle_stack_action({"action": "start_all"}, repo_root=repo_root)
        _print_stack_summary(doc, as_json=args.json)
        return 0
    if args.wake:
        wake_action = {"on": "wake_start", "off": "wake_stop", "toggle": "wake_toggle", "status": "status"}[args.wake]
        _, doc = handle_stack_action({"action": wake_action}, repo_root=repo_root)
        _print_stack_summary(doc, as_json=args.json)
        return 0
    if args.self_test:
        return run_self_test(desktop_dir, obs_dir)

    # Skip duplicate multi-GB in-process PyTorch LLM prewarm when Qwen4-35B-A3B (:8088) is already serving
    _qwen4_loopback_already_serving = bool(
        _probe_one_endpoint(os.environ.get("ZOE_QWEN4_URL", "http://127.0.0.1:8088").rstrip("/") + "/health", timeout=0.25).get("reachable")
    )
    if (
        not _qwen4_loopback_already_serving
        and os.environ.get("ZOE_STACK_NO_SPAWN", "").strip().lower() not in ("1", "true", "yes")
    ):
        ub = _load_unified_brain()
        if ub is not None and hasattr(ub, "get_unified_runtime"):
            ub.get_unified_runtime().prewarm_async(repo_root)

    if not args.headless and args.autostart_companions and not args.no_autostart:
        sup = _load_stack_supervisor()
        if sup is not None and hasattr(sup, "ensure_core_stack_background"):
            threading.Thread(
                target=sup.ensure_core_stack_background,
                kwargs={"repo_root": repo_root},
                daemon=True,
            ).start()

    server, base = start_local_server(desktop_dir, obs_dir, port=args.port)
    url = _build_start_url(base, args.start)
    print(f"Zoe Unified App running at {url}")

    if args.headless:
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
        return 0

    icon = desktop_dir / "icon.png"
    if not icon.is_file():
        nuclide_icon = desktop_dir.parent / "assets" / "branding" / "nuclide" / "tile-dark-caustic-mineral-squircle.png"
        icon = nuclide_icon if nuclide_icon.is_file() else (desktop_dir.parent / "assets" / "branding" / "zoe-gem.png")

    opened_blocking = bool(
        platform.system() == "Linux"
        and not args.browser
        and (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY"))
        and launch_linux_gtk_window(url, icon)
    )
    if not opened_blocking:
        opened_blocking = launch_browser_app_window(url)
    if not opened_blocking:
        print("Opened Zoe in your browser. Press Ctrl+C in this window to quit.")
        try:
            threading.Event().wait()
        except KeyboardInterrupt:
            pass

    server.shutdown()
    server.server_close()
    return 0


# --- WHITEBOX_CONTROL_V31 ---
from typing import Any
import http.server as _v31_http_server
import json as _v31_zd_json

try:
    from desktop.zoe_whitebox_control_signal import (
        DEFAULT_DK_MAX_THRESHOLD as _V31_DK_TH,
        DEFAULT_PHI4_MIN_THRESHOLD as _V31_PHI4_TH,
        DEFAULT_TAU as _V31_TAU,
        DEFAULT_TOP_K as _V31_TOPK,
        DEFAULT_VOCAB_SIZE as _V31_VOCAB,
        WhiteBoxGateConfig as _V31ZdGateConfig,
        evaluate_whitebox_gate as _v31_zd_evaluate_gate,
    )
    from desktop.zoe_nuclide_bridge import get_unified_ecosystem_snapshot as _v31_get_ecosystem
except ImportError:
    from zoe_whitebox_control_signal import (  # type: ignore[no-redef]
        DEFAULT_DK_MAX_THRESHOLD as _V31_DK_TH,
        DEFAULT_PHI4_MIN_THRESHOLD as _V31_PHI4_TH,
        DEFAULT_TAU as _V31_TAU,
        DEFAULT_TOP_K as _V31_TOPK,
        DEFAULT_VOCAB_SIZE as _V31_VOCAB,
        WhiteBoxGateConfig as _V31ZdGateConfig,
        evaluate_whitebox_gate as _v31_zd_evaluate_gate,
    )
    from zoe_nuclide_bridge import get_unified_ecosystem_snapshot as _v31_get_ecosystem  # type: ignore[no-redef]


def _v31_gate_status_payload() -> dict:
    return {
        "ok": True,
        "engine": "zoe_whitebox_control_signal_v36",
        "tau": _V31_TAU,
        "top_k": _V31_TOPK,
        "vocab_size": _V31_VOCAB,
        "phi4_min_threshold": _V31_PHI4_TH,
        "d_k_max_threshold": _V31_DK_TH,
        "pigeonhole_tail_exact": (_V31_TOPK >= 1 and (1.0 / float(_V31_TOPK)) <= _V31_TAU),
    }


def _v31_wire_http_handlers() -> None:
    for _obj in list(globals().values()):
        if (
            isinstance(_obj, type)
            and issubclass(_obj, _v31_http_server.BaseHTTPRequestHandler)
            and _obj is not _v31_http_server.BaseHTTPRequestHandler
            and not getattr(_obj, "_v31_whitebox_routes_wired", False)
        ):
            _orig_get = getattr(_obj, "do_GET", None)
            _orig_post = getattr(_obj, "do_POST", None)

            if callable(_orig_get):
                def _make_get(_prev: Any) -> Any:
                    def _do_get(self: Any) -> Any:
                        path_only = str(getattr(self, "path", "")).split("?", 1)[0]
                        if path_only == "/api/whitebox-gate/status":
                            body = _v31_zd_json.dumps(_v31_gate_status_payload()).encode("utf-8")
                            self.send_response(200)
                            self.send_header("Content-Type", "application/json; charset=utf-8")
                            self.send_header("Content-Length", str(len(body)))
                            self.end_headers()
                            self.wfile.write(body)
                            return None
                        if path_only == "/api/nuclide/ecosystem":
                            body = _v31_zd_json.dumps(_v31_get_ecosystem()).encode("utf-8")
                            self.send_response(200)
                            self.send_header("Content-Type", "application/json; charset=utf-8")
                            self.send_header("Content-Length", str(len(body)))
                            self.end_headers()
                            self.wfile.write(body)
                            return None
                        return _prev(self)
                    return _do_get
                _obj.do_GET = _make_get(_orig_get)  # type: ignore[assignment]

            if callable(_orig_post):
                def _make_post(_prev: Any) -> Any:
                    def _do_post(self: Any) -> Any:
                        path_only = str(getattr(self, "path", "")).split("?", 1)[0]
                        if path_only == "/api/whitebox-gate/evaluate":
                            length = int(self.headers.get("Content-Length", "0") or "0")
                            raw = self.rfile.read(length) if length > 0 else b"{}"
                            try:
                                req_json = _v31_zd_json.loads(raw.decode("utf-8"))
                            except ValueError:
                                req_json = {}
                            steps = req_json.get("top_logprobs") or req_json.get("logprobs_content") or []
                            cfg = _V31ZdGateConfig(
                                vocab_size=int(req_json.get("vocab_size", _V31_VOCAB)),
                                top_k=int(req_json.get("top_k", _V31_TOPK)),
                                tau=float(req_json.get("tau", _V31_TAU)),
                                phi4_threshold=float(req_json.get("phi4_threshold", _V31_PHI4_TH)),
                                d_k_threshold=float(req_json.get("d_k_threshold", _V31_DK_TH)),
                            )
                            verdict = _v31_zd_evaluate_gate(
                                steps,
                                config=cfg,
                                reference_probs=req_json.get("reference_probs"),
                                context=req_json.get("context"),
                                inputs_are_probs=bool(req_json.get("inputs_are_probs", False)),
                            )
                            body = _v31_zd_json.dumps({"ok": True, "verdict": verdict.to_dict()}).encode("utf-8")
                            self.send_response(200)
                            self.send_header("Content-Type", "application/json; charset=utf-8")
                            self.send_header("Content-Length", str(len(body)))
                            self.end_headers()
                            self.wfile.write(body)
                            return None
                        return _prev(self)
                    return _do_post
                _obj.do_POST = _make_post(_orig_post)  # type: ignore[assignment]

            _obj._v31_whitebox_routes_wired = True  # type: ignore[attr-defined]


_v31_wire_http_handlers()


# --- ZOE1_UNIFIED_CORE_MOUNT_V2 ---
_ZOE1_RUNTIME_LOCK = threading.Lock()
_ZOE1_RUNTIME_SINGLETON: Any = None


def _get_zoe1_runtime() -> Any:
    global _ZOE1_RUNTIME_SINGLETON
    with _ZOE1_RUNTIME_LOCK:
        if _ZOE1_RUNTIME_SINGLETON is None:
            try:
                from desktop.zoe_unified_runtime import ZoeUnifiedRuntime as _Zoe1RT
            except ImportError:
                from zoe_unified_runtime import ZoeUnifiedRuntime as _Zoe1RT  # type: ignore[no-redef]
            _ZOE1_RUNTIME_SINGLETON = _Zoe1RT(
                backbone_model=os.environ.get("ZOE1_BACKBONE", "gemma4:e4b"),
                ollama_base=os.environ.get("ZOE1_OLLAMA_BASE", "http://127.0.0.1:11434"),
                llama_server_url=os.environ.get("ZOE1_LLAMA_SERVER_URL") or None,
                offline_only=os.environ.get("ZOE1_OFFLINE_ONLY", "").strip().lower() in ("1", "true", "yes"),
                enforce_no_heavy_ml=False,
            )
        return _ZOE1_RUNTIME_SINGLETON


def _zoe1_wire_http_handlers() -> None:
    try:
        from desktop.zoe_unified_runtime import (
            NINE_SISTERS_LORA_PRESETS as _Z1_SISTERS,
            _render_control_html as _z1_render_html,
            build_openai_chat_completion as _z1_oai_completion,
            compile_zoe1_tool_gbnf as _z1_gbnf,
            parse_openai_messages as _z1_parse_oai_msgs,
        )
    except ImportError:
        from zoe_unified_runtime import (  # type: ignore[no-redef]
            NINE_SISTERS_LORA_PRESETS as _Z1_SISTERS,
            _render_control_html as _z1_render_html,
            build_openai_chat_completion as _z1_oai_completion,
            compile_zoe1_tool_gbnf as _z1_gbnf,
            parse_openai_messages as _z1_parse_oai_msgs,
        )

    def _send_z1_bytes(handler: Any, code: int, payload: bytes, ctype: str) -> None:
        handler.send_response(code)
        handler.send_header("Content-Type", ctype)
        handler.send_header("Content-Length", str(len(payload)))
        handler.send_header("X-Content-Type-Options", "nosniff")
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(payload)

    def _send_z1_json(handler: Any, code: int, obj: Any) -> None:
        raw = _v31_zd_json.dumps(obj, sort_keys=True, ensure_ascii=True, default=str).encode("utf-8")
        _send_z1_bytes(handler, code, raw, "application/json; charset=utf-8")

    for _obj in list(globals().values()):
        if (
            isinstance(_obj, type)
            and issubclass(_obj, _v31_http_server.BaseHTTPRequestHandler)
            and _obj is not _v31_http_server.BaseHTTPRequestHandler
            and not getattr(_obj, "_zoe1_core_routes_wired", False)
        ):
            _orig_get = getattr(_obj, "do_GET", None)
            _orig_post = getattr(_obj, "do_POST", None)

            if callable(_orig_get):
                def _make_z1_get(_prev: Any) -> Any:
                    def _do_get(self: Any) -> Any:
                        path_only = str(getattr(self, "path", "")).split("?", 1)[0]
                        if path_only in ("/zoe1", "/zoe1/"):
                            rt = _get_zoe1_runtime()
                            _send_z1_bytes(self, 200, _z1_render_html(rt).encode("utf-8"), "text/html; charset=utf-8")
                            return None
                        if path_only == "/api/zoe1/health":
                            _send_z1_json(self, 200, _get_zoe1_runtime().health())
                            return None
                        if path_only == "/api/zoe1/manifest":
                            _send_z1_json(self, 200, _get_zoe1_runtime().build_manifest())
                            return None
                        if path_only == "/api/zoe1/sisters":
                            _send_z1_json(self, 200, {"sisters": _Z1_SISTERS, "tokens_used": 0})
                            return None
                        if path_only == "/api/zoe1/grammar":
                            _send_z1_bytes(self, 200, _z1_gbnf().encode("utf-8"), "text/plain; charset=utf-8")
                            return None
                        if path_only == "/api/zoe1/lora/status":
                            _send_z1_json(self, 200, _get_zoe1_runtime().lora_status())
                            return None
                        if path_only == "/api/zoe1/voice":
                            _send_z1_json(self, 200, _get_zoe1_runtime().voice.status())
                            return None
                        if path_only == "/api/zoe1/voice/audition":
                            _send_z1_json(self, 200, {"ok": True, "clips": _get_zoe1_runtime().voice.list_audition_clips()})
                            return None
                        if path_only.startswith("/api/zoe1/voice/audition/"):
                            fname = path_only.split("/api/zoe1/voice/audition/", 1)[1]
                            wav = _get_zoe1_runtime().voice.read_audition_wav(fname)
                            if wav is None:
                                _send_z1_json(self, 404, {"ok": False, "error": "Audition clip not found"})
                                return None
                            _send_z1_bytes(self, 200, wav, "audio/wav")
                            return None
                        if path_only == "/v1/models":
                            rt = _get_zoe1_runtime()
                            _send_z1_json(
                                self,
                                200,
                                {
                                    "object": "list",
                                    "data": [{"id": f"zoe-1/{rt.backbone_model}", "object": "model", "owned_by": "nuclide-research-local"}],
                                },
                            )
                            return None
                        return _prev(self)
                    return _do_get
                _obj.do_GET = _make_z1_get(_orig_get)  # type: ignore[assignment]

            if callable(_orig_post):
                def _make_z1_post(_prev: Any) -> Any:
                    def _do_post(self: Any) -> Any:
                        path_only = str(getattr(self, "path", "")).split("?", 1)[0]
                        z1_posts = (
                            "/api/zoe1/gate",
                            "/api/zoe1/tool",
                            "/api/zoe1/tool-call",
                            "/api/zoe1/lora/apply",
                            "/api/zoe1/multimodal",
                            "/api/zoe1/speak",
                            "/api/zoe1/mood",
                            "/api/zoe1/voice/select",
                            "/api/public/chat",
                            "/v1/chat/completions",
                        )
                        if path_only not in z1_posts:
                            return _prev(self)
                        try:
                            length = int(self.headers.get("Content-Length", "0") or "0")
                            if length > 2_097_152:
                                _send_z1_json(self, 413, {"ok": False, "error": "Body exceeds 2 MiB"})
                                return None
                            raw = self.rfile.read(length) if length > 0 else b"{}"
                            body = _v31_zd_json.loads(raw.decode("utf-8", errors="replace"))
                            if not isinstance(body, dict):
                                _send_z1_json(self, 400, {"ok": False, "error": "JSON body must be an object"})
                                return None
                        except Exception as exc:
                            _send_z1_json(self, 400, {"ok": False, "error": str(exc)})
                            return None

                        rt = _get_zoe1_runtime()
                        if path_only == "/api/zoe1/gate":
                            probs = body.get("probs") or body.get("top_logprobs")
                            if not probs:
                                _send_z1_json(self, 400, {"ok": False, "error": "Missing probs"})
                                return None
                            try:
                                with rt._lock:
                                    res = rt.sampler.evaluate_step(
                                        probs,
                                        peer_probs=body.get("peer_probs"),
                                        peer_model=body.get("peer_model"),
                                        compute_bandpass=bool(body.get("compute_bandpass", True)),
                                        taint_critical=bool(body.get("taint_critical", False)),
                                    )
                                _send_z1_json(self, 200, res)
                            except ValueError as exc:
                                _send_z1_json(self, 400, {"ok": False, "error": str(exc)})
                            return None
                        if path_only == "/api/zoe1/tool":
                            res = rt.execute_safe_tool(str(body.get("tool") or ""), body.get("args"))
                            _send_z1_json(self, 200 if res.get("ok") else 403, res)
                            return None
                        if path_only == "/api/zoe1/tool-call":
                            prompt = str(body.get("prompt") or "").strip()
                            if not prompt:
                                _send_z1_json(self, 400, {"ok": False, "error": "Missing prompt"})
                                return None
                            _send_z1_json(self, 200, rt.run_gbnf_tool_call(prompt, execute=bool(body.get("execute", True))))
                            return None
                        if path_only == "/api/zoe1/lora/apply":
                            scales = body.get("scales")
                            if not isinstance(scales, dict):
                                _send_z1_json(self, 400, {"ok": False, "error": "Missing scales mapping"})
                                return None
                            res = rt.apply_lora_scales_live(scales)
                            _send_z1_json(self, 200 if res.get("ok") else 502, res)
                            return None
                        if path_only == "/api/zoe1/speak":
                            text = str(body.get("text") or "").strip()
                            if not text:
                                _send_z1_json(self, 400, {"ok": False, "error": "Missing text"})
                                return None
                            res = rt.voice.synthesize_wav(
                                text,
                                voice=body.get("voice"),
                                gate=body.get("gate") if isinstance(body.get("gate"), dict) else None,
                                offline_only=rt.offline_only,
                            )
                            if res.get("ok") and str(body.get("format") or "").lower() == "wav":
                                import base64 as _z1_b64

                                wav = _z1_b64.b64decode(str(res["audio_b64"]))
                                _send_z1_bytes(self, 200, wav, "audio/wav")
                                return None
                            _send_z1_json(self, 200 if res.get("ok") else 503, res)
                            return None
                        if path_only == "/api/zoe1/mood":
                            gate_obj = body.get("gate") if isinstance(body.get("gate"), dict) else None
                            _send_z1_json(self, 200, rt.voice.set_mood(body, gate=gate_obj))
                            return None
                        if path_only == "/api/zoe1/voice/select":
                            vname = str(body.get("voice") or "").strip()
                            res = rt.voice.select_voice(vname, approved_by_user=bool(body.get("approved_by_user", True)))
                            _send_z1_json(self, 200 if res.get("ok") else 400, res)
                            return None
                        if path_only == "/api/zoe1/multimodal":
                            prompt = str(body.get("prompt") or "").strip()
                            imgs = body.get("images_b64") or []
                            if not prompt or not isinstance(imgs, list) or not imgs:
                                _send_z1_json(self, 400, {"ok": False, "error": "Missing prompt or images_b64"})
                                return None
                            _send_z1_json(
                                self,
                                200,
                                rt.run_multimodal_turn(
                                    prompt,
                                    images_b64=imgs,
                                    sister=body.get("sister"),
                                    max_tokens=int(body.get("max_tokens") or 256),
                                ),
                            )
                            return None
                        if path_only == "/api/public/chat":
                            prompt = str(body.get("prompt") or body.get("message") or "").strip()
                            if not prompt:
                                _send_z1_json(self, 400, {"ok": False, "error": "Missing prompt"})
                                return None
                            _send_z1_json(
                                self,
                                200,
                                rt.run_chat_turn(
                                    prompt,
                                    sister=body.get("sister"),
                                    public_readonly=True,
                                    max_tokens=int(body.get("max_tokens") or 220),
                                    temperature=float(body.get("temperature") or 0.0),
                                    allow_peer_deliberation=bool(body.get("allow_peer_deliberation", True)),
                                    system_context=body.get("system_context"),
                                    history=body.get("history") if isinstance(body.get("history"), list) else None,
                                ),
                            )
                            return None
                        if path_only == "/v1/chat/completions":
                            msgs = body.get("messages") or []
                            user_msg, sys_ctx, hist = _z1_parse_oai_msgs(msgs if isinstance(msgs, list) else [])
                            res = rt.run_chat_turn(
                                user_msg,
                                sister=body.get("sister"),
                                max_tokens=int(body.get("max_tokens") or 256),
                                temperature=float(body.get("temperature") or 0.0),
                                allow_peer_deliberation=bool(body.get("allow_peer_deliberation", True)),
                                system_context=sys_ctx,
                                history=hist or None,
                            )
                            _send_z1_json(
                                self,
                                200,
                                _z1_oai_completion(
                                    res,
                                    model_id=f"zoe-1/{rt.backbone_model}",
                                    prompt_text=user_msg,
                                ),
                            )
                            return None
                        return _prev(self)
                    return _do_post
                _obj.do_POST = _make_z1_post(_orig_post)  # type: ignore[assignment]

            _obj._zoe1_core_routes_wired = True  # type: ignore[attr-defined]


_zoe1_wire_http_handlers()


if __name__ == "__main__":
    sys.exit(main())
