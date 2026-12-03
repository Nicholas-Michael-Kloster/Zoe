"""CNSA 2.0 canonical JSON serialization and deterministic cryptographic sealing."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from .constants import CONTRACT_ID


def _normalize_for_json(obj: Any) -> Any:
    """Recursively convert numpy types, Path, and mappings into JSON-native primitives."""
    if obj is None or isinstance(obj, (bool, str, int)):
        return obj
    if isinstance(obj, float):
        if not np.isfinite(obj):
            raise ValueError(f"Cannot canonicalize non-finite float: {obj!r}")
        return obj
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        val = float(obj)
        if not np.isfinite(val):
            raise ValueError(f"Cannot canonicalize non-finite numpy float: {val!r}")
        return val
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, np.ndarray):
        return [_normalize_for_json(x) for x in obj.tolist()]
    if isinstance(obj, Path):
        return str(obj)
    if isinstance(obj, (list, tuple)):
        return [_normalize_for_json(x) for x in obj]
    if isinstance(obj, dict) or hasattr(obj, "items"):
        return {
            str(k): _normalize_for_json(v)
            for k, v in obj.items()
        }
    return str(obj)


def canonical_json_bytes(payload: dict[str, Any]) -> bytes:
    """Serialize payload deterministically, stripping any pre-existing 'provenance' block."""
    if not isinstance(payload, dict) and not hasattr(payload, "items"):
        raise TypeError("payload must be a mapping")
    cleaned = {
        str(k): _normalize_for_json(v)
        for k, v in payload.items()
        if str(k) != "provenance"
    }
    text = json.dumps(
        cleaned,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    if "\u2014" in text:
        raise ValueError("Disallowed U+2014 em dash detected in canonical payload")
    return text.encode("utf-8")


def compute_cnsa2_digests(payload: dict[str, Any]) -> dict[str, Any]:
    """Compute deterministic CNSA 2.0 digests (SHA-256, SHA-384, SHA3-384)."""
    raw = canonical_json_bytes(payload)
    return {
        "contract_id": CONTRACT_ID,
        "suite": "NSA-CNSA-2.0-Hash-Audit (SHA-384 / SHA3-384 + SHA-256)",
        "canonical_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "sha384": hashlib.sha384(raw).hexdigest(),
        "sha3_384": hashlib.sha3_384(raw).hexdigest(),
    }


def seal_report(report: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of report stamped with a deterministic CNSA 2.0 'provenance' block."""
    normalized = _normalize_for_json(
        {k: v for k, v in report.items() if str(k) != "provenance"}
    )
    provenance = compute_cnsa2_digests(normalized)
    sealed = dict(normalized)
    sealed["provenance"] = provenance
    return sealed
