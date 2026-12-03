"""CNSA 2.0 canonical JSON serialization, SHA-384 receipts, and artifact manifests."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

try:
    from .constants import CONSTITUTIONAL_FLAGS as _BASE_CONSTITUTIONAL_FLAGS
    from .constants import CONTRACT_ID
except ImportError:  # pragma: no cover - standalone fallback before M1 constants.py lands
    CONTRACT_ID = "zoe-cephalopod-embodiment/v1"
    _BASE_CONSTITUTIONAL_FLAGS = {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "experimental_only": True,
        "external_actions": 0,
        "cloud_tokens_used": 0,
        "ai_branding_on_zoe": False,
        "brand_identity": "Creative Intelligence",
    }


CNSA2_SUITE_LABEL: str = "NSA-CNSA-2.0-Hash-Audit (SHA-384 / SHA3-384 + SHA-256)"


def _normalize_for_json(obj: Any) -> Any:
    """Recursively convert numpy types, Path, and mappings into JSON-native primitives."""
    if obj is None or isinstance(obj, (bool, str, int)):
        if isinstance(obj, str) and "\u2014" in obj:
            raise ValueError("Disallowed U+2014 em dash detected in canonical payload")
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
        return {str(k): _normalize_for_json(v) for k, v in obj.items()}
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
        "suite": CNSA2_SUITE_LABEL,
        "canonical_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "sha384": hashlib.sha384(raw).hexdigest(),
        "sha3_384": hashlib.sha3_384(raw).hexdigest(),
        "tamper_evidence_only": True,
        "authentication_proof": False,
    }


def build_sha384_receipt(
    payload: dict[str, Any],
    *,
    previous_receipt_sha384: str = "",
    subject: str = "zoe-cephalopod-embodiment",
) -> dict[str, Any]:
    """Build a verifiable CNSA 2.0 SHA-384 tamper-evidence receipt for an execution step."""
    digests = compute_cnsa2_digests(payload)
    receipt_body = {
        "contract_id": CONTRACT_ID,
        "subject": str(subject),
        "payload_sha256": digests["sha256"],
        "payload_sha384": digests["sha384"],
        "payload_sha3_384": digests["sha3_384"],
        "previous_receipt_sha384": str(previous_receipt_sha384),
        "tamper_evidence_only": True,
        "authentication_proof": False,
        "constitutional_flags": dict(_BASE_CONSTITUTIONAL_FLAGS),
    }
    receipt_digests = compute_cnsa2_digests(receipt_body)
    return {
        **receipt_body,
        "receipt_sha384": receipt_digests["sha384"],
        "receipt_sha3_384": receipt_digests["sha3_384"],
    }


def verify_sha384_receipt(payload: dict[str, Any], receipt: dict[str, Any]) -> bool:
    """Verify that payload matches its CNSA 2.0 SHA-384 receipt cleanly."""
    try:
        digests = compute_cnsa2_digests(payload)
    except (TypeError, ValueError):
        return False
    if receipt.get("payload_sha384") != digests["sha384"]:
        return False
    if receipt.get("payload_sha256") != digests["sha256"]:
        return False
    if receipt.get("payload_sha3_384") != digests["sha3_384"]:
        return False
    receipt_body = {
        k: v
        for k, v in receipt.items()
        if k not in {"receipt_sha384", "receipt_sha3_384"}
    }
    try:
        expected = compute_cnsa2_digests(receipt_body)
    except (TypeError, ValueError):
        return False
    return (
        receipt.get("receipt_sha384") == expected["sha384"]
        and receipt.get("receipt_sha3_384") == expected["sha3_384"]
    )


def seal_report(report: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of report stamped with a deterministic CNSA 2.0 'provenance' block."""
    normalized = _normalize_for_json(
        {k: v for k, v in report.items() if str(k) != "provenance"}
    )
    provenance = compute_cnsa2_digests(normalized)
    sealed = dict(normalized)
    sealed["provenance"] = provenance
    return sealed


def write_sha256sums_manifest(
    root_dir: str | Path,
    file_paths: list[str | Path],
    manifest_name: str = "SHA256SUMS.cephalopod",
) -> dict[str, Any]:
    """Compute SHA-256 checksums for artifact/evidence files and write manifest."""
    root = Path(root_dir).resolve()
    entries: list[dict[str, Any]] = []
    lines: list[str] = []
    seen: set[str] = set()
    for p in sorted((Path(fp).resolve() for fp in file_paths), key=lambda x: x.as_posix()):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix() if p.is_relative_to(root) else p.name
        if rel in seen or rel == manifest_name:
            continue
        seen.add(rel)
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        entries.append({"path": rel, "sha256": digest, "bytes": p.stat().st_size})
        lines.append(f"{digest}  {rel}")

    manifest_path = root / manifest_name
    manifest_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return {
        "manifest_path": str(manifest_path),
        "file_count": len(entries),
        "entries": entries,
    }


def verify_sha256sums_manifest(
    root_dir: str | Path,
    manifest_name: str = "SHA256SUMS.cephalopod",
) -> dict[str, Any]:
    """Verify every entry listed in SHA256SUMS.cephalopod."""
    root = Path(root_dir).resolve()
    manifest_path = root / manifest_name
    if not manifest_path.is_file():
        return {"ok": False, "checked": 0, "failed": [manifest_name]}

    checked = 0
    failed: list[str] = []
    for raw_line in manifest_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(None, 1)
        if len(parts) != 2:
            failed.append(line)
            continue
        expected_hex, rel_path = parts[0], parts[1].lstrip("*")
        target = (root / rel_path).resolve()
        if not target.is_file() or not target.is_relative_to(root):
            failed.append(rel_path)
            continue
        actual_hex = hashlib.sha256(target.read_bytes()).hexdigest()
        checked += 1
        if actual_hex != expected_hex:
            failed.append(rel_path)

    return {"ok": checked > 0 and len(failed) == 0, "checked": checked, "failed": failed}


__all__ = [
    "CNSA2_SUITE_LABEL",
    "build_sha384_receipt",
    "canonical_json_bytes",
    "compute_cnsa2_digests",
    "seal_report",
    "verify_sha256sums_manifest",
    "verify_sha384_receipt",
    "write_sha256sums_manifest",
]
