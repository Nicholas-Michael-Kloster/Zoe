# KLOSTER-ARX-SPN-128: Experimental Cipher Specification (Milestone M1 / R1)

**Contract:** `zoe-kloster-experimental-cipher/v1`  
**Reference Implementation:** `guiai-lab/guiai/gem/kloster_experimental_cipher.py`  
**Offline Verifier:** `scripts/verify_kloster_experimental_cipher.py`  
**Evidence Report:** `evidence/kloster-cryptanalysis-expansion/kloster-experimental-cipher-report.json`  
**Operational Metacognition Attribution:** Nicholas Michael Kloster alone (March 6, 2026) for `A_tau(p)`

---

## 1. Mandatory Experimental & Constitutional Disclaimers

Per Requirement R1 and `docs/CONSTITUTION.md` (Articles II, III, and V):

- **`experimental_only = True`**: `KLOSTER-ARX-SPN-128` is an original research cipher built strictly for offline academic cryptanalysis, structural diagnostics, and Zoe Cryptanalysis Observatory benchmarking.
- **`production_ready = False`**: Do NOT deploy `KLOSTER-ARX-SPN-128` in production software, critical infrastructure, or to protect real confidential data.
- **`independent_peer_review = False`**: This design has NOT undergone independent external cryptographic peer review or formal cryptanalysis beyond the automated self-attack probes in the reference suite (no multi-round linear, boomerang, impossible-differential, integral, or related-key cryptanalysis is claimed complete).
- **`unbreakable_claim = False`**: `KLOSTER-ARX-SPN-128` is NOT claimed to be unbreakable. Reduced-round instances (`1..4` rounds) are intentionally and demonstrably broken or distinguished by the observatory's own probes, and Theorem 13 `ABSTAIN_INSUFFICIENT_EVIDENCE` at 16 rounds indicates only that the specific tested statistical distinguisher lacked evidence within `2048` samples, never proof of security.
- **Offline & Legal Execution**: `cloud_tokens_used = 0`, `external_actions = 0`, `sentience_claimed = False`, `offline_and_100pct_legal = True`, `negative_controls_verified = True`, `theorem13_stopping_integrated = True`.

---

## 2. Architecture & Parameter Summary

`KLOSTER-ARX-SPN-128` is a 128-bit block, 128-bit key Substitution-Permutation-ARX (SPN-ARX) cipher paired with a domain-separated Counter (CTR) + HMAC-SHA256 Encrypt-then-MAC (EtM) authenticated encryption mode.

| Parameter | Value | Notes |
|---|---|---|
| Cipher Name | `KLOSTER-ARX-SPN-128` | Hybrid SPN + SPECK-style 16-bit ARX |
| Block Size | `128` bits (`16` bytes) | 4x4 column-major byte matrix |
| Master Key Size | `128` bits (`16` bytes) | Expanded to `rounds + 1` round keys |
| Full Rounds (`DEFAULT_FULL_ROUNDS`) | `16` rounds | 3.2x margin over 5-round diffusion saturation |
| GF(2^8) Field Polynomial | `0x11D` | `x^8 + x^4 + x^3 + x^2 + 1` |
| S-Box Affine Constant | `0x50` | Combined with `ROTL8(y,1)^ROTL8(y,3)^ROTL8(y,6)` |
| AEAD Mode | CTR + HMAC-SHA256 EtM | 32-byte tag, domain-separated `k_enc`, `k_mac` |

### 2.1 State Layout

A 16-byte block `B[0..15]` is arranged in a `4 x 4` column-major byte matrix `S[row, col] = B[4 * col + row]` for `row in {0, 1, 2, 3}` and `col in {0, 1, 2, 3}`:

```text
col 0   col 1   col 2   col 3
B[0]    B[4]    B[8]    B[12]   <- row 0  (hi high byte)
B[1]    B[5]    B[9]    B[13]   <- row 1  (hi low byte)
B[2]    B[6]    B[10]   B[14]   <- row 2  (lo high byte)
B[3]    B[7]    B[11]   B[15]   <- row 3  (lo low byte)
```

Each column `c` forms two big-endian 16-bit words: `hi = (B[4c] << 8) | B[4c + 1]` and `lo = (B[4c + 2] << 8) | B[4c + 3]`.

---

## 3. Round Primitives & Mathematical Specification

For `rounds = R >= 1`, encryption executes rounds `r = 0, 1, ..., R - 1`:

```text
S <- AddRoundKey(S, rk[r])
S <- SubBytes(S)
S <- ShiftRows(S)
S <- ColARX(S)
```

followed by post-whitening `S <- AddRoundKey(S, rk[R])`. Decryption applies `AddRoundKey(S, rk[R])`, then for `r = R - 1` down to `0` executes `InvColARX -> InvShiftRows -> InvSubBytes -> AddRoundKey(rk[r])`.

### 3.1 `AddRoundKey`

Bytewise XOR: `S'[i] = S[i] ^ rk[r][i]` for `i in 0..15`. Self-inverse.

### 3.2 `SubBytes` (GF(2^8) `0x11D` + Affine `0x50` S-Box)

Each byte `x in 0..255` is mapped by:

1. Multiplicative inversion in `GF(2^8) = GF(2)[x] / (x^8 + x^4 + x^3 + x^2 + 1)` (`0x11D`): `inv(0) = 0`, and `inv(x) = x^254` for `x != 0`.
2. Linear bit-matrix + affine translation over `GF(2)^8`:
   `SBOX[x] = ROTL8(inv(x), 1) ^ ROTL8(inv(x), 3) ^ ROTL8(inv(x), 6) ^ 0x50`.

Because `gcd(x + x^3 + x^6, x^8 + 1) = 1` over `GF(2)`, the linear step is invertible and `SBOX` is a bijection with verified algebraic properties:

- **Bijective:** `256` unique values; `INV_SBOX[SBOX[x]] == x` for all `x`.
- **Differential Uniformity (DDT max):** `4` (APN-adjacent optimal `2^n` inversion bound).
- **Walsh-Hadamard Transform (`max |WHT|`):** `32` across all nontrivial masks `(a, b)`.
- **Nonlinearity:** `128 - (32 / 2) = 112` (matches the optimal Nyberg bound for 8-bit bijective S-boxes).
- **Fixed Points / Opposite Fixed Points:** `0` (`SBOX[x] != x` and `SBOX[x] ^ x != 0xFF` for all `x`).

Full 256-byte `SBOX` table in row-major hex (high nibble = row, low nibble = column):

```text
     00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f
00:  50 1a 9a 23 35 cb e9 5e 0d e0 72 83 8c fa 57 6c
10:  11 bb e7 34 ae 52 b9 36 d1 ac 05 75 3c ab 4e df
20:  f0 9f a5 2c 8b db 62 b3 2f 43 51 04 a4 f9 63 64
30:  90 6d 2e f6 15 39 c2 89 66 8d 42 24 b0 2b 97 e4
40:  00 c3 58 20 45 2d 81 79 bd 27 95 1b 49 7c a1 0f
50:  ef c7 d9 0e 3f 32 7a c1 2a ad 6b 55 26 bf 4a 88
60:  30 91 21 ea 80 ce 03 f3 f2 44 0b 46 19 d5 bc 29
70:  4b 09 be 5b b6 86 85 37 cf d8 ed 14 5c d6 e5 71
80:  78 4f 76 c5 54 9c 87 98 da f7 ee 28 b8 93 c4 69
90:  a6 e6 eb 67 5d e3 f5 1d dc 38 a9 f8 47 48 10 a8
a0:  8f e1 74 5a 94 73 7f 33 08 31 61 c6 aa 02 77 6f
b0:  82 cd 41 07 22 9e 3d 99 84 a2 a7 a3 b2 17 d3 25
c0:  60 7e 5f de e8 ca e2 3e d7 fd 1f a0 16 1e 6e 7b
d0:  01 65 b5 b7 12 1c b4 fe f4 f1 92 7d c9 96 ec 9b
e0:  dd 18 13 0a c8 d2 3a 40 cc 06 d4 b1 ba 53 0c 4d
f0:  70 59 fb 68 8e d0 9d ff 56 6a fc 4c 8a af c0 3b
```

### 3.3 `ShiftRows`

Row `row in {0, 1, 2, 3}` is cyclically shifted left by `row` columns:

```text
out[4*c + row] = st[4*((c + row) % 4) + row]
```

Inverse (`InvShiftRows`) shifts right by `row` columns:

```text
out[4*((c + row) % 4) + row] = st[4*c + row]
```

### 3.4 `ColARX` (Columnar 16-Bit SPECK-Style ARX Mixing)

For each column `c in {0, 1, 2, 3}`, let `hi = (st[4c] << 8) | st[4c+1]` and `lo = (st[4c+2] << 8) | st[4c+3]`:

```text
hi' = (ROR16(hi, 7) + lo) mod 2^16
lo' = ROL16(lo, 2) ^ hi'
```

The exact inverse (`InvColARX`) recovers `(hi, lo)` cleanly:

```text
lo = ROR16(lo' ^ hi', 2)
hi = ROL16((hi' - lo) mod 2^16, 7)
```

### 3.5 Key Schedule (Non-Periodic, Algebraic, Invertible)

The 128-bit master key is parsed as four big-endian 32-bit words `w[0..3]`, setting `rk[0] = master_key`. For each round `r = 1 .. R`:

```text
rcon(r) = (0x9E3779B9 ^ (r * 0x85EBCA6B)) mod 2^32
t       = SubWord(ROTL32(w[3], 8)) ^ rcon(r)
w[0]   ^= t
w[1]   ^= w[0]
w[2]   ^= w[1]
w[3]   ^= w[2]
rk[r]   = w[0] || w[1] || w[2] || w[3]
```

where `SubWord` applies `SBOX` bytewise to all 4 bytes of a 32-bit word. Every `rk[r]` is distinct and non-periodic across `r`, while remaining completely invertible back to `rk[0]`:

```text
w3_prev = w[3] ^ w[2]
w2_prev = w[2] ^ w[1]
w1_prev = w[1] ^ w[0]
w0_prev = w[0] ^ (SubWord(ROTL32(w3_prev, 8)) ^ rcon(r))
```

---

## 4. Domain-Separated CTR + HMAC-SHA256 EtM Mode

`encrypt(plaintext, key, nonce, rounds=16)` and `decrypt(ciphertext, key, nonce, rounds=16)` implement an Encrypt-then-MAC (EtM) authenticated stream cipher:

1. **Domain-Separated Key Derivation:**
   - `k_enc = HMAC-SHA256(key, b"KLOSTER-ARX-SPN-128|ENC-KEY|v1")[:16]`
   - `k_mac = HMAC-SHA256(key, b"KLOSTER-ARX-SPN-128|MAC-KEY|v1")` (32 bytes)
2. **Nonce Normalization (`len(nonce) >= 1` required):**
   - If `len(nonce) == 12`: `iv12 = nonce`.
   - Otherwise: `iv12 = SHA256(b"KLOSTER-NONCE-V1|" || u32be(len(nonce)) || nonce)[:12]`.
3. **CTR Keystream Generation:**
   - For block index `ctr = 0, 1, ...`, generate `ks = encrypt_block(iv12 || u32be(ctr), k_enc, rounds=rounds)` and XOR with `plaintext` (zero padding required; supports empty `b""` and arbitrary byte lengths).
4. **Encrypt-then-MAC Tagging:**
   - `mac_msg = b"KLOSTER-ARX-SPN-128|ETM-V1|" || u32be(rounds) || u32be(len(nonce)) || nonce || u64be(len(ct_body)) || ct_body`
   - `tag = HMAC-SHA256(k_mac, mac_msg)` (32 bytes)
   - Output: `ct_body || tag`.
5. **Authentication-Before-Decryption:**
   - `decrypt` verifies `hmac.compare_digest(tag, expected_tag)` **before** generating any CTR keystream. Any tampered ciphertext byte, tampered tag byte, wrong key, wrong nonce, or round count mismatch raises `ValueError`.

---

## 5. Parameter Rationale: Why `ShiftRows + ColARX` & `16` Rounds

- **Controlled Diffusion Cliff (`1..4` rounds):** Because `ColARX` performs 16-bit ARX mixing within each 4-byte column while `ShiftRows` exchanges 1 byte per column per round across columns, a single-byte input difference spreads sequentially (`1 col -> 4 cols partially -> full state around round 4..5`). This produces a crisp, measurable diffusion cliff rather than saturating instantaneously in 2 rounds.
- **Full-Round Margin (`DEFAULT_FULL_ROUNDS = 16`):** Empirical diffusion saturates by round `5..8` (`SAC ~ 0.50`, `Hamming ~ 64/128`, Theorem 13 `ABSTAIN_INSUFFICIENT_EVIDENCE`). Choosing `16` rounds provides a `3.2x` round margin above the 5-round statistical cliff for experimental exploration.

---

## 6. Empirical Diagnostics & Self-Attack Findings

All metrics below are deterministically produced offline by `scripts/verify_kloster_experimental_cipher.py` (evidence SHA-256 prefix `1dd7a3f3dcf9ab5f`).

### 6.1 Round-by-Round Statistical Diagnostics (`1024` differential pairs, `256` SAC/BIC pairs, `256` CTR stream blocks)

Channel under test: unmixed column-1 `lo_in` differential byte `(ROR16(d_hi ^ d_lo, 2) >> 8) & 0xFF` induced by `pt[2] ^= 1`. `A_tau(p)` is evaluated at uniform slice `tau = 1/256` (`Nicholas Michael Kloster, March 6, 2026`).

| Rounds | `diff_entropy_bits` | `stream_entropy_bits` | `A_tau(p)` (`tau=1/256`) | `M_2^(U)` | `M_4^(1/4)` | `z_kloster` | `SAC mean` | `Hamming mean` | `BIC max |corr|` |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | `0.0000` | `4.96` | `1` | `1.00000` | `1.00000` | `11556.94` | `0.074` | `9.51 / 128` | `0.920` |
| 2 | `0.0000` | `5.99` | `1` | `1.00000` | `1.00000` | `11556.94` | `0.227` | `29.00 / 128` | `0.803` |
| 3 | `4.99` | `7.48` | `31` | `0.21366` | `0.46094` | `2433.62` | `0.430` | `55.09 / 128` | `0.480` |
| 4 | `6.34` | `7.93` | `54` | `0.07316` | `0.26563` | `803.47` | `0.495` | `63.31 / 128` | `0.242` |
| 8 | `7.80` | `7.94` | `90` | `0.00398` | `0.02095` | `0.80` | `0.502` | `64.22 / 128` | `0.242` |
| 12 | `7.82` | `7.96` | `90` | `0.00388` | `0.02065` | `-0.29` | `0.497` | `63.64 / 128` | `0.231` |
| 16 | `7.80` | `7.95` | `94` | `0.00398` | `0.02091` | `0.86` | `0.506` | `64.71 / 128` | `0.233` |

### 6.2 Self-Attack Probes (`seed = 2026`)

1. **1-Round Full 128-Bit Key Recovery (`49` chosen-plaintext queries):**
   - Because `lo' = ROL16(lo, 2) ^ hi'`, the post-whitening key `rk[1]` cancels in ciphertext XOR pairs `(C_base, C_d)`, giving the exact linear identity `ROR16(d_hi ^ d_lo, 2) = lo_base ^ lo_d`.
   - **Phase A (rows 2 and 3):** Three input deltas `(0x01, 0x02, 0x55)` per byte (`24` queries) uniquely isolate all 8 bytes of `rk[0]` feeding `lo`, yielding exact `lo_val` per column.
   - **Phase B (rows 0 and 1):** Three input deltas on row 0 and row 1 (`24` queries) plus `1` base query filter `(k0, k1)` via the single carry-in bit `c_bit0 = b1 >> 7 in {0, 1}` on bits `0..8` of `hi'`, recovering all 8 remaining bytes of `rk[0]` (`== master_key`) and subsequently `rk[1]` with zero key peeking.
   - Verified `exact_rk0_match = True`, `exact_rk1_match = True`, `unseen_ciphertext_match = True` (`49` queries).
2. **2-Round Probability-1 Truncated Differential:**
   - Input difference `pt[2] ^= 1` (col 0, row 2) moves via `ShiftRows` to col 2, row 2 in Round 0, activating only column 2 after Round 0 `ColARX`. After Round 1 `ShiftRows`, `col 1` and `col 2` both have `d_lo == 0`, so `ROR16(d_hi ^ d_lo, 2)` in output columns 1 and 2 equals `0` with probability `1.0` (`256/256` pairs) after Round 1 `ColARX`, detected by `KlosterSequentialStoppingController` in `64` samples (`z = 716.9937`).
3. **Theorem 13 Active-Stopping Round Distinguishers (`n_bins=256, delta=0.002, max_samples=2048`):**
   - Rounds `1, 2, 3, 4`: all return `DECIDE_SIGNAL` in `64` samples (`z_kloster = 716.99, 716.99, 185.71, 66.81`).
   - Full `16` rounds: exhausts the `2048`-sample budget at `z_kloster = 0.8083 < z_threshold = 6.411` and cleanly returns `ABSTAIN_INSUFFICIENT_EVIDENCE`.
4. **AEAD Negative Controls:**
   - Tampered ciphertext byte, tampered MAC tag byte, wrong key, wrong nonce, and round mismatch (`16` vs `8`) all raise `ValueError` before returning any plaintext.

---

## 7. Self-Generated Reference Test Vectors

- **Key (`16B`):** `00112233445566778899aabbccddeeff`
- **Block Plaintext (`16B`):** `000102030405060708090a0b0c0d0e0f`
- **1-Round Ciphertext:** `e3d0f924e0059352b236542fde92198e`
- **16-Round Ciphertext:** `f1aba6954d859ab7b0d18e2b5f730997`
- **AEAD (`plaintext = b"KLOSTER-ARX-SPN-128"`, `nonce = a0a1a2a3a4a5a6a7a8a9aaab`, `rounds = 16`):**  
  `df2a37364112cce72372f67943e0d168e50c320b25951c196187afa553485da478639beb53626e57b5b00bf088859639dd44b2`
