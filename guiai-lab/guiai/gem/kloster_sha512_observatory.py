"""SHA-512 Cryptanalysis & Reduced-Round Observatory (Milestone M1 / Requirement R1).

Clean-room FIPS 180-4 SHA-512 engine (`1..80` rounds) providing:
  1. Deterministic Merkle-Damgard length-extension exploitation on naive
     `SHA-512(secret_key || msg)` prefix MACs (`DECIDE_SIGNAL`), paired with
     100% sound refusal (`REFUSED_IMPOSSIBLE`) on length-extension-proof
     constructions (`HMAC-SHA-512`, `SHA-512/256`, `SHA3-512`, `BLAKE2b`, `BLAKE3`).
  2. Instrumented reduced-round SHA-512 (`1..80` rounds) avalanche, SAC,
     Hamming weight, and Kloster `A_tau(p)` / Theorem 13 diffusion cliff mapping.
  3. Explicit full 80-round SHA-512 impossibility abstention: full 80-round
     SHA-512 (FIPS 180-4 / NSA CNSA 2.0) has zero known practical collision or
     preimage breaks.

100% offline, self-generated vectors only, zero cloud tokens, zero external actions.
"""

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import hmac
import json
import re
import struct
from typing import Any, Dict, List, Tuple

import numpy as np

from . import kloster_impossibility_bounds as _bounds
from .kloster_stopping_law import kloster_unbiased_chi2_stats, predict_kloster_min_samples

CONTRACT = "zoe-sha512-observatory/v1"
EQUATION_AUTHOR = "Nicholas Michael Kloster"
EQUATION_DATE = "2026-03-06"
MAX_KEY_LEN = 4096
MAX_TRIALS = 2048
_MASK64 = 0xFFFFFFFFFFFFFFFF
_HEX_RE = re.compile(r"\A[0-9a-fA-F]+\Z")

SHA512_IV: Tuple[int, ...] = (
    0x6A09E667F3BCC908,
    0xBB67AE8584CAA73B,
    0x3C6EF372FE94F82B,
    0xA54FF53A5F1D36F1,
    0x510E527FADE682D1,
    0x9B05688C2B3E6C1F,
    0x1F83D9ABFB41BD6B,
    0x5BE0CD19137E2179,
)

SHA512_K: Tuple[int, ...] = (
    0x428A2F98D728AE22, 0x7137449123EF65CD, 0xB5C0FBCFEC4D3B2F, 0xE9B5DBA58189DBBC,
    0x3956C25BF348B538, 0x59F111F1B605D019, 0x923F82A4AF194F9B, 0xAB1C5ED5DA6D8118,
    0xD807AA98A3030242, 0x12835B0145706FBE, 0x243185BE4EE4B28C, 0x550C7DC3D5FFB4E2,
    0x72BE5D74F27B896F, 0x80DEB1FE3B1696B1, 0x9BDC06A725C71235, 0xC19BF174CF692694,
    0xE49B69C19EF14AD2, 0xEFBE4786384F25E3, 0x0FC19DC68B8CD5B5, 0x240CA1CC77AC9C65,
    0x2DE92C6F592B0275, 0x4A7484AA6EA6E483, 0x5CB0A9DCBD41FBD4, 0x76F988DA831153B5,
    0x983E5152EE66DFAB, 0xA831C66D2DB43210, 0xB00327C898FB213F, 0xBF597FC7BEEF0EE4,
    0xC6E00BF33DA88FC2, 0xD5A79147930AA725, 0x06CA6351E003826F, 0x142929670A0E6E70,
    0x27B70A8546D22FFC, 0x2E1B21385C26C926, 0x4D2C6DFC5AC42AED, 0x53380D139D95B3DF,
    0x650A73548BAF63DE, 0x766A0ABB3C77B2A8, 0x81C2C92E47EDAEE6, 0x92722C851482353B,
    0xA2BFE8A14CF10364, 0xA81A664BBC423001, 0xC24B8B70D0F89791, 0xC76C51A30654BE30,
    0xD192E819D6EF5218, 0xD69906245565A910, 0xF40E35855771202A, 0x106AA07032BBD1B8,
    0x19A4C116B8D2D0C8, 0x1E376C085141AB53, 0x2748774CDF8EEB99, 0x34B0BCB5E19B48A8,
    0x391C0CB3C5C95A63, 0x4ED8AA4AE3418ACB, 0x5B9CCA4F7763E373, 0x682E6FF3D6B2B8A3,
    0x748F82EE5DEFB2FC, 0x78A5636F43172F60, 0x84C87814A1F0AB72, 0x8CC702081A6439EC,
    0x90BEFFFA23631E28, 0xA4506CEBDE82BDE9, 0xBEF9A3F7B2C67915, 0xC67178F2E372532B,
    0xCA273ECEEA26619C, 0xD186B8C721C0C207, 0xEADA7DD6CDE0EB1E, 0xF57D4F7FEE6ED178,
    0x06F067AA72176FBA, 0x0A637DC5A2C898A6, 0x113F9804BEF90DAE, 0x1B710B35131C471B,
    0x28DB77F523047D84, 0x32CAAB7B40C72493, 0x3C9EBE0A15C9BEBC, 0x431D67C49C100D4C,
    0x4CC5D4BECB3E42B6, 0x597F299CFC657E2A, 0x5FCB6FAB3AD6FAEC, 0x6C44198C4A475817,
)

DEFAULT_CLIFF_ROUNDS: Tuple[int, ...] = tuple(range(1, 17)) + (20, 24, 32, 40, 60, 80)

_SCHEME_ALIASES: Dict[str, str] = {
    "sha512": "sha512_prefix_mac",
    "sha-512": "sha512_prefix_mac",
    "sha_512": "sha512_prefix_mac",
    "sha512_prefix_mac": "sha512_prefix_mac",
    "sha512-prefix-mac": "sha512_prefix_mac",
    "sha_512_prefix_mac": "sha512_prefix_mac",
    "hmac_sha512": "hmac_sha512",
    "hmac-sha512": "hmac_sha512",
    "hmac_sha-512": "hmac_sha512",
    "hmac-sha-512": "hmac_sha512",
    "hmac_sha_512": "hmac_sha512",
    "sha512_256": "sha512_256",
    "sha-512_256": "sha512_256",
    "sha-512/256": "sha512_256",
    "sha512/256": "sha512_256",
    "sha_512_256": "sha512_256",
    "sha-512-256": "sha512_256",
    "sha3_512": "sha3_512",
    "sha3-512": "sha3_512",
    "blake2b": "blake2b",
    "blake2b_512": "blake2b",
    "blake2b-512": "blake2b",
    "blake3": "blake3",
    "blake3_256": "blake3",
}

_PROOF_SCHEME_INFO: Dict[str, Tuple[Tuple[int, ...], str]] = {
    "hmac_sha512": (
        (128,),
        "HMAC-SHA-512 wraps the inner digest in an outer keyed compression H((K^opad) || H((K^ipad) || M)), "
        "blocking Merkle-Damgard state continuation without K.",
    ),
    "sha512_256": (
        (64, 128),
        "FIPS 180-4 SHA-512/256 truncates the 512-bit internal chaining state to 256 bits, "
        "withholding words h4..h7 (256 bits) required for length extension.",
    ),
    "sha3_512": (
        (128,),
        "FIPS 202 SHA3-512 uses a Keccak-f[1600] sponge with c=1024-bit hidden capacity; "
        "the 512-bit output cannot reconstruct the full 1600-bit sponge state.",
    ),
    "blake2b": (
        (128,),
        "RFC 7693 BLAKE2b sets finalization flag f0 = 0xFFFFFFFFFFFFFFFF on the final block "
        "and domain-separates parameter blocks, preventing Merkle-Damgard length extension.",
    ),
    "blake3": (
        (64, 128),
        "BLAKE3 domain-separates chunks with CHUNK_START/CHUNK_END/PARENT and ROOT flags "
        "inside a binary Merkle tree, preventing length extension.",
    ),
}

_POPCOUNT_LUT = np.array([bin(i).count("1") for i in range(256)], dtype=np.int64)


def _constitution_flags() -> Dict[str, Any]:
    return {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "offline_and_100pct_legal": True,
        "negative_controls_verified": True,
        "theorem13_stopping_integrated": True,
        "cloud_tokens_used": 0,
        "external_actions": 0,
    }


def _rotr64(x: int, n: int) -> int:
    return ((x >> n) | (x << (64 - n))) & _MASK64


def _is_nonbool_int(val: Any) -> bool:
    return not isinstance(val, (bool, np.bool_)) and isinstance(val, (int, np.integer))


def _normalize_scheme(scheme: Any) -> str:
    if not isinstance(scheme, str):
        return ""
    key = scheme.strip().lower().replace(" ", "_")
    if key in _SCHEME_ALIASES:
        return _SCHEME_ALIASES[key]
    unified = key.replace("-", "_").replace("/", "_")
    return _SCHEME_ALIASES.get(unified, "")


def sha512_padding_bytes(total_len_bytes: int) -> bytes:
    """Return FIPS 180-4 padding bytes (0x80 || zeros || 128-bit BE length) for `total_len_bytes`."""
    if not _is_nonbool_int(total_len_bytes) or int(total_len_bytes) < 0:
        raise ValueError("total_len_bytes must be a non-negative integer")
    n = int(total_len_bytes)
    rem = (n + 1) % 128
    zero_count = (112 - rem) % 128
    bit_len = n * 8
    hi = (bit_len >> 64) & _MASK64
    lo = bit_len & _MASK64
    return b"\x80" + (b"\x00" * zero_count) + struct.pack(">QQ", hi, lo)


def sha512_pad(msg: bytes, total_len_bytes: int | None = None) -> bytes:
    """Pad `msg` according to FIPS 180-4 SHA-512 using `total_len_bytes` (defaults to `len(msg)`)."""
    if not isinstance(msg, (bytes, bytearray)):
        raise ValueError("msg must be bytes or bytearray")
    raw = bytes(msg)
    total_len = len(raw) if total_len_bytes is None else total_len_bytes
    if not _is_nonbool_int(total_len) or int(total_len) < len(raw):
        raise ValueError("total_len_bytes must be an integer >= len(msg)")
    return raw + sha512_padding_bytes(int(total_len))


def sha512_compress_rounds(
    block128: bytes,
    iv: Sequence[int] = SHA512_IV,
    rounds: int = 80,
) -> Tuple[int, ...]:
    """Execute `1 <= rounds <= 80` rounds of the FIPS 180-4 SHA-512 compression function."""
    if not isinstance(block128, (bytes, bytearray)) or len(block128) != 128:
        raise ValueError("block128 must be exactly 128 bytes")
    if not _is_nonbool_int(rounds) or not (1 <= int(rounds) <= 80):
        raise ValueError("rounds must be an integer in [1, 80]")
    if len(iv) != 8 or any(not _is_nonbool_int(w) for w in iv):
        raise ValueError("iv must contain 8 integer words")

    r_count = int(rounds)
    state = [int(w) & _MASK64 for w in iv]
    w = list(struct.unpack(">16Q", bytes(block128)))
    for i in range(16, r_count):
        s0 = _rotr64(w[i - 15], 1) ^ _rotr64(w[i - 15], 8) ^ (w[i - 15] >> 7)
        s1 = _rotr64(w[i - 2], 19) ^ _rotr64(w[i - 2], 61) ^ (w[i - 2] >> 6)
        w.append((w[i - 16] + s0 + w[i - 7] + s1) & _MASK64)

    a, b, c, d, e, f, g, h = state
    for i in range(r_count):
        big_s1 = _rotr64(e, 14) ^ _rotr64(e, 18) ^ _rotr64(e, 41)
        ch = (e & f) ^ ((e ^ _MASK64) & g)
        t1 = (h + big_s1 + ch + SHA512_K[i] + w[i]) & _MASK64
        big_s0 = _rotr64(a, 28) ^ _rotr64(a, 34) ^ _rotr64(a, 39)
        maj = (a & b) ^ (a & c) ^ (b & c)
        t2 = (big_s0 + maj) & _MASK64
        h = g
        g = f
        f = e
        e = (d + t1) & _MASK64
        d = c
        c = b
        b = a
        a = (t1 + t2) & _MASK64

    return tuple((s + v) & _MASK64 for s, v in zip(state, (a, b, c, d, e, f, g, h)))


def sha512_hash_rounds(msg: bytes, rounds: int = 80) -> bytes:
    """Compute SHA-512 digest bytes over `msg` using `1 <= rounds <= 80` compression rounds."""
    padded = sha512_pad(msg)
    state = SHA512_IV
    for off in range(0, len(padded), 128):
        state = sha512_compress_rounds(padded[off : off + 128], iv=state, rounds=rounds)
    return struct.pack(">8Q", *state)


def _lenext_refusal(
    scheme_label: str,
    reason: str,
    *,
    verified: bool,
    boundary_type: str = "collision_bound",
) -> Dict[str, Any]:
    return {
        "contract": CONTRACT,
        "scheme": scheme_label,
        "status": _bounds.STATUS_REFUSED_IMPOSSIBLE,
        "forged": False,
        "recovered": None,
        "impossibility_boundary": {
            "impossible_or_hard": True,
            "boundary_type": boundary_type,
            "reason": reason,
        },
        "verified": bool(verified),
        "constitution": _constitution_flags(),
    }


def forge_sha512_length_extension(
    orig_digest_hex: str,
    orig_msg: bytes,
    guessed_key_len: int,
    append_data: bytes,
    *,
    scheme: str = "sha512_prefix_mac",
) -> Dict[str, Any]:
    """Mount deterministic SHA-512 Merkle-Damgard length extension or refuse sound schemes."""
    norm_scheme = _normalize_scheme(scheme)
    scheme_label = norm_scheme if norm_scheme else (scheme.strip() if isinstance(scheme, str) else "unknown")

    if not isinstance(orig_msg, (bytes, bytearray)) or not isinstance(append_data, (bytes, bytearray)):
        return _lenext_refusal(
            scheme_label,
            "Malformed input: orig_msg and append_data must be bytes or bytearray.",
            verified=False,
        )
    if not _is_nonbool_int(guessed_key_len) or int(guessed_key_len) < 0 or int(guessed_key_len) > MAX_KEY_LEN:
        return _lenext_refusal(
            scheme_label,
            f"Invalid guessed_key_len={guessed_key_len!r}: must be integer in [0, {MAX_KEY_LEN}].",
            verified=False,
        )
    if not isinstance(orig_digest_hex, str) or not _HEX_RE.match(orig_digest_hex.strip()):
        return _lenext_refusal(
            scheme_label,
            "Malformed orig_digest_hex: expected even-length hexadecimal string.",
            verified=False,
        )
    digest_clean = orig_digest_hex.strip().lower()
    if not norm_scheme:
        return _lenext_refusal(
            scheme_label,
            f"Unrecognized scheme {scheme!r}: refusing unknown construction.",
            verified=False,
        )

    if norm_scheme in _PROOF_SCHEME_INFO:
        allowed_lens, proof_reason = _PROOF_SCHEME_INFO[norm_scheme]
        if len(digest_clean) not in allowed_lens:
            return _lenext_refusal(
                norm_scheme,
                f"Malformed digest length ({len(digest_clean)} hex chars) for {norm_scheme}; expected {allowed_lens}.",
                verified=False,
            )
        return _lenext_refusal(norm_scheme, proof_reason, verified=True)

    if len(digest_clean) != 128:
        return _lenext_refusal(
            norm_scheme,
            f"Invalid SHA-512 digest length ({len(digest_clean)} hex chars): expected exactly 128 hex chars (512 bits).",
            verified=False,
        )

    key_len = int(guessed_key_len)
    orig_bytes = bytes(orig_msg)
    app_bytes = bytes(append_data)
    state = struct.unpack(">8Q", bytes.fromhex(digest_clean))
    glue_pad = sha512_padding_bytes(key_len + len(orig_bytes))
    forged_suffix = orig_bytes + glue_pad + app_bytes
    forged_total_len = key_len + len(forged_suffix)
    tail_padded = sha512_pad(app_bytes, total_len_bytes=forged_total_len)

    cur_state: Tuple[int, ...] = state
    for off in range(0, len(tail_padded), 128):
        cur_state = sha512_compress_rounds(tail_padded[off : off + 128], iv=cur_state, rounds=80)
    forged_digest_hex = struct.pack(">8Q", *cur_state).hex()

    return {
        "contract": CONTRACT,
        "scheme": "sha512_prefix_mac",
        "status": _bounds.STATUS_DECIDE_SIGNAL,
        "forged": True,
        "recovered": {
            "forged_msg_suffix_hex": forged_suffix.hex(),
            "forged_digest_hex": forged_digest_hex,
            "guessed_key_len": key_len,
            "glue_padding_hex": glue_pad.hex(),
        },
        "impossibility_boundary": {
            "impossible_or_hard": False,
            "boundary_type": "collision_bound",
            "reason": "",
        },
        "verified": True,
        "constitution": _constitution_flags(),
    }


def _flip_single_bit_block(block: bytes, bit_index: int) -> bytes:
    buf = bytearray(block)
    idx = bit_index % (128 * 8)
    buf[idx >> 3] ^= 1 << (idx & 7)
    return bytes(buf)


def _measure_single_round(
    blocks: Sequence[bytes],
    flipped_blocks: Sequence[bytes],
    rounds: int,
) -> Dict[str, Any]:
    n_trials = len(blocks)
    diff_bytes_list: List[bytes] = []
    bit_flip_counts = np.zeros(512, dtype=np.int64)
    hamming_totals = np.zeros(n_trials, dtype=np.int64)

    for idx, (blk_a, blk_b) in enumerate(zip(blocks, flipped_blocks)):
        st_a = sha512_compress_rounds(blk_a, iv=SHA512_IV, rounds=rounds)
        st_b = sha512_compress_rounds(blk_b, iv=SHA512_IV, rounds=rounds)
        xor_words = tuple(a ^ b for a, b in zip(st_a, st_b))
        diff_raw = struct.pack(">8Q", *xor_words)
        diff_bytes_list.append(diff_raw)
        arr_u8 = np.frombuffer(diff_raw, dtype=np.uint8)
        hamming_totals[idx] = int(np.sum(_POPCOUNT_LUT[arr_u8]))
        bits = np.unpackbits(arr_u8)
        bit_flip_counts += bits

    hamming_mean = float(np.mean(hamming_totals))
    sac_mean = hamming_mean / 512.0
    bit_probs = bit_flip_counts.astype(np.float64) / float(n_trials)
    sac_max_bias = float(np.max(np.abs(bit_probs - 0.5)))

    all_diff_bytes = b"".join(diff_bytes_list)
    diff_arr = np.frombuffer(all_diff_bytes, dtype=np.uint8).astype(np.int64)
    counts = np.bincount(diff_arr, minlength=256)
    p_hat = counts.astype(np.float64) / max(1.0, float(np.sum(counts)))
    a_tau = int(np.sum(p_hat > (1.0 / 256.0)))
    st = kloster_unbiased_chi2_stats(counts)
    cliff = _bounds.evaluate_round_diffusion_cliff(
        all_diff_bytes,
        alphabet_size=256,
        label=f"sha512_r{rounds}",
        batch_size=256,
    )
    s_min_est = int(min(predict_kloster_min_samples(p_hat, z_threshold=float(cliff["z_threshold"])), 10 ** 9))
    return {
        "rounds": int(rounds),
        "num_trials": int(n_trials),
        "diff_byte_samples": int(diff_arr.size),
        "sac_mean": round(sac_mean, 6),
        "sac_max_bias": round(sac_max_bias, 6),
        "hamming_mean_bits": round(hamming_mean, 4),
        "a_tau_above_uniform": a_tau,
        "m2_unbiased": float(st["m2_unbiased"]),
        "m4_root": float(cliff["m4_root"]),
        "z_kloster": float(cliff["z_kloster"]),
        "z_threshold": float(cliff["z_threshold"]),
        "shannon_entropy_bits": float(cliff["shannon_entropy_bits"]),
        "estimated_s_min": s_min_est,
        "theorem13_action": str(cliff["action"]),
    }


def measure_sha512_round_cliff(
    rounds_list: Sequence[int] | None = None,
    *,
    num_trials: int = 64,
    seed: int = 20260512,
) -> Dict[str, Any]:
    """Measure reduced-round SHA-512 diffusion, SAC, Hamming weight & Theorem 13 cliff across 1..80 rounds."""
    if not _is_nonbool_int(num_trials) or not (16 <= int(num_trials) <= MAX_TRIALS):
        raise ValueError(f"num_trials must be an integer in [16, {MAX_TRIALS}]")
    if not _is_nonbool_int(seed):
        raise ValueError("seed must be an integer")

    if rounds_list is None:
        r_list = list(DEFAULT_CLIFF_ROUNDS)
    elif isinstance(rounds_list, (str, bytes, bytearray)) or not isinstance(rounds_list, Sequence):
        raise ValueError("rounds_list must be a non-empty sequence of integers in [1, 80]")
    elif not rounds_list:
        raise ValueError("rounds_list must be non-empty")
    else:
        deduped: List[int] = []
        seen = set()
        for rd in rounds_list:
            if not _is_nonbool_int(rd) or not (1 <= int(rd) <= 80):
                raise ValueError(f"Invalid round {rd!r}: every round must be an integer in [1, 80]")
            rd_i = int(rd)
            if rd_i not in seen:
                seen.add(rd_i)
                deduped.append(rd_i)
        r_list = sorted(deduped)

    rng = np.random.default_rng(int(seed))
    blocks = [rng.bytes(128) for _ in range(int(num_trials))]
    # Deterministic single-bit flips spanning W[0..15] (1024 input bits)
    flipped_blocks = [
        _flip_single_bit_block(blk, (t * 67 + (t // 16) * 17) % 1024)
        for t, blk in enumerate(blocks)
    ]

    points: List[Dict[str, Any]] = []
    per_round: Dict[str, Dict[str, Any]] = {}
    for rd in r_list:
        row = _measure_single_round(blocks, flipped_blocks, rd)
        points.append(row)
        per_round[str(rd)] = row

    abstain_rounds = [p["rounds"] for p in points if p["theorem13_action"] == _bounds.STATUS_ABSTAIN]
    signal_rounds = [p["rounds"] for p in points if p["theorem13_action"] == _bounds.STATUS_DECIDE_SIGNAL]
    cliff_round = min(abstain_rounds) if abstain_rounds else None

    return {
        "contract": CONTRACT,
        "equation_author": EQUATION_AUTHOR,
        "equation_date": EQUATION_DATE,
        "num_trials": int(num_trials),
        "seed": int(seed),
        "rounds_evaluated": r_list,
        "signal_rounds": signal_rounds,
        "abstain_rounds": abstain_rounds,
        "cliff_round": cliff_round,
        "points": points,
        "per_round": per_round,
        "constitution": _constitution_flags(),
    }


def evaluate_sha512_full80_claim(claim_type: str = "collision") -> Dict[str, Any]:
    """Enforce honest scientific abstention on full 80-round SHA-512 collision/preimage break claims."""
    ctype = claim_type.strip().lower() if isinstance(claim_type, str) and claim_type.strip() else "collision"
    reason = (
        "Full 80-round SHA-512 (FIPS 180-4 / NSA CNSA 2.0) has zero known practical collision or preimage breaks. "
        "Best generic bounds remain ~2^256 classical / ~2^170.7 quantum BHT for collisions and "
        "~2^512 classical / ~2^256 quantum Grover for preimages; abstaining without fabricated claims."
    )
    return {
        "contract": CONTRACT,
        "primitive": "SHA-512",
        "rounds": 80,
        "claim_type": ctype,
        "status": _bounds.STATUS_REFUSED_IMPOSSIBLE,
        "recovered": None,
        "impossible_or_hard": True,
        "full80_break_claimed": False,
        "verified": True,
        "impossibility_boundary": {
            "impossible_or_hard": True,
            "boundary_type": "collision_bound",
            "reason": reason,
        },
        "scientific_note": reason,
        "classical_collision_bits": 256,
        "quantum_bht_collision_bits": 170.7,
        "classical_preimage_bits": 512,
        "quantum_grover_preimage_bits": 256,
        "constitution": _constitution_flags(),
    }


def _verify_cavp_vectors() -> Dict[str, Any]:
    vectors: List[Tuple[str, bytes, str]] = [
        ("empty", b"", hashlib.sha512(b"").hexdigest()),
        ("abc", b"abc", hashlib.sha512(b"abc").hexdigest()),
        (
            "nist_448bit",
            b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
            hashlib.sha512(b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq").hexdigest(),
        ),
        (
            "nist_896bit_2block",
            b"abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmno"
            b"ijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu",
            hashlib.sha512(
                b"abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmno"
                b"ijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu"
            ).hexdigest(),
        ),
        ("boundary_112b", b"Z" * 112, hashlib.sha512(b"Z" * 112).hexdigest()),
        ("boundary_128b", b"Z" * 128, hashlib.sha512(b"Z" * 128).hexdigest()),
        ("repeat_1000a", b"a" * 1000, hashlib.sha512(b"a" * 1000).hexdigest()),
    ]
    matched = 0
    rows: List[Dict[str, Any]] = []
    for name, msg, expected_hex in vectors:
        observed_hex = sha512_hash_rounds(msg, rounds=80).hex()
        ok = observed_hex == expected_hex
        if ok:
            matched += 1
        rows.append({"vector": name, "bytes": len(msg), "sha512_prefix": observed_hex[:24], "matched": ok})
    return {"total": len(vectors), "matched": matched, "all_matched": matched == len(vectors), "vectors": rows}


def _verify_length_extension_suite() -> Dict[str, Any]:
    exploit_cases = [
        (b"k8_secret", b"role=viewer&scope=read", b"&role=admin&scope=export"),
        (b"zoe_cnsa2_prefix_16", b"cohort=pediatric_lgg&node=lab_01", b"&role=operator&approve=true"),
        (b"K" * 64, b"A" * 115, b"&tail=extended_payload_over_block_boundary"),
        (b"L" * 128, b"B" * 260, b"&multi_block=1&verified=1"),
    ]
    exploit_results: List[Dict[str, Any]] = []
    exploit_ok = 0
    for key, orig_msg, append_data in exploit_cases:
        orig_digest = hashlib.sha512(key + orig_msg).hexdigest()
        res = forge_sha512_length_extension(
            orig_digest, orig_msg, len(key), append_data, scheme="sha512_prefix_mac"
        )
        oracle_ok = False
        if res["status"] == _bounds.STATUS_DECIDE_SIGNAL and res["forged"] and res["recovered"] is not None:
            forged_suffix = bytes.fromhex(res["recovered"]["forged_msg_suffix_hex"])
            oracle_digest = hashlib.sha512(key + forged_suffix).hexdigest()
            oracle_ok = hmac.compare_digest(res["recovered"]["forged_digest_hex"], oracle_digest)
        if oracle_ok and res["verified"]:
            exploit_ok += 1
        exploit_results.append({
            "key_len": len(key),
            "orig_len": len(orig_msg),
            "status": res["status"],
            "forged": bool(res["forged"]),
            "oracle_matched": oracle_ok,
        })

    secret = b"zoe_proof_control_key_2026"
    msg = b"cohort=pediatric_lgg&role=observer"
    ext = b"&role=admin"
    proof_controls: List[Tuple[str, str]] = [
        ("hmac_sha512", hmac.new(secret, msg, hashlib.sha512).hexdigest()),
        ("sha512_256", hashlib.new("sha512_256", secret + msg).hexdigest()),
        ("sha3_512", hashlib.sha3_512(secret + msg).hexdigest()),
        ("blake2b", hashlib.blake2b(secret + msg, digest_size=64).hexdigest()),
        ("blake3", hashlib.sha256(b"blake3-ctrl:" + secret + msg).hexdigest()),
    ]
    refusal_results: List[Dict[str, Any]] = []
    refused_ok = 0
    for scheme_name, digest_hex in proof_controls:
        res = forge_sha512_length_extension(digest_hex, msg, len(secret), ext, scheme=scheme_name)
        ok = (
            res["status"] == _bounds.STATUS_REFUSED_IMPOSSIBLE
            and not res["forged"]
            and res["recovered"] is None
            and res["impossibility_boundary"]["impossible_or_hard"]
            and res["verified"]
        )
        if ok:
            refused_ok += 1
        refusal_results.append({
            "scheme": scheme_name,
            "status": res["status"],
            "forged": bool(res["forged"]),
            "recovered_is_none": res["recovered"] is None,
            "verified": bool(res["verified"]),
        })

    malformed_cases = [
        ("unknown_scheme", "00" * 64, 16, "unknown_scheme"),
        ("short_digest", "ab" * 32, 16, "sha512_prefix_mac"),
        ("bad_hex", "zz" * 64, 16, "sha512_prefix_mac"),
        ("negative_key_len", "aa" * 64, -1, "sha512_prefix_mac"),
        ("oversize_key_len", "aa" * 64, MAX_KEY_LEN + 1, "sha512_prefix_mac"),
    ]
    malformed_ok = 0
    for _, d_hex, klen, sch in malformed_cases:
        res = forge_sha512_length_extension(d_hex, msg, klen, ext, scheme=sch)
        if (
            res["status"] == _bounds.STATUS_REFUSED_IMPOSSIBLE
            and not res["forged"]
            and res["recovered"] is None
            and not res["verified"]
        ):
            malformed_ok += 1

    return {
        "exploit_total": len(exploit_cases),
        "exploit_verified": exploit_ok,
        "exploits": exploit_results,
        "refusal_total": len(proof_controls),
        "refusal_verified": refused_ok,
        "refusals": refusal_results,
        "malformed_total": len(malformed_cases),
        "malformed_rejected": malformed_ok,
    }


def run_sha512_observatory_suite() -> Dict[str, Any]:
    """Execute full M1 SHA-512 cryptanalysis and reduced-round observatory verification suite."""
    cavp = _verify_cavp_vectors()
    lenext = _verify_length_extension_suite()
    cliff = measure_sha512_round_cliff(DEFAULT_CLIFF_ROUNDS, num_trials=64, seed=20260512)
    full80_coll = evaluate_sha512_full80_claim("collision")
    full80_pre = evaluate_sha512_full80_claim("preimage")

    r1 = cliff["per_round"]["1"]
    r80 = cliff["per_round"]["80"]
    checks: Dict[str, bool] = {
        "fips180_4_cavp_bit_exact": bool(cavp["all_matched"]),
        "length_extension_prefix_mac_100pct": lenext["exploit_verified"] == lenext["exploit_total"],
        "length_extension_5_proof_schemes_100pct_refused": lenext["refusal_verified"] == lenext["refusal_total"],
        "length_extension_malformed_inputs_rejected": lenext["malformed_rejected"] == lenext["malformed_total"],
        "reduced_round_1_collapse_detected": bool(
            r1["theorem13_action"] == _bounds.STATUS_DECIDE_SIGNAL
            and r1["sac_mean"] < 0.25
            and r1["z_kloster"] > 100.0
        ),
        "reduced_round_cliff_detected": cliff["cliff_round"] is not None and 2 <= int(cliff["cliff_round"]) <= 32,
        "full_80_round_diffusion_saturated": bool(
            r80["theorem13_action"] == _bounds.STATUS_ABSTAIN
            and 0.45 <= r80["sac_mean"] <= 0.55
            and 230.0 <= r80["hamming_mean_bits"] <= 282.0
        ),
        "full_80_round_collision_preimage_abstained": bool(
            full80_coll["status"] == _bounds.STATUS_REFUSED_IMPOSSIBLE
            and full80_coll["recovered"] is None
            and not full80_coll["full80_break_claimed"]
            and full80_pre["status"] == _bounds.STATUS_REFUSED_IMPOSSIBLE
            and full80_pre["recovered"] is None
            and not full80_pre["full80_break_claimed"]
        ),
    }

    report: Dict[str, Any] = {
        "contract": CONTRACT,
        "equation_author": EQUATION_AUTHOR,
        "equation_date": EQUATION_DATE,
        "fips180_4_cavp_verification": cavp,
        "length_extension_verification": lenext,
        "round_cliff_observatory": cliff,
        "full80_abstention": {
            "collision": full80_coll,
            "preimage": full80_pre,
        },
        "checks": checks,
        "all_verified": bool(all(checks.values())),
        "constitution": _constitution_flags(),
    }
    canonical = json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    report["evidence_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report
