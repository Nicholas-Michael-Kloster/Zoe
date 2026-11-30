"""Unit tests for Milestone M2 (F5-F10) Missing-Family Solvers and Impossibility Bounds."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import sys
import unittest

from Crypto.Cipher import DES
import numpy as np
import sympy as sp

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "guiai-lab"))
sys.path.insert(0, str(ROOT / "components/Zoe-Autonomy/src"))

from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.kloster_impossibility_bounds import (
    STATUS_ABSTAIN,
    STATUS_DECIDE_SIGNAL,
    STATUS_REFUSED_HARD,
    STATUS_REFUSED_IMPOSSIBLE,
    STATUS_VULNERABLE_LOW_DENSITY,
    STATUS_VULNERABLE_TOY_PARAMS,
    ImpossibilityVerdict,
    evaluate_post_quantum_hardness,
    evaluate_round_diffusion_cliff,
    evaluate_shannon_otp_secrecy,
    map_round_cliff_curve,
    run_impossibility_bounds_suite,
)
from guiai.gem.kloster_solvers_block_pk_pq import (
    aes128_encrypt_rounds,
    run_all_missing_family_solvers_suite,
    solve_2des_mitm,
    solve_aes128_reduced_square,
    solve_cbc_mac_forgery,
    solve_ctr_nonce_reuse,
    solve_dh_pohlig_hellman,
    solve_dlp_bsgs,
    solve_dsa_elgamal_nonce_reuse,
    solve_ecb_oracle,
    solve_merkle_hellman_lll,
    solve_rsa_common_modulus,
    solve_rsa_fermat,
    solve_rsa_pollard_p1_and_rho,
    solve_truncated_hash_floyd_collision,
    verify_2des_mitm_negative_control,
    verify_aes128_full_round_negative_control,
    verify_cbc_mac_negative_control,
    verify_ctr_negative_control,
    verify_dh_dlp_negative_control,
    verify_dsa_elgamal_negative_control,
    verify_ecb_negative_control,
    verify_hash_collision_negative_control,
    verify_knapsack_and_pq_negative_control,
    verify_rsa_common_modulus_negative_control,
    verify_rsa_factorization_negative_control,
)
from guiai.gem.kloster_solvers_classical_stream import (
    _DEFAULT_PROSE,
    _PLAYFAIR_ALPHA,
    STATUS_DISTINGUISHED,
    STATUS_SOLVED,
    _affine_encrypt,
    _build_playfair_square,
    _clean_az,
    _playfair_crypt_indices,
    _playfair_prep_plaintext,
    _uniform_az_text,
    chacha_block,
    run_classical_stream_solvers_suite,
    salsa_block,
    solve_caesar_affine,
    solve_columnar_transposition,
    solve_hill_cipher,
    solve_lcg_parameters,
    solve_mt19937_state,
    solve_playfair,
    solve_rail_fence,
    solve_rc4_bias_and_reuse,
    solve_reduced_chacha_salsa,
    verify_caesar_affine_negative_control,
    verify_chacha_salsa_negative_control,
    verify_columnar_transposition_negative_control,
    verify_hill_cipher_negative_control,
    verify_lcg_negative_control,
    verify_mt19937_negative_control,
    verify_playfair_negative_control,
    verify_rail_fence_negative_control,
    verify_rc4_negative_control,
)


class TestKlosterAllFamilySolvers(unittest.TestCase):
    def test_f10_impossibility_bounds_and_verdict_schema(self) -> None:
        v = ImpossibilityVerdict(
            boundary_type="shannon_otp",
            label="unit",
            status=STATUS_REFUSED_IMPOSSIBLE,
            impossible_or_hard=True,
            confidence_metric=1.0,
            kloster_z=0.1,
            kloster_m4_root=0.0156,
            shannon_entropy_bits=8.0,
            estimated_s_min=10 ** 9,
            reason="perfect secrecy",
            details={},
        ).to_dict()
        self.assertEqual(v["verdict"], STATUS_REFUSED_IMPOSSIBLE)

        rng = np.random.default_rng(77)
        otp = rng.integers(0, 256, size=512, dtype=np.uint8).tobytes()
        sh_ok = evaluate_shannon_otp_secrecy([otp], key_lengths=[512])
        self.assertEqual(sh_ok["status"], STATUS_REFUSED_IMPOSSIBLE)
        sh_short = evaluate_shannon_otp_secrecy([otp], key_lengths=[64])
        self.assertEqual(sh_short["status"], STATUS_DECIDE_SIGNAL)

        biased = rng.choice(256, size=1024, p=np.array([0.1] + [0.9 / 255.0] * 255)).astype(np.int64)
        unif = rng.integers(0, 256, size=1024, dtype=np.int64)
        cliff = map_round_cliff_curve({1: biased, 10: unif})
        self.assertEqual(cliff["signal_rounds"], [1])
        self.assertEqual(cliff["abstain_rounds"], [10])
        self.assertEqual(evaluate_round_diffusion_cliff(unif)["action"], STATUS_ABSTAIN)

        self.assertEqual(
            evaluate_post_quantum_hardness("ml-kem", {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2})["status"],
            STATUS_REFUSED_HARD,
        )
        self.assertEqual(
            evaluate_post_quantum_hardness("lwe", {"n": 8, "k": 1, "m": 16, "q": 97, "sigma": 0.8})["status"],
            STATUS_VULNERABLE_TOY_PARAMS,
        )
        self.assertEqual(
            evaluate_post_quantum_hardness("merkle-hellman", {"weights": [2 ** (i + 20) for i in range(16)], "n": 16})["status"],
            STATUS_VULNERABLE_LOW_DENSITY,
        )
        self.assertTrue(run_impossibility_bounds_suite()["all_verified"])

    def test_f5_classical_solvers_and_negative_controls(self) -> None:
        self.assertTrue(solve_caesar_affine()["verified"])
        self.assertTrue(verify_caesar_affine_negative_control()["negative_control_passed"])

        self.assertTrue(solve_hill_cipher()["verified"])
        self.assertTrue(verify_hill_cipher_negative_control()["negative_control_passed"])

        self.assertTrue(solve_playfair()["verified"])
        self.assertTrue(verify_playfair_negative_control()["negative_control_passed"])

        self.assertTrue(solve_rail_fence()["verified"])
        self.assertTrue(verify_rail_fence_negative_control()["negative_control_passed"])

        self.assertTrue(solve_columnar_transposition()["verified"])
        self.assertTrue(verify_columnar_transposition_negative_control()["negative_control_passed"])

    def test_f6_stream_and_prng_solvers_and_negative_controls(self) -> None:
        self.assertTrue(solve_rc4_bias_and_reuse()["verified"])
        self.assertTrue(verify_rc4_negative_control()["negative_control_passed"])

        rfc_blk = chacha_block(bytes(range(32)), 1, bytes.fromhex("000000090000004a00000000"), rounds=20)
        self.assertEqual(rfc_blk[:16].hex(), "10f1e7e4d13b5915500fdd1fa32071c4")
        self.assertEqual(len(salsa_block(bytes(32), 0, bytes(8), rounds=20)), 64)
        self.assertTrue(solve_reduced_chacha_salsa()["verified"])
        self.assertTrue(verify_chacha_salsa_negative_control()["negative_control_passed"])

        self.assertTrue(solve_lcg_parameters()["verified"])
        self.assertTrue(verify_lcg_negative_control()["negative_control_passed"])

        self.assertTrue(solve_mt19937_state()["verified"])
        self.assertTrue(verify_mt19937_negative_control()["negative_control_passed"])

    def test_f7_block_mode_solvers_and_negative_controls(self) -> None:
        self.assertTrue(solve_ecb_oracle()["verified"])
        self.assertTrue(verify_ecb_negative_control()["negative_control_passed"])

        self.assertTrue(solve_ctr_nonce_reuse()["verified"])
        self.assertTrue(verify_ctr_negative_control()["negative_control_passed"])

        self.assertTrue(solve_2des_mitm()["verified"])
        self.assertTrue(verify_2des_mitm_negative_control()["negative_control_passed"])

        fips_ct = aes128_encrypt_rounds(
            bytes.fromhex("00112233445566778899aabbccddeeff"),
            bytes.fromhex("000102030405060708090a0b0c0d0e0f"),
            rounds=10,
        )
        self.assertEqual(fips_ct.hex(), "69c4e0d86a7b0430d8cdb78070b4c55a")
        self.assertTrue(solve_aes128_reduced_square()["verified"])
        self.assertTrue(verify_aes128_full_round_negative_control()["negative_control_passed"])

    def test_f8_asymmetric_and_dlp_solvers_and_negative_controls(self) -> None:
        self.assertTrue(solve_rsa_common_modulus()["verified"])
        self.assertTrue(verify_rsa_common_modulus_negative_control()["negative_control_passed"])

        self.assertTrue(solve_rsa_fermat()["verified"])
        self.assertTrue(solve_rsa_pollard_p1_and_rho()["verified"])
        self.assertTrue(verify_rsa_factorization_negative_control()["negative_control_passed"])

        self.assertTrue(solve_dh_pohlig_hellman()["verified"])
        self.assertTrue(solve_dlp_bsgs()["verified"])
        self.assertTrue(verify_dh_dlp_negative_control()["negative_control_passed"])

        self.assertTrue(solve_dsa_elgamal_nonce_reuse()["verified"])
        self.assertTrue(verify_dsa_elgamal_negative_control()["negative_control_passed"])

    def test_f9_hash_mac_pq_solvers_and_negative_controls(self) -> None:
        self.assertTrue(solve_truncated_hash_floyd_collision()["verified"])
        self.assertTrue(verify_hash_collision_negative_control()["negative_control_passed"])

        self.assertTrue(solve_cbc_mac_forgery()["verified"])
        self.assertTrue(verify_cbc_mac_negative_control()["negative_control_passed"])

        self.assertTrue(solve_merkle_hellman_lll()["verified"])
        self.assertTrue(verify_knapsack_and_pq_negative_control()["negative_control_passed"])

    def test_master_suite_evidence_sha256_complexity_and_zero_em_dashes(self) -> None:
        rep = run_all_missing_family_solvers_suite()
        self.assertEqual(rep["contract"], "zoe-kloster-all-family-solvers/v1")
        self.assertTrue(rep["all_verified"])
        self.assertEqual(rep["constitution"]["cloud_tokens_used"], 0)
        self.assertEqual(rep["constitution"]["external_actions"], 0)
        self.assertFalse(rep["constitution"]["sentience_claimed"])
        self.assertTrue(rep["constitution"]["offline_and_100pct_legal"])
        self.assertTrue(rep["constitution"]["negative_controls_verified"])
        self.assertTrue(rep["constitution"]["theorem13_stopping_integrated"])

        sha_actual = rep["evidence_sha256"]
        payload_no_sha = {k: v for k, v in rep.items() if k != "evidence_sha256"}
        sha_expected = hashlib.sha256(json.dumps(payload_no_sha, sort_keys=True).encode("utf-8")).hexdigest()
        self.assertEqual(sha_actual, sha_expected)

        m2_py_files = [
            ROOT / "guiai-lab/guiai/gem/kloster_impossibility_bounds.py",
            ROOT / "guiai-lab/guiai/gem/kloster_solvers_classical_stream.py",
            ROOT / "guiai-lab/guiai/gem/kloster_solvers_block_pk_pq.py",
            ROOT / "scripts/verify_kloster_all_family_solvers.py",
            ROOT / "components/Zoe-Autonomy/tests/test_kloster_all_family_solvers.py",
        ]
        for fp in m2_py_files:
            src = fp.read_text(encoding="utf-8")
            self.assertEqual(src.count("\u2014"), 0, f"Em dash found in {fp}")
            el = analyze_python_source(src, fp.name)
            self.assertLess(el["max_cc"], 50, f"High CC in {fp}: {el}")
            self.assertGreaterEqual(el["mi_score"], 40.0, f"Low MI in {fp}: {el}")

    def test_r2_alphabet_size_and_floyd_boundary_regressions(self) -> None:
        for bad_alpha in (0, 1):
            with self.assertRaises(ValueError):
                evaluate_round_diffusion_cliff([0, 1], alphabet_size=bad_alpha)
            with self.assertRaises(ValueError):
                evaluate_shannon_otp_secrecy([b"abc"], alphabet_size=bad_alpha)
            with self.assertRaises(ValueError):
                map_round_cliff_curve({1: [0, 1]}, alphabet_size=bad_alpha)

        f0 = solve_truncated_hash_floyd_collision({"bits": 0})
        self.assertEqual(f0["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertFalse(f0["verified"])
        self.assertIsNone(f0["recovered"])

        fc = solve_truncated_hash_floyd_collision({"bits": 24, "prefix": b"custom-domain:"})
        self.assertEqual(fc["status"], STATUS_SOLVED)
        self.assertTrue(fc["verified"])
        m1 = bytes.fromhex(fc["recovered"]["m1_hex"])
        m2 = bytes.fromhex(fc["recovered"]["m2_hex"])
        self.assertNotEqual(m1, m2)
        self.assertEqual(
            hashlib.sha256(b"custom-domain:" + m1).digest()[:3],
            hashlib.sha256(b"custom-domain:" + m2).digest()[:3],
        )

    def test_r2_merkle_hellman_exact_int_lll_regressions(self) -> None:
        empty_res = solve_merkle_hellman_lll({"public_weights": [], "subset_sum": 0})
        self.assertEqual(empty_res["status"], STATUS_REFUSED_IMPOSSIBLE)

        for n in (16, 20, 32):
            for seed in range(3):
                rng = random.Random(1000 * n + seed)
                w, running = [], 0
                for i in range(n):
                    val = running + rng.randint(1 << (2 * i + 10), 1 << (2 * i + 12))
                    w.append(val)
                    running += val
                q = int(sp.nextprime(running * 4 + 1))
                r_mult = int(sp.nextprime(q // 3 + seed * 17))
                a = [(r_mult * wi) % q for wi in w]
                bits = [rng.randint(0, 1) for _ in range(n)]
                bits[0] = 1
                s_sum = sum(b * ai for b, ai in zip(bits, a))
                res = solve_merkle_hellman_lll({"public_weights": a, "subset_sum": s_sum, "expected_bits": bits})
                self.assertEqual(res["status"], STATUS_SOLVED)
                self.assertTrue(res["verified"])

        a_eq = [10000000, 20000000, 40000000, 70000000]
        res_eq = solve_merkle_hellman_lll({"public_weights": a_eq, "subset_sum": 70000000})
        self.assertEqual(res_eq["status"], STATUS_SOLVED)
        self.assertTrue(res_eq["verified"])

    def test_r2_aes_square_2des_and_rsa_cm_regressions(self) -> None:
        key = hashlib.sha256(b"aes-r2-regression").digest()[:16]
        self.assertEqual(solve_aes128_reduced_square({"key": key, "rounds": 2})["status"], STATUS_REFUSED_IMPOSSIBLE)
        r3 = solve_aes128_reduced_square({"key": key, "rounds": 3})
        self.assertEqual(r3["status"], STATUS_DISTINGUISHED)
        self.assertTrue(r3["verified"])
        r4 = solve_aes128_reduced_square({"key": key, "rounds": 4})
        self.assertEqual(r4["status"], STATUS_SOLVED)
        self.assertTrue(r4["verified"])
        for rnd in (5, 8, 10, 12):
            rr = solve_aes128_reduced_square({"key": key, "rounds": rnd})
            self.assertEqual(rr["status"], STATUS_ABSTAIN)
            self.assertTrue(rr["negative_control_passed"])

        pref1, pref2 = b"ZOE1K", b"ZOE2K"
        k1 = pref1 + (0x14B92).to_bytes(3, "big")
        k2 = pref2 + (0x1A31E).to_bytes(3, "big")
        p1, p2 = b"2DESMITM", b"PAIR_TWO"
        c1 = DES.new(k2, DES.MODE_ECB).encrypt(DES.new(k1, DES.MODE_ECB).encrypt(p1))
        c2 = DES.new(k2, DES.MODE_ECB).encrypt(DES.new(k1, DES.MODE_ECB).encrypt(p2))
        r17 = solve_2des_mitm({"p1": p1, "c1": c1, "p2": p2, "c2": c2, "prefix1": pref1, "prefix2": pref2, "keyspace_bits": 17, "expected_keys": (k1, k2)})
        self.assertEqual(r17["status"], STATUS_SOLVED)
        self.assertTrue(r17["verified"])
        r18_bad = solve_2des_mitm({"p1": p1, "c1": c1, "p2": p2, "c2": c2, "prefix1": b"ZOE1K1", "prefix2": b"ZOE2K2", "keyspace_bits": 18})
        self.assertEqual(r18_bad["status"], STATUS_REFUSED_IMPOSSIBLE)

        p_r, q_r = int(sp.nextprime(100003)), int(sp.nextprime(200003))
        n_r = p_r * q_r
        m_r = 7 * p_r
        e1, e2 = 17, 65537
        res_cm = solve_rsa_common_modulus({"n": n_r, "e1": e1, "e2": e2, "c1": pow(m_r, e1, n_r), "c2": pow(m_r, e2, n_r), "expected_m": m_r})
        self.assertEqual(res_cm["status"], STATUS_SOLVED)
        self.assertTrue(res_cm["verified"])
        self.assertEqual(res_cm["recovered"]["m"], m_r)
        res_sq = solve_rsa_common_modulus({"n": p_r * p_r, "e1": e1, "e2": e2, "c1": p_r, "c2": 3})
        self.assertEqual(res_sq["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(res_sq["recovered"])

    def test_r2_playfair_caesar_salsa_and_hill3x3_regressions(self) -> None:
        prose = (
            _DEFAULT_PROSE
            + " HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE "
            + "WHICH ELIMINATES SINGLE LETTER FREQUENCY SIGNATURES YET REMAINS VULNERABLE TO DIGRAPH AND QUADGRAM SEARCH"
        )
        for kw in ("KLOSTERZOE", "SECRET", "ALPHA", "CRYPTO", "MONARCHY"):
            sq = _build_playfair_square(kw)
            pt25 = _playfair_prep_plaintext(prose)
            ct25 = _playfair_crypt_indices(pt25, sq, enc=True)
            ct_s = "".join(_PLAYFAIR_ALPHA[i] for i in ct25)
            pt_s = "".join(_PLAYFAIR_ALPHA[i] for i in pt25)
            rp = solve_playfair({"ciphertext": ct_s, "chains": 64, "steps": 3500, "seed": 123, "expected_plaintext": pt_s})
            self.assertEqual(rp["status"], STATUS_SOLVED, f"Failed keyword {kw}")
            self.assertTrue(rp["verified"], f"Unverified keyword {kw}")

        rng_pf = random.Random(42)
        chars = list(_PLAYFAIR_ALPHA)
        short_pf = "".join(a + rng_pf.choice([c for c in chars if c != a]) for a in (rng_pf.choice(chars) for _ in range(40)))
        self.assertEqual(solve_playfair({"ciphertext": short_pf})["status"], STATUS_ABSTAIN)

        for length in (30, 50):
            for s in range(5):
                rnd_az = _uniform_az_text(length, seed=6000 + 100 * length + s)
                self.assertEqual(solve_caesar_affine({"ciphertext": rnd_az, "mode": "affine"})["status"], STATUS_ABSTAIN)
        self.assertEqual(solve_caesar_affine({"ciphertext": "A" * 50, "mode": "affine"})["status"], STATUS_ABSTAIN)

        eng_short = _clean_az(_DEFAULT_PROSE)[:35]
        r_eng = solve_caesar_affine({"ciphertext": _affine_encrypt(eng_short, 5, 8), "mode": "affine", "expected_key": {"a": 5, "b": 8}})
        self.assertEqual(r_eng["status"], STATUS_SOLVED)
        self.assertTrue(r_eng["verified"])

        s2 = solve_reduced_chacha_salsa({"cipher": "salsa20", "mode": "reduced_round_differential", "rounds": 2})
        self.assertEqual(s2["status"], STATUS_DISTINGUISHED)
        self.assertTrue(s2["verified"])
        s20 = solve_reduced_chacha_salsa({"cipher": "salsa20", "mode": "reduced_round_differential", "rounds": 20})
        self.assertEqual(s20["status"], STATUS_ABSTAIN)
        self.assertTrue(s20["negative_control_passed"])

        cs_suite = run_classical_stream_solvers_suite()
        self.assertTrue(cs_suite["results"]["hill_3x3"]["negative_control_passed"])
        self.assertTrue(cs_suite["checks"]["hill_3x3_negative_control_passed"])

    def test_dh_pohlig_hellman_omitted_factors_and_non_smooth_refusal(self) -> None:
        # Smooth prime without pre-supplied factors
        p_sm, g_sm = 2311, 3
        x_true, y_true = 123, 456
        res_sm = solve_dh_pohlig_hellman({
            "p": p_sm,
            "g": g_sm,
            "pub_a": pow(g_sm, x_true, p_sm),
            "pub_b": pow(g_sm, y_true, p_sm),
        })
        self.assertEqual(res_sm["status"], STATUS_SOLVED)
        self.assertTrue(res_sm["verified"])
        self.assertEqual(res_sm["recovered"]["recovered_x"], x_true)
        self.assertEqual(res_sm["recovered"]["shared_secret"], pow(g_sm, x_true * y_true, p_sm))

        # Non-primitive generator (order 11 inside Z_23^*) without factors
        res_sub = solve_dh_pohlig_hellman({
            "p": 23,
            "g": 4,
            "pub_a": pow(4, 7, 23),
            "pub_b": pow(4, 9, 23),
        })
        self.assertEqual(res_sub["status"], STATUS_SOLVED)
        self.assertTrue(res_sub["verified"])
        self.assertEqual(res_sub["recovered"]["recovered_x"], 7)

        # Smooth limit smaller than largest factor (11 > 5) must refuse
        res_lim = solve_dh_pohlig_hellman({
            "p": p_sm,
            "g": g_sm,
            "pub_a": pow(g_sm, x_true, p_sm),
            "pub_b": pow(g_sm, y_true, p_sm),
            "smooth_limit": 5,
        })
        self.assertEqual(res_lim["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(res_lim["recovered"])

        # Non-smooth large prime without factors must refuse cleanly
        p_ns = 52 * ((1 << 61) - 1) + 1
        res_ns = solve_dh_pohlig_hellman({
            "p": p_ns,
            "g": 2,
            "pub_a": pow(2, 12345, p_ns),
            "pub_b": pow(2, 67890, p_ns),
        })
        self.assertEqual(res_ns["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(res_ns["recovered"])

        # Invalid parameters and out-of-subgroup target must refuse
        for bad_inst in (
            {"p": 2, "g": 1, "pub_a": 1, "pub_b": 1},
            {"p": 23, "g": 4, "pub_a": 5, "pub_b": 4},
        ):
            res_bad = solve_dh_pohlig_hellman(bad_inst)
            self.assertEqual(res_bad["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res_bad["recovered"])


if __name__ == "__main__":
    unittest.main()
