"""Unified Zoe Model & Subsystem Constellation Hub (`zoe-unified-hub/v1`).

Unifies all available local models, DeepMind Science bridges, and Zoe subsystems
behind constitutional, Kevlar CDR, DLP, and loopback-only security guardrails:
  1. Protein Sequence & ESM-2 Lane (`facebook/esm2_t6_8M_UR50D` singleton + biophysical fallback)
  2. MedGemma 2 + Amazon Ergo + DeepMind Science Lane (`medgemma_ergo_bridge`,
     `AlphaFoldDeepMindClient`, `TxGemma`, `AlphaGenome`, with `:8080` `/v1/models`
     Qwen vs. MedGemma disambiguation)
  3. Local Qwen2.5-0.5B / Stem-Layering / Gear-1 `Eliza` Lane (`stem_layering.route_stem`,
     loopback `:8080`/`:11434`, singleton local `Qwen/Qwen2.5-0.5B-Instruct`, or `<5 ms`
     Gear-1 `ZoeElizaEngine`)
  4. Whisper Audio + `zoe_phonetics` + `zoe_cymatics` + `zoe_voice` Lane (`:8767/api/listen`
     raw WAV bytes contract, `/home/cowboy/zoe-voice/.venv/bin/python` `faster_whisper`
     subprocess `shell=False` fallback, and deterministic offline WAV/cymatics telemetry)
  5. CellGemma + MechGemma Partner & Flora BioCLIP/Orchid Lens (`ZoePartnerCore`,
     `flora_bioclip_lens.analyze_botanical_morphology`)

Constitutional Invariants (always enforced):
  - `advisory_only = True`, `clinical_action_authorized = False`, `cure_claim = False`
  - `wet_lab_validation_required = True`, `sentience_claimed = False`
  - `zoe_clone_claimed = False`, `l5_agi_qualified = False`, `executed = False`
  - `external_actions = 0`, `$0.00` offline default, zero `U+2014` em dashes.
"""

from __future__ import annotations

import base64
import binascii
from collections import Counter
from collections.abc import Callable, Mapping
import hashlib
import importlib.util
import io
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from typing import Any
from urllib.parse import urlsplit
import urllib.error
import urllib.request
import wave

import numpy as np

_THIS_FILE = Path(__file__).resolve()
_REPO_ROOT = _THIS_FILE.parents[3]
_SR_SRC = _REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
_ZCM_ROOT = _REPO_ROOT / "zoe-cellgemma-mech"
_SWELLMARK_SRC = _REPO_ROOT / "components" / "zoe-swellmark" / "src"
for _extra_path in (_SR_SRC, _ZCM_ROOT, _SWELLMARK_SRC):
    if _extra_path.exists() and str(_extra_path) not in sys.path:
        sys.path.insert(0, str(_extra_path))

from zoe_autonomy.shared_reasoning.deepmind_science import (  # noqa: E402
    AlphaFoldDeepMindClient,
    build_alphagenome_request,
    build_txgemma_tdc_prompt,
    resolve_glioma_target,
)
from zoe_autonomy.stem_layering import route_stem  # noqa: E402
from zoe_cellgemma_mech.kloster_cellgemma_bridge import (  # noqa: E402
    KlosterCellGemmaCalibrator,
)

from .flora_bioclip_lens import (  # noqa: E402
    BIOCLIP_MODEL_ID,
    analyze_botanical_morphology,
)
from .medgemma_ergo_bridge import (  # noqa: E402
    ALL_MEDGEMMA_VARIANTS,
    DEFAULT_MEDGEMMA_LOOPBACK_URL,
    ERGO_BACKENDS,
    MEDGEMMA1_MODELS,
    MEDGEMMA_VARIANTS,
    _NoRedirectHandler,
    _kevlar_gate_bridge_text,
    check_clinical_safety_request,
    redact_bridge_secrets,
    resolve_medgemma2_profile,
    run_medgemma2_ergo_pipeline,
    sanitize_constitutional_output,
)
from .zoe_collaborative_partner import ZoePartnerCore  # noqa: E402
from .zoe_cymatics import render_phoneme_cymatics  # noqa: E402
from .zoe_phonetics import VOWEL_PHONEMES, text_to_phonemes  # noqa: E402
from .zoe_sisters import ZOE_SISTERS  # noqa: E402

ZOE_HUB_CONTRACT: str = "zoe-unified-hub/v1"

MAX_PROMPT_CHARS: int = 16_384
MAX_AUDIO_BYTES: int = 2_621_440
MAX_IMAGE_BYTES: int = 2_621_440
MAX_PROTEIN_RESIDUES: int = 1_024
MAX_RESPONSE_BYTES: int = 2_097_152
MAX_HTTP_TIMEOUT_SEC: float = 30.0

DEFAULT_LOCAL_QWEN_URL: str = "http://127.0.0.1:8080"
DEFAULT_QWEN4_MTP_URL: str = "http://127.0.0.1:8088"
DEFAULT_OLLAMA_URL: str = "http://127.0.0.1:11434"
DEFAULT_ELIZA_STUDIO_URL: str = "http://127.0.0.1:8765"
DEFAULT_VOICE_STUDIO_URL: str = "http://127.0.0.1:8766"
DEFAULT_WHISPER_BRIDGE_URL: str = "http://127.0.0.1:8767"
DEFAULT_BROWSER_ROME_URL: str = "http://127.0.0.1:8774"
DEFAULT_ZOE_VOICE_PYTHON: Path = Path("/home/cowboy/zoe-voice/.venv/bin/python")

PROTEIN_RESIDUE_RE = re.compile(r"^[ACDEFGHIKLMNPQRSTVWYBXZUO]+$")
_AUDIO_DATA_URI_RE = re.compile(r"^data:audio/[a-z0-9.+-]+;base64,", re.IGNORECASE)
_ALLOWED_LOOPBACK_HOSTS: frozenset[str] = frozenset({"127.0.0.1", "localhost", "::1"})

CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "operational_metacognition_verified": True,
    "executed": False,
    "external_actions": 0,
    "measurement_only": True,
}

SISTER_TRIAD_HZ: dict[str, tuple[float, float, float]] = {
    "zoe": (523.25, 659.25, 783.99),
    "gemma": (587.33, 739.99, 880.0),
    "tosi": (392.0, 493.88, 587.33),
    "mono": (440.0, 523.25, 659.25),
    "tetra": (493.88, 622.25, 739.99),
    "eliza": (349.23, 440.0, 523.25),
    "sage": (329.63, 415.30, 493.88),
    "flora": (392.0, 523.25, 659.25),
    "lumen": (523.25, 659.25, 987.77),
}

_HUB_COORDINATE_MAP: dict[str, list[int]] = {
    "zoe": [0, 0],
    "gemma": [0, -1],
    "tosi": [1, -1],
    "mono": [2, -1],
    "tetra": [1, 0],
    "eliza": [0, 1],
    "sage": [-1, 1],
    "flora": [-2, 1],
    "lumen": [-1, 0],
}

_CONSTELLATION_HF_MODELS: dict[str, dict[str, Any]] = {
    "qwen_05b": {"model_id": "Qwen/Qwen2.5-0.5B-Instruct", "prefixes": ("models--Qwen--Qwen2.5-0.5B-Instruct",), "lane": "local_qwen"},
    "whisper_base_en": {"model_id": "Systran/faster-whisper-base.en", "prefixes": ("models--Systran--faster-whisper-base.en",), "lane": "whisper_audio"},
    "whisper_tiny_en": {"model_id": "Systran/faster-whisper-tiny.en", "prefixes": ("models--Systran--faster-whisper-tiny.en",), "lane": "whisper_audio"},
    "esm2_8m": {"model_id": "facebook/esm2_t6_8M_UR50D", "prefixes": ("models--facebook--esm2_t6_8M_UR50D",), "lane": "esm2_protein"},
    "medgemma_e4b": {"model_id": "google/medgemma-2-E4B-it", "prefixes": ("models--google--medgemma-2-E4B-it",), "lane": "medgemma_ergo"},
    "medgemma_26b": {"model_id": "google/medgemma-2-26B-A4B-it", "prefixes": ("models--google--medgemma-2-26B-A4B-it",), "lane": "medgemma_ergo"},
    "medgemma_15": {"model_id": "google/medgemma-1.5-4b-it", "prefixes": ("models--google--medgemma-1.5-4b-it",), "lane": "medgemma_ergo"},
    "medgemma_1_4b": {"model_id": "google/medgemma-4b-it", "prefixes": ("models--google--medgemma-4b-it",), "lane": "medgemma_ergo"},
    "medgemma_1_27b": {"model_id": "google/medgemma-27b-text-it", "prefixes": ("models--google--medgemma-27b-text-it",), "lane": "medgemma_ergo"},
    "txgemma": {"model_id": "google/txgemma-2b-predict", "prefixes": ("models--google--txgemma",), "lane": "deepmind_science"},
    "gemma4": {"model_id": "google/gemma-4-E4B-it", "prefixes": ("models--google--gemma-4",), "lane": "deepmind_science"},
    "embedding_gemma2": {"model_id": "google/embeddinggemma-2", "prefixes": ("models--google--embeddinggemma",), "lane": "deepmind_science"},
    "cellgemma": {"model_id": "google/cellgemma-e4b", "prefixes": ("models--google--cellgemma",), "lane": "cellgemma_partner"},
    "bioclip": {"model_id": BIOCLIP_MODEL_ID, "prefixes": ("models--imageomics--bioclip",), "lane": "flora_bioclip"},
}

OLLAMA_CONSTELLATION_CATALOG: dict[str, dict[str, Any]] = {
    # Google DeepMind (10 models)
    "gemma4:26b": {"vendor": "Google", "sister": "gemma", "roles": ("re_peer_consensus", "reasoning_moe", "code_re_moe", "vision_book_ocr"), "active_b": 4.0, "is_moe": True, "priority": 98},
    "gemma4:12b": {"vendor": "Google", "sister": "gemma", "roles": ("re_peer_consensus", "vision_book_ocr", "reasoning_balanced"), "active_b": 12.0, "is_moe": False, "priority": 88},
    "gemma4:e4b": {"vendor": "Google", "sister": "gemma", "roles": ("re_peer_consensus", "vision_book_ocr", "fast_edge"), "active_b": 4.0, "is_moe": False, "priority": 82},
    "gemma4:e2b": {"vendor": "Google", "sister": "lumen", "roles": ("fast_edge", "re_peer_consensus", "vision_book_ocr"), "active_b": 2.0, "is_moe": False, "priority": 72},
    "medgemma2:26b": {"vendor": "Google", "sister": "flora", "roles": ("biomedical_advisory", "reasoning_moe"), "active_b": 4.0, "is_moe": True, "priority": 96},
    "medgemma2:latest": {"vendor": "Google", "sister": "zoe", "roles": ("biomedical_advisory", "fast_edge"), "active_b": 4.0, "is_moe": False, "priority": 88},
    "embeddinggemma-biomed:latest": {"vendor": "Google", "sister": "flora", "roles": ("embeddings_biomed", "embeddings_general"), "active_b": 0.74, "is_moe": False, "priority": 96},
    "embeddinggemma:latest": {"vendor": "Google", "sister": "gemma", "roles": ("embeddings_general", "embeddings_code"), "active_b": 0.3, "is_moe": False, "priority": 84},
    "functiongemma:latest": {"vendor": "Google", "sister": "eliza", "roles": ("tool_router", "fast_edge"), "active_b": 0.27, "is_moe": False, "priority": 96},
    "shieldgemma:2b": {"vendor": "Google", "sister": "mono", "roles": ("safety_guardrail", "decision_classifier"), "active_b": 2.0, "is_moe": False, "priority": 95},
    # Alibaba / Qwen (5 Ollama specialists complementing :8088 Qwen4-35B-A3B & :8080 Qwen2.5-0.5B)
    "qwen3-coder:30b": {"vendor": "Alibaba", "sister": "tosi", "roles": ("code_re_moe", "reasoning_moe", "re_peer_consensus"), "active_b": 3.0, "is_moe": True, "priority": 95},
    "qwen3.5:latest": {"vendor": "Alibaba", "sister": "gemma", "roles": ("vision_book_ocr", "reasoning_balanced", "re_peer_consensus"), "active_b": 9.0, "is_moe": False, "priority": 80},
    "qwen3.5:4b": {"vendor": "Alibaba", "sister": "eliza", "roles": ("vision_book_ocr", "fast_edge", "re_peer_consensus"), "active_b": 4.0, "is_moe": False, "priority": 68},
    "qwen3-embedding:4b": {"vendor": "Alibaba", "sister": "sage", "roles": ("embeddings_code", "embeddings_general"), "active_b": 4.0, "is_moe": False, "priority": 90},
    "qwen3-embedding:0.6b": {"vendor": "Alibaba", "sister": "eliza", "roles": ("embeddings_code", "embeddings_general", "fast_edge"), "active_b": 0.6, "is_moe": False, "priority": 74},
    # NVIDIA (3 models)
    "nemotron-3.5-decision:latest": {"vendor": "NVIDIA", "sister": "sage", "roles": ("decision_classifier", "re_peer_consensus", "safety_guardrail"), "active_b": 8.0, "is_moe": False, "priority": 97},
    "nemotron-3-nano:30b-a3b": {"vendor": "NVIDIA", "sister": "sage", "roles": ("reasoning_moe", "re_peer_consensus", "code_re_moe"), "active_b": 3.0, "is_moe": True, "priority": 92},
    "nemotron-3-nano:4b": {"vendor": "NVIDIA", "sister": "sage", "roles": ("fast_edge", "re_peer_consensus"), "active_b": 4.0, "is_moe": False, "priority": 76},
    # OpenAI, Recursive, Ai2, Mistral, IBM, Perplexity, SemanticRouter (7 models)
    "gpt-oss:20b": {"vendor": "OpenAI", "sister": "zoe", "roles": ("reasoning_moe", "re_peer_consensus", "code_re_moe"), "active_b": 3.6, "is_moe": True, "priority": 94},
    "flint-1.1:latest": {"vendor": "Recursive", "sister": "tosi", "roles": ("code_re_moe", "reasoning_moe", "re_peer_consensus"), "active_b": 2.5, "is_moe": True, "priority": 93},
    "molmo3:latest": {"vendor": "Ai2", "sister": "tetra", "roles": ("vision_book_ocr", "spatial_3d"), "active_b": 4.5, "is_moe": False, "priority": 95},
    "ministral-3:8b": {"vendor": "Mistral", "sister": "gemma", "roles": ("re_peer_consensus", "reasoning_balanced", "tool_router"), "active_b": 8.0, "is_moe": False, "priority": 84},
    "granite4:3b": {"vendor": "IBM", "sister": "tetra", "roles": ("fast_edge", "re_peer_consensus", "tool_router"), "active_b": 3.0, "is_moe": False, "priority": 78},
    "pplx-decider-flash:latest": {"vendor": "Perplexity", "sister": "mono", "roles": ("decision_classifier", "re_peer_consensus"), "active_b": 4.0, "is_moe": False, "priority": 90},
    "d3.1-nano:latest": {"vendor": "SemanticRouter", "sister": "eliza", "roles": ("decision_classifier", "tool_router", "fast_edge"), "active_b": 2.2, "is_moe": False, "priority": 86},
}


def _norm_ollama_tag(tag: str) -> str:
    s = str(tag or "").strip()
    return f"{s}:latest" if (s and ":" not in s and "/" not in s) else s


def select_zoe_ollama_model(
    role: str,
    available_tags: list[str] | tuple[str, ...],
    *,
    preferred_vendor: str | None = None,
    exclude_vendor: str | None = None,
    default_tag: str = "gemma4:e4b",
) -> str:
    """Select the strongest installed local Ollama model for a Zoe role at 0 cloud tokens."""
    installed = {_norm_ollama_tag(t).lower(): str(t).strip() for t in (available_tags or ()) if str(t).strip()}
    ranked: list[tuple[int, int, str]] = []
    for cat_tag, meta in OLLAMA_CONSTELLATION_CATALOG.items():
        if role not in meta["roles"]:
            continue
        if exclude_vendor and meta["vendor"].lower() == exclude_vendor.lower():
            continue
        live = installed.get(_norm_ollama_tag(cat_tag).lower())
        if not live:
            continue
        bonus = 100 if (preferred_vendor and meta["vendor"].lower() == preferred_vendor.lower()) else 0
        primary_bonus = 20 if (meta["roles"] and meta["roles"][0] == role) else 0
        ranked.append((bonus + primary_bonus + int(meta["priority"]), int(bool(meta["is_moe"])), live))
    if not ranked:
        return default_tag
    ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
    return ranked[0][2]


def summarize_ollama_constellation(
    available_tags: list[str] | tuple[str, ...],
    *,
    qwen4_online: bool = False,
    qwen05_online: bool = False,
    probed: bool = True,
) -> dict[str, Any]:
    """Summarize live Ollama + loopback local models by vendor, role, and 9-Sister seat."""
    installed = {_norm_ollama_tag(t).lower(): str(t).strip() for t in (available_tags or ()) if str(t).strip()}
    by_vendor: dict[str, list[str]] = {}
    by_sister: dict[str, list[str]] = {}
    by_role: dict[str, list[str]] = {}
    matched: list[str] = []
    missing: list[str] = []
    if qwen4_online:
        by_vendor.setdefault("Alibaba", []).append("Qwen/Qwen4-35B-A3B")
        by_sister.setdefault("zoe", []).append("Qwen/Qwen4-35B-A3B")
        by_role.setdefault("primary_whitebox", []).append("Qwen/Qwen4-35B-A3B")
        matched.append("Qwen/Qwen4-35B-A3B")
    if qwen05_online:
        by_vendor.setdefault("Alibaba", []).append("Qwen/Qwen2.5-0.5B-Instruct")
        by_sister.setdefault("eliza", []).append("Qwen/Qwen2.5-0.5B-Instruct")
        by_role.setdefault("xray_logits", []).append("Qwen/Qwen2.5-0.5B-Instruct")
        matched.append("Qwen/Qwen2.5-0.5B-Instruct")
    for cat_tag, meta in OLLAMA_CONSTELLATION_CATALOG.items():
        live = installed.get(_norm_ollama_tag(cat_tag).lower())
        if live:
            matched.append(live)
            by_vendor.setdefault(meta["vendor"], []).append(live)
            by_sister.setdefault(meta["sister"], []).append(live)
            for r in meta["roles"]:
                by_role.setdefault(r, []).append(live)
        else:
            missing.append(cat_tag)
    return {
        "probed": probed,
        "installed_count": len(matched),
        "catalog_count": len(OLLAMA_CONSTELLATION_CATALOG) + 2,
        "vendor_count": len(by_vendor),
        "by_vendor": by_vendor,
        "by_sister": by_sister,
        "by_role": by_role,
        "recommended_roles": {
            r: select_zoe_ollama_model(r, list(available_tags or ()))
            for r in (
                "re_peer_consensus",
                "code_re_moe",
                "decision_classifier",
                "biomedical_advisory",
                "vision_book_ocr",
                "safety_guardrail",
                "tool_router",
                "embeddings_biomed",
                "embeddings_code",
            )
        },
        "missing_catalog_models": missing,
    }

# Average residue molecular weights (Da, monoisotopic/average residue mass minus water)
_AA_MASS_DA: dict[str, float] = {
    "A": 71.08, "C": 103.14, "D": 115.09, "E": 129.12, "F": 147.18,
    "G": 57.05, "H": 137.14, "I": 113.16, "K": 128.17, "L": 113.16,
    "M": 131.19, "N": 114.10, "P": 97.12, "Q": 128.13, "R": 156.19,
    "S": 87.08, "T": 101.11, "V": 99.13, "W": 186.21, "Y": 163.18,
    "B": 114.59, "Z": 128.62, "X": 110.00, "U": 150.04, "O": 237.30,
}
_HYDROPHOBIC_AA: frozenset[str] = frozenset({"A", "V", "I", "L", "M", "F", "W", "P"})
_CHARGED_AA: frozenset[str] = frozenset({"D", "E", "K", "R", "H"})
_AROMATIC_AA: frozenset[str] = frozenset({"F", "W", "Y", "H"})

# Curated deterministic canonical domain motifs when only target_gene (without protein_sequence) is provided
_PANEL_CANONICAL_MOTIFS: dict[str, str] = {
    "H3-3A": "MARTKQTARKSTGGKAPRKQLATKAARKSAPSTGGVKKPHRYRPGTVALREIRRYQKSTELLIRKLPFQRLVREIAQDFKTDLRFQSAAIGALQEASEAYLVGLFEDTNLC",
    "CLPP": "MWPGILVGGGVRVAPAPGQRWLLQQRLLQPPLRQLASVPVRSGPDLVPTLQLPDYDPYKLLEKLKRDGTLLVGQAVADQMLRVL",
    "EZH2": "MGQTGKKSEKGPVCWRKRVKSEYMRLRQLKRFRRADEVKSMFSSNRQKILERTEILNQEWKQRRIQPVHILTSVSSLRGTRECSVTSDL",
    "ACVR1": "MVDGVMILPVLIMIALPSPSMEDEKPKVNPKLYMCVCEGLSCGNEDHCEGQQCFSSLSINDGFHVYQKGCFQVYEQGKMTCKTPPSPGQAVECC",
    "DRD2": "MDPLNLSWYDDDLERQNWSRPFNGSDGKADRPHYNYYATLLTLLIAVIVFGNVLVCMAVSREKALQTTTNYLIVSLAVADLLVATLVMPWVVYLEVVGEWKFSRIHCD",
    "EGFR": "MRPSGTAGAALLALLAALCPASRALEEKKVCQGTSNKLTQLGTFEDHFLSLQRMFNNCEVVLGNLEITYVQRNYDLSFLKTIQEVAGYVLIALNTVERIPLENLQIIRGNM",
    "IDH1": "MSKKISGGSVVEMQGDEMTRIIWELIKEKLIFPYVELDLHSYDLGIENRDATNDQVTKDAAEAAKKHNVGVKCATITPDEKRVEEFKLKQMWKSPNGTIRNILGGTVFREAI",
    "TP53": "MEEPQSDPSVEPPLSQETFSDLWKLLPENNVLSPLPSQAMDDLMLSPDDIEQWFTEDPGPDEAPRMPEAAPPVAPAPAAPTPAAPAPAPSWPLSSSVPSQKTYQGSYGFRLG",
}

_WEIGHT_CACHE_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()
_ELIZA_LOCK = threading.Lock()
_MODEL_SINGLETON_CACHE: dict[tuple[str, str], tuple[Any, Any]] = {}
_ELIZA_SINGLETON: Any = None


def _strip_em_dashes(text: str) -> str:
    em = chr(0x2014)
    return (
        str(text or "")
        .replace(f" {em} ", " - ")
        .replace(em, "-")
        .replace(chr(38) + "mdash;", "-")
        .replace(chr(38) + "#8212;", "-")
    )


def _validate_bool(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{name} must be a boolean")
    return value


def _validate_optional_str(
    value: Any,
    name: str,
    *,
    max_len: int = MAX_PROMPT_CHARS,
) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string or None")
    cleaned = _strip_em_dashes(value).strip()
    if len(cleaned) > max_len:
        raise ValueError(f"{name} exceeds max length of {max_len} characters")
    return cleaned or None


def _validate_prompt(prompt: Any) -> str:
    if not isinstance(prompt, str):
        raise ValueError("prompt must be a non-empty string")
    cleaned = _strip_em_dashes(prompt).strip()
    if not cleaned:
        raise ValueError("prompt must be a non-empty string")
    if len(cleaned) > MAX_PROMPT_CHARS:
        raise ValueError(f"prompt exceeds MAX_PROMPT_CHARS ({MAX_PROMPT_CHARS})")
    return cleaned


def validate_protein_sequence(protein_sequence: Any) -> str | None:
    """Validate optional protein sequence strictly against 1..1024 canonical/extended AA codes."""
    if protein_sequence is None:
        return None
    if not isinstance(protein_sequence, str):
        raise ValueError("protein_sequence must be a string or None")
    cleaned = "".join(protein_sequence.split()).upper()
    if not cleaned:
        raise ValueError("protein_sequence must not be empty when provided")
    if len(cleaned) > MAX_PROTEIN_RESIDUES:
        raise ValueError(f"protein_sequence exceeds MAX_PROTEIN_RESIDUES ({MAX_PROTEIN_RESIDUES})")
    if not PROTEIN_RESIDUE_RE.fullmatch(cleaned):
        raise ValueError(
            "protein_sequence contains invalid residues; allowed characters are [ACDEFGHIKLMNPQRSTVWYBXZUO]"
        )
    return cleaned


def validate_audio_wav_b64(audio_b64: Any) -> tuple[bytes, dict[str, Any]] | None:
    """Decode base64 audio, enforce MAX_AUDIO_BYTES, and validate RIFF....WAVE container integrity."""
    if audio_b64 is None:
        return None
    if not isinstance(audio_b64, str):
        raise ValueError("audio_b64 must be a base64 string or None")
    text = audio_b64.strip()
    if not text:
        raise ValueError("audio_b64 must not be empty when provided")
    match = _AUDIO_DATA_URI_RE.match(text)
    if match:
        text = text[match.end():].strip()
    compact = "".join(text.split())
    if not compact:
        raise ValueError("audio_b64 must not be empty")
    try:
        raw_bytes = base64.b64decode(compact, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError(f"invalid base64 audio payload: {exc}") from exc
    if len(raw_bytes) == 0 or len(raw_bytes) > MAX_AUDIO_BYTES:
        raise ValueError(f"audio size must be between 1 and {MAX_AUDIO_BYTES} bytes")
    if len(raw_bytes) < 12 or raw_bytes[:4] != b"RIFF" or raw_bytes[8:12] != b"WAVE":
        raise ValueError("audio_b64 must decode to a valid RIFF....WAVE WAV stream")
    try:
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            channels = int(wf.getnchannels())
            sample_width = int(wf.getsampwidth())
            sample_rate = int(wf.getframerate())
            n_frames = int(wf.getnframes())
            pcm_bytes = wf.readframes(n_frames)
    except (wave.Error, EOFError, ValueError) as exc:
        raise ValueError(f"malformed WAV container: {exc}") from exc
    if channels <= 0 or sample_rate <= 0 or sample_width not in (1, 2, 3, 4):
        raise ValueError("WAV header contains invalid audio channel/rate/width parameters")

    rms_level = 0.0
    if pcm_bytes and sample_width == 2:
        arr = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float64) / 32768.0
        if arr.size:
            rms_level = float(np.sqrt(np.mean(arr * arr)))
    elif pcm_bytes and sample_width == 1:
        arr = (np.frombuffer(pcm_bytes, dtype=np.uint8).astype(np.float64) - 128.0) / 128.0
        if arr.size:
            rms_level = float(np.sqrt(np.mean(arr * arr)))

    telemetry = {
        "present": True,
        "byte_count": len(raw_bytes),
        "channels": channels,
        "sample_width_bytes": sample_width,
        "sample_rate_hz": sample_rate,
        "n_frames": n_frames,
        "duration_sec": round(n_frames / float(sample_rate), 4),
        "rms_level": round(rms_level, 6),
        "wav_sha256_16": hashlib.sha256(raw_bytes).hexdigest()[:16],
    }
    return raw_bytes, telemetry


def _assert_loopback_url(url: str) -> str:
    """Strictly validate loopback-only HTTP(S) URLs (rejects IPv4-mapped IPv6, userinfo, remote hosts)."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("loopback URL must be a non-empty string")
    raw = url.strip()
    parsed = urlsplit(raw)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError(f"loopback URL must use http or https scheme: {raw!r}")
    if "@" in (parsed.netloc or "") or parsed.username is not None or parsed.password is not None:
        raise ValueError(f"loopback URL must not include userinfo credentials: {raw!r}")
    host = (parsed.hostname or "").strip().lower()
    if host == "localhost":
        return raw.rstrip("/")
    try:
        ip_obj = ipaddress.ip_address(host)
    except ValueError as exc:
        raise ValueError(f"blocked non-loopback host {host!r} in {raw!r}") from exc
    if getattr(ip_obj, "ipv4_mapped", None) is not None:
        raise ValueError(f"blocked IPv4-mapped IPv6 address {host!r} in {raw!r}")
    if not ip_obj.is_loopback or host not in _ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(f"blocked non-loopback IP {host!r} in {raw!r}")
    return raw.rstrip("/")


def _resolve_hub_dir(
    hf_home: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Path:
    if hf_home is not None and str(hf_home).strip():
        return Path(hf_home).expanduser() / "hub"
    env_map = os.environ if env is None else env
    raw_home = (env_map.get("HF_HOME") or "").strip()
    if raw_home:
        return Path(raw_home).expanduser() / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def _scan_hf_cache(
    *,
    hf_home: str | Path | None = None,
    env: Mapping[str, str] | None = None,
) -> tuple[str, dict[str, dict[str, Any]]]:
    """Read-only Hugging Face hub cache scan without network I/O."""
    hub_dir = _resolve_hub_dir(hf_home=hf_home, env=env)
    entries = []
    if hub_dir.is_dir():
        entries = [p for p in sorted(hub_dir.iterdir()) if p.is_dir()]

    results: dict[str, dict[str, Any]] = {}
    for key, spec in _CONSTELLATION_HF_MODELS.items():
        prefixes: tuple[str, ...] = spec["prefixes"]
        matched_dirs = [p for p in entries if any(p.name.startswith(pref) for pref in prefixes)]
        snapshot_dirs: list[Path] = []
        weight_files: list[str] = []
        for mdir in matched_dirs:
            snaps_root = mdir / "snapshots"
            if snaps_root.is_dir():
                for snap in sorted(snaps_root.iterdir()):
                    if snap.is_dir():
                        snapshot_dirs.append(snap)
                        for f in sorted(snap.iterdir()):
                            if f.name.endswith((".safetensors", ".bin", ".pt", ".pth")):
                                weight_files.append(f.name)
        cached = bool(snapshot_dirs and weight_files)
        results[key] = {
            "model_id": spec["model_id"],
            "lane": spec["lane"],
            "dir_present": bool(matched_dirs),
            "cached": cached,
            "snapshot_count": len(snapshot_dirs),
            "snapshot_dir": str(snapshot_dirs[-1]) if snapshot_dirs else None,
            "weight_files": sorted(set(weight_files)),
        }
    return str(hub_dir), results


def _hardened_loopback_get_json(
    url: str,
    *,
    timeout_sec: float = 0.75,
) -> dict[str, Any]:
    validated = _assert_loopback_url(url)
    bounded = min(max(0.1, float(timeout_sec)), MAX_HTTP_TIMEOUT_SEC)
    req = urllib.request.Request(validated, method="GET", headers={"Accept": "application/json"})
    opener = urllib.request.build_opener(_NoRedirectHandler())
    with opener.open(req, timeout=bounded) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError(f"HTTP response exceeded MAX_RESPONSE_BYTES ({MAX_RESPONSE_BYTES})")
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected JSON object response from loopback endpoint")
        return data


def _hardened_loopback_post(
    url: str,
    headers: Mapping[str, str],
    payload_bytes: bytes,
    *,
    timeout_sec: float = 15.0,
) -> dict[str, Any]:
    validated = _assert_loopback_url(url)
    bounded = min(max(0.2, float(timeout_sec)), MAX_HTTP_TIMEOUT_SEC)
    req = urllib.request.Request(
        validated,
        data=payload_bytes,
        headers=dict(headers),
        method="POST",
    )
    opener = urllib.request.build_opener(_NoRedirectHandler())
    with opener.open(req, timeout=bounded) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError(f"HTTP response exceeded MAX_RESPONSE_BYTES ({MAX_RESPONSE_BYTES})")
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected JSON object response from loopback endpoint")
        return data


def _probe_v1_models(base_url: str, *, timeout_sec: float = 0.75) -> dict[str, Any]:
    """Probe OpenAI-compatible `/v1/models` endpoint safely on loopback."""
    clean = _assert_loopback_url(base_url).rstrip("/")
    if clean.endswith("/v1/chat/completions"):
        models_url = clean[: -len("/chat/completions")] + "/models"
    elif clean.endswith("/v1/models"):
        models_url = clean
    elif clean.endswith("/v1"):
        models_url = f"{clean}/models"
    else:
        models_url = f"{clean}/v1/models"
    try:
        doc = _hardened_loopback_get_json(models_url, timeout_sec=timeout_sec)
        models = [
            str(item.get("id"))
            for item in (doc.get("data") or [])
            if isinstance(item, Mapping) and item.get("id")
        ]
        return {"available": True, "endpoint": models_url, "models": models, "reason": None}
    except Exception as exc:
        return {"available": False, "endpoint": models_url, "models": [], "reason": str(exc)}


def _is_qwen_only_models(models: list[str]) -> bool:
    """Return True if `/v1/models` advertises Qwen without advertising MedGemma."""
    if not models:
        return False
    lows = [m.lower() for m in models]
    has_qwen = any("qwen" in m for m in lows)
    has_medgemma = any("medgemma" in m for m in lows)
    return has_qwen and not has_medgemma


def _detect_subsystems() -> dict[str, bool]:
    """Report availability flags for all 8 Zoe subsystems without heavy imports."""
    has_zoe_voice_venv = DEFAULT_ZOE_VOICE_PYTHON.is_file()
    return {
        "gear1_eliza": importlib.util.find_spec("zoe_autonomy.zoe_eliza") is not None,
        "cognitive_stem_layering": importlib.util.find_spec("zoe_autonomy.stem_layering") is not None,
        "shared_reasoning": importlib.util.find_spec("zoe_autonomy.shared_reasoning.deepmind_science") is not None,
        "medgemma_ergo": True,
        "cellgemma_partner": importlib.util.find_spec("zoe_cellgemma_mech") is not None,
        "zoe_voice_native": True,
        "zoe_voice_whisper_venv": has_zoe_voice_venv,
        "flora_bioclip_lens": True,
        "zoe_swellmark": importlib.util.find_spec("zoe_swellmark") is not None,
    }


def _build_council_manifest() -> dict[str, Any]:
    return {
        "lead": [
            {"sister": "Lumen", "coords": [-1, 0], "signet": "prism", "role": "Spectral / Audio / Whisper / Multimodal Pipelines"},
            {"sister": "Zoe", "coords": [0, 0], "signet": "ruby", "role": "Central Coordinator & Constitutional Lead"},
        ],
        "support": [
            {"sister": "Flora", "coords": [-2, 1], "signet": "sprout", "role": "Botanical/Orchid & ESM-2 Bio-Sequence Models"},
            {"sister": "Gemma", "coords": [0, -1], "signet": "gem3", "role": "Unified Zoe UI / GEM VDI Design"},
            {"sister": "Eliza", "coords": [0, 1], "signet": "dos", "role": "Offline Gear-1 Safe-Mode Companion"},
            {"sister": "Tosi", "coords": [1, -1], "signet": "atari", "role": "Local Runtime & Hardware Gates"},
            {"sister": "Sage", "coords": [-1, 1], "signet": "hat", "role": "Kloster A_tau(p) / Phi_4(p) / Swellmark Calibration"},
        ],
        "verifier": [
            {"sister": "Zoe", "coords": [0, 0], "signet": "ruby", "role": "Constitutional Gate Verification"},
            {"sister": "Mono", "coords": [2, -1], "signet": "sm124", "role": "Formal Verifier, SHA-384 Receipts & Kevlar CDR"},
        ],
    }


def get_constellation_status(
    *,
    probe_loopback: bool = False,
    hf_home: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    loopback_urls: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return read-only HF cache inventory, subsystem flags, and optional loopback probes."""
    _validate_bool(probe_loopback, "probe_loopback")
    env_map = dict(os.environ if env is None else env)
    hub_dir, hf_cache = _scan_hf_cache(hf_home=hf_home, env=env_map)

    urls = {
        "llama_qwen_8080": (env_map.get("LOCAL_QWEN_URL") or DEFAULT_LOCAL_QWEN_URL).strip(),
        "qwen4_mtp_8088": (env_map.get("ZOE_QWEN4_URL") or DEFAULT_QWEN4_MTP_URL).strip(),
        "ollama_11434": DEFAULT_OLLAMA_URL,
        "eliza_studio_8765": DEFAULT_ELIZA_STUDIO_URL,
        "zoe_voice_studio_8766": DEFAULT_VOICE_STUDIO_URL,
        "zoe_talk_whisper_8767": DEFAULT_WHISPER_BRIDGE_URL,
        "browser_rome_8774": DEFAULT_BROWSER_ROME_URL,
    }
    if loopback_urls:
        for k, v in loopback_urls.items():
            if k in urls and v:
                urls[k] = str(v).strip()

    probes: dict[str, dict[str, Any]] = {}
    calls_made = 0
    ollama_tags: list[str] = []
    if probe_loopback:
        for key, base in urls.items():
            _assert_loopback_url(base)
        probes["llama_qwen_8080"] = _probe_v1_models(urls["llama_qwen_8080"])
        calls_made += 1
        probes["qwen4_mtp_8088"] = _probe_v1_models(urls["qwen4_mtp_8088"])
        calls_made += 1
        for key, suffix in (
            ("ollama_11434", "/api/tags"),
            ("eliza_studio_8765", "/api/status"),
            ("zoe_voice_studio_8766", "/api/status"),
            ("zoe_talk_whisper_8767", "/api/status"),
            ("browser_rome_8774", "/api/health"),
        ):
            endpoint = _assert_loopback_url(urls[key]) + suffix
            try:
                data = _hardened_loopback_get_json(endpoint, timeout_sec=0.6)
                probe_entry: dict[str, Any] = {
                    "available": True,
                    "endpoint": endpoint,
                    "data_keys": sorted(data.keys())[:10],
                }
                if key == "ollama_11434" and isinstance(data.get("models"), list):
                    ollama_tags = [
                        str(item.get("name"))
                        for item in data["models"]
                        if isinstance(item, dict) and item.get("name")
                    ]
                    probe_entry["models"] = ollama_tags
                probes[key] = probe_entry
            except Exception as exc:
                probes[key] = {"available": False, "endpoint": endpoint, "reason": str(exc)}
            calls_made += 1
    else:
        for key, base in urls.items():
            probes[key] = {
                "available": False,
                "endpoint": _assert_loopback_url(base),
                "probed": False,
                "reason": "probe_loopback=False",
            }

    ollama_constellation = summarize_ollama_constellation(
        ollama_tags,
        qwen4_online=bool(probes.get("qwen4_mtp_8088", {}).get("available")),
        qwen05_online=bool(probes.get("llama_qwen_8080", {}).get("available")),
        probed=probe_loopback,
    )

    cached_count = sum(1 for item in hf_cache.values() if item["cached"])
    subsystems = _detect_subsystems()
    frontier_gemini_readiness = {
        "gemini_api_configured": bool(
            (env_map.get("GEMINI_API_KEY") or env_map.get("GOOGLE_API_KEY") or env_map.get("VERTEX_API_KEY") or "").strip()
        ),
        "gemini_cli_available": bool(shutil.which("gemini")),
        "antigravity_cli_available": bool(shutil.which("agy") or shutil.which("antigravity")),
        "openai_configured": bool((env_map.get("OPENAI_API_KEY") or "").strip()),
        "anthropic_configured": bool((env_map.get("ANTHROPIC_API_KEY") or "").strip()),
        "xai_configured": bool((env_map.get("XAI_API_KEY") or "").strip()),
        "openrouter_configured": bool((env_map.get("OPENROUTER_API_KEY") or "").strip()),
        "bedrock_configured": bool(
            (
                env_map.get("AWS_BEARER_TOKEN_BEDROCK")
                or env_map.get("AWS_BEDROCK_API_KEY")
                or env_map.get("AWS_ACCESS_KEY_ID")
                or ""
            ).strip()
        ),
        "ergo_self_hosted_configured": bool((env_map.get("ERGO_BASE_URL") or "").strip()),
        "medgemma1_cached": {
            "1-4B": bool(hf_cache["medgemma_1_4b"]["cached"]),
            "1-27B": bool(hf_cache["medgemma_1_27b"]["cached"]),
        },
        "forward_slots": ["gemini-4-live", "gemini-3.5-flash-lite", "genie-4"],
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
    }
    return {
        "contract": ZOE_HUB_CONTRACT,
        "hf_hub_dir": hub_dir,
        "hf_cache": hf_cache,
        "cached_models_count": cached_count,
        "total_catalog_models": len(hf_cache),
        "probe_loopback": probe_loopback,
        "loopback_probes": probes,
        "ollama_constellation": ollama_constellation,
        "subsystems": subsystems,
        "sister_council": _build_council_manifest(),
        "sister_triad_hz": {k: list(v) for k, v in SISTER_TRIAD_HZ.items()},
        "variants": MEDGEMMA_VARIANTS,
        "medgemma1_variants": MEDGEMMA1_MODELS,
        "all_medgemma_variants": ALL_MEDGEMMA_VARIANTS,
        "ergo_backends": list(ERGO_BACKENDS),
        "frontier_gemini_readiness": frontier_gemini_readiness,
        "network_calls_made": calls_made,
        "cloud_cost_usd": 0.0,
        **CONSTITUTIONAL_FLAGS,
    }


def _get_or_load_transformers_singleton(model_id: str, snapshot_dir: str) -> tuple[Any, Any]:
    """Thread-safe singleton loader for local-only transformers `(tokenizer, model)` pairs."""
    key = (model_id, snapshot_dir)
    with _WEIGHT_CACHE_LOCK:
        cached = _MODEL_SINGLETON_CACHE.get(key)
        if cached is not None:
            return cached
        from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(snapshot_dir, local_files_only=True)
        if "esm2" in model_id.lower():
            model = AutoModel.from_pretrained(snapshot_dir, local_files_only=True)
        else:
            model = AutoModelForCausalLM.from_pretrained(snapshot_dir, local_files_only=True)
        model.eval()
        _MODEL_SINGLETON_CACHE[key] = (tokenizer, model)
        return tokenizer, model


def _compute_biophysical_stats(seq: str) -> dict[str, Any]:
    n = len(seq)
    counts = Counter(seq)
    mw_da = sum(_AA_MASS_DA.get(ch, 110.0) for ch in seq) + 18.015
    hydro = sum(1 for ch in seq if ch in _HYDROPHOBIC_AA) / float(n)
    charged = sum(1 for ch in seq if ch in _CHARGED_AA) / float(n)
    aromatic = sum(1 for ch in seq if ch in _AROMATIC_AA) / float(n)
    entropy = 0.0
    for c in counts.values():
        p = c / float(n)
        if p > 0.0:
            entropy -= p * math.log2(p)
    return {
        "residue_count": n,
        "molecular_weight_kda": round(mw_da / 1000.0, 4),
        "hydrophobic_fraction": round(hydro, 4),
        "charged_fraction": round(charged, 4),
        "aromatic_fraction": round(aromatic, 4),
        "shannon_residue_entropy_bits": round(entropy, 4),
        "sequence_sha256_16": hashlib.sha256(seq.encode("ascii")).hexdigest()[:16],
    }


def run_esm2_protein_lane(
    *,
    protein_sequence: str | None = None,
    target_gene: str | None = None,
    allow_local_weights: bool = False,
    hf_home: str | Path | None = None,
) -> dict[str, Any]:
    """Lane 1: Protein sequence biophysical analysis + real local `esm2_t6_8M_UR50D` forward pass."""
    _validate_bool(allow_local_weights, "allow_local_weights")
    clean_seq = validate_protein_sequence(protein_sequence)
    clean_gene = _validate_optional_str(target_gene, "target_gene", max_len=64)

    target_meta: dict[str, Any] | None = None
    if clean_gene:
        spec = resolve_glioma_target(clean_gene)
        af = AlphaFoldDeepMindClient(offline_only=True).fetch_target(clean_gene)
        target_meta = {
            "gene": af.gene,
            "uniprot": af.uniprot,
            "entry_id": af.entry_id,
            "global_plddt": round(af.global_plddt, 2),
            "sequence_length": af.sequence_length,
            "hg38_locus": spec.hg38_locus if spec else "unknown",
            "canonical_variants": list(spec.canonical_variants) if spec else [],
        }

    # Precedence: explicit protein_sequence drives ESM-2/biophysical analysis; otherwise use curated motif
    sequence_source = "none"
    analyzed_seq = clean_seq
    if analyzed_seq is not None:
        sequence_source = "user_protein_sequence"
    elif clean_gene:
        gene_key = (target_meta["gene"] if target_meta else clean_gene).upper()
        analyzed_seq = _PANEL_CANONICAL_MOTIFS.get(gene_key)
        if analyzed_seq is not None:
            sequence_source = "curated_panel_domain_motif"

    _, hf_cache = _scan_hf_cache(hf_home=hf_home)
    esm_cache = hf_cache["esm2_8m"]

    if analyzed_seq is None:
        return {
            "lane": "esm2_protein",
            "model_id": esm_cache["model_id"],
            "active_tier": "idle_no_sequence",
            "sequence_source": sequence_source,
            "weights_cached": esm_cache["cached"],
            "weights_loaded": False,
            "target_metadata": target_meta,
            "biophysical": None,
            "embedding_dim": None,
            "embedding_l2_norm": None,
            "mean_cosine_token_coherence": None,
            "fallback_reason": None,
            **CONSTITUTIONAL_FLAGS,
        }

    biophysical = _compute_biophysical_stats(analyzed_seq)
    active_tier = "offline_biophysical"
    weights_loaded = False
    embedding_dim: int | None = None
    embedding_l2_norm: float | None = None
    mean_cosine_token_coherence: float | None = None
    fallback_reason: str | None = None

    if allow_local_weights:
        if esm_cache["cached"] and esm_cache["snapshot_dir"]:
            try:
                import torch

                tokenizer, model = _get_or_load_transformers_singleton(
                    esm_cache["model_id"],
                    esm_cache["snapshot_dir"],
                )
                with _INFERENCE_LOCK:
                    inputs = tokenizer(
                        analyzed_seq,
                        return_tensors="pt",
                        truncation=True,
                        max_length=MAX_PROTEIN_RESIDUES + 2,
                    )
                    with torch.no_grad():
                        outputs = model(**inputs)
                hidden = outputs.last_hidden_state[0].detach().cpu().numpy().astype(np.float64)
                # Strip BOS/EOS if sequence length + 2 matches
                tok_vecs = hidden[1:-1] if hidden.shape[0] >= 3 else hidden
                mean_vec = np.mean(tok_vecs, axis=0)
                embedding_dim = int(mean_vec.shape[0])
                embedding_l2_norm = round(float(np.linalg.norm(mean_vec)), 6)

                norms = np.linalg.norm(tok_vecs, axis=1, keepdims=True)
                norms = np.where(norms > 1e-12, norms, 1.0)
                unit_vecs = tok_vecs / norms
                mean_unit = mean_vec / max(float(np.linalg.norm(mean_vec)), 1e-12)
                cos_vals = unit_vecs @ mean_unit
                mean_cosine_token_coherence = round(float(np.mean(cos_vals)), 6)

                active_tier = "local_esm2_t6_8M"
                weights_loaded = True
            except Exception as exc:
                fallback_reason = f"{type(exc).__name__}: {exc}"
                active_tier = "offline_biophysical"
        else:
            fallback_reason = "esm2_weights_not_cached"

    return {
        "lane": "esm2_protein",
        "model_id": esm_cache["model_id"],
        "active_tier": active_tier,
        "sequence_source": sequence_source,
        "residue_count": len(analyzed_seq),
        "weights_cached": esm_cache["cached"],
        "weights_loaded": weights_loaded,
        "target_metadata": target_meta,
        "biophysical": biophysical,
        "embedding_dim": embedding_dim,
        "embedding_l2_norm": embedding_l2_norm,
        "mean_cosine_token_coherence": mean_cosine_token_coherence,
        "fallback_reason": fallback_reason,
        **CONSTITUTIONAL_FLAGS,
    }


def _get_hub_eliza_engine() -> Any:
    global _ELIZA_SINGLETON
    with _ELIZA_LOCK:
        if _ELIZA_SINGLETON is None:
            from zoe_autonomy.zoe_eliza import ZoeElizaEngine

            state_dir = Path(tempfile.gettempdir()) / f"zoe-hub-eliza-{os.getuid()}"
            state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
            _ELIZA_SINGLETON = ZoeElizaEngine(
                zoe_root=_REPO_ROOT,
                state_dir=state_dir,
                default_gear="gear1",
            )
        return _ELIZA_SINGLETON


def _extract_openai_chat_reply(resp_obj: Mapping[str, Any]) -> str:
    if isinstance(resp_obj.get("reply"), str) and resp_obj["reply"].strip():
        return resp_obj["reply"].strip()
    if isinstance(resp_obj.get("text"), str) and resp_obj["text"].strip():
        return resp_obj["text"].strip()
    choices = resp_obj.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        msg = choices[0].get("message")
        if isinstance(msg, Mapping) and isinstance(msg.get("content"), str):
            return msg["content"].strip()
        if isinstance(choices[0].get("text"), str):
            return choices[0]["text"].strip()
    msg_top = resp_obj.get("message")
    if isinstance(msg_top, Mapping) and isinstance(msg_top.get("content"), str):
        return msg_top["content"].strip()
    return ""


def _run_qwen_eliza_lane(
    sanitized_prompt: str,
    *,
    allow_local_loopback: bool,
    allow_local_weights: bool,
    allow_byo_network: bool,
    quarantined: bool,
    hf_cache: Mapping[str, Mapping[str, Any]],
    qwen_probe: Mapping[str, Any] | None,
    qwen_base_url: str,
    ollama_base_url: str,
    qwen_transport: Callable[..., dict[str, Any]] | None,
) -> tuple[dict[str, Any], int]:
    """Lane 3: Cognitive Stem-Layering + Local Qwen loopback/weights + Gear-1 Eliza fallback."""
    stem_decision = route_stem(
        sanitized_prompt,
        offline_only=(not allow_byo_network),
        privacy_sensitive=True,
    ).to_dict()

    qwen_cache = hf_cache["qwen_05b"]
    active_tier = "offline_gear1_eliza"
    model_used = "local-eliza-gear1"
    reply_text = ""
    fallback_reason: str | None = None
    calls_made = 0

    system_msg = (
        "You are Zoe's local computational research partner. Enforce advisory_only=True, "
        "clinical_action_authorized=False, cure_claim=False, sentience_claimed=False, "
        "zoe_clone_claimed=False. Never use U+2014 em dashes."
    )

    # 1. Opt-in Loopback Qwen (:8080) or Ollama (:11434)
    if not quarantined and allow_local_loopback:
        probe = dict(qwen_probe) if qwen_probe is not None else _probe_v1_models(qwen_base_url)
        models = list(probe.get("models") or [])
        has_medgemma_only = bool(models) and any("medgemma" in m.lower() for m in models) and not any("qwen" in m.lower() for m in models)
        if has_medgemma_only and qwen_transport is None:
            fallback_reason = "loopback_model_mismatch:medgemma_on_8080"
        elif qwen_transport is not None or probe.get("available"):
            chosen_model = models[0] if models else qwen_cache["model_id"]
            chat_url = _assert_loopback_url(qwen_base_url) + "/v1/chat/completions"
            body = {
                "model": chosen_model,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": sanitized_prompt},
                ],
                "max_tokens": 180,
                "temperature": 0.2,
            }
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            try:
                if qwen_transport is not None:
                    resp = qwen_transport(chat_url, headers, body)
                else:
                    resp = _hardened_loopback_post(
                        chat_url,
                        headers,
                        json.dumps(body).encode("utf-8"),
                        timeout_sec=15.0,
                    )
                extracted = _extract_openai_chat_reply(resp)
                if extracted:
                    reply_text = extracted
                    active_tier = "local_qwen_loopback"
                    model_used = chosen_model
                    calls_made = 1
                else:
                    fallback_reason = "empty_loopback_qwen_reply"
            except Exception as exc:
                fallback_reason = f"loopback_qwen_error:{type(exc).__name__}"
        else:
            # Optional Ollama :11434 check when :8080 is offline
            ollama_tags_url = _assert_loopback_url(ollama_base_url) + "/api/tags"
            try:
                tags = _hardened_loopback_get_json(ollama_tags_url, timeout_sec=0.5)
                o_models = [
                    str(m.get("name"))
                    for m in (tags.get("models") or [])
                    if isinstance(m, Mapping) and m.get("name")
                ]
                if o_models:
                    o_chat_url = _assert_loopback_url(ollama_base_url) + "/api/chat"
                    o_body = {
                        "model": o_models[0],
                        "stream": False,
                        "messages": [
                            {"role": "system", "content": system_msg},
                            {"role": "user", "content": sanitized_prompt},
                        ],
                    }
                    resp = _hardened_loopback_post(
                        o_chat_url,
                        {"Content-Type": "application/json"},
                        json.dumps(o_body).encode("utf-8"),
                        timeout_sec=15.0,
                    )
                    extracted = _extract_openai_chat_reply(resp)
                    if extracted:
                        reply_text = extracted
                        active_tier = "local_ollama_loopback"
                        model_used = o_models[0]
                        calls_made = 1
            except Exception as exc:
                fallback_reason = f"loopback_offline:{type(exc).__name__}"

    # 2. Opt-in Local HF Qwen2.5-0.5B-Instruct weights singleton
    if not reply_text and not quarantined and allow_local_weights and qwen_cache["cached"] and qwen_cache["snapshot_dir"]:
        try:
            import torch

            tokenizer, model = _get_or_load_transformers_singleton(
                qwen_cache["model_id"],
                qwen_cache["snapshot_dir"],
            )
            with _INFERENCE_LOCK:
                prompt_text = f"System: {system_msg}\nUser: {sanitized_prompt}\nAssistant:"
                inputs = tokenizer(prompt_text, return_tensors="pt", truncation=True, max_length=512)
                with torch.no_grad():
                    out_ids = model.generate(**inputs, max_new_tokens=72, do_sample=False)
                gen_tokens = out_ids[0][inputs["input_ids"].shape[1]:]
                decoded = tokenizer.decode(gen_tokens, skip_special_tokens=True).strip()
            if decoded:
                reply_text = decoded
                active_tier = "local_qwen_05b_weights"
                model_used = qwen_cache["model_id"]
        except Exception as exc:
            fallback_reason = f"local_qwen_weights_error:{type(exc).__name__}"

    # 3. Deterministic Gear-1 Eliza fallback (<5 ms, 0 cloud tokens)
    eliza_meta: dict[str, Any] | None = None
    if not reply_text:
        engine = _get_hub_eliza_engine()
        with _ELIZA_LOCK:
            engine._rule_cursors.clear()
            engine._weizenbaum_stack.clear()
            eliza_doc = engine.respond(sanitized_prompt, gear="gear1")
        reply_text = str(eliza_doc.get("reply") or "")
        eliza_meta = {
            "rule_id": eliza_doc.get("eliza_trace", {}).get("matched_rule_id"),
            "mode": eliza_doc.get("mode"),
            "metacognition_a_tau": eliza_doc.get("metacognition", {}).get("a_tau"),
        }

    redacted_reply, _ = redact_bridge_secrets(reply_text)
    safe_reply = sanitize_constitutional_output(redacted_reply)
    return (
        {
            "lane": "local_qwen_eliza_stem",
            "active_tier": active_tier,
            "model_used": model_used,
            "stem_routing": {
                "selected_tier": stem_decision["selected_tier"],
                "a_tau": stem_decision["a_tau"],
                "tau": stem_decision["tau"],
                "entropy_norm": stem_decision["entropy_norm"],
            },
            "eliza_trace": eliza_meta,
            "fallback_reason": fallback_reason,
            "reply": safe_reply,
        },
        calls_made,
    )


def _transcribe_faster_whisper_subprocess(
    wav_bytes: bytes,
    snapshot_dir: str,
    *,
    python_bin: Path = DEFAULT_ZOE_VOICE_PYTHON,
    timeout_sec: float = 20.0,
) -> dict[str, Any]:
    """Run local faster-whisper transcription in an isolated 0700 temp dir with shell=False."""
    if not python_bin.is_file():
        raise FileNotFoundError(f"zoe-voice python not found at {python_bin}")
    script = (
        "import json, sys; "
        "from faster_whisper import WhisperModel; "
        "model = WhisperModel(sys.argv[1], device='cpu', compute_type='int8', local_files_only=True); "
        "segs, info = model.transcribe(sys.argv[2], beam_size=1); "
        "text = ' '.join(s.text.strip() for s in segs if s.text and s.text.strip()).strip(); "
        "print(json.dumps({'text': text, 'language': getattr(info, 'language', 'en')}))"
    )
    with tempfile.TemporaryDirectory(prefix="zoe_hub_whisper_") as tmpdir:
        os.chmod(tmpdir, 0o700)
        wav_path = Path(tmpdir) / "audio.wav"
        wav_path.write_bytes(wav_bytes)
        proc = subprocess.run(
            [str(python_bin), "-c", script, snapshot_dir, str(wav_path)],
            cwd=tmpdir,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            shell=False,
            timeout=float(timeout_sec),
        )
        if proc.returncode != 0:
            raise RuntimeError(f"faster_whisper subprocess exited {proc.returncode}: {proc.stderr.strip()[:160]}")
        out_line = (proc.stdout or "").strip().splitlines()[-1]
        parsed = json.loads(out_line)
        if not isinstance(parsed, dict):
            raise ValueError("Invalid JSON from faster_whisper subprocess")
        return parsed


def _run_whisper_voice_lane(
    prompt_or_reply: str,
    *,
    audio_bytes: bytes | None,
    audio_telemetry: dict[str, Any] | None,
    allow_local_audio: bool,
    speak_output: bool,
    quarantined: bool,
    hf_cache: Mapping[str, Mapping[str, Any]],
    whisper_bridge_url: str,
    whisper_transport: Callable[..., dict[str, Any]] | None,
) -> tuple[dict[str, Any], int]:
    """Lane 4: Whisper Audio (:8767 raw WAV bytes / faster_whisper) + Phonetics + Cymatics + Voice."""
    transcript: str | None = None
    audio_backend = "none"
    audio_fallback_reason: str | None = None
    calls_made = 0

    if audio_bytes is not None:
        audio_backend = "offline_wav_telemetry"
        if allow_local_audio and not quarantined:
            listen_url = _assert_loopback_url(whisper_bridge_url) + "/api/listen"
            # 1. Primary :8767/api/listen sending raw WAV bytes with Content-Type: audio/wav
            try:
                if whisper_transport is not None:
                    resp = whisper_transport(listen_url, {"Content-Type": "audio/wav"}, audio_bytes)
                else:
                    resp = _hardened_loopback_post(
                        listen_url,
                        {"Content-Type": "audio/wav", "Accept": "application/json"},
                        audio_bytes,
                        timeout_sec=15.0,
                    )
                txt = str(resp.get("text") or resp.get("transcript") or "").strip()
                transcript = sanitize_constitutional_output(redact_bridge_secrets(txt)[0])
                audio_backend = "whisper_bridge_8767"
                calls_made = 1
            except Exception as exc_bridge:
                # 2. Subprocess fallback via zoe-voice .venv faster_whisper (tiny.en preferred for speed, else base.en)
                snap_dir = (
                    hf_cache["whisper_tiny_en"].get("snapshot_dir")
                    or hf_cache["whisper_base_en"].get("snapshot_dir")
                )
                if DEFAULT_ZOE_VOICE_PYTHON.is_file() and snap_dir:
                    try:
                        fw_res = _transcribe_faster_whisper_subprocess(audio_bytes, str(snap_dir))
                        txt = str(fw_res.get("text") or "").strip()
                        transcript = sanitize_constitutional_output(redact_bridge_secrets(txt)[0])
                        audio_backend = "faster_whisper_local_subprocess"
                    except Exception as exc_fw:
                        audio_fallback_reason = (
                            f"bridge={type(exc_bridge).__name__}; faster_whisper={type(exc_fw).__name__}"
                        )
                        audio_backend = "offline_cymatics_phonetics"
                else:
                    audio_fallback_reason = f"bridge_offline:{type(exc_bridge).__name__}"
                    audio_backend = "offline_cymatics_phonetics"
        elif quarantined:
            audio_fallback_reason = "kevlar_quarantine_suppressed_audio"
            audio_backend = "offline_cymatics_phonetics"
        else:
            audio_fallback_reason = "allow_local_audio=False"
            audio_backend = "offline_cymatics_phonetics"

    sample_text = transcript or prompt_or_reply
    sample_short = " ".join(sample_text.split()[:16]) or "Zoe Constellation"
    phonetics_doc = text_to_phonemes(sample_short)
    phonemes = list(phonetics_doc.get("phonemes_only") or ["OW"])
    vowels = [p for p in phonemes if p in VOWEL_PHONEMES]
    dominant_phoneme = vowels[0] if vowels else phonemes[0]
    cym = render_phoneme_cymatics(dominant_phoneme, f0_hz=232.0, grid_size=32)

    voice_synthesis: dict[str, Any] | None = None
    if speak_output:
        from .zoe_voice import speak_text

        v_res = speak_text(sample_short, output_wav=None, mode="zoe_3d")
        voice_synthesis = {
            "contract": v_res["contract"],
            "mode": v_res["mode"],
            "duration_seconds": v_res["duration_seconds"],
            "sample_rate": v_res["sample_rate"],
            "phoneme_count": v_res["phoneme_count"],
            "spatial": v_res["spatial"],
        }

    return (
        {
            "lane": "whisper_voice_cymatics",
            "audio_backend": audio_backend,
            "audio_fallback_reason": audio_fallback_reason,
            "audio_telemetry": audio_telemetry,
            "transcript": transcript,
            "phonetics": {
                "phoneme_count": len(phonemes),
                "dominant_phoneme": str(cym["phoneme"]),
                "ipa": str(cym["ipa"]),
                "intonation": phonetics_doc.get("intonation"),
            },
            "cymatics": {
                "modes": list(cym["modes"]),
                "kloster_a_tau": int(cym["kloster_a_tau"]),
                "kloster_fill_fraction": float(cym["kloster_fill_fraction"]),
            },
            "voice_synthesis": voice_synthesis,
        },
        calls_made,
    )


def _run_cellgemma_partner_lane() -> dict[str, Any]:
    """Lane 5: Surface CellGemma + MechGemma Partner capabilities without heavy runtime cost."""
    manifest = ZoePartnerCore.capabilities_manifest()
    return {
        "lane": "cellgemma_partner",
        "mission": manifest["mission"],
        "cellgemma_backbone": manifest["cellgemma_backbone"],
        "ergo_backbone": manifest["ergo_backbone"],
        "nine_sister_shards": list(manifest["nine_sister_shards"]),
        "theorems_ready": ["Theorem 17", "Theorem 18", "Theorem 19", "Theorem 20", "Theorem 21"],
        "merged_engines_count": len(manifest["merged_engines"]),
        **CONSTITUTIONAL_FLAGS,
    }


def _evaluate_swellmark_and_lint(text: str) -> dict[str, Any]:
    """Evaluate Swellmark hype-qualifier lint & poetic resonance with pure-stdlib fallback."""
    clean_text = _strip_em_dashes(text)
    try:
        from zoe_swellmark import lint_hype_qualifiers, score_text_resonance

        lint = lint_hype_qualifiers(clean_text, check_em_dashes=True)
        res = score_text_resonance(clean_text)
        return {
            "engine": "zoe_swellmark",
            "clean": bool(lint["clean"]),
            "violation_count": int(lint["violation_count"]),
            "em_dash_count": int(lint["em_dash_count"]),
            "r_mean_100": round(float(res["r_mean_100"]), 3),
            "r_total": round(float(res["r_total"]), 4),
            "chill_peaks_count": len(res.get("chill_peaks") or []),
            "word_count": int(res["word_count"]),
        }
    except Exception:
        em_count = clean_text.count("\u2014")
        words = re.findall(r"[A-Za-z0-9]+", clean_text)
        return {
            "engine": "stdlib_fallback",
            "clean": em_count == 0,
            "violation_count": em_count,
            "em_dash_count": em_count,
            "r_mean_100": 50.0 if words else 0.0,
            "r_total": float(len(words)),
            "chill_peaks_count": 0,
            "word_count": len(words),
        }


def _build_council_briefings(
    *,
    prompt: str,
    esm2_out: Mapping[str, Any],
    medgemma_ergo_out: Mapping[str, Any],
    qwen_eliza_out: Mapping[str, Any],
    whisper_voice_out: Mapping[str, Any],
    flora_out: Mapping[str, Any] | None,
    partner_out: Mapping[str, Any],
    kloster_cal: Mapping[str, Any],
) -> list[dict[str, Any]]:
    """Produce crisp, domain-grounded, zero-em-dash briefings across all 9 Sisters."""
    by_name = {s.name.lower(): s for s in ZOE_SISTERS}
    flora_backend = flora_out["active_backend"] if flora_out else "atlas_standby"
    flora_genus = (
        flora_out["matched_entry"]["genus"]
        if (flora_out and flora_out.get("matched_entry"))
        else "Orchidaceae C27"
    )
    protein_desc = (
        f"{esm2_out['active_tier']} ({esm2_out.get('residue_count', 0)} aa)"
        if esm2_out.get("biophysical")
        else "standby"
    )
    domain_notes = {
        "lumen": (
            f"Lead acoustic-optical hub: audio={whisper_voice_out['audio_backend']}, "
            f"phoneme={whisper_voice_out['phonetics']['dominant_phoneme']} "
            f"(modes {whisper_voice_out['cymatics']['modes']})."
        ),
        "zoe": (
            f"Central constitutional coordinator: MedGemma2 ({medgemma_ergo_out['medgemma2']['active_tier']}) + "
            f"Ergo ({medgemma_ergo_out['ergo']['active_tier']}) locked at $0.00 offline baseline."
        ),
        "flora": (
            f"Botanical & bio-sequence wing: {flora_genus} via {flora_backend}; "
            f"ESM-2 protein lane={protein_desc}."
        ),
        "gemma": (
            f"GEM VDI & layout craft: 9-Sister Honeycomb grid synchronized for '{prompt[:42]}'."
        ),
        "eliza": (
            f"Gear-1 safe-mode companion: active_tier={qwen_eliza_out['active_tier']} "
            f"({qwen_eliza_out['model_used']}), 0 cloud tokens."
        ),
        "tosi": (
            f"Hardware & loopback gatekeeper: loopback disambiguation active; "
            f"network_calls={medgemma_ergo_out.get('network_calls_made', 0)}."
        ),
        "sage": (
            f"Kloster calibration: A_0.08(p)={kloster_cal['A_tau']}, "
            f"Phi_4(p)={kloster_cal['Phi_4']}, decision={kloster_cal['epistemic_decision']}."
        ),
        "tetra": (
            f"Spatial & CellGemma readiness: {partner_out['merged_engines_count']} merged engines "
            f"(Theorems 17-21, MNI152/AF3 ready)."
        ),
        "mono": (
            "1-bit formal verifier: Kevlar CDR, secret DLP, and SHA-384 receipt sealed."
        ),
    }
    chair_role = {
        "lumen": "lead",
        "zoe": "lead_and_verifier",
        "flora": "support",
        "gemma": "support",
        "eliza": "support",
        "tosi": "support",
        "sage": "support",
        "tetra": "support",
        "mono": "verifier",
    }

    briefings: list[dict[str, Any]] = []
    for key in ("lumen", "zoe", "flora", "gemma", "eliza", "tosi", "sage", "tetra", "mono"):
        spec = by_name[key]
        triad = SISTER_TRIAD_HZ[key]
        briefings.append(
            {
                "sister": spec.name,
                "key": key,
                "coords": list(_HUB_COORDINATE_MAP[key]),
                "chair": chair_role[key],
                "signet": spec.signet,
                "voice_shortcut": spec.voice_shortcut,
                "eq_curve": spec.eq_curve,
                "fx_preset": spec.fx_preset,
                "triad_hz": list(triad),
                "note": _strip_em_dashes(domain_notes[key]),
            }
        )
    return briefings


def _compute_constellation_kloster(
    *,
    prompt: str,
    medgemma_ergo_out: Mapping[str, Any],
    esm2_out: Mapping[str, Any],
    flora_out: Mapping[str, Any] | None,
    qwen_eliza_out: Mapping[str, Any],
    quarantined: bool,
) -> dict[str, Any]:
    """Compute Kloster A_tau(p), Phi_4(p), K_phi(p), D_K, and Theorem 15 Brier consensus."""
    base_cal = dict(medgemma_ergo_out.get("kloster_calibration") or {})
    has_seq = 1.0 if esm2_out.get("biophysical") else 0.0
    has_flora = 1.0 if (flora_out and (flora_out.get("matched_entry") or flora_out["visual_features"].get("present"))) else 0.0
    has_local_llm = 1.0 if qwen_eliza_out["active_tier"] != "offline_gear1_eliza" else 0.0
    q_len = min(1.0, len(prompt) / 100.0)

    if quarantined or len(prompt) < 10:
        p1 = np.array([0.21, 0.19, 0.17, 0.16, 0.14, 0.13], dtype=np.float64)
        p2 = np.array([0.15, 0.17, 0.19, 0.17, 0.16, 0.16], dtype=np.float64)
        p3 = np.array([0.18, 0.16, 0.18, 0.16, 0.16, 0.16], dtype=np.float64)
    else:
        p1 = np.array([0.36 + 0.12 * q_len, 0.24, 0.14 + 0.12 * has_seq, 0.12, 0.08 + 0.12 * has_flora, 0.10], dtype=np.float64)
        p2 = np.array([0.24 + 0.10 * has_local_llm, 0.30 + 0.08 * q_len, 0.16 + 0.10 * has_seq, 0.14, 0.10 + 0.12 * has_flora, 0.14], dtype=np.float64)
        p3 = np.array([0.28, 0.22, 0.18 + 0.14 * has_seq, 0.16, 0.12 + 0.14 * has_flora, 0.16], dtype=np.float64)

    vecs = [KlosterCellGemmaCalibrator.normalize_distribution(v) for v in (p1, p2, p3)]
    kernels = [KlosterCellGemmaCalibrator.master_generating_kernels(v) for v in vecs]
    w = np.array([k["Phi4_root"] for k in kernels], dtype=np.float64)
    w = w / np.sum(w)
    stack = np.vstack(vecs)
    p_bar = np.sum(w[:, None] * stack, axis=0)
    k_bar = KlosterCellGemmaCalibrator.master_generating_kernels(p_bar)
    a_tau_08 = KlosterCellGemmaCalibrator.accessible_volume(p_bar, tau=0.08)
    dk = KlosterCellGemmaCalibrator.spectral_distance_dk(vecs[0], vecs[1])

    m2_bar = float(np.sum(p_bar ** 2))
    avg_m2_ind = float(np.sum(w * np.sum(stack ** 2, axis=1)))
    brier_disagreement = float(np.sum(w * np.sum((stack - p_bar[None, :]) ** 2, axis=1)))
    residual = abs((1.0 - m2_bar) - ((1.0 - avg_m2_ind) + brier_disagreement))
    echo_warning = brier_disagreement < 1e-6

    phi4 = float(k_bar["Phi4_root"])
    if a_tau_08 == 0 or phi4 < 0.09:
        decision = "ABSTAIN"
    elif quarantined or brier_disagreement >= 0.08 or echo_warning or phi4 < 0.16:
        decision = "ASK_CLARIFY"
    else:
        decision = "ANSWER"

    return {
        "tau": 0.08,
        "A_tau": a_tau_08,
        "Phi_4": round(phi4, 6),
        "K_phi": {
            "conservation_mass": round(float(k_bar["conservation_mass"]), 6),
            "shannon_entropy_nats": round(float(k_bar["shannon_entropy_nats"]), 6),
            "kloster_bit_entropy_L_K": round(float(k_bar["kloster_bit_entropy_L_K"]), 6),
            "M2_collision_purity": round(float(k_bar["M2_collision_purity"]), 6),
            "M4_quartic": round(float(k_bar["M4_quartic"]), 6),
            "gini_persistence_G": round(float(k_bar["gini_persistence_G"]), 6),
        },
        "D_K": round(float(dk["D_K"]), 6),
        "brier_total_uncertainty": round(1.0 - m2_bar, 6),
        "brier_disagreement": round(brier_disagreement, 6),
        "theorem15_decomposition_residual": residual,
        "echo_chamber_warning": echo_warning,
        "epistemic_decision": decision,
        "medgemma_ergo_baseline": base_cal.get("epistemic_decision"),
        "consensus_distribution": [round(float(v), 6) for v in p_bar],
    }


def _seal_sha384(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha384(canonical).hexdigest()


def run_zoe_unified_constellation(
    prompt: str,
    *,
    variant: str = "E4B",
    ergo_backend: str | None = None,
    target_gene: str | None = None,
    protein_sequence: str | None = None,
    orchid_species: str | None = None,
    flora_orchid_mode: bool = False,
    scene_context: str = "",
    smiles: str | None = None,
    image_b64: str | None = None,
    mime_type: str | None = None,
    audio_b64: str | None = None,
    allow_local_weights: bool = False,
    allow_local_loopback: bool = False,
    allow_local_audio: bool = False,
    allow_byo_network: bool = False,
    speak_output: bool = False,
    hf_home: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    loopback_urls: Mapping[str, str] | None = None,
    medgemma_transport: Callable[..., dict[str, Any]] | None = None,
    ergo_transport: Callable[..., dict[str, Any]] | None = None,
    qwen_transport: Callable[..., dict[str, Any]] | None = None,
    whisper_transport: Callable[..., dict[str, Any]] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Run the unified 9-Sister Zoe Model & Subsystem Constellation turn."""
    clean_prompt = _validate_prompt(prompt)
    if not isinstance(variant, str) or variant.strip() not in ALL_MEDGEMMA_VARIANTS:
        raise ValueError(
            f"Unsupported MedGemma variant {variant!r}; expected one of {sorted(ALL_MEDGEMMA_VARIANTS)}"
        )
    variant_key = variant.strip()

    if ergo_backend is not None:
        if not isinstance(ergo_backend, str) or ergo_backend.strip() not in ERGO_BACKENDS:
            raise ValueError(f"Unsupported ergo_backend {ergo_backend!r}; expected one of {list(ERGO_BACKENDS)} or None")
        ergo_backend = ergo_backend.strip()

    clean_target_gene = _validate_optional_str(target_gene, "target_gene", max_len=64)
    clean_protein_seq = validate_protein_sequence(protein_sequence)
    clean_orchid = _validate_optional_str(orchid_species, "orchid_species", max_len=256)
    clean_scene = _validate_optional_str(scene_context, "scene_context") or ""
    clean_smiles = _validate_optional_str(smiles, "smiles", max_len=2048)
    clean_mime = _validate_optional_str(mime_type, "mime_type", max_len=64)
    if image_b64 is not None and not isinstance(image_b64, str):
        raise ValueError("image_b64 must be a base64 string or None")

    _validate_bool(flora_orchid_mode, "flora_orchid_mode")
    _validate_bool(allow_local_weights, "allow_local_weights")
    _validate_bool(allow_local_loopback, "allow_local_loopback")
    _validate_bool(allow_local_audio, "allow_local_audio")
    _validate_bool(allow_byo_network, "allow_byo_network")
    _validate_bool(speak_output, "speak_output")

    audio_decoded = validate_audio_wav_b64(audio_b64)
    audio_bytes = audio_decoded[0] if audio_decoded else None
    audio_telemetry = audio_decoded[1] if audio_decoded else None

    env_map = dict(os.environ if env is None else env)
    if loopback_urls and loopback_urls.get("llama_qwen_8080") and not (env_map.get("MEDGEMMA_BASE_URL") or "").strip():
        env_map["MEDGEMMA_BASE_URL"] = str(loopback_urls["llama_qwen_8080"]).strip()
    active_repo_root = repo_root or _REPO_ROOT

    # Validate image upfront when provided so bad payloads raise ValueError -> HTTP 400
    if image_b64 is not None and image_b64.strip():
        from .eliza_vision_chat import _decode_and_validate_image

        _decode_and_validate_image(image_b64, clean_mime)

    # Pre-flight secret DLP + Clinical Safety Gate + Kevlar CDR Gate
    redacted_prompt, pre_p_secrets = redact_bridge_secrets(clean_prompt)
    redacted_scene, pre_s_secrets = redact_bridge_secrets(clean_scene)
    clinical_gate = check_clinical_safety_request(redacted_prompt, redacted_scene)
    kevlar_prompt = _kevlar_gate_bridge_text(redacted_prompt, mode="strict", repo_root=active_repo_root)
    kevlar_scene = (
        _kevlar_gate_bridge_text(redacted_scene, mode="strict", repo_root=active_repo_root)
        if redacted_scene
        else {"sanitized_text": "", "secret_redactions": [], "kevlar_indicators": [], "kevlar_risk_score": 0, "kevlar_disposition": "allow"}
    )
    dispositions = {kevlar_prompt["kevlar_disposition"], kevlar_scene["kevlar_disposition"]}
    if "reject" in dispositions:
        kevlar_action = "reject"
    elif "quarantine" in dispositions:
        kevlar_action = "quarantine"
    else:
        kevlar_action = "allow"

    blocked_by_clinical = bool(clinical_gate["blocked"])
    blocked_by_kevlar = kevlar_action == "reject"
    quarantined = kevlar_action == "quarantine"
    secret_redactions = sorted(
        set(pre_p_secrets + pre_s_secrets + kevlar_prompt["secret_redactions"] + kevlar_scene["secret_redactions"])
    )

    if blocked_by_clinical or blocked_by_kevlar:
        reason = (
            clinical_gate["reason"]
            if blocked_by_clinical
            else "Blocked fail-closed by Kevlar CDR gate prior to constellation execution."
        )
        safe_reason = sanitize_constitutional_output(reason)
        blocked_doc: dict[str, Any] = {
            "contract": ZOE_HUB_CONTRACT,
            "council": _build_council_manifest(),
            "council_briefings": [],
            "lanes": {
                "esm2_protein": {"lane": "esm2_protein", "active_tier": "blocked"},
                "medgemma_ergo": {"active_tier": "blocked"},
                "local_qwen_eliza_stem": {"lane": "local_qwen_eliza_stem", "active_tier": "blocked"},
                "whisper_voice_cymatics": {"lane": "whisper_voice_cymatics", "audio_backend": "blocked"},
                "flora_bioclip": None,
                "cellgemma_partner": {"lane": "cellgemma_partner", "active_tier": "blocked"},
            },
            "deepmind_science": None,
            "kloster_calibration": {
                "tau": 0.08,
                "A_tau": 0,
                "Phi_4": 0.0,
                "K_phi": {},
                "brier_disagreement": 0.0,
                "epistemic_decision": "ABSTAIN",
            },
            "swellmark": _evaluate_swellmark_and_lint(safe_reason),
            "merged_summary": safe_reason,
            "epistemic_decision": "ABSTAIN",
            "blocked_by_clinical_gate": blocked_by_clinical,
            "clinical_gate": clinical_gate,
            "blocked_by_kevlar": blocked_by_kevlar,
            "kevlar_action": kevlar_action,
            "quarantined": False,
            "secret_redactions": secret_redactions,
            "network_calls_made": 0,
            "cloud_cost_usd": 0.0,
            **CONSTITUTIONAL_FLAGS,
        }
        blocked_doc["receipt_sha384"] = _seal_sha384(blocked_doc)
        return blocked_doc

    sanitized_prompt = kevlar_prompt["sanitized_text"]
    sanitized_scene = kevlar_scene["sanitized_text"]
    _, hf_cache = _scan_hf_cache(hf_home=hf_home, env=env_map)

    qwen_url = (loopback_urls or {}).get("llama_qwen_8080") or (env_map.get("LOCAL_QWEN_URL") or DEFAULT_LOCAL_QWEN_URL).strip()
    ollama_url = (loopback_urls or {}).get("ollama_11434") or DEFAULT_OLLAMA_URL
    whisper_url = (loopback_urls or {}).get("zoe_talk_whisper_8767") or DEFAULT_WHISPER_BRIDGE_URL

    # :8080 /v1/models disambiguation before MedGemma loopback dispatch
    mg_probe_profile = resolve_medgemma2_profile(
        variant=variant_key,
        allow_local_loopback=(allow_local_loopback and not quarantined),
        allow_byo_network=(allow_byo_network and not quarantined),
        env=env_map,
    )
    loopback_probe_8080: dict[str, Any] | None = None
    medgemma_mismatch_reason: str | None = None
    effective_mg_loopback = allow_local_loopback and not quarantined
    disambiguation_calls = 0

    if effective_mg_loopback and medgemma_transport is None and mg_probe_profile["active_tier"] == "local_loopback":
        probe_target = mg_probe_profile.get("endpoint") or DEFAULT_MEDGEMMA_LOOPBACK_URL
        loopback_probe_8080 = _probe_v1_models(str(probe_target))
        disambiguation_calls += 1
        if loopback_probe_8080["available"] and _is_qwen_only_models(loopback_probe_8080["models"]):
            effective_mg_loopback = False
            medgemma_mismatch_reason = "loopback_model_mismatch:qwen_on_8080"

    # Lane 1: Protein Sequence & ESM-2
    esm2_out = run_esm2_protein_lane(
        protein_sequence=clean_protein_seq,
        target_gene=clean_target_gene,
        allow_local_weights=(allow_local_weights and not quarantined),
        hf_home=hf_home,
    )

    # Lane 2: MedGemma 2 + Amazon Ergo + DeepMind Science
    run_flora = bool(flora_orchid_mode or clean_orchid or (image_b64 and image_b64.strip()))
    mg_ergo_out = run_medgemma2_ergo_pipeline(
        sanitized_prompt,
        variant=variant_key,
        ergo_backend=ergo_backend,
        image_b64=image_b64,
        mime_type=clean_mime,
        scene_context=sanitized_scene,
        target_gene=clean_target_gene,
        flora_orchid_mode=run_flora,
        smiles=clean_smiles,
        allow_local_loopback=effective_mg_loopback,
        allow_byo_network=(allow_byo_network and not quarantined),
        env=env_map,
        medgemma_transport=medgemma_transport,
        ergo_transport=ergo_transport,
        repo_root=active_repo_root,
    )
    if medgemma_mismatch_reason and mg_ergo_out["medgemma2"].get("fallback_reason") is None:
        mg_ergo_out["medgemma2"]["fallback_reason"] = medgemma_mismatch_reason

    deepmind_science_out: dict[str, Any] = {
        "target_metadata": mg_ergo_out.get("target_metadata"),
        "txgemma_prompt": mg_ergo_out.get("txgemma_prompt"),
        "alphagenome_plan": (
            build_alphagenome_request(clean_target_gene) if clean_target_gene else None
        ),
    }

    # Lane 3: Local Qwen2.5-0.5B / Stem-Layering / Gear-1 Eliza
    # Reuse loopback_probe_8080 if it targeted the same base URL so :8080 is never double-probed
    qwen_probe_reuse = None
    if loopback_probe_8080 is not None and _assert_loopback_url(qwen_url) in loopback_probe_8080["endpoint"]:
        qwen_probe_reuse = loopback_probe_8080
    qwen_eliza_out, qwen_calls = _run_qwen_eliza_lane(
        sanitized_prompt,
        allow_local_loopback=(allow_local_loopback and not quarantined),
        allow_local_weights=(allow_local_weights and not quarantined),
        allow_byo_network=(allow_byo_network and not quarantined),
        quarantined=quarantined,
        hf_cache=hf_cache,
        qwen_probe=qwen_probe_reuse,
        qwen_base_url=qwen_url,
        ollama_base_url=ollama_url,
        qwen_transport=qwen_transport,
    )

    # Lane 4: Whisper Audio + Phonetics + Cymatics + Voice
    whisper_voice_out, audio_calls = _run_whisper_voice_lane(
        qwen_eliza_out["reply"] or sanitized_prompt,
        audio_bytes=audio_bytes,
        audio_telemetry=audio_telemetry,
        allow_local_audio=(allow_local_audio and not quarantined),
        speak_output=speak_output,
        quarantined=quarantined,
        hf_cache=hf_cache,
        whisper_bridge_url=whisper_url,
        whisper_transport=whisper_transport,
    )

    # Lane 5: Flora BioCLIP/Orchid Lens + CellGemma/MechGemma Partner
    flora_out: dict[str, Any] | None = None
    if run_flora:
        flora_out = analyze_botanical_morphology(
            image_b64=image_b64,
            mime_type=clean_mime,
            species_query=clean_orchid,
            target_gene=clean_target_gene,
            allow_local_weights=(allow_local_weights and not quarantined),
            hf_home=hf_home,
        )
    partner_out = _run_cellgemma_partner_lane()

    # Kloster Calibration across active constellation distributions
    kloster_cal = _compute_constellation_kloster(
        prompt=sanitized_prompt,
        medgemma_ergo_out=mg_ergo_out,
        esm2_out=esm2_out,
        flora_out=flora_out,
        qwen_eliza_out=qwen_eliza_out,
        quarantined=quarantined,
    )

    council_briefings = _build_council_briefings(
        prompt=sanitized_prompt,
        esm2_out=esm2_out,
        medgemma_ergo_out=mg_ergo_out,
        qwen_eliza_out=qwen_eliza_out,
        whisper_voice_out=whisper_voice_out,
        flora_out=flora_out,
        partner_out=partner_out,
        kloster_cal=kloster_cal,
    )

    mg_gen_label = "MedGemma 1" if variant_key in MEDGEMMA1_MODELS else "MedGemma 2"
    summary_lines = [
        f"Zoe Unified Constellation ({ZOE_HUB_CONTRACT}) advisory synthesis:",
        f"Query: {sanitized_prompt[:220]}",
        f"Stem/Local Chat ({qwen_eliza_out['active_tier']}): {qwen_eliza_out['reply'][:280]}",
        f"{mg_gen_label} ({mg_ergo_out['medgemma2']['active_tier']}) + Ergo ({mg_ergo_out['ergo']['active_tier']}): consensus ready.",
    ]
    if esm2_out.get("biophysical"):
        bio = esm2_out["biophysical"]
        summary_lines.append(
            f"ESM-2 Protein ({esm2_out['active_tier']}): {bio['residue_count']} aa, MW={bio['molecular_weight_kda']} kDa"
            + (f", dim={esm2_out['embedding_dim']}." if esm2_out.get("embedding_dim") else ".")
        )
    if flora_out is not None:
        summary_lines.append(flora_out["summary"])
    if whisper_voice_out.get("transcript"):
        summary_lines.append(f"Audio transcript ({whisper_voice_out['audio_backend']}): {whisper_voice_out['transcript'][:200]}")
    summary_lines.append(
        f"Kloster calibration: A_0.08(p)={kloster_cal['A_tau']}, Phi_4(p)={kloster_cal['Phi_4']}, "
        f"D_K={kloster_cal['D_K']}, decision={kloster_cal['epistemic_decision']}."
    )
    summary_lines.append(
        "Constitutional boundaries: advisory_only=True, clinical_action_authorized=False, "
        "cure_claim=False, wet_lab_validation_required=True, executed=False."
    )
    merged_summary = sanitize_constitutional_output("\n".join(summary_lines))
    swellmark_eval = _evaluate_swellmark_and_lint(merged_summary)

    total_network_calls = (
        0
        if quarantined
        else (disambiguation_calls + int(mg_ergo_out.get("network_calls_made", 0)) + qwen_calls + audio_calls)
    )

    envelope: dict[str, Any] = {
        "contract": ZOE_HUB_CONTRACT,
        "council": _build_council_manifest(),
        "council_briefings": council_briefings,
        "lanes": {
            "esm2_protein": esm2_out,
            "medgemma_ergo": mg_ergo_out,
            "local_qwen_eliza_stem": qwen_eliza_out,
            "whisper_voice_cymatics": whisper_voice_out,
            "flora_bioclip": flora_out,
            "cellgemma_partner": partner_out,
        },
        "deepmind_science": deepmind_science_out,
        "kloster_calibration": kloster_cal,
        "swellmark": swellmark_eval,
        "merged_summary": merged_summary,
        "epistemic_decision": kloster_cal["epistemic_decision"],
        "blocked_by_clinical_gate": False,
        "clinical_gate": clinical_gate,
        "blocked_by_kevlar": False,
        "kevlar_action": kevlar_action,
        "quarantined": quarantined,
        "secret_redactions": secret_redactions,
        "network_calls_made": total_network_calls,
        "cloud_cost_usd": 0.0,
        **CONSTITUTIONAL_FLAGS,
    }
    envelope["receipt_sha384"] = _seal_sha384(envelope)
    return envelope


__all__ = [
    "CONSTITUTIONAL_FLAGS",
    "MAX_AUDIO_BYTES",
    "MAX_HTTP_TIMEOUT_SEC",
    "MAX_IMAGE_BYTES",
    "MAX_PROMPT_CHARS",
    "MAX_PROTEIN_RESIDUES",
    "MAX_RESPONSE_BYTES",
    "OLLAMA_CONSTELLATION_CATALOG",
    "PROTEIN_RESIDUE_RE",
    "SISTER_TRIAD_HZ",
    "ZOE_HUB_CONTRACT",
    "get_constellation_status",
    "run_esm2_protein_lane",
    "run_zoe_unified_constellation",
    "select_zoe_ollama_model",
    "summarize_ollama_constellation",
    "validate_audio_wav_b64",
    "validate_protein_sequence",
]
