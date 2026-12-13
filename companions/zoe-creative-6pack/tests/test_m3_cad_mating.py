"""M3 CAD geometry, 1:1 bayonet mating, static hygiene, and Playwright viewer tests."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import re
import shutil
import socketserver
import struct
import subprocess
import sys
import threading
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler

import numpy as np
from PIL import Image

ROOT_DIR = Path(__file__).resolve().parent.parent
CAD_DIR = ROOT_DIR / "hardware" / "cad"
STL_DIR = CAD_DIR / "stl"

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

PARTS_EXPECTED = (
    ("14", "14_twistlock_solar_battery_puck.stl", "14_twistlock_solar_battery_puck.scad"),
    ("15", "15_twistlock_rotary_macro_dial.stl", "15_twistlock_rotary_macro_dial.scad"),
    ("16", "16_twistlock_comms_sdr_pod.stl", "16_twistlock_comms_sdr_pod.scad"),
)


def _resolve_playwright_env() -> tuple[Path, Path, Path] | None:
    home = Path.home()
    node_env = os.environ.get("NODE_BIN")
    default_node = home / ".nvm" / "versions" / "node" / "v24.16.0" / "bin" / "node"
    if node_env:
        node_bin = Path(node_env)
    elif default_node.is_file():
        node_bin = default_node
    else:
        found = shutil.which("node")
        node_bin = Path(found) if found else default_node

    pw_env = os.environ.get("PLAYWRIGHT_DIR")
    pw_dir = (
        Path(pw_env)
        if pw_env
        else (home / ".agents" / "skills" / "playwright-skill" / "node_modules" / "playwright")
    )

    chrome_env = os.environ.get("CHROME_BIN")
    if chrome_env:
        chrome_bin = Path(chrome_env)
    else:
        found_chrome = shutil.which("google-chrome")
        chrome_bin = Path(found_chrome) if found_chrome else Path("/usr/bin/google-chrome")

    if node_bin.is_file() and pw_dir.is_dir() and chrome_bin.is_file():
        return node_bin, pw_dir, chrome_bin
    return None


def _points_in_mesh_z_ray(points: np.ndarray, tris: np.ndarray) -> np.ndarray:
    """Vectorized +Z ray signed-winding test for closed multi-shell watertight meshes.

    Returns True iff signed Z-winding > 0 (exact Boolean union membership even when
    two closed positive-volume sub-shells overlap).
    """
    if len(points) == 0:
        return np.zeros(0, dtype=bool)
    v0 = tris[:, 0, :]
    v1 = tris[:, 1, :]
    v2 = tris[:, 2, :]

    tri_xmin = np.minimum(np.minimum(v0[:, 0], v1[:, 0]), v2[:, 0])
    tri_xmax = np.maximum(np.maximum(v0[:, 0], v1[:, 0]), v2[:, 0])
    tri_ymin = np.minimum(np.minimum(v0[:, 1], v1[:, 1]), v2[:, 1])
    tri_ymax = np.maximum(np.maximum(v0[:, 1], v1[:, 1]), v2[:, 1])
    tri_zmax = np.maximum(np.maximum(v0[:, 2], v1[:, 2]), v2[:, 2])

    e1 = v1 - v0
    e2 = v2 - v0
    # n_z = (e1 x e2)_z = e1_x * e2_y - e1_y * e2_x; for ray dir=(0,0,1), det = -n_z
    n_z = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    det = -n_z
    valid_tri = np.abs(det) > 1e-12

    inside = np.zeros(len(points), dtype=bool)
    # Deterministic tiny XY jitter avoids exact edge/vertex ray grazing
    px_arr = points[:, 0] + 1.37e-5
    py_arr = points[:, 1] + 2.19e-5
    pz_arr = points[:, 2]

    for idx in range(len(points)):
        px = px_arr[idx]
        py = py_arr[idx]
        pz = pz_arr[idx]
        mask = (
            valid_tri
            & (tri_xmin <= px)
            & (px <= tri_xmax)
            & (tri_ymin <= py)
            & (py <= tri_ymax)
            & (tri_zmax > pz)
        )
        if not np.any(mask):
            continue
        m_v0 = v0[mask]
        m_e1 = e1[mask]
        m_e2 = e2[mask]
        m_det = det[mask]
        m_nz = n_z[mask]
        inv_det = 1.0 / m_det

        tx = px - m_v0[:, 0]
        ty = py - m_v0[:, 1]
        tz = pz - m_v0[:, 2]

        u = (tx * (-m_e2[:, 1]) + ty * m_e2[:, 0]) * inv_det
        hit = (u >= 0.0) & (u <= 1.0)
        if not np.any(hit):
            continue

        tx = tx[hit]
        ty = ty[hit]
        tz = tz[hit]
        h_e1 = m_e1[hit]
        h_e2 = m_e2[hit]
        h_inv = inv_det[hit]
        h_nz = m_nz[hit]

        qx = ty * h_e1[:, 2] - tz * h_e1[:, 1]
        qy = tz * h_e1[:, 0] - tx * h_e1[:, 2]
        qz = tx * h_e1[:, 1] - ty * h_e1[:, 0]

        v_bary = qz * h_inv
        hit2 = (v_bary >= 0.0) & ((u[hit] + v_bary) <= 1.0)
        if not np.any(hit2):
            continue

        t_dist = (
            h_e2[hit2, 0] * qx[hit2]
            + h_e2[hit2, 1] * qy[hit2]
            + h_e2[hit2, 2] * qz[hit2]
        ) * h_inv[hit2]
        valid_hits = t_dist > 1e-7
        if not np.any(valid_hits):
            continue
        winding = int(np.sum(np.where(h_nz[hit2][valid_hits] > 0.0, 1, -1)))
        inside[idx] = winding > 0
    return inside


class _QuietHTTPHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class _ThreadingHTTPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True


class TestM3ArtifactsAndManifest(unittest.TestCase):
    def test_required_files_exist_and_under_size_limit(self) -> None:
        required = [
            CAD_DIR / "generate_snap_on_pack.py",
            CAD_DIR / "addon_blueprint_preview.png",
            CAD_DIR / "manifest.json",
            CAD_DIR / "ADDON_PRINT_GUIDE.txt",
            ROOT_DIR / "cad_viewer.html",
        ]
        for _, stl_name, scad_name in PARTS_EXPECTED:
            required.append(STL_DIR / stl_name)
            required.append(CAD_DIR / scad_name)
        for p in required:
            self.assertTrue(p.is_file(), f"Missing M3 deliverable: {p}")
            self.assertLess(p.stat().st_size, 50_000_000, f"File >= 50MB: {p}")

    def test_blueprint_preview_png_valid(self) -> None:
        png_path = CAD_DIR / "addon_blueprint_preview.png"
        with Image.open(png_path) as im:
            im.verify()
        with Image.open(png_path) as im2:
            self.assertEqual(im2.format, "PNG")
            self.assertEqual(im2.mode, "RGB")
            self.assertEqual(im2.size, (1156, 958))
            arr = np.asarray(im2)
            self.assertGreater(int(arr.std()), 10)

    def test_manifest_epistemic_and_part_consistency(self) -> None:
        raw = (CAD_DIR / "manifest.json").read_text(encoding="utf-8")
        doc = json.loads(raw)
        cc.canonical_json_bytes(doc)

        self.assertEqual(doc["kit_part"], 4)
        for k, v in cc.EPISTEMIC_BASE.items():
            self.assertEqual(doc[k], v, f"Root epistemic key {k} mismatch")

        self.assertEqual(doc["twistlock_spec"], sw.TWISTLOCK_72MM_SPEC)
        self.assertIn("mating_tolerances_mm", doc)
        parts = doc["parts"]
        self.assertEqual(len(parts), 3)
        self.assertEqual([p["part_id"] for p in parts], ["14", "15", "16"])

        for p, (pid, stl_name, scad_name) in zip(parts, PARTS_EXPECTED):
            self.assertEqual(p["part_id"], pid)
            self.assertEqual(p["file"], stl_name)
            self.assertEqual(p["scad_source"], scad_name)
            self.assertEqual(p["kit_part"], 4)
            self.assertTrue(p["watertight"])
            self.assertEqual(p["open_edges"], 0)
            self.assertEqual(p["non_manifold_edges"], 0)
            self.assertEqual(p["degenerate_tris"], 0)
            self.assertLessEqual(p["max_radius_mm"], 40.0)
            self.assertGreater(p["signed_volume_cm3"], 30.0)
            self.assertEqual(p["bytes"], (STL_DIR / stl_name).stat().st_size)
            for k, v in cc.EPISTEMIC_BASE.items():
                self.assertEqual(p[k], v, f"Part {pid} epistemic key {k} mismatch")

    def test_scad_and_print_guide_content(self) -> None:
        required_scad_tokens = (
            "$fn = 64;",
            "bayonet_flange_r",
            "bayonet_neck_r",
            "bayonet_cable_bore_r",
            "bayonet_lug_r_out",
            "helical_bayonet_lug",
            "36.0",
            "23.0",
            "9.0",
            "28.2",
        )
        for _, _, scad_name in PARTS_EXPECTED:
            txt = (CAD_DIR / scad_name).read_text(encoding="utf-8")
            for tok in required_scad_tokens:
                self.assertIn(tok, txt, f"{scad_name} missing token {tok!r}")

        guide = (CAD_DIR / "ADDON_PRINT_GUIDE.txt").read_text(encoding="utf-8")
        for expected in (
            "Tree supports touching buildplate ONLY",
            "4 walls (1.6 mm",
            "35% Gyroid",
            "PETG-CF",
            "PA12",
            "Tough PLA+",
            "72.0 mm",
            "46.0 mm",
            "18.0 mm",
            "14_twistlock_solar_battery_puck.stl",
            "15_twistlock_rotary_macro_dial.stl",
            "16_twistlock_comms_sdr_pod.stl",
        ):
            self.assertIn(expected, guide)


class TestM3WatertightMeshInvariants(unittest.TestCase):
    def test_all_three_stls_watertight_numpy_and_stdlib(self) -> None:
        for _, stl_name, _ in PARTS_EXPECTED:
            stl_path = STL_DIR / stl_name
            hdr, tris = sw.read_binary_stl(stl_path)
            self.assertEqual(len(hdr), 80)
            self.assertEqual(stl_path.stat().st_size, 84 + 50 * len(tris))

            rep_np = sw.verify_mesh(tris, _force_stdlib=False)
            rep_std = sw.verify_mesh(tris, _force_stdlib=True)

            for rep in (rep_np, rep_std):
                self.assertTrue(rep["watertight"], f"{stl_name}: {rep}")
                self.assertEqual(rep["open_edges"], 0)
                self.assertEqual(rep["non_manifold_edges"], 0)
                self.assertEqual(rep["degenerate_tris"], 0)
                self.assertGreater(rep["signed_volume_cm3"], 30.0)
                self.assertAlmostEqual(rep["bbox_min"][2], 0.0, places=3)

            self.assertEqual(rep_np["triangles"], rep_std["triangles"])
            self.assertAlmostEqual(
                rep_np["signed_volume_cm3"], rep_std["signed_volume_cm3"], places=4
            )

            arr = np.asarray(tris, dtype=np.float64)
            max_r = float(np.max(np.hypot(arr[:, :, 0], arr[:, :, 1])))
            self.assertLessEqual(max_r, 40.05, f"{stl_name} exceeds 40 mm radius: {max_r}")


class TestM3OneToOneBayonetMating(unittest.TestCase):
    @unittest.skipUnless(REF_CAD_DIR.is_dir(), "Reference CAD STL directory not present")
    def test_1_to_1_mating_and_3d_raycast_clearance_vs_02_and_07(self) -> None:
        ref_02_path = REF_CAD_DIR / "02_twistlock_receiver_female.stl"
        ref_07_path = REF_CAD_DIR / "07_center_oled_chassis_cradle.stl"
        self.assertTrue(ref_02_path.is_file())
        self.assertTrue(ref_07_path.is_file())

        _, tris_02_list = sw.read_binary_stl(ref_02_path)
        _, tris_07_list = sw.read_binary_stl(ref_07_path)
        tris_02 = np.asarray(tris_02_list, dtype=np.float64)
        tris_07 = np.asarray(tris_07_list, dtype=np.float64)

        # Sample points on each male bayonet's neck (z=0.5..10.9, r=22.9) and
        # 3x helical lugs (flipped angles -44..-4 deg mod 120, r=26.6, z=1.5..4.0)
        neck_pts_list: list[tuple[float, float, float]] = []
        for deg in range(0, 360, 15):
            rad = math.radians(deg)
            for z in (0.6, 5.5, 10.6):
                neck_pts_list.append((22.9 * math.cos(rad), 22.9 * math.sin(rad), z))
        neck_pts = np.asarray(neck_pts_list, dtype=np.float64)

        lug_pts_list: list[tuple[float, float, float]] = []
        for k in range(3):
            for u_deg in (-42.0, -24.0, -6.0):
                ang = math.radians(k * 120.0 + u_deg)
                # Mid-thickness inside flipped lug at u in (0.12..0.88)
                lug_pts_list.append((26.4 * math.cos(ang), 26.4 * math.sin(ang), 3.0))
        lug_pts = np.asarray(lug_pts_list, dtype=np.float64)

        def _xform_pts(pts: np.ndarray, rot_z_deg: float, z_off: float) -> np.ndarray:
            a = math.radians(rot_z_deg)
            ca, sa = math.cos(a), math.sin(a)
            out = np.empty_like(pts)
            out[:, 0] = pts[:, 0] * ca - pts[:, 1] * sa
            out[:, 1] = pts[:, 0] * sa + pts[:, 1] * ca
            out[:, 2] = pts[:, 2] + z_off
            return out

        for _, stl_name, _ in PARTS_EXPECTED:
            _, tris_part_list = sw.read_binary_stl(STL_DIR / stl_name)
            tris_part = np.asarray(tris_part_list, dtype=np.float64)
            pts_part = tris_part.reshape(-1, 3)
            r_part = np.hypot(pts_part[:, 0], pts_part[:, 1])
            z_part = pts_part[:, 2]

            # 1. Verify exact -Z bayonet envelope in generated STL
            flange_r = r_part[(z_part >= 10.99) & (z_part <= 14.41) & (r_part >= 34.0) & (r_part <= 37.0)]
            self.assertTrue(len(flange_r) > 0, f"{stl_name} missing 72mm flange")
            self.assertAlmostEqual(float(flange_r.max()), 36.55, places=2)

            neck_r = r_part[(z_part >= 0.0) & (z_part <= 11.41) & (r_part >= 22.5) & (r_part <= 23.2)]
            self.assertTrue(len(neck_r) > 0, f"{stl_name} missing 46mm neck")
            self.assertAlmostEqual(float(neck_r.max()), 23.0, places=2)

            lug_mask = (z_part >= 0.8) & (z_part <= 5.7) & (r_part > 23.5) & (r_part <= 28.5)
            self.assertTrue(np.any(lug_mask), f"{stl_name} missing helical lugs")
            self.assertAlmostEqual(float(r_part[lug_mask].max()), 28.2, places=2)

            bore_mask = (z_part >= 0.0) & (z_part <= 14.4) & (r_part >= 8.5) & (r_part <= 9.3)
            self.assertTrue(np.any(bore_mask), f"{stl_name} missing 18mm bore")
            self.assertGreaterEqual(float(r_part[bore_mask].min()), 9.0 - 1e-3)

            # Confirm the sample lug/neck points actually lie inside the generated STL itself
            self.assertTrue(
                bool(np.all(_points_in_mesh_z_ray(neck_pts, tris_part))),
                f"{stl_name} neck points not inside part mesh",
            )
            self.assertTrue(
                bool(np.all(_points_in_mesh_z_ray(lug_pts, tris_part))),
                f"{stl_name} lug points not inside part mesh",
            )

            # 2. Entry drop-in at rot_z = +54 deg (dz = 0, 4, 8 mm): 0 collisions with 02
            all_bay_pts = np.vstack([neck_pts, lug_pts])
            for dz in (0.0, 4.0, 8.0):
                probe = _xform_pts(all_bay_pts, 54.0, 3.5 + dz)
                hits = _points_in_mesh_z_ray(probe, tris_02)
                self.assertFalse(
                    bool(np.any(hits)),
                    f"{stl_name} entry collision with 02 at dz={dz}: {int(hits.sum())} hits",
                )

            # 3. Seated twist sweep (48..120 deg at dz=0): 0 collisions with 02
            for rot_deg in (48.0, 60.0, 75.0, 90.0, 105.0, 120.0):
                probe = _xform_pts(all_bay_pts, rot_deg, 3.5)
                hits = _points_in_mesh_z_ray(probe, tris_02)
                self.assertFalse(
                    bool(np.any(hits)),
                    f"{stl_name} seated collision with 02 at rot={rot_deg}: {int(hits.sum())} hits",
                )

            # 4. Pull-out retention when twisted into lock (99..114 deg, pulled +2.0..+7.0 mm)
            #    Lugs sit under 02's 56..116 deg locking ledges (z_02 = 9.6..14.5)
            retention_hits = 0
            for rot_deg in (99.0, 108.0, 114.0):
                for pull_dz in (6.5, 7.5):
                    probe = _xform_pts(lug_pts, rot_deg, 3.5 + pull_dz)
                    hits = _points_in_mesh_z_ray(probe, tris_02)
                    retention_hits += int(np.sum(hits))
            self.assertGreater(
                retention_hits,
                0,
                f"{stl_name} failed pull-out retention against 02 locking ledges",
            )

            # 5. 360-deg clearance of upper pod body (z >= 14.0) against 07 Cradle (z_07 = z_part + 17.5)
            body_pts = pts_part[z_part >= 13.9][::17]  # representative dense subsample
            for twist in range(0, 360, 45):
                probe_07 = _xform_pts(body_pts, float(twist), 17.5)
                hits_07 = _points_in_mesh_z_ray(probe_07, tris_07)
                self.assertFalse(
                    bool(np.any(hits_07)),
                    f"{stl_name} collided with 07 cradle at twist={twist} deg",
                )
                # Keep-out check against 03 Pen-Clicker saddle zone (y >= 43.0, |x| <= 21.0)
                in_03 = (probe_07[:, 1] >= 43.0) & (np.abs(probe_07[:, 0]) <= 21.0)
                self.assertFalse(
                    bool(np.any(in_03)),
                    f"{stl_name} encroached on 03 Pen-Clicker keep-out zone at twist={twist} deg",
                )


class TestM3CadViewerPlaywright(unittest.TestCase):
    def test_cad_viewer_interactive_in_headless_chrome(self) -> None:
        env_tools = _resolve_playwright_env()
        if env_tools is None:
            self.skipTest("Node / Playwright / Chrome toolchain not available")
        node_bin, pw_dir, chrome_bin = env_tools

        handler = partial(_QuietHTTPHandler, directory=str(ROOT_DIR))
        server = _ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        js_script = """
import { pathToFileURL } from 'node:url';
import path from 'node:path';

const { chromium } = await import(pathToFileURL(path.join(process.env.PLAYWRIGHT_DIR, 'index.mjs')).href);
const url = process.env.TARGET_URL;
const chromeBin = process.env.CHROME_BIN;

const consoleErrors = [];
const pageErrors = [];
const failedRequests = [];
const externalUrls = [];

const browser = await chromium.launch({
  executablePath: chromeBin,
  headless: true,
  args: ['--no-sandbox', '--disable-gpu'],
});
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 } });
  page.on('console', msg => {
    if (msg.type() === 'error') consoleErrors.push(msg.text());
  });
  page.on('pageerror', err => pageErrors.push(String(err)));
  page.on('requestfailed', req => failedRequests.push(`${req.url()} (${req.failure()?.errorText || 'failed'})`));
  page.on('request', req => {
    const u = req.url();
    if (!u.startsWith('http://127.0.0.1:') && !u.startsWith('data:')) {
      externalUrls.push(u);
    }
  });

  await page.goto(url, { waitUntil: 'networkidle' });
  await page.waitForSelector('#partList .part-btn');

  const hubHref = await page.getAttribute('a.nav-back', 'href');
  if (hubHref !== 'index.html') throw new Error(`Expected back-link index.html, got ${hubHref}`);

  const canvasStats = async () => page.evaluate(() => {
    const cv = document.getElementById('cv');
    const ctx = cv.getContext('2d');
    const d = ctx.getImageData(0, 0, cv.width, cv.height).data;
    const colors = new Set();
    let hash = 0;
    for (let i = 0; i < d.length; i += 4 * 17) {
      const k = (d[i] << 16) | (d[i + 1] << 8) | d[i + 2];
      colors.add(k);
      hash = (hash * 31 + k) >>> 0;
    }
    return { width: cv.width, height: cv.height, uniqueColors: colors.size, hash };
  });

  const s0 = await canvasStats();
  if (s0.uniqueColors < 8) throw new Error(`Canvas appears blank: ${JSON.stringify(s0)}`);

  // Switch across all 3 parts (14 -> 15 -> 16)
  const btnCount = await page.locator('#partList .part-btn').count();
  if (btnCount !== 3) throw new Error(`Expected 3 part buttons, got ${btnCount}`);

  await page.click('#partList .part-btn[data-part-id="15"]');
  await page.waitForTimeout(80);
  const info15 = await page.textContent('#partInfo');
  const dl15 = await page.getAttribute('#dlLink', 'href');
  if (!info15.includes('15_twistlock_rotary_macro_dial.stl')) throw new Error(`Part 15 switch failed: ${info15}`);
  if (dl15 !== 'hardware/cad/stl/15_twistlock_rotary_macro_dial.stl') throw new Error(`Part 15 dl href: ${dl15}`);
  const s15 = await canvasStats();
  if (s15.hash === s0.hash) throw new Error('Canvas did not change when switching to Part 15');

  await page.click('#partList .part-btn[data-part-id="16"]');
  await page.waitForTimeout(80);
  const info16 = await page.textContent('#partInfo');
  if (!info16.includes('16_twistlock_comms_sdr_pod.stl')) throw new Error(`Part 16 switch failed: ${info16}`);
  const s16 = await canvasStats();

  // Drag rotate on canvas
  const box = await page.locator('#cv').boundingBox();
  await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.68, box.y + box.height * 0.40, { steps: 6 });
  await page.mouse.up();
  await page.waitForTimeout(80);
  const sRot = await canvasStats();
  if (sRot.hash === s16.hash) throw new Error('Canvas did not update after pointer drag orbit');

  // Toggle Mating Gauge, test Twist 0 deg Entry vs 45 deg Locked, Wireframe, Z-Slice, and Reset View
  await page.click('#btnGauge');
  await page.waitForTimeout(60);
  const sGauge = await canvasStats();
  if (sGauge.hash === sRot.hash) throw new Error('Canvas did not update after Mating Gauge toggle');

  const inspectMatingKinematics = async () => page.evaluate(() => {
    const meta = DATA.manifest[curIdx];
    const m = DATA.meshes[meta.file];
    const [cx, cy, cz] = m.center;
    const sp = m.span;
    const v = m.verts;
    const rotDeg = computeMaleTwistDeg(twistDeg);
    const rotRad = (rotDeg * Math.PI) / 180;
    const c = Math.cos(rotRad);
    const s = Math.sin(rotRad);

    const lugAnglesMod120 = [];
    for (let i = 0; i < v.length; i += 3) {
      const x = v[i] * sp + cx;
      const y = v[i + 1] * sp + cy;
      const z = v[i + 2] * sp + cz;
      const r = Math.hypot(x, y);
      if (r > 23.5 && r < 28.5 && z > 0.5 && z < 6.0) {
        const xr = x * c - y * s;
        const yr = x * s + y * c;
        let deg = (Math.atan2(yr, xr) * 180) / Math.PI;
        deg = ((deg + 4) % 120 + 120) % 120 - 4;
        lugAnglesMod120.push(Number(deg.toFixed(2)));
      }
    }
    const minLug = Math.min(...lugAnglesMod120);
    const maxLug = Math.max(...lugAnglesMod120);
    const ledgeStart = RECEIVER_LEDGE_OFFSET_DEG;
    const ledgeEnd = RECEIVER_LEDGE_OFFSET_DEG + RECEIVER_LEDGE_SPAN_DEG;
    const overlapDeg = Math.max(0, Math.min(maxLug, ledgeEnd) - Math.max(minLug, ledgeStart));
    return {
      gaugeOn,
      twistDeg,
      rotDeg,
      ledgeStart,
      ledgeEnd,
      ledgeZ: RECEIVER_LEDGE_Z_MM,
      minLug,
      maxLug,
      overlapDeg: Number(overlapDeg.toFixed(2)),
      lugVertCount: lugAnglesMod120.length,
    };
  });

  const kLockedInit = await inspectMatingKinematics();
  if (!kLockedInit.gaugeOn || kLockedInit.twistDeg !== 45) {
    throw new Error(`Expected gauge active at 45 deg, got ${JSON.stringify(kLockedInit)}`);
  }
  if (kLockedInit.ledgeStart !== 56 || kLockedInit.ledgeEnd !== 116) {
    throw new Error(`Expected stationary 02 ledges [56, 116], got ${JSON.stringify(kLockedInit)}`);
  }
  if (kLockedInit.ledgeZ < 6.1 || kLockedInit.ledgeZ > 11.0) {
    throw new Error(`Expected ledge Z in [6.1, 11.0] mm, got ${kLockedInit.ledgeZ}`);
  }
  if (kLockedInit.minLug < 56 || kLockedInit.maxLug > 116 || kLockedInit.overlapDeg < 47.0) {
    throw new Error(`Expected full lock overlap at 45 deg Locked, got ${JSON.stringify(kLockedInit)}`);
  }

  await page.locator('#twistSlider').fill('0');
  await page.locator('#twistSlider').dispatchEvent('input');
  await page.waitForTimeout(60);
  const twistEntryText = await page.textContent('#twistVal');
  if (!twistEntryText.includes('0° Entry')) throw new Error(`Twist entry label failed: ${twistEntryText}`);
  const sTwistEntry = await canvasStats();
  if (sTwistEntry.hash === sGauge.hash) throw new Error('Canvas did not update at 0 deg Entry');

  const kEntry = await inspectMatingKinematics();
  if (kEntry.ledgeStart !== 56 || kEntry.ledgeEnd !== 116) {
    throw new Error(`02 ledges shifted during twist: ${JSON.stringify(kEntry)}`);
  }
  if (kEntry.minLug <= -4 || kEntry.maxLug >= 56 || kEntry.overlapDeg !== 0) {
    throw new Error(`Expected 0 deg ledge overlap in open entry bay (-4, 56) at 0 deg Entry, got ${JSON.stringify(kEntry)}`);
  }

  await page.locator('#twistSlider').fill('45');
  await page.locator('#twistSlider').dispatchEvent('input');
  await page.waitForTimeout(60);
  const twistLockText = await page.textContent('#twistVal');
  if (!twistLockText.includes('45° Locked')) throw new Error(`Twist locked label failed: ${twistLockText}`);
  const sTwistLock = await canvasStats();
  if (sTwistLock.hash === sTwistEntry.hash) throw new Error('Canvas did not update back to 45 deg Locked');
  if (sTwistLock.hash !== sGauge.hash) throw new Error('45 deg Locked hash mismatch after round-trip');

  await page.click('#btnWire');
  await page.waitForTimeout(60);
  const sWire = await canvasStats();
  if (sWire.hash === sGauge.hash) throw new Error('Canvas did not update after Wireframe toggle');

  await page.locator('#zSliceSlider').fill('45');
  await page.locator('#zSliceSlider').dispatchEvent('input');
  await page.waitForTimeout(60);
  const sliceText = await page.textContent('#zSliceVal');
  if (!sliceText.includes('45%')) throw new Error(`Slice label failed: ${sliceText}`);
  const sSlice = await canvasStats();
  if (sSlice.hash === sWire.hash) throw new Error('Canvas did not update after Z-slice slider');

  await page.click('#btnReset');
  await page.waitForTimeout(60);
  const sReset = await canvasStats();
  if (sReset.hash !== s16.hash) throw new Error('Reset View did not restore default view');

  console.log(JSON.stringify({
    ok: true,
    consoleErrors,
    pageErrors,
    failedRequests,
    externalUrls,
    s0,
    s15,
    s16,
    sRot,
    sGauge,
    sWire,
    sSlice,
    sReset,
  }));
} finally {
  await browser.close();
}
"""
        env = dict(os.environ)
        env["PLAYWRIGHT_DIR"] = str(pw_dir)
        env["CHROME_BIN"] = str(chrome_bin)
        env["TARGET_URL"] = f"http://127.0.0.1:{port}/cad_viewer.html"
        try:
            proc = subprocess.run(
                [str(node_bin), "--input-type=module", "-e", js_script],
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                0,
                f"Playwright script failed (rc={proc.returncode}):\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
            )
            res = json.loads(proc.stdout.strip().splitlines()[-1])
            self.assertTrue(res["ok"])
            self.assertEqual(res["consoleErrors"], [])
            self.assertEqual(res["pageErrors"], [])
            self.assertEqual(res["failedRequests"], [])
            self.assertEqual(res["externalUrls"], [])
        finally:
            server.shutdown()
            server.server_close()


class TestM3StaticHygiene(unittest.TestCase):
    def test_zero_md_zero_home_leaks_zero_cdns_zero_autoplay(self) -> None:
        md_files = list(ROOT_DIR.rglob("*.md"))
        self.assertEqual(md_files, [], f"Forbidden .md files found: {md_files}")

        home_str = str(Path.home())
        m3_files = [
            CAD_DIR / "generate_snap_on_pack.py",
            CAD_DIR / "14_twistlock_solar_battery_puck.scad",
            CAD_DIR / "15_twistlock_rotary_macro_dial.scad",
            CAD_DIR / "16_twistlock_comms_sdr_pod.scad",
            CAD_DIR / "manifest.json",
            CAD_DIR / "ADDON_PRINT_GUIDE.txt",
            ROOT_DIR / "cad_viewer.html",
            Path(__file__).resolve(),
        ]
        for p in m3_files:
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn(home_str, txt, f"Home path leak in {p}")
            self.assertLess(p.stat().st_size, 50_000_000, f"Oversized file: {p}")

        viewer_txt = (ROOT_DIR / "cad_viewer.html").read_text(encoding="utf-8")
        self.assertIsNone(
            re.search(r"https?://|//cdn", viewer_txt, re.IGNORECASE),
            "External URL found in cad_viewer.html",
        )
        self.assertIsNone(
            re.search(r"\bautoplay\b|AudioContext", viewer_txt, re.IGNORECASE),
            "Forbidden autoplay/audio found in cad_viewer.html",
        )


if __name__ == "__main__":
    unittest.main()
