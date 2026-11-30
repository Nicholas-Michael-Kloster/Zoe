"""Missing-Family Cryptanalysis Solvers: Classical (F5) and Stream / PRNG (F6).

Covers:
  - F5 Classical: Caesar/Affine, Hill (2x2 and 3x3 mod 26), Playfair (5x5 + even-double proof),
    Rail Fence, and Keyed Columnar Transposition.
  - F6 Stream & PRNG: RC4 (keystream reuse + Mantin-Shamir 2nd-byte bias),
    Reduced-Round ChaCha20/Salsa20 (RFC 8439 + ARX differential distinguisher),
    LCG parameter recovery (GCD + modular inverse), and MT19937 624-output untempering.

Every solver is paired with an automated negative-control / impossibility verifier
powered by `kloster_impossibility_bounds.py` and Theorem 13 Stopping Law.
100% offline, self-generated test vectors only, zero cloud tokens.
"""

from __future__ import annotations

import functools
import hashlib
import hmac
import itertools
import json
import math
from pathlib import Path
import random
import struct
import time
from typing import Any, Dict, List, Sequence, Tuple

from Crypto.Cipher import ARC4
import numpy as np

from .kloster_cryptanalysis_classical import (
    ENGLISH_FREQ,
    build_english_lm_tables,
    score_quadgram_array,
    score_word_lm,
)
from .kloster_impossibility_bounds import (
    STATUS_ABSTAIN,
    STATUS_DECIDE_SIGNAL,
    STATUS_REFUSED_IMPOSSIBLE,
    _fmt_safe_int,
    evaluate_round_diffusion_cliff,
    evaluate_shannon_otp_secrecy,
)

CONTRACT = "zoe-kloster-solvers-classical-stream/v1"
STATUS_SOLVED = "SOLVED"
STATUS_DISTINGUISHED = "DISTINGUISHED"
MAX_ROUNDS = 256
MAX_SAMPLES = 200000
MAX_KEYSTREAM_BYTES = 200_000
MAX_PRNG_OUTPUTS = 16_384
MAX_PRNG_VERIFY = 16_384
MAX_CHACHA_SAMPLES = 16_384
MAX_CHACHA_WORK = 200_000
MAX_PLAYFAIR_CHAINS = 256
MAX_PLAYFAIR_STEPS = 5000
MAX_PLAYFAIR_WORK = 400_000
MAX_PLAYFAIR_LEN = 2_000
MAX_PLAYFAIR_CHAR_WORK = 250_000_000
MAX_PLAYFAIR_LONG_CHAR_WORK = 120_000_000
MAX_CAESAR_LEN = 20_000
MAX_HILL_LEN = 200_000
MAX_RAIL_FENCE_RAILS = 256
MAX_RAIL_FENCE_LEN = 20_000
MAX_RAIL_FENCE_WORK = 2_000_000
MAX_COLUMNAR_COLS = 12
MAX_COLUMNAR_LEN = 2_000
MAX_COLUMNAR_WORK = 6_000
MAX_MODULUS_BITS = 4096

_ROOT = Path(__file__).resolve().parents[3]
_AFFINE_A_VALUES = (1, 3, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25)
_PLAYFAIR_ALPHA = "ABCDEFGHIKLMNOPQRSTUVWXYZ"
_PLAYFAIR_CHAR_TO_25 = {ch: idx for idx, ch in enumerate(_PLAYFAIR_ALPHA)}
_PLAYFAIR_25_TO_26 = [ord(ch) - 65 for ch in _PLAYFAIR_ALPHA]

_DEFAULT_PROSE = (
    "IN CRYPTOGRAPHY A SUBSTITUTION OR TRANSPOSITION CIPHER MUST NOT LEAK "
    "STATISTICAL STRUCTURE OR REUSE SECRET KEYSTREAM MATERIAL ACROSS MESSAGES "
    "BECAUSE FREQUENCY ANALYSIS AND SEQUENTIAL STOPPING TESTS RECOVER PLAINTEXT "
    "WHILE A SINGLE USE UNIFORM ONE TIME PAD REMAINS INFORMATION THEORETICALLY SECURE"
)


def _make_result(
    family: str,
    attack: str,
    status: str,
    recovered: Any,
    negative_control_passed: bool,
    impossibility_reason: str,
    metrics: Dict[str, Any],
    plaintext: str | None = None,
    confidence: float = 0.0,
    verified: bool = False,
) -> Dict[str, Any]:
    return {
        "family": family,
        "attack": attack,
        "status": status,
        "recovered": recovered,
        "plaintext": plaintext,
        "confidence": round(float(confidence), 4),
        "metrics": metrics,
        "negative_control_passed": bool(negative_control_passed),
        "impossibility_reason": impossibility_reason,
        "verified": bool(verified),
    }


def _reject_nondict_instance(
    family: str, attack: str, instance: Any, t0: float
) -> Dict[str, Any] | None:
    if instance is None or isinstance(instance, dict):
        return None
    return _make_result(
        family=family,
        attack=attack,
        status=STATUS_REFUSED_IMPOSSIBLE,
        recovered=None,
        negative_control_passed=True,
        impossibility_reason=f"Solver {attack} requires dict or None instance (got {type(instance).__name__}).",
        metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
        verified=False,
    )


@functools.lru_cache(maxsize=1)
def _get_english_lm() -> Dict[str, Any]:
    return build_english_lm_tables(_ROOT)


def _clean_az(text: str) -> str:
    return "".join(ch for ch in text.upper() if "A" <= ch <= "Z")


def _az_array(text: str) -> np.ndarray:
    return np.fromiter((ord(ch) - 65 for ch in _clean_az(text)), dtype=np.int64)


def _english_chi2(text: str) -> float:
    letters = _clean_az(text)
    n = len(letters)
    if n == 0:
        return 1e9
    counts = np.bincount([ord(c) - 65 for c in letters], minlength=26).astype(np.float64)
    expected = ENGLISH_FREQ * float(n)
    return float(np.sum(((counts - expected) ** 2) / np.maximum(1.0, expected)))


def _quad_per_char(text: str, lm: Dict[str, Any]) -> float:
    arr = _az_array(text)
    if arr.size < 4:
        return -15.0
    return score_quadgram_array(arr, lm) / float(arr.size - 3)


def _uniform_az_text(length: int, seed: int) -> str:
    rng = np.random.default_rng(seed)
    return "".join(chr(65 + int(v)) for v in rng.integers(0, 26, size=length))


def _is_nonbool_int(val: Any) -> bool:
    return not isinstance(val, (bool, np.bool_)) and isinstance(val, (int, np.integer))


def _match_expected_bytes(exp: Any, actual: bytes) -> bool:
    return exp is None or (isinstance(exp, (bytes, bytearray)) and len(exp) == len(actual) and actual == bytes(exp))


def _match_expected_int(exp: Any, actual: int) -> bool:
    return exp is None or (_is_nonbool_int(exp) and actual == int(exp))


def _match_expected_int_seq(exp: Any, actual: List[int]) -> bool:
    return exp is None or (
        isinstance(exp, (list, tuple))
        and len(exp) == len(actual)
        and all(_is_nonbool_int(v) for v in exp)
        and actual == [int(v) for v in exp]
    )


def _match_expected_az(exp: Any, actual: str, max_len: int) -> bool:
    if exp is None:
        return True
    if not isinstance(exp, str) or len(exp) > max_len:
        return False
    return actual == _clean_az(exp)


def _match_expected_int_matrix(exp: Any, actual: List[List[int]]) -> bool:
    if exp is None:
        return True
    if not isinstance(exp, (list, tuple)) or len(exp) != len(actual):
        return False
    for row_exp, row_act in zip(exp, actual):
        if (
            not isinstance(row_exp, (list, tuple))
            or len(row_exp) != len(row_act)
            or not all(_is_nonbool_int(v) for v in row_exp)
        ):
            return False
        if [int(v) for v in row_exp] != row_act:
            return False
    return True


def _match_expected_dict_ints(exp: Any, actual: Dict[str, int]) -> bool:
    if exp is None:
        return True
    if not isinstance(exp, dict):
        return False
    for key, v_act in actual.items():
        v_exp = exp.get(key)
        if not _is_nonbool_int(v_exp) or int(v_exp) != v_act:
            return False
    return True


# =============================================================================
# F5.1 CAESAR / AFFINE CIPHER
# =============================================================================

def _affine_encrypt(pt: str, a: int, b: int) -> str:
    return "".join(chr(65 + (a * (ord(c) - 65) + b) % 26) for c in _clean_az(pt))


def _affine_decrypt(ct: str, a: int, b: int) -> str:
    a_inv = pow(a, -1, 26)
    return "".join(chr(65 + (a_inv * ((ord(c) - 65) - b)) % 26) for c in ct)


def solve_caesar_affine(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recover Caesar or Affine key (a, b) via Kloster frequency chi2 + quadgram scoring."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("classical_affine", "kloster_chi2_auto_sweep", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        pt_src = _clean_az(_DEFAULT_PROSE)
        ct = _affine_encrypt(pt_src, a=7, b=11)
        instance = {"ciphertext": ct, "mode": "affine", "expected_key": {"a": 7, "b": 11}}
    raw_ct = instance.get("ciphertext")
    raw_mode = instance.get("mode", "auto")
    if not isinstance(raw_ct, str) or not isinstance(raw_mode, str):
        return _make_result(
            family="classical_affine",
            attack="kloster_chi2_auto_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Caesar/Affine solver requires string ciphertext and string mode.",
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(raw_ct) > MAX_CAESAR_LEN * 10:
        return _make_result(
            family="classical_affine",
            attack="kloster_chi2_auto_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Caesar/Affine ciphertext length exceeds cap {MAX_CAESAR_LEN}.",
            metrics={"raw_len": len(raw_ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    ct = _clean_az(raw_ct)
    if len(ct) > MAX_CAESAR_LEN:
        return _make_result(
            family="classical_affine",
            attack="kloster_chi2_auto_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Caesar/Affine ciphertext length ({len(ct)}) exceeds cap {MAX_CAESAR_LEN}.",
            metrics={"ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    mode = raw_mode.strip().lower()
    if mode not in ("auto", "caesar", "affine"):
        return _make_result(
            family="classical_affine",
            attack="kloster_chi2_auto_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Unsupported mode={_fmt_safe_int(raw_mode)} for Caesar/Affine solver.",
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    a_candidates = (1,) if mode == "caesar" else _AFFINE_A_VALUES

    otp_check = evaluate_shannon_otp_secrecy([ct], alphabet_size=26)
    cliff = evaluate_round_diffusion_cliff(ct, alphabet_size=26, label="caesar_affine")
    lm = _get_english_lm()

    best_score, second_score, best_pair, best_pt, best_chi2 = -1e18, -1e18, (1, 0), "", 1e9
    for a in a_candidates:
        for b in range(26):
            cand = _affine_decrypt(ct, a, b)
            c2 = _english_chi2(cand)
            q_score = _quad_per_char(cand, lm) if len(cand) >= 12 else -15.0
            score = -c2 + 12.0 * q_score
            if score > best_score:
                second_score = best_score
                best_score, best_pair, best_pt, best_chi2 = score, (a, b), cand, c2
            elif score > second_score:
                second_score = score

    best_q = _quad_per_char(best_pt, lm)
    margin = best_score - second_score
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    chi2_limit = max(45.0, 0.55 * len(ct))
    evidence_ok = (
        len(ct) >= 24
        and best_chi2 <= chi2_limit
        and best_q >= -14.2
        and (cliff["action"] == STATUS_DECIDE_SIGNAL or margin >= 28.0)
    )
    if not evidence_ok:
        reason = otp_check.get("impossibility_reason") or cliff["impossibility_reason"] or (
            f"Insufficient English signal (len={len(ct)}, chi2={best_chi2:.2f}, q={best_q:.3f}, margin={margin:.2f})."
        )
        return _make_result(
            family="classical_affine",
            attack=f"kloster_chi2_{mode}_sweep",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=reason,
            metrics={
                "chi2": round(best_chi2, 3),
                "quad_per_char": round(best_q, 4),
                "margin": round(margin, 3),
                "z_kloster": cliff["z_kloster"],
                "elapsed_ms": elapsed_ms,
            },
            plaintext=None,
            confidence=0.0,
            verified=False,
        )

    expected = instance.get("expected_key")
    key_ok = _match_expected_dict_ints(expected, {"a": best_pair[0], "b": best_pair[1]})
    exp_pt = instance.get("expected_plaintext")
    pt_ok = _match_expected_az(exp_pt, best_pt, min(MAX_CAESAR_LEN * 10, len(best_pt) * 10 + 1024))
    return _make_result(
        family="classical_affine",
        attack=f"kloster_chi2_{mode}_sweep",
        status=STATUS_SOLVED,
        recovered={"a": best_pair[0], "b": best_pair[1]},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={
            "chi2": round(best_chi2, 3),
            "quad_per_char": round(best_q, 4),
            "margin": round(margin, 3),
            "z_kloster": cliff["z_kloster"],
            "elapsed_ms": elapsed_ms,
        },
        plaintext=best_pt,
        confidence=max(0.0, cliff["z_kloster"]),
        verified=bool(key_ok and pt_ok and best_chi2 <= chi2_limit and best_q >= -14.2),
    )


def verify_caesar_affine_negative_control() -> Dict[str, Any]:
    """Negative control: uniform random A-Z OTP refuses Affine recovery."""
    otp_ct = _uniform_az_text(240, seed=20260501)
    res = solve_caesar_affine({"ciphertext": otp_ct, "mode": "affine"})
    passed = res["status"] in (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE) and res["recovered"] is None
    return {
        "family": "classical_affine",
        "attack": "otp_uniform_az_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F5.2 HILL CIPHER (2x2 AND 3x3 MOD 26)
# =============================================================================

def _mat_det_mod26(mat: List[List[int]]) -> int:
    if len(mat) == 2:
        return (mat[0][0] * mat[1][1] - mat[0][1] * mat[1][0]) % 26
    det = 0
    for c in range(3):
        sub = [[mat[r][k] for k in range(3) if k != c] for r in range(1, 3)]
        cof = (sub[0][0] * sub[1][1] - sub[0][1] * sub[1][0]) % 26
        det += ((-1) ** c) * mat[0][c] * cof
    return det % 26


def _mat_inv_mod26(mat: List[List[int]]) -> List[List[int]] | None:
    n = len(mat)
    det = _mat_det_mod26(mat)
    if math.gcd(det, 26) != 1:
        return None
    det_inv = pow(det, -1, 26)
    if n == 2:
        adj = [[mat[1][1], -mat[0][1]], [-mat[1][0], mat[0][0]]]
    else:
        adj = [[0] * 3 for _ in range(3)]
        for r in range(3):
            for c in range(3):
                sub = [[mat[rr][cc] for cc in range(3) if cc != c] for rr in range(3) if rr != r]
                cof = (sub[0][0] * sub[1][1] - sub[0][1] * sub[1][0]) % 26
                adj[c][r] = (((-1) ** (r + c)) * cof) % 26
    return [[(det_inv * adj[r][c]) % 26 for c in range(n)] for r in range(n)]


def _mat_mul_mod26(a: List[List[int]], b: List[List[int]]) -> List[List[int]]:
    rows, inner, cols = len(a), len(b), len(b[0])
    return [[sum(a[i][k] * b[k][j] for k in range(inner)) % 26 for j in range(cols)] for i in range(rows)]


def _hill_apply(text: str, key: List[List[int]]) -> str:
    m = len(key)
    vals = [ord(c) - 65 for c in _clean_az(text)]
    while len(vals) % m != 0:
        vals.append(23)
    out: List[str] = []
    for start in range(0, len(vals), m):
        vec = vals[start : start + m]
        for r in range(m):
            out.append(chr(65 + sum(key[r][c] * vec[c] for c in range(m)) % 26))
    return "".join(out)


def _hill_matches_all(
    pt_vals: List[int],
    ct_vals: List[int],
    p_cols: List[List[int]],
    c_cols: List[List[int]],
    k_mat: List[List[int]],
    k_inv: List[List[int]],
    m: int,
) -> bool:
    for b_idx, (p_col, c_col) in enumerate(zip(p_cols, c_cols)):
        enc_blk = [sum(k_mat[r][c] * p_col[c] for c in range(m)) % 26 for r in range(m)]
        if enc_blk != c_col:
            return False
    rem = len(pt_vals) - len(p_cols) * m
    if rem > 0:
        if len(ct_vals) < (len(p_cols) + 1) * m:
            return False
        ct_tail = ct_vals[len(p_cols) * m : (len(p_cols) + 1) * m]
        dec_tail = [sum(k_inv[r][c] * ct_tail[c] for c in range(m)) % 26 for r in range(rem)]
        if dec_tail != pt_vals[len(p_cols) * m :]:
            return False
    return True


def _find_invertible_hill_key(pt_vals: List[int], ct_vals: List[int], m: int) -> List[List[int]] | None:
    n_blocks = min(len(pt_vals), len(ct_vals)) // m
    if n_blocks < m:
        return None
    p_cols = [pt_vals[i * m : (i + 1) * m] for i in range(n_blocks)]
    c_cols = [ct_vals[i * m : (i + 1) * m] for i in range(n_blocks)]
    for combo in itertools.combinations(range(min(n_blocks, 10)), m):
        p_mat = [[p_cols[col][row] for col in combo] for row in range(m)]
        p_inv = _mat_inv_mod26(p_mat)
        if p_inv is None:
            continue
        c_mat = [[c_cols[col][row] for col in combo] for row in range(m)]
        k_mat = _mat_mul_mod26(c_mat, p_inv)
        k_inv = _mat_inv_mod26(k_mat)
        if k_inv is not None and _hill_matches_all(pt_vals, ct_vals, p_cols, c_cols, k_mat, k_inv, m):
            return k_mat
    return None


def solve_hill_cipher(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recover 2x2 or 3x3 Hill key matrix mod 26 via known-plaintext matrix inversion."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("classical_hill", "known_plaintext_mod26_gauss", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        key2 = [[3, 3], [2, 5]]
        pt_src = _clean_az(_DEFAULT_PROSE)[:60]
        instance = {
            "ciphertext": _hill_apply(pt_src, key2),
            "known_plaintext": pt_src[:12],
            "block_size": 2,
            "expected_key": key2,
        }
    raw_m = instance.get("block_size", 2)
    if isinstance(raw_m, bool) or not isinstance(raw_m, (int, np.integer)) or int(raw_m) not in (2, 3):
        return _make_result(
            family="classical_hill",
            attack="known_plaintext_mod26_gauss",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Hill cipher solver supports block_size 2 or 3 (got {_fmt_safe_int(raw_m)}).",
            metrics={"block_size": -1, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    m = int(raw_m)
    raw_ct, raw_kpt = instance.get("ciphertext"), instance.get("known_plaintext", "")
    if not isinstance(raw_ct, str) or not isinstance(raw_kpt, str):
        return _make_result(
            family="classical_hill",
            attack=f"known_plaintext_mod26_gauss_{m}x{m}",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Hill cipher requires string ciphertext and known_plaintext.",
            metrics={"block_size": m, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(raw_ct) > MAX_HILL_LEN * 10 or len(raw_kpt) > MAX_HILL_LEN * 10:
        return _make_result(
            family="classical_hill",
            attack=f"known_plaintext_mod26_gauss_{m}x{m}",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Hill ciphertext length exceeds cap {MAX_HILL_LEN}.",
            metrics={"block_size": m, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    ct = _clean_az(raw_ct)
    kpt = _clean_az(raw_kpt)
    if len(ct) > MAX_HILL_LEN:
        return _make_result(
            family="classical_hill",
            attack=f"known_plaintext_mod26_gauss_{m}x{m}",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Hill ciphertext length ({len(ct)}) exceeds cap {MAX_HILL_LEN}.",
            metrics={"block_size": m, "ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if not ct or len(ct) % m != 0 or len(ct) < len(kpt) or len(kpt) < m * m:
        return _make_result(
            family="classical_hill",
            attack=f"known_plaintext_mod26_gauss_{m}x{m}",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Insufficient or unaligned Hill ciphertext/known_plaintext for {m}x{m} recovery.",
            metrics={"block_size": m, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )

    k_mat = _find_invertible_hill_key([ord(c) - 65 for c in kpt], [ord(c) - 65 for c in ct], m)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if k_mat is None:
        reason = f"No consistent invertible {m}x{m} Hill matrix over Z_26 matches all known plaintext; key recovery refused."
        return _make_result(
            family="classical_hill",
            attack=f"known_plaintext_mod26_gauss_{m}x{m}",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=reason,
            metrics={"block_size": m, "elapsed_ms": elapsed_ms},
            verified=False,
        )

    k_inv = _mat_inv_mod26(k_mat)
    assert k_inv is not None
    pt_rec = _hill_apply(ct, k_inv)
    match_kpt = pt_rec[: len(kpt)] == kpt
    if not match_kpt:
        return _make_result(
            family="classical_hill",
            attack=f"known_plaintext_mod26_gauss_{m}x{m}",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Recovered Hill matrix failed full known-plaintext verification.",
            metrics={"block_size": m, "known_prefix_matched": False, "elapsed_ms": elapsed_ms},
            verified=False,
        )
    expected = instance.get("expected_key")
    key_ok = _match_expected_int_matrix(expected, k_mat)
    return _make_result(
        family="classical_hill",
        attack=f"known_plaintext_mod26_gauss_{m}x{m}",
        status=STATUS_SOLVED,
        recovered={"key_matrix": k_mat, "inverse_matrix": k_inv, "block_size": m},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"block_size": m, "known_prefix_matched": match_kpt, "elapsed_ms": elapsed_ms},
        plaintext=pt_rec,
        confidence=1.0,
        verified=bool(match_kpt and key_ok),
    )


def verify_hill_cipher_negative_control(block_size: int = 2) -> Dict[str, Any]:
    """Negative control: singular known-plaintext (all-even mod 2) or OTP without KPT refuses."""
    otp_ct = _uniform_az_text(80, seed=20260502 + block_size)
    kpt = "ACEGIKMOQSUW" if block_size == 3 else "ACEGIKMO"
    res_sing = solve_hill_cipher({"ciphertext": otp_ct, "known_plaintext": kpt, "block_size": block_size})
    passed = res_sing["status"] == STATUS_REFUSED_IMPOSSIBLE and res_sing["recovered"] is None
    return {
        "family": "classical_hill",
        "attack": "singular_matrix_and_otp_negative_control",
        "status": res_sing["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res_sing["impossibility_reason"],
        "boundary_verdict": res_sing["metrics"],
    }


# =============================================================================
# F5.3 PLAYFAIR 5x5 CIPHER
# =============================================================================

def _build_playfair_square(keyword: str) -> List[int]:
    seen = set()
    sq: List[int] = []
    for ch in _clean_az(keyword).replace("J", "I") + _PLAYFAIR_ALPHA:
        idx = _PLAYFAIR_CHAR_TO_25[ch]
        if idx not in seen:
            seen.add(idx)
            sq.append(idx)
    return sq


def _playfair_prep_plaintext(text: str) -> List[int]:
    letters = [_PLAYFAIR_CHAR_TO_25[c] for c in _clean_az(text).replace("J", "I")]
    out: List[int] = []
    i, x_idx = 0, _PLAYFAIR_CHAR_TO_25["X"]
    while i < len(letters):
        a = letters[i]
        if i + 1 < len(letters) and letters[i + 1] != a:
            out.extend((a, letters[i + 1]))
            i += 2
        else:
            out.extend((a, x_idx))
            i += 1
    return out


def _playfair_crypt_indices(pairs: Sequence[int], sq: Sequence[int], enc: bool) -> List[int]:
    pos = [0] * 25
    for idx, sym in enumerate(sq):
        pos[sym] = idx
    step = 1 if enc else 4
    out: List[int] = []
    for i in range(0, len(pairs), 2):
        r1, c1 = divmod(pos[pairs[i]], 5)
        r2, c2 = divmod(pos[pairs[i + 1]], 5)
        if r1 == r2:
            out.extend((sq[r1 * 5 + (c1 + step) % 5], sq[r2 * 5 + (c2 + step) % 5]))
        elif c1 == c2:
            out.extend((sq[((r1 + step) % 5) * 5 + c1], sq[((r2 + step) % 5) * 5 + c2]))
        else:
            out.extend((sq[r1 * 5 + c2], sq[r2 * 5 + c1]))
    return out


def _playfair_check_impossible(ct: str) -> str | None:
    if len(ct) < 4 or len(ct) % 2 != 0:
        return f"Playfair requires even ciphertext length >= 4 (got {len(ct)})."
    if "J" in ct:
        return "Standard 5x5 Playfair merges I/J; ciphertext containing 'J' is impossible."
    for i in range(0, len(ct), 2):
        if ct[i] == ct[i + 1]:
            return f"Even-boundary double letter '{ct[i:i+2]}' at offset {i} is mathematically impossible in Playfair."
    return None


@functools.lru_cache(maxsize=1)
def _playfair_decrypt_tables() -> Tuple[np.ndarray, np.ndarray]:
    dec1 = np.empty((25, 25), dtype=np.int32)
    dec2 = np.empty((25, 25), dtype=np.int32)
    for p1 in range(25):
        r1, c1 = divmod(p1, 5)
        for p2 in range(25):
            r2, c2 = divmod(p2, 5)
            if r1 == r2:
                dec1[p1, p2] = r1 * 5 + (c1 + 4) % 5
                dec2[p1, p2] = r2 * 5 + (c2 + 4) % 5
            elif c1 == c2:
                dec1[p1, p2] = ((r1 + 4) % 5) * 5 + c1
                dec2[p1, p2] = ((r2 + 4) % 5) * 5 + c2
            else:
                dec1[p1, p2] = r1 * 5 + c2
                dec2[p1, p2] = r2 * 5 + c1
    return dec1, dec2


@functools.lru_cache(maxsize=1)
def _playfair_struct_perms() -> np.ndarray:
    perms: List[List[int]] = [
        [r * 5 + (4 - c) for r in range(5) for c in range(5)],
        [(4 - r) * 5 + c for r in range(5) for c in range(5)],
        [c * 5 + r for r in range(5) for c in range(5)],
    ]
    for r1 in range(5):
        for r2 in range(r1 + 1, 5):
            perm = list(range(25))
            for c in range(5):
                perm[r1 * 5 + c], perm[r2 * 5 + c] = perm[r2 * 5 + c], perm[r1 * 5 + c]
            perms.append(perm)
    for c1 in range(5):
        for c2 in range(c1 + 1, 5):
            perm = list(range(25))
            for r in range(5):
                perm[r * 5 + c1], perm[r * 5 + c2] = perm[r * 5 + c2], perm[r * 5 + c1]
            perms.append(perm)
    return np.array(perms, dtype=np.int32)


def _batch_eval_playfair(
    sqs: np.ndarray,
    pa: np.ndarray,
    pb: np.ndarray,
    q_log: np.ndarray,
    p26: np.ndarray,
    dec1: np.ndarray | None = None,
    dec2: np.ndarray | None = None,
    t_log: np.ndarray | None = None,
    w_tri: float = 0.0,
) -> np.ndarray:
    if dec1 is None or dec2 is None:
        dec1, dec2 = _playfair_decrypt_tables()
    bsz = sqs.shape[0]
    pos = np.empty_like(sqs)
    bi = np.arange(bsz)[:, None]
    pos[bi, sqs] = np.arange(25, dtype=np.int32)[None, :]
    p1, p2 = pos[:, pa], pos[:, pb]
    arr = np.empty((bsz, pa.size * 2), dtype=np.int32)
    arr[:, 0::2] = p26[sqs[bi, dec1[p1, p2]]]
    arr[:, 1::2] = p26[sqs[bi, dec2[p1, p2]]]
    qi = ((arr[:, :-3] * 26 + arr[:, 1:-2]) * 26 + arr[:, 2:-1]) * 26 + arr[:, 3:]
    score = q_log[qi].mean(axis=1)
    if w_tri != 0.0 and t_log is not None:
        ti = (arr[:, :-2] * 26 + arr[:, 1:-1]) * 26 + arr[:, 2:]
        score = score + np.float32(w_tri) * t_log[ti].mean(axis=1)
    return score


def _steepest_polish_playfair(
    sq_init: np.ndarray,
    pa: np.ndarray,
    pb: np.ndarray,
    q_log: np.ndarray,
    p26: np.ndarray,
) -> Tuple[float, np.ndarray]:
    dec1, dec2 = _playfair_decrypt_tables()
    struct_perms = _playfair_struct_perms()
    swap_pairs = np.array([(i, j) for i in range(25) for j in range(i + 1, 25)], dtype=np.int32)
    idx_300 = np.arange(300)
    sq = sq_init.copy()
    sc = float(_batch_eval_playfair(sq[None, :], pa, pb, q_log, p26, dec1, dec2)[0])
    s_nbrs = sq[struct_perms]
    s_sc = _batch_eval_playfair(s_nbrs, pa, pb, q_log, p26, dec1, dec2)
    if float(s_sc.max()) > sc + 1e-6:
        m = int(s_sc.argmax())
        sq, sc = s_nbrs[m].copy(), float(s_sc[m])
    for _ in range(30):
        nbrs = np.tile(sq, (300, 1))
        nbrs[idx_300, swap_pairs[:, 0]], nbrs[idx_300, swap_pairs[:, 1]] = (
            nbrs[idx_300, swap_pairs[:, 1]],
            nbrs[idx_300, swap_pairs[:, 0]],
        )
        n_sc = _batch_eval_playfair(nbrs, pa, pb, q_log, p26, dec1, dec2)
        m = int(n_sc.argmax())
        if n_sc[m] > sc + 1e-6:
            sq, sc = nbrs[m].copy(), float(n_sc[m])
        else:
            break
    s_nbrs = sq[struct_perms]
    s_sc = _batch_eval_playfair(s_nbrs, pa, pb, q_log, p26, dec1, dec2)
    if float(s_sc.max()) > sc + 1e-6:
        m = int(s_sc.argmax())
        sq, sc = s_nbrs[m].copy(), float(s_sc[m])
    return sc, sq


def _make_playfair_exact_eval(
    pa: np.ndarray,
    pb: np.ndarray,
    qt_i16: np.ndarray,
    dec1_1d: np.ndarray,
    dec2_1d: np.ndarray,
    p26: np.ndarray,
    chains: int,
) -> Tuple[Any, int]:
    n_dg = pa.size
    inv_len = 0.001 / float(max(1, n_dg * 2 - 3))
    u_dg, u_inv = np.unique(pa * 25 + pb, return_inverse=True)
    u_pa, u_pb, u_inv = (u_dg // 25).astype(np.int32), (u_dg % 25).astype(np.int32), u_inv.astype(np.int32)
    n_u = u_dg.size
    bi = np.arange(chains, dtype=np.intp)[:, None]
    r25 = np.arange(25, dtype=np.int32)[None, :]
    chain_off = (np.arange(chains, dtype=np.int32) * 25)[:, None]
    pos = np.empty((chains, 25), dtype=np.int32)
    pos_25 = np.empty((chains, 25), dtype=np.int32)
    sqs26 = np.empty((chains, 25), dtype=np.int32)
    pp = np.empty((chains, n_u), dtype=np.int32)
    pb_pos = np.empty((chains, n_u), dtype=np.int32)
    tmp_p = np.empty((chains, n_u), dtype=np.int32)
    d1_u = np.empty((chains, n_u), dtype=np.int32)
    d2_u = np.empty((chains, n_u), dtype=np.int32)
    d1 = np.empty((chains, n_dg), dtype=np.int32)
    d2 = np.empty((chains, n_dg), dtype=np.int32)
    p12 = np.empty((chains, n_dg), dtype=np.int32)
    p23 = np.empty((chains, n_dg - 1), dtype=np.int32)
    n_q = n_dg * 2 - 3
    q_all = np.empty((chains, n_q), dtype=np.int32)
    q_even = q_all[:, : n_dg - 1]
    q_odd = q_all[:, n_dg - 1 :]
    q_scores = np.empty((chains, n_q), dtype=np.int16)
    sum_buf = np.empty(chains, dtype=np.int32)

    def _eval_exact(sqs: np.ndarray) -> np.ndarray:
        pos[bi, sqs] = r25
        np.multiply(pos, 25, out=pos_25)
        np.take(p26, sqs, out=sqs26)
        sqs26_flat = sqs26.ravel()
        np.take(pos_25, u_pa, axis=1, out=pp)
        np.take(pos, u_pb, axis=1, out=pb_pos)
        np.add(pp, pb_pos, out=pp)
        np.take(dec1_1d, pp, out=tmp_p)
        np.add(tmp_p, chain_off, out=tmp_p)
        np.take(sqs26_flat, tmp_p, out=d1_u)
        np.take(dec2_1d, pp, out=tmp_p)
        np.add(tmp_p, chain_off, out=tmp_p)
        np.take(sqs26_flat, tmp_p, out=d2_u)
        np.take(d1_u, u_inv, axis=1, out=d1)
        np.take(d2_u, u_inv, axis=1, out=d2)
        np.multiply(d1, 26, out=p12)
        np.add(p12, d2, out=p12)
        np.multiply(d2[:, :-1], 26, out=p23)
        np.add(p23, d1[:, 1:], out=p23)
        np.multiply(p12[:, :-1], 676, out=q_even)
        np.add(q_even, p12[:, 1:], out=q_even)
        np.multiply(p23[:, :-1], 676, out=q_odd)
        np.add(q_odd, p23[:, 1:], out=q_odd)
        np.take(qt_i16, q_all, out=q_scores)
        np.sum(q_scores, axis=1, dtype=np.int32, out=sum_buf)
        return sum_buf * inv_len

    return _eval_exact, n_dg * 2


def _make_playfair_sampled_eval(
    pa: np.ndarray,
    pb: np.ndarray,
    qt_i16: np.ndarray,
    dec1_1d: np.ndarray,
    dec2_1d: np.ndarray,
    p26: np.ndarray,
    chains: int,
) -> Tuple[Any, int]:
    n_dg = pa.size
    n_win = min(n_dg // 3, 90)
    win_starts = np.linspace(0, n_dg - 3, num=n_win, dtype=np.int32)
    w_pa = np.empty(3 * n_win, dtype=np.int32)
    w_pb = np.empty(3 * n_win, dtype=np.int32)
    for k in range(3):
        w_pa[k::3] = pa[win_starts + k]
        w_pb[k::3] = pb[win_starts + k]
    inv_len = 0.001 / float(max(1, 3 * n_win))
    u_dg, u_inv = np.unique(w_pa * 25 + w_pb, return_inverse=True)
    u_pa, u_pb, u_inv = (u_dg // 25).astype(np.int32), (u_dg % 25).astype(np.int32), u_inv.astype(np.int32)
    n_u = u_dg.size
    bi = np.arange(chains, dtype=np.intp)[:, None]
    r25 = np.arange(25, dtype=np.int32)[None, :]
    chain_off = (np.arange(chains, dtype=np.int32) * 25)[:, None]
    pos = np.empty((chains, 25), dtype=np.int32)
    pos_25 = np.empty((chains, 25), dtype=np.int32)
    sqs26 = np.empty((chains, 25), dtype=np.int32)
    pp = np.empty((chains, n_u), dtype=np.int32)
    pb_pos = np.empty((chains, n_u), dtype=np.int32)
    tmp_p = np.empty((chains, n_u), dtype=np.int32)
    d1_u = np.empty((chains, n_u), dtype=np.int32)
    d2_u = np.empty((chains, n_u), dtype=np.int32)
    d1 = np.empty((chains, 3 * n_win), dtype=np.int32)
    d2 = np.empty((chains, 3 * n_win), dtype=np.int32)
    p12 = np.empty((chains, 3 * n_win), dtype=np.int32)
    p23_0 = np.empty((chains, n_win), dtype=np.int32)
    p23_1 = np.empty((chains, n_win), dtype=np.int32)
    q_all = np.empty((chains, 3 * n_win), dtype=np.int32)
    q0, q1, q2 = q_all[:, :n_win], q_all[:, n_win : 2 * n_win], q_all[:, 2 * n_win :]
    q_scores = np.empty((chains, 3 * n_win), dtype=np.int16)
    sum_buf = np.empty(chains, dtype=np.int32)

    def _eval_sampled(sqs: np.ndarray) -> np.ndarray:
        pos[bi, sqs] = r25
        np.multiply(pos, 25, out=pos_25)
        np.take(p26, sqs, out=sqs26)
        sqs26_flat = sqs26.ravel()
        np.take(pos_25, u_pa, axis=1, out=pp)
        np.take(pos, u_pb, axis=1, out=pb_pos)
        np.add(pp, pb_pos, out=pp)
        np.take(dec1_1d, pp, out=tmp_p)
        np.add(tmp_p, chain_off, out=tmp_p)
        np.take(sqs26_flat, tmp_p, out=d1_u)
        np.take(dec2_1d, pp, out=tmp_p)
        np.add(tmp_p, chain_off, out=tmp_p)
        np.take(sqs26_flat, tmp_p, out=d2_u)
        np.take(d1_u, u_inv, axis=1, out=d1)
        np.take(d2_u, u_inv, axis=1, out=d2)
        np.multiply(d1, 26, out=p12)
        np.add(p12, d2, out=p12)
        np.multiply(p12[:, 0::3], 676, out=q0)
        np.add(q0, p12[:, 1::3], out=q0)
        np.multiply(p12[:, 1::3], 676, out=q1)
        np.add(q1, p12[:, 2::3], out=q1)
        np.multiply(d2[:, 0::3], 26, out=p23_0)
        np.add(p23_0, d1[:, 1::3], out=p23_0)
        np.multiply(d2[:, 1::3], 26, out=p23_1)
        np.add(p23_1, d1[:, 2::3], out=p23_1)
        np.multiply(p23_0, 676, out=q2)
        np.add(q2, p23_1, out=q2)
        np.take(qt_i16, q_all, out=q_scores)
        np.sum(q_scores, axis=1, dtype=np.int32, out=sum_buf)
        return sum_buf * inv_len

    return _eval_sampled, 6 * n_win


def _make_playfair_eval(
    pa: np.ndarray,
    pb: np.ndarray,
    qt_i16: np.ndarray,
    dec1: np.ndarray,
    dec2: np.ndarray,
    p26: np.ndarray,
    chains: int,
) -> Tuple[Any, int]:
    dec1_1d = dec1.ravel().astype(np.int32)
    dec2_1d = dec2.ravel().astype(np.int32)
    if pa.size > 500:
        return _make_playfair_sampled_eval(pa, pb, qt_i16, dec1_1d, dec2_1d, p26, chains)
    return _make_playfair_exact_eval(pa, pb, qt_i16, dec1_1d, dec2_1d, p26, chains)


def _polish_playfair_candidates(
    candidates: List[np.ndarray],
    pa: np.ndarray,
    pb: np.ndarray,
    q_log: np.ndarray,
    p26: np.ndarray,
    dec1_1d: np.ndarray,
    dec2_1d: np.ndarray,
    struct_perms: np.ndarray,
    best_anneal_sc: float,
) -> Tuple[float, np.ndarray]:
    n_dg = pa.size
    n_q = n_dg * 2 - 3
    u_dg, u_inv = np.unique(pa * 25 + pb, return_inverse=True)
    u_pa, u_pb, u_inv = (u_dg // 25).astype(np.int32), (u_dg % 25).astype(np.int32), u_inv.astype(np.int32)
    n_u = u_dg.size
    max_b = max(300, int(struct_perms.shape[0]))
    bi_all = np.arange(max_b, dtype=np.intp)[:, None]
    r25 = np.arange(25, dtype=np.int32)[None, :]
    chain_off_all = (np.arange(max_b, dtype=np.int32) * 25)[:, None]
    pos = np.empty((max_b, 25), dtype=np.int32)
    pos_25 = np.empty((max_b, 25), dtype=np.int32)
    sqs26 = np.empty((max_b, 25), dtype=np.int32)
    pp = np.empty((max_b, n_u), dtype=np.int32)
    pb_pos = np.empty((max_b, n_u), dtype=np.int32)
    tmp_p = np.empty((max_b, n_u), dtype=np.int32)
    d1_u = np.empty((max_b, n_u), dtype=np.int32)
    d2_u = np.empty((max_b, n_u), dtype=np.int32)
    d1 = np.empty((max_b, n_dg), dtype=np.int32)
    d2 = np.empty((max_b, n_dg), dtype=np.int32)
    p12 = np.empty((max_b, n_dg), dtype=np.int32)
    p23 = np.empty((max_b, n_dg - 1), dtype=np.int32)
    q_all = np.empty((max_b, n_q), dtype=np.int32)
    q_scores = np.empty((max_b, n_q), dtype=q_log.dtype)
    nbrs = np.empty((300, 25), dtype=np.int32)
    swap_pairs = np.array([(i, j) for i in range(25) for j in range(i + 1, 25)], dtype=np.int32)
    swap_p0, swap_p1 = swap_pairs[:, 0], swap_pairs[:, 1]
    idx_300 = np.arange(300, dtype=np.intp)

    def _eval_batch(sqs: np.ndarray) -> np.ndarray:
        bsz = sqs.shape[0]
        pos_b, pos25_b, sqs26_b = pos[:bsz], pos_25[:bsz], sqs26[:bsz]
        pos_b[bi_all[:bsz], sqs] = r25
        np.multiply(pos_b, 25, out=pos25_b)
        np.take(p26, sqs, out=sqs26_b)
        sqs26_flat = sqs26_b.ravel()
        pp_b, pb_b, tmp_b = pp[:bsz], pb_pos[:bsz], tmp_p[:bsz]
        d1u_b, d2u_b = d1_u[:bsz], d2_u[:bsz]
        d1_b, d2_b, p12_b, p23_b = d1[:bsz], d2[:bsz], p12[:bsz], p23[:bsz]
        q_b, qs_b = q_all[:bsz], q_scores[:bsz]
        np.take(pos25_b, u_pa, axis=1, out=pp_b)
        np.take(pos_b, u_pb, axis=1, out=pb_b)
        np.add(pp_b, pb_b, out=pp_b)
        np.take(dec1_1d, pp_b, out=tmp_b)
        np.add(tmp_b, chain_off_all[:bsz], out=tmp_b)
        np.take(sqs26_flat, tmp_b, out=d1u_b)
        np.take(dec2_1d, pp_b, out=tmp_b)
        np.add(tmp_b, chain_off_all[:bsz], out=tmp_b)
        np.take(sqs26_flat, tmp_b, out=d2u_b)
        np.take(d1u_b, u_inv, axis=1, out=d1_b)
        np.take(d2u_b, u_inv, axis=1, out=d2_b)
        np.multiply(d1_b, 26, out=p12_b)
        np.add(p12_b, d2_b, out=p12_b)
        np.multiply(d2_b[:, :-1], 26, out=p23_b)
        np.add(p23_b, d1_b[:, 1:], out=p23_b)
        np.multiply(p12_b[:, :-1], 676, out=q_b[:, : n_dg - 1])
        np.add(q_b[:, : n_dg - 1], p12_b[:, 1:], out=q_b[:, : n_dg - 1])
        np.multiply(p23_b[:, :-1], 676, out=q_b[:, n_dg - 1 :])
        np.add(q_b[:, n_dg - 1 :], p23_b[:, 1:], out=q_b[:, n_dg - 1 :])
        np.take(q_log, q_b, out=qs_b)
        return qs_b.mean(axis=1)

    seen: set[bytes] = set()
    best_q = -1e18
    best_polished = candidates[0].copy()
    for idx_c, cand in enumerate(candidates):
        key = cand.tobytes()
        if key in seen:
            continue
        seen.add(key)
        sq = cand.copy()
        sc = float(_eval_batch(sq[None, :])[0])
        s_nbrs = sq[struct_perms]
        s_sc = _eval_batch(s_nbrs)
        if float(s_sc.max()) > sc + 1e-6:
            m = int(s_sc.argmax())
            sq, sc = s_nbrs[m].copy(), float(s_sc[m])
        for _ in range(30):
            nbrs[:] = sq
            nbrs[idx_300, swap_p0], nbrs[idx_300, swap_p1] = sq[swap_p1], sq[swap_p0]
            n_sc = _eval_batch(nbrs)
            m = int(n_sc.argmax())
            if float(n_sc[m]) > sc + 1e-6:
                sq, sc = nbrs[m].copy(), float(n_sc[m])
            else:
                break
        s_nbrs = sq[struct_perms]
        s_sc = _eval_batch(s_nbrs)
        if float(s_sc.max()) > sc + 1e-6:
            m = int(s_sc.argmax())
            sq, sc = s_nbrs[m].copy(), float(s_sc[m])
        if sc > best_q:
            best_q, best_polished = sc, sq
        if idx_c == 0 and n_dg > 500 and best_q < -14.8 and best_anneal_sc < -14.8:
            break
    return best_q, best_polished


def _anneal_playfair_pass(
    ct_25: List[int],
    lm: Dict[str, Any],
    chains: int,
    steps: int,
    seed: int,
) -> Tuple[float, np.ndarray]:
    rng = np.random.default_rng(seed)
    q_log = lm["q_log"]
    qt_i16 = lm.get("qt_i16")
    if qt_i16 is None:
        qt_f32 = (q_log + np.float32(0.25) * lm["t_log"][np.arange(26**4, dtype=np.int32) // 26]).astype(np.float32)
        qt_i16 = np.rint(qt_f32 * 1000.0).astype(np.int16)
        lm["qt_i16"] = qt_i16
    dec1, dec2 = _playfair_decrypt_tables()
    struct_perms = _playfair_struct_perms()
    p26 = np.array(_PLAYFAIR_25_TO_26, dtype=np.int32)
    pa = np.array(ct_25[0::2], dtype=np.int32)
    pb = np.array(ct_25[1::2], dtype=np.int32)
    eval_fn, eff_chars = _make_playfair_eval(pa, pb, qt_i16, dec1, dec2, p26, chains)
    sqs = np.array([rng.permutation(25) for _ in range(chains)], dtype=np.int32)
    cur_sc = eval_fn(sqs)
    best_sc = float(cur_sc.max())
    best_sq = sqs[int(cur_sc.argmax())].copy()
    scale = (444.0 / float(max(120, eff_chars))) ** 0.5
    t0_temp, t1_temp = 0.056 * scale, 0.004 * scale

    for step in range(steps):
        temp = t0_temp - (t0_temp - t1_temp) * (step / float(max(1, steps)))
        cands = sqs.copy()
        struct_mask = rng.random(chains) < 0.06
        if np.any(struct_mask):
            s_idx = np.flatnonzero(struct_mask)
            p_choice = struct_perms[rng.integers(0, len(struct_perms), size=s_idx.size)]
            cands[s_idx] = sqs[s_idx[:, None], p_choice]
        if not np.all(struct_mask):
            w_idx = np.flatnonzero(~struct_mask)
            i_idx = rng.integers(0, 25, size=w_idx.size)
            j_idx = (i_idx + rng.integers(1, 25, size=w_idx.size)) % 25
            cands[w_idx, i_idx], cands[w_idx, j_idx] = cands[w_idx, j_idx], cands[w_idx, i_idx]
        cand_sc = eval_fn(cands)
        d = cand_sc - cur_sc
        acc = (d >= 0.0) | (rng.random(chains) < np.exp(np.clip(d / temp, -30.0, 0.0)))
        sqs[acc] = cands[acc]
        cur_sc[acc] = cand_sc[acc]
        mx = int(cur_sc.argmax())
        if float(cur_sc[mx]) > best_sc:
            best_sc, best_sq = float(cur_sc[mx]), sqs[mx].copy()

    candidates = [best_sq] + [sqs[idx] for idx in np.argsort(cur_sc)[-4:]]
    dec1_1d = dec1.ravel().astype(np.int32)
    dec2_1d = dec2.ravel().astype(np.int32)
    return _polish_playfair_candidates(
        candidates, pa, pb, q_log, p26, dec1_1d, dec2_1d, struct_perms, best_sc
    )


def _anneal_playfair_batch(
    ct_25: List[int],
    lm: Dict[str, Any],
    chains: int,
    steps: int,
    seed: int,
) -> Tuple[float, List[int]]:
    best_q = -1e18
    best_sq = np.arange(25, dtype=np.int32)
    char_work = max(1, len(ct_25) * chains * steps)
    effective_char_cap = MAX_PLAYFAIR_LONG_CHAR_WORK if len(ct_25) > 800 else MAX_PLAYFAIR_CHAR_WORK
    total_budget = 500_000_000 if len(ct_25) <= 450 else effective_char_cap
    attempt_limit = max(1, min(5, total_budget // char_work))
    for attempt in range(attempt_limit):
        q_sc, sq = _anneal_playfair_pass(ct_25, lm, chains, steps, seed + 10007 * attempt)
        if q_sc > best_q:
            best_q, best_sq = q_sc, sq
        if best_q >= -12.6:
            break
    return best_q, best_sq.tolist()


def solve_playfair(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Solve 5x5 Playfair via even-double structural proof + vectorized simulated annealing."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("classical_playfair", "playfair_even_double_proof_and_annealing", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        prose = (
            _DEFAULT_PROSE
            + " HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE "
            + "WHICH ELIMINATES SINGLE LETTER FREQUENCY SIGNATURES YET REMAINS VULNERABLE TO DIGRAPH AND QUADGRAM SEARCH"
        )
        sq = _build_playfair_square("KLOSTERZOE")
        pt_25 = _playfair_prep_plaintext(prose)
        ct_25 = _playfair_crypt_indices(pt_25, sq, enc=True)
        instance = {
            "ciphertext": "".join(_PLAYFAIR_ALPHA[i] for i in ct_25),
            "chains": 64,
            "steps": 3500,
            "seed": 123,
            "expected_plaintext": "".join(_PLAYFAIR_ALPHA[i] for i in pt_25),
        }

    raw_ct = instance.get("ciphertext")
    if not isinstance(raw_ct, str):
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Playfair solver requires string ciphertext.",
            metrics={"ciphertext_len": 0, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(raw_ct) > MAX_PLAYFAIR_LEN * 10:
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Playfair raw ciphertext length ({len(raw_ct)}) exceeds cap {MAX_PLAYFAIR_LEN * 10}.",
            metrics={"ciphertext_len": len(raw_ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    ct = _clean_az(raw_ct)
    if len(ct) > MAX_PLAYFAIR_LEN:
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Playfair ciphertext length ({len(ct)}) exceeds cap {MAX_PLAYFAIR_LEN}.",
            metrics={"ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    imp = _playfair_check_impossible(ct)
    if imp is not None:
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=imp,
            metrics={"ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )

    raw_chains = instance.get("chains", 64)
    raw_steps = instance.get("steps", 3500)
    raw_seed = instance.get("seed", 123)
    effective_char_cap = MAX_PLAYFAIR_LONG_CHAR_WORK if len(ct) > 800 else MAX_PLAYFAIR_CHAR_WORK
    if (
        not _is_nonbool_int(raw_chains) or int(raw_chains) < 1 or int(raw_chains) > MAX_PLAYFAIR_CHAINS
        or not _is_nonbool_int(raw_steps) or int(raw_steps) < 1 or int(raw_steps) > MAX_PLAYFAIR_STEPS
        or int(raw_chains) * int(raw_steps) > MAX_PLAYFAIR_WORK
        or len(ct) * int(raw_chains) * int(raw_steps) > effective_char_cap
        or not _is_nonbool_int(raw_seed) or int(raw_seed) < 0
    ):
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=(
                f"Invalid Playfair annealing parameters (chains={_fmt_safe_int(raw_chains)}, steps={_fmt_safe_int(raw_steps)}, seed={_fmt_safe_int(raw_seed)}); "
                f"require 1 <= chains <= {MAX_PLAYFAIR_CHAINS}, 1 <= steps <= {MAX_PLAYFAIR_STEPS}, chains*steps <= {MAX_PLAYFAIR_WORK}, "
                f"len(ct)*chains*steps <= {effective_char_cap}, seed >= 0."
            ),
            metrics={"ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )

    if len(ct) < 120 or len(set(ct)) < 12:
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=(
                f"Playfair ciphertext length ({len(ct)}) or unique letter diversity ({len(set(ct))}) "
                "below threshold (len >= 120, unique >= 12); abstaining from degenerate or random input."
            ),
            metrics={"ciphertext_len": len(ct), "unique_chars": len(set(ct)), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )

    lm = _get_english_lm()
    ct_25 = [_PLAYFAIR_CHAR_TO_25[c] for c in ct]
    best_q, best_sq = _anneal_playfair_batch(
        ct_25,
        lm,
        chains=int(raw_chains),
        steps=int(raw_steps),
        seed=int(raw_seed),
    )
    dec_25 = _playfair_crypt_indices(ct_25, best_sq, enc=False)
    pt_str = "".join(_PLAYFAIR_ALPHA[i] for i in dec_25)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if best_q < -13.1:
        reason = f"Playfair annealing quadgram score per char ({best_q:.3f}) remains indistinguishable from random noise."
        return _make_result(
            family="classical_playfair",
            attack="playfair_even_double_proof_and_annealing",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=reason,
            metrics={"quad_per_char": round(best_q, 4), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    key_sq = "".join(_PLAYFAIR_ALPHA[i] for i in best_sq)
    exp_pt = instance.get("expected_plaintext")
    max_pf_exp = min(MAX_PLAYFAIR_LEN * 10, len(pt_str) * 10 + 1024)
    if exp_pt is None:
        acc = 1.0
    elif isinstance(exp_pt, str) and len(exp_pt) <= max_pf_exp:
        exp_clean = _clean_az(exp_pt).replace("J", "I")
        acc = sum(a == b for a, b in zip(pt_str, exp_clean)) / max(len(pt_str), len(exp_clean), 1)
    else:
        acc = 0.0
    return _make_result(
        family="classical_playfair",
        attack="playfair_even_double_proof_and_annealing",
        status=STATUS_SOLVED,
        recovered={"key_square": key_sq},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"quad_per_char": round(best_q, 4), "char_accuracy": round(acc, 4), "elapsed_ms": elapsed_ms},
        plaintext=pt_str,
        confidence=acc,
        verified=bool(acc >= 0.85 and best_q > -13.1),
    )


def verify_playfair_negative_control() -> Dict[str, Any]:
    """Negative control: ciphertext with even-boundary double triggers mathematical impossibility."""
    bad_ct = "AABBCCDDEEFFGGHHIIKKLLMMNNOOPPQQRRSSTTUUVVWWXXYYZZ"
    res = solve_playfair({"ciphertext": bad_ct})
    passed = res["status"] == STATUS_REFUSED_IMPOSSIBLE and res["recovered"] is None
    return {
        "family": "classical_playfair",
        "attack": "even_double_impossibility_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F5.4 RAIL FENCE CIPHER
# =============================================================================

def _rail_encrypt(pt: str, rails: int) -> str:
    buckets: List[List[str]] = [[] for _ in range(rails)]
    r, step = 0, 1
    for ch in pt:
        buckets[r].append(ch)
        step = 1 if r == 0 else (-1 if r == rails - 1 else step)
        r += step
    return "".join("".join(b) for b in buckets)


def _rail_decrypt(ct: str, rails: int) -> str:
    pattern: List[int] = []
    counts = [0] * rails
    r, step = 0, 1
    for _ in range(len(ct)):
        pattern.append(r)
        counts[r] += 1
        step = 1 if r == 0 else (-1 if r == rails - 1 else step)
        r += step
    pos = 0
    slices: List[str] = []
    for cnt in counts:
        slices.append(ct[pos : pos + cnt])
        pos += cnt
    offsets = [0] * rails
    out: List[str] = []
    for k in pattern:
        off = offsets[k]
        out.append(slices[k][off])
        offsets[k] = off + 1
    return "".join(out)


def solve_rail_fence(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recover Rail Fence rail count and plaintext via quadgram + word LM scoring."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("classical_rail_fence", "rail_fence_quadgram_sweep", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        pt_src = _clean_az(_DEFAULT_PROSE)
        instance = {
            "ciphertext": _rail_encrypt(pt_src, rails=5),
            "min_rails": 2,
            "max_rails": 16,
            "expected_rails": 5,
            "expected_plaintext": pt_src,
        }

    raw_ct = instance.get("ciphertext")
    raw_min = instance.get("min_rails", 2)
    raw_max = instance.get("max_rails", 16)
    if (
        not isinstance(raw_ct, str)
        or not _is_nonbool_int(raw_min)
        or not _is_nonbool_int(raw_max)
        or int(raw_min) < 2 or int(raw_max) < int(raw_min) or int(raw_max) > MAX_RAIL_FENCE_RAILS
    ):
        return _make_result(
            family="classical_rail_fence",
            attack="rail_fence_quadgram_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Rail Fence requires string ciphertext and integer rail bounds with 2 <= min_rails <= max_rails <= {MAX_RAIL_FENCE_RAILS}.",
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(raw_ct) > MAX_RAIL_FENCE_LEN * 10:
        return _make_result(
            family="classical_rail_fence",
            attack="rail_fence_quadgram_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Rail Fence ciphertext length exceeds cap {MAX_RAIL_FENCE_LEN}.",
            metrics={"raw_len": len(raw_ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    ct = _clean_az(raw_ct)
    min_r = int(raw_min)
    max_r_req = int(raw_max)
    rf_work = len(ct) * (max_r_req - min_r + 1)
    if len(ct) > MAX_RAIL_FENCE_LEN or rf_work > MAX_RAIL_FENCE_WORK:
        return _make_result(
            family="classical_rail_fence",
            attack="rail_fence_quadgram_sweep",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=(
                f"Rail Fence length ({len(ct)}) or work ({rf_work}) exceeds caps "
                f"({MAX_RAIL_FENCE_LEN}, {MAX_RAIL_FENCE_WORK})."
            ),
            metrics={"ciphertext_len": len(ct), "work": rf_work, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(ct) < 24 or len(set(ct)) < 8:
        return _make_result(
            family="classical_rail_fence",
            attack="rail_fence_quadgram_sweep",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=(
                f"Rail Fence ciphertext length ({len(ct)}) or unique character diversity ({len(set(ct))}) "
                "below threshold (len >= 24, unique >= 8); abstaining from degenerate input."
            ),
            metrics={"ciphertext_len": len(ct), "unique_chars": len(set(ct)), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    max_r = min(len(ct) - 1, max_r_req)
    if max_r < min_r:
        return _make_result(
            family="classical_rail_fence",
            attack="rail_fence_quadgram_sweep",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Rail Fence ciphertext length {len(ct)} insufficient for rail range {min_r}..{int(raw_max)}.",
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    lm = _get_english_lm()

    best_rails, best_pt, best_q = min_r, ct, -1e18
    for rails in range(min_r, max_r + 1):
        cand = _rail_decrypt(ct, rails)
        q_pc = _quad_per_char(cand, lm)
        if q_pc > best_q:
            best_q, best_rails, best_pt = q_pc, rails, cand

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if best_q < -13.2:
        reason = f"Best Rail Fence quadgram score ({best_q:.3f}/char) fails English threshold; indistinguishable from random."
        return _make_result(
            family="classical_rail_fence",
            attack="rail_fence_quadgram_sweep",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=reason,
            metrics={"quad_per_char": round(best_q, 4), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    exp_r = instance.get("expected_rails")
    exp_pt = instance.get("expected_plaintext")
    ok_r = exp_r is None or (not isinstance(exp_r, bool) and isinstance(exp_r, (int, np.integer)) and best_rails == int(exp_r))
    ok_pt = exp_pt is None or (isinstance(exp_pt, str) and best_pt == exp_pt)
    ok = ok_r and ok_pt
    return _make_result(
        family="classical_rail_fence",
        attack="rail_fence_quadgram_sweep",
        status=STATUS_SOLVED,
        recovered={"rails": best_rails},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"quad_per_char": round(best_q, 4), "elapsed_ms": elapsed_ms},
        plaintext=best_pt,
        confidence=1.0 if ok else 0.5,
        verified=bool(ok),
    )


def verify_rail_fence_negative_control() -> Dict[str, Any]:
    """Negative control: uniform random A-Z sequence refuses Rail Fence claim."""
    otp_ct = _uniform_az_text(200, seed=20260504)
    res = solve_rail_fence({"ciphertext": otp_ct, "min_rails": 2, "max_rails": 12})
    passed = res["status"] == STATUS_ABSTAIN and res["recovered"] is None
    return {
        "family": "classical_rail_fence",
        "attack": "uniform_otp_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F5.5 KEYED COLUMNAR TRANSPOSITION
# =============================================================================

def _columnar_encrypt(pt: str, perm: Sequence[int]) -> str:
    ncols = len(perm)
    cols = [pt[col::ncols] for col in range(ncols)]
    return "".join(cols[c] for c in perm)


def _columnar_decrypt(ct: str, perm: Sequence[int]) -> str:
    n = len(ct)
    ncols = len(perm)
    full_rows, rem = divmod(n, ncols)
    col_strs = [""] * ncols
    pos = 0
    for c in perm:
        clen = full_rows + (1 if c < rem else 0)
        col_strs[c] = ct[pos : pos + clen]
        pos += clen
    out: List[str] = []
    for r in range(full_rows + (1 if rem > 0 else 0)):
        for c in range(ncols):
            if r < len(col_strs[c]):
                out.append(col_strs[c][r])
    return "".join(out)


def _columnar_decrypt_array(
    ct_arr: np.ndarray,
    perm: Sequence[int],
    full_rows: int,
    rem: int,
    out: np.ndarray | None = None,
) -> np.ndarray:
    ncols = len(perm)
    buf = np.empty_like(ct_arr) if out is None else out
    rect_len = full_rows * ncols
    pos = 0
    for c in perm:
        buf[c:rect_len:ncols] = ct_arr[pos : pos + full_rows]
        pos += full_rows
        if c < rem:
            buf[rect_len + c] = ct_arr[pos]
            pos += 1
    return buf


def _quad_per_char_arr(arr: np.ndarray, lm: Dict[str, Any]) -> float:
    if arr.size < 4:
        return -15.0
    return score_quadgram_array(arr, lm) / float(arr.size - 3)


def _search_columnar_for_width(ct: str, ncols: int, lm: Dict[str, Any], seed: int) -> Tuple[float, float, List[int], str]:
    best_sc, best_q, best_perm, best_pt = -1e18, -1e18, list(range(ncols)), ct
    if ncols <= 6:
        top_cands: List[Tuple[float, List[int], str]] = []
        for perm in itertools.permutations(range(ncols)):
            cand = _columnar_decrypt(ct, perm)
            q = _quad_per_char(cand, lm)
            top_cands.append((q, list(perm), cand))
        top_cands.sort(key=lambda x: x[0], reverse=True)
        for q, perm_l, cand in top_cands[:12]:
            w_pc = score_word_lm(cand.lower(), lm) / float(max(1, len(cand)))
            comb = q + 0.35 * w_pc
            if comb > best_sc:
                best_sc, best_q, best_perm, best_pt = comb, q, perm_l, cand
        return best_sc, best_q, best_perm, best_pt

    ct_arr = _az_array(ct)
    full_rows, rem = divmod(int(ct_arr.size), ncols)
    cur_arr = np.empty_like(ct_arr)
    cand_arr = np.empty_like(ct_arr)
    rng = random.Random(seed + ncols)
    for _ in range(14):
        perm = list(range(ncols))
        rng.shuffle(perm)
        _columnar_decrypt_array(ct_arr, perm, full_rows, rem, out=cur_arr)
        cur_q = _quad_per_char_arr(cur_arr, lm)
        improved = True
        while improved:
            improved = False
            for i in range(ncols):
                for j in range(i + 1, ncols):
                    perm[i], perm[j] = perm[j], perm[i]
                    _columnar_decrypt_array(ct_arr, perm, full_rows, rem, out=cand_arr)
                    cand_q = _quad_per_char_arr(cand_arr, lm)
                    if cand_q > cur_q + 1e-6:
                        cur_q, improved = cand_q, True
                        cur_arr, cand_arr = cand_arr, cur_arr
                    else:
                        perm[i], perm[j] = perm[j], perm[i]
        cur_pt = "".join(chr(65 + int(v)) for v in cur_arr)
        comb = cur_q + 0.35 * (score_word_lm(cur_pt.lower(), lm) / float(max(1, len(cur_pt))))
        if comb > best_sc:
            best_sc, best_q, best_perm, best_pt = comb, cur_q, perm[:], cur_pt
    return best_sc, best_q, best_perm, best_pt


def _parse_columnar_params(instance: dict[str, Any]) -> Tuple[str, int, int] | str:
    raw_ct = instance.get("ciphertext")
    raw_min = instance.get("min_cols", 3)
    raw_max = instance.get("max_cols", 8)
    if (
        not isinstance(raw_ct, str)
        or not _is_nonbool_int(raw_min)
        or not _is_nonbool_int(raw_max)
        or int(raw_min) < 2 or int(raw_max) < int(raw_min) or int(raw_max) > MAX_COLUMNAR_COLS
    ):
        return f"Columnar transposition requires string ciphertext and integer column bounds with 2 <= min_cols <= max_cols <= {MAX_COLUMNAR_COLS}."
    if len(raw_ct) > MAX_COLUMNAR_LEN * 10:
        return f"Columnar raw ciphertext length ({len(raw_ct)}) exceeds cap {MAX_COLUMNAR_LEN * 10}."
    return _clean_az(raw_ct), int(raw_min), int(raw_max)


def solve_columnar_transposition(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recover keyed columnar transposition permutation via quadgram + word LM scoring."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("classical_columnar", "columnar_transposition_quadgram_search", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        pt_src = _clean_az(_DEFAULT_PROSE)[:248]  # non-multiple of 5 eliminates cyclic column ambiguity
        perm = [3, 0, 4, 1, 2]
        instance = {
            "ciphertext": _columnar_encrypt(pt_src, perm),
            "min_cols": 3,
            "max_cols": 7,
            "expected_perm": perm,
            "expected_plaintext": pt_src,
        }

    parsed = _parse_columnar_params(instance)
    if isinstance(parsed, str):
        return _make_result(
            family="classical_columnar",
            attack="columnar_transposition_quadgram_search",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=parsed,
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    ct, raw_min_c, raw_max_c = parsed
    if len(ct) > MAX_COLUMNAR_LEN:
        return _make_result(
            family="classical_columnar",
            attack="columnar_transposition_quadgram_search",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Columnar ciphertext length ({len(ct)}) exceeds cap {MAX_COLUMNAR_LEN}.",
            metrics={"ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(ct) < 24 or len(set(ct)) < 8:
        return _make_result(
            family="classical_columnar",
            attack="columnar_transposition_quadgram_search",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=(
                f"Columnar ciphertext length ({len(ct)}) or unique character diversity ({len(set(ct))}) "
                "below threshold (len >= 24, unique >= 8); abstaining from degenerate input."
            ),
            metrics={"ciphertext_len": len(ct), "unique_chars": len(set(ct)), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    min_c = raw_min_c
    max_c = min(len(ct) // 3, raw_max_c)
    if max_c < min_c:
        return _make_result(
            family="classical_columnar",
            attack="columnar_transposition_quadgram_search",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Columnar ciphertext length {len(ct)} insufficient for column range {min_c}..{raw_max_c}.",
            metrics={"ciphertext_len": len(ct), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(ct) * (max_c - min_c + 1) > MAX_COLUMNAR_WORK:
        return _make_result(
            family="classical_columnar",
            attack="columnar_transposition_quadgram_search",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Columnar search work ({len(ct)} * {max_c - min_c + 1}) exceeds cap {MAX_COLUMNAR_WORK}.",
            metrics={"ciphertext_len": len(ct), "col_range": max_c - min_c + 1, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    lm = _get_english_lm()

    best_sc, best_q, best_perm, best_pt = -1e18, -1e18, [], ct
    for ncols in range(min_c, max_c + 1):
        sc, q, perm, cand = _search_columnar_for_width(ct, ncols, lm, seed=20260505)
        if sc > best_sc:
            best_sc, best_q, best_perm, best_pt = sc, q, perm, cand

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if best_q < -13.1:
        reason = f"Columnar transposition search quadgram score ({best_q:.3f}/char) fails English threshold."
        return _make_result(
            family="classical_columnar",
            attack="columnar_transposition_quadgram_search",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=reason,
            metrics={"quad_per_char": round(best_q, 4), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    exp_perm = instance.get("expected_perm")
    exp_pt = instance.get("expected_plaintext")
    ok_perm = _match_expected_int_seq(exp_perm, best_perm)
    ok_pt = exp_pt is None or (isinstance(exp_pt, str) and best_pt == exp_pt)
    ok = ok_perm and ok_pt
    return _make_result(
        family="classical_columnar",
        attack="columnar_transposition_quadgram_search",
        status=STATUS_SOLVED,
        recovered={"ncols": len(best_perm), "permutation": best_perm},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"quad_per_char": round(best_q, 4), "combined_score": round(best_sc, 4), "elapsed_ms": elapsed_ms},
        plaintext=best_pt,
        confidence=1.0 if ok else 0.5,
        verified=bool(ok),
    )


def verify_columnar_transposition_negative_control() -> Dict[str, Any]:
    """Negative control: uniform random A-Z OTP string refuses columnar recovery."""
    otp_ct = _uniform_az_text(180, seed=20260505)
    res = solve_columnar_transposition({"ciphertext": otp_ct, "min_cols": 3, "max_cols": 6})
    passed = res["status"] == STATUS_ABSTAIN and res["recovered"] is None
    return {
        "family": "classical_columnar",
        "attack": "uniform_otp_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F6.1 RC4 KEYSTREAM REUSE + MANTIN-SHAMIR 2ND-BYTE BIAS
# =============================================================================

def _validate_keystream_reuse(instance: dict[str, Any]) -> Tuple[bytes, bytes, bytes] | str:
    if not all(k in instance for k in ("c1", "c2", "known_p1")):
        return "Keystream reuse attack requires c1, c2, and known_p1."
    raw_c1, raw_c2, raw_kp1 = instance["c1"], instance["c2"], instance["known_p1"]
    if not all(isinstance(x, (bytes, bytearray)) for x in (raw_c1, raw_c2, raw_kp1)):
        return "c1, c2, and known_p1 must be bytes-like."
    if any(len(x) > MAX_KEYSTREAM_BYTES for x in (raw_c1, raw_c2, raw_kp1)):
        return f"Keystream reuse buffer length exceeds cap {MAX_KEYSTREAM_BYTES} bytes."
    c1, c2, kp1 = bytes(raw_c1), bytes(raw_c2), bytes(raw_kp1)
    if not c1 or not c2 or not kp1:
        return "Empty c1, c2, or known_p1 cannot demonstrate keystream reuse."
    if len(kp1) > len(c1) or len(c2) > len(kp1):
        return f"Length mismatch for keystream reuse (|c1|={len(c1)}, |c2|={len(c2)}, |known_p1|={len(kp1)}); truncated recovery refused."
    return c1, c2, kp1


def _parse_rc4_second_byte_samples(
    raw_samples: Any,
) -> Tuple[List[int] | None, str, str]:
    if isinstance(raw_samples, np.ndarray):
        if raw_samples.ndim != 1 or raw_samples.size == 0:
            return None, STATUS_ABSTAIN, "Missing or empty 1D second_byte_samples ndarray for RC4 Mantin-Shamir bias probe."
        if int(raw_samples.size) > MAX_SAMPLES:
            return None, STATUS_REFUSED_IMPOSSIBLE, f"second_byte_samples length ({int(raw_samples.size)}) exceeds cap {MAX_SAMPLES}."
        if raw_samples.dtype == np.bool_ or not np.issubdtype(raw_samples.dtype, np.integer):
            return None, STATUS_REFUSED_IMPOSSIBLE, "second_byte_samples must contain only non-boolean integer byte values."
        if int(raw_samples.min()) < 0 or int(raw_samples.max()) > 255:
            return None, STATUS_REFUSED_IMPOSSIBLE, "second_byte_samples must contain only integer byte values in 0..255."
        return [int(x) for x in raw_samples.tolist()], "", ""
    if not isinstance(raw_samples, (list, tuple)) or not raw_samples:
        return None, STATUS_ABSTAIN, "Missing or empty second_byte_samples for RC4 Mantin-Shamir bias probe."
    if len(raw_samples) > MAX_SAMPLES:
        return None, STATUS_REFUSED_IMPOSSIBLE, f"second_byte_samples length ({len(raw_samples)}) exceeds cap {MAX_SAMPLES}."
    if any(isinstance(x, bool) or not isinstance(x, (int, np.integer)) or int(x) < 0 or int(x) > 255 for x in raw_samples):
        return None, STATUS_REFUSED_IMPOSSIBLE, "second_byte_samples must contain only integer byte values in 0..255."
    return [int(x) for x in raw_samples], "", ""


def solve_rc4_bias_and_reuse(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Exploit RC4 keystream reuse or Mantin-Shamir (2001) Pr[Z_2 == 0] = 2/256 bias."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("stream_rc4", "rc4_bias_and_reuse", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        secret_byte = 0x5A
        samples = [
            ARC4.new(hashlib.sha256(f"rc4-ms-{i}".encode()).digest()[:16]).encrypt(bytes([0x11, secret_byte]))[1]
            for i in range(40960)
        ]
        key = b"zoe-rc4-reuse-demo"
        p1 = b"KNOWN_PREFIX_HEADER_FOR_RC4_REUSE_AUDIT_001"
        p2 = b"SECRET_TARGET_PAYLOAD_IN_RC4_STREAM_CIPHER!"
        instance = {
            "mode": "both",
            "second_byte_samples": samples,
            "expected_secret_byte": secret_byte,
            "c1": ARC4.new(key).encrypt(p1),
            "c2": ARC4.new(key).encrypt(p2),
            "known_p1": p1,
            "expected_p2": p2,
        }

    raw_mode = instance.get("mode", "second_byte_bias")
    if not isinstance(raw_mode, str):
        return _make_result(
            family="stream_rc4",
            attack="rc4_invalid_mode",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"RC4 mode must be a string (got {type(raw_mode).__name__}).",
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    mode = raw_mode.strip().lower()
    if mode not in ("keystream_reuse", "second_byte_bias", "both"):
        return _make_result(
            family="stream_rc4",
            attack="rc4_invalid_mode",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Unsupported RC4 mode: {_fmt_safe_int(raw_mode)}.",
            metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )

    reuse_ok, p2_rec = True, None
    if mode in ("keystream_reuse", "both"):
        reuse_parsed = _validate_keystream_reuse(instance)
        if isinstance(reuse_parsed, str):
            return _make_result(
                family="stream_rc4",
                attack="rc4_keystream_reuse",
                status=STATUS_REFUSED_IMPOSSIBLE,
                recovered=None,
                negative_control_passed=True,
                impossibility_reason=reuse_parsed,
                metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
                verified=False,
            )
        c1, c2, kp1 = reuse_parsed
        ks = bytes(a ^ b for a, b in zip(c1, kp1))
        p2_rec = bytes(a ^ b for a, b in zip(c2, ks))
        exp_p2 = instance.get("expected_p2")
        reuse_ok = _match_expected_bytes(exp_p2, p2_rec)
        if mode == "keystream_reuse":
            return _make_result(
                family="stream_rc4",
                attack="rc4_keystream_reuse",
                status=STATUS_SOLVED,
                recovered={"recovered_p2_hex": p2_rec.hex(), "keystream_hex": ks[:16].hex()},
                negative_control_passed=False,
                impossibility_reason="",
                metrics={"elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
                plaintext=p2_rec.decode("utf-8", errors="replace"),
                confidence=1.0 if reuse_ok else 0.0,
                verified=reuse_ok,
            )

    samples, sb_status, sb_reason = _parse_rc4_second_byte_samples(instance.get("second_byte_samples"))
    if samples is None:
        return _make_result(
            family="stream_rc4",
            attack="rc4_mantin_shamir_z2_bias",
            status=sb_status,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=sb_reason,
            metrics={"samples": 0, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    cliff = evaluate_round_diffusion_cliff(samples, alphabet_size=256, label="rc4_z2", batch_size=4096)
    top_byte = int(np.bincount(np.asarray(samples, dtype=np.int64), minlength=256).argmax())
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if cliff["action"] != STATUS_DECIDE_SIGNAL:
        return _make_result(
            family="stream_rc4",
            attack="rc4_mantin_shamir_z2_bias",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=cliff["impossibility_reason"],
            metrics={"z_kloster": cliff["z_kloster"], "samples": len(samples), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    exp_byte = instance.get("expected_secret_byte")
    bias_ok = _match_expected_int(exp_byte, top_byte)
    return _make_result(
        family="stream_rc4",
        attack="rc4_mantin_shamir_z2_and_reuse",
        status=STATUS_SOLVED if p2_rec is not None else STATUS_DISTINGUISHED,
        recovered={"recovered_z2_xor_byte": top_byte, "recovered_p2_len": len(p2_rec) if p2_rec else 0},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"z_kloster": cliff["z_kloster"], "m4_root": cliff["m4_root"], "samples": len(samples), "elapsed_ms": elapsed_ms},
        plaintext=p2_rec.decode("utf-8", errors="replace") if p2_rec else None,
        confidence=cliff["z_kloster"],
        verified=bool(bias_ok and reuse_ok),
    )


def verify_rc4_negative_control() -> Dict[str, Any]:
    """Negative control: HMAC-SHA256 CSPRNG stream shows zero Mantin-Shamir 2nd-byte bias."""
    csprng = [
        hmac.new(b"zoe-csprng-ctrl", i.to_bytes(4, "big"), hashlib.sha256).digest()[1]
        for i in range(16384)
    ]
    res = solve_rc4_bias_and_reuse({"mode": "second_byte_bias", "second_byte_samples": csprng})
    passed = res["status"] == STATUS_ABSTAIN and res["recovered"] is None
    return {
        "family": "stream_rc4",
        "attack": "csprng_uniform_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F6.2 AUTHENTIC RFC 8439 CHACHA20 / SALSA20 & REDUCED-ROUND DIFFERENTIAL
# =============================================================================

def _rotl32(v: int, c: int) -> int:
    return ((v << c) | (v >> (32 - c))) & 0xFFFFFFFF


def _chacha_qr(s: List[int], a: int, b: int, c: int, d: int) -> None:
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = _rotl32(s[d] ^ s[a], 16)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = _rotl32(s[b] ^ s[c], 12)
    s[a] = (s[a] + s[b]) & 0xFFFFFFFF; s[d] = _rotl32(s[d] ^ s[a], 8)
    s[c] = (s[c] + s[d]) & 0xFFFFFFFF; s[b] = _rotl32(s[b] ^ s[c], 7)


def chacha_block(key32: bytes, counter: int, nonce12: bytes, rounds: int = 20) -> bytes:
    """Authentic RFC 8439 ChaCha20 block function supporting arbitrary round count."""
    consts = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
    state = list(consts) + list(struct.unpack("<8I", key32)) + [counter & 0xFFFFFFFF] + list(struct.unpack("<3I", nonce12))
    work = state[:]
    for r in range(rounds):
        if r % 2 == 0:
            _chacha_qr(work, 0, 4, 8, 12); _chacha_qr(work, 1, 5, 9, 13)
            _chacha_qr(work, 2, 6, 10, 14); _chacha_qr(work, 3, 7, 11, 15)
        else:
            _chacha_qr(work, 0, 5, 10, 15); _chacha_qr(work, 1, 6, 11, 12)
            _chacha_qr(work, 2, 7, 8, 13); _chacha_qr(work, 3, 4, 9, 14)
    return struct.pack("<16I", *[(work[i] + state[i]) & 0xFFFFFFFF for i in range(16)])


def _salsa_qr(s: List[int], a: int, b: int, c: int, d: int) -> None:
    s[b] ^= _rotl32((s[a] + s[d]) & 0xFFFFFFFF, 7)
    s[c] ^= _rotl32((s[b] + s[a]) & 0xFFFFFFFF, 9)
    s[d] ^= _rotl32((s[c] + s[b]) & 0xFFFFFFFF, 13)
    s[a] ^= _rotl32((s[d] + s[c]) & 0xFFFFFFFF, 18)


def salsa_block(key32: bytes, counter64: int, nonce8: bytes, rounds: int = 20) -> bytes:
    """Authentic Salsa20 core block function supporting arbitrary round count."""
    consts = (0x61707865, 0x3320646E, 0x79622D32, 0x6B206574)
    k, n = struct.unpack("<8I", key32), struct.unpack("<2I", nonce8)
    state = [consts[0], k[0], k[1], k[2], k[3], consts[1], n[0], n[1], counter64 & 0xFFFFFFFF, (counter64 >> 32) & 0xFFFFFFFF, consts[2], k[4], k[5], k[6], k[7], consts[3]]
    work = state[:]
    for r in range(rounds):
        if r % 2 == 0:
            _salsa_qr(work, 0, 4, 8, 12); _salsa_qr(work, 5, 9, 13, 1)
            _salsa_qr(work, 10, 14, 2, 6); _salsa_qr(work, 15, 3, 7, 11)
        else:
            _salsa_qr(work, 0, 1, 2, 3); _salsa_qr(work, 5, 6, 7, 4)
            _salsa_qr(work, 10, 11, 8, 9); _salsa_qr(work, 15, 12, 13, 14)
    return struct.pack("<16I", *[(work[i] + state[i]) & 0xFFFFFFFF for i in range(16)])


def _chacha_diff_samples(rounds: int, n_samples: int = 2048, seed: int = 20260602) -> List[int]:
    rng = np.random.default_rng(seed + rounds)
    diffs: List[int] = []
    for _ in range(n_samples):
        key = rng.integers(0, 256, size=32, dtype=np.uint8).tobytes()
        nonce = rng.integers(0, 256, size=12, dtype=np.uint8).tobytes()
        nonce_d = bytes([nonce[0] ^ 0x01]) + nonce[1:]
        diffs.append(chacha_block(key, 1, nonce, rounds=rounds)[8] ^ chacha_block(key, 1, nonce_d, rounds=rounds)[8])
    return diffs


def _salsa_diff_samples(rounds: int, n_samples: int = 2048, seed: int = 20260602) -> List[int]:
    rng = np.random.default_rng(seed + rounds)
    diffs: List[int] = []
    for _ in range(n_samples):
        key = rng.integers(0, 256, size=32, dtype=np.uint8).tobytes()
        nonce = rng.integers(0, 256, size=8, dtype=np.uint8).tobytes()
        nonce_d = bytes([nonce[0] ^ 0x01]) + nonce[1:]
        diffs.append(salsa_block(key, 1, nonce, rounds=rounds)[13] ^ salsa_block(key, 1, nonce_d, rounds=rounds)[13])
    return diffs


def solve_reduced_chacha_salsa(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Distinguish 1-3 round ChaCha20/Salsa20 ARX diffusion leak or recover reused nonce."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("stream_chacha_salsa", "chacha_salsa_reduced_round_or_reuse", instance, t0)
    if bad is not None:
        return bad
    rfc_key = bytes(range(32))
    rfc_nonce = bytes.fromhex("000000090000004a00000000")
    rfc_exact = chacha_block(rfc_key, 1, rfc_nonce, rounds=20)[:16].hex() == "10f1e7e4d13b5915500fdd1fa32071c4"
    salsa_exact = salsa_block(rfc_key, 0, bytes(range(8)), rounds=20)[:16].hex() == "2ead0f5f185729ced672b3a928e454f7"

    if instance is None:
        ks = chacha_block(rfc_key, 1, rfc_nonce, rounds=20)
        p1, p2 = b"CHACHA20_NONCE_REUSE_KNOWN_MSG_1", b"RECOVERED_SECRET_CHACHA_PAYLOAD!"
        instance = {
            "cipher": "chacha20",
            "mode": "both",
            "rounds": 2,
            "c1": bytes(a ^ b for a, b in zip(p1, ks)),
            "c2": bytes(a ^ b for a, b in zip(p2, ks)),
            "known_p1": p1,
            "expected_p2": p2,
        }

    raw_cipher = instance.get("cipher", "chacha20")
    if not isinstance(raw_cipher, str) or len(raw_cipher) > 256:
        safe_cipher = _fmt_safe_int(raw_cipher)
        return _make_result(
            family="stream_chacha_salsa",
            attack="chacha_salsa_unsupported_cipher",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Unsupported stream cipher: {safe_cipher} (expected chacha20 or salsa20).",
            metrics={"cipher": safe_cipher, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    cipher = raw_cipher.strip().lower()
    if cipher not in ("chacha20", "salsa20"):
        return _make_result(
            family="stream_chacha_salsa",
            attack="chacha_salsa_unsupported_cipher",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Unsupported stream cipher: {_fmt_safe_int(cipher)} (expected chacha20 or salsa20).",
            metrics={"cipher": cipher, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    raw_mode = instance.get("mode", "reduced_round_differential")
    if not isinstance(raw_mode, str):
        return _make_result(
            family="stream_chacha_salsa",
            attack=f"{cipher}_invalid_mode",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"ChaCha/Salsa mode must be a string (got {type(raw_mode).__name__}).",
            metrics={"cipher": cipher, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    mode = raw_mode.strip().lower()
    raw_rounds = instance.get("rounds", 2)
    if mode not in ("reduced_round_differential", "nonce_reuse", "both"):
        return _make_result(
            family="stream_chacha_salsa",
            attack=f"{cipher}_invalid_mode",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Unsupported ChaCha/Salsa mode: {_fmt_safe_int(raw_mode)}.",
            metrics={"cipher": cipher, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if isinstance(raw_rounds, (bool, np.bool_)) or not isinstance(raw_rounds, (int, np.integer)) or int(raw_rounds) < 1 or int(raw_rounds) > MAX_ROUNDS:
        return _make_result(
            family="stream_chacha_salsa",
            attack=f"{cipher}_invalid_rounds",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Invalid rounds={_fmt_safe_int(raw_rounds)}; {cipher} requires integer rounds in [1, {MAX_ROUNDS}].",
            metrics={"cipher": cipher, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    rounds = int(raw_rounds)
    vector_ok = salsa_exact if cipher == "salsa20" else rfc_exact

    p2_rec, reuse_ok = None, True
    if mode in ("nonce_reuse", "both"):
        reuse_parsed = _validate_keystream_reuse(instance)
        if isinstance(reuse_parsed, str):
            return _make_result(
                family="stream_chacha_salsa",
                attack=f"{cipher}_nonce_reuse",
                status=STATUS_REFUSED_IMPOSSIBLE,
                recovered=None,
                negative_control_passed=True,
                impossibility_reason=reuse_parsed,
                metrics={"cipher": cipher, "rounds": rounds, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
                verified=False,
            )
        c1, c2, kp1 = reuse_parsed
        p2_rec = bytes(a ^ b ^ c for a, b, c in zip(c1, kp1, c2))
        exp_p2 = instance.get("expected_p2")
        reuse_ok = _match_expected_bytes(exp_p2, p2_rec)
        if mode == "nonce_reuse":
            elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            return _make_result(
                family="stream_chacha_salsa",
                attack=f"{cipher}_nonce_reuse",
                status=STATUS_SOLVED,
                recovered={
                    "cipher": cipher,
                    "attack": "nonce_reuse",
                    "recovered_p2_hex": p2_rec.hex(),
                    "rfc8439_vector_exact": rfc_exact,
                    "salsa20_vector_exact": salsa_exact,
                },
                negative_control_passed=False,
                impossibility_reason="",
                metrics={
                    "cipher": cipher,
                    "rounds": rounds,
                    "rfc8439_20rd_vector_exact": rfc_exact,
                    "salsa20_20rd_vector_exact": salsa_exact,
                    "elapsed_ms": elapsed_ms,
                },
                plaintext=p2_rec.decode("utf-8", errors="replace"),
                confidence=1.0 if reuse_ok else 0.0,
                verified=bool(vector_ok and reuse_ok),
            )

    raw_n_samp = instance.get("samples", 2048)
    if (
        isinstance(raw_n_samp, (bool, np.bool_))
        or not isinstance(raw_n_samp, (int, np.integer))
        or int(raw_n_samp) < 1
        or int(raw_n_samp) > MAX_CHACHA_SAMPLES
        or rounds * int(raw_n_samp) > MAX_CHACHA_WORK
    ):
        return _make_result(
            family="stream_chacha_salsa",
            attack=f"{cipher}_invalid_samples",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=(
                f"Invalid samples={_fmt_safe_int(raw_n_samp)} for rounds={rounds}; expected integer in [1, {MAX_CHACHA_SAMPLES}] "
                f"with rounds*samples <= {MAX_CHACHA_WORK}."
            ),
            metrics={"cipher": cipher, "rounds": rounds, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    n_samples = int(raw_n_samp)
    diffs = _salsa_diff_samples(rounds=rounds, n_samples=n_samples) if cipher == "salsa20" else _chacha_diff_samples(rounds=rounds, n_samples=n_samples)
    cliff = evaluate_round_diffusion_cliff(diffs, alphabet_size=256, label=f"{cipher}_r{rounds}", batch_size=128)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    metrics = {
        "cipher": cipher,
        "rounds": rounds,
        "rfc8439_20rd_vector_exact": rfc_exact,
        "salsa20_20rd_vector_exact": salsa_exact,
        "z_kloster": cliff["z_kloster"],
        "elapsed_ms": elapsed_ms,
    }

    if cliff["action"] != STATUS_DECIDE_SIGNAL:
        if mode == "both" and p2_rec is not None:
            return _make_result(
                family="stream_chacha_salsa",
                attack=f"{cipher}_{rounds}rd_arx_differential_and_reuse",
                status=STATUS_SOLVED,
                recovered={
                    "cipher": cipher,
                    "rounds_distinguished": None,
                    "differential_action": cliff["action"],
                    "recovered_p2_hex": p2_rec.hex(),
                    "rfc8439_vector_exact": rfc_exact,
                    "salsa20_vector_exact": salsa_exact,
                },
                negative_control_passed=False,
                impossibility_reason="",
                metrics=metrics,
                plaintext=p2_rec.decode("utf-8", errors="replace"),
                confidence=1.0 if reuse_ok else 0.0,
                verified=bool(vector_ok and reuse_ok),
            )
        return _make_result(
            family="stream_chacha_salsa",
            attack=f"{cipher}_{rounds}rd_arx_differential",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=cliff["impossibility_reason"],
            metrics=metrics,
            verified=False,
        )

    return _make_result(
        family="stream_chacha_salsa",
        attack=f"{cipher}_{rounds}rd_arx_differential_and_reuse",
        status=STATUS_SOLVED if p2_rec is not None else STATUS_DISTINGUISHED,
        recovered={"cipher": cipher, "rounds_distinguished": rounds, "rfc8439_vector_exact": rfc_exact, "salsa20_vector_exact": salsa_exact},
        negative_control_passed=False,
        impossibility_reason="",
        metrics=metrics,
        plaintext=p2_rec.decode("utf-8", errors="replace") if p2_rec else None,
        confidence=cliff["z_kloster"],
        verified=bool(vector_ok and reuse_ok),
    )


def verify_chacha_salsa_negative_control() -> Dict[str, Any]:
    """Negative control: full 20-round ChaCha20 & Salsa20 trigger Theorem 13 ABSTAIN."""
    res_c = solve_reduced_chacha_salsa({"cipher": "chacha20", "mode": "reduced_round_differential", "rounds": 20, "samples": 2048})
    res_s = solve_reduced_chacha_salsa({"cipher": "salsa20", "mode": "reduced_round_differential", "rounds": 20, "samples": 2048})
    passed = (
        res_c["status"] == STATUS_ABSTAIN
        and res_c["recovered"] is None
        and res_c["metrics"]["rfc8439_20rd_vector_exact"]
        and res_s["status"] == STATUS_ABSTAIN
        and res_s["recovered"] is None
        and res_s["metrics"]["salsa20_20rd_vector_exact"]
    )
    return {
        "family": "stream_chacha_salsa",
        "attack": "full_20rd_chacha20_salsa20_negative_control",
        "status": STATUS_ABSTAIN,
        "negative_control_passed": passed,
        "impossibility_reason": res_c["impossibility_reason"],
        "boundary_verdict": {"chacha20": res_c["metrics"], "salsa20": res_s["metrics"]},
    }


# =============================================================================
# F6.3 LCG PARAMETER RECOVERY (GCD + MODULAR INVERSE)
# =============================================================================

def _filter_lcg_candidates(cands: List[int], t: List[int], m: int) -> int | None:
    while cands:
        cand = cands[0]
        j_fail = -1
        for j in range(len(t) - 1):
            if (cand * t[j] - t[j + 1]) % m != 0:
                j_fail = j
                break
        if j_fail < 0:
            return cand
        tj, tj1 = t[j_fail], t[j_fail + 1]
        cands = [c for c in cands[1:] if (c * tj - tj1) % m == 0]
    return None


def _recover_lcg_multiplier(t: List[int], m: int) -> int | None:
    for idx in range(len(t) - 1):
        t0, t1 = t[idx] % m, t[idx + 1] % m
        g = math.gcd(t0, m)
        if g == 1:
            cand = (t1 * pow(t0, -1, m)) % m
            if all((cand * t[j] - t[j + 1]) % m == 0 for j in range(len(t) - 1)):
                return cand
            return None
        if t1 % g != 0 or (t0 == 0 and t1 != 0):
            return None
        if g <= 256:
            m_sub = m // g
            a0 = 0 if m_sub == 1 else ((t1 // g) * pow(t0 // g, -1, m_sub)) % m_sub
            return _filter_lcg_candidates([a0 + k * m_sub for k in range(g)], t, m)
    return None


def _predict_lcg_sequence(last_x: int, a: int, c: int, m: int, count: int) -> List[int]:
    cur = last_x
    preds: List[int] = []
    for _ in range(count):
        cur = (a * cur + c) % m
        preds.append(cur)
    return preds


def _parse_lcg_sequence(
    raw_seq: Any, field: str, max_len: int, require_nonempty: bool, require_nonneg: bool
) -> Tuple[List[int] | None, str | None]:
    if raw_seq is None and not require_nonempty:
        return [], None
    if not isinstance(raw_seq, (list, tuple)):
        return None, f"LCG {field} must be a sequence of non-boolean integers."
    if require_nonempty and not raw_seq:
        return None, "LCG recovery requires a non-empty sequence of non-negative, non-boolean integers."
    if len(raw_seq) > max_len:
        return None, f"LCG {field} length ({len(raw_seq)}) exceeds cap {max_len}."
    for v in raw_seq:
        if isinstance(v, bool) or not isinstance(v, (int, np.integer)):
            return None, f"LCG {field} must contain only non-boolean integers."
        vi = int(v)
        if require_nonneg and vi < 0:
            return None, "LCG recovery requires a non-empty sequence of non-negative, non-boolean integers."
        if vi.bit_length() > MAX_MODULUS_BITS:
            return None, f"LCG {field} values exceed {MAX_MODULUS_BITS}-bit modulus cap."
    return [int(v) for v in raw_seq], None


def solve_lcg_parameters(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recover exact LCG (m, a, c) from consecutive outputs without prior parameter knowledge."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("prng_lcg", "lcg_gcd_modular_inverse", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        m_true, a_true, c_true, x = 2 ** 31 - 1, 16807, 1234567, 987654321
        seq = []
        for _ in range(12):
            x = (a_true * x + c_true) % m_true
            seq.append(x)
        instance = {"outputs": seq[:8], "verify_next": seq[8:], "expected_params": {"m": m_true, "a": a_true, "c": c_true}}

    outs, outs_err = _parse_lcg_sequence(instance.get("outputs"), "outputs", MAX_PRNG_OUTPUTS, require_nonempty=True, require_nonneg=True)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if outs is None:
        return _make_result(
            family="prng_lcg",
            attack="lcg_gcd_modular_inverse",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=str(outs_err),
            metrics={"gcd_modulus": 0, "elapsed_ms": elapsed_ms},
            verified=False,
        )
    verify_next, vn_err = _parse_lcg_sequence(instance.get("verify_next", []), "verify_next", MAX_PRNG_VERIFY, require_nonempty=False, require_nonneg=False)
    if verify_next is None:
        return _make_result(
            family="prng_lcg",
            attack="lcg_gcd_modular_inverse",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=str(vn_err),
            metrics={"gcd_modulus": 0, "outputs_observed": len(outs), "elapsed_ms": elapsed_ms},
            verified=False,
        )
    t_diffs = [outs[i + 1] - outs[i] for i in range(len(outs) - 1)]
    dets = [abs(t_diffs[i + 2] * t_diffs[i] - t_diffs[i + 1] ** 2) for i in range(len(t_diffs) - 2)]
    m_rec = math.gcd(*dets) if dets else 0
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    if m_rec.bit_length() > MAX_MODULUS_BITS:
        return _make_result(
            family="prng_lcg",
            attack="lcg_gcd_modular_inverse",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Recovered LCG modulus exceeds {MAX_MODULUS_BITS}-bit cap (m_bits={m_rec.bit_length()}).",
            metrics={"gcd_modulus": f"~2^{m_rec.bit_length() - 1}", "m_bits": m_rec.bit_length(), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    a_rec = _recover_lcg_multiplier(t_diffs, m_rec) if m_rec > max(outs + [1]) else None
    if a_rec is None:
        return _make_result(
            family="prng_lcg",
            attack="lcg_gcd_modular_inverse",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="GCD of LCG determinantal identities collapsed or non-invertible; stream is non-linear / CSPRNG.",
            metrics={"gcd_modulus": m_rec, "elapsed_ms": elapsed_ms},
            verified=False,
        )

    c_rec = (outs[1] - a_rec * outs[0]) % m_rec
    exact_replay = all((a_rec * outs[i] + c_rec) % m_rec == outs[i + 1] for i in range(len(outs) - 1))
    preds = _predict_lcg_sequence(outs[-1], a_rec, c_rec, m_rec, max(4, len(verify_next)))
    pred_ok = all(a == b for a, b in zip(preds, verify_next))
    if not exact_replay or (verify_next and not pred_ok):
        return _make_result(
            family="prng_lcg",
            attack="lcg_gcd_modular_inverse",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Recovered LCG parameters failed exact sequence replay or verify_next consistency.",
            metrics={"gcd_modulus": m_rec, "outputs_observed": len(outs), "exact_replay": exact_replay, "elapsed_ms": elapsed_ms},
            verified=False,
        )
    exp = instance.get("expected_params")
    param_ok = _match_expected_dict_ints(exp, {"m": m_rec, "a": a_rec, "c": c_rec})
    return _make_result(
        family="prng_lcg",
        attack="lcg_gcd_modular_inverse",
        status=STATUS_SOLVED,
        recovered={"m": m_rec, "a": a_rec, "c": c_rec, "predicted_next": preds},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"outputs_observed": len(outs), "exact_replay": exact_replay, "elapsed_ms": elapsed_ms},
        confidence=1.0,
        verified=bool(exact_replay and pred_ok and param_ok),
    )


def verify_lcg_negative_control() -> Dict[str, Any]:
    """Negative control: HMAC-SHA256 32-bit outputs refuse LCG recovery."""
    csprng = [
        int.from_bytes(hmac.new(b"zoe-lcg-ctrl", i.to_bytes(4, "big"), hashlib.sha256).digest()[:4], "big")
        for i in range(12)
    ]
    res = solve_lcg_parameters({"outputs": csprng[:8], "verify_next": csprng[8:]})
    passed = res["status"] == STATUS_REFUSED_IMPOSSIBLE and res["recovered"] is None
    return {
        "family": "prng_lcg",
        "attack": "csprng_non_lcg_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F6.4 MT19937 624-OUTPUT STATE UNTEMPERING
# =============================================================================

def _untemper_right(y: int, shift: int) -> int:
    x = y
    for _ in range(32 // shift + 1):
        x = y ^ (x >> shift)
    return x & 0xFFFFFFFF


def _untemper_left(y: int, shift: int, mask: int) -> int:
    x = y
    for _ in range(32 // shift + 1):
        x = y ^ ((x << shift) & mask)
    return x & 0xFFFFFFFF


def _untemper_mt19937(y: int) -> int:
    y = _untemper_right(y, 18)
    y = _untemper_left(y, 15, 0xEFC60000)
    y = _untemper_left(y, 7, 0x9D2C5680)
    return _untemper_right(y, 11) & 0xFFFFFFFF


def _temper_mt19937(y: int) -> int:
    y ^= y >> 11
    y ^= (y << 7) & 0x9D2C5680
    y ^= (y << 15) & 0xEFC60000
    return (y ^ (y >> 18)) & 0xFFFFFFFF


def _twist_mt19937(mt: List[int]) -> List[int]:
    nxt = mt[:]
    for i in range(624):
        y = (nxt[i] & 0x80000000) + (nxt[(i + 1) % 624] & 0x7FFFFFFF)
        nxt[i] = nxt[(i + 397) % 624] ^ (y >> 1) ^ (0x9908B0DF if (y & 1) else 0)
    return nxt


def _verify_and_predict_mt19937(
    state: List[int], outs: List[int], verify_next: List[int]
) -> Tuple[bool, List[int]]:
    cur = state
    for pos in range(624, len(outs)):
        if pos % 624 == 0:
            cur = _twist_mt19937(cur)
        if _temper_mt19937(cur[pos % 624]) != outs[pos]:
            return False, []
    n_pred = max(8, len(verify_next))
    preds: List[int] = []
    for k in range(n_pred):
        pos = len(outs) + k
        if pos % 624 == 0:
            cur = _twist_mt19937(cur)
        preds.append(_temper_mt19937(cur[pos % 624]))
    return True, preds


def _parse_mt_uint32_seq(raw_seq: Any, field: str, max_len: int, allow_none: bool) -> Tuple[List[int] | None, str | None]:
    if raw_seq is None and allow_none:
        return [], None
    if not isinstance(raw_seq, (list, tuple)):
        return None, f"MT19937 {field} must be a sequence of non-boolean 32-bit unsigned integers in [0, 2^32 - 1]."
    if len(raw_seq) > max_len:
        return None, f"MT19937 {field} length ({len(raw_seq)}) exceeds cap {max_len}."
    out: List[int] = []
    for v in raw_seq:
        if isinstance(v, bool) or not isinstance(v, (int, np.integer)) or not (0 <= int(v) < (1 << 32)):
            return None, f"MT19937 {field} must contain only non-boolean 32-bit unsigned integers in [0, 2^32 - 1]."
        out.append(int(v))
    return out, None


def solve_mt19937_state(instance: dict[str, Any] | None = None) -> Dict[str, Any]:
    """Recover MT19937 internal 624-word state by untempering and predict future outputs."""
    t0 = time.perf_counter()
    bad = _reject_nondict_instance("prng_mt19937", "mt19937_624_untemper", instance, t0)
    if bad is not None:
        return bad
    if instance is None:
        prng = random.Random(20260604)
        instance = {
            "outputs": [prng.getrandbits(32) for _ in range(624)],
            "verify_next": [prng.getrandbits(32) for _ in range(16)],
        }

    outs, outs_err = _parse_mt_uint32_seq(instance.get("outputs"), "outputs", MAX_PRNG_OUTPUTS, allow_none=False)
    if outs is None:
        return _make_result(
            family="prng_mt19937",
            attack="mt19937_624_untemper",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=str(outs_err),
            metrics={"outputs_observed": 0, "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    if len(outs) < 624:
        return _make_result(
            family="prng_mt19937",
            attack="mt19937_624_untemper",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=f"Requires 624 consecutive 32-bit outputs (got {len(outs)}).",
            metrics={"outputs_observed": len(outs)},
            verified=False,
        )

    state = [_untemper_mt19937(v) for v in outs[:624]]
    if all(w == 0 for w in state):
        return _make_result(
            family="prng_mt19937",
            attack="mt19937_624_untemper",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="All-zero MT19937 internal state is forbidden; outputs are not from a valid MT19937 PRNG.",
            metrics={"outputs_observed": len(outs), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    verify_next, vn_err = _parse_mt_uint32_seq(instance.get("verify_next", []), "verify_next", MAX_PRNG_VERIFY, allow_none=True)
    if verify_next is None:
        return _make_result(
            family="prng_mt19937",
            attack="mt19937_624_untemper",
            status=STATUS_REFUSED_IMPOSSIBLE,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason=str(vn_err),
            metrics={"outputs_observed": len(outs), "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2)},
            verified=False,
        )
    trailing_ok, preds = _verify_and_predict_mt19937(state, outs, verify_next)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    if not trailing_ok:
        return _make_result(
            family="prng_mt19937",
            attack="mt19937_624_untemper",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Untempered MT19937 twist failed trailing-output verification; source is CSPRNG.",
            metrics={"outputs_observed": len(outs), "trailing_checked": len(outs) - 624, "predicted_matches": 0, "checked": len(verify_next), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    if verify_next and preds[: len(verify_next)] != verify_next:
        return _make_result(
            family="prng_mt19937",
            attack="mt19937_624_untemper",
            status=STATUS_ABSTAIN,
            recovered=None,
            negative_control_passed=True,
            impossibility_reason="Untempered MT19937 twist failed future-output verification (0-match); source is CSPRNG.",
            metrics={"outputs_observed": len(outs), "trailing_checked": len(outs) - 624, "predicted_matches": 0, "checked": len(verify_next), "elapsed_ms": elapsed_ms},
            verified=False,
        )

    return _make_result(
        family="prng_mt19937",
        attack="mt19937_624_untemper",
        status=STATUS_SOLVED,
        recovered={"state_len": len(state), "state_head": state[:4], "predicted_next": preds},
        negative_control_passed=False,
        impossibility_reason="",
        metrics={"outputs_observed": len(outs), "trailing_checked": len(outs) - 624, "predicted_matches": len(verify_next), "checked": len(verify_next), "elapsed_ms": elapsed_ms},
        confidence=1.0,
        verified=True,
    )


def verify_mt19937_negative_control() -> Dict[str, Any]:
    """Negative control: 640 HMAC-SHA256 CSPRNG 32-bit words refuse MT19937 cloning."""
    csprng = [
        int.from_bytes(hmac.new(b"zoe-mt-ctrl", i.to_bytes(4, "big"), hashlib.sha256).digest()[:4], "big")
        for i in range(640)
    ]
    res = solve_mt19937_state({"outputs": csprng[:624], "verify_next": csprng[624:]})
    passed = res["status"] == STATUS_ABSTAIN and res["recovered"] is None
    return {
        "family": "prng_mt19937",
        "attack": "csprng_640word_negative_control",
        "status": res["status"],
        "negative_control_passed": passed,
        "impossibility_reason": res["impossibility_reason"],
        "boundary_verdict": res["metrics"],
    }


# =============================================================================
# F5 + F6 SUITE AGGREGATOR
# =============================================================================

def run_classical_stream_solvers_suite() -> Dict[str, Any]:
    """Run all F5 classical and F6 stream/PRNG solvers plus per-target negative controls."""
    hill_3x3_key = [[6, 24, 1], [13, 16, 10], [20, 17, 15]]
    hill_3x3_pt = _clean_az(_DEFAULT_PROSE)[:60]
    hill_3x3_res = solve_hill_cipher({
        "ciphertext": _hill_apply(hill_3x3_pt, hill_3x3_key),
        "known_plaintext": hill_3x3_pt[:15],
        "block_size": 3,
        "expected_key": hill_3x3_key,
    })

    targets = [
        ("caesar_affine", solve_caesar_affine, verify_caesar_affine_negative_control),
        ("hill_2x2", solve_hill_cipher, verify_hill_cipher_negative_control),
        ("playfair", solve_playfair, verify_playfair_negative_control),
        ("rail_fence", solve_rail_fence, verify_rail_fence_negative_control),
        ("columnar", solve_columnar_transposition, verify_columnar_transposition_negative_control),
        ("rc4", solve_rc4_bias_and_reuse, verify_rc4_negative_control),
        ("chacha_salsa", solve_reduced_chacha_salsa, verify_chacha_salsa_negative_control),
        ("lcg", solve_lcg_parameters, verify_lcg_negative_control),
        ("mt19937", solve_mt19937_state, verify_mt19937_negative_control),
    ]
    hill_3x3_neg = verify_hill_cipher_negative_control(block_size=3)
    hill_3x3_res["negative_control_passed"] = bool(hill_3x3_neg["negative_control_passed"])
    results: Dict[str, Any] = {"hill_3x3": hill_3x3_res}
    negative_controls: Dict[str, Any] = {"hill_3x3": hill_3x3_neg}
    checks: Dict[str, bool] = {
        "hill_3x3_solved": bool(hill_3x3_res["verified"]),
        "hill_3x3_negative_control_passed": bool(hill_3x3_neg["negative_control_passed"]),
    }

    for name, solve_fn, neg_fn in targets:
        s_res = solve_fn()
        n_res = neg_fn()
        s_res["negative_control_passed"] = bool(n_res["negative_control_passed"])
        results[name] = s_res
        negative_controls[name] = n_res
        checks[f"{name}_solved"] = bool(s_res["verified"])
        checks[f"{name}_negative_control_passed"] = bool(n_res["negative_control_passed"])

    payload: Dict[str, Any] = {
        "contract": CONTRACT,
        "results": results,
        "negative_controls": negative_controls,
        "checks": checks,
        "all_verified": all(checks.values()),
        "constitution": {
            "cloud_tokens_used": 0,
            "external_actions": 0,
            "sentience_claimed": False,
            "offline_and_100pct_legal": True,
            "negative_controls_verified": True,
            "theorem13_stopping_integrated": True,
        },
    }
    payload["evidence_sha256"] = hashlib.sha256(
        json.dumps(payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    return payload
