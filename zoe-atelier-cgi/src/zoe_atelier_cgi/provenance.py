"""CNSA 2.0 provenance hashing, canonical JSON serialization, and constitutional hygiene checks."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, is_dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any

import numpy as np

from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID

_EM_DASH = "\u2014"
_UPPER_AI_TOKEN_RE = re.compile(r"\bAI\b")
_ARTIFICIAL_INTELLIGENCE_RE = re.compile(r"\bartificial\s+intelligence\b", re.IGNORECASE)
_ZOE_AI_PHRASE_RE = re.compile(
    r"\b(?:zoe\s+ai|ai\s+zoe|zoe's\s+ai|ai\s+companion|ai\s+studio|ai\s+agent|ai\s+assistant|ai\s+model)\b",
    re.IGNORECASE,
)


def _normalize_for_json(value: Any) -> Any:
    if isinstance(value, MappingProxyType):
        return {str(k): _normalize_for_json(v) for k, v in value.items()}
    if isinstance(value, dict):
        return {str(k): _normalize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_normalize_for_json(item) for item in value]
    if isinstance(value, set):
        return [_normalize_for_json(item) for item in sorted(value, key=str)]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if is_dataclass(value) and not isinstance(value, type):
        return _normalize_for_json(asdict(value))
    return value


def canonical_json_bytes(payload: Any) -> bytes:
    """Serialize payload into deterministic canonical UTF-8 JSON bytes."""
    normalized = _normalize_for_json(payload)
    encoded = json.dumps(
        normalized,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    return encoded.encode("utf-8")


def compute_cnsa2_digests(data: Any) -> dict[str, Any]:
    """Compute CNSA 2.0 SHA-256, SHA-384, and SHA3-384 digests for bytes or JSON payload."""
    raw = data if isinstance(data, (bytes, bytearray)) else canonical_json_bytes(data)
    raw_bytes = bytes(raw)
    return {
        "suite": "NSA-CNSA-2.0-Hash-Audit (SHA-384 / SHA3-384 + SHA-256)",
        "canonical_bytes": len(raw_bytes),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "sha384": hashlib.sha384(raw_bytes).hexdigest(),
        "sha3_384": hashlib.sha3_384(raw_bytes).hexdigest(),
    }


def _scan_text_violations(text: str, path: str, violations: list[str]) -> None:
    if _EM_DASH in text:
        violations.append(f"{path}: contains forbidden U+2014 em dash")
    if _UPPER_AI_TOKEN_RE.search(text):
        violations.append(f"{path}: contains forbidden standalone 'AI' branding token")
    if _ARTIFICIAL_INTELLIGENCE_RE.search(text):
        violations.append(f"{path}: contains forbidden 'artificial intelligence' phrase")
    if _ZOE_AI_PHRASE_RE.search(text):
        violations.append(f"{path}: contains forbidden Zoe AI branding phrase")


def check_no_em_dash_or_ai_branding(payload: Any, _path: str = "root") -> list[str]:
    """Recursively verify zero U+2014 em dashes and zero 'AI' branding on Zoe."""
    violations: list[str] = []
    if isinstance(payload, str):
        _scan_text_violations(payload, _path, violations)
    elif isinstance(payload, (dict, MappingProxyType)):
        for key, val in payload.items():
            key_str = str(key)
            _scan_text_violations(key_str, f"{_path}.<key:{key_str}>", violations)
            violations.extend(check_no_em_dash_or_ai_branding(val, f"{_path}.{key_str}"))
    elif isinstance(payload, (list, tuple, set)):
        for idx, item in enumerate(payload):
            violations.extend(check_no_em_dash_or_ai_branding(item, f"{_path}[{idx}]"))
    elif is_dataclass(payload) and not isinstance(payload, type):
        violations.extend(check_no_em_dash_or_ai_branding(asdict(payload), _path))
    return violations


def validate_constitutional_flags(flags: dict[str, Any] | MappingProxyType[str, Any]) -> None:
    """Verify constitutional flags match the frozen studio invariants exactly."""
    expected = dict(CONSTITUTIONAL_FLAGS)
    actual = dict(flags)
    for key, val in expected.items():
        if key not in actual:
            raise ValueError(f"Missing constitutional flag: {key}")
        if actual[key] != val:
            raise ValueError(f"Constitutional flag mismatch for {key}: expected {val!r}, got {actual[key]!r}")


def seal_report(report: dict[str, Any]) -> dict[str, Any]:
    """Validate constitutional invariants and hygiene, then seal report with CNSA 2.0 digests."""
    if not isinstance(report, dict):
        raise TypeError("report must be a dictionary")

    payload = _normalize_for_json(report)
    payload.pop("provenance", None)
    payload.setdefault("contract_id", CONTRACT_ID)
    payload.setdefault("constitutional_flags", dict(CONSTITUTIONAL_FLAGS))

    validate_constitutional_flags(payload["constitutional_flags"])

    violations = check_no_em_dash_or_ai_branding(payload)
    if violations:
        raise ValueError("Report failed em-dash/branding hygiene: " + "; ".join(violations))

    digests = compute_cnsa2_digests(payload)
    digests["contract_id"] = str(payload["contract_id"])
    payload["provenance"] = digests
    return payload


def verify_report_seal(report: dict[str, Any]) -> bool:
    """Verify an already-sealed report's CNSA 2.0 digests, flags, and hygiene."""
    if not isinstance(report, dict) or "provenance" not in report:
        return False
    prov = report["provenance"]
    if not isinstance(prov, dict):
        return False
    flags = report.get("constitutional_flags")
    if not isinstance(flags, dict):
        return False
    try:
        validate_constitutional_flags(flags)
    except ValueError:
        return False
    if check_no_em_dash_or_ai_branding(report):
        return False

    body = {k: v for k, v in report.items() if k != "provenance"}
    expected = compute_cnsa2_digests(body)
    return (
        prov.get("sha256") == expected["sha256"]
        and prov.get("sha384") == expected["sha384"]
        and prov.get("sha3_384") == expected["sha3_384"]
        and prov.get("canonical_bytes") == expected["canonical_bytes"]
    )
