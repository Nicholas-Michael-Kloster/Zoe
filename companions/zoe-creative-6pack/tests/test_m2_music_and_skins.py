"""Unit, static hygiene, and headless Chromium Playwright tests for Milestone M2."""

from __future__ import annotations

import ast
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import threading
import unittest
import uuid
import wave

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import creative_common as cc
import music_box as mb

M2_FILES = (
    REPO_ROOT / "music_box.py",
    REPO_ROOT / "music_box.html",
    REPO_ROOT / "time_machine.js",
    REPO_ROOT / "time_machine.html",
    Path(__file__).resolve(),
)

_SAMPLE_POEM = (
    "Nine sisters orbit the golden comb,\n"
    "Each petal tuned to phosphor light;\n"
    "Surprisal leaps where silence woke,\n"
    "And echoes fade into the night!"
)


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _make_scratch_dir(prefix: str) -> Path:
    base = Path.home() / ".gemini" / "antigravity-cli" / "scratch" / "teamwork_tmp" / "m2_tests"
    d = base / f"{prefix}_{uuid.uuid4().hex[:8]}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _parse_wav_bytes(raw: bytes) -> dict[str, float | int]:
    assert len(raw) >= 44 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
    import io

    with wave.open(io.BytesIO(raw), "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        frames = wf.readframes(nframes)
    samples = struct.unpack(f"<{len(frames) // 2}h", frames)
    peak = max(abs(s) for s in samples)
    rms = math.sqrt(sum(s * s for s in samples) / len(samples))
    return {
        "channels": ch,
        "sampwidth": sw,
        "sample_rate": sr,
        "nframes": nframes,
        "peak": peak,
        "rms": rms,
    }


class TestMusicBoxPythonEngine(unittest.TestCase):
    def test_music_box_stdlib_only_ast_and_isolated_import(self) -> None:
        src = (REPO_ROOT / "music_box.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        allowed = set(sys.stdlib_module_names) | set(sys.builtin_module_names) | {"creative_common"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    self.assertIn(top, allowed, f"Non-stdlib import: {top}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                self.assertIn(top, allowed, f"Non-stdlib from-import: {top}")

        guard_code = (
            "import sys\n"
            "from importlib.abc import MetaPathFinder\n"
            "class _Block(MetaPathFinder):\n"
            "    def find_spec(self, fullname, path, target=None):\n"
            "        if fullname.split('.')[0] in {'numpy', 'PIL', 'Pillow'}:\n"
            "            raise ImportError('Blocked: ' + fullname)\n"
            "        return None\n"
            "sys.meta_path.insert(0, _Block())\n"
            "import music_box\n"
            "print('OK')\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", guard_code],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("OK", proc.stdout)

    def test_syllables_and_unicode_folding(self) -> None:
        self.assertEqual(mb.count_syllables("star"), 1)
        self.assertEqual(mb.count_syllables("golden"), 2)
        self.assertGreaterEqual(mb.count_syllables("Café"), 2)
        self.assertGreaterEqual(mb.count_syllables("naïveté"), 2)
        self.assertGreaterEqual(mb.count_syllables("Ωmega"), 1)
        self.assertGreaterEqual(mb.count_syllables("α"), 1)

    def test_poem_analysis_atau_entropy_and_folding(self) -> None:
        info = mb.analyze_poem(_SAMPLE_POEM, tau=0.08)
        self.assertGreater(info["total_words"], 10)
        self.assertGreater(info["a_tau"], 0)
        self.assertGreater(info["entropy_nats"], 1.5)
        self.assertGreater(info["mean_surprise_nats"], 1.0)
        self.assertEqual(
            info["tokens"][0]["surprise_nats"],
            round(cc.word_surprise(info["tokens"][0]["prob"]), 6),
        )

        # >4096 unique words must fold tail cleanly without failing accessible_volume
        big_poem = " ".join(f"tok{i}" for i in range(4300))
        big_info = mb.analyze_poem(big_poem, tau=0.08)
        self.assertEqual(big_info["vocab_bins"], 4096)
        self.assertEqual(big_info["a_tau"], 0)

        with self.assertRaises(ValueError):
            mb.analyze_poem("   \n\t  ")

    def test_exact_p_equals_tau_strict_boundary(self) -> None:
        # Exact rational p = 34/425 = 2/25 = 0.08 must be strictly excluded from A_tau(p).
        poem_eq = ("anchor " * 34) + " ".join(f"x{i}" for i in range(391))
        info_eq = mb.analyze_poem(poem_eq, tau=0.08)
        self.assertEqual(info_eq["total_words"], 425)
        self.assertEqual(info_eq["a_tau"], 0)

        # 35/425 > 0.08 must be included.
        poem_gt = ("anchor " * 35) + " ".join(f"x{i}" for i in range(390))
        info_gt = mb.analyze_poem(poem_gt, tau=0.08)
        self.assertEqual(info_gt["total_words"], 425)
        self.assertEqual(info_gt["a_tau"], 1)

    def test_zero_entropy_sha256_seal_no_negative_zero(self) -> None:
        from tests_e2e import e2e_common

        scratch = _make_scratch_dir("zero_ent")
        try:
            for idx, poem in enumerate(("Star.", "a", "la la la")):
                bundle = mb.compose_music_box(poem, clock="pal")
                meta = bundle["metadata"]
                self.assertEqual(meta["analysis"]["entropy_nats"], 0.0)
                self.assertEqual(meta["analysis"]["entropy_bits"], 0.0)
                dumped_compact = json.dumps(
                    meta,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                )
                self.assertNotIn("-0.0", dumped_compact)
                self.assertTrue(cc.verify_sha256_seal(meta))
                e2e_common.verify_sha256_seal(meta)

                out_dir = scratch / f"case_{idx}"
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(REPO_ROOT / "music_box.py"),
                        "--poem",
                        poem,
                        "--out-dir",
                        str(out_dir),
                        "--all",
                    ],
                    cwd=str(REPO_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                raw_json = (out_dir / "music_box.json").read_text(encoding="utf-8")
                self.assertNotIn("-0.0", raw_json)
                parsed = json.loads(raw_json)
                self.assertTrue(cc.verify_sha256_seal(parsed))
                e2e_common.verify_sha256_seal(parsed)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_sid_wav_pal_vs_ntsc_single_word_and_uniform_vs_varied(self) -> None:
        wav_star, _ = mb.synthesize_poem_sid("Star.", clock="pal")
        star_info = _parse_wav_bytes(wav_star)
        self.assertEqual(star_info["channels"], 1)
        self.assertEqual(star_info["sampwidth"], 2)
        self.assertEqual(star_info["sample_rate"], 22050)
        self.assertGreater(star_info["nframes"], 8000)
        self.assertGreater(star_info["peak"], 100)
        self.assertGreater(star_info["rms"], 10.0)

        wav_pal_a, _ = mb.synthesize_poem_sid(_SAMPLE_POEM, clock="pal")
        wav_pal_b, _ = mb.synthesize_poem_sid(_SAMPLE_POEM, clock="pal")
        wav_ntsc, _ = mb.synthesize_poem_sid(_SAMPLE_POEM, clock="ntsc")
        self.assertEqual(wav_pal_a, wav_pal_b)
        self.assertNotEqual(wav_pal_a, wav_ntsc)

        wav_rep, _ = mb.synthesize_poem_sid("la la la la\nla la la la\n", clock="pal")
        self.assertNotEqual(wav_rep, wav_pal_a)

    def test_mandala_png_braille_72col_and_epistemic_seal(self) -> None:
        bundle = mb.compose_music_box(_SAMPLE_POEM, clock="pal")
        self.assertTrue(bundle["png_bytes"].startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertTrue(cc.verify_sha256_seal(bundle["metadata"]))
        for k, v in cc.EPISTEMIC_BASE.items():
            self.assertEqual(bundle["metadata"][k], v)

        lines = bundle["braille"].splitlines()
        braille_rows = [ln[1:-1] for ln in lines if ln.startswith("│") and ln.endswith("│")]
        self.assertEqual(len(braille_rows), 24)
        non_blank = 0
        for row in braille_rows:
            self.assertEqual(len(row), 72)
            self.assertTrue(all(0x2800 <= ord(ch) <= 0x28FF for ch in row))
            non_blank += sum(1 for ch in row if ord(ch) != 0x2800)
        self.assertGreater(non_blank, 40)

    def test_cli_outputs_and_empty_poem_exit_nonzero(self) -> None:
        scratch = _make_scratch_dir("cli")
        try:
            poem_file = scratch / "poem.txt"
            poem_file.write_text(_SAMPLE_POEM, encoding="utf-8")
            out_dir = scratch / "out"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "music_box.py"),
                    "--poem-file",
                    str(poem_file),
                    "--out-dir",
                    str(out_dir),
                    "--clock",
                    "ntsc",
                    "--all",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue((out_dir / "music_box.wav").is_file())
            self.assertTrue((out_dir / "music_box_braille.txt").is_file())
            self.assertTrue((out_dir / "music_box.json").is_file())
            self.assertTrue((out_dir / "music_box_mandala.png").is_file())

            meta = json.loads((out_dir / "music_box.json").read_text(encoding="utf-8"))
            self.assertTrue(cc.verify_sha256_seal(meta))
            self.assertEqual(meta["sid_score"]["clock"], "ntsc")

            empty_dir = scratch / "empty_out"
            proc_empty = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "music_box.py"),
                    "--poem",
                    "   \n\t  ",
                    "--out-dir",
                    str(empty_dir),
                    "--all",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertNotEqual(proc_empty.returncode, 0)
            self.assertFalse(empty_dir.exists() and any(empty_dir.iterdir()))
        finally:
            shutil.rmtree(scratch, ignore_errors=True)

    def test_m2_static_hygiene_zero_leaks_cdns_md_autoplay(self) -> None:
        from tests_e2e import test_e2e_hygiene as hy

        home_str = str(Path.home())
        md_files = hy.find_md_files(REPO_ROOT)
        self.assertEqual(md_files, [], f"Forbidden .md files found: {md_files}")

        m2_set = {p.resolve() for p in M2_FILES}
        for fpath in M2_FILES:
            txt = fpath.read_text(encoding="utf-8")
            self.assertNotIn(home_str, txt, f"Home path leak in {fpath.name}")
            if fpath.suffix.lower() in (".html", ".js"):
                self.assertIsNone(
                    re.search(r"https?://", txt, flags=re.IGNORECASE),
                    f"External URL found in {fpath.name}",
                )

        cdns = [item for item in hy.find_external_cdns(REPO_ROOT) if item[0].resolve() in m2_set]
        self.assertEqual(cdns, [], f"External CDNs in M2 files: {cdns}")
        audio_hits = [
            item
            for item in hy.find_autoplay_or_pregesture_audio(REPO_ROOT)
            if item[0].resolve() in m2_set
        ]
        self.assertEqual(audio_hits, [], f"Pre-gesture/autoplay audio in M2 files: {audio_hits}")


class TestM2HeadlessBrowserPlaywright(unittest.TestCase):
    def test_music_box_and_time_machine_in_headless_chrome(self) -> None:
        node_bin = os.environ.get("NODE_BIN") or shutil.which("node")
        if not node_bin:
            nvm_node = Path.home() / ".nvm" / "versions" / "node"
            if nvm_node.is_dir():
                cands = sorted(nvm_node.glob("*/bin/node"))
                if cands:
                    node_bin = str(cands[-1])
        self.assertTrue(node_bin, "Node.js binary not found")

        pw_dir = Path(
            os.environ.get("PLAYWRIGHT_DIR")
            or (Path.home() / ".agents" / "skills" / "playwright-skill" / "node_modules" / "playwright")
        )
        self.assertTrue(pw_dir.is_dir(), f"Playwright directory missing: {pw_dir}")

        chrome_bin = (
            os.environ.get("CHROME_BIN")
            or shutil.which("google-chrome")
            or shutil.which("chromium")
            or shutil.which("chromium-browser")
        )
        self.assertTrue(chrome_bin and Path(chrome_bin).exists(), f"Chrome binary missing: {chrome_bin}")

        scratch = _make_scratch_dir("pw_e2e")
        handler = partial(_QuietHandler, directory=str(REPO_ROOT))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        srv_thread = threading.Thread(target=server.serve_forever, daemon=True)
        srv_thread.start()

        js_runner = scratch / "verify_m2.mjs"
        dl_dir = scratch / "downloads"
        dl_dir.mkdir(parents=True, exist_ok=True)
        js_runner.write_text(
            """
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const pw = require(process.env.PW_DIR);
const baseUrl = process.env.BASE_URL;
const chromePath = process.env.CHROME_BIN;
const dlDir = process.env.DL_DIR;

function assert(cond, msg) {
  if (!cond) throw new Error('Assertion failed: ' + msg);
}

const browser = await pw.chromium.launch({
  executablePath: chromePath,
  headless: true,
  args: ['--no-sandbox', '--disable-gpu']
});

try {
  // 1. Verify music_box.html
  const ctx1 = await browser.newContext({ acceptDownloads: true });
  const page1 = await ctx1.newPage();
  const errors1 = [];
  const netFail1 = [];
  page1.on('console', m => { if (m.type() === 'error') errors1.push(m.text()); });
  page1.on('pageerror', e => errors1.push(String(e)));
  page1.on('requestfailed', req => netFail1.push(req.url()));

  await page1.goto(baseUrl + '/music_box.html', { waitUntil: 'networkidle' });
  await page1.fill('#poemInput', 'Amber prism wakes the stars,\\nAmber honey turns the stars,\\nSilent echoes wake!');
  await page1.selectOption('#clockSelect', 'ntsc');
  await page1.click('#composeBtn');

  const aTauText = await page1.textContent('#mAtau');
  assert(Number(aTauText) > 0, 'Expected A_tau > 0, got ' + aTauText);
  const brailleText = await page1.textContent('#brailleOut');
  const bRows = brailleText.split('\\n').filter(l => l.startsWith('│') && l.endsWith('│')).map(l => l.slice(1, -1));
  assert(bRows.length === 24, 'Expected 24 Braille rows, got ' + bRows.length);
  for (const row of bRows) {
    assert(row.length === 72, 'Expected 72 Braille cols, got ' + row.length);
    for (const ch of row) {
      const cp = ch.codePointAt(0);
      assert(cp >= 0x2800 && cp <= 0x28FF, 'Non-Braille char in row');
    }
  }

  const hasMandalaInk = await page1.evaluate(() => {
    const cv = document.getElementById('mandalaCanvas');
    const ctx = cv.getContext('2d');
    const data = ctx.getImageData(0, 0, cv.width, cv.height).data;
    let nonBg = 0;
    for (let i = 0; i < data.length; i += 16) {
      if (data[i] !== 7 || data[i + 1] !== 12 || data[i + 2] !== 23) nonBg++;
    }
    return nonBg > 100;
  });
  assert(hasMandalaInk, 'Mandala canvas appears blank');

  await page1.click('#playBtn');
  await page1.waitForTimeout(150);
  const playStatus = await page1.textContent('#sidStatus');
  assert(playStatus.includes('Playing Step'), 'Expected playing status, got ' + playStatus);
  await page1.click('#stopBtn');
  const stopStatus = await page1.textContent('#sidStatus');
  assert(stopStatus.includes('Stopped'), 'Expected stopped status, got ' + stopStatus);

  const [wavDl] = await Promise.all([
    page1.waitForEvent('download'),
    page1.click('#wavBtn')
  ]);
  const wavPath = path.join(dlDir, 'out.wav');
  await wavDl.saveAs(wavPath);
  const wavBuf = fs.readFileSync(wavPath);
  assert(wavBuf.subarray(0, 4).toString('ascii') === 'RIFF', 'Missing RIFF header');
  assert(wavBuf.subarray(8, 12).toString('ascii') === 'WAVE', 'Missing WAVE header');
  assert(wavBuf.length > 1000, 'WAV unexpectedly small: ' + wavBuf.length);

  const [pngDl] = await Promise.all([
    page1.waitForEvent('download'),
    page1.click('#pngBtn')
  ]);
  const pngPath = path.join(dlDir, 'mandala.png');
  await pngDl.saveAs(pngPath);
  const pngBuf = fs.readFileSync(pngPath);
  assert(pngBuf[0] === 0x89 && pngBuf.subarray(1, 4).toString('ascii') === 'PNG', 'Missing PNG magic');

  // Unicode tokenization parity ("Café—élan! Ωmega, naïveté; α/β" -> 6 words; "α β" -> 2 words, 2 syllables)
  await page1.fill('#poemInput', 'Café—élan! Ωmega, naïveté; α/β');
  await page1.click('#composeBtn');
  const uniSyl = await page1.textContent('#mSyl');
  assert(uniSyl.endsWith('/ 6'), 'Expected 6 words for Unicode poem, got ' + uniSyl);
  const chipCount = await page1.locator('#wordChips .wchip').count();
  assert(chipCount === 6, 'Expected 6 word chips for Unicode poem, got ' + chipCount);

  await page1.fill('#poemInput', 'α β');
  await page1.click('#composeBtn');
  const greekSyl = await page1.textContent('#mSyl');
  assert(greekSyl === '2 / 2', 'Expected "2 / 2" for "α β", got ' + greekSyl);
  const greekAtau = await page1.textContent('#mAtau');
  assert(greekAtau === '2', 'Expected A_tau=2 for "α β", got ' + greekAtau);

  // Empty poem graceful check + #pngBtn must not download stale PNG
  await page1.fill('#poemInput', '   \\n  ');
  await page1.click('#composeBtn');
  const emptyBanner = await page1.textContent('#statusBanner');
  assert(emptyBanner.toLowerCase().includes('at least one word'), 'Expected empty poem message');
  let staleDownloadFired = false;
  page1.once('download', () => { staleDownloadFired = true; });
  await page1.click('#pngBtn');
  await page1.waitForTimeout(250);
  assert(!staleDownloadFired, '#pngBtn must not download when poem is empty');

  assert(errors1.length === 0, 'Console/page errors on music_box.html: ' + errors1.join('; '));
  assert(netFail1.length === 0, 'Network failures on music_box.html: ' + netFail1.join('; '));
  await ctx1.close();

  // 2. Verify time_machine.html
  const ctx2 = await browser.newContext();
  const page2 = await ctx2.newPage();
  const errors2 = [];
  const netFail2 = [];
  page2.on('console', m => { if (m.type() === 'error') errors2.push(m.text()); });
  page2.on('pageerror', e => errors2.push(String(e)));
  page2.on('requestfailed', req => netFail2.push(req.url()));

  await page2.goto(baseUrl + '/time_machine.html', { waitUntil: 'networkidle' });
  const apiCheck = await page2.evaluate(() => {
    const tm = window.ZoeTimeMachine;
    return Boolean(tm && tm.SKINS && tm.applySkin && tm.getSkin && tm.setSoundEnabled && tm.mountSwitcher);
  });
  assert(apiCheck, 'window.ZoeTimeMachine missing required API methods');

  // Inject Playground-parity .reg-btn / .reg-btn.active and .btn.active-tool test probes
  await page2.evaluate(() => {
    const card = document.querySelector('#pane-workbench .card');
    const row = document.createElement('div');
    row.className = 'row';
    row.id = 'tmRegProbeRow';
    row.innerHTML =
      '<button type="button" class="reg-btn" id="probeRegIdle">Reg 0</button>' +
      '<button type="button" class="reg-btn active" id="probeRegActive">Reg 1</button>' +
      '<button type="button" class="btn" id="probeToolIdle">Tool Idle</button>' +
      '<button type="button" class="btn active-tool" id="probeToolActive">Tool Active</button>';
    card.appendChild(row);
  });

  const expectedSkins = ['sm124', 'amiga13', 'lisa', 'nextstep', 'acidburn'];
  const bgMap = new Set();
  for (const id of expectedSkins) {
    await page2.click(`[data-tm-skin-btn="${id}"]`);
    const snap = await page2.evaluate(() => {
      function parseRgb(str) {
        const m = str.match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?\\)/);
        if (!m) return null;
        return [Number(m[1]), Number(m[2]), Number(m[3]), m[4] === undefined ? 1 : Number(m[4])];
      }
      function effectiveBg(el) {
        let cur = el;
        const layers = [];
        while (cur && cur.nodeType === 1) {
          const c = parseRgb(getComputedStyle(cur).backgroundColor);
          if (c && c[3] > 0) layers.push(c);
          if (c && c[3] >= 0.999) break;
          cur = cur.parentElement;
        }
        let r = 255, g = 255, b = 255;
        for (let i = layers.length - 1; i >= 0; i--) {
          const [lr, lg, lb, la] = layers[i];
          r = lr * la + r * (1 - la);
          g = lg * la + g * (1 - la);
          b = lb * la + b * (1 - la);
        }
        return [r, g, b];
      }
      function lum(rgb) {
        const [r, g, b] = rgb.map(v => {
          const s = v / 255;
          return s <= 0.04045 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
      }
      function contrast(el) {
        const fg = parseRgb(getComputedStyle(el).color);
        const bg = effectiveBg(el);
        const l1 = lum(fg), l2 = lum(bg);
        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      }

      const selectors = [
        'footer a',
        '.card h2',
        '.shorthand-bar span',
        'button.btn.pink',
        'button.btn.primary',
        'button.btn.gold',
        'button.btn.mint',
        '.tab-btn',
        '.tab-btn.active',
        '.tm-skin-btn.active',
        '.tm-switcher-title',
        '.tm-era-badge',
        '#probeRegIdle',
        '#probeRegActive',
        '#probeToolActive',
        'footer'
      ];
      const minChecks = [];
      for (const sel of selectors) {
        document.querySelectorAll(sel).forEach(el => {
          if (el.offsetParent !== null) {
            minChecks.push({ sel, ratio: Number(contrast(el).toFixed(2)) });
          }
        });
      }

      const rIdle = getComputedStyle(document.getElementById('probeRegIdle'));
      const rAct = getComputedStyle(document.getElementById('probeRegActive'));
      const tIdle = getComputedStyle(document.getElementById('probeToolIdle'));
      const tAct = getComputedStyle(document.getElementById('probeToolActive'));

      return {
        dataAttr: document.documentElement.dataset.tmSkin,
        getSkin: window.ZoeTimeMachine.getSkin(),
        bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(),
        ink: getComputedStyle(document.documentElement).getPropertyValue('--ink').trim(),
        minChecks,
        regDistinct: rIdle.backgroundColor !== rAct.backgroundColor || rIdle.color !== rAct.color,
        toolDistinct: tIdle.backgroundColor !== tAct.backgroundColor || tIdle.color !== tAct.color
      };
    });
    assert(snap.dataAttr === id && snap.getSkin === id, 'Skin mismatch for ' + id);
    assert(snap.bg.length > 0 && snap.ink.length > 0, 'Missing CSS vars for ' + id);
    assert(snap.regDistinct, 'Expected .reg-btn.active to be visually distinct under ' + id);
    assert(snap.toolDistinct, 'Expected .btn.active-tool to be visually distinct under ' + id);
    for (const item of snap.minChecks) {
      assert(item.ratio >= 4.5, `WCAG AA contrast < 4.5 for ${item.sel} under ${id}: ${item.ratio}`);
    }
    bgMap.add(snap.bg);
  }
  assert(bgMap.size === 5, 'Expected 5 distinct --bg colors across 5 skins');

  // Verify early-init acidburn CRT scanline guard when applySkin runs in <head> before <body>
  const earlyPage = await ctx2.newPage();
  await earlyPage.goto(baseUrl + '/time_machine.html', { waitUntil: 'domcontentloaded' });
  const earlyHtml = `<!DOCTYPE html><html><head><script src="${baseUrl}/time_machine.js"></script><script>window.ZoeTimeMachine.applySkin('acidburn');</script></head><body><p>early</p></body></html>`;
  await earlyPage.setContent(earlyHtml, { waitUntil: 'load' });
  const scanlinePresent = await earlyPage.evaluate(() => {
    const el = document.getElementById('zoe-tm-crt-scanlines');
    return Boolean(el && getComputedStyle(el).display === 'block');
  });
  assert(scanlinePresent, 'Expected #zoe-tm-crt-scanlines after DOMContentLoaded on early acidburn init');
  await earlyPage.close();

  // Click audio toggle + demo button
  await page2.click('[data-tm-sound-toggle]');
  const soundOn = await page2.evaluate(() => window.ZoeTimeMachine.isSoundEnabled());
  assert(soundOn === true, 'Sound toggle did not enable');
  await page2.click('#demoRunBtn');
  await page2.click('[data-tm-sound-toggle]');
  const soundOff = await page2.evaluate(() => window.ZoeTimeMachine.isSoundEnabled());
  assert(soundOff === false, 'Sound toggle did not disable');

  assert(errors2.length === 0, 'Console/page errors on time_machine.html: ' + errors2.join('; '));
  assert(netFail2.length === 0, 'Network failures on time_machine.html: ' + netFail2.join('; '));
  await ctx2.close();
  console.log('PLAYWRIGHT_M2_OK');
} finally {
  await browser.close();
}
""",
            encoding="utf-8",
        )

        env = dict(os.environ)
        env["PW_DIR"] = str(pw_dir)
        env["BASE_URL"] = f"http://127.0.0.1:{port}"
        env["CHROME_BIN"] = str(chrome_bin)
        env["DL_DIR"] = str(dl_dir)

        try:
            proc = subprocess.run(
                [node_bin, str(js_runner)],
                cwd=str(scratch),
                env=env,
                capture_output=True,
                text=True,
                timeout=45,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"Playwright failed:\nSTDOUT:{proc.stdout}\nSTDERR:{proc.stderr}")
            self.assertIn("PLAYWRIGHT_M2_OK", proc.stdout)
        finally:
            server.shutdown()
            server.server_close()
            shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
