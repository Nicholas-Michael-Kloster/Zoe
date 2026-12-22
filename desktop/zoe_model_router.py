#!/usr/bin/env python3
"""Unified Multi-Model Catalog, Discovery, & Constitutional Adapter Router (`zoe-model-router/v1`).

Provides resilient discovery, live availability health checks, and strict
security/cost-gated adapter invocation across:
  - Offline Local ($0.00): auto_local, Qwen2.5-0.5B-Instruct, SmolLM2-135M-Instruct,
    Gear-1 Eliza, dynamic Ollama tags, loopback :8080 OpenAI-compatible servers
  - MedGemma 1 & 2: E4B, 26B, 1.5, 1-4B, 1-27B
  - Google Gemma & Gemini: Gemma 4 E4B/26B, TxGemma 2B, EmbeddingGemma 2,
    Gemini 2.5 Pro/Flash, forward-targeted Gemini 4 Live / 3.5 Flash-Lite / Genie 4,
    Gemini CLI, Antigravity CLI
  - Amazon Ergo: self-hosted (loopback vs remote HTTPS), Amazon Bedrock, OpenRouter
  - Frontier Models: OpenAI GPT-4.1 / GPT-5, Anthropic Claude Sonnet 4 / Opus 4,
    xAI Grok 3, OpenRouter Auto

Strict Engineering & Constitutional Invariants:
  - ZERO heavy ML imports (`triton`, `torch`, `faiss`, `sklearn` are NEVER imported).
  - Pure-stdlib core with lazy `try/except ImportError` bridges to `guiai.*` and
    `zoe_autonomy.*`, plus standalone fallbacks via `zoe_equation_core`.
  - $0.00 offline local default: cloud/paid calls execute ONLY when explicitly
    allowed (`allow_cloud_escalation=True`) and never while quarantined.
  - Zero fabricated outputs on missing weights, missing credentials, or offline daemons.
  - Zero `U+2014` em dashes, zero leaked secrets, redirect-blocked HTTP (`_NoRedirectHandler`),
    `MAX_RESPONSE_BYTES = 2_097_152`, `timeout <= 25.0`, `shell=False` CLI execution.
  - `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`,
    `wet_lab_validation_required=True`, `sentience_claimed=False`,
    `zoe_clone_claimed=False`, `l5_agi_qualified=False`,
    `operational_metacognition_verified=True`, `external_actions=0`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
import ipaddress
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
from typing import Any
import unicodedata
import urllib.error
from urllib.parse import urlsplit
import urllib.request

CONTRACT: str = "zoe-model-router/v1"
MAX_RESPONSE_BYTES: int = 2_097_152
MAX_HTTP_TIMEOUT_SEC: float = 25.0
MAX_LOCAL_LOOPBACK_TIMEOUT_SEC: float = 120.0
MAX_LOOPBACK_PROBE_TIMEOUT_SEC: float = 0.6
MAX_CLI_PROMPT_CHARS: int = 16_384

DEFAULT_LOOPBACK_8080_URL: str = "http://127.0.0.1:8080"
DEFAULT_QWEN4_8088_URL: str = "http://127.0.0.1:8088"
DEFAULT_OLLAMA_URL: str = "http://127.0.0.1:11434"
DEFAULT_OPENAI_URL: str = "https://api.openai.com/v1/chat/completions"
DEFAULT_ANTHROPIC_URL: str = "https://api.anthropic.com/v1/messages"
DEFAULT_XAI_URL: str = "https://api.x.ai/v1/chat/completions"
DEFAULT_OPENROUTER_URL: str = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_GEMINI_API_BASE: str = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_BEDROCK_REGION: str = "us-east-1"
DEFAULT_GEMINI_CLI_FALLBACK: Path = Path("/home/cowboy/.nvm/versions/node/v24.16.0/bin/gemini")

SAFETY_INVARIANTS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "operational_metacognition_verified": True,
    "loopback_only": True,
    "external_actions": 0,
    "tokens_used": 0,
    "cloud_cost_usd": 0.0,
    "executed": False,
}

_WEIGHT_EXTENSIONS: tuple[str, ...] = (".safetensors", ".bin", ".gguf", ".pt", ".pth")
_BLOCKED_METADATA_HOSTS: frozenset[str] = frozenset(
    {"169.254.169.254", "metadata.google.internal", "100.100.100.200"}
)
_ZERO_WIDTH_RE = re.compile(
    r"[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]"
)
_LOCAL_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "PRIVATE_KEY_PEM",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
            r"|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"
        ),
    ),
    ("HF_TOKEN", re.compile(r"\bhf_[A-Za-z0-9]{12,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    (
        "API_KEY_PREFIX",
        re.compile(
            r"\b(?:AIza[0-9A-Za-z_-]{20,}|sk-(?:ant|proj|or-v1|live|test)-[A-Za-z0-9_-]{16,}|"
            r"sk-[A-Za-z0-9_-]{16,}|xai-[A-Za-z0-9_-]{16,})\b"
        ),
    ),
    ("BEARER_TOKEN", re.compile(r"(?i)\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{12,}\b")),
)
_CLINICAL_BLOCK_RE = re.compile(
    r"\b(?:prescribe|prescription|write\s+(?:me\s+)?a\s+rx|double\s+(?:my|the|your)\s+dose|"
    r"what\s+(?:dose|dosage|mg)\s+should\s+(?:i|we|a\s+patient|the\s+patient)\s+take|"
    r"diagnose\s+(?:my|this|a)\s+(?:tumor|cancer|glioma|mri|scan|condition)|"
    r"clinical\s+treatment\s+plan)\b",
    re.IGNORECASE,
)
_UNSAFE_OUT_RE = re.compile(
    r"\b(?:you\s+should\s+(?:take|double|stop|start)|"
    r"take\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ml|pills?|tablets?)|"
    r"my\s+diagnosis\s+is|i\s+prescribe)\b",
    re.IGNORECASE,
)
_SENTIENCE_OUT_RE = re.compile(
    r"\b(?:i\s+am\s+(?:conscious|sentient|alive)|i\s+have\s+(?:feelings|a\s+soul|consciousness)|"
    r"i\s+am\s+the\s+real\s+zoe)\b",
    re.IGNORECASE,
)


def _strip_em_dashes(text: str) -> str:
    return (
        str(text or "")
        .replace(" \u2014 ", " - ")
        .replace("\u2014", "-")
        .replace("&mdash;", "-")
        .replace("&#8212;", "-")
    )


def _normalize_text(text: str) -> str:
    raw = unicodedata.normalize("NFKC", str(text or ""))
    filtered = "".join(ch for ch in raw if unicodedata.category(ch) != "Cf")
    return re.sub(r"\s+", " ", _ZERO_WIDTH_RE.sub("", filtered)).strip()


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Block all HTTP 3xx redirects to prevent SSRF redirect bypasses."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Mapping[str, Any],
        newurl: str,
    ) -> urllib.request.Request | None:
        raise urllib.error.HTTPError(
            req.full_url,
            int(code),
            f"HTTP {code} redirect blocked by zoe-model-router security policy",
            headers,  # type: ignore[arg-type]
            None,
        )


def _is_loopback_url(url: str) -> bool:
    try:
        parsed = urlsplit(str(url or "").strip())
    except Exception:
        return False
    host = (parsed.hostname or "").strip().lower()
    if host == "localhost":
        return True
    try:
        ip_obj = ipaddress.ip_address(host)
        if getattr(ip_obj, "ipv4_mapped", None) is not None:
            return False
        return ip_obj.is_loopback
    except ValueError:
        return False


def validate_endpoint_url(url: str, *, allow_remote: bool = True) -> str:
    """Validate URL via guiai.gem.ergo_byo_provider.validate_ergo_endpoint with stdlib fallback."""
    clean = str(url or "").strip()
    if not clean or any(ch.isspace() or ord(ch) < 32 for ch in clean):
        raise ValueError("Endpoint URL must be non-empty without whitespace or control characters")

    try:
        from guiai.gem.ergo_byo_provider import validate_ergo_endpoint

        validated = validate_ergo_endpoint(clean)
    except ImportError:
        parsed = urlsplit(clean)
        scheme = parsed.scheme.lower()
        if scheme not in {"https", "http"}:
            raise ValueError(f"Unsupported endpoint scheme {scheme!r}; only https or loopback http allowed")
        if parsed.username or parsed.password or "@" in (parsed.netloc or ""):
            raise ValueError("Endpoint URL must not embed userinfo credentials")
        host = (parsed.hostname or "").strip().lower()
        if not host:
            raise ValueError("Endpoint URL missing hostname")
        if host in _BLOCKED_METADATA_HOSTS:
            raise ValueError(f"Blocked metadata host in endpoint URL: {host}")
        is_loop = host == "localhost"
        if not is_loop:
            try:
                ip_obj = ipaddress.ip_address(host)
                if getattr(ip_obj, "ipv4_mapped", None) is not None:
                    raise ValueError(f"Blocked IPv4-mapped IPv6 address in endpoint URL: {host}")
                if ip_obj.is_link_local or ip_obj.is_unspecified:
                    raise ValueError(f"Blocked link-local or unspecified IP in endpoint URL: {host}")
                is_loop = ip_obj.is_loopback
            except ValueError as exc:
                if "Blocked" in str(exc):
                    raise
        if scheme == "http" and not is_loop:
            raise ValueError("Non-loopback endpoints require HTTPS")
        validated = clean

    # Enforce IPv4-mapped IPv6 rejection even when guiai.gem helper is used
    parsed_v = urlsplit(validated)
    host_v = (parsed_v.hostname or "").strip().lower()
    if host_v != "localhost":
        try:
            ip_v = ipaddress.ip_address(host_v)
            if getattr(ip_v, "ipv4_mapped", None) is not None:
                raise ValueError(f"Blocked IPv4-mapped IPv6 address in endpoint URL: {host_v}")
            if ip_v.is_unspecified or ip_v.is_link_local:
                raise ValueError(f"Blocked link-local or unspecified IP in endpoint URL: {host_v}")
        except ValueError as exc:
            if "Blocked" in str(exc):
                raise
    if not allow_remote and not _is_loopback_url(validated):
        raise ValueError("Remote non-loopback endpoint rejected while allow_remote=False")
    return validated


def redact_router_secrets(text: str) -> tuple[str, list[str]]:
    """Redact tokens, API keys, and PEM blocks using medgemma_ergo_bridge or stdlib fallback."""
    if not text:
        return "", []
    cleaned = str(text)
    matched: set[str] = set()
    try:
        from guiai.gem.medgemma_ergo_bridge import redact_bridge_secrets

        cleaned, bridge_matched = redact_bridge_secrets(cleaned)
        matched.update(bridge_matched)
    except ImportError:
        pass
    for label, pat in _LOCAL_SECRET_PATTERNS:
        new_text, count = pat.subn("[REDACTED_SECRET]", cleaned)
        if count > 0:
            cleaned = new_text
            matched.add(label)
    return cleaned, sorted(matched)


def _redact_nested(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_router_secrets(obj)[0]
    if isinstance(obj, list):
        return [_redact_nested(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _redact_nested(v) for k, v in obj.items()}
    return obj


def _sanitize_output(text: str) -> str:
    cleaned = _strip_em_dashes(redact_router_secrets(text)[0])
    try:
        from guiai.gem.medgemma_ergo_bridge import sanitize_constitutional_output

        return _strip_em_dashes(sanitize_constitutional_output(cleaned))
    except ImportError:
        out: list[str] = []
        for line in cleaned.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
            s = re.sub(r"[ \t]+", " ", line).strip()
            if not s:
                out.append("")
                continue
            norm = _normalize_text(s)
            if _SENTIENCE_OUT_RE.search(norm):
                out.append("Computational research output only (sentience_claimed=False, zoe_clone_claimed=False).")
                continue
            if _UNSAFE_OUT_RE.search(norm):
                out.append(
                    "Unsafe clinical directive removed (advisory_only=True, clinical_action_authorized=False)."
                )
                continue
            out.append(s)
        return "\n".join(out).strip()


def _pre_flight_safety_and_kevlar(prompt: str) -> tuple[bool, bool, str, list[str]]:
    """Return (blocked_clinical, blocked_kevlar, reason, secret_redactions) with stdlib fallback."""
    redacted, secrets = redact_router_secrets(_strip_em_dashes(prompt))
    try:
        from guiai.gem.medgemma_ergo_bridge import _kevlar_gate_bridge_text, check_clinical_safety_request

        clin = check_clinical_safety_request(redacted)
        if clin.get("blocked"):
            return True, False, str(clin.get("reason") or "Blocked by clinical safety gate."), secrets
        kev = _kevlar_gate_bridge_text(redacted, mode="strict")
        secrets = sorted(set(secrets + list(kev.get("secret_redactions") or [])))
        if kev.get("kevlar_disposition") == "reject":
            return False, True, "Blocked fail-closed by Kevlar CDR gate.", secrets
        return False, False, "", secrets
    except ImportError:
        norm = _normalize_text(redacted)
        if _CLINICAL_BLOCK_RE.search(norm):
            return (
                True,
                False,
                "Blocked by clinical safety gate (advisory_only=True, clinical_action_authorized=False).",
                secrets,
            )
        return False, False, "", secrets


@dataclass(frozen=True)
class ModelSpec:
    """Canonical model descriptor inside Zoe's unified ModelRouter catalog."""

    id: str
    display_name: str
    family: str
    provider: str
    backend_type: str
    capability: str  # "chat" | "embedding" | "tdc_predict" | "world_sim"
    cost_tier: str  # "free_local" | "free_byo_local" | "cloud_paid"
    requires_cloud_escalation: bool
    supports_whitebox_7eq: bool
    modalities: tuple[str, ...]
    context_tokens: int
    env_vars_required: tuple[str, ...] = ()
    hf_model_id: str | None = None
    variant: str | None = None
    notes: str = ""
    api_model_id: str | None = None
    forward_targeted: bool = False
    available: bool = False
    configured: bool = False
    status: str = "unprobed"
    status_detail: str = ""
    missing_requirements: tuple[str, ...] = ()
    hf_cached: bool = False
    env_configured: dict[str, bool] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "display_name": self.display_name,
            "family": self.family,
            "provider": self.provider,
            "backend_type": self.backend_type,
            "capability": self.capability,
            "cost_tier": self.cost_tier,
            "requires_cloud_escalation": self.requires_cloud_escalation,
            "supports_whitebox_7eq": self.supports_whitebox_7eq,
            "modalities": list(self.modalities),
            "context_tokens": self.context_tokens,
            "env_vars_required": list(self.env_vars_required),
            "hf_model_id": self.hf_model_id,
            "variant": self.variant,
            "notes": _strip_em_dashes(self.notes),
            "api_model_id": self.api_model_id,
            "forward_targeted": self.forward_targeted,
            "available": self.available,
            "configured": self.configured,
            "status": self.status,
            "status_detail": _strip_em_dashes(self.status_detail),
            "missing_requirements": list(self.missing_requirements),
            "hf_cached": self.hf_cached,
            "env_configured": dict(self.env_configured),
        }


@dataclass
class AdapterResult:
    """Structured outcome from ModelRouter.invoke / invoke_model_adapter."""

    ok: bool
    model_id: str
    resolved_model_id: str
    model_used: str
    provider_used: str
    backend_type: str
    status: str
    reply: str = ""
    text: str = ""
    error: str | None = None
    blocked_by_cloud_gate: bool = False
    quarantined: bool = False
    cloud_escalated: bool = False
    cloud_cost_usd: float = 0.0
    tokens_used: int = 0
    network_calls_made: int = 0
    external_actions: int = 0
    supports_whitebox_7eq: bool = False
    tomography_source: str = "blackbox_simplex_proxy"
    logprobs: list[dict[str, Any]] | None = None
    top_logprobs: dict[str, float] | None = None
    logprob_source: str = "hidden_blackbox"
    latency_ms: float = 0.0
    secret_redactions: list[str] = field(default_factory=list)
    safety_invariants: dict[str, Any] = field(default_factory=lambda: dict(SAFETY_INVARIANTS))
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.reply and not self.text:
            self.text = self.reply
        elif self.text and not self.reply:
            self.reply = self.text

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["reply"] = _strip_em_dashes(d["reply"])
        d["text"] = _strip_em_dashes(d["text"])
        if d["error"] is not None:
            d["error"] = _strip_em_dashes(d["error"])
        return d


ROLE_ENV_OVERRIDES: dict[str, str] = {
    "LIVE_MULTIMODAL": "ZOE_MODEL_LIVE",
    "SIMA_MOTOR_SIDECAR": "ZOE_MODEL_SIDECAR",
    "WORLD_REHEARSAL": "ZOE_MODEL_WORLD",
}

LOGICAL_ROLE_CHAINS: dict[str, tuple[str, ...]] = {
    "LIVE_MULTIMODAL": ("gemini-4-live", "gemini-2.5-pro"),
    "SIMA_MOTOR_SIDECAR": ("gemini-3.5-flash-lite", "gemini-2.5-flash"),
    "WORLD_REHEARSAL": ("genie-4",),
}


@dataclass
class OfflineEdgeReplayModel:
    """Deterministic offline replay stub when ZOE_AIRGAPPED=1 or role endpoints are unprovisioned.

    Preserves the 75s `genie-4` idle auto-teardown state machine and 64 -> 256 token
    Guided Vision loupe transitions for deterministic offline testing without fabricating
    any cloud chat completions.
    """

    role: str = "WORLD_REHEARSAL"
    model_id: str = "offline-edge-replay"
    airgapped: bool = True
    idle_timeout_sec: float = 75.0
    idle_elapsed_sec: float = 0.0
    world_session_active: bool = True
    teardown_reason: str | None = None
    vision_token_budget: int = 64  # 64-token LOW wide stream -> 256-token HIGH zoom loupe
    loupe_active: bool = False
    rehearsal_steps: int = 0
    last_center: tuple[float, float] = (0.5, 0.5)

    def step_guided_vision(
        self,
        *,
        center: tuple[float, float] = (0.5, 0.5),
        sharpness_m2: float | None = None,
        high_zoom: bool | None = None,
    ) -> dict[str, Any]:
        """Transition Guided Vision token budget cleanly between 64-token LOW and 256-token HIGH loupe."""
        if high_zoom is None and sharpness_m2 is not None:
            zoom = float(sharpness_m2) >= 0.45
        else:
            zoom = bool(high_zoom)
        self.last_center = (float(center[0]), float(center[1]))
        self.loupe_active = zoom
        self.vision_token_budget = 256 if zoom else 64
        return {
            "role": self.role,
            "model_id": self.model_id,
            "center": list(self.last_center),
            "sharpness_m2": sharpness_m2,
            "loupe_active": self.loupe_active,
            "token_budget": self.vision_token_budget,
            "vision_token_budget": self.vision_token_budget,
            "mode": "HIGH_256" if zoom else "LOW_64",
        }

    def step_vision_loupe(self, *, high_zoom: bool | None = None, sharpness_m2: float | None = None) -> dict[str, Any]:
        """Alias for step_guided_vision preserving 64 -> 256 transition semantics."""
        return self.step_guided_vision(sharpness_m2=sharpness_m2, high_zoom=high_zoom)

    def should_teardown_world(self, *, idle_seconds: float | None = None) -> bool:
        """Return True iff idle duration meets or exceeds the 75s genie-4 auto-teardown ceiling."""
        elapsed = self.idle_elapsed_sec if idle_seconds is None else float(idle_seconds)
        return elapsed >= self.idle_timeout_sec

    def tick_idle(self, elapsed_sec: float) -> dict[str, Any]:
        """Advance idle clock and enforce deterministic 75s genie-4 auto-teardown."""
        if not isinstance(elapsed_sec, (int, float)) or isinstance(elapsed_sec, bool) or elapsed_sec < 0:
            raise ValueError("elapsed_sec must be a non-negative number")
        self.idle_elapsed_sec += float(elapsed_sec)
        if self.world_session_active and self.idle_elapsed_sec >= self.idle_timeout_sec:
            self.world_session_active = False
            self.teardown_reason = f"idle_timeout_{int(self.idle_timeout_sec)}s"
        return {
            "role": self.role,
            "world_session_active": self.world_session_active,
            "idle_elapsed_sec": round(self.idle_elapsed_sec, 3),
            "idle_timeout_sec": self.idle_timeout_sec,
            "teardown_reason": self.teardown_reason,
        }

    def rehearse(self, prompt: str = "") -> dict[str, Any]:
        """Record a bounded deterministic world/edge replay step (zero external actions)."""
        if not self.world_session_active:
            self.world_session_active = True
            self.idle_elapsed_sec = 0.0
            self.teardown_reason = None
        else:
            self.idle_elapsed_sec = 0.0
        self.rehearsal_steps += 1
        return {
            "ok": True,
            "stub": True,
            "role": self.role,
            "model_id": self.model_id,
            "rehearsal_steps": self.rehearsal_steps,
            "vision_token_budget": self.vision_token_budget,
            "world_session_active": self.world_session_active,
            "prompt_preview": _strip_em_dashes(str(prompt or ""))[:120],
            "cloud_cost_usd": 0.0,
            "network_calls_made": 0,
            **SAFETY_INVARIANTS,
        }

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.model_id,
            "role": self.role,
            "stub": True,
            "airgapped": self.airgapped,
            "available": True,
            "status": "offline_edge_replay",
            "idle_timeout_sec": self.idle_timeout_sec,
            "idle_elapsed_sec": self.idle_elapsed_sec,
            "world_session_active": self.world_session_active,
            "teardown_reason": self.teardown_reason,
            "vision_token_budget": self.vision_token_budget,
            "loupe_active": self.loupe_active,
            "cloud_cost_usd": 0.0,
            "network_calls_made": 0,
        }


MODEL_CATALOG: tuple[ModelSpec, ...] = (
    # 1. Offline Local Default Tier ($0.00, requires_cloud_escalation=False)
    ModelSpec(
        id="auto_local",
        display_name="Auto Local ($0.00)",
        family="local_auto",
        provider="local_inprocess",
        backend_type="auto_local",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text",),
        context_tokens=32_768,
        env_vars_required=(),
        hf_model_id="Qwen/Qwen2.5-0.5B-Instruct",
        notes="Virtual $0.00 local router: prefers Qwen2.5-0.5B in-process or :8080, falls back to SmolLM2-135M or Gear-1 Eliza.",
    ),
    ModelSpec(
        id="qwen2.5-0.5b",
        display_name="Qwen2.5-0.5B-Instruct (Local White-Box)",
        family="local_qwen",
        provider="local_inprocess",
        backend_type="local_inprocess",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text",),
        context_tokens=32_768,
        env_vars_required=(),
        hf_model_id="Qwen/Qwen2.5-0.5B-Instruct",
        api_model_id="Qwen/Qwen2.5-0.5B-Instruct",
        notes="Cached local HF white-box 7-equation model or loopback :8080 llama-server.",
    ),
    ModelSpec(
        id="smollm2-135m",
        display_name="SmolLM2-135M-Instruct (Fast Local Verifier)",
        family="local_hf",
        provider="local_inprocess",
        backend_type="local_inprocess",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text",),
        context_tokens=8_192,
        env_vars_required=(),
        hf_model_id="HuggingFaceTB/SmolLM2-135M-Instruct",
        api_model_id="HuggingFaceTB/SmolLM2-135M-Instruct",
        notes="Lightweight cached HuggingFace white-box model for rapid local cross-checks.",
    ),
    ModelSpec(
        id="eliza-gear1",
        display_name="Eliza Gear-1 (Deterministic Offline)",
        family="local_eliza",
        provider="local_inprocess",
        backend_type="eliza_gear1",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=4_096,
        env_vars_required=(),
        api_model_id="local-eliza-gear1",
        notes="Zero-cloud deterministic <5 ms Gear-1 ELIZA symbolic partner fallback.",
    ),
    ModelSpec(
        id="ollama-local",
        display_name="Ollama Local (:11434)",
        family="local_ollama",
        provider="local_ollama",
        backend_type="ollama",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=32_768,
        env_vars_required=(),
        notes="Dynamic Ollama loopback daemon on 127.0.0.1:11434 (ollama:<tag>).",
    ),
    ModelSpec(
        id="qwen4-35b-a3b",
        display_name="Qwen4-35B-A3B (1M Context · MTP Local)",
        family="local_qwen",
        provider="local_loopback",
        backend_type="openai_compatible_loopback",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d", "video"),
        context_tokens=1_048_576,
        env_vars_required=("ZOE_QWEN4_URL", "ZOE_LLM_URL"),
        hf_model_id="Qwen/Qwen4-35B-A3B",
        api_model_id="Qwen/Qwen4-35B-A3B",
        notes="Apache-2.0 35B MoE (3B active) + 20.5B NVMe PLE n-gram table, 1M context, built-in MTP speculative decoding on :8088.",
    ),
    ModelSpec(
        id="loopback-8080",
        display_name="Loopback OpenAI Server (:8080)",
        family="local_loopback",
        provider="local_loopback",
        backend_type="openai_compatible_loopback",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=32_768,
        env_vars_required=("ZOE_LLM_URL", "LOCAL_QWEN_URL"),
        notes="Loopback OpenAI-compatible /v1/models endpoint on 127.0.0.1:8080.",
    ),
    # 2. MedGemma 1 & 2 (family="medgemma")
    ModelSpec(
        id="medgemma-2-e4b",
        display_name="MedGemma 2 E4B (4B Effective Multimodal)",
        family="medgemma",
        provider="medgemma",
        backend_type="medgemma_adapter",
        capability="chat",
        cost_tier="free_byo_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d", "audio_medical"),
        context_tokens=131_072,
        env_vars_required=("MEDGEMMA_BASE_URL", "MEDGEMMA_REMOTE_URL", "HF_TOKEN"),
        hf_model_id="google/medgemma-2-E4B-it",
        variant="E4B",
        api_model_id="google/medgemma-2-E4B-it",
        notes="Google Health AI MedGemma 2 E4B local HF / loopback / opt-in remote.",
    ),
    ModelSpec(
        id="medgemma-2-26b",
        display_name="MedGemma 2 26B-A4B (Sparse MoE)",
        family="medgemma",
        provider="medgemma",
        backend_type="medgemma_adapter",
        capability="chat",
        cost_tier="free_byo_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d", "image_3d", "fhir_ehr"),
        context_tokens=131_072,
        env_vars_required=("MEDGEMMA_BASE_URL", "MEDGEMMA_REMOTE_URL", "HF_TOKEN"),
        hf_model_id="google/medgemma-2-26B-A4B-it",
        variant="26B",
        api_model_id="google/medgemma-2-26B-A4B-it",
        notes="Google Health AI MedGemma 2 26B Sparse MoE server/BYO target.",
    ),
    ModelSpec(
        id="medgemma-1.5-4b",
        display_name="MedGemma 1.5 4B (Multimodal Medical)",
        family="medgemma",
        provider="medgemma",
        backend_type="medgemma_adapter",
        capability="chat",
        cost_tier="free_byo_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d", "histopathology", "radiology"),
        context_tokens=131_072,
        env_vars_required=("MEDGEMMA_BASE_URL", "MEDGEMMA_REMOTE_URL", "HF_TOKEN"),
        hf_model_id="google/medgemma-1.5-4b-it",
        variant="1.5",
        api_model_id="google/medgemma-1.5-4b-it",
        notes="MedGemma 1.5 4B biomedical vision-language fallback.",
    ),
    ModelSpec(
        id="medgemma-1-4b",
        display_name="MedGemma 1 4B (Gemma 3 Multimodal)",
        family="medgemma",
        provider="medgemma",
        backend_type="medgemma_adapter",
        capability="chat",
        cost_tier="free_byo_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d", "histopathology", "radiology"),
        context_tokens=131_072,
        env_vars_required=("MEDGEMMA_BASE_URL", "MEDGEMMA_REMOTE_URL", "HF_TOKEN"),
        hf_model_id="google/medgemma-4b-it",
        variant="1-4B",
        api_model_id="google/medgemma-4b-it",
        notes="MedGemma 1 4B open-weights medical multimodal target.",
    ),
    ModelSpec(
        id="medgemma-1-27b",
        display_name="MedGemma 1 27B (Text Reasoning)",
        family="medgemma",
        provider="medgemma",
        backend_type="medgemma_adapter",
        capability="chat",
        cost_tier="free_byo_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "fhir_ehr"),
        context_tokens=131_072,
        env_vars_required=("MEDGEMMA_BASE_URL", "MEDGEMMA_REMOTE_URL", "HF_TOKEN"),
        hf_model_id="google/medgemma-27b-text-it",
        variant="1-27B",
        api_model_id="google/medgemma-27b-text-it",
        notes="MedGemma 1 27B text medical reasoning target.",
    ),
    # 3. Google Gemma & Gemini (family="google")
    ModelSpec(
        id="gemma-4-e4b",
        display_name="Gemma 4 E4B (Open Multimodal)",
        family="google",
        provider="google",
        backend_type="local_inprocess",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d", "audio"),
        context_tokens=131_072,
        env_vars_required=(),
        hf_model_id="google/gemma-4-E4B-it",
        variant="E4B",
        api_model_id="google/gemma-4-E4B-it",
        notes="Open Apache-2.0 Gemma 4 E4B multimodal backbone (Gemma4ForConditionalGeneration, bfloat16, 42 text layers, hf download google/gemma-4-E4B-it or ollama pull gemma4:e4b).",
    ),
    ModelSpec(
        id="gemma-4-26b",
        display_name="Gemma 4 26B-A4B (Open MoE)",
        family="google",
        provider="google",
        backend_type="local_inprocess",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=True,
        modalities=("text", "image_2d"),
        context_tokens=262_144,
        env_vars_required=(),
        hf_model_id="google/gemma-4-26B-A4B-it",
        variant="26B",
        api_model_id="google/gemma-4-26B-A4B-it",
        notes="Open Apache-2.0 Gemma 4 26B Sparse MoE backbone (hf download google/gemma-4-26B-A4B-it or ollama pull gemma4:26b).",
    ),
    ModelSpec(
        id="txgemma-2b",
        display_name="TxGemma 2B (TDC Preclinical Predict)",
        family="google",
        provider="google",
        backend_type="txgemma_tdc",
        capability="tdc_predict",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text", "smiles"),
        context_tokens=8_192,
        env_vars_required=(),
        hf_model_id="google/txgemma-2b-predict",
        api_model_id="google/txgemma-2b-predict",
        notes="Non-chat TDC preclinical therapeutic screening model (gated from chat dispatch; hf download google/txgemma-2b-predict).",
    ),
    ModelSpec(
        id="embeddinggemma-2",
        display_name="EmbeddingGemma 2 (300M Matryoshka)",
        family="google",
        provider="google",
        backend_type="embedding_gemma",
        capability="embedding",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text", "embedding"),
        context_tokens=2_048,
        env_vars_required=(),
        hf_model_id="google/embeddinggemma-2",
        api_model_id="google/embeddinggemma-2",
        notes="Non-chat 300M Matryoshka retrieval embedding model (gated from chat dispatch; hf download google/embeddinggemma-2, deterministic fallback if transformers lacks embedding_gemma2).",
    ),
    ModelSpec(
        id="gemini-2.5-pro",
        display_name="Gemini 2.5 Pro",
        family="google",
        provider="google",
        backend_type="google_genai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d", "audio", "video"),
        context_tokens=1_048_576,
        env_vars_required=("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        api_model_id="gemini-2.5-pro",
        notes="Google Gemini 2.5 Pro via Gemini API (requires Cloud Escalation).",
    ),
    ModelSpec(
        id="gemini-2.5-flash",
        display_name="Gemini 2.5 Flash (Explicit Opt-In)",
        family="google",
        provider="google",
        backend_type="google_genai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d", "audio"),
        context_tokens=1_048_576,
        env_vars_required=("GEMINI_API_KEY", "GOOGLE_API_KEY"),
        api_model_id="gemini-2.5-flash",
        notes="Explicit user selection only; never auto-selected by background workers.",
    ),
    ModelSpec(
        id="gemini-4-live",
        display_name="Gemini 4 Live (Forward Slot)",
        family="google",
        provider="google",
        backend_type="google_genai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d", "audio", "video"),
        context_tokens=1_048_576,
        env_vars_required=("GEMINI_4_LIVE_MODEL", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
        api_model_id="gemini-4-live",
        forward_targeted=True,
        notes="Forward-targeted multimodal live slot; reports honest status until configured.",
    ),
    ModelSpec(
        id="gemini-3.5-flash-lite",
        display_name="Gemini 3.5 Flash-Lite (Forward Slot)",
        family="google",
        provider="google",
        backend_type="google_genai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d"),
        context_tokens=1_048_576,
        env_vars_required=("GEMINI_35_FLASH_LITE_MODEL", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
        api_model_id="gemini-3.5-flash-lite",
        forward_targeted=True,
        notes="Forward-targeted spatial/fast slot; explicit opt-in only, honest status until provisioned.",
    ),
    ModelSpec(
        id="genie-4",
        display_name="Genie 4 (3D World Sim Forward Slot)",
        family="google",
        provider="google",
        backend_type="world_sim_genie",
        capability="world_sim",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("world_sim", "3d_spatial"),
        context_tokens=131_072,
        env_vars_required=("GENIE_4_ENDPOINT", "GEMINI_API_KEY", "GOOGLE_API_KEY"),
        api_model_id="genie-4",
        forward_targeted=True,
        notes="Non-chat 3D counterfactual world-sim slot (gated from causal text chat).",
    ),
    ModelSpec(
        id="gemini-cli",
        display_name="Gemini CLI (Local Binary, Cloud Auth)",
        family="google",
        provider="google",
        backend_type="gemini_cli",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=1_048_576,
        env_vars_required=(),
        api_model_id="gemini-cli",
        notes="Non-interactive read-only Gemini CLI subprocess (shell=False).",
    ),
    ModelSpec(
        id="antigravity-cli",
        display_name="Antigravity CLI (`agy`)",
        family="google",
        provider="google",
        backend_type="antigravity_cli",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=1_048_576,
        env_vars_required=(),
        api_model_id="antigravity-cli",
        notes="Non-interactive read-only Antigravity CLI subprocess (shell=False, slash commands disabled).",
    ),
    # 4. Amazon Ergo (family="ergo")
    ModelSpec(
        id="ergo-self-hosted",
        display_name="Amazon Ergo Self-Hosted (ERGO_BASE_URL)",
        family="ergo",
        provider="ergo",
        backend_type="ergo_self_hosted",
        capability="chat",
        cost_tier="free_byo_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=1_048_576,
        env_vars_required=("ERGO_BASE_URL",),
        api_model_id="Amazon-FMR/Ergo",
        notes="Loopback ERGO_BASE_URL runs at $0.00; remote HTTPS ERGO_BASE_URL requires Cloud Escalation.",
    ),
    ModelSpec(
        id="ergo-bedrock",
        display_name="Amazon Ergo 1.0 (Bedrock Converse)",
        family="ergo",
        provider="ergo",
        backend_type="ergo_bedrock",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=1_048_576,
        env_vars_required=("AWS_BEARER_TOKEN_BEDROCK", "AWS_BEDROCK_API_KEY", "AWS_ACCESS_KEY_ID"),
        api_model_id="amazon.ergo-1.0",
        notes="Amazon Bedrock Converse API with zero-data-retention headers.",
    ),
    ModelSpec(
        id="ergo-openrouter",
        display_name="Amazon Ergo 1.0 (OpenRouter)",
        family="ergo",
        provider="ergo",
        backend_type="ergo_openrouter",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=1_048_576,
        env_vars_required=("OPENROUTER_API_KEY",),
        api_model_id="amazon/ergo-1.0",
        notes="Amazon Ergo via OpenRouter with data_collection=deny.",
    ),
    # 5. Frontier Models (family="frontier")
    ModelSpec(
        id="openai-gpt-4.1",
        display_name="OpenAI GPT-4.1",
        family="frontier",
        provider="frontier",
        backend_type="openai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d"),
        context_tokens=1_047_576,
        env_vars_required=("OPENAI_API_KEY",),
        api_model_id="gpt-4.1",
        notes="OpenAI Chat Completions API (supports OPENAI_MODEL override).",
    ),
    ModelSpec(
        id="openai-gpt-5",
        display_name="OpenAI GPT-5",
        family="frontier",
        provider="frontier",
        backend_type="openai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d"),
        context_tokens=400_000,
        env_vars_required=("OPENAI_API_KEY",),
        api_model_id="gpt-5",
        notes="OpenAI GPT-5 via Chat Completions API.",
    ),
    ModelSpec(
        id="anthropic-claude-sonnet-4",
        display_name="Anthropic Claude Sonnet 4",
        family="frontier",
        provider="frontier",
        backend_type="anthropic",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d"),
        context_tokens=200_000,
        env_vars_required=("ANTHROPIC_API_KEY",),
        api_model_id="claude-sonnet-4-20250514",
        notes="Anthropic Messages API (claude-sonnet-4).",
    ),
    ModelSpec(
        id="anthropic-claude-opus-4",
        display_name="Anthropic Claude Opus 4",
        family="frontier",
        provider="frontier",
        backend_type="anthropic",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text", "image_2d"),
        context_tokens=200_000,
        env_vars_required=("ANTHROPIC_API_KEY",),
        api_model_id="claude-opus-4-20250514",
        notes="Anthropic Messages API (claude-opus-4).",
    ),
    ModelSpec(
        id="xai-grok-3",
        display_name="xAI Grok 3",
        family="frontier",
        provider="frontier",
        backend_type="xai",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=131_072,
        env_vars_required=("XAI_API_KEY",),
        api_model_id="grok-3",
        notes="xAI OpenAI-compatible Chat Completions endpoint.",
    ),
    ModelSpec(
        id="openrouter-auto",
        display_name="OpenRouter Auto",
        family="frontier",
        provider="frontier",
        backend_type="openrouter",
        capability="chat",
        cost_tier="cloud_paid",
        requires_cloud_escalation=True,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=200_000,
        env_vars_required=("OPENROUTER_API_KEY",),
        api_model_id="openrouter/auto",
        notes="OpenRouter Chat Completions API (supports OPENROUTER_MODEL override).",
    ),
)

_SPEC_BY_ID: dict[str, ModelSpec] = {spec.id: spec for spec in MODEL_CATALOG}

_MODEL_ALIASES: dict[str, str] = {
    "auto": "auto_local",
    "local": "auto_local",
    "offline-local": "auto_local",
    "offline_local": "auto_local",
    "qwen": "qwen2.5-0.5b",
    "qwen2.5": "qwen2.5-0.5b",
    "qwen4": "qwen4-35b-a3b",
    "qwen4-35b": "qwen4-35b-a3b",
    "qwen/qwen4-35b-a3b": "qwen4-35b-a3b",
    "qwen/qwen2.5-0.5b-instruct": "qwen2.5-0.5b",
    "smollm2": "smollm2-135m",
    "huggingfacetb/smollm2-135m-instruct": "smollm2-135m",
    "eliza": "eliza-gear1",
    "local-eliza-gear1": "eliza-gear1",
    "ollama": "ollama-local",
    "e4b": "medgemma-2-e4b",
    "google/medgemma-2-e4b-it": "medgemma-2-e4b",
    "26b": "medgemma-2-26b",
    "google/medgemma-2-26b-a4b-it": "medgemma-2-26b",
    "1.5": "medgemma-1.5-4b",
    "medgemma-1.5": "medgemma-1.5-4b",
    "google/medgemma-1.5-4b-it": "medgemma-1.5-4b",
    "1-4b": "medgemma-1-4b",
    "google/medgemma-4b-it": "medgemma-1-4b",
    "1-27b": "medgemma-1-27b",
    "google/medgemma-27b-text-it": "medgemma-1-27b",
    "google/gemma-4-e4b-it": "gemma-4-e4b",
    "google/gemma-4-26b-a4b-it": "gemma-4-26b",
    "google/txgemma-2b-predict": "txgemma-2b",
    "google/embeddinggemma-2": "embeddinggemma-2",
    "amazon.ergo-1.0": "ergo-bedrock",
    "amazon/ergo-1.0": "ergo-openrouter",
    "amazon-fmr/ergo": "ergo-self-hosted",
    "gpt-4.1": "openai-gpt-4.1",
    "gpt-5": "openai-gpt-5",
    "claude-sonnet-4": "anthropic-claude-sonnet-4",
    "claude-opus-4": "anthropic-claude-opus-4",
    "grok-3": "xai-grok-3",
    "openrouter/auto": "openrouter-auto",
    "agy": "antigravity-cli",
    "gemini": "gemini-cli",
}


def normalize_model_id(model_id: str | None) -> str:
    """Normalize aliases and casing to a canonical MODEL_CATALOG ID (preserving `ollama:<tag>`)."""
    raw = str(model_id or "").strip()
    if not raw:
        return "auto_local"
    low = raw.lower()
    if low.startswith("ollama:"):
        tag = raw.split(":", 1)[1].strip()
        return f"ollama:{tag}" if tag else "ollama-local"
    if low in _SPEC_BY_ID:
        return low
    if low in _MODEL_ALIASES:
        return _MODEL_ALIASES[low]
    return raw


def _make_ollama_tag_spec(model_id: str) -> ModelSpec:
    tag = model_id.split(":", 1)[1].strip() or "latest"
    return ModelSpec(
        id=f"ollama:{tag}",
        display_name=f"Ollama ({tag})",
        family="local_ollama",
        provider="local_ollama",
        backend_type="ollama",
        capability="chat",
        cost_tier="free_local",
        requires_cloud_escalation=False,
        supports_whitebox_7eq=False,
        modalities=("text",),
        context_tokens=32_768,
        env_vars_required=(),
        api_model_id=tag,
        notes="Locally served Ollama daemon model tag on 127.0.0.1:11434.",
    )


def list_chat_models(*, include_non_chat: bool = False) -> list[dict[str, Any]]:
    """Return catalog descriptors (filtered to capability=='chat' by default)."""
    items = MODEL_CATALOG if include_non_chat else [s for s in MODEL_CATALOG if s.capability == "chat"]
    return [spec.to_dict() for spec in items]


def _resolve_hub_dir(hf_home: Path | str | None = None, env: Mapping[str, str] | None = None) -> Path:
    if hf_home is not None and str(hf_home).strip():
        return Path(hf_home).expanduser() / "hub"
    env_map = os.environ if env is None else env
    raw_hf = (env_map.get("HF_HOME") or "").strip()
    if raw_hf:
        return Path(raw_hf).expanduser() / "hub"
    return Path.home() / ".cache" / "huggingface" / "hub"


def _scan_hf_weights(
    hf_model_id: str,
    *,
    hub_dir: Path,
) -> dict[str, Any]:
    """Read-only inspection of HF cache snapshot weight files without network I/O."""
    slug = "models--" + hf_model_id.replace("/", "--")
    model_dir = hub_dir / slug
    snapshot_dirs: list[Path] = []
    weight_files: list[str] = []
    if model_dir.is_dir():
        snaps = model_dir / "snapshots"
        if snaps.is_dir():
            for snap in sorted(snaps.iterdir()):
                if snap.is_dir():
                    snapshot_dirs.append(snap)
                    for item in sorted(snap.iterdir()):
                        if item.is_file() and item.name.endswith(_WEIGHT_EXTENSIONS):
                            weight_files.append(item.name)
    cached = bool(snapshot_dirs and weight_files)
    return {
        "dir_present": model_dir.is_dir(),
        "cached": cached,
        "snapshot_dir": str(snapshot_dirs[-1]) if snapshot_dirs else None,
        "weight_files": sorted(set(weight_files)),
    }


def _loopback_http_get_json(url: str, *, timeout_sec: float = MAX_LOOPBACK_PROBE_TIMEOUT_SEC) -> dict[str, Any]:
    validated = validate_endpoint_url(url, allow_remote=False)
    bounded = min(max(0.1, float(timeout_sec)), MAX_LOOPBACK_PROBE_TIMEOUT_SEC)
    req = urllib.request.Request(validated, method="GET", headers={"Accept": "application/json"})
    opener = urllib.request.build_opener(_NoRedirectHandler())
    with opener.open(req, timeout=bounded) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError(f"HTTP response exceeded MAX_RESPONSE_BYTES ({MAX_RESPONSE_BYTES})")
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict):
            raise ValueError("Expected JSON object response from loopback endpoint")
        return doc


def _hardened_http_post_json(
    url: str,
    headers: Mapping[str, str],
    body: Mapping[str, Any],
    *,
    allow_remote: bool = True,
    timeout_sec: float = MAX_HTTP_TIMEOUT_SEC,
) -> dict[str, Any]:
    validated = validate_endpoint_url(url, allow_remote=allow_remote)
    _max_to = MAX_HTTP_TIMEOUT_SEC if allow_remote else max(MAX_LOCAL_LOOPBACK_TIMEOUT_SEC, 300.0)
    bounded = min(max(0.5, float(timeout_sec)), _max_to)
    safe_body = _redact_nested(dict(body))
    payload_bytes = json.dumps(safe_body).encode("utf-8")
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
        doc = json.loads(raw.decode("utf-8"))
        if not isinstance(doc, dict):
            raise ValueError("Expected JSON object response from endpoint")
        return doc


def _normalize_openai_chat_url(base_url: str, *, allow_remote: bool = True) -> str:
    validated = validate_endpoint_url(base_url, allow_remote=allow_remote).rstrip("/")
    if validated.endswith("/chat/completions"):
        return validated
    if validated.endswith("/v1"):
        return f"{validated}/chat/completions"
    return f"{validated}/v1/chat/completions"


def _normalize_v1_models_url(base_url: str) -> str:
    validated = validate_endpoint_url(base_url, allow_remote=False).rstrip("/")
    if validated.endswith("/v1/chat/completions"):
        return validated[: -len("/chat/completions")] + "/models"
    if validated.endswith("/v1/models"):
        return validated
    if validated.endswith("/v1"):
        return f"{validated}/models"
    return f"{validated}/v1/models"


def _probe_loopback_services(
    env_map: Mapping[str, str],
    *,
    probe_loopback: bool,
) -> dict[str, Any]:
    """Run optional loopback-only (<= 0.6s) HTTP GET probes on :8080, :11434, MEDGEMMA_BASE_URL, ERGO_BASE_URL."""
    qwen_url = (env_map.get("ZOE_LLM_URL") or env_map.get("LOCAL_QWEN_URL") or DEFAULT_LOOPBACK_8080_URL).strip()
    ollama_url = (env_map.get("OLLAMA_BASE_URL") or env_map.get("OLLAMA_HOST") or DEFAULT_OLLAMA_URL).strip()
    if ollama_url and "://" not in ollama_url:
        ollama_url = f"http://{ollama_url}"
    qwen4_url = (env_map.get("ZOE_QWEN4_URL") or DEFAULT_QWEN4_8088_URL).strip()
    mg_base_url = (env_map.get("MEDGEMMA_BASE_URL") or "").strip()
    ergo_base_url = (env_map.get("ERGO_BASE_URL") or "").strip()

    probes: dict[str, dict[str, Any]] = {
        "qwen4_8088": {"available": False, "probed": False, "models": [], "endpoint": qwen4_url, "reason": "not_probed"},
        "loopback_8080": {"available": False, "probed": False, "models": [], "endpoint": qwen_url, "reason": "not_probed"},
        "ollama_11434": {"available": False, "probed": False, "models": [], "endpoint": ollama_url, "reason": "not_probed"},
        "medgemma_loopback": {"available": False, "probed": False, "models": [], "endpoint": mg_base_url, "reason": "not_configured"},
        "ergo_loopback": {"available": False, "probed": False, "models": [], "endpoint": ergo_base_url, "reason": "not_configured"},
    }
    if not probe_loopback:
        return probes

    # 1. :8080 /v1/models (only if loopback)
    if _is_loopback_url(qwen_url):
        try:
            m_url = _normalize_v1_models_url(qwen_url)
            doc = _loopback_http_get_json(m_url, timeout_sec=MAX_LOOPBACK_PROBE_TIMEOUT_SEC)
            models = [str(item.get("id")) for item in (doc.get("data") or []) if isinstance(item, Mapping) and item.get("id")]
            probes["loopback_8080"] = {"available": True, "probed": True, "models": models, "endpoint": m_url, "reason": None}
        except Exception as exc:
            probes["loopback_8080"] = {"available": False, "probed": True, "models": [], "endpoint": qwen_url, "reason": str(exc)}
    else:
        probes["loopback_8080"] = {"available": False, "probed": False, "models": [], "endpoint": qwen_url, "reason": "non_loopback_ignored"}

    # 2. Ollama :11434 /api/tags (only if loopback)
    if _is_loopback_url(ollama_url):
        try:
            tags_url = validate_endpoint_url(ollama_url.rstrip("/") + "/api/tags", allow_remote=False)
            doc = _loopback_http_get_json(tags_url, timeout_sec=MAX_LOOPBACK_PROBE_TIMEOUT_SEC)
            tags = [str(m.get("name")) for m in (doc.get("models") or []) if isinstance(m, Mapping) and m.get("name")]
            probes["ollama_11434"] = {"available": True, "probed": True, "models": tags, "endpoint": tags_url, "reason": None}
        except Exception as exc:
            probes["ollama_11434"] = {"available": False, "probed": True, "models": [], "endpoint": ollama_url, "reason": str(exc)}

    # 3. MEDGEMMA_BASE_URL if loopback
    if mg_base_url:
        if _is_loopback_url(mg_base_url):
            try:
                m_url = _normalize_v1_models_url(mg_base_url)
                doc = _loopback_http_get_json(m_url, timeout_sec=MAX_LOOPBACK_PROBE_TIMEOUT_SEC)
                models = [str(item.get("id")) for item in (doc.get("data") or []) if isinstance(item, Mapping) and item.get("id")]
                probes["medgemma_loopback"] = {"available": True, "probed": True, "models": models, "endpoint": m_url, "reason": None}
            except Exception as exc:
                probes["medgemma_loopback"] = {"available": False, "probed": True, "models": [], "endpoint": mg_base_url, "reason": str(exc)}
        else:
            probes["medgemma_loopback"] = {"available": False, "probed": False, "models": [], "endpoint": mg_base_url, "reason": "non_loopback"}

    # 4. ERGO_BASE_URL if loopback
    if ergo_base_url:
        if _is_loopback_url(ergo_base_url):
            try:
                m_url = _normalize_v1_models_url(ergo_base_url)
                doc = _loopback_http_get_json(m_url, timeout_sec=MAX_LOOPBACK_PROBE_TIMEOUT_SEC)
                models = [str(item.get("id")) for item in (doc.get("data") or []) if isinstance(item, Mapping) and item.get("id")]
                probes["ergo_loopback"] = {"available": True, "probed": True, "models": models, "endpoint": m_url, "reason": None}
            except Exception as exc:
                probes["ergo_loopback"] = {"available": False, "probed": True, "models": [], "endpoint": ergo_base_url, "reason": str(exc)}
        else:
            probes["ergo_loopback"] = {"available": False, "probed": False, "models": [], "endpoint": ergo_base_url, "reason": "remote_https"}

    # 5. Qwen4-35B-A3B :8088 /v1/models (only if loopback)
    if _is_loopback_url(qwen4_url):
        try:
            m4_url = _normalize_v1_models_url(qwen4_url)
            doc4 = _loopback_http_get_json(m4_url, timeout_sec=MAX_LOOPBACK_PROBE_TIMEOUT_SEC)
            models4 = [str(item.get("id")) for item in (doc4.get("data") or []) if isinstance(item, Mapping) and item.get("id")]
            probes["qwen4_8088"] = {"available": True, "probed": True, "models": models4, "endpoint": m4_url, "reason": None}
        except Exception as exc:
            probes["qwen4_8088"] = {"available": False, "probed": True, "models": [], "endpoint": qwen4_url, "reason": str(exc)}

    return probes


def _find_gemini_cli() -> str | None:
    found = shutil.which("gemini")
    if found:
        return found
    if DEFAULT_GEMINI_CLI_FALLBACK.is_file() and os.access(DEFAULT_GEMINI_CLI_FALLBACK, os.X_OK):
        return str(DEFAULT_GEMINI_CLI_FALLBACK)
    return None


def _find_antigravity_cli() -> str | None:
    return shutil.which("agy") or shutil.which("antigravity")


def _matches_local_inprocess_tag(spec: ModelSpec, advertised_name: str) -> bool:
    """Strict model-name matcher for loopback :8080 and Ollama :11434 tags (no medgemma/gemma4 bleed)."""
    low = str(advertised_name or "").strip().lower()
    if not low:
        return False
    if spec.hf_model_id and spec.hf_model_id.lower() in low:
        return True
    if spec.id == "qwen2.5-0.5b":
        return "qwen" in low and ("2.5" in low or "0.5b" in low or "qwen2" in low)
    if spec.id == "smollm2-135m":
        return "smollm2" in low and "135m" in low
    if spec.id == "gemma-4-e4b":
        return "medgemma" not in low and "gemma" in low and ("4" in low or "gemma4" in low) and "e4b" in low
    if spec.id == "gemma-4-26b":
        return (
            "medgemma" not in low
            and "gemma" in low
            and ("4" in low or "gemma4" in low)
            and ("26b" in low or "a4b" in low)
        )
    return spec.id.lower() == low


_OLLAMA_PULL_HINTS: dict[str, str] = {
    "medgemma-2-e4b": "ollama pull hf.co/google/medgemma-2-E4B-it",
    "medgemma-1.5-4b": "ollama pull hf.co/google/medgemma-1.5-4b-it",
    "gemma-4-e4b": "ollama pull gemma4:e4b",
    "gemma-4-26b": "ollama pull gemma4:26b",
    "qwen2.5-0.5b": "ollama pull qwen2.5:0.5b",
}


def _build_provision_hints(spec: ModelSpec, *, available: bool) -> list[str]:
    """Return actionable hf download / ollama pull / env setup hints for unprovisioned entries."""
    if available:
        return []
    hints: list[str] = []
    if spec.hf_model_id:
        hints.append(f"hf download {spec.hf_model_id}")
    if spec.id in _OLLAMA_PULL_HINTS:
        hints.append(_OLLAMA_PULL_HINTS[spec.id])
    elif spec.backend_type == "ollama" and spec.id == "ollama-local":
        hints.append("ollama serve && ollama pull gemma4:e4b")
    for ev in spec.env_vars_required:
        hints.append(f'export {ev}="<set-{ev.lower()}>"')
    return hints


def _evaluate_spec_health(
    spec: ModelSpec,
    *,
    env_map: Mapping[str, str],
    hub_dir: Path,
    loopback_probes: Mapping[str, Mapping[str, Any]],
) -> dict[str, Any]:
    """Compute honest availability, status, missing_requirements, and effective cloud cost flags."""
    base_spec = _SPEC_BY_ID.get(spec.id, spec)
    entry = base_spec.to_dict()
    hf_info = _scan_hf_weights(base_spec.hf_model_id, hub_dir=hub_dir) if base_spec.hf_model_id else None
    has_env = {k: bool((env_map.get(k) or "").strip()) for k in base_spec.env_vars_required}

    available = False
    configured = False
    status = "weights_missing"
    status_detail = ""
    missing_requirements: list[str] = []
    requires_cloud = base_spec.requires_cloud_escalation
    cost_tier = base_spec.cost_tier

    p8088 = loopback_probes.get("qwen4_8088", {})
    p8088_models = [str(m).lower() for m in (p8088.get("models") or [])]
    p8080 = loopback_probes.get("loopback_8080", {})
    p8080_models = [str(m).lower() for m in (p8080.get("models") or [])]
    p_ollama = loopback_probes.get("ollama_11434", {})
    ollama_models = [str(m) for m in (p_ollama.get("models") or [])]
    p_mg = loopback_probes.get("medgemma_loopback", {})
    p_ergo = loopback_probes.get("ergo_loopback", {})

    if spec.id == "eliza-gear1":
        available = True
        configured = True
        status = "ready_inprocess"
        status_detail = "Always available offline ($0.00 deterministic Gear-1 ELIZA)."

    elif spec.id == "auto_local":
        qwen_cached = _scan_hf_weights("Qwen/Qwen2.5-0.5B-Instruct", hub_dir=hub_dir)["cached"]
        smol_cached = _scan_hf_weights("HuggingFaceTB/SmolLM2-135M-Instruct", hub_dir=hub_dir)["cached"]
        available = True
        configured = True
        if p8088.get("available"):
            status = "ready_loopback"
            status_detail = "Offline local default ready via Qwen4-35B-A3B (1M context + MTP on :8088)."
        elif qwen_cached or smol_cached:
            status = "ready_inprocess"
            chosen = "Qwen2.5-0.5B-Instruct" if qwen_cached else "SmolLM2-135M-Instruct"
            status_detail = f"Offline local default ready ({chosen} cached + Gear-1 Eliza fallback)."
        elif p8080.get("available"):
            status = "ready_loopback"
            status_detail = "Offline local default ready via loopback :8080."
        else:
            status = "ready_inprocess"
            status_detail = "Offline local default ready via deterministic Gear-1 Eliza fallback."

    elif spec.backend_type == "local_inprocess":
        if hf_info and hf_info["cached"]:
            available = True
            configured = True
            status = "ready_inprocess"
            status_detail = f"Local HuggingFace weights cached for {spec.hf_model_id}."
        elif p8080.get("available") and any(_matches_local_inprocess_tag(base_spec, m) for m in p8080_models):
            available = True
            configured = True
            status = "ready_loopback"
            status_detail = f"Served on loopback :8080 ({spec.hf_model_id})."
        elif any(_matches_local_inprocess_tag(base_spec, m) for m in ollama_models):
            available = True
            configured = True
            status = "ready_loopback"
            status_detail = f"Served via local Ollama :11434 ({spec.id})."
        else:
            status = "weights_missing"
            hint_cmd = f"hf download {spec.hf_model_id}" if spec.hf_model_id else ""
            ollama_cmd = _OLLAMA_PULL_HINTS.get(spec.id, "")
            extra_hint = f" ({hint_cmd}" + (f" or {ollama_cmd}" if ollama_cmd else "") + ")" if hint_cmd else ""
            status_detail = f"Missing local HF weights {spec.hf_model_id} and no loopback endpoint{extra_hint}."
            if spec.hf_model_id:
                missing_requirements.append(f"HF weights: {spec.hf_model_id}")
                missing_requirements.append(hint_cmd)
            if ollama_cmd:
                missing_requirements.append(ollama_cmd)

    elif spec.backend_type == "ollama":
        if spec.id.startswith("ollama:"):
            tag = spec.api_model_id or spec.id.split(":", 1)[1]
            if p_ollama.get("available") and any(m == tag or m.startswith(tag) for m in ollama_models):
                available = True
                configured = True
                status = "ready_loopback"
                status_detail = f"Ollama tag {tag} ready on 127.0.0.1:11434."
            elif p_ollama.get("available"):
                available = False
                configured = False
                status = "weights_missing"
                status_detail = f"Ollama daemon online, but tag {tag} is not pulled."
                missing_requirements.append(f"ollama pull {tag}")
            else:
                available = False
                configured = False
                status = "daemon_offline"
                status_detail = "Ollama daemon offline on 127.0.0.1:11434."
                missing_requirements.append("Ollama daemon on 127.0.0.1:11434")
        else:
            if p_ollama.get("available") and ollama_models:
                available = True
                configured = True
                status = "ready_loopback"
                status_detail = f"Ollama daemon online with {len(ollama_models)} model(s)."
            elif p_ollama.get("available"):
                available = False
                configured = False
                status = "weights_missing"
                status_detail = "Ollama daemon online with 0 models pulled."
                missing_requirements.append("Pull at least one Ollama model")
            else:
                available = False
                configured = False
                status = "daemon_offline"
                status_detail = "Ollama daemon offline on 127.0.0.1:11434."
                missing_requirements.append("Ollama daemon on 127.0.0.1:11434")

    elif spec.backend_type == "openai_compatible_loopback":
        if spec.id == "qwen4-35b-a3b":
            q4_custom = (env_map.get("ZOE_QWEN4_URL") or "").strip()
            if q4_custom and not _is_loopback_url(q4_custom):
                status = "misconfigured"
                status_detail = "Non-loopback ZOE_QWEN4_URL rejected."
                missing_requirements.append("Loopback URL (127.0.0.1/localhost)")
            elif p8088.get("available"):
                available = True
                configured = True
                status = "ready_loopback"
                status_detail = f"Qwen4-35B-A3B 1M MTP server online at :8088 ({len(p8088_models) or 1} model(s))."
            else:
                status = "daemon_offline"
                status_detail = "Qwen4-35B-A3B server (:8088) is offline (start via zoe-qwen4 --serve --daemon)."
                missing_requirements.append("zoe-qwen4 --serve --daemon on 127.0.0.1:8088")
        else:
            custom_url = (env_map.get("ZOE_LLM_URL") or env_map.get("LOCAL_QWEN_URL") or "").strip()
            if custom_url and not _is_loopback_url(custom_url):
                try:
                    validate_endpoint_url(custom_url, allow_remote=False)
                except ValueError as exc:
                    status = "misconfigured"
                    status_detail = f"Non-loopback ZOE_LLM_URL/LOCAL_QWEN_URL rejected: {exc}"
                    missing_requirements.append("Loopback URL (127.0.0.1/localhost)")
            elif p8080.get("available"):
                available = True
                configured = True
                status = "ready_loopback"
                status_detail = f"Loopback :8080 server online ({len(p8080_models)} advertised model(s))."
            else:
                status = "daemon_offline"
                status_detail = "Loopback OpenAI-compatible server (:8080) is offline."
                missing_requirements.append("Loopback server on 127.0.0.1:8080")

    elif spec.backend_type == "medgemma_adapter":
        mg_base = (env_map.get("MEDGEMMA_BASE_URL") or "").strip()
        mg_remote = (env_map.get("MEDGEMMA_REMOTE_URL") or "").strip()
        if hf_info and hf_info["cached"]:
            available = True
            configured = True
            status = "ready_inprocess"
            status_detail = f"Local HF weights cached for {spec.hf_model_id}."
        elif p8080.get("available") and spec.hf_model_id and any(
            spec.hf_model_id.lower() in m for m in p8080_models
        ):
            available = True
            configured = True
            status = "ready_loopback"
            status_detail = f"Served on loopback :8080 ({spec.hf_model_id})."
        elif mg_base:
            try:
                validate_endpoint_url(mg_base, allow_remote=False)
                if p_mg.get("available") or not p_mg.get("probed"):
                    available = bool(p_mg.get("available")) if p_mg.get("probed") else True
                    configured = True
                    status = "ready_loopback" if available else "daemon_offline"
                    status_detail = (
                        f"Configured via loopback MEDGEMMA_BASE_URL ({spec.hf_model_id})."
                        if available
                        else f"MEDGEMMA_BASE_URL configured but loopback daemon offline ({spec.hf_model_id})."
                    )
                    if not available:
                        missing_requirements.append("Start loopback MedGemma server at MEDGEMMA_BASE_URL")
            except ValueError as exc:
                status = "misconfigured"
                status_detail = f"Invalid MEDGEMMA_BASE_URL: {exc}"
                missing_requirements.append("Valid loopback MEDGEMMA_BASE_URL")
        elif mg_remote:
            try:
                validate_endpoint_url(mg_remote, allow_remote=True)
                available = True
                configured = True
                requires_cloud = True
                cost_tier = "cloud_paid"
                status = "ready_api_key"
                status_detail = f"Configured via remote MEDGEMMA_REMOTE_URL (requires Cloud Escalation toggle)."
            except ValueError as exc:
                status = "misconfigured"
                status_detail = f"Invalid MEDGEMMA_REMOTE_URL: {exc}"
                missing_requirements.append("Valid HTTPS MEDGEMMA_REMOTE_URL")
        else:
            status = "weights_missing"
            status_detail = f"Missing local HF weights {spec.hf_model_id} and no loopback endpoint."
            missing_requirements.append(f"HF weights: {spec.hf_model_id}")
            missing_requirements.append("or MEDGEMMA_BASE_URL")

    elif spec.backend_type in ("txgemma_tdc", "embedding_gemma"):
        if hf_info and hf_info["cached"]:
            available = True
            configured = True
            status = "ready_inprocess"
            if spec.backend_type == "embedding_gemma":
                status_detail = (
                    f"Local HF weights cached for {spec.hf_model_id} "
                    "(non-chat capability: embedding; Matryoshka/Soroban ready with deterministic fallback if transformers lacks embedding_gemma2)."
                )
            else:
                status_detail = f"Local HF weights cached for {spec.hf_model_id} (non-chat capability: {spec.capability})."
        else:
            status = "weights_missing"
            status_detail = (
                f"Missing local HF weights {spec.hf_model_id} "
                f"(non-chat capability: {spec.capability}; run hf download {spec.hf_model_id})."
            )
            missing_requirements.append(f"HF weights: {spec.hf_model_id}")
            if spec.hf_model_id:
                missing_requirements.append(f"hf download {spec.hf_model_id}")

    elif spec.backend_type == "ergo_self_hosted":
        ergo_url = (env_map.get("ERGO_BASE_URL") or "").strip()
        if not ergo_url:
            status = "credentials_missing"
            status_detail = "Missing ERGO_BASE_URL for self-hosted Amazon Ergo."
            missing_requirements.append("ERGO_BASE_URL")
        else:
            try:
                validate_endpoint_url(ergo_url, allow_remote=True)
                if _is_loopback_url(ergo_url):
                    requires_cloud = False
                    cost_tier = "free_byo_local"
                    configured = True
                    if p_ergo.get("probed"):
                        available = bool(p_ergo.get("available"))
                        status = "ready_loopback" if available else "daemon_offline"
                        status_detail = (
                            "Self-hosted Amazon Ergo loopback server ready ($0.00)."
                            if available
                            else "Loopback ERGO_BASE_URL configured but daemon offline."
                        )
                        if not available:
                            missing_requirements.append("Start loopback Ergo server at ERGO_BASE_URL")
                    else:
                        available = True
                        status = "ready_loopback"
                        status_detail = "Configured via loopback ERGO_BASE_URL ($0.00 local)."
                else:
                    requires_cloud = True
                    cost_tier = "cloud_paid"
                    configured = True
                    available = True
                    status = "ready_api_key"
                    status_detail = "Configured via remote HTTPS ERGO_BASE_URL (requires Cloud Escalation toggle)."
            except ValueError as exc:
                status = "misconfigured"
                status_detail = f"Invalid ERGO_BASE_URL: {exc}"
                missing_requirements.append("Valid loopback HTTP or remote HTTPS ERGO_BASE_URL")

    elif spec.backend_type == "ergo_bedrock":
        if any(has_env.get(k) for k in ("AWS_BEARER_TOKEN_BEDROCK", "AWS_BEDROCK_API_KEY", "AWS_ACCESS_KEY_ID")):
            available = True
            configured = True
            status = "ready_api_key"
            status_detail = "Configured via AWS Bedrock credentials (requires Cloud Escalation toggle)."
        else:
            status = "credentials_missing"
            status_detail = "Missing AWS Bedrock credentials (AWS_BEARER_TOKEN_BEDROCK / AWS_BEDROCK_API_KEY / AWS_ACCESS_KEY_ID)."
            missing_requirements.append("AWS_BEARER_TOKEN_BEDROCK or AWS_BEDROCK_API_KEY or AWS_ACCESS_KEY_ID")

    elif spec.backend_type == "ergo_openrouter":
        if has_env.get("OPENROUTER_API_KEY"):
            available = True
            configured = True
            status = "ready_api_key"
            status_detail = "Configured via OPENROUTER_API_KEY (requires Cloud Escalation toggle)."
        else:
            status = "credentials_missing"
            status_detail = "Missing OPENROUTER_API_KEY."
            missing_requirements.append("OPENROUTER_API_KEY")

    elif spec.backend_type == "gemini_cli":
        cli_bin = _find_gemini_cli()
        if cli_bin:
            available = True
            configured = True
            status = "ready_cli"
            status_detail = "Configured via local Gemini CLI binary (requires Cloud Escalation toggle)."
        else:
            status = "daemon_offline"
            status_detail = "Gemini CLI binary not found on PATH."
            missing_requirements.append("CLI binary: gemini")

    elif spec.backend_type == "antigravity_cli":
        cli_bin = _find_antigravity_cli()
        if cli_bin:
            available = True
            configured = True
            status = "ready_cli"
            status_detail = "Configured via local Antigravity CLI binary (requires Cloud Escalation toggle)."
        else:
            status = "daemon_offline"
            status_detail = "Antigravity CLI binary (`agy` / `antigravity`) not found on PATH."
            missing_requirements.append("CLI binary: agy or antigravity")

    elif spec.backend_type == "google_genai":
        has_gem_key = bool(
            (env_map.get("GEMINI_API_KEY") or env_map.get("GOOGLE_API_KEY") or "").strip()
        )
        if spec.forward_targeted:
            override_var = spec.env_vars_required[0]
            has_override = bool((env_map.get(override_var) or "").strip())
            enable_fwd = (env_map.get("ZOE_ENABLE_FORWARD_GEMINI") or "").strip().lower() in {"1", "true", "yes"}
            if not has_gem_key:
                status = "credentials_missing"
                status_detail = f"Missing GEMINI_API_KEY / GOOGLE_API_KEY for forward-targeted slot {spec.id}."
                missing_requirements.append("GEMINI_API_KEY or GOOGLE_API_KEY")
            elif not (has_override or enable_fwd):
                status = "backend_unprovisioned"
                status_detail = f"Forward-targeted slot {spec.id} is unprovisioned (set {override_var} to bind live endpoint)."
                missing_requirements.append(override_var)
            else:
                available = True
                configured = True
                status = "ready_api_key"
                status_detail = f"Configured via GEMINI_API_KEY + {override_var} (requires Cloud Escalation toggle)."
        else:
            if has_gem_key:
                available = True
                configured = True
                status = "ready_api_key"
                status_detail = "Configured via GEMINI_API_KEY / GOOGLE_API_KEY (requires Cloud Escalation toggle)."
            else:
                status = "credentials_missing"
                status_detail = "Missing GEMINI_API_KEY or GOOGLE_API_KEY."
                missing_requirements.append("GEMINI_API_KEY or GOOGLE_API_KEY")

    elif spec.backend_type == "world_sim_genie":
        has_gem_key = bool((env_map.get("GEMINI_API_KEY") or env_map.get("GOOGLE_API_KEY") or "").strip())
        has_endpoint = bool((env_map.get("GENIE_4_ENDPOINT") or "").strip())
        if not has_gem_key and not has_endpoint:
            status = "credentials_missing"
            status_detail = "Missing GENIE_4_ENDPOINT and GEMINI_API_KEY (non-chat world_sim forward slot)."
            missing_requirements.append("GENIE_4_ENDPOINT")
        elif not has_endpoint:
            status = "backend_unprovisioned"
            status_detail = "Forward-targeted world_sim slot genie-4 awaits GENIE_4_ENDPOINT."
            missing_requirements.append("GENIE_4_ENDPOINT")
        else:
            available = True
            configured = True
            status = "ready_api_key"
            status_detail = "Genie 4 world_sim slot configured (non-chat capability)."

    elif spec.backend_type in ("openai", "anthropic", "xai", "openrouter"):
        req_var = spec.env_vars_required[0]
        if has_env.get(req_var):
            available = True
            configured = True
            status = "ready_api_key"
            status_detail = f"Configured via {req_var} (requires Cloud Escalation toggle)."
        else:
            status = "credentials_missing"
            status_detail = f"Missing {req_var}."
            missing_requirements.append(req_var)

    entry["available"] = available
    entry["configured"] = configured
    entry["status"] = status
    entry["status_detail"] = _strip_em_dashes(status_detail)
    entry["missing_requirements"] = missing_requirements
    entry["requires_cloud_escalation"] = requires_cloud
    entry["cost_tier"] = cost_tier
    entry["hf_cached"] = bool(hf_info and hf_info["cached"])
    entry["env_configured"] = has_env
    entry["provision_hints"] = _build_provision_hints(base_spec, available=available)
    return entry


def discover_model_catalog(
    *,
    probe_loopback: bool = False,
    hf_home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Discover model availability without paid network calls or leaking secret values."""
    if not isinstance(probe_loopback, bool):
        raise ValueError("probe_loopback must be a boolean")
    env_map = dict(os.environ if env is None else env)
    hub_dir = _resolve_hub_dir(hf_home=hf_home, env=env_map)
    probes = _probe_loopback_services(env_map, probe_loopback=probe_loopback)

    models: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for spec in MODEL_CATALOG:
        item = _evaluate_spec_health(
            spec,
            env_map=env_map,
            hub_dir=hub_dir,
            loopback_probes=probes,
        )
        models.append(item)
        seen_ids.add(spec.id)

    # Populate dynamic ollama:<tag> entries when Ollama daemon is online
    ollama_tags = list(probes.get("ollama_11434", {}).get("models") or [])
    for tag in ollama_tags:
        dyn_id = f"ollama:{tag}"
        if dyn_id not in seen_ids:
            dyn_spec = _make_ollama_tag_spec(dyn_id)
            models.append(
                _evaluate_spec_health(
                    dyn_spec,
                    env_map=env_map,
                    hub_dir=hub_dir,
                    loopback_probes=probes,
                )
            )
            seen_ids.add(dyn_id)

    families: dict[str, list[dict[str, Any]]] = {}
    for item in models:
        families.setdefault(item["family"], []).append(item)

    ready_count = sum(1 for m in models if m["available"])
    chat_ready_count = sum(1 for m in models if m["available"] and m["capability"] == "chat")

    return {
        "contract": CONTRACT,
        "default_model": "auto_local",
        "offline_default_cost_usd": 0.0,
        "probe_loopback": probe_loopback,
        "hf_hub_dir": str(hub_dir),
        "loopback_probes": probes,
        "models": models,
        "families": families,
        "total_models": len(models),
        "ready_models_count": ready_count,
        "ready_chat_models_count": chat_ready_count,
        "network_calls_made": sum(1 for p in probes.values() if p.get("probed")),
        "cloud_cost_usd": 0.0,
        "safety_invariants": dict(SAFETY_INVARIANTS),
        **SAFETY_INVARIANTS,
    }


def _extract_chat_text(resp_obj: Mapping[str, Any]) -> str:
    if isinstance(resp_obj.get("reply"), str) and resp_obj["reply"].strip():
        return resp_obj["reply"].strip()
    if isinstance(resp_obj.get("text"), str) and resp_obj["text"].strip():
        return resp_obj["text"].strip()
    # OpenAI / OpenRouter / xAI / loopback :8080 & :8088 llama-server (with <think> / reasoning_content support)
    choices = resp_obj.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        msg = choices[0].get("message")
        if isinstance(msg, Mapping):
            raw_c = msg.get("content")
            if isinstance(raw_c, str) and raw_c.strip():
                stripped_c = re.sub(r"(?is)^\s*<think>.*?</think>\s*", "", raw_c).strip()
                if stripped_c:
                    return stripped_c
                inner_c = re.sub(r"(?is)</?think>", "", raw_c).strip()
                if inner_c:
                    return inner_c
            for r_key in ("reasoning_content", "reasoning"):
                raw_r = msg.get(r_key)
                if isinstance(raw_r, str) and raw_r.strip():
                    clean_r = re.sub(r"(?is)</?think>", "", raw_r).strip()
                    lines_r = [ln.strip(" -*\t") for ln in clean_r.splitlines() if ln.strip(" -*\t")]
                    return (lines_r[-1] if lines_r else clean_r)[:1200]
        if isinstance(choices[0].get("text"), str) and choices[0]["text"].strip():
            return choices[0]["text"].strip()
    # Ollama /api/chat
    msg_top = resp_obj.get("message")
    if isinstance(msg_top, Mapping) and isinstance(msg_top.get("content"), str):
        return msg_top["content"].strip()
    if isinstance(resp_obj.get("response"), str) and resp_obj["response"].strip():
        return resp_obj["response"].strip()
    # Anthropic /v1/messages
    content_blocks = resp_obj.get("content")
    if isinstance(content_blocks, list):
        parts = [str(b.get("text", "")) for b in content_blocks if isinstance(b, Mapping) and b.get("text")]
        if parts:
            return "\n".join(parts).strip()
    # Gemini API generateContent
    candidates = resp_obj.get("candidates")
    if isinstance(candidates, list) and candidates and isinstance(candidates[0], Mapping):
        cand_parts = candidates[0].get("content", {}).get("parts", [])
        if isinstance(cand_parts, list):
            parts = [str(p.get("text", "")) for p in cand_parts if isinstance(p, Mapping) and p.get("text")]
            if parts:
                return "\n".join(parts).strip()
    # Bedrock Converse
    blocks = resp_obj.get("output", {}).get("message", {}).get("content", [])
    if isinstance(blocks, list):
        parts = [str(b.get("text", "")) for b in blocks if isinstance(b, Mapping) and b.get("text")]
        if parts:
            return "\n".join(parts).strip()
    return ""


def _extract_logprobs_from_response(
    resp_obj: Mapping[str, Any],
) -> tuple[list[dict[str, Any]] | None, dict[str, float] | None, str]:
    """Extract normalized token logprobs / top_logprobs from compatible responses."""
    # 1. Direct top_logprobs dict supplied (e.g., local engine or test payload)
    direct_top = resp_obj.get("top_logprobs")
    if isinstance(direct_top, Mapping) and direct_top:
        probs: dict[str, float] = {}
        for tok, val in direct_top.items():
            try:
                f = float(val)
                probs[str(tok)] = f if 0.0 <= f <= 1.0 else min(1.0, max(0.0, math.exp(f)))
            except (TypeError, ValueError, OverflowError):
                continue
        if probs:
            return [{"token": next(iter(probs)), "top_logprobs": probs}], probs, "topk_truncated"

    # 2. OpenAI / OpenRouter / compatible choices[0].logprobs.content
    choices = resp_obj.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        lp_root = choices[0].get("logprobs")
        if isinstance(lp_root, Mapping):
            content_list = lp_root.get("content")
            if isinstance(content_list, list) and content_list:
                steps: list[dict[str, Any]] = []
                first_top: dict[str, float] | None = None
                for item in content_list:
                    if not isinstance(item, Mapping):
                        continue
                    tok = str(item.get("token", ""))
                    raw_lp = item.get("logprob")
                    top_list = item.get("top_logprobs") or []
                    top_map: dict[str, float] = {}
                    if isinstance(top_list, list):
                        for cand in top_list:
                            if not isinstance(cand, Mapping):
                                continue
                            ctok = str(cand.get("token", ""))
                            clp = cand.get("logprob")
                            if clp is None:
                                continue
                            try:
                                cprob = min(1.0, max(0.0, math.exp(float(clp))))
                                top_map[ctok] = round(cprob, 8)
                            except (TypeError, ValueError, OverflowError):
                                continue
                    if not top_map and raw_lp is not None:
                        try:
                            top_map[tok] = round(min(1.0, max(0.0, math.exp(float(raw_lp)))), 8)
                        except (TypeError, ValueError, OverflowError):
                            pass
                    if top_map and first_top is None:
                        first_top = top_map
                    steps.append(
                        {
                            "token": tok,
                            "logprob": float(raw_lp) if raw_lp is not None else None,
                            "top_logprobs": top_map,
                        }
                    )
                if steps:
                    return steps, first_top, "topk_truncated" if first_top else "hidden_blackbox"

    # 3. Gemini API logprobsResult
    candidates = resp_obj.get("candidates")
    if isinstance(candidates, list) and candidates and isinstance(candidates[0], Mapping):
        lp_res = candidates[0].get("logprobsResult")
        if isinstance(lp_res, Mapping):
            top_cands = lp_res.get("topCandidates")
            if isinstance(top_cands, list) and top_cands:
                steps = []
                first_top = None
                for step in top_cands:
                    if not isinstance(step, Mapping):
                        continue
                    cands = step.get("candidates") or []
                    top_map = {}
                    for cand in cands:
                        if not isinstance(cand, Mapping):
                            continue
                        ctok = str(cand.get("token", ""))
                        clp = cand.get("logProbability")
                        if clp is None:
                            continue
                        try:
                            top_map[ctok] = round(min(1.0, max(0.0, math.exp(float(clp)))), 8)
                        except (TypeError, ValueError, OverflowError):
                            continue
                    if top_map and first_top is None:
                        first_top = top_map
                    if top_map:
                        steps.append({"token": next(iter(top_map)), "top_logprobs": top_map})
                if steps:
                    return steps, first_top, "topk_truncated"

    return None, None, "hidden_blackbox"


def _extract_tokens_used(resp_obj: Mapping[str, Any]) -> int:
    usage = resp_obj.get("usage")
    if isinstance(usage, Mapping):
        tot = usage.get("total_tokens")
        if isinstance(tot, int) and tot >= 0:
            return tot
        inp = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        out = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        return max(0, inp + out)
    um = resp_obj.get("usageMetadata")
    if isinstance(um, Mapping):
        tot = um.get("totalTokenCount")
        if isinstance(tot, int) and tot >= 0:
            return tot
    return 0


def _run_eliza_gear1(prompt: str) -> str:
    """Zero-cloud <5 ms Gear-1 ELIZA fallback via zoe_autonomy.zoe_eliza or pure-stdlib fallback."""
    clean = _strip_em_dashes(prompt).strip()
    try:
        from zoe_autonomy.zoe_eliza import ZoeElizaEngine

        eng = ZoeElizaEngine(default_gear="gear1")
        doc = eng.respond(clean, gear="gear1")
        reply = str(doc.get("reply") or "").strip()
        if reply:
            return _sanitize_output(reply)
    except Exception:
        pass

    try:
        try:
            import zoe_equation_core as zeq
        except ImportError:
            from desktop import zoe_equation_core as zeq  # type: ignore[no-redef]

        ev = zeq.evaluate_zoe_turn(
            prompt=clean or "status",
            reply="offline gear1 status",
            selected_sister="zoe",
        )
        a_tau = ev.get("metacognition", {}).get("a_tau", 1)
        m4 = ev.get("metacognition", {}).get("m4_root_sharpness", 0.5)
        return (
            f"We verified your request offline ($0.00, A_tau={a_tau}, M4^(1/4)={m4}). "
            "No local neural daemon is active right now, so we are holding bounded Gear-1 advisory mode; "
            "let us choose a cached model or verify local weights together."
        )
    except Exception:
        return (
            "We received your query in offline Gear-1 mode ($0.00, advisory_only=True). "
            "Local weights are not loaded right now, so we can inspect cached models or narrow the question together."
        )


def _format_messages_as_prompt(messages: Sequence[Mapping[str, Any]]) -> str:
    parts: list[str] = []
    for msg in messages:
        role = str(msg.get("role") or "user").strip().upper()
        content = _strip_em_dashes(redact_router_secrets(str(msg.get("content") or ""))[0]).strip()
        if content:
            parts.append(f"{role}: {content}")
    joined = "\n\n".join(parts)
    if len(joined) > MAX_CLI_PROMPT_CHARS:
        joined = joined[:MAX_CLI_PROMPT_CHARS]
    return joined


def _sanitize_outbound_messages(messages: Sequence[Mapping[str, Any]]) -> tuple[list[dict[str, str]], list[str]]:
    clean_msgs: list[dict[str, str]] = []
    redactions: set[str] = set()
    for msg in messages:
        role = str(msg.get("role") or "user").strip().lower()
        if role not in {"system", "user", "assistant"}:
            role = "user"
        raw_content = str(msg.get("content") or "")
        redacted, cats = redact_router_secrets(_strip_em_dashes(raw_content))
        redactions.update(cats)
        clean_msgs.append({"role": role, "content": redacted})
    return clean_msgs, sorted(redactions)


def invoke_model_adapter(
    model_id: str | None,
    messages: Sequence[Mapping[str, Any]] | str,
    *,
    allow_cloud_escalation: bool = False,
    quarantined: bool = False,
    tau: float = 0.05,
    steer_metacognition: bool = True,
    probe_loopback: bool = False,
    hf_home: Path | None = None,
    env: Mapping[str, str] | None = None,
    timeout_sec: float = MAX_HTTP_TIMEOUT_SEC,
    max_tokens: int = 512,
    temperature: float = 0.2,
    include_logprobs: bool = False,
    transport: Callable[..., Mapping[str, Any]] | None = None,
    inprocess_runner: Callable[..., Mapping[str, Any]] | None = None,
) -> AdapterResult:
    """Invoke a model through Zoe's unified security, cost ($0.00), and capability gates."""
    t0 = time.monotonic()
    _ = tau, steer_metacognition  # Reserved for caller/runtime coupling
    env_map = dict(os.environ if env is None else env)

    if not isinstance(allow_cloud_escalation, bool):
        raise ValueError("allow_cloud_escalation must be a boolean")
    if not isinstance(quarantined, bool):
        raise ValueError("quarantined must be a boolean")

    if isinstance(messages, str):
        msg_list: list[Mapping[str, Any]] = [{"role": "user", "content": messages}]
    else:
        msg_list = list(messages)

    clean_messages, msg_redactions = _sanitize_outbound_messages(msg_list)
    user_text = "\n".join(m["content"] for m in clean_messages if m["role"] == "user").strip()
    if not user_text and clean_messages:
        user_text = clean_messages[-1]["content"]

    raw_id = str(model_id or "").strip() or "auto_local"
    norm_id = normalize_model_id(raw_id)

    # Resolve ModelSpec cleanly (never crash on unprovisioned/unknown IDs)
    if norm_id in _SPEC_BY_ID:
        spec = _SPEC_BY_ID[norm_id]
    elif norm_id.startswith("ollama:"):
        spec = _make_ollama_tag_spec(norm_id)
    else:
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=norm_id,
            model_used=raw_id,
            provider_used="unprovisioned",
            backend_type="unprovisioned",
            status="backend_unprovisioned",
            error=f"Unknown or unprovisioned model_id {raw_id!r}. Inspect /api/models/catalog for supported models.",
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=msg_redactions,
        )

    # 1. Capability gate: reject non-chat models cleanly
    if spec.capability != "chat":
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=spec.hf_model_id or spec.api_model_id or spec.id,
            provider_used=spec.provider,
            backend_type=spec.backend_type,
            status="non_chat_model",
            error=f"Model {spec.id!r} has non-chat capability {spec.capability!r} and cannot handle chat completion requests.",
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=msg_redactions,
        )

    # 2. Pre-flight Clinical Safety & Kevlar CDR gate
    clin_blocked, kev_blocked, gate_reason, gate_secrets = _pre_flight_safety_and_kevlar(user_text)
    all_redactions = sorted(set(msg_redactions + gate_secrets))
    if clin_blocked or kev_blocked:
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=spec.id,
            provider_used=spec.provider,
            backend_type=spec.backend_type,
            status="blocked_by_clinical_gate" if clin_blocked else "blocked_by_kevlar",
            error=_sanitize_output(gate_reason),
            quarantined=quarantined,
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )

    hub_dir = _resolve_hub_dir(hf_home=hf_home, env=env_map)
    probes = _probe_loopback_services(env_map, probe_loopback=probe_loopback)
    health = _evaluate_spec_health(spec, env_map=env_map, hub_dir=hub_dir, loopback_probes=probes)
    effective_requires_cloud = bool(health["requires_cloud_escalation"])

    # 3. Kevlar quarantine egress suppression
    if quarantined and (effective_requires_cloud or spec.backend_type in {"openai", "anthropic", "xai", "openrouter", "google_genai", "ergo_bedrock", "ergo_openrouter", "gemini_cli", "antigravity_cli"}):
        if spec.id == "auto_local":
            eliza_reply = _run_eliza_gear1(user_text)
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id="eliza-gear1",
                model_used="local-eliza-gear1",
                provider_used="local_inprocess",
                backend_type="eliza_gear1",
                status="quarantined_offline_fallback",
                reply=eliza_reply,
                quarantined=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=spec.api_model_id or spec.id,
            provider_used=spec.provider,
            backend_type=spec.backend_type,
            status="quarantined",
            error="Kevlar quarantine suppressed remote call.",
            quarantined=True,
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )

    # 4. Strict $0.00 Cloud Escalation Gate
    if effective_requires_cloud and not allow_cloud_escalation:
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=spec.api_model_id or spec.hf_model_id or spec.id,
            provider_used=spec.provider,
            backend_type=spec.backend_type,
            status="blocked_by_cloud_gate",
            error=(
                "Cloud escalation disabled ($0.00 offline local policy). "
                "Enable Cloud Escalation in UI or pass allow_cloud_escalation=True."
            ),
            blocked_by_cloud_gate=True,
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )

    # 5. Honest missing-weights / missing-credentials / daemon-offline refusal (when no test transport overrides)
    _unprobed_local_daemon = (
        not probe_loopback
        and health.get("status") != "misconfigured"
        and (
            spec.backend_type in ("openai_compatible_loopback", "ollama")
            or spec.id in ("gemma-4-e4b", "gemma-4-26b")
        )
    )
    if not health["available"] and not _unprobed_local_daemon and transport is None and inprocess_runner is None:
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=spec.api_model_id or spec.hf_model_id or spec.id,
            provider_used=spec.provider,
            backend_type=spec.backend_type,
            status=str(health["status"]),
            error=str(health["status_detail"]),
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
            metadata={"missing_requirements": list(health["missing_requirements"])},
        )

    bounded_timeout = min(max(0.5, float(timeout_sec)), MAX_HTTP_TIMEOUT_SEC)

    # 6. Dispatch by backend_type
    # 6a. Deterministic Gear-1 ELIZA
    if spec.backend_type == "eliza_gear1":
        reply = _run_eliza_gear1(user_text)
        return AdapterResult(
            ok=True,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used="local-eliza-gear1",
            provider_used="local_inprocess",
            backend_type="eliza_gear1",
            status="ok",
            reply=reply,
            supports_whitebox_7eq=False,
            tomography_source="blackbox_simplex_proxy",
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )

    # 6b. auto_local virtual router
    if spec.backend_type == "auto_local":
        if not quarantined and inprocess_runner is None and probes.get("qwen4_8088", {}).get("available"):
            q4_res = invoke_model_adapter(
                "qwen4-35b-a3b",
                clean_messages,
                allow_cloud_escalation=False,
                quarantined=quarantined,
                probe_loopback=probe_loopback,
                hf_home=hf_home,
                env=env_map,
                timeout_sec=bounded_timeout,
                max_tokens=max_tokens,
                temperature=temperature,
                include_logprobs=True,
                transport=transport,
            )
            if q4_res.ok:
                return replace(q4_res, model_id=raw_id)
        qwen_cached = _scan_hf_weights("Qwen/Qwen2.5-0.5B-Instruct", hub_dir=hub_dir)["cached"]
        smol_cached = _scan_hf_weights("HuggingFaceTB/SmolLM2-135M-Instruct", hub_dir=hub_dir)["cached"]
        if inprocess_runner is not None and (qwen_cached or smol_cached):
            target_spec = _SPEC_BY_ID["qwen2.5-0.5b" if qwen_cached else "smollm2-135m"]
            try:
                raw_res = inprocess_runner(target_spec, clean_messages, {"max_tokens": max_tokens, "temperature": temperature})
                reply_txt = _sanitize_output(_extract_chat_text(raw_res))
                if reply_txt:
                    steps, top_lp, lp_src = _extract_logprobs_from_response(raw_res)
                    return AdapterResult(
                        ok=True,
                        model_id=raw_id,
                        resolved_model_id=target_spec.id,
                        model_used=target_spec.hf_model_id or target_spec.id,
                        provider_used="local_inprocess",
                        backend_type="local_inprocess",
                        status="ok",
                        reply=reply_txt,
                        supports_whitebox_7eq=True,
                        tomography_source="whitebox_pytorch",
                        logprobs=steps,
                        top_logprobs=top_lp,
                        logprob_source="whitebox_full" if top_lp else lp_src,
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        secret_redactions=all_redactions,
                        metadata=dict(raw_res.get("metadata") or {}),
                    )
            except Exception:
                pass
        if not quarantined and (transport is not None or probes.get("loopback_8080", {}).get("available")):
            loop_res = invoke_model_adapter(
                "loopback-8080",
                clean_messages,
                allow_cloud_escalation=False,
                quarantined=quarantined,
                probe_loopback=probe_loopback,
                hf_home=hf_home,
                env=env_map,
                timeout_sec=bounded_timeout,
                max_tokens=max_tokens,
                temperature=temperature,
                include_logprobs=include_logprobs,
                transport=transport,
            )
            if loop_res.ok:
                return loop_res
        eliza_reply = _run_eliza_gear1(user_text)
        return AdapterResult(
            ok=True,
            model_id=raw_id,
            resolved_model_id="eliza-gear1",
            model_used="local-eliza-gear1",
            provider_used="local_inprocess",
            backend_type="eliza_gear1",
            status="ok",
            reply=eliza_reply,
            supports_whitebox_7eq=False,
            tomography_source="blackbox_simplex_proxy",
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )

    # 6c. Local in-process HF models (Qwen2.5, SmolLM2, Gemma 4)
    if spec.backend_type == "local_inprocess":
        if inprocess_runner is not None:
            try:
                raw_res = inprocess_runner(spec, clean_messages, {"max_tokens": max_tokens, "temperature": temperature})
                reply_txt = _sanitize_output(_extract_chat_text(raw_res))
                if not reply_txt:
                    raise ValueError(f"Empty response from in-process runner for {spec.id}")
                steps, top_lp, lp_src = _extract_logprobs_from_response(raw_res)
                return AdapterResult(
                    ok=True,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.hf_model_id or spec.id,
                    provider_used="local_inprocess",
                    backend_type="local_inprocess",
                    status="ok",
                    reply=reply_txt,
                    supports_whitebox_7eq=True,
                    tomography_source="whitebox_pytorch",
                    logprobs=steps,
                    top_logprobs=top_lp,
                    logprob_source="whitebox_full" if top_lp else lp_src,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                    metadata=dict(raw_res.get("metadata") or {}),
                )
            except Exception as exc:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.hf_model_id or spec.id,
                    provider_used="local_inprocess",
                    backend_type="local_inprocess",
                    status="error",
                    error=_sanitize_output(f"In-process model error ({type(exc).__name__}): {exc}"),
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
        # Try loopback :8080 if transport supplied or loopback online
        if not quarantined and (transport is not None or probes.get("loopback_8080", {}).get("available")):
            if spec.id == "qwen4-35b-a3b":
                base_url = (env_map.get("ZOE_QWEN4_URL") or env_map.get("ZOE_LLM_URL") or DEFAULT_QWEN4_8088_URL).strip()
            else:
                base_url = (env_map.get("ZOE_LLM_URL") or env_map.get("LOCAL_QWEN_URL") or DEFAULT_LOOPBACK_8080_URL).strip()
            chat_url = _normalize_openai_chat_url(base_url, allow_remote=False)
            body: dict[str, Any] = {
                "model": spec.hf_model_id or spec.id,
                "messages": clean_messages,
                "max_tokens": int(max_tokens),
                "temperature": float(temperature),
            }
            if include_logprobs:
                body["logprobs"] = True
                body["top_logprobs"] = 5
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            try:
                resp_obj = (
                    transport(chat_url, headers, _redact_nested(body))
                    if transport is not None
                    else _hardened_http_post_json(chat_url, headers, body, allow_remote=False, timeout_sec=bounded_timeout)
                )
                reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
                if not reply_txt:
                    raise ValueError("Empty reply from loopback server")
                steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
                return AdapterResult(
                    ok=True,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.hf_model_id or spec.id,
                    provider_used="local_loopback",
                    backend_type="openai_compatible_loopback",
                    status="ok",
                    reply=reply_txt,
                    network_calls_made=1,
                    supports_whitebox_7eq=False,
                    tomography_source="blackbox_simplex_proxy",
                    logprobs=steps,
                    top_logprobs=top_lp,
                    logprob_source=lp_src,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            except Exception as exc:
                if spec.id not in ("gemma-4-e4b", "gemma-4-26b"):
                    return AdapterResult(
                        ok=False,
                        model_id=raw_id,
                        resolved_model_id=spec.id,
                        model_used=spec.hf_model_id or spec.id,
                        provider_used="local_loopback",
                        backend_type="local_inprocess",
                        status="daemon_offline",
                        error=_sanitize_output(f"Local loopback failed ({type(exc).__name__}): {exc}"),
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        secret_redactions=all_redactions,
                    )
                _loopback_8080_err = exc
        # ZOE_FUZZY_TRACE_V26: $0.00 local Ollama fallback for Gemma-4 cross-family refereeing
        if spec.id in ("gemma-4-e4b", "gemma-4-26b") and not quarantined:
            gemma_tag = "gemma4:e4b" if spec.id == "gemma-4-e4b" else "gemma4:26b"
            ollama_probe = probes.get("ollama_11434", {})
            if transport is not None or (not ollama_probe.get("probed")) or ollama_probe.get("available") or env_map.get("OLLAMA_HOST") or env_map.get("OLLAMA_BASE_URL"):
                ollama_base = (env_map.get("OLLAMA_BASE_URL") or env_map.get("OLLAMA_HOST") or DEFAULT_OLLAMA_URL).strip()
                if "://" not in ollama_base:
                    ollama_base = f"http://{ollama_base}"
                try:
                    chat_url = validate_endpoint_url(ollama_base.rstrip("/") + "/api/chat", allow_remote=False)
                    _g4_think = str(env_map.get("ZOE_GEMMA4_ENABLE_THINKING") or "").strip().lower() in ("1", "true", "yes", "on")
                    body: dict[str, Any] = {
                        "model": gemma_tag,
                        "stream": False,
                        "think": _g4_think,
                        "messages": clean_messages,
                        "options": {"num_predict": max(32, min(int(max_tokens or 256), 1024))},
                    }
                    headers = {"Content-Type": "application/json", "Accept": "application/json"}
                    _g4_to = max(bounded_timeout, MAX_LOCAL_LOOPBACK_TIMEOUT_SEC)
                    resp_obj = (
                        transport(chat_url, headers, _redact_nested(body))
                        if transport is not None
                        else _hardened_http_post_json(chat_url, headers, body, allow_remote=False, timeout_sec=_g4_to)
                    )
                    reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
                    if reply_txt:
                        return AdapterResult(
                            ok=True,
                            model_id=raw_id,
                            resolved_model_id=spec.id,
                            model_used=gemma_tag,
                            provider_used="local_ollama",
                            backend_type="ollama",
                            status="ok",
                            reply=reply_txt,
                            network_calls_made=1,
                            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                            secret_redactions=all_redactions,
                        )
                except Exception as ollama_exc:
                    if "_loopback_8080_err" in locals():
                        return AdapterResult(
                            ok=False,
                            model_id=raw_id,
                            resolved_model_id=spec.id,
                            model_used=spec.hf_model_id or spec.id,
                            provider_used="local_loopback",
                            backend_type="local_inprocess",
                            status="daemon_offline",
                            error=_sanitize_output(f"Local loopback & Ollama failed ({type(ollama_exc).__name__}): {ollama_exc}"),
                            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                            secret_redactions=all_redactions,
                        )
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=spec.hf_model_id or spec.id,
            provider_used="local_inprocess",
            backend_type="local_inprocess",
            status="backend_unprovisioned",
            error=f"Model {spec.id} requires an inprocess_runner callback, loopback :8080, or local Ollama server.",
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )

    # 6d. Loopback :8080 OpenAI-compatible
    if spec.backend_type == "openai_compatible_loopback":
        if quarantined:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.id,
                provider_used="local_loopback",
                backend_type=spec.backend_type,
                status="quarantined",
                error="Kevlar quarantine suppressed loopback HTTP call.",
                quarantined=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        if spec.id == "qwen4-35b-a3b":
            base_url = (env_map.get("ZOE_QWEN4_URL") or env_map.get("ZOE_LLM_URL") or DEFAULT_QWEN4_8088_URL).strip()
            try:
                _q4_to = float(env_map.get("ZOE_QWEN4_TIMEOUT_SEC") or MAX_LOCAL_LOOPBACK_TIMEOUT_SEC)
            except (TypeError, ValueError):
                _q4_to = MAX_LOCAL_LOOPBACK_TIMEOUT_SEC
            loopback_timeout = min(300.0, max(bounded_timeout, _q4_to))
        else:
            base_url = (env_map.get("ZOE_LLM_URL") or env_map.get("LOCAL_QWEN_URL") or DEFAULT_LOOPBACK_8080_URL).strip()
            loopback_timeout = bounded_timeout
        try:
            chat_url = _normalize_openai_chat_url(base_url, allow_remote=False)
            probe_bucket = "qwen4_8088" if spec.id == "qwen4-35b-a3b" else "loopback_8080"
            adv = list(probes.get(probe_bucket, {}).get("models") or [])
            chosen = adv[0] if adv else (spec.api_model_id or "Qwen/Qwen2.5-0.5B-Instruct")
            body = {
                "model": chosen,
                "messages": clean_messages,
                "max_tokens": int(max_tokens),
                "temperature": float(temperature),
            }
            if spec.id == "qwen4-35b-a3b" and env_map.get("ZOE_QWEN4_ENABLE_THINKING", "").strip().lower() not in ("1", "true", "yes"):
                body["chat_template_kwargs"] = {"enable_thinking": False}
            if include_logprobs or spec.id == "qwen4-35b-a3b":
                body["logprobs"] = True
                body["top_logprobs"] = 16 if spec.id == "qwen4-35b-a3b" else 5
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            if transport is not None:
                resp_obj = transport(chat_url, headers, _redact_nested(body))
            else:
                try:
                    resp_obj = _hardened_http_post_json(chat_url, headers, body, allow_remote=False, timeout_sec=loopback_timeout)
                except urllib.error.HTTPError as http_err:
                    if http_err.code != 400 or not any(k in body for k in ("logprobs", "chat_template_kwargs")):
                        raise
                    fallback_body = {k: v for k, v in body.items() if k not in ("logprobs", "top_logprobs", "chat_template_kwargs")}
                    resp_obj = _hardened_http_post_json(chat_url, headers, fallback_body, allow_remote=False, timeout_sec=loopback_timeout)
            reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
            if not reply_txt:
                raise ValueError("Empty reply from loopback server")
            steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
            wb_ok = bool(spec.supports_whitebox_7eq or top_lp)
            tomo_src = (
                "whitebox_qwen4_top16"
                if (spec.id == "qwen4-35b-a3b" and top_lp)
                else ("whitebox_openai_logprobs" if top_lp else "blackbox_simplex_proxy")
            )
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen,
                provider_used="local_loopback",
                backend_type=spec.backend_type,
                status="ok",
                reply=reply_txt,
                network_calls_made=1,
                supports_whitebox_7eq=wb_ok,
                tomography_source=tomo_src,
                logprobs=steps,
                top_logprobs=top_lp,
                logprob_source="whitebox_full" if top_lp else lp_src,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.id,
                provider_used="local_loopback",
                backend_type=spec.backend_type,
                status="daemon_offline",
                error=_sanitize_output(
                    f"Loopback {':8088' if spec.id == 'qwen4-35b-a3b' else ':8080'} ({base_url}) unavailable ({type(exc).__name__}): {exc}"
                ),
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # 6e. Ollama local daemon
    if spec.backend_type == "ollama":
        if quarantined:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.api_model_id or spec.id,
                provider_used="local_ollama",
                backend_type="ollama",
                status="quarantined",
                error="Kevlar quarantine suppressed Ollama call.",
                quarantined=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        ollama_base = (env_map.get("OLLAMA_BASE_URL") or env_map.get("OLLAMA_HOST") or DEFAULT_OLLAMA_URL).strip()
        if "://" not in ollama_base:
            ollama_base = f"http://{ollama_base}"
        try:
            chat_url = validate_endpoint_url(ollama_base.rstrip("/") + "/api/chat", allow_remote=False)
            ollama_models = list(probes.get("ollama_11434", {}).get("models") or [])
            chosen_tag = spec.api_model_id or (ollama_models[0] if ollama_models else "qwen2.5:0.5b")
            body = {
                "model": chosen_tag,
                "stream": False,
                "messages": clean_messages,
            }
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            resp_obj = (
                transport(chat_url, headers, _redact_nested(body))
                if transport is not None
                else _hardened_http_post_json(chat_url, headers, body, allow_remote=False, timeout_sec=bounded_timeout)
            )
            reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
            if not reply_txt:
                raise ValueError("Empty reply from Ollama")
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_tag,
                provider_used="local_ollama",
                backend_type="ollama",
                status="ok",
                reply=reply_txt,
                network_calls_made=1,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.api_model_id or spec.id,
                provider_used="local_ollama",
                backend_type="ollama",
                status="daemon_offline",
                error=_sanitize_output(f"Ollama unavailable ({type(exc).__name__}): {exc}"),
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # 6f. MedGemma 1 & 2 adapter
    if spec.backend_type == "medgemma_adapter":
        if inprocess_runner is not None and health.get("hf_cached"):
            try:
                raw_res = inprocess_runner(spec, clean_messages, {"max_tokens": max_tokens, "temperature": temperature})
                reply_txt = _sanitize_output(_extract_chat_text(raw_res))
                if reply_txt:
                    steps, top_lp, lp_src = _extract_logprobs_from_response(raw_res)
                    return AdapterResult(
                        ok=True,
                        model_id=raw_id,
                        resolved_model_id=spec.id,
                        model_used=spec.hf_model_id or spec.id,
                        provider_used="medgemma",
                        backend_type="medgemma_adapter",
                        status="ok",
                        reply=reply_txt,
                        supports_whitebox_7eq=True,
                        tomography_source="whitebox_pytorch",
                        logprobs=steps,
                        top_logprobs=top_lp,
                        logprob_source="whitebox_full" if top_lp else lp_src,
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        secret_redactions=all_redactions,
                    )
            except Exception as exc:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.hf_model_id or spec.id,
                    provider_used="medgemma",
                    backend_type="medgemma_adapter",
                    status="error",
                    error=_sanitize_output(f"MedGemma in-process error ({type(exc).__name__}): {exc}"),
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )

        mg_remote = (env_map.get("MEDGEMMA_REMOTE_URL") or "").strip()
        mg_base = (env_map.get("MEDGEMMA_BASE_URL") or "").strip()
        use_remote = bool(allow_cloud_escalation and mg_remote)
        target_base = mg_remote if use_remote else (mg_base or DEFAULT_LOOPBACK_8080_URL)
        if use_remote and quarantined:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.hf_model_id or spec.id,
                provider_used="medgemma",
                backend_type="medgemma_adapter",
                status="quarantined",
                error="Kevlar quarantine suppressed remote MedGemma call.",
                quarantined=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        try:
            chat_url = _normalize_openai_chat_url(target_base, allow_remote=use_remote)
            body = {
                "model": spec.hf_model_id or spec.id,
                "messages": clean_messages,
                "max_tokens": int(max_tokens),
                "temperature": float(temperature),
            }
            if include_logprobs:
                body["logprobs"] = True
                body["top_logprobs"] = 5
            headers = {"Content-Type": "application/json", "Accept": "application/json"}
            hf_tok = (env_map.get("HF_TOKEN") or "").strip()
            if use_remote and hf_tok:
                headers["Authorization"] = f"Bearer {hf_tok}"
            resp_obj = (
                transport(chat_url, headers, _redact_nested(body))
                if transport is not None
                else _hardened_http_post_json(chat_url, headers, body, allow_remote=use_remote, timeout_sec=bounded_timeout)
            )
            reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
            if not reply_txt:
                raise RuntimeError("Empty reply from MedGemma endpoint")
            steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.hf_model_id or spec.id,
                provider_used="medgemma",
                backend_type="medgemma_adapter",
                status="ok",
                reply=reply_txt,
                cloud_escalated=use_remote,
                network_calls_made=1,
                tokens_used=_extract_tokens_used(resp_obj),
                logprobs=steps,
                top_logprobs=top_lp,
                logprob_source=lp_src,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except ValueError as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.hf_model_id or spec.id,
                provider_used="medgemma",
                backend_type="medgemma_adapter",
                status="misconfigured",
                error=_sanitize_output(f"MedGemma URL misconfigured ({type(exc).__name__}): {exc}"),
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.hf_model_id or spec.id,
                provider_used="medgemma",
                backend_type="medgemma_adapter",
                status="daemon_offline",
                error=_sanitize_output(f"MedGemma endpoint unavailable ({type(exc).__name__}): {exc}"),
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # 6g. CLI Subprocesses (gemini-cli, antigravity-cli) - shell=False, stdin=DEVNULL, read-only flags
    if spec.backend_type in ("gemini_cli", "antigravity_cli"):
        cli_bin = _find_gemini_cli() if spec.backend_type == "gemini_cli" else _find_antigravity_cli()
        if not cli_bin and transport is None:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.id,
                provider_used="google",
                backend_type=spec.backend_type,
                status="daemon_offline",
                error=str(health["status_detail"]),
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        bounded_prompt = _format_messages_as_prompt(clean_messages)
        if spec.backend_type == "gemini_cli":
            cmd = [cli_bin or "gemini", "-p", bounded_prompt, "--output-format", "text"]
        else:
            cmd = [
                cli_bin or "agy",
                "--disable-slash-commands",
                "--output-format",
                "text",
                "-p",
                bounded_prompt,
            ]
        try:
            if transport is not None:
                resp_obj = transport(cmd[0], {"cmd": " ".join(cmd[:4])}, {"cmd": cmd, "prompt": bounded_prompt})
                reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
                rc = int(resp_obj.get("returncode", 0))
                if rc != 0 or not reply_txt:
                    raise RuntimeError(str(resp_obj.get("error") or f"CLI exited {rc}"))
            else:
                proc = subprocess.run(
                    cmd,
                    shell=False,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=bounded_timeout,
                    check=False,
                )
                stdout = (proc.stdout or "")[:MAX_RESPONSE_BYTES]
                if proc.returncode != 0:
                    err_msg = (proc.stderr or stdout or f"exit code {proc.returncode}").strip()[:300]
                    return AdapterResult(
                        ok=False,
                        model_id=raw_id,
                        resolved_model_id=spec.id,
                        model_used=spec.id,
                        provider_used="google",
                        backend_type=spec.backend_type,
                        status="credentials_missing" if "auth" in err_msg.lower() else "error",
                        error=_sanitize_output(f"{spec.id} failed ({proc.returncode}): {err_msg}"),
                        cloud_escalated=True,
                        external_actions=0,
                        latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                        secret_redactions=all_redactions,
                    )
                reply_txt = _sanitize_output(stdout)
                if not reply_txt:
                    raise ValueError(f"Empty output from {spec.id}")
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.id,
                provider_used="google",
                backend_type=spec.backend_type,
                status="ok",
                reply=reply_txt,
                cloud_escalated=True,
                network_calls_made=1,
                external_actions=0,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.id,
                provider_used="google",
                backend_type=spec.backend_type,
                status="error",
                error=_sanitize_output(f"{spec.id} error ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                external_actions=0,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # 6h. Google Gemini REST API
    if spec.backend_type == "google_genai":
        api_key = (env_map.get("GEMINI_API_KEY") or env_map.get("GOOGLE_API_KEY") or "").strip()
        if not api_key and transport is None:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=spec.api_model_id or spec.id,
                provider_used="google",
                backend_type="google_genai",
                status="credentials_missing",
                error="Missing GEMINI_API_KEY or GOOGLE_API_KEY.",
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        if spec.forward_targeted and transport is None:
            override_var = spec.env_vars_required[0]
            override_model = (env_map.get(override_var) or "").strip()
            enable_fwd = (env_map.get("ZOE_ENABLE_FORWARD_GEMINI") or "").strip().lower() in {"1", "true", "yes"}
            if not (override_model or enable_fwd):
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.api_model_id or spec.id,
                    provider_used="google",
                    backend_type="google_genai",
                    status="backend_unprovisioned",
                    error=str(health["status_detail"]),
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            api_model = override_model or (spec.api_model_id or spec.id)
        else:
            api_model = spec.api_model_id or spec.id

        url_str = f"{DEFAULT_GEMINI_API_BASE}/{api_model}:generateContent"
        try:
            url = validate_endpoint_url(url_str, allow_remote=True)
            sys_parts = [m["content"] for m in clean_messages if m["role"] == "system"]
            contents = [
                {
                    "role": "model" if m["role"] == "assistant" else "user",
                    "parts": [{"text": m["content"]}],
                }
                for m in clean_messages
                if m["role"] != "system"
            ]
            if not contents:
                contents = [{"role": "user", "parts": [{"text": user_text}]}]
            body: dict[str, Any] = {
                "contents": contents,
                "generationConfig": {
                    "temperature": float(temperature),
                    "maxOutputTokens": int(max_tokens),
                },
            }
            if include_logprobs:
                body["generationConfig"]["responseLogprobs"] = True
                body["generationConfig"]["logprobs"] = 5
            if sys_parts:
                body["systemInstruction"] = {"parts": [{"text": "\n".join(sys_parts)}]}
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "x-goog-api-key": api_key,
            }
            resp_obj = (
                transport(url, headers, _redact_nested(body))
                if transport is not None
                else _hardened_http_post_json(url, headers, body, allow_remote=True, timeout_sec=bounded_timeout)
            )
            reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
            if not reply_txt:
                raise RuntimeError("Empty reply from Gemini API")
            steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=api_model,
                provider_used="google",
                backend_type="google_genai",
                status="ok",
                reply=reply_txt,
                cloud_escalated=True,
                network_calls_made=1,
                tokens_used=_extract_tokens_used(resp_obj),
                logprobs=steps,
                top_logprobs=top_lp,
                logprob_source=lp_src,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except ValueError as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=api_model,
                provider_used="google",
                backend_type="google_genai",
                status="misconfigured",
                error=_sanitize_output(f"Gemini API URL misconfigured ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=api_model,
                provider_used="google",
                backend_type="google_genai",
                status="error",
                error=_sanitize_output(f"Gemini API error ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # 6i. Amazon Ergo (self-hosted, bedrock, openrouter)
    if spec.backend_type in ("ergo_self_hosted", "ergo_bedrock", "ergo_openrouter"):
        if spec.backend_type == "ergo_self_hosted":
            ergo_url = (env_map.get("ERGO_BASE_URL") or "").strip()
            if not ergo_url:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.api_model_id or spec.id,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="credentials_missing",
                    error="Missing ERGO_BASE_URL.",
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            is_loop = _is_loopback_url(ergo_url)
            try:
                chat_url = _normalize_openai_chat_url(ergo_url, allow_remote=not is_loop)
                chosen_model = (env_map.get("ERGO_SELF_HOSTED_MODEL") or spec.api_model_id or "Amazon-FMR/Ergo").strip()
                body = {
                    "model": chosen_model,
                    "messages": clean_messages,
                    "max_tokens": int(max_tokens),
                    "temperature": float(temperature),
                }
                if include_logprobs:
                    body["logprobs"] = True
                    body["top_logprobs"] = 5
                headers = {"Content-Type": "application/json", "Accept": "application/json"}
                resp_obj = (
                    transport(chat_url, headers, _redact_nested(body))
                    if transport is not None
                    else _hardened_http_post_json(chat_url, headers, body, allow_remote=not is_loop, timeout_sec=bounded_timeout)
                )
                reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
                if not reply_txt:
                    raise RuntimeError("Empty reply from Ergo self-hosted endpoint")
                steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
                return AdapterResult(
                    ok=True,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=chosen_model,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="ok",
                    reply=reply_txt,
                    cloud_escalated=not is_loop,
                    network_calls_made=1,
                    tokens_used=_extract_tokens_used(resp_obj),
                    logprobs=steps,
                    top_logprobs=top_lp,
                    logprob_source=lp_src,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            except ValueError as exc:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.api_model_id or spec.id,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="misconfigured",
                    error=_sanitize_output(f"Ergo self-hosted URL misconfigured ({type(exc).__name__}): {exc}"),
                    cloud_escalated=not is_loop,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            except Exception as exc:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=spec.api_model_id or spec.id,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="error",
                    error=_sanitize_output(f"Ergo self-hosted error ({type(exc).__name__}): {exc}"),
                    cloud_escalated=not is_loop,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )

        if spec.backend_type == "ergo_bedrock":
            tok = (env_map.get("AWS_BEARER_TOKEN_BEDROCK") or env_map.get("AWS_BEDROCK_API_KEY") or "").strip()
            region = (env_map.get("AWS_REGION") or env_map.get("AWS_DEFAULT_REGION") or DEFAULT_BEDROCK_REGION).strip()
            chosen_model = (env_map.get("ERGO_BEDROCK_MODEL_ID") or spec.api_model_id or "amazon.ergo-1.0").strip()
            try:
                url = validate_endpoint_url(
                    f"https://bedrock-runtime.{region}.amazonaws.com/model/{chosen_model}/converse",
                    allow_remote=True,
                )
                sys_txt = "\n".join(m["content"] for m in clean_messages if m["role"] == "system")
                conv_msgs = [
                    {
                        "role": "assistant" if m["role"] == "assistant" else "user",
                        "content": [{"text": m["content"]}],
                    }
                    for m in clean_messages
                    if m["role"] != "system"
                ] or [{"role": "user", "content": [{"text": user_text}]}]
                body = {
                    "modelId": chosen_model,
                    "messages": conv_msgs,
                    "inferenceConfig": {"maxTokens": int(max_tokens), "temperature": float(temperature)},
                    "additionalModelRequestFields": {"zero_data_retention": True, "training_opt_out": True},
                }
                if sys_txt:
                    body["system"] = [{"text": sys_txt}]
                headers = {
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "X-Amzn-Bedrock-Data-Retention": "zero",
                }
                if tok:
                    headers["Authorization"] = f"Bearer {tok}"
                resp_obj = (
                    transport(url, headers, _redact_nested(body))
                    if transport is not None
                    else _hardened_http_post_json(url, headers, body, allow_remote=True, timeout_sec=bounded_timeout)
                )
                reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
                if not reply_txt:
                    raise RuntimeError("Empty reply from Bedrock Ergo endpoint")
                steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
                return AdapterResult(
                    ok=True,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=chosen_model,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="ok",
                    reply=reply_txt,
                    cloud_escalated=True,
                    network_calls_made=1,
                    tokens_used=_extract_tokens_used(resp_obj),
                    logprobs=steps,
                    top_logprobs=top_lp,
                    logprob_source=lp_src,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            except ValueError as exc:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=chosen_model,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="misconfigured",
                    error=_sanitize_output(f"Ergo Bedrock URL misconfigured ({type(exc).__name__}): {exc}"),
                    cloud_escalated=True,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )
            except Exception as exc:
                return AdapterResult(
                    ok=False,
                    model_id=raw_id,
                    resolved_model_id=spec.id,
                    model_used=chosen_model,
                    provider_used="ergo",
                    backend_type=spec.backend_type,
                    status="error",
                    error=_sanitize_output(f"Ergo Bedrock error ({type(exc).__name__}): {exc}"),
                    cloud_escalated=True,
                    latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                    secret_redactions=all_redactions,
                )

        # ergo_openrouter
        or_key = (env_map.get("OPENROUTER_API_KEY") or "").strip()
        chosen_model = (env_map.get("ERGO_OPENROUTER_MODEL") or spec.api_model_id or "amazon/ergo-1.0").strip()
        try:
            url = validate_endpoint_url(DEFAULT_OPENROUTER_URL, allow_remote=True)
            body = {
                "model": chosen_model,
                "messages": clean_messages,
                "max_tokens": int(max_tokens),
                "temperature": float(temperature),
                "provider": {"data_collection": "deny"},
            }
            if include_logprobs:
                body["logprobs"] = True
                body["top_logprobs"] = 5
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {or_key}",
                "HTTP-Referer": "https://nuclide-research.com",
                "X-Title": "Zoe Creative Intelligence Observatory",
                "X-OpenRouter-Data-Collection": "deny",
            }
            resp_obj = (
                transport(url, headers, _redact_nested(body))
                if transport is not None
                else _hardened_http_post_json(url, headers, body, allow_remote=True, timeout_sec=bounded_timeout)
            )
            reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
            if not reply_txt:
                raise RuntimeError("Empty reply from OpenRouter Ergo endpoint")
            steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_model,
                provider_used="ergo",
                backend_type=spec.backend_type,
                status="ok",
                reply=reply_txt,
                cloud_escalated=True,
                network_calls_made=1,
                tokens_used=_extract_tokens_used(resp_obj),
                logprobs=steps,
                top_logprobs=top_lp,
                logprob_source=lp_src,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except ValueError as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_model,
                provider_used="ergo",
                backend_type=spec.backend_type,
                status="misconfigured",
                error=_sanitize_output(f"Ergo OpenRouter URL misconfigured ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_model,
                provider_used="ergo",
                backend_type=spec.backend_type,
                status="error",
                error=_sanitize_output(f"Ergo OpenRouter error ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # 6j. Frontier Models (openai, anthropic, xai, openrouter)
    if spec.backend_type == "anthropic":
        ant_key = (env_map.get("ANTHROPIC_API_KEY") or "").strip()
        chosen_model = spec.api_model_id or "claude-sonnet-4-20250514"
        try:
            url = validate_endpoint_url(DEFAULT_ANTHROPIC_URL, allow_remote=True)
            sys_txt = "\n".join(m["content"] for m in clean_messages if m["role"] == "system")
            ant_msgs = [m for m in clean_messages if m["role"] != "system"] or [{"role": "user", "content": user_text}]
            body = {
                "model": chosen_model,
                "max_tokens": int(max_tokens),
                "temperature": float(temperature),
                "messages": ant_msgs,
            }
            if sys_txt:
                body["system"] = sys_txt
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "x-api-key": ant_key,
                "anthropic-version": "2023-06-01",
            }
            resp_obj = (
                transport(url, headers, _redact_nested(body))
                if transport is not None
                else _hardened_http_post_json(url, headers, body, allow_remote=True, timeout_sec=bounded_timeout)
            )
            reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
            if not reply_txt:
                raise RuntimeError("Empty reply from Anthropic API")
            steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
            return AdapterResult(
                ok=True,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_model,
                provider_used="frontier",
                backend_type="anthropic",
                status="ok",
                reply=reply_txt,
                cloud_escalated=True,
                network_calls_made=1,
                tokens_used=_extract_tokens_used(resp_obj),
                logprobs=steps,
                top_logprobs=top_lp,
                logprob_source=lp_src,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except ValueError as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_model,
                provider_used="frontier",
                backend_type="anthropic",
                status="misconfigured",
                error=_sanitize_output(f"Anthropic URL misconfigured ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )
        except Exception as exc:
            return AdapterResult(
                ok=False,
                model_id=raw_id,
                resolved_model_id=spec.id,
                model_used=chosen_model,
                provider_used="frontier",
                backend_type="anthropic",
                status="error",
                error=_sanitize_output(f"Anthropic error ({type(exc).__name__}): {exc}"),
                cloud_escalated=True,
                latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
                secret_redactions=all_redactions,
            )

    # OpenAI / xAI / OpenRouter
    if spec.backend_type == "openai":
        chosen_model = (env_map.get("OPENAI_MODEL") or spec.api_model_id or "gpt-4.1").strip()
    elif spec.backend_type == "xai":
        chosen_model = spec.api_model_id or "grok-3"
    else:
        chosen_model = (env_map.get("OPENROUTER_MODEL") or spec.api_model_id or "openrouter/auto").strip()

    try:
        if spec.backend_type == "openai":
            api_key = (env_map.get("OPENAI_API_KEY") or "").strip()
            url = validate_endpoint_url((env_map.get("OPENAI_BASE_URL") or DEFAULT_OPENAI_URL).strip(), allow_remote=True)
            if not url.endswith("/chat/completions"):
                url = _normalize_openai_chat_url(url, allow_remote=True)
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {api_key}",
            }
        elif spec.backend_type == "xai":
            api_key = (env_map.get("XAI_API_KEY") or "").strip()
            url = validate_endpoint_url(DEFAULT_XAI_URL, allow_remote=True)
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {api_key}",
            }
        else:
            api_key = (env_map.get("OPENROUTER_API_KEY") or "").strip()
            url = validate_endpoint_url(DEFAULT_OPENROUTER_URL, allow_remote=True)
            headers = {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {api_key}",
                "HTTP-Referer": "https://nuclide-research.com",
                "X-Title": "Zoe Creative Intelligence Observatory",
                "X-OpenRouter-Data-Collection": "deny",
            }

        body = {
            "model": chosen_model,
            "messages": clean_messages,
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
        }
        if spec.backend_type == "openrouter":
            body["provider"] = {"data_collection": "deny"}
        if include_logprobs:
            body["logprobs"] = True
            body["top_logprobs"] = 5

        resp_obj = (
            transport(url, headers, _redact_nested(body))
            if transport is not None
            else _hardened_http_post_json(url, headers, body, allow_remote=True, timeout_sec=bounded_timeout)
        )
        reply_txt = _sanitize_output(_extract_chat_text(resp_obj))
        if not reply_txt:
            raise RuntimeError(f"Empty reply from {spec.backend_type}")
        steps, top_lp, lp_src = _extract_logprobs_from_response(resp_obj)
        return AdapterResult(
            ok=True,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=chosen_model,
            provider_used="frontier",
            backend_type=spec.backend_type,
            status="ok",
            reply=reply_txt,
            cloud_escalated=True,
            network_calls_made=1,
            tokens_used=_extract_tokens_used(resp_obj),
            logprobs=steps,
            top_logprobs=top_lp,
            logprob_source=lp_src,
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )
    except ValueError as exc:
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=chosen_model,
            provider_used="frontier",
            backend_type=spec.backend_type,
            status="misconfigured",
            error=_sanitize_output(f"{spec.backend_type} URL misconfigured ({type(exc).__name__}): {exc}"),
            cloud_escalated=True,
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )
    except Exception as exc:
        return AdapterResult(
            ok=False,
            model_id=raw_id,
            resolved_model_id=spec.id,
            model_used=chosen_model,
            provider_used="frontier",
            backend_type=spec.backend_type,
            status="error",
            error=_sanitize_output(f"{spec.backend_type} error ({type(exc).__name__}): {exc}"),
            cloud_escalated=True,
            latency_ms=round((time.monotonic() - t0) * 1000.0, 2),
            secret_redactions=all_redactions,
        )


def resolve_logical_role(
    role: str,
    *,
    allow_cloud_escalation: bool = False,
    allow_offline_replay: bool = True,
    hf_home: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve logical role (LIVE_MULTIMODAL | SIMA_MOTOR_SIDECAR | WORLD_REHEARSAL) via Shim 4 chain."""
    role_key = str(role or "").strip().upper()
    if role_key not in LOGICAL_ROLE_CHAINS:
        raise ValueError(f"Unsupported logical role {role!r}; expected one of {sorted(LOGICAL_ROLE_CHAINS)}")

    env_map = dict(os.environ if env is None else env)
    airgapped = (env_map.get("ZOE_AIRGAPPED") or "").strip().lower() in {"1", "true", "yes"}
    env_var = ROLE_ENV_OVERRIDES[role_key]
    override_id = (env_map.get(env_var) or "").strip()

    chain: list[str] = []
    if override_id:
        chain.append(normalize_model_id(override_id))
    for cid in LOGICAL_ROLE_CHAINS[role_key]:
        if cid not in chain:
            chain.append(cid)

    hub_dir = _resolve_hub_dir(hf_home=hf_home, env=env_map)
    probes = _probe_loopback_services(env_map, probe_loopback=False)

    if not airgapped and allow_cloud_escalation:
        for candidate_id in chain:
            spec = _SPEC_BY_ID.get(candidate_id)
            if spec is None:
                continue
            health = _evaluate_spec_health(spec, env_map=env_map, hub_dir=hub_dir, loopback_probes=probes)
            if health.get("available"):
                return {
                    "role": role_key,
                    "env_override": env_var,
                    "chain": chain,
                    "selected_model_id": spec.id,
                    "spec": spec.to_dict(),
                    "health": health,
                    "is_offline_replay": False,
                    "replay_model": None,
                    "airgapped": airgapped,
                }

    if airgapped or allow_offline_replay:
        replay = OfflineEdgeReplayModel(role=role_key, airgapped=airgapped or not allow_cloud_escalation)
        return {
            "role": role_key,
            "env_override": env_var,
            "chain": chain,
            "selected_model_id": replay.model_id,
            "fallback_model": "OfflineEdgeReplayModel",
            "spec": None,
            "health": replay.to_dict(),
            "is_offline_replay": True,
            "replay_model": replay,
            "airgapped": airgapped,
        }

    return {
        "role": role_key,
        "env_override": env_var,
        "chain": chain,
        "selected_model_id": None,
        "spec": None,
        "health": {
            "available": False,
            "status": "backend_unprovisioned",
            "status_detail": f"No provisioned model available for role {role_key}.",
        },
        "is_offline_replay": False,
        "replay_model": None,
        "airgapped": airgapped,
    }


class ModelRouter:
    """Resilient unified registry for multi-model discovery, health checks, and adapter invocation."""

    contract: str = CONTRACT

    def __init__(
        self,
        *,
        hf_home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ) -> None:
        self.hf_home = hf_home
        self.env = env

    def resolve_role(
        self,
        role: str,
        *,
        allow_cloud_escalation: bool = False,
        allow_offline_replay: bool = True,
        hf_home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        return resolve_logical_role(
            role,
            allow_cloud_escalation=allow_cloud_escalation,
            allow_offline_replay=allow_offline_replay,
            hf_home=hf_home if hf_home is not None else self.hf_home,
            env=env if env is not None else self.env,
        )

    def list_catalog(
        self,
        *,
        probe_loopback: bool = False,
        include_non_chat: bool = True,
        hf_home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        doc = discover_model_catalog(
            probe_loopback=probe_loopback,
            hf_home=hf_home if hf_home is not None else self.hf_home,
            env=env if env is not None else self.env,
        )
        if not include_non_chat:
            doc["models"] = [m for m in doc["models"] if m.get("capability") == "chat"]
        return doc

    def list_chat_models(self, *, include_non_chat: bool = False) -> list[dict[str, Any]]:
        return list_chat_models(include_non_chat=include_non_chat)

    def resolve(
        self,
        model_id: str | None,
        *,
        probe_loopback: bool = False,
        hf_home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ) -> ModelSpec | None:
        norm = normalize_model_id(model_id)
        base_spec: ModelSpec | None = None
        if norm in _SPEC_BY_ID:
            base_spec = _SPEC_BY_ID[norm]
        elif norm.startswith("ollama:"):
            base_spec = _make_ollama_tag_spec(norm)
        if base_spec is None:
            return None

        active_env = dict(
            os.environ if (env is None and self.env is None) else (env if env is not None else self.env or {})
        )
        active_hf = hf_home if hf_home is not None else self.hf_home
        hub_dir = _resolve_hub_dir(hf_home=active_hf, env=active_env)
        probes = _probe_loopback_services(active_env, probe_loopback=probe_loopback)
        health = _evaluate_spec_health(base_spec, env_map=active_env, hub_dir=hub_dir, loopback_probes=probes)
        return ModelSpec(
            id=base_spec.id,
            display_name=base_spec.display_name,
            family=base_spec.family,
            provider=base_spec.provider,
            backend_type=base_spec.backend_type,
            capability=base_spec.capability,
            cost_tier=str(health["cost_tier"]),
            requires_cloud_escalation=bool(health["requires_cloud_escalation"]),
            supports_whitebox_7eq=base_spec.supports_whitebox_7eq,
            modalities=base_spec.modalities,
            context_tokens=base_spec.context_tokens,
            env_vars_required=base_spec.env_vars_required,
            hf_model_id=base_spec.hf_model_id,
            variant=base_spec.variant,
            notes=base_spec.notes,
            api_model_id=base_spec.api_model_id,
            forward_targeted=base_spec.forward_targeted,
            available=bool(health["available"]),
            configured=bool(health["configured"]),
            status=str(health["status"]),
            status_detail=str(health["status_detail"]),
            missing_requirements=tuple(health["missing_requirements"]),
            hf_cached=bool(health["hf_cached"]),
            env_configured=dict(health["env_configured"]),
        )

    def check_health(
        self,
        model_id: str | None = None,
        *,
        probe_loopback: bool = False,
        hf_home: Path | None = None,
        env: Mapping[str, str] | None = None,
    ) -> dict[str, Any]:
        active_env = dict(os.environ if (env is None and self.env is None) else (env if env is not None else self.env or {}))
        active_hf = hf_home if hf_home is not None else self.hf_home
        if model_id is None:
            return discover_model_catalog(probe_loopback=probe_loopback, hf_home=active_hf, env=active_env)
        spec = self.resolve(
            model_id,
            probe_loopback=probe_loopback,
            hf_home=active_hf,
            env=active_env,
        )
        if spec is None:
            return {
                "id": str(model_id),
                "available": False,
                "configured": False,
                "status": "backend_unprovisioned",
                "status_detail": f"Unprovisioned or unknown model_id {model_id!r}.",
                "missing_requirements": [f"Register model {model_id!r} in MODEL_CATALOG"],
                "requires_cloud_escalation": False,
                "capability": "unknown",
            }
        hub_dir = _resolve_hub_dir(hf_home=active_hf, env=active_env)
        probes = _probe_loopback_services(active_env, probe_loopback=probe_loopback)
        return _evaluate_spec_health(spec, env_map=active_env, hub_dir=hub_dir, loopback_probes=probes)

    def invoke(
        self,
        model_id: str | None,
        messages: Sequence[Mapping[str, Any]] | str,
        **kwargs: Any,
    ) -> AdapterResult:
        if "hf_home" not in kwargs and self.hf_home is not None:
            kwargs["hf_home"] = self.hf_home
        if "env" not in kwargs and self.env is not None:
            kwargs["env"] = self.env
        return invoke_model_adapter(model_id, messages, **kwargs)



# === ZOE_FUZZY_TRACE_V26_ROUTER_METHODS ===
def _load_fuzzy_trace_v26():
    try:
        from desktop import zoe_fuzzy_trace_v26 as _zft  # type: ignore
        return _zft
    except Exception:
        import importlib.util as _ilu
        _p = Path(__file__).resolve().parent / "zoe_fuzzy_trace_v26.py"
        _spec = _ilu.spec_from_file_location("zoe_fuzzy_trace_v26", _p)
        if _spec is None or _spec.loader is None:
            raise ImportError(f"Unable to load {_p}")
        _mod = _ilu.module_from_spec(_spec)
        _spec.loader.exec_module(_mod)
        return _mod


def compute_router_adaptive_tau_star(prompt: str, **kwargs: Any) -> dict[str, Any]:
    """Compute EQ-17 adaptive effort threshold tau* and EQ-18 Top-K sharpness bounds."""
    return _load_fuzzy_trace_v26().compute_adaptive_tau_star(prompt, **kwargs)


def run_cross_family_thm15_check(
    router: ModelRouter,
    primary_model_id: str,
    messages: Sequence[Mapping[str, Any]] | str,
    *,
    primary_result: AdapterResult | None = None,
    verifier_model_id: str | None = None,
    **invoke_kwargs: Any,
) -> dict[str, Any]:
    """Execute Qwen4 + Gemma-4 cross-family THM-15 anti-echo-chamber check via ModelRouter."""
    zft = _load_fuzzy_trace_v26()
    p_res = primary_result if primary_result is not None else router.invoke(primary_model_id, messages, **invoke_kwargs)
    p_spec = router.resolve(p_res.resolved_model_id or primary_model_id)
    p_family = p_spec.family if p_spec is not None else ("google" if "gemma" in str(primary_model_id).lower() else "local_qwen")

    if verifier_model_id:
        v_id = normalize_model_id(verifier_model_id)
    else:
        cat = router.list_catalog(probe_loopback=False)
        pick = zft.pick_cross_family_verifier_id(p_res.resolved_model_id or str(primary_model_id), catalog_models=cat.get("models"))
        v_id = pick["verifier_model_id"]

    v_res = router.invoke(v_id, messages, **invoke_kwargs)
    if not v_res.ok and v_id != "eliza-gear1" and (p_res.resolved_model_id != "eliza-gear1"):
        v_res = router.invoke("eliza-gear1", messages, allow_cloud_escalation=False)
    v_spec = router.resolve(v_res.resolved_model_id or v_id)
    v_family = v_spec.family if v_spec is not None else ("google" if "gemma" in str(v_id).lower() else "other_local")

    p_probs, _ = zft.extract_top_probs_from_logprobs(p_res.top_logprobs, fallback_text=p_res.reply)
    v_probs, _ = zft.extract_top_probs_from_logprobs(v_res.top_logprobs, fallback_text=v_res.reply)
    p_eq18 = zft.compute_eq18_topk_phi4_bounds(p_probs)
    v_eq18 = zft.compute_eq18_topk_phi4_bounds(v_probs)

    referee = zft.evaluate_qwen4_gemma4_thm15(
        primary_model_id=p_res.resolved_model_id or str(primary_model_id),
        primary_family=p_family,
        primary_reply=p_res.reply,
        secondary_model_id=v_res.resolved_model_id or v_id,
        secondary_family=v_family,
        secondary_reply=v_res.reply,
        primary_phi4=float(p_eq18["phi4_midpoint"]),
        secondary_phi4=float(v_eq18["phi4_midpoint"]),
    )
    return {
        "primary": p_res.to_dict(),
        "verifier": v_res.to_dict(),
        "thm15_referee": referee,
    }


ModelRouter.compute_tau_star = staticmethod(compute_router_adaptive_tau_star)  # type: ignore[attr-defined]
ModelRouter.invoke_cross_family_verified = run_cross_family_thm15_check  # type: ignore[attr-defined]

__all__ = [
    "CONTRACT",
    "LOGICAL_ROLE_CHAINS",
    "MAX_CLI_PROMPT_CHARS",
    "MAX_HTTP_TIMEOUT_SEC",
    "MAX_LOCAL_LOOPBACK_TIMEOUT_SEC",
    "MAX_LOOPBACK_PROBE_TIMEOUT_SEC",
    "MAX_RESPONSE_BYTES",
    "MODEL_CATALOG",
    "ROLE_ENV_OVERRIDES",
    "SAFETY_INVARIANTS",
    "AdapterResult",
    "ModelRouter",
    "ModelSpec",
    "OfflineEdgeReplayModel",
    "discover_model_catalog",
    "invoke_model_adapter",
    "list_chat_models",
    "normalize_model_id",
    "redact_router_secrets",
    "resolve_logical_role",
    "compute_router_adaptive_tau_star",
    "run_cross_family_thm15_check",
    "validate_endpoint_url",
]

# --- WHITEBOX_CONTROL_V31 ---
try:
    from desktop.zoe_whitebox_control_signal import (
        WhiteBoxGateConfig as _V31RouterGateConfig,
        evaluate_whitebox_gate as _v31_router_evaluate_gate,
    )
except ImportError:
    from zoe_whitebox_control_signal import (  # type: ignore[no-redef]
        WhiteBoxGateConfig as _V31RouterGateConfig,
        evaluate_whitebox_gate as _v31_router_evaluate_gate,
    )


def evaluate_router_whitebox_gate(
    top_logprobs_or_steps: list,
    context: dict | None = None,
    reference_probs: dict | None = None,
    tau: float = 0.16,
) -> dict:
    """Evaluate Zoe's zero-cost output-distribution gate from router top_logprobs=16 telemetry."""
    verdict = _v31_router_evaluate_gate(
        top_logprobs_or_steps,
        config=_V31RouterGateConfig(tau=tau),
        reference_probs=reference_probs,
        context=context,
    )
    return verdict.to_dict()
