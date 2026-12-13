"""Unit, pure-stdlib, STL geometry, hygiene, and Playwright browser tests for M4 (R4, R6, R7)."""

from __future__ import annotations

import ast
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
import zlib

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import creative_common as cc  # noqa: E402
import stl_watertight as sw  # noqa: E402
import haeckel_studio as hs  # noqa: E402
import pocket_zine as pz  # noqa: E402
import biomimetics_sketchbook as bs  # noqa: E402

M4_FILES = (
    "haeckel_studio.py",
    "haeckel_studio.html",
    "pocket_zine.py",
    "pocket_zine.html",
    "assets/pocket_frontier_zine.svg",
    "biomimetics_sketchbook.py",
    "biomimetics_sketchbook.html",
    "tests/test_m4_science_print.py",
)

M4_PY_MODULES = (
    "haeckel_studio.py",
    "pocket_zine.py",
    "biomimetics_sketchbook.py",
)


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _validate_png_bytes(data: bytes) -> tuple[int, int, int]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise AssertionError("Missing PNG magic signature")
    pos = 8
    ihdr: tuple[int, int, int, int, int, int, int] | None = None
    idat_parts: list[bytes] = []
    saw_iend = False
    while pos + 12 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        ctype = data[pos + 4 : pos + 8]
        payload = data[pos + 8 : pos + 8 + length]
        crc_got = struct.unpack_from(">I", data, pos + 8 + length)[0]
        crc_exp = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if crc_got != crc_exp:
            raise AssertionError(f"PNG CRC mismatch in {ctype!r}")
        pos += 12 + length
        if ctype == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", payload)
        elif ctype == b"IDAT":
            idat_parts.append(payload)
        elif ctype == b"IEND":
            saw_iend = True
            break
    if ihdr is None or not saw_iend or not idat_parts:
        raise AssertionError("Missing IHDR/IDAT/IEND chunks")
    width, height, depth, color_type, _, _, _ = ihdr
    if depth != 8 or color_type != 6:
        raise AssertionError(f"Expected RGBA8 PNG, got depth={depth} color_type={color_type}")
    idat = b"".join(idat_parts)
    raw = zlib.decompress(idat)
    if len(raw) != height * (1 + width * 4):
        raise AssertionError("Unexpected decompressed RGBA scanline byte length")
    return width, height, len(idat)


def _validate_braille_72col(text: str) -> int:
    lines = text.rstrip("\r\n").splitlines()
    braille_lines: list[str] = []
    for line in lines:
        s = line.strip()
        if s.startswith("\u2502") and s.endswith("\u2502") and len(s) >= 2:
            s = s[1:-1]
        if s and all(0x2800 <= ord(ch) <= 0x28FF for ch in s):
            if len(s) != 72:
                raise AssertionError(f"Expected 72 Braille columns, got {len(s)}")
            braille_lines.append(s)
    if len(braille_lines) < 12:
        raise AssertionError(f"Too few Braille rows: {len(braille_lines)}")
    non_blank = sum(1 for row in braille_lines for ch in row if ord(ch) != 0x2800)
    if non_blank < 20:
        raise AssertionError(f"Braille plate nearly blank ({non_blank} non-blank cells)")
    return non_blank


def _resolve_browser_toolchain() -> tuple[str, str, str]:
    home = Path.home()
    node_env = os.environ.get("NODE_BIN")
    if node_env and Path(node_env).is_file():
        node_bin = node_env
    else:
        nvm_nodes = sorted((home / ".nvm" / "versions" / "node").glob("*/bin/node"))
        node_bin = str(nvm_nodes[-1]) if nvm_nodes else (shutil.which("node") or "")

    pw_env = os.environ.get("PLAYWRIGHT_DIR")
    if pw_env:
        pw_path = Path(pw_env)
        pw_mod = str(pw_path if pw_path.name == "playwright" else pw_path / "playwright")
    else:
        pw_mod = str(home / ".agents" / "skills" / "playwright-skill" / "node_modules" / "playwright")

    chrome_env = os.environ.get("CHROME_BIN")
    chrome_bin = chrome_env or shutil.which("google-chrome") or "/usr/bin/google-chrome"
    return node_bin, pw_mod, chrome_bin


class TestM4StdlibAndHygiene(unittest.TestCase):
    def test_ast_stdlib_only_for_m4_python_modules(self) -> None:
        local_mods = {p.stem for p in ROOT_DIR.glob("*.py")}
        allowed = set(sys.stdlib_module_names) | {"__future__"} | local_mods
        for fname in M4_PY_MODULES:
            path = ROOT_DIR / fname
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            bad: list[str] = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if top not in allowed:
                            bad.append(top)
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    top = node.module.split(".")[0]
                    if top not in allowed:
                        bad.append(top)
            self.assertEqual(bad, [], f"Forbidden imports in {fname}: {bad}")

    def test_isolated_subprocess_with_numpy_and_pil_blocked(self) -> None:
        code = (
            "import sys\n"
            "for m in ('numpy', 'PIL', 'Pillow'): sys.modules[m] = None\n"
            "import haeckel_studio as hs, pocket_zine as pz, biomimetics_sketchbook as bs, stl_watertight as sw\n"
            "p = hs.generate_plate('cajal', seed=7, size=64, order=8, palette='blueprint')\n"
            "assert p['png_bytes'].startswith(b'\\x89PNG')\n"
            "z = pz.generate_zine_svg()\n"
            "assert 'CENTER SLIT' in z\n"
            "for s in ('nautilus', 'dragonfly', 'maple', 'honeycomb', 'cajal'):\n"
            "    sp = bs.generate_specimen(s)\n"
            "    assert sp['mesh_report']['watertight']\n"
            "print('ISOLATED_OK')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"Isolated stdlib check failed:\n{proc.stderr}")
        self.assertIn("ISOLATED_OK", proc.stdout)

    def test_static_hygiene_zero_md_zero_home_leaks_zero_cdn(self) -> None:
        md_files = [p for p in ROOT_DIR.rglob("*") if p.is_file() and p.suffix.lower() == ".md" and ".git" not in p.parts]
        self.assertEqual(md_files, [], f"Forbidden .md files in repo: {md_files}")

        home_str = str(Path.home())
        home_re = re.compile(r"/" + r"home/[a-zA-Z0-9_.-]+")
        cdn_re = re.compile(r"(?:http" + r"s?://)", re.IGNORECASE)
        w3c = "http" + "://www.w3.org/"

        for rel in M4_FILES:
            fpath = ROOT_DIR / rel
            self.assertTrue(fpath.is_file(), f"Missing M4 file: {rel}")
            txt = fpath.read_text(encoding="utf-8")
            self.assertNotIn(home_str, txt, f"Home dir leak in {rel}")
            self.assertIsNone(home_re.search(txt), f"Home pattern leak in {rel}")
            if fpath.suffix.lower() in (".html", ".svg"):
                cleaned = txt.replace(w3c, "")
                self.assertIsNone(cdn_re.search(cleaned), f"External URL found in {rel}")
                self.assertNotIn("autoplay", txt.lower(), f"Autoplay found in {rel}")


class TestM4R4HaeckelStudio(unittest.TestCase):
    def test_deterministic_seed_and_all_motifs_and_palettes(self) -> None:
        self.assertEqual(hs.deterministic_seed(""), 1899)
        self.assertEqual(hs.deterministic_seed("   "), 1899)
        self.assertEqual(hs.deterministic_seed("Kunstformen"), hs.deterministic_seed("  kunstformen  "))

        svgs: set[str] = set()
        pngs: set[bytes] = set()
        for motif in hs.MOTIFS:
            for palette in ("vellum", "blueprint"):
                plate = hs.generate_plate(motif, seed=42, size=128, order=4, palette=palette)
                root = ET.fromstring(plate["svg"])
                self.assertTrue(root.tag.endswith("svg"))
                w, h, idat_len = _validate_png_bytes(plate["png_bytes"])
                self.assertEqual((w, h), (128, 128))
                self.assertGreater(idat_len, 32)
                _validate_braille_72col(plate["braille"])
                meta = plate["metadata"]
                self.assertIs(meta["executed"], False)
                self.assertIs(meta["sentience_claimed"], False)
                self.assertIs(meta["cure_claim"], False)
                self.assertEqual(meta["tokens_used"], 0)
                if palette == "vellum":
                    svgs.add(plate["svg"])
                    pngs.add(plate["png_bytes"])
        self.assertEqual(len(svgs), 4)
        self.assertEqual(len(pngs), 4)

    def test_boundaries_size_64_order_8_and_cli_unknown_motif(self) -> None:
        small = hs.generate_plate("radiolarian", seed=11, size=64, order=2, palette="vellum")
        self.assertEqual(_validate_png_bytes(small["png_bytes"])[:2], (64, 64))
        deep = hs.generate_plate("cajal", seed=19, size=128, order=8, palette="blueprint")
        self.assertEqual(_validate_png_bytes(deep["png_bytes"])[:2], (128, 128))

        with tempfile.TemporaryDirectory(prefix="zoe_m4_r4_") as tmp:
            proc_bad = subprocess.run(
                [sys.executable, str(ROOT_DIR / "haeckel_studio.py"), "--motif", "unknown_motif", "--out-dir", tmp],
                cwd=str(ROOT_DIR),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(proc_bad.returncode, 0)

            proc_ok = subprocess.run(
                [sys.executable, str(ROOT_DIR / "haeckel_studio.py"), "--motif", "girih", "--out-dir", tmp, "--size", "96"],
                cwd=str(ROOT_DIR),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stderr)
            self.assertTrue((Path(tmp) / "girih.svg").is_file())
            self.assertTrue((Path(tmp) / "girih.png").is_file())
            self.assertTrue((Path(tmp) / "girih_braille.txt").is_file())


class TestM4R6PocketZine(unittest.TestCase):
    def test_pregenerated_asset_matches_generator_and_imposition_rules(self) -> None:
        asset_path = ROOT_DIR / "assets" / "pocket_frontier_zine.svg"
        self.assertTrue(asset_path.is_file())
        asset_svg = asset_path.read_text(encoding="utf-8")
        gen_svg = pz.generate_zine_svg()
        self.assertEqual(asset_svg, gen_svg)

        root = ET.fromstring(asset_svg)
        self.assertTrue(root.tag.endswith("svg"))
        vb = [float(x) for x in root.attrib["viewBox"].split()]
        self.assertAlmostEqual(vb[2] / vb[3], 11.0 / 8.5, places=3)

        rot180 = re.findall(r"rotate\(\s*180(?:\.0+)?\b", asset_svg)
        self.assertEqual(len(rot180), 4, f"Expected exactly 4 rotate(180) transforms, found {len(rot180)}")

        lower = asset_svg.lower()
        self.assertIn("center slit", lower)
        self.assertIn("a_tau", lower)
        for sister in cc.CANONICAL_SISTERS:
            self.assertIn(sister["id"], lower)
        for kw in ("logo", "basic", "forth", "workstation", "v2"):
            self.assertIn(kw, lower)
        for page_num in range(1, 9):
            self.assertIsNotNone(re.search(rf"\bPage\s+{page_num}\b", asset_svg))

        zine_html = (ROOT_DIR / "pocket_zine.html").read_text(encoding="utf-8")
        self.assertIn("@media print", zine_html)
        self.assertIn("@page", zine_html)


class TestM4R7BiomimeticsSketchbook(unittest.TestCase):
    def test_all_structures_and_aliases_watertight_distinct_and_boundary_params(self) -> None:
        sigs: set[tuple[int, float]] = set()
        for name in bs.STRUCTURES:
            res = bs.generate_specimen(name)
            rep = res["mesh_report"]
            self.assertTrue(rep["watertight"], f"{name} not watertight: {rep}")
            self.assertEqual(rep["open_edges"], 0)
            self.assertEqual(rep["non_manifold_edges"], 0)
            self.assertEqual(rep["degenerate_tris"], 0)
            self.assertGreater(rep["signed_volume_cm3"], 0.0)
            for axis in range(3):
                span = rep["bbox_max"][axis] - rep["bbox_min"][axis]
                self.assertTrue(0.5 < span < 500.0, f"{name} axis {axis} span={span}")
            sigs.add((rep["triangles"], rep["signed_volume_cm3"]))

            root = ET.fromstring(res["svg"])
            self.assertTrue(root.tag.endswith("svg"))
            _validate_braille_72col(res["braille"])

            meta = res["metadata"]
            self.assertIs(meta["executed"], False)
            self.assertIs(meta["sentience_claimed"], False)
            self.assertIs(meta["cure_claim"], False)
            self.assertEqual(meta["tokens_used"], 0)

        self.assertEqual(len(sigs), 5)
        self.assertEqual(bs.resolve_structure("maple_seed"), "maple")
        self.assertEqual(bs.resolve_structure("cajal_tree"), "cajal")
        self.assertEqual(
            bs.generate_specimen("maple_seed")["mesh_report"]["triangles"],
            bs.generate_specimen("maple")["mesh_report"]["triangles"],
        )

        # Boundary parameter sweeps
        for name, kwargs in (
            ("nautilus", {"turns": 1.0, "thickness": 1.0, "depth": 1}),
            ("dragonfly", {"cells": 2, "thickness": 1.0}),
            ("maple", {"thickness": 1.0, "scale": 0.6}),
            ("honeycomb", {"cells": 5, "depth": 4}),
            ("cajal", {"depth": 5, "thickness": 2.0}),
        ):
            rep = bs.generate_specimen(name, **kwargs)["mesh_report"]
            self.assertTrue(rep["watertight"], f"Boundary {name} {kwargs} failed: {rep}")

        proc_bad = subprocess.run(
            [sys.executable, str(ROOT_DIR / "biomimetics_sketchbook.py"), "--structure", "bad_org"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(proc_bad.returncode, 0)


class TestM4PlaywrightBrowserE2E(unittest.TestCase):
    server: ThreadingHTTPServer
    server_thread: threading.Thread
    base_url: str

    @classmethod
    def setUpClass(cls) -> None:
        handler = partial(_QuietHandler, directory=str(ROOT_DIR))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def test_m4_pages_browser_interactions_and_downloads(self) -> None:
        node_bin, pw_mod, chrome_bin = _resolve_browser_toolchain()
        self.assertTrue(Path(node_bin).is_file(), f"node binary not found: {node_bin}")
        self.assertTrue(Path(pw_mod).exists(), f"playwright module not found: {pw_mod}")
        self.assertTrue(Path(chrome_bin).is_file(), f"google-chrome not found: {chrome_bin}")

        with tempfile.TemporaryDirectory(prefix="zoe_m4_pw_") as tmp:
            tmp_dir = Path(tmp)
            driver = tmp_dir / "pw_driver.js"
            driver.write_text(
                f"""
const fs = require('fs');
const path = require('path');
const {{ chromium }} = require({json.dumps(pw_mod)});

const BASE = {json.dumps(self.base_url)};
const OUT = {json.dumps(str(tmp_dir))};
const CHROME = {json.dumps(chrome_bin)};

async function saveDownload(page, triggerFn, filename) {{
  const [download] = await Promise.all([
    page.waitForEvent('download'),
    triggerFn(),
  ]);
  const dest = path.join(OUT, filename);
  await download.saveAs(dest);
  return dest;
}}

(async () => {{
  const browser = await chromium.launch({{
    headless: true,
    executablePath: CHROME,
    args: ['--no-sandbox', '--disable-dev-shm-usage'],
  }});
  const context = await browser.newContext({{ acceptDownloads: true }});
  const page = await context.newPage();
  const errors = [];
  page.on('console', (msg) => {{ if (msg.type() === 'error') errors.push('console: ' + msg.text()); }});
  page.on('pageerror', (err) => errors.push('pageerror: ' + String(err)));
  page.on('requestfailed', (req) => errors.push('requestfailed: ' + req.url()));
  page.on('response', (res) => {{ if (res.status() >= 400) errors.push('http' + res.status() + ': ' + res.url()); }});

  // 1. haeckel_studio.html
  await page.goto(`${{BASE}}/haeckel_studio.html`, {{ waitUntil: 'load' }});
  await page.selectOption('[data-testid="motif-select"]', 'girih');
  await page.click('#pal-blueprint');
  await saveDownload(page, () => page.click('[data-testid="download-svg"]'), 'haeckel.svg');
  await saveDownload(page, () => page.click('[data-testid="download-png"]'), 'haeckel.png');
  await saveDownload(page, () => page.click('[data-testid="download-braille"]'), 'haeckel_braille.txt');

  // 2. pocket_zine.html
  await page.goto(`${{BASE}}/pocket_zine.html`, {{ waitUntil: 'load' }});
  await page.click('[data-testid="tab-reader"]');
  await page.click('#btn-next-page');
  await page.click('[data-testid="tab-fold"]');
  await page.click('[data-testid="tab-sheet"]');
  await saveDownload(page, () => page.click('[data-testid="download-svg"]'), 'zine.svg');

  // 3. biomimetics_sketchbook.html (test nautilus, dragonfly, honeycomb JS STL downloads!)
  await page.goto(`${{BASE}}/biomimetics_sketchbook.html`, {{ waitUntil: 'load' }});
  for (const s of ['nautilus', 'dragonfly', 'maple', 'honeycomb', 'cajal']) {{
    await page.selectOption('[data-testid="structure-select"]', s);
    await saveDownload(page, () => page.click('[data-testid="download-stl"]'), `${{s}}_js.stl`);
  }}
  await saveDownload(page, () => page.click('[data-testid="download-svg"]'), 'bio.svg');
  await saveDownload(page, () => page.click('[data-testid="download-braille"]'), 'bio_braille.txt');

  await browser.close();
  if (errors.length) {{
    console.error(errors.join('\\n'));
    process.exit(1);
  }}
  console.log('PW_E2E_OK');
}})().catch((err) => {{
  console.error(err);
  process.exit(1);
}});
""",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [node_bin, str(driver)],
                cwd=str(ROOT_DIR),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"Playwright failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}")
            self.assertIn("PW_E2E_OK", proc.stdout)

            # Validate all browser-downloaded artifacts
            ET.fromstring((tmp_dir / "haeckel.svg").read_text(encoding="utf-8"))
            w, h, _ = _validate_png_bytes((tmp_dir / "haeckel.png").read_bytes())
            self.assertEqual((w, h), (512, 512))
            _validate_braille_72col((tmp_dir / "haeckel_braille.txt").read_text(encoding="utf-8"))

            zine_svg = (tmp_dir / "zine.svg").read_text(encoding="utf-8")
            ET.fromstring(zine_svg)
            self.assertEqual(len(re.findall(r"rotate\(\s*180(?:\.0+)?\b", zine_svg)), 4)

            ET.fromstring((tmp_dir / "bio.svg").read_text(encoding="utf-8"))
            _validate_braille_72col((tmp_dir / "bio_braille.txt").read_text(encoding="utf-8"))

            for s in ("nautilus", "dragonfly", "maple", "honeycomb", "cajal"):
                stl_bytes = (tmp_dir / f"{s}_js.stl").read_bytes()
                _hdr, tris = sw.read_binary_stl(tmp_dir / f"{s}_js.stl")
                rep = sw.verify_mesh(tris, _force_stdlib=True)
                self.assertTrue(rep["watertight"], f"JS STL {s} not watertight ({len(stl_bytes)}B): {rep}")
                self.assertEqual(rep["open_edges"], 0)
                self.assertEqual(rep["non_manifold_edges"], 0)
                self.assertEqual(rep["degenerate_tris"], 0)
                self.assertGreater(rep["signed_volume_cm3"], 0.0)


if __name__ == "__main__":
    unittest.main()
