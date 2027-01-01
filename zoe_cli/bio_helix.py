"""Zoe Cycle 27: Trillion Helix Performance Braiding - Bio-Helix Bridge.

Wraps the freestanding C99 AVX-512F / ISO C99 scalar Bio-Helix 1-Trillion-Expert Single-Layer
engine (`edge_core/c/zoe_bio_helix.c`) and SymPy Theorems B45-B48
(`proofs/verify_zoe_bio_helix_theorems.py`):
  - ONE single supercoiled layer containing 1,000^4 = 1,000,000,000,000 (1.0 Trillion)
    distinct gauge-fixed homeostatic Radix-8 braided experts in 500.25 MiB FP32 RAM
    (512 KiB active L2-fit, 128x FLOP & bandwidth cut, 16.78 Quintillion virtual space).
  - Cooperative Helper Swarm: Bonabeau FRTM stigmergic recruitment S^2/(S^2+theta^2),
    Hemoglobin-style 4-subunit quaternary Hill cooperativity (n_H=3), divisive lateral
    inhibition (PKA/PDE clone suppression), genetic canalization (4x variance reduction)
    and 1-helper knockout resilience, plus honest Counterexample F20 verification.

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
Axiom: measurement != evidence != belief update != action
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

CONTRACT_BIO_HELIX = "zoe-bio-helix-1t-layer/v1.0"
ARCHITECTURE_NAME = "Trillion Helix Performance Braiding - Bio-Helix"
AXIOM = "measurement != evidence != belief update != action"

CONSTITUTIONAL: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "tokens_used": 0,
}

REPO_ROOT = Path(__file__).resolve().parent.parent
EDGE_C_DIR = REPO_ROOT / "edge_core" / "c"
SYMPY_BH_PROOF = REPO_ROOT / "proofs" / "verify_zoe_bio_helix_theorems.py"
RECEIPT_CACHE_PATH = Path.home() / ".cache" / "zoe_edge" / "zoe_bio_helix_last_receipt.json"


def locate_bio_helix_binary(*, scalar: bool = False) -> Path | None:
    name = "zoe_bio_helix_scalar" if scalar else "zoe_bio_helix"
    for p in (Path.home() / ".cache" / "zoe_edge" / name, EDGE_C_DIR / name):
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return None


def ensure_bio_helix_binary(*, scalar: bool = False) -> Path | None:
    found = locate_bio_helix_binary(scalar=scalar)
    if found is not None:
        return found
    if (EDGE_C_DIR / "Makefile").is_file():
        proc = subprocess.run(
            ["make", "-C", str(EDGE_C_DIR), "biohelix"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode == 0:
            return locate_bio_helix_binary(scalar=scalar)
    return None


def run_bio_helix_engine(
    *,
    e_stage: int = 1000,
    sweep: int = 2000,
    threads: int = 4,
    reserve_mib: int = 1024,
    seed: int = 2026123127,
    skip_oracle: bool = False,
    scalar: bool = False,
    timeout_s: int = 120,
) -> dict[str, Any]:
    """Execute the freestanding C99 Bio-Helix 1T-Expert single-layer engine."""
    e_c = max(2, min(int(e_stage), 1000))
    sw_c = max(1, min(int(sweep), 1_000_000))
    th_c = max(1, min(int(threads), 16))
    res_c = max(256, int(reserve_mib))

    binary = ensure_bio_helix_binary(scalar=scalar)
    if binary is None:
        return {
            "ok": False,
            "contract": CONTRACT_BIO_HELIX,
            "architecture_name": ARCHITECTURE_NAME,
            "axiom": AXIOM,
            "error": "zoe_bio_helix binary unavailable; run `make -C edge_core/c biohelix`",
            "constitutional": dict(CONSTITUTIONAL),
        }

    cmd = [
        str(binary),
        "--e-stage", str(e_c),
        "--sweep", str(sw_c),
        "--threads", str(th_c),
        "--reserve-mib", str(res_c),
        "--seed", str(max(1, int(seed))),
    ]
    if skip_oracle:
        cmd.append("--skip-oracle")

    t0 = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, check=False)
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    if proc.returncode != 0:
        return {
            "ok": False,
            "contract": CONTRACT_BIO_HELIX,
            "architecture_name": ARCHITECTURE_NAME,
            "axiom": AXIOM,
            "binary": str(binary),
            "returncode": proc.returncode,
            "stdout": (proc.stdout or "")[-400:],
            "stderr": (proc.stderr or "")[-400:],
            "elapsed_ms": elapsed_ms,
            "constitutional": dict(CONSTITUTIONAL),
        }

    parsed = json.loads(proc.stdout)
    ora = parsed.get("dense_oracle_64mib") or {}
    coop = parsed.get("cooperative_helpers") or {}
    f20 = parsed.get("canalization_and_f20") or {}
    ok = bool(
        parsed.get("all_passed") is True
        and ora.get("passed") is True
        and coop.get("passed") is True
        and coop.get("clone_suppressed_ok") is True
        and coop.get("poison_blocked_ok") is True
        and coop.get("l0_germline_zero_drift_ok") is True
        and coop.get("crc32c_tamper_rejected") is True
        and f20.get("passed") is True
        and f20.get("canalization_ok") is True
        and f20.get("knockout_resilient_ok") is True
        and f20.get("f20_correlated_collapse_confirmed") is True
        and f20.get("f20_hill_chatter_confirmed") is True
    )
    digest_src = json.dumps(parsed, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt_sha384 = hashlib.sha384(digest_src).hexdigest()

    result: dict[str, Any] = {
        "ok": ok,
        "contract": CONTRACT_BIO_HELIX,
        "architecture_name": ARCHITECTURE_NAME,
        "axiom": AXIOM,
        "binary": str(binary),
        "elapsed_ms": elapsed_ms,
        "isa_backend": parsed.get("isa_backend"),
        "crc_backend": parsed.get("crc_backend"),
        "single_layer": parsed.get("single_layer"),
        "dense_oracle_64mib": ora,
        "cooperative_helpers": coop,
        "canalization_and_f20": f20,
        "sweep": parsed.get("sweep"),
        "receipt_sha384": receipt_sha384,
        "constitutional": dict(CONSTITUTIONAL),
    }
    try:
        RECEIPT_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        RECEIPT_CACHE_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    except OSError:
        pass
    return result


def verify_bio_helix_isa_parity(*, sweep: int = 256, threads: int = 4) -> dict[str, Any]:
    """Verify AVX-512F + SSE4.2 hw CRC-32C matches ISO C99 scalar + LUT bit-exactly."""
    avx = run_bio_helix_engine(e_stage=8, sweep=sweep, threads=threads, skip_oracle=True, scalar=False)
    sca = run_bio_helix_engine(e_stage=8, sweep=sweep, threads=threads, skip_oracle=True, scalar=True)
    if not (avx.get("ok") and sca.get("ok")):
        return {"ok": False, "crc_bit_exact": False, "avx_ok": bool(avx.get("ok")), "scalar_ok": bool(sca.get("ok"))}
    c_avx = avx["sweep"]["digest_crc32c"]
    c_sca = sca["sweep"]["digest_crc32c"]
    return {
        "ok": c_avx == c_sca,
        "crc_bit_exact": c_avx == c_sca,
        "avx_backend": avx.get("isa_backend"),
        "scalar_backend": sca.get("isa_backend"),
        "digest_avx": c_avx,
        "digest_scalar": c_sca,
    }


def build_bio_helix_status() -> dict[str, Any]:
    avx_bin = locate_bio_helix_binary(scalar=False)
    sca_bin = locate_bio_helix_binary(scalar=True)
    cached: dict[str, Any] | None = None
    if RECEIPT_CACHE_PATH.is_file():
        try:
            cached = json.loads(RECEIPT_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cached = None
    return {
        "ok": avx_bin is not None,
        "contract": CONTRACT_BIO_HELIX,
        "architecture_name": ARCHITECTURE_NAME,
        "axiom": AXIOM,
        "avx512_binary_ready": avx_bin is not None,
        "avx512_binary_path": str(avx_bin) if avx_bin else None,
        "scalar_binary_ready": sca_bin is not None,
        "scalar_binary_path": str(sca_bin) if sca_bin else None,
        "sympy_proof_path": str(SYMPY_BH_PROOF) if SYMPY_BH_PROOF.is_file() else None,
        "theorems": ["B45", "B46", "B47", "B48"],
        "counterexample_logged": "F20",
        "single_layer_spec": {
            "stages": 4,
            "radix": 8,
            "d_model": 4096,
            "e_stage": 1000,
            "experts_in_one_layer": 1_000_000_000_000,
            "params_per_expert": 16_777_216,
            "virtual_operator_space": 16_777_216_000_000_000_000,
            "phys_fp32_mib": 500.25,
            "active_expert_kib": 512.0,
            "flop_cut_exact_x": 128,
        },
        "last_sealed_receipt": (
            {
                "ok": cached.get("ok"),
                "experts_in_one_layer": (cached.get("single_layer") or {}).get("experts_in_one_layer"),
                "isa_backend": cached.get("isa_backend"),
                "receipt_sha384": str(cached.get("receipt_sha384", ""))[:32],
            }
            if isinstance(cached, dict)
            else None
        ),
        "constitutional": dict(CONSTITUTIONAL),
    }
