"""Ablation Version-Controlled Recursive Self-Audit & Bug Monitor (Stage 4D).

Provides deterministic, commit-fingerprinted static & taint regression tracking across
git revisions without ever mutating branches, running untrusted code, or auto-merging:
  1. `nuclide-seal/v1` interoperable Python helper (PBKDF2-HMAC-SHA-384 + AES-256-GCM +
     canonical ASCII-sorted-key header AAD matching `/vault/` and Apple Swift helpers).
  2. Tamper-evident `SHA-384` provenance receipts with chained `previous_receipt_sha384`.
  3. Commit-diff regression analysis against `--baseline <sha>`, classifying every finding
     deterministically as `NEW`, `PERSISTENT`, or `RESOLVED`.
  4. `SARIF 2.1.0` report builder + append-only JSONL finding ledger tracking static
     findings, taint alerts, and test/symptom regressions.
  5. Strict test-gated advisory-only improvement proposal manifest (`--propose-branch`,
     `advisory_only=True`, `auto_merge=False`, `branch_mutated=False`).
"""

from __future__ import annotations

import base64
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SELF_AUDIT_CONTRACT: str = "zoe-ablation-self-audit/v1"
PROPOSAL_CONTRACT: str = "zoe-ablation-advisory-proposal/v1"
RECEIPT_CONTRACT: str = "zoe-sha384-provenance-receipt/v1"

NUCLIDE_SEAL_CONTRACT: str = "nuclide-seal/v1"
NUCLIDE_SEAL_RECEIPT_CONTRACT: str = "nuclide-seal-receipt/v1"
NUCLIDE_SEAL_KDF: str = "PBKDF2-HMAC-SHA-384"
NUCLIDE_SEAL_CIPHER: str = "AES-256-GCM"
NUCLIDE_SEAL_MIN_PASSPHRASE: int = 12
NUCLIDE_SEAL_MIN_ITERATIONS: int = 600_000
NUCLIDE_SEAL_MAX_ITERATIONS: int = 10_000_000

_SEAL_REQUIRED_KEYS: tuple[str, ...] = ("ciphertext_b64", "header")
_HEADER_REQUIRED_KEYS: tuple[str, ...] = (
    "cipher",
    "contract",
    "filename",
    "iterations",
    "kdf",
    "mime",
    "nonce_b64",
    "payload_bytes",
    "salt_b64",
    "sealed_at",
)
_ISO_UTC_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?Z$")
_SAFE_GIT_REF_RE = re.compile(r"^[A-Za-z0-9._/~^-]{1,128}$")
_SARIF_LEVEL_MAP: dict[str, str] = {
    "CRITICAL": "error",
    "HIGH": "error",
    "ERROR": "error",
    "MEDIUM": "warning",
    "LOW": "note",
    "INFO": "note",
}


# ---------------------------------------------------------------------------
# 1. Canonical JSON & `nuclide-seal/v1` Interoperable Crypto Helper
# ---------------------------------------------------------------------------


def canonical_json_str(obj: Any) -> str:
    """Serialize JSON with ASCII-sorted keys and compact separators matching `/vault/`."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def canonical_json_bytes(obj: Any) -> bytes:
    """Encode canonical JSON string as UTF-8 bytes."""
    return canonical_json_str(obj).encode("utf-8")


def _is_safe_basename(name: Any) -> bool:
    if not isinstance(name, str) or not name or len(name) > 255 or name in {".", ".."}:
        return False
    return not any(ord(ch) < 32 or ord(ch) == 127 or ch in {"/", "\\"} for ch in name)


def _is_valid_mime(mime: Any) -> bool:
    if not isinstance(mime, str) or not mime or len(mime) > 255:
        return False
    return not any(ord(ch) < 32 or ord(ch) == 127 for ch in mime)


def _decode_b64_strict(text: Any) -> bytes | None:
    if not isinstance(text, str) or not text or len(text) % 4 != 0:
        return None
    try:
        raw = base64.b64decode(text.encode("ascii"), validate=True)
    except Exception:
        return None
    if base64.b64encode(raw).decode("ascii") != text:
        return None
    return raw


def _utc_iso_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def validate_nuclide_seal_v1_policy(envelope: Mapping[str, Any]) -> dict[str, Any]:
    """Validate `nuclide-seal/v1` envelope strictly fail-closed before key derivation."""
    if not isinstance(envelope, Mapping):
        raise ValueError("nuclide-seal/v1 envelope must be a JSON object")
    if tuple(sorted(envelope.keys())) != _SEAL_REQUIRED_KEYS:
        raise ValueError("nuclide-seal/v1 envelope must have exact keys: header, ciphertext_b64")
    header = envelope.get("header")
    if not isinstance(header, Mapping) or tuple(sorted(header.keys())) != _HEADER_REQUIRED_KEYS:
        raise ValueError("nuclide-seal/v1 header must contain exact canonical keys")
    if header["contract"] != NUCLIDE_SEAL_CONTRACT:
        raise ValueError(f"Policy downgrade rejected: contract must be {NUCLIDE_SEAL_CONTRACT}")
    if header["kdf"] != NUCLIDE_SEAL_KDF:
        raise ValueError(f"Policy downgrade rejected: kdf must be {NUCLIDE_SEAL_KDF}")
    if header["cipher"] != NUCLIDE_SEAL_CIPHER:
        raise ValueError(f"Policy downgrade rejected: cipher must be {NUCLIDE_SEAL_CIPHER}")

    iters = header["iterations"]
    if isinstance(iters, bool) or not isinstance(iters, int) or not (
        NUCLIDE_SEAL_MIN_ITERATIONS <= iters <= NUCLIDE_SEAL_MAX_ITERATIONS
    ):
        raise ValueError("Policy downgrade rejected: iterations must be in [600000, 10000000]")
    p_bytes = header["payload_bytes"]
    if isinstance(p_bytes, bool) or not isinstance(p_bytes, int) or p_bytes < 0:
        raise ValueError("Policy violation: payload_bytes must be a non-negative integer")
    if not _is_safe_basename(header["filename"]):
        raise ValueError("Path traversal rejected: header.filename must be a safe basename")
    if not _is_valid_mime(header["mime"]):
        raise ValueError("Policy violation: header.mime invalid")
    if not isinstance(header["sealed_at"], str) or not _ISO_UTC_RE.match(header["sealed_at"]):
        raise ValueError("Policy violation: header.sealed_at must be ISO-8601 UTC ending in Z")

    salt = _decode_b64_strict(header["salt_b64"])
    nonce = _decode_b64_strict(header["nonce_b64"])
    ct = _decode_b64_strict(envelope["ciphertext_b64"])
    if salt is None or len(salt) != 16:
        raise ValueError("Policy violation: salt_b64 must strictly encode 16 bytes")
    if nonce is None or len(nonce) != 12:
        raise ValueError("Policy violation: nonce_b64 must strictly encode 12 bytes")
    if ct is None or len(ct) != p_bytes + 16:
        raise ValueError("Policy violation: ciphertext_b64 length must equal payload_bytes + 16")

    return {
        "header": dict(header),
        "salt": salt,
        "nonce": nonce,
        "ciphertext": ct,
        "aad": canonical_json_bytes(dict(header)),
    }


def nuclide_seal_v1(
    plaintext: bytes,
    passphrase: str,
    *,
    filename: str = "self-audit-report.json",
    mime: str = "application/json",
    iterations: int = NUCLIDE_SEAL_MIN_ITERATIONS,
    sealed_at: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Encrypt bytes into `nuclide-seal/v1` + receipt (exact `/vault/` wire compatibility)."""
    if not isinstance(passphrase, str) or len(passphrase) < NUCLIDE_SEAL_MIN_PASSPHRASE:
        raise ValueError(f"Passphrase must be at least {NUCLIDE_SEAL_MIN_PASSPHRASE} characters")
    if not _is_safe_basename(filename):
        raise ValueError("filename must be a safe basename without path separators or control chars")
    if not _is_valid_mime(mime):
        raise ValueError("mime must be 1..255 chars without control chars")
    if isinstance(iterations, bool) or not isinstance(iterations, int) or not (
        NUCLIDE_SEAL_MIN_ITERATIONS <= iterations <= NUCLIDE_SEAL_MAX_ITERATIONS
    ):
        raise ValueError("iterations must be an integer in [600000, 10000000]")

    raw_plain = bytes(plaintext)
    salt = os.urandom(16)
    nonce = os.urandom(12)
    stamp = sealed_at or _utc_iso_now()
    header: dict[str, Any] = {
        "contract": NUCLIDE_SEAL_CONTRACT,
        "kdf": NUCLIDE_SEAL_KDF,
        "iterations": iterations,
        "cipher": NUCLIDE_SEAL_CIPHER,
        "filename": filename,
        "mime": mime,
        "payload_bytes": len(raw_plain),
        "sealed_at": stamp,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "nonce_b64": base64.b64encode(nonce).decode("ascii"),
    }
    aad = canonical_json_bytes(header)
    key = hashlib.pbkdf2_hmac("sha384", passphrase.encode("utf-8"), salt, iterations, dklen=32)
    ct_bytes = AESGCM(key).encrypt(nonce, raw_plain, aad)
    envelope = {
        "header": header,
        "ciphertext_b64": base64.b64encode(ct_bytes).decode("ascii"),
    }
    env_bytes = (json.dumps(envelope, indent=2) + "\n").encode("utf-8")
    receipt = {
        "contract": NUCLIDE_SEAL_RECEIPT_CONTRACT,
        "envelope_sha256": hashlib.sha256(env_bytes).hexdigest(),
        "header_sha256": hashlib.sha256(aad).hexdigest(),
        "ciphertext_sha256": hashlib.sha256(ct_bytes).hexdigest(),
        "envelope_sha384": hashlib.sha384(env_bytes).hexdigest(),
        "header_sha384": hashlib.sha384(aad).hexdigest(),
        "ciphertext_sha384": hashlib.sha384(ct_bytes).hexdigest(),
        "filename": filename,
        "payload_bytes": len(raw_plain),
        "kdf": NUCLIDE_SEAL_KDF,
        "iterations": iterations,
        "cipher": NUCLIDE_SEAL_CIPHER,
        "aad_bound": True,
        "sealed_at": stamp,
    }
    return envelope, receipt


def nuclide_unseal_v1(envelope: Mapping[str, Any], passphrase: str) -> bytes:
    """Validate policy and decrypt a `nuclide-seal/v1` envelope fail-closed."""
    if not isinstance(passphrase, str) or not passphrase:
        raise ValueError("Passphrase is required")
    checked = validate_nuclide_seal_v1_policy(envelope)
    key = hashlib.pbkdf2_hmac(
        "sha384",
        passphrase.encode("utf-8"),
        checked["salt"],
        checked["header"]["iterations"],
        dklen=32,
    )
    plain = AESGCM(key).decrypt(checked["nonce"], checked["ciphertext"], checked["aad"])
    if len(plain) != checked["header"]["payload_bytes"]:
        raise ValueError("Decrypted byte length mismatch")
    return plain


# ---------------------------------------------------------------------------
# 2. Tamper-Evident SHA-384 Provenance Receipts
# ---------------------------------------------------------------------------


def build_sha384_provenance_receipt(
    payload: Mapping[str, Any],
    *,
    commit_sha: str,
    baseline_sha: str | None = None,
    previous_receipt_sha384: str | None = None,
    recorded_at: str | None = None,
) -> dict[str, Any]:
    """Build a tamper-evident SHA-384 provenance receipt chained to previous receipts."""
    payload_sha384 = hashlib.sha384(canonical_json_bytes(payload)).hexdigest()
    body = {
        "contract": RECEIPT_CONTRACT,
        "hash_algorithm": "SHA-384",
        "commit_sha": commit_sha,
        "baseline_sha": baseline_sha,
        "payload_sha384": payload_sha384,
        "previous_receipt_sha384": previous_receipt_sha384,
        "recorded_at": recorded_at or _utc_iso_now(),
        "tamper_evidence_only": True,
        "authentication_proof": False,
        "advisory_only": True,
    }
    receipt_sha384 = hashlib.sha384(canonical_json_bytes(body)).hexdigest()
    return {**body, "receipt_sha384": receipt_sha384}


def verify_sha384_provenance_receipt(payload: Mapping[str, Any], receipt: Mapping[str, Any]) -> bool:
    """Verify that payload and receipt SHA-384 hashes match without tampering."""
    expected_payload = hashlib.sha384(canonical_json_bytes(payload)).hexdigest()
    if receipt.get("payload_sha384") != expected_payload:
        return False
    body = {k: v for k, v in receipt.items() if k != "receipt_sha384"}
    expected_receipt = hashlib.sha384(canonical_json_bytes(body)).hexdigest()
    return receipt.get("receipt_sha384") == expected_receipt


# ---------------------------------------------------------------------------
# 3. Deterministic Finding Normalization, Commit Diff, SARIF 2.1.0, & Ledger
# ---------------------------------------------------------------------------


def finding_fingerprint(finding: Mapping[str, Any]) -> str:
    """Compute a stable SHA-256 fingerprint resistant to minor line-number drift."""
    material = {
        "tool": str(finding.get("tool", "ablation")).strip().lower(),
        "rule_id": str(finding.get("rule_id") or finding.get("cwe") or finding.get("category") or "RULE").strip(),
        "file": str(finding.get("file", "")).replace("\\", "/").strip(),
        "category": str(finding.get("category", "")).strip().lower(),
        "description": str(finding.get("description", "")).strip(),
    }
    return hashlib.sha256(canonical_json_bytes(material)).hexdigest()[:24]


def _normalize_finding(
    raw: Mapping[str, Any],
    *,
    tool: str,
    rel_prefix: str = "",
) -> dict[str, Any]:
    file_str = str(raw.get("file", "")).replace("\\", "/").lstrip("./")
    if rel_prefix and file_str.startswith(rel_prefix):
        file_str = file_str[len(rel_prefix) :].lstrip("/")
    rule_id = str(raw.get("rule_id") or raw.get("cwe") or raw.get("issue") or raw.get("category") or "ABL-001")
    norm = {
        "tool": tool,
        "severity": str(raw.get("severity", "MEDIUM")).upper(),
        "category": str(raw.get("category") or raw.get("issue") or "static_finding"),
        "rule_id": rule_id,
        "cwe": str(raw.get("cwe", "")),
        "file": file_str,
        "line": int(raw.get("line", 1) or 1),
        "description": str(raw.get("description") or raw.get("detail") or "").replace("\u2014", ",").strip(),
    }
    norm["fingerprint"] = finding_fingerprint(norm)
    return norm


def classify_regression_diff(
    baseline_findings: Sequence[Mapping[str, Any]],
    current_findings: Sequence[Mapping[str, Any]],
    *,
    changed_files: set[str] | None = None,
) -> dict[str, Any]:
    """Compare baseline vs current fingerprinted findings into NEW, PERSISTENT, RESOLVED."""
    base_by_fp: dict[str, dict[str, Any]] = {}
    for item in baseline_findings:
        fp = str(item.get("fingerprint") or finding_fingerprint(item))
        base_by_fp[fp] = {**dict(item), "fingerprint": fp}

    curr_by_fp: dict[str, dict[str, Any]] = {}
    for item in current_findings:
        fp = str(item.get("fingerprint") or finding_fingerprint(item))
        curr_by_fp[fp] = {**dict(item), "fingerprint": fp}

    touched = changed_files or set()
    new_list: list[dict[str, Any]] = []
    persistent_list: list[dict[str, Any]] = []
    resolved_list: list[dict[str, Any]] = []

    for fp in sorted(curr_by_fp):
        row = dict(curr_by_fp[fp])
        row["in_diff"] = row.get("file", "") in touched
        if fp in base_by_fp:
            row["regression_status"] = "PERSISTENT"
            persistent_list.append(row)
        else:
            row["regression_status"] = "NEW"
            new_list.append(row)

    for fp in sorted(base_by_fp):
        if fp not in curr_by_fp:
            row = dict(base_by_fp[fp])
            row["in_diff"] = row.get("file", "") in touched
            row["regression_status"] = "RESOLVED"
            resolved_list.append(row)

    return {
        "new": new_list,
        "persistent": persistent_list,
        "resolved": resolved_list,
        "counts": {
            "baseline_total": len(base_by_fp),
            "current_total": len(curr_by_fp),
            "new": len(new_list),
            "persistent": len(persistent_list),
            "resolved": len(resolved_list),
        },
    }


def build_sarif_2_1_0(
    classified: Mapping[str, Any],
    *,
    commit_sha: str,
    baseline_sha: str | None,
    repo_uri: str = "",
) -> dict[str, Any]:
    """Emit a deterministic SARIF 2.1.0 document from classified self-audit findings."""
    active_findings = list(classified.get("new", [])) + list(classified.get("persistent", []))
    rules_map: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    for item in active_findings:
        rid = str(item.get("rule_id") or "ABL-001")
        if rid not in rules_map:
            rules_map[rid] = {
                "id": rid,
                "name": str(item.get("category", rid)),
                "shortDescription": {"text": str(item.get("description") or rid)[:240]},
                "properties": {"cwe": str(item.get("cwe", "")), "tool": str(item.get("tool", "ablation"))},
            }
        sev = str(item.get("severity", "MEDIUM")).upper()
        results.append(
            {
                "ruleId": rid,
                "level": _SARIF_LEVEL_MAP.get(sev, "warning"),
                "message": {"text": str(item.get("description") or item.get("category") or rid)},
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {"uri": str(item.get("file") or "unknown")},
                            "region": {"startLine": max(1, int(item.get("line", 1) or 1))},
                        }
                    }
                ],
                "partialFingerprints": {"ablationFindingHash/v1": str(item.get("fingerprint", ""))},
                "properties": {
                    "severity": sev,
                    "regressionStatus": str(item.get("regression_status", "NEW")),
                    "inDiff": bool(item.get("in_diff", False)),
                    "tool": str(item.get("tool", "ablation")),
                },
            }
        )

    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Zoe Ablation Recursive Self-Audit",
                        "version": "1.0.0",
                        "informationUri": "https://nuclide-research.com",
                        "rules": [rules_map[k] for k in sorted(rules_map)],
                    }
                },
                "versionControlProvenance": [
                    {
                        "repositoryUri": repo_uri or "local-git-repo",
                        "revisionId": commit_sha,
                        "properties": {"baselineRevisionId": baseline_sha or ""},
                    }
                ],
                "results": results,
                "properties": {
                    "contract": SELF_AUDIT_CONTRACT,
                    "advisory_only": True,
                    "defensive_only": True,
                    "counts": dict(classified.get("counts", {})),
                },
            }
        ],
    }


def build_advisory_proposal_manifest(
    classified: Mapping[str, Any],
    *,
    commit_sha: str,
    baseline_sha: str,
    receipt_sha384: str,
) -> dict[str, Any]:
    """Build a strict test-gated, advisory-only remediation branch proposal (never mutates git)."""
    short_sha = commit_sha[:10] if commit_sha else "head"
    tag = receipt_sha384[:8] if receipt_sha384 else "advisory"
    targets = list(classified.get("new", [])) + [
        item for item in classified.get("persistent", []) if item.get("severity") in {"CRITICAL", "HIGH"}
    ]
    remediations = [
        {
            "fingerprint": item["fingerprint"],
            "regression_status": item["regression_status"],
            "severity": item["severity"],
            "file": item["file"],
            "line": item["line"],
            "rule_id": item["rule_id"],
            "advisory_action": f"Review and remediate {item['rule_id']} at {item['file']}:{item['line']}",
        }
        for item in targets[:50]
    ]
    return {
        "contract": PROPOSAL_CONTRACT,
        "advisory_only": True,
        "auto_merge": False,
        "human_review_required": True,
        "branch_mutated": False,
        "proposed_branch_name": f"ablation-advisory/{short_sha}-{tag}",
        "commit_sha": commit_sha,
        "baseline_sha": baseline_sha,
        "receipt_sha384": receipt_sha384,
        "required_gates": {
            "full_unit_tests_pass": True,
            "followup_ablation_scan_zero_new_high": True,
            "github_tos_audit_exit_zero": True,
            "human_reviewer_approval": True,
        },
        "remediation_items": remediations,
        "remediation_count": len(remediations),
    }


def _validate_git_ref(ref: str) -> str:
    clean = (ref or "").strip()
    if not clean or clean.startswith("-") or not _SAFE_GIT_REF_RE.match(clean):
        raise ValueError(f"Invalid or unsafe git revision reference: {ref!r}")
    return clean


def _git_cmd(repo: Path, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {(proc.stderr or proc.stdout).strip()}")
    return proc.stdout.strip()


def _export_git_tree(repo: Path, commit_sha: str, dest_dir: Path) -> None:
    """Export a historical git commit snapshot safely into a temp directory without touching HEAD."""
    tar_proc = subprocess.run(
        ["git", "archive", "--format=tar", commit_sha],
        cwd=str(repo),
        capture_output=True,
        check=False,
    )
    if tar_proc.returncode != 0:
        raise RuntimeError(f"git archive failed for {commit_sha}: {tar_proc.stderr.decode('utf-8', 'replace')}")
    import io
    import tarfile

    with tarfile.open(fileobj=io.BytesIO(tar_proc.stdout), mode="r:") as tf:
        resolved_dest = dest_dir.resolve()
        for member in tf.getmembers():
            if member.issym() or member.islnk() or not member.isfile():
                continue
            target = (resolved_dest / member.name).resolve()
            if not target.is_relative_to(resolved_dest):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            extracted = tf.extractfile(member)
            if extracted is not None:
                target.write_bytes(extracted.read())


def _scan_snapshot_findings(
    service: Any,
    scan_root: Path,
    *,
    taint_alerts: Sequence[Mapping[str, Any]] | None = None,
    test_regressions: Sequence[Mapping[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Collect normalized Ablation static, MCP security, taint alert, and test symptom findings."""
    prev_roots = service.allowed_roots
    service.allowed_roots = (scan_root.resolve(),) if prev_roots is None else (*prev_roots, scan_root.resolve())
    try:
        res = service.scan_source(scan_root)
    finally:
        service.allowed_roots = prev_roots

    root_prefix = str(scan_root.resolve()).replace("\\", "/")
    out: list[dict[str, Any]] = []
    for row in res.get("ablation_findings", []):
        out.append(_normalize_finding(row, tool="ablation", rel_prefix=root_prefix))
    for row in res.get("mcp_scan_findings", []):
        out.append(_normalize_finding(row, tool="mcp-security", rel_prefix=root_prefix))
    for row in taint_alerts or []:
        out.append(_normalize_finding(row, tool="injection-gate-taint", rel_prefix=root_prefix))
    for row in test_regressions or []:
        out.append(_normalize_finding(row, tool="test-symptom-monitor", rel_prefix=root_prefix))
    return out


def _read_last_ledger_receipt_sha384(ledger_path: Path) -> str | None:
    if not ledger_path.is_file():
        return None
    lines = [ln.strip() for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if not lines:
        return None
    try:
        last = json.loads(lines[-1])
        return str(last.get("receipt", {}).get("receipt_sha384") or "") or None
    except Exception:
        return None


def append_finding_ledger(ledger_path: Path, entry: Mapping[str, Any]) -> Path:
    """Append a single canonical JSONL entry to the commit-fingerprinted finding ledger."""
    ledger_path.parent.mkdir(parents=True, exist_ok=True)
    with ledger_path.open("a", encoding="utf-8") as fh:
        fh.write(canonical_json_str(dict(entry)) + "\n")
    return ledger_path


def run_commit_self_audit(
    service: Any,
    *,
    baseline: str,
    watch_repo: str | Path | None = None,
    propose_branch: bool = False,
    ledger_path: str | Path | None = None,
    sarif_path: str | Path | None = None,
    taint_alerts: Sequence[Mapping[str, Any]] | None = None,
    test_regressions: Sequence[Mapping[str, Any]] | None = None,
    seal_passphrase: str | None = None,
) -> dict[str, Any]:
    """Execute a read-only, diff-aware recursive self-audit against `baseline` commit SHA."""
    repo = service._confine(watch_repo or service.repo_root, require_exists=True)
    if not (repo / ".git").exists():
        raise ValueError(f"Not a git repository: {repo}")

    safe_base_ref = _validate_git_ref(baseline)
    baseline_sha = _git_cmd(repo, ["rev-parse", "--verify", f"{safe_base_ref}^{{commit}}"])
    head_sha = _git_cmd(repo, ["rev-parse", "--verify", "HEAD^{commit}"])
    diff_raw = _git_cmd(repo, ["diff", "--name-only", baseline_sha, head_sha])
    changed_files = {ln.strip().replace("\\", "/") for ln in diff_raw.splitlines() if ln.strip()}

    with tempfile.TemporaryDirectory(prefix="zoe_ablation_base_") as base_tmp:
        base_dir = Path(base_tmp)
        _export_git_tree(repo, baseline_sha, base_dir)
        baseline_findings = _scan_snapshot_findings(service, base_dir)

    current_findings = _scan_snapshot_findings(
        service,
        repo,
        taint_alerts=taint_alerts,
        test_regressions=test_regressions,
    )
    classified = classify_regression_diff(baseline_findings, current_findings, changed_files=changed_files)
    sarif_doc = build_sarif_2_1_0(classified, commit_sha=head_sha, baseline_sha=baseline_sha, repo_uri=repo.name)

    prev_sha384 = _read_last_ledger_receipt_sha384(Path(ledger_path)) if ledger_path else None
    core_payload = {
        "contract": SELF_AUDIT_CONTRACT,
        "repo": repo.name,
        "commit_sha": head_sha,
        "baseline_sha": baseline_sha,
        "changed_files": sorted(changed_files),
        "counts": classified["counts"],
        "new": classified["new"],
        "persistent": classified["persistent"],
        "resolved": classified["resolved"],
    }
    receipt = build_sha384_provenance_receipt(
        core_payload,
        commit_sha=head_sha,
        baseline_sha=baseline_sha,
        previous_receipt_sha384=prev_sha384,
    )
    proposal = (
        build_advisory_proposal_manifest(
            classified,
            commit_sha=head_sha,
            baseline_sha=baseline_sha,
            receipt_sha384=receipt["receipt_sha384"],
        )
        if propose_branch
        else None
    )

    sealed_bundle: dict[str, Any] | None = None
    if seal_passphrase:
        env_obj, seal_receipt = nuclide_seal_v1(
            canonical_json_bytes({"audit": core_payload, "receipt": receipt}),
            seal_passphrase,
            filename=f"self-audit-{head_sha[:10]}.json",
        )
        sealed_bundle = {"envelope": env_obj, "seal_receipt": seal_receipt}

    ledger_written: str | None = None
    if ledger_path is not None:
        lp = Path(ledger_path)
        append_finding_ledger(lp, {"audit": core_payload, "receipt": receipt})
        ledger_written = str(lp)

    sarif_written: str | None = None
    if sarif_path is not None:
        sp = Path(sarif_path)
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(json.dumps(sarif_doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        sarif_written = str(sp)

    return {
        "contract": SELF_AUDIT_CONTRACT,
        "defensive_only": True,
        "advisory_only": True,
        "action_authorized": False,
        "clinical_action_authorized": False,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "cure_claim": False,
        "tokens_used": 0,
        "repo": str(repo),
        "commit_sha": head_sha,
        "baseline_sha": baseline_sha,
        "changed_files": sorted(changed_files),
        "counts": classified["counts"],
        "new": classified["new"],
        "persistent": classified["persistent"],
        "resolved": classified["resolved"],
        "sarif": sarif_doc,
        "receipt": receipt,
        "proposal": proposal,
        "sealed_bundle": sealed_bundle,
        "ledger_path": ledger_written,
        "sarif_path": sarif_written,
    }


__all__ = [
    "NUCLIDE_SEAL_CIPHER",
    "NUCLIDE_SEAL_CONTRACT",
    "NUCLIDE_SEAL_KDF",
    "NUCLIDE_SEAL_MAX_ITERATIONS",
    "NUCLIDE_SEAL_MIN_ITERATIONS",
    "NUCLIDE_SEAL_RECEIPT_CONTRACT",
    "PROPOSAL_CONTRACT",
    "RECEIPT_CONTRACT",
    "SELF_AUDIT_CONTRACT",
    "append_finding_ledger",
    "build_advisory_proposal_manifest",
    "build_sarif_2_1_0",
    "build_sha384_provenance_receipt",
    "canonical_json_bytes",
    "canonical_json_str",
    "classify_regression_diff",
    "finding_fingerprint",
    "nuclide_seal_v1",
    "nuclide_unseal_v1",
    "run_commit_self_audit",
    "validate_nuclide_seal_v1_policy",
    "verify_sha384_provenance_receipt",
]
