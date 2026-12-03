"""CNSA 2.0 canonical JSON, SHA-256/SHA-384/SHA3-384 digests, and SHA-384 Merkle tree."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from pathlib import Path
from typing import Any

from .constants import CONTRACT_ID, HASH_SUITE

_CHUNK_BYTES = 65_536
_ZOE_AI_BRANDING_RE = re.compile(
    r"(?:\bzoe[\s_-]*ai\b|\bai[\s_-]+for[\s_-]+zoe\b)",
    re.IGNORECASE,
)


def assert_clean_text_hygiene(text: str, *, context: str = "payload") -> None:
    """Reject U+2014 em dashes and Zoe-AI branding in serialized or input text."""
    if "\u2014" in text:
        raise ValueError(f"Disallowed U+2014 em dash detected in {context}")
    if _ZOE_AI_BRANDING_RE.search(text):
        raise ValueError(
            f"Disallowed Zoe-AI branding detected in {context}; "
            "brand Zoe strictly as Creative Intelligence"
        )


def normalize_for_json(obj: Any) -> Any:
    """Recursively normalize Python/Path/mapping values into JSON-native primitives."""
    if obj is None or isinstance(obj, (bool, str, int)):
        if isinstance(obj, str):
            assert_clean_text_hygiene(obj, context="string field")
        return obj
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Cannot canonicalize non-finite float: {obj!r}")
        return obj
    if isinstance(obj, Path):
        text = str(obj)
        assert_clean_text_hygiene(text, context="path")
        return text
    if isinstance(obj, (list, tuple)):
        return [normalize_for_json(item) for item in obj]
    if isinstance(obj, dict) or hasattr(obj, "items"):
        normalized: dict[str, Any] = {}
        for key, val in obj.items():
            key_str = str(key)
            assert_clean_text_hygiene(key_str, context="mapping key")
            normalized[key_str] = normalize_for_json(val)
        return normalized
    if hasattr(obj, "to_dict") and callable(obj.to_dict):
        return normalize_for_json(obj.to_dict())
    if hasattr(obj, "item") and callable(obj.item):
        return normalize_for_json(obj.item())
    if hasattr(obj, "tolist") and callable(obj.tolist):
        return normalize_for_json(obj.tolist())
    text = str(obj)
    assert_clean_text_hygiene(text, context="object")
    return text


def canonical_json_bytes(
    payload: dict[str, Any], *, strip_provenance: bool = True
) -> bytes:
    """Serialize payload to deterministic ASCII canonical JSON bytes."""
    if not isinstance(payload, dict) and not hasattr(payload, "items"):
        raise TypeError("payload must be a mapping")
    cleaned = {
        str(k): normalize_for_json(v)
        for k, v in payload.items()
        if not (strip_provenance and str(k) == "provenance")
    }
    text = json.dumps(
        cleaned,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )
    assert_clean_text_hygiene(text, context="canonical JSON")
    return text.encode("utf-8")


def compute_cnsa2_digests(
    payload: dict[str, Any], *, contract_id: str = CONTRACT_ID
) -> dict[str, Any]:
    """Compute CNSA 2.0 SHA-256, SHA-384, and SHA3-384 digests over canonical JSON."""
    raw = canonical_json_bytes(payload, strip_provenance=True)
    return {
        "contract_id": contract_id,
        "suite": HASH_SUITE,
        "canonical_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "sha384": hashlib.sha384(raw).hexdigest(),
        "sha3_384": hashlib.sha3_384(raw).hexdigest(),
    }


def hash_file_cnsa2(file_path: str | Path, *, relpath: str | None = None) -> dict[str, Any]:
    """Stream-hash a file with SHA-256, SHA-384, and SHA3-384."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Cannot hash non-existent file: {path}")

    h256 = hashlib.sha256()
    h384 = hashlib.sha384()
    h3_384 = hashlib.sha3_384()
    size_bytes = 0
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(_CHUNK_BYTES)
            if not chunk:
                break
            size_bytes += len(chunk)
            h256.update(chunk)
            h384.update(chunk)
            h3_384.update(chunk)

    return {
        "path": relpath if relpath is not None else path.name,
        "size_bytes": size_bytes,
        "sha256": h256.hexdigest(),
        "sha384": h384.hexdigest(),
        "sha3_384": h3_384.hexdigest(),
    }


def compute_merkle_root_sha384(files: list[dict[str, Any]]) -> str:
    """Compute binary SHA-384 Merkle root with domain-separated leaf and node hashes."""
    if not files:
        return hashlib.sha384(b"zoe-odyssey-empty/v1").hexdigest()

    sorted_files = sorted(files, key=lambda item: str(item["path"]))
    n = len(sorted_files)
    level: list[bytes] = []
    for item in sorted_files:
        relpath = str(item["path"])
        digest_hex = str(item["sha384"]).lower()
        leaf_payload = f"zoe-odyssey-leaf/v1\n{relpath}\n{digest_hex}".encode("utf-8")
        level.append(hashlib.sha384(leaf_payload).digest())

    node_prefix = b"zoe-odyssey-node/v1:"
    curr_len = n
    while curr_len > 1:
        pair_count = (curr_len + 1) // 2
        next_level: list[bytes] = []
        full_pairs = curr_len // 2
        for p_idx in range(full_pairs):
            base = p_idx * 2
            next_level.append(
                hashlib.sha384(node_prefix + level[base] + level[base + 1]).digest()
            )
        if curr_len & 1:
            last = level[curr_len - 1]
            next_level.append(hashlib.sha384(node_prefix + last + last).digest())
        level = next_level
        curr_len = pair_count

    return level[0].hex()


def seal_payload(
    payload: dict[str, Any], *, contract_id: str = CONTRACT_ID
) -> dict[str, Any]:
    """Return a normalized copy of payload stamped with CNSA 2.0 'provenance'."""
    normalized = normalize_for_json(
        {k: v for k, v in payload.items() if str(k) != "provenance"}
    )
    provenance = compute_cnsa2_digests(normalized, contract_id=contract_id)
    sealed = dict(normalized)
    sealed["provenance"] = provenance
    return sealed


def verify_payload_seal(
    payload: dict[str, Any], *, expected_contract_id: str | None = None
) -> tuple[bool, list[str]]:
    """Verify the CNSA 2.0 'provenance' block on a sealed mapping."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return False, ["payload must be a dict"]

    prov = payload.get("provenance")
    if not isinstance(prov, dict):
        return False, ["missing or invalid provenance block"]

    if expected_contract_id is not None and prov.get("contract_id") != expected_contract_id:
        errors.append(
            f"provenance contract_id mismatch: expected {expected_contract_id!r}, "
            f"got {prov.get('contract_id')!r}"
        )

    contract_id = str(prov.get("contract_id") or CONTRACT_ID)
    try:
        expected = compute_cnsa2_digests(payload, contract_id=contract_id)
    except Exception as exc:
        return False, [f"failed to canonicalize payload: {exc}"]

    if prov.get("canonical_bytes") != expected["canonical_bytes"]:
        errors.append(
            f"canonical_bytes mismatch: expected {expected['canonical_bytes']}, "
            f"got {prov.get('canonical_bytes')!r}"
        )

    for alg in ("sha256", "sha384", "sha3_384"):
        actual_hex = str(prov.get(alg, "")).lower()
        if not hmac.compare_digest(actual_hex, expected[alg]):
            errors.append(f"digest mismatch for {alg}")

    return len(errors) == 0, errors
