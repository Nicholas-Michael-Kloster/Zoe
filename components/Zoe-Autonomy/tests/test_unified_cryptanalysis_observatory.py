"""Unit tests for Milestone M3 (F11) Unified Taxonomy & Automated Family Router."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "guiai-lab"))
sys.path.insert(0, str(ROOT / "components/Zoe-Autonomy/src"))

from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.kloster_impossibility_bounds import (
    STATUS_ABSTAIN,
    STATUS_REFUSED_HARD,
    STATUS_REFUSED_IMPOSSIBLE,
)
from guiai.gem.kloster_solvers_classical_stream import (
    _DEFAULT_PROSE,
    _PLAYFAIR_ALPHA,
    STATUS_DISTINGUISHED,
    STATUS_SOLVED,
    _affine_encrypt,
    _build_playfair_square,
    _clean_az,
    _columnar_encrypt,
    _playfair_crypt_indices,
    _playfair_prep_plaintext,
    _rail_encrypt,
    _uniform_az_text,
)
from guiai.gem.kloster_unified_observatory import (
    CANONICAL_BOUNDARY_TYPES,
    CANONICAL_MAJOR_CATEGORIES,
    CONTRACT,
    EQUATION_AUTHOR,
    EQUATION_DATE,
    TAXONOMY_REGISTRY,
    classify_family,
    route_and_solve,
    run_unified_cryptanalysis_observatory,
)
from guiai.gem.presentation.ledger import find_hygiene_violations

_REFUSALS = (STATUS_ABSTAIN, STATUS_REFUSED_IMPOSSIBLE, STATUS_REFUSED_HARD)


class TestUnifiedCryptanalysisObservatory(unittest.TestCase):
    def test_taxonomy_registry_completeness_and_schema(self) -> None:
        required_fields = {
            "major_category",
            "ring_or_origin",
            "challenge_ids",
            "weak_attack_modes",
            "solver_entrypoint",
            "impossibility_boundary_type",
            "negative_control_entrypoint",
            "sound_refusal_mode",
        }
        seen_cats = set()
        seen_bounds = set()
        seen_cids = set()
        seen_mids = set()
        for fam, meta in TAXONOMY_REGISTRY.items():
            self.assertEqual(set(meta.keys()), required_fields, f"Bad schema on {fam}")
            self.assertIn(meta["major_category"], CANONICAL_MAJOR_CATEGORIES)
            self.assertIn(meta["impossibility_boundary_type"], CANONICAL_BOUNDARY_TYPES)
            self.assertTrue(meta["weak_attack_modes"])
            self.assertIn(":", meta["solver_entrypoint"])
            self.assertIn(":", meta["negative_control_entrypoint"])
            seen_cats.add(meta["major_category"])
            seen_bounds.add(meta["impossibility_boundary_type"])
            for cid in meta["challenge_ids"]:
                if cid.startswith("C") and cid[1:].isdigit():
                    seen_cids.add(cid)
                else:
                    seen_mids.add(cid)

        self.assertEqual(seen_cats, set(CANONICAL_MAJOR_CATEGORIES))
        self.assertEqual(seen_bounds, set(CANONICAL_BOUNDARY_TYPES))
        self.assertEqual(len(TAXONOMY_REGISTRY), 38)
        self.assertEqual(seen_cids, {f"C{i}" for i in range(1, 34)})
        self.assertEqual(seen_mids, {"M1-R1", "M2-F5", "M2-F6", "M2-F7", "M2-F8", "M2-F9", "M2-F10"})

    def test_classify_family_explicit_broad_and_invalid(self) -> None:
        self.assertEqual(classify_family({"family": "KLOSTER-ARX-SPN-128"}), "experimental_kloster_arx_spn_128")
        self.assertEqual(classify_family({"scheme": "ml-kem"}), "pq_lwe_lattice")
        self.assertEqual(classify_family({"cipher": "OTP"}), "stream_otp_venona")
        self.assertEqual(classify_family({"challenge_id": "C31"}), "block_des_biham_shamir")
        self.assertEqual(classify_family({"family": "block_mode", "rounds": 4}), "block_aes128_square")
        self.assertEqual(classify_family({"family": "block_mode", "duplicate_ct": b"A" * 32}), "block_ecb_oracle")
        self.assertEqual(classify_family({"family": "asymmetric_rsa", "n": 143, "e1": 7, "e2": 11}), "asymmetric_rsa_common_modulus")
        self.assertEqual(classify_family({"family": "asymmetric_rsa", "n": 3233}), "asymmetric_rsa_factorization")
        self.assertEqual(classify_family({"family": "asymmetric_dlp", "r1": 2, "s1": 3}), "asymmetric_dsa_elgamal")
        self.assertEqual(classify_family({"family": "asymmetric_dlp", "p": 23, "g": 5}), "asymmetric_dh_dlp")
        self.assertEqual(classify_family({"family": "hash_mac_pq", "public_weights": [2, 5]}), "pq_merkle_hellman_knapsack")
        self.assertEqual(classify_family({"family": "hash_mac_pq", "m1": b"a", "m2": b"b"}), "mac_cbc_splicing")

        for bad in (None, [], {}, {"unrecognized": 42}, {"ciphertext": "123"}):
            with self.assertRaises(ValueError):
                classify_family(bad)  # type: ignore[arg-type]

    def test_classify_family_blind_observables(self) -> None:
        prose = _clean_az(_DEFAULT_PROSE)
        pf_prose = prose + "HISTORIANS OF CLASSICAL CRYPTOGRAPHY NOTE THAT PLAYFAIR ENCRYPTS DIGRAPHS USING A FIVE BY FIVE KEY SQUARE"
        pf_sq = _build_playfair_square("KLOSTERZOE")
        pf_ct = "".join(_PLAYFAIR_ALPHA[i] for i in _playfair_crypt_indices(_playfair_prep_plaintext(pf_prose), pf_sq, enc=True))
        vig_ct = "".join(chr(65 + (ord(c) - 65 + ord("KLOSTER"[i % 7]) - 65) % 26) for i, c in enumerate(prose))

        cases = [
            ({"ciphertext": _affine_encrypt(prose, 7, 11)}, "classical_caesar_affine"),
            ({"ciphertext": _rail_encrypt(prose, 5)}, "classical_rail_fence"),
            ({"ciphertext": _columnar_encrypt(prose[:248], [3, 0, 4, 1, 2])}, "classical_columnar"),
            ({"ciphertext": pf_ct}, "classical_playfair"),
            ({"ciphertext": vig_ct}, "classical_vigenere"),
            ({"ciphertext": _uniform_az_text(220, seed=777)}, "stream_otp_venona"),
            ({"ciphertext": (b"BLOCK_0123456789" * 3).hex()}, "block_ecb_oracle"),
            ({"c1": b"1111", "c2": b"2222", "known_p1": b"aaaa", "nonce": b"nnnn"}, "block_ctr_nonce_reuse"),
            ({"c1": b"1111", "c2": b"2222", "known_p1": b"aaaa"}, "stream_rc4"),
            ({"outputs": list(range(624))}, "prng_mt19937"),
            ({"outputs": [1, 2, 3, 4, 5, 6]}, "prng_lcg"),
            ({"bits": [0, 1, 0, 1, 1, 0]}, "stream_lfsr_bm"),
            ({"bits": 24}, "hash_truncated_collision"),
            ({"n": 143, "e1": 7, "e2": 11, "c1": 2, "c2": 3}, "asymmetric_rsa_common_modulus"),
            ({"n": 3233}, "asymmetric_rsa_factorization"),
            ({"p": 23, "g": 5, "pub_a": 8}, "asymmetric_dh_dlp"),
            ({"q": 11, "r1": 2, "s1": 3, "r2": 2, "s2": 5, "curve": "secp256k1"}, "asymmetric_ecdsa_secp256k1"),
            ({"q": 11, "r1": 2, "s1": 3, "r2": 2, "s2": 5}, "asymmetric_dsa_elgamal"),
            ({"p1": b"a", "c1": b"b", "p2": b"c", "c2": b"d"}, "block_2des_mitm"),
            ({"m1": b"a", "m2": b"b", "t1": b"c"}, "mac_cbc_splicing"),
            ({"public_weights": [10, 21, 45], "subset_sum": 55}, "pq_merkle_hellman_knapsack"),
            ({"A": [[1]], "b": [2], "q": 97}, "pq_lwe_lattice"),
            ({"key": b"0" * 16, "rounds": 4}, "block_aes128_square"),
            ({"key": b"0" * 16, "rounds": 1, "nonce": b"0" * 12}, "experimental_kloster_arx_spn_128"),
        ]
        for ch, expected in cases:
            self.assertEqual(classify_family(ch), expected, f"Failed blind classify for {expected}")

    def test_route_and_solve_positive_and_ring_adapters(self) -> None:
        m1_1rd = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 1})
        self.assertEqual(m1_1rd["status"], STATUS_SOLVED)
        self.assertEqual(m1_1rd["recovered"]["queries_used"], 49)
        self.assertTrue(m1_1rd["verified"])
        self.assertTrue(m1_1rd["negative_control_verified"])
        self.assertTrue(m1_1rd["constitution"]["experimental_only"])
        self.assertFalse(m1_1rd["constitution"]["production_ready"])
        self.assertFalse(m1_1rd["constitution"]["unbreakable_claim"])

        m1_2rd = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "rounds": 2})
        self.assertEqual(m1_2rd["status"], STATUS_DISTINGUISHED)
        self.assertEqual(m1_2rd["theorem13_verdict"]["action"], "DECIDE_SIGNAL")
        self.assertTrue(m1_2rd["verified"])

        aes_4rd = route_and_solve({"family": "block_aes128_square", "rounds": 4})
        self.assertEqual(aes_4rd["status"], STATUS_SOLVED)
        self.assertTrue(aes_4rd["verified"])
        self.assertTrue(aes_4rd["negative_control_verified"])

        for cid in ("C5", "C27", "C28", "C31"):
            ring_res = route_and_solve({"challenge_id": cid, "zoe_root": str(ROOT)})
            self.assertEqual(ring_res["status"], STATUS_SOLVED, f"Failed ring adapter {cid}")
            self.assertTrue(ring_res["verified"])

    def test_route_and_solve_impossibility_negative_controls(self) -> None:
        sound_instances = [
            {"family": "stream_otp_venona", "pad_reused": False},
            {"family": "experimental_kloster_arx_spn_128", "rounds": 16},
            {"family": "block_aes128_square", "rounds": 10},
            {"family": "stream_chacha_salsa", "rounds": 20},
            {"family": "pq_lwe_lattice", "scheme": "ml-kem", "params": {"n": 256, "k": 3, "m": 768, "q": 3329, "eta": 2}},
            {"family": "pq_merkle_hellman_knapsack", "public_weights": [101 + i for i in range(16)], "subset_sum": 850},
            {"family": "hash_truncated_collision", "bits": 256, "max_bits": 32},
            {"family": "mac_cbc_splicing", "negative_control": True},
            {"family": "asymmetric_rsa_factorization", "negative_control": True},
            {"family": "asymmetric_dsa_elgamal", "negative_control": True},
        ]
        for ch in sound_instances:
            res = route_and_solve(ch)
            self.assertIn(res["status"], _REFUSALS, f"Sound instance did not refuse/abstain: {ch}")
            self.assertIsNone(res["recovered"])
            self.assertTrue(res["impossibility_boundary"]["impossible_or_hard"])
            self.assertTrue(res["negative_control_verified"])
            self.assertTrue(res["verified"])

    def test_aliases_broad_categories_and_short_caesar(self) -> None:
        self.assertEqual(classify_family({"cipher": "aes_ecb", "block_size": 16}), "block_ecb_oracle")
        self.assertEqual(classify_family({"cipher": "aes_reduced_square", "rounds": 3}), "block_aes128_square")
        self.assertEqual(classify_family({"scheme": "ml-kem-768"}), "pq_lwe_lattice")
        self.assertEqual(classify_family({"scheme": "ml-dsa-65"}), "pq_lwe_lattice")
        self.assertEqual(classify_family({"family": "mac", "cipher": "hmac_sha256"}), "mac_cbc_splicing")
        self.assertEqual(classify_family({"family": "dsa_nonce_reuse"}), "asymmetric_dsa_elgamal")
        self.assertEqual(classify_family({"family": "dsa_rfc6979"}), "asymmetric_dsa_elgamal")

        ctr_broad = route_and_solve({"family": "block", "cipher": "aes_ctr", "c1": b"1111", "c2": b"2222", "known_p1": b"aaaa"})
        self.assertEqual(ctr_broad["family"], "block_ctr_nonce_reuse")
        self.assertEqual(ctr_broad["status"], STATUS_SOLVED)

        caesar = route_and_solve({"family": "classical", "cipher": "caesar", "shift": 3, "ciphertext": "KHOORZRUOG"})
        self.assertEqual(caesar["status"], STATUS_SOLVED)
        self.assertEqual(caesar["recovered"]["b"], 3)
        self.assertEqual(caesar["recovered"]["plaintext"], "HELLOWORLD")

        aes3 = route_and_solve({"cipher": "aes_reduced_square", "rounds": 3})
        self.assertEqual(aes3["status"], STATUS_DISTINGUISHED)
        aes10 = route_and_solve({"family": "block", "cipher": "aes_128", "rounds": 10, "negative_control": True})
        self.assertIn(aes10["status"], _REFUSALS)
        self.assertIsNone(aes10["recovered"])

        speck_full = route_and_solve({"family": "arx", "cipher": "speck32_64", "rounds": 22, "negative_control": True})
        self.assertIn(speck_full["status"], _REFUSALS)
        self.assertIsNone(speck_full["recovered"])

        simon_full = route_and_solve({"cipher": "simon32_64", "rounds": 32})
        self.assertIn(simon_full["status"], _REFUSALS)
        self.assertIsNone(simon_full["recovered"])

        hmac_res = route_and_solve({"family": "mac", "cipher": "hmac_sha256", "m1": b"a", "m2": b"b"})
        self.assertIn(hmac_res["status"], _REFUSALS)
        self.assertIsNone(hmac_res["recovered"])

    def test_no_silent_demo_fallback_and_sound_preconditions(self) -> None:
        partial_payloads = [
            {"family": "block_ecb_oracle", "ciphertext": os.urandom(64)},
            {"m1": b"A" * 16, "m2": b"B" * 32, "t1": b"C" * 16},
            {"p": 47, "g": 5, "pub_a": 19},
            {"family": "classical_hill", "ciphertext": "XYZABC"},
            {"family": "stream_rc4", "mode": "second_byte_bias"},
            {"family": "stream_chacha_salsa", "mode": "nonce_reuse"},
            {"family": "stream_otp_venona", "ciphertexts": []},
            {"family": "block_ctr_nonce_reuse", "c1": b"1234", "c2": b"5678", "known_p1": b"abcd", "nonce1": b"N1", "nonce2": b"N2"},
            {"family": "stream", "cipher": "chacha20", "mode": "nonce_reuse", "c1": b"1234", "c2": b"5678", "known_p1": b"abcd", "nonce1": b"N1", "nonce2": b"N2"},
            {"q": 1000000007, "r1": 111, "s1": 222, "z1": 333, "r2": 444, "s2": 555, "z2": 666, "curve": "secp256k1"},
            {"family": "asymmetric_dsa_elgamal", "q": 101, "r1": 11, "s1": 22, "h1": 33, "r2": 44, "s2": 55, "h2": 66},
        ]
        for ch in partial_payloads:
            res = route_and_solve(ch)
            self.assertIn(res["status"], _REFUSALS, f"Unexpected non-refusal on {ch}")
            self.assertIsNone(res["recovered"])
            self.assertTrue(res["impossibility_boundary"]["impossible_or_hard"])

        ecb_dup = route_and_solve({"family": "block_ecb_oracle", "ciphertext": b"REPEATED_16_BYTE" * 3})
        self.assertEqual(ecb_dup["status"], STATUS_DISTINGUISHED)
        self.assertTrue(ecb_dup["recovered"]["duplicate_blocks_detected"])

        rc4_blind = route_and_solve({"c1": b"aaaa", "c2": b"bbbb", "known_p1": b"pppp"})
        self.assertEqual(rc4_blind["family"], "stream_rc4")
        self.assertEqual(rc4_blind["status"], STATUS_SOLVED)

        cc_reuse = route_and_solve({"family": "stream", "cipher": "chacha20", "mode": "nonce_reuse", "c1": b"1234", "c2": b"5678", "known_p1": b"abcd"})
        self.assertEqual(cc_reuse["status"], STATUS_SOLVED)

        # DSA shared 'r' normalization
        q, k, x, h1, h2 = 1000000007, 424242, 777777, 12345, 67890
        r = 987654
        k_inv = pow(k, -1, q)
        s1 = (k_inv * (h1 + x * r)) % q
        s2 = (k_inv * (h2 + x * r)) % q
        dsa_r = route_and_solve({"family": "dsa_nonce_reuse", "q": q, "r": r, "s1": s1, "h1": h1, "s2": s2, "h2": h2})
        self.assertEqual(dsa_r["status"], STATUS_SOLVED)
        self.assertEqual(dsa_r["recovered"]["recovered_x"], x)

    def test_ring_c26_and_overrides_and_hex_otp_classification(self) -> None:
        for cid in ("C1", "C4", "C13", "C26", "C32"):
            res = route_and_solve({"challenge_id": cid, "zoe_root": str(ROOT)})
            self.assertEqual(res["status"], STATUS_SOLVED, f"Ring override {cid} failed")
            self.assertTrue(res["verified"])

        c26_neg = route_and_solve({"challenge_id": "C26", "negative_control": True, "zoe_root": str(ROOT)})
        self.assertIn(c26_neg["status"], _REFUSALS)
        self.assertIsNone(c26_neg["recovered"])

        for _ in range(20):
            hex_ct = os.urandom(32).hex()
            fam = classify_family({"ciphertext": hex_ct})
            self.assertFalse(fam.startswith("classical_"), f"Random hex misclassified as {fam}")
            res = route_and_solve({"ciphertext": hex_ct})
            self.assertIn(res["status"], _REFUSALS)
            self.assertIsNone(res["recovered"])

        for length in (120, 150, 200):
            for seed in range(10000, 10050):
                fam = classify_family({"ciphertext": _uniform_az_text(length, seed=seed)})
                self.assertEqual(fam, "stream_otp_venona", f"OTP len={length} seed={seed} misclassified as {fam}")
        self.assertEqual(classify_family({"ciphertext": _uniform_az_text(150, seed=131313)}), "stream_otp_venona")

    def test_r3_non_byte_aligned_hash_m1r1_partial_guard_and_rc4_hardening(self) -> None:
        h20 = route_and_solve({"family": "hash", "attack": "truncated_hash_collision", "bits": 20})
        self.assertEqual(h20["status"], STATUS_SOLVED)
        self.assertTrue(h20["verified"])
        self.assertTrue(h20["negative_control_verified"])
        m1 = bytes.fromhex(h20["recovered"]["m1_hex"])
        m2 = bytes.fromhex(h20["recovered"]["m2_hex"])
        self.assertNotEqual(m1, m2)
        mask20 = (1 << 20) - 1
        d1 = int.from_bytes(hashlib.sha256(b"zoe-floyd:" + m1).digest()[:4], "big") & mask20
        d2 = int.from_bytes(hashlib.sha256(b"zoe-floyd:" + m2).digest()[:4], "big") & mask20
        self.assertEqual(d1, d2)
        self.assertEqual(h20["recovered"]["digest_bits"], f"{d1:020b}")

        h256 = route_and_solve({"family": "hash", "attack": "truncated_hash_collision", "bits": 256})
        self.assertEqual(h256["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(h256["recovered"])

        m1r1 = route_and_solve({"challenge_id": "M1-R1"})
        self.assertEqual(m1r1["family"], "experimental_kloster_arx_spn_128")
        self.assertEqual(m1r1["status"], STATUS_SOLVED)
        self.assertEqual(m1r1["recovered"]["queries_used"], 49)
        self.assertTrue(m1r1["verified"])

        m1r1_neg = route_and_solve({"challenge_id": "M1-R1", "negative_control": True})
        self.assertEqual(m1r1_neg["status"], STATUS_ABSTAIN)
        self.assertIsNone(m1r1_neg["recovered"])
        self.assertTrue(m1r1_neg["verified"])

        for cid in ("M2-F5", "M2-F6", "M2-F7", "M2-F8", "M2-F9", "M2-F10"):
            m2_res = route_and_solve({"challenge_id": cid})
            self.assertTrue(m2_res["verified"], f"Failed M2 pure challenge_id {cid}: {m2_res}")

        m1_partial = route_and_solve({"family": "KLOSTER-ARX-SPN-128", "ciphertext": b"deadbeef" * 2, "rounds": 1})
        self.assertEqual(m1_partial["status"], STATUS_ABSTAIN)
        self.assertIsNone(m1_partial["recovered"])
        self.assertTrue(m1_partial["impossibility_boundary"]["impossible_or_hard"])

        rc4_both = route_and_solve({"family": "stream_rc4", "mode": "both", "c1": b"aaaa", "c2": b"bbbb", "known_p1": b"pppp"})
        self.assertEqual(rc4_both["status"], STATUS_SOLVED)
        self.assertTrue(rc4_both["verified"])

        rc4_ba = route_and_solve({
            "family": "stream_rc4",
            "c1": b"aaaa",
            "c2": b"bbbb",
            "known_p1": b"pppp",
            "nonces": [bytearray(b"N1"), bytearray(b"N2")],
        })
        self.assertEqual(rc4_ba["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(rc4_ba["recovered"])

    def test_observatory_runner_curves_and_evidence_sha256(self) -> None:
        rep = run_unified_cryptanalysis_observatory(zoe_root=ROOT, include_rings_1_to_4=False)
        self.assertEqual(rep["contract"], CONTRACT)
        self.assertEqual(rep["equation_author"], EQUATION_AUTHOR)
        self.assertEqual(rep["equation_date"], EQUATION_DATE)
        self.assertTrue(rep["all_verified"])
        self.assertTrue(all(rep["checks"].values()))

        curves = rep["round_cliff_curves"]
        self.assertEqual(set(curves.keys()), {"kloster_arx_spn_128", "aes128_square", "chacha20_arx", "salsa20_arx"})
        self.assertEqual(curves["kloster_arx_spn_128"]["cliff_round"], 8)
        self.assertEqual(curves["aes128_square"]["cliff_round"], 5)
        for c_data in curves.values():
            for pt in c_data["points"]:
                for key in ("a_tau_above_uniform", "m2_unbiased", "m4_root", "z_kloster", "estimated_s_min", "theorem13_action"):
                    self.assertIn(key, pt)

        payload_no_sha = {k: v for k, v in rep.items() if k != "evidence_sha256"}
        expected_sha = hashlib.sha256(json.dumps(payload_no_sha, sort_keys=True).encode("utf-8")).hexdigest()
        self.assertEqual(rep["evidence_sha256"], expected_sha)

    def test_complexity_hygiene_and_zero_em_dashes(self) -> None:
        py_files = [
            ROOT / "guiai-lab/guiai/gem/kloster_unified_observatory.py",
            ROOT / "scripts/verify_unified_cryptanalysis_observatory.py",
            ROOT / "components/Zoe-Autonomy/tests/test_unified_cryptanalysis_observatory.py",
        ]
        text_files = py_files + [
            ROOT / "docs/UNIFIED-CRYPTANALYSIS-TAXONOMY.md",
            ROOT / "evidence/kloster-cryptanalysis-expansion/unified-observatory-report.json",
        ]
        for fp in py_files:
            src = fp.read_text(encoding="utf-8")
            el = analyze_python_source(src, fp.name)
            self.assertLess(el["max_cc"], 50, f"High CC in {fp}: {el}")
            self.assertGreaterEqual(el["mi_score"], 40.0, f"Low MI in {fp}: {el}")
        for fp in text_files:
            self.assertTrue(fp.exists(), f"Missing deliverable: {fp}")
            txt = fp.read_text(encoding="utf-8")
            self.assertEqual(txt.count("\u2014"), 0, f"Em dash U+2014 found in {fp}")
            self.assertEqual(find_hygiene_violations(txt), [], f"Hygiene violation in {fp}")

    def test_blind_dh_caller_vigenere_and_lfsr_bm_routing_and_abstention(self) -> None:
        # 1. Blind DH without factors + non-smooth refusal
        r_dh = route_and_solve({"p": 2311, "g": 3, "pub_a": pow(3, 123, 2311), "pub_b": pow(3, 456, 2311)})
        self.assertEqual(r_dh["family"], "asymmetric_dh_dlp")
        self.assertEqual(r_dh["status"], STATUS_SOLVED)
        self.assertEqual(r_dh["recovered"]["recovered_x"], 123)
        self.assertTrue(r_dh["verified"])

        p_ns = 52 * ((1 << 61) - 1) + 1
        r_dh_ns = route_and_solve({"p": p_ns, "g": 2, "pub_a": pow(2, 12345, p_ns), "pub_b": pow(2, 67890, p_ns)})
        self.assertEqual(r_dh_ns["status"], STATUS_REFUSED_IMPOSSIBLE)
        self.assertIsNone(r_dh_ns["recovered"])

        # 2. Caller-supplied Vigenere (blind, explicit, C2+payload) vs flat/random/short abstention
        prose = _clean_az(_DEFAULT_PROSE)
        vig_ct = "".join(chr(65 + (ord(c) - 65 + ord("KLOSTER"[i % 7]) - 65) % 26) for i, c in enumerate(prose))
        for vig_ch in ({"ciphertext": vig_ct}, {"family": "vigenere", "ciphertext": vig_ct}, {"challenge_id": "C2", "ciphertext": vig_ct}):
            r_vig = route_and_solve(vig_ch)
            self.assertEqual(r_vig["family"], "classical_vigenere")
            self.assertEqual(r_vig["status"], STATUS_SOLVED)
            self.assertEqual(r_vig["recovered"]["key"], "KLOSTER")
            self.assertEqual(r_vig["recovered"]["plaintext"], prose)
            self.assertTrue(r_vig["verified"])

        for bad_vig in (
            {"family": "classical_vigenere", "ciphertext": "A" * 200},
            {"family": "classical_vigenere", "ciphertext": "SHORT"},
            {"family": "classical_vigenere", "ciphertext": _uniform_az_text(220, seed=9090)},
            {"challenge_id": "C2", "bogus_field": 123},
        ):
            r_vbad = route_and_solve(bad_vig)
            self.assertIn(r_vbad["status"], _REFUSALS)
            self.assertIsNone(r_vbad["recovered"])

        # Pure selector C2 still works intact
        r_c2 = route_and_solve({"challenge_id": "C2"})
        self.assertEqual(r_c2["status"], STATUS_SOLVED)
        self.assertTrue(r_c2["verified"])
        self.assertIn("vigenere", r_c2["recovered"]["challenge"])

        # 3. Caller-supplied LFSR Berlekamp-Massey (blind, C5+payload) vs invalid/short/CSPRNG abstention
        bits = [1, 0, 1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 0, 1, 0, 1]
        for _ in range(40):
            bits.append(bits[-16] ^ bits[-14] ^ bits[-13] ^ bits[-11])
        for lfsr_ch in ({"bits": bits}, {"challenge_id": "C5", "bits": bits}):
            r_lfsr = route_and_solve(lfsr_ch)
            self.assertEqual(r_lfsr["family"], "stream_lfsr_bm")
            self.assertEqual(r_lfsr["status"], STATUS_SOLVED)
            self.assertEqual(r_lfsr["recovered"]["recovered_lfsr_degree"], 16)
            self.assertEqual(r_lfsr["recovered"]["recovered_taps"], [11, 13, 14, 16])
            self.assertTrue(r_lfsr["verified"])

        csprng_bits = [(b >> bi) & 1 for blk in range(4) for b in hashlib.sha256(f"unit-ctrl-{blk}".encode()).digest() for bi in range(8)]
        for bad_lfsr in (
            {"family": "stream_lfsr_bm", "bits": []},
            {"bits": [1, 0, 1, 1]},
            {"bits": [0] * 32},
            {"bits": [1, 0, 2, 1, 0, 1, 0, 1]},
            {"bits": bits[:32]},
            {"bits": csprng_bits},
            {"challenge_id": "C5", "bogus_field": 123},
        ):
            r_lbad = route_and_solve(bad_lfsr)
            self.assertIn(r_lbad["status"], _REFUSALS)
            self.assertIsNone(r_lbad["recovered"])

        # Pure selector C5 still works intact
        r_c5 = route_and_solve({"challenge_id": "C5"})
        self.assertEqual(r_c5["status"], STATUS_SOLVED)
        self.assertTrue(r_c5["verified"])
