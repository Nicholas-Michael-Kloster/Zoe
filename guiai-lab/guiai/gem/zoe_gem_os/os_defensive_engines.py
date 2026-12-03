"""Clean-Room Defensive OS Engines Distilled From Retired Tier 3 & Tier 4 Projects.

Provides strictly local, offline, loopback-only defensive security capabilities for
Zoe-GEM OS (zero offensive exploitation, zero remote scanning, zero platform scraping):

  1. LocalhostHardeningEngine (GUARD.ACC):
     - Enforces strict loopback-only host boundaries (`127.0.0.1` / `::1` / `localhost`).
     - Local AI model digest verification & loopback-binding guard (defensive counter
       to unauthenticated local model poisoning / worm vectors).
     - Declarative localhost config posture auditor for local AI/vector-DB services
       (Chroma, Milvus, Qdrant, Weaviate, SurrealDB, Ollama, Spring Actuator, gateways).
     - Offline redacted secret-hygiene regex scanner (never prints raw secret values).

  2. DefensiveCanaryEngine (CANARY.ACC):
     - Deterministic HMAC-keyed local canary token generation & leak verification.
     - Passive loopback deception/probe classifier.
     - Static defensive process-injection indicator scorer (benign/suspicious/high_alert).

  3. ConfigDriftAnalyzer:
     - Vendor-agnostic structural config diff detector flagging security-weakening drift
       (auth disabled, TLS downgraded, wildcard bind widened, debug enabled).
"""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
from typing import Any

from .os_unification import CONSTITUTIONAL_FLAGS

CONTRACT = "zoe-gem-os-defensive-engines/v1"

_LOOPBACK_NAMES = frozenset({"localhost", "localhost.localdomain"})

# Redacted offline secret-hygiene detectors (pattern_name, compiled_regex)
_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{36,}\b")),
    ("github_fine_grained_pat", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("gitlab_pat", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("openai_style_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b")),
    ("stripe_live_key", re.compile(r"\bsk_live_[0-9a-zA-Z]{24,}\b")),
    ("npm_token", re.compile(r"\bnpm_[A-Za-z0-9]{36}\b")),
    ("private_key_pem", re.compile(r"-----BEGIN (?:RSA|EC|OPENSSH|DSA|PGP) PRIVATE KEY-----")),
    ("jwt_bearer", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
)


def is_strict_loopback(host: str) -> bool:
    """Return True iff `host` resolves syntactically to a strict loopback address."""
    cleaned = host.strip().lower()
    if not cleaned:
        return False
    if cleaned.startswith("[") and cleaned.endswith("]"):
        cleaned = cleaned[1:-1]
    if cleaned in _LOOPBACK_NAMES:
        return True
    try:
        return ipaddress.ip_address(cleaned).is_loopback
    except ValueError:
        return False


def enforce_loopback_host(host: str) -> str:
    """Validate that a target host is strictly loopback; reject all remote addresses."""
    if not is_strict_loopback(host):
        raise ValueError(
            f"GUARD.ACC loopback-only policy blocks non-loopback target: {host!r}"
        )
    return host.strip().lower()


_ALG_HEX_LEN: dict[str, int] = {
    "sha256": 64,
    "sha384": 96,
    "sha512": 128,
}
_HEX_LOWER = frozenset("0123456789abcdef")


def _valid_hex_digest(val: str, expected_len: int) -> bool:
    return len(val) == expected_len and all(ch in _HEX_LOWER for ch in val)


def _verify_digest_pair(obs: str, exp: str, expected_len: int) -> bool:
    return (
        _valid_hex_digest(obs, expected_len)
        and _valid_hex_digest(exp, expected_len)
        and hmac.compare_digest(obs, exp)
    )


def verify_local_model_integrity(
    model_name: str,
    observed_sha256: str = "",
    expected_sha256: str = "",
    bind_host: str = "127.0.0.1",
    *,
    observed_sha384: str | None = None,
    expected_sha384: str | None = None,
    hash_alg: str = "sha256",
) -> dict[str, Any]:
    """Verify local AI model digest (SHA-256/SHA-384/SHA-512) and loopback-only binding."""
    alg = str(hash_alg or "sha256").strip().lower()
    if alg not in _ALG_HEX_LEN:
        raise ValueError(f"unsupported hash_alg {hash_alg!r}; expected one of: sha256, sha384, sha512")

    req_len = _ALG_HEX_LEN[alg]
    has_extra384 = observed_sha384 is not None or expected_sha384 is not None
    if alg == "sha384" and has_extra384:
        obs_primary = (observed_sha384 or "").strip().lower()
        exp_primary = (expected_sha384 or "").strip().lower()
    else:
        obs_primary = observed_sha256.strip().lower()
        exp_primary = expected_sha256.strip().lower()

    primary_valid = _verify_digest_pair(obs_primary, exp_primary, req_len)
    sha384_checked = has_extra384 or alg == "sha384"
    sha384_valid = (
        _verify_digest_pair((observed_sha384 or "").strip().lower(), (expected_sha384 or "").strip().lower(), 96)
        if (alg == "sha256" and has_extra384)
        else (primary_valid if alg == "sha384" else True)
    )

    digest_valid = primary_valid and sha384_valid
    loopback_ok = is_strict_loopback(bind_host)
    issues: list[str] = []
    if not primary_valid:
        issues.append("model_digest_mismatch")
    if not sha384_valid and (alg != "sha384" or primary_valid):
        issues.append("model_sha384_mismatch")
    if not loopback_ok:
        issues.append("non_loopback_model_bind")
    return {
        "contract": "zoe-guard-model-integrity/v1",
        "model_name": model_name,
        "hash_alg": alg,
        "bind_host": bind_host,
        "loopback_bound": loopback_ok,
        "digest_verified": digest_valid,
        "sha384_verified": sha384_valid if sha384_checked else None,
        "ok": digest_valid and loopback_ok,
        "issues": issues,
        "evidence_status": "VERIFIED",
        **CONSTITUTIONAL_FLAGS,
    }


def audit_localhost_service_posture(services: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit declarative local service configurations (zero network sockets opened).

    Evaluates bind scope, authentication, actuator/debug exposure, proxy-header trust,
    and rate-limiting across local AI/vector-DB/web configs, returning a 0-100 posture score.
    """
    findings: list[dict[str, Any]] = []
    penalties = 0
    for svc in services:
        name = str(svc.get("name") or "unnamed-service")
        bind = str(svc.get("bind_host") or "127.0.0.1")
        auth_enabled = bool(svc.get("auth_enabled", True))
        rate_limit = bool(svc.get("rate_limit_enabled", True))
        trusts_proxy_headers = bool(svc.get("trusts_unverified_proxy_headers", False))
        exposed_endpoints = [str(ep) for ep in svc.get("exposed_endpoints", [])]

        if not is_strict_loopback(bind):
            penalties += 25 if not auth_enabled else 15
            findings.append({
                "service": name,
                "severity": "HIGH" if not auth_enabled else "MEDIUM",
                "code": "NON_LOOPBACK_BIND",
                "remediation": f"Bind {name} strictly to 127.0.0.1 instead of {bind}.",
            })
        if not auth_enabled:
            penalties += 20
            findings.append({
                "service": name,
                "severity": "HIGH",
                "code": "AUTH_DISABLED",
                "remediation": f"Enable token/mTLS authentication on local service {name}.",
            })
        if trusts_proxy_headers:
            penalties += 15
            findings.append({
                "service": name,
                "severity": "HIGH",
                "code": "UNVERIFIED_PROXY_HEADER_TRUST",
                "remediation": f"Reject untrusted X-Forwarded-User/X-Auth headers in {name}.",
            })
        if not rate_limit:
            penalties += 10
            findings.append({
                "service": name,
                "severity": "MEDIUM",
                "code": "MISSING_RATE_LIMIT",
                "remediation": f"Configure bounded rate-limit/lockout policy on {name}.",
            })
        for ep in exposed_endpoints:
            ep_l = ep.lower()
            if any(tok in ep_l for tok in ("/actuator/env", "/debug", "/metrics/raw", "/admin/dump")):
                penalties += 20
                findings.append({
                    "service": name,
                    "severity": "HIGH",
                    "code": "SENSITIVE_ENDPOINT_EXPOSED",
                    "endpoint": ep,
                    "remediation": f"Disable or restrict sensitive endpoint {ep} on {name}.",
                })

    score = max(0, 100 - penalties)
    return {
        "contract": "zoe-guard-posture/v1",
        "services_audited": len(services),
        "finding_count": len(findings),
        "posture_score": score,
        "ok": len(findings) == 0,
        "findings": findings,
        "evidence_status": "VERIFIED",
        **CONSTITUTIONAL_FLAGS,
    }


def scan_bundle_secret_hygiene(text: str, *, label: str = "input") -> dict[str, Any]:
    """Offline redacted secret-hygiene scanner; never emits raw matched secret text."""
    hits: list[dict[str, Any]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for pat_name, rx in _SECRET_PATTERNS:
            for match in rx.finditer(line):
                hits.append({
                    "pattern": pat_name,
                    "line": lineno,
                    "col": match.start() + 1,
                    "redacted_length": len(match.group(0)),
                })
    return {
        "contract": "zoe-guard-secret-hygiene/v1",
        "label": label,
        "hit_count": len(hits),
        "clean": len(hits) == 0,
        "hits": hits,
        "raw_secrets_emitted": False,
        "evidence_status": "VERIFIED",
        **CONSTITUTIONAL_FLAGS,
    }


class DefensiveCanaryEngine:
    """CANARY.ACC -- deterministic local canary tripwires & defensive detection scorer."""

    def __init__(self, secret_seed: str = "zoe-local-canary-seed") -> None:
        self._key = secret_seed.encode("utf-8")

    def mint_canary(self, scope: str) -> str:
        """Mint a deterministic non-sensitive decoy canary token for `scope`."""
        tag = hmac.new(self._key, scope.encode("utf-8"), hashlib.sha256).hexdigest()[:16].upper()
        return f"ZOE-CANARY-{tag}"

    def check_canary_leak(self, text: str, canaries: list[str]) -> dict[str, Any]:
        """Check whether any local canary token leaked into untrusted output."""
        triggered = sorted(c for c in canaries if c and c in text)
        return {
            "contract": "zoe-canary-tripwire/v1",
            "checked_count": len(canaries),
            "triggered_count": len(triggered),
            "leaked": len(triggered) > 0,
            "triggered": triggered,
            "evidence_status": "VERIFIED",
            **CONSTITUTIONAL_FLAGS,
        }

    def score_process_injection_indicators(self, indicators: list[str]) -> dict[str, Any]:
        """Defensive endpoint process-injection indicator scoring (VisorHollow model)."""
        weights = {
            "unbacked_rwx_section": 35,
            "pe_header_mismatch": 30,
            "suspended_create_write_resume": 40,
            "section_unmap_remap": 35,
            "remote_thread_start_unbacked": 30,
            "unsigned_child_from_system": 15,
        }
        matched = [ind for ind in indicators if ind in weights]
        risk_score = min(100, sum(weights[ind] for ind in matched))
        if risk_score >= 60:
            verdict = "high_confidence_alert"
        elif risk_score >= 25:
            verdict = "suspicious"
        else:
            verdict = "benign"
        return {
            "contract": "zoe-canary-hollow-score/v1",
            "risk_score": risk_score,
            "verdict": verdict,
            "matched_indicators": matched,
            "evidence_status": "VERIFIED",
            **CONSTITUTIONAL_FLAGS,
        }


def analyze_config_drift(
    baseline: dict[str, Any],
    current: dict[str, Any],
) -> dict[str, Any]:
    """Vendor-agnostic semantic configuration drift detector flagging security regressions."""
    regressions: list[dict[str, Any]] = []
    changed_keys: list[str] = []
    all_keys = sorted(set(baseline.keys()) | set(current.keys()))
    for key in all_keys:
        b_val = baseline.get(key)
        c_val = current.get(key)
        if b_val == c_val:
            continue
        changed_keys.append(key)
        k_low = key.lower()
        if ("auth" in k_low or "tls" in k_low or "verify" in k_low) and b_val is True and c_val is False:
            regressions.append({"key": key, "code": "SECURITY_CONTROL_DISABLED", "from": b_val, "to": c_val})
        elif "debug" in k_low and b_val is False and c_val is True:
            regressions.append({"key": key, "code": "DEBUG_MODE_ENABLED", "from": b_val, "to": c_val})
        elif ("bind" in k_low or "host" in k_low) and isinstance(b_val, str) and isinstance(c_val, str):
            if is_strict_loopback(b_val) and not is_strict_loopback(c_val):
                regressions.append({"key": key, "code": "LOOPBACK_WIDENED", "from": b_val, "to": c_val})
        elif "allowlist" in k_low and isinstance(b_val, list) and (not c_val or c_val == ["*"]):
            regressions.append({"key": key, "code": "ALLOWLIST_WEAKENED", "from": b_val, "to": c_val})

    return {
        "contract": "zoe-config-drift/v1",
        "changed_key_count": len(changed_keys),
        "changed_keys": changed_keys,
        "regression_count": len(regressions),
        "regressions": regressions,
        "safe_drift": len(regressions) == 0,
        "evidence_status": "VERIFIED",
        **CONSTITUTIONAL_FLAGS,
    }
