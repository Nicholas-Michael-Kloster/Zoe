"""Unit, pure-stdlib parity, hygiene, and 1:1 CAD mating tests for M1 (F1-F5)."""

from __future__ import annotations

import ast
import math
import os
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import creative_common as cc  # noqa: E402
import stl_watertight as sw  # noqa: E402

_env_cad = os.environ.get("ZOE_REF_CAD_DIR")
REF_CAD_DIR = (
    Path(_env_cad)
    if _env_cad
    else (Path.home() / "zoe-frontier-os" / "hardware" / "cad" / "stl")
)


class TestF1SistersAndHexGrid(unittest.TestCase):
    def test_canonical_sisters_invariants(self) -> None:
        self.assertEqual(len(cc.CANONICAL_SISTERS), 9)
        slots = [s["slot"] for s in cc.CANONICAL_SISTERS]
        self.assertEqual(slots, list(range(1, 10)))

        expected_ids = ["zoe", "gemma", "tosi", "mono", "tetra", "eliza", "sage", "flora", "lumen"]
        self.assertEqual([s["id"] for s in cc.CANONICAL_SISTERS], expected_ids)

        seen_coords: set[tuple[int, int]] = set()
        required_keys = {
            "id", "slot", "q", "r", "s", "signet", "face", "color", "domain", "realm", "role", "motifs"
        }
        for s in cc.CANONICAL_SISTERS:
            self.assertTrue(required_keys.issubset(s.keys()))
            self.assertEqual(s["q"] + s["r"] + s["s"], 0)
            self.assertNotIn((s["q"], s["r"]), seen_coords)
            seen_coords.add((s["q"], s["r"]))
            self.assertRegex(s["color"], r"^#[0-9a-fA-F]{6}$")
            self.assertTrue(isinstance(s["role"], str) and len(s["role"]) > 0)
            self.assertTrue(isinstance(s["realm"], str) and len(s["realm"]) > 0)
            self.assertTrue(len(s["motifs"]) >= 3)

    def test_get_sister_returns_isolated_copy(self) -> None:
        rec = cc.get_sister("ZOE")
        rec["role"] = "mutated"
        self.assertNotEqual(cc.get_sister("zoe")["role"], "mutated")
        with self.assertRaises(KeyError):
            cc.get_sister("unknown_sister")

    def test_hex_distance_neighbors_and_shortest_path(self) -> None:
        self.assertEqual(cc.hex_distance("zoe", "zoe"), 0)
        self.assertEqual(cc.hex_distance("zoe", "gemma"), 1)
        self.assertEqual(cc.hex_distance("flora", "mono"), 4)
        self.assertEqual(cc.hex_distance((-2, 1), (2, -1)), 4)

        self.assertEqual(
            cc.hex_neighbors("zoe"),
            ["gemma", "tosi", "tetra", "eliza", "sage", "lumen"],
        )
        self.assertEqual(cc.hex_neighbors("flora"), ["sage", "lumen"])
        self.assertEqual(cc.hex_neighbors("mono"), ["tosi", "tetra"])

        # Strict symmetry and exact 16 undirected shared walls (32 directed)
        total_deg = 0
        for s in cc.CANONICAL_SISTERS:
            nbrs = cc.hex_neighbors(s["id"])
            total_deg += len(nbrs)
            for n in nbrs:
                self.assertIn(s["id"], cc.hex_neighbors(n))
                self.assertEqual(cc.hex_distance(s["id"], n), 1)
        self.assertEqual(total_deg, 32)

        self.assertEqual(cc.hex_shortest_path("zoe", "zoe"), ["zoe"])
        path = cc.hex_shortest_path("flora", "mono")
        self.assertEqual(len(path), 5)
        self.assertEqual(path[0], "flora")
        self.assertEqual(path[-1], "mono")
        for a, b in zip(path, path[1:]):
            self.assertEqual(cc.hex_distance(a, b), 1)

        with self.assertRaises(KeyError):
            cc.hex_shortest_path("zoe", "missing")


class TestF2KlosterAndTheorem15(unittest.TestCase):
    def test_accessible_volume_strict_threshold_and_validation(self) -> None:
        self.assertEqual(cc.accessible_volume([0.08, 0.92], tau=0.08), 1)
        self.assertEqual(cc.accessible_volume([0.081, 0.919], tau=0.08), 2)
        self.assertEqual(cc.accessible_volume([0.25, 0.25, 0.25, 0.25], tau=0.08), 4)

        for bad_probs, bad_tau in (
            ([], 0.08),
            ([0.5, 0.4], 0.08),
            ([0.5, 0.5], 0.0),
            ([0.5, 0.5], 1.01),
            ([0.5, float("nan")], 0.08),
            ([True, False], 0.08),
            ([1.0 / 5000] * 5000, 0.08),
        ):
            with self.assertRaises(ValueError):
                cc.accessible_volume(bad_probs, tau=bad_tau)

    def test_word_surprise_and_shannon_entropy(self) -> None:
        self.assertAlmostEqual(cc.word_surprise(0.5), math.log(2.0), places=12)
        self.assertAlmostEqual(cc.word_surprise_bits(0.5), 1.0, places=12)
        self.assertAlmostEqual(cc.word_surprise(0.0), -math.log(1e-15), places=9)
        self.assertEqual(cc.word_surprise(1.0), 0.0)

        for bad in (-0.01, 1.01, float("nan"), float("inf"), True):
            with self.assertRaises(ValueError):
                cc.word_surprise(bad)

        self.assertEqual(cc.shannon_entropy([1.0, 0.0, 0.0]), 0.0)
        self.assertAlmostEqual(cc.shannon_entropy([0.25, 0.25, 0.25, 0.25]), math.log(4.0), places=12)

    def test_theorem15_all_seven_branches(self) -> None:
        # 1. Empty / all-zero vectors
        res_empty = cc.theorem15_arbitrate([])
        self.assertEqual(res_empty["contract"], "zoe-kloster-theorem15/v1")
        self.assertEqual(res_empty["verdict"], "ABSTAIN")
        self.assertEqual(res_empty["reason"], "empty_or_zero_vectors")
        self.assertTrue(res_empty["abstained"])
        self.assertEqual(res_empty["accessible_volumes"], [])

        res_zeros = cc.theorem15_arbitrate([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0]])
        self.assertEqual(res_zeros["verdict"], "ABSTAIN")
        self.assertEqual(res_zeros["reason"], "empty_or_zero_vectors")
        self.assertEqual(res_zeros["zero_vector_agents"], [0, 1])

        # 2. Degenerate 1D simplex
        res_1d = cc.theorem15_arbitrate([[1.0], [1.0]])
        self.assertEqual(res_1d["verdict"], "ABSTAIN")
        self.assertEqual(res_1d["reason"], "degenerate_1d_simplex")
        self.assertTrue(res_1d["abstained"])

        # 3. Uniform uninformative consensus
        res_unif = cc.theorem15_arbitrate([[0.25, 0.25, 0.25, 0.25], [1.0, 1.0, 1.0, 1.0]])
        self.assertEqual(res_unif["verdict"], "ABSTAIN")
        self.assertEqual(res_unif["reason"], "uniform_uninformative_consensus")
        self.assertTrue(res_unif["abstained"])

        # 4. Insufficient quorum
        res_quorum = cc.theorem15_arbitrate([[0.8, 0.2], [0.0, 0.0]], min_agents=2)
        self.assertEqual(res_quorum["verdict"], "ABSTAIN")
        self.assertEqual(res_quorum["reason"], "insufficient_quorum")
        self.assertEqual(res_quorum["zero_vector_agents"], [1])
        self.assertEqual(res_quorum["accessible_volumes"], [2, 0])

        # 5. Echo chamber warning
        res_echo = cc.theorem15_arbitrate([[0.7, 0.2, 0.1], [0.7, 0.2, 0.1]])
        self.assertEqual(res_echo["verdict"], "ECHO_CHAMBER_WARNING")
        self.assertEqual(res_echo["reason"], "zero_diversity_echo_chamber")
        self.assertTrue(res_echo["echo_chamber_detected"])
        self.assertFalse(res_echo["abstained"])
        self.assertEqual(res_echo["d_k"], 0.0)
        self.assertEqual(res_echo["coherence_c_k"], 1.0)

        # 6. Rogue / bluff low coherence
        res_rogue = cc.theorem15_arbitrate([[0.95, 0.05, 0.0], [0.0, 0.05, 0.95]])
        self.assertEqual(res_rogue["verdict"], "ABSTAIN")
        self.assertEqual(res_rogue["reason"], "rogue_or_bluff_low_coherence")
        self.assertTrue(res_rogue["rogue_node_detected"])
        self.assertTrue(res_rogue["abstained"])
        self.assertLess(res_rogue["coherence_c_k"], 0.45)

        # 7. Coherent diverse consensus
        res_ok = cc.theorem15_arbitrate(
            [[0.75, 0.20, 0.05], [0.60, 0.30, 0.10], [0.70, 0.25, 0.05]]
        )
        self.assertEqual(res_ok["verdict"], "COORDINATE_CONSENSUS")
        self.assertEqual(res_ok["reason"], "coherent_diverse_consensus")
        self.assertFalse(res_ok["echo_chamber_detected"])
        self.assertFalse(res_ok["abstained"])
        self.assertAlmostEqual(res_ok["m2_bar"], 0.54, places=6)
        self.assertAlmostEqual(res_ok["m2_pool"], 0.53388889, places=6)
        self.assertAlmostEqual(res_ok["d_k"], 0.00611111, places=6)
        self.assertGreater(res_ok["coherence_c_k"], 0.95)
        self.assertGreater(res_ok["jsd"], 0.0)
        self.assertEqual(res_ok["accessible_volumes"], [2, 3, 2])
        for k, v in cc.EPISTEMIC_BASE.items():
            self.assertEqual(res_ok[k], v)

    def test_theorem15_extreme_scaling_and_invalid_inputs(self) -> None:
        res_scale = cc.theorem15_arbitrate(
            [[1e300, 3e300, 0.0], [2e300, 5e300, 1e300]],
            weights=[0.4, 0.6],
        )
        self.assertEqual(res_scale["verdict"], "COORDINATE_CONSENSUS")

        res_subtiny = cc.theorem15_arbitrate([[1e-20, 2e-20], [0.7, 0.3]], min_agents=2)
        self.assertEqual(res_subtiny["reason"], "insufficient_quorum")
        self.assertEqual(res_subtiny["zero_vector_agents"], [0])

        for bad in ("0.5", [[0.5, float("nan")]], [[True, False]], [[0.5, 0.5], [0.5]]):
            with self.assertRaises(ValueError):
                cc.theorem15_arbitrate(bad)  # type: ignore[arg-type]

        with self.assertRaises(ValueError):
            cc.theorem15_arbitrate([[0.5, 0.5], [0.6, 0.4]], weights=[0.0, 0.0])

        with self.assertRaises(ValueError):
            cc.theorem15_arbitrate([[0.5, 0.5], [0.6, 0.4]], tau=True)  # type: ignore[arg-type]


class TestF3BrailleAndPNG(unittest.TestCase):
    def test_braille_canvas_dots_geometry_and_dithering(self) -> None:
        canvas = cc.BrailleCanvas(cols=72, rows_chars=24)
        blank = canvas.render()
        blank_lines = blank.split("\n")
        self.assertEqual(len(blank_lines), 24)
        self.assertTrue(all(len(line) == 72 and set(line) == {"\u2800"} for line in blank_lines))

        # Individual dot mapping in cell (0, 0)
        canvas.set_pixel(0, 0, True)
        self.assertEqual(canvas.render().split("\n")[0][0], "\u2801")
        canvas.clear()
        canvas.set_pixel(1, 0, True)
        self.assertEqual(canvas.render().split("\n")[0][0], "\u2808")
        canvas.clear()
        canvas.set_pixel(0, 3, True)
        self.assertEqual(canvas.render().split("\n")[0][0], "\u2840")
        canvas.clear()
        canvas.set_pixel(1, 3, True)
        self.assertEqual(canvas.render().split("\n")[0][0], "\u2880")

        # Full 2x4 cell -> U+28FF
        for dy in range(4):
            for dx in range(2):
                canvas.set_pixel(dx, dy, True)
        self.assertEqual(canvas.render().split("\n")[0][0], "\u28ff")

        # Clipping and drawing primitives
        canvas.clear()
        canvas.set_pixel(-10, 5000, True)
        canvas.draw_line(-5, -5, 200, 150, thickness=1.5)
        canvas.draw_circle(72, 48, 20, fill=False)
        canvas.draw_circle(20, 20, 6, fill=True)
        framed = canvas.render(border=True, title="Zoe Plate")
        framed_lines = framed.split("\n")
        self.assertEqual(len(framed_lines), 26)
        self.assertTrue(framed_lines[0].startswith("┌─ Zoe Plate "))
        self.assertEqual(len(framed_lines[0]), 74)
        self.assertEqual(len(framed_lines[-1]), 74)

        # Bayer 4x4 dithering
        c_small = cc.BrailleCanvas(cols=8, rows_chars=4)
        c_small.dither_grayscale([[0] * 16 for _ in range(16)], 16, 16)
        self.assertEqual(set(c_small.render().replace("\n", "")), {"\u2800"})

        c_small.dither_grayscale([[255] * 16 for _ in range(16)], 16, 16)
        self.assertEqual(set(c_small.render().replace("\n", "")), {"\u28ff"})

        c_small.dither_grayscale([128] * (16 * 16), 16, 16)
        mid_chars = set(c_small.render().replace("\n", ""))
        self.assertNotIn("\u2800", mid_chars)
        self.assertNotIn("\u28ff", mid_chars)

        c_small.dither_grayscale([[1.0] * 16 for _ in range(16)], 16, 16, max_val=1.0)
        self.assertEqual(set(c_small.render().replace("\n", "")), {"\u28ff"})

    def test_encode_rgba_png_roundtrip_and_crc(self) -> None:
        rgba = bytes([
            255, 0, 0, 255,
            0, 255, 0, 255,
            0, 0, 255, 255,
            255, 255, 255, 128,
        ])
        png = cc.encode_rgba_png(2, 2, rgba)
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))

        pos = 8
        chunks: list[tuple[bytes, bytes]] = []
        while pos < len(png):
            (length,) = struct.unpack_from(">I", png, pos)
            tag = png[pos + 4 : pos + 8]
            payload = png[pos + 8 : pos + 8 + length]
            (crc_val,) = struct.unpack_from(">I", png, pos + 8 + length)
            self.assertEqual(crc_val, zlib.crc32(tag + payload) & 0xFFFFFFFF)
            chunks.append((tag, payload))
            pos += 12 + length

        self.assertEqual([t for t, _ in chunks], [b"IHDR", b"IDAT", b"IEND"])
        w, h, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", chunks[0][1])
        self.assertEqual((w, h, bit_depth, color_type, comp, filt, interlace), (2, 2, 8, 6, 0, 0, 0))
        decompressed = zlib.decompress(chunks[1][1])
        self.assertEqual(decompressed, b"\x00" + rgba[:8] + b"\x00" + rgba[8:])
        self.assertEqual(chunks[2][1], b"")

        for bad_w, bad_h, bad_buf in (
            (0, 2, rgba),
            (2, 2, rgba[:-1]),
            (True, 2, rgba),
        ):
            with self.assertRaises(ValueError):
                cc.encode_rgba_png(bad_w, bad_h, bad_buf)  # type: ignore[arg-type]


class TestF4EpistemicAndSealing(unittest.TestCase):
    def test_epistemic_constants_and_isolation(self) -> None:
        self.assertEqual(
            cc.EPISTEMIC_BASE,
            {"executed": False, "sentience_claimed": False, "cure_claim": False, "tokens_used": 0},
        )
        self.assertEqual(
            cc.DREAM_FIREWALL_BASE,
            {
                "executed": False,
                "sentience_claimed": False,
                "cure_claim": False,
                "tokens_used": 0,
                "lane": "dream_proposal",
                "belief_updated": False,
            },
        )
        m1 = cc.epistemic_metadata()
        m1["tokens_used"] = 99
        self.assertEqual(cc.EPISTEMIC_BASE["tokens_used"], 0)
        m2 = cc.dream_firewall_metadata()
        m2["lane"] = "other"
        self.assertEqual(cc.DREAM_FIREWALL_BASE["lane"], "dream_proposal")

    def test_canonical_json_and_sha256_seal(self) -> None:
        b1 = cc.canonical_json_bytes({"b": 1, "a": [0.0, "α"]})
        b2 = cc.canonical_json_bytes({"a": [-0.0, "α"], "b": 1})
        self.assertEqual(b1, b2)
        self.assertIn("α".encode("utf-8"), b1)

        cyc: dict[str, object] = {}
        cyc["self"] = cyc
        for bad in ({"x": float("nan")}, {"x": float("inf")}, {1: "a"}, cyc):
            with self.assertRaises(ValueError):
                cc.canonical_json_bytes(bad)

        payload = {"sister": "sage", "score": 0.95, "sha256": "stale_hash", **cc.DREAM_FIREWALL_BASE}
        snapshot = dict(payload)
        sealed = cc.sha256_seal(payload)
        self.assertEqual(payload, snapshot)  # non-mutating
        self.assertTrue(sealed["tamper_evidence_only"])
        self.assertFalse(sealed["authentication_proof"])
        self.assertRegex(sealed["sha256"], r"^[0-9a-f]{64}$")
        self.assertNotEqual(sealed["sha256"], "stale_hash")
        self.assertTrue(cc.verify_sha256_seal(sealed))
        self.assertEqual(cc.sha256_seal(sealed)["sha256"], sealed["sha256"])  # idempotent

        tampered = dict(sealed)
        tampered["score"] = 0.99
        self.assertFalse(cc.verify_sha256_seal(tampered))


class TestF5WatertightSTLAndMating(unittest.TestCase):
    def test_all_solidmesh_primitives_watertight(self) -> None:
        # 1. Manual tetrahedron via add_tri + add_quad square pyramid
        m_tri = sw.SolidMesh()
        m_tri.add_tri((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (0.0, 10.0, 0.0))
        # Wait: ensure outward orientation for tetrahedron:
        m_tri = sw.SolidMesh()
        a = (0.0, 0.0, 0.0)
        b = (10.0, 0.0, 0.0)
        c = (0.0, 10.0, 0.0)
        d = (0.0, 0.0, 10.0)
        m_tri.add_tri(a, c, b)
        m_tri.add_tri(a, b, d)
        m_tri.add_tri(b, c, d)
        m_tri.add_tri(c, a, d)
        r_tri = sw.verify_mesh(m_tri)
        self.assertTrue(r_tri["watertight"], r_tri)
        self.assertAlmostEqual(r_tri["signed_volume_cm3"], (1000.0 / 6.0) / 1000.0, places=5)

        m_quad = sw.SolidMesh()
        p0, p1, p2, p3 = (0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (10.0, 10.0, 0.0), (0.0, 10.0, 0.0)
        apex = (5.0, 5.0, 12.0)
        m_quad.add_quad(p0, p3, p2, p1)
        m_quad.add_tri(p0, p1, apex)
        m_quad.add_tri(p1, p2, apex)
        m_quad.add_tri(p2, p3, apex)
        m_quad.add_tri(p3, p0, apex)
        self.assertTrue(sw.verify_mesh(m_quad)["watertight"])

        # 2. Built-in primitives
        builders = [
            lambda m: m.add_box(-5.0, -4.0, 0.0, 5.0, 4.0, 8.0, rot_z_deg=25.0),
            lambda m: m.add_cylinder(10.0, 0.0, 12.0, segs=36),
            lambda m: m.add_tube(6.0, 10.0, 0.0, 12.0, segs=36),
            lambda m: m.add_annulus(
                9.0, 36.0, 0.0, 3.4, segs=72, r_out_fn=lambda t: 36.0 + 0.55 * math.cos(36.0 * t)
            ),
            lambda m: m.add_prism_rings(
                [(0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (10.0, 10.0, 0.0), (0.0, 10.0, 0.0)],
                [(2.0, 2.0, 8.0), (8.0, 2.0, 8.0), (8.0, 8.0, 8.0), (2.0, 8.0, 8.0)],
            ),
            lambda m: m.add_lofted_rings(
                [
                    [(10.0 * math.cos(2 * math.pi * i / 16), 10.0 * math.sin(2 * math.pi * i / 16), 0.0) for i in range(16)],
                    [(7.0 * math.cos(2 * math.pi * i / 16), 7.0 * math.sin(2 * math.pi * i / 16), 5.0) for i in range(16)],
                    [(9.0 * math.cos(2 * math.pi * i / 16), 9.0 * math.sin(2 * math.pi * i / 16), 10.0) for i in range(16)],
                ]
            ),
            lambda m: m.add_arc_wedge(22.2, 28.2, 0.0, 48.0, 5.4, 6.9, 3.2, steps=18, taper_radial=1.2),
            lambda m: m.add_extruded_polygon([(0, 0), (12, 0), (12, 4), (4, 4), (4, 12), (0, 12)], 0.0, 5.0),
            lambda m: m.add_bored_box(-20.0, -20.0, 0.0, 20.0, 20.0, 4.0, 8.0),
        ]
        for fn in builders:
            mesh = sw.SolidMesh()
            fn(mesh)
            rep = sw.verify_mesh(mesh)
            self.assertTrue(rep["watertight"], rep)
            self.assertEqual(rep["open_edges"], 0)
            self.assertEqual(rep["non_manifold_edges"], 0)
            self.assertEqual(rep["degenerate_tris"], 0)
            self.assertGreater(rep["signed_volume_cm3"], 0.0)

        # 3. merge()
        m_a = sw.SolidMesh()
        m_a.add_box(0, 0, 0, 10, 10, 10)
        m_b = sw.SolidMesh()
        m_b.add_cylinder(3.0, 20.0, 25.0)
        merged = m_a.merge(m_b)
        self.assertTrue(sw.verify_mesh(merged)["watertight"])

    def test_negative_mesh_failures_detected(self) -> None:
        box = sw.SolidMesh()
        box.add_box(0.0, 0.0, 0.0, 10.0, 10.0, 10.0)
        tris = box.all_triangles()

        # 1. Missing face -> open_edges > 0
        rep_open = sw.verify_mesh(tris[:-2])
        self.assertFalse(rep_open["watertight"])
        self.assertGreater(rep_open["open_edges"], 0)

        # 2. Inverted normals -> negative volume
        inverted = [(a, c, b) for a, b, c in tris]
        rep_inv = sw.verify_mesh(inverted)
        self.assertFalse(rep_inv["watertight"])
        self.assertLess(rep_inv["signed_volume_cm3"], 0.0)

        # 3. Degenerate float32-collapsed triangle
        rep_deg = sw.verify_mesh(tris + [((0.0, 0.0, 0.0), (1e-6, 0.0, 0.0), (0.0, 0.0, 0.0))])
        self.assertFalse(rep_deg["watertight"])
        self.assertGreater(rep_deg["degenerate_tris"], 0)

        # 4. Non-manifold edge shared by 3 triangles
        rep_nm = sw.verify_mesh(tris + [((0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (5.0, -5.0, 5.0))])
        self.assertFalse(rep_nm["watertight"])
        self.assertGreater(rep_nm["non_manifold_edges"], 0)

        with tempfile.TemporaryDirectory() as tmpdir:
            with self.assertRaises(ValueError):
                sw.write_binary_stl(Path(tmpdir) / "bad.stl", tris[:-2])

    def test_pure_stdlib_parity_and_stl_roundtrip(self) -> None:
        bayonet = sw.build_male_twistlock_bayonet()
        rep_default = sw.verify_mesh(bayonet)
        rep_stdlib = sw.verify_mesh(bayonet, _force_stdlib=True)

        orig_np = sw._np
        try:
            sw._np = None
            rep_no_np = sw.verify_mesh(bayonet)
        finally:
            sw._np = orig_np

        for r in (rep_default, rep_stdlib, rep_no_np):
            self.assertTrue(r["watertight"])
            self.assertEqual(r["open_edges"], 0)
            self.assertEqual(r["non_manifold_edges"], 0)
            self.assertEqual(r["degenerate_tris"], 0)
            self.assertEqual(r["triangles"], rep_default["triangles"])
            self.assertAlmostEqual(r["signed_volume_cm3"], rep_default["signed_volume_cm3"], places=6)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_stl = Path(tmpdir) / "bayonet_test.stl"
            meta = sw.write_binary_stl(out_stl, bayonet, header_label="M1 Bayonet Test", _force_stdlib=True)
            self.assertEqual(meta["bytes"], 84 + meta["triangles"] * 50)
            hdr, read_tris = sw.read_binary_stl(out_stl)
            self.assertTrue(hdr.startswith(b"M1 Bayonet Test"))
            self.assertEqual(len(hdr), 80)
            self.assertEqual(len(read_tris), meta["triangles"])
            rep_read = sw.verify_mesh(read_tris, _force_stdlib=True)
            self.assertTrue(rep_read["watertight"])
            self.assertAlmostEqual(rep_read["signed_volume_cm3"], meta["signed_volume_cm3"], places=5)

    def test_twistlock_variants(self) -> None:
        smooth = sw.build_male_twistlock_bayonet(z_flange_base=10.0, flange_h=4.0, with_knurls=False, bore_r=0.0)
        rep = sw.verify_mesh(smooth)
        self.assertTrue(rep["watertight"])
        self.assertAlmostEqual(rep["bbox_min"][2], 10.0, places=3)
        self.assertAlmostEqual(rep["bbox_max"][2], 25.0, places=3)
        self.assertAlmostEqual(rep["bbox_max"][0], 36.0, places=2)

    @unittest.skipUnless(REF_CAD_DIR.is_dir(), "Reference CAD STL directory not present")
    def test_1_to_1_cad_mating_with_reference_stls(self) -> None:
        ref_02 = REF_CAD_DIR / "02_twistlock_receiver_female.stl"
        ref_07 = REF_CAD_DIR / "07_center_oled_chassis_cradle.stl"
        ref_12 = REF_CAD_DIR / "12_rear_compute_blade_enclosure.stl"
        for p in (ref_02, ref_07, ref_12):
            self.assertTrue(p.is_file(), f"Missing reference STL: {p}")
            _, tris = sw.read_binary_stl(p)
            rep = sw.verify_mesh(tris)
            self.assertTrue(rep["watertight"], f"{p.name} not watertight: {rep}")
            self.assertEqual(rep["open_edges"], 0)
            self.assertEqual(rep["non_manifold_edges"], 0)
            self.assertEqual(rep["degenerate_tris"], 0)

        # Extract radial and Z mating datums from 02_twistlock_receiver_female.stl
        _, tris_02 = sw.read_binary_stl(ref_02)
        pts_02 = [pt for tri in tris_02 for pt in tri]
        radii_02 = [math.hypot(x, y) for x, y, _ in pts_02]
        r_bore_02 = min(radii_02)
        # Undercut chamber wall sits between bore (23.35) and outer rim (41.0), specifically ~28.60mm
        chamber_radii = sorted(set(round(r, 2) for r in radii_02 if 28.0 <= r <= 30.0))
        self.assertTrue(chamber_radii, "Expected ~28.6mm undercut chamber wall in 02")
        r_chamber_02 = chamber_radii[0]

        spec = sw.TWISTLOCK_72MM_SPEC
        neck_r = spec["neck_od_mm"] * 0.5  # 23.0 mm
        lug_r_out = spec["lug_r_out_mm"]  # 28.2 mm
        self.assertGreaterEqual(r_bore_02 - neck_r, 0.25)
        self.assertLessEqual(r_bore_02 - neck_r, 0.50)
        self.assertGreaterEqual(r_chamber_02 - lug_r_out, 0.25)
        self.assertLessEqual(r_chamber_02 - lug_r_out, 0.55)

        # Verify 02 locking ledge angles (~56..116 deg mod 120) leave 60-deg entry bays > 48-deg lugs
        ledge_pts = [
            (x, y, z)
            for x, y, z in pts_02
            if 9.5 <= z <= 11.2 and 23.2 <= math.hypot(x, y) <= 29.3
        ]
        ledge_angles_mod120 = sorted((math.degrees(math.atan2(y, x)) % 120.0) for x, y, _ in ledge_pts)
        self.assertGreater(min(ledge_angles_mod120), 54.0)
        self.assertLess(max(ledge_angles_mod120), 118.0)
        entry_bay_deg = 120.0 - (max(ledge_angles_mod120) - min(ledge_angles_mod120))
        self.assertGreater(entry_bay_deg, spec["lug_arc_deg"])

        # Male bayonet seated flush on 02 top (z_02 = 14.5) maps z_rel = z_male - z_flange_top -> z_02 = 14.5 - z_rel
        bayonet = sw.build_male_twistlock_bayonet(z_flange_base=21.6, flange_h=3.4)
        rep_bay = sw.verify_mesh(bayonet)
        self.assertAlmostEqual(rep_bay["bbox_max"][2], 36.0, places=3)
        z_flange_top = 25.0
        z_02_top = max(z for _, _, z in pts_02)  # 14.5 mm
        z_neck_tip_in_02 = z_02_top - spec["neck_h_mm"]  # 3.5 mm (> 3.0 mm floor ring)
        self.assertGreater(z_neck_tip_in_02, 3.0)
        z_lug_top_in_02 = z_02_top - spec["lug_z_start_mm"]  # 9.1 mm (< 9.6 mm ledge bottom at entry)
        self.assertLess(z_lug_top_in_02, 9.6)

        # Verify 07 coaxial bore clears male 18mm bore (r=9.0)
        _, tris_07 = sw.read_binary_stl(ref_07)
        pts_07 = [pt for tri in tris_07 for pt in tri]
        center_bore_07 = [
            math.hypot(x, y)
            for x, y, z in pts_07
            if 10.0 <= z <= 14.5 and 5.0 <= math.hypot(x, y) <= 15.0
        ]
        self.assertGreaterEqual(min(center_bore_07), 9.2)

        # Verify 12 rear compute blade enclosure shares exact bayonet Z/radial envelope
        _, tris_12 = sw.read_binary_stl(ref_12)
        pts_12 = [pt for tri in tris_12 for pt in tri]
        self.assertAlmostEqual(max(z for _, _, z in pts_12), 36.0, places=2)
        flange_pts_12 = [
            math.hypot(x, y)
            for x, y, z in pts_12
            if 21.59 <= z <= 25.01 and 34.0 <= math.hypot(x, y) <= 38.0
        ]
        self.assertTrue(flange_pts_12)
        self.assertAlmostEqual(max(flange_pts_12), 36.55, places=2)
        lug_pts_12 = [
            (math.hypot(x, y), z)
            for x, y, z in pts_12
            if z > 25.1 and math.hypot(x, y) > 23.5
        ]
        self.assertTrue(lug_pts_12)
        self.assertAlmostEqual(max(r for r, _ in lug_pts_12), 28.2, places=2)
        self.assertAlmostEqual(min(z for _, z in lug_pts_12), 30.4, places=2)
        self.assertAlmostEqual(max(z for _, z in lug_pts_12), 35.1, places=2)
        # Confirm our build_male_twistlock_bayonet(z_flange_base=21.6, flange_h=3.4) matches 1:1
        pts_bay = [pt for tri in bayonet.all_triangles() for pt in tri]
        bay_lugs = [(math.hypot(x, y), z) for x, y, z in pts_bay if z > 25.1 and math.hypot(x, y) > 23.5]
        self.assertAlmostEqual(max(r for r, _ in bay_lugs), 28.2, places=3)
        self.assertAlmostEqual(min(z for _, z in bay_lugs), 30.4, places=3)
        self.assertAlmostEqual(max(z for _, z in bay_lugs), 35.1, places=3)


class TestStaticHygieneAndPureStdlib(unittest.TestCase):
    def test_creative_common_imports_stdlib_only(self) -> None:
        source = (ROOT_DIR / "creative_common.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imported.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        allowed = set(sys.stdlib_module_names) | {"__future__"}
        disallowed = imported - allowed
        self.assertEqual(disallowed, set(), f"Non-stdlib imports in creative_common.py: {disallowed}")

    def test_zero_home_path_literals_and_zero_md_files(self) -> None:
        home_str = str(Path.home())
        m1_files = [
            ROOT_DIR / "creative_common.py",
            ROOT_DIR / "stl_watertight.py",
            ROOT_DIR / "tests" / "__init__.py",
            ROOT_DIR / "tests" / "test_core.py",
        ]
        for path in m1_files:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(home_str, text, f"Home path leak found in {path.name}")
        md_files = list(ROOT_DIR.rglob("*.md"))
        self.assertEqual(md_files, [], f"Forbidden .md files found: {md_files}")


if __name__ == "__main__":
    unittest.main()
