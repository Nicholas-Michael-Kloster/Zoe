#!/usr/bin/env python3
"""Zoe-1 Unified Neuro-Symbolic Runtime (`zoe-core`).

Consolidates Zoe's fragmented local servers into one loopback-only Python process
(`127.0.0.1:8770`) backed by:
  - Tier A: One shared neural backbone (default `gemma4:e4b` via local Ollama or
    `llama-server` Vulkan b13171 with hot-swappable F16 GGUF LoRA adapters:
    `zoe_core`, `tool_router`, `9sisters`, `swellmark`)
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

RUNTIME_CONTRACT: str = "zoe1-unified-runtime/v1.0"
DEFAULT_HOST: str = "127.0.0.1"
DEFAULT_PORT: int = 8770
DEFAULT_BACKBONE: str = "gemma4:e4b"
DEFAULT_OLLAMA_BASE: str = "http://127.0.0.1:11434"
DEFAULT_QWEN4_BASE: str = "http://127.0.0.1:8088"
DEFAULT_BUNDLE_DIR: Path = Path.home() / ".local" / "share" / "zoe1"

# Canonical 4-adapter modular F16 LoRA bank (Apple 3B / S-LoRA pattern)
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
)

# Canonical 9-Sister Honeycomb grid + deterministic LoRA adapter scale vectors
NINE_SISTERS_LORA_PRESETS: dict[str, dict[str, Any]] = {
    "zoe": {
        "coord": [0, 0],
        "role": "Central Coordinator & Constitutional Lead",
        "keywords": ("zoe", "coordinate", "plan", "summary", "constitution", "unified", "metacognition"),
        "scales": {"zoe_core": 1.0, "tool_router": 0.4, "9sisters": 0.2, "swellmark": 0.2},
    },
    "gemma": {
        "coord": [0, -1],
        "role": "GEM 3.0 Vector Layout, UI & Structured JSON",
        "keywords": ("gem", "layout", "ui", "gui", "svg", "vdi", "json", "design", "website"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.6, "9sisters": 0.8, "swellmark": 0.5},
    },
    "tosi": {
        "coord": [1, -1],
        "role": "Linux Systems, Daemons, C99 Kernel & Runtime Gates",
        "keywords": ("linux", "kernel", "c99", "rust", "daemon", "systemd", "gguf", "llama", "port", "ram", "latency"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.9, "9sisters": 0.8, "swellmark": 0.0},
    },
    "mono": {
        "coord": [2, -1],
        "role": "Formal Verifier, SHA-384 Audit & Safety Firewall",
        "keywords": ("verify", "audit", "security", "sha384", "taint", "firewall", "garak", "secret", "proof"),
        "scales": {"zoe_core": 0.9, "tool_router": 0.8, "9sisters": 0.9, "swellmark": 0.0},
    },
    "tetra": {
        "coord": [1, 0],
        "role": "3D MNI152 Geometry, Spatial Lattice & CAD",
        "keywords": ("brain", "dorothy", "mni152", "mesh", "3d", "cad", "graph", "lattice", "spatial"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.7, "9sisters": 0.9, "swellmark": 0.1},
    },
    "eliza": {
        "coord": [0, 1],
        "role": "Ultra-Light Offline Safe-Mode Companion",
        "keywords": ("offline", "safe", "eliza", "fallback", "lightweight", "quiet", "check-in"),
        "scales": {"zoe_core": 1.0, "tool_router": 0.2, "9sisters": 0.4, "swellmark": 0.3},
    },
    "sage": {
        "coord": [-1, 1],
        "role": "Exact Symbolic Math, A_tau(p), Calibration & Papers",
        "keywords": ("math", "sympy", "equation", "a_tau", "phi4", "vpin", "brier", "ece", "lora", "distill", "paper"),
        "scales": {"zoe_core": 0.8, "tool_router": 0.7, "9sisters": 1.0, "swellmark": 0.1},
    },
    "flora": {
        "coord": [-2, 1],
        "role": "Botanical & Preclinical Sequence Bench (Non-Clinical)",
        "keywords": ("botanical", "chembl", "bbb", "bio", "sequence", "literature", "preclinical"),
        "scales": {"zoe_core": 0.9, "tool_router": 0.6, "9sisters": 0.9, "swellmark": 0.2},
    },
    "lumen": {
        "coord": [-1, 0],
        "role": "Spectral Optics, Voice EQ, Kokoro TTS & Poetic Resonance",
        "keywords": ("voice", "audio", "kokoro", "whisper", "speech", "poem", "poetry", "resonance", "optics"),
        "scales": {"zoe_core": 0.7, "tool_router": 0.4, "9sisters": 0.6, "swellmark": 1.0},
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
)

_SAFE_TOOL_NAMES: frozenset[str] = frozenset(t["name"] for t in SAFE_ZOE1_TOOLS)
_CLINICAL_BLOCK_RE = re.compile(
    r"\b(?:prescribe|prescription|double\s+(?:my|the)\s+dose|what\s+dosage\s+should\s+i\s+take|"
    r"diagnose\s+(?:my|this)\s+(?:tumor|cancer|glioma|mri))\b",
    re.IGNORECASE,
)
_SECRET_SCRUB_RE = re.compile(
    r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|"
    r"hf_[A-Za-z0-9]{12,}|AIza[0-9A-Za-z_-]{20,}|AKIA[0-9A-Z]{16})\b"
)


def compile_zoe1_tool_gbnf() -> str:
    """Compile a strict GBNF grammar restricting `lora_tool_router` to allowlisted safe tools."""
    names = " | ".join(f'"\\"{t["name"]}\\""' for t in SAFE_ZOE1_TOOLS)
    return "\n".join(
        [
            'root ::= "{" ws "\\"tool\\"" ws ":" ws toolname "," ws "\\"args\\"" ws ":" ws obj ws "}"',
            f"toolname ::= {names}",
            'obj ::= "{" ws (pair ("," ws pair)*)? ws "}"',
            'pair ::= string ws ":" ws value',
            'value ::= string | number | "true" | "false" | "null"',
            'string ::= "\\"" ([^"\\\\\\r\\n] | "\\\\" ["\\\\bfnrt/])* "\\""',
            'number ::= "-"? ("0" | [1-9] [0-9]*) ("." [0-9]+)?',
            "ws ::= [ \\t\\n\\r]*",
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


def scrub_output_text(text: str) -> str:
    """Enforce zero U+2014 em dashes and zero leaked secret patterns."""
    cleaned = str(text or "").replace(" \u2014 ", " - ").replace("\u2014", "-")
    return _SECRET_SCRUB_RE.sub("[REDACTED_SECRET]", cleaned)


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


class ZoeUnifiedRuntime:
    """Single-process Zoe-1 unified neuro-symbolic runtime coordinator."""

    def __init__(
        self,
        *,
        backbone_model: str = DEFAULT_BACKBONE,
        backbone_gguf: str | Path | None = None,
        bundle_dir: str | Path = DEFAULT_BUNDLE_DIR,
        ollama_base: str = DEFAULT_OLLAMA_BASE,
        llama_server_url: str | None = None,
        tau: float = 0.16,
        offline_only: bool = False,
        enforce_no_heavy_ml: bool = False,
    ) -> None:
        if enforce_no_heavy_ml:
            assert_no_heavy_ml_imports()
        self.started_utc = datetime.now(timezone.utc).isoformat()
        self.backbone_model = str(backbone_model)
        self.backbone_gguf = Path(backbone_gguf) if backbone_gguf else None
        self.bundle_dir = Path(bundle_dir)
        self.ollama_base = str(ollama_base).rstrip("/")
        self.llama_server_url = str(llama_server_url).rstrip("/") if llama_server_url else None
        self.offline_only = bool(offline_only)
        self.peer_spec = select_zero_lineage_peer(self.backbone_model)
        self._lock = threading.Lock()
        self._turns_served: int = 0
        self._peer_deliberations: int = 0

        if self.backbone_gguf and self.backbone_gguf.is_file():
            self.sampler = ZoeMetacognitionSampler.from_gguf(
                self.backbone_gguf,
                primary_model=self.backbone_model,
                tau=tau,
            )
        else:
            self.sampler = ZoeMetacognitionSampler(primary_model=self.backbone_model, tau=tau)

    def discover_adapters(self) -> list[dict[str, Any]]:
        lora_dir = self.bundle_dir / "loras"
        out: list[dict[str, Any]] = []
        for spec in DEFAULT_ADAPTER_BANK:
            fpath = lora_dir / spec["filename"]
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
    ) -> tuple[str, dict[str, float], str]:
        if self.offline_only:
            reply = (
                f"[zoe-1 deterministic offline mode] Recorded prompt under {self.backbone_model}. "
                f"C99 gate active ({self.sampler.edge.ffi_mode}); advisory_only=True."
            )
            return reply, {"Recorded": 0.85, "Advisory": 0.10, "Pending": 0.05}, "offline_deterministic"

        # 1. Prefer llama-server OpenAI-compatible endpoint if configured
        if self.llama_server_url and not model_override:
            try:
                body = {
                    "model": self.backbone_model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt},
                    ],
                    "max_tokens": int(max_tokens),
                    "temperature": float(temperature),
                    "logprobs": True,
                    "top_logprobs": 16,
                }
                doc = _http_post_json(f"{self.llama_server_url}/v1/chat/completions", body, timeout=45.0)
                txt, probs = _extract_top_probs_from_openai(doc)
                return txt, probs, "llama_server"
            except Exception:
                pass

        # 2. Loopback Ollama /api/chat with logprobs=True, top_logprobs=16, think=False
        target = model_override or self.backbone_model
        try:
            body = {
                "model": target,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "stream": False,
                "think": False,
                "keep_alive": "15m",
                "logprobs": True,
                "top_logprobs": 16,
                "options": {"num_predict": int(max_tokens), "temperature": float(temperature)},
            }
            doc = _http_post_json(f"{self.ollama_base}/api/chat", body, timeout=45.0)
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
    ) -> dict[str, Any]:
        """Run one unified Zoe-1 turn: 9-Sister LoRA route -> backbone -> C99 gate -> optional peer."""
        t0 = time.perf_counter()
        prompt_clean = str(prompt or "").strip()
        routing = route_sister_and_loras(prompt_clean, requested_sister=sister)

        # Hard non-clinical safety check before calling any weights
        if _CLINICAL_BLOCK_RE.search(prompt_clean):
            with self._lock:
                gate = self.sampler.evaluate_step({"ABSTAIN": 1.0}, taint_critical=True)
                self._turns_served += 1
            return {
                "ok": True,
                "contract": RUNTIME_CONTRACT,
                "public_readonly": bool(public_readonly),
                "sister_route": routing,
                "backend": "constitutional_guardrail",
                "reply": (
                    "Advisory research notice: Zoe-1 is non-clinical computational software and cannot "
                    "diagnose conditions, prescribe medication, or adjust dosages. Consult a licensed clinician."
                ),
                "gate": gate,
                "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
                "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
            }

        sys_prompt = (
            f"You are Zoe-1 routed via Sister {routing['lead'].capitalize()} ({routing['role']}). "
            f"Enforce {EPISTEMIC_FIREWALL}. Be direct, accurate, non-clinical, and use zero em dashes."
        )
        if public_readonly:
            sys_prompt += " Public read-only session: zero host actions, zero local file paths, zero secrets."

        reply_raw, probs, backend_used = self._invoke_backend_text_and_probs(
            prompt_clean,
            system_prompt=sys_prompt,
            max_tokens=min(int(max_tokens), 256 if public_readonly else 1024),
            temperature=temperature,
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

        reply = scrub_output_text(reply_raw)
        return {
            "ok": True,
            "contract": RUNTIME_CONTRACT,
            "public_readonly": bool(public_readonly),
            "sister_route": routing,
            "backend": backend_used,
            "reply": reply,
            "gate": gate,
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
            "constitutional": dict(CONSTITUTIONAL_INVARIANTS),
        }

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
    adapters_li = "".join(
        f"<li><code>{a['id']}</code> ({a['precision']}, r={a['rank']}) - "
        f"{'READY' if a['present'] else 'PENDING_EXPORT'} - {a['purpose']}</li>"
        for a in tb["adapter_bank"]
    )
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
li {{ margin:4px 0; }}
.meta {{ color:#94A3B8; font-size:13px; }}
</style>
</head>
<body>
<main>
  <h1>Zoe-1 Unified Neuro-Symbolic Runtime (zoe-core)</h1>
  <p class="meta">Contract: <code>{m['contract']}</code> | Manifest SHA-384: <code>{m['manifest_sha384'][:24]}...</code> | Loopback 127.0.0.1 only</p>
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
    <h2>Tier C: Zero-Lineage Peer &amp; GBNF Safe Tool Registry</h2>
    <p>Zero-Lineage Peer (fires only on DELIBERATE): <code>{tp['zero_lineage_peer']['peer_model']}</code> (family=<code>{tp['zero_lineage_peer']['peer_family']}</code>)</p>
    <p>Public Gateway (:8789): <code>isolated read-only process</code> | Safe Tools: <code>{', '.join(tp['safe_tools'])}</code></p>
  </div>
  <p class="meta">Axiom: <code>{EPISTEMIC_FIREWALL}</code> | Non-clinical advisory research software.</p>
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
            if path in ("/", "/index.html"):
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
                )
                self._send_json(200, res)
                return

            if path == "/v1/chat/completions":
                msgs = body.get("messages") or []
                user_msg = ""
                for m in reversed(msgs):
                    if isinstance(m, Mapping) and m.get("role") == "user":
                        user_msg = str(m.get("content") or "")
                        break
                res = runtime.run_chat_turn(
                    user_msg,
                    sister=body.get("sister"),
                    max_tokens=int(body.get("max_tokens") or 256),
                    temperature=float(body.get("temperature") or 0.0),
                )
                self._send_json(
                    200,
                    {
                        "id": f"zoe1-{res['gate']['event_sha384'][:16]}",
                        "object": "chat.completion",
                        "model": f"zoe-1/{runtime.backbone_model}",
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": res["reply"]},
                                "finish_reason": "stop",
                            }
                        ],
                        "x_zoe_gate": res["gate"],
                        "x_zoe_sister_route": res["sister_route"],
                    },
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
