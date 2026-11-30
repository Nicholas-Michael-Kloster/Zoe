"""Unit tests for KLOSTER-ARX-SPN-128 Experimental Cipher (Milestone M1 / R1)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "guiai-lab"))

from guiai.gem.kloster_experimental_cipher import (
    CIPHER_NAME,
    CONTRACT,
    DEFAULT_FULL_ROUNDS,
    INV_SBOX,
    SBOX,
    attack_1round_key_recovery,
    audit_sbox,
    decrypt,
    decrypt_block,
    encrypt,
    encrypt_block,
    invert_round_key_to_master,
    key_schedule,
    run_experimental_cipher_suite,
    run_self_attack_probes,
    run_statistical_diagnostics,
)
from guiai.gem.presentation.ledger import find_hygiene_violations


class TestKlosterExperimentalCipher(unittest.TestCase):
    """Behavior and boundary tests for KLOSTER-ARX-SPN-128."""

    def test_sbox_algebraic_properties(self) -> None:
        audit = audit_sbox()
        self.assertTrue(audit["verified"])
        self.assertTrue(audit["bijective"])
        self.assertEqual(len(set(SBOX)), 256)
        self.assertEqual(audit["ddt_max"], 4)
        self.assertEqual(audit["wht_max_abs"], 32)
        self.assertEqual(audit["nonlinearity"], 112)
        self.assertEqual(audit["fixed_points"], 0)
        self.assertEqual(audit["opposite_fixed_points"], 0)
        self.assertTrue(all(INV_SBOX[SBOX[x]] == x for x in range(256)))

    def test_block_bijection_vectors_and_validation(self) -> None:
        key = bytes.fromhex("00112233445566778899aabbccddeeff")
        pt = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        self.assertEqual(CIPHER_NAME, "KLOSTER-ARX-SPN-128")
        self.assertEqual(DEFAULT_FULL_ROUNDS, 16)
        self.assertEqual(
            encrypt_block(pt, key, rounds=16).hex(),
            "f1aba6954d859ab7b0d18e2b5f730997",
        )
        self.assertEqual(
            encrypt_block(pt, key, rounds=1).hex(),
            "e3d0f924e0059352b236542fde92198e",
        )
        for rd in (1, 2, 3, 4, 8, 12, 16):
            ct = encrypt_block(pt, key, rounds=rd)
            self.assertEqual(len(ct), 16)
            self.assertEqual(decrypt_block(ct, key, rounds=rd), pt)
            rks = key_schedule(key, rounds=rd)
            self.assertEqual(len(set(rks)), rd + 1)
            self.assertEqual(invert_round_key_to_master(rks[-1], rd), key)

        with self.assertRaises(ValueError):
            encrypt_block(b"short", key)
        with self.assertRaises(ValueError):
            encrypt_block(pt, b"short_key")
        with self.assertRaises(ValueError):
            encrypt_block(pt, key, rounds=0)

    def test_aead_roundtrip_and_negative_controls(self) -> None:
        rng = np.random.default_rng(4242)
        key = rng.bytes(16)
        for nonce_len in (8, 12, 16):
            nonce = rng.bytes(nonce_len)
            for msg_len in (0, 1, 15, 16, 17, 256):
                msg = rng.bytes(msg_len)
                ct = encrypt(msg, key, nonce, rounds=DEFAULT_FULL_ROUNDS)
                self.assertEqual(len(ct), msg_len + 32)
                self.assertEqual(decrypt(ct, key, nonce, rounds=DEFAULT_FULL_ROUNDS), msg)

        # Negative controls must all raise ValueError
        nonce12 = rng.bytes(12)
        sample_ct = encrypt(b"authentic payload", key, nonce12, rounds=16)
        bad_cases = [
            (bytes([sample_ct[0] ^ 1]) + sample_ct[1:], key, nonce12, 16),
            (sample_ct[:-1] + bytes([sample_ct[-1] ^ 1]), key, nonce12, 16),
            (sample_ct, bytes([key[0] ^ 1]) + key[1:], nonce12, 16),
            (sample_ct, key, bytes([nonce12[0] ^ 1]) + nonce12[1:], 16),
            (sample_ct, key, nonce12, 8),
            (sample_ct[:16], key, nonce12, 16),
        ]
        for ct_arg, k_arg, n_arg, r_arg in bad_cases:
            with self.assertRaises(ValueError):
                decrypt(ct_arg, k_arg, n_arg, rounds=r_arg)
        with self.assertRaises(ValueError):
            encrypt(b"x", key, b"")

    def test_statistical_diagnostics_diffusion_cliff(self) -> None:
        key = bytes.fromhex("00112233445566778899aabbccddeeff")
        diag = run_statistical_diagnostics(key, [1, 2, 3, 4, 8, 12, 16])
        self.assertTrue(diag["diffusion_cliff_detected"])
        per_rd = diag["per_round"]
        # Reduced round 1 shows severe non-uniformity and weak avalanche
        self.assertGreater(per_rd["1"]["m2_unbiased"], 0.9)
        self.assertEqual(per_rd["1"]["a_tau_above_uniform"], 1)
        self.assertLess(per_rd["1"]["sac_mean"], 0.15)
        # Full round 16 shows diffusion plateau and lower M_4^(1/4)
        self.assertLess(per_rd["16"]["m4_root"], per_rd["4"]["m4_root"])
        self.assertLess(per_rd["16"]["m2_unbiased"], 0.01)
        self.assertGreater(per_rd["16"]["diff_entropy_bits"], 7.5)
        self.assertGreater(per_rd["16"]["stream_entropy_bits"], 7.8)
        self.assertAlmostEqual(per_rd["16"]["sac_mean"], 0.5, delta=0.05)
        self.assertLess(per_rd["16"]["bic_max_abs_corr"], 0.35)
        self.assertAlmostEqual(per_rd["16"]["hamming_mean_bits"], 64.0, delta=6.0)

    def test_1round_key_recovery_across_multiple_seeds(self) -> None:
        for seed in (101, 2026, 7777):
            rng = np.random.default_rng(seed)
            master_key = rng.bytes(16)
            rks = key_schedule(master_key, rounds=1)
            base_pt = rng.bytes(16)
            rec = attack_1round_key_recovery(
                lambda pt, _k=master_key: encrypt_block(pt, _k, rounds=1),
                base_pt=base_pt,
            )
            self.assertEqual(rec["queries_used"], 49)
            self.assertEqual(rec["recovered_rk0_hex"], master_key.hex())
            self.assertEqual(rec["recovered_rk1_hex"], rks[1].hex())

    def test_self_attacks_and_theorem13_stopping(self) -> None:
        probes = run_self_attack_probes(seed=2026)
        self.assertTrue(probes["verified"])
        self.assertTrue(probes["truncated_diff_2round"]["probability_1_invariant_holds"])
        thm13 = probes["theorem13_round_distinguishers"]["per_round"]
        for rd in ("1", "2", "3", "4"):
            self.assertEqual(thm13[rd]["action"], "DECIDE_SIGNAL")
        self.assertEqual(thm13["16"]["action"], "ABSTAIN_INSUFFICIENT_EVIDENCE")

    def test_suite_disclaimers_sha256_hygiene_and_zero_em_dash(self) -> None:
        rep = run_experimental_cipher_suite()
        self.assertEqual(rep["contract"], CONTRACT)
        self.assertTrue(rep["all_verified"])

        const = rep["constitution"]
        self.assertEqual(const["cloud_tokens_used"], 0)
        self.assertEqual(const["external_actions"], 0)
        self.assertFalse(const["sentience_claimed"])
        self.assertTrue(const["offline_and_100pct_legal"])
        self.assertTrue(const["negative_controls_verified"])
        self.assertTrue(const["theorem13_stopping_integrated"])
        self.assertTrue(const["experimental_only"])
        self.assertFalse(const["production_ready"])
        self.assertFalse(const["independent_peer_review"])
        self.assertFalse(const["unbreakable_claim"])

        # Canonical evidence SHA-256 check
        payload_without_sha = {k: v for k, v in rep.items() if k != "evidence_sha256"}
        expected_sha = hashlib.sha256(
            json.dumps(payload_without_sha, sort_keys=True).encode("utf-8")
        ).hexdigest()
        self.assertEqual(rep["evidence_sha256"], expected_sha)

        # Spec disclaimer, attribution, hygiene, and zero U+2014 check across all 5 M1 files
        m1_files = [
            ROOT / "guiai-lab/guiai/gem/kloster_experimental_cipher.py",
            ROOT / "docs/KLOSTER-EXPERIMENTAL-CIPHER-SPEC.md",
            ROOT / "scripts/verify_kloster_experimental_cipher.py",
            ROOT / "evidence/kloster-cryptanalysis-expansion/kloster-experimental-cipher-report.json",
            ROOT / "components/Zoe-Autonomy/tests/test_kloster_experimental_cipher.py",
        ]
        spec_txt = m1_files[1].read_text(encoding="utf-8")
        self.assertIn("Nicholas Michael Kloster", spec_txt)
        self.assertIn("March 6, 2026", spec_txt)
        self.assertIn("production_ready = False", spec_txt)
        self.assertIn("unbreakable_claim = False", spec_txt)
        for path in m1_files:
            self.assertTrue(path.is_file(), f"Missing M1 deliverable: {path}")
            txt = path.read_text(encoding="utf-8")
            self.assertNotIn("\u2014", txt, f"U+2014 em dash found in {path}")
            self.assertEqual(find_hygiene_violations(txt), [], f"Hygiene violation in {path}")


if __name__ == "__main__":
    unittest.main()
