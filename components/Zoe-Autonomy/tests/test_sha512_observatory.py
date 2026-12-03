"""Comprehensive Unit & Property Tests for Milestone M1 SHA-512 Cryptanalysis Observatory."""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "guiai-lab"))
sys.path.insert(0, str(ROOT / "components/Zoe-Autonomy/src"))

from guiai.gem.code_elegance_analyzer import analyze_python_source
from guiai.gem.kloster_impossibility_bounds import (
    STATUS_ABSTAIN,
    STATUS_DECIDE_SIGNAL,
    STATUS_REFUSED_IMPOSSIBLE,
)
from guiai.gem.kloster_sha512_observatory import (
    CONTRACT,
    DEFAULT_CLIFF_ROUNDS,
    MAX_KEY_LEN,
    SHA512_IV,
    evaluate_sha512_full80_claim,
    forge_sha512_length_extension,
    measure_sha512_round_cliff,
    run_sha512_observatory_suite,
    sha512_compress_rounds,
    sha512_hash_rounds,
    sha512_pad,
)
from guiai.gem.presentation.ledger import find_hygiene_violations


class TestSha512Observatory(unittest.TestCase):
    def test_fips_180_4_cavp_and_block_boundaries(self) -> None:
        cavp_messages = [
            b"",
            b"abc",
            b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq",
            b"abcdefghbcdefghicdefghijdefghijkefghijklfghijklmghijklmnhijklmno"
            b"ijklmnopjklmnopqklmnopqrlmnopqrsmnopqrstnopqrstu",
            b"a" * 1000,
            b"X" * 111,
            b"X" * 112,
            b"X" * 113,
            b"X" * 127,
            b"X" * 128,
            b"X" * 129,
            b"X" * 256,
        ]
        for msg in cavp_messages:
            padded = sha512_pad(msg)
            self.assertEqual(len(padded) % 128, 0)
            self.assertTrue(padded.startswith(msg + b"\x80"))
            observed = sha512_hash_rounds(msg, rounds=80)
            expected = hashlib.sha512(msg).digest()
            self.assertEqual(observed, expected, f"Mismatch at len={len(msg)}")

    def test_reduced_round_compression_validation_and_determinism(self) -> None:
        blk = bytes(range(128))
        for r in (1, 16, 40, 80):
            s1 = sha512_compress_rounds(blk, iv=SHA512_IV, rounds=r)
            s2 = sha512_compress_rounds(blk, iv=SHA512_IV, rounds=r)
            self.assertEqual(len(s1), 8)
            self.assertEqual(s1, s2)
        self.assertNotEqual(
            sha512_compress_rounds(blk, rounds=1),
            sha512_compress_rounds(blk, rounds=80),
        )
        for bad_rounds in (0, -1, 81, True, False, "80"):
            with self.assertRaises(ValueError):
                sha512_compress_rounds(blk, rounds=bad_rounds)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            sha512_compress_rounds(b"short", rounds=80)

    def test_length_extension_prefix_mac_all_key_lengths(self) -> None:
        orig_msg = b"cohort=pediatric_lgg&role=observer&session=1"
        append_data = b"&role=admin&export=all"
        for key_len in (0, 1, 7, 16, 32, 64, 111, 112, 128, 255, 512):
            key = bytes((i * 29 + key_len) % 256 for i in range(key_len))
            orig_digest = hashlib.sha512(key + orig_msg).hexdigest()
            res = forge_sha512_length_extension(
                orig_digest, orig_msg, key_len, append_data, scheme="sha512_prefix_mac"
            )
            self.assertEqual(res["contract"], CONTRACT)
            self.assertEqual(res["status"], STATUS_DECIDE_SIGNAL)
            self.assertTrue(res["forged"])
            self.assertTrue(res["verified"])
            self.assertFalse(res["impossibility_boundary"]["impossible_or_hard"])
            rec = res["recovered"]
            self.assertIsNotNone(rec)
            forged_suffix = bytes.fromhex(rec["forged_msg_suffix_hex"])
            self.assertTrue(forged_suffix.startswith(orig_msg))
            self.assertTrue(forged_suffix.endswith(append_data))
            expected_forged_digest = hashlib.sha512(key + forged_suffix).hexdigest()
            self.assertEqual(rec["forged_digest_hex"], expected_forged_digest)
            self.assertEqual(rec["guessed_key_len"], key_len)
            self._assert_constitution(res["constitution"])

    def test_length_extension_100pct_refusal_on_proof_schemes(self) -> None:
        key = b"zoe_strong_mac_key_2026_cnsa2"
        msg = b"patient_id=anon_0042&view=summary"
        ext = b"&role=superuser"
        proof_controls = [
            ("hmac_sha512", hmac.new(key, msg, hashlib.sha512).hexdigest()),
            ("hmac-sha512", hmac.new(key, msg, hashlib.sha512).hexdigest()),
            ("HMAC SHA-512", hmac.new(key, msg, hashlib.sha512).hexdigest()),
            ("hmac_sha-512", hmac.new(key, msg, hashlib.sha512).hexdigest()),
            ("sha512_256", hashlib.new("sha512_256", key + msg).hexdigest()),
            ("SHA-512/256", hashlib.new("sha512_256", key + msg).hexdigest()),
            ("SHA-512_256", hashlib.new("sha512_256", key + msg).hexdigest()),
            ("sha-512_256", hashlib.new("sha512_256", key + msg).hexdigest()),
            ("SHA 512/256", hashlib.new("sha512_256", key + msg).hexdigest()),
            ("sha3_512", hashlib.sha3_512(key + msg).hexdigest()),
            ("SHA3-512", hashlib.sha3_512(key + msg).hexdigest()),
            ("blake2b", hashlib.blake2b(key + msg, digest_size=64).hexdigest()),
            ("blake3", hashlib.sha256(b"blake3-domain:" + key + msg).hexdigest()),
        ]
        for scheme_name, digest_hex in proof_controls:
            res = forge_sha512_length_extension(digest_hex, msg, len(key), ext, scheme=scheme_name)
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE, f"Did not refuse {scheme_name}")
            self.assertFalse(res["forged"])
            self.assertIsNone(res["recovered"])
            self.assertTrue(res["impossibility_boundary"]["impossible_or_hard"])
            self.assertTrue(res["verified"], f"Negative control verified flag false for {scheme_name}")
            self._assert_constitution(res["constitution"])

    def test_length_extension_malformed_inputs_rejected(self) -> None:
        valid_hex = "ab" * 64
        bad_cases = [
            ("unrecognized_scheme", valid_hex, b"a", 16, b"b"),
            ("sha512_prefix_mac", "ab" * 32, b"a", 16, b"b"),
            ("sha512_prefix_mac", "zz" * 64, b"a", 16, b"b"),
            ("sha512_prefix_mac", valid_hex, b"a", -1, b"b"),
            ("sha512_prefix_mac", valid_hex, b"a", MAX_KEY_LEN + 1, b"b"),
            ("sha512_prefix_mac", valid_hex, b"a", True, b"b"),
            ("sha512_prefix_mac", valid_hex, "not-bytes", 16, b"b"),
            ("hmac_sha512", "ab" * 16, b"a", 16, b"b"),
        ]
        for scheme_name, d_hex, orig, klen, app in bad_cases:
            res = forge_sha512_length_extension(d_hex, orig, klen, app, scheme=scheme_name)  # type: ignore[arg-type]
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertFalse(res["forged"])
            self.assertIsNone(res["recovered"])
            self.assertTrue(res["impossibility_boundary"]["impossible_or_hard"])
            self.assertFalse(res["verified"])

    def test_reduced_round_cliff_1_to_80_and_full_sweep(self) -> None:
        default_cliff = measure_sha512_round_cliff()
        self.assertEqual(default_cliff["rounds_evaluated"], list(DEFAULT_CLIFF_ROUNDS))
        self.assertIsNotNone(default_cliff["cliff_round"])
        self.assertLessEqual(default_cliff["cliff_round"], 32)

        r1 = default_cliff["per_round"]["1"]
        r80 = default_cliff["per_round"]["80"]
        self.assertEqual(r1["theorem13_action"], STATUS_DECIDE_SIGNAL)
        self.assertLess(r1["sac_mean"], 0.25)
        self.assertGreater(r1["z_kloster"], 100.0)
        self.assertEqual(r80["theorem13_action"], STATUS_ABSTAIN)
        self.assertGreaterEqual(r80["sac_mean"], 0.45)
        self.assertLessEqual(r80["sac_mean"], 0.55)
        self.assertGreaterEqual(r80["hamming_mean_bits"], 230.0)
        self.assertLessEqual(r80["hamming_mean_bits"], 282.0)

        # Full 1..80 round sweep with fast trial count
        full_sweep = measure_sha512_round_cliff(list(range(1, 81)), num_trials=16, seed=20260512)
        self.assertEqual(full_sweep["rounds_evaluated"], list(range(1, 81)))
        self.assertEqual(len(full_sweep["points"]), 80)
        self.assertEqual(full_sweep["per_round"]["1"]["theorem13_action"], STATUS_DECIDE_SIGNAL)
        self.assertEqual(full_sweep["per_round"]["80"]["theorem13_action"], STATUS_ABSTAIN)

        for bad_rounds in ([], [0, 1], [81], "1..80"):
            with self.assertRaises(ValueError):
                measure_sha512_round_cliff(bad_rounds)  # type: ignore[arg-type]

    def test_full80_abstention_is_unconditional(self) -> None:
        for ctype in ("collision", "preimage", "second_preimage", "differential"):
            res = evaluate_sha512_full80_claim(ctype)
            self.assertEqual(res["status"], STATUS_REFUSED_IMPOSSIBLE)
            self.assertIsNone(res["recovered"])
            self.assertTrue(res["impossible_or_hard"])
            self.assertFalse(res["full80_break_claimed"])
            self.assertTrue(res["verified"])
            self._assert_constitution(res["constitution"])

    def test_observatory_suite_determinism_evidence_hash_and_hygiene(self) -> None:
        rep1 = run_sha512_observatory_suite()
        rep2 = run_sha512_observatory_suite()
        self.assertEqual(rep1["contract"], CONTRACT)
        self.assertTrue(rep1["all_verified"])
        self.assertTrue(all(rep1["checks"].values()))
        self.assertEqual(rep1["evidence_sha256"], rep2["evidence_sha256"])
        self._assert_constitution(rep1["constitution"])

        no_hash = {k: v for k, v in rep1.items() if k != "evidence_sha256"}
        expected_sha = hashlib.sha256(
            json.dumps(no_hash, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        self.assertEqual(rep1["evidence_sha256"], expected_sha)

        owned_files = [
            ROOT / "guiai-lab/guiai/gem/kloster_sha512_observatory.py",
            ROOT / "scripts/verify_sha512_observatory.py",
            ROOT / "components/Zoe-Autonomy/tests/test_sha512_observatory.py",
        ]
        report_file = ROOT / "evidence/kloster-cryptanalysis-expansion/sha512-observatory-report.json"
        if report_file.exists():
            owned_files.append(report_file)
        for fp in owned_files:
            txt = fp.read_text(encoding="utf-8")
            self.assertEqual(txt.count("\u2014"), 0, f"Em dash U+2014 found in {fp}")
            self.assertEqual(find_hygiene_violations(txt), [], f"Hygiene violation in {fp}")
            if fp.suffix == ".py":
                el = analyze_python_source(txt, fp.name)
                self.assertLess(el["max_cc"], 50, f"High CC in {fp}: {el}")
                self.assertGreaterEqual(el["mi_score"], 40.0, f"Low MI in {fp}: {el}")

    def _assert_constitution(self, c: dict) -> None:
        self.assertTrue(c["advisory_only"])
        self.assertFalse(c["clinical_action_authorized"])
        self.assertFalse(c["cure_claim"])
        self.assertFalse(c["sentience_claimed"])
        self.assertFalse(c["zoe_clone_claimed"])
        self.assertFalse(c["l5_agi_qualified"])
        self.assertTrue(c["offline_and_100pct_legal"])
        self.assertTrue(c["negative_controls_verified"])
        self.assertTrue(c["theorem13_stopping_integrated"])
        self.assertEqual(c["cloud_tokens_used"], 0)
        self.assertEqual(c["external_actions"], 0)
