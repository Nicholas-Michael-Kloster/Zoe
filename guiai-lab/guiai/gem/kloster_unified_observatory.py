"""Unified Cryptanalysis Taxonomy & Automated Family Router (Milestone M3 / F11).

Integrates all three layers of the Zoe Cryptanalysis Observatory:
  1. Ring 1-4 (`C1-C33`) verified offline observatory modules (in-memory, zero disk writes).
  2. Milestone M2 (`F5-F10`) missing-family solvers and impossibility boundaries.
  3. Milestone M1 (`KLOSTER-ARX-SPN-128`) experimental cipher diagnostics and self-attacks.

Grounds every family in formal impossibility and negative-control boundaries:
  - Shannon (1949) OTP perfect secrecy
  - Nicholas Michael Kloster (March 6, 2026) Operational Metacognition A_tau(p),
    spectral moment M_4^(1/4), and Theorem 13 Sequential Stopping Law
  - Post-quantum lattice/subset-sum hardness, collision bounds, and key-entropy bounds

IMPORTANT EXPERIMENTAL DISCLAIMER (R1 / Constitution Articles II, III, V):
  KLOSTER-ARX-SPN-128 is experimental_only=True, production_ready=False,
  independent_peer_review=False, unbreakable_claim=False.
  100% offline, self-generated test vectors only, external_actions=0, cloud_tokens_used=0.
"""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
from typing import Any, Callable, Dict, List, Sequence, Tuple

import numpy as np

from . import kloster_bio_crypto_circle as _ring2_bio
from . import kloster_botanical_atlas_36 as _ring3_c27
from . import kloster_botanical_neuro_oncology as _ring2_c17
from . import kloster_cnsa2_mldsa_gcm_hash as _ring2_c20_21
from . import kloster_cryptanalysis_boss_rush as _ring1_boss
from . import kloster_cryptanalysis_classical as _ring1_cls
from . import kloster_cryptanalysis_modern as _ring1_mod
from . import kloster_experimental_cipher as _m1
from . import kloster_impossibility_bounds as _bounds
from . import kloster_nextgen_crypto_bench as nextgen_bench
from . import kloster_nsa_cnsa2_and_advanced as _ring1b_adv
from . import kloster_sha512_observatory as sha512_observatory
from . import kloster_nsa_puzzles as _ring1b_puz
from . import kloster_nsa_ring3_lattice_klepto as _ring3_lat
from . import kloster_nsa_ring3_skipjack_venona as _ring3_skp
from . import kloster_nsa_ring4_arx_des as _ring4_arx
from . import kloster_nsa_ring4_sha1_clipper as _ring4_sha
from . import kloster_pharmacophore_spatial_c28 as _ring3_c28
from . import kloster_scrna_encrypted_pains as _ring2_scrna
from . import kloster_solvers_block_pk_pq as _m2_bpq
from . import kloster_solvers_classical_stream as _m2_cs
from .kloster_cryptanalysis_classical import score_word_lm
from .kloster_stopping_law import (
    kloster_unbiased_chi2_stats,
    predict_kloster_min_samples,
)

CONTRACT = "zoe-unified-cryptanalysis-observatory/v1"
EQUATION_AUTHOR = "Nicholas Michael Kloster"
EQUATION_DATE = "2026-03-06"
MAX_ROUNDS = 256
MAX_SAMPLES = 200000
MAX_NONCE_DEPTH = 64
MAX_NONCE_NODES = 4096
MAX_LWE_DIM = 16_384
MAX_M1_SAMPLES = 16_384
MAX_M1_WORK = 200_000
MAX_VIGENERE_LEN = 20_000
MAX_LFSR_BITS = 4_096
MAX_LFSR_PREDICT_WORK = 2_000_000
MAX_FLOYD_BITS = 38
MAX_FLOYD_PREFIX_BYTES = 4096
MAX_HEX_CT_CHARS = 400_000
MAX_ECB_CT_BYTES = MAX_HEX_CT_CHARS // 2
MAX_SELECTOR_LEN = 256
_SELECTOR_STR_KEYS: Tuple[str, ...] = (
    "challenge_id",
    "family",
    "cipher",
    "scheme",
    "algorithm",
    "target",
    "attack",
)
_HEX_CHARS_RE = re.compile(r"\A[0-9a-fA-F]+\Z")

CANONICAL_MAJOR_CATEGORIES: Tuple[str, ...] = (
    "classical",
    "stream_prng",
    "block_modes",
    "public_key",
    "hash_mac",
    "post_quantum",
    "experimental",
)

CANONICAL_BOUNDARY_TYPES: Tuple[str, ...] = (
    "shannon_otp",
    "theorem13_diffusion_cliff",
    "post_quantum_hardness",
    "collision_bound",
    "key_entropy_bound",
)

RING_1_TO_4_EVIDENCE_FILES: Tuple[str, ...] = (
    "kloster-cryptanalysis-report.json",
    "nsa-research-puzzle-pack-report.json",
    "bio-crypto-circle-report.json",
    "cnsa2-scrna-ring2-report.json",
    "nsa-ring3-deep-crypto-report.json",
    "botanical-atlas-c27-report.json",
    "pharmacophore-spatial-c28-report.json",
    "nsa-ring4-crack-arsenal-report.json",
)


def _reg(
    major_category: str,
    ring_or_origin: str,
    challenge_ids: List[str],
    weak_attack_modes: List[str],
    solver_entrypoint: str,
    impossibility_boundary_type: str,
    negative_control_entrypoint: str,
    sound_refusal_mode: str,
) -> Dict[str, Any]:
    return {
        "major_category": major_category,
        "ring_or_origin": ring_or_origin,
        "challenge_ids": challenge_ids,
        "weak_attack_modes": weak_attack_modes,
        "solver_entrypoint": solver_entrypoint,
        "impossibility_boundary_type": impossibility_boundary_type,
        "negative_control_entrypoint": negative_control_entrypoint,
        "sound_refusal_mode": sound_refusal_mode,
    }


TAXONOMY_REGISTRY: Dict[str, Dict[str, Any]] = {
    # 1. Classical Substitution / Transposition / Rotor
    "classical_caesar_affine": _reg(
        "classical",
        "M2-F5 / Ring 1 (C1)",
        ["M2-F5", "C1"],
        ["caesar_shift_chi2", "affine_key_sweep", "monoalphabetic_hmm"],
        "guiai.gem.kloster_solvers_classical_stream:solve_caesar_affine",
        "shannon_otp",
        "guiai.gem.kloster_solvers_classical_stream:verify_caesar_affine_negative_control",
        "Uniform random A-Z OTP refuses Affine/Caesar key recovery via Shannon + Theorem 13.",
    ),
    "classical_hill": _reg(
        "classical",
        "M2-F5",
        ["M2-F5"],
        ["known_plaintext_matrix_inv_2x2", "known_plaintext_matrix_inv_3x3"],
        "guiai.gem.kloster_solvers_classical_stream:solve_hill_cipher",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_classical_stream:verify_hill_cipher_negative_control",
        "Non-invertible plaintext blocks modulo 26 trigger REFUSED_IMPOSSIBLE.",
    ),
    "classical_playfair": _reg(
        "classical",
        "M2-F5 / Ring 1.5 (C13)",
        ["M2-F5", "C13"],
        ["digraph_simulated_annealing", "even_double_elimination"],
        "guiai.gem.kloster_solvers_classical_stream:solve_playfair",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_classical_stream:verify_playfair_negative_control",
        "Even-boundary double letters or J refuse Playfair; short/random inputs abstain.",
    ),
    "classical_rail_fence": _reg(
        "classical",
        "M2-F5",
        ["M2-F5"],
        ["rail_count_quadgram_sweep"],
        "guiai.gem.kloster_solvers_classical_stream:solve_rail_fence",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_solvers_classical_stream:verify_rail_fence_negative_control",
        "Uniform random A-Z sequence falls below English quadgram threshold and abstains.",
    ),
    "classical_columnar": _reg(
        "classical",
        "M2-F5 / Ring 1 (C10) / Ring 1.5 (C13)",
        ["M2-F5", "C10", "C13"],
        ["column_permutation_quadgram_word_search"],
        "guiai.gem.kloster_solvers_classical_stream:solve_columnar_transposition",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_solvers_classical_stream:verify_columnar_transposition_negative_control",
        "Uniform random A-Z sequence abstains under quadgram and Theorem 13 thresholds.",
    ),
    "classical_vigenere": _reg(
        "classical",
        "Ring 1 (C2, C10)",
        ["C2", "C10"],
        ["friedman_kloster_m2_m4_period_sweep", "caesar_column_chi2"],
        "guiai.gem.kloster_cryptanalysis_classical:crack_vigenere_friedman_kloster",
        "shannon_otp",
        "guiai.gem.kloster_impossibility_bounds:evaluate_shannon_otp_secrecy",
        "Full-length single-use pad (|K| >= |M|) triggers REFUSED_IMPOSSIBLE.",
    ),
    "classical_enigma_m3": _reg(
        "classical",
        "Ring 1 (C9)",
        ["C9"],
        ["turing_welchman_bombe_crib_menu"],
        "guiai.gem.kloster_cryptanalysis_boss_rush:crack_enigma_m3_bombe",
        "key_entropy_bound",
        "guiai.gem.kloster_cryptanalysis_boss_rush:crack_enigma_m3_bombe",
        "Zero-crib or uniform unsteckerable hypothesis triggers honest refusal.",
    ),
    "classical_kryptos_headline": _reg(
        "classical",
        "Ring 1 (C10) / Ring 1.5 (C11)",
        ["C10", "C11"],
        ["quagmire_iii_k1_k2_k3", "derthick_26_cycle_decimation"],
        "guiai.gem.kloster_nsa_puzzles:crack_nsa_headline_puzzle",
        "shannon_otp",
        "guiai.gem.kloster_nsa_puzzles:forensic_elimination_may26_and_k4",
        "Unsolved Kryptos K4 and NSA May 26 remain honestly labeled solved=False / ABSTAIN.",
    ),
    # 2. Stream & Weak PRNG
    "stream_rc4": _reg(
        "stream_prng",
        "M2-F6",
        ["M2-F6"],
        ["keystream_reuse", "mantin_shamir_second_byte_bias"],
        "guiai.gem.kloster_solvers_classical_stream:solve_rc4_bias_and_reuse",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_solvers_classical_stream:verify_rc4_negative_control",
        "HMAC-SHA256 CSPRNG stream triggers Theorem 13 ABSTAIN_INSUFFICIENT_EVIDENCE.",
    ),
    "stream_chacha_salsa": _reg(
        "stream_prng",
        "M2-F6",
        ["M2-F6"],
        ["reduced_round_arx_differential", "nonce_reuse"],
        "guiai.gem.kloster_solvers_classical_stream:solve_reduced_chacha_salsa",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_solvers_classical_stream:verify_chacha_salsa_negative_control",
        "Full 20-round RFC 8439 ChaCha20 and Salsa20 trigger Theorem 13 ABSTAIN.",
    ),
    "stream_lfsr_bm": _reg(
        "stream_prng",
        "Ring 1 (C5)",
        ["C5"],
        ["berlekamp_massey_gf2_minimal_polynomial"],
        "guiai.gem.kloster_cryptanalysis_classical:crack_lfsr_berlekamp_massey",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_cryptanalysis_classical:crack_lfsr_berlekamp_massey",
        "SHA-256 CSPRNG bitstream exhibits linear complexity ~ n/2 and refuses state clone.",
    ),
    "stream_otp_venona": _reg(
        "stream_prng",
        "M2-F10 / Ring 3 (C26)",
        ["M2-F10", "C26"],
        ["two_time_pad_crib_drag", "key_shortage_detection"],
        "guiai.gem.kloster_impossibility_bounds:evaluate_shannon_otp_secrecy",
        "shannon_otp",
        "guiai.gem.kloster_impossibility_bounds:evaluate_shannon_otp_secrecy",
        "Single-use uniform pad with |K| >= |M| returns REFUSED_IMPOSSIBLE (Shannon 1949).",
    ),
    "prng_lcg": _reg(
        "stream_prng",
        "M2-F6",
        ["M2-F6"],
        ["determinantal_gcd_modulus", "modular_inverse_multiplier"],
        "guiai.gem.kloster_solvers_classical_stream:solve_lcg_parameters",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_classical_stream:verify_lcg_negative_control",
        "Non-linear CSPRNG outputs collapse LCG GCD and return REFUSED_IMPOSSIBLE.",
    ),
    "prng_mt19937": _reg(
        "stream_prng",
        "M2-F6",
        ["M2-F6"],
        ["624_word_untemper_twist_clone"],
        "guiai.gem.kloster_solvers_classical_stream:solve_mt19937_state",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_solvers_classical_stream:verify_mt19937_negative_control",
        "CSPRNG 32-bit words fail twist prediction check and trigger ABSTAIN.",
    ),
    "prng_dual_ec_drbg": _reg(
        "stream_prng",
        "Ring 3 (C24)",
        ["C24"],
        ["kleptographic_p_eq_dq_backdoor_state_recovery"],
        "guiai.gem.kloster_nsa_ring3_lattice_klepto:lab_dual_ec_drbg_kleptography",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_nsa_ring3_lattice_klepto:lab_dual_ec_drbg_kleptography",
        "NIST SP 800-90A HMAC_DRBG negative control triggers Theorem 13 ABSTAIN.",
    ),
    # 3. Block Ciphers & Modes
    "block_ecb_oracle": _reg(
        "block_modes",
        "M2-F7",
        ["M2-F7"],
        ["duplicate_16b_block_detection", "byte_at_a_time_oracle"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_ecb_oracle",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_ecb_negative_control",
        "Randomized-IV AES-CBC eliminates duplicate blocks and returns REFUSED_IMPOSSIBLE.",
    ),
    "block_ctr_nonce_reuse": _reg(
        "block_modes",
        "M2-F7",
        ["M2-F7"],
        ["keystream_xor_recovery", "ctr_bit_flipping_malleability"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_ctr_nonce_reuse",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_ctr_negative_control",
        "Unique-nonce CTR triggers Theorem 13 ABSTAIN and AES-GCM rejects bit-flips.",
    ),
    "block_cbc_padding_oracle": _reg(
        "block_modes",
        "Ring 1 (C7)",
        ["C7"],
        ["pkcs7_cbc_byte_by_byte_padding_oracle"],
        "guiai.gem.kloster_cryptanalysis_modern:crack_cbc_padding_oracle",
        "key_entropy_bound",
        "guiai.gem.kloster_cryptanalysis_modern:crack_cbc_padding_oracle",
        "Encrypt-then-MAC HMAC-SHA256 rejects padding tampering before decryption.",
    ),
    "block_aead_gcm_forbidden": _reg(
        "block_modes",
        "Ring 2 (C21)",
        ["C21"],
        ["aes_gcm_gf2_128_nonce_reuse_forbidden_attack"],
        "guiai.gem.kloster_cnsa2_mldsa_gcm_hash:lab_cnsa2_gcm_forbidden_and_length_extension",
        "key_entropy_bound",
        "guiai.gem.kloster_cnsa2_mldsa_gcm_hash:lab_cnsa2_gcm_forbidden_and_length_extension",
        "AES-GCM-SIV nonce-misuse resistance prevents GHASH authentication key recovery.",
    ),
    "block_2des_mitm": _reg(
        "block_modes",
        "M2-F7",
        ["M2-F7"],
        ["bounded_meet_in_the_middle"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_2des_mitm",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_2des_mitm_negative_control",
        "Full 56/112-bit 2DES/3DES keyspace exceeds bounded MITM budget -> REFUSED_IMPOSSIBLE.",
    ),
    "block_aes128_square": _reg(
        "block_modes",
        "M2-F7",
        ["M2-F7"],
        ["3rd_square_zero_sum_distinguisher", "4rd_square_key_recovery"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_aes128_reduced_square",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_aes128_full_round_negative_control",
        "Full 10-round FIPS 197 AES-128 eliminates Square balance and triggers Theorem 13 ABSTAIN.",
    ),
    "block_spn_differential_linear": _reg(
        "block_modes",
        "Ring 1 (C6) / Ring 1.5 (C16)",
        ["C6", "C16"],
        ["4rd_biham_shamir_differential", "4rd_matsui_linear_pileup"],
        "guiai.gem.kloster_cryptanalysis_modern:crack_spn_differential_biham_shamir",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_nsa_cnsa2_and_advanced:crack_matsui_linear_and_bleichenbacher",
        "Full-round randomized S-box trails collapse bias into Theorem 13 ABSTAIN.",
    ),
    "block_simon_speck_arx": _reg(
        "block_modes",
        "Ring 1.5 (C12) / Ring 4 (C29, C30)",
        ["C12", "C29", "C30"],
        ["speck32_64_6rd_key_recovery", "simon32_64_8rd_key_recovery"],
        "guiai.gem.kloster_nsa_ring4_arx_des:crack_nsa_speck32_64_full_key",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_nsa_ring4_arx_des:crack_nsa_simon32_64_full_key",
        "Full 22-round SPECK-32/64 and 32-round SIMON-32/64 trigger Theorem 13 ABSTAIN.",
    ),
    "block_des_biham_shamir": _reg(
        "block_modes",
        "Ring 4 (C31)",
        ["C31"],
        ["6rd_fips46_des_biham_shamir_key_recovery"],
        "guiai.gem.kloster_nsa_ring4_arx_des:crack_nsa_des_biham_shamir",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_nsa_ring4_arx_des:crack_nsa_des_biham_shamir",
        "Full 16-round DES triggers Theorem 13 ABSTAIN over differential channel.",
    ),
    "block_skipjack_clipper": _reg(
        "block_modes",
        "Ring 3 (C25) / Ring 4 (C33)",
        ["C25", "C33"],
        ["4rd_skipjack_key_recovery", "13rd_impossible_diff", "16bit_clipper_leaf_forgery"],
        "guiai.gem.kloster_nsa_ring4_sha1_clipper:crack_nsa_clipper_leaf_and_skipjack",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_nsa_ring3_skipjack_venona:analyze_nsa_skipjack_impossible_diff",
        "Full 32-round SKIPJACK and 128-bit CNSA 2.0 HMAC LEAF trigger ABSTAIN.",
    ),
    # 4. Public-Key RSA / DLP / ECC
    "asymmetric_rsa_common_modulus": _reg(
        "public_key",
        "M2-F8",
        ["M2-F8"],
        ["bezout_common_modulus_extraction"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_rsa_common_modulus",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_rsa_common_modulus_negative_control",
        "Distinct moduli or gcd(e1, e2) > 1 trigger REFUSED_IMPOSSIBLE.",
    ),
    "asymmetric_rsa_factorization": _reg(
        "public_key",
        "M2-F8 / Ring 1 (C4) / Ring 1.5 (C16)",
        ["M2-F8", "C4", "C16"],
        ["fermat_close_primes", "pollard_p1_rho", "hastad_wiener", "bleichenbacher_pkcs1"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_rsa_fermat",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_rsa_factorization_negative_control",
        "Safe well-separated RSA primes and RSA-OAEP refuse bounded factorization/oracle.",
    ),
    "asymmetric_dh_dlp": _reg(
        "public_key",
        "M2-F8",
        ["M2-F8"],
        ["pohlig_hellman_smooth_order", "baby_step_giant_step"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_dh_pohlig_hellman",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_dh_dlp_negative_control",
        "Large Sophie Germain safe prime subgroup refuses Pohlig-Hellman & BSGS.",
    ),
    "asymmetric_dsa_elgamal": _reg(
        "public_key",
        "M2-F8",
        ["M2-F8"],
        ["dsa_elgamal_repeated_nonce_k_recovery"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_dsa_elgamal_nonce_reuse",
        "key_entropy_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_dsa_elgamal_negative_control",
        "Distinct deterministic RFC 6979 nonces prevent elimination and trigger ABSTAIN.",
    ),
    "asymmetric_ecdsa_secp256k1": _reg(
        "public_key",
        "Ring 1 (C3) / Ring 3 (C23)",
        ["C3", "C23"],
        ["secp256k1_nonce_reuse", "biased_nonce_hnp_decimal110_lll"],
        "guiai.gem.kloster_cryptanalysis_modern:crack_ecdsa_secp256k1_nonce_reuse",
        "key_entropy_bound",
        "guiai.gem.kloster_nsa_ring3_lattice_klepto:crack_ecdsa_biased_nonce_hnp",
        "RFC 6979 unbiased nonces trigger Theorem 13 ABSTAIN.",
    ),
    # 5. Hash & MAC
    "hash_truncated_collision": _reg(
        "hash_mac",
        "M2-F9 / Ring 4 (C32)",
        ["M2-F9", "C32"],
        ["floyd_cycle_truncated_sha256", "19step_sha1_structural_collision"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_truncated_hash_floyd_collision",
        "collision_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_hash_collision_negative_control",
        "Full 256-bit SHA-256 / SHA3-256 refuses birthday collision claim.",
    ),
    "hash_length_extension": _reg(
        "hash_mac",
        "Ring 2 (C21) / Ring 4 (C32)",
        ["C21", "C32"],
        ["merkle_damgard_sha1_sha256_length_extension"],
        "guiai.gem.kloster_nsa_ring4_sha1_clipper:crack_nsa_sha1_collision_and_extension",
        "collision_bound",
        "guiai.gem.kloster_cnsa2_mldsa_gcm_hash:lab_cnsa2_gcm_forbidden_and_length_extension",
        "CNSA 2.0 HMAC-SHA384 and sponge SHA3-384 refuse Merkle-Damgard extension.",
    ),
    "mac_cbc_splicing": _reg(
        "hash_mac",
        "M2-F9",
        ["M2-F9"],
        ["variable_length_raw_cbc_mac_block_splicing"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_cbc_mac_forgery",
        "collision_bound",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_cbc_mac_negative_control",
        "Length-prefixed CBC-MAC and HMAC-SHA256 defeat splicing -> REFUSED_IMPOSSIBLE.",
    ),
    # 6. Post-Quantum Lattice & Stateful Hash Signatures
    "pq_merkle_hellman_knapsack": _reg(
        "post_quantum",
        "M2-F9 / M2-F10",
        ["M2-F9", "M2-F10"],
        ["low_density_cjloss_exact_integer_lll"],
        "guiai.gem.kloster_solvers_block_pk_pq:solve_merkle_hellman_lll",
        "post_quantum_hardness",
        "guiai.gem.kloster_solvers_block_pk_pq:verify_knapsack_and_pq_negative_control",
        "High-density knapsack (d >= 0.9408) triggers REFUSED_IMPOSSIBLE / REFUSED_HARD.",
    ),
    "pq_lwe_lattice": _reg(
        "post_quantum",
        "M2-F10 / Ring 1 (C8) / Ring 1.5 (C15) / Ring 2 (C20)",
        ["M2-F10", "C8", "C15", "C20"],
        ["toy_lwe_ntru_kannan_lll", "mlkem_timing_oracle", "mldsa_leaky_ols"],
        "guiai.gem.kloster_impossibility_bounds:evaluate_post_quantum_hardness",
        "post_quantum_hardness",
        "guiai.gem.kloster_impossibility_bounds:evaluate_post_quantum_hardness",
        "Sound ML-KEM-768 / ML-DSA-65 / NTRU BKZ core-SVP returns REFUSED_HARD_INSTANCE.",
    ),
    "pq_rlwe_bio_crypto": _reg(
        "post_quantum",
        "Ring 2 (C17-C19, C22) / Ring 3.5 (C27-C28)",
        ["C17", "C18", "C19", "C22", "C27", "C28"],
        ["fips203_ntt_rlwe_homomorphic_cohort_and_noise_budget"],
        "guiai.gem.kloster_bio_crypto_circle:run_bio_crypto_circle_suite",
        "post_quantum_hardness",
        "guiai.gem.kloster_bio_crypto_circle:run_bio_crypto_circle_suite",
        "Compromised-share / zero-PHI / non-clinical gate blocks invalid decryption.",
    ),
    "pq_lms_wots_stateful": _reg(
        "post_quantum",
        "Ring 1.5 (C14)",
        ["C14"],
        ["wots_plus_leaf_reuse_forgery"],
        "guiai.gem.kloster_nsa_cnsa2_and_advanced:lab_cnsa2_lms_wots_forgery_and_guard",
        "post_quantum_hardness",
        "guiai.gem.kloster_nsa_cnsa2_and_advanced:lab_cnsa2_lms_wots_forgery_and_guard",
        "Atomic monotonic state guard refuses leaf reuse and enforces EUF-CMA.",
    ),
    # 7. Experimental Cipher (M1)
    "experimental_kloster_arx_spn_128": _reg(
        "experimental",
        "M1-R1",
        ["M1-R1"],
        ["1round_49query_key_recovery", "2to4round_truncated_diff_distinguisher"],
        "guiai.gem.kloster_experimental_cipher:run_self_attack_probes",
        "theorem13_diffusion_cliff",
        "guiai.gem.kloster_experimental_cipher:run_self_attack_probes",
        "5..16 rounds trigger Theorem 13 ABSTAIN; AEAD rejects tamper/wrong key/nonce.",
    ),
}

_EXPLICIT_ALIASES: Dict[str, str] = {
    "caesar": "classical_caesar_affine",
    "affine": "classical_caesar_affine",
    "classical_affine": "classical_caesar_affine",
    "monoalphabetic": "classical_caesar_affine",
    "hill": "classical_hill",
    "classical_hill": "classical_hill",
    "playfair": "classical_playfair",
    "classical_playfair": "classical_playfair",
    "rail_fence": "classical_rail_fence",
    "railfence": "classical_rail_fence",
    "classical_rail_fence": "classical_rail_fence",
    "columnar": "classical_columnar",
    "columnar_transposition": "classical_columnar",
    "classical_columnar": "classical_columnar",
    "vigenere": "classical_vigenere",
    "enigma": "classical_enigma_m3",
    "enigma_m3": "classical_enigma_m3",
    "kryptos": "classical_kryptos_headline",
    "headline": "classical_kryptos_headline",
    "rc4": "stream_rc4",
    "stream_rc4": "stream_rc4",
    "chacha": "stream_chacha_salsa",
    "chacha20": "stream_chacha_salsa",
    "salsa": "stream_chacha_salsa",
    "salsa20": "stream_chacha_salsa",
    "chacha_salsa": "stream_chacha_salsa",
    "stream_chacha_salsa": "stream_chacha_salsa",
    "lfsr": "stream_lfsr_bm",
    "berlekamp_massey": "stream_lfsr_bm",
    "otp": "stream_otp_venona",
    "shannon_otp": "stream_otp_venona",
    "venona": "stream_otp_venona",
    "lcg": "prng_lcg",
    "prng_lcg": "prng_lcg",
    "mt19937": "prng_mt19937",
    "prng_mt19937": "prng_mt19937",
    "dual_ec_drbg": "prng_dual_ec_drbg",
    "ecb": "block_ecb_oracle",
    "ecb_oracle": "block_ecb_oracle",
    "ctr": "block_ctr_nonce_reuse",
    "ctr_nonce_reuse": "block_ctr_nonce_reuse",
    "cbc": "block_cbc_padding_oracle",
    "cbc_padding_oracle": "block_cbc_padding_oracle",
    "aes_gcm": "block_aead_gcm_forbidden",
    "gcm": "block_aead_gcm_forbidden",
    "2des": "block_2des_mitm",
    "2des_mitm": "block_2des_mitm",
    "aes": "block_aes128_square",
    "aes128": "block_aes128_square",
    "aes-128": "block_aes128_square",
    "aes128_reduced_square": "block_aes128_square",
    "spn": "block_spn_differential_linear",
    "simon": "block_simon_speck_arx",
    "speck": "block_simon_speck_arx",
    "des": "block_des_biham_shamir",
    "skipjack": "block_skipjack_clipper",
    "clipper": "block_skipjack_clipper",
    "rsa_common_modulus": "asymmetric_rsa_common_modulus",
    "rsa_fermat": "asymmetric_rsa_factorization",
    "rsa_pollard": "asymmetric_rsa_factorization",
    "rsa_factorization": "asymmetric_rsa_factorization",
    "dh": "asymmetric_dh_dlp",
    "dlp": "asymmetric_dh_dlp",
    "pohlig_hellman": "asymmetric_dh_dlp",
    "bsgs": "asymmetric_dh_dlp",
    "dsa": "asymmetric_dsa_elgamal",
    "elgamal": "asymmetric_dsa_elgamal",
    "ecdsa": "asymmetric_ecdsa_secp256k1",
    "secp256k1": "asymmetric_ecdsa_secp256k1",
    "truncated_hash": "hash_truncated_collision",
    "floyd_collision": "hash_truncated_collision",
    "sha1": "hash_length_extension",
    "length_extension": "hash_length_extension",
    "cbc_mac": "mac_cbc_splicing",
    "cbc-mac": "mac_cbc_splicing",
    "knapsack": "pq_merkle_hellman_knapsack",
    "merkle_hellman": "pq_merkle_hellman_knapsack",
    "merkle-hellman": "pq_merkle_hellman_knapsack",
    "lwe": "pq_lwe_lattice",
    "ntru": "pq_lwe_lattice",
    "ml_kem": "pq_lwe_lattice",
    "ml-kem": "pq_lwe_lattice",
    "kyber": "pq_lwe_lattice",
    "ml_dsa": "pq_lwe_lattice",
    "ml-dsa": "pq_lwe_lattice",
    "dilithium": "pq_lwe_lattice",
    "rlwe": "pq_rlwe_bio_crypto",
    "bio_crypto": "pq_rlwe_bio_crypto",
    "lms": "pq_lms_wots_stateful",
    "wots": "pq_lms_wots_stateful",
    "kloster": "experimental_kloster_arx_spn_128",
    "kloster_arx_spn_128": "experimental_kloster_arx_spn_128",
    "kloster-arx-spn-128": "experimental_kloster_arx_spn_128",
    "experimental": "experimental_kloster_arx_spn_128",
    "aes_ecb": "block_ecb_oracle",
    "aes-ecb": "block_ecb_oracle",
    "aes_128": "block_aes128_square",
    "aes_reduced_square": "block_aes128_square",
    "aes128_square": "block_aes128_square",
    "aes_ctr": "block_ctr_nonce_reuse",
    "aes-ctr": "block_ctr_nonce_reuse",
    "aes_cbc": "block_cbc_padding_oracle",
    "speck32_64": "block_simon_speck_arx",
    "speck-32/64": "block_simon_speck_arx",
    "simon32_64": "block_simon_speck_arx",
    "simon-32/64": "block_simon_speck_arx",
    "dsa_nonce_reuse": "asymmetric_dsa_elgamal",
    "dsa_rfc6979": "asymmetric_dsa_elgamal",
    "ecdsa_nonce_reuse": "asymmetric_ecdsa_secp256k1",
    "ecdsa_rfc6979": "asymmetric_ecdsa_secp256k1",
    "hmac_sha256": "mac_cbc_splicing",
    "hmac-sha256": "mac_cbc_splicing",
    "hmac": "mac_cbc_splicing",
    "hmac_sha384": "hash_length_extension",
    "sha512": "hash_length_extension",
    "sha-512": "hash_length_extension",
    "sha512_prefix_mac": "hash_length_extension",
    "sha512_length_extension": "hash_length_extension",
    "sha256": "hash_truncated_collision",
    "sha3-256": "hash_truncated_collision",
    "sha3_256": "hash_truncated_collision",
    "ml-kem-512": "pq_lwe_lattice",
    "ml-kem-768": "pq_lwe_lattice",
    "ml-kem-1024": "pq_lwe_lattice",
    "ml_kem_512": "pq_lwe_lattice",
    "ml_kem_768": "pq_lwe_lattice",
    "ml_kem_1024": "pq_lwe_lattice",
    "ml-dsa-44": "pq_lwe_lattice",
    "ml-dsa-65": "pq_lwe_lattice",
    "ml-dsa-87": "pq_lwe_lattice",
    "ml_dsa_44": "pq_lwe_lattice",
    "ml_dsa_65": "pq_lwe_lattice",
    "ml_dsa_87": "pq_lwe_lattice",
}

_BROAD_CATEGORIES = frozenset({
    "classical",
    "stream",
    "stream_prng",
    "prng",
    "block",
    "block_mode",
    "block_modes",
    "arx",
    "asymmetric",
    "public_key",
    "asymmetric_rsa",
    "asymmetric_dlp",
    "rsa",
    "mac",
    "hash",
    "hash_mac",
    "hash_mac_pq",
    "post_quantum",
    "pq",
})

_SELECTOR_META_KEYS = frozenset({
    "family",
    "cipher",
    "scheme",
    "algorithm",
    "target",
    "attack",
    "challenge_id",
    "mode",
    "verify_negative_control",
    "zoe_root",
    "negative_control",
})

_CHALLENGE_ID_TO_FAMILY: Dict[str, str] = {
    "C1": "classical_caesar_affine",
    "C2": "classical_vigenere",
    "C3": "asymmetric_ecdsa_secp256k1",
    "C4": "asymmetric_rsa_factorization",
    "C5": "stream_lfsr_bm",
    "C6": "block_spn_differential_linear",
    "C7": "block_cbc_padding_oracle",
    "C8": "pq_lwe_lattice",
    "C9": "classical_enigma_m3",
    "C10": "classical_kryptos_headline",
    "C11": "classical_kryptos_headline",
    "C12": "block_simon_speck_arx",
    "C13": "classical_columnar",
    "C14": "pq_lms_wots_stateful",
    "C15": "pq_lwe_lattice",
    "C16": "block_spn_differential_linear",
    "C17": "pq_rlwe_bio_crypto",
    "C18": "pq_rlwe_bio_crypto",
    "C19": "pq_rlwe_bio_crypto",
    "C20": "pq_lwe_lattice",
    "C21": "block_aead_gcm_forbidden",
    "C22": "pq_rlwe_bio_crypto",
    "C23": "asymmetric_ecdsa_secp256k1",
    "C24": "prng_dual_ec_drbg",
    "C25": "block_skipjack_clipper",
    "C26": "stream_otp_venona",
    "C27": "pq_rlwe_bio_crypto",
    "C28": "pq_rlwe_bio_crypto",
    "C29": "block_simon_speck_arx",
    "C30": "block_simon_speck_arx",
    "C31": "block_des_biham_shamir",
    "C32": "hash_truncated_collision",
    "C33": "block_skipjack_clipper",
    "M1-R1": "experimental_kloster_arx_spn_128",
}


# =============================================================================
# 1. BLIND & EXPLICIT FAMILY CLASSIFICATION
# =============================================================================

def _is_hex_ciphertext(raw: Any) -> bool:
    if not isinstance(raw, str) or len(raw) > MAX_HEX_CT_CHARS:
        return False
    s = raw.strip()
    if len(s) < 16 or len(s) % 2 != 0:
        return False
    if _HEX_CHARS_RE.fullmatch(s) is None:
        return False
    return len(s) >= 32 or any("0" <= c <= "9" or "a" <= c <= "f" for c in s)


def _sample_ct_for_classify(raw: Any) -> Any:
    if isinstance(raw, str) and len(raw) > MAX_HEX_CT_CHARS:
        return raw[:65_536]
    if isinstance(raw, (bytes, bytearray)) and len(raw) > MAX_ECB_CT_BYTES:
        return raw[:32_768]
    return raw


def _has_repeated_16b_blocks(raw: Any) -> bool:
    buf: bytes | None = None
    if isinstance(raw, (bytes, bytearray)):
        if len(raw) > MAX_ECB_CT_BYTES:
            return False
        buf = bytes(raw)
    elif _is_hex_ciphertext(raw):
        buf = bytes.fromhex(raw.strip())
    if buf is None or len(buf) < 32 or len(buf) % 16 != 0:
        return False
    blocks = [buf[i : i + 16] for i in range(0, len(buf), 16)]
    return len(blocks) != len(set(blocks))


def _is_flag_true(val: Any) -> bool:
    return isinstance(val, (bool, int, np.bool_, np.integer)) and bool(val)


def _is_mode_eq(val: Any, target: str) -> bool:
    return isinstance(val, str) and val.strip().lower() == target


def _validate_zoe_root_path(zr: Any) -> Tuple[Path | None, str | None]:
    if not isinstance(zr, (str, os.PathLike)):
        return None, f"Invalid zoe_root type ({type(zr).__name__}); expected str or os.PathLike."
    try:
        zr_fs = os.fspath(zr)
        if not isinstance(zr_fs, str) or "\x00" in zr_fs:
            return None, "Invalid zoe_root: embedded NUL byte or non-str PathLike."
        return Path(zr_fs).resolve(), None
    except (TypeError, ValueError, OSError) as exc:
        return None, f"Invalid zoe_root path ({exc})."


def _str_field_lower(d: Dict[str, Any], key: str, default: str = "") -> str:
    val = d.get(key)
    return val.strip().lower() if isinstance(val, str) else default


def _validate_selector_fields(ch: Dict[str, Any]) -> str | None:
    for sel_key in _SELECTOR_STR_KEYS:
        if sel_key in ch and ch[sel_key] is not None:
            val = ch[sel_key]
            if not isinstance(val, str) or len(val) > MAX_SELECTOR_LEN:
                return (
                    f"Invalid {sel_key} selector ({_bounds._fmt_safe_int(val)}); "
                    f"expected string with length <= {MAX_SELECTOR_LEN}."
                )
    return None


def _validate_control_fields(ch: Dict[str, Any]) -> str | None:
    sel_err = _validate_selector_fields(ch)
    if sel_err is not None:
        return sel_err
    for flag_key in ("negative_control", "verify_negative_control", "pad_reused"):
        if flag_key in ch and ch[flag_key] is not None:
            val = ch[flag_key]
            if not isinstance(val, (bool, int, np.bool_, np.integer)):
                return f"Invalid {flag_key} flag type ({type(val).__name__}); expected boolean or integer."
    if "mode" in ch and ch["mode"] is not None:
        if not isinstance(ch["mode"], str) or len(ch["mode"]) > MAX_SELECTOR_LEN:
            return f"Invalid mode ({_bounds._fmt_safe_int(ch['mode'])}); expected string with length <= {MAX_SELECTOR_LEN}."
    if "block_size" in ch and ch["block_size"] is not None:
        bs = ch["block_size"]
        if isinstance(bs, (bool, np.bool_)) or not isinstance(bs, (int, np.integer)) or int(bs) < 1:
            return f"Invalid block_size ({_bounds._fmt_safe_int(bs)}); expected positive integer."
    if "zoe_root" in ch and ch["zoe_root"] is not None:
        _, zr_err = _validate_zoe_root_path(ch["zoe_root"])
        if zr_err is not None:
            return zr_err
    return _validate_nonce_fields(ch)


def _resolve_broad_stream_prng(broad: str, ch: Dict[str, Any]) -> str | None:
    if broad == "prng":
        if "outputs" in ch and isinstance(ch["outputs"], (list, tuple)) and ch["outputs"]:
            return "prng_mt19937" if len(ch["outputs"]) >= 624 else "prng_lcg"
        return "prng_lcg" if _is_flag_true(ch.get("negative_control")) else None
    if "ciphertexts" in ch or "key_lengths" in ch or "pad_reused" in ch:
        return "stream_otp_venona"
    if "second_byte_samples" in ch:
        return "stream_rc4"
    if "bits" in ch:
        return "stream_lfsr_bm"
    if "rounds" in ch:
        return "stream_chacha_salsa"
    if all(k in ch for k in ("c1", "c2", "known_p1")):
        return "stream_chacha_salsa" if "nonce" in _str_field_lower(ch, "mode") else "stream_rc4"
    if _is_flag_true(ch.get("negative_control")) or "ciphertext" in ch:
        return "stream_otp_venona" if _is_hex_ciphertext(_sample_ct_for_classify(ch.get("ciphertext"))) else "stream_rc4"
    return None


def _resolve_broad_block(broad: str, ch: Dict[str, Any]) -> str | None:
    if "oracle" in ch or "duplicate_ct" in ch or _has_repeated_16b_blocks(_sample_ct_for_classify(ch.get("ciphertext"))):
        return "block_ecb_oracle"
    if "c1" in ch and "c2" in ch and "known_p1" in ch:
        return "block_ctr_nonce_reuse"
    if "p1" in ch and "p2" in ch:
        return "block_2des_mitm"
    if "rounds" in ch or "key" in ch:
        return "block_aes128_square"
    if "block_size" in ch or "ciphertext" in ch or _is_flag_true(ch.get("negative_control")):
        return "block_ecb_oracle"
    return "block_ecb_oracle" if broad == "block_mode" else None


def _resolve_broad_asymmetric(broad: str, ch: Dict[str, Any]) -> str | None:
    if broad in ("asymmetric_rsa", "rsa"):
        return "asymmetric_rsa_common_modulus" if ("e1" in ch and "e2" in ch) else "asymmetric_rsa_factorization"
    if broad == "asymmetric_dlp":
        has_sig = ("r1" in ch or "r" in ch) and "s1" in ch
        return "asymmetric_dsa_elgamal" if has_sig else "asymmetric_dh_dlp"
    st = _classify_structural_math(ch)
    return st if st is not None else ("asymmetric_rsa_factorization" if _is_flag_true(ch.get("negative_control")) else None)


def _resolve_broad_hash_pq(broad: str, ch: Dict[str, Any]) -> str | None:
    if broad == "mac":
        return "mac_cbc_splicing"
    if broad == "hash":
        return "hash_length_extension" if "extension" in _str_field_lower(ch, "mode") else "hash_truncated_collision"
    if broad in ("hash_mac", "hash_mac_pq"):
        if "public_weights" in ch or "weights" in ch:
            return "pq_merkle_hellman_knapsack"
        return "mac_cbc_splicing" if ("m1" in ch and "m2" in ch) else "hash_truncated_collision"
    return "pq_merkle_hellman_knapsack" if any(k in ch for k in ("public_weights", "weights", "subset_sum")) else "pq_lwe_lattice"


def _resolve_broad_m2_family(broad: str, ch: Dict[str, Any]) -> str | None:
    if broad in ("block", "block_mode", "block_modes"):
        return _resolve_broad_block(broad, ch)
    if broad == "classical":
        cls = _classify_classical_text(ch)
        if cls is not None:
            return cls
        if "block_size" in ch:
            return "classical_hill"
        if _is_flag_true(ch.get("negative_control")) or "negative_control" in ch or "mode" in ch or "verify_negative_control" in ch:
            return "classical_caesar_affine"
        return None
    if broad in ("stream", "stream_prng", "prng"):
        return _resolve_broad_stream_prng(broad, ch)
    if broad == "arx":
        return "stream_chacha_salsa" if any(k in ch for k in ("nonce", "c1", "c2", "known_p1")) else "block_simon_speck_arx"
    if broad in ("asymmetric_rsa", "rsa", "asymmetric_dlp", "asymmetric", "public_key"):
        return _resolve_broad_asymmetric(broad, ch)
    if broad in ("mac", "hash", "hash_mac", "hash_mac_pq", "post_quantum", "pq"):
        return _resolve_broad_hash_pq(broad, ch)
    return None


_M2_FEATURE_DEFAULT_FAMILY: Dict[str, str] = {
    "M2-F5": "classical_caesar_affine",
    "M2-F6": "stream_rc4",
    "M2-F7": "block_ecb_oracle",
    "M2-F8": "asymmetric_rsa_common_modulus",
    "M2-F9": "hash_truncated_collision",
    "M2-F10": "pq_lwe_lattice",
}


def _classify_explicit_hint(ch: Dict[str, Any]) -> str | None:
    raw_cid = ch.get("challenge_id")
    if isinstance(raw_cid, str) and len(raw_cid) <= MAX_SELECTOR_LEN:
        cid = raw_cid.strip().upper()
        if cid in _CHALLENGE_ID_TO_FAMILY:
            return _CHALLENGE_ID_TO_FAMILY[cid]
    fields = ("family", "cipher", "scheme", "algorithm", "target", "attack")
    for field in fields:
        raw = ch.get(field)
        if not isinstance(raw, str) or len(raw) > MAX_SELECTOR_LEN or not raw.strip():
            continue
        key = raw.strip().lower().replace(" ", "_")
        if key in _BROAD_CATEGORIES:
            continue
        if key in TAXONOMY_REGISTRY:
            return key
        if key in _EXPLICIT_ALIASES:
            return _EXPLICIT_ALIASES[key]
        if key.upper() in _CHALLENGE_ID_TO_FAMILY:
            return _CHALLENGE_ID_TO_FAMILY[key.upper()]
    for field in fields:
        raw = ch.get(field)
        if not isinstance(raw, str) or len(raw) > MAX_SELECTOR_LEN or not raw.strip():
            continue
        key = raw.strip().lower().replace(" ", "_")
        if key in _BROAD_CATEGORIES:
            resolved = _resolve_broad_m2_family(key, ch)
            if resolved is not None:
                return resolved
    return None


def _classify_pq_or_mac(ch: Dict[str, Any]) -> str | None:
    if "public_weights" in ch or ("weights" in ch and "subset_sum" in ch):
        return "pq_merkle_hellman_knapsack"
    if ("A" in ch and "b" in ch and "q" in ch) or "params" in ch:
        return "pq_lwe_lattice"
    if "n" in ch and "q" in ch and any(k in ch for k in ("k", "m", "sigma", "eta")):
        return "pq_lwe_lattice"
    if "m1" in ch and "m2" in ch and ("t1" in ch or "t2" in ch):
        return "mac_cbc_splicing"
    return None


def _classify_structural_math(ch: Dict[str, Any]) -> str | None:
    pq_mac = _classify_pq_or_mac(ch)
    if pq_mac is not None:
        return pq_mac
    has_r = ("r1" in ch and "r2" in ch) or ("r" in ch)
    if "q" in ch and has_r and "s1" in ch and "s2" in ch:
        return "asymmetric_ecdsa_secp256k1" if ("curve" in ch or "z1" in ch) else "asymmetric_dsa_elgamal"
    if "p" in ch and "g" in ch and any(k in ch for k in ("pub_a", "A", "h", "order")):
        return "asymmetric_dh_dlp"
    if "n" in ch and all(k in ch for k in ("e1", "e2", "c1", "c2")):
        return "asymmetric_rsa_common_modulus"
    if "n" in ch or "n_p1" in ch or "n_rho" in ch:
        return "asymmetric_rsa_factorization"
    return None


def _classify_symmetric_stream(ch: Dict[str, Any]) -> str | None:
    if "ciphertexts" in ch or "key_lengths" in ch or "pad_reused" in ch:
        return "stream_otp_venona"
    if "second_byte_samples" in ch:
        return "stream_rc4"
    if "outputs" in ch and isinstance(ch["outputs"], (list, tuple)) and ch["outputs"]:
        return "prng_mt19937" if len(ch["outputs"]) >= 624 else "prng_lcg"
    if "bits" in ch:
        return "stream_lfsr_bm" if isinstance(ch["bits"], (list, tuple)) else "hash_truncated_collision"
    if all(k in ch for k in ("p1", "c1", "p2", "c2")):
        return "block_2des_mitm"
    raw_ct = ch.get("ciphertext")
    ct_sample = _sample_ct_for_classify(raw_ct)
    if "oracle" in ch or "duplicate_ct" in ch or _has_repeated_16b_blocks(ct_sample):
        return "block_ecb_oracle"
    if _is_hex_ciphertext(ct_sample) or (
        isinstance(raw_ct, (bytes, bytearray)) and len(raw_ct) >= 16
    ):
        return "stream_otp_venona"
    if all(k in ch for k in ("c1", "c2", "known_p1")):
        return "block_ctr_nonce_reuse" if ("nonce" in ch or "key" in ch) else "stream_rc4"
    if "round_samples" in ch or "rounds_list" in ch:
        return "experimental_kloster_arx_spn_128"
    if "rounds" in ch and ("key" in ch or "oracle_fn" in ch):
        exp_keys = ("nonce", "plaintext", "oracle_fn", "base_pt", "kloster")
        return "experimental_kloster_arx_spn_128" if any(k in ch for k in exp_keys) else "block_aes128_square"
    return None


def _unbiased_ic(az: str) -> float:
    n = len(az)
    if n < 2:
        return 0.0
    counts = np.bincount([ord(c) - 65 for c in az], minlength=26).astype(np.float64)
    return float(np.sum(counts * (counts - 1.0)) / float(n * (n - 1)))


def _max_periodic_ic(az: str) -> float:
    n = len(az)
    min_col = 15 if n <= 220 else 10
    max_p = min(13, max(2, n // min_col))
    best = 0.0
    for period in range(2, max_p + 1):
        cols = [az[offset::period] for offset in range(period)]
        if all(len(c) >= min_col for c in cols):
            best = max(best, float(np.mean([_unbiased_ic(c) for c in cols])))
    return best


def _looks_like_rail_fence(az: str) -> bool:
    lm = _m2_cs._get_english_lm()
    best_q = -1e18
    for rails in range(2, min(13, max(3, len(az)))):
        cand = _m2_cs._rail_decrypt(az, rails)
        q_pc = _m2_cs._quad_per_char(cand, lm)
        if q_pc > best_q:
            best_q = q_pc
    return best_q >= -12.6


def _classify_classical_text(ch: Dict[str, Any]) -> str | None:
    bs = ch.get("block_size")
    if "known_plaintext" in ch or (isinstance(bs, (int, np.integer)) and not isinstance(bs, bool) and int(bs) in (2, 3)):
        return "classical_hill"
    if "min_rails" in ch or "max_rails" in ch:
        return "classical_rail_fence"
    if "min_cols" in ch or "max_cols" in ch:
        return "classical_columnar"
    raw_ct = ch.get("ciphertext")
    if not isinstance(raw_ct, str):
        return None
    if _is_hex_ciphertext(_sample_ct_for_classify(raw_ct)):
        return "stream_otp_venona"
    az = _m2_cs._clean_az(raw_ct[:200_000])
    if len(az) < 4:
        return None
    ic = _unbiased_ic(az)
    if ic >= 0.057:
        if _m2_cs._english_chi2(az) <= max(65.0, 0.70 * len(az)):
            return "classical_rail_fence" if _looks_like_rail_fence(az[:20_000]) else "classical_columnar"
        return "classical_caesar_affine"
    max_p_ic = _max_periodic_ic(az)
    pf_ok = "J" not in az and len(az) % 2 == 0 and len(az) >= 120 and _m2_cs._playfair_check_impossible(az) is None
    if pf_ok and ic >= 0.043 and (max_p_ic - ic) < 0.012:
        return "classical_playfair"
    p_thr = 0.0595 if len(az) <= 220 else 0.054
    u_thr = 0.047 if len(az) <= 220 else 0.045
    if max_p_ic >= p_thr or ic >= u_thr:
        return "classical_vigenere"
    return "stream_otp_venona"


def classify_family(challenge: dict[str, Any]) -> str:
    """Classify a challenge dictionary via explicit hints or blind structural observables."""
    if not isinstance(challenge, dict) or not challenge:
        raise ValueError("challenge must be a non-empty dictionary.")
    for fn in (
        _classify_explicit_hint,
        _classify_structural_math,
        _classify_symmetric_stream,
        _classify_classical_text,
    ):
        found = fn(challenge)
        if found is not None:
            return found
    raw_cid = challenge.get("challenge_id")
    if isinstance(raw_cid, str) and len(raw_cid) <= MAX_SELECTOR_LEN:
        cid = raw_cid.strip().upper()
        if cid in _M2_FEATURE_DEFAULT_FAMILY:
            return _M2_FEATURE_DEFAULT_FAMILY[cid]
    raise ValueError("Unable to classify challenge family from provided observables.")


# =============================================================================
# 2. STANDARDIZED RESULT, BOUNDARY & CONSTITUTION BUILDERS
# =============================================================================

_REFUSAL_STATUSES = (
    _bounds.STATUS_ABSTAIN,
    _bounds.STATUS_REFUSED_IMPOSSIBLE,
    _bounds.STATUS_REFUSED_HARD,
)


def _make_boundary(
    boundary_type: str,
    status: str,
    impossible_or_hard: bool,
    reason: str,
) -> Dict[str, Any]:
    return {
        "boundary_type": boundary_type,
        "status": status,
        "impossible_or_hard": bool(impossible_or_hard),
        "reason": str(reason),
    }


def _make_constitution(neg_verified: bool, is_experimental: bool = False) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "cloud_tokens_used": 0,
        "external_actions": 0,
        "sentience_claimed": False,
        "offline_and_100pct_legal": True,
        "negative_controls_verified": bool(neg_verified),
        "theorem13_stopping_integrated": True,
    }
    if is_experimental:
        out.update({
            "experimental_only": True,
            "production_ready": False,
            "independent_peer_review": False,
            "unbreakable_claim": False,
        })
    return out


def _wrap_m2_result(
    meta: Dict[str, Any],
    res: Dict[str, Any],
    neg_fn: Callable[[], Dict[str, Any]],
    ch: Dict[str, Any],
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    status = str(res["status"])
    is_refusal = status in _REFUSAL_STATUSES
    recovered = None if is_refusal else res.get("recovered")
    if is_refusal:
        neg_ok = recovered is None
        reason = str(res.get("impossibility_reason") or meta["sound_refusal_mode"])
        boundary = _make_boundary(meta["impossibility_boundary_type"], status, True, reason)
        verified = True
    else:
        run_neg = _is_flag_true(ch.get("verify_negative_control", True))
        neg_ok = bool(neg_fn()["negative_control_passed"]) if run_neg else True
        boundary = _make_boundary(meta["impossibility_boundary_type"], "WEAK_INSTANCE_EXPLOITED", False, "")
        verified = bool(res.get("verified", False) and neg_ok)
    metrics = res.get("metrics", {}) if isinstance(res.get("metrics"), dict) else {}
    th13 = {
        "action": _bounds.STATUS_ABSTAIN if is_refusal else _bounds.STATUS_DECIDE_SIGNAL,
        "z_kloster": float(metrics.get("z_kloster", 0.0)),
        "samples": int(metrics.get("samples", metrics.get("outputs_observed", 0))),
    }
    return status, recovered, boundary, neg_ok, th13, verified


def _run_neg_control_response(
    meta: Dict[str, Any],
    neg_fn: Callable[[], Dict[str, Any]],
    default_status: str,
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    n_res = neg_fn()
    st = str(n_res["status"])
    if st not in _REFUSAL_STATUSES:
        st = default_status
    boundary = _make_boundary(meta["impossibility_boundary_type"], st, True, str(n_res["impossibility_reason"]))
    th13 = {"action": _bounds.STATUS_ABSTAIN, "z_kloster": 0.0, "samples": 0}
    ok = bool(n_res["negative_control_passed"])
    return st, None, boundary, ok, th13, ok


# =============================================================================
# 3. FAMILY HANDLERS (M1, M2, RING 1-4 IN-MEMORY ADAPTERS)
# =============================================================================

def _is_pure_selector(ch: Dict[str, Any]) -> bool:
    return set(ch.keys()) <= _SELECTOR_META_KEYS


def _norm_nonce_leaf(node: Any) -> Tuple[bool, Any]:
    if isinstance(node, (bytes, bytearray)):
        if len(node) > MAX_NONCE_NODES:
            raise ValueError(f"Nonce byte length ({len(node)}) exceeds cap {MAX_NONCE_NODES}.")
        return True, bytes(node)
    if isinstance(node, memoryview):
        if node.nbytes > MAX_NONCE_NODES:
            raise ValueError(f"Nonce memoryview size ({node.nbytes}) exceeds cap {MAX_NONCE_NODES}.")
        return True, bytes(node)
    if isinstance(node, str) and len(node) > MAX_NONCE_NODES:
        raise ValueError(f"Nonce string length ({len(node)}) exceeds cap {MAX_NONCE_NODES}.")
    if isinstance(node, (list, tuple, dict, np.ndarray)):
        return False, None
    return True, node


def _nonce_scalar_sort_key(x: Any) -> Tuple[int, Any]:
    if isinstance(x, (bool, np.bool_)):
        return (1, int(bool(x)))
    if isinstance(x, (int, np.integer)):
        return (0, int(x))
    if isinstance(x, (float, np.floating)):
        return (2, repr(float(x)))
    if isinstance(x, bytes):
        return (3, x)
    if isinstance(x, str):
        return (4, x)
    if x is None:
        return (5, 0)
    return (7, _bounds._fmt_safe_int(x))


def _nonce_sort_key(k: Any) -> Tuple[int, Any]:
    if not isinstance(k, tuple):
        return _nonce_scalar_sort_key(k)
    stack: List[Tuple[Any, int, bool]] = [(k, 0, False)]
    out: List[Tuple[int, Any]] = []
    nodes = 0
    while stack:
        node, depth, done = stack.pop()
        if done:
            cnt = len(node)
            items = tuple(out[len(out) - cnt :]) if cnt else ()
            if cnt:
                del out[len(out) - cnt :]
            out.append((6, items))
            continue
        if depth > MAX_NONCE_DEPTH:
            raise ValueError(f"Nonce key nesting depth exceeds cap {MAX_NONCE_DEPTH}.")
        nodes += 1
        if nodes > MAX_NONCE_NODES:
            raise ValueError(f"Nonce key structure node count exceeds cap {MAX_NONCE_NODES}.")
        if not isinstance(node, tuple):
            out.append(_nonce_scalar_sort_key(node))
            continue
        if len(node) > MAX_NONCE_NODES or nodes + len(node) > MAX_NONCE_NODES:
            raise ValueError(f"Nonce key structure node count exceeds cap {MAX_NONCE_NODES}.")
        stack.append((node, depth, True))
        for elem in reversed(node):
            stack.append((elem, depth + 1, False))
    return out[0]


def _norm_nonce_val(val: Any) -> Any:
    stack: List[Tuple[Any, int, bool]] = [(val, 0, False)]
    results: List[Any] = []
    nodes = 0
    while stack:
        node, depth, done = stack.pop()
        if done:
            cnt = len(node)
            if isinstance(node, (list, tuple)):
                items = results[len(results) - cnt :] if cnt else []
                del results[len(results) - cnt :]
                results.append(tuple(items))
            else:
                raw_flat = results[len(results) - 2 * cnt :] if cnt else []
                del results[len(results) - 2 * cnt :]
                pairs = [(raw_flat[2 * i], raw_flat[2 * i + 1]) for i in range(cnt)]
                results.append(tuple(sorted(pairs, key=lambda kv: _nonce_sort_key(kv[0]))))
            continue
        if depth > MAX_NONCE_DEPTH:
            raise ValueError(f"Nonce nesting depth exceeds cap {MAX_NONCE_DEPTH}.")
        is_leaf, leaf_val = _norm_nonce_leaf(node)
        if is_leaf:
            nodes += 1
            if nodes > MAX_NONCE_NODES:
                raise ValueError(f"Nonce structure node count exceeds cap {MAX_NONCE_NODES}.")
            results.append(leaf_val)
            continue
        if isinstance(node, np.ndarray):
            if node.ndim > MAX_NONCE_DEPTH or int(node.size) > MAX_NONCE_NODES:
                raise ValueError(f"Nonce ndarray exceeds cap ({MAX_NONCE_DEPTH} dims, {MAX_NONCE_NODES} nodes).")
            if node.ndim == 0:
                nodes += 1
                if nodes > MAX_NONCE_NODES:
                    raise ValueError(f"Nonce structure node count exceeds cap {MAX_NONCE_NODES}.")
                results.append(node.item())
            else:
                stack.append((node.tolist(), depth, False))
            continue
        nodes += 1
        if len(node) > MAX_NONCE_NODES or nodes + len(node) > MAX_NONCE_NODES:
            raise ValueError(f"Nonce structure node count exceeds cap {MAX_NONCE_NODES}.")
        stack.append((node, depth, True))
        if isinstance(node, dict):
            for k, v in reversed(list(node.items())):
                stack.append((v, depth + 1, False))
                stack.append((k, depth + 1, False))
        else:
            for item in reversed(node):
                stack.append((item, depth + 1, False))
    return results[0]


def _validate_nonce_fields(ch: Dict[str, Any]) -> str | None:
    for nk in ("nonce1", "nonce2"):
        if nk in ch and ch[nk] is not None:
            try:
                _norm_nonce_val(ch[nk])
            except ValueError as exc:
                return str(exc)
    if "nonces" in ch and ch["nonces"] is not None:
        ns = ch["nonces"]
        if isinstance(ns, np.ndarray):
            if ns.ndim > MAX_NONCE_DEPTH or int(ns.size) > MAX_NONCE_NODES:
                return f"nonces ndarray exceeds cap ({MAX_NONCE_DEPTH} dims, {MAX_NONCE_NODES} elements)."
            if ns.ndim >= 1:
                try:
                    _norm_nonce_val(ns)
                except ValueError as exc:
                    return str(exc)
        elif isinstance(ns, (list, tuple)):
            if len(ns) > MAX_NONCE_NODES:
                return f"nonces length ({len(ns)}) exceeds cap {MAX_NONCE_NODES}."
            try:
                _norm_nonce_val(ns)
            except ValueError as exc:
                return str(exc)
        elif isinstance(ns, (str, bytes, bytearray, dict)) and len(ns) > MAX_NONCE_NODES:
            return f"nonces payload length ({len(ns)}) exceeds cap {MAX_NONCE_NODES}."
    return None


def _has_distinct_nonces(ch: Dict[str, Any]) -> bool:
    if "nonce1" in ch and "nonce2" in ch:
        try:
            if _norm_nonce_val(ch["nonce1"]) != _norm_nonce_val(ch["nonce2"]):
                return True
        except ValueError:
            return True
    nonces = ch.get("nonces")
    if isinstance(nonces, np.ndarray):
        if nonces.ndim < 1 or len(nonces) < 2:
            return False
        if nonces.ndim > MAX_NONCE_DEPTH or int(nonces.size) > MAX_NONCE_NODES:
            return True
        seq = list(nonces)
    elif isinstance(nonces, (list, tuple)) and len(nonces) >= 2:
        if len(nonces) > MAX_NONCE_NODES:
            return True
        seq = list(nonces)
    else:
        return False
    try:
        norm = [_norm_nonce_val(x) for x in seq]
    except ValueError:
        return True
    return any(x != norm[0] for x in norm[1:])


def _normalize_sig_params(ch: Dict[str, Any]) -> Dict[str, Any]:
    norm = dict(ch)
    if "r" in norm and "r1" not in norm and "r2" not in norm:
        norm["r1"] = norm["r"]
        norm["r2"] = norm["r"]
    if "z1" in norm and "h1" not in norm:
        norm["h1"] = norm["z1"]
    if "z2" in norm and "h2" not in norm:
        norm["h2"] = norm["z2"]
    return norm


def _dispatch_sig_nonce_reuse(
    family: str, ch: Dict[str, Any], meta: Dict[str, Any], allow_pure: bool
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    norm = _normalize_sig_params(ch)
    if "r1" in norm and "r2" in norm:
        if any(isinstance(norm[k], bool) or not isinstance(norm[k], int) for k in ("r1", "r2")):
            return _abstain_result(meta, "Signature nonces r1 and r2 must be non-boolean integers.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        if norm["r1"] != norm["r2"]:
            return _abstain_result(meta, "Distinct signature nonces (r1 != r2) prevent nonce k elimination.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    req = ("q", "r1", "s1", "h1", "r2", "s2", "h2")
    if all(k in norm for k in req):
        return _wrap_m2_result(meta, _m2_bpq.solve_dsa_elgamal_nonce_reuse(norm), _m2_bpq.verify_dsa_elgamal_negative_control, ch)
    if allow_pure and _is_pure_selector(ch) and "mode" not in ch:
        return _wrap_m2_result(meta, _m2_bpq.solve_dsa_elgamal_nonce_reuse(None), _m2_bpq.verify_dsa_elgamal_negative_control, ch)
    return _abstain_result(meta, f"Missing required fields {req} for {family}.")


def _abstain_result(
    meta: Dict[str, Any],
    reason: str,
    status: str = _bounds.STATUS_ABSTAIN,
    neg_ok: bool = True,
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    boundary = _make_boundary(meta["impossibility_boundary_type"], status, True, reason)
    th13 = {"action": _bounds.STATUS_ABSTAIN, "z_kloster": 0.0, "samples": 0}
    return status, None, boundary, bool(neg_ok), th13, True


def _solve_short_caesar(
    az_ct: str, ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    lm = _m2_cs._get_english_lm()
    scored: List[Tuple[float, int, str, float, float, float]] = []
    for b in range(26):
        cand = _m2_cs._affine_decrypt(az_ct, 1, b)
        c2 = _m2_cs._english_chi2(cand)
        q_pc = _m2_cs._quad_per_char(cand, lm)
        w_pc = score_word_lm(cand.lower(), lm) / float(len(cand))
        sc = -c2 + 12.0 * q_pc + 8.0 * w_pc
        scored.append((sc, b, cand, c2, q_pc, w_pc))
    scored.sort(reverse=True)
    best_sc, best_b, best_pt, best_c2, best_q, best_w = scored[0]
    margin = best_sc - scored[1][0]
    chi2_lim = max(28.0, 1.8 * len(az_ct))
    if best_w < -3.5 or best_q < -14.2 or best_c2 > chi2_lim or margin < 30.0:
        return _abstain_result(
            meta,
            f"Short Caesar sweep insufficient English signal (len={len(az_ct)}, chi2={best_c2:.2f}, w={best_w:.2f}, margin={margin:.2f}).",
        )
    neg_ok = bool(_m2_cs.verify_caesar_affine_negative_control()["negative_control_passed"]) if _is_flag_true(ch.get("verify_negative_control", True)) else True
    exp_key_ok = _m2_cs._match_expected_dict_ints(ch.get("expected_key"), {"a": 1, "b": best_b})
    exp_pt = ch.get("expected_plaintext")
    exp_pt_ok = _m2_cs._match_expected_az(exp_pt, best_pt, min(_m2_cs.MAX_CAESAR_LEN * 10, len(best_pt) * 10 + 1024))
    boundary = _make_boundary(meta["impossibility_boundary_type"], "WEAK_INSTANCE_EXPLOITED", False, "")
    th13 = {"action": _bounds.STATUS_DECIDE_SIGNAL, "z_kloster": round(margin, 3), "samples": len(az_ct)}
    rec = {"a": 1, "b": best_b, "plaintext": best_pt}
    return _m2_cs.STATUS_SOLVED, rec, boundary, neg_ok, th13, bool(neg_ok and exp_key_ok and exp_pt_ok)


def _dispatch_caesar(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    if "ciphertext" in ch:
        raw_ct = ch["ciphertext"]
        if not isinstance(raw_ct, str):
            return _abstain_result(meta, "Caesar/Affine solver requires string ciphertext.")
        if len(raw_ct) > _m2_cs.MAX_CAESAR_LEN * 10:
            return _abstain_result(
                meta,
                f"Caesar/Affine raw ciphertext length ({len(raw_ct)}) exceeds cap {_m2_cs.MAX_CAESAR_LEN * 10}.",
                status=_bounds.STATUS_REFUSED_IMPOSSIBLE,
            )
        hints = (_str_field_lower(ch, "mode"), _str_field_lower(ch, "cipher"), _str_field_lower(ch, "family"))
        is_caesar = "caesar" in hints
        norm = {**ch, "mode": "caesar"} if (is_caesar and "mode" not in ch) else ch
        az_ct = _m2_cs._clean_az(raw_ct)
        if is_caesar and 8 <= len(az_ct) < 24:
            return _solve_short_caesar(az_ct, norm, meta)
        return _wrap_m2_result(meta, _m2_cs.solve_caesar_affine(norm), _m2_cs.verify_caesar_affine_negative_control, ch)
    if _is_pure_selector(ch) and "mode" not in ch:
        return _wrap_m2_result(meta, _m2_cs.solve_caesar_affine(None), _m2_cs.verify_caesar_affine_negative_control, ch)
    return _abstain_result(meta, "Caesar/Affine solver requires ciphertext.")


def _dispatch_rc4(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    if _has_distinct_nonces(ch):
        return _abstain_result(meta, "Distinct nonces prevent RC4 keystream reuse XOR recovery.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    norm = dict(ch)
    if isinstance(norm.get("mode"), str):
        norm["mode"] = norm["mode"].strip().lower()
    if "second_byte_samples" in norm:
        raw_sb = norm["second_byte_samples"]
        if isinstance(raw_sb, np.ndarray):
            if raw_sb.ndim != 1 or raw_sb.size == 0:
                return _abstain_result(meta, "Empty or non-1D second_byte_samples ndarray provides insufficient evidence.")
        elif not raw_sb:
            return _abstain_result(meta, "Empty second_byte_samples provides insufficient evidence.")
        return _wrap_m2_result(meta, _m2_cs.solve_rc4_bias_and_reuse(norm), _m2_cs.verify_rc4_negative_control, ch)
    if all(k in norm for k in ("c1", "c2", "known_p1")):
        inst = (
            {**norm, "mode": "keystream_reuse"}
            if norm.get("mode", "") in ("", "keystream_reuse", "both")
            else norm
        )
        return _wrap_m2_result(meta, _m2_cs.solve_rc4_bias_and_reuse(inst), _m2_cs.verify_rc4_negative_control, ch)
    if _is_pure_selector(ch) and "mode" not in ch:
        return _wrap_m2_result(meta, _m2_cs.solve_rc4_bias_and_reuse(None), _m2_cs.verify_rc4_negative_control, ch)
    return _abstain_result(meta, "RC4 solver requires second_byte_samples or (c1, c2, known_p1).")


def _dispatch_chacha_salsa(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    if _has_distinct_nonces(ch):
        return _abstain_result(meta, "Distinct nonces prevent ChaCha20/Salsa20 keystream reuse.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    norm = dict(ch)
    if isinstance(norm.get("mode"), str):
        norm["mode"] = norm["mode"].strip().lower()
    raw_c = norm.get("cipher")
    if raw_c is not None and (not isinstance(raw_c, str) or len(raw_c) > MAX_SELECTOR_LEN):
        return _abstain_result(meta, f"Unsupported stream cipher: {_bounds._fmt_safe_int(raw_c)}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    c_raw = raw_c.strip().lower() if isinstance(raw_c, str) else ""
    if c_raw in ("chacha", "chacha20"):
        norm["cipher"] = "chacha20"
    elif c_raw in ("salsa", "salsa20"):
        norm["cipher"] = "salsa20"
    elif "cipher" in norm and c_raw:
        return _abstain_result(meta, f"Unsupported stream cipher: {_bounds._fmt_safe_int(c_raw)}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    mode = _str_field_lower(norm, "mode")
    if mode in ("nonce_reuse", "both"):
        if all(k in norm for k in ("c1", "c2", "known_p1")):
            return _wrap_m2_result(meta, _m2_cs.solve_reduced_chacha_salsa(norm), _m2_cs.verify_chacha_salsa_negative_control, ch)
        return _abstain_result(meta, "Nonce-reuse mode requires c1, c2, and known_p1.")
    if set(ch.keys()) <= (_SELECTOR_META_KEYS | {"rounds", "samples"}):
        has_params = ("rounds" in ch) or ("samples" in ch) or (norm.get("cipher") in ("chacha20", "salsa20"))
        if not has_params and "mode" in ch:
            return _abstain_result(meta, "Reduced-round differential mode requires rounds or nonce-reuse payload.")
        inst = norm if has_params else None
        return _wrap_m2_result(meta, _m2_cs.solve_reduced_chacha_salsa(inst), _m2_cs.verify_chacha_salsa_negative_control, ch)
    return _abstain_result(meta, "Insufficient ChaCha20/Salsa20 parameters.")


def _handle_m2_classical_stream(
    family: str, ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    dispatch: Dict[str, Tuple[Callable[[Any], Dict[str, Any]], Callable[[], Dict[str, Any]], Tuple[str, ...]]] = {
        "classical_caesar_affine": (_m2_cs.solve_caesar_affine, _m2_cs.verify_caesar_affine_negative_control, ("ciphertext",)),
        "classical_hill": (_m2_cs.solve_hill_cipher, _m2_cs.verify_hill_cipher_negative_control, ("ciphertext", "known_plaintext")),
        "classical_playfair": (_m2_cs.solve_playfair, _m2_cs.verify_playfair_negative_control, ("ciphertext",)),
        "classical_rail_fence": (_m2_cs.solve_rail_fence, _m2_cs.verify_rail_fence_negative_control, ("ciphertext",)),
        "classical_columnar": (_m2_cs.solve_columnar_transposition, _m2_cs.verify_columnar_transposition_negative_control, ("ciphertext",)),
        "stream_rc4": (_m2_cs.solve_rc4_bias_and_reuse, _m2_cs.verify_rc4_negative_control, ()),
        "stream_chacha_salsa": (_m2_cs.solve_reduced_chacha_salsa, _m2_cs.verify_chacha_salsa_negative_control, ("rounds",)),
        "prng_lcg": (_m2_cs.solve_lcg_parameters, _m2_cs.verify_lcg_negative_control, ("outputs",)),
        "prng_mt19937": (_m2_cs.solve_mt19937_state, _m2_cs.verify_mt19937_negative_control, ("outputs",)),
    }
    solve_fn, neg_fn, req = dispatch[family]
    mode_err = _reject_unrecognized_mode(ch, meta, _M2_ALLOWED_MODES.get(family, ("negative_control",)), family)
    if mode_err is not None:
        return mode_err
    if _is_flag_true(ch.get("negative_control")) or _is_mode_eq(ch.get("mode"), "negative_control"):
        return _run_neg_control_response(meta, neg_fn, _bounds.STATUS_ABSTAIN)
    if family == "classical_caesar_affine":
        return _dispatch_caesar(ch, meta)
    if family == "stream_rc4":
        return _dispatch_rc4(ch, meta)
    if family == "stream_chacha_salsa":
        return _dispatch_chacha_salsa(ch, meta)
    if all(k in ch for k in req):
        return _wrap_m2_result(meta, solve_fn(ch), neg_fn, ch)
    if _is_pure_selector(ch) and "mode" not in ch:
        return _wrap_m2_result(meta, solve_fn(None), neg_fn, ch)
    return _abstain_result(meta, f"Missing required fields {req} for {family}.")


def _check_ecb_ct_cap(val: Any) -> str | None:
    if isinstance(val, str) and len(val) > MAX_HEX_CT_CHARS:
        return f"ECB ciphertext hex length ({len(val)}) exceeds cap {MAX_HEX_CT_CHARS}."
    if isinstance(val, (bytes, bytearray)) and len(val) > MAX_ECB_CT_BYTES:
        return f"ECB ciphertext byte length ({len(val)}) exceeds cap {MAX_ECB_CT_BYTES}."
    return None


def _dispatch_ecb(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    if "oracle" in ch:
        if not callable(ch["oracle"]):
            return _abstain_result(meta, "ECB oracle must be callable.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        raw_dup = ch.get("duplicate_ct")
        raw_ct = ch.get("ciphertext")
        if raw_dup is not None:
            cap_err = _check_ecb_ct_cap(raw_dup)
            if cap_err is not None:
                return _abstain_result(meta, cap_err, status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
            dup = raw_dup
        elif raw_ct is not None:
            cap_err = _check_ecb_ct_cap(raw_ct)
            if cap_err is not None:
                return _abstain_result(meta, cap_err, status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
            dup = bytes.fromhex(raw_ct.strip()) if (isinstance(raw_ct, str) and _is_hex_ciphertext(raw_ct)) else raw_ct
        else:
            try:
                dup = ch["oracle"](b"REPEATED_16_BYTE" * 3)
            except (RuntimeError, ValueError, TypeError, IndexError) as exc:
                return _abstain_result(meta, f"ECB oracle raised {type(exc).__name__}: {exc}", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        cap_err = _check_ecb_ct_cap(dup)
        if cap_err is not None:
            return _abstain_result(meta, cap_err, status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        return _wrap_m2_result(meta, _m2_bpq.solve_ecb_oracle({**ch, "duplicate_ct": dup}), _m2_bpq.verify_ecb_negative_control, ch)
    if "ciphertext" in ch or "duplicate_ct" in ch:
        raw_ct = ch["ciphertext"] if ("ciphertext" in ch and ch["ciphertext"] is not None) else ch.get("duplicate_ct")
        cap_err = _check_ecb_ct_cap(raw_ct)
        if cap_err is not None:
            return _abstain_result(meta, cap_err, status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        if _has_repeated_16b_blocks(raw_ct):
            neg_ok = bool(_m2_bpq.verify_ecb_negative_control()["negative_control_passed"]) if _is_flag_true(ch.get("verify_negative_control", True)) else True
            boundary = _make_boundary(meta["impossibility_boundary_type"], "WEAK_INSTANCE_EXPLOITED", False, "")
            th13 = {"action": _bounds.STATUS_DECIDE_SIGNAL, "z_kloster": 0.0, "samples": 0}
            return _m2_cs.STATUS_DISTINGUISHED, {"duplicate_blocks_detected": True}, boundary, neg_ok, th13, neg_ok
        return _abstain_result(meta, "No repeated 16-byte ECB blocks detected and no oracle provided.")
    if _is_pure_selector(ch) and "mode" not in ch:
        return _wrap_m2_result(meta, _m2_bpq.solve_ecb_oracle(None), _m2_bpq.verify_ecb_negative_control, ch)
    return _abstain_result(meta, "ECB solver requires oracle or ciphertext.")


def _bit_floyd_from_seed(x0: bytes, mask: int, n_bytes: int, prefix: bytes) -> Tuple[bytes, bytes, int, int] | None:
    n_slice = min(32, max(4, n_bytes))

    def _digest_step(msg: bytes) -> Tuple[int, bytes]:
        val = int.from_bytes(hashlib.sha256(prefix + msg).digest()[:n_slice], "big") & mask
        return val, val.to_bytes(n_bytes, "big")

    _, tort = _digest_step(x0)
    _, h1 = _digest_step(x0)
    _, hare = _digest_step(h1)
    evals = 3
    while tort != hare:
        _, tort = _digest_step(tort)
        _, h1 = _digest_step(hare)
        _, hare = _digest_step(h1)
        evals += 3
    if hare == x0:
        return None
    tort, prev_t, prev_h = x0, x0, hare
    while tort != hare:
        prev_t, prev_h = tort, hare
        _, tort = _digest_step(tort)
        _, hare = _digest_step(hare)
        evals += 2
    d1, _ = _digest_step(prev_t)
    d2, _ = _digest_step(prev_h)
    evals += 2
    if prev_t == prev_h or d1 != d2:
        return None
    return prev_t, prev_h, d1, evals


def _solve_bit_truncated_hash_floyd(ch: Dict[str, Any]) -> Dict[str, Any]:
    raw_bits = ch.get("bits")
    if isinstance(raw_bits, (bool, np.bool_)) or not isinstance(raw_bits, (int, np.integer)) or int(raw_bits) < 8 or int(raw_bits) > MAX_FLOYD_BITS:
        return {"status": _bounds.STATUS_REFUSED_IMPOSSIBLE, "recovered": None, "verified": False, "impossibility_reason": f"Invalid or infeasible digest bit-width {_bounds._fmt_safe_int(raw_bits)} (must be 8..{MAX_FLOYD_BITS}).", "metrics": {"bits": _bounds._safe_metric_int(raw_bits)}}
    bits = int(raw_bits)
    mask = (1 << bits) - 1
    n_bytes = (bits + 7) // 8
    raw_prefix = ch.get("prefix", b"zoe-floyd:")
    if isinstance(raw_prefix, str):
        try:
            prefix = raw_prefix.encode("utf-8")
        except UnicodeEncodeError:
            return {"status": _bounds.STATUS_REFUSED_IMPOSSIBLE, "recovered": None, "verified": False, "impossibility_reason": "Hash collision prefix contains lone UTF-16 surrogates not encodable as UTF-8.", "metrics": {"bits": bits}}
    elif isinstance(raw_prefix, (bytes, bytearray)):
        prefix = bytes(raw_prefix)
    else:
        return {"status": _bounds.STATUS_REFUSED_IMPOSSIBLE, "recovered": None, "verified": False, "impossibility_reason": f"Hash collision prefix must be str or bytes-like (got {type(raw_prefix).__name__}).", "metrics": {"bits": bits}}
    if len(prefix) > MAX_FLOYD_PREFIX_BYTES:
        return {"status": _bounds.STATUS_REFUSED_IMPOSSIBLE, "recovered": None, "verified": False, "impossibility_reason": f"Hash collision prefix length ({len(prefix)} bytes) exceeds cap {MAX_FLOYD_PREFIX_BYTES}.", "metrics": {"bits": bits, "prefix_bytes": len(prefix)}}
    found: Tuple[bytes, bytes, int, int] | None = None
    total_evals = 0
    for seed_idx in range(64):
        x0 = seed_idx.to_bytes(n_bytes, "big")
        cand = _bit_floyd_from_seed(x0, mask, n_bytes, prefix)
        if cand is not None:
            found = cand
            total_evals += cand[3]
            break
        total_evals += 1
    if found is None:
        return {
            "status": _bounds.STATUS_ABSTAIN,
            "recovered": None,
            "verified": False,
            "impossibility_reason": f"Floyd seeds did not locate a {bits}-bit collision tail.",
            "metrics": {"bits": bits, "samples": total_evals},
        }
    m1, m2, digest_int, evals = found
    return {
        "status": _m2_cs.STATUS_SOLVED,
        "recovered": {
            "bits": bits,
            "m1_hex": m1.hex(),
            "m2_hex": m2.hex(),
            "digest_bits": f"{digest_int:0{bits}b}",
            "evals": evals,
        },
        "verified": True,
        "impossibility_reason": "",
        "metrics": {"bits": bits, "evals": evals, "samples": evals},
    }


_M2_ALLOWED_MODES: Dict[str, Tuple[str, ...]] = {
    "classical_caesar_affine": ("negative_control", "auto", "caesar", "affine"),
    "stream_rc4": ("negative_control", "keystream_reuse", "second_byte_bias", "both"),
    "stream_chacha_salsa": ("negative_control", "reduced_round_differential", "nonce_reuse", "both"),
    "mac_cbc_splicing": ("negative_control", "hmac"),
}


def _reject_unrecognized_mode(
    ch: Dict[str, Any], meta: Dict[str, Any], allowed: Tuple[str, ...], label: str
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool] | None:
    raw_mode = ch.get("mode")
    if raw_mode is None:
        return None
    if not isinstance(raw_mode, str) or len(raw_mode) > MAX_SELECTOR_LEN:
        return _abstain_result(meta, f"Unsupported mode={_bounds._fmt_safe_int(raw_mode)} for {label}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    norm_mode = raw_mode.strip().lower()
    if norm_mode in allowed:
        return None
    return _abstain_result(meta, f"Unsupported mode={_bounds._fmt_safe_int(raw_mode)} for {label}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)


def _handle_m2_aes_square(
    ch: Dict[str, Any],
    meta: Dict[str, Any],
    solve_fn: Callable[[Any], Dict[str, Any]],
    neg_fn: Callable[[], Dict[str, Any]],
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool] | None:
    if "rounds" in ch and "key" not in ch and set(ch.keys()) <= (_SELECTOR_META_KEYS | {"rounds"}):
        if isinstance(ch["rounds"], bool) or not isinstance(ch["rounds"], (int, np.integer)):
            return _abstain_result(meta, "AES-128 rounds must be a positive integer.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        inst_aes = {"key": hashlib.sha256(b"zoe-aes128-square").digest()[:16], "rounds": int(ch["rounds"])}
        return _wrap_m2_result(meta, solve_fn(inst_aes), neg_fn, ch)
    return None


def _handle_m2_hash_family(
    ch: Dict[str, Any],
    meta: Dict[str, Any],
    neg_fn: Callable[[], Dict[str, Any]],
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool] | None:
    if "bits" not in ch:
        h_tag = " ".join(_str_field_lower(ch, k) for k in ("cipher", "scheme", "algorithm"))
        if any(tok in h_tag for tok in ("sha256", "sha-256", "sha3", "sha384", "sha512")):
            return _run_neg_control_response(meta, neg_fn, _bounds.STATUS_REFUSED_IMPOSSIBLE)
        return None
    raw_b, raw_mb = ch["bits"], ch.get("max_bits", 32)
    if (
        isinstance(raw_b, (bool, np.bool_))
        or not isinstance(raw_b, (int, np.integer))
        or isinstance(raw_mb, (bool, np.bool_))
        or not isinstance(raw_mb, (int, np.integer))
    ):
        return _abstain_result(meta, "Digest bits and max_bits must be integers.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    bits_val, max_bits_val = int(raw_b), int(raw_mb)
    if bits_val > MAX_FLOYD_BITS or bits_val < 8 or bits_val > max_bits_val:
        return _abstain_result(
            meta,
            f"Invalid or infeasible digest bit-width {_bounds._fmt_safe_int(bits_val)} (must be 8..{_bounds._fmt_safe_int(min(MAX_FLOYD_BITS, max_bits_val))} bits).",
            status=_bounds.STATUS_REFUSED_IMPOSSIBLE,
        )
    if bits_val % 8 != 0:
        return _wrap_m2_result(meta, _solve_bit_truncated_hash_floyd(ch), neg_fn, ch)
    return None


def _handle_m2_block_pk_hash(
    family: str, ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    dispatch: Dict[str, Tuple[Callable[[Any], Dict[str, Any]], Callable[[], Dict[str, Any]], Tuple[str, ...]]] = {
        "block_ecb_oracle": (_m2_bpq.solve_ecb_oracle, _m2_bpq.verify_ecb_negative_control, ("oracle", "duplicate_ct")),
        "block_ctr_nonce_reuse": (_m2_bpq.solve_ctr_nonce_reuse, _m2_bpq.verify_ctr_negative_control, ("c1", "c2", "known_p1")),
        "block_2des_mitm": (_m2_bpq.solve_2des_mitm, _m2_bpq.verify_2des_mitm_negative_control, ("p1", "c1", "p2", "c2", "prefix1", "prefix2")),
        "block_aes128_square": (_m2_bpq.solve_aes128_reduced_square, _m2_bpq.verify_aes128_full_round_negative_control, ("key",)),
        "asymmetric_rsa_common_modulus": (_m2_bpq.solve_rsa_common_modulus, _m2_bpq.verify_rsa_common_modulus_negative_control, ("n", "e1", "e2", "c1", "c2")),
        "asymmetric_rsa_factorization": (_m2_bpq.solve_rsa_fermat, _m2_bpq.verify_rsa_factorization_negative_control, ("n",)),
        "asymmetric_dh_dlp": (_m2_bpq.solve_dh_pohlig_hellman, _m2_bpq.verify_dh_dlp_negative_control, ("p", "g", "pub_a", "pub_b")),
        "asymmetric_dsa_elgamal": (_m2_bpq.solve_dsa_elgamal_nonce_reuse, _m2_bpq.verify_dsa_elgamal_negative_control, ("q", "r1", "s1", "h1", "r2", "s2", "h2")),
        "hash_truncated_collision": (_m2_bpq.solve_truncated_hash_floyd_collision, _m2_bpq.verify_hash_collision_negative_control, ("bits",)),
        "mac_cbc_splicing": (_m2_bpq.solve_cbc_mac_forgery, _m2_bpq.verify_cbc_mac_negative_control, ("key", "m1", "m2", "t1", "t2")),
        "pq_merkle_hellman_knapsack": (_m2_bpq.solve_merkle_hellman_lll, _m2_bpq.verify_knapsack_and_pq_negative_control, ("public_weights", "subset_sum")),
    }
    solve_fn, neg_fn, req = dispatch[family]
    mode_err = _reject_unrecognized_mode(ch, meta, _M2_ALLOWED_MODES.get(family, ("negative_control",)), family)
    if mode_err is not None:
        return mode_err
    if _is_flag_true(ch.get("negative_control")) or _is_mode_eq(ch.get("mode"), "negative_control"):
        return _run_neg_control_response(meta, neg_fn, _bounds.STATUS_REFUSED_IMPOSSIBLE)
    if family == "mac_cbc_splicing":
        mode_norm = _str_field_lower(ch, "mode")
        mac_fields = " ".join(_str_field_lower(ch, k) for k in ("family", "cipher", "scheme", "algorithm"))
        if mode_norm == "hmac" or "hmac" in mac_fields:
            return _run_neg_control_response(meta, neg_fn, _bounds.STATUS_REFUSED_IMPOSSIBLE)
    if family == "block_ecb_oracle":
        return _dispatch_ecb(ch, meta)
    if family == "block_ctr_nonce_reuse" and _has_distinct_nonces(ch):
        return _abstain_result(meta, "Distinct nonces prevent CTR keystream reuse XOR recovery.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    if family == "block_aes128_square":
        aes_res = _handle_m2_aes_square(ch, meta, solve_fn, neg_fn)
        if aes_res is not None:
            return aes_res
    elif family == "asymmetric_dh_dlp" and all(k in ch for k in ("p", "g", "h", "order")):
        return _wrap_m2_result(meta, _m2_bpq.solve_dlp_bsgs(ch), neg_fn, ch)
    elif family == "asymmetric_rsa_factorization" and "n_p1" in ch and "n_rho" in ch:
        return _wrap_m2_result(meta, _m2_bpq.solve_rsa_pollard_p1_and_rho(ch), neg_fn, ch)
    elif family == "asymmetric_dsa_elgamal":
        return _dispatch_sig_nonce_reuse(family, ch, meta, allow_pure=True)
    elif family == "hash_truncated_collision":
        hash_res = _handle_m2_hash_family(ch, meta, neg_fn)
        if hash_res is not None:
            return hash_res

    if all(k in ch for k in req):
        return _wrap_m2_result(meta, solve_fn(ch), neg_fn, ch)
    if _is_pure_selector(ch) and "mode" not in ch:
        return _wrap_m2_result(meta, solve_fn(None), neg_fn, ch)
    return _abstain_result(meta, f"Missing required fields {req} for {family}.")


def _is_int_symbol_seq(seq: Any) -> bool:
    if isinstance(seq, np.ndarray):
        return bool(seq.ndim == 1 and np.issubdtype(seq.dtype, np.integer) and seq.dtype != np.bool_)
    if isinstance(seq, (list, tuple)):
        return all(not isinstance(x, bool) and isinstance(x, (int, np.integer)) for x in seq)
    return False


def _check_otp_item_cap(item: Any) -> str | None:
    if isinstance(item, str) and len(item) > MAX_HEX_CT_CHARS:
        return f"Shannon OTP ciphertext string length ({len(item)}) exceeds cap {MAX_HEX_CT_CHARS}."
    if isinstance(item, (bytes, bytearray, list, tuple)) and len(item) > MAX_SAMPLES:
        return f"Shannon OTP ciphertext item length ({len(item)}) exceeds cap {MAX_SAMPLES}."
    if isinstance(item, np.ndarray) and int(item.size) > MAX_SAMPLES:
        return f"Shannon OTP ciphertext ndarray size ({int(item.size)}) exceeds cap {MAX_SAMPLES}."
    return None


def _parse_shannon_otp_cts(ch: Dict[str, Any]) -> Tuple[List[Any] | None, bool, str]:
    rng = np.random.default_rng(20261111)
    if _is_flag_true(ch.get("pad_reused")) and "ciphertexts" not in ch:
        p1 = (b"VENONA_KNOWN_HEADER_PAYLOAD_001 " * 16)[:256]
        p2 = (b"VENONA_SECRET_MESSAGE_PAYLOAD_2 " * 16)[:256]
        pad = rng.integers(0, 256, size=256, dtype=np.uint8).tobytes()
        return [bytes(a ^ b for a, b in zip(p1, pad)), bytes(a ^ b for a, b in zip(p2, pad))], False, ""
    if "ciphertexts" in ch:
        raw_cts = ch["ciphertexts"]
        if (
            not isinstance(raw_cts, (list, tuple, np.ndarray))
            or (isinstance(raw_cts, np.ndarray) and raw_cts.ndim == 0)
            or len(raw_cts) == 0
        ):
            return None, False, "ciphertexts must be a non-empty sequence for Shannon OTP analysis."
        if len(raw_cts) > MAX_SAMPLES:
            return None, False, f"ciphertexts sequence length ({len(raw_cts)}) exceeds cap {MAX_SAMPLES}."
        cts: List[Any] = []
        decoded_hex = False
        total_len = 0
        for item in raw_cts:
            cap_err = _check_otp_item_cap(item)
            if cap_err is not None:
                return None, False, cap_err
            if _is_hex_ciphertext(item):
                cts.append(bytes.fromhex(item.strip()))
                decoded_hex = True
            elif isinstance(item, (bytes, bytearray, str)) or _is_int_symbol_seq(item):
                cts.append(item)
            else:
                return None, False, "Invalid ciphertext item in Shannon OTP ciphertexts sequence."
            total_len += int(cts[-1].size) if isinstance(cts[-1], np.ndarray) else len(cts[-1])
            if total_len > MAX_SAMPLES * 2:
                return None, False, f"Shannon OTP total ciphertext length ({total_len}) exceeds cap {MAX_SAMPLES * 2}."
        return cts, decoded_hex, ""
    if "ciphertext" in ch:
        raw_ct = ch["ciphertext"]
        cap_err = _check_otp_item_cap(raw_ct)
        if cap_err is not None:
            return None, False, cap_err
        if _is_hex_ciphertext(raw_ct):
            return [bytes.fromhex(raw_ct.strip())], True, ""
        if isinstance(raw_ct, (str, bytes, bytearray)) or _is_int_symbol_seq(raw_ct):
            return [raw_ct], False, ""
        return None, False, "Unsupported ciphertext type for Shannon OTP analysis."
    return [rng.integers(0, 256, size=512, dtype=np.uint8).tobytes()], False, ""


def _handle_shannon_otp(
    _family: str, ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    mode_err = _reject_unrecognized_mode(ch, meta, ("negative_control",), "stream_otp_venona")
    if mode_err is not None:
        return mode_err
    if _is_flag_true(ch.get("negative_control")) or _is_mode_eq(ch.get("mode"), "negative_control"):
        return _handle_ring_negative_control("stream_otp_venona", meta)
    cts, decoded_hex, parse_err = _parse_shannon_otp_cts(ch)
    if cts is None:
        return _abstain_result(meta, parse_err, status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    default_alpha = 26 if (not decoded_hex and isinstance(cts[0], str)) else 256
    raw_alpha = ch.get("alphabet_size", default_alpha)
    if isinstance(raw_alpha, bool) or not isinstance(raw_alpha, (int, np.integer)) or int(raw_alpha) < 2 or int(raw_alpha) > 65536:
        return _abstain_result(meta, f"Invalid alphabet_size={_bounds._fmt_safe_int(raw_alpha)}; must be integer in [2, 65536].", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    alpha = int(raw_alpha)
    raw_kl = ch.get("key_lengths")
    if raw_kl is not None:
        if not isinstance(raw_kl, (list, tuple, np.ndarray)) or (
            isinstance(raw_kl, np.ndarray) and raw_kl.ndim != 1
        ):
            return _abstain_result(meta, "Invalid key_lengths: expected a 1D sequence of non-negative integers.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        if len(raw_kl) > MAX_SAMPLES:
            return _abstain_result(meta, f"key_lengths length ({len(raw_kl)}) exceeds cap {MAX_SAMPLES}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    verdict = _bounds.evaluate_shannon_otp_secrecy(
        cts, alphabet_size=alpha, key_lengths=raw_kl, pad_reused=_is_flag_true(ch.get("pad_reused", False))
    )
    impossible = bool(verdict["impossible_or_hard"])
    status = str(verdict["status"])
    boundary = _make_boundary("shannon_otp", status, impossible, verdict.get("impossibility_reason", verdict["reason"]))
    th13 = {"action": verdict.get("theorem13_action", _bounds.STATUS_ABSTAIN), "z_kloster": verdict["kloster_z"], "samples": verdict["details"].get("samples", 0)}
    recovered = None if impossible else {"leak_detected": verdict["label"], "kloster_z": verdict["kloster_z"]}
    return status, recovered, boundary, True, th13, True


def _validate_lwe_ab(a_mat: Any, b_vec: Any) -> Tuple[int, int] | None:
    if isinstance(a_mat, np.ndarray):
        if a_mat.ndim != 2 or a_mat.shape[0] < 1 or a_mat.shape[1] < 1 or a_mat.dtype == np.bool_ or not np.issubdtype(a_mat.dtype, np.integer):
            return None
        m_dim, n_dim = int(a_mat.shape[0]), int(a_mat.shape[1])
        if m_dim > MAX_LWE_DIM or n_dim > MAX_LWE_DIM or m_dim * n_dim > MAX_SAMPLES:
            return None
    elif isinstance(a_mat, (list, tuple)) and a_mat:
        m_dim = len(a_mat)
        if m_dim > MAX_LWE_DIM or not isinstance(a_mat[0], (list, tuple)) or not a_mat[0]:
            return None
        n_dim = len(a_mat[0])
        if n_dim > MAX_LWE_DIM or m_dim * n_dim > MAX_SAMPLES:
            return None
        if any(not isinstance(row, (list, tuple)) or len(row) != n_dim for row in a_mat):
            return None
        if any(isinstance(x, bool) or not isinstance(x, (int, np.integer)) for row in a_mat for x in row):
            return None
    else:
        return None
    if isinstance(b_vec, np.ndarray):
        if b_vec.ndim != 1 or b_vec.shape[0] != m_dim or b_vec.dtype == np.bool_ or not np.issubdtype(b_vec.dtype, np.integer):
            return None
    elif not isinstance(b_vec, (list, tuple)) or len(b_vec) != m_dim or any(
        isinstance(x, bool) or not isinstance(x, (int, np.integer)) for x in b_vec
    ):
        return None
    return n_dim, m_dim


def _extract_lwe_params(ch: Dict[str, Any], scheme: str) -> Dict[str, Any]:
    if "params" in ch:
        raw_p = ch["params"]
        if not isinstance(raw_p, dict):
            return {"n": 0, "q": 0}
        return {
            k: raw_p[k]
            for k in ("n", "k", "m", "q", "sigma", "eta", "weights", "bit_length", "max_weight", "superincreasing")
            if k in raw_p
        }
    if all(k in ch for k in ("n", "q")):
        return {k: ch[k] for k in ("n", "k", "m", "q", "sigma", "eta") if k in ch}
    if all(k in ch for k in ("A", "b", "q")) and not _is_flag_true(ch.get("negative_control")):
        dims = _validate_lwe_ab(ch["A"], ch["b"])
        if dims is None:
            return {"n": 0, "k": 1, "m": 0, "q": 0}
        n_dim, m_dim = dims
        return {"n": n_dim, "k": 1, "m": m_dim, "q": ch["q"], "sigma": ch.get("sigma", 1.0)}
    if scheme == "ml-dsa":
        return {"n": 256, "k": 6, "m": 1280, "q": 8380417, "eta": 4}
    return {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2}


def _handle_pq_lwe(
    family: str, ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    mode_err = _reject_unrecognized_mode(ch, meta, ("negative_control",), family)
    if mode_err is not None:
        return mode_err
    if _is_flag_true(ch.get("negative_control")) or _is_mode_eq(ch.get("mode"), "negative_control"):
        return _handle_ring_negative_control(family, meta)
    if isinstance(ch.get("challenge_id"), str) and ch.get("challenge_id") in ("C8", "C15", "C20") and "params" not in ch:
        return _handle_ring_in_memory(family, ch, meta)
    raw_sch_val = ch.get("scheme", ch.get("cipher", ch.get("algorithm", "ml-kem")))
    raw_scheme = raw_sch_val.strip().lower() if isinstance(raw_sch_val, str) else "none"
    if "kem" in raw_scheme or "kyber" in raw_scheme:
        scheme = "ml-kem"
    elif "dsa" in raw_scheme or "dilithium" in raw_scheme:
        scheme = "ml-dsa"
    elif "ntru" in raw_scheme:
        scheme = "ntru"
    else:
        scheme = "lwe"
    params = _extract_lwe_params(ch, scheme)
    res = _bounds.evaluate_post_quantum_hardness(scheme, params)
    impossible = bool(res["impossible_or_hard"])
    status = str(res["status"])
    recovered = None if impossible else {"scheme": scheme, "details": res["details"]}
    boundary = _make_boundary("post_quantum_hardness", status, impossible, res.get("impossibility_reason", res["reason"]))
    th13 = {"action": _bounds.STATUS_ABSTAIN if impossible else _bounds.STATUS_DECIDE_SIGNAL, "z_kloster": 0.0, "samples": 0}
    return status, recovered, boundary, True, th13, True


def _kloster_diff_samples(key: bytes, rounds: int, n_samples: int = 2048, seed: int = 2026) -> List[int]:
    rks = _m1.key_schedule(key, rounds)
    rng = np.random.default_rng(seed + rounds)
    out: List[int] = []
    for _ in range(n_samples):
        pt = bytearray(rng.bytes(_m1.BLOCK_SIZE))
        c1 = _m1._encrypt_block_rks(bytes(pt), rks)
        pt[2] ^= 1
        c2 = _m1._encrypt_block_rks(bytes(pt), rks)
        out.append(_m1._unmix_col_lo_hi_byte(c1, c2, col=1))
    return out


def _m1_oracle_th13_probe(oracle_fn: Callable[[bytes], bytes], seed: int = 2026) -> Dict[str, Any]:
    rng = np.random.default_rng(seed)
    diffs: List[int] = []
    for _ in range(64):
        pt = bytearray(rng.bytes(_m1.BLOCK_SIZE))
        c1 = oracle_fn(bytes(pt))
        pt[2] ^= 1
        c2 = oracle_fn(bytes(pt))
        diffs.append(_m1._unmix_col_lo_hi_byte(c1, c2, col=1))
    cliff = _bounds.evaluate_round_diffusion_cliff(diffs, alphabet_size=256, label="kloster_r1_oracle", batch_size=64)
    return {"action": cliff["action"], "z_kloster": cliff["z_kloster"], "samples": cliff["samples_to_stop"]}


def _is_valid_round_samples(rs: Any) -> bool:
    if isinstance(rs, (bytes, bytearray)):
        return len(rs) <= MAX_SAMPLES
    if isinstance(rs, np.ndarray):
        return int(rs.size) <= MAX_SAMPLES
    if not isinstance(rs, (list, tuple)) or len(rs) > MAX_SAMPLES:
        return False
    if not rs:
        return True
    if all(isinstance(x, (bytes, bytearray)) for x in rs):
        return sum(len(x) for x in rs) <= MAX_SAMPLES * 2
    return all(not isinstance(x, bool) and isinstance(x, (int, np.integer)) for x in rs)


def _eval_m1_round_samples(
    raw_samples: Any, rounds: int, meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    if isinstance(raw_samples, (bytes, bytearray, list, tuple)) and len(raw_samples) > MAX_SAMPLES:
        return _abstain_result(meta, f"round_samples length ({len(raw_samples)}) exceeds cap {MAX_SAMPLES}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    if isinstance(raw_samples, np.ndarray) and int(raw_samples.size) > MAX_SAMPLES:
        return _abstain_result(meta, f"round_samples ndarray size ({int(raw_samples.size)}) exceeds cap {MAX_SAMPLES}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    if not _is_valid_round_samples(raw_samples):
        return _abstain_result(meta, "Invalid round_samples for KLOSTER-ARX-SPN-128; expected bytes or sequence of integers.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    cliff = _bounds.evaluate_round_diffusion_cliff(raw_samples, alphabet_size=256, label=f"kloster_r{rounds}")
    th13 = {"action": cliff["action"], "z_kloster": cliff["z_kloster"], "samples": cliff["samples_to_stop"]}
    if rounds <= 4 and cliff["action"] == _bounds.STATUS_DECIDE_SIGNAL:
        boundary = _make_boundary("theorem13_diffusion_cliff", "REDUCED_ROUND_DISTINGUISHED", False, "")
        rec_dist = {"rounds": rounds, "z_kloster": cliff["z_kloster"], "m4_root": cliff["m4_root"]}
        return _m2_cs.STATUS_DISTINGUISHED, rec_dist, boundary, True, th13, True
    reason = cliff["impossibility_reason"] or "KLOSTER-ARX-SPN-128 samples reach Theorem 13 uniform plateau."
    boundary = _make_boundary("theorem13_diffusion_cliff", _bounds.STATUS_ABSTAIN, True, reason)
    return _bounds.STATUS_ABSTAIN, None, boundary, True, th13, True


def _handle_m1_experimental(
    _family: str, ch: Dict[str, Any], _meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    mode_err = _reject_unrecognized_mode(
        ch, _meta, ("negative_control", "full_round_negative_control", "2round_truncated_diff"), "KLOSTER-ARX-SPN-128"
    )
    if mode_err is not None:
        return mode_err
    mode = _str_field_lower(ch, "mode")
    if _is_flag_true(ch.get("negative_control")) or mode in ("negative_control", "full_round_negative_control"):
        rounds = _m1.DEFAULT_FULL_ROUNDS
    elif mode == "2round_truncated_diff":
        rounds = 2
    else:
        raw_rounds = ch.get("rounds", 1)
        if isinstance(raw_rounds, (bool, np.bool_)) or not isinstance(raw_rounds, (int, np.integer)) or int(raw_rounds) < 1 or int(raw_rounds) > MAX_ROUNDS:
            return _abstain_result(_meta, f"Invalid rounds={_bounds._fmt_safe_int(raw_rounds)}; KLOSTER-ARX-SPN-128 requires integer rounds in [1, {MAX_ROUNDS}].", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        rounds = int(raw_rounds)
    if not (set(ch.keys()) <= (_SELECTOR_META_KEYS | {"rounds", "samples"})) and not any(k in ch for k in ("key", "oracle_fn", "round_samples")):
        return _abstain_result(_meta, "Insufficient KLOSTER-ARX-SPN-128 parameters (key or oracle_fn required).")
    if "round_samples" in ch and "key" not in ch and "oracle_fn" not in ch:
        return _eval_m1_round_samples(ch["round_samples"], rounds, _meta)
    raw_key = ch.get("key", bytes.fromhex("00112233445566778899aabbccddeeff"))
    if not isinstance(raw_key, (bytes, bytearray)) or len(raw_key) != _m1.KEY_SIZE:
        return _abstain_result(_meta, "Invalid KLOSTER-ARX-SPN-128 key length (expected 16 bytes).")
    key = bytes(raw_key)
    raw_samp = ch.get("samples", 2048)
    if (
        isinstance(raw_samp, (bool, np.bool_))
        or not isinstance(raw_samp, (int, np.integer))
        or int(raw_samp) < 1
        or int(raw_samp) > MAX_M1_SAMPLES
        or rounds * int(raw_samp) > MAX_M1_WORK
    ):
        return _abstain_result(
            _meta,
            f"Invalid samples={_bounds._fmt_safe_int(raw_samp)} for rounds={rounds}; expected integer in [1, {MAX_M1_SAMPLES}] with rounds*samples <= {MAX_M1_WORK}.",
            status=_bounds.STATUS_REFUSED_IMPOSSIBLE,
        )
    n_samp = int(raw_samp)
    if rounds == 1:
        rks1 = _m1.key_schedule(key, 1)
        has_custom_oracle = "oracle_fn" in ch and ch["oracle_fn"] is not None
        oracle = ch["oracle_fn"] if has_custom_oracle else (lambda pt: _m1._encrypt_block_rks(pt, rks1))
        try:
            rec = _m1.attack_1round_key_recovery(oracle, base_pt=ch.get("base_pt"))
            probe = _m1._run_th13_channel_probe(rks1, max_samples=2048, batch_size=64, seed=2026) if not has_custom_oracle else _m1_oracle_th13_probe(oracle, seed=2026)
        except (RuntimeError, ValueError, TypeError, IndexError) as exc:
            return _abstain_result(_meta, f"1-round KLOSTER-ARX-SPN-128 key recovery abstained: {exc}")
        neg_aead = _m1._probe_aead_negative_controls(2026)
        full_cliff = _bounds.evaluate_round_diffusion_cliff(_kloster_diff_samples(key, 16, 2048), label="kloster_r16")
        neg_ok = bool(neg_aead["all_negative_controls_rejected"] and full_cliff["action"] == _bounds.STATUS_ABSTAIN)
        boundary = _make_boundary("theorem13_diffusion_cliff", "REDUCED_1RD_EXPLOITED", False, "")
        th13 = {"action": str(probe["action"]), "z_kloster": float(probe["z_kloster"]), "samples": int(probe["samples"])}
        return _m2_cs.STATUS_SOLVED, rec, boundary, neg_ok, th13, bool(rec["queries_used"] == 49 and neg_ok)
    if "oracle_fn" in ch and "key" not in ch:
        rng = np.random.default_rng(2026 + rounds)
        oracle_fn = ch["oracle_fn"]
        diffs: List[int] = []
        try:
            for _ in range(n_samp):
                pt = bytearray(rng.bytes(_m1.BLOCK_SIZE))
                c1 = oracle_fn(bytes(pt))
                pt[2] ^= 1
                c2 = oracle_fn(bytes(pt))
                diffs.append(_m1._unmix_col_lo_hi_byte(c1, c2, col=1))
        except (RuntimeError, ValueError, TypeError, IndexError) as exc:
            return _abstain_result(_meta, f"KLOSTER-ARX-SPN-128 oracle evaluation abstained: {exc}")
    else:
        diffs = _kloster_diff_samples(key, rounds, n_samples=n_samp)
    cliff = _bounds.evaluate_round_diffusion_cliff(diffs, alphabet_size=256, label=f"kloster_r{rounds}")
    th13 = {"action": cliff["action"], "z_kloster": cliff["z_kloster"], "samples": cliff["samples_to_stop"]}
    if rounds <= 4 and cliff["action"] == _bounds.STATUS_DECIDE_SIGNAL:
        boundary = _make_boundary("theorem13_diffusion_cliff", "REDUCED_ROUND_DISTINGUISHED", False, "")
        rec_dist = {"rounds": rounds, "z_kloster": cliff["z_kloster"], "m4_root": cliff["m4_root"]}
        return _m2_cs.STATUS_DISTINGUISHED, rec_dist, boundary, True, th13, True
    reason = cliff["impossibility_reason"] or "Full-round KLOSTER-ARX-SPN-128 reaches Theorem 13 uniform plateau."
    boundary = _make_boundary("theorem13_diffusion_cliff", _bounds.STATUS_ABSTAIN, True, reason)
    return _bounds.STATUS_ABSTAIN, None, boundary, True, th13, True


def _ring_dispatch_table() -> Dict[str, Callable[[Path], Dict[str, Any]]]:
    return {
        "classical_vigenere": lambda _r: _ring1_cls.crack_vigenere_friedman_kloster(),
        "classical_enigma_m3": lambda _r: _ring1_boss.crack_enigma_m3_bombe(),
        "classical_kryptos_headline": lambda r: _ring1b_puz.crack_nsa_headline_puzzle(_ring1_cls.build_english_lm_tables(r)),
        "stream_lfsr_bm": lambda _r: _ring1_cls.crack_lfsr_berlekamp_massey(),
        "prng_dual_ec_drbg": lambda _r: _ring3_lat.lab_dual_ec_drbg_kleptography(),
        "block_cbc_padding_oracle": lambda _r: _ring1_mod.crack_cbc_padding_oracle(),
        "block_aead_gcm_forbidden": lambda _r: _ring2_c20_21.lab_cnsa2_gcm_forbidden_and_length_extension(),
        "block_spn_differential_linear": lambda _r: _ring1_mod.crack_spn_differential_biham_shamir(),
        "block_simon_speck_arx": lambda _r: _ring4_arx.crack_nsa_speck32_64_full_key(),
        "block_des_biham_shamir": lambda _r: _ring4_arx.crack_nsa_des_biham_shamir(),
        "block_skipjack_clipper": lambda _r: _ring4_sha.crack_nsa_clipper_leaf_and_skipjack(),
        "asymmetric_ecdsa_secp256k1": lambda _r: _ring1_mod.crack_ecdsa_secp256k1_nonce_reuse(),
        "hash_length_extension": lambda _r: _ring4_sha.crack_nsa_sha1_collision_and_extension(),
        "pq_lwe_lattice": lambda _r: _ring1_boss.crack_post_quantum_lwe_and_ntru(),
        "pq_rlwe_bio_crypto": lambda _r: _ring2_bio.run_bio_crypto_circle_suite(),
        "pq_lms_wots_stateful": lambda _r: _ring1b_adv.lab_cnsa2_lms_wots_forgery_and_guard(),
    }


def _ring_challenge_override(cid: str, root: Path) -> Dict[str, Any] | None:
    overrides: Dict[str, Callable[[], Dict[str, Any]]] = {
        "C1": lambda: _ring1_cls.crack_official_nsa_mission_monday(root),
        "C4": _ring1_mod.crack_rsa_hastad_and_wiener,
        "C10": lambda: _ring1_boss.crack_kryptos_sculpture(_ring1_cls.build_english_lm_tables(root)),
        "C12": _ring1b_puz.analyze_nsa_simon_and_speck,
        "C13": _ring1b_puz.forensic_elimination_may26_and_k4,
        "C15": _ring1b_adv.lab_cnsa2_mlkem_side_channel,
        "C16": _ring1b_adv.crack_matsui_linear_and_bleichenbacher,
        "C17": _ring2_c17.run_botanical_neuro_oncology_lab,
        "C18": lambda: _ring2_bio.run_homomorphic_hospital_cohort_lab(_ring2_c17.run_botanical_neuro_oncology_lab()),
        "C19": lambda: _ring2_bio.run_reciprocal_bio_crypto_circle(_ring2_c17.run_botanical_neuro_oncology_lab()),
        "C20": _ring2_c20_21.lab_cnsa2_mldsa_rejection_sampling,
        "C22": _ring2_scrna.lab_encrypted_scrna_pains_counter_screen,
        "C23": _ring3_lat.crack_ecdsa_biased_nonce_hnp,
        "C25": _ring3_skp.analyze_nsa_skipjack_impossible_diff,
        "C26": lambda: _ring3_skp.crack_venona_otp_depth(_ring1_cls.build_english_lm_tables(root)),
        "C27": _ring3_c27.run_botanical_atlas_c27_suite,
        "C28": _ring3_c28.run_pharmacophore_spatial_c28_suite,
        "C30": _ring4_arx.crack_nsa_simon32_64_full_key,
        "C32": _ring4_sha.crack_nsa_sha1_collision_and_extension,
    }
    fn = overrides.get(cid)
    return fn() if fn is not None else None


def _summarize_ring_raw(raw: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
    ok = bool(raw.get("verified", raw.get("all_verified", False)))
    if not ok and isinstance(raw.get("checks"), dict):
        ok = bool(all(raw["checks"].values()))
    summary = {k: raw[k] for k in ("challenge", "contract", "verified", "all_verified") if k in raw}
    if not summary:
        summary = {"keys": sorted(raw.keys())[:8], "verified": ok}
    return ok, summary


def _validate_arx_request(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[Tuple[bool, int, int, bool] | None, Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool] | None]:
    if not (set(ch.keys()) <= (_SELECTOR_META_KEYS | {"rounds", "samples"})):
        return None, _abstain_result(meta, "Unsupported or unconsumed parameters for SIMON/SPECK ARX solver.")
    mode_err = _reject_unrecognized_mode(ch, meta, ("negative_control",), "SIMON/SPECK ARX solver")
    if mode_err is not None:
        return None, mode_err
    if "cipher" in ch and ch["cipher"] is not None:
        if not isinstance(ch["cipher"], str):
            return None, _abstain_result(meta, "ARX cipher selector must be a string.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
        c_tok = ch["cipher"].strip().lower()
        if c_tok and not any(tok in c_tok for tok in ("simon", "speck", "arx")):
            return None, _abstain_result(meta, f"Unsupported ARX cipher={_bounds._fmt_safe_int(ch['cipher'])}; expected SIMON or SPECK.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    hint = " ".join(_str_field_lower(ch, k) for k in ("cipher", "scheme", "algorithm", "target", "attack"))
    is_simon = "simon" in hint or _str_field_lower(ch, "challenge_id").upper() == "C30"
    is_neg = _is_flag_true(ch.get("negative_control")) or _is_mode_eq(ch.get("mode"), "negative_control")
    full_rds = 32 if is_simon else 22
    raw_arx_rds = ch.get("rounds", full_rds if is_neg else (8 if is_simon else 6))
    if isinstance(raw_arx_rds, (bool, np.bool_)) or not isinstance(raw_arx_rds, (int, np.integer)) or int(raw_arx_rds) < 1 or int(raw_arx_rds) > MAX_ROUNDS:
        return None, _abstain_result(meta, f"Invalid rounds={_bounds._fmt_safe_int(raw_arx_rds)} for ARX cipher (must be in [1, {MAX_ROUNDS}]).", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    rounds = int(raw_arx_rds)
    raw_samp = ch.get("samples", 2048)
    if (
        isinstance(raw_samp, (bool, np.bool_))
        or not isinstance(raw_samp, (int, np.integer))
        or int(raw_samp) < 1
        or int(raw_samp) > MAX_M1_SAMPLES
        or rounds * int(raw_samp) > MAX_M1_WORK
    ):
        return None, _abstain_result(
            meta,
            f"Invalid samples={_bounds._fmt_safe_int(raw_samp)} for rounds={rounds}; expected integer in [1, {MAX_M1_SAMPLES}] with rounds*samples <= {MAX_M1_WORK}.",
            status=_bounds.STATUS_REFUSED_IMPOSSIBLE,
        )
    return (is_simon, rounds, int(raw_samp), is_neg), None


def _handle_arx_lightweight(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    parsed, err = _validate_arx_request(ch, meta)
    if err is not None:
        return err
    assert parsed is not None
    is_simon, rounds, n_samp, is_neg = parsed
    cliff_rds = 12 if is_simon else 10
    if is_neg or rounds >= cliff_rds:
        rng = np.random.default_rng(20260429 + rounds)
        p1x = rng.integers(0, 65536, size=n_samp, dtype=np.uint32)
        p1y = rng.integers(0, 65536, size=n_samp, dtype=np.uint32)
        dx, dy = (0x0000, 0x0001) if is_simon else (0x0040, 0x0000)
        key = [0x0100, 0x0908, 0x1110, 0x1918]
        if is_simon:
            rk = _ring4_arx.simon32_64_key_schedule(key, rounds)
            c1x, _ = _ring4_arx._simon32_encrypt_vec(p1x, p1y, rk)
            c2x, _ = _ring4_arx._simon32_encrypt_vec(p1x ^ dx, p1y ^ dy, rk)
        else:
            rk = _ring4_arx.speck32_64_key_schedule(key, rounds)
            c1x, _ = _ring4_arx._speck32_encrypt_vec(p1x, p1y, rk)
            c2x, _ = _ring4_arx._speck32_encrypt_vec(p1x ^ dx, p1y ^ dy, rk)
        cliff = _bounds.evaluate_round_diffusion_cliff(((c1x ^ c2x) & 0xFF).tolist(), alphabet_size=256, batch_size=128)
        th13 = {"action": cliff["action"], "z_kloster": cliff["z_kloster"], "samples": cliff["samples_to_stop"]}
        reason = cliff["impossibility_reason"] or meta["sound_refusal_mode"]
        boundary = _make_boundary(meta["impossibility_boundary_type"], _bounds.STATUS_ABSTAIN, True, reason)
        return _bounds.STATUS_ABSTAIN, None, boundary, True, th13, True
    raw = _ring4_arx.crack_nsa_simon32_64_full_key() if is_simon else _ring4_arx.crack_nsa_speck32_64_full_key()
    ok, summary = _summarize_ring_raw(raw)
    boundary = _make_boundary(meta["impossibility_boundary_type"], "RING_ADAPTER_VERIFIED", False, "")
    th13 = {"action": _bounds.STATUS_DECIDE_SIGNAL if ok else _bounds.STATUS_ABSTAIN, "z_kloster": 0.0, "samples": 0}
    return _m2_cs.STATUS_SOLVED, summary, boundary, ok, th13, ok


def _handle_ring_negative_control(
    family: str, meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    btype = meta["impossibility_boundary_type"]
    if family == "stream_otp_venona" or btype == "shannon_otp":
        otp = np.random.default_rng(20261943).integers(0, 256, size=256, dtype=np.uint8).tobytes()
        v = _bounds.evaluate_shannon_otp_secrecy([otp], alphabet_size=256)
        boundary = _make_boundary(btype, str(v["status"]), True, v["impossibility_reason"])
        return str(v["status"]), None, boundary, True, {"action": _bounds.STATUS_ABSTAIN, "z_kloster": v["kloster_z"], "samples": 256}, True
    if btype == "post_quantum_hardness":
        v = _bounds.evaluate_post_quantum_hardness("ml-kem", {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2})
        boundary = _make_boundary(btype, str(v["status"]), True, v["impossibility_reason"])
        return str(v["status"]), None, boundary, True, {"action": _bounds.STATUS_ABSTAIN, "z_kloster": 0.0, "samples": 0}, True
    if family == "asymmetric_ecdsa_secp256k1":
        n_res = _m2_bpq.verify_dsa_elgamal_negative_control()
        boundary = _make_boundary(btype, _bounds.STATUS_REFUSED_IMPOSSIBLE, True, str(n_res["impossibility_reason"]))
        ok = bool(n_res["negative_control_passed"])
        return _bounds.STATUS_REFUSED_IMPOSSIBLE, None, boundary, ok, {"action": _bounds.STATUS_ABSTAIN, "z_kloster": 0.0, "samples": 0}, ok
    csprng = np.random.default_rng(2026).integers(0, 256, size=512, dtype=np.uint8).tobytes()
    cliff = _bounds.evaluate_round_diffusion_cliff(csprng, alphabet_size=256, label=family)
    st = _bounds.STATUS_ABSTAIN if btype == "theorem13_diffusion_cliff" else _bounds.STATUS_REFUSED_IMPOSSIBLE
    boundary = _make_boundary(btype, st, True, cliff["impossibility_reason"] or meta["sound_refusal_mode"])
    th13 = {"action": cliff["action"], "z_kloster": cliff["z_kloster"], "samples": cliff["samples_to_stop"]}
    return st, None, boundary, True, th13, True


def _vigenere_collapse_key(key: str) -> str:
    for d in range(1, len(key) // 2 + 1):
        if len(key) % d == 0 and key == key[:d] * (len(key) // d):
            return key[:d]
    return key


def _vigenere_polish_candidate(
    ct_arr: np.ndarray, key_ids: List[int], lm: Dict[str, Any]
) -> Tuple[float, str, str, float, float, float]:
    n = int(ct_arr.size)
    p = len(key_ids)
    k = list(key_ids)
    idx_mod = np.arange(n, dtype=np.int64) % p
    for _ in range(2):
        changed = False
        for col_i in range(p):
            best_sh, best_q = k[col_i], -1e18
            for sh in range(26):
                k[col_i] = sh
                pt_arr = (ct_arr - np.take(k, idx_mod)) % 26
                q_val = _ring1_cls.score_quadgram_array(pt_arr, lm)
                if q_val > best_q + 1e-9:
                    best_q, best_sh = q_val, sh
            if best_sh != k[col_i]:
                k[col_i] = best_sh
                changed = True
        if not changed:
            break
    pt_arr = (ct_arr - np.take(k, idx_mod)) % 26
    pt = "".join(chr(65 + int(v)) for v in pt_arr)
    q_pc = _ring1_cls.score_quadgram_array(pt_arr, lm) / float(max(1, n - 3))
    w_pc = score_word_lm(pt.lower(), lm) / float(n)
    chi2_pc = _m2_cs._english_chi2(pt) / float(n)
    key = _vigenere_collapse_key("".join(chr(65 + v) for v in k))
    sc = q_pc + 1.5 * w_pc - 0.15 * chi2_pc
    return sc, key, pt, q_pc, w_pc, chi2_pc


def _handle_caller_vigenere(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    raw_ct = ch.get("ciphertext")
    if not isinstance(raw_ct, str):
        return _abstain_result(meta, "Caller Vigenere payload requires a string ciphertext.")
    if len(raw_ct) > MAX_VIGENERE_LEN * 10:
        return _abstain_result(meta, f"Vigenere raw ciphertext length ({len(raw_ct)}) exceeds cap {MAX_VIGENERE_LEN * 10}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    ct = _m2_cs._clean_az(raw_ct)
    if len(ct) > MAX_VIGENERE_LEN:
        return _abstain_result(meta, f"Vigenere ciphertext length ({len(ct)}) exceeds cap {MAX_VIGENERE_LEN}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    if len(ct) < 24 or len(set(ct)) < 8:
        return _abstain_result(meta, f"Insufficient ciphertext length or diversity for Vigenere analysis (len={len(ct)}).")
    lm = _m2_cs._get_english_lm()
    ct_arr = np.fromiter((ord(c) - 65 for c in ct), dtype=np.int64)
    n = int(ct_arr.size)
    max_p = min(16, max(2, n // 6))
    sweep: List[Tuple[float, float, int, List[int]]] = []
    for period in range(2, max_p + 1):
        cols = [ct[c::period] for c in range(period)]
        mean_ic = float(np.mean([_ring1_cls.friedman_kloster_coincidence(c)["friedman_ic_unbiased"] for c in cols]))
        key_ids = [
            max(range(26), key=lambda sh, col=c: float(np.dot(np.roll(_ring1_cls._letter_probs(col), -sh), _ring1_cls.ENGLISH_FREQ)))
            for c in cols
        ]
        pt_arr = (ct_arr - np.array([key_ids[i % period] for i in range(n)], dtype=np.int64)) % 26
        pt = "".join(chr(65 + int(v)) for v in pt_arr)
        q_pc = _ring1_cls.score_quadgram_array(pt_arr, lm) / float(max(1, n - 3))
        chi2_pc = _m2_cs._english_chi2(pt) / float(n)
        sweep.append((q_pc - 0.15 * chi2_pc, mean_ic, period, key_ids))
    by_q = sorted(sweep, key=lambda x: (x[0], -x[2]), reverse=True)[:2]
    by_ic = sorted(sweep, key=lambda x: (x[1], -x[2]), reverse=True)[:1]
    seen_p: set[int] = set()
    best: Tuple[float, str, str, float, float, float] | None = None
    for _, _, period, key_ids in by_q + by_ic:
        if period in seen_p:
            continue
        seen_p.add(period)
        cand = _vigenere_polish_candidate(ct_arr, key_ids, lm)
        if best is None or cand[0] > best[0] + 1e-6 or (abs(cand[0] - best[0]) <= 1e-6 and len(cand[1]) < len(best[1])):
            best = cand
    assert best is not None
    _, best_key, best_pt, q_pc, w_pc, chi2_pc = best
    if len(best_key) < 2 or q_pc < -14.0 or w_pc < -3.8 or chi2_pc > 1.8:
        return _abstain_result(meta, f"Insufficient polyalphabetic English signal for Vigenere recovery (q={q_pc:.3f}, w={w_pc:.3f}, chi2_pc={chi2_pc:.3f}).")
    fc = _ring1_cls.friedman_kloster_coincidence(ct)
    cliff = _bounds.evaluate_round_diffusion_cliff(ct, alphabet_size=26, label="caller_vigenere")
    neg_ok = (
        _bounds.evaluate_shannon_otp_secrecy([_m2_cs._uniform_az_text(220, seed=20260707)], alphabet_size=26)["status"]
        == _bounds.STATUS_REFUSED_IMPOSSIBLE
        if _is_flag_true(ch.get("verify_negative_control", True))
        else True
    )
    exp_key = ch.get("expected_key")
    exp_pt = ch.get("expected_plaintext")
    key_ok = _m2_cs._match_expected_az(exp_key, best_key, min(MAX_VIGENERE_LEN * 10, len(best_key) * 10 + 1024))
    pt_ok = _m2_cs._match_expected_az(exp_pt, best_pt, min(MAX_VIGENERE_LEN * 10, len(best_pt) * 10 + 1024))
    exp_ok = key_ok and pt_ok
    boundary = _make_boundary(meta["impossibility_boundary_type"], "WEAK_INSTANCE_EXPLOITED", False, "")
    th13 = {"action": _bounds.STATUS_DECIDE_SIGNAL, "z_kloster": float(cliff["z_kloster"]), "samples": n}
    rec = {"key": best_key, "period": len(best_key), "plaintext": best_pt, "friedman_ic_unbiased": fc["friedman_ic_unbiased"], "kloster_m4_root": fc["kloster_m4_root"]}
    return _m2_cs.STATUS_SOLVED, rec, boundary, neg_ok, th13, bool(neg_ok and exp_ok)


def _validate_binary_bits(raw_bits: Any) -> Tuple[List[int] | None, str | None, str]:
    if not isinstance(raw_bits, (list, tuple)) or not raw_bits:
        return None, "Empty or non-sequence bits payload for GF(2) Berlekamp-Massey.", _bounds.STATUS_ABSTAIN
    bits: List[int] = []
    for item in raw_bits:
        if isinstance(item, bool) or not isinstance(item, (int, np.integer)) or int(item) not in (0, 1):
            return None, "Non-binary element in bits stream; GF(2) Berlekamp-Massey requires bits in {0, 1}.", _bounds.STATUS_REFUSED_IMPOSSIBLE
        bits.append(int(item))
    return bits, None, ""


def _parse_nonneg_int(val: Any) -> int | None:
    if isinstance(val, (bool, np.bool_)) or not isinstance(val, (int, np.integer)) or int(val) < 0:
        return None
    return int(val)


def _handle_caller_lfsr_bm(
    ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    raw_bits = ch.get("bits")
    if isinstance(raw_bits, (list, tuple)) and len(raw_bits) > MAX_LFSR_BITS:
        return _abstain_result(meta, f"LFSR bitstream length ({len(raw_bits)}) exceeds cap {MAX_LFSR_BITS}.", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    bits, err_msg, err_status = _validate_binary_bits(raw_bits)
    if bits is None:
        return _abstain_result(meta, str(err_msg), status=err_status)
    n = len(bits)
    if n < 8 or all(b == 0 for b in bits):
        return _abstain_result(meta, f"Insufficient or degenerate all-zero bitstream (len={n}) for LFSR recovery.")
    l_rec, poly = _ring1_cls.berlekamp_massey_gf2(bits)
    min_excess = max(4, n // 10)
    if l_rec <= 0 or l_rec >= (n // 2) or (n - 2 * l_rec) < min_excess:
        return _abstain_result(meta, f"Linear complexity L={l_rec} meets/exceeds n/2 or lacks redundant verification bits for n={n}; LFSR recovery abstained.")
    pred_obs = _ring1_cls._predict_lfsr(bits[:l_rec], poly, l_rec, n - l_rec)
    if pred_obs != bits:
        return _abstain_result(meta, "Recovered GF(2) feedback polynomial failed exact bitstream reconstruction.")
    taps = [i for i in range(1, l_rec + 1) if poly[i] == 1]
    predict_count = _parse_nonneg_int(ch.get("predict_count", 16))
    if predict_count is None or predict_count > MAX_SAMPLES:
        return _abstain_result(meta, f"Invalid predict_count={_bounds._fmt_safe_int(ch.get('predict_count'))}; expected integer in [0, {MAX_SAMPLES}].", status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    if l_rec * predict_count > MAX_LFSR_PREDICT_WORK:
        return _abstain_result(
            meta,
            f"LFSR prediction work l_rec*predict_count ({l_rec}*{predict_count}={l_rec * predict_count}) exceeds cap {MAX_LFSR_PREDICT_WORK}.",
            status=_bounds.STATUS_REFUSED_IMPOSSIBLE,
        )
    next_bits = _ring1_cls._predict_lfsr(bits, poly, l_rec, predict_count)[-predict_count:] if predict_count > 0 else []
    neg_ok = True
    if _is_flag_true(ch.get("verify_negative_control", True)):
        csprng = [(b >> bit_i) & 1 for blk in range(4) for b in hashlib.sha256(f"zoe-lfsr-ctrl-{blk}".encode()).digest() for bit_i in range(8)]
        l_cs, _ = _ring1_cls.berlekamp_massey_gf2(csprng[:128])
        neg_ok = l_cs >= 55
    exp_deg = ch.get("expected_degree")
    exp_taps = ch.get("expected_taps")
    ok_deg = exp_deg is None or (not isinstance(exp_deg, (bool, np.bool_)) and isinstance(exp_deg, (int, np.integer)) and l_rec == int(exp_deg))
    ok_taps = exp_taps is None or (
        isinstance(exp_taps, (list, tuple))
        and len(exp_taps) == len(taps)
        and all(not isinstance(t, (bool, np.bool_)) and isinstance(t, (int, np.integer)) for t in exp_taps)
        and sorted(taps) == sorted(int(t) for t in exp_taps)
    )
    exp_ok = ok_deg and ok_taps
    boundary = _make_boundary(meta["impossibility_boundary_type"], "WEAK_INSTANCE_EXPLOITED", False, "")
    th13 = {"action": _bounds.STATUS_DECIDE_SIGNAL, "z_kloster": float(n - 2 * l_rec), "samples": n}
    rec = {"recovered_lfsr_degree": l_rec, "recovered_taps": taps, "poly": poly, "predicted_bits": next_bits}
    return _m2_cs.STATUS_SOLVED, rec, boundary, neg_ok, th13, bool(neg_ok and exp_ok)


def _handle_ring_in_memory(
    family: str, ch: Dict[str, Any], meta: Dict[str, Any]
) -> Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]:
    mode_err = _reject_unrecognized_mode(ch, meta, ("negative_control",), family)
    if mode_err is not None:
        return mode_err
    if family == "asymmetric_ecdsa_secp256k1" and any(k in ch for k in ("r", "r1", "r2", "s1", "s2", "z1", "z2", "h1", "h2")):
        return _dispatch_sig_nonce_reuse(family, ch, meta, allow_pure=False)
    if family == "block_simon_speck_arx" and (
        any(k in ch for k in ("rounds", "cipher", "samples"))
        or _is_flag_true(ch.get("negative_control"))
        or _is_mode_eq(ch.get("mode"), "negative_control")
    ):
        return _handle_arx_lightweight(ch, meta)
    if _is_flag_true(ch.get("negative_control")) or _is_mode_eq(ch.get("mode"), "negative_control"):
        return _handle_ring_negative_control(family, meta)
    if family == "classical_vigenere" and "ciphertext" in ch:
        return _handle_caller_vigenere(ch, meta)
    if family == "stream_lfsr_bm" and "bits" in ch:
        return _handle_caller_lfsr_bm(ch, meta)
    cid = _str_field_lower(ch, "challenge_id").upper()
    if not _is_pure_selector(ch):
        return _abstain_result(meta, f"Insufficient or unsupported caller payload for {family}.")
    zr = ch.get("zoe_root")
    if zr is not None:
        root, zr_err = _validate_zoe_root_path(zr)
        if root is None:
            return _abstain_result(meta, str(zr_err), status=_bounds.STATUS_REFUSED_IMPOSSIBLE)
    else:
        root = Path(__file__).resolve().parents[3]
    raw = _ring_challenge_override(cid, root) if cid else None
    if raw is None:
        raw = _ring_dispatch_table()[family](root)
    ok, summary = _summarize_ring_raw(raw)
    boundary = _make_boundary(meta["impossibility_boundary_type"], "RING_ADAPTER_VERIFIED", False, "")
    th13 = {"action": _bounds.STATUS_DECIDE_SIGNAL if ok else _bounds.STATUS_ABSTAIN, "z_kloster": 0.0, "samples": 0}
    return _m2_cs.STATUS_SOLVED, summary, boundary, ok, th13, ok


def _select_handler(
    family: str, challenge: Dict[str, Any]
) -> Callable[[str, Dict[str, Any], Dict[str, Any]], Tuple[str, Any, Dict[str, Any], bool, Dict[str, Any], bool]]:
    if family == "experimental_kloster_arx_spn_128":
        return _handle_m1_experimental
    cid = _str_field_lower(challenge, "challenge_id").upper()
    if cid.startswith("C") and cid in _CHALLENGE_ID_TO_FAMILY and _is_pure_selector(challenge):
        return _handle_ring_in_memory
    m2_cs_families = {
        "classical_caesar_affine", "classical_hill", "classical_playfair",
        "classical_rail_fence", "classical_columnar", "stream_rc4",
        "stream_chacha_salsa", "prng_lcg", "prng_mt19937",
    }
    m2_bpq_families = {
        "block_ecb_oracle", "block_ctr_nonce_reuse", "block_2des_mitm",
        "block_aes128_square", "asymmetric_rsa_common_modulus",
        "asymmetric_rsa_factorization", "asymmetric_dh_dlp",
        "asymmetric_dsa_elgamal", "hash_truncated_collision",
        "mac_cbc_splicing", "pq_merkle_hellman_knapsack",
    }
    if family == "experimental_kloster_arx_spn_128":
        return _handle_m1_experimental
    if family == "stream_otp_venona":
        return _handle_shannon_otp
    if family == "pq_lwe_lattice":
        return _handle_pq_lwe
    if family in m2_cs_families:
        return _handle_m2_classical_stream
    if family in m2_bpq_families:
        return _handle_m2_block_pk_hash
    return _handle_ring_in_memory


def route_and_solve(challenge: dict[str, Any]) -> Dict[str, Any]:
    """Classify challenge family, execute genuine cryptanalysis, and enforce impossibility bounds."""
    family = classify_family(challenge)
    meta = TAXONOMY_REGISTRY[family]
    ctrl_err = _validate_control_fields(challenge)
    if ctrl_err is not None:
        status, recovered, boundary, neg_ok, th13, verified = _abstain_result(
            meta, ctrl_err, status=_bounds.STATUS_REFUSED_IMPOSSIBLE
        )
    else:
        handler = _select_handler(family, challenge)
        status, recovered, boundary, neg_ok, th13, verified = handler(family, challenge, meta)
    return {
        "family": family,
        "major_category": meta["major_category"],
        "routed_solver": meta["solver_entrypoint"],
        "status": status,
        "recovered": recovered,
        "impossibility_boundary": boundary,
        "negative_control_verified": bool(neg_ok),
        "theorem13_verdict": th13,
        "verified": bool(verified),
        "constitution": _make_constitution(neg_ok, is_experimental=(family == "experimental_kloster_arx_spn_128")),
    }


# =============================================================================
# 4. ROUND CLIFF CURVES, BENCHMARKS & UNIFIED OBSERVATORY RUNNER
# =============================================================================

def _curve_point_from_samples(rounds: int, samples: Sequence[int], label: str) -> Dict[str, Any]:
    cliff = _bounds.evaluate_round_diffusion_cliff(samples, alphabet_size=256, label=label, batch_size=128)
    counts = np.bincount(np.asarray(samples, dtype=np.int64) % 256, minlength=256)
    p_hat = counts.astype(np.float64) / max(1.0, float(np.sum(counts)))
    return {
        "rounds": int(rounds),
        "a_tau_above_uniform": int(np.sum(p_hat > (1.0 / 256.0))),
        "m2_unbiased": float(kloster_unbiased_chi2_stats(counts)["m2_unbiased"]),
        "m4_root": float(cliff["m4_root"]),
        "z_kloster": float(cliff["z_kloster"]),
        "estimated_s_min": int(min(predict_kloster_min_samples(p_hat, z_threshold=cliff["z_threshold"]), 10 ** 9)),
        "theorem13_action": str(cliff["action"]),
    }


def _first_abstain_round(points: Sequence[Dict[str, Any]]) -> int | None:
    abstain_rds = [int(p["rounds"]) for p in points if p["theorem13_action"] == _bounds.STATUS_ABSTAIN]
    return min(abstain_rds) if abstain_rds else None


def _build_round_cliff_curves(m1_diag: Dict[str, Any], m1_probes: Dict[str, Any]) -> Dict[str, Any]:
    kloster_pts: List[Dict[str, Any]] = []
    th13_per = m1_probes["theorem13_round_distinguishers"]["per_round"]
    for rd in m1_diag["rounds_evaluated"]:
        row = m1_diag["per_round"][str(rd)]
        action = th13_per[str(rd)]["action"] if str(rd) in th13_per else (
            _bounds.STATUS_DECIDE_SIGNAL if row["z_kloster"] >= 6.4 else _bounds.STATUS_ABSTAIN
        )
        kloster_pts.append({
            "rounds": int(rd),
            "a_tau_above_uniform": int(row["a_tau_above_uniform"]),
            "m2_unbiased": float(row["m2_unbiased"]),
            "m4_root": float(row["m4_root"]),
            "z_kloster": float(row["z_kloster"]),
            "estimated_s_min": int(row["estimated_s_min_z45"]),
            "sac_mean": float(row["sac_mean"]),
            "diff_entropy_bits": float(row["diff_entropy_bits"]),
            "stream_entropy_bits": float(row["stream_entropy_bits"]),
            "theorem13_action": action,
        })

    aes_key = hashlib.sha256(b"zoe-aes128-cliff").digest()[:16]
    aes_pts: List[Dict[str, Any]] = []
    for rd in (3, 4, 5, 6, 8, 10):
        rks = _m2_bpq._aes_key_schedule(aes_key, rd)
        rk_last0 = rks[rd][0]
        xor_samples: List[int] = []
        for s in range(64):
            lset = _m2_bpq._square_lambda_set(aes_key, rd, 200 + s)
            xsum = 0
            for ct in lset:
                val = ct[0] if rd <= 3 else _m2_bpq._AES_INV_SBOX[ct[0] ^ rk_last0]
                xsum ^= val
            xor_samples.append(xsum)
        cliff = _bounds.evaluate_round_diffusion_cliff(xor_samples, alphabet_size=256, label=f"aes128_r{rd}", batch_size=64)
        counts = np.bincount(np.asarray(xor_samples, dtype=np.int64) % 256, minlength=256)
        p_hat = counts.astype(np.float64) / max(1.0, float(np.sum(counts)))
        aes_pts.append({
            "rounds": int(rd),
            "a_tau_above_uniform": int(np.sum(p_hat > (1.0 / 256.0))),
            "m2_unbiased": float(kloster_unbiased_chi2_stats(counts)["m2_unbiased"]),
            "m4_root": float(cliff["m4_root"]),
            "z_kloster": float(cliff["z_kloster"]),
            "estimated_s_min": int(min(predict_kloster_min_samples(p_hat, z_threshold=cliff["z_threshold"]), 10 ** 9)),
            "theorem13_action": str(cliff["action"]),
            "balanced_bytes": _m2_bpq._square_balanced_count(aes_key, rd, 0),
        })

    chacha_pts = [_curve_point_from_samples(rd, _m2_cs._chacha_diff_samples(rd, 1024), f"chacha_r{rd}") for rd in (1, 2, 3, 4, 8, 20)]
    salsa_pts = [_curve_point_from_samples(rd, _m2_cs._salsa_diff_samples(rd, 1024), f"salsa_r{rd}") for rd in (1, 2, 3, 4, 8, 20)]

    return {
        "kloster_arx_spn_128": {"cliff_round": _first_abstain_round(kloster_pts), "points": kloster_pts},
        "aes128_square": {"cliff_round": _first_abstain_round(aes_pts), "points": aes_pts},
        "chacha20_arx": {"cliff_round": _first_abstain_round(chacha_pts), "points": chacha_pts},
        "salsa20_arx": {"cliff_round": _first_abstain_round(salsa_pts), "points": salsa_pts},
    }


def _build_taxonomy_summary() -> Dict[str, Any]:
    by_cat: Dict[str, int] = {c: 0 for c in CANONICAL_MAJOR_CATEGORIES}
    by_bound: Dict[str, int] = {b: 0 for b in CANONICAL_BOUNDARY_TYPES}
    c_ids: set[str] = set()
    m_ids: set[str] = set()
    for meta in TAXONOMY_REGISTRY.values():
        by_cat[meta["major_category"]] = by_cat.get(meta["major_category"], 0) + 1
        by_bound[meta["impossibility_boundary_type"]] = by_bound.get(meta["impossibility_boundary_type"], 0) + 1
        for cid in meta["challenge_ids"]:
            if cid.startswith("C") and cid[1:].isdigit():
                c_ids.add(cid)
            else:
                m_ids.add(cid)
    expected_c = {f"C{i}" for i in range(1, 34)}
    expected_m = {"M1-R1", "M2-F5", "M2-F6", "M2-F7", "M2-F8", "M2-F9", "M2-F10"}
    return {
        "total_families": len(TAXONOMY_REGISTRY),
        "major_categories": by_cat,
        "impossibility_boundary_types": by_bound,
        "ring_1_to_4_challenges_count": len(c_ids),
        "unassigned_ring_challenges": sorted(expected_c - c_ids),
        "unassigned_m1_m2_features": sorted(expected_m - m_ids),
    }


def _run_classification_benchmark() -> Dict[str, Any]:
    prose = _m2_cs._clean_az(_m2_cs._DEFAULT_PROSE)
    playfair_prose = prose + "HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE"
    pf_sq = _m2_cs._build_playfair_square("KLOSTERZOE")
    pf_ct = "".join(_m2_cs._PLAYFAIR_ALPHA[i] for i in _m2_cs._playfair_crypt_indices(_m2_cs._playfair_prep_plaintext(playfair_prose), pf_sq, enc=True))
    explicit_cases = [
        ({"family": "KLOSTER-ARX-SPN-128"}, "experimental_kloster_arx_spn_128"),
        ({"family": "block_mode", "rounds": 4}, "block_aes128_square"),
        ({"family": "asymmetric_rsa", "n": 143, "e1": 7, "e2": 11, "c1": 2, "c2": 3}, "asymmetric_rsa_common_modulus"),
        ({"family": "asymmetric_dlp", "p": 23, "g": 5, "pub_a": 4, "pub_b": 8}, "asymmetric_dh_dlp"),
        ({"family": "hash_mac_pq", "public_weights": [2, 5, 11], "subset_sum": 16}, "pq_merkle_hellman_knapsack"),
        ({"challenge_id": "C29"}, "block_simon_speck_arx"),
    ]
    blind_cases = [
        ({"ciphertext": _m2_cs._affine_encrypt(prose, 7, 11)}, "classical_caesar_affine"),
        ({"ciphertext": _m2_cs._rail_encrypt(prose, 5)}, "classical_rail_fence"),
        ({"ciphertext": _m2_cs._columnar_encrypt(prose[:248], [3, 0, 4, 1, 2])}, "classical_columnar"),
        ({"ciphertext": pf_ct}, "classical_playfair"),
        ({"ciphertext": "".join(chr(65 + (ord(c) - 65 + ord("KLOSTER"[i % 7]) - 65) % 26) for i, c in enumerate(prose))}, "classical_vigenere"),
        ({"ciphertext": _m2_cs._uniform_az_text(220, seed=777)}, "stream_otp_venona"),
        ({"outputs": [1, 2, 3, 4, 5, 6]}, "prng_lcg"),
        ({"outputs": list(range(624))}, "prng_mt19937"),
        ({"bits": [0, 1, 1, 0, 1, 0, 0, 1]}, "stream_lfsr_bm"),
        ({"bits": 24}, "hash_truncated_collision"),
        ({"ciphertext": b"REPEATED_16_BYTE" * 3}, "block_ecb_oracle"),
        ({"c1": b"aaaa", "c2": b"bbbb", "known_p1": b"pppp", "nonce": b"nnnn"}, "block_ctr_nonce_reuse"),
        ({"c1": b"aaaa", "c2": b"bbbb", "known_p1": b"pppp"}, "stream_rc4"),
        ({"n": 143, "e1": 7, "e2": 11, "c1": 2, "c2": 3}, "asymmetric_rsa_common_modulus"),
        ({"n": 3233}, "asymmetric_rsa_factorization"),
        ({"p": 23, "g": 5, "pub_a": 8, "pub_b": 10}, "asymmetric_dh_dlp"),
        ({"q": 11, "r1": 3, "s1": 4, "z1": 5, "r2": 3, "s2": 7, "z2": 9, "curve": "secp256k1"}, "asymmetric_ecdsa_secp256k1"),
        ({"q": 11, "r": 3, "s1": 4, "h1": 5, "s2": 7, "h2": 9}, "asymmetric_dsa_elgamal"),
        ({"p1": b"2DESMITM", "c1": b"12345678", "p2": b"PAIR_TWO", "c2": b"87654321", "prefix1": b"ZOE1K1", "prefix2": b"ZOE2K2"}, "block_2des_mitm"),
        ({"key": b"0" * 16, "m1": b"a" * 16, "m2": b"b" * 32, "t1": b"c" * 16, "t2": b"d" * 16}, "mac_cbc_splicing"),
        ({"public_weights": [10, 21, 45], "subset_sum": 55}, "pq_merkle_hellman_knapsack"),
        ({"n": 256, "q": 3329, "k": 3, "eta": 2}, "pq_lwe_lattice"),
        ({"key": b"0" * 16, "rounds": 4}, "block_aes128_square"),
        ({"key": b"0" * 16, "rounds": 1, "nonce": b"0" * 12}, "experimental_kloster_arx_spn_128"),
    ]
    exp_ok = sum(1 for ch, exp in explicit_cases if classify_family(ch) == exp)
    blind_ok = sum(1 for ch, exp in blind_cases if classify_family(ch) == exp)
    return {
        "explicit_total": len(explicit_cases),
        "explicit_correct": exp_ok,
        "blind_total": len(blind_cases),
        "blind_correct": blind_ok,
        "accuracy_explicit": round(exp_ok / len(explicit_cases), 4),
        "accuracy_blind": round(blind_ok / len(blind_cases), 4),
    }


def _run_routing_and_impossibility_benchmarks() -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pos_probes = [
        {"family": "classical_caesar_affine"},
        {"family": "classical_rail_fence"},
        {"family": "stream_rc4"},
        {"family": "prng_lcg"},
        {"family": "block_aes128_square", "rounds": 4},
        {"family": "asymmetric_rsa_common_modulus"},
        {"family": "asymmetric_dh_dlp"},
        {"family": "hash_truncated_collision"},
        {"family": "mac_cbc_splicing"},
        {"family": "pq_merkle_hellman_knapsack"},
        {"family": "experimental_kloster_arx_spn_128", "rounds": 1},
        {"family": "experimental_kloster_arx_spn_128", "rounds": 2},
    ]
    neg_probes = [
        {"family": "stream_otp_venona", "pad_reused": False},
        {"family": "classical_caesar_affine", "negative_control": True},
        {"family": "stream_chacha_salsa", "rounds": 20},
        {"family": "block_aes128_square", "rounds": 10},
        {"family": "experimental_kloster_arx_spn_128", "rounds": 16},
        {"family": "asymmetric_rsa_factorization", "negative_control": True},
        {"family": "asymmetric_dsa_elgamal", "negative_control": True},
        {"family": "hash_truncated_collision", "bits": 256, "max_bits": 32},
        {"family": "mac_cbc_splicing", "negative_control": True},
        {"family": "pq_lwe_lattice", "scheme": "ml-kem", "params": {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2}},
    ]
    pos_results = [route_and_solve(p) for p in pos_probes]
    neg_results = [route_and_solve(p) for p in neg_probes]
    pos_summary = {
        "total": len(pos_results),
        "verified_count": sum(1 for r in pos_results if r["verified"]),
        "entries": [
            {"family": r["family"], "status": r["status"], "verified": r["verified"], "neg_ctrl": r["negative_control_verified"]}
            for r in pos_results
        ],
    }
    neg_ok_count = sum(
        1 for r in neg_results
        if r["status"] in _REFUSAL_STATUSES
        and r["recovered"] is None
        and r["impossibility_boundary"]["impossible_or_hard"]
        and r["negative_control_verified"]
    )
    neg_summary = {
        "total": len(neg_results),
        "refused_count": neg_ok_count,
        "entries": [
            {
                "family": r["family"],
                "boundary_type": r["impossibility_boundary"]["boundary_type"],
                "status": r["status"],
                "recovered_is_none": r["recovered"] is None,
                "impossible_or_hard": r["impossibility_boundary"]["impossible_or_hard"],
            }
            for r in neg_results
        ],
    }
    return pos_summary, neg_summary


def _collect_rings_1_to_4_summary(root: Path, live: bool) -> Tuple[Dict[str, Any], bool]:
    if not live:
        ev_dir = root / "evidence" / "kloster-cryptanalysis"
        per_file: Dict[str, Any] = {}
        total_checks = 0
        all_ok = True
        for fname in RING_1_TO_4_EVIDENCE_FILES:
            fpath = ev_dir / fname
            if not fpath.exists():
                per_file[fname] = {"present": False, "all_verified": False}
                all_ok = False
                continue
            data = json.loads(fpath.read_text(encoding="utf-8"))
            n_chk = len(data.get("checks", {}))
            total_checks += n_chk
            ok = bool(data.get("all_verified", False))
            all_ok = all_ok and ok
            per_file[fname] = {"present": True, "checks": n_chk, "all_verified": ok}
        return {
            "included": False,
            "live_executed": False,
            "mode": "cached_evidence_readonly",
            "registered_challenges": 33,
            "total_checks": total_checks,
            "all_verified": all_ok,
            "files": per_file,
        }, all_ok

    runners: List[Tuple[str, Callable[[], Dict[str, Any]]]] = [
        ("ring1_c1_c10", lambda: _ring1_mod.run_kloster_cryptanalysis_gauntlet(root)),
        ("ring1b_c11_c16", lambda: _ring1b_adv.run_nsa_research_puzzle_pack(root)),
        ("ring2a_c17_c19", _ring2_bio.run_bio_crypto_circle_suite),
        ("ring2b_c20_c22", _ring2_scrna.run_cnsa2_and_scrna_ring2_suite),
        ("ring3_c23_c26", lambda: _ring3_skp.run_nsa_ring3_deep_crypto_suite(root)),
        ("ring3b_c27", _ring3_c27.run_botanical_atlas_c27_suite),
        ("ring3c_c28", _ring3_c28.run_pharmacophore_spatial_c28_suite),
        ("ring4_c29_c33", _ring4_sha.run_nsa_ring4_crack_arsenal),
    ]
    per_ring: Dict[str, Any] = {}
    total_checks = 0
    all_ok = True
    for name, runner in runners:
        res = runner()
        n_chk = len(res.get("checks", {}))
        total_checks += n_chk
        ok = bool(res.get("all_verified", False))
        all_ok = all_ok and ok
        per_ring[name] = {"contract": res.get("contract", ""), "checks": n_chk, "all_verified": ok}
    return {
        "included": True,
        "live_executed": True,
        "mode": "live_executed_in_memory",
        "registered_challenges": 33,
        "total_checks": total_checks,
        "all_verified": all_ok,
        "rings": per_ring,
    }, all_ok


def get_sha512_observatory_summary() -> Dict[str, Any]:
    """Return additive readiness metadata for the SHA-512 cryptanalysis observatory."""
    return {
        "contract": sha512_observatory.CONTRACT,
        "ready": True,
        "full80_break_claimed": False,
        "max_key_len": sha512_observatory.MAX_KEY_LEN,
        "default_cliff_rounds": list(sha512_observatory.DEFAULT_CLIFF_ROUNDS),
    }


def get_nextgen_bench_summary() -> Dict[str, Any]:
    """Return additive readiness metadata for the next-gen primitive benchmark & sponge-tree candidate."""
    return {
        "contract": nextgen_bench.CONTRACT,
        "ready": True,
        "experimental_candidate": nextgen_bench.SPONGE_TREE_NAME,
        "experimental_flags": dict(nextgen_bench.SPONGE_TREE_EXPERIMENTAL_FLAGS),
    }


def run_unified_cryptanalysis_observatory(
    zoe_root: Path | None = None,
    include_rings_1_to_4: bool = False,
) -> Dict[str, Any]:
    """Run unified taxonomy, routing, impossibility, M1/M2, and Ring 1-4 observatory checks."""
    root = Path(zoe_root).expanduser().resolve() if zoe_root is not None else Path(__file__).resolve().parents[3]
    tax_summary = _build_taxonomy_summary()
    cls_bench = _run_classification_benchmark()
    routing_res, imp_res = _run_routing_and_impossibility_benchmarks()
    m1_res = _m1.run_experimental_cipher_suite()
    m2_res = _m2_bpq.run_all_missing_family_solvers_suite()
    curves = _build_round_cliff_curves(m1_res["statistical_diagnostics"], m1_res["self_attack_probes"])
    rings_summary, rings_ok = _collect_rings_1_to_4_summary(root, live=bool(include_rings_1_to_4))

    checks: Dict[str, bool] = {
        "taxonomy_covers_all_33_ring_challenges": tax_summary["ring_1_to_4_challenges_count"] == 33 and not tax_summary["unassigned_ring_challenges"],
        "taxonomy_covers_m1_and_m2": not tax_summary["unassigned_m1_m2_features"],
        "all_7_major_categories_present": all(v > 0 for v in tax_summary["major_categories"].values()),
        "all_5_boundary_types_present": all(v > 0 for v in tax_summary["impossibility_boundary_types"].values()),
        "explicit_classification_100pct": cls_bench["explicit_correct"] == cls_bench["explicit_total"],
        "blind_classification_100pct": cls_bench["blind_correct"] == cls_bench["blind_total"],
        "positive_routing_all_verified": routing_res["verified_count"] == routing_res["total"],
        "impossibility_negative_controls_all_refused": imp_res["refused_count"] == imp_res["total"],
        "m1_experimental_cipher_integrated": bool(m1_res["all_verified"]),
        "m2_all_family_solvers_integrated": bool(m2_res["all_verified"]),
        "round_cliff_curves_populated": len(curves) == 4 and all(len(c["points"]) >= 6 for c in curves.values()),
    }
    if include_rings_1_to_4:
        checks["rings_1_to_4_all_verified"] = bool(rings_ok and rings_summary["total_checks"] == 45)
    else:
        checks["rings_1_to_4_cached_verified"] = bool(rings_ok and rings_summary["total_checks"] == 45)

    report: Dict[str, Any] = {
        "contract": CONTRACT,
        "equation_author": EQUATION_AUTHOR,
        "equation_date": EQUATION_DATE,
        "taxonomy_summary": tax_summary,
        "classification_benchmark": cls_bench,
        "routing_results": routing_res,
        "impossibility_results": imp_res,
        "round_cliff_curves": curves,
        "sha512_observatory": get_sha512_observatory_summary(),
        "nextgen_bench": get_nextgen_bench_summary(),
        "m1_experimental_summary": {
            "cipher_name": m1_res["cipher_name"],
            "contract": m1_res["contract"],
            "all_verified": m1_res["all_verified"],
            "checks_passed": sum(1 for v in m1_res["checks"].values() if v),
            "checks_total": len(m1_res["checks"]),
            "queries_1round": m1_res["self_attack_probes"]["key_recovery_1round"]["queries_used"],
            "constitution": m1_res["constitution"],
        },
        "m2_all_family_summary": {
            "contract": m2_res["contract"],
            "all_verified": m2_res["all_verified"],
            "checks_passed": sum(1 for v in m2_res["checks"].values() if v),
            "checks_total": len(m2_res["checks"]),
        },
        "rings_1_to_4_summary": rings_summary,
        "checks": checks,
        "all_verified": bool(all(checks.values())),
        "constitution": _make_constitution(True, is_experimental=True),
    }
    canonical = json.dumps(report, sort_keys=True).encode("utf-8")
    report["evidence_sha256"] = hashlib.sha256(canonical).hexdigest()
    return report
