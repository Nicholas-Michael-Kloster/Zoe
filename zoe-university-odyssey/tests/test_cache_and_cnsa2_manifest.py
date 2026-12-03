"""Tests for CNSA 2.0 provenance, SHA-384 Merkle root, and fail-closed offline cache."""

from __future__ import annotations

import hashlib
import json
import socket
import urllib.request
from pathlib import Path

import pytest

from zoe_university_odyssey.cache import (
    CacheVerificationError,
    load_verified_snapshot,
    save_verified_snapshot,
    verify_cache,
)
from zoe_university_odyssey.constants import (
    CONSTITUTIONAL_FLAGS,
    MANIFEST_CONTRACT_ID,
    MANIFEST_FILENAME,
    SNAPSHOT_FILENAME,
)
from zoe_university_odyssey.provenance import (
    compute_merkle_root_sha384,
    seal_payload,
    verify_payload_seal,
)
from zoe_university_odyssey.schemas import HarvestSnapshot


def test_merkle_root_domain_separation_deterministic() -> None:
    empty = compute_merkle_root_sha384([])
    assert empty == hashlib.sha384(b"zoe-odyssey-empty/v1").hexdigest()

    entry_a = {
        "path": "a.json",
        "sha384": hashlib.sha384(b"alpha").hexdigest(),
    }
    entry_b = {
        "path": "b.json",
        "sha384": hashlib.sha384(b"beta").hexdigest(),
    }
    entry_c = {
        "path": "c.json",
        "sha384": hashlib.sha384(b"gamma").hexdigest(),
    }

    root_single = compute_merkle_root_sha384([entry_a])
    expected_single = hashlib.sha384(
        f"zoe-odyssey-leaf/v1\na.json\n{entry_a['sha384']}".encode("utf-8")
    ).hexdigest()
    assert root_single == expected_single

    # Order-independent due to path sorting
    assert compute_merkle_root_sha384([entry_b, entry_a]) == compute_merkle_root_sha384(
        [entry_a, entry_b]
    )

    # Odd leaf count uses domain-separated internal node duplication
    root_three = compute_merkle_root_sha384([entry_c, entry_a, entry_b])
    assert len(root_three) == 96


def test_seal_and_verify_payload() -> None:
    sealed = seal_payload({"hello": "odyssey", "count": 3})
    ok, errs = verify_payload_seal(sealed)
    assert ok is True
    assert errs == []

    tampered = dict(sealed)
    tampered["count"] = 4
    ok_t, errs_t = verify_payload_seal(tampered)
    assert ok_t is False
    assert errs_t


def test_save_verify_and_load_cache_offline(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    synthetic_snapshot: HarvestSnapshot,
) -> None:
    def _no_network(*args, **kwargs):
        raise AssertionError("Network access attempted during offline cache verification")

    monkeypatch.setattr(socket, "create_connection", _no_network)
    monkeypatch.setattr(urllib.request, "urlopen", _no_network)

    data_dir = tmp_path / "cache_data"
    summary = save_verified_snapshot(synthetic_snapshot, data_dir)
    assert summary["ok"] is True
    assert len(summary["merkle_root_sha384"]) == 96

    res = verify_cache(data_dir)
    assert res.ok is True
    assert res.status == "VERIFIED_INTACT"
    assert res.merkle_match is True
    assert res.record_count == 17
    assert res.errors == ()

    loaded = load_verified_snapshot(data_dir)
    assert loaded.record_count == 17
    assert loaded.provenance is not None

    manifest = json.loads((data_dir / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    assert manifest["contract_id"] == MANIFEST_CONTRACT_ID
    assert manifest["constitutional_flags"] == dict(CONSTITUTIONAL_FLAGS)


def test_verify_cache_fails_closed_on_snapshot_tamper(sealed_cache_dir: Path) -> None:
    snap_path = sealed_cache_dir / SNAPSHOT_FILENAME
    raw = snap_path.read_text(encoding="utf-8")
    tampered = raw.replace("Synthetic MIT Media Lab", "Tampered MIT Media Lab", 1)
    assert tampered != raw
    snap_path.write_text(tampered, encoding="utf-8")

    res = verify_cache(sealed_cache_dir)
    assert res.ok is False
    assert res.status == "TAMPER_DETECTED"
    assert any("mismatch" in e for e in res.errors)

    with pytest.raises(CacheVerificationError):
        load_verified_snapshot(sealed_cache_dir)


def test_verify_cache_fails_closed_on_manifest_tamper_and_missing(
    sealed_cache_dir: Path,
) -> None:
    manifest_path = sealed_cache_dir / MANIFEST_FILENAME
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["merkle_root_sha384"] = "0" * 96
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    res = verify_cache(sealed_cache_dir)
    assert res.ok is False
    assert res.status == "TAMPER_DETECTED"
    assert res.merkle_match is False

    manifest_path.unlink()
    missing_res = verify_cache(sealed_cache_dir)
    assert missing_res.ok is False
    assert any("Missing CNSA 2.0 manifest" in e for e in missing_res.errors)


def test_verify_cache_rejects_symlink_snapshot(
    tmp_path: Path, sealed_cache_dir: Path
) -> None:
    outside = tmp_path / "outside.json"
    snap_path = sealed_cache_dir / SNAPSHOT_FILENAME
    outside.write_text(snap_path.read_text(encoding="utf-8"), encoding="utf-8")
    snap_path.unlink()
    snap_path.symlink_to(outside)

    res = verify_cache(sealed_cache_dir)
    assert res.ok is False
    assert any("symlink" in e.lower() for e in res.errors)
