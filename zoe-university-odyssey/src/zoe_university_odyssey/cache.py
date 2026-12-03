"""Deterministic offline snapshot cache and fail-closed CNSA 2.0 manifest verifier."""

from __future__ import annotations

import hmac
import json
import os
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

from .constants import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    HASH_SUITE,
    MANIFEST_CONTRACT_ID,
    MANIFEST_FILENAME,
    SNAPSHOT_FILENAME,
    constitutional_flags_dict,
)
from .provenance import (
    assert_clean_text_hygiene,
    compute_merkle_root_sha384,
    hash_file_cnsa2,
    seal_payload,
    verify_payload_seal,
)
from .schemas import HarvestSnapshot, collect_snapshot_errors, validate_snapshot


class CacheVerificationError(ValueError):
    """Raised when offline cache loading or manifest verification fails."""


@dataclass(frozen=True)
class CacheVerificationResult:
    """Structured result from fail-closed offline cache verification."""

    ok: bool
    status: str
    data_dir: str
    snapshot_path: str
    manifest_path: str
    expected_merkle_root_sha384: str
    actual_merkle_root_sha384: str
    merkle_match: bool
    record_count: int
    errors: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "status": self.status,
            "data_dir": self.data_dir,
            "snapshot_path": self.snapshot_path,
            "manifest_path": self.manifest_path,
            "expected_merkle_root_sha384": self.expected_merkle_root_sha384,
            "actual_merkle_root_sha384": self.actual_merkle_root_sha384,
            "merkle_match": self.merkle_match,
            "record_count": self.record_count,
            "errors": list(self.errors),
        }


def _atomic_write_json(path: Path, payload: Mapping[str, Any]) -> None:
    if path.is_symlink():
        raise CacheVerificationError(f"Refusing symlink output path: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    assert_clean_text_hygiene(text, context=path.name)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=f".{path.stem}_",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = handle.name
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def save_verified_snapshot(
    snapshot: HarvestSnapshot | Mapping[str, Any],
    data_dir: str | Path,
) -> dict[str, Any]:
    """Validate, seal, and atomically persist verified_snapshot.json and manifest.cnsa2.json."""
    validated = validate_snapshot(snapshot, require_provenance=False)
    sealed_snapshot = seal_payload(validated.to_dict(), contract_id=CONTRACT_ID)

    out_dir = Path(data_dir)
    if out_dir.is_symlink():
        raise CacheVerificationError(f"Refusing symlink data_dir: {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    snapshot_path = out_dir / SNAPSHOT_FILENAME
    manifest_path = out_dir / MANIFEST_FILENAME

    _atomic_write_json(snapshot_path, sealed_snapshot)
    file_entry = hash_file_cnsa2(snapshot_path, relpath=SNAPSHOT_FILENAME)
    files = [file_entry]
    merkle_root = compute_merkle_root_sha384(files)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest_body = {
        "contract_id": MANIFEST_CONTRACT_ID,
        "hash_suite": HASH_SUITE,
        "generated_at_utc": generated_at,
        "merkle_root_sha384": merkle_root,
        "files": files,
        "constitutional_flags": constitutional_flags_dict(),
    }
    sealed_manifest = seal_payload(manifest_body, contract_id=MANIFEST_CONTRACT_ID)
    _atomic_write_json(manifest_path, sealed_manifest)

    return {
        "ok": True,
        "data_dir": str(out_dir),
        "snapshot_path": str(snapshot_path),
        "manifest_path": str(manifest_path),
        "merkle_root_sha384": merkle_root,
        "record_count": validated.record_count,
        "manifest": sealed_manifest,
    }


def verify_cache(
    data_dir: str | Path,
    *,
    raise_on_error: bool = False,
) -> CacheVerificationResult:
    """Strictly offline, fail-closed verification of verified_snapshot.json against manifest.cnsa2.json."""
    dir_path = Path(data_dir)
    snapshot_path = dir_path / SNAPSHOT_FILENAME
    manifest_path = dir_path / MANIFEST_FILENAME

    errors: list[str] = []
    expected_merkle = ""
    actual_merkle = ""
    merkle_match = False
    record_count = 0

    if dir_path.is_symlink():
        errors.append(f"Refusing symlink data_dir: {dir_path}")
    elif not dir_path.is_dir():
        errors.append(f"Cache directory does not exist: {dir_path}")

    if not errors:
        if manifest_path.is_symlink():
            errors.append(f"Refusing symlink manifest: {manifest_path}")
        elif not manifest_path.is_file():
            errors.append(f"Missing CNSA 2.0 manifest: {manifest_path}")

        if snapshot_path.is_symlink():
            errors.append(f"Refusing symlink snapshot: {snapshot_path}")
        elif not snapshot_path.is_file():
            errors.append(f"Missing verified snapshot: {snapshot_path}")

    manifest_data: dict[str, Any] | None = None
    if not errors:
        try:
            manifest_raw = manifest_path.read_text(encoding="utf-8")
            assert_clean_text_hygiene(manifest_raw, context=MANIFEST_FILENAME)
            parsed = json.loads(manifest_raw)
            if not isinstance(parsed, dict):
                errors.append("manifest.cnsa2.json root must be a JSON object")
            else:
                manifest_data = parsed
        except Exception as exc:
            errors.append(f"Failed to read/parse {MANIFEST_FILENAME}: {exc}")

    if manifest_data is not None:
        if manifest_data.get("contract_id") != MANIFEST_CONTRACT_ID:
            errors.append(
                f"manifest contract_id mismatch: expected {MANIFEST_CONTRACT_ID!r}, "
                f"got {manifest_data.get('contract_id')!r}"
            )
        if manifest_data.get("hash_suite") != HASH_SUITE:
            errors.append(
                f"manifest hash_suite mismatch: expected {HASH_SUITE!r}, "
                f"got {manifest_data.get('hash_suite')!r}"
            )
        if manifest_data.get("constitutional_flags") != dict(CONSTITUTIONAL_FLAGS):
            errors.append("manifest constitutional_flags do not match frozen invariants")

        seal_ok, seal_errs = verify_payload_seal(
            manifest_data, expected_contract_id=MANIFEST_CONTRACT_ID
        )
        if not seal_ok:
            errors.extend(f"manifest provenance: {e}" for e in seal_errs)

        expected_merkle = str(manifest_data.get("merkle_root_sha384", "")).lower()
        files_list = manifest_data.get("files")
        if not isinstance(files_list, list) or not files_list:
            errors.append("manifest files list must be non-empty")
        else:
            dir_resolved = dir_path.resolve(strict=True)
            rehashed_entries: list[dict[str, Any]] = []
            seen_paths: set[str] = set()

            for idx, entry in enumerate(files_list):
                if not isinstance(entry, dict):
                    errors.append(f"manifest files[{idx}] must be an object")
                    continue
                rel = entry.get("path")
                if not isinstance(rel, str) or not rel or rel.startswith("/") or ".." in Path(rel).parts:
                    errors.append(f"manifest files[{idx}] has unsafe path: {rel!r}")
                    continue
                if rel in seen_paths:
                    errors.append(f"duplicate manifest path: {rel!r}")
                    continue
                seen_paths.add(rel)

                target = dir_path / rel
                if target.is_symlink():
                    errors.append(f"refusing symlink tracked file: {rel}")
                    continue
                if not target.is_file():
                    errors.append(f"tracked file missing on disk: {rel}")
                    continue
                if not target.resolve(strict=True).is_relative_to(dir_resolved):
                    errors.append(f"tracked file escapes data_dir: {rel}")
                    continue

                actual_entry = hash_file_cnsa2(target, relpath=rel)
                rehashed_entries.append(actual_entry)

                if entry.get("size_bytes") != actual_entry["size_bytes"]:
                    errors.append(f"size_bytes mismatch for {rel}")
                for alg in ("sha256", "sha384", "sha3_384"):
                    expected_hex = str(entry.get(alg, "")).lower()
                    if not hmac.compare_digest(expected_hex, actual_entry[alg]):
                        errors.append(f"{alg} digest mismatch for {rel}")

            if SNAPSHOT_FILENAME not in seen_paths:
                errors.append(f"manifest files missing required {SNAPSHOT_FILENAME}")

            if rehashed_entries and len(rehashed_entries) == len(files_list):
                actual_merkle = compute_merkle_root_sha384(rehashed_entries)
                merkle_match = bool(expected_merkle) and hmac.compare_digest(
                    expected_merkle, actual_merkle
                )
                if not merkle_match:
                    errors.append("SHA-384 Merkle root mismatch against manifest")

    if not errors:
        try:
            snap_raw = snapshot_path.read_text(encoding="utf-8")
            assert_clean_text_hygiene(snap_raw, context=SNAPSHOT_FILENAME)
            snap_obj = json.loads(snap_raw)
            snap_errs = collect_snapshot_errors(snap_obj, require_provenance=True)
            if snap_errs:
                errors.extend(snap_errs)
            elif isinstance(snap_obj, dict):
                record_count = int(snap_obj.get("record_count", 0))
        except Exception as exc:
            errors.append(f"Failed to validate {SNAPSHOT_FILENAME}: {exc}")

    ok = len(errors) == 0
    result = CacheVerificationResult(
        ok=ok,
        status="VERIFIED_INTACT" if ok else "TAMPER_DETECTED",
        data_dir=str(dir_path),
        snapshot_path=str(snapshot_path),
        manifest_path=str(manifest_path),
        expected_merkle_root_sha384=expected_merkle,
        actual_merkle_root_sha384=actual_merkle,
        merkle_match=merkle_match,
        record_count=record_count,
        errors=tuple(errors),
    )
    if raise_on_error and not ok:
        raise CacheVerificationError("; ".join(errors))
    return result


def load_verified_snapshot(data_dir: str | Path) -> HarvestSnapshot:
    """Verify cache fail-closed against manifest.cnsa2.json and return HarvestSnapshot."""
    verification = verify_cache(data_dir, raise_on_error=True)
    snap_path = Path(verification.snapshot_path)
    raw = json.loads(snap_path.read_text(encoding="utf-8"))
    return validate_snapshot(raw, require_provenance=True)
