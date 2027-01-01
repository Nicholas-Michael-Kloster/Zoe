"""Zoe Cycle 25: 10-Trillion Compositional Kronecker-CSK4 Parameter Engine & AAGS Bridge.

Wraps the freestanding C99 AVX-512F / ISO C99 scalar engine (`edge_core/c/zoe_10t_kronecker_moe.c`)
and SymPy Theorems B37-B40 (`proofs/verify_zoe_10t_theorems.py`) for:
  - Exact 3-rung compositional parameter ladder:
      * Rung 1 (1B  =      1,000,000,000):     1,000 experts x (1,000 x 1,000)
      * Rung 2 (1T  =  1,000,000,000,000):   100,000 experts x (2,500 x 4,000)
      * Rung 3 (10T = 10,000,000,000,000): 1,000,000 experts x (2,500 x 4,000)
  - Zero-materialization Kronecker + Rank-8 + Lever-4 CSK4 forward pass verified against
    literal dense matrix materialization (up to 40 MB per 10M-parameter expert).
  - Closed-loop Adapt -> Advance -> Grow -> Surpass (AAGS) monotone Lyapunov contraction
    with fail-closed D_JS >= 0.25 poisoning rejection, Castagnoli CRC-32C 1-bit tamper
    rejection, and frozen L0 zero-drift invariance.
  - Honest scientific reporting of Shannon physical-vs-virtual separation (Theorem B37)
    and Counterexample F19 Van Loan-Pitsianis isotropic noise floor (Theorem B39).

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

CONTRACT_10T = "zoe-10t-kronecker-csk4-aags/v1.0"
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
SYMPY_10T_PROOF = REPO_ROOT / "proofs" / "verify_zoe_10t_theorems.py"
RECEIPT_CACHE_PATH = Path.home() / ".cache" / "zoe_edge" / "zoe_10t_last_receipt.json"

ALLOWED_RUNGS = ("1B", "1T", "10T", "ladder")


def locate_10t_binary(*, scalar: bool = False) -> Path | None:
    """Locate compiled C99 AVX-512F (or ISO C99 scalar) 10T engine binary."""
    name = "zoe_10t_engine_scalar" if scalar else "zoe_10t_engine"
    candidates = [
        Path.home() / ".cache" / "zoe_edge" / name,
        EDGE_C_DIR / name,
    ]
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return path
    return None


def ensure_10t_binary(*, scalar: bool = False) -> Path | None:
    """Return existing 10T binary, compiling via edge_core/c/Makefile if needed."""
    found = locate_10t_binary(scalar=scalar)
    if found is not None:
        return found
    if (EDGE_C_DIR / "Makefile").is_file():
        proc = subprocess.run(
            ["make", "-C", str(EDGE_C_DIR), "scale10t"],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        if proc.returncode == 0:
            return locate_10t_binary(scalar=scalar)
    return None


def run_10t_engine(
    *,
    rung: str = "ladder",
    sweep: int = 1000,
    threads: int = 4,
    seed: int = 2026123125,
    scalar: bool = False,
    timeout_s: int = 90,
) -> dict[str, Any]:
    """Execute the native C99 10T compositional engine and return SHA-384 sealed JSON."""
    rung_norm = rung if rung in ALLOWED_RUNGS else "ladder"
    sweep_clamped = max(1, min(int(sweep), 1_000_000))
    threads_clamped = max(1, min(int(threads), 16))
    seed_int = max(1, int(seed))

    binary = ensure_10t_binary(scalar=scalar)
    if binary is None:
        return {
            "ok": False,
            "contract": CONTRACT_10T,
            "axiom": AXIOM,
            "error": "zoe_10t_engine binary unavailable; run `make -C edge_core/c scale10t`",
            "constitutional": dict(CONSTITUTIONAL),
        }

    t0 = time.monotonic()
    proc = subprocess.run(
        [
            str(binary),
            "--rung", rung_norm,
            "--sweep", str(sweep_clamped),
            "--threads", str(threads_clamped),
            "--seed", str(seed_int),
        ],
        capture_output=True,
        text=True,
        timeout=timeout_s,
        check=False,
    )
    elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
    if proc.returncode != 0:
        return {
            "ok": False,
            "contract": CONTRACT_10T,
            "axiom": AXIOM,
            "binary": str(binary),
            "returncode": proc.returncode,
            "stderr": (proc.stderr or "")[-400:],
            "elapsed_ms": elapsed_ms,
            "constitutional": dict(CONSTITUTIONAL),
        }

    parsed = json.loads(proc.stdout)
    rungs = parsed.get("rungs", [])
    rungs_ok = bool(rungs) and all(
        r.get("status") == "PASS"
        and r.get("dense_oracle", {}).get("passed") is True
        and r.get("aags_loop", {}).get("passed") is True
        and r.get("aags_loop", {}).get("l0_zero_drift_ok") is True
        and r.get("aags_loop", {}).get("poison_blocked_ok") is True
        and r.get("aags_loop", {}).get("crc32c_tamper_rejected") is True
        for r in rungs
    )
    f19_ok = parsed.get("counterexample_f19", {}).get("confirmed") is True
    ok = bool(parsed.get("all_passed") is True and rungs_ok and f19_ok)

    digest_src = json.dumps(parsed, sort_keys=True, separators=(",", ":")).encode("utf-8")
    receipt_sha384 = hashlib.sha384(digest_src).hexdigest()

    result: dict[str, Any] = {
        "ok": ok,
        "contract": CONTRACT_10T,
        "axiom": AXIOM,
        "binary": str(binary),
        "rung_requested": rung_norm,
        "sweep_requested": sweep_clamped,
        "threads_requested": threads_clamped,
        "elapsed_ms": elapsed_ms,
        "isa_backend": parsed.get("isa_backend"),
        "crc_backend": parsed.get("crc_backend"),
        "rungs": rungs,
        "counterexample_f19": parsed.get("counterexample_f19"),
        "shannon_honest_note": (
            "10,000,000,000,000 (10T) is exact compositional Product-Key Kronecker + Rank-8 + CSK4 "
            "virtual operator capacity backed by 58,628,000 physical FP32 parameters (223.65 MiB) "
            "in RAM (170,566.96x algebraic compression). Unstructured dense 10T weights cannot fit "
            "in 30 GiB RAM by Shannon's bound (Theorem B37), and unstructured isotropic noise hits "
            "the Van Loan-Pitsianis residual floor (Counterexample F19 / Theorem B39)."
        ),
        "receipt_sha384": receipt_sha384,
        "constitutional": dict(CONSTITUTIONAL),
    }
    try:
        RECEIPT_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        RECEIPT_CACHE_PATH.write_text(json.dumps(result, indent=2), encoding="utf-8")
    except OSError:
        pass
    return result


def verify_isa_parity(*, sweep: int = 512, threads: int = 4) -> dict[str, Any]:
    """Verify AVX-512F + SSE4.2 hw CRC-32C matches ISO C99 scalar + LUT CRC-32C bit-exactly."""
    avx = run_10t_engine(rung="1B", sweep=sweep, threads=threads, scalar=False)
    sca = run_10t_engine(rung="1B", sweep=sweep, threads=threads, scalar=True)
    if not (avx.get("ok") and sca.get("ok")):
        return {
            "ok": False,
            "avx_ok": bool(avx.get("ok")),
            "scalar_ok": bool(sca.get("ok")),
            "crc_bit_exact": False,
        }
    crc_avx = avx["rungs"][0]["sweep"]["digest_crc32c"]
    crc_sca = sca["rungs"][0]["sweep"]["digest_crc32c"]
    return {
        "ok": crc_avx == crc_sca,
        "crc_bit_exact": crc_avx == crc_sca,
        "avx_backend": avx.get("isa_backend"),
        "avx_crc_backend": avx.get("crc_backend"),
        "scalar_backend": sca.get("isa_backend"),
        "scalar_crc_backend": sca.get("crc_backend"),
        "digest_avx": crc_avx,
        "digest_scalar": crc_sca,
    }


def build_scale10t_status() -> dict[str, Any]:
    """Fast 0-token status snapshot for CLI (`zoe check`) and Desktop `:8770`."""
    avx_bin = locate_10t_binary(scalar=False)
    sca_bin = locate_10t_binary(scalar=True)
    cached: dict[str, Any] | None = None
    if RECEIPT_CACHE_PATH.is_file():
        try:
            cached = json.loads(RECEIPT_CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cached = None

    rung_specs = [
        {"rung": "rung1_1B", "experts": 1_000, "d_out": 1_000, "d_in": 1_000,
         "virtual_params": 1_000_000_000, "physical_params": 589_160, "compression_x": 1697.33},
        {"rung": "rung2_1T", "experts": 100_000, "d_out": 2_500, "d_in": 4_000,
         "virtual_params": 1_000_000_000_000, "physical_params": 19_841_600, "compression_x": 50399.16},
        {"rung": "rung3_10T", "experts": 1_000_000, "d_out": 2_500, "d_in": 4_000,
         "virtual_params": 10_000_000_000_000, "physical_params": 58_628_000, "compression_x": 170566.96},
    ]

    return {
        "ok": avx_bin is not None,
        "contract": CONTRACT_10T,
        "axiom": AXIOM,
        "avx512_binary_ready": avx_bin is not None,
        "avx512_binary_path": str(avx_bin) if avx_bin else None,
        "scalar_binary_ready": sca_bin is not None,
        "scalar_binary_path": str(sca_bin) if sca_bin else None,
        "sympy_proof_path": str(SYMPY_10T_PROOF) if SYMPY_10T_PROOF.is_file() else None,
        "theorems": ["B37", "B38", "B39", "B40"],
        "counterexample_logged": "F19",
        "ladder_specs": rung_specs,
        "last_sealed_receipt": (
            {
                "ok": cached.get("ok"),
                "rung_requested": cached.get("rung_requested"),
                "isa_backend": cached.get("isa_backend"),
                "crc_backend": cached.get("crc_backend"),
                "receipt_sha384": str(cached.get("receipt_sha384", ""))[:32],
                "rungs_count": len(cached.get("rungs", [])),
                "max_virtual_params": max(
                    (int(r.get("virtual_params", 0)) for r in cached.get("rungs", [])),
                    default=0,
                ),
            }
            if isinstance(cached, dict)
            else None
        ),
        "constitutional": dict(CONSTITUTIONAL),
    }
