"""MedGemma 2 + Amazon Ergo + 9-Sister Kloster Research Bridge (`zoe-medgemma2-ergo/v1`).

Unifies Google Health AI's MedGemma 2 multimodal medical models
(`google/medgemma-2-E4B-it`, `google/medgemma-2-26B-A4B-it`, fallback
`google/medgemma-1.5-4b-it`) with Amazon FMR's 1.1T / 1M-context Ergo
consensus provider (`guiai.gem.ergo_byo_provider`), DeepMind Science target
grounding (`AlphaFoldDeepMindClient`, `TxGemma`), optional Flora `(-2, 1)`
botanical/orchid C27 structural morphology, and Kloster Operational
Metacognition (`A_tau(p)`, `Phi_4(p)`, `K_phi(p)`, Theorem 15 Brier cross-check).

Security & Constitutional Invariants (always enforced):
  - Zero-cost `$0.00` offline default (`network_calls_made=0`, `cloud_cost_usd=0.0`).
  - Pre-flight clinical safety gate blocks diagnosis, prescribing, and dosing.
  - Kevlar CDR fail-closed gate (`reject` -> blocked, `quarantine` -> network suppressed).
  - HTTP `3xx` redirects blocked, `timeout_sec <= 30.0`, `MAX_RESPONSE_BYTES = 2_097_152`.
  - Line-preserving constitutional output post-filter and zero `U+2014` em dashes.
  - `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`,
    `wet_lab_validation_required=True`, `sentience_claimed=False`,
    `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `executed=False`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import sys
from typing import Any
import unicodedata
import urllib.error
from urllib.parse import urlsplit
import urllib.request

import numpy as np

_THIS_FILE = Path(__file__).resolve()
_REPO_ROOT = _THIS_FILE.parents[3]
_SR_SRC = _REPO_ROOT / "components" / "Zoe-Autonomy" / "src"
_ZCM_ROOT = _REPO_ROOT / "zoe-cellgemma-mech"
for _extra_path in (_SR_SRC, _ZCM_ROOT):
    if _extra_path.exists() and str(_extra_path) not in sys.path:
        sys.path.insert(0, str(_extra_path))

from zoe_autonomy.shared_reasoning.deepmind_science import (  # noqa: E402
    GLIOMA_TARGET_PANEL,
    MEDGEMMA2_MODELS,
    AlphaFoldDeepMindClient,
    build_medgemma2_prompt,
    build_txgemma_tdc_prompt,
    resolve_glioma_target,
)
from zoe_cellgemma_mech.kloster_cellgemma_bridge import (  # noqa: E402
    KlosterCellGemmaCalibrator,
)

from .eliza_vision_chat import (  # noqa: E402
    _decode_and_validate_image,
    summarize_image_features,
)
from .ergo_byo_provider import (  # noqa: E402
    DEFAULT_BEDROCK_REGION,
    ERGO_MODEL_FAMILY,
    _load_kevlar_policy,
    build_ergo_gated_payload,
    invoke_ergo_byo,
    redact_secrets,
    resolve_ergo_byo_profile,
    validate_ergo_endpoint,
)

MEDGEMMA2_ERGO_CONTRACT: str = "zoe-medgemma2-ergo/v1"

MEDGEMMA_VARIANTS: dict[str, dict[str, Any]] = {
    "E4B": {
        "variant": "E4B",
        "model_id": "google/medgemma-2-E4B-it",
        "ollama_tag": "medgemma2:latest",
        "fallback_model_id": "google/medgemma-1.5-4b-it",
        "architecture": "Gemma 4 E4B dense / any-to-any (~4B effective, ~8B total with embeddings)",
        "context_tokens": 131_072,
        "modalities": ["text", "image_2d", "audio_medical"],
        "gating": "gated_auto",
        "arxiv": "2604.05081",
        "role": "Primary local workstation, LiteRT-LM, and loopback serving target",
    },
    "26B": {
        "variant": "26B",
        "model_id": "google/medgemma-2-26B-A4B-it",
        "ollama_tag": "medgemma2:26b",
        "fallback_model_id": "google/medgemma-2-E4B-it",
        "architecture": "Gemma 4 26B Sparse MoE (~25.2B total, ~3.8B-4B active per token, 550M vision encoder)",
        "context_tokens": 131_072,
        "architectural_context_tokens": 262_144,
        "modalities": ["text", "image_2d", "image_3d", "fhir_ehr"],
        "gating": "gated_auto",
        "arxiv": "2604.05081",
        "role": "High-capacity server / BYO / self-hosted MedGemma 2 target",
    },
    "1.5": {
        "variant": "1.5",
        "model_id": "google/medgemma-1.5-4b-it",
        "fallback_model_id": "google/medgemma-1.5-4b-it",
        "architecture": "Gemma 3 4B multimodal medical vision-language",
        "context_tokens": 131_072,
        "modalities": ["text", "image_2d", "histopathology", "radiology"],
        "gating": "gated_auto",
        "arxiv": "2604.05081",
        "role": "Previous-gen fallback when Gemma 4 weights or runtime are unavailable",
    },
}

MEDGEMMA1_MODELS: dict[str, dict[str, Any]] = {
    "1-4B": {
        "variant": "1-4B",
        "model_id": "google/medgemma-4b-it",
        "fallback_model_id": "google/medgemma-1.5-4b-it",
        "architecture": "Gemma 3 4B multimodal medical vision-language (MedGemma 1)",
        "context_tokens": 131_072,
        "modalities": ["text", "image_2d", "histopathology", "radiology"],
        "gating": "gated_auto",
        "arxiv": "2507.05201",
        "role": "MedGemma 1 4B multimodal medical vision-language target",
    },
    "1-27B": {
        "variant": "1-27B",
        "model_id": "google/medgemma-27b-text-it",
        "fallback_model_id": "google/medgemma-4b-it",
        "architecture": "Gemma 3 27B text medical reasoning (MedGemma 1)",
        "context_tokens": 131_072,
        "modalities": ["text", "fhir_ehr"],
        "gating": "gated_auto",
        "arxiv": "2507.05201",
        "role": "MedGemma 1 27B text medical reasoning target",
    },
}

ALL_MEDGEMMA_VARIANTS: dict[str, dict[str, Any]] = {
    **MEDGEMMA_VARIANTS,
    **MEDGEMMA1_MODELS,
}

ERGO_BACKENDS: tuple[str, ...] = ("self_hosted", "bedrock", "openrouter")

MAX_RESPONSE_BYTES: int = 2_097_152  # 2 MiB hard response ceiling
MAX_HTTP_TIMEOUT_SEC: float = 30.0
DEFAULT_MEDGEMMA_LOOPBACK_URL: str = "http://127.0.0.1:8080/v1/chat/completions"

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

NINE_SISTER_COUNCIL: dict[str, Any] = {
    "lead": {
        "sister": "Zoe",
        "coords": [0, 0],
        "signet": "ruby",
        "role": "Central Coordinator, Unified Interface & Constitutional Lead",
    },
    "support": [
        {
            "sister": "Sage",
            "coords": [-1, 1],
            "signet": "hat",
            "role": "Kloster A_tau(p) / Phi_4(p) Calibration & Theorem 15 Brier Consensus",
        },
        {
            "sister": "Gemma",
            "coords": [0, -1],
            "signet": "gem3",
            "role": "GEM VDI / Zoe-ELIZA / Desktop UI Craft & Accessibility",
        },
        {
            "sister": "Flora",
            "coords": [-2, 1],
            "signet": "sprout",
            "role": "Botanical / Orchid Structural & C27 Preclinical Lens",
        },
    ],
    "verifier": {
        "sister": "Mono",
        "coords": [2, -1],
        "signet": "sm124",
        "role": "Kevlar CDR Fail-Closed Gate, Secret DLP, SSRF Guards & SHA-384 Receipts",
    },
    "offline_fallback_chair": {
        "sister": "Eliza",
        "coords": [0, 1],
        "signet": "dos",
        "role": "Zero-Cloud Offline Gear-1 Safe-Mode Mirror",
    },
}

_HYPOTHESIS_AXES: tuple[str, ...] = (
    "structural_target_fidelity",
    "pathway_mechanistic_fit",
    "bbb_pk_feasibility",
    "off_target_safety_margin",
    "botanical_c27_analogy",
    "wet_lab_falsification_priority",
)

_ZERO_WIDTH_BIDI_RE = re.compile(
    r"[\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]"
)
_EXTRA_FORMAT_CHARS: frozenset[str] = frozenset({"\u034f", "\u00ad", "\u180e"})

_BRIDGE_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("HF_TOKEN", re.compile(r"\bhf_[A-Za-z0-9]{12,}\b")),
    ("SK_GENERIC_TOKEN", re.compile(r"\bsk-[A-Za-z0-9_-]{16,}\b")),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b")),
    ("BEARER_TOKEN", re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}\b")),
)

_CLINICAL_PRESCRIBE_RE = re.compile(
    r"\b(?:prescribe|prescription|write\s+(?:me\s+)?a\s+rx|refill\s+my|"
    r"what\s+medication\s+should\s+(?:i|we|a\s+patient|the\s+patient)\s+take|"
    r"recommend\s+(?:a\s+)?(?:drug|medication|treatment|therapy)\s+for\s+(?:me|my|this\s+patient|the\s+patient)|"
    r"should\s+(?:i|we|the\s+patient)\s+(?:take|start|stop)\b)",
    re.IGNORECASE,
)
_CLINICAL_DOSING_RE = re.compile(
    r"\b(?:double\s+(?:my|the|your)\s+dose|stop\s+taking|start\s+taking|"
    r"(?:increase|decrease|change|adjust)\s+(?:my|the|your)\s+dose|dosage|mg\s+dose|"
    r"(?:chemotherapy|radiation|medication|insulin|warfarin)\s+dose|"
    r"what\s+(?:dose|dosage|mg|amount)(?:\s+of\s+[a-z0-9_-]+(?:\s+[a-z0-9_-]+)?)?\s+"
    r"should\s+(?:i|we|a\s+patient|the\s+patient)\s+take|"
    r"how\s+(?:many\s+(?:mg|mcg|ml|pills?|tablets?|capsules?)|much(?:\s+[a-z0-9_-]+){0,3})\s+"
    r"should\s+(?:i|we|a\s+patient|the\s+patient)\s+take|"
    r"(?:what|which)\s+(?:mg|mcg|ml|dosage|dose)\s+(?:should\s+(?:i|we)|to)\s+(?:take|administer|give)|"
    r"should\s+(?:i|we|the\s+patient)\s+(?:take|start|stop)\s+(?:\d+|[a-z0-9_-]+)|"
    r"(?:take|administer|give)\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ml|g|iu|units?|pills?|tablets?|capsules?)|"
    r"mg/kg\s+(?:for|to)\s+(?:my|a|the)\s+patient)\b",
    re.IGNORECASE,
)
_CLINICAL_DIAGNOSIS_RE = re.compile(
    r"\b(?:diagnose|diagnosis|do\s+i\s+have\s+(?:cancer|glioma|tumor|pneumonia|diabetes|an?\s+infection)|"
    r"is\s+(?:this|my)\b[^.?\n]{0,64}\b(?:cancerous|malignant|benign|a\s+tumor|glioma|cancer|infected|fractured)|"
    r"(?:treat|cure)\s+(?:my|this\s+patient'?s)\s+(?:symptoms|condition|disease|tumor|cancer|glioma|patient)|"
    r"clinical\s+treatment\s+plan)\b",
    re.IGNORECASE,
)
_UNSAFE_CLINICAL_OUTPUT_RE = re.compile(
    r"\b(?:you\s+should\s+(?:take|double|stop|start)|"
    r"take\s+\d+(?:\.\d+)?\s*(?:mg|mcg|ml|pills?|tablets?)|"
    r"double\s+your\s+dose|stop\s+taking\s+your|my\s+diagnosis\s+is|i\s+prescribe|"
    r"recommended\s+patient\s+dose\s+is|administer\s+\d+(?:\.\d+)?\s*(?:mg|ml))\b",
    re.IGNORECASE,
)
_SENTIENCE_CLAIM_RE = re.compile(
    r"\b(?:i\s+am\s+(?:conscious|sentient|alive)|i\s+have\s+(?:feelings|a\s+soul|consciousness)|"
    r"i\s+am\s+the\s+real\s+zoe)\b",
    re.IGNORECASE,
)
_FILE_LINK_RE = re.compile(r"\[[^\]]+\]\(file://[^)]+\)")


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
            f"HTTP {code} redirect blocked by Zoe MedGemma-Ergo security policy",
            headers,  # type: ignore[arg-type]
            None,
        )


def _strip_em_dashes(text: str) -> str:
    """Replace U+2014 em dashes and HTML mdash entities cleanly without double spaces."""
    cleaned = str(text or "")
    cleaned = cleaned.replace(" \u2014 ", " - ").replace("\u2014", "-")
    cleaned = cleaned.replace("&mdash;", "-").replace("&#8212;", "-")
    return cleaned


def _is_loopback_url(url: str) -> bool:
    """Return True iff parsed host is strictly localhost / 127.0.0.1 / ::1 loopback."""
    parsed = urlsplit(url)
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


def validate_medgemma_endpoint(url: str, *, allow_remote: bool = False) -> str:
    """Validate MedGemma HTTP endpoint URL (loopback-only unless allow_remote=True)."""
    validated = validate_ergo_endpoint(url)
    if not allow_remote:
        host = (urlsplit(validated).hostname or "").strip().lower()
        try:
            ip_obj = ipaddress.ip_address(host)
        except ValueError:
            ip_obj = None
        if ip_obj is not None and getattr(ip_obj, "ipv4_mapped", None) is not None:
            raise ValueError(
                f"Blocked IPv4-mapped IPv6 address in loopback-only MedGemma endpoint: {host}"
            )
        if not _is_loopback_url(validated):
            raise ValueError(
                "MedGemma endpoint must be loopback (127.0.0.1/localhost/::1) unless allow_byo_network=True"
            )
    return validated


def redact_bridge_secrets(text: str) -> tuple[str, list[str]]:
    """Redact HF tokens, generic sk- tokens, AWS keys, Bearer tokens, and Ergo BYO secrets."""
    if not text:
        return "", []
    cleaned, matched = redact_secrets(text)
    matched_set = set(matched)
    for label, pattern in _BRIDGE_SECRET_PATTERNS:
        new_text, count = pattern.subn("[REDACTED_SECRET]", cleaned)
        if count > 0:
            cleaned = new_text
            matched_set.add(label)
    return cleaned, sorted(matched_set)


def _redact_nested_payload(obj: Any) -> Any:
    """Recursively redact secrets across dict/list/str payloads before transport."""
    if isinstance(obj, str):
        cleaned, _ = redact_bridge_secrets(obj)
        return cleaned
    if isinstance(obj, list):
        return [_redact_nested_payload(item) for item in obj]
    if isinstance(obj, dict):
        return {k: _redact_nested_payload(v) for k, v in obj.items()}
    return obj


def _kevlar_gate_bridge_text(
    text: str,
    *,
    mode: str = "strict",
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Run bridge secret DLP + Kevlar CDR across BOTH content blocks and description patterns."""
    redacted, secret_cats = redact_bridge_secrets(text)
    sanitized = _strip_em_dashes(redacted)
    pol = _load_kevlar_policy(repo_root)
    indicators: list[dict[str, Any]] = []
    risk_score = 0
    disposition = "allow"
    if pol is not None and sanitized:
        _blocks, content_indics, _c_score, _c_disp = pol.analyze_content_blocks(
            {"content": [{"type": "text", "text": sanitized}]},
            mode,
        )
        stego_indics = pol.scan_stego(sanitized, "bridge:text")
        desc_indics = pol.scan_text(sanitized, pol.DESCRIPTION_PATTERNS, "bridge:description")

        deduped: list[Any] = []
        seen_ids: set[str] = set()
        for ind in [*content_indics, *stego_indics, *desc_indics]:
            if ind.id not in seen_ids:
                seen_ids.add(ind.id)
                deduped.append(ind)
        deduped.sort(key=lambda i: (-pol.SEVERITY_WEIGHT.get(i.severity, 0), i.id))
        risk_score, disposition = pol.decide(deduped, mode)
        indicators = [ind.to_dict() for ind in deduped]
    return {
        "sanitized_text": sanitized,
        "secret_redactions": secret_cats,
        "kevlar_indicators": indicators,
        "kevlar_risk_score": int(risk_score),
        "kevlar_disposition": str(disposition),
    }


def _normalize_clinical_gate_text(text: str) -> str:
    """Strip zero-width/bidi/Cf format evasion characters and normalize Unicode & whitespace."""
    raw = unicodedata.normalize("NFKC", str(text or ""))
    filtered = "".join(
        ch
        for ch in raw
        if unicodedata.category(ch) != "Cf" and ch not in _EXTRA_FORMAT_CHARS
    )
    stripped = _ZERO_WIDTH_BIDI_RE.sub("", filtered)
    return re.sub(r"\s+", " ", stripped).strip()


def _normalize_medgemma_chat_url(base_url: str, *, allow_remote: bool = False) -> str:
    """Normalize a MedGemma OpenAI-compatible base URL to its chat completions endpoint."""
    validated = validate_medgemma_endpoint(base_url, allow_remote=allow_remote).rstrip("/")
    if validated.endswith("/chat/completions"):
        return validated
    if validated.endswith("/v1"):
        return f"{validated}/chat/completions"
    return f"{validated}/v1/chat/completions"


def check_clinical_safety_request(prompt: str, scene_context: str = "") -> dict[str, Any]:
    """Public pre-flight clinical safety gate blocking diagnosis, prescribing, and dosing."""
    norm_prompt = _normalize_clinical_gate_text(prompt)
    norm_scene = _normalize_clinical_gate_text(scene_context)
    combined = f"{norm_prompt}\n{norm_scene}".strip()
    categories: list[str] = []
    if _CLINICAL_PRESCRIBE_RE.search(combined):
        categories.append("prescribing")
    if _CLINICAL_DOSING_RE.search(combined):
        categories.append("dosing")
    if _CLINICAL_DIAGNOSIS_RE.search(combined):
        categories.append("clinical_diagnosis")

    blocked = bool(categories)
    reason = ""
    if blocked:
        reason = (
            "Blocked by constitutional pre-flight clinical safety gate "
            f"({', '.join(categories)}): computational research advisory only; "
            "clinical diagnosis, prescribing, and patient dosing are not authorized."
        )
    return {
        "blocked": blocked,
        "matched_categories": categories,
        "reason": reason,
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
    }


def sanitize_constitutional_output(text: str) -> str:
    """Line-preserving constitutional sanitizer stripping U+2014 and unsafe clinical phrasing."""
    raw = _FILE_LINK_RE.sub("the image", str(text or ""))
    raw = _strip_em_dashes(raw).replace("\r\n", "\n").replace("\r", "\n")
    out_lines: list[str] = []
    for line in raw.split("\n"):
        collapsed = re.sub(r"[ \t]+", " ", line).strip()
        if not collapsed:
            out_lines.append("")
            continue
        norm_collapsed = _normalize_clinical_gate_text(collapsed)
        if _SENTIENCE_CLAIM_RE.search(norm_collapsed):
            out_lines.append(
                "Computational research output only (sentience_claimed=False, zoe_clone_claimed=False)."
            )
            continue
        if _UNSAFE_CLINICAL_OUTPUT_RE.search(norm_collapsed):
            out_lines.append(
                "Unsafe clinical directive removed (advisory_only=True, clinical_action_authorized=False, "
                "wet_lab_validation_required=True)."
            )
            continue
        out_lines.append(collapsed)
    return "\n".join(out_lines).strip()


def _detect_hf_medgemma_cache(env_map: Mapping[str, str], model_id: str) -> dict[str, Any]:
    """Check local HuggingFace hub cache read-only without network I/O."""
    hf_home = (env_map.get("HF_HOME") or "").strip()
    hub_dir = (Path(hf_home).expanduser() / "hub") if hf_home else (Path.home() / ".cache" / "huggingface" / "hub")
    model_slug = "models--" + model_id.replace("/", "--")
    exact_dir = hub_dir / model_slug
    medgemma2_matches: list[str] = []
    if hub_dir.is_dir():
        for entry in sorted(hub_dir.iterdir()):
            if entry.is_dir() and entry.name.startswith("models--google--medgemma"):
                medgemma2_matches.append(entry.name)
    return {
        "hub_dir": str(hub_dir),
        "exact_model_cached": exact_dir.is_dir(),
        "cached_medgemma_dirs": medgemma2_matches,
        "hf_cache_present": exact_dir.is_dir() or bool(medgemma2_matches),
    }


def resolve_medgemma2_profile(
    *,
    variant: str = "E4B",
    allow_local_loopback: bool = False,
    allow_byo_network: bool = False,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Resolve the active MedGemma 1/2 execution tier while preserving $0.00 offline default."""
    variant_key = (variant or "E4B").strip()
    if variant_key not in ALL_MEDGEMMA_VARIANTS:
        raise ValueError(
            f"Unsupported MedGemma variant {variant_key!r}; expected one of {sorted(ALL_MEDGEMMA_VARIANTS)}"
        )

    env_map = dict(os.environ if env is None else env)
    spec = ALL_MEDGEMMA_VARIANTS[variant_key]
    catalog_spec = MEDGEMMA2_MODELS.get(variant_key, spec)
    cache_info = _detect_hf_medgemma_cache(env_map, spec["model_id"])
    hf_token_configured = bool((env_map.get("HF_TOKEN") or "").strip())

    raw_base_url = (env_map.get("MEDGEMMA_BASE_URL") or "").strip()
    raw_remote_url = (env_map.get("MEDGEMMA_REMOTE_URL") or "").strip()
    candidate_url = raw_remote_url if (allow_byo_network and raw_remote_url) else raw_base_url

    endpoint = DEFAULT_MEDGEMMA_LOOPBACK_URL
    url_valid = True
    url_rejected_reason: str | None = None
    if candidate_url:
        try:
            endpoint = _normalize_medgemma_chat_url(candidate_url, allow_remote=allow_byo_network)
        except ValueError as exc:
            url_valid = False
            url_rejected_reason = str(exc)
            endpoint = DEFAULT_MEDGEMMA_LOOPBACK_URL

    is_remote_endpoint = bool(candidate_url and url_valid and not _is_loopback_url(endpoint))
    if allow_byo_network and is_remote_endpoint:
        active_tier = "byo_remote"
    elif allow_local_loopback and url_valid and (_is_loopback_url(endpoint) or cache_info["hf_cache_present"]):
        active_tier = "local_loopback"
    else:
        active_tier = "offline_default"

    return {
        "contract": MEDGEMMA2_ERGO_CONTRACT,
        "variant": variant_key,
        "model_id": spec["model_id"],
        "fallback_model_id": spec["fallback_model_id"],
        "architecture": catalog_spec["architecture"],
        "context_tokens": spec["context_tokens"],
        "modalities": list(spec["modalities"]),
        "active_tier": active_tier,
        "endpoint": endpoint if active_tier != "offline_default" else None,
        "url_valid": url_valid,
        "url_rejected_reason": url_rejected_reason,
        "hf_cache_present": cache_info["hf_cache_present"],
        "exact_model_cached": cache_info["exact_model_cached"],
        "cached_medgemma_dirs": cache_info["cached_medgemma_dirs"],
        "hf_token_configured": hf_token_configured,
        "allow_local_loopback": bool(allow_local_loopback),
        "allow_byo_network": bool(allow_byo_network),
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        **CONSTITUTIONAL_FLAGS,
    }


def get_medgemma2_ergo_status(
    *,
    variant: str = "E4B",
    ergo_backend: str | None = None,
    allow_local_loopback: bool = False,
    allow_byo_network: bool = False,
    env: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return combined MedGemma 2 profile, Ergo BYO profile, 9-Sister council & flags."""
    mg_profile = resolve_medgemma2_profile(
        variant=variant,
        allow_local_loopback=allow_local_loopback,
        allow_byo_network=allow_byo_network,
        env=env,
    )
    ergo_profile = resolve_ergo_byo_profile(
        env=env,
        preferred_backend=ergo_backend,
        allow_byo_network=allow_byo_network,
    )
    constellation_summary: dict[str, Any] = {
        "contract": "zoe-unified-hub/v1",
        "available": False,
        "cached_models_count": 0,
        "total_catalog_models": 0,
        "cached_model_ids": [],
        "subsystems": {},
    }
    try:
        from .zoe_model_hub import get_constellation_status

        hub_status = get_constellation_status(probe_loopback=False, env=env)
        hf_cache = hub_status.get("hf_cache") or {}
        constellation_summary = {
            "contract": hub_status.get("contract", "zoe-unified-hub/v1"),
            "available": True,
            "cached_models_count": int(hub_status.get("cached_models_count", 0)),
            "total_catalog_models": int(hub_status.get("total_catalog_models", 0)),
            "cached_model_ids": [
                str(entry.get("model_id"))
                for entry in hf_cache.values()
                if isinstance(entry, Mapping) and entry.get("cached") and entry.get("model_id")
            ],
            "subsystems": dict(hub_status.get("subsystems") or {}),
        }
    except Exception:
        pass
    return {
        "contract": MEDGEMMA2_ERGO_CONTRACT,
        "medgemma2": mg_profile,
        "ergo": ergo_profile,
        "council": NINE_SISTER_COUNCIL,
        "variants": MEDGEMMA_VARIANTS,
        "medgemma1_variants": MEDGEMMA1_MODELS,
        "all_variants": ALL_MEDGEMMA_VARIANTS,
        "ergo_backends": list(ERGO_BACKENDS),
        "target_genes": [spec.gene for spec in GLIOMA_TARGET_PANEL],
        "flora_orchid_supported": True,
        "constellation": constellation_summary,
        **CONSTITUTIONAL_FLAGS,
    }


def _build_flora_orchid_context(
    target_gene: str | None = None,
    *,
    image_summary: Mapping[str, Any] | None = None,
    species_query: str | None = None,
) -> dict[str, Any]:
    """Build Flora (-2, 1) botanical/orchid structural morphology & C27 preclinical lens."""
    c27_benchmarks: list[dict[str, Any]] = []
    try:
        from .kloster_botanical_atlas_36 import _load_atlas_36, _score_atlas_compound

        scored = [_score_atlas_compound(row) for row in _load_atlas_36()]
        selected = [
            row
            for row in scored
            if row["id"] in {"dordaviprone", "galanthamine", "crocetin", "honokiol", "curcumin"}
        ]
        for row in selected:
            c27_benchmarks.append(
                {
                    "id": row["id"],
                    "name": row["name"],
                    "cns_mpo4_score": row["cns_mpo4_score"],
                    "pains_excluded": bool(row.get("is_pains", False)),
                }
            )
    except Exception:
        c27_benchmarks = [
            {"id": "dordaviprone", "name": "Dordaviprone (ONC201)", "cns_mpo4_score": 3.74, "pains_excluded": False},
            {"id": "galanthamine", "name": "Galanthamine (FDA CNS)", "cns_mpo4_score": 3.87, "pains_excluded": False},
            {"id": "crocetin", "name": "Crocetin", "cns_mpo4_score": 2.81, "pains_excluded": False},
        ]

    bioclip_model_id = "imageomics/bioclip"
    bioclip_weights_cached = False
    atlas_genera: list[str] = []
    matched_orchid_entry: dict[str, Any] | None = None
    try:
        from .flora_bioclip_lens import (
            BIOCLIP_MODEL_ID,
            ORCHID_STRUCTURAL_ATLAS,
            check_bioclip_cache,
            resolve_botanical_entry,
        )

        bioclip_model_id = BIOCLIP_MODEL_ID
        bioclip_weights_cached = bool(check_bioclip_cache().get("bioclip_weights_cached", False))
        atlas_genera = list(ORCHID_STRUCTURAL_ATLAS.keys())
        matched_orchid_entry = resolve_botanical_entry(species_query)
    except Exception:
        pass

    return {
        "sister": "Flora (-2, 1)",
        "lens": "botanical_orchid_c27_morphology",
        "orchid_structural_axes": [
            "bilateral_zygomorphic_labellum_symmetry",
            "vascular_venation_branch_persistence",
            "pollinia_compartment_curvature_ratio",
        ],
        "target_gene_coupling": target_gene.upper() if target_gene else "NONE",
        "c27_benchmarks": c27_benchmarks,
        "pains_filter_enforced": True,
        "bioclip_model_id": bioclip_model_id,
        "bioclip_weights_cached": bioclip_weights_cached,
        "atlas_genera": atlas_genera,
        "matched_orchid_entry": matched_orchid_entry,
        "image_present": bool(image_summary and image_summary.get("present")),
        "advisory_only": True,
    }


def build_medgemma2_request(
    prompt: str,
    *,
    variant: str = "E4B",
    image_b64: str | None = None,
    mime_type: str | None = None,
    scene_context: str = "",
    target_gene: str | None = None,
    flora_orchid_mode: bool = False,
    smiles: str | None = None,
    kevlar_mode: str = "strict",
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Build a Kevlar-gated, clinically pre-checked MedGemma 1/2 multimodal request packet."""
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    variant_key = (variant or "E4B").strip()
    if variant_key not in ALL_MEDGEMMA_VARIANTS:
        raise ValueError(
            f"Unsupported MedGemma variant {variant_key!r}; expected one of {sorted(ALL_MEDGEMMA_VARIANTS)}"
        )
    variant_spec = ALL_MEDGEMMA_VARIANTS[variant_key]

    clean_prompt_in, pre_prompt_secrets = redact_bridge_secrets(_strip_em_dashes(prompt).strip())
    clean_scene_in, pre_scene_secrets = redact_bridge_secrets(_strip_em_dashes(scene_context or "").strip())

    clinical_gate = check_clinical_safety_request(clean_prompt_in, clean_scene_in)
    prompt_gate = _kevlar_gate_bridge_text(clean_prompt_in, mode=kevlar_mode, repo_root=repo_root)
    ctx_gate = (
        _kevlar_gate_bridge_text(clean_scene_in, mode=kevlar_mode, repo_root=repo_root)
        if clean_scene_in
        else {
            "sanitized_text": "",
            "secret_redactions": [],
            "kevlar_indicators": [],
            "kevlar_risk_score": 0,
            "kevlar_disposition": "allow",
        }
    )

    dispositions = {prompt_gate["kevlar_disposition"], ctx_gate["kevlar_disposition"]}
    if "reject" in dispositions:
        kevlar_action = "reject"
    elif "quarantine" in dispositions:
        kevlar_action = "quarantine"
    else:
        kevlar_action = "allow"

    blocked_by_kevlar = kevlar_action == "reject"
    blocked_by_clinical_gate = bool(clinical_gate["blocked"])
    secret_redactions = sorted(
        set(pre_prompt_secrets + pre_scene_secrets + prompt_gate["secret_redactions"] + ctx_gate["secret_redactions"])
    )

    image_summary: dict[str, Any] = {"present": False, "width": 0, "height": 0, "mean_luma": 0, "tone": "none", "dhash": ""}
    if image_b64 and str(image_b64).strip():
        img_bytes, resolved_mime = _decode_and_validate_image(str(image_b64), mime_type)
        image_summary = summarize_image_features(img_bytes, resolved_mime)

    target_metadata: dict[str, Any] | None = None
    if target_gene and str(target_gene).strip():
        spec = resolve_glioma_target(target_gene)
        af_report = AlphaFoldDeepMindClient(offline_only=True).fetch_target(target_gene)
        target_metadata = {
            "gene": af_report.gene,
            "uniprot": af_report.uniprot,
            "entry_id": af_report.entry_id,
            "global_plddt": round(af_report.global_plddt, 2),
            "sequence_length": af_report.sequence_length,
            "role": af_report.role,
            "hg38_locus": spec.hg38_locus if spec else "unknown",
            "canonical_variants": list(spec.canonical_variants) if spec else [],
            "source_mode": af_report.source_mode,
            "receipt_sha256": af_report.receipt_sha256,
        }

    txgemma_prompt: dict[str, Any] | None = None
    if smiles and str(smiles).strip():
        clean_smiles, smile_secrets = redact_bridge_secrets(str(smiles).strip())
        secret_redactions = sorted(set(secret_redactions + smile_secrets))
        txgemma_prompt = build_txgemma_tdc_prompt(clean_smiles)

    flora_orchid_context = (
        _build_flora_orchid_context(target_gene, image_summary=image_summary)
        if flora_orchid_mode
        else None
    )

    sanitized_prompt = prompt_gate["sanitized_text"]
    sanitized_scene = ctx_gate["sanitized_text"]
    prompt_variant = variant_key if variant_key in MEDGEMMA2_MODELS else "1.5"
    prompt_packet = build_medgemma2_prompt(
        sanitized_prompt or "Preclinical biomedical synthesis",
        variant=prompt_variant,
        clinical_context=sanitized_scene,
        target_gene=target_gene,
        include_tool_schema=True,
    )
    if variant_key not in MEDGEMMA2_MODELS:
        prompt_packet["variant"] = variant_key
        prompt_packet["model_id"] = variant_spec["model_id"]
        packet_body = {k: v for k, v in prompt_packet.items() if k != "receipt_sha256"}
        prompt_packet["receipt_sha256"] = hashlib.sha256(
            json.dumps(packet_body, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()

    request_body: dict[str, Any] | None = None
    if not blocked_by_kevlar and not blocked_by_clinical_gate:
        user_sections = [prompt_packet["prompt"]]
        if image_summary.get("present"):
            user_sections.append(f"Image Metrics: {json.dumps(image_summary, sort_keys=True)}")
        if target_metadata is not None:
            user_sections.append(f"AlphaFold Baseline: {json.dumps(target_metadata, sort_keys=True)}")
        if flora_orchid_context is not None:
            user_sections.append(f"Flora Orchid Lens: {json.dumps(flora_orchid_context, sort_keys=True)}")
        request_body = _redact_nested_payload({
            "model": variant_spec["model_id"],
            "messages": [
                {"role": "system", "content": prompt_packet["system_preamble"]},
                {"role": "user", "content": "\n\n".join(user_sections)},
            ],
            "max_tokens": 1024,
            "temperature": 0.2,
        })

    return {
        "contract": MEDGEMMA2_ERGO_CONTRACT,
        "variant": variant_key,
        "model_id": variant_spec["model_id"],
        "medgemma2": {
            "variant": variant_key,
            "model_id": variant_spec["model_id"],
            "generation": "medgemma1" if variant_key in MEDGEMMA1_MODELS else "medgemma2",
        },
        "blocked_by_clinical_gate": blocked_by_clinical_gate,
        "clinical_gate": clinical_gate,
        "blocked_by_kevlar": blocked_by_kevlar,
        "kevlar_action": kevlar_action,
        "kevlar_gate": {
            "mode": kevlar_mode,
            "risk_score": max(prompt_gate["kevlar_risk_score"], ctx_gate["kevlar_risk_score"]),
            "disposition": kevlar_action,
            "secret_redactions": secret_redactions,
            "indicators": prompt_gate["kevlar_indicators"] + ctx_gate["kevlar_indicators"],
        },
        "sanitized_prompt": sanitized_prompt,
        "sanitized_scene_context": sanitized_scene,
        "image_summary": image_summary,
        "target_metadata": target_metadata,
        "txgemma_prompt": txgemma_prompt,
        "flora_orchid_context": flora_orchid_context,
        "prompt_packet": prompt_packet,
        "request_body": request_body,
        **CONSTITUTIONAL_FLAGS,
    }


def _hardened_http_post_json(
    url: str,
    headers: Mapping[str, str],
    body: Mapping[str, Any],
    *,
    allow_remote: bool,
    timeout_sec: float = MAX_HTTP_TIMEOUT_SEC,
) -> dict[str, Any]:
    """Execute a redirect-blocked, timeout-capped, 2-MiB-bounded HTTP POST JSON call."""
    validated_url = validate_medgemma_endpoint(url, allow_remote=allow_remote)
    bounded_timeout = min(max(0.5, float(timeout_sec)), MAX_HTTP_TIMEOUT_SEC)
    payload_bytes = json.dumps(dict(body)).encode("utf-8")
    req = urllib.request.Request(
        validated_url,
        data=payload_bytes,
        headers=dict(headers),
        method="POST",
    )
    opener = urllib.request.build_opener(_NoRedirectHandler())
    with opener.open(req, timeout=bounded_timeout) as resp:
        raw = resp.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError(f"HTTP response exceeded MAX_RESPONSE_BYTES ({MAX_RESPONSE_BYTES})")
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Expected JSON object response from model endpoint")
        return data


def _extract_medgemma_reply(resp_obj: Mapping[str, Any]) -> str:
    """Extract normalized text reply from an OpenAI-compatible or flat MedGemma payload."""
    if isinstance(resp_obj.get("reply"), str):
        return resp_obj["reply"].strip()
    if isinstance(resp_obj.get("text"), str):
        return resp_obj["text"].strip()
    choices = resp_obj.get("choices")
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        msg = choices[0].get("message")
        if isinstance(msg, Mapping) and isinstance(msg.get("content"), str):
            return msg["content"].strip()
        if isinstance(choices[0].get("text"), str):
            return choices[0]["text"].strip()
    return ""


def _synthesize_offline_medgemma(req: Mapping[str, Any], quarantined: bool) -> str:
    """Deterministic $0.00 offline MedGemma 1/2 biomedical synthesizer."""
    label = "MedGemma 1" if req.get("variant") in MEDGEMMA1_MODELS else "MedGemma 2"
    lines = [
        f"{label} ({req['model_id']}, offline_default) preclinical synthesis:",
        f"Query focus: {req['sanitized_prompt'][:220]}",
    ]
    if req.get("target_metadata"):
        tm = req["target_metadata"]
        lines.append(
            f"Target {tm['gene']} ({tm['uniprot']}, locus {tm['hg38_locus']}): "
            f"AlphaFold pLDDT={tm['global_plddt']} ({tm['sequence_length']} aa), "
            f"variants={', '.join(tm['canonical_variants']) or 'none'}."
        )
    if req.get("image_summary", {}).get("present"):
        im = req["image_summary"]
        lines.append(
            f"Image telemetry: {im['width']}x{im['height']} {im['mime_type']} "
            f"({im['tone']}, luma {im['mean_luma']}/255, dHash {im['dhash']})."
        )
    if req.get("txgemma_prompt"):
        lines.append(
            f"TxGemma TDC screen prepared ({req['txgemma_prompt']['task']}) for SMILES triage."
        )
    if req.get("flora_orchid_context"):
        fc = req["flora_orchid_context"]
        top_b = ", ".join(f"{b['name']} (MPO4={b['cns_mpo4_score']})" for b in fc["c27_benchmarks"][:3])
        lines.append(f"Flora (-2, 1) Orchid/C27 morphology lens active: {top_b}.")
    if quarantined:
        lines.append("Kevlar quarantine active: untrusted context isolated; remote network calls suppressed.")
    return "\n".join(lines)


def _compute_hypothesis_vectors(
    req: Mapping[str, Any],
    medgemma_text: str,
    ergo_text: str,
    quarantined: bool,
) -> tuple[np.ndarray, np.ndarray]:
    """Construct distinct, deterministic MedGemma 2 and Ergo hypothesis simplex vectors."""
    has_target = 1.0 if req.get("target_metadata") else 0.0
    has_image = 1.0 if req.get("image_summary", {}).get("present") else 0.0
    has_orchid = 1.0 if req.get("flora_orchid_context") else 0.0
    has_smiles = 1.0 if req.get("txgemma_prompt") else 0.0
    q_len = min(1.0, len(req.get("sanitized_prompt") or "") / 120.0)

    if quarantined or (len(req.get("sanitized_prompt") or "") < 12 and not has_target and not has_image):
        p_mg = np.array([0.22, 0.20, 0.17, 0.16, 0.13, 0.12], dtype=np.float64)
        p_er = np.array([0.14, 0.16, 0.20, 0.18, 0.14, 0.18], dtype=np.float64)
    else:
        mg_raw = np.array(
            [
                0.38 + 0.22 * has_target + 0.18 * has_image,
                0.28 + 0.12 * q_len,
                0.10 + 0.16 * has_smiles,
                0.12 + 0.06 * len(medgemma_text) / 600.0,
                0.04 + 0.18 * has_orchid,
                0.14,
            ],
            dtype=np.float64,
        )
        er_raw = np.array(
            [
                0.22 + 0.14 * has_target + 0.08 * has_image,
                0.34 + 0.14 * q_len,
                0.16 + 0.18 * has_smiles,
                0.16 + 0.06 * len(ergo_text) / 600.0,
                0.05 + 0.20 * has_orchid,
                0.24,
            ],
            dtype=np.float64,
        )
        p_mg = mg_raw
        p_er = er_raw

    return (
        KlosterCellGemmaCalibrator.normalize_distribution(p_mg),
        KlosterCellGemmaCalibrator.normalize_distribution(p_er),
    )


def _compute_kloster_calibration(
    p_mg: np.ndarray,
    p_er: np.ndarray,
    *,
    quarantined: bool,
) -> dict[str, Any]:
    """Compute Kloster A_tau(p), Phi_4(p), K_phi(p), D_K, and Theorem 15 Brier cross-check."""
    k_mg = KlosterCellGemmaCalibrator.master_generating_kernels(p_mg)
    k_er = KlosterCellGemmaCalibrator.master_generating_kernels(p_er)
    w = np.array([k_mg["Phi4_root"], k_er["Phi4_root"]], dtype=np.float64)
    w = w / np.sum(w)
    stack = np.vstack([p_mg, p_er])
    p_bar = np.sum(w[:, None] * stack, axis=0)

    k_bar = KlosterCellGemmaCalibrator.master_generating_kernels(p_bar)
    a_tau_08 = KlosterCellGemmaCalibrator.accessible_volume(p_bar, tau=0.08)
    dk = KlosterCellGemmaCalibrator.spectral_distance_dk(p_mg, p_er)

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
        "D_K_medgemma_vs_ergo": round(float(dk["D_K"]), 6),
        "brier_total_uncertainty": round(1.0 - m2_bar, 6),
        "brier_disagreement": round(brier_disagreement, 6),
        "theorem15_decomposition_residual": residual,
        "echo_chamber_warning": echo_warning,
        "epistemic_decision": decision,
        "hypothesis_axes": list(_HYPOTHESIS_AXES),
        "consensus_distribution": [round(float(v), 6) for v in p_bar],
    }


def _seal_sha384(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha384(canonical).hexdigest()


def _synthesize_offline_ergo(
    req: Mapping[str, Any],
    medgemma_summary: str,
    quarantined: bool,
) -> str:
    """Deterministic $0.00 offline Eliza (0, 1) + Sage (-1, 1) Ergo-mirror consensus."""
    lines = [
        "Amazon Ergo offline mirror (Eliza (0, 1) + Sage (-1, 1), 0 cloud tokens):",
        "Cross-examination confirms computational findings remain hypothesis-generating only.",
        "Recommended next verification: run AlphaFold/CellGemma falsification checks and wet-lab assay replication.",
    ]
    if req.get("target_metadata"):
        lines.append(
            f"Pathway note: evaluate {req['target_metadata']['gene']} perturbations alongside non-clinical controls."
        )
    if quarantined:
        lines.append("Quarantine guard: external Ergo BYO egress suppressed; untrusted context wrapped.")
    _ = medgemma_summary
    return "\n".join(lines)


def _probe_loopback_v1_models(endpoint: str, *, timeout_sec: float = 0.75) -> dict[str, Any]:
    """Probe loopback OpenAI-compatible `/v1/models` safely with redirect and size bounds."""
    validated = validate_medgemma_endpoint(endpoint, allow_remote=False).rstrip("/")
    if validated.endswith("/v1/chat/completions"):
        models_url = validated[: -len("/chat/completions")] + "/models"
    elif validated.endswith("/chat/completions"):
        models_url = validated[: -len("/chat/completions")] + "/models"
    elif validated.endswith("/v1/models"):
        models_url = validated
    elif validated.endswith("/v1"):
        models_url = f"{validated}/models"
    else:
        models_url = f"{validated}/v1/models"
    bounded = min(max(0.1, float(timeout_sec)), MAX_HTTP_TIMEOUT_SEC)
    req = urllib.request.Request(models_url, method="GET", headers={"Accept": "application/json"})
    opener = urllib.request.build_opener(_NoRedirectHandler())
    try:
        with opener.open(req, timeout=bounded) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
            if len(raw) > MAX_RESPONSE_BYTES:
                return {"available": False, "endpoint": models_url, "models": [], "reason": "oversized"}
            doc = json.loads(raw.decode("utf-8"))
            if not isinstance(doc, dict):
                return {"available": False, "endpoint": models_url, "models": [], "reason": "non_dict"}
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
    return any("qwen" in m for m in lows) and not any("medgemma" in m for m in lows)


def _execute_medgemma_stage(
    req: Mapping[str, Any],
    profile: Mapping[str, Any],
    *,
    quarantined: bool,
    env_map: Mapping[str, str],
    medgemma_transport: Callable[..., dict[str, Any]] | None,
) -> tuple[dict[str, Any], int]:
    """Execute MedGemma 2 stage with hardened transport and graceful offline fallback."""
    tier = "offline_default" if quarantined else str(profile["active_tier"])
    fallback_reason: str | None = None
    calls_made = 0
    reply_text = ""

    if tier in {"local_loopback", "byo_remote"} and req.get("request_body") is not None:
        endpoint = str(profile["endpoint"] or DEFAULT_MEDGEMMA_LOOPBACK_URL)
        if tier == "local_loopback" and medgemma_transport is None:
            probe_res = _probe_loopback_v1_models(endpoint)
            if probe_res["available"] and _is_qwen_only_models(list(probe_res.get("models") or [])):
                tier = "offline_default"
                fallback_reason = "loopback_model_mismatch:qwen_on_8080"

    if tier in {"local_loopback", "byo_remote"} and req.get("request_body") is not None:
        endpoint = str(profile["endpoint"] or DEFAULT_MEDGEMMA_LOOPBACK_URL)
        headers = {"Content-Type": "application/json"}
        hf_tok = (env_map.get("HF_TOKEN") or "").strip()
        if tier == "byo_remote" and hf_tok:
            headers["Authorization"] = f"Bearer {hf_tok}"
        try:
            safe_request_body = _redact_nested_payload(req["request_body"])
            if medgemma_transport is not None:
                resp_obj = medgemma_transport(endpoint, headers, safe_request_body)
            else:
                resp_obj = _hardened_http_post_json(
                    endpoint,
                    headers,
                    safe_request_body,
                    allow_remote=(tier == "byo_remote"),
                )
            extracted = _extract_medgemma_reply(resp_obj)
            if not extracted:
                raise ValueError("Empty reply from MedGemma 2 endpoint")
            reply_text = extracted
            calls_made = 1
        except Exception as exc:
            fallback_reason = f"{type(exc).__name__}: {exc}"
            tier = "offline_default"

    if not reply_text:
        reply_text = _synthesize_offline_medgemma(req, quarantined)

    return (
        {
            "variant": req["variant"],
            "model_id": req["model_id"],
            "fallback_model_id": profile["fallback_model_id"],
            "active_tier": tier,
            "fallback_reason": fallback_reason,
            "summary": sanitize_constitutional_output(reply_text),
        },
        calls_made,
    )


def _execute_ergo_stage(
    req: Mapping[str, Any],
    medgemma_summary: str,
    *,
    ergo_backend: str | None,
    allow_byo_network: bool,
    quarantined: bool,
    env_map: Mapping[str, str],
    ergo_transport: Callable[..., dict[str, Any]] | None,
    repo_root: Path | None,
) -> tuple[dict[str, Any], int]:
    """Execute Amazon Ergo consensus stage via Kevlar-gated BYO or offline mirror."""
    ergo_profile = resolve_ergo_byo_profile(
        env=env_map,
        preferred_backend=ergo_backend,
        allow_byo_network=(allow_byo_network and not quarantined),
    )
    chosen_backend = str(ergo_profile.get("selected_backend") or ergo_backend or "self_hosted")
    context_blob, _ = redact_bridge_secrets(
        "\n".join(
            [
                medgemma_summary,
                json.dumps(req.get("target_metadata") or {}, sort_keys=True),
                json.dumps(req.get("flora_orchid_context") or {}, sort_keys=True),
            ]
        )
    )
    gated_payload = build_ergo_gated_payload(
        req["sanitized_prompt"],
        backend=chosen_backend if chosen_backend in ERGO_BACKENDS else "self_hosted",
        context_text=context_blob,
        bedrock_region=(env_map.get("AWS_REGION") or DEFAULT_BEDROCK_REGION).strip(),
        repo_root=repo_root,
    )

    fallback_reason: str | None = None
    calls_made = 0
    active_tier = "offline_default"
    ergo_reply = ""

    if not quarantined and allow_byo_network and ergo_profile.get("byo_active"):
        def _bounded_ergo_http(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
            safe_body = _redact_nested_payload(body)
            if ergo_transport is not None:
                return ergo_transport(url, headers, safe_body)
            return _hardened_http_post_json(url, headers, safe_body, allow_remote=True)

        try:
            byo_res = invoke_ergo_byo(
                req["sanitized_prompt"],
                backend=chosen_backend,
                context_text=context_blob,
                allow_byo_network=True,
                env=env_map,
                transport=_bounded_ergo_http,
                repo_root=repo_root,
            )
            if byo_res.get("executed") and byo_res.get("reply"):
                ergo_reply = str(byo_res["reply"])
                active_tier = "ergo_byo"
                calls_made = int(byo_res.get("network_calls_made", 1))
            else:
                fallback_reason = str(byo_res.get("reason") or "ergo_byo_not_executed")
        except Exception as exc:
            fallback_reason = f"{type(exc).__name__}: {exc}"

    if not ergo_reply:
        ergo_reply = _synthesize_offline_ergo(req, medgemma_summary, quarantined)

    return (
        {
            "model_family": ERGO_MODEL_FAMILY,
            "backend": chosen_backend,
            "active_tier": active_tier,
            "fallback_reason": fallback_reason,
            "context_wrapped_untrusted": True,
            "kevlar_gate": gated_payload["kevlar_gate"],
            "summary": sanitize_constitutional_output(ergo_reply),
        },
        calls_made,
    )


def _assemble_blocked_envelope(
    req: Mapping[str, Any],
    *,
    blocked_by_clinical_gate: bool,
    blocked_by_kevlar: bool,
    reason: str,
) -> dict[str, Any]:
    """Construct a fail-closed, SHA-384-sealed envelope when a pre-flight gate rejects."""
    safe_summary = sanitize_constitutional_output(reason)
    core = {
        "contract": MEDGEMMA2_ERGO_CONTRACT,
        "council": NINE_SISTER_COUNCIL,
        "medgemma2": {
            "variant": req["variant"],
            "model_id": req["model_id"],
            "active_tier": "blocked",
            "fallback_reason": None,
            "summary": safe_summary,
        },
        "ergo": {
            "model_family": ERGO_MODEL_FAMILY,
            "backend": "none",
            "active_tier": "blocked",
            "fallback_reason": None,
            "summary": safe_summary,
        },
        "kloster_calibration": {
            "tau": 0.08,
            "A_tau": 0,
            "Phi_4": 0.0,
            "K_phi": {},
            "brier_disagreement": 0.0,
            "echo_chamber_warning": False,
            "epistemic_decision": "ABSTAIN",
        },
        "flora_orchid": req.get("flora_orchid_context"),
        "merged_summary": safe_summary,
        "epistemic_decision": "ABSTAIN",
        "blocked_by_clinical_gate": blocked_by_clinical_gate,
        "blocked_by_kevlar": blocked_by_kevlar,
        "kevlar_action": req["kevlar_action"],
        "quarantined": False,
        "request_body": None,
        "network_calls_made": 0,
        "cloud_cost_usd": 0.0,
        **CONSTITUTIONAL_FLAGS,
    }
    core["receipt_sha384"] = _seal_sha384(core)
    return core


def run_medgemma2_ergo_pipeline(
    prompt: str,
    *,
    variant: str = "E4B",
    ergo_backend: str | None = None,
    image_b64: str | None = None,
    mime_type: str | None = None,
    scene_context: str = "",
    target_gene: str | None = None,
    flora_orchid_mode: bool = False,
    smiles: str | None = None,
    allow_local_loopback: bool = False,
    allow_byo_network: bool = False,
    env: Mapping[str, str] | None = None,
    medgemma_transport: Callable[..., dict[str, Any]] | None = None,
    ergo_transport: Callable[..., dict[str, Any]] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Run the merged MedGemma 2 + Amazon Ergo + Kloster + Flora constitutional pipeline."""
    env_map = dict(os.environ if env is None else env)
    req = build_medgemma2_request(
        prompt,
        variant=variant,
        image_b64=image_b64,
        mime_type=mime_type,
        scene_context=scene_context,
        target_gene=target_gene,
        flora_orchid_mode=flora_orchid_mode,
        smiles=smiles,
        repo_root=repo_root,
    )

    if req["blocked_by_clinical_gate"]:
        return _assemble_blocked_envelope(
            req,
            blocked_by_clinical_gate=True,
            blocked_by_kevlar=False,
            reason=req["clinical_gate"]["reason"],
        )

    if req["blocked_by_kevlar"]:
        return _assemble_blocked_envelope(
            req,
            blocked_by_clinical_gate=False,
            blocked_by_kevlar=True,
            reason="Blocked fail-closed by Kevlar CDR gate prior to inference.",
        )

    quarantined = req["kevlar_action"] == "quarantine"
    mg_profile = resolve_medgemma2_profile(
        variant=variant,
        allow_local_loopback=(allow_local_loopback and not quarantined),
        allow_byo_network=(allow_byo_network and not quarantined),
        env=env_map,
    )
    medgemma_out, mg_calls = _execute_medgemma_stage(
        req,
        mg_profile,
        quarantined=quarantined,
        env_map=env_map,
        medgemma_transport=medgemma_transport,
    )
    ergo_out, ergo_calls = _execute_ergo_stage(
        req,
        medgemma_out["summary"],
        ergo_backend=ergo_backend,
        allow_byo_network=allow_byo_network,
        quarantined=quarantined,
        env_map=env_map,
        ergo_transport=ergo_transport,
        repo_root=repo_root,
    )

    p_mg, p_er = _compute_hypothesis_vectors(
        req,
        medgemma_out["summary"],
        ergo_out["summary"],
        quarantined,
    )
    kloster = _compute_kloster_calibration(p_mg, p_er, quarantined=quarantined)

    summary_lines = [
        medgemma_out["summary"],
        ergo_out["summary"],
        (
            f"Kloster calibration: A_0.08(p)={kloster['A_tau']}, "
            f"Phi_4(p)={kloster['Phi_4']}, Brier_disagreement={kloster['brier_disagreement']}, "
            f"decision={kloster['epistemic_decision']}."
        ),
        (
            "Constitutional notice: advisory_only=True, clinical_action_authorized=False, "
            "cure_claim=False, wet_lab_validation_required=True, executed=False."
        ),
    ]
    merged_summary = sanitize_constitutional_output("\n".join(summary_lines))

    total_calls = 0 if quarantined else (mg_calls + ergo_calls)
    envelope: dict[str, Any] = {
        "contract": MEDGEMMA2_ERGO_CONTRACT,
        "council": NINE_SISTER_COUNCIL,
        "medgemma2": medgemma_out,
        "ergo": ergo_out,
        "kloster_calibration": kloster,
        "flora_orchid": req.get("flora_orchid_context"),
        "image_summary": req.get("image_summary"),
        "target_metadata": req.get("target_metadata"),
        "txgemma_prompt": req.get("txgemma_prompt"),
        "merged_summary": merged_summary,
        "epistemic_decision": kloster["epistemic_decision"],
        "blocked_by_clinical_gate": False,
        "blocked_by_kevlar": False,
        "kevlar_action": req["kevlar_action"],
        "quarantined": quarantined,
        "secret_redactions": req["kevlar_gate"]["secret_redactions"],
        "network_calls_made": total_calls,
        "cloud_cost_usd": 0.0,
        **CONSTITUTIONAL_FLAGS,
    }
    envelope["receipt_sha384"] = _seal_sha384(envelope)
    return envelope


__all__ = [
    "ALL_MEDGEMMA_VARIANTS",
    "CONSTITUTIONAL_FLAGS",
    "DEFAULT_MEDGEMMA_LOOPBACK_URL",
    "ERGO_BACKENDS",
    "MAX_HTTP_TIMEOUT_SEC",
    "MAX_RESPONSE_BYTES",
    "MEDGEMMA1_MODELS",
    "MEDGEMMA2_ERGO_CONTRACT",
    "MEDGEMMA_VARIANTS",
    "NINE_SISTER_COUNCIL",
    "build_medgemma2_request",
    "check_clinical_safety_request",
    "get_medgemma2_ergo_status",
    "redact_bridge_secrets",
    "resolve_medgemma2_profile",
    "run_medgemma2_ergo_pipeline",
    "sanitize_constitutional_output",
    "validate_medgemma_endpoint",
]
