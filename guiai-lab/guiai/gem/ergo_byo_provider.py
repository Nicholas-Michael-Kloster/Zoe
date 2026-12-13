"""Amazon FMR Ergo (1.1T MoE / 1M Context) BYO Provider Profile & Kevlar Gate (Stage 4C).

Provides a strictly opt-in, constitutional Bring-Your-Own (BYO) provider tier for
`Amazon-FMR/Ergo` (1,048,576-token context, 55B active / 1.1T total MoE, 8 routed +
1 shared expert) across three supported transports:
  1. OpenRouter (`OPENROUTER_API_KEY`, OpenAI-compatible chat completions)
  2. Amazon Bedrock (`Amazon Ergo-1.0`, zero data retention configuration)
  3. Self-hosted vLLM / SGLang (`ERGO_BASE_URL`, e.g. `Amazon-FMR/Ergo` MXFP4 / `Ergo-dspark`)

Constitutional & Cost Invariants:
  - Strict `$0.00` offline Gear-1 / local Qwen2.5 default: ZERO network calls unless
    `allow_byo_network=True` AND valid BYO credentials/endpoint are explicitly configured.
  - Every outbound payload passes Kevlar Content Disarm & Reconstruct (CDR), secret
    egress DLP redaction, and Zero-Bluff Creative Intelligence constitutional framing.
  - Strictly defensive/research advisory only (`advisory_only=True`,
    `clinical_action_authorized=False`, `cure_claim=False`, `sentience_claimed=False`,
    `zoe_clone_claimed=False`, `l5_agi_qualified=False`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import sys
from typing import Any
from urllib.parse import urlsplit
import urllib.request

ERGO_PROVIDER_CONTRACT: str = "zoe-ergo-byo/v1"
ERGO_PROVIDER_ID: str = "ergo"
ERGO_MODEL_FAMILY: str = "Amazon-FMR/Ergo"
ERGO_CONTEXT_TOKENS: int = 1_048_576
ERGO_TOTAL_PARAMETERS: str = "1.1T MoE"
ERGO_ACTIVE_PARAMETERS: str = "55B"
ERGO_ROUTING_ARCH: str = "8 routed + 1 shared expert"

DEFAULT_OFFLINE_TIER: str = "gear1_eliza_or_local_qwen2.5"
DEFAULT_OPENROUTER_URL: str = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_OPENROUTER_MODEL: str = "amazon/ergo-1.0"
DEFAULT_BEDROCK_MODEL: str = "amazon.ergo-1.0"
DEFAULT_BEDROCK_REGION: str = "us-east-1"
DEFAULT_SELF_HOSTED_MODELS: tuple[str, ...] = (
    "Amazon-FMR/Ergo",
    "Amazon-FMR/Ergo-dspark",
)

SUPPORTED_ERGO_BACKENDS: frozenset[str] = frozenset({"openrouter", "bedrock", "self_hosted"})

ZERO_BLUFF_SYSTEM_PREAMBLE: str = (
    "You are operating as a bounded computational research backend for Zoe Creative Intelligence "
    "(Nicholas Michael Kloster Observatory). Enforce strict epistemic honesty: "
    "measurement != evidence != belief update != action. Never fabricate citations, metrics, "
    "or test outputs. Never use em dashes. Constitutional flags: advisory_only=True, "
    "clinical_action_authorized=False, cure_claim=False, sentience_claimed=False, "
    "zoe_clone_claimed=False, l5_agi_qualified=False."
)

_SECRET_REDACT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "PRIVATE_KEY_PEM",
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----"
            r"|-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----"
        ),
    ),
    ("AWS_ACCESS_KEY", re.compile(r"\b(?:AKIA|ASIA|AIDA|AROA)[0-9A-Z]{16}\b")),
    ("GITHUB_TOKEN", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("API_KEY_PREFIX", re.compile(r"\b(?:AIza[0-9A-Za-z_-]{20,}|sk-(?:ant|proj|or-v1|live|test)-[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9]{24,}|xai-[A-Za-z0-9_-]{20,})\b")),
    ("BEARER_TOKEN", re.compile(r"(?i)\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{16,}\b")),
)

_DEFAULT_REPO_ROOT: Path = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class ErgoBackendSpec:
    """Immutable descriptor for one Amazon FMR Ergo BYO transport backend."""

    backend: str
    display_name: str
    model_id: str
    endpoint: str
    api_format: str
    env_vars: tuple[str, ...]
    zero_data_retention: bool
    supports_1m_context: bool = True
    notes: str = ""


ERGO_BACKEND_SPECS: dict[str, ErgoBackendSpec] = {
    "openrouter": ErgoBackendSpec(
        backend="openrouter",
        display_name="OpenRouter (Amazon Ergo-1.0)",
        model_id=DEFAULT_OPENROUTER_MODEL,
        endpoint=DEFAULT_OPENROUTER_URL,
        api_format="openai_chat_completions",
        env_vars=("OPENROUTER_API_KEY",),
        zero_data_retention=True,
        notes="OpenAI-compatible chat completions endpoint; zero-data-retention routing header enabled.",
    ),
    "bedrock": ErgoBackendSpec(
        backend="bedrock",
        display_name="Amazon Bedrock (Amazon Ergo-1.0)",
        model_id=DEFAULT_BEDROCK_MODEL,
        endpoint="https://bedrock-runtime.us-east-1.amazonaws.com/model/amazon.ergo-1.0/converse",
        api_format="bedrock_converse",
        env_vars=("AWS_BEDROCK_API_KEY", "AWS_BEARER_TOKEN_BEDROCK", "AWS_REGION"),
        zero_data_retention=True,
        notes="Amazon Bedrock zero data retention configuration (no prompt logging or model training).",
    ),
    "self_hosted": ErgoBackendSpec(
        backend="self_hosted",
        display_name="Self-Hosted vLLM / SGLang (Amazon-FMR/Ergo)",
        model_id="Amazon-FMR/Ergo",
        endpoint="http://127.0.0.1:8000/v1/chat/completions",
        api_format="openai_chat_completions",
        env_vars=("ERGO_BASE_URL", "ERGO_SELF_HOSTED_MODEL"),
        zero_data_retention=True,
        notes="Supports local/private vLLM or SGLang serving Amazon-FMR/Ergo (MXFP4) or Ergo-dspark.",
    ),
}


def constitutional_ergo_envelope(**extra: Any) -> dict[str, Any]:
    """Attach mandatory constitutional and branding invariants to every Ergo BYO payload."""
    return {
        "contract": ERGO_PROVIDER_CONTRACT,
        "provider": ERGO_PROVIDER_ID,
        "model_family": ERGO_MODEL_FAMILY,
        "context_window_tokens": ERGO_CONTEXT_TOKENS,
        "total_parameters": ERGO_TOTAL_PARAMETERS,
        "active_parameters": ERGO_ACTIVE_PARAMETERS,
        "routing_architecture": ERGO_ROUTING_ARCH,
        "default_offline_engine": DEFAULT_OFFLINE_TIER,
        "defensive_only": True,
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "wet_lab_validation_required": True,
        **extra,
    }


def validate_ergo_endpoint(url: str) -> str:
    """Validate an Ergo endpoint URL: enforce HTTPS remotely, allow loopback HTTP, block SSRF."""
    clean = (url or "").strip()
    if not clean or any(ch.isspace() or ord(ch) < 32 for ch in clean):
        raise ValueError("Ergo endpoint URL must be a non-empty URL without whitespace or control chars")
    parsed = urlsplit(clean)
    scheme = parsed.scheme.lower()
    if scheme not in {"https", "http"}:
        raise ValueError(f"Unsupported Ergo endpoint scheme {scheme!r}; only https or loopback http allowed")
    if parsed.username or parsed.password:
        raise ValueError("Ergo endpoint URL must not embed credentials in userinfo")
    host = (parsed.hostname or "").strip().lower()
    if not host:
        raise ValueError("Ergo endpoint URL missing hostname")
    if host in {"169.254.169.254", "metadata.google.internal", "100.100.100.200", "0.0.0.0"}:
        raise ValueError(f"Blocked metadata or wildcard host in Ergo endpoint: {host}")
    is_loopback = host == "localhost"
    if not is_loopback:
        try:
            ip = ipaddress.ip_address(host)
            if ip.is_link_local or ip.is_unspecified:
                raise ValueError(f"Blocked link-local or unspecified IP in Ergo endpoint: {host}")
            is_loopback = ip.is_loopback
        except ValueError as err:
            if "Blocked" in str(err):
                raise
    if scheme == "http" and not is_loopback:
        raise ValueError("Non-loopback Ergo endpoints require HTTPS")
    return clean


def redact_secrets(text: str) -> tuple[str, list[str]]:
    """Redact accidental secrets before constructing any outbound BYO Ergo request."""
    if not text:
        return "", []
    cleaned = text
    matched: list[str] = []
    for label, pattern in _SECRET_REDACT_PATTERNS:
        new_text, count = pattern.subn("[REDACTED_SECRET]", cleaned)
        if count > 0:
            cleaned = new_text
            matched.append(label)
    return cleaned, matched


def _load_kevlar_policy(repo_root: Path | None = None) -> Any | None:
    """Load external licensed `kevlar/policy.py` if present; gracefully return None in standalone free Zoe."""
    root = Path(repo_root).resolve() if repo_root else _DEFAULT_REPO_ROOT
    home = Path.home()
    env_k = os.environ.get("ZOE_KEVLAR_ROOT", "").strip() or os.environ.get("KEVLAR_ROOT", "").strip()
    cands = ([Path(env_k).expanduser()] if env_k else []) + [
        root / "components" / "kevlar",
        root.parent / "kevlar",
        home / "kevlar",
        home / "research" / "kevlar",
    ]
    pol_path = next(((c / "policy.py") for c in cands if (c / "policy.py").is_file()), root / "components" / "kevlar" / "policy.py")
    if not pol_path.is_file():
        return None
    mod_name = "_zoe_ergo_kevlar_policy"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, str(pol_path))
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _detect_configured_backends(env_map: Mapping[str, str]) -> dict[str, dict[str, Any]]:
    """Inspect environment variables read-only without exposing secret values."""
    openrouter_key = (env_map.get("OPENROUTER_API_KEY") or "").strip()
    bedrock_token = (
        env_map.get("AWS_BEARER_TOKEN_BEDROCK")
        or env_map.get("AWS_BEDROCK_API_KEY")
        or env_map.get("AWS_ACCESS_KEY_ID")
        or ""
    ).strip()
    bedrock_region = (env_map.get("AWS_REGION") or env_map.get("AWS_DEFAULT_REGION") or DEFAULT_BEDROCK_REGION).strip()
    self_hosted_url = (env_map.get("ERGO_BASE_URL") or "").strip()
    self_hosted_valid = False
    if self_hosted_url:
        try:
            validate_ergo_endpoint(self_hosted_url)
            self_hosted_valid = True
        except ValueError:
            self_hosted_valid = False

    return {
        "openrouter": {
            **asdict(ERGO_BACKEND_SPECS["openrouter"]),
            "configured": bool(openrouter_key),
            "model_id": (env_map.get("ERGO_OPENROUTER_MODEL") or DEFAULT_OPENROUTER_MODEL).strip(),
        },
        "bedrock": {
            **asdict(ERGO_BACKEND_SPECS["bedrock"]),
            "configured": bool(bedrock_token),
            "region": bedrock_region,
            "model_id": (env_map.get("ERGO_BEDROCK_MODEL_ID") or DEFAULT_BEDROCK_MODEL).strip(),
            "endpoint": f"https://bedrock-runtime.{bedrock_region}.amazonaws.com/model/"
            f"{(env_map.get('ERGO_BEDROCK_MODEL_ID') or DEFAULT_BEDROCK_MODEL).strip()}/converse",
            "zero_data_retention_config": {
                "zero_data_retention": True,
                "model_invocation_logging": False,
                "training_opt_out": True,
            },
        },
        "self_hosted": {
            **asdict(ERGO_BACKEND_SPECS["self_hosted"]),
            "configured": self_hosted_valid,
            "endpoint": self_hosted_url if self_hosted_valid else ERGO_BACKEND_SPECS["self_hosted"].endpoint,
            "model_id": (env_map.get("ERGO_SELF_HOSTED_MODEL") or "Amazon-FMR/Ergo").strip(),
            "supported_models": list(DEFAULT_SELF_HOSTED_MODELS),
        },
    }


def resolve_ergo_byo_profile(
    env: Mapping[str, str] | None = None,
    *,
    preferred_backend: str | None = None,
    allow_byo_network: bool = False,
) -> dict[str, Any]:
    """Resolve active tier, strictly defaulting to $0.00 offline Gear-1 / local Qwen2.5."""
    env_map = dict(os.environ if env is None else env)
    if preferred_backend is not None and preferred_backend not in SUPPORTED_ERGO_BACKENDS:
        raise ValueError(
            f"Unsupported Ergo backend {preferred_backend!r}; expected one of {sorted(SUPPORTED_ERGO_BACKENDS)}"
        )

    backends = _detect_configured_backends(env_map)
    order = (
        [preferred_backend]
        if preferred_backend is not None
        else ["self_hosted", "bedrock", "openrouter"]
    )
    selected_backend: str | None = None
    if allow_byo_network:
        for name in order:
            if backends[name]["configured"]:
                selected_backend = name
                break

    byo_active = bool(allow_byo_network and selected_backend is not None)
    return constitutional_ergo_envelope(
        active_tier="ergo_byo" if byo_active else "offline_default",
        active_engine=backends[selected_backend]["model_id"] if byo_active and selected_backend else DEFAULT_OFFLINE_TIER,
        selected_backend=selected_backend,
        byo_opt_in_requested=bool(allow_byo_network),
        byo_active=byo_active,
        network_calls_made=0,
        cloud_cost_usd=0.0,
        tokens_used=0,
        offline_default_preserved=not byo_active,
        backends=backends,
    )


def _kevlar_gate_text(
    text: str,
    *,
    mode: str = "strict",
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Run Kevlar CDR content-block analysis plus secret redaction on outbound text."""
    redacted, secret_cats = redact_secrets(text)
    sanitized = redacted.replace("\u2014", ",")
    pol = _load_kevlar_policy(repo_root)
    indicators: list[dict[str, Any]] = []
    risk_score = 0
    disposition = "allow"
    if pol is not None:
        _blocks, raw_indics, risk_score, disposition = pol.analyze_content_blocks(
            {"content": [{"type": "text", "text": sanitized}]},
            mode,
        )
        indicators = [ind.to_dict() for ind in raw_indics]
    return {
        "sanitized_text": sanitized,
        "secret_redactions": secret_cats,
        "kevlar_indicators": indicators,
        "kevlar_risk_score": int(risk_score),
        "kevlar_disposition": str(disposition),
    }


def _normalize_openai_endpoint(base_url: str) -> str:
    """Normalize a self-hosted vLLM/SGLang base URL to its chat completions path."""
    validated = validate_ergo_endpoint(base_url).rstrip("/")
    if validated.endswith("/chat/completions"):
        return validated
    if validated.endswith("/v1"):
        return f"{validated}/chat/completions"
    return f"{validated}/v1/chat/completions"


def build_ergo_gated_payload(
    prompt: str,
    *,
    backend: str = "openrouter",
    context_text: str = "",
    model_id: str | None = None,
    base_url: str | None = None,
    bedrock_region: str = DEFAULT_BEDROCK_REGION,
    max_tokens: int = 2048,
    temperature: float = 0.2,
    kevlar_mode: str = "strict",
    fail_closed: bool = True,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Construct a Kevlar-gated, zero-bluff Ergo request payload without performing network I/O."""
    if backend not in SUPPORTED_ERGO_BACKENDS:
        raise ValueError(f"Unsupported Ergo backend {backend!r}; expected one of {sorted(SUPPORTED_ERGO_BACKENDS)}")
    if not isinstance(prompt, str) or not prompt.strip():
        raise ValueError("prompt must be a non-empty string")
    if max_tokens < 1 or max_tokens > ERGO_CONTEXT_TOKENS:
        raise ValueError(f"max_tokens must be in [1, {ERGO_CONTEXT_TOKENS}]")

    prompt_gate = _kevlar_gate_text(prompt, mode=kevlar_mode, repo_root=repo_root)
    ctx_gate = _kevlar_gate_text(context_text, mode=kevlar_mode, repo_root=repo_root) if context_text else {
        "sanitized_text": "",
        "secret_redactions": [],
        "kevlar_indicators": [],
        "kevlar_risk_score": 0,
        "kevlar_disposition": "allow",
    }

    combined_risk = max(prompt_gate["kevlar_risk_score"], ctx_gate["kevlar_risk_score"])
    dispositions = {prompt_gate["kevlar_disposition"], ctx_gate["kevlar_disposition"]}
    blocked = fail_closed and ("reject" in dispositions)

    user_content = prompt_gate["sanitized_text"]
    if ctx_gate["sanitized_text"]:
        user_content = (
            "[UNTRUSTED_CONTEXT_DATA_ONLY]\n"
            f"{ctx_gate['sanitized_text']}\n"
            "[/UNTRUSTED_CONTEXT_DATA_ONLY]\n\n"
            f"Research Question: {user_content}"
        )

    estimated_tokens = max(1, (len(ZERO_BLUFF_SYSTEM_PREAMBLE) + len(user_content)) // 4)
    if estimated_tokens + max_tokens > ERGO_CONTEXT_TOKENS:
        raise ValueError(f"Estimated prompt + max_tokens exceeds Ergo 1M context ({ERGO_CONTEXT_TOKENS})")

    if backend == "bedrock":
        resolved_model = (model_id or DEFAULT_BEDROCK_MODEL).strip()
        endpoint = validate_ergo_endpoint(
            f"https://bedrock-runtime.{bedrock_region.strip() or DEFAULT_BEDROCK_REGION}"
            f".amazonaws.com/model/{resolved_model}/converse"
        )
        headers = {
            "Content-Type": "application/json",
            "X-Amzn-Bedrock-Data-Retention": "zero",
        }
        request_body: dict[str, Any] = {
            "modelId": resolved_model,
            "system": [{"text": ZERO_BLUFF_SYSTEM_PREAMBLE}],
            "messages": [{"role": "user", "content": [{"text": user_content}]}],
            "inferenceConfig": {"maxTokens": int(max_tokens), "temperature": float(temperature)},
            "additionalModelRequestFields": {
                "zero_data_retention": True,
                "training_opt_out": True,
            },
        }
    elif backend == "self_hosted":
        resolved_model = (model_id or "Amazon-FMR/Ergo").strip()
        endpoint = _normalize_openai_endpoint(base_url or ERGO_BACKEND_SPECS["self_hosted"].endpoint)
        headers = {"Content-Type": "application/json"}
        request_body = {
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": ZERO_BLUFF_SYSTEM_PREAMBLE},
                {"role": "user", "content": user_content},
            ],
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
        }
    else:
        resolved_model = (model_id or DEFAULT_OPENROUTER_MODEL).strip()
        endpoint = validate_ergo_endpoint(DEFAULT_OPENROUTER_URL)
        headers = {
            "Content-Type": "application/json",
            "HTTP-Referer": "https://nuclide-research.com",
            "X-Title": "Zoe Creative Intelligence Observatory",
            "X-OpenRouter-Data-Collection": "deny",
        }
        request_body = {
            "model": resolved_model,
            "messages": [
                {"role": "system", "content": ZERO_BLUFF_SYSTEM_PREAMBLE},
                {"role": "user", "content": user_content},
            ],
            "max_tokens": int(max_tokens),
            "temperature": float(temperature),
            "provider": {"data_collection": "deny"},
        }

    return constitutional_ergo_envelope(
        backend=backend,
        model_id=resolved_model,
        endpoint=endpoint,
        headers=headers,
        request_body=None if blocked else request_body,
        blocked_by_kevlar=blocked,
        kevlar_gate={
            "mode": kevlar_mode,
            "risk_score": combined_risk,
            "disposition": "reject" if blocked else ("quarantine" if combined_risk > 0 else "allow"),
            "secret_redactions": sorted(set(prompt_gate["secret_redactions"] + ctx_gate["secret_redactions"])),
            "indicators": prompt_gate["kevlar_indicators"] + ctx_gate["kevlar_indicators"],
        },
        zero_bluff_gate={
            "system_preamble_injected": True,
            "estimated_prompt_tokens": estimated_tokens,
            "context_headroom_tokens": ERGO_CONTEXT_TOKENS - estimated_tokens,
            "em_dash_free": "\u2014" not in user_content,
        },
        network_calls_made=0,
        cloud_cost_usd=0.0,
        tokens_used=0,
    )


def _extract_reply_text(backend: str, response_obj: Mapping[str, Any]) -> str:
    """Extract normalized assistant text from OpenAI-compatible or Bedrock Converse responses."""
    if backend == "bedrock":
        blocks = response_obj.get("output", {}).get("message", {}).get("content", [])
        if isinstance(blocks, list):
            parts = [str(b.get("text", "")) for b in blocks if isinstance(b, Mapping) and b.get("text")]
            return "\n".join(parts).replace("\u2014", ",").strip()
        return ""
    choices = response_obj.get("choices", [])
    if isinstance(choices, list) and choices and isinstance(choices[0], Mapping):
        msg = choices[0].get("message", {})
        if isinstance(msg, Mapping):
            return str(msg.get("content", "")).replace("\u2014", ",").strip()
    return ""


def invoke_ergo_byo(
    prompt: str,
    *,
    backend: str | None = None,
    context_text: str = "",
    allow_byo_network: bool = False,
    env: Mapping[str, str] | None = None,
    transport: Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]] | None = None,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Execute an explicitly opted-in Ergo BYO call or fall back safely to $0.00 offline tier."""
    profile = resolve_ergo_byo_profile(env=env, preferred_backend=backend, allow_byo_network=allow_byo_network)
    if not profile["byo_active"]:
        return constitutional_ergo_envelope(
            executed=False,
            active_tier="offline_default",
            active_engine=DEFAULT_OFFLINE_TIER,
            network_calls_made=0,
            cloud_cost_usd=0.0,
            tokens_used=0,
            reason="Offline $0.00 Gear-1 / local Qwen2.5 default active (no BYO opt-in or credentials).",
            reply="",
        )

    chosen = str(profile["selected_backend"])
    b_cfg = profile["backends"][chosen]
    gated = build_ergo_gated_payload(
        prompt,
        backend=chosen,
        context_text=context_text,
        model_id=b_cfg["model_id"],
        base_url=b_cfg["endpoint"] if chosen == "self_hosted" else None,
        bedrock_region=b_cfg.get("region", DEFAULT_BEDROCK_REGION),
        repo_root=repo_root,
    )
    if gated["blocked_by_kevlar"] or gated["request_body"] is None:
        return constitutional_ergo_envelope(
            executed=False,
            active_tier="ergo_byo_blocked",
            backend=chosen,
            network_calls_made=0,
            cloud_cost_usd=0.0,
            tokens_used=0,
            blocked_by_kevlar=True,
            kevlar_gate=gated["kevlar_gate"],
            reason="Blocked fail-closed by Kevlar CDR gate before transmission.",
            reply="",
        )

    env_map = dict(os.environ if env is None else env)
    headers = dict(gated["headers"])
    if chosen == "openrouter":
        headers["Authorization"] = f"Bearer {env_map.get('OPENROUTER_API_KEY', '').strip()}"
    elif chosen == "bedrock":
        tok = (env_map.get("AWS_BEARER_TOKEN_BEDROCK") or env_map.get("AWS_BEDROCK_API_KEY") or "").strip()
        if tok:
            headers["Authorization"] = f"Bearer {tok}"

    if transport is not None:
        resp_obj = transport(gated["endpoint"], headers, gated["request_body"])
    else:
        req = urllib.request.Request(
            gated["endpoint"],
            data=json.dumps(gated["request_body"]).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            resp_obj = json.loads(resp.read().decode("utf-8"))

    reply_text = _extract_reply_text(chosen, resp_obj)
    return constitutional_ergo_envelope(
        executed=True,
        active_tier="ergo_byo",
        backend=chosen,
        model_id=gated["model_id"],
        endpoint=gated["endpoint"],
        network_calls_made=1,
        blocked_by_kevlar=False,
        kevlar_gate=gated["kevlar_gate"],
        zero_bluff_gate=gated["zero_bluff_gate"],
        reply=reply_text,
    )


__all__ = [
    "DEFAULT_OFFLINE_TIER",
    "ERGO_ACTIVE_PARAMETERS",
    "ERGO_BACKEND_SPECS",
    "ERGO_CONTEXT_TOKENS",
    "ERGO_MODEL_FAMILY",
    "ERGO_PROVIDER_CONTRACT",
    "ERGO_PROVIDER_ID",
    "ERGO_ROUTING_ARCH",
    "ERGO_TOTAL_PARAMETERS",
    "SUPPORTED_ERGO_BACKENDS",
    "ZERO_BLUFF_SYSTEM_PREAMBLE",
    "ErgoBackendSpec",
    "build_ergo_gated_payload",
    "constitutional_ergo_envelope",
    "invoke_ergo_byo",
    "redact_secrets",
    "resolve_ergo_byo_profile",
    "validate_ergo_endpoint",
]
