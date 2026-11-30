# Unified Cryptanalysis Taxonomy and Automated Family Router

## 1. Attribution and Epistemic Scope

- **Mathematical Framework Attribution**: Operational Metacognition `A_tau(p)`, spectral filtration moments `M_k(p)^(1/k)` (`M_4^(1/4)`), and Theorem 13 Finite-Sample Stopping Law are attributed solely to **Nicholas Michael Kloster** (March 6, 2026).
- **Constitutional Invariants**:
  - `offline_and_100pct_legal = True` (self-generated keys, ciphertexts, and test vectors only)
  - `external_actions = 0`
  - `cloud_tokens_used = 0`
  - `sentience_claimed = False`
  - `negative_controls_verified = True`
  - `theorem13_stopping_integrated = True`
- **Experimental Cipher Disclaimer (`KLOSTER-ARX-SPN-128`, M1 / R1)**:
  - `experimental_only = True`
  - `production_ready = False`
  - `independent_peer_review = False`
  - `unbreakable_claim = False`
  - `KLOSTER-ARX-SPN-128` is a research artifact designed for round-cliff measurement and self-attack analysis. It has not undergone independent cryptographic peer review and must never be used to protect sensitive or production data.

---

## 2. Architecture Overview

The unified observatory (`guiai.gem.kloster_unified_observatory`) integrates three offline cryptanalysis layers under a single canonical contract (`zoe-unified-cryptanalysis-observatory/v1`):

1. **Ring 1-4 Baseline Observatory (`C1-C33`)**: Preserves all 8 existing Ring 1-4 suite runners and their sealed evidence modules (`evidence/kloster-cryptanalysis/*.json`) untouched, providing pure in-memory adapters for `route_and_solve` and optional live full-ring verification (`include_rings_1_to_4=True`).
2. **Milestone M2 Missing-Family Solvers & Impossibility Bounds (`F5-F10`)**: Covers Classical (`caesar/affine`, `hill`, `playfair`, `rail_fence`, `columnar`), Stream/PRNG (`rc4`, `chacha20/salsa20`, `lcg`, `mt19937`), Block/Modes (`ecb`, `ctr`, `2des_mitm`, `aes128_square`), Public-Key/DLP (`rsa_common_modulus`, `rsa_fermat`, `rsa_pollard`, `dh_pohlig_hellman`, `dlp_bsgs`, `dsa_elgamal`), Hash/MAC/PQ (`truncated_hash_floyd`, `cbc_mac_splicing`, `merkle_hellman_lll`), and formal impossibility boundaries (`kloster_impossibility_bounds.py`).
3. **Milestone M1 Experimental Cipher (`KLOSTER-ARX-SPN-128`)**: Integrates 1-round 49-query key recovery, 2-to-4 round truncated differential distinguishers (`DECIDE_SIGNAL`), 5-to-16 round Theorem 13 uniform plateau abstention (`ABSTAIN_INSUFFICIENT_EVIDENCE`), and AEAD tamper/wrong-key/wrong-nonce controls.

### Automated Routing Pipeline

The `TAXONOMY_REGISTRY` defines **38 canonical family entries** across **7 major categories** (`classical`, `stream_prng`, `block_modes`, `public_key`, `hash_mac`, `post_quantum`, `experimental`), covering 100% of Ring 1-4 (`C1-C33`), Milestone M2 (`F5-F10`), and Milestone M1 (`KLOSTER-ARX-SPN-128`).

1. **Two-Pass Explicit & Alias Resolution (`classify_family`)**: Inspects `challenge_id` (`C1`..`C33`, `M1-R1`) first, then resolves specific scheme/cipher/algorithm aliases (`aes_ecb`, `aes_128`, `aes_reduced_square`, `aes_ctr`, `speck32_64`, `simon32_64`, `dsa_nonce_reuse`, `dsa_rfc6979`, `hmac_sha256`, `ml-kem-768`, `ml-dsa-65`, `caesar`) BEFORE falling back to broad category labels (`classical`, `stream`, `prng`, `block`, `block_mode`, `arx`, `asymmetric`, `mac`, `hash`, `post_quantum`) paired with structural observables.
2. **Blind Structural & Hex/OTP Separation (`classify_family`)**: When no hint is provided, classifies directly from challenge observables:
   - Hex & Binary Ciphertexts: even-length hex strings (`len >= 16`) are evaluated for repeated 16-byte ECB blocks (`block_ecb_oracle`) BEFORE classical text analysis; non-repeated hex or raw byte blobs (`len >= 16`) classify as `stream_otp_venona` rather than stripping digits `0-9` into `A-F` classical English.
   - Classical A-Z text: unbiased Index of Coincidence (`u_ic`), column-size-guarded periodic unbiased IC (`min_col >= 15` on `len <= 220`), `_english_chi2`, quadgram Rail Fence probe, and Playfair digraph invariants (`len % 2 == 0`, no `'J'`, no even-boundary doubles) vs uniform random A-Z OTP (`u_ic ~ 1/26`, `stream_otp_venona`).
   - Block & Stream observables: repeated 16-byte blocks (ECB), `(c1, c2, known_p1)` with/without `nonce`/`key` (CTR vs RC4), `(p1, c1, p2, c2)` (2DES MITM), `outputs` length (`>= 624` MT19937 vs `< 624` LCG), binary `bits` list (LFSR) vs integer `bits` (truncated hash), `rounds` + `nonce`/`oracle_fn` (`KLOSTER-ARX-SPN-128`) vs `(key, rounds)` (`AES-128`).
   - Algebraic & PQ observables: `(n, e1, e2, c1, c2)` (RSA common modulus), `n` (RSA factorization), `(p, g, ...)` (DH/DLP), `(q, r1/r, s1, s2)` (ECDSA vs DSA/ElGamal), `(m1, m2, t1/t2)` (CBC-MAC), `public_weights` (Knapsack), `(A, b, q)` / `params` / `(n, q, k/m/sigma/eta)` (LWE/ML-KEM/ML-DSA).
3. **Strict Anti-Fallback & Sound-Precondition Dispatch (`route_and_solve`)**:
   - **No Silent Demo Fallback**: Built-in self-test fixtures (`solve_fn(None)`) execute ONLY when the input is a pure selector/meta dictionary with zero caller payload keys. Any partial caller payload missing required fields returns `ABSTAIN_INSUFFICIENT_EVIDENCE` (`recovered=None`) or evaluates only the supported attack mode (such as ECB duplicate-block detection without an oracle, ChaCha20/Salsa20 `mode="nonce_reuse"` without `rounds`, RC4 `(c1, c2, known_p1)` defaulting to `keystream_reuse`, or short-Caesar 26-shift chi2/quadgram/word-LM verification).
   - **Sound Preconditions Without `negative_control=True`**: Distinct nonces (`nonce1 != nonce2` on CTR/ChaCha20/Salsa20/RC4, `r1 != r2` on ECDSA/DSA/ElGamal), full-round block/ARX configurations (`AES-128 >= 5`, `SPECK >= 10`, `SIMON >= 12`), sound MAC/hash (`hmac_sha256`, `sha256` without truncated `bits`), empty `ciphertexts=[]`, and standard NIST PQ parameters (`ml-kem-768`, `ml-dsa-65`) refuse or abstain with `recovered=None` and `impossible_or_hard=True`.
   - **Ring 1-4 Challenge Dispatch**: Pure `challenge_id` queries (`C1`..`C33`, including `C1`, `C4`, `C13`, `C26` Venona OTP depth, and `C32`) dispatch directly in-memory to their Ring adapter without overwriting sealed files.

---

## 3. Canonical Impossibility Boundary Types

Every family in `TAXONOMY_REGISTRY` is bound to one of 5 canonical mathematical impossibility / negative-control boundary classes:

| Boundary Type | Mathematical Basis | Sound Refusal Behavior |
|---|---|---|
| `shannon_otp` | Claude E. Shannon (1949): single-use uniform pad with `\|K\| >= \|M\|` achieves `I(M; C) = 0` and `H(M\|C) = H(M)`. | Returns `REFUSED_IMPOSSIBLE` / `ABSTAIN_INSUFFICIENT_EVIDENCE` with `recovered=None`. |
| `theorem13_diffusion_cliff` | Nicholas Michael Kloster (March 6, 2026): `A_tau(p)`, `M_2`, `M_4^(1/4)`, and Theorem 13 Stopping Law (`z_kloster < z_threshold`). | Returns `ABSTAIN_INSUFFICIENT_EVIDENCE` when full-round outputs/differentials reach the uniform plateau. |
| `post_quantum_hardness` | BKZ core-SVP bit-security (`0.292*beta` classical, `0.265*beta` PQ) and CJLOSS subset-sum density bound (`density >= 0.9408`). | Returns `REFUSED_HARD_INSTANCE` / `REFUSED_IMPOSSIBLE` on sound LWE/ML-KEM/ML-DSA or high-density knapsacks. |
| `collision_bound` | Birthday bound (`2^(n/2)` for `n=256` bits) and Merkle-Damgard vs HMAC/SHA-3 domain separation. | Refuses 256-bit birthday collision claims and rejects length-extension / splicing on HMAC or length-prefixed MACs. |
| `key_entropy_bound` | Algebraic invertibility, distinct RFC 6979 nonces, randomized IVs, safe prime separation, and exponential keyspace bounds (`2^56`, `2^112`, `2^128`). | Refuses brute-force/oracle recovery on sound keyspaces, distinct nonces, and randomized-IV or EtM modes. |

---

## 4. Complete Coverage Matrix (38 Families, 7 Categories, C1-C33 + M2 F5-F10 + M1 R1)

### Category 1: Classical Substitution, Transposition & Rotor (`classical`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `classical_caesar_affine` | M2-F5 / Ring 1 (`C1`) | Caesar/Affine chi2 + quadgram, monoalphabetic HMM | `shannon_otp` | Uniform random A-Z OTP abstains/refuses |
| `classical_hill` | M2-F5 | Known-plaintext `m x m` mod 26 inversion | `key_entropy_bound` | Non-invertible blocks mod 26 return `REFUSED_IMPOSSIBLE` |
| `classical_playfair` | M2-F5 / Ring 1.5 (`C13`) | 5x5 digraph simulated annealing + even-double proof | `key_entropy_bound` | Even-boundary doubles / `'J'` refuse; `<120` chars abstain |
| `classical_rail_fence` | M2-F5 | Rail-count quadgram sweep | `theorem13_diffusion_cliff` | Uniform random A-Z text fails quadgram threshold |
| `classical_columnar` | M2-F5 / Ring 1 (`C10`) / Ring 1.5 (`C13`) | Column permutation quadgram + word LM search | `theorem13_diffusion_cliff` | Uniform random A-Z text abstains |
| `classical_vigenere` | Ring 1 (`C2`, `C10`) | Friedman-Kloster `M_2` & `M_4^(1/4)` period sweep | `shannon_otp` | Full-length single-use pad returns `REFUSED_IMPOSSIBLE` |
| `classical_enigma_m3` | Ring 1 (`C9`) | Turing-Welchman Bombe crib menu search | `key_entropy_bound` | Unsteckerable / zero-crib hypotheses refused |
| `classical_kryptos_headline` | Ring 1 (`C10`) / Ring 1.5 (`C11`) | Quagmire III (K1-K3), Derthick 26-cycle decimation | `shannon_otp` | Unsolved Kryptos K4 & NSA May 26 remain `solved=False` |

### Category 2: Stream & Weak PRNG (`stream_prng`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `stream_rc4` | M2-F6 | Keystream reuse, Mantin-Shamir 2nd-byte bias | `theorem13_diffusion_cliff` | HMAC-SHA256 CSPRNG triggers Theorem 13 `ABSTAIN` |
| `stream_chacha_salsa` | M2-F6 | Reduced-round ARX differential, nonce reuse | `theorem13_diffusion_cliff` | Full 20-round ChaCha20 / Salsa20 triggers `ABSTAIN` |
| `stream_lfsr_bm` | Ring 1 (`C5`) | Berlekamp-Massey GF(2) minimal polynomial | `theorem13_diffusion_cliff` | SHA-256 CSPRNG bitstream refuses state clone |
| `stream_otp_venona` | M2-F10 / Ring 3 (`C26`) | Two-time pad crib-drag, key-shortage detection | `shannon_otp` | Single-use uniform pad returns `REFUSED_IMPOSSIBLE` |
| `prng_lcg` | M2-F6 | Determinantal GCD modulus + modular inverse | `key_entropy_bound` | Non-linear CSPRNG outputs collapse GCD -> `REFUSED_IMPOSSIBLE` |
| `prng_mt19937` | M2-F6 | 624-word untemper + twist state clone | `theorem13_diffusion_cliff` | CSPRNG words fail twist verification -> `ABSTAIN` |
| `prng_dual_ec_drbg` | Ring 3 (`C24`) | Kleptographic `P = dQ` backdoor state recovery | `theorem13_diffusion_cliff` | NIST SP 800-90A `HMAC_DRBG` triggers Theorem 13 `ABSTAIN` |

### Category 3: Block Ciphers & Modes (`block_modes`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `block_ecb_oracle` | M2-F7 | Duplicate 16-byte block detection, byte-at-a-time oracle | `key_entropy_bound` | Randomized-IV AES-CBC returns `REFUSED_IMPOSSIBLE` |
| `block_ctr_nonce_reuse` | M2-F7 | Keystream XOR recovery, CTR bit-flip malleability | `key_entropy_bound` | Unique-nonce CTR abstains; AES-GCM rejects bit-flips |
| `block_cbc_padding_oracle` | Ring 1 (`C7`) | PKCS#7 CBC byte-by-byte padding oracle | `key_entropy_bound` | Encrypt-then-MAC HMAC-SHA256 rejects tampered padding |
| `block_aead_gcm_forbidden` | Ring 2 (`C21`) | AES-GCM `GF(2^128)` nonce-reuse Forbidden Attack | `key_entropy_bound` | AES-GCM-SIV prevents GHASH key recovery |
| `block_2des_mitm` | M2-F7 | Bounded subspace Meet-in-the-Middle | `key_entropy_bound` | Full 56/112-bit keyspace exceeds budget -> `REFUSED_IMPOSSIBLE` |
| `block_aes128_square` | M2-F7 | 3-round Square zero-sum distinguisher, 4-round key recovery | `theorem13_diffusion_cliff` | Full 10-round FIPS 197 AES-128 triggers Theorem 13 `ABSTAIN` |
| `block_spn_differential_linear` | Ring 1 (`C6`) / Ring 1.5 (`C16`) | 4-round Biham-Shamir differential, Matsui linear | `theorem13_diffusion_cliff` | Full-round SPN collapses bias into `ABSTAIN` |
| `block_simon_speck_arx` | Ring 1.5 (`C12`) / Ring 4 (`C29`, `C30`) | SPECK-32/64 6-round, SIMON-32/64 8-round key recovery | `theorem13_diffusion_cliff` | Full 22-round SPECK & 32-round SIMON trigger `ABSTAIN` |
| `block_des_biham_shamir` | Ring 4 (`C31`) | 6-round FIPS-46 DES Biham-Shamir key recovery | `theorem13_diffusion_cliff` | Full 16-round DES triggers Theorem 13 `ABSTAIN` |
| `block_skipjack_clipper` | Ring 3 (`C25`) / Ring 4 (`C33`) | 4-rd SKIPJACK key recovery, 13-rd impossible diff, 16-bit LEAF | `theorem13_diffusion_cliff` | Full 32-round SKIPJACK & 128-bit HMAC LEAF trigger `ABSTAIN` |

### Category 4: Public-Key RSA / DLP / ECC (`public_key`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `asymmetric_rsa_common_modulus` | M2-F8 | Bezout common-modulus plaintext extraction | `key_entropy_bound` | Distinct moduli or `gcd(e1, e2) > 1` -> `REFUSED_IMPOSSIBLE` |
| `asymmetric_rsa_factorization` | M2-F8 / Ring 1 (`C4`) / Ring 1.5 (`C16`) | Fermat close primes, Pollard p-1/rho, Hastad, Wiener, Bleichenbacher | `key_entropy_bound` | Well-separated safe RSA primes & RSA-OAEP refuse |
| `asymmetric_dh_dlp` | M2-F8 | Pohlig-Hellman smooth order, Baby-Step Giant-Step | `key_entropy_bound` | Large Sophie Germain safe prime subgroup refuses |
| `asymmetric_dsa_elgamal` | M2-F8 | Repeated-nonce `k` private key recovery | `key_entropy_bound` | Distinct RFC 6979 nonces trigger `ABSTAIN` |
| `asymmetric_ecdsa_secp256k1` | Ring 1 (`C3`) / Ring 3 (`C23`) | `secp256k1` nonce reuse, biased-nonce HNP Decimal-110 LLL | `key_entropy_bound` | RFC 6979 unbiased nonces trigger Theorem 13 `ABSTAIN` |

### Category 5: Hash & MAC (`hash_mac`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `hash_truncated_collision` | M2-F9 / Ring 4 (`C32`) | Floyd cycle truncated SHA-256 collision, 19-step SHA-1 | `collision_bound` | Full 256-bit SHA-256 / SHA3-256 refuses collision claim |
| `hash_length_extension` | Ring 2 (`C21`) / Ring 4 (`C32`) | Merkle-Damgard SHA-1 / SHA-256 length extension | `collision_bound` | CNSA 2.0 HMAC-SHA384 & SHA3-384 refuse extension |
| `mac_cbc_splicing` | M2-F9 | Variable-length raw CBC-MAC block splicing forgery | `collision_bound` | Length-prefixed CBC-MAC & HMAC-SHA256 -> `REFUSED_IMPOSSIBLE` |

### Category 6: Post-Quantum Lattice & Stateful Hash Signatures (`post_quantum`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `pq_merkle_hellman_knapsack` | M2-F9 / M2-F10 | Low-density CJLOSS exact integer Cohen LLL | `post_quantum_hardness` | High-density knapsack (`d >= 0.9408`) -> `REFUSED_IMPOSSIBLE` |
| `pq_lwe_lattice` | M2-F10 / Ring 1 (`C8`) / Ring 1.5 (`C15`) / Ring 2 (`C20`) | Toy LWE/NTRU Kannan LLL, ML-KEM timing, ML-DSA leaky OLS | `post_quantum_hardness` | Sound ML-KEM-768 / ML-DSA-65 -> `REFUSED_HARD_INSTANCE` |
| `pq_rlwe_bio_crypto` | Ring 2 (`C17-C19`, `C22`) / Ring 3.5 (`C27-C28`) | FIPS 203 NTT RLWE homomorphic cohort & noise budget | `post_quantum_hardness` | Compromised-share & non-clinical gates block invalid access |
| `pq_lms_wots_stateful` | Ring 1.5 (`C14`) | WOTS+ leaf-reuse signature forgery | `post_quantum_hardness` | Atomic monotonic state guard refuses leaf reuse |

### Category 7: Experimental Cipher (`experimental`)
| Family Key | Origin / Challenges | Weak Attack Modes | Boundary Type | Sound Refusal Mode |
|---|---|---|---|---|
| `experimental_kloster_arx_spn_128` | M1-R1 | 1-round 49-query key recovery, 2-to-4 round truncated diff | `theorem13_diffusion_cliff` | 5..16 rounds trigger `ABSTAIN`; AEAD rejects tamper/wrong key/nonce |

---

## 5. Verification Commands

- Fast offline verification (reads cached Ring 1-4 evidence read-only, runs live M1 + M2 + unified routing/impossibility):
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=guiai-lab:components/Zoe-Autonomy/src python3 scripts/verify_unified_cryptanalysis_observatory.py`
- Full live Ring 1-4 in-memory verification:
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=guiai-lab:components/Zoe-Autonomy/src python3 scripts/verify_unified_cryptanalysis_observatory.py --include-rings-1-to-4`
- Unit test suite:
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=guiai-lab:components/Zoe-Autonomy/src python3 -m pytest -p no:cacheprovider -v components/Zoe-Autonomy/tests/test_unified_cryptanalysis_observatory.py`
