import json
import math
from pathlib import Path
import random
import struct
import unittest

import manifest
from zoe_cell import (
    CLA,
    INFO_PAYLOAD,
    INS_INFO,
    INS_KLOSTER_WITNESS,
    INS_MEASURE,
    MAX_PROBABILITIES,
    SCALE,
    SW_CLA_NOT_SUPPORTED,
    SW_DATA_INVALID,
    SW_INCORRECT_P1P2,
    SW_INS_NOT_SUPPORTED,
    SW_SUCCESS,
    SW_WRONG_LENGTH,
    KlosterWitness,
    TinyZoeSimulator,
    decode,
    decode_info,
    decode_witness,
    encode,
    encode_info,
    encode_witness,
    square_q15,
)


FIXTURES = Path(__file__).resolve().parents[2] / "conformance" / "accessible-volume.json"


class ZoeCellTest(unittest.TestCase):
    def test_shared_fixtures(self):
        for case in json.loads(FIXTURES.read_text(encoding="utf-8"))["cases"]:
            with self.subTest(case=case["name"]):
                encoded = encode(case["probabilities"], case["tau"])
                self.assertEqual(SCALE, sum(encoded.probabilities))
                self.assertEqual(case["accessible"], encoded.accessible)
                response = struct.pack(">4H", encoded.accessible, len(encoded.probabilities) - encoded.accessible, len(encoded.probabilities), encoded.tau) + b"\x90\x00"
                self.assertEqual(len(encoded.probabilities), decode(response).vocabulary_size)

    def test_strict_equality_and_one(self):
        self.assertEqual(1, encode([0.70, 0.20, 0.08, 0.02], 0.20).accessible)
        self.assertEqual(0, encode([0.25] * 4, 1.0).accessible)
        self.assertEqual(1, encode([1.0, 0.0, 0.0], 0.0).accessible)

    def test_deterministic_bounded_vectors(self):
        generator = random.Random(20261107)
        for size in range(1, MAX_PROBABILITIES + 1):
            weights = [generator.random() for _ in range(size)]
            total = math.fsum(weights)
            probabilities = [weight / total for weight in weights]
            encoded = encode(probabilities, generator.random())
            self.assertEqual(SCALE, sum(encoded.probabilities))
            self.assertEqual(5 + 2 + size * 2, len(encoded.apdu))
            self.assertEqual(encoded, encode(probabilities, encoded.tau / SCALE))

    def test_rejects_invalid_input(self):
        invalid = [
            ([], 0.5),
            ([1.0] + [0.0] * 64, 0.5),
            ([0.5, 0.4], 0.5),
            ([float("nan")], 0.5),
            ([1.0], -0.1),
            ([1.0], 1.1),
        ]
        for probabilities, tau in invalid:
            with self.subTest(probabilities=probabilities[:2], size=len(probabilities), tau=tau):
                with self.assertRaises(ValueError):
                    encode(probabilities, tau)

    def test_decodes_real_response_shape(self):
        measurement = decode(struct.pack(">4H", 3, 1, 4, 6554) + b"\x90\x00")
        self.assertEqual((3, 1, 4, 6554), (measurement.accessible, measurement.complement, measurement.vocabulary_size, measurement.tau))

    def test_rejects_malformed_responses(self):
        for response in [b"", b"\x90\x00", b"\x00" * 8 + b"\x6a\x80", struct.pack(">4H", 4, 1, 4, 0) + b"\x90\x00", struct.pack(">4H", 0, 1, 0, 0) + b"\x90\x00"]:
            with self.subTest(response=response.hex()):
                with self.assertRaises(ValueError):
                    decode(response)

    def test_simulator_ins_info_and_measure_parity(self):
        sim = TinyZoeSimulator()
        raw_info = sim.transmit(encode_info())
        self.assertEqual(INFO_PAYLOAD + b"\x90\x00", raw_info)
        info = decode_info(raw_info)
        self.assertEqual((1, 64, "ZOE/NUCLIDE", 1), (info.protocol_version, info.max_probabilities, info.identifier, info.encoding_version))
        self.assertEqual(info, sim.info())
        # Case 2 5-byte info with Le=0 also returns INFO
        self.assertEqual(raw_info, sim.transmit(bytes((CLA, INS_INFO, 0, 0, 0))))
        # Non-empty info data rejected with SW_WRONG_LENGTH
        self.assertEqual(SW_WRONG_LENGTH, int.from_bytes(sim.transmit(bytes((CLA, INS_INFO, 0, 0, 1, 1)))[-2:], "big"))

        for case in json.loads(FIXTURES.read_text(encoding="utf-8"))["cases"]:
            with self.subTest(case=case["name"]):
                encoded, measured, raw = sim.measure(case["probabilities"], case["tau"])
                self.assertEqual(SW_SUCCESS, int.from_bytes(raw[-2:], "big"))
                self.assertEqual(case["accessible"], measured.accessible)
                self.assertEqual(case["complement"], measured.complement)
                self.assertEqual(len(case["probabilities"]), measured.vocabulary_size)
                self.assertEqual(encoded.tau, measured.tau)

    def test_kloster_witness_worked_example_and_boundaries(self):
        sim = TinyZoeSimulator()
        encoded, witness, raw = sim.kloster_witness([0.70, 0.20, 0.08, 0.02], 0.05, 0.25)
        self.assertEqual("800300000C06662000599A199A0A3D028F", encoded.apdu.hex().upper())
        self.assertEqual("0003000130A544B49000", raw.hex().upper())
        self.assertEqual(KlosterWitness(3, 1, 12453, 17588), witness)
        self.assertEqual((encoded.a_min, encoded.a_max, encoded.k_band_q15, encoded.m2_q15), (3, 1, 12453, 17588))

        # Conservation law over [0, 1] and exact uniform M2 = 0.25
        _, uniform_w, _ = sim.kloster_witness([0.25] * 4, 0.0, 1.0)
        self.assertEqual((4, 0, SCALE, 8192), (uniform_w.a_min, uniform_w.a_max, uniform_w.k_band_q15, uniform_w.m2_q15))
        self.assertAlmostEqual(1.0, uniform_w.k_band, places=12)
        self.assertAlmostEqual(0.25, uniform_w.m2, places=12)
        self.assertAlmostEqual(0.5, uniform_w.m2_sqrt, places=12)

        # Point mass [1.0]
        _, point_w, _ = sim.kloster_witness([1.0], 0.0, 1.0)
        self.assertEqual((1, 0, SCALE, SCALE), (point_w.a_min, point_w.a_max, point_w.k_band_q15, point_w.m2_q15))

        # Degenerate band tau_min == tau_max -> K_band == 0
        _, deg_w, _ = sim.kloster_witness([0.25] * 4, 0.25, 0.25)
        self.assertEqual((0, 0, 0, 8192), (deg_w.a_min, deg_w.a_max, deg_w.k_band_q15, deg_w.m2_q15))

        # Maximum 64-element uniform vector
        _, max_w, _ = sim.kloster_witness([1.0 / 64.0] * 64, 256 / SCALE, 1024 / SCALE)
        self.assertEqual((64, 0, 16384, 512), (max_w.a_min, max_w.a_max, max_w.k_band_q15, max_w.m2_q15))

    def test_square_q15_exhaustive_exact_equivalence(self):
        self.assertEqual(0x8000, square_q15(0x8000))
        self.assertEqual(0x2000, square_q15(0x4000))
        self.assertEqual(0x0800, square_q15(0x2000))
        for p in range(SCALE + 1):
            self.assertEqual((p * p) >> 15, square_q15(p))

    def test_simulator_error_status_words(self):
        sim = TinyZoeSimulator()
        # Bad CLA, P1/P2, INS
        self.assertEqual(SW_CLA_NOT_SUPPORTED, int.from_bytes(sim.transmit(bytes((0x00, INS_INFO, 0, 0)))[-2:], "big"))
        self.assertEqual(SW_INCORRECT_P1P2, int.from_bytes(sim.transmit(bytes((CLA, INS_INFO, 1, 0)))[-2:], "big"))
        self.assertEqual(SW_INCORRECT_P1P2, int.from_bytes(sim.transmit(bytes((CLA, INS_KLOSTER_WITNESS, 0, 1)))[-2:], "big"))
        self.assertEqual(SW_INS_NOT_SUPPORTED, int.from_bytes(sim.transmit(bytes((CLA, 0x7F, 0, 0)))[-2:], "big"))

        # Wrong lengths for INS 0x02 and INS 0x03
        for bad_apdu in [
            b"\x80\x02",
            bytes((CLA, INS_MEASURE, 0, 0)),
            bytes((CLA, INS_MEASURE, 0, 0, 2, 0, 0)),
            bytes((CLA, INS_MEASURE, 0, 0, 5)) + b"\x00" * 5,
            bytes((CLA, INS_MEASURE, 0, 0, 132)) + b"\x00" * 132,
            bytes((CLA, INS_KLOSTER_WITNESS, 0, 0)),
            bytes((CLA, INS_KLOSTER_WITNESS, 0, 0, 4)) + b"\x00" * 4,
            bytes((CLA, INS_KLOSTER_WITNESS, 0, 0, 7)) + b"\x00" * 7,
            bytes((CLA, INS_KLOSTER_WITNESS, 0, 0, 134)) + b"\x00" * 134,
        ]:
            self.assertEqual(SW_WRONG_LENGTH, int.from_bytes(sim.transmit(bad_apdu)[-2:], "big"))

        # Invalid data for INS 0x03: tau_min > tau_max, out-of-range tau, invalid sum, wrap-around triple 0x8000
        def raw_witness(t_min: int, t_max: int, probs: list[int]) -> bytes:
            payload = struct.pack(f">{2 + len(probs)}H", t_min, t_max, *probs)
            return bytes((CLA, INS_KLOSTER_WITNESS, 0, 0, len(payload))) + payload

        for bad_w in [
            raw_witness(8192, 1638, [22938, 6554, 2621, 655]),
            raw_witness(32769, 32769, [32768]),
            raw_witness(0, 32769, [32768]),
            raw_witness(0, 32768, [16384, 16383]),
            raw_witness(0, 32768, [32768, 1]),
            raw_witness(0, 32768, [32768, 32768, 32768]),
            raw_witness(0, 32768, [32769, 65535]),
        ]:
            self.assertEqual(SW_DATA_INVALID, int.from_bytes(sim.transmit(bad_w)[-2:], "big"))

        # Host encoder rejects tau_min > tau_max and bools
        with self.assertRaises(ValueError):
            encode_witness([0.5, 0.5], 0.4, 0.2)
        with self.assertRaises(ValueError):
            encode_witness([True, False], 0.1, 0.2)

        # Decoder rejects malformed witness responses
        for bad_resp in [
            b"",
            b"\x00" * 8 + b"\x69\x84",
            struct.pack(">4H", 2, 3, 100, 100) + b"\x90\x00",
            struct.pack(">4H", 65, 0, 100, 100) + b"\x90\x00",
            struct.pack(">4H", 1, 0, SCALE + 1, 100) + b"\x90\x00",
            struct.pack(">4H", 1, 0, 100, SCALE + 1) + b"\x90\x00",
        ]:
            with self.assertRaises(ValueError):
                decode_witness(bad_resp)

    def test_witness_floating_point_parity_within_q15_bounds(self):
        sim = TinyZoeSimulator()
        generator = random.Random(20261209)
        for size in range(1, MAX_PROBABILITIES + 1):
            weights = [generator.random() + 1e-6 for _ in range(size)]
            total = math.fsum(weights)
            probs = [w / total for w in weights]
            a, b = sorted((generator.random() * 0.5, generator.random()))
            _, witness, _ = sim.kloster_witness(probs, a, b)
            k_band_exact = math.fsum(max(0.0, min(p, b) - a) for p in probs)
            m2_exact = math.fsum(p * p for p in probs)
            self.assertLessEqual(abs(witness.k_band - k_band_exact), (size + 1) / SCALE)
            self.assertLessEqual(abs(witness.m2 - m2_exact), (size + 2) / SCALE)

    def test_manifest_builds_cleanly_with_optional_android_files_and_ins03(self):
        root = Path(__file__).resolve().parents[1]
        data = manifest.build(root)
        self.assertEqual(1, data["schema_version"])
        self.assertEqual("Nuclide Research", data["organization"])
        self.assertIn("0x03", data["protocol"]["instructions"])
        self.assertEqual(137, data["protocol"]["maximum_request_bytes"])
        self.assertEqual(10, data["protocol"]["witness_response_bytes"])
        by_path = {entry["path"]: entry for entry in data["layers"]}
        self.assertTrue(by_path["src/main/java/research/nuclide/zoe/card/ZoeCard.java"]["present"])
        self.assertTrue(by_path["host/zoe_cell.py"]["present"])
        self.assertIsNotNone(by_path["src/main/java/research/nuclide/zoe/card/ZoeCard.java"]["sha256"])
        for entry in data["layers"]:
            if not entry["present"]:
                self.assertTrue(entry["optional"])
                self.assertEqual("absent_optional_artifact", entry["status"])
                self.assertIsNone(entry["sha256"])


if __name__ == "__main__":
    unittest.main()
