"""Milestone M3 black-box acceptance & E2E verification suite:
plates, SVG overview, CNSA 2.0 report, constitutional/hygiene audit,
zero-CDN strict CSP, JS/JSON syntax, and Playwright HTTP + file:// WebGL2 E2E.
"""

from __future__ import annotations

from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
import pytest

from zoe_atelier_cgi import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    check_no_em_dash_or_ai_branding,
    compute_cnsa2_digests,
    verify_report_seal,
)

ATELIER_ROOT: Path = Path(__file__).resolve().parents[1]
MONOREPO_ROOT: Path = ATELIER_ROOT.parent
EVIDENCE_DIR: Path = ATELIER_ROOT / "evidence"
VIEWER_DIR: Path = ATELIER_ROOT / "viewer"
VIEWER_PLATES_DIR: Path = VIEWER_DIR / "assets" / "plates"

EXPECTED_PNG_PLATES: tuple[str, ...] = (
    "plate_01_davinci_sepia_chalk.png",
    "plate_02_clay_maquette.png",
    "plate_03_anatomical_ecorche.png",
    "plate_04_draped_comparison.png",
)
EXPECTED_SVG_NAME: str = "zoe_atelier_overview.svg"
EXPECTED_PORTRAIT_SHA256: str = "dc0a8d121fec6018050ad11c3bb9ebd5bfee3e96e6b83a7f81ff2d7bcace1606"

_BINARY_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".stl", ".glb", ".pyc"})
_FORBIDDEN_ZOE_AI_RE = re.compile(
    r"\b(?:zoe\s+a"
    r"i|a"
    r"i\s+zoe|zoe's\s+a"
    r"i|a"
    r"i\s+companion|a"
    r"i[- ]powered|a"
    r"i\s+studio|a"
    r"i\s+agent|a"
    r"i\s+assistant|a"
    r"i\s+model|artificial\s+intelligence)\b",
    re.IGNORECASE,
)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iter_hygiene_text_files() -> list[Path]:
    targets: list[Path] = []
    for fixed in (ATELIER_ROOT / "README.md", ATELIER_ROOT / "pyproject.toml"):
        if fixed.is_file():
            targets.append(fixed)

    for subdir_name in ("src", "scripts", "tests", "viewer", "artifacts/blender"):
        subdir = ATELIER_ROOT / subdir_name
        if not subdir.exists():
            continue
        for p in sorted(subdir.rglob("*")):
            if not p.is_file():
                continue
            if any(part in {"__pycache__", ".pytest_cache"} for part in p.parts):
                continue
            if p.suffix.lower() in _BINARY_EXTS:
                continue
            targets.append(p)

    if EVIDENCE_DIR.exists():
        for ext in ("*.json", "*.svg"):
            for p in sorted(EVIDENCE_DIR.glob(ext)):
                if p.is_file():
                    targets.append(p)
    return targets


class _FallbackHtmlSecurityParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.external_cdn_refs: list[str] = []
        self.inline_handlers: list[str] = []
        self.csp_contents: list[str] = []
        self.inline_scripts: list[str] = []
        self.inline_styles: list[str] = []
        self._in_inline_script: bool = False
        self._in_style_tag: bool = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        attr_map: dict[str, str] = {}
        for key, val in attrs:
            key_l = key.lower()
            val_s = val or ""
            attr_map[key_l] = val_s
            if re.fullmatch(r"on[a-z]+", key_l):
                self.inline_handlers.append(f"<{tag_l} {key_l}=...>")

        for attr_name in ("src", "href", "action", "poster"):
            raw = attr_map.get(attr_name, "").strip().lower()
            if raw.startswith(("http://", "https://", "//")):
                self.external_cdn_refs.append(f"<{tag_l} {attr_name}={raw}>")

        if tag_l == "script":
            if not attr_map.get("src", "").strip():
                self._in_inline_script = True
                self.inline_scripts.append("<script> without src")
        elif tag_l == "style":
            self._in_style_tag = True
            self.inline_styles.append("<style> tag")
        elif tag_l == "meta":
            if attr_map.get("http-equiv", "").strip().lower() == "content-security-policy":
                content = attr_map.get("content", "").strip()
                if content:
                    self.csp_contents.append(content)

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l == "script":
            self._in_inline_script = False
        elif tag_l == "style":
            self._in_style_tag = False


def _validate_strict_csp_local(csp_content: str) -> bool:
    directives: dict[str, set[str]] = {}
    for raw_part in csp_content.split(";"):
        part = raw_part.strip()
        if not part:
            continue
        tokens = part.split()
        name = tokens[0].lower()
        sources = {tok.lower() for tok in tokens[1:]}
        if any(src in {"'unsafe-inline'", "'unsafe-eval'", "*"} for src in sources):
            return False
        directives[name] = sources

    for req in ("default-src", "script-src", "style-src", "font-src", "connect-src", "base-uri", "form-action"):
        if directives.get(req) != {"'self'"}:
            return False
    if directives.get("object-src") != {"'none'"}:
        return False
    img_sources = directives.get("img-src")
    if not img_sources or "'self'" not in img_sources or not img_sources.issubset({"'self'", "data:", "blob:"}):
        return False
    return True


def _load_cryptogate_site_integrity():
    cg_src = Path("/home/cowboy/nuclide-cryptogate/src")
    if cg_src.is_dir() and str(cg_src) not in sys.path:
        sys.path.insert(0, str(cg_src))
    try:
        from nuclide_cryptogate import site_integrity  # type: ignore[import-not-found]

        return site_integrity
    except ImportError:
        return None


def _launch_chromium(playwright):
    args = [
        "--use-gl=angle",
        "--use-angle=swiftshader",
        "--enable-webgl",
        "--ignore-gpu-blocklist",
        "--no-sandbox",
    ]
    try:
        return playwright.chromium.launch(headless=True, args=args)
    except Exception:
        chrome_bin = shutil.which("google-chrome") or "/usr/bin/google-chrome"
        if Path(chrome_bin).exists():
            return playwright.chromium.launch(executable_path=chrome_bin, headless=True, args=args)
        raise


class _QuietViewerHandler(SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


def _start_viewer_http_server(directory: Path) -> tuple[ThreadingHTTPServer, threading.Thread, str]:
    handler = partial(_QuietViewerHandler, directory=str(directory))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{port}/index.html"


# ---------------------------------------------------------------------------
# 1. Plates & SVG Verification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("filename", EXPECTED_PNG_PLATES)
def test_png_plates_exist_valid_dimensions_and_variance(filename: str) -> None:
    ev_path = EVIDENCE_DIR / filename
    vw_path = VIEWER_PLATES_DIR / filename

    assert ev_path.is_file(), f"Missing evidence plate: {ev_path}"
    assert vw_path.is_file(), f"Missing viewer plate: {vw_path}"
    assert _sha256_file(ev_path) == _sha256_file(vw_path), f"Viewer plate out of sync with evidence: {filename}"

    for path in (ev_path, vw_path):
        raw = path.read_bytes()
        assert len(raw) > 50 * 1024, f"{path} file size {len(raw)} <= 50 KB"
        assert raw[:8] == b"\x89PNG\r\n\x1a\n", f"{path} does not have valid PNG magic header"

        with Image.open(path) as img:
            width, height = img.size
            assert width >= 1400, f"{path} width {width} < 1400"
            assert height >= 1000, f"{path} height {height} < 1000"
            arr = np.asarray(img.convert("RGB"), dtype=np.float32)

        assert float(np.std(arr)) > 5.0, f"{path} appears nearly blank/uniform (std={np.std(arr):.3f})"


def test_overview_svg_exists_valid_xml_and_no_em_dash() -> None:
    ev_svg = EVIDENCE_DIR / EXPECTED_SVG_NAME
    vw_svg = VIEWER_PLATES_DIR / EXPECTED_SVG_NAME

    assert ev_svg.is_file(), f"Missing evidence SVG: {ev_svg}"
    assert vw_svg.is_file(), f"Missing viewer SVG: {vw_svg}"
    assert _sha256_file(ev_svg) == _sha256_file(vw_svg), "Viewer SVG out of sync with evidence SVG"

    for path in (ev_svg, vw_svg):
        text = path.read_text(encoding="utf-8")
        assert len(text) > 500
        assert "\u2014" not in text, f"Forbidden U+2014 em dash in {path}"
        assert _FORBIDDEN_ZOE_AI_RE.search(text) is None, f"Forbidden Zoe branding in {path}"
        root = ET.fromstring(text)
        assert root.tag.lower().endswith("svg"), f"Unexpected SVG root tag {root.tag!r} in {path}"


# ---------------------------------------------------------------------------
# 2. CNSA 2.0 Report & Constitutional / Hygiene Audit
# ---------------------------------------------------------------------------


def test_atelier_report_cnsa2_seal_constitution_and_council() -> None:
    report_path = EVIDENCE_DIR / "atelier-report.json"
    assert report_path.is_file(), f"Missing CNSA 2.0 report: {report_path}"

    raw_text = report_path.read_text(encoding="utf-8")
    assert "\u2014" not in raw_text, "Forbidden U+2014 em dash in atelier-report.json"

    report = json.loads(raw_text)
    assert isinstance(report, dict)
    assert report.get("contract_id") == CONTRACT_ID
    assert verify_report_seal(report) is True, "atelier-report.json failed CNSA 2.0 verify_report_seal"

    prov = report["provenance"]
    body = {k: v for k, v in report.items() if k != "provenance"}
    expected_digests = compute_cnsa2_digests(body)
    assert len(prov["sha256"]) == 64 and prov["sha256"] == expected_digests["sha256"]
    assert len(prov["sha384"]) == 96 and prov["sha384"] == expected_digests["sha384"]
    assert len(prov["sha3_384"]) == 96 and prov["sha3_384"] == expected_digests["sha3_384"]

    flags = report["constitutional_flags"]
    assert len(flags) == 12
    for key, expected_val in CONSTITUTIONAL_FLAGS.items():
        assert flags.get(key) == expected_val, f"Constitutional flag mismatch for {key}"

    report_dump = json.dumps(report, sort_keys=True)
    for sister in ("Tetra", "Zoe", "Mono", "Gemma"):
        assert sister in report_dump, f"Missing 9-Sister council attribution for {sister}"

    for required_section in ("poses_evaluated", "layer_metrics", "exports", "blender_scripts", "plates", "viewer"):
        assert required_section in report and report[required_section], f"Missing report section {required_section}"


def test_full_repo_hygiene_zero_em_dash_and_zero_ai_branding() -> None:
    files = _iter_hygiene_text_files()
    assert len(files) >= 10, "Unexpectedly few files found in zoe-atelier-cgi hygiene scan"

    validator_allowlist = {
        ATELIER_ROOT / "src" / "zoe_atelier_cgi" / "provenance.py",
        ATELIER_ROOT / "tests" / "test_ingestion_and_layer1.py",
    }
    strict_output_dirs = {"viewer", "artifacts", "evidence"}

    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"Forbidden U+2014 em dash in {path}"

        if path in validator_allowlist:
            continue

        m = _FORBIDDEN_ZOE_AI_RE.search(text)
        assert m is None, f"Forbidden Zoe branding token {m.group(0)!r} in {path}"

        rel = path.relative_to(ATELIER_ROOT)
        if rel.parts[0] in strict_output_dirs or path.name in {"README.md", "pyproject.toml"}:
            violations = check_no_em_dash_or_ai_branding(text, _path=str(rel))
            assert violations == [], f"Hygiene violations in {path}: {violations}"


# ---------------------------------------------------------------------------
# 3. Zero-CDN Strict CSP & JS/JSON Syntax + Portrait Checksum
# ---------------------------------------------------------------------------


def test_viewer_zero_cdn_strict_csp_and_no_inline_code() -> None:
    html_path = VIEWER_DIR / "index.html"
    css_path = VIEWER_DIR / "styles.css"
    js_path = VIEWER_DIR / "viewer.js"
    data_js_path = VIEWER_DIR / "atelier-data.js"
    bundle_json_path = VIEWER_DIR / "atelier_bundle.json"

    for p in (html_path, css_path, js_path, data_js_path, bundle_json_path):
        assert p.is_file(), f"Missing viewer file: {p}"

    html_text = html_path.read_text(encoding="utf-8")
    css_text = css_path.read_text(encoding="utf-8")

    # Zero external URLs across viewer text assets
    for p in (html_path, css_path, js_path, data_js_path, bundle_json_path):
        txt = p.read_text(encoding="utf-8")
        assert "http://" not in txt.lower() and "https://" not in txt.lower(), f"External http(s) URL found in {p}"
        assert re.search(r"""['"]\s*//[a-zA-Z0-9.-]+""", txt) is None, f"Protocol-relative // URL found in {p}"

    # CSS @import / url(//...) CDN check
    assert re.search(r"@import\s+(?:url\(\s*)?['\"]?(?:https?:)?//", css_text, re.IGNORECASE) is None
    assert re.search(r"url\(\s*['\"]?//", css_text, re.IGNORECASE) is None

    # Local strict HTML security parse (inline scripts, <style>, on*= handlers, strict CSP)
    local_parser = _FallbackHtmlSecurityParser()
    local_parser.feed(html_text)
    local_parser.close()

    assert local_parser.external_cdn_refs == [], f"External CDN refs in HTML: {local_parser.external_cdn_refs}"
    assert local_parser.inline_handlers == [], f"Inline event handlers in HTML: {local_parser.inline_handlers}"
    assert local_parser.inline_scripts == [], f"Inline <script> tags in HTML: {local_parser.inline_scripts}"
    assert local_parser.inline_styles == [], f"Inline <style> tags in HTML: {local_parser.inline_styles}"
    assert local_parser.csp_contents, "Missing Content-Security-Policy <meta> tag in viewer/index.html"
    assert any(_validate_strict_csp_local(c) for c in local_parser.csp_contents), (
        f"viewer/index.html CSP failed strict checks: {local_parser.csp_contents}"
    )

    # Cross-check with nuclide_cryptogate.site_integrity when available on host
    site_integrity = _load_cryptogate_site_integrity()
    if site_integrity is not None:
        cg_parser = site_integrity._HtmlSecurityParser()
        cg_parser.feed(html_text)
        cg_parser.close()
        assert cg_parser.external_cdn_refs == []
        assert cg_parser.inline_handlers == []
        assert any(site_integrity._validate_strict_csp(c) for c in cg_parser.csp_contents)


def test_viewer_js_and_json_syntax_and_bundle_parity() -> None:
    viewer_js = VIEWER_DIR / "viewer.js"
    data_js = VIEWER_DIR / "atelier-data.js"
    bundle_json = VIEWER_DIR / "atelier_bundle.json"

    node_bin = shutil.which("node")
    assert node_bin is not None, "node CLI must be installed for JS syntax verification"
    for js_file in (viewer_js, data_js):
        proc = subprocess.run([node_bin, "--check", str(js_file)], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"node --check failed for {js_file}: {proc.stderr}"

    bundle = json.loads(bundle_json.read_text(encoding="utf-8"))
    assert bundle.get("contract_id") == CONTRACT_ID
    assert set(bundle.get("poses", {}).keys()) >= {"vitruvian_neutral", "contrapposto_flex", "dynamic_reach"}
    assert len(bundle.get("plates", [])) >= 4

    # Verify atelier-data.js defines window.ZOE_ATELIER_DATA matching atelier_bundle.json
    script_check = (
        "const fs = require('fs');"
        "const vm = require('vm');"
        "const ctx = { window: {} };"
        f"vm.runInNewContext(fs.readFileSync({json.dumps(str(data_js))}, 'utf8'), ctx);"
        f"const bundle = JSON.parse(fs.readFileSync({json.dumps(str(bundle_json))}, 'utf8'));"
        "const d = ctx.window.ZOE_ATELIER_DATA;"
        "if (!d || d.contract_id !== bundle.contract_id) process.exit(2);"
        "if (Object.keys(d.poses || {}).sort().join(',') !== Object.keys(bundle.poses || {}).sort().join(',')) process.exit(3);"
    )
    proc_parity = subprocess.run([node_bin, "-e", script_check], capture_output=True, text=True, check=False)
    assert proc_parity.returncode == 0, f"atelier-data.js / atelier_bundle.json mismatch: {proc_parity.stderr}"


def test_viewer_zoe_official_portrait_sha256() -> None:
    viewer_portrait = VIEWER_DIR / "assets" / "zoe-official-portrait.jpg"
    assert viewer_portrait.is_file(), f"Missing portrait asset: {viewer_portrait}"
    actual_sha = _sha256_file(viewer_portrait)
    assert actual_sha == EXPECTED_PORTRAIT_SHA256

    canonical_portrait = MONOREPO_ROOT / "assets" / "branding" / "zoe-official-portrait.jpg"
    if canonical_portrait.is_file():
        assert actual_sha == _sha256_file(canonical_portrait)


# ---------------------------------------------------------------------------
# 4. Playwright Headless E2E Viewer Test (Both HTTP and file://)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("transport", ["http", "file"])
def test_playwright_viewer_e2e_http_and_file(transport: str) -> None:
    from playwright.sync_api import sync_playwright

    server = None
    if transport == "http":
        server, _thread, target_url = _start_viewer_http_server(VIEWER_DIR)
    else:
        target_url = (VIEWER_DIR / "index.html").resolve().as_uri()

    console_errors: list[str] = []
    page_errors: list[str] = []
    failed_requests: list[str] = []
    bad_responses: list[str] = []

    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(viewport={"width": 1366, "height": 900})
            page = context.new_page()

            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on("requestfailed", lambda req: failed_requests.append(f"{req.url}: {req.failure}"))
            page.on(
                "response",
                lambda res: bad_responses.append(f"{res.status} {res.url}") if res.status >= 400 else None,
            )

            page.goto(target_url, wait_until="load")
            page.wait_for_function(
                """() => {
                    const st = document.getElementById('statusBanner');
                    const tc = document.getElementById('telemetryContract');
                    return st && st.classList.contains('is-ready') && tc && tc.textContent.trim() === 'zoe-atelier-cgi/v1';
                }""",
                timeout=15000,
            )

            assert page.locator("#telemetryContract").inner_text().strip() == CONTRACT_ID

            # Verify Zoe official portrait loaded
            portrait_ok = page.evaluate(
                "() => { const img = document.getElementById('zoePortraitImg'); return Boolean(img && img.complete && img.naturalWidth > 0); }"
            )
            assert portrait_ok is True

            # Verify #atelierCanvas renders non-uniform WebGL2 pixels
            def _canvas_pixel_stats() -> tuple[float, int]:
                page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
                data_url = page.evaluate("() => document.getElementById('atelierCanvas').toDataURL('image/png')")
                assert data_url.startswith("data:image/png;base64,")
                import base64
                import io

                png_bytes = base64.b64decode(data_url.split(",", 1)[1])
                with Image.open(io.BytesIO(png_bytes)) as img:
                    arr = np.asarray(img.convert("RGB"), dtype=np.uint8)
                unique_sample = len(np.unique(arr[::4, ::4].reshape(-1, 3), axis=0))
                return float(np.std(arr)), unique_sample

            std_init, uniq_init = _canvas_pixel_stats()
            assert std_init > 2.0 and uniq_init >= 8, f"Initial WebGL2 canvas appears uniform (std={std_init}, uniq={uniq_init})"

            # Switch #poseSelect: vitruvian_neutral -> dynamic_reach
            page.select_option("#poseSelect", "vitruvian_neutral")
            page.wait_for_function(
                "() => (document.getElementById('activePoseBadge')?.textContent || '').includes('vitruvian_neutral')"
            )
            neutral_com = page.locator("#telemetryCom").inner_text().strip()
            assert neutral_com and neutral_com != "--"

            page.select_option("#poseSelect", "dynamic_reach")
            page.wait_for_function(
                "() => (document.getElementById('activePoseBadge')?.textContent || '').includes('dynamic_reach')"
            )
            dynamic_com = page.locator("#telemetryCom").inner_text().strip()
            assert dynamic_com and dynamic_com != "--"
            assert dynamic_com != neutral_com

            # Switch #renderModeSelect: sepia -> ecorche -> studio
            for mode_key, expected_label in (
                ("sepia", "Da Vinci Sepia Chalk"),
                ("ecorche", "Anatomical Ecorche"),
                ("studio", "Studio Lit"),
            ):
                page.select_option("#renderModeSelect", mode_key)
                page.wait_for_function(
                    "(lbl) => (document.getElementById('activeModeBadge')?.textContent || '').includes(lbl)",
                    arg=expected_label,
                )
                std_mode, uniq_mode = _canvas_pixel_stats()
                assert std_mode > 2.0 and uniq_mode >= 8, f"Canvas uniform in mode {mode_key}"

            # Scroll plates gallery into view so lazy images load, then click first plate to open #plateLightbox
            page.locator("#platesGallery").scroll_into_view_if_needed()
            thumb_count = page.locator(".plate-thumb-btn").count()
            assert thumb_count >= 4, f"Expected >= 4 plate cards, got {thumb_count}"

            page.locator(".plate-thumb-btn").first.click()
            page.wait_for_function(
                """() => {
                    const lb = document.getElementById('plateLightbox');
                    const img = document.getElementById('lightboxImg');
                    return lb && !lb.classList.contains('is-hidden') && img && img.complete && img.naturalWidth > 0;
                }""",
                timeout=10000,
            )
            lb_width = page.evaluate("() => document.getElementById('lightboxImg').naturalWidth")
            assert lb_width > 0

            page.locator("#lightboxClose").click()
            page.wait_for_function(
                "() => document.getElementById('plateLightbox').classList.contains('is-hidden')"
            )

            browser.close()
    finally:
        if server is not None:
            server.shutdown()
            server.server_close()

    assert console_errors == [], f"[{transport}] Browser console errors: {console_errors}"
    assert page_errors == [], f"[{transport}] Uncaught page errors: {page_errors}"
    assert failed_requests == [], f"[{transport}] Failed network requests: {failed_requests}"
    assert bad_responses == [], f"[{transport}] HTTP >=400 responses: {bad_responses}"
