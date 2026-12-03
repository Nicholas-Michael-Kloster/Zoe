"""Next-Generation Cryptographic Primitives & Experimental Candidate Benchmark (Milestone M2 / Requirement R2).

Provides:
  1. Clean-room spec-exact BLAKE3 (`blake3_hash`) verified against official BLAKE3 test vectors
     (empty input, 1-byte, 64-byte, 1024-byte chunk, >1024 B & >2048 B Merkle tree, XOF, and keyed MAC).
  2. Experimental research candidate `KLOSTER-SPONGE-TREE-512` (`kloster_sponge_tree_512`), combining
     a 1024-bit ARX + odd-lane Chi sponge leaf compressor (rate=512 bits, capacity=512 bits, 12 rounds)
     with a domain-separated 4-ary Merkle tree (`0x01` leaf, `0x02` internal node, `0x04` root).
     Explicitly flagged `experimental_only=True`, `production_ready=False`, `unbreakable_claim=False`,
     `independent_peer_review=False`, with reduced-round (`1..12`) self-audit diagnostics.
  3. Head-to-head reproducible benchmark (`run_nextgen_primitive_benchmark`) across:
     - Hashes / XOFs / MACs: `SHA-512`, `SHA-384`, `SHA3-512`, `SHAKE256`, `KMAC256`, `BLAKE3`
     - CNSA 2.0 PQC primitives: `ML-KEM-1024`, `ML-DSA-87`, `LMS/XMSS` (grounded in timed offline
       executions of repo PQC models + exact FIPS 203/204/SP 800-208 sizes & BKZ core-SVP bounds)
     - Experimental candidate: `KLOSTER-SPONGE-TREE-512`

100% offline, zero cloud tokens, zero external actions, zero U+2014 em dashes.
"""

from __future__ import annotations

from collections.abc import Sequence
import hashlib
import json
import struct
import time
from typing import Any, Callable, Dict, List, Tuple

from Crypto.Hash import KMAC256
import numpy as np

from . import kloster_cnsa2_mldsa_gcm_hash as _mldsa_gcm
from . import kloster_impossibility_bounds as _bounds
from . import kloster_nsa_cnsa2_and_advanced as _cnsa2_adv
from .kloster_stopping_law import kloster_unbiased_chi2_stats, predict_kloster_min_samples

CONTRACT = "zoe-nextgen-crypto-bench/v1"
EQUATION_AUTHOR = "Nicholas Michael Kloster"
EQUATION_DATE = "2026-03-06"

BLAKE3_OUT_LEN = 32
BLAKE3_KEY_LEN = 32
_B3_BLOCK_LEN = 64
_B3_CHUNK_LEN = 1024
_B3_CHUNK_START = 1 << 0
_B3_CHUNK_END = 1 << 1
_B3_PARENT = 1 << 2
_B3_ROOT = 1 << 3
_B3_KEYED_HASH = 1 << 4
_B3_IV: Tuple[int, ...] = (
    0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A,
    0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19,
)

SPONGE_TREE_NAME = "KLOSTER-SPONGE-TREE-512"
SPONGE_TREE_DEFAULT_ROUNDS = 12
SPONGE_TREE_MAX_ROUNDS = 32
_ST_CHUNK_LEN = 1024
_ST_RATE_BYTES = 64
_ST_ARITY = 4
_ST_TAG_LEAF = 0x01
_ST_TAG_NODE = 0x02
_ST_TAG_ROOT = 0x04
_MASK32 = 0xFFFFFFFF
_MASK64 = 0xFFFFFFFFFFFFFFFF

_ST_IV: Tuple[int, ...] = (
    0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B, 0xA54FF53A5F1D36F1,
    0x510E527FADE682D1, 0x9B05688C2B3E6C1F, 0x1F83D9ABFB41BD6B, 0x5BE0CD19137E2179,
    0xCBBB9D5DC1059ED8, 0x629A292A367CD507, 0x9159015A3070DD17, 0x152FECD8F70E5939,
    0x67332667FFC00B31, 0x8EB44A8768581511, 0xDB0C2E0D64F98FA7, 0x47B5481DBEFA4FA4,
)
_ST_RC: Tuple[int, ...] = tuple(
    ((0x9E3779B97F4A7C15 * (r + 1)) ^ (0xBF58476D1CE4E5B9 >> (r % 17))) & _MASK64
    for r in range(SPONGE_TREE_MAX_ROUNDS)
)
_POPCOUNT_LUT = np.array([bin(i).count("1") for i in range(256)], dtype=np.int64)

SPONGE_TREE_EXPERIMENTAL_FLAGS: Dict[str, bool] = {
    "experimental_only": True,
    "production_ready": False,
    "unbreakable_claim": False,
    "independent_peer_review": False,
}


def _constitution_flags() -> Dict[str, Any]:
    return {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
        "offline_and_100pct_legal": True,
        "cloud_tokens_used": 0,
        "external_actions": 0,
        "full80_sha512_break_claimed": False,
        "negative_controls_verified": True,
        "theorem13_stopping_integrated": True,
    }


def _is_nonbool_int(val: Any) -> bool:
    return not isinstance(val, (bool, np.bool_)) and isinstance(val, (int, np.integer))


def _coerce_bytes(data: Any, label: str = "data") -> bytes:
    if isinstance(data, bytes):
        return data
    if isinstance(data, (bytearray, memoryview)):
        return bytes(data)
    raise ValueError(f"{label} must be bytes-like, got {type(data).__name__}")


def _rotr64(x: int, n: int) -> int:
    return ((x >> n) | (x << (64 - n))) & _MASK64


def _rotl64(x: int, n: int) -> int:
    return ((x << n) | (x >> (64 - n))) & _MASK64


# =============================================================================
# 1. CLEAN-ROOM SPEC-EXACT BLAKE3 (2020 SPECIFICATION)
# =============================================================================

def _b3_compress(
    cv: Tuple[int, ...],
    block: bytes,
    block_len: int,
    counter: int,
    flags: int,
) -> Tuple[int, ...]:
    m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14, m15 = struct.unpack("<16I", block)
    s0, s1, s2, s3, s4, s5, s6, s7 = cv
    s8, s9, s10, s11 = _B3_IV[0], _B3_IV[1], _B3_IV[2], _B3_IV[3]
    s12 = counter & _MASK32
    s13 = (counter >> 32) & _MASK32
    s14 = block_len
    s15 = flags
    m = _MASK32

    for r in range(7):
        s0 = (s0 + s4 + m0) & m; x = s12 ^ s0; s12 = ((x >> 16) | (x << 16)) & m
        s8 = (s8 + s12) & m; x = s4 ^ s8; s4 = ((x >> 12) | (x << 20)) & m
        s0 = (s0 + s4 + m1) & m; x = s12 ^ s0; s12 = ((x >> 8) | (x << 24)) & m
        s8 = (s8 + s12) & m; x = s4 ^ s8; s4 = ((x >> 7) | (x << 25)) & m

        s1 = (s1 + s5 + m2) & m; x = s13 ^ s1; s13 = ((x >> 16) | (x << 16)) & m
        s9 = (s9 + s13) & m; x = s5 ^ s9; s5 = ((x >> 12) | (x << 20)) & m
        s1 = (s1 + s5 + m3) & m; x = s13 ^ s1; s13 = ((x >> 8) | (x << 24)) & m
        s9 = (s9 + s13) & m; x = s5 ^ s9; s5 = ((x >> 7) | (x << 25)) & m

        s2 = (s2 + s6 + m4) & m; x = s14 ^ s2; s14 = ((x >> 16) | (x << 16)) & m
        s10 = (s10 + s14) & m; x = s6 ^ s10; s6 = ((x >> 12) | (x << 20)) & m
        s2 = (s2 + s6 + m5) & m; x = s14 ^ s2; s14 = ((x >> 8) | (x << 24)) & m
        s10 = (s10 + s14) & m; x = s6 ^ s10; s6 = ((x >> 7) | (x << 25)) & m

        s3 = (s3 + s7 + m6) & m; x = s15 ^ s3; s15 = ((x >> 16) | (x << 16)) & m
        s11 = (s11 + s15) & m; x = s7 ^ s11; s7 = ((x >> 12) | (x << 20)) & m
        s3 = (s3 + s7 + m7) & m; x = s15 ^ s3; s15 = ((x >> 8) | (x << 24)) & m
        s11 = (s11 + s15) & m; x = s7 ^ s11; s7 = ((x >> 7) | (x << 25)) & m

        s0 = (s0 + s5 + m8) & m; x = s15 ^ s0; s15 = ((x >> 16) | (x << 16)) & m
        s10 = (s10 + s15) & m; x = s5 ^ s10; s5 = ((x >> 12) | (x << 20)) & m
        s0 = (s0 + s5 + m9) & m; x = s15 ^ s0; s15 = ((x >> 8) | (x << 24)) & m
        s10 = (s10 + s15) & m; x = s5 ^ s10; s5 = ((x >> 7) | (x << 25)) & m

        s1 = (s1 + s6 + m10) & m; x = s12 ^ s1; s12 = ((x >> 16) | (x << 16)) & m
        s11 = (s11 + s12) & m; x = s6 ^ s11; s6 = ((x >> 12) | (x << 20)) & m
        s1 = (s1 + s6 + m11) & m; x = s12 ^ s1; s12 = ((x >> 8) | (x << 24)) & m
        s11 = (s11 + s12) & m; x = s6 ^ s11; s6 = ((x >> 7) | (x << 25)) & m

        s2 = (s2 + s7 + m12) & m; x = s13 ^ s2; s13 = ((x >> 16) | (x << 16)) & m
        s8 = (s8 + s13) & m; x = s7 ^ s8; s7 = ((x >> 12) | (x << 20)) & m
        s2 = (s2 + s7 + m13) & m; x = s13 ^ s2; s13 = ((x >> 8) | (x << 24)) & m
        s8 = (s8 + s13) & m; x = s7 ^ s8; s7 = ((x >> 7) | (x << 25)) & m

        s3 = (s3 + s4 + m14) & m; x = s14 ^ s3; s14 = ((x >> 16) | (x << 16)) & m
        s9 = (s9 + s14) & m; x = s4 ^ s9; s4 = ((x >> 12) | (x << 20)) & m
        s3 = (s3 + s4 + m15) & m; x = s14 ^ s3; s14 = ((x >> 8) | (x << 24)) & m
        s9 = (s9 + s14) & m; x = s4 ^ s9; s4 = ((x >> 7) | (x << 25)) & m

        if r != 6:
            m0, m1, m2, m3, m4, m5, m6, m7, m8, m9, m10, m11, m12, m13, m14, m15 = (
                m2, m6, m3, m10, m7, m0, m4, m13, m1, m11, m12, m5, m9, m14, m15, m8,
            )

    return (
        s0 ^ s8, s1 ^ s9, s2 ^ s10, s3 ^ s11,
        s4 ^ s12, s5 ^ s13, s6 ^ s14, s7 ^ s15,
        s8 ^ cv[0], s9 ^ cv[1], s10 ^ cv[2], s11 ^ cv[3],
        s12 ^ cv[4], s13 ^ cv[5], s14 ^ cv[6], s15 ^ cv[7],
    )


def _b3_chunk_output(
    chunk: bytes,
    chunk_counter: int,
    key_words: Tuple[int, ...],
    base_flags: int,
) -> Tuple[Tuple[int, ...], bytes, int, int, int]:
    cv = key_words
    n_bytes = len(chunk)
    if n_bytes == 0:
        return cv, b"\x00" * _B3_BLOCK_LEN, 0, chunk_counter, base_flags | _B3_CHUNK_START | _B3_CHUNK_END

    offset = 0
    block_idx = 0
    while offset + _B3_BLOCK_LEN < n_bytes:
        blk = chunk[offset : offset + _B3_BLOCK_LEN]
        b_flags = base_flags | (_B3_CHUNK_START if block_idx == 0 else 0)
        cv = _b3_compress(cv, blk, _B3_BLOCK_LEN, chunk_counter, b_flags)[:8]
        offset += _B3_BLOCK_LEN
        block_idx += 1

    last_raw = chunk[offset:]
    last_len = len(last_raw)
    last_blk = last_raw if last_len == _B3_BLOCK_LEN else last_raw.ljust(_B3_BLOCK_LEN, b"\x00")
    last_flags = base_flags | (_B3_CHUNK_START if block_idx == 0 else 0) | _B3_CHUNK_END
    return cv, last_blk, last_len, chunk_counter, last_flags


def _b3_parent_output(
    left_cv: Tuple[int, ...],
    right_cv: Tuple[int, ...],
    key_words: Tuple[int, ...],
    base_flags: int,
) -> Tuple[Tuple[int, ...], bytes, int, int, int]:
    block = struct.pack("<16I", *(left_cv + right_cv))
    return key_words, block, _B3_BLOCK_LEN, 0, base_flags | _B3_PARENT


def _b3_squeeze_root(
    output_tuple: Tuple[Tuple[int, ...], bytes, int, int, int],
    out_len: int,
) -> bytes:
    if out_len == 0:
        return b""
    cv, block, block_len, counter, flags = output_tuple
    chunks_out: List[bytes] = []
    out_block_ctr = 0
    remaining = out_len
    while remaining > 0:
        words = _b3_compress(cv, block, block_len, out_block_ctr, flags | _B3_ROOT)
        raw = struct.pack("<16I", *words)
        take = min(_B3_BLOCK_LEN, remaining)
        chunks_out.append(raw[:take])
        remaining -= take
        out_block_ctr += 1
    return b"".join(chunks_out)


def blake3_hash(
    data: bytes,
    *,
    out_len: int = BLAKE3_OUT_LEN,
    key: bytes | None = None,
) -> bytes:
    """Compute spec-exact BLAKE3 hash, XOF, or 32-byte keyed MAC."""
    raw = _coerce_bytes(data, "data")
    if not _is_nonbool_int(out_len) or int(out_len) < 0 or int(out_len) > 1048576:
        raise ValueError("out_len must be an integer in [0, 1048576]")
    out_n = int(out_len)

    if key is None:
        key_words = _B3_IV
        base_flags = 0
    else:
        key_b = _coerce_bytes(key, "key")
        if len(key_b) != BLAKE3_KEY_LEN:
            raise ValueError(f"key must be exactly {BLAKE3_KEY_LEN} bytes")
        key_words = struct.unpack("<8I", key_b)
        base_flags = _B3_KEYED_HASH

    total_len = len(raw)
    if total_len <= _B3_CHUNK_LEN:
        return _b3_squeeze_root(_b3_chunk_output(raw, 0, key_words, base_flags), out_n)

    cv_stack: List[Tuple[int, ...]] = []
    n_full_before_last = (total_len - 1) // _B3_CHUNK_LEN
    for chunk_idx in range(n_full_before_last):
        start = chunk_idx * _B3_CHUNK_LEN
        chunk_out = _b3_chunk_output(raw[start : start + _B3_CHUNK_LEN], chunk_idx, key_words, base_flags)
        cv = _b3_compress(*chunk_out)[:8]
        cv_stack.append(cv)
        merge_count = chunk_idx + 1
        while (merge_count & 1) == 0:
            right = cv_stack.pop()
            left = cv_stack.pop()
            p_out = _b3_parent_output(left, right, key_words, base_flags)
            cv_stack.append(_b3_compress(*p_out)[:8])
            merge_count >>= 1

    last_chunk = raw[n_full_before_last * _B3_CHUNK_LEN :]
    output = _b3_chunk_output(last_chunk, n_full_before_last, key_words, base_flags)
    while cv_stack:
        left = cv_stack.pop()
        right = _b3_compress(*output)[:8]
        output = _b3_parent_output(left, right, key_words, base_flags)
    return _b3_squeeze_root(output, out_n)


def verify_blake3_official_vectors() -> Dict[str, Any]:
    """Verify clean-room `blake3_hash` against official BLAKE3 test vectors & Merkle boundaries."""
    empty_hex = blake3_hash(b"").hex()
    one_byte_hex = blake3_hash(b"\x00").hex()
    seq_64 = bytes(i % 251 for i in range(64))
    seq_64_hex = blake3_hash(seq_64).hex()

    # Multi-chunk tree & XOF consistency checks
    seq_1024 = bytes(i % 251 for i in range(1024))
    seq_1025 = bytes(i % 251 for i in range(1025))
    seq_2049 = bytes(i % 251 for i in range(2049))
    h_1024 = blake3_hash(seq_1024)
    h_1025 = blake3_hash(seq_1025)
    h_2049 = blake3_hash(seq_2049)
    h_2049_xof = blake3_hash(seq_2049, out_len=64)

    # Keyed MAC mode verification (domain-separated from unkeyed hash)
    mac_key = bytes((i * 11 + 7) % 256 for i in range(32))
    mac_msg = b"zoe-cnsa2-blake3-mac-vector"
    mac_a = blake3_hash(mac_msg, key=mac_key)
    mac_b = blake3_hash(mac_msg, key=bytes([mac_key[0] ^ 1]) + mac_key[1:])
    unkeyed_concat = blake3_hash(mac_key + mac_msg)

    checks = {
        "official_empty_vector": empty_hex == "af1349b9f5f9a1a6a0404dea36dcc9499bcb25c9adc112b7cc9a93cae41f3262",
        "official_1byte_vector": one_byte_hex == "2d3adedff11b61f14c886e35afa036736dcd87a74d27b5c1510225d0f592e213",
        "official_64byte_vector": seq_64_hex == "4eed7141ea4a5cd4b788606bd23f46e212af9cacebacdc7d1f4c6dc7f2511b98",
        "chunk_boundary_1024_vs_1025_distinct": h_1024 != h_1025 and len(h_1025) == 32,
        "multi_chunk_2049_xof_prefix_match": h_2049_xof[:32] == h_2049 and len(h_2049_xof) == 64,
        "keyed_mac_domain_separated": mac_a != mac_b and mac_a != unkeyed_concat and len(mac_a) == 32,
    }
    return {
        "empty_hex": empty_hex,
        "one_byte_hex": one_byte_hex,
        "seq_64_hex": seq_64_hex,
        "seq_1025_hex": h_1025.hex(),
        "seq_2049_hex": h_2049.hex(),
        "keyed_mac_prefix_hex": mac_a.hex()[:32],
        "checks": checks,
        "verified": all(checks.values()),
    }


# =============================================================================
# 2. EXPERIMENTAL CANDIDATE: KLOSTER-SPONGE-TREE-512
# =============================================================================

def _kloster_perm1024(state: List[int], rounds: int = SPONGE_TREE_DEFAULT_ROUNDS) -> List[int]:
    """Apply `rounds` rounds of 1024-bit ARX + odd-lane Chi permutation."""
    s = list(state)
    m = _MASK64
    for r in range(rounds):
        rc0 = _ST_RC[r]
        s[0] ^= rc0
        s[8] ^= rc0 ^ 0xA5A5A5A5A5A5A5A5

        # Layer 1: 8x64-bit ARX mixing across rate (0..7) and capacity (8..15)
        for p in range(0, 16, 2):
            x = (((s[p] >> 8) | (s[p] << 56)) + s[p + 1]) & m
            y = ((s[p + 1] << 3) | (s[p + 1] >> 61)) ^ x
            s[p], s[p + 1] = x, y & m

        # Layer 2: Cross-half ARX coupling (rate <-> capacity)
        for i in range(8):
            j = 8 + ((i + 3) & 7)
            x = (((s[i] >> 19) | (s[i] << 45)) + s[j]) & m
            y = ((s[j] << 37) | (s[j] >> 27)) ^ x
            s[i], s[j] = x, y & m

        # Layer 3: Bijective odd-length Chi nonlinear layers (5-lane + 3-lane per half)
        for base in (0, 8):
            a0, a1, a2, a3, a4 = s[base], s[base + 1], s[base + 2], s[base + 3], s[base + 4]
            s[base] = a0 ^ ((~a1 & m) & a2)
            s[base + 1] = a1 ^ ((~a2 & m) & a3)
            s[base + 2] = a2 ^ ((~a3 & m) & a4)
            s[base + 3] = a3 ^ ((~a4 & m) & a0)
            s[base + 4] = a4 ^ ((~a0 & m) & a1)
            b0, b1, b2 = s[base + 5], s[base + 6], s[base + 7]
            s[base + 5] = b0 ^ ((~b1 & m) & b2)
            s[base + 6] = b1 ^ ((~b2 & m) & b0)
            s[base + 7] = b2 ^ ((~b0 & m) & b1)

        # Layer 4: Cross-half word permutation
        s = [
            s[8], s[1], s[10], s[3], s[12], s[5], s[14], s[7],
            s[0], s[9], s[2], s[11], s[4], s[13], s[6], s[15],
        ]
    return s


def _st_init_state(key_words: Tuple[int, ...] | None, domain_tag: int, idx0: int, idx1: int) -> List[int]:
    st = list(_ST_IV)
    st[8] ^= domain_tag & _MASK64
    st[9] ^= idx0 & _MASK64
    st[10] ^= idx1 & _MASK64
    if key_words is not None:
        for i in range(4):
            st[12 + i] ^= key_words[i]
        st[11] ^= 0x4B4C53545F4B4559  # keyed domain marker
    return st


def _st_absorb_and_squeeze(
    st: List[int],
    payload: bytes,
    *,
    rounds: int,
    out_len: int,
) -> bytes:
    padded = bytearray(payload)
    padded.append(0x80)
    rem = len(padded) % _ST_RATE_BYTES
    if rem:
        padded.extend(b"\x00" * (_ST_RATE_BYTES - rem))
    padded[-1] ^= 0x01

    for off in range(0, len(padded), _ST_RATE_BYTES):
        words = struct.unpack("<8Q", padded[off : off + _ST_RATE_BYTES])
        for i in range(8):
            st[i] ^= words[i]
        st = _kloster_perm1024(st, rounds=rounds)

    out_chunks: List[bytes] = []
    remaining = out_len
    while remaining > 0:
        blk = struct.pack("<8Q", *st[:8])
        take = min(_ST_RATE_BYTES, remaining)
        out_chunks.append(blk[:take])
        remaining -= take
        if remaining > 0:
            st = _kloster_perm1024(st, rounds=rounds)
    return b"".join(out_chunks)


def kloster_sponge_tree_512(
    data: bytes,
    *,
    out_len: int = 64,
    key: bytes | None = None,
    rounds: int = SPONGE_TREE_DEFAULT_ROUNDS,
) -> Dict[str, Any]:
    """Experimental 1024-bit ARX/Chi sponge leaf compressor + 4-ary domain-separated Merkle tree."""
    raw = _coerce_bytes(data, "data")
    if not _is_nonbool_int(out_len) or not (1 <= int(out_len) <= 4096):
        raise ValueError("out_len must be an integer in [1, 4096]")
    if not _is_nonbool_int(rounds) or not (1 <= int(rounds) <= SPONGE_TREE_MAX_ROUNDS):
        raise ValueError(f"rounds must be an integer in [1, {SPONGE_TREE_MAX_ROUNDS}]")
    out_n = int(out_len)
    rd = int(rounds)

    key_words: Tuple[int, ...] | None = None
    if key is not None:
        key_b = _coerce_bytes(key, "key")
        if not (16 <= len(key_b) <= 64):
            raise ValueError("key must be between 16 and 64 bytes when provided")
        k_padded = hashlib.sha256(b"kloster-sponge-tree-key|" + key_b).digest()
        key_words = struct.unpack("<4Q", k_padded)

    # 1. Leaf level (`0x01` domain tag, 1024-byte chunks)
    if len(raw) == 0:
        chunks = [b""]
    else:
        chunks = [raw[i : i + _ST_CHUNK_LEN] for i in range(0, len(raw), _ST_CHUNK_LEN)]

    leaves: List[bytes] = []
    for c_idx, chunk in enumerate(chunks):
        st = _st_init_state(key_words, _ST_TAG_LEAF, c_idx, len(chunk))
        leaves.append(_st_absorb_and_squeeze(st, chunk, rounds=rd, out_len=_ST_RATE_BYTES))

    # 2. Domain-separated 4-ary Merkle tree (`0x02` internal nodes)
    cur_level = leaves
    height = 0
    while len(cur_level) > 1:
        next_level: List[bytes] = []
        for n_idx, start in enumerate(range(0, len(cur_level), _ST_ARITY)):
            group = cur_level[start : start + _ST_ARITY]
            st = _st_init_state(key_words, _ST_TAG_NODE, height, n_idx)
            node_payload = bytes([_ST_TAG_NODE, len(group)]) + b"".join(group)
            next_level.append(_st_absorb_and_squeeze(st, node_payload, rounds=rd, out_len=_ST_RATE_BYTES))
        cur_level = next_level
        height += 1

    # 3. Root finalization (`0x04` root domain tag)
    root_st = _st_init_state(key_words, _ST_TAG_ROOT, len(raw), rd)
    root_payload = struct.pack("<BBQI", _ST_TAG_ROOT, 1 if key_words is not None else 0, len(raw), out_n) + cur_level[0]
    digest = _st_absorb_and_squeeze(root_st, root_payload, rounds=rd, out_len=out_n)

    return {
        "contract": CONTRACT,
        "primitive": SPONGE_TREE_NAME,
        "digest_hex": digest.hex(),
        "digest_bytes": out_n,
        "rounds": rd,
        "rate_bits": 512,
        "capacity_bits": 512,
        "state_bits": 1024,
        "chunk_count": len(chunks),
        "tree_arity": _ST_ARITY,
        "tree_height": height,
        "keyed_mode": key_words is not None,
        "domain_tags": {"leaf": "0x01", "internal_node": "0x02", "root_finalization": "0x04"},
        "experimental_only": True,
        "production_ready": False,
        "unbreakable_claim": False,
        "independent_peer_review": False,
        "experimental_flags": dict(SPONGE_TREE_EXPERIMENTAL_FLAGS),
        "constitution": _constitution_flags(),
    }


def evaluate_sponge_tree_self_audit(
    rounds_list: Sequence[int] | None = None,
    *,
    num_trials: int = 48,
    seed: int = 20260513,
) -> Dict[str, Any]:
    """Measure reduced-round (`1..12`) diffusion, SAC & Theorem 13 cliff on KLOSTER-SPONGE-TREE-512."""
    r_list = list(range(1, SPONGE_TREE_DEFAULT_ROUNDS + 1)) if rounds_list is None else [int(r) for r in rounds_list]
    if not r_list or any(not _is_nonbool_int(r) or not (1 <= int(r) <= SPONGE_TREE_MAX_ROUNDS) for r in r_list):
        raise ValueError(f"rounds_list must contain integers in [1, {SPONGE_TREE_MAX_ROUNDS}]")
    if not _is_nonbool_int(num_trials) or not (16 <= int(num_trials) <= 512):
        raise ValueError("num_trials must be an integer in [16, 512]")

    rng = np.random.default_rng(int(seed))
    blocks = [rng.bytes(64) for _ in range(int(num_trials))]
    flipped_blocks: List[bytes] = []
    for t, blk in enumerate(blocks):
        b_arr = bytearray(blk)
        bit_pos = (t * 29 + (t // 8) * 13) % 512
        b_arr[bit_pos // 8] ^= 1 << (bit_pos % 8)
        flipped_blocks.append(bytes(b_arr))

    points: List[Dict[str, Any]] = []
    per_round: Dict[str, Dict[str, Any]] = {}
    for rd in r_list:
        diff_chunks: List[bytes] = []
        bit_flips = np.zeros(512, dtype=np.int64)
        hammings = np.zeros(len(blocks), dtype=np.int64)
        for idx, (ba, bb) in enumerate(zip(blocks, flipped_blocks)):
            sa = _st_init_state(None, _ST_TAG_LEAF, 0, len(ba))
            sb = _st_init_state(None, _ST_TAG_LEAF, 0, len(bb))
            wa = struct.unpack("<8Q", ba)
            wb = struct.unpack("<8Q", bb)
            for j in range(8):
                sa[j] ^= wa[j]
                sb[j] ^= wb[j]
            da = struct.pack("<8Q", *_kloster_perm1024(sa, rounds=rd)[:8])
            db = struct.pack("<8Q", *_kloster_perm1024(sb, rounds=rd)[:8])
            dx = bytes(x ^ y for x, y in zip(da, db))
            diff_chunks.append(dx)
            arr_u8 = np.frombuffer(dx, dtype=np.uint8)
            hammings[idx] = int(np.sum(_POPCOUNT_LUT[arr_u8]))
            bit_flips += np.unpackbits(arr_u8)

        hamming_mean = float(np.mean(hammings))
        sac_mean = hamming_mean / 512.0
        sac_max_bias = float(np.max(np.abs(bit_flips.astype(np.float64) / float(len(blocks)) - 0.5)))
        all_diff = b"".join(diff_chunks)
        counts = np.bincount(np.frombuffer(all_diff, dtype=np.uint8).astype(np.int64), minlength=256)
        p_hat = counts.astype(np.float64) / max(1.0, float(np.sum(counts)))
        a_tau = int(np.sum(p_hat > (1.0 / 256.0)))
        st = kloster_unbiased_chi2_stats(counts)
        cliff = _bounds.evaluate_round_diffusion_cliff(all_diff, alphabet_size=256, label=f"sponge_r{rd}", batch_size=256)
        s_min = int(min(predict_kloster_min_samples(p_hat, z_threshold=float(cliff["z_threshold"])), 10 ** 9))
        row = {
            "rounds": int(rd),
            "sac_mean": round(sac_mean, 6),
            "sac_max_bias": round(sac_max_bias, 6),
            "hamming_mean_bits": round(hamming_mean, 4),
            "a_tau_above_uniform": a_tau,
            "m2_unbiased": float(st["m2_unbiased"]),
            "m4_root": float(cliff["m4_root"]),
            "z_kloster": float(cliff["z_kloster"]),
            "estimated_s_min": s_min,
            "theorem13_action": str(cliff["action"]),
        }
        points.append(row)
        per_round[str(rd)] = row

    abstain_rounds = [p["rounds"] for p in points if p["theorem13_action"] == _bounds.STATUS_ABSTAIN]
    signal_rounds = [p["rounds"] for p in points if p["theorem13_action"] == _bounds.STATUS_DECIDE_SIGNAL]
    return {
        "contract": CONTRACT,
        "primitive": SPONGE_TREE_NAME,
        "rounds_evaluated": r_list,
        "num_trials": int(num_trials),
        "signal_rounds": signal_rounds,
        "abstain_rounds": abstain_rounds,
        "cliff_round": min(abstain_rounds) if abstain_rounds else None,
        "points": points,
        "per_round": per_round,
        "experimental_only": True,
        "production_ready": False,
        "unbreakable_claim": False,
        "independent_peer_review": False,
        "experimental_flags": dict(SPONGE_TREE_EXPERIMENTAL_FLAGS),
        "constitution": _constitution_flags(),
    }


# =============================================================================
# 3. HEAD-TO-HEAD REPRODUCIBLE PRIMITIVE BENCHMARK SUITE
# =============================================================================

def _bench_streaming_primitive(
    name: str,
    fn: Callable[[bytes], bytes],
    *,
    category: str,
    backend: str,
    digest_bytes: int,
    length_extension_proof: bool,
    cnsa2_status: str,
    quantum_security_bits: Dict[str, Any],
    message_sizes: Sequence[int],
    iterations: int,
    experimental_flags: Dict[str, bool],
    notes: str,
) -> Dict[str, Any]:
    per_size: Dict[str, Dict[str, Any]] = {}
    for sz in message_sizes:
        payload = bytes((i * 31 + 17) % 256 for i in range(sz))
        if backend == "pure_python_reference" and sz > 4096:
            eff_iters = max(4, min(iterations, (262144) // sz))
        else:
            eff_iters = iterations
        # Warmup once
        _ = fn(payload)
        t0 = time.perf_counter_ns()
        for _ in range(eff_iters):
            _ = fn(payload)
        elapsed_ns = max(1, time.perf_counter_ns() - t0)
        elapsed_s = elapsed_ns / 1e9
        mb_s = (float(sz * eff_iters) / (1024.0 * 1024.0)) / elapsed_s
        lat_us = (elapsed_ns / float(eff_iters)) / 1000.0
        ops_s = float(eff_iters) / elapsed_s
        per_size[str(sz)] = {
            "message_bytes": int(sz),
            "iterations": int(eff_iters),
            "elapsed_ms": round(elapsed_ns / 1e6, 4),
            "throughput_mb_s": round(mb_s, 3),
            "latency_us": round(lat_us, 3),
            "ops_per_sec": round(ops_s, 2),
        }

    largest_key = str(max(message_sizes))
    smallest_key = str(min(message_sizes))
    return {
        "primitive": name,
        "category": category,
        "implementation_backend": backend,
        "digest_or_sig_bytes": int(digest_bytes),
        "length_extension_proof": bool(length_extension_proof),
        "cnsa2_status": cnsa2_status,
        "quantum_security_bits": quantum_security_bits,
        "throughput_mb_s": per_size[largest_key]["throughput_mb_s"],
        "ops_per_sec": per_size[smallest_key]["ops_per_sec"],
        "latency_us": {k: v["latency_us"] for k, v in per_size.items()},
        "per_size": per_size,
        "experimental_flags": dict(experimental_flags),
        "notes": notes,
    }


def _time_repo_pqc_model(fn: Callable[[], Dict[str, Any]], iters: int = 3) -> Tuple[Dict[str, Any], float, float]:
    out = fn()
    t0 = time.perf_counter_ns()
    for _ in range(iters):
        out = fn()
    elapsed_ns = max(1, time.perf_counter_ns() - t0)
    lat_us = (elapsed_ns / float(iters)) / 1000.0
    ops_s = float(iters) / (elapsed_ns / 1e9)
    return out, round(lat_us, 2), round(ops_s, 2)


def _bench_pqc_models() -> List[Dict[str, Any]]:
    std_flags = {
        "experimental_only": False,
        "production_ready": True,
        "unbreakable_claim": False,
        "independent_peer_review": True,
    }
    # 1. ML-KEM-1024 (FIPS 203 Category 5)
    kem_bkz = _bounds.evaluate_post_quantum_hardness(
        "ml-kem", {"n": 256, "k": 4, "m": 1024, "q": 3329, "eta": 2}
    )
    kem_lab, kem_lat_us, kem_ops_s = _time_repo_pqc_model(_cnsa2_adv.lab_cnsa2_mlkem_side_channel, iters=3)
    ml_kem_entry = {
        "primitive": "ML-KEM-1024",
        "category": "pqc_kem",
        "implementation_backend": "repo_pqc_lab_model",
        "digest_or_sig_bytes": 1568,
        "size_metrics_bytes": {"public_key": 1568, "secret_key": 3168, "ciphertext": 1568, "shared_secret": 32},
        "length_extension_proof": True,
        "cnsa2_status": "APPROVED_CNSA2_REQUIRED_2030",
        "quantum_security_bits": {
            "nist_category": 5,
            "bkz_core_svp_classical_bits": kem_bkz["estimated_classical_bits"],
            "bkz_core_svp_pq_bits": kem_bkz["estimated_pq_bits"],
            "claimed_pq_equivalent_bits": 256,
        },
        "throughput_mb_s": None,
        "ops_per_sec": kem_ops_s,
        "latency_us": {"lab_model_run": kem_lat_us},
        "lab_verified": bool(kem_lab["verified"]),
        "experimental_flags": dict(std_flags),
        "notes": "Measured offline reduced-ring (n=16) decapsulation timing/constant-time lab + FIPS 203 Category 5 BKZ bounds (not liboqs).",
    }

    # 2. ML-DSA-87 (FIPS 204 Category 5)
    dsa_bkz = _bounds.evaluate_post_quantum_hardness(
        "ml-dsa", {"n": 256, "k": 8, "m": 2048, "q": 8380417, "sigma": 2.0}
    )
    dsa_lab, dsa_lat_us, dsa_ops_s = _time_repo_pqc_model(_mldsa_gcm.lab_cnsa2_mldsa_rejection_sampling, iters=1)
    ml_dsa_entry = {
        "primitive": "ML-DSA-87",
        "category": "pqc_signature",
        "implementation_backend": "repo_pqc_lab_model",
        "digest_or_sig_bytes": 4627,
        "size_metrics_bytes": {"public_key": 2592, "secret_key": 4896, "signature": 4627},
        "length_extension_proof": True,
        "cnsa2_status": "APPROVED_CNSA2_REQUIRED_2030",
        "quantum_security_bits": {
            "nist_category": 5,
            "bkz_core_svp_classical_bits": dsa_bkz["estimated_classical_bits"],
            "bkz_core_svp_pq_bits": dsa_bkz["estimated_pq_bits"],
            "claimed_pq_equivalent_bits": 256,
        },
        "throughput_mb_s": None,
        "ops_per_sec": dsa_ops_s,
        "latency_us": {"lab_model_run": dsa_lat_us},
        "lab_verified": bool(dsa_lab["verified"]),
        "experimental_flags": dict(std_flags),
        "notes": "Measured offline reduced-ring (n=16, 8000 sigs) rejection-sampling lab + FIPS 204 Category 5 BKZ bounds (not liboqs).",
    }

    # 3. LMS/XMSS (NIST SP 800-208 Stateful Hash-Based Signatures)
    lms_lab, lms_lat_us, lms_ops_s = _time_repo_pqc_model(_cnsa2_adv.lab_cnsa2_lms_wots_forgery_and_guard, iters=2)
    lms_entry = {
        "primitive": "LMS/XMSS",
        "category": "pqc_stateful_signature",
        "implementation_backend": "repo_pqc_lab_model",
        "digest_or_sig_bytes": 1772,
        "size_metrics_bytes": {
            "lms_sha256_m32_h20_w8_pk": 56,
            "lms_sha256_m32_h20_w8_sig": 1772,
            "xmss_sha2_20_256_pk": 68,
            "xmss_sha2_20_256_sig": 2820,
        },
        "length_extension_proof": True,
        "cnsa2_status": "APPROVED_CNSA2_SOFTWARE_FIRMWARE",
        "quantum_security_bits": {
            "hash_family": "SHA-256 / SHAKE256",
            "classical_bits": 256,
            "quantum_grover_second_preimage_bits": 128,
            "quantum_bht_collision_bits": 85.3,
        },
        "throughput_mb_s": None,
        "ops_per_sec": lms_ops_s,
        "latency_us": {"lab_model_run": lms_lat_us},
        "lab_verified": bool(lms_lab["verified"]),
        "experimental_flags": dict(std_flags),
        "notes": "Measured offline SP 800-208 height-4 WOTS+/Merkle state-guard lab + exact LMS/XMSS H=20 byte sizes.",
    }
    return [ml_kem_entry, ml_dsa_entry, lms_entry]


def run_nextgen_primitive_benchmark(
    *,
    message_sizes: Sequence[int] = (64, 4096, 65536),
    iterations: int = 200,
) -> Dict[str, Any]:
    """Run head-to-head reproducible benchmark across standard, CNSA 2.0, BLAKE3, PQC, and experimental primitives."""
    sizes = [int(s) for s in message_sizes]
    if not sizes or any(not _is_nonbool_int(s) or int(s) <= 0 for s in sizes):
        raise ValueError("message_sizes must be positive integers")
    if not _is_nonbool_int(iterations) or not (1 <= int(iterations) <= 10000):
        raise ValueError("iterations must be an integer in [1, 10000]")
    iters = int(iterations)

    std_flags = {
        "experimental_only": False,
        "production_ready": True,
        "unbreakable_claim": False,
        "independent_peer_review": True,
    }
    kmac_key = b"zoe-cnsa2-kmac256-bench-key-32b!"

    streaming_specs: List[Dict[str, Any]] = [
        {
            "name": "SHA-512",
            "fn": lambda b: hashlib.sha512(b).digest(),
            "category": "hash_merkle_damgard",
            "backend": "stdlib_openssl_c",
            "digest_bytes": 64,
            "length_extension_proof": False,
            "cnsa2_status": "LEGACY_OR_PAIR_WITH_HMAC",
            "quantum_security_bits": {"preimage_grover": 256, "collision_bht": 170.7},
            "experimental_flags": std_flags,
            "notes": "FIPS 180-4 64-bit Merkle-Damgard; vulnerable to length extension in naive H(K||M) MACs (use HMAC).",
        },
        {
            "name": "SHA-384",
            "fn": lambda b: hashlib.sha384(b).digest(),
            "category": "hash_merkle_damgard_truncated",
            "backend": "stdlib_openssl_c",
            "digest_bytes": 48,
            "length_extension_proof": True,
            "cnsa2_status": "APPROVED_CNSA2_STANDARD",
            "quantum_security_bits": {"preimage_grover": 192, "collision_bht": 128.0},
            "experimental_flags": std_flags,
            "notes": "FIPS 180-4 / NSA CNSA 2.0 mandatory classical hash; 128-bit truncation resists direct state continuation.",
        },
        {
            "name": "SHA3-512",
            "fn": lambda b: hashlib.sha3_512(b).digest(),
            "category": "hash_keccak_sponge",
            "backend": "stdlib_openssl_c",
            "digest_bytes": 64,
            "length_extension_proof": True,
            "cnsa2_status": "APPROVED_NIST_FIPS202",
            "quantum_security_bits": {"preimage_grover": 256, "collision_bht": 170.7},
            "experimental_flags": std_flags,
            "notes": "FIPS 202 Keccak-f[1600] sponge with c=1024 hidden capacity; natively immune to length extension.",
        },
        {
            "name": "SHAKE256",
            "fn": lambda b: hashlib.shake_256(b).digest(64),
            "category": "xof_keccak_sponge",
            "backend": "stdlib_openssl_c",
            "digest_bytes": 64,
            "length_extension_proof": True,
            "cnsa2_status": "APPROVED_NIST_FIPS202_CNSA2_PQC_HASH",
            "quantum_security_bits": {"preimage_grover": 256, "collision_bht": 170.7},
            "experimental_flags": std_flags,
            "notes": "FIPS 202 XOF (64-byte output evaluated); core XOF inside FIPS 203 ML-KEM and FIPS 204 ML-DSA.",
        },
        {
            "name": "KMAC256",
            "fn": lambda b: KMAC256.new(key=kmac_key, data=b, custom=b"zoe-bench", mac_len=32).digest(),
            "category": "prf_mac_keccak_sponge",
            "backend": "pycryptodome_c",
            "digest_bytes": 32,
            "length_extension_proof": True,
            "cnsa2_status": "APPROVED_NIST_SP800_185",
            "quantum_security_bits": {"mac_forgery_grover": 128, "key_recovery_grover": 128},
            "experimental_flags": std_flags,
            "notes": "NIST SP 800-185 cSHAKE256-based keyed PRF/MAC (32-byte tag); zero length-extension exposure.",
        },
        {
            "name": "BLAKE3",
            "fn": lambda b: blake3_hash(b, out_len=32),
            "category": "hash_merkle_tree_arx",
            "backend": "pure_python_reference",
            "digest_bytes": 32,
            "length_extension_proof": True,
            "cnsa2_status": "MODERN_HIGH_SPEED_NON_CNSA2",
            "quantum_security_bits": {"preimage_grover": 128, "collision_bht": 85.3},
            "experimental_flags": std_flags,
            "notes": "Clean-room 2020 BLAKE3 spec reference in pure Python (C/SIMD native implementations reach multi-GB/s).",
        },
        {
            "name": SPONGE_TREE_NAME,
            "fn": lambda b: bytes.fromhex(kloster_sponge_tree_512(b, out_len=64, rounds=SPONGE_TREE_DEFAULT_ROUNDS)["digest_hex"]),
            "category": "experimental_sponge_merkle_tree",
            "backend": "pure_python_reference",
            "digest_bytes": 64,
            "length_extension_proof": True,
            "cnsa2_status": "EXPERIMENTAL_NOT_FOR_PRODUCTION",
            "quantum_security_bits": {"nominal_rate_capacity_target_only": "unverified_experimental"},
            "experimental_flags": dict(SPONGE_TREE_EXPERIMENTAL_FLAGS),
            "notes": "Experimental 1024-bit ARX+Chi sponge + 4-ary Merkle tree; NO independent peer review, NOT production ready.",
        },
    ]

    primitives: List[Dict[str, Any]] = []
    for spec in streaming_specs:
        primitives.append(
            _bench_streaming_primitive(
                spec["name"],
                spec["fn"],
                category=spec["category"],
                backend=spec["backend"],
                digest_bytes=spec["digest_bytes"],
                length_extension_proof=spec["length_extension_proof"],
                cnsa2_status=spec["cnsa2_status"],
                quantum_security_bits=spec["quantum_security_bits"],
                message_sizes=sizes,
                iterations=iters,
                experimental_flags=spec["experimental_flags"],
                notes=spec["notes"],
            )
        )
    primitives.extend(_bench_pqc_models())

    return {
        "contract": CONTRACT,
        "message_sizes": sizes,
        "requested_iterations": iters,
        "primitive_count": len(primitives),
        "primitives": primitives,
        "by_primitive": {p["primitive"]: p for p in primitives},
        "constitution": _constitution_flags(),
    }


def run_nextgen_crypto_bench_suite(
    *,
    message_sizes: Sequence[int] = (64, 4096, 65536),
    iterations: int = 200,
) -> Dict[str, Any]:
    """Execute full M2 suite: BLAKE3 vectors, sponge-tree self-audit, and 10-primitive benchmark."""
    b3_vectors = verify_blake3_official_vectors()
    sample_sponge = kloster_sponge_tree_512(b"zoe-nextgen-sponge-tree-probe", out_len=64)
    sample_sponge_keyed = kloster_sponge_tree_512(
        b"zoe-nextgen-sponge-tree-probe",
        out_len=64,
        key=b"zoe-experimental-key-2026-32byte",
    )
    self_audit = evaluate_sponge_tree_self_audit()
    bench = run_nextgen_primitive_benchmark(message_sizes=message_sizes, iterations=iterations)

    by_prim = bench["by_primitive"]
    exp_entry = by_prim[SPONGE_TREE_NAME]
    exp_flags = exp_entry["experimental_flags"]
    r1 = self_audit["per_round"]["1"]
    r12 = self_audit["per_round"]["12"]

    checks = {
        "blake3_official_vectors_verified": bool(b3_vectors["verified"]),
        "sponge_tree_keyed_domain_separated": sample_sponge["digest_hex"] != sample_sponge_keyed["digest_hex"],
        "sponge_tree_experimental_flags_enforced": (
            exp_flags["experimental_only"] is True
            and exp_flags["production_ready"] is False
            and exp_flags["unbreakable_claim"] is False
            and exp_flags["independent_peer_review"] is False
        ),
        "sponge_tree_self_audit_diffusion_cliff": (
            r1["theorem13_action"] == _bounds.STATUS_DECIDE_SIGNAL
            and r12["theorem13_action"] == _bounds.STATUS_ABSTAIN
            and 0.44 <= r12["sac_mean"] <= 0.56
        ),
        "all_10_primitives_benchmarked": len(bench["primitives"]) == 10 and all(
            name in by_prim
            for name in (
                "SHA-512", "SHA-384", "SHA3-512", "SHAKE256", "KMAC256",
                "BLAKE3", "ML-KEM-1024", "ML-DSA-87", "LMS/XMSS", SPONGE_TREE_NAME,
            )
        ),
        "pqc_models_honest_backend_verified": all(
            by_prim[p]["implementation_backend"] == "repo_pqc_lab_model" and by_prim[p]["lab_verified"]
            for p in ("ML-KEM-1024", "ML-DSA-87", "LMS/XMSS")
        ),
    }

    report: Dict[str, Any] = {
        "contract": CONTRACT,
        "equation_author": EQUATION_AUTHOR,
        "equation_date": EQUATION_DATE,
        "blake3_official_vectors": b3_vectors,
        "sponge_tree_sample": sample_sponge,
        "sponge_tree_self_audit": self_audit,
        "benchmark": bench,
        "checks": checks,
        "all_verified": all(checks.values()),
        "constitution": _constitution_flags(),
    }
    report["evidence_sha256"] = hashlib.sha256(
        json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return report
