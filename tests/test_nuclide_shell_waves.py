"""Black-box acceptance & regression suite for Nuclide Shell CSS and 3-Wave Rollout."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DESKTOP_DIR = REPO_ROOT / "desktop"
GUIAI_DIR = ROOT_GUIAI = REPO_ROOT / "guiai-lab"
AUTONOMY_SRC = REPO_ROOT / "components" / "Zoe-Autonomy" / "src"

for _p in (DESKTOP_DIR, GUIAI_DIR, AUTONOMY_SRC):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

EXTERNAL_CDN_RE = re.compile(
    r"""(?:src|href|@import)\s*(?:=|\(|url\()\s*["']?https?://(?!127\.0\.0\.1|localhost|\[::1\]|www\.w3\.org/2000/svg)""",
    re.IGNORECASE,
)
BANNED_EM_DASH_TOKENS = ("\u2014", "&mdash;", "&#8212;", "&#x2014;", "&#X2014;")


def _assert_clean_surface(text: str, label: str) -> None:
    for tok in BANNED_EM_DASH_TOKENS:
        assert tok not in text, f"Forbidden em-dash token {tok!r} in {label}"
    assert not EXTERNAL_CDN_RE.search(text), f"External CDN reference found in {label}"


def _assert_embed_and_theme_contract(text: str, label: str) -> None:
    _assert_clean_surface(text, label)
    assert 'data-theme="bone"' in text or "data-theme='bone'" in text, f"Missing [data-theme='bone'] in {label}"
    assert "data-embed" in text, f"Missing data-embed hook in {label}"
    assert "zoe-theme-sync" in text, f"Missing zoe-theme-sync listener in {label}"
    assert "#070709" in text.lower(), f"Missing Obsidian #070709 canvas token in {label}"
    assert "#e9e3d3" in text.lower(), f"Missing Archival Bone #E9E3D3 token in {label}"


# ---------------------------------------------------------------------------
# R1. Shared Stylesheet (/branding/nuclide-shell.css)
# ---------------------------------------------------------------------------


def test_nuclide_shell_css_contract_and_size_budget() -> None:
    css_path = REPO_ROOT / "assets" / "branding" / "nuclide" / "nuclide-shell.css"
    assert css_path.is_file(), f"Missing canonical stylesheet {css_path}"
    raw = css_path.read_bytes()
    assert len(raw) < 24 * 1024, f"nuclide-shell.css exceeds 24 KB budget ({len(raw)} bytes)"
    css = raw.decode("utf-8")
    _assert_clean_surface(css, "nuclide-shell.css")

    lower = css.lower()
    for token in (
        ":root",
        "#070709",
        "#0e1012",
        "#141418",
        "#f5f5f7",
        "#2e6e86",
        "#87bcca",
        "#e9e3d3",
        "#f3efe4",
        "#faf7f0",
        'data-theme="bone"',
        'data-embed="1"',
        "appearance: none",
        "-webkit-appearance: none",
        ".nuclide-zone-header",
        ".nuclide-stage",
        "820px",
        ".nuclide-composer-dock",
        ".nuclide-drawer",
        ".nuclide-embed-hide",
    ):
        assert token in lower, f"Missing CSS primitive/token {token!r} in nuclide-shell.css"


# ---------------------------------------------------------------------------
# Wave 1: Desktop Shell Chrome, 4 Native Panes, buildEmbedUrl & postMessage
# ---------------------------------------------------------------------------


def test_wave1_desktop_home_calm_3zone_chrome_and_fallback_html() -> None:
    html = (DESKTOP_DIR / "desktop_home.html").read_text(encoding="utf-8")
    _assert_clean_surface(html, "desktop/desktop_home.html")

    assert "/branding/nuclide-shell.css" in html
    assert "#f35670" not in html.lower(), "Legacy magenta rail highlight #f35670 must be removed"
    assert "243, 86, 112" not in html, "Legacy magenta rgba highlight must be removed"
    for legacy_navy in ("#0b121e", "#0b101b", "#141c2c"):
        assert legacy_navy not in html.lower(), f"Legacy navy token {legacy_navy} still present in desktop_home.html"

    # Calm 3-zone progressive disclosure drawers and segmented lab tabs
    assert html.count("<details") >= 4, "Expected progressive-disclosure <details> drawers across Wave 1 panes"
    for label in ("MedGemma", "Neuro-Oncology", "Constellation", "Vet"):
        assert label in html, f"Missing segmented lab tab {label!r}"
    for preserved_id in (
        "paneEquations",
        "paneLabs",
        "paneAblation",
        "paneStack",
        "labsModelWizardCard",
        "modelWizardPanel",
        "eqColor6dBars",
        "eqRegistryGrid",
        "ablationSealsList",
        "stackServicesGrid",
        "stackCompanionsGrid",
        "doctorEdgeCard",
    ):
        assert f'id="{preserved_id}"' in html, f"Missing preserved DOM ID #{preserved_id}"

    # Single-script & banned-API invariants
    assert html.count("<script>") == 1 and html.count("</script>") == 1
    assert "renderGrid();" in html
    for banned in (".innerHTML", "classList.toggle", "createTextNode", "replaceChildren", "insertAdjacentHTML", "0.0.0.0"):
        assert banned not in html, f"Banned token {banned!r} in desktop_home.html"

    # zoe_desktop.py Docs Encyclopedia fallback must also support Obsidian/Bone + embed + theme-sync
    import zoe_desktop as zd  # noqa: E402

    fallback_html = zd._render_docs_encyclopedia_fallback_html(
        {
            "total_docs": 12,
            "categories_count": 4,
            "index_size_kb": 64,
            "source_label": "fallback",
            "categories": [{"name": "Architecture", "count": 4}],
        }
    )
    _assert_embed_and_theme_contract(fallback_html, "zoe_desktop._render_docs_encyclopedia_fallback_html")


def test_wave1_embed_url_loopback_validator_and_theme_sync_in_node() -> None:
    node_bin = shutil.which("node")
    if node_bin is None:
        pytest.skip("node not available")

    html = (DESKTOP_DIR / "desktop_home.html").read_text(encoding="utf-8")
    match = re.search(r"<script>([\s\S]*?)</script>", html)
    assert match is not None
    patched_js = match.group(1).replace(
        "renderGrid();",
        "globalThis.__wave1 = { switchUnifiedPane, applyThemeMode, buildEmbedUrl: typeof buildEmbedUrl === 'function' ? buildEmbedUrl : null, isLoopbackOrigin: typeof isLoopbackOrigin === 'function' ? isLoopbackOrigin : null };\n    renderGrid();",
    )

    harness = r"""
const assert = require('assert');
const posted = [];
function makeNode(tag) {
  const cls = new Set();
  const attrs = {};
  const listeners = {};
  return {
    tagName: tag, children: [], className: '', dataset: {}, textContent: '', value: '', checked: false, src: '',
    contentWindow: {
      postMessage(msg, targetOrigin) {
        posted.push({ id: tag, msg, targetOrigin });
      }
    },
    classList: { add(c) { cls.add(c); }, remove(c) { cls.delete(c); }, contains(c) { return cls.has(c); } },
    style: { display: '', setProperty() {} },
    addEventListener(ev, fn) { (listeners[ev] = listeners[ev] || []).push(fn); },
    dispatch(ev) { (listeners[ev] || []).forEach((fn) => fn({ target: this })); },
    setAttribute(k, v) { attrs[k] = String(v); },
    getAttribute(k) { return attrs[k] ?? null; },
    removeAttribute(k) { delete attrs[k]; },
    querySelector() { return null; },
    scrollIntoView() {},
    appendChild(c) { this.children.push(c); return c; },
    removeChild(c) { const i = this.children.indexOf(c); if (i >= 0) this.children.splice(i, 1); },
    get firstChild() { return this.children[0] || null; },
  };
}
const nodes = {};
const store = {};
global.document = {
  documentElement: makeNode('html'),
  createElement: (t) => makeNode(t),
  getElementById: (id) => (nodes[id] = nodes[id] || makeNode(id)),
  querySelectorAll: () => [],
};
global.window = {
  location: { href: 'http://127.0.0.1:40941/', search: '' },
  localStorage: { getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = String(v); } },
};
global.fetch = async () => ({ ok: false, status: 404 });
global.AbortController = class { constructor() { this.signal = {}; } abort() {} };
""" + patched_js + r"""
const w = globalThis.__wave1;
assert.ok(w.buildEmbedUrl, 'buildEmbedUrl must be defined in desktop_home.html');
assert.ok(w.isLoopbackOrigin, 'isLoopbackOrigin must be defined in desktop_home.html');

// Strict loopback origin validation
for (const good of ['http://127.0.0.1:8769', 'http://localhost:8765', 'http://[::1]:8767']) {
  assert.strictEqual(w.isLoopbackOrigin(good), true, 'Expected loopback origin accepted: ' + good);
}
for (const bad of ['', 'null', null, undefined, 'https://evil.example', 'http://127.0.0.1.evil.com:8767', 'file:///etc/passwd']) {
  assert.strictEqual(w.isLoopbackOrigin(bad), false, 'Expected non-loopback origin rejected: ' + bad);
}

// buildEmbedUrl preserves existing query & hash cleanly
assert.strictEqual(
  w.buildEmbedUrl('http://127.0.0.1:8080/xray'),
  'http://127.0.0.1:8080/xray?embed=1&theme=obsidian'
);
assert.strictEqual(
  w.buildEmbedUrl('/brain/index.html?tab=askzoe#section'),
  'http://127.0.0.1:40941/brain/index.html?tab=askzoe&embed=1&theme=obsidian#section'
);

// Switching panes attaches ?embed=1&theme=...
for (const [pane, frameId, prefix] of [
  ['voice', 'frameVoice', 'http://127.0.0.1:8767/?embed=1&theme=obsidian'],
  ['video', 'frameVideo', 'http://127.0.0.1:8769/?embed=1&theme=obsidian'],
  ['eliza', 'frameEliza', 'http://127.0.0.1:8765/?embed=1&theme=obsidian'],
  ['fieldglass', 'frameFieldglass', 'http://127.0.0.1:8765/fieldglass?embed=1&theme=obsidian'],
  ['clara', 'frameClara', 'http://127.0.0.1:8768/?embed=1&theme=obsidian'],
  ['rome', 'frameRome', 'http://127.0.0.1:8774/?embed=1&theme=obsidian'],
  ['frontier', 'frameFrontier', 'http://127.0.0.1:8780/?embed=1&theme=obsidian'],
  ['xray', 'frameXray', 'http://127.0.0.1:8080/xray?embed=1&theme=obsidian'],
]) {
  w.switchUnifiedPane(pane);
  assert.strictEqual(nodes[frameId].src, prefix, `Mismatch for ${pane} -> ${frameId}`);
}

// Theme toggle broadcasts zoe-theme-sync to loopback iframes
posted.length = 0;
w.applyThemeMode('bone');
assert.ok(
  posted.some((p) => p.id === 'frameVideo' && p.msg.type === 'zoe-theme-sync' && p.msg.theme === 'bone' && p.targetOrigin === 'http://127.0.0.1:8769'),
  'Expected bone zoe-theme-sync postMessage to frameVideo'
);
assert.ok(
  posted.some((p) => p.id === 'frameXray' && p.msg.type === 'zoe-theme-sync' && p.msg.theme === 'bone' && p.targetOrigin === 'http://127.0.0.1:8080'),
  'Expected bone zoe-theme-sync postMessage to frameXray'
);
assert.strictEqual(
  w.buildEmbedUrl('http://127.0.0.1:8769/'),
  'http://127.0.0.1:8769/?embed=1&theme=bone'
);

// Iframe load triggers zoe-theme-sync
posted.length = 0;
nodes.frameClara.dispatch('load');
assert.ok(
  posted.some((p) => p.id === 'frameClara' && p.msg.type === 'zoe-theme-sync' && p.msg.theme === 'bone'),
  'Expected iframe load to sync active bone theme'
);
"""
    proc = subprocess.run([node_bin, "-"], input=harness, text=True, capture_output=True, check=False)
    assert proc.returncode == 0, f"Wave 1 Node harness failed:\n{proc.stderr}\n{proc.stdout}"


# ---------------------------------------------------------------------------
# Wave 2: 6 Monorepo-Served Apps + Maintainability Grade A/B
# ---------------------------------------------------------------------------


def test_wave2_xray_dorothy_docs_and_node_theme_sync() -> None:
    from guiai.gem.tomography_xray_ui import render_tomography_xray_html  # noqa: E402

    xray_html = render_tomography_xray_html("/v1/chat/completions")
    assert xray_html.count("<script>") == 1 and xray_html.count("</script>") == 1
    _assert_embed_and_theme_contract(xray_html, "tomography_xray_ui")
    assert "appearance: none" in xray_html.lower() or "appearance:none" in xray_html.lower()

    node_bin = shutil.which("node")
    if node_bin is not None:
        m = re.search(r"<script>([\s\S]*?)</script>", xray_html)
        assert m is not None
        harness = (
            "const assert = require('assert');\n"
            "const attrs = {};\n"
            "const winListeners = {};\n"
            "const mk = () => ({ addEventListener() {}, classList: { add() {}, remove() {}, toggle() {}, contains: () => false }, style: {}, value: '', checked: false, textContent: '', innerHTML: '', getAttribute: () => '', querySelectorAll: () => [] });\n"
            "global.document = { documentElement: { setAttribute(k, v) { attrs[k] = String(v); }, getAttribute(k) { return attrs[k] ?? null; }, removeAttribute(k) { delete attrs[k]; } }, getElementById: () => mk(), querySelectorAll: () => [], createElement: () => mk(), body: { appendChild() {} } };\n"
            "global.window = { location: { search: '?embed=1&theme=bone' }, addEventListener(ev, fn) { (winListeners[ev] = winListeners[ev] || []).push(fn); } };\n"
            + m.group(1)
            + "\n"
            "assert.strictEqual(attrs['data-embed'], '1');\n"
            "assert.strictEqual(attrs['data-theme'], 'bone');\n"
            "assert.ok((winListeners.message || []).length >= 1, 'Expected message listener on window');\n"
            "winListeners.message.forEach((fn) => fn({ origin: 'https://evil.example', data: { type: 'zoe-theme-sync', theme: 'obsidian' } }));\n"
            "assert.strictEqual(attrs['data-theme'], 'bone', 'Non-loopback origin must be rejected');\n"
            "winListeners.message.forEach((fn) => fn({ origin: 'http://127.0.0.1:40941', data: { type: 'zoe-theme-sync', theme: 'obsidian' } }));\n"
            "assert.strictEqual(attrs['data-theme'], undefined, 'Loopback obsidian sync must remove data-theme');\n"
            "winListeners.message.forEach((fn) => fn({ origin: 'http://localhost:40941', data: { type: 'zoe-theme-sync', theme: 'bone' } }));\n"
            "assert.strictEqual(attrs['data-theme'], 'bone', 'Loopback bone sync must set data-theme=bone');\n"
        )
        proc = subprocess.run([node_bin, "-"], input=harness, text=True, capture_output=True, check=False)
        assert proc.returncode == 0, f"Wave 2 X-Ray Node test failed:\n{proc.stderr}"

    # Dorothy 3D Brain (both source checkout & mobile asset copy)
    for dorothy_path in (
        REPO_ROOT / "dorothy-brain-observatory" / "index.html",
        REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "assets" / "dorothy_brain_observatory" / "index.html",
    ):
        d_html = dorothy_path.read_text(encoding="utf-8")
        _assert_embed_and_theme_contract(d_html, str(dorothy_path.relative_to(REPO_ROOT)))
        assert ".topbar .tabs" in d_html or "topbar" in d_html

    # Docs Encyclopedia generator & compiled index.html
    docs_builder = Path("/home/cowboy/docs/build_encyclopedia.py")
    if docs_builder.is_file():
        b_src = docs_builder.read_text(encoding="utf-8")
        _assert_embed_and_theme_contract(b_src, str(docs_builder))
    docs_index = Path("/home/cowboy/docs/index.html")
    if docs_index.is_file():
        d_idx = docs_index.read_text(encoding="utf-8")
        _assert_embed_and_theme_contract(d_idx, str(docs_index))


def test_wave2_eliza_fieldglass_and_clara_routes(tmp_path: Path) -> None:
    from guiai.gem import eliza_view  # noqa: E402
    from guiai.gem.zoe_fieldglass import render_fieldglass_web_html  # noqa: E402
    from zoe_autonomy.zoe_clara import DualPeerSession, Handler as ClaraHandler, _render_web_html as render_clara_html  # noqa: E402
    from http.server import ThreadingHTTPServer

    # 1. Fieldglass static HTML contract + single-<script> preservation
    fg_bytes = render_fieldglass_web_html()
    fg_html = fg_bytes.decode("utf-8") if isinstance(fg_bytes, bytes) else str(fg_bytes)
    assert fg_html.count("<script>") == 1 and fg_html.count("</script>") == 1
    _assert_embed_and_theme_contract(fg_html, "zoe_fieldglass.render_fieldglass_web_html")

    # 2. Ephemeral ELIZA server serving /, /orbit, /fieldglass, /proof, /medgemma-ergo, /constellation
    srv, _eng, _lock = eliza_view.create_server(zoe_root=REPO_ROOT, state_dir=tmp_path / "eliza_state", port=0)
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        for route in ("/", "/orbit", "/fieldglass", "/proof", "/medgemma-ergo", "/constellation"):
            with urllib.request.urlopen(f"{base}{route}?embed=1&theme=bone", timeout=8) as resp:
                assert resp.status == 200
                body = resp.read().decode("utf-8")
            _assert_embed_and_theme_contract(body, f"eliza:{route}")
            if route == "/fieldglass":
                assert body.count("<script>") == 1, "/fieldglass must remain single-<script> via bridge skip"
    finally:
        srv.shutdown()
        srv.server_close()
        th.join(timeout=3.0)

    # 3. Clara HTML + query-string stripping on /api/status?embed=1&theme=bone
    sess = DualPeerSession(root=str(REPO_ROOT))
    clara_html = render_clara_html(sess.status())
    _assert_embed_and_theme_contract(clara_html, "zoe_clara._render_web_html")

    class _ClaraTestHandler(ClaraHandler):
        session = sess

    c_srv = ThreadingHTTPServer(("127.0.0.1", 0), _ClaraTestHandler)
    c_th = threading.Thread(target=c_srv.serve_forever, daemon=True)
    c_th.start()
    try:
        c_base = f"http://127.0.0.1:{c_srv.server_address[1]}"
        with urllib.request.urlopen(f"{c_base}/?embed=1&theme=bone", timeout=5) as resp:
            assert resp.status == 200
            _assert_embed_and_theme_contract(resp.read().decode("utf-8"), "clara:/")
        with urllib.request.urlopen(f"{c_base}/api/status?embed=1&theme=bone", timeout=5) as resp:
            assert resp.status == 200
            st = json.loads(resp.read().decode("utf-8"))
            assert st.get("scope") in ("full_monorepo", "lightweight_bundle")
            flags = st.get("constitutional_flags", {})
            assert flags.get("sentience_claimed") is False
            assert flags.get("l5_agi_qualified") is False
            assert flags.get("zoe_clone_claimed") is False
            assert flags.get("external_actions") == 0
    finally:
        c_srv.shutdown()
        c_srv.server_close()
        c_th.join(timeout=3.0)


def test_wave2_python_maintainability_grades_a_and_b() -> None:
    from guiai.gem.code_elegance_analyzer import analyze_python_source  # noqa: E402

    xray_path = GUIAI_DIR / "guiai" / "gem" / "tomography_xray_ui.py"
    xray_res = analyze_python_source(xray_path.read_text(encoding="utf-8"), label=xray_path.name)
    assert xray_res["grade"] == "A" and float(xray_res["mi_score"]) >= 60.0, (
        f"tomography_xray_ui.py must remain Grade A (mi>=60): {xray_res}"
    )

    for rel in (
        DESKTOP_DIR / "zoe_desktop.py",
        GUIAI_DIR / "guiai" / "gem" / "eliza_view.py",
        GUIAI_DIR / "guiai" / "gem" / "_eliza_routes.py",
        GUIAI_DIR / "guiai" / "gem" / "zoe_fieldglass.py",
        AUTONOMY_SRC / "zoe_autonomy" / "zoe_clara.py",
    ):
        res = analyze_python_source(rel.read_text(encoding="utf-8"), label=rel.name)
        assert res["grade"] in ("A", "B") and float(res["mi_score"]) >= 40.0, (
            f"{rel.name} dropped below Maintainability Grade B: {res}"
        )


# ---------------------------------------------------------------------------
# Wave 3: 4 Companion Services (Voice Studio, Video Call, Frontier OS, GEM/Rome)
# ---------------------------------------------------------------------------


def test_wave3_companion_services_embed_theme_and_gem_authenticity(tmp_path: Path) -> None:
    # 1 & 2. zoe-voice Talk Bridge, Video Call, and Kokoro Studio static files
    zoe_voice_dir = Path("/home/cowboy/zoe-voice")
    if zoe_voice_dir.is_dir():
        for fname in ("zoe_talk_bridge.py", "zoe_video_call.py"):
            src = (zoe_voice_dir / fname).read_text(encoding="utf-8")
            _assert_embed_and_theme_contract(src, fname)
            assert "appearance: none" in src.lower() or "appearance:none" in src.lower()
        studio_html = (zoe_voice_dir / "zoe_voice" / "static" / "index.html").read_text(encoding="utf-8")
        studio_css = (zoe_voice_dir / "zoe_voice" / "static" / "style.css").read_text(encoding="utf-8")
        studio_js = (zoe_voice_dir / "zoe_voice" / "static" / "app.js").read_text(encoding="utf-8")
        _assert_clean_surface(studio_html, "zoe_voice/static/index.html")
        _assert_clean_surface(studio_css, "zoe_voice/static/style.css")
        _assert_clean_surface(studio_js, "zoe_voice/static/app.js")
        combined_studio = studio_html + "\n" + studio_css + "\n" + studio_js
        _assert_embed_and_theme_contract(combined_studio, "zoe_voice/static/*")

    # 3. zoe-frontier-os workbench + playground
    frontier_dir = Path("/home/cowboy/zoe-frontier-os")
    if frontier_dir.is_dir():
        if str(frontier_dir) not in sys.path:
            sys.path.insert(0, str(frontier_dir))
        from zoe_frontier_os.desktop.desktop_shell import DesktopShell  # noqa: E402
        from zoe_frontier_os.desktop.workbench import build_workbench_desktop_html  # noqa: E402
        from zoe_frontier_os.teamwork.seats import SeatRegistry  # noqa: E402

        reg = SeatRegistry(registry_path=str(tmp_path / "honeycomb_rooms.json"))
        shell = DesktopShell(
            workspace=str(tmp_path / "ws"),
            state_dir=str(tmp_path / "state"),
            scrap_dir=str(tmp_path / "scrap"),
            snapshot_dir=str(tmp_path / "snap"),
        )
        wb_html = build_workbench_desktop_html(reg, shell)
        assert wb_html.count("<script>") == 1 and wb_html.count("</script>") == 1
        _assert_embed_and_theme_contract(wb_html, "frontier_os.workbench")

        pg_html = (frontier_dir / "playground.html").read_text(encoding="utf-8")
        assert pg_html.count("<script>") == 1 and pg_html.count("</script>") == 1
        _assert_embed_and_theme_contract(pg_html, "frontier_os/playground.html")

    # 4. GEM / Rome OS (/home/cowboy/zoe_gem_desktop.py)
    gem_script = Path("/home/cowboy/zoe_gem_desktop.py")
    if gem_script.is_file():
        if "/home/cowboy" not in sys.path:
            sys.path.insert(0, "/home/cowboy")
        import zoe_gem_desktop as zgd  # noqa: E402

        worlds_dir = tmp_path / "gem_worlds"
        old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(tmp_path)
        try:
            rc = zgd.main(["--worlds-dir", str(worlds_dir), "--build-only"])
        finally:
            if old_home is not None:
                os.environ["HOME"] = old_home
            else:
                os.environ.pop("HOME", None)
        assert rc == 0
        rome_html = (worlds_dir / "desktop.html").read_text(encoding="utf-8")
        _assert_embed_and_theme_contract(rome_html, "zoe_gem_desktop.desktop.html")
        # Classic GEM / Atari TOS interior desktop authenticity preserved
        for gem_marker in ('id="stage"', "gem-win", "drawer-dock", 'id="zoe-gem-bundle"'):
            assert gem_marker in rome_html, f"Missing GEM/Atari interior marker {gem_marker}"
