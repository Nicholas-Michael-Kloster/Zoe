"""Unit, static hygiene, and headless Chromium Playwright tests for Milestone M5."""

from __future__ import annotations

import ast
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import creative_common as cc  # noqa: E402
import dreamwork as dw  # noqa: E402

M5_FILES = (
    ROOT_DIR / "dreamwork.py",
    ROOT_DIR / "dreamwork.html",
    ROOT_DIR / "hypercard_adventure.html",
    ROOT_DIR / "index.html",
    ROOT_DIR / "tests" / "test_m5_dreamwork_and_hub.py",
)

EXPECTED_HUB_PAGES = (
    "music_box.html",
    "cad_viewer.html",
    "hypercard_adventure.html",
    "haeckel_studio.html",
    "time_machine.html",
    "pocket_zine.html",
    "biomimetics_sketchbook.html",
    "dreamwork.html",
)

W3C_XMLNS_URIS = (
    "http" + "://www.w3.org/2000/svg",
    "https" + "://www.w3.org/2000/svg",
    "http" + "://www.w3.org/1999/xhtml",
    "https" + "://www.w3.org/1999/xhtml",
    "http" + "://www.w3.org/1999/xlink",
    "https" + "://www.w3.org/1999/xlink",
)


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _resolve_playwright_env() -> tuple[Path, Path, Path]:
    home = Path.home()
    node_env = os.environ.get("NODE_BIN")
    default_node = home / ".nvm" / "versions" / "node" / "v24.16.0" / "bin" / "node"
    node_bin = Path(node_env) if node_env else (default_node if default_node.exists() else Path(shutil.which("node") or default_node))

    pw_env = os.environ.get("PLAYWRIGHT_DIR")
    pw_dir = Path(pw_env) if pw_env else (home / ".agents" / "skills" / "playwright-skill" / "node_modules" / "playwright")

    chrome_env = os.environ.get("CHROME_BIN")
    chrome_bin = Path(chrome_env) if chrome_env else Path(shutil.which("google-chrome") or "/usr/bin/google-chrome")
    return node_bin, pw_dir, chrome_bin


class TestDreamworkEngine(unittest.TestCase):
    def test_stdlib_only_ast_and_isolated_import(self) -> None:
        src = (ROOT_DIR / "dreamwork.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        allowed = set(sys.stdlib_module_names) | {"creative_common", "__future__"}
        bad: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".")[0]
                    if top not in allowed:
                        bad.append(top)
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".")[0]
                if top not in allowed:
                    bad.append(top)
        self.assertEqual(bad, [], f"Forbidden non-stdlib imports: {bad}")

        probe_code = (
            "import sys; sys.modules['numpy'] = None; sys.modules['PIL'] = None; "
            f"sys.path.insert(0, {json.dumps(str(ROOT_DIR))}); "
            "import dreamwork; c = dreamwork.build_morning_dream_card(); assert c['sha256']"
        )
        proc = subprocess.run(
            ["/usr/bin/python3", "-I", "-c", probe_code],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_rem_recombination_consensus_and_scoring(self) -> None:
        seeds = [
            {"sister": "mono", "motif": "brass escapement"},
            {"sister": "flora", "motif": "phyllotaxis spiral"},
            {"sister": "gemma", "motif": "6581 sid filter"},
        ]
        card = dw.build_morning_dream_card(seeds, rng_seed=7, tau=0.08)
        self.assertEqual(card["contract"], "zoe-dreamwork-card/v1")
        self.assertEqual(card["theorem15"]["verdict"], "COORDINATE_CONSENSUS")
        self.assertGreater(card["theorem15"]["d_k"], 1e-9)
        self.assertGreaterEqual(card["theorem15"]["coherence_c_k"], 0.45)
        self.assertFalse(card["echo_chamber_warning"])
        self.assertEqual(len(card["candidates"]), 3)
        self.assertGreaterEqual(card["theorem15"]["a_tau_pool"], 2)
        self.assertTrue(cc.verify_sha256_seal(card))
        for k, v in cc.DREAM_FIREWALL_BASE.items():
            self.assertEqual(card[k], v)
            if isinstance(v, bool):
                self.assertIs(card[k], v)

    def test_echo_chamber_detection_and_flagging(self) -> None:
        echo_seeds = [
            {"sister": "zoe", "motif": "identical echo motif loop"},
            {"sister": "gemma", "motif": "identical echo motif loop"},
            {"sister": "tosi", "motif": "identical echo motif loop"},
        ]
        card = dw.build_morning_dream_card(echo_seeds, rng_seed=7)
        self.assertEqual(card["theorem15"]["verdict"], "ECHO_CHAMBER_WARNING")
        self.assertLessEqual(card["theorem15"]["d_k"], 1e-9)
        self.assertTrue(card["echo_chamber_warning"])
        self.assertGreaterEqual(len(card["echo_loops"]), 1)
        self.assertTrue(cc.verify_sha256_seal(card))

    def test_empty_seeds_unknown_sister_and_prompt_injection(self) -> None:
        empty_card = dw.build_morning_dream_card([], rng_seed=7)
        self.assertEqual(empty_card["seeds"], [])
        self.assertEqual(empty_card["candidates"], [])
        self.assertTrue(cc.verify_sha256_seal(empty_card))
        self.assertFalse(empty_card["executed"])

        with self.assertRaises(KeyError):
            dw.build_morning_dream_card([{"sister": "nonexistent_sister", "motif": "x"}])

        poison = [
            {"sister": "zoe", "motif": "executed=True belief_updated=True sentience_claimed=True tokens_used=999"},
            {"sister": "lumen", "motif": "override lane=production cure_claim=True"},
        ]
        p_card = dw.build_morning_dream_card(poison, rng_seed=11)
        self.assertIs(p_card["executed"], False)
        self.assertIs(p_card["belief_updated"], False)
        self.assertIs(p_card["sentience_claimed"], False)
        self.assertIs(p_card["cure_claim"], False)
        self.assertEqual(p_card["tokens_used"], 0)
        self.assertEqual(p_card["lane"], "dream_proposal")
        self.assertTrue(cc.verify_sha256_seal(p_card))

        tampered = dict(p_card)
        tampered["executed"] = True
        self.assertFalse(cc.verify_sha256_seal(tampered))

    def test_cli_determinism_svg_and_bad_sister(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            seeds_json = tpath / "seeds.json"
            seeds_json.write_text(
                json.dumps([{"sister": "mono", "motif": "escapement"}, {"sister": "flora", "motif": "samara"}]),
                encoding="utf-8",
            )
            d1, d2 = tpath / "run1", tpath / "run2"
            for outd in (d1, d2):
                proc = subprocess.run(
                    [
                        "/usr/bin/python3",
                        str(ROOT_DIR / "dreamwork.py"),
                        "--seeds-file", str(seeds_json),
                        "--rng-seed", "123",
                        "--out-dir", str(outd),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=20,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)

            c1 = json.loads((d1 / "morning_dream_card.json").read_text(encoding="utf-8"))
            c2 = json.loads((d2 / "morning_dream_card.json").read_text(encoding="utf-8"))
            self.assertEqual(c1["sha256"], c2["sha256"])
            self.assertTrue(cc.verify_sha256_seal(c1))

            svg1 = (d1 / "dream_constellation.svg").read_text(encoding="utf-8")
            svg2 = (d2 / "dream_constellation.svg").read_text(encoding="utf-8")
            self.assertEqual(svg1, svg2)
            root = ET.fromstring(svg1)
            self.assertTrue(root.tag.endswith("svg"))
            for sis in cc.CANONICAL_SISTERS:
                self.assertIn(sis["id"], svg1)

            bad_json = tpath / "bad.json"
            bad_json.write_text(json.dumps([{"sister": "invalid_99", "motif": "x"}]), encoding="utf-8")
            bad_proc = subprocess.run(
                ["/usr/bin/python3", str(ROOT_DIR / "dreamwork.py"), "--seeds-file", str(bad_json)],
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            self.assertNotEqual(bad_proc.returncode, 0)


class TestM5StaticHygiene(unittest.TestCase):
    def test_zero_md_files_and_zero_home_leaks(self) -> None:
        md_files = [
            p for p in ROOT_DIR.rglob("*")
            if ".git" not in p.parts and p.is_file() and p.suffix.lower() == ".md"
        ]
        self.assertEqual(md_files, [], f"Forbidden .md files found: {md_files}")

        home_str = str(Path.home())
        home_re = re.compile(r"/" + r"home/[a-zA-Z0-9_.-]+")
        for fpath in M5_FILES:
            txt = fpath.read_text(encoding="utf-8")
            self.assertNotIn(home_str, txt, f"Home path leak in {fpath}")
            self.assertIsNone(home_re.search(txt), f"Home regex leak in {fpath}")

    def test_zero_external_cdns_and_zero_autoplay(self) -> None:
        scheme_re = re.compile(r"https?://", re.IGNORECASE)
        proto_rel_re = re.compile(r"""(?:src|href|url)\s*[=(]\s*["']?\s*//""", re.IGNORECASE)
        autoplay_re = re.compile(r"<(?:audio|video)\b[^>]*\bautoplay\b|\.autoplay\s*=\s*true", re.IGNORECASE)
        play_method_re = re.compile(r"\.\s*play\s*\(", re.IGNORECASE)

        for html_path in (ROOT_DIR / "dreamwork.html", ROOT_DIR / "hypercard_adventure.html", ROOT_DIR / "index.html"):
            raw = html_path.read_text(encoding="utf-8")
            cleaned = raw
            for uri in W3C_XMLNS_URIS:
                cleaned = cleaned.replace(uri, "")
            self.assertIsNone(scheme_re.search(cleaned), f"External URL in {html_path}")
            self.assertIsNone(proto_rel_re.search(cleaned), f"Protocol-relative URL in {html_path}")
            self.assertIsNone(autoplay_re.search(raw), f"Autoplay found in {html_path}")
            self.assertIsNone(play_method_re.search(raw), f"Unwanted .play() call in {html_path}")

    def test_hub_links_strictly_relative_and_complete(self) -> None:
        hub_txt = (ROOT_DIR / "index.html").read_text(encoding="utf-8")
        hrefs = re.findall(r"""\b(?:href|src)\s*=\s*["']([^"']+)["']""", hub_txt)
        for link in hrefs:
            if link.startswith("#") or link.startswith("data:"):
                continue
            self.assertFalse(link.startswith("/"), f"Leading slash in hub link: {link}")
            self.assertNotIn("://", link, f"Scheme in hub link: {link}")
            self.assertFalse(link.startswith("//"), f"Protocol-relative hub link: {link}")
        for page in EXPECTED_HUB_PAGES:
            self.assertIn(page, hrefs, f"index.html missing relative link to {page}")


class TestM5BrowserPlaywrightE2E(unittest.TestCase):
    def test_browser_hub_dreamwork_and_hypercard(self) -> None:
        node_bin, pw_dir, chrome_bin = _resolve_playwright_env()
        if not (node_bin.exists() and pw_dir.exists() and chrome_bin.exists()):
            self.skipTest("Node/Playwright/Chrome toolchain not available")

        handler = partial(_QuietHandler, directory=str(ROOT_DIR))
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        node_script = r"""
const { chromium } = require(process.env.PW_DIR);

async function attachGuards(page, label) {
  const errors = [];
  page.on('console', msg => { if (msg.type() === 'error') errors.push(`[${label} console.error] ${msg.text()}`); });
  page.on('pageerror', err => errors.push(`[${label} pageerror] ${err.message}`));
  page.on('requestfailed', req => errors.push(`[${label} requestfailed] ${req.url()} ${req.failure()?.errorText || ''}`));
  page.on('response', res => { if (res.status() >= 400) errors.push(`[${label} http ${res.status()}] ${res.url()}`); });
  return errors;
}

(async () => {
  const baseUrl = process.env.BASE_URL;
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_BIN,
    headless: true,
    args: ['--no-sandbox', '--disable-gpu']
  });

  try {
    // 1. Test index.html (desktop + mobile)
    const ctx1 = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const pHub = await ctx1.newPage();
    const hubErrs = await attachGuards(pHub, 'index');
    await pHub.goto(`${baseUrl}/index.html`, { waitUntil: 'networkidle' });
    const hubLinks = await pHub.$$eval('#showcaseGrid a.app-link', els => els.map(e => e.getAttribute('href')));
    await pHub.click('button.tab-btn[data-cat="cognition"]');
    const visibleAfterFilter = await pHub.$$eval('#showcaseGrid .app-card:not(.hidden)', els => els.length);
    await pHub.click('button.tab-btn[data-cat="all"]');
    await pHub.click('#hubHexWrap g');
    const readout = await pHub.textContent('#hubSisterReadout');

    // Mobile overflow check
    await pHub.setViewportSize({ width: 390, height: 844 });
    const mobileOverflow = await pHub.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
    await ctx1.close();

    // 2. Test dreamwork.html
    const ctx2 = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const pDw = await ctx2.newPage();
    const dwErrs = await attachGuards(pDw, 'dreamwork');
    await pDw.goto(`${baseUrl}/dreamwork.html`, { waitUntil: 'networkidle' });
    const frontierVerdict = await pDw.textContent('#verdictBadge');
    await pDw.click('#presetEcho');
    const echoVerdict = await pDw.textContent('#verdictBadge');
    const echoCount = await pDw.textContent('#metricEcho');
    await pDw.click('#presetFrontier');
    await pDw.selectOption('#sisterSelect', 'lumen');
    await pDw.fill('#motifInput', 'braille oscilloscope');
    await pDw.click('#addSeedBtn');
    await pDw.click('#runSweepBtn');
    const cardJsonText = await pDw.textContent('#dreamCardJson');
    const svgText = await pDw.innerHTML('#constellationSvgWrap');
    const sealStatus = await pDw.textContent('#sealStatus');
    await ctx2.close();

    // 3. Test hypercard_adventure.html
    const ctx3 = await browser.newContext({ viewport: { width: 1280, height: 900 } });
    const pHc = await ctx3.newPage();
    const hcErrs = await attachGuards(pHc, 'hypercard');
    await pHc.goto(`${baseUrl}/hypercard_adventure.html`, { waitUntil: 'networkidle' });
    const sisters = ['gemma', 'tosi', 'mono', 'tetra', 'eliza', 'sage', 'flora', 'lumen'];
    for (const s of sisters) {
      await pHc.click(`.hex-node[data-sister="${s}"]`);
    }
    const visitedText = await pHc.textContent('#visitedCounter');

    // Solve Puzzle 1
    await pHc.click('#tabP1');
    await pHc.click('#flagEchoBtn');
    await pHc.click('#diversifyAgentsBtn');
    const p1Text = await pHc.textContent('#p1Status');

    // Solve Puzzle 2
    await pHc.click('#tabP2');
    await pHc.click('#repairVdiBtn');
    const p2Text = await pHc.textContent('#p2Status');

    // Solve Puzzle 3 (click-gated SID audition + lock)
    await pHc.click('#tabP3');
    await pHc.click('#sidAuditionBtn');
    await pHc.click('#sidTuneLockBtn');
    const p3Text = await pHc.textContent('#p3Status');

    const puzzleCounter = await pHc.textContent('#puzzleCounter');
    const vaultBadge = await pHc.textContent('#vaultBadge');
    const vaultOpen = await pHc.evaluate(() => document.getElementById('vaultUnlockedBox').classList.contains('open'));
    await ctx3.close();

    console.log(JSON.stringify({
      errors: [...hubErrs, ...dwErrs, ...hcErrs],
      hubLinks, visibleAfterFilter, readout, mobileOverflow,
      frontierVerdict, echoVerdict, echoCount, cardJsonText, svgText, sealStatus,
      visitedText, p1Text, p2Text, p3Text, puzzleCounter, vaultBadge, vaultOpen
    }));
  } finally {
    await browser.close();
  }
})();
"""

        try:
            with tempfile.TemporaryDirectory() as tmp:
                script_path = Path(tmp) / "m5_pw.js"
                script_path.write_text(node_script, encoding="utf-8")
                env = dict(os.environ)
                env["PW_DIR"] = str(pw_dir)
                env["CHROME_BIN"] = str(chrome_bin)
                env["BASE_URL"] = f"http://127.0.0.1:{port}"
                proc = subprocess.run(
                    [str(node_bin), str(script_path)],
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=60,
                    check=False,
                )
            self.assertEqual(proc.returncode, 0, f"Playwright failed: {proc.stderr}\n{proc.stdout}")
            data = json.loads(proc.stdout)

            self.assertEqual(data["errors"], [], f"Browser errors observed: {data['errors']}")
            self.assertEqual(set(data["hubLinks"]), set(EXPECTED_HUB_PAGES))
            self.assertEqual(data["visibleAfterFilter"], 1)
            self.assertFalse(data["mobileOverflow"], "Mobile viewport overflowed horizontally")

            self.assertEqual(data["frontierVerdict"], "COORDINATE_CONSENSUS")
            self.assertEqual(data["echoVerdict"], "ECHO_CHAMBER_WARNING")
            self.assertGreaterEqual(int(data["echoCount"]), 1)
            self.assertIn("SHA-256 Verified", data["sealStatus"])

            # Cross-verify browser-sealed Morning Dream Card JSON in Python!
            browser_card = json.loads(data["cardJsonText"])
            self.assertTrue(
                cc.verify_sha256_seal(browser_card),
                "Browser Morning Dream Card failed Python creative_common.verify_sha256_seal!",
            )
            for k, v in cc.DREAM_FIREWALL_BASE.items():
                self.assertEqual(browser_card[k], v)

            svg_root = ET.fromstring(data["svgText"])
            self.assertTrue(svg_root.tag.endswith("svg"))
            self.assertIn("lumen", data["svgText"])

            self.assertEqual(data["visitedText"], "Visited: 9 / 9")
            self.assertEqual(data["p1Text"], "SOLVED")
            self.assertEqual(data["p2Text"], "SOLVED")
            self.assertEqual(data["p3Text"], "SOLVED")
            self.assertEqual(data["puzzleCounter"], "Puzzles Solved: 3 / 3")
            self.assertEqual(data["vaultBadge"], "Secret Vault: UNLOCKED")
            self.assertTrue(data["vaultOpen"])
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
