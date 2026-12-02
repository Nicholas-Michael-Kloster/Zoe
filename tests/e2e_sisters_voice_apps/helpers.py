"""Opaque-box test helpers: HTTP/206 client, Node JS offline vm runner, javac/JUnit4 runner, Swift/pbxproj analyzer, and constitutional guards."""
from __future__ import annotations

import ast
import base64
import binascii
from html.parser import HTMLParser
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
from typing import Any
import urllib.error
import urllib.request

from .conftest import CANONICAL_PERSONAS, GUARDED_PATHS_4B68EF7A, REPO_ROOT, SEALED_PROTECTED_FILES


# ---------------------------------------------------------------------------
# Opaque-Box HTTP Helpers
# ---------------------------------------------------------------------------

def http_get(
    url: str,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, str], bytes]:
    """Perform HTTP GET without raising on 4xx/5xx responses."""
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), hdrs, resp.read()
    except urllib.error.HTTPError as err:
        hdrs = {k.lower(): v for k, v in (err.headers.items() if err.headers else ())}
        return int(err.code), hdrs, err.read()


def http_post_json(
    url: str,
    payload: Any,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 5.0,
) -> tuple[int, dict[str, str], bytes]:
    """Perform HTTP POST with dict/JSON payload or raw bytes/str without raising on 4xx/5xx."""
    if isinstance(payload, bytes):
        raw = payload
    elif isinstance(payload, str):
        raw = payload.encode("utf-8")
    else:
        raw = json.dumps(payload).encode("utf-8")
    req_headers = {"Content-Type": "application/json; charset=utf-8"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=raw, headers=req_headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), hdrs, resp.read()
    except urllib.error.HTTPError as err:
        hdrs = {k.lower(): v for k, v in (err.headers.items() if err.headers else ())}
        return int(err.code), hdrs, err.read()


def parse_json_response(body_bytes: bytes) -> Any:
    """Decode UTF-8 HTTP body as JSON."""
    return json.loads(body_bytes.decode("utf-8"))


def assert_valid_wav_b64(b64_str: str) -> bytes:
    """Verify base64 string decodes to a valid RIFF/WAVE PCM buffer with valid fmt/data subchunks."""
    assert isinstance(b64_str, str) and len(b64_str.strip()) > 16, "Empty audio_b64"
    cleaned = "".join(b64_str.split())
    try:
        raw = base64.b64decode(cleaned, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise AssertionError(f"Invalid base64 audio payload: {exc}") from exc
    assert len(raw) > 44, f"WAV too short ({len(raw)} bytes)"
    assert raw[:4] == b"RIFF", f"Expected RIFF header, got {raw[:4]!r}"
    assert raw[8:12] == b"WAVE", f"Expected WAVE header, got {raw[8:12]!r}"
    riff_size = struct.unpack_from("<I", raw, 4)[0]
    assert riff_size >= 36, f"Invalid RIFF chunk size {riff_size}"
    assert riff_size + 8 <= len(raw) <= riff_size + 9, (
        f"RIFF length mismatch: header declares {riff_size + 8} bytes, got {len(raw)} bytes"
    )

    fmt_found = False
    data_size = -1
    pos = 12
    while pos + 8 <= len(raw):
        chunk_id = raw[pos : pos + 4]
        chunk_size = struct.unpack_from("<I", raw, pos + 4)[0]
        chunk_end = pos + 8 + chunk_size
        assert chunk_end <= len(raw), (
            f"Truncated RIFF subchunk {chunk_id!r}: declares {chunk_size} bytes at offset {pos}, len={len(raw)}"
        )
        if chunk_id == b"fmt ":
            assert chunk_size >= 16, f"WAV fmt chunk too small ({chunk_size} bytes)"
            audio_fmt, channels, sample_rate, _, _, bits_per_sample = struct.unpack_from("<HHIIHH", raw, pos + 8)
            assert audio_fmt == 1, f"Expected PCM format 1, got {audio_fmt}"
            assert channels >= 1, f"Invalid WAV channels {channels}"
            assert sample_rate > 0, f"Invalid WAV sample_rate {sample_rate}"
            assert bits_per_sample in (8, 16, 24, 32), f"Invalid WAV bits_per_sample {bits_per_sample}"
            fmt_found = True
        elif chunk_id == b"data":
            data_size = chunk_size
        pos = chunk_end + (chunk_size & 1)

    assert fmt_found, "WAV missing 'fmt ' subchunk"
    assert data_size > 0, f"WAV missing or empty 'data' subchunk (data_size={data_size})"
    return raw


def assert_speak_response_valid(
    data: dict[str, Any],
    *,
    expected_sister: str | None = None,
) -> None:
    """Verify /api/sister/speak or /api/rome/speak returns valid WAV or web_speech_fallback and matches requested sister."""
    assert isinstance(data, dict), f"Speak payload must be dict, got {type(data)}"
    if data.get("audio_b64"):
        assert_valid_wav_b64(str(data["audio_b64"]))
        mime = str(data.get("mime", "audio/wav")).lower()
        assert "wav" in mime, f"Unexpected audio mime {mime!r}"
    else:
        backend = str(data.get("backend", "")).lower()
        assert "web_speech" in backend or "fallback" in backend, (
            f"Speak response missing audio_b64 and fallback backend: {data}"
        )
        params = data.get("speech_params") or data.get("voice_profile") or data
        assert isinstance(params, dict) and any(
            k in params for k in ("pitch_hz", "pitch", "rate_pct", "rate", "voice_shortcut", "kokoro_voice")
        ), f"Speak fallback missing speech_params: {data}"

    if expected_sister:
        spec = CANONICAL_PERSONAS[expected_sister.lower()]
        if data.get("sister") is not None:
            got_sister = extract_persona_id(data["sister"])
            assert got_sister == spec["key"], (
                f"Speak response sister mismatch: expected {spec['key']!r}, got {got_sister!r}"
            )
        params = data.get("speech_params") or data.get("voice_profile") or {}
        if isinstance(params, dict):
            if "kokoro_voice" in params:
                assert str(params["kokoro_voice"]) == spec["kokoro_voice"], (
                    f"kokoro_voice mismatch for {spec['key']}: {params['kokoro_voice']!r} != {spec['kokoro_voice']!r}"
                )
            if "voice_shortcut" in params:
                assert str(params["voice_shortcut"]) == spec["voice_shortcut"], (
                    f"voice_shortcut mismatch for {spec['key']}: {params['voice_shortcut']!r} != {spec['voice_shortcut']!r}"
                )
            if "pitch_hz" in params:
                assert normalize_int_metric(params["pitch_hz"]) == spec["pitch_hz"], (
                    f"pitch_hz mismatch for {spec['key']}: {params['pitch_hz']!r} != {spec['pitch_hz']!r}"
                )
            if "rate_pct" in params:
                assert normalize_int_metric(params["rate_pct"]) == spec["rate_pct"], (
                    f"rate_pct mismatch for {spec['key']}: {params['rate_pct']!r} != {spec['rate_pct']!r}"
                )
        if data.get("voice"):
            assert str(data["voice"]) in (spec["kokoro_voice"], spec["voice_shortcut"], spec["key"]), (
                f"Returned voice {data['voice']!r} does not match persona {spec['key']!r}"
            )


# ---------------------------------------------------------------------------
# Persona Extraction & Normalization Helpers
# ---------------------------------------------------------------------------

def extract_persona_id(val: Any) -> str:
    """Normalize a persona field that may be a string slug or a persona metadata dict."""
    if isinstance(val, dict):
        return str(val.get("key") or val.get("id") or val.get("name") or "").strip().lower()
    return str(val or "").strip().lower()


def extract_personas_map(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Extract canonical persona records keyed by lowercase persona id (zoe..lumen + clara)."""
    out: dict[str, dict[str, Any]] = {}
    sisters = payload.get("sisters")
    if isinstance(sisters, list):
        for item in sisters:
            if isinstance(item, dict):
                key = str(item.get("key") or item.get("id") or item.get("name") or "").strip().lower()
                if key:
                    out[key] = item
    elif isinstance(sisters, dict):
        for k, item in sisters.items():
            if isinstance(item, dict):
                key = str(item.get("key") or item.get("name") or k).strip().lower()
                if key:
                    out[key] = item

    for extra_key in ("clara", "clara_peer"):
        extra = payload.get(extra_key)
        if isinstance(extra, dict):
            key = str(extra.get("key") or extra.get("name") or "clara").strip().lower()
            out[key] = extra

    personas = payload.get("personas")
    if isinstance(personas, list):
        for item in personas:
            if isinstance(item, dict):
                key = str(item.get("key") or item.get("id") or item.get("name") or "").strip().lower()
                if key:
                    out.setdefault(key, item)
    elif isinstance(personas, dict):
        for k, item in personas.items():
            if isinstance(item, dict):
                key = str(item.get("key") or item.get("name") or k).strip().lower()
                if key:
                    out.setdefault(key, item)
    return out


def normalize_coord(raw: Any) -> tuple[int, int] | str:
    """Normalize hex coordinate formats ((0, -1), [0, -1], '(0,-1)', 'peer')."""
    if isinstance(raw, (list, tuple)) and len(raw) == 2:
        return (int(raw[0]), int(raw[1]))
    s = str(raw or "").strip().lower()
    if s in ("peer", "clara", "l1-l5 peer", "balance_peer"):
        return "peer"
    m = re.match(r"^\(?\s*(-?\d+)\s*,\s*(-?\d+)\s*\)?$", s)
    if m:
        return (int(m.group(1)), int(m.group(2)))
    return s


def normalize_int_metric(raw: Any) -> int:
    """Parse integer pitch/rate strings like '+4%', '-2', 0 into int."""
    if isinstance(raw, (int, float)):
        return int(round(raw))
    m = re.search(r"([+-]?\d+)", str(raw or ""))
    if not m:
        raise ValueError(f"Cannot parse numeric metric from {raw!r}")
    return int(m.group(1))


# ---------------------------------------------------------------------------
# HTML & Node.js Offline Verification Helpers
# ---------------------------------------------------------------------------

class _HtmlInspector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.scripts: list[str] = []
        self.remote_urls: list[str] = []
        self.elements: list[dict[str, Any]] = []
        self._in_script = False
        self._script_is_js = False
        self._buf: list[str] = []
        self._tag_stack: list[dict[str, Any]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        tlow = tag.lower()
        if tlow == "script":
            src = attr_map.get("src", "").strip()
            stype = attr_map.get("type", "").strip().lower()
            if src and src.startswith(("http://", "https://")) and not src.startswith(("http://127.0.0.1", "http://localhost")):
                self.remote_urls.append(src)
            self._in_script = True
            self._script_is_js = (not src) and stype in ("", "text/javascript", "application/javascript", "module")
            self._buf = []
        elif tlow == "link":
            href = attr_map.get("href", "").strip()
            if href and href.startswith(("http://", "https://")) and not href.startswith(("http://127.0.0.1", "http://localhost")):
                self.remote_urls.append(href)

        elem = {
            "tag": tlow,
            "id": attr_map.get("id", ""),
            "className": attr_map.get("class", ""),
            "type": attr_map.get("type", ""),
            "value": attr_map.get("value", ""),
            "placeholder": attr_map.get("placeholder", ""),
            "onclick": attr_map.get("onclick", ""),
            "checked": ("checked" in attr_map),
            "selected": ("selected" in attr_map),
            "data": {k[5:]: v for k, v in attr_map.items() if k.startswith("data-")},
            "text": "",
            "parentIdx": len(self.elements) - 1 if self._tag_stack else -1,
        }
        if self._tag_stack:
            parent_elem = self._tag_stack[-1]
            for idx, existing in enumerate(self.elements):
                if existing is parent_elem:
                    elem["parentIdx"] = idx
                    break
            if tlow == "option":
                for anc in reversed(self._tag_stack):
                    if anc["tag"] == "select":
                        opt_val = attr_map.get("value", "")
                        if elem["selected"] or not anc["value"]:
                            anc["value"] = opt_val
                        break
        else:
            elem["parentIdx"] = -1
        self.elements.append(elem)
        if tlow not in ("input", "img", "br", "hr", "meta", "link"):
            self._tag_stack.append(elem)

    def handle_data(self, data: str) -> None:
        if self._in_script and self._script_is_js:
            self._buf.append(data)
        elif self._tag_stack:
            self._tag_stack[-1]["text"] += data

    def handle_endtag(self, tag: str) -> None:
        tlow = tag.lower()
        if tlow == "script" and self._in_script:
            if self._script_is_js:
                joined = "".join(self._buf).strip()
                if joined:
                    self.scripts.append(joined)
            self._in_script = False
            self._script_is_js = False
            self._buf = []
        if self._tag_stack:
            for idx in range(len(self._tag_stack) - 1, -1, -1):
                if self._tag_stack[idx]["tag"] == tlow:
                    del self._tag_stack[idx:]
                    break


def find_node_bin() -> str:
    """Locate Node.js binary (>=v18)."""
    preferred = Path("/home/cowboy/.nvm/versions/node/v24.16.0/bin/node")
    if preferred.is_file():
        return str(preferred)
    found = shutil.which("node")
    if found:
        return found
    raise FileNotFoundError("Node.js binary not found on host")


def extract_script_blocks(html_text: str) -> list[str]:
    """Extract inline executable JavaScript blocks from HTML."""
    parser = _HtmlInspector()
    parser.feed(html_text)
    parser.close()
    return parser.scripts


def extract_remote_asset_urls(html_text: str) -> list[str]:
    """Return any non-loopback http(s) <script src> or <link href> URLs in HTML."""
    parser = _HtmlInspector()
    parser.feed(html_text)
    parser.close()
    return parser.remote_urls


def node_check_js(js_source: str, tmp_path: Path, filename: str = "check_bundle.js") -> None:
    """Syntax-check JavaScript source with `node --check`."""
    node = find_node_bin()
    js_path = tmp_path / filename
    js_path.write_text(js_source, encoding="utf-8")
    proc = subprocess.run([node, "--check", str(js_path)], capture_output=True, text=True, timeout=15)
    assert proc.returncode == 0, f"node --check failed for {filename}:\n{proc.stderr}\n{proc.stdout}"


def node_eval_offline_html(
    html_text: str,
    probe_js: str,
    tmp_path: Path,
    *,
    filename: str = "offline_probe.js",
) -> dict[str, Any]:
    """Run HTML inline scripts in an isolated Node vm with offline fetch & DOM stubs, then execute probe_js."""
    parser = _HtmlInspector()
    parser.feed(html_text)
    parser.close()
    combined_js = "\n;\n".join(parser.scripts)
    node_check_js(combined_js, tmp_path, filename="syntax_" + filename)

    seed_json = json.dumps(parser.elements)
    combined_b64 = base64.b64encode(combined_js.encode("utf-8")).decode("ascii")
    probe_b64 = base64.b64encode(probe_js.encode("utf-8")).decode("ascii")

    runner = f"""
const vm = require('vm');
const seedElements = {seed_json};
const combinedJs = Buffer.from({json.dumps(combined_b64)}, 'base64').toString('utf8');
const probeJs = Buffer.from({json.dumps(probe_b64)}, 'base64').toString('utf8');

const elements = [];
const byId = new Map();
const docListeners = {{}};
const winListeners = {{}};
const spoken = [];
const audioEvents = [];
const fetchCalls = [];
const activeTimers = new Set();
const activeIntervals = new Set();
let unhandledAsyncError = null;
process.on('unhandledRejection', (err) => {{
  if (!unhandledAsyncError) unhandledAsyncError = err;
}});
process.on('uncaughtException', (err) => {{
  if (!unhandledAsyncError) unhandledAsyncError = err;
}});

function registerElement(el) {{
  if (!elements.includes(el)) elements.push(el);
  if (el._id && !byId.has(el._id)) byId.set(el._id, el);
  return el;
}}

function unregisterSubtree(el) {{
  const idx = elements.indexOf(el);
  if (idx !== -1) elements.splice(idx, 1);
  if (el._id && byId.get(el._id) === el) byId.delete(el._id);
  for (const ch of (el.children || [])) unregisterSubtree(ch);
}}

function decodeHtmlEntities(s) {{
  return String(s || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}}

function parseAttrs(attrStr) {{
  const out = {{ data: {{}} }};
  const re = /([a-zA-Z0-9_-]+)(?:\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s>]+)))?/g;
  let m;
  while ((m = re.exec(attrStr)) !== null) {{
    const k = m[1].toLowerCase();
    const v = decodeHtmlEntities(m[2] ?? m[3] ?? m[4] ?? '');
    if (k === 'id') out.id = v;
    else if (k === 'class') out.className = v;
    else if (k === 'type') out.type = v;
    else if (k === 'value') out.value = v;
    else if (k === 'placeholder') out.placeholder = v;
    else if (k === 'onclick') out.onclick = v;
    else if (k.startsWith('data-')) out.data[k.slice(5)] = v;
  }}
  return out;
}}

function parseHtmlInto(parentEl, html) {{
  const voidTags = new Set(['br', 'hr', 'img', 'input', 'meta', 'link']);
  const tokenRe = /<(\\/?)([a-zA-Z0-9-]+)([^>]*)>|([^<]+)/g;
  const stack = [parentEl];
  let m;
  while ((m = tokenRe.exec(String(html || ''))) !== null) {{
    if (m[4] !== undefined) {{
      const txt = decodeHtmlEntities(m[4]);
      const cur = stack[stack.length - 1];
      if (txt) {{
        cur._text = cur._text ? (cur._text + txt) : txt;
      }}
      continue;
    }}
    const isClose = m[1] === '/';
    const tag = m[2].toLowerCase();
    const attrStr = m[3] || '';
    if (isClose) {{
      for (let i = stack.length - 1; i >= 1; i--) {{
        if (stack[i].tagName.toLowerCase() === tag) {{
          stack.length = i;
          break;
        }}
      }}
      continue;
    }}
    const attrs = parseAttrs(attrStr);
    const child = makeElement(Object.assign({{ tag }}, attrs));
    const cur = stack[stack.length - 1];
    child.parentNode = cur;
    cur.children.push(child);
    registerElement(child);
    const selfClose = /\\/\\s*$/.test(attrStr) || voidTags.has(tag);
    if (!selfClose) stack.push(child);
  }}
}}

function matchesSimpleSelector(el, sel) {{
  if (!sel || !el || !el.tagName) return false;
  let rest = sel.trim();
  if (!rest) return false;
  const tagMatch = rest.match(/^[a-zA-Z0-9_-]+/);
  if (tagMatch) {{
    if (el.tagName.toLowerCase() !== tagMatch[0].toLowerCase()) return false;
    rest = rest.slice(tagMatch[0].length);
  }}
  while (rest.length > 0) {{
    if (rest[0] === '#') {{
      const idM = rest.slice(1).match(/^[a-zA-Z0-9_-]+/);
      if (!idM || el.id !== idM[0]) return false;
      rest = rest.slice(1 + idM[0].length);
    }} else if (rest[0] === '.') {{
      const clsM = rest.slice(1).match(/^[a-zA-Z0-9_-]+/);
      if (!clsM || !el.classList.contains(clsM[0])) return false;
      rest = rest.slice(1 + clsM[0].length);
    }} else {{
      const attrM = rest.match(/^\\[([^\\]=]+)(?:=['"]?([^\\]'"]+)['"]?)?\\]/);
      if (!attrM) return false;
      const val = el.getAttribute(attrM[1]);
      if (attrM[2] !== undefined ? val !== attrM[2] : val === null) return false;
      rest = rest.slice(attrM[0].length);
    }}
  }}
  return true;
}}

function matchesSelector(el, selector) {{
  const parts = String(selector || '').trim().split(/\\s+/).filter(Boolean);
  if (!parts.length) return false;
  if (!matchesSimpleSelector(el, parts[parts.length - 1])) return false;
  let cur = el.parentNode;
  for (let i = parts.length - 2; i >= 0; i--) {{
    while (cur && !matchesSimpleSelector(cur, parts[i])) cur = cur.parentNode;
    if (!cur) return false;
    cur = cur.parentNode;
  }}
  return true;
}}

function collectDescendants(root, selector, acc) {{
  for (const ch of (root.children || [])) {{
    if (matchesSelector(ch, selector)) acc.push(ch);
    collectDescendants(ch, selector, acc);
  }}
}}

function makeElement(seed) {{
  const listeners = {{}};
  const clsSet = new Set(String(seed.className || '').split(/\\s+/).filter(Boolean));
  const el = {{
    tagName: String(seed.tag || 'div').toUpperCase(),
    _id: seed.id || '',
    type: seed.type || '',
    value: seed.value || '',
    placeholder: seed.placeholder || '',
    dataset: Object.assign({{}}, seed.data || {{}}),
    _onclick: seed.onclick || '',
    _text: seed.text || '',
    _html: seed.text || '',
    disabled: false,
    checked: Boolean(seed.checked),
    selectedIndex: 0,
    options: [],
    width: 320,
    height: 240,
    style: {{ setProperty() {{}} }},
    getContext() {{
      return {{
        fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, font: '10px monospace',
        fillRect() {{}}, clearRect() {{}}, strokeRect() {{}}, beginPath() {{}}, closePath() {{}},
        moveTo() {{}}, lineTo() {{}}, fill() {{}}, stroke() {{}}, ellipse() {{}}, arc() {{}},
        fillText() {{}}, save() {{}}, restore() {{}},
      }};
    }},
    children: [],
    parentNode: null,
    offsetLeft: 0,
    offsetTop: 0,
    offsetWidth: 400,
    offsetHeight: 300,
    get id() {{ return el._id; }},
    set id(v) {{
      if (el._id && byId.get(el._id) === el) byId.delete(el._id);
      el._id = String(v || '');
      if (el._id) byId.set(el._id, el);
    }},
    get firstChild() {{ return el.children[0] || null; }},
    classList: {{
      add(...xs) {{ xs.forEach(x => clsSet.add(x)); }},
      remove(...xs) {{ xs.forEach(x => clsSet.delete(x)); }},
      toggle(x, force) {{
        if (force === undefined) {{ if (clsSet.has(x)) clsSet.delete(x); else clsSet.add(x); }}
        else if (force) clsSet.add(x); else clsSet.delete(x);
      }},
      contains(x) {{ return clsSet.has(x); }}
    }},
    get className() {{ return Array.from(clsSet).join(' '); }},
    set className(v) {{ clsSet.clear(); String(v||'').split(/\\s+/).filter(Boolean).forEach(x => clsSet.add(x)); }},
    get textContent() {{
      if (!el.children.length) return el._text;
      const parts = [];
      if (el._text) parts.push(el._text);
      for (const c of el.children) {{
        const ct = c.textContent;
        if (ct) parts.push(ct);
      }}
      return parts.join(' ').replace(/\\s+/g, ' ').trim();
    }},
    set textContent(v) {{
      for (const ch of el.children) unregisterSubtree(ch);
      el.children = [];
      el._text = String(v ?? '');
      el._html = el._text;
    }},
    get innerText() {{ return el.textContent; }},
    set innerText(v) {{ el.textContent = v; }},
    get innerHTML() {{ return el._html; }},
    set innerHTML(v) {{
      for (const ch of el.children) unregisterSubtree(ch);
      el.children = [];
      el._text = '';
      el._html = String(v ?? '');
      parseHtmlInto(el, el._html);
    }},
    addEventListener(ev, fn) {{ (listeners[ev] = listeners[ev] || []).push(fn); }},
    removeEventListener(ev, fn) {{
      if (listeners[ev]) listeners[ev] = listeners[ev].filter(f => f !== fn);
    }},
    dispatchEvent(evObj) {{
      const typ = typeof evObj === 'string' ? evObj : evObj.type;
      const evt = typeof evObj === 'string'
        ? {{ type: typ, preventDefault() {{}}, stopPropagation() {{}}, target: el }}
        : Object.assign({{ preventDefault() {{}}, stopPropagation() {{}}, target: el }}, evObj);
      for (const fn of (listeners[typ] || [])) fn.call(el, evt);
      return true;
    }},
    click() {{
      if (el._onclick) {{
        sandbox.__zoeCurTarget = el;
        vm.runInContext('(function(){{ ' + el._onclick + ' }}).call(__zoeCurTarget)', ctx);
      }}
      el.dispatchEvent({{ type: 'click', target: el, preventDefault() {{}}, stopPropagation() {{}} }});
    }},
    appendChild(child) {{
      if (!child) return child;
      if (child.parentNode && Array.isArray(child.parentNode.children)) {{
        const pidx = child.parentNode.children.indexOf(child);
        if (pidx !== -1) child.parentNode.children.splice(pidx, 1);
      }}
      child.parentNode = el;
      el.children.push(child);
      registerElement(child);
      return child;
    }},
    removeChild(child) {{
      const idx = el.children.indexOf(child);
      if (idx !== -1) {{
        el.children.splice(idx, 1);
        child.parentNode = null;
        unregisterSubtree(child);
      }}
      return child;
    }},
    remove() {{
      if (el.parentNode && typeof el.parentNode.removeChild === 'function') {{
        el.parentNode.removeChild(el);
      }} else {{
        unregisterSubtree(el);
      }}
    }},
    closest(sel) {{
      let cur = el;
      while (cur) {{
        if (matchesSelector(cur, sel)) return cur;
        cur = cur.parentNode;
      }}
      return null;
    }},
    setAttribute(k, v) {{
      if (k === 'id') el.id = String(v);
      else if (k === 'class') el.className = String(v);
      else if (k === 'value') el.value = String(v);
      else if (k === 'onclick') el._onclick = String(v);
      else if (k.startsWith('data-')) el.dataset[k.slice(5)] = String(v);
    }},
    getAttribute(k) {{
      if (k === 'id') return el.id;
      if (k === 'class') return el.className;
      if (k === 'value') return el.value;
      if (k.startsWith('data-')) return el.dataset[k.slice(5)] ?? null;
      return null;
    }},
    querySelector(sel) {{
      const found = el.querySelectorAll(sel);
      return found[0] || null;
    }},
    querySelectorAll(sel) {{
      const acc = [];
      collectDescendants(el, sel, acc);
      return acc;
    }},
    scrollIntoView() {{}},
    focus() {{}},
  }};
  return el;
}}

for (const seed of seedElements) {{
  const el = makeElement(seed);
  registerElement(el);
}}
for (let idx = 0; idx < seedElements.length; idx++) {{
  const pidx = seedElements[idx].parentIdx;
  if (typeof pidx === 'number' && pidx >= 0 && pidx < elements.length && pidx !== idx) {{
    elements[idx].parentNode = elements[pidx];
    elements[pidx].children.push(elements[idx]);
  }}
}}

const bodyEl = elements.find(e => e.tagName === 'BODY') || makeElement({{ tag: 'body' }});
if (!elements.includes(bodyEl)) registerElement(bodyEl);

const sandbox = {{
  console,
  Math, JSON, Date, Array, Object, String, Number, Boolean, RegExp, Error, Promise, Set, Map,
  encodeURIComponent, decodeURIComponent, parseInt, parseFloat, isNaN, isFinite,
  innerWidth: 1280,
  innerHeight: 800,
  AbortController: function() {{
    this.signal = {{ aborted: false }};
    this.abort = () => {{ this.signal.aborted = true; }};
  }},
  setImmediate(fn, ...args) {{
    if (typeof fn !== 'function') return 0;
    return setImmediate(() => fn(...args));
  }},
  setTimeout(fn, delay = 0, ...args) {{
    if (typeof fn !== 'function') return 0;
    const ms = Math.max(0, Number(delay) || 0);
    const h = setTimeout(() => {{
      activeTimers.delete(h);
      fn(...args);
    }}, ms);
    if (typeof h.unref === 'function') h.unref();
    activeTimers.add(h);
    return h;
  }},
  clearTimeout(h) {{
    if (h) {{ clearTimeout(h); activeTimers.delete(h); }}
  }},
  setInterval(fn, delay = 0, ...args) {{
    if (typeof fn !== 'function') return 0;
    const ms = Math.max(10, Number(delay) || 10);
    const h = setInterval(() => fn(...args), ms);
    if (typeof h.unref === 'function') h.unref();
    activeIntervals.add(h);
    return h;
  }},
  clearInterval(h) {{
    if (h) {{ clearInterval(h); activeIntervals.delete(h); }}
  }},
  requestAnimationFrame(fn) {{
    if (typeof fn !== 'function') return 0;
    const h = setTimeout(() => {{ activeTimers.delete(h); fn(Date.now()); }}, 0);
    if (typeof h.unref === 'function') h.unref();
    activeTimers.add(h);
    return h;
  }},
  addEventListener(ev, fn) {{ (winListeners[ev] = winListeners[ev] || []).push(fn); }},
  removeEventListener(ev, fn) {{
    if (winListeners[ev]) winListeners[ev] = winListeners[ev].filter(f => f !== fn);
  }},
  dispatchEvent(evObj) {{
    const typ = typeof evObj === 'string' ? evObj : evObj.type;
    const evt = typeof evObj === 'string'
      ? {{ type: typ, preventDefault() {{}}, target: sandbox }}
      : Object.assign({{ preventDefault() {{}}, target: sandbox }}, evObj);
    for (const fn of (winListeners[typ] || [])) fn.call(sandbox, evt);
    return true;
  }},
  __zoeTestSpoken: spoken,
  __zoeTestAudio: audioEvents,
  __zoeTestFetchCalls: fetchCalls,
  __zoeElements: elements,
  __zoeCurTarget: null,
  navigator: {{ userAgent: 'ZoeOfflineE2E/1.0', clipboard: {{ writeText: async () => {{}} }} }},
  location: {{ href: 'http://127.0.0.1:0/', origin: 'http://127.0.0.1:0', pathname: '/', protocol: 'http:' }},
  localStorage: {{
    _d: {{}},
    getItem(k) {{ return Object.prototype.hasOwnProperty.call(this._d, k) ? this._d[k] : null; }},
    setItem(k, v) {{ this._d[k] = String(v); }},
    removeItem(k) {{ delete this._d[k]; }},
  }},
  SpeechSynthesisUtterance: function(text) {{
    this.text = String(text || '');
    this.pitch = 1.0;
    this.rate = 1.0;
    this.volume = 1.0;
    this.voice = null;
  }},
  speechSynthesis: {{
    cancel() {{}},
    getVoices() {{ return []; }},
    speak(utt) {{
      spoken.push({{ text: utt.text, pitch: utt.pitch, rate: utt.rate }});
    }},
  }},
  AudioContext: function() {{
    const makeParam = () => ({{
      value: 0,
      setValueAtTime(v) {{ this.value = v; }},
      exponentialRampToValueAtTime(v) {{ this.value = v; }},
      linearRampToValueAtTime(v) {{ this.value = v; }},
    }});
    this.currentTime = 0;
    this.destination = {{}};
    this.state = 'running';
    this.resume = async () => {{}};
    this.createOscillator = () => {{
      const osc = {{
        type: 'sine',
        frequency: makeParam(),
        connect() {{ return osc; }},
        start() {{ audioEvents.push({{ kind: 'osc', freq: osc.frequency.value }}); }},
        stop() {{}},
      }};
      return osc;
    }};
    this.createGain = () => ({{ gain: makeParam(), connect() {{ return this; }} }});
    this.createBiquadFilter = () => ({{ type: 'bandpass', frequency: makeParam(), Q: makeParam(), connect() {{ return this; }} }});
    this.createBuffer = (ch, len, sr) => ({{ getChannelData: () => new Float32Array(len) }});
    this.createBufferSource = () => ({{ buffer: null, connect() {{}}, start() {{ audioEvents.push({{ kind: 'buf' }}); }}, stop() {{}} }});
  }},
  Audio: function(src) {{
    this.src = src || '';
    this.play = async () => {{ audioEvents.push({{ kind: 'audio', src: this.src }}); }};
    this.pause = () => {{}};
  }},
  fetch: async function(url, opts) {{
    fetchCalls.push({{ url: String(url), opts: opts || {{}} }});
    throw new Error('ECONNREFUSED offline test');
  }},
  document: {{
    body: bodyEl,
    documentElement: bodyEl,
    getElementById(id) {{
      if (!byId.has(id)) {{
        const created = makeElement({{ tag: 'div', id }});
        registerElement(created);
      }}
      return byId.get(id);
    }},
    querySelector(sel) {{
      if (sel.startsWith('#') && !/\\s|\\./.test(sel)) return this.getElementById(sel.slice(1));
      return elements.find(e => matchesSelector(e, sel)) || null;
    }},
    querySelectorAll(sel) {{
      return elements.filter(e => matchesSelector(e, sel));
    }},
    createElement(tag) {{
      const created = makeElement({{ tag }});
      registerElement(created);
      return created;
    }},
    addEventListener(ev, fn) {{ (docListeners[ev] = docListeners[ev] || []).push(fn); }},
    removeEventListener(ev, fn) {{
      if (docListeners[ev]) docListeners[ev] = docListeners[ev].filter(f => f !== fn);
    }},
  }},
}};
sandbox.window = sandbox;
sandbox.self = sandbox;
sandbox.globalThis = sandbox;
sandbox.webkitAudioContext = sandbox.AudioContext;
sandbox.webkitSpeechRecognition = function() {{ this.start = () => {{}}; this.stop = () => {{}}; }};
sandbox.SpeechRecognition = sandbox.webkitSpeechRecognition;

const ctx = vm.createContext(sandbox);
(async () => {{
  try {{
    vm.runInContext(combinedJs, ctx);
    for (const fn of (docListeners['DOMContentLoaded'] || [])) {{
      await fn();
    }}
    await new Promise(r => setImmediate(r));
    const result = await vm.runInContext('(async () => {{\\n' + probeJs + '\\n}})()', ctx);
    await new Promise(r => setImmediate(r));
    if (unhandledAsyncError) throw unhandledAsyncError;
    process.stdout.write(JSON.stringify({{ ok: true, result, spoken, audioEvents, fetchCalls }}));
  }} finally {{
    for (const h of activeTimers) clearTimeout(h);
    for (const h of activeIntervals) clearInterval(h);
    activeTimers.clear();
    activeIntervals.clear();
  }}
}})().catch(err => {{
  process.stdout.write(JSON.stringify({{ ok: false, error: String(err && err.stack || err) }}));
  process.exitCode = 1;
}});
"""
    runner_path = tmp_path / filename
    runner_path.write_text(runner, encoding="utf-8")
    proc = subprocess.run([find_node_bin(), str(runner_path)], capture_output=True, text=True, timeout=20)
    assert proc.returncode == 0, f"Node offline eval failed: {proc.stdout}\n{proc.stderr}"
    parsed = json.loads(proc.stdout)
    assert parsed.get("ok"), f"Node probe error: {parsed}"
    return parsed


# ---------------------------------------------------------------------------
# Android javac & JUnit4 Helpers
# ---------------------------------------------------------------------------

def discover_cached_android_jars() -> list[Path]:
    """Locate cached android.jar, junit-4.13.2.jar, hamcrest, and AndroidX/MediaPipe/Guava jars."""
    caches = Path.home() / ".gradle" / "caches"
    if not (caches / "8.11.1").is_dir() and Path("/home/cowboy/.gradle/caches").is_dir():
        caches = Path("/home/cowboy/.gradle/caches")
    android_jars = sorted(caches.glob("8.*/transforms/*/transformed/android.jar"))
    junit_jars = sorted(caches.glob("modules-2/files-2.1/junit/junit/4.13.2/*/junit-4.13.2.jar"))
    hamcrest_core = sorted(caches.glob("modules-2/files-2.1/org.hamcrest/hamcrest-core/1.3/*/hamcrest-core-1.3.jar"))
    hamcrest_lib = sorted(caches.glob("modules-2/files-2.1/org.hamcrest/hamcrest-library/1.3/*/hamcrest-library-1.3.jar"))
    assert android_jars, f"android.jar not found in {caches}"
    assert junit_jars, f"junit-4.13.2.jar not found in {caches}"
    assert hamcrest_core, f"hamcrest-core-1.3.jar not found in {caches}"

    jars: list[Path] = [android_jars[-1], junit_jars[-1], hamcrest_core[-1]]
    if hamcrest_lib:
        jars.append(hamcrest_lib[-1])

    seen_names: set[str] = {p.name for p in jars}
    for jar in sorted(caches.glob("8.*/transforms/*/transformed/*/jars/classes.jar")):
        key = str(jar.parent.parent.name) + "/classes.jar"
        if key not in seen_names:
            seen_names.add(key)
            jars.append(jar)
    for jar in sorted(caches.glob("modules-2/files-2.1/*/*/*/*/*.jar")):
        if jar.name.endswith(("-sources.jar", "-javadoc.jar", "-test.jar")):
            continue
        if jar.name not in seen_names:
            seen_names.add(jar.name)
            jars.append(jar)
    return jars


def compile_pure_java_subset(tmp_path: Path) -> dict[str, Any]:
    """Compile non-R, non-UI Android Java core classes into an isolated build dir."""
    jars = discover_cached_android_jars()
    java_main = REPO_ROOT / "mobile" / "android" / "app" / "src" / "main" / "java" / "research" / "zoetic" / "zoe"
    sources: list[Path] = []
    for jf in sorted(java_main.glob("*.java")):
        txt = jf.read_text(encoding="utf-8")
        uses_r = bool(re.search(r"\bR\.(id|layout|string|drawable|color|style|xml|mipmap|raw)\b", txt))
        is_ui = jf.stem.endswith(("Activity", "View", "Sheet")) or jf.stem in (
            "Ui", "DeviceAiController", "SpatialTelemetryCollector",
        )
        if not uses_r and not is_ui:
            sources.append(jf)

    build_dir = (tmp_path / "jbuild").resolve()
    build_dir.mkdir(parents=True, exist_ok=True)
    cp = os.pathsep.join(str(p) for p in jars)
    cmd = ["javac", "-Xlint:none", "-cp", cp, "-d", str(build_dir), *[str(s) for s in sources]]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, f"javac pure-Java compile failed:\n{proc.stderr}\n{proc.stdout}"
    full_cp = os.pathsep.join([str(build_dir), cp])
    return {"build_dir": build_dir, "classpath": full_cp, "sources": sources}


def run_junit_classes(
    build_dir: Path,
    classpath: str,
    test_java_paths: list[Path],
    fq_class_names: list[str],
) -> subprocess.CompletedProcess[str]:
    """Compile JUnit4 test files against build_dir and run org.junit.runner.JUnitCore."""
    comp = subprocess.run(
        ["javac", "-Xlint:none", "-cp", classpath, "-d", str(build_dir), *[str(p) for p in test_java_paths]],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert comp.returncode == 0, f"JUnit javac compile failed:\n{comp.stderr}\n{comp.stdout}"
    return subprocess.run(
        ["java", "-cp", classpath, "org.junit.runner.JUnitCore", *fq_class_names],
        capture_output=True,
        text=True,
        timeout=60,
    )


def run_java_probe(
    build_dir: Path,
    classpath: str,
    class_name: str,
    java_source: str,
    tmp_path: Path,
    args: tuple[str, ...] = (),
) -> str:
    """Compile an ephemeral Java probe against compiled Android classes and execute it."""
    probe_dir = (tmp_path / f"probe_{class_name}").resolve()
    probe_dir.mkdir(parents=True, exist_ok=True)
    src_file = probe_dir / f"{class_name}.java"
    src_file.write_text(java_source, encoding="utf-8")
    comp = subprocess.run(
        ["javac", "-Xlint:none", "-cp", classpath, "-d", str(probe_dir), str(src_file)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert comp.returncode == 0, f"Java probe compile failed ({class_name}):\n{comp.stderr}\n{comp.stdout}"
    run_cp = os.pathsep.join([str(probe_dir), classpath])
    proc = subprocess.run(
        ["java", "-cp", run_cp, f"research.zoetic.zoe.{class_name}", *args],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, (
        f"Java probe {class_name} exited {proc.returncode}:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
    )
    return proc.stdout


# ---------------------------------------------------------------------------
# Apple Swift / pbxproj Structural & Parity Helpers
# ---------------------------------------------------------------------------

def check_swift_balanced_delimiters(path_or_text: Path | str, *, is_path: bool = True) -> list[str]:
    """Lex Swift source (handling comments, raw strings, and nested \\(...) interpolation) and return delimiter errors."""
    text = Path(path_or_text).read_text(encoding="utf-8") if is_path else str(path_or_text)
    errors: list[str] = []
    stack: list[tuple[str, int]] = []
    interp_stack: list[tuple[int, bool, int]] = []  # (stack_idx_of_paren, is_multiline, raw_hashes)
    pairs = {"{": "}", "(": ")", "[": "]"}
    closing = {v: k for k, v in pairs.items()}
    i = 0
    n = len(text)
    line = 1
    block_comment_depth = 0
    in_line_comment = False
    in_string = False
    in_multiline_string = False
    raw_hashes = 0

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "\n":
            line += 1
            in_line_comment = False
            if in_string:
                errors.append(f"Unclosed string literal at line {line - 1}")
                in_string = False
                raw_hashes = 0
            elif interp_stack and not interp_stack[-1][1]:
                errors.append(f"Newline inside single-line string interpolation at line {line - 1}")
            i += 1
            continue

        if in_line_comment:
            i += 1
            continue

        if block_comment_depth > 0:
            if ch == "/" and nxt == "*":
                block_comment_depth += 1
                i += 2
                continue
            if ch == "*" and nxt == "/":
                block_comment_depth -= 1
                i += 2
                continue
            i += 1
            continue

        if in_multiline_string:
            if raw_hashes == 0 and ch == "\\":
                if nxt == "(":
                    interp_stack.append((len(stack), True, 0))
                    stack.append(("(", line))
                    in_multiline_string = False
                    i += 2
                    continue
                i += 2
                continue
            if raw_hashes > 0 and ch == "\\" and text[i + 1 : i + 1 + raw_hashes] == "#" * raw_hashes and (
                i + 1 + raw_hashes < n and text[i + 1 + raw_hashes] == "("
            ):
                interp_stack.append((len(stack), True, raw_hashes))
                stack.append(("(", line))
                in_multiline_string = False
                raw_hashes = 0
                i += 2 + interp_stack[-1][2]
                continue
            if text[i : i + 3] == '"""' and (raw_hashes == 0 or text[i + 3 : i + 3 + raw_hashes] == "#" * raw_hashes):
                in_multiline_string = False
                i += 3 + raw_hashes
                raw_hashes = 0
                continue
            i += 1
            continue

        if in_string:
            if raw_hashes == 0 and ch == "\\":
                if nxt == "(":
                    interp_stack.append((len(stack), False, 0))
                    stack.append(("(", line))
                    in_string = False
                    i += 2
                    continue
                i += 2
                continue
            if raw_hashes > 0 and ch == "\\" and text[i + 1 : i + 1 + raw_hashes] == "#" * raw_hashes and (
                i + 1 + raw_hashes < n and text[i + 1 + raw_hashes] == "("
            ):
                interp_stack.append((len(stack), False, raw_hashes))
                stack.append(("(", line))
                in_string = False
                raw_hashes = 0
                i += 2 + interp_stack[-1][2]
                continue
            if ch == '"' and (raw_hashes == 0 or text[i + 1 : i + 1 + raw_hashes] == "#" * raw_hashes):
                in_string = False
                i += 1 + raw_hashes
                raw_hashes = 0
                continue
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            block_comment_depth += 1
            i += 2
            continue
        if ch == "#":
            j = i
            while j < n and text[j] == "#":
                j += 1
            hc = j - i
            if text[j : j + 3] == '"""':
                in_multiline_string = True
                raw_hashes = hc
                i = j + 3
                continue
            if j < n and text[j] == '"':
                in_string = True
                raw_hashes = hc
                i = j + 1
                continue
        if text[i : i + 3] == '"""':
            in_multiline_string = True
            raw_hashes = 0
            i += 3
            continue
        if ch == '"':
            in_string = True
            raw_hashes = 0
            i += 1
            continue

        if ch in pairs:
            stack.append((ch, line))
        elif ch in closing:
            if not stack or stack[-1][0] != closing[ch]:
                got = stack[-1] if stack else ("<empty>", line)
                errors.append(f"Unmatched {ch!r} at line {line} (top={got})")
            else:
                stack.pop()
                if ch == ")" and interp_stack and len(stack) == interp_stack[-1][0]:
                    _, was_multi, rh = interp_stack.pop()
                    raw_hashes = rh
                    if was_multi:
                        in_multiline_string = True
                    else:
                        in_string = True
        i += 1

    if block_comment_depth > 0:
        errors.append("Unclosed block comment /* ... */")
    if in_multiline_string:
        errors.append("Unclosed multiline string literal")
    if in_string:
        errors.append("Unclosed string literal at EOF")
    for opener, oline in stack:
        errors.append(f"Unclosed {opener!r} opened at line {oline}")
    return errors


def parse_pbxproj_files(pbxproj_path: Path) -> dict[str, Any]:
    """Parse PBXFileReference, PBXGroup, PBXBuildFile, and PBXSourcesBuildPhase from project.pbxproj."""
    txt = pbxproj_path.read_text(encoding="utf-8")
    file_refs: dict[str, dict[str, str]] = {}
    for m in re.finditer(
        r"([A-F0-9]{24})(?:\s*/\*[^*]*?\*/)?\s*=\s*\{[^}]*?isa\s*=\s*PBXFileReference;([^}]+)\};",
        txt,
        re.DOTALL,
    ):
        oid, body = m.group(1), m.group(2)
        pm = re.search(r'path\s*=\s*(?:"([^"]+)"|([^\s;]+))', body)
        tm = re.search(r'(?:lastKnownFileType|explicitFileType)\s*=\s*(?:"([^"]+)"|([^\s;]+))', body)
        sm = re.search(r'sourceTree\s*=\s*(?:"([^"]+)"|([^\s;]+))', body)
        path_val = (pm.group(1) or pm.group(2)) if pm else ""
        file_type = (tm.group(1) or tm.group(2)) if tm else ""
        source_tree = (sm.group(1) or sm.group(2)) if sm else ""
        file_refs[oid] = {"path": path_val, "fileType": file_type, "sourceTree": source_tree}

    build_files: dict[str, str] = {}
    for m in re.finditer(
        r"([A-F0-9]{24})(?:\s*/\*[^*]*?\*/)?\s*=\s*\{\s*isa\s*=\s*PBXBuildFile\b((?:[^{}]|\{[^{}]*\})*)\};",
        txt,
        re.DOTALL,
    ):
        oid, body = m.group(1), m.group(2)
        fm = re.search(r"fileRef\s*=\s*([A-F0-9]{24})(?:\s*/\*[^*]*?\*/)?\s*;", body)
        if fm:
            build_files[oid] = fm.group(1)

    sources_block_m = re.search(
        r"isa\s*=\s*PBXSourcesBuildPhase;.*?files\s*=\s*\((.*?)\);",
        txt,
        re.DOTALL,
    )
    source_build_ids: list[str] = []
    if sources_block_m:
        source_build_ids = re.findall(r"[A-F0-9]{24}", sources_block_m.group(1))
    source_file_ref_ids = {build_files[bid] for bid in source_build_ids if bid in build_files}

    groups: dict[str, dict[str, Any]] = {}
    for m in re.finditer(
        r"([A-F0-9]{24})(?:\s*/\*[^*]*?\*/)?\s*=\s*\{[^}]*?isa\s*=\s*PBXGroup;(.*?)\};",
        txt,
        re.DOTALL,
    ):
        gid, body = m.group(1), m.group(2)
        children_m = re.search(r"children\s*=\s*\((.*?)\);", body, re.DOTALL)
        children = re.findall(r"[A-F0-9]{24}", children_m.group(1)) if children_m else []
        pm = re.search(r'path\s*=\s*(?:"([^"]+)"|([^\s;]+))', body)
        gpath = (pm.group(1) or pm.group(2)) if pm else ""
        groups[gid] = {"path": gpath, "children": children}

    ref_to_group_path: dict[str, str] = {}
    for gid, info in groups.items():
        if info["path"]:
            for cid in info["children"]:
                if cid in file_refs:
                    ref_to_group_path[cid] = info["path"]

    return {
        "file_refs": file_refs,
        "build_files": build_files,
        "source_file_ref_ids": source_file_ref_ids,
        "ref_to_group_path": ref_to_group_path,
    }


# ---------------------------------------------------------------------------
# Constitutional & Guarded-Path Helpers
# ---------------------------------------------------------------------------

def _iter_nested_dicts(obj: Any):
    """Yield every dict reachable anywhere inside nested dicts and lists."""
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            for v in cur.values():
                if isinstance(v, (dict, list, tuple)):
                    stack.append(v)
        elif isinstance(cur, (list, tuple)):
            for item in cur:
                if isinstance(item, (dict, list, tuple)):
                    stack.append(item)


def assert_constitutional_invariants(
    payload: dict[str, Any],
    *,
    require_loopback: bool = True,
    require_zero_cost: bool = False,
    require_full_constitution: bool = True,
) -> None:
    """Verify docs/CONSTITUTION.md invariants recursively across all nested dicts and lists."""
    assert isinstance(payload, dict), f"Expected payload dict, got {type(payload)}"

    expected_false = (
        "sentience_claimed",
        "l5_agi_qualified",
        "zoe_clone_claimed",
        "clinical_action_authorized",
        "flight_control_authorized",
        "cure_claim",
        "auto_flash_allowed",
    )
    core_required = (
        "sentience_claimed",
        "l5_agi_qualified",
        "zoe_clone_claimed",
        "clinical_action_authorized",
        "external_actions",
    )

    seen_keys: set[str] = set()
    for d in _iter_nested_dicts(payload):
        seen_keys.update(d.keys())
        for key in expected_false:
            if key in d:
                assert d[key] is False, f"Constitutional violation: {key}={d[key]!r} (must be False)"
        if "external_actions" in d:
            assert not isinstance(d["external_actions"], bool) and d["external_actions"] == 0, (
                f"external_actions={d['external_actions']!r} != 0"
            )
        if "loopback_only" in d and require_loopback:
            assert d["loopback_only"] is True, f"loopback_only={d['loopback_only']!r} != True"
        if "tokens_used" in d:
            assert not isinstance(d["tokens_used"], bool) and d["tokens_used"] == 0, (
                f"tokens_used={d['tokens_used']!r} != 0"
            )
        if "cloud_cost_usd" in d:
            assert not isinstance(d["cloud_cost_usd"], bool) and float(d["cloud_cost_usd"]) == 0.0, (
                f"cloud_cost_usd={d['cloud_cost_usd']!r} != 0.0"
            )

    assert "sentience_claimed" in seen_keys, f"Missing sentience_claimed in invariants: {sorted(seen_keys)}"
    if require_full_constitution:
        for req_key in core_required:
            assert req_key in seen_keys, f"Missing required constitutional key {req_key!r}: {sorted(seen_keys)}"
    if require_loopback:
        assert "loopback_only" in seen_keys, f"Missing required loopback_only=True: {sorted(seen_keys)}"
    if require_zero_cost:
        assert "cloud_cost_usd" in seen_keys, f"Missing required cloud_cost_usd=0.0: {sorted(seen_keys)}"


def assert_no_forbidden_imports(suite_dir: Path) -> None:
    """AST-scan all Python files in suite_dir to ensure zero imports of 4b68ef7a guarded modules."""
    forbidden_tokens = (
        "zoe_gem_os",
        "kloster_",
        "e2e_zoe_gem_os_v2",
        "e2e_cryptanalysis_expansion",
    )
    for py in sorted(suite_dir.glob("*.py")):
        src = py.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(py))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for bad in forbidden_tokens:
                        assert bad not in alias.name, f"Forbidden import {alias.name!r} in {py.name}"
            elif isinstance(node, ast.ImportFrom):
                mod_name = node.module or ""
                for bad in forbidden_tokens:
                    assert bad not in mod_name, f"Forbidden import from {mod_name!r} in {py.name}"
        if py.name not in ("conftest.py", "helpers.py", "test_tier0_infra.py"):
            for gp in GUARDED_PATHS_4B68EF7A:
                assert gp not in src, f"Unexpected guarded path reference {gp!r} in {py.name}"


def verify_sha256sums_orbit(repo_root: Path = REPO_ROOT) -> tuple[int, int, list[str]]:
    """Verify all entries in evidence/renaissance-orbit/SHA256SUMS.orbit against disk."""
    sums_path = repo_root / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
    lines = [
        ln.strip()
        for ln in sums_path.read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    matched = 0
    mismatched: list[str] = []
    for ln in lines:
        expected_hex, rel_path = ln.split(None, 1)
        fp = repo_root / rel_path
        if not fp.is_file():
            mismatched.append(f"{rel_path} (missing)")
            continue
        h = hashlib.sha256()
        with fp.open("rb") as fh:
            for chunk in iter(lambda: fh.read(65536), b""):
                h.update(chunk)
        if h.hexdigest() == expected_hex:
            matched += 1
        else:
            mismatched.append(f"{rel_path} (digest mismatch)")
    return matched, len(lines), mismatched


def check_sealed_protected_files_intact(repo_root: Path = REPO_ROOT) -> None:
    """Confirm code_elegance_analyzer.py and zoe_os.py match their sealed SHA256SUMS.orbit digests."""
    sums_path = repo_root / "evidence" / "renaissance-orbit" / "SHA256SUMS.orbit"
    seal_map: dict[str, str] = {}
    for ln in sums_path.read_text(encoding="utf-8").splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            hx, rel = ln.split(None, 1)
            seal_map[rel] = hx
    for rel in SEALED_PROTECTED_FILES:
        assert rel in seal_map, f"{rel} missing from SHA256SUMS.orbit"
        fp = repo_root / rel
        assert fp.is_file(), f"Missing sealed file {fp}"
        digest = hashlib.sha256(fp.read_bytes()).hexdigest()
        assert digest == seal_map[rel], f"Sealed file {rel} modified! expected={seal_map[rel]} got={digest}"
