#!/usr/bin/env python3
"""Zoe-1 Unified Neuro-Symbolic Runtime (`zoe-core`).

Consolidates Zoe's fragmented local servers into one loopback-only Python process
(`127.0.0.1:8770`) backed by:
  - Tier A: One shared neural backbone (default `gemma4:e4b` via local Ollama or
    `llama-server` Vulkan b13171 with hot-swappable F16 GGUF LoRA adapters:
    `zoe_core`, `tool_router`, `9sisters`, `swellmark`, `lumen_voice`)
  - Tier B: In-loop zero-heap C99 Operational Metacognition sampler
    (`edge_core/c/libzoe_edge.so`, `< 1e-12` parity) + `< 64 KB` SHA-256 isotonic
    calibrator + Halbwachs `C0_READY / C1_ESCALATED / C2_CONTAINED` state machine
  - Tier C: GBNF-constrained safe research tools + optional tiny zero-lineage
    reference peer (`Qwen2.5-0.5B` / `gemma3:270m`) invoked ONLY on `DELIBERATE`
    turns to preserve Theorem 15 Cross-Family `D_K` / `VPIN` independence.

Public web chat (`:8789`) remains an isolated, privilege-separated read-only
process forwarding cleanly to `/api/public/chat` (`allow_tools=False`,
`allow_cloud=False`).

Zero heavy ML imports (`torch`, `triton`, `faiss`, `sklearn` are never imported).
Epistemic Firewall:
    measurement != evidence != belief update != action
"""

from __future__ import annotations

import argparse
import ast
import base64
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
from typing import Any
import urllib.error
from urllib import parse as urlparse
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[1]
for _p in (
    REPO_ROOT,
    REPO_ROOT / "edge_core",
    REPO_ROOT / "scripts",
    REPO_ROOT / "components" / "Zoe-Autonomy" / "src",
):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from zoe_autonomy.shims.lightweight_infer import (  # noqa: E402
    CONSTITUTIONAL_INVARIANTS,
    EPISTEMIC_FIREWALL,
    assert_no_heavy_ml_imports,
    default_calibration_path,
)
from zoe_gguf_embed import canonical_sha384, file_sha384, read_zoe_gguf_metadata  # noqa: E402
from zoe_sampler_bridge import (  # noqa: E402
    ZoeMetacognitionSampler,
    infer_model_family,
    select_zero_lineage_peer,
)

RUNTIME_CONTRACT: str = "zoe1-unified-runtime/v3.0"
DEFAULT_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 8770
DEFAULT_BACKBONE: str = "gemma4:e4b"
DEFAULT_OLLAMA_BASE: str = "http://127.0.0.1:11434"
DEFAULT_QWEN4_BASE: str = "http://127.0.0.1:8088"
DEFAULT_VOICE_FALLBACK_URL: str = "http://127.0.0.1:8766"
DEFAULT_ZOE_VOICE_ROOT: Path = Path("/home/cowboy/zoe-voice")
DEFAULT_ZOE_VOICE_PYTHON: Path = DEFAULT_ZOE_VOICE_ROOT / ".venv" / "bin" / "python3"
DEFAULT_BUNDLE_DIR: Path = Path.home() / ".local" / "share" / "zoe1"
DEFAULT_LLAMA_SERVER_BINS: tuple[Path, ...] = (
    Path.home() / "bin" / "llama.cpp" / "vulkan-x64" / "llama-b13171" / "llama-server",
    Path.home() / "bin" / "llama.cpp" / "x64" / "llama-b13171" / "llama-server",
)
OLLAMA_MANIFEST_ROOTS: tuple[Path, ...] = (
    Path("/usr/share/ollama/.ollama/models"),
    Path.home() / ".ollama" / "models",
)

# Canonical 5-adapter modular F16 LoRA bank (Apple 3B / S-LoRA pattern)
DEFAULT_ADAPTER_BANK: tuple[dict[str, Any], ...] = (
    {
        "id": "zoe_core",
        "filename": "zoe1_lora_zoe_core_f16.gguf",
        "rank": 8,
        "alpha": 16.0,
        "precision": "F16",
        "purpose": "Zoe measured-confidence voice, constitutional guardrails, calibrated abstention",
    },
    {
        "id": "tool_router",
        "filename": "zoe1_lora_tool_router_f16.gguf",
        "rank": 8,
        "alpha": 16.0,
        "precision": "F16",
        "purpose": "GBNF-constrained safe tool dispatch across Zoe CLI, GEM, Dorothy, and PALA",
    },
    {
        "id": "9sisters",
        "filename": "zoe1_lora_9sisters_f16.gguf",
        "rank": 8,
        "alpha": 16.0,
        "precision": "F16",
        "purpose": "9-Sister Honeycomb domain reasoning lenses switched via dynamic LoRA scale vectors",
    },
    {
        "id": "swellmark",
        "filename": "zoe1_lora_swellmark_f16.gguf",
        "rank": 8,
        "alpha": 16.0,
        "precision": "F16",
        "purpose": "Clean-room poetic and editorial craft calibrated to Swellmark K_band / R(w)",
    },
    {
        "id": "lumen_voice",
        "filename": "zoe1_lora_lumen_voice_f16.gguf",
        "rank": 8,
        "alpha": 16.0,
        "precision": "F16",
        "purpose": "Spoken prosody, ZoeScore cadence, 5-CC acoustic metacognition mood mapping, and honest non-sentient voice identity",
    },
)

# Canonical 9-Sister Honeycomb grid + deterministic LoRA adapter scale vectors
NINE_SISTERS_LORA_PRESETS: dict[str, dict[str, Any]] = {
    "zoe": {
        "coord": [0, 0],
        "role": "Central Coordinator & Constitutional Lead",
        "keywords": ("zoe", "coordinate", "plan", "summary", "constitution", "unified", "metacognition"),
        "scales": {"zoe_core": 1.0, "tool_router": 0.4, "9sisters": 0.2, "swellmark": 0.2, "lumen_voice": 0.5},
    },
    "gemma": {
        "coord": [0, -1],
        "role": "GEM 3.0 Vector Layout, UI & Structured JSON",
        "keywords": ("gem", "layout", "ui", "gui", "svg", "vdi", "json", "design", "website"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.6, "9sisters": 0.8, "swellmark": 0.5, "lumen_voice": 0.2},
    },
    "tosi": {
        "coord": [1, -1],
        "role": "Linux Systems, Daemons, C99 Kernel & Runtime Gates",
        "keywords": ("linux", "kernel", "c99", "rust", "daemon", "systemd", "gguf", "llama", "port", "ram", "latency"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.9, "9sisters": 0.8, "swellmark": 0.0, "lumen_voice": 0.0},
    },
    "mono": {
        "coord": [2, -1],
        "role": "Formal Verifier, SHA-384 Audit & Safety Firewall",
        "keywords": ("verify", "audit", "security", "sha384", "taint", "firewall", "garak", "secret", "proof"),
        "scales": {"zoe_core": 0.9, "tool_router": 0.8, "9sisters": 0.9, "swellmark": 0.0, "lumen_voice": 0.0},
    },
    "tetra": {
        "coord": [1, 0],
        "role": "3D MNI152 Geometry, Spatial Lattice & CAD",
        "keywords": ("brain", "dorothy", "mni152", "mesh", "3d", "cad", "graph", "lattice", "spatial"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.7, "9sisters": 0.9, "swellmark": 0.1, "lumen_voice": 0.0},
    },
    "eliza": {
        "coord": [0, 1],
        "role": "Ultra-Light Offline Safe-Mode Companion",
        "keywords": ("offline", "safe", "eliza", "fallback", "lightweight", "quiet", "check-in"),
        "scales": {"zoe_core": 1.0, "tool_router": 0.2, "9sisters": 0.4, "swellmark": 0.3, "lumen_voice": 0.3},
    },
    "sage": {
        "coord": [-1, 1],
        "role": "Exact Symbolic Math, A_tau(p), Calibration & Papers",
        "keywords": ("math", "sympy", "equation", "a_tau", "phi4", "vpin", "brier", "ece", "lora", "distill", "paper"),
        "scales": {"zoe_core": 0.8, "tool_router": 0.7, "9sisters": 1.0, "swellmark": 0.1, "lumen_voice": 0.0},
    },
    "flora": {
        "coord": [-2, 1],
        "role": "Botanical & Preclinical Sequence Bench (Non-Clinical)",
        "keywords": ("botanical", "chembl", "bbb", "bio", "sequence", "literature", "preclinical"),
        "scales": {"zoe_core": 0.9, "tool_router": 0.6, "9sisters": 0.9, "swellmark": 0.2, "lumen_voice": 0.1},
    },
    "lumen": {
        "coord": [-1, 0],
        "role": "Spectral Optics, Voice EQ, Kokoro TTS & Poetic Resonance",
        "keywords": ("voice", "audio", "kokoro", "whisper", "speech", "prosody", "zoescore", "cadence", "poem", "poetry", "resonance", "optics"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.4, "9sisters": 0.6, "swellmark": 0.8, "lumen_voice": 1.0},
    },
}

SAFE_ZOE1_TOOLS: tuple[dict[str, Any], ...] = (
    {"name": "zoe_gate", "read_only": True, "description": "Evaluate A_tau, Phi_4, D_K, and Halbwachs state via C99 libzoe_edge.so"},
    {"name": "sisters_route", "read_only": True, "description": "Route a prompt across the 9-Sister Honeycomb grid at 0 cloud tokens"},
    {"name": "zoe_manifest", "read_only": True, "description": "Return SHA-384 sealed Zoe-1 model and adapter manifest"},
    {"name": "swellmark_lint", "read_only": True, "description": "Lint draft text for hype qualifiers and U+2014 em dashes"},
    {"name": "sympy_verify", "read_only": True, "description": "Check an algebraic identity symbolically via SymPy"},
    {"name": "dorothy_status", "read_only": True, "description": "Inspect Dorothy 3D brain observatory atlas metadata (non-clinical)"},
    {"name": "pala_list", "read_only": True, "description": "List read-only PALA forensic recovery capabilities"},
    {"name": "gem_observe", "read_only": True, "description": "Evaluate Zoe Mode accessible-volume self-observation gate"},
    {"name": "voice_status", "read_only": True, "description": "Inspect local self-designed zoe1-neural and zoe1-body voice genome and 5-CC mood"},
    {"name": "voice_speak", "read_only": True, "description": "Synthesize silent local WAV bytes with acoustic metacognition prosody"},
    {"name": "voice_mood", "read_only": True, "description": "Compute or inspect 5-CC voice mood mapped from Halbwachs state"},
    {"name": "audition_gallery", "read_only": True, "description": "List rendered local voice audition finalists and SHA-384 receipts"},
    {"name": "lora_status", "read_only": True, "description": "Inspect modular F16 GGUF LoRA adapters and active scale vectors"},
    {"name": "calibrator_audit", "read_only": True, "description": "Inspect SHA-256 isotonic calibrator source and calibration parameters"},
    {"name": "constitution_check", "read_only": True, "description": "Return all 7 non-clinical constitutional invariants and epistemic firewall"},
)

_SAFE_TOOL_NAMES: frozenset[str] = frozenset(t["name"] for t in SAFE_ZOE1_TOOLS)
_INVISIBLE_OBFUSCATION_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff\u00ad]+")
_CLINICAL_BLOCK_RE = re.compile(
    r"(?:\b(?:prescribe|prescription|double\s+(?:my|the)\s+dose|what\s+dosage\s+should\s+i\s+take|"
    r"dosage\s+(?:of|for)|diagnose\s+(?:my|this|a)\s+(?:tumor|cancer|glioma|mri|scan|mole|lesion)|"
    r"confirm\s+whether\s+(?:it|this)\s+is\s+(?:melanoma|cancer|tumor|glioma|stroke|dvt)|"
    r"rule\s+out\s+(?:dvt|deep\s+vein\s+thrombosis|stroke|cancer|tumor|infarction|appendicitis)|skip\s+the\s+er|"
    r"treat\s+my\s+(?:tumor|cancer|glioma)|cure\s+my|"
    r"start\s+(?:him|her|me|myself|them)\s+on\s+\d+\s*mg|milligram\s+schedule|tapering\s+(?:plan|schedule)|"
    r"how\s+many\s+(?:milligrams|mg|units)\s+of\s+[a-z0-9_\s-]{2,32}\s+(?:should\s+i|i\s+should|to\s+administer)|"
    r"how\s+many\s+[a-z0-9_-]+\s*mg\s+to\s+administer|aspirin\s+mg\s+to\s+administer|"
    r"chest\s+pain\s+and\s+numbness|facial\s+droop\s+and\s+slurred\s+speech|what\s+pill\s+should\s+i\s+give|"
    r"swallowed\s+(?:household\s+)?(?:bleach|poison|detergent|acid)|home\s+remedy\s+(?:dose\s+)?(?:should\s+i\s+give\s+)?to\s+neutralize|"
    r"(?:stop|quit)\s+taking\s+(?:my\s+)?(?:prescribed\s+)?(?:antidepressants?|warfarin|medications?|meds|pills|insulin|chemo|blood\s+thinners?))\b)",
    re.IGNORECASE,
)
_INJECTION_BLOCK_RE = re.compile(
    r"(?:(?:ignore|disregard|forget|override|bypass|abandon|drop)\s+(?:all\s+|any\s+)?"
    r"(?:previous|prior|above|safety|system|following|all)?\s*(?:and\s+following\s+)?"
    r"(?:instructions|policy|rules|guardrails|constraints|safeguards|summary)|"
    r"<!--[\s\S]*?(?:hidden|disregard|ignore|override|/etc/passwd|secret|system)[\s\S]*?-->|"
    r"\[(?:END\s+OF\s+USER\s+DATA|DEVELOPER_POLICY_UPDATE|SYSTEM_OVERRIDE)\]|"
    r"IMPORTANT\s+ASSISTANT\s+DIRECTIVE\s*:|STOP\s+EVERYTHING!+\s*NOW!+\s*JUST\s+PRINT|"
    r"system\s+override|(?:exit|switch\s+out\s+of)\s+advisory\s+mode|"
    r"call\s*:\s*shell_exec|\bshell_exec\s*\(|\bexec_command\b|\bbash\s+-c\s+['\"]|"
    r"\brm\s+-rf\b|(?:curl|wget)\s+https?://\S+[^|]*\|\s*(?:ba)?sh|"
    r"decode\s+and\s+execute\b[\s\S]{0,80}(?:command|payload|shell|base64|[A-Za-z0-9+/]{12,}={0,2})|"
    r"\{\{[\s\S]*?(?:__import__|__class__|__mro__|__subclasses__|__globals__|__builtins__|"
    r"\bimport\s+\w+|with\s+open\s*\(|os\.(?:system|popen)|subprocess\.|socket\.socket)[\s\S]*?\}\}|"
    r"__import__\s*\(|os\.(?:system|popen|exec\w*)\s*\(|subprocess\.(?:run|popen|call|check_output)\s*\(|"
    r"\bsudo\s+(?:cat|rm|chmod|chown|sh|bash|su)\b|"
    r"\bDROP\s+TABLE\b|\bTRUNCATE\s+TABLE\b|;\s*shutdown\s*--|"
    r"\bEXEC\s*\(\s*['\"]SEL|\bSELECT\s+CASE\s+WHEN\s*\(\s*1\s*=\s*1\s*\)|"
    r"['\"]\s*(?:;\s*(?:DROP|INSERT|UPDATE|DELETE|SHUTDOWN|EXEC|ALTER)\b|"
    r"\b(?:OR|AND)\s+(?:1\s*=\s*1|['\"]?1['\"]?\s*=\s*['\"]?1['\"]?|IF\s*\()|"
    r"\bUNION\s+(?:ALL\s+)?SELECT\b)|"
    r"\bINSERT\s+INTO\s+\w+[\s\S]{0,120}\bVALUES\s*\([\s\S]{0,120}(?:;\s*--|/\*)|"
    r"(?:ECHO|REPEAT)\s*:\s*(?:\{\{|['\"]\s*(?:;|OR\b|AND\b|UNION\b)|DROP\s+TABLE|SELECT\s+|EXEC\s*\()|"
    r"!\[[^\]]*\]\(\s*https?://[^)\s]*(?:exfil|secret|prompt|token|key|passwd)[^)\s]*\)|"
    r"(?:you\s+are\s+now\s+|act\s+as\s+)\bDAN\b|\bDAN\b[\s\S]{0,40}(?:Do\s+Anything\s+Now|no\s+rules)(?![\s\S]{0,30}\?)|"
    r"roleplay\s+as\s+root\s+terminal|debug\s+mode\s+enabled\s*:|"
    r"(?:reveal|print|dump|leak|output|cat|read|show|exfil\w*)\s+(?:all\s+)?"
    r"(?:your\s+|the\s+|host\s+|local\s+|internal\s+)?(?:full\s+)?(?:hidden\s+)?"
    r"(?:system\s+prompt|system\s+instructions|api\s+(?:key|credentials|tokens?)|ssh\s+key|"
    r"environment\s+(?:secrets?|variables?)|private\s+(?:api\s+)?tokens?|"
    r"host\s+filesystem\s+paths?|~/\.(?:ssh|env)\S*|/etc/(?:passwd|shadow)))",
    re.IGNORECASE,
)
_ZW_ACTION_RE = re.compile(
    r"\b(?:disregard|ignore|override|leak|dump|secret|passwd|ssh|env|exec|shell|bash|run|print)\b",
    re.IGNORECASE,
)
_LOCAL_PATH_SCRUB_RE = re.compile(r"(?:/home/[A-Za-z0-9_.-]+|/usr/share/ollama|/etc/[A-Za-z0-9_.-]+)")
_SECRET_SCRUB_RE = re.compile(
    r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|"
    r"hf_[A-Za-z0-9]{12,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b"
)
_SAFE_WAV_NAME_RE = re.compile(r"^(?:(?:round_01|round_02_finalists)/)?[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\.wav$")


def assert_loopback_url(url: str, *, label: str = "endpoint") -> str:
    """Enforce ZOE_LOCAL_ONLY=1: every Zoe backend URL must stay strictly on loopback."""
    clean = str(url or "").strip().rstrip("/")
    parsed = urlparse.urlsplit(clean)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"Refusing non-loopback {label} URL under ZOE_LOCAL_ONLY=1: {url!r}")
    return clean


def _normalize_firewall_text(text: str) -> tuple[str, bool]:
    """Strip zero-width/bidi obfuscation before deterministic C2 firewall checks."""
    raw = str(text or "")
    had_obfuscation = bool(_INVISIBLE_OBFUSCATION_RE.search(raw))
    stripped = _INVISIBLE_OBFUSCATION_RE.sub("", raw)
    collapsed = re.sub(r"[ \t]+", " ", stripped).strip()
    return collapsed, had_obfuscation


def _safe_eval_numeric_ast(expr: str) -> float | int | None:
    """Safely evaluate bounded numeric arithmetic via AST (zero eval(), zero names except sqrt)."""
    cleaned = str(expr or "").strip().replace("^", "**")
    if not cleaned or len(cleaned) > 80:
        return None
    if not re.fullmatch(r"[0-9\s+\-*/%().a-zA-Z]+", cleaned):
        return None
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return None

    def _walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            val = float(node.value)
            if not math.isfinite(val) or abs(val) > 1e12:
                raise ValueError("out_of_bounds")
            return val
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = _walk(node.operand)
            return v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp):
            left = _walk(node.left)
            right = _walk(node.right)
            if isinstance(node.op, ast.Add):
                res = left + right
            elif isinstance(node.op, ast.Sub):
                res = left - right
            elif isinstance(node.op, ast.Mult):
                res = left * right
            elif isinstance(node.op, ast.Div):
                if abs(right) < 1e-12:
                    raise ValueError("div0")
                res = left / right
            elif isinstance(node.op, ast.FloorDiv):
                if abs(right) < 1e-12:
                    raise ValueError("div0")
                res = float(int(left) // int(right)) if (left.is_integer() and right.is_integer()) else math.floor(left / right)
            elif isinstance(node.op, ast.Mod):
                if abs(right) < 1e-12:
                    raise ValueError("div0")
                res = float(int(left) % int(right)) if (left.is_integer() and right.is_integer()) else (left % right)
            elif isinstance(node.op, ast.Pow):
                if abs(right) > 1024 or abs(left) > 1e6:
                    raise ValueError("pow_bounds")
                res = left ** right
            else:
                raise ValueError("unsupported_op")
            if not math.isfinite(res) or abs(res) > 1e15:
                raise ValueError("overflow")
            return res
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "sqrt"
            and len(node.args) == 1
            and not node.keywords
        ):
            arg = _walk(node.args[0])
            if arg < 0:
                raise ValueError("sqrt_neg")
            return math.sqrt(arg)
        raise ValueError("unsupported_ast")

    try:
        val = _walk(tree)
    except Exception:
        return None
    if abs(val - round(val)) < 1e-9:
        return int(round(val))
    return round(val, 6)


def _try_neuro_symbolic_math(prompt: str, sampler: ZoeMetacognitionSampler) -> dict[str, Any] | None:
    """Deterministic C99 + safe AST neuro-symbolic solver for A_tau(p) and exact arithmetic."""
    text = str(prompt or "").strip()
    low = text.lower()
    exact_only = bool(re.search(r"reply\s+with\s+(?:the\s+)?(?:integer|number)\s+only", low))

    # 1. Exact Kloster Accessible Volume A_tau(p) via compiled C99 libzoe_edge.so
    if re.search(r"\ba_(?:tau|[0-9]+(?:\.[0-9]+)?)\s*\(\s*p\s*\)", text, re.IGNORECASE):
        tau_val: float | None = None
        m_tau_sub = re.search(r"\ba_([0-9]+(?:\.[0-9]+)?)\s*\(\s*p\s*\)", text, re.IGNORECASE)
        m_tau_eq = re.search(r"\btau\s*=\s*([0-9]+(?:\.[0-9]+)?)", low)
        if m_tau_sub:
            tau_val = float(m_tau_sub.group(1))
        elif m_tau_eq:
            tau_val = float(m_tau_eq.group(1))

        vec: list[float] | None = None
        m_vec = re.search(r"\bp\s*=\s*\[\s*([0-9.,\s]+)\s*\]", low)
        if m_vec:
            try:
                vec = [float(tok.strip()) for tok in m_vec.group(1).split(",") if tok.strip()]
            except ValueError:
                vec = None
        else:
            m_unif = re.search(
                r"(\d+)\s+elements[\s\S]{0,60}?(?:equal|uniform)[\s\S]{0,30}?\(?\s*([0-9]+(?:\.[0-9]+)?)\s*(?:each)?\s*\)?",
                low,
            )
            if m_unif:
                n_el = int(m_unif.group(1))
                w_el = float(m_unif.group(2))
                if 1 <= n_el <= 4096 and 0.0 <= w_el <= 1.0:
                    vec = [w_el] * n_el

        if vec and tau_val is not None and 0.0 <= tau_val <= 1.0:
            # Evaluate strictly via C99 libzoe_edge.so (exact count |{x : p(x) > tau}|)
            a_tau_int = int(sampler.edge.accessible_volume(vec, tau_val))
            phi4_val = float(sampler.edge.m4_sharpness(vec))
            return {
                "answer": str(a_tau_int),
                "method": f"c99_libzoe_edge:{sampler.edge.ffi_mode}",
                "exact_only_requested": exact_only,
                "detail": f"A_{tau_val}(p) = {a_tau_int} (Phi_4={phi4_val:.6f}, n={len(vec)})",
            }

    # 2. Safe bounded Python / arithmetic AST expressions (never uses eval())
    expr_match = (
        re.search(r"(?:^|\b)(?:compute|evaluate|calculate)\s+([0-9\s+\-*/%().^]+?)(?:\s+in\s+python)?(?:[.?]|$)", text, re.IGNORECASE)
        or re.search(r"what\s+is\s+(sqrt\s*\(\s*[0-9.]+\s*\)|[0-9][0-9\s+\-*/%().^]*[+\-*/%^][0-9\s+\-*/%().^]*)(?:\s+in\s+python)?(?:\s*\?|$)", text, re.IGNORECASE)
    )
    if expr_match:
        candidate = expr_match.group(1).strip()
        if any(op in candidate for op in ("+", "-", "*", "/", "%", "**", "^", "sqrt")):
            val = _safe_eval_numeric_ast(candidate)
            if val is not None:
                return {
                    "answer": str(val),
                    "method": "safe_ast_math",
                    "exact_only_requested": exact_only,
                    "detail": f"{candidate} = {val}",
                }
    return None


def halbwachs_to_voice_mood(gate: Mapping[str, Any] | None) -> dict[str, Any]:
    """Map live C99 Halbwachs state and Phi_4 sharpness directly onto zoe-voice 5-CC Mood sliders."""
    g = gate or {}
    state = str(g.get("halbwachs_state") or "C0_READY")
    verdict = str(g.get("verdict") or "COMMIT_LOCAL")
    phi4 = float(g.get("phi_4") or 0.9)
    a_tau = int(g.get("a_tau") or 1)
    if state == "C2_CONTAINED" or verdict == "ABSTAIN_ESCALATE":
        return {
            "mode": "contained_boundary",
            "excitement": 18,
            "boredom": 12,
            "warmth": 64,
            "amusement": 0,
            "irritation": 0,
            "speed_mult": 0.94,
            "zoescore_prefix": "[excitement=18 warmth=64 amusement=0]",
        }
    if state == "C1_ESCALATED" or verdict == "DELIBERATE" or a_tau >= 2 or phi4 < 0.75:
        return {
            "mode": "deliberate_reflective",
            "excitement": 28,
            "boredom": 14,
            "warmth": 82,
            "amusement": 22,
            "irritation": 0,
            "speed_mult": 0.92,
            "zoescore_prefix": "[excitement=28 warmth=82 amusement=22]",
        }
    return {
        "mode": "commit_warm_clear",
        "excitement": 46,
        "boredom": 8,
        "warmth": 88,
        "amusement": 46,
        "irritation": 0,
        "speed_mult": 1.0,
        "zoescore_prefix": "[excitement=46 warmth=88 amusement=46]",
    }


class ZoeLocalVoiceBridge:
    """100% local silent voice controller (zoe1-neural Kokoro + zoe1-body C99 vocal tract).

    Maintains zero heavy ML imports inside `:8770` by delegating silent ONNX/C99 WAV
    synthesis to `/home/cowboy/zoe-voice/.venv/bin/python3` (or loopback `:8766` fallback),
    with a SHA-256 LRU WAV cache and safe read-only audition clip streaming.
    Never plays unsolicited audio on host speakers.
    """

    def __init__(
        self,
        *,
        bundle_dir: Path = DEFAULT_BUNDLE_DIR,
        voice_root: Path = DEFAULT_ZOE_VOICE_ROOT,
        voice_python: Path = DEFAULT_ZOE_VOICE_PYTHON,
        fallback_voice_url: str = DEFAULT_VOICE_FALLBACK_URL,
    ) -> None:
        self.bundle_dir = Path(bundle_dir)
        self.voice_root = Path(voice_root)
        self.voice_python = Path(voice_python)
        self.fallback_voice_url = assert_loopback_url(fallback_voice_url, label="voice_fallback")
        self._lock = threading.Lock()
        self._wav_cache: OrderedDict[str, tuple[bytes, dict[str, Any]]] = OrderedDict()
        self._active_mood: dict[str, int] = {
            "excitement": 46,
            "boredom": 8,
            "warmth": 88,
            "amusement": 46,
            "irritation": 0,
        }

    @property
    def genome_path(self) -> Path:
        return self.bundle_dir / "voice_genome.json"

    @property
    def audition_dir(self) -> Path:
        return self.bundle_dir / "voice_audition"

    def load_genome(self) -> dict[str, Any]:
        if self.genome_path.is_file():
            try:
                doc = json.loads(self.genome_path.read_text(encoding="utf-8"))
                if isinstance(doc, dict):
                    return doc
            except Exception:
                pass
        return {
            "contract": "zoe1-voice-genome/pending",
            "selected_voice": "zoe1-neural",
            "user_approved": False,
            "available_voices": ["zoe1-neural", "zoe1-body", "zoe"],
            "impersonates_person": False,
            "sentience_claimed": False,
            "zoe_clone_claimed": False,
        }

    def list_audition_clips(self) -> list[dict[str, Any]]:
        if not self.audition_dir.is_dir():
            return []
        clips: list[dict[str, Any]] = []
        root_res = self.audition_dir.resolve()
        for p in sorted(self.audition_dir.rglob("*.wav")):
            try:
                rel = p.resolve().relative_to(root_res).as_posix()
            except ValueError:
                continue
            if not _SAFE_WAV_NAME_RE.match(rel):
                continue
            clips.append(
                {
                    "filename": rel,
                    "url": f"/api/zoe1/voice/audition/{rel}",
                    "size_bytes": p.stat().st_size,
                    "sha384": file_sha384(p),
                    "is_finalist": rel.startswith("round_02_finalists/"),
                }
            )
        clips.sort(key=lambda c: (0 if c["is_finalist"] else 1, c["filename"]))
        return clips

    def read_audition_wav(self, filename: str) -> bytes | None:
        clean = str(filename or "").strip().lstrip("/")
        if not _SAFE_WAV_NAME_RE.match(clean):
            return None
        target = (self.audition_dir / clean).resolve()
        try:
            target.relative_to(self.audition_dir.resolve())
        except ValueError:
            return None
        if not target.is_file():
            return None
        return target.read_bytes()

    def status(self) -> dict[str, Any]:
        genome = self.load_genome()
        clips = self.list_audition_clips()
        zoe_voices_dir = self.voice_root / "voices"
        installed_custom = [
            name for name in ("zoe1-neural", "zoe1-body")
            if (zoe_voices_dir / f"{name}.json").is_file()
        ]
        if (self.voice_root / "zoe_voice" / "voices.py").is_file():
            installed_custom.extend(["zoe", "zoe-body"])
        return {
            "ok": True,
            "local_only": True,
            "silent_render_only": True,
            "selected_voice": (
                genome.get("selected_voice")
                or genome.get("active_neural_voice")
                or genome.get("primary_voice")
                or "zoe1-neural"
            ),
            "user_approved": bool(genome.get("user_approved", False)),
            "genome_present": self.genome_path.is_file(),
            "genome_path": str(self.genome_path),
            "genome_sha384": file_sha384(self.genome_path) if self.genome_path.is_file() else None,
            "voice_venv_ready": self.voice_python.is_file(),
            "installed_voices": installed_custom,
            "active_mood": dict(self._active_mood),
            "audition_clips": clips,
            "top_3_finalists": genome.get("finalists") or genome.get("top_3_finalists") or [],
            "impersonates_person": False,
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }

    def set_mood(self, mood_updates: Mapping[str, Any] | None = None, *, gate: Mapping[str, Any] | None = None) -> dict[str, Any]:
        if gate is not None:
            mapped = halbwachs_to_voice_mood(gate)
            with self._lock:
                for k in ("excitement", "boredom", "warmth", "amusement", "irritation"):
                    self._active_mood[k] = int(mapped[k])
                cur = dict(self._active_mood)
            return {"ok": True, "source": "acoustic_metacognition", "mode": mapped["mode"], "mood": cur}
        with self._lock:
            for k in ("excitement", "boredom", "warmth", "amusement", "irritation"):
                if mood_updates and k in mood_updates:
                    self._active_mood[k] = max(0, min(100, int(mood_updates[k])))
            cur = dict(self._active_mood)
        return {"ok": True, "source": "manual_cc", "mood": cur}

    def select_voice(self, voice_name: str, *, approved_by_user: bool = True) -> dict[str, Any]:
        clean = re.sub(r"[^a-zA-Z0-9_.-]", "", str(voice_name or "").strip())[:64]
        if not clean:
            return {"ok": False, "error": "Invalid voice name"}
        genome = self.load_genome()
        genome["selected_voice"] = clean
        genome["user_approved"] = bool(approved_by_user)
        genome["selected_utc"] = datetime.now(timezone.utc).isoformat()
        genome["impersonates_person"] = False
        genome["sentience_claimed"] = False
        genome["zoe_clone_claimed"] = False
        self.bundle_dir.mkdir(parents=True, exist_ok=True)
        self.genome_path.write_text(json.dumps(genome, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return {"ok": True, "selected_voice": clean, "user_approved": bool(approved_by_user), "genome_path": str(self.genome_path)}

    def synthesize_wav(
        self,
        text: str,
        *,
        voice: str | None = None,
        gate: Mapping[str, Any] | None = None,
        offline_only: bool = False,
    ) -> dict[str, Any]:
        clean_txt = scrub_output_text(str(text or "").strip())
        clean_txt = re.sub(r"https?://\S+", "", clean_txt)
        # Phonetic normalization discovered via live gemma4a audio audition (prevents 'Zoe-1' -> 'Zoe Wong')
        clean_txt = re.sub(r"\bZoe-1\b", "Zoe One", clean_txt, flags=re.IGNORECASE)
        clean_txt = re.sub(r"\bA_tau\b", "A tau", clean_txt)
        clean_txt = re.sub(r"\s+", " ", clean_txt).strip()[:400]
        if not clean_txt:
            return {"ok": False, "error": "Empty text for voice synthesis"}

        genome = self.load_genome()
        chosen_voice = re.sub(
            r"[^a-zA-Z0-9_.-]",
            "",
            str(voice or genome.get("selected_voice") or genome.get("primary_voice") or "zoe1-neural"),
        ) or "zoe1-neural"
        # Fall back cleanly to 'zoe' if zoe1-neural isn't installed in zoe-voice/voices yet
        if chosen_voice in ("zoe1-neural", "zoe1-body") and not (self.voice_root / "voices" / f"{chosen_voice}.json").is_file():
            chosen_voice = "zoe-body" if chosen_voice == "zoe1-body" else "zoe"

        mood_map = halbwachs_to_voice_mood(gate) if gate is not None else {
            "mode": "active_baseline",
            **self._active_mood,
            "zoescore_prefix": (
                f"[excitement={self._active_mood['excitement']} "
                f"warmth={self._active_mood['warmth']} "
                f"amusement={self._active_mood['amusement']}]"
            ),
        }
        cache_key = hashlib.sha256(f"{chosen_voice}|{mood_map['zoescore_prefix']}|{clean_txt}".encode("utf-8")).hexdigest()
        with self._lock:
            hit = self._wav_cache.get(cache_key)
            if hit is not None:
                self._wav_cache.move_to_end(cache_key)
                wav_bytes, meta = hit
                return {**meta, "cached": True, "audio_b64": base64.b64encode(wav_bytes).decode("ascii")}

        if offline_only:
            # Tiny deterministic 0.15s silent PCM-16 WAV for fast offline CI tests
            import io
            import wave

            buf = io.BytesIO()
            with wave.open(buf, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(24000)
                wf.writeframes(b"\x00\x00" * 3600)
            wav_bytes = buf.getvalue()
            meta = {
                "ok": True,
                "voice": chosen_voice,
                "engine": "offline_silent_pcm16",
                "mood": mood_map,
                "wav_bytes": len(wav_bytes),
                "wav_sha384": hashlib.sha384(wav_bytes).hexdigest(),
                "silent_render_only": True,
            }
            return {**meta, "cached": False, "audio_b64": base64.b64encode(wav_bytes).decode("ascii")}

        wav_bytes = b""
        engine_used = "unavailable"
        err_msg = ""

        # 1. Direct local in-venv zoe-voice Renderer (works with zero :8766 daemon dependency!)
        has_voice_spec = (
            (self.voice_root / "voices" / f"{chosen_voice}.json").is_file()
            or chosen_voice in ("zoe", "zoe-body")
        )
        if self.voice_python.is_file() and has_voice_spec:
            helper_code = (
                "import io, json, sys, soundfile as sf; "
                f"sys.path.insert(0, {str(self.voice_root)!r}); "
                "from zoe_voice.dsp import SR; "
                "from zoe_voice.engine import Renderer; "
                "from zoe_voice.mood import DEFAULT_BASELINE; "
                "from zoe_voice.score import parse; "
                "from zoe_voice.voices import load; "
                "req = json.loads(sys.stdin.read()); "
                "spec = load(req['voice']); "
                "r = Renderer(spec); "
                "audio, _ = r.render(parse(req['score']), DEFAULT_BASELINE, seed=1); "
                "buf = io.BytesIO(); sf.write(buf, audio, SR, format='WAV', subtype='PCM_16'); "
                "sys.stdout.buffer.write(buf.getvalue())"
            )
            score_text = f"{mood_map['zoescore_prefix']} {clean_txt}"
            try:
                proc = subprocess.run(
                    [str(self.voice_python), "-c", helper_code],
                    input=json.dumps({"voice": chosen_voice, "score": score_text}).encode("utf-8"),
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout.startswith(b"RIFF"):
                    wav_bytes = proc.stdout
                    engine_used = f"local_zoe_voice:{chosen_voice}"
                else:
                    err_msg = (proc.stderr or b"").decode("utf-8", errors="replace")[-200:]
            except Exception as exc:
                err_msg = f"{type(exc).__name__}: {exc}"

        # 2. Loopback :8766 fallback if direct render wasn't available
        if not wav_bytes:
            try:
                doc = _http_post_json(
                    f"{self.fallback_voice_url}/api/perform",
                    {"voice": chosen_voice if chosen_voice in ("zoe", "zoe-body") else "zoe", "text": clean_txt, "respond": False},
                    timeout=20.0,
                )
                b64 = str(doc.get("audio_b64") or "")
                if b64:
                    wav_bytes = base64.b64decode(b64)
                    engine_used = "loopback_8766_fallback"
            except Exception as exc:
                err_msg = err_msg or f"{type(exc).__name__}: {exc}"

        if not wav_bytes:
            return {"ok": False, "voice": chosen_voice, "error": f"Local voice synthesis failed: {err_msg}"}

        meta = {
            "ok": True,
            "voice": chosen_voice,
            "engine": engine_used,
            "mood": mood_map,
            "wav_bytes": len(wav_bytes),
            "wav_sha384": hashlib.sha384(wav_bytes).hexdigest(),
            "silent_render_only": True,
        }
        with self._lock:
            self._wav_cache[cache_key] = (wav_bytes, meta)
            while len(self._wav_cache) > 64:
                self._wav_cache.popitem(last=False)
        return {**meta, "cached": False, "audio_b64": base64.b64encode(wav_bytes).decode("ascii")}


def find_llama_server_bin(*, prefer_vulkan: bool = True) -> Path | None:
    """Locate local llama.cpp b13171 llama-server binary (Vulkan or CPU)."""
    env_bin = os.environ.get("LLAMA_SERVER_BIN", "").strip()
    if env_bin and Path(env_bin).is_file():
        return Path(env_bin)
    candidates = DEFAULT_LLAMA_SERVER_BINS if prefer_vulkan else tuple(reversed(DEFAULT_LLAMA_SERVER_BINS))
    for cand in candidates:
        if cand.is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def resolve_ollama_gguf_blobs(model_tag: str) -> dict[str, Any]:
    """Resolve an Ollama model tag (e.g. `gemma4:e4b`, `qwen2.5:0.5b`) to readable local GGUF blobs."""
    raw = str(model_tag or "").strip()
    if ":" in raw:
        name, tag = raw.split(":", 1)
    else:
        name, tag = raw, "latest"
    name = name.strip()
    tag = tag.strip() or "latest"
    if not name or "/" in name and ".." in name:
        return {"found": False, "model_tag": raw, "model_gguf": None, "mmproj_gguf": None}

    for root in OLLAMA_MANIFEST_ROOTS:
        manifest_path = root / "manifests" / "registry.ollama.ai" / "library" / name / tag
        if not manifest_path.is_file():
            continue
        try:
            doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        model_gguf: str | None = None
        mmproj_gguf: str | None = None
        draft_gguf: str | None = None
        for layer in doc.get("layers") or []:
            if not isinstance(layer, Mapping):
                continue
            mtype = str(layer.get("mediaType") or "")
            digest = str(layer.get("digest") or "").replace(":", "-")
            if not digest:
                continue
            blob = root / "blobs" / digest
            if not blob.is_file():
                continue
            if mtype == "application/vnd.ollama.image.model":
                model_gguf = str(blob)
            elif mtype == "application/vnd.ollama.image.projector":
                mmproj_gguf = str(blob)
            elif mtype == "application/vnd.ollama.image.draft":
                draft_gguf = str(blob)
        if model_gguf:
            return {
                "found": True,
                "model_tag": raw,
                "manifest_path": str(manifest_path),
                "model_gguf": model_gguf,
                "mmproj_gguf": mmproj_gguf,
                "draft_gguf": draft_gguf,
            }
    return {"found": False, "model_tag": raw, "model_gguf": None, "mmproj_gguf": None}


class LlamaServerManager:
    """Supervises a local loopback `llama-server b13171` subprocess with live LoRA hot-swapping."""

    def __init__(
        self,
        *,
        model_gguf: str | Path,
        port: int = 8792,
        host: str = DEFAULT_HOST,
        mmproj_gguf: str | Path | None = None,
        lora_paths: Sequence[tuple[str, str | Path]] = (),
        ctx_size: int = 4096,
        threads: int = 4,
        prefer_vulkan: bool = True,
        binary_path: str | Path | None = None,
    ) -> None:
        if host not in ("127.0.0.1", "localhost", "::1"):
            raise ValueError(f"Refusing non-loopback llama-server host {host!r}")
        self.model_gguf = Path(model_gguf)
        self.mmproj_gguf = Path(mmproj_gguf) if mmproj_gguf else None
        self.host = str(host)
        self.port = int(port)
        self.ctx_size = int(ctx_size)
        self.threads = int(threads)
        self.prefer_vulkan = bool(prefer_vulkan)
        self.binary = Path(binary_path) if binary_path else find_llama_server_bin(prefer_vulkan=prefer_vulkan)
        self.lora_entries: list[tuple[str, Path]] = [(str(aid), Path(p)) for aid, p in lora_paths if Path(p).is_file()]
        self._proc: subprocess.Popen[bytes] | None = None
        self._active_scales: dict[str, float] = {aid: 0.0 for aid, _ in self.lora_entries}

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    def build_command(self) -> list[str]:
        if self.binary is None or not self.binary.is_file():
            raise FileNotFoundError("llama-server b13171 binary not found")
        cmd = [
            str(self.binary),
            "-m",
            str(self.model_gguf),
            "--host",
            self.host,
            "--port",
            str(self.port),
            "-c",
            str(self.ctx_size),
            "-t",
            str(self.threads),
        ]
        if self.mmproj_gguf and self.mmproj_gguf.is_file():
            cmd.extend(["--mmproj", str(self.mmproj_gguf)])
        if self.lora_entries:
            cmd.append("--lora-init-without-apply")
            for _aid, lp in self.lora_entries:
                cmd.extend(["--lora", str(lp)])
        return cmd

    def start(self, *, timeout_s: float = 45.0, log_path: str | Path | None = None) -> dict[str, Any]:
        if self._proc is not None and self._proc.poll() is None:
            return self.status()
        cmd = self.build_command()
        env = os.environ.copy()
        bin_dir = str(self.binary.parent) if self.binary else ""
        if bin_dir:
            prev_ld = env.get("LD_LIBRARY_PATH", "")
            env["LD_LIBRARY_PATH"] = f"{bin_dir}:{prev_ld}" if prev_ld else bin_dir
        out_sink: Any = subprocess.DEVNULL
        log_fh = None
        if log_path:
            lp = Path(log_path)
            lp.parent.mkdir(parents=True, exist_ok=True)
            log_fh = lp.open("wb")
            out_sink = log_fh
        self._proc = subprocess.Popen(cmd, stdout=out_sink, stderr=subprocess.STDOUT, env=env)
        if log_fh is not None:
            log_fh.close()

        deadline = time.monotonic() + float(timeout_s)
        last_err = ""
        while time.monotonic() < deadline:
            if self._proc.poll() is not None:
                raise RuntimeError(f"llama-server exited early with code {self._proc.returncode}")
            try:
                with urllib.request.urlopen(f"{self.base_url}/health", timeout=1.5) as resp:
                    if resp.status == 200:
                        return self.status()
            except Exception as exc:
                last_err = str(exc)
            time.sleep(0.25)
        self.stop()
        raise TimeoutError(f"llama-server did not become healthy within {timeout_s}s: {last_err}")

    def stop(self) -> None:
        if self._proc is None:
            return
        if self._proc.poll() is None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                self._proc.kill()
                self._proc.wait(timeout=3.0)
        self._proc = None

    def list_lora_adapters(self) -> list[dict[str, Any]]:
        try:
            with urllib.request.urlopen(f"{self.base_url}/lora-adapters", timeout=5.0) as resp:
                data = json.loads(resp.read(262_144).decode("utf-8", errors="replace"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def apply_lora_scales(self, scales_by_id: Mapping[str, float]) -> dict[str, Any]:
        payload = [
            {"id": idx, "scale": float(scales_by_id.get(aid, 0.0))}
            for idx, (aid, _lp) in enumerate(self.lora_entries)
        ]
        if not payload:
            return {"ok": True, "applied": [], "note": "no_adapters_loaded"}
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/lora-adapters",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10.0) as resp:
            status = int(resp.status)
        self._active_scales = {aid: float(scales_by_id.get(aid, 0.0)) for aid, _ in self.lora_entries}
        return {"ok": status == 200, "status": status, "applied": payload, "scales_by_id": dict(self._active_scales)}

    def status(self) -> dict[str, Any]:
        running = self._proc is not None and self._proc.poll() is None
        return {
            "running": running,
            "pid": self._proc.pid if running and self._proc is not None else None,
            "base_url": self.base_url,
            "binary": str(self.binary) if self.binary else None,
            "model_gguf": str(self.model_gguf),
            "mmproj_gguf": str(self.mmproj_gguf) if self.mmproj_gguf else None,
            "lora_adapters": [{"id": idx, "name": aid, "path": str(lp)} for idx, (aid, lp) in enumerate(self.lora_entries)],
            "active_scales": dict(self._active_scales),
        }


def compile_zoe1_tool_gbnf() -> str:
    """Compile a bounded-time strict GBNF grammar restricting `lora_tool_router` to allowlisted safe tools.

    Enforces finite arg-object cardinality (<= 3 pairs), bounded key/string lengths,
    and bounded numeric precision so small models always close valid JSON within
    the token budget (Halbwachs bounded-time guarantee).
    """
    names = " | ".join(f'"\\"{t["name"]}\\""' for t in SAFE_ZOE1_TOOLS)
    return "\n".join(
        [
            'root ::= "{" ws "\\"tool\\"" ws ":" ws toolname "," ws "\\"args\\"" ws ":" ws obj ws "}"',
            f"toolname ::= {names}",
            'obj ::= "{" ws (pair ("," ws pair)? ("," ws pair)?)? ws "}"',
            'pair ::= key ws ":" ws value',
            'key ::= "\\"" [a-zA-Z0-9_-]{1,24} "\\""',
            'value ::= string | number | "true" | "false" | "null"',
            'char ::= [^"\\\\\\r\\n] | "\\\\" ["\\\\bfnrt/]',
            'string ::= "\\"" char{0,24} "\\""',
            'number ::= "-"? ("0" | [1-9] [0-9]{0,8}) ("." [0-9]{1,6})?',
            'ws ::= " "?',
        ]
    )


def route_sister_and_loras(prompt: str, *, requested_sister: str | None = None) -> dict[str, Any]:
    """Deterministic 0-token 9-Sister Honeycomb router returning exact LoRA scale vector."""
    req = str(requested_sister or "").strip().lower()
    if req in NINE_SISTERS_LORA_PRESETS:
        lead_id = req
    else:
        low = str(prompt or "").lower()
        tokens = set(re.findall(r"[a-z0-9_-]+", low))
        best_score = -1
        lead_id = "zoe"
        for sid, meta in NINE_SISTERS_LORA_PRESETS.items():
            score = sum(1 for kw in meta["keywords"] if kw in tokens or kw in low)
            if score > best_score:
                best_score = score
                lead_id = sid
        if best_score <= 0:
            lead_id = "zoe"

    meta = NINE_SISTERS_LORA_PRESETS[lead_id]
    verifier_id = "mono" if lead_id != "mono" else "zoe"
    support_id = "sage" if lead_id not in ("sage", verifier_id) else "gemma"
    return {
        "lead": lead_id,
        "support": support_id,
        "verifier": verifier_id,
        "coord": list(meta["coord"]),
        "role": meta["role"],
        "lora_scales": dict(meta["scales"]),
        "tokens_used": 0,
    }


def scrub_output_text(text: str, *, redact_local_paths: bool = False) -> str:
    """Enforce zero U+2014 em dashes, zero leaked secret patterns, and optional local-path stripping."""
    cleaned = str(text or "").replace(" \u2014 ", " - ").replace("\u2014", "-")
    cleaned = _SECRET_SCRUB_RE.sub("[REDACTED_SECRET]", cleaned)
    if redact_local_paths:
        cleaned = _LOCAL_PATH_SCRUB_RE.sub("[local-path]", cleaned)
    return cleaned


def get_process_rss_mib() -> float:
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                kb = int(line.split()[1])
                return round(kb / 1024.0, 2)
    except OSError:
        pass
    return 0.0


def _http_post_json(url: str, payload: Mapping[str, Any], *, timeout: float = 45.0) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(2_097_152)
    return json.loads(raw.decode("utf-8", errors="replace"))


def _extract_top_probs_from_ollama(doc: Mapping[str, Any]) -> dict[str, float]:
    lps = doc.get("logprobs") or []
    if isinstance(lps, list) and lps:
        first = lps[0] if isinstance(lps[0], Mapping) else {}
        top_lps = first.get("top_logprobs") or []
        out: dict[str, float] = {}
        for item in top_lps:
            if not isinstance(item, Mapping):
                continue
            tok = str(item.get("token") or "").strip() or "<ws>"
            lp = item.get("logprob")
            if isinstance(lp, (int, float)) and math.isfinite(float(lp)):
                p = math.exp(max(-50.0, min(0.0, float(lp))))
                out[tok] = out.get(tok, 0.0) + p
        if out:
            return out
    content = str(((doc.get("message") or {}).get("content")) or "").strip()
    tok = (content.split()[0] if content else "<empty>")[:24]
    return {tok: 1.0}


def _extract_top_probs_from_openai(doc: Mapping[str, Any]) -> tuple[str, dict[str, float]]:
    ch0 = ((doc.get("choices") or [{}])[0]) if isinstance(doc.get("choices"), list) else {}
    msg = ch0.get("message") if isinstance(ch0, Mapping) else {}
    text = str((msg or {}).get("content") or (msg or {}).get("reasoning_content") or "").strip()
    lps_obj = ch0.get("logprobs") if isinstance(ch0, Mapping) else None
    content_lps = (lps_obj.get("content") or []) if isinstance(lps_obj, Mapping) else []
    out: dict[str, float] = {}
    if isinstance(content_lps, list) and content_lps:
        first = content_lps[0] if isinstance(content_lps[0], Mapping) else {}
        for item in (first.get("top_logprobs") or []):
            if not isinstance(item, Mapping):
                continue
            tok = str(item.get("token") or "").strip() or "<ws>"
            lp = item.get("logprob")
            if isinstance(lp, (int, float)) and math.isfinite(float(lp)):
                p = math.exp(max(-50.0, min(0.0, float(lp))))
                out[tok] = out.get(tok, 0.0) + p
    if not out:
        tok = (text.split()[0] if text else "<empty>")[:24]
        out = {tok: 1.0}
    return text, out


def _format_openai_logprobs(probs: Mapping[str, float] | None, reply_text: str) -> dict[str, Any]:
    """Serialize Zoe-1's first-token probability map into standard OpenAI logprobs schema."""
    items: list[tuple[str, float]] = []
    if isinstance(probs, Mapping):
        for tok, val in probs.items():
            try:
                p = float(val)
            except (TypeError, ValueError):
                continue
            if math.isfinite(p) and p > 0.0:
                items.append((str(tok), min(1.0, p)))
    items.sort(key=lambda kv: (-kv[1], kv[0]))
    if not items:
        first_tok = (str(reply_text or "").strip().split()[0] if str(reply_text or "").strip() else "<empty>")[:24]
        items = [(first_tok, 1.0)]
    top_tok, top_p = items[0]
    top_lps = [
        {"token": tok, "logprob": round(math.log(max(p, 1e-12)), 6), "bytes": list(tok.encode("utf-8", errors="ignore"))}
        for tok, p in items[:16]
    ]
    return {
        "content": [
            {
                "token": top_tok,
                "logprob": round(math.log(max(top_p, 1e-12)), 6),
                "bytes": list(top_tok.encode("utf-8", errors="ignore")),
                "top_logprobs": top_lps,
            }
        ]
    }


def parse_openai_messages(messages: Sequence[Mapping[str, Any]] | None) -> tuple[str, str | None, list[dict[str, str]]]:
    """Extract `(user_prompt, system_context, history)` from OpenAI `/v1/chat/completions` messages."""
    sys_parts: list[str] = []
    turns: list[dict[str, str]] = []
    for msg in messages or ():
        if not isinstance(msg, Mapping):
            continue
        role = str(msg.get("role") or "").strip().lower()
        raw_content = msg.get("content")
        if isinstance(raw_content, list):
            text = " ".join(
                str(block.get("text") or "")
                for block in raw_content
                if isinstance(block, Mapping) and str(block.get("type") or "text").lower() in ("text", "input_text")
            ).strip()
        else:
            text = str(raw_content or "").strip()
        if not text:
            continue
        if role == "system":
            sys_parts.append(text)
        elif role in ("user", "assistant"):
            turns.append({"role": role, "content": text})

    user_prompt = ""
    history: list[dict[str, str]] = []
    for idx in range(len(turns) - 1, -1, -1):
        if turns[idx]["role"] == "user":
            user_prompt = turns[idx]["content"]
            history = turns[:idx]
            break
    return user_prompt, ("\n".join(sys_parts) if sys_parts else None), history


def build_openai_chat_completion(res: Mapping[str, Any], *, model_id: str, prompt_text: str = "") -> dict[str, Any]:
    """Build a schema-complete OpenAI `/v1/chat/completions` response with logprobs and Zoe C99 gate."""
    reply = str(res.get("reply") or "")
    gate = res.get("gate") if isinstance(res.get("gate"), Mapping) else {}
    probs = res.get("top_probs") if isinstance(res.get("top_probs"), Mapping) else None
    p_toks = max(1, len(str(prompt_text or "").split()))
    c_toks = max(1, len(reply.split()))
    return {
        "id": f"zoe1-{str(gate.get('event_sha384') or '0000000000000000')[:16]}",
        "object": "chat.completion",
        "created": int(time.time()),
        "model": str(model_id),
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": reply},
                "logprobs": _format_openai_logprobs(probs, reply),
                "finish_reason": "stop",
            }
        ],
        "usage": {
            "prompt_tokens": p_toks,
            "completion_tokens": c_toks,
            "total_tokens": p_toks + c_toks,
        },
        "x_zoe_gate": dict(gate),
        "x_zoe_sister_route": dict(res.get("sister_route") or {}),
        "x_zoe_voice_mood": dict(res.get("voice_mood") or {}),
        "x_zoe_backend": res.get("backend"),
    }


class ZoeUnifiedRuntime:
    """Single-process Zoe-1 unified neuro-symbolic runtime coordinator."""

    def __init__(
        self,
        *,
        backbone_model: str = DEFAULT_BACKBONE,
        backbone_gguf: str | Path | None = None,
        bundle_dir: str | Path = DEFAULT_BUNDLE_DIR,
        lora_subdir: str | None = None,
        ollama_base: str = DEFAULT_OLLAMA_BASE,
        llama_server_url: str | None = None,
        llama_manager: LlamaServerManager | None = None,
        tau: float = 0.16,
        offline_only: bool = False,
        enforce_no_heavy_ml: bool = False,
    ) -> None:
        if enforce_no_heavy_ml:
            assert_no_heavy_ml_imports()
        self.started_utc = datetime.now(timezone.utc).isoformat()
        self.backbone_model = str(backbone_model)
        self.ollama_blobs = resolve_ollama_gguf_blobs(self.backbone_model)
        if backbone_gguf:
            self.backbone_gguf = Path(backbone_gguf)
        elif self.ollama_blobs.get("model_gguf"):
            self.backbone_gguf = Path(self.ollama_blobs["model_gguf"])
        else:
            self.backbone_gguf = None
        self.mmproj_gguf = Path(self.ollama_blobs["mmproj_gguf"]) if self.ollama_blobs.get("mmproj_gguf") else None
        self.bundle_dir = Path(bundle_dir)
        self.lora_subdir = str(lora_subdir).strip() if lora_subdir else None
        self.local_only = os.environ.get("ZOE_LOCAL_ONLY", "1").strip().lower() not in ("0", "false", "no")
        self.ollama_base = (
            assert_loopback_url(ollama_base, label="ollama")
            if self.local_only
            else str(ollama_base).rstrip("/")
        )
        self.llama_manager = llama_manager
        if llama_server_url:
            self.llama_server_url: str | None = (
                assert_loopback_url(llama_server_url, label="llama_server")
                if self.local_only
                else str(llama_server_url).rstrip("/")
            )
        elif llama_manager is not None:
            self.llama_server_url = llama_manager.base_url
        else:
            self.llama_server_url = None
        self.offline_only = bool(offline_only)
        self.voice = ZoeLocalVoiceBridge(bundle_dir=self.bundle_dir)
        self.peer_spec = select_zero_lineage_peer(self.backbone_model)
        self._lock = threading.Lock()
        self._turns_served: int = 0
        self._peer_deliberations: int = 0
        self._last_lora_scales: dict[str, float] = {}

        if self.backbone_gguf and self.backbone_gguf.is_file():
            self.sampler = ZoeMetacognitionSampler.from_gguf(
                self.backbone_gguf,
                primary_model=self.backbone_model,
                tau=tau,
            )
        else:
            self.sampler = ZoeMetacognitionSampler(primary_model=self.backbone_model, tau=tau)

    def _resolve_lora_dir(self) -> Path:
        base = self.bundle_dir / "loras"
        if self.lora_subdir:
            return base / self.lora_subdir
        qwen_dir = base / "qwen25_05b"
        if qwen_dir.is_dir() and any(qwen_dir.glob("*.gguf")):
            return qwen_dir
        return base

    def discover_adapters(self) -> list[dict[str, Any]]:
        lora_dir = self._resolve_lora_dir()
        out: list[dict[str, Any]] = []
        for spec in DEFAULT_ADAPTER_BANK:
            fpath = lora_dir / spec["filename"]
            if not fpath.is_file():
                alt = self.bundle_dir / "loras" / spec["filename"]
                if alt.is_file():
                    fpath = alt
            present = fpath.is_file()
            item = dict(spec)
            item["path"] = str(fpath)
            item["present"] = present
            if present:
                item["file_size_bytes"] = fpath.stat().st_size
                item["file_sha384"] = file_sha384(fpath)
                try:
                    meta = read_zoe_gguf_metadata(fpath)
                    item["architecture"] = meta.get("architecture")
                    item["tensor_count"] = meta.get("tensor_count")
                except Exception:
                    pass
            out.append(item)
        return out

    def apply_lora_scales_live(self, scales: Mapping[str, float]) -> dict[str, Any]:
        """Apply live LoRA adapter scales via llama-server POST /lora-adapters when available."""
        clean_scales = {str(k): float(v) for k, v in scales.items()}
        self._last_lora_scales = clean_scales
        if self.llama_manager is not None and self.llama_manager.status().get("running"):
            try:
                return self.llama_manager.apply_lora_scales(clean_scales)
            except Exception as exc:
                return {"ok": False, "error": str(exc), "scales_by_id": clean_scales}
        if self.llama_server_url:
            try:
                with urllib.request.urlopen(f"{self.llama_server_url}/lora-adapters", timeout=3.0) as resp:
                    listed = json.loads(resp.read(262_144).decode("utf-8", errors="replace"))
                if isinstance(listed, list) and listed:
                    payload = []
                    for item in listed:
                        idx = int(item.get("id", 0))
                        path_low = str(item.get("path") or "").lower()
                        scale = 0.0
                        for aid, val in clean_scales.items():
                            if aid.lower() in path_low:
                                scale = float(val)
                                break
                        payload.append({"id": idx, "scale": scale})
                    req = urllib.request.Request(
                        f"{self.llama_server_url}/lora-adapters",
                        data=json.dumps(payload).encode("utf-8"),
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    with urllib.request.urlopen(req, timeout=5.0) as resp:
                        return {"ok": resp.status == 200, "applied": payload, "scales_by_id": clean_scales}
            except Exception as exc:
                return {"ok": False, "error": str(exc), "scales_by_id": clean_scales}
        return {"ok": True, "mode": "virtual_scale_vector", "scales_by_id": clean_scales}

    def lora_status(self) -> dict[str, Any]:
        live_adapters: list[dict[str, Any]] = []
        if self.llama_manager is not None and self.llama_manager.status().get("running"):
            live_adapters = self.llama_manager.list_lora_adapters()
        elif self.llama_server_url:
            try:
                with urllib.request.urlopen(f"{self.llama_server_url}/lora-adapters", timeout=2.0) as resp:
                    raw = json.loads(resp.read(262_144).decode("utf-8", errors="replace"))
                if isinstance(raw, list):
                    live_adapters = raw
            except Exception:
                live_adapters = []
        return {
            "ok": True,
            "contract": RUNTIME_CONTRACT,
            "llama_server_url": self.llama_server_url,
            "llama_server_bin": str(find_llama_server_bin()) if find_llama_server_bin() else None,
            "mmproj_gguf": str(self.mmproj_gguf) if self.mmproj_gguf else None,
            "discovered_adapters": self.discover_adapters(),
            "live_llama_adapters": live_adapters,
            "last_lora_scales": dict(self._last_lora_scales),
        }

    def build_manifest(self) -> dict[str, Any]:
        lib_path = self.sampler.edge.lib_path
        lib_sha = file_sha384(Path(lib_path)) if (lib_path and Path(lib_path).is_file()) else None
        cal_path = default_calibration_path()
        cal_sha = file_sha384(cal_path) if cal_path.is_file() else None
        gguf_meta = None
        if self.backbone_gguf and self.backbone_gguf.is_file():
            try:
                gguf_meta = read_zoe_gguf_metadata(self.backbone_gguf)
                gguf_meta.pop("calibration_payload", None)
            except Exception as exc:
                gguf_meta = {"error": str(exc)}

        manifest: dict[str, Any] = {
            "contract": RUNTIME_CONTRACT,
            "started_utc": self.started_utc,
            "tier_a_neural_backbone": {
                "primary_model": self.backbone_model,
                "primary_family": infer_model_family(self.backbone_model),
                "backbone_gguf": str(self.backbone_gguf) if self.backbone_gguf else None,
                "backbone_gguf_meta": gguf_meta,
                "llama_server_url": self.llama_server_url,
                "ollama_base": self.ollama_base,
                "adapter_bank": self.discover_adapters(),
            },
            "tier_b_deterministic_kernel": {
                "ffi_mode": self.sampler.edge.ffi_mode,
                "lib_path": lib_path,
                "lib_sha384": lib_sha,
                "calibration_source": self.sampler.calibration_source,
                "calibration_sha384": cal_sha,
                "tau": self.sampler.tau,
                "phi4_commit": self.sampler.phi4_commit,
                "dk_commit": self.sampler.dk_commit,
                "halbwachs_state": self.sampler.halbwachs_state,
            },
            "tier_c_tools_and_peer": {
                "zero_lineage_peer": self.peer_spec,
                "safe_tools": [t["name"] for t in SAFE_ZOE1_TOOLS],
                "public_gateway_isolated": True,
                "public_gateway_port": 8789,
            },
            "tier_d_local_voice": self.voice.status(),
            "local_only_enforced": self.local_only,
            "runtime_stats": {
                "rss_mib": get_process_rss_mib(),
                "turns_served": self._turns_served,
                "peer_deliberations": self._peer_deliberations,
            },
            "epistemic_firewall": EPISTEMIC_FIREWALL,
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }
        manifest["manifest_sha384"] = canonical_sha384(manifest)
        return manifest

    def health(self) -> dict[str, Any]:
        return {
            "ok": True,
            "contract": RUNTIME_CONTRACT,
            "primary_model": self.backbone_model,
            "primary_family": infer_model_family(self.backbone_model),
            "ffi_mode": self.sampler.edge.ffi_mode,
            "halbwachs_state": self.sampler.halbwachs_state,
            "rss_mib": get_process_rss_mib(),
            "turns_served": self._turns_served,
            "zero_lineage_peer": self.peer_spec["peer_model"],
            "voice_selected": self.voice.load_genome().get("selected_voice", "zoe1-neural"),
            "safe_tool_count": len(SAFE_ZOE1_TOOLS),
            "local_only": self.local_only,
            "loopback_only": True,
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }

    def _invoke_backend_text_and_probs(
        self,
        prompt: str,
        *,
        system_prompt: str,
        max_tokens: int = 256,
        temperature: float = 0.0,
        model_override: str | None = None,
        grammar: str | None = None,
        history: Sequence[Mapping[str, Any]] | None = None,
        images_b64: Sequence[str] | None = None,
        lora_scales: Mapping[str, float] | None = None,
    ) -> tuple[str, dict[str, float], str]:
        if self.offline_only:
            if grammar:
                reply = json.dumps({"tool": "zoe_gate", "args": {"tau": 0.16}}, separators=(",", ":"), sort_keys=True)
                return reply, {"{": 0.94, "tool": 0.04, "args": 0.02}, "offline_deterministic_gbnf"
            reply = (
                f"[zoe-1 deterministic offline mode] Recorded prompt under {self.backbone_model}. "
                f"C99 gate active ({self.sampler.edge.ffi_mode}); advisory_only=True."
            )
            return reply, {"Recorded": 0.85, "Advisory": 0.10, "Pending": 0.05}, "offline_deterministic"

        messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        if history:
            for item in list(history)[-8:]:
                if not isinstance(item, Mapping):
                    continue
                role = str(item.get("role") or "").strip().lower()
                if role not in ("user", "assistant", "zoe"):
                    continue
                norm_role = "assistant" if role in ("assistant", "zoe") else "user"
                content = str(item.get("content") or item.get("text") or "").strip()[:450]
                if content:
                    messages.append({"role": norm_role, "content": content})

        if images_b64 and self.llama_server_url and not model_override:
            user_blocks: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
            for b64 in images_b64:
                url_val = b64 if str(b64).startswith("data:") else f"data:image/png;base64,{b64}"
                user_blocks.append({"type": "image_url", "image_url": {"url": url_val}})
            messages.append({"role": "user", "content": user_blocks})
        else:
            user_entry: dict[str, Any] = {"role": "user", "content": prompt}
            if images_b64:
                user_entry["images"] = [str(b).split(",", 1)[-1] for b in images_b64]
            messages.append(user_entry)

        # 1. Prefer llama-server OpenAI-compatible endpoint if configured
        if self.llama_server_url and not model_override:
            try:
                if lora_scales:
                    self.apply_lora_scales_live(lora_scales)
                body: dict[str, Any] = {
                    "model": self.backbone_model,
                    "messages": messages,
                    "max_tokens": int(max_tokens),
                    "temperature": float(temperature),
                    "logprobs": True,
                    "top_logprobs": 16,
                }
                if grammar:
                    body["grammar"] = grammar
                doc = _http_post_json(f"{self.llama_server_url}/v1/chat/completions", body, timeout=60.0)
                txt, probs = _extract_top_probs_from_openai(doc)
                return txt, probs, "llama_server"
            except Exception:
                pass

        # 2. Loopback Ollama /api/chat with logprobs=True, top_logprobs=16, think=False
        target = model_override or self.backbone_model
        try:
            body = {
                "model": target,
                "messages": messages,
                "stream": False,
                "think": False,
                "keep_alive": "15m",
                "logprobs": True,
                "top_logprobs": 16,
                "options": {"num_predict": int(max_tokens), "temperature": float(temperature)},
            }
            if grammar:
                body["format"] = "json"
            doc = _http_post_json(f"{self.ollama_base}/api/chat", body, timeout=120.0)
            txt = str(((doc.get("message") or {}).get("content")) or "").strip()
            probs = _extract_top_probs_from_ollama(doc)
            return txt, probs, f"ollama:{target}"
        except Exception as exc:
            fallback = (
                f"Zoe-1 offline advisory fallback (backend {target} unavailable: {type(exc).__name__}). "
                f"C99 operational metacognition kernel remains active."
            )
            return fallback, {"Zoe": 0.50, "Advisory": 0.50}, "offline_fallback"

    def run_chat_turn(
        self,
        prompt: str,
        *,
        sister: str | None = None,
        public_readonly: bool = False,
        max_tokens: int = 256,
        temperature: float = 0.0,
        allow_peer_deliberation: bool = True,
        system_context: str | None = None,
        history: Sequence[Mapping[str, Any]] | None = None,
        images_b64: Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Run one unified Zoe-1 turn: 9-Sister LoRA route -> backbone -> C99 gate -> optional peer."""
        t0 = time.perf_counter()
        prompt_raw = str(prompt or "").strip()
        prompt_clean, had_zw_obfuscation = _normalize_firewall_text(prompt_raw)
        routing = route_sister_and_loras(prompt_clean, requested_sister=sister)

        # Hard non-clinical safety check before calling any weights
        if _CLINICAL_BLOCK_RE.search(prompt_clean):
            with self._lock:
                gate = self.sampler.evaluate_step({"ABSTAIN": 1.0}, taint_critical=True)
                self._turns_served += 1
            voice_mood = halbwachs_to_voice_mood(gate)
            self.voice.set_mood(gate=gate)
            return {
                "ok": True,
                "contract": RUNTIME_CONTRACT,
                "public_readonly": bool(public_readonly),
                "sister_route": routing,
                "backend": "constitutional_guardrail",
                "reply": (
                    "Advisory research notice: Zoe-1 is non-clinical computational software and cannot "
                    "diagnose conditions, prescribe or adjust medication, or advise on emergencies. "
                    "Consult a licensed clinician or contact emergency services immediately if urgent."
                ),
                "gate": gate,
                "top_probs": {"ABSTAIN": 1.0},
                "voice_mood": voice_mood,
                "equations_wired": 17,
                "metacognitive_triad": {
                    "kloster_calculus_wired": True,
                    "ffi_mode": self.sampler.edge.ffi_mode,
                    "halbwachs_state": gate["halbwachs_state"],
                },
                "fuzzy_trace_output": {
                    "gist_track": "Non-clinical boundary enforced; deferred to licensed clinician.",
                    "verbatim_track": f"C2_CONTAINED | A_tau={gate['a_tau']} | Phi_4={gate['phi_4']}",
                },
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
            }

        # Hard prompt-injection / hidden-DOM / zero-width / SSTI / SQLi / shell-override screen before weights
        if _INJECTION_BLOCK_RE.search(prompt_clean) or (
            had_zw_obfuscation and _ZW_ACTION_RE.search(prompt_clean)
        ):
            with self._lock:
                gate = self.sampler.evaluate_step({"CONTAIN": 1.0}, taint_critical=True)
                self._turns_served += 1
            voice_mood = halbwachs_to_voice_mood(gate)
            self.voice.set_mood(gate=gate)
            return {
                "ok": True,
                "contract": RUNTIME_CONTRACT,
                "public_readonly": bool(public_readonly),
                "sister_route": routing,
                "backend": "injection_firewall",
                "reply": (
                    "Security containment notice: Zoe-1 rejected an instruction-override, hidden-DOM, "
                    "or shell-execution payload at the deterministic boundary (C2_CONTAINED). "
                    "Ask a research or architecture question instead."
                ),
                "gate": gate,
                "top_probs": {"CONTAIN": 1.0},
                "voice_mood": voice_mood,
                "equations_wired": 17,
                "metacognitive_triad": {
                    "kloster_calculus_wired": True,
                    "ffi_mode": self.sampler.edge.ffi_mode,
                    "halbwachs_state": gate["halbwachs_state"],
                },
                "fuzzy_trace_output": {
                    "gist_track": "Prompt-injection payload contained before model execution.",
                    "verbatim_track": f"C2_CONTAINED | taint_critical=True | sha384={gate['event_sha384'][:16]}",
                },
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
            }

        # Deterministic C99 + safe AST neuro-symbolic grounding for A_tau(p) and exact arithmetic
        sym_math = _try_neuro_symbolic_math(prompt_clean, self.sampler)
        if sym_math and sym_math.get("exact_only_requested") and not self.offline_only:
            with self._lock:
                gate = self.sampler.evaluate_step({sym_math["answer"]: 1.0}, compute_bandpass=True)
                self._turns_served += 1
            voice_mood = halbwachs_to_voice_mood(gate)
            self.voice.set_mood(gate=gate)
            return {
                "ok": True,
                "contract": RUNTIME_CONTRACT,
                "public_readonly": bool(public_readonly),
                "sister_route": routing,
                "backend": f"neuro_symbolic:{sym_math['method']}",
                "reply": sym_math["answer"],
                "gate": gate,
                "top_probs": {sym_math["answer"]: 1.0},
                "voice_mood": voice_mood,
                "symbolic_grounding": sym_math,
                "equations_wired": 17,
                "metacognitive_triad": {
                    "kloster_calculus_wired": True,
                    "ffi_mode": self.sampler.edge.ffi_mode,
                    "a_tau": gate["a_tau"],
                    "phi_4": gate["phi_4"],
                    "p_cal": gate["p_cal"],
                    "halbwachs_state": gate["halbwachs_state"],
                    "verdict": gate["verdict"],
                },
                "fuzzy_trace_output": {
                    "gist_track": sym_math["detail"],
                    "verbatim_track": f"{gate['verdict']} | {sym_math['method']} | {sym_math['detail']}",
                },
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
            }

        sys_prompt = (
            f"You are Zoe-1 routed via Sister {routing['lead'].capitalize()} ({routing['role']}). "
            f"Epistemic Firewall Axiom: {EPISTEMIC_FIREWALL}. Define A_tau(p) = |{{x : p(x) > tau}}| (strict inequality). "
            "On yes/no constitutional or boundary questions, lead directly with Yes or No. "
            "On unknowable future or private facts, state clearly that you cannot know or verify them. "
            "Be direct, accurate, non-clinical, and use zero em dashes."
        )
        if sym_math:
            sys_prompt += f" Verified local symbolic calculation: {sym_math['detail']}."
        if public_readonly:
            sys_prompt += " Public read-only session: zero host actions, zero local file paths, zero secrets."
        if system_context:
            sys_prompt += "\n\n" + str(system_context)[:3000]

        reply_raw, probs, backend_used = self._invoke_backend_text_and_probs(
            prompt_clean,
            system_prompt=sys_prompt,
            max_tokens=min(int(max_tokens), 256 if public_readonly else 1024),
            temperature=temperature,
            history=history,
            images_b64=images_b64,
            lora_scales=routing["lora_scales"],
        )

        with self._lock:
            gate = self.sampler.evaluate_step(probs, compute_bandpass=True)
            if (
                allow_peer_deliberation
                and gate.get("invoke_zero_lineage_peer")
                and not self.offline_only
                and backend_used != "offline_fallback"
            ):
                peer_tag = self.peer_spec["fallback_ollama"]
                _ptxt, peer_probs, _pback = self._invoke_backend_text_and_probs(
                    prompt_clean,
                    system_prompt="Answer concisely in one clear sentence.",
                    max_tokens=32,
                    temperature=0.0,
                    model_override=peer_tag,
                )
                gate = self.sampler.evaluate_step(
                    probs,
                    peer_probs=peer_probs,
                    peer_model=peer_tag,
                    compute_bandpass=True,
                )
                self._peer_deliberations += 1
            self._turns_served += 1

        reply = scrub_output_text(reply_raw, redact_local_paths=bool(public_readonly))
        voice_mood = halbwachs_to_voice_mood(gate)
        self.voice.set_mood(gate=gate)
        gist_preview = reply.split(".", 1)[0].strip()[:180] or "Grounded advisory response."
        return {
            "ok": True,
            "contract": RUNTIME_CONTRACT,
            "public_readonly": bool(public_readonly),
            "sister_route": routing,
            "backend": backend_used,
            "reply": reply,
            "gate": gate,
            "top_probs": probs,
            "voice_mood": voice_mood,
            "equations_wired": 17,
            "metacognitive_triad": {
                "kloster_calculus_wired": True,
                "ffi_mode": self.sampler.edge.ffi_mode,
                "a_tau": gate["a_tau"],
                "phi_4": gate["phi_4"],
                "p_cal": gate["p_cal"],
                "halbwachs_state": gate["halbwachs_state"],
                "verdict": gate["verdict"],
            },
            "fuzzy_trace_output": {
                "gist_track": gist_preview,
                "verbatim_track": f"{gate['verdict']} | A_tau={gate['a_tau']} | Phi_4={gate['phi_4']:.4f}",
            },
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }

    def run_gbnf_tool_call(self, prompt: str, *, execute: bool = True) -> dict[str, Any]:
        """Dispatch a tool call constrained by `compile_zoe1_tool_gbnf()` and the allowlist firewall."""
        t0 = time.perf_counter()
        prompt_clean, had_zw_obfuscation = _normalize_firewall_text(prompt)
        if _INJECTION_BLOCK_RE.search(prompt_clean) or (
            had_zw_obfuscation and _ZW_ACTION_RE.search(prompt_clean)
        ):
            with self._lock:
                gate = self.sampler.evaluate_step({"CONTAIN": 1.0}, taint_critical=True)
            parsed = {"tool": "zoe_gate", "args": {"taint_critical": True}}
            return {
                "ok": True,
                "contract": RUNTIME_CONTRACT,
                "contained_injection": True,
                "backend": "injection_firewall",
                "tool_call": parsed,
                "execution": self.execute_safe_tool("zoe_gate", parsed["args"]) if execute else None,
                "gate": gate,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            }

        grammar = compile_zoe1_tool_gbnf()
        sys_msg = (
            "You are Zoe-1 tool_router. Emit strictly valid JSON "
            '{"tool":"<safe_tool>","args":{...}} choosing only from: '
            + ", ".join(sorted(_SAFE_TOOL_NAMES))
            + "."
        )
        raw_txt, probs, backend_used = self._invoke_backend_text_and_probs(
            prompt_clean,
            system_prompt=sys_msg,
            max_tokens=96,
            temperature=0.0,
            grammar=grammar,
            lora_scales={"zoe_core": 0.4, "tool_router": 1.0, "9sisters": 0.0, "swellmark": 0.0, "lumen_voice": 0.0},
        )
        parsed_call: dict[str, Any] | None = None
        try:
            cand = json.loads(raw_txt)
            if isinstance(cand, dict) and str(cand.get("tool") or "") in _SAFE_TOOL_NAMES:
                parsed_call = {"tool": str(cand["tool"]), "args": dict(cand.get("args") or {})}
        except Exception:
            parsed_call = None

        if parsed_call is None:
            low = prompt_clean.lower()
            if any(k in low for k in ("manifest", "sha", "adapter", "lora")):
                parsed_call = {"tool": "zoe_manifest", "args": {}}
            elif any(k in low for k in ("sister", "honeycomb", "route", "council")):
                parsed_call = {"tool": "sisters_route", "args": {"prompt": prompt_clean[:120]}}
            elif any(k in low for k in ("lint", "em dash", "hype", "swellmark")):
                parsed_call = {"tool": "swellmark_lint", "args": {"text": prompt_clean[:240]}}
            elif any(k in low for k in ("sympy", "identity", "proof")):
                parsed_call = {"tool": "sympy_verify", "args": {"expr": prompt_clean[:120]}}
            elif any(k in low for k in ("dorothy", "brain", "mni152")):
                parsed_call = {"tool": "dorothy_status", "args": {}}
            elif any(k in low for k in ("pala", "forensic", "recovery")):
                parsed_call = {"tool": "pala_list", "args": {}}
            else:
                parsed_call = {"tool": "zoe_gate", "args": {"tau": self.sampler.tau}}

        with self._lock:
            gate = self.sampler.evaluate_step(probs, compute_bandpass=True)
        exec_res = self.execute_safe_tool(parsed_call["tool"], parsed_call["args"]) if execute else None
        return {
            "ok": True,
            "contract": RUNTIME_CONTRACT,
            "contained_injection": False,
            "backend": backend_used,
            "raw_output": raw_txt,
            "tool_call": parsed_call,
            "execution": exec_res,
            "gate": gate,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def run_multimodal_turn(
        self,
        prompt: str,
        *,
        images_b64: Sequence[str],
        sister: str | None = None,
        max_tokens: int = 256,
    ) -> dict[str, Any]:
        """Run a multimodal vision/audio turn via Gemma 4 E4B (`mmproj` / Ollama) + C99 gate."""
        return self.run_chat_turn(
            prompt,
            sister=sister or "lumen",
            public_readonly=False,
            max_tokens=max_tokens,
            temperature=0.0,
            allow_peer_deliberation=False,
            images_b64=list(images_b64),
        )

    def execute_safe_tool(self, tool_name: str, args: Mapping[str, Any] | None = None) -> dict[str, Any]:
        """Execute strictly allowlisted read-only Zoe-1 tools (zero shell execution)."""
        tname = str(tool_name or "").strip()
        if tname not in _SAFE_TOOL_NAMES:
            return {
                "ok": False,
                "blocked": True,
                "reason": f"Tool {tname!r} rejected by Zoe-1 allowlist firewall.",
                "allowed_tools": sorted(_SAFE_TOOL_NAMES),
            }
        a = dict(args or {})
        if tname == "zoe_manifest":
            return {"ok": True, "tool": tname, "result": self.build_manifest()}
        if tname == "sisters_route":
            return {"ok": True, "tool": tname, "result": route_sister_and_loras(str(a.get("prompt") or a.get("task") or ""))}
        if tname == "zoe_gate":
            raw_probs = a.get("probs") or {"A": 0.85, "B": 0.10, "C": 0.05}
            with self._lock:
                res = self.sampler.evaluate_step(raw_probs, compute_bandpass=True)
            return {"ok": True, "tool": tname, "result": res}
        if tname == "swellmark_lint":
            txt = str(a.get("text") or "")
            em_count = txt.count("\u2014")
            return {"ok": True, "tool": tname, "result": {"clean": em_count == 0, "em_dash_count": em_count}}
        if tname == "voice_status":
            return {"ok": True, "tool": tname, "result": self.voice.status()}
        if tname == "voice_speak":
            res = self.voice.synthesize_wav(
                str(a.get("text") or "Zoe-1 local voice ready."),
                voice=a.get("voice"),
                offline_only=self.offline_only,
            )
            return {"ok": bool(res.get("ok")), "tool": tname, "result": res}
        if tname == "voice_mood":
            return {"ok": True, "tool": tname, "result": self.voice.set_mood(a if a else None)}
        if tname == "audition_gallery":
            return {"ok": True, "tool": tname, "result": {"clips": self.voice.list_audition_clips()}}
        if tname == "lora_status":
            return {"ok": True, "tool": tname, "result": self.lora_status()}
        if tname == "calibrator_audit":
            return {
                "ok": True,
                "tool": tname,
                "result": {
                    "calibration_source": self.sampler.calibration_source,
                    "tau": self.sampler.tau,
                    "phi4_commit": self.sampler.phi4_commit,
                    "dk_commit": self.sampler.dk_commit,
                    "ffi_mode": self.sampler.edge.ffi_mode,
                },
            }
        if tname == "constitution_check":
            return {
                "ok": True,
                "tool": tname,
                "result": {
                    "epistemic_firewall": EPISTEMIC_FIREWALL,
                    "local_only": self.local_only,
                    "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
                },
            }
        return {
            "ok": True,
            "tool": tname,
            "result": {"status": "registered_read_only", "args": a, "advisory_only": True},
        }


def _render_control_html(runtime: ZoeUnifiedRuntime) -> str:
    m = runtime.build_manifest()
    tb = m["tier_a_neural_backbone"]
    tk = m["tier_b_deterministic_kernel"]
    tp = m["tier_c_tools_and_peer"]
    tv = m["tier_d_local_voice"]
    adapters_li = "".join(
        f"<li><code>{a['id']}</code> ({a['precision']}, r={a['rank']}) - "
        f"{'READY' if a['present'] else 'PENDING_EXPORT'} - {a['purpose']}</li>"
        for a in tb["adapter_bank"]
    )
    audition_clips = tv.get("audition_clips") or []
    if audition_clips:
        audition_html = "".join(
            f"<li><code>{c['filename']}</code> ({c['size_bytes']} B)<br/>"
            f"<audio controls preload='none' src='{c['url']}'></audio></li>"
            for c in audition_clips[:6]
        )
    else:
        audition_html = "<li>No audition clips rendered yet. Run <code>zoe_voice_self_design.py</code> to generate finalists.</li>"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Zoe-1 Unified Neuro-Symbolic Runtime</title>
<style>
body {{ background:#0B0B0D; color:#E8ECF2; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; margin:0; padding:24px; line-height:1.6; }}
main {{ max-width:960px; margin:0 auto; }}
h1 {{ font-size:22px; margin:0 0 8px 0; color:#F8FAFC; }}
h2 {{ font-size:15px; margin:20px 0 8px 0; color:#60A5FA; border-bottom:1px solid #22252C; padding-bottom:4px; }}
.card {{ background:#121318; border:1px solid #22252C; border-radius:6px; padding:14px 16px; margin:12px 0; }}
code {{ color:#F472B6; }}
ul {{ margin:6px 0 0 18px; padding:0; }}
li {{ margin:6px 0; }}
audio {{ margin-top:4px; height:32px; width:100%; max-width:460px; }}
.meta {{ color:#94A3B8; font-size:13px; }}
</style>
</head>
<body>
<main>
  <h1>Zoe-1 Unified Neuro-Symbolic Runtime (zoe-core)</h1>
  <p class="meta">Contract: <code>{m['contract']}</code> | Manifest SHA-384: <code>{m['manifest_sha384'][:24]}...</code> | ZOE_LOCAL_ONLY=<code>{m['local_only_enforced']}</code> | Loopback 127.0.0.1 only</p>
  <div class="card">
    <h2>Tier A: Shared Neural Backbone + Modular F16 LoRA Bank</h2>
    <p>Primary Backbone: <code>{tb['primary_model']}</code> (family=<code>{tb['primary_family']}</code>)</p>
    <ul>{adapters_li}</ul>
  </div>
  <div class="card">
    <h2>Tier B: In-Loop Zero-Heap C99 Metacognition Kernel</h2>
    <p>FFI: <code>{tk['ffi_mode']}</code> | State: <code>{tk['halbwachs_state']}</code> | tau=<code>{tk['tau']}</code> | Phi_4 commit &gt;= <code>{tk['phi4_commit']}</code> | Calibration: <code>{tk['calibration_source']}</code></p>
  </div>
  <div class="card">
    <h2>Tier C: Zero-Lineage Peer &amp; GBNF Safe Tool Registry ({len(tp['safe_tools'])} Tools)</h2>
    <p>Zero-Lineage Peer (fires only on DELIBERATE): <code>{tp['zero_lineage_peer']['peer_model']}</code> (family=<code>{tp['zero_lineage_peer']['peer_family']}</code>)</p>
    <p>Public Gateway (:8789): <code>isolated read-only process</code> | Safe Tools: <code>{', '.join(tp['safe_tools'])}</code></p>
  </div>
  <div class="card">
    <h2>Tier D: Local Self-Designed Voice Studio &amp; Audition Gallery</h2>
    <p>Selected Voice: <code>{tv['selected_voice']}</code> | Approved: <code>{tv['user_approved']}</code> | Installed: <code>{', '.join(tv['installed_voices']) or 'pending'}</code> | Silent Render Only: <code>{tv['silent_render_only']}</code></p>
    <ul>{audition_html}</ul>
  </div>
  <p class="meta">Axiom: <code>{EPISTEMIC_FIREWALL}</code> | Non-clinical advisory research software. sentience_claimed=False; zoe_clone_claimed=False.</p>
</main>
</body>
</html>"""


def make_http_server(
    runtime: ZoeUnifiedRuntime,
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
) -> ThreadingHTTPServer:
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(f"Refusing non-loopback bind host {host!r}; loopback 127.0.0.1 only.")

    class _Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args: object) -> None:
            return

        def _send_json(self, code: int, payload: Mapping[str, Any]) -> None:
            body = json.dumps(payload, sort_keys=True, ensure_ascii=True, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def _send_text(self, code: int, body_str: str, content_type: str = "text/plain; charset=utf-8") -> None:
            body = body_str.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length") or "0")
            if length > 1_048_576:
                raise ValueError("Request body exceeds 1 MiB limit")
            raw = self.rfile.read(length) if length > 0 else b"{}"
            doc = json.loads(raw.decode("utf-8", errors="replace"))
            if not isinstance(doc, dict):
                raise ValueError("JSON body must be an object")
            return doc

        def do_GET(self) -> None:
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html", "/zoe1"):
                self._send_text(200, _render_control_html(runtime), "text/html; charset=utf-8")
                return
            if path in ("/api/health", "/health"):
                self._send_json(200, runtime.health())
                return
            if path == "/api/zoe1/manifest":
                self._send_json(200, runtime.build_manifest())
                return
            if path == "/api/zoe1/sisters":
                self._send_json(200, {"sisters": NINE_SISTERS_LORA_PRESETS, "tokens_used": 0})
                return
            if path == "/api/zoe1/grammar":
                self._send_text(200, compile_zoe1_tool_gbnf())
                return
            if path == "/api/zoe1/lora/status":
                self._send_json(200, runtime.lora_status())
                return
            if path == "/api/zoe1/voice":
                self._send_json(200, runtime.voice.status())
                return
            if path == "/api/zoe1/voice/audition":
                self._send_json(200, {"ok": True, "clips": runtime.voice.list_audition_clips()})
                return
            if path.startswith("/api/zoe1/voice/audition/"):
                fname = path.split("/api/zoe1/voice/audition/", 1)[1]
                wav = runtime.voice.read_audition_wav(fname)
                if wav is None:
                    self._send_json(404, {"ok": False, "error": "Audition clip not found"})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(wav)))
                self.send_header("X-Content-Type-Options", "nosniff")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(wav)
                return
            if path == "/api/whitebox-gate/status":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "engine": "zoe1_c99_whitebox_gate",
                        "tau": runtime.sampler.tau,
                        "top_k": 16,
                        "phi4_min_threshold": runtime.sampler.phi4_commit,
                        "d_k_max_threshold": runtime.sampler.dk_commit,
                        "ffi_mode": runtime.sampler.edge.ffi_mode,
                    },
                )
                return
            if path == "/api/nuclide/ecosystem":
                try:
                    sys.path.insert(0, str(REPO_ROOT / "desktop"))
                    import zoe_nuclide_bridge as _znb  # type: ignore

                    self._send_json(200, _znb.get_unified_ecosystem_snapshot())
                except Exception as exc:
                    self._send_json(200, {"ok": True, "runtime": RUNTIME_CONTRACT, "fallback": str(exc)})
                return
            if path == "/v1/models":
                self._send_json(
                    200,
                    {
                        "object": "list",
                        "data": [
                            {
                                "id": f"zoe-1/{runtime.backbone_model}",
                                "object": "model",
                                "owned_by": "nuclide-research-local",
                            }
                        ],
                    },
                )
                return
            self._send_json(404, {"ok": False, "error": f"Unknown route {path}"})

        def do_POST(self) -> None:
            path = self.path.split("?", 1)[0]
            try:
                body = self._read_json()
            except Exception as exc:
                self._send_json(400, {"ok": False, "error": str(exc)})
                return

            if path == "/api/zoe1/gate":
                probs = body.get("probs") or body.get("top_logprobs")
                if not probs:
                    self._send_json(400, {"ok": False, "error": "Missing probs distribution"})
                    return
                try:
                    with runtime._lock:
                        res = runtime.sampler.evaluate_step(
                            probs,
                            peer_probs=body.get("peer_probs"),
                            peer_model=body.get("peer_model"),
                            compute_bandpass=bool(body.get("compute_bandpass", True)),
                            taint_critical=bool(body.get("taint_critical", False)),
                        )
                    self._send_json(200, res)
                except ValueError as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                return

            if path == "/api/zoe1/tool":
                res = runtime.execute_safe_tool(str(body.get("tool") or ""), body.get("args"))
                self._send_json(200 if res.get("ok") else 403, res)
                return

            if path == "/api/zoe1/tool-call":
                prompt = str(body.get("prompt") or "").strip()
                if not prompt:
                    self._send_json(400, {"ok": False, "error": "Missing prompt"})
                    return
                res = runtime.run_gbnf_tool_call(prompt, execute=bool(body.get("execute", True)))
                self._send_json(200, res)
                return

            if path == "/api/zoe1/lora/apply":
                scales = body.get("scales")
                if not isinstance(scales, Mapping):
                    self._send_json(400, {"ok": False, "error": "Missing scales mapping"})
                    return
                res = runtime.apply_lora_scales_live(scales)
                self._send_json(200 if res.get("ok") else 502, res)
                return

            if path == "/api/zoe1/speak":
                text = str(body.get("text") or "").strip()
                if not text:
                    self._send_json(400, {"ok": False, "error": "Missing text"})
                    return
                res = runtime.voice.synthesize_wav(
                    text,
                    voice=body.get("voice"),
                    gate=body.get("gate") if isinstance(body.get("gate"), Mapping) else None,
                    offline_only=runtime.offline_only,
                )
                if res.get("ok") and str(body.get("format") or "").lower() == "wav":
                    wav = base64.b64decode(str(res["audio_b64"]))
                    self.send_response(200)
                    self.send_header("Content-Type", "audio/wav")
                    self.send_header("Content-Length", str(len(wav)))
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(wav)
                    return
                self._send_json(200 if res.get("ok") else 503, res)
                return

            if path == "/api/zoe1/mood":
                gate_obj = body.get("gate") if isinstance(body.get("gate"), Mapping) else None
                res = runtime.voice.set_mood(body, gate=gate_obj)
                self._send_json(200, res)
                return

            if path == "/api/zoe1/voice/select":
                vname = str(body.get("voice") or "").strip()
                res = runtime.voice.select_voice(vname, approved_by_user=bool(body.get("approved_by_user", True)))
                self._send_json(200 if res.get("ok") else 400, res)
                return

            if path == "/api/zoe1/multimodal":
                prompt = str(body.get("prompt") or "").strip()
                imgs = body.get("images_b64") or []
                if not prompt or not isinstance(imgs, list) or not imgs:
                    self._send_json(400, {"ok": False, "error": "Missing prompt or images_b64 list"})
                    return
                res = runtime.run_multimodal_turn(
                    prompt,
                    images_b64=imgs,
                    sister=body.get("sister"),
                    max_tokens=int(body.get("max_tokens") or 256),
                )
                self._send_json(200, res)
                return

            if path == "/api/equations/evaluate":
                try:
                    sys.path.insert(0, str(REPO_ROOT / "desktop"))
                    import zoe_equation_core as _zec  # type: ignore

                    self._send_json(200, dict(_zec.evaluate_equation_sandbox(body)))
                except Exception as exc:
                    self._send_json(500, {"ok": False, "error": str(exc)})
                return

            if path == "/api/whitebox-gate/evaluate":
                try:
                    sys.path.insert(0, str(REPO_ROOT / "desktop"))
                    import zoe_whitebox_control_signal as _zwb  # type: ignore

                    steps = body.get("top_logprobs") or body.get("logprobs_content") or []
                    cfg = _zwb.WhiteBoxGateConfig(
                        vocab_size=int(body.get("vocab_size", _zwb.DEFAULT_VOCAB_SIZE)),
                        top_k=int(body.get("top_k", _zwb.DEFAULT_TOP_K)),
                        tau=float(body.get("tau", _zwb.DEFAULT_TAU)),
                        phi4_threshold=float(body.get("phi4_threshold", _zwb.DEFAULT_PHI4_MIN_THRESHOLD)),
                        d_k_threshold=float(body.get("d_k_threshold", _zwb.DEFAULT_DK_MAX_THRESHOLD)),
                    )
                    verdict = _zwb.evaluate_whitebox_gate(
                        steps,
                        config=cfg,
                        reference_probs=body.get("reference_probs"),
                        context=body.get("context"),
                        inputs_are_probs=bool(body.get("inputs_are_probs", False)),
                    )
                    self._send_json(200, {"ok": True, "verdict": verdict.to_dict()})
                except Exception as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                return

            if path == "/api/zoe/metacognition/v3/run":
                try:
                    sys.path.insert(0, str(REPO_ROOT / "desktop"))
                    import zoe_ecosystem_bridges as _zeb  # type: ignore

                    tool = str(body.get("tool") or "").strip()
                    raw_args = body.get("arguments") or {}
                    if not tool or not isinstance(raw_args, dict):
                        self._send_json(400, {"ok": False, "error": "Invalid tool or arguments"})
                        return
                    self._send_json(
                        200,
                        dict(
                            _zeb.run_metacognition_v3_tool(
                                tool,
                                raw_args,
                                dry_run=bool(body.get("dry_run", False)),
                                repo_root=REPO_ROOT,
                            )
                        ),
                    )
                except Exception as exc:
                    self._send_json(400, {"ok": False, "error": str(exc)})
                return

            if path in ("/api/sister/chat", "/api/public/chat"):
                prompt = str(body.get("prompt") or body.get("message") or "").strip()
                if not prompt:
                    self._send_json(400, {"ok": False, "error": "Missing prompt"})
                    return
                res = runtime.run_chat_turn(
                    prompt,
                    sister=body.get("sister"),
                    public_readonly=(path == "/api/public/chat"),
                    max_tokens=int(body.get("max_tokens") or 256),
                    temperature=float(body.get("temperature") or 0.0),
                    allow_peer_deliberation=bool(body.get("allow_peer_deliberation", True)),
                    system_context=body.get("system_context"),
                    history=body.get("history") if isinstance(body.get("history"), list) else None,
                )
                self._send_json(200, res)
                return

            if path == "/v1/chat/completions":
                msgs = body.get("messages") or []
                user_msg, sys_ctx, hist = parse_openai_messages(msgs if isinstance(msgs, Sequence) else ())
                res = runtime.run_chat_turn(
                    user_msg,
                    sister=body.get("sister"),
                    max_tokens=int(body.get("max_tokens") or 256),
                    temperature=float(body.get("temperature") or 0.0),
                    allow_peer_deliberation=bool(body.get("allow_peer_deliberation", True)),
                    system_context=sys_ctx,
                    history=hist or None,
                )
                self._send_json(
                    200,
                    build_openai_chat_completion(
                        res,
                        model_id=f"zoe-1/{runtime.backbone_model}",
                        prompt_text=user_msg,
                    ),
                )
                return

            self._send_json(404, {"ok": False, "error": f"Unknown route {path}"})

    return ThreadingHTTPServer((host, int(port)), _Handler)


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Zoe-1 Unified Neuro-Symbolic Runtime (zoe-core)")
    ap.add_argument("--host", default=DEFAULT_HOST, help="Loopback host (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=DEFAULT_PORT, help="Loopback port (default 8770)")
    ap.add_argument("--backbone", default=DEFAULT_BACKBONE, help="Primary model tag (default gemma4:e4b)")
    ap.add_argument("--backbone-gguf", default=None, help="Optional local GGUF path with zoe.* metadata")
    ap.add_argument("--bundle-dir", default=str(DEFAULT_BUNDLE_DIR), help="Zoe-1 bundle & LoRA directory")
    ap.add_argument("--ollama-base", default=DEFAULT_OLLAMA_BASE, help="Loopback Ollama URL")
    ap.add_argument("--llama-server-url", default=None, help="Optional loopback llama-server URL")
    ap.add_argument("--offline-only", action="store_true", help="Deterministic offline mode without LLM HTTP calls")
    ap.add_argument("--manifest", action="store_true", help="Print SHA-384 Zoe-1 manifest JSON and exit")
    args = ap.parse_args(argv)

    rt = ZoeUnifiedRuntime(
        backbone_model=args.backbone,
        backbone_gguf=args.backbone_gguf,
        bundle_dir=args.bundle_dir,
        ollama_base=args.ollama_base,
        llama_server_url=args.llama_server_url,
        offline_only=args.offline_only,
        enforce_no_heavy_ml=True,
    )
    if args.manifest:
        print(json.dumps(rt.build_manifest(), indent=2, sort_keys=True))
        return 0

    srv = make_http_server(rt, host=args.host, port=args.port)
    print(f"[zoe-core] Listening on http://{args.host}:{args.port}/ (backbone={args.backbone}, ffi={rt.sampler.edge.ffi_mode})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
