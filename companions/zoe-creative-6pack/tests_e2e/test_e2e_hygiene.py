"""E16 Static Hygiene, Zero-Leak, Zero-CDN, Zero-Autoplay & Size Limit E2E Tests."""

from __future__ import annotations

from html.parser import HTMLParser
import os
from pathlib import Path
import re
import subprocess

from tests_e2e.e2e_common import HOME_LEAK_RE, RunContext, register_test

TEXT_SCAN_EXTS = frozenset(
    {".py", ".html", ".htm", ".js", ".mjs", ".css", ".svg", ".json", ".txt", ".scad"}
)
WEB_SCAN_EXTS = frozenset({".html", ".htm", ".js", ".mjs", ".css", ".svg"})
AUDIO_SCAN_EXTS = frozenset({".html", ".htm", ".js", ".mjs"})

W3C_XMLNS_URIS = frozenset(
    {
        "http" + "://www.w3.org/2000/svg",
        "https" + "://www.w3.org/2000/svg",
        "http" + "://www.w3.org/1999/xhtml",
        "https" + "://www.w3.org/1999/xhtml",
        "http" + "://www.w3.org/1999/xlink",
        "https" + "://www.w3.org/1999/xlink",
        "http" + "://www.w3.org/XML/1998/namespace",
        "https" + "://www.w3.org/XML/1998/namespace",
    }
)

PROTECTED_PORTS = (":" + "8774", ":" + "8776")
PROTECTED_MEDIA_ROOT = "/" + "media/"

_URL_SCHEME_RE = re.compile(r"(?:https?://)[^\s\"'<>()`]+", re.IGNORECASE)
_ATTR_EXTERNAL_RE = re.compile(
    r"""\b(?:src|href|data|poster|action)\s*=\s*(?:["']\s*((?:https?:)?//[^"'\s>]+)\s*["']|((?:https?:)?//[^\s"'=<>`]+))""",
    re.IGNORECASE,
)
_SRCSET_EXTERNAL_RE = re.compile(
    r"""\bsrcset\s*=\s*(?:["'](?:[^"']*[\s,])?(?:https?:)?//[^"']+["']|(?:https?:)?//[^\s"'=<>`]+)""",
    re.IGNORECASE,
)
_META_REFRESH_RE = re.compile(
    r"""<meta\b(?=[^>]*\bhttp-equiv\s*=\s*["']?\s*refresh\b)[^>]*\bcontent\s*=\s*(?:["'][^"']*\burl\s*=\s*(?:https?:)?//[^"']*["']|[^\s>]*\burl\s*=\s*(?:https?:)?//[^\s>"']*)""",
    re.IGNORECASE | re.DOTALL,
)
_CSS_URL_RE = re.compile(
    r"""(?:@import\s+(?:url\(\s*)?|url\(\s*)["']?\s*((?:https?:)?//[^"'\s)]+)""",
    re.IGNORECASE,
)
_JS_NET_RE = re.compile(
    r"""\b(?:fetch|WebSocket|EventSource)\s*\(\s*["'`]((?:https?:)?//[^"'`]+)|"""
    r"""\bimport\s*(?:[^"'`\n;]*\bfrom\s*)?["'`]((?:https?:)?//[^"'`]+)""",
    re.IGNORECASE,
)
_MEDIA_TAG_RE = re.compile(r"<(?:audio|video)\b([^>]*)>", re.IGNORECASE | re.DOTALL)
_AUTOPLAY_ATTR_RE = re.compile(r"\bautoplay\b", re.IGNORECASE)
_SCRIPT_BLOCK_RE = re.compile(
    r"<script\b([^>]*)>(.*?)</script>", re.IGNORECASE | re.DOTALL
)
_STYLE_BLOCK_RE = re.compile(
    r"<style\b([^>]*)>(.*?)</style>", re.IGNORECASE | re.DOTALL
)
_JS_AUTOPLAY_PROP_RE = re.compile(r"\.autoplay\s*=\s*true\b", re.IGNORECASE)
_AUDIO_TRIGGER_RE = re.compile(
    r"\bnew\s+(?:window\s*\.\s*)?(?:AudioContext|webkitAudioContext)\b|\.\s*play\s*\(",
    re.IGNORECASE,
)
_LIFECYCLE_HEADER_RE = re.compile(
    r"""(?:DOMContentLoaded|pageshow|window\s*\.\s*onload\s*=|addEventListener\s*\(\s*["']load["'])""",
    re.IGNORECASE,
)
_GESTURE_HEADER_RE = re.compile(
    r"""(?:click|pointerdown|mousedown|touchstart|keydown|keyup|change|input|submit)""",
    re.IGNORECASE,
)


def _walk_files(root: Path) -> list[Path]:
    """Walk root excluding .git directory, returning regular files/symlinks."""
    out: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = sorted(d for d in dirnames if d != ".git")
        base = Path(dirpath)
        for fname in sorted(filenames):
            out.append(base / fname)
    return out


def find_md_files(root: Path) -> list[Path]:
    """Return sorted list of any .md files (case-insensitive) under root."""
    return [p for p in _walk_files(root) if p.suffix.lower() == ".md"]


def find_home_leaks(root: Path) -> list[tuple[Path, int, str]]:
    """Find literal home-dir paths in text source/asset files under root."""
    home_str = str(Path.home())
    leaks: list[tuple[Path, int, str]] = []
    for path in _walk_files(root):
        if path.is_symlink() or path.suffix.lower() not in TEXT_SCAN_EXTS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if home_str in line or HOME_LEAK_RE.search(line):
                leaks.append((path, lineno, line.strip()[:160]))
    return leaks


def _strip_w3c_namespaces(text: str) -> str:
    cleaned = text
    for uri in W3C_XMLNS_URIS:
        cleaned = cleaned.replace(uri, "")
    return cleaned


_REGEX_PRE_KEYWORDS = frozenset(
    {
        "return",
        "throw",
        "case",
        "default",
        "delete",
        "void",
        "typeof",
        "await",
        "yield",
        "in",
        "of",
        "instanceof",
        "new",
        "else",
        "do",
    }
)
_CONTROL_PAREN_KEYWORDS = frozenset({"if", "while", "for", "with"})
_REGEX_PRE_CHARS = frozenset("=(,:[!&|?{};~^+-*%<>")


def _strip_js_comments_preserving_lines(code: str, preserve_strings: bool = False) -> str:
    """Replace JS comments and regex literals (and optionally string contents) with spaces."""
    out: list[str] = []
    i = 0
    n = len(code)
    in_single = False
    in_double = False
    in_backtick = False
    in_line_comment = False
    in_block_comment = False
    allow_regex = True
    last_was_ctrl_kw = False
    paren_stack: list[bool] = []

    while i < n:
        ch = code[i]
        nxt = code[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append("\n")
            else:
                out.append(" ")
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                out.append("  ")
                i += 2
            elif ch == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
            continue

        if in_single or in_double or in_backtick:
            if ch == "\\" and i + 1 < n:
                if preserve_strings:
                    out.append(ch)
                    out.append(nxt)
                else:
                    out.append(" ")
                    out.append("\n" if nxt == "\n" else " ")
                i += 2
                continue
            if (in_single and ch == "'") or (in_double and ch == '"') or (in_backtick and ch == "`"):
                in_single = in_double = in_backtick = False
                allow_regex = False
                last_was_ctrl_kw = False
                out.append(ch)
            elif ch == "\n":
                out.append("\n")
            else:
                out.append(ch if preserve_strings else " ")
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            out.append("  ")
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            out.append("  ")
            i += 2
            continue
        if ch == "/" and allow_regex:
            j = i + 1
            in_char_class = False
            closed_at = -1
            while j < n:
                rc = code[j]
                if rc in ("\n", "\r"):
                    break
                if rc == "\\":
                    if j + 1 < n and code[j + 1] not in ("\n", "\r"):
                        j += 2
                        continue
                    break
                if rc == "[" and not in_char_class:
                    in_char_class = True
                elif rc == "]" and in_char_class:
                    in_char_class = False
                elif rc == "/" and not in_char_class:
                    closed_at = j
                    break
                j += 1
            if closed_at != -1:
                k = closed_at + 1
                while k < n and code[k].isalpha():
                    k += 1
                out.append("/")
                out.append(" " * (closed_at - i - 1))
                out.append("/")
                out.append(" " * (k - closed_at - 1))
                i = k
                allow_regex = False
                last_was_ctrl_kw = False
                continue

        if ch == "'":
            in_single = True
            out.append(ch)
            i += 1
            continue
        if ch == '"':
            in_double = True
            out.append(ch)
            i += 1
            continue
        if ch == "`":
            in_backtick = True
            out.append(ch)
            i += 1
            continue

        if ch.isspace():
            out.append(ch)
            i += 1
            continue

        if ch.isalpha() or ch in ("_", "$"):
            j = i + 1
            while j < n and (code[j].isalnum() or code[j] in ("_", "$")):
                j += 1
            ident = code[i:j]
            out.append(ident)
            allow_regex = ident in _REGEX_PRE_KEYWORDS
            last_was_ctrl_kw = (ident in _CONTROL_PAREN_KEYWORDS) or (
                ident == "await" and last_was_ctrl_kw
            )
            i = j
            continue

        if ch.isdigit():
            j = i + 1
            while j < n and (code[j].isalnum() or code[j] in ("_", ".")):
                j += 1
            out.append(code[i:j])
            allow_regex = False
            last_was_ctrl_kw = False
            i = j
            continue

        if (ch == "+" and nxt == "+") or (ch == "-" and nxt == "-"):
            out.append(code[i : i + 2])
            allow_regex = False
            last_was_ctrl_kw = False
            i += 2
            continue

        if ch == "(":
            out.append(ch)
            paren_stack.append(last_was_ctrl_kw)
            last_was_ctrl_kw = False
            allow_regex = True
            i += 1
            continue

        if ch == ")":
            out.append(ch)
            is_ctrl = paren_stack.pop() if paren_stack else False
            last_was_ctrl_kw = False
            allow_regex = is_ctrl
            i += 1
            continue

        out.append(ch)
        last_was_ctrl_kw = False
        allow_regex = ch in _REGEX_PRE_CHARS
        i += 1

    return "".join(out)


def find_external_cdns(root: Path) -> list[tuple[Path, int, str]]:
    """Detect external http(s):// or protocol-relative // resource references, excluding W3C xmlns."""
    findings: list[tuple[Path, int, str]] = []
    for path in _walk_files(root):
        if path.is_symlink() or path.suffix.lower() not in WEB_SCAN_EXTS:
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        ext = path.suffix.lower()
        stripped = _strip_w3c_namespaces(raw)

        for lineno, line in enumerate(stripped.splitlines(), 1):
            hit = False
            if (
                _ATTR_EXTERNAL_RE.search(line)
                or _SRCSET_EXTERNAL_RE.search(line)
                or _META_REFRESH_RE.search(line)
                or _CSS_URL_RE.search(line)
                or _JS_NET_RE.search(line)
            ):
                hit = True
            elif ext in (".js", ".mjs", ".css"):
                if _URL_SCHEME_RE.search(line):
                    hit = True
            if hit:
                findings.append((path, lineno, line.strip()[:160]))

        if ext in (".html", ".htm", ".svg"):
            for m in _META_REFRESH_RE.finditer(stripped):
                lineno = stripped[: m.start()].count("\n") + 1
                findings.append((path, lineno, m.group(0).strip()[:160]))
            for m in _SCRIPT_BLOCK_RE.finditer(stripped):
                block = m.group(2)
                base_line = stripped[: m.start(2)].count("\n") + 1
                for offset, bline in enumerate(block.splitlines()):
                    if _URL_SCHEME_RE.search(bline):
                        findings.append((path, base_line + offset, bline.strip()[:160]))
            for m in _STYLE_BLOCK_RE.finditer(stripped):
                block = m.group(2)
                base_line = stripped[: m.start(2)].count("\n") + 1
                for offset, bline in enumerate(block.splitlines()):
                    if _URL_SCHEME_RE.search(bline):
                        findings.append((path, base_line + offset, bline.strip()[:160]))

    # Deduplicate preserving order
    seen: set[tuple[Path, int]] = set()
    unique: list[tuple[Path, int, str]] = []
    for item in findings:
        key = (item[0], item[1])
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


_JS_TOKEN_RE = re.compile(
    r"\{|\}|"
    r"\.autoplay\s*=\s*true\b|"
    r"\bnew\s+(?:window\s*\.\s*)?(?:AudioContext|webkitAudioContext)\b|"
    r"\.\s*play\s*\(",
    re.IGNORECASE,
)


_FN_OR_ARROW_RE = re.compile(r"(?:\bfunction\b|=>)")
_IIFE_CALL_TAIL_RE = re.compile(r"^(?:\s*\)\s*\(|\s*\()")


def _scan_js_for_pregesture_audio(
    path: Path, code: str, base_line: int
) -> list[tuple[Path, int, str]]:
    findings: list[tuple[Path, int, str]] = []
    sanitized = _strip_js_comments_preserving_lines(code, preserve_strings=False)
    header_source = _strip_js_comments_preserving_lines(code, preserve_strings=True)
    orig_lines = code.splitlines()
    san_lines = sanitized.splitlines(keepends=True)
    header_lines = header_source.splitlines(keepends=True)

    line_starts: list[int] = []
    pos = 0
    for sl in san_lines:
        line_starts.append(pos)
        pos += len(sl)

    scope_stack: list[dict[str, object]] = []
    recent_header = ""

    for idx, sline_full in enumerate(san_lines):
        sline = sline_full.rstrip("\r\n")
        lineno = base_line + idx
        raw_line = orig_lines[idx] if idx < len(orig_lines) else sline
        hline = header_lines[idx].rstrip("\r\n") if idx < len(header_lines) else sline
        cursor = 0
        line_offset = line_starts[idx]

        for m in _JS_TOKEN_RE.finditer(sline):
            seg = hline[cursor : m.start()] if cursor < len(hline) else ""
            recent_header = (recent_header + " " + seg)[-240:]
            cursor = m.end()
            tok = m.group(0)

            if tok == "{":
                if _LIFECYCLE_HEADER_RE.search(recent_header):
                    kind = "lifecycle"
                elif _GESTURE_HEADER_RE.search(recent_header):
                    kind = "gesture"
                else:
                    kind = "other"
                is_fn = bool(_FN_OR_ARROW_RE.search(recent_header))
                scope_stack.append({"kind": kind, "is_fn": is_fn, "pending": []})
                recent_header = ""
            elif tok == "}":
                if scope_stack:
                    frame = scope_stack.pop()
                    pending = frame["pending"]
                    assert isinstance(pending, list)
                    tail = sanitized[line_offset + m.end() :]
                    is_iife = bool(frame["is_fn"]) and bool(_IIFE_CALL_TAIL_RE.match(tail))
                    if is_iife:
                        findings.extend(pending)
                    elif not frame["is_fn"] and scope_stack:
                        parent_pending = scope_stack[-1]["pending"]
                        assert isinstance(parent_pending, list)
                        parent_pending.extend(pending)
                recent_header = ""
            elif _JS_AUTOPLAY_PROP_RE.search(tok):
                findings.append((path, lineno, raw_line.strip()[:160]))
            else:
                in_lifecycle = any(f["kind"] == "lifecycle" for f in scope_stack)
                in_gesture = any(f["kind"] == "gesture" for f in scope_stack)
                if (not scope_stack and not in_gesture) or (in_lifecycle and not in_gesture):
                    findings.append((path, lineno, raw_line.strip()[:160]))
                elif not in_gesture and scope_stack:
                    top_pending = scope_stack[-1]["pending"]
                    assert isinstance(top_pending, list)
                    top_pending.append((path, lineno, raw_line.strip()[:160]))

        if cursor < len(hline):
            recent_header = (recent_header + " " + hline[cursor:])[-240:]

    return findings


def find_autoplay_or_pregesture_audio(root: Path) -> list[tuple[Path, int, str]]:
    """Detect HTML autoplay attributes, .autoplay=true, and top-level/onload audio triggers."""
    findings: list[tuple[Path, int, str]] = []
    for path in _walk_files(root):
        if path.is_symlink() or path.suffix.lower() not in AUDIO_SCAN_EXTS:
            continue
        try:
            raw = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue

        ext = path.suffix.lower()
        if ext in (".html", ".htm"):
            for m in _MEDIA_TAG_RE.finditer(raw):
                if _AUTOPLAY_ATTR_RE.search(m.group(1)):
                    lineno = raw[: m.start()].count("\n") + 1
                    findings.append((path, lineno, m.group(0).strip()[:160]))
            for m in _SCRIPT_BLOCK_RE.finditer(raw):
                if re.search(r"\bsrc\s*=", m.group(1), re.IGNORECASE):
                    continue
                base_line = raw[: m.start(2)].count("\n") + 1
                findings.extend(_scan_js_for_pregesture_audio(path, m.group(2), base_line))
        else:
            findings.extend(_scan_js_for_pregesture_audio(path, raw, 1))

    return findings


def find_oversized_files(root: Path, max_bytes: int = 50_000_000) -> list[tuple[Path, int]]:
    """Return sorted list of (path, size) for any file >= max_bytes under root."""
    big: list[tuple[Path, int]] = []
    for path in _walk_files(root):
        try:
            st = path.lstat()
        except OSError:
            continue
        if st.st_size >= max_bytes:
            big.append((path, st.st_size))
    return big


def _find_protected_refs(root: Path) -> list[tuple[Path, int, str]]:
    hits: list[tuple[Path, int, str]] = []
    for path in _walk_files(root):
        if path.is_symlink() or path.suffix.lower() not in TEXT_SCAN_EXTS:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            if any(port in line for port in PROTECTED_PORTS) or PROTECTED_MEDIA_ROOT in line:
                hits.append((path, lineno, line.strip()[:160]))
    return hits


class _LinkCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, val in attrs:
            if key in ("href", "src") and val:
                self.links.append(val)


# ---------------------------------------------------------------------------
# Tier 1 Tests (6)
# ---------------------------------------------------------------------------


@register_test(1, "E16", "Zero .md files in target directory")
def test_t1_e16_zero_md_files_target(ctx: RunContext) -> None:
    md_files = find_md_files(ctx.target_dir)
    assert not md_files, f"Found forbidden .md files in target: {[str(p) for p in md_files]}"


@register_test(1, "E16", "Zero home-dir path leaks in target")
def test_t1_e16_zero_home_dir_leaks(ctx: RunContext) -> None:
    leaks = find_home_leaks(ctx.target_dir)
    assert not leaks, f"Found home-dir path leaks: {leaks[:5]}"


@register_test(1, "E16", "Zero external CDN references in web assets")
def test_t1_e16_zero_external_cdns(ctx: RunContext) -> None:
    cdns = find_external_cdns(ctx.target_dir)
    assert not cdns, f"Found external CDN URLs: {cdns[:5]}"


@register_test(1, "E16", "Zero autoplay or pre-gesture audio triggers")
def test_t1_e16_zero_autoplay_and_pregesture_audio(ctx: RunContext) -> None:
    hits = find_autoplay_or_pregesture_audio(ctx.target_dir)
    assert not hits, f"Found autoplay or pre-gesture audio triggers: {hits[:5]}"


@register_test(1, "E16", "All target files strictly under 50 MB")
def test_t1_e16_all_files_under_50mb(ctx: RunContext) -> None:
    big = find_oversized_files(ctx.target_dir, max_bytes=50_000_000)
    assert not big, f"Found files >= 50 MB: {big}"


@register_test(1, "E16", "No protected ports or research media mount paths")
def test_t1_e16_no_protected_ports_or_media_mounts(ctx: RunContext) -> None:
    hits = _find_protected_refs(ctx.target_dir)
    assert not hits, f"Found protected port or media mount references: {hits[:5]}"


# ---------------------------------------------------------------------------
# Tier 2 Boundary Tests (6)
# ---------------------------------------------------------------------------


@register_test(2, "E16", "Boundary: case-variant & nested .md scan + detector check")
def test_t2_e16_boundary_case_and_nested_md(ctx: RunContext) -> None:
    assert not find_md_files(ctx.target_dir), "Target contains .md/.MD files"

    probe = ctx.make_scratch_subdir("md_probe")
    nested = probe / ".hidden_sub" / "deep"
    nested.mkdir(parents=True, exist_ok=True)
    (nested / "NOTE.Md").write_text("probe", encoding="utf-8")
    (probe / "UPPER.MD").write_text("probe", encoding="utf-8")
    detected = find_md_files(probe)
    assert len(detected) == 2, f"Expected case-insensitive nested .md detection, got {detected}"


@register_test(2, "E16", "Boundary: sibling Frontier OS repos contain zero .md files")
def test_t2_e16_boundary_sibling_repos_zero_md(ctx: RunContext) -> None:
    home = Path.home()
    if ctx.target_dir.resolve().parent != home.resolve():
        return
    for name in ("zoe-frontier-os", "zoe_frontier_os"):
        sibling = home / name
        if sibling.is_dir() and os.access(sibling, os.R_OK):
            mds = find_md_files(sibling)
            assert not mds, f"Found forbidden .md files in sibling {sibling}: {mds[:5]}"


@register_test(2, "E16", "Boundary: protocol-relative & CSS URL leaks vs valid W3C SVG xmlns")
def test_t2_e16_boundary_protocol_relative_and_svg_xmlns(ctx: RunContext) -> None:
    assert not find_external_cdns(ctx.target_dir), "External CDN found in target"

    probe = ctx.make_scratch_subdir("cdn_probe")
    valid_svg = probe / "valid.svg"
    valid_svg.write_text(
        '<svg xmlns="' + "http" + '://www.w3.org/2000/svg" viewBox="0 0 10 10"></svg>',
        encoding="utf-8",
    )
    assert find_external_cdns(probe) == [], "W3C SVG xmlns triggered false positive"

    bad_css = probe / "bad.css"
    bad_css.write_text('@import url("//cdn.example.invalid/style.css");\n', encoding="utf-8")
    bad_html = probe / "bad.html"
    bad_html.write_text(
        '<script src="//cdn.example.invalid/app.js"></script>\n'
        '<img src=//cdn.example.invalid/img.png>\n'
        '<script src=' + 'https' + '://cdn.example.invalid/unquoted.js></script>\n'
        '<img srcset="local.png 1x, ' + 'https' + '://cdn.example.invalid/2x.png 2x">\n'
        '<meta http-equiv="refresh" content="0;url=' + 'https' + '://evil.example.invalid">\n',
        encoding="utf-8",
    )
    hits = find_external_cdns(probe)
    assert len(hits) == 6, f"Expected 6 CDN hits (quoted + unquoted + srcset + meta refresh), got {hits}"


@register_test(2, "E16", "Boundary: pre-gesture AudioContext & mixed-case AutoPlay variants")
def test_t2_e16_boundary_pregesture_webaudio_variants(ctx: RunContext) -> None:
    assert not find_autoplay_or_pregesture_audio(ctx.target_dir)

    probe = ctx.make_scratch_subdir("audio_probe")
    (probe / "safe.html").write_text(
        "<button id='go'>Play</button><script>"
        "// new AudioContext() inside comment is fine\n"
        "// DOMContentLoaded mention in comment must not taint click handler\n"
        "function startAudio() { const ac = new AudioContext(); return ac; }\n"
        "document.getElementById('go').addEventListener('click', () => { "
        "const re = /\\}/; if (x) /}/.test('}'); const z = (a + b) / c; startAudio(); new AudioContext(); });"
        "</script>",
        encoding="utf-8",
    )
    assert find_autoplay_or_pregesture_audio(probe) == [], "Safe click-gated AudioContext flagged"

    (probe / "bad.html").write_text(
        "<audio AutoPlay></audio>\n"
        "<script>document.addEventListener('DOMContentLoaded', () => { new webkitAudioContext(); });\n"
        "// click mention in comment must not hide IIFE\n"
        "(() => { new AudioContext(); })();\n"
        "(function(){\n  new AudioContext();\n}\n());</script>",
        encoding="utf-8",
    )
    hits = find_autoplay_or_pregesture_audio(probe)
    assert len(hits) >= 4, f"Expected >=4 autoplay/pre-gesture/IIFE detections, got {hits}"


@register_test(2, "E16", "Boundary: home-dir leak & file:// URI detection")
def test_t2_e16_boundary_home_leak_and_file_uri(ctx: RunContext) -> None:
    assert not find_home_leaks(ctx.target_dir)

    probe = ctx.make_scratch_subdir("leak_probe")
    synthetic = "file://" + "/" + "home/" + "sample_user/work.html"
    (probe / "leak.html").write_text(f'<a href="{synthetic}">x</a>\n', encoding="utf-8")
    hits = find_home_leaks(probe)
    assert len(hits) == 1, f"Expected 1 synthetic home leak hit, got {hits}"


@register_test(2, "E16", "Boundary: 50 MB size ceiling & no broken/escaping symlinks")
def test_t2_e16_boundary_size_ceiling_and_symlinks(ctx: RunContext) -> None:
    assert not find_oversized_files(ctx.target_dir, max_bytes=50_000_000)

    target_resolved = ctx.target_dir.resolve()
    bad_links: list[str] = []
    for path in _walk_files(ctx.target_dir):
        if path.is_symlink():
            try:
                resolved = path.resolve(strict=True)
            except OSError:
                bad_links.append(f"dangling:{path}")
                continue
            if not resolved.is_relative_to(target_resolved):
                bad_links.append(f"escaping:{path}->{resolved}")
    assert not bad_links, f"Invalid symlinks found in target: {bad_links}"


# ---------------------------------------------------------------------------
# Tier 3 Cross-Feature Tests (2)
# ---------------------------------------------------------------------------


@register_test(3, "E16", "Cross-feature E16 x E15: Hub relative links & linked pages clean")
def test_t3_e16_e15_hub_links_and_web_assets_clean(ctx: RunContext) -> None:
    hub = ctx.target_dir / "index.html"
    assert hub.is_file(), f"Missing unified hub deliverable: {hub}"

    expected_pages = (
        "music_box.html",
        "cad_viewer.html",
        "hypercard_adventure.html",
        "haeckel_studio.html",
        "time_machine.html",
        "pocket_zine.html",
        "biomimetics_sketchbook.html",
        "dreamwork.html",
    )
    parser = _LinkCollector()
    parser.feed(hub.read_text(encoding="utf-8"))

    for link in parser.links:
        if link.startswith("#") or link.startswith("data:"):
            continue
        assert not link.startswith(("http" + "://", "https" + "://", "//", "/")), (
            f"Hub link must be relative without leading slash or remote scheme: {link!r}"
        )
        assert not link.lower().endswith(".md"), f"Hub links to forbidden .md file: {link!r}"
        rel_path = (ctx.target_dir / link.split("#", 1)[0].split("?", 1)[0]).resolve()
        assert rel_path.is_relative_to(ctx.target_dir.resolve()), f"Escaping link: {link!r}"
        assert rel_path.exists(), f"Broken relative link in index.html: {link!r}"

    for page in expected_pages:
        assert page in parser.links, f"index.html missing relative link to {page}"
        assert (ctx.target_dir / page).is_file(), f"Linked page missing: {page}"

    assert not find_external_cdns(ctx.target_dir)
    assert not find_autoplay_or_pregesture_audio(ctx.target_dir)
    assert not find_home_leaks(ctx.target_dir)


@register_test(3, "E16", "Cross-feature E16 x E6/E7: CAD & Python asset hygiene")
def test_t3_e16_e6_e7_cad_and_python_hygiene(ctx: RunContext) -> None:
    cad_dir = ctx.target_dir / "hardware" / "cad"
    assert cad_dir.is_dir(), f"Missing CAD directory: {cad_dir}"
    assert (cad_dir / "ADDON_PRINT_GUIDE.txt").is_file(), "Missing ADDON_PRINT_GUIDE.txt"
    assert (cad_dir / "manifest.json").is_file(), "Missing hardware/cad/manifest.json"
    assert not find_md_files(cad_dir), "Found .md files in hardware/cad/"
    assert not find_home_leaks(cad_dir), "Found home leaks in hardware/cad/"
    assert not find_oversized_files(cad_dir, max_bytes=50_000_000)


# ---------------------------------------------------------------------------
# Tier 4 Full-Repo Audit (1)
# ---------------------------------------------------------------------------


@register_test(4, "E16", "Scenario 7: Air-gapped publication full repository audit")
def test_t4_e16_airgapped_publication_audit(ctx: RunContext) -> None:
    assert not find_md_files(ctx.target_dir), "Target contains .md files"
    assert not find_home_leaks(ctx.target_dir), "Target contains home-dir path leaks"
    assert not find_external_cdns(ctx.target_dir), "Target contains external CDN references"
    assert not find_autoplay_or_pregesture_audio(ctx.target_dir), "Target contains autoplay audio"
    assert not find_oversized_files(ctx.target_dir, max_bytes=50_000_000), "Target has >=50MB files"
    assert not _find_protected_refs(ctx.target_dir), "Target references protected ports or mounts"

    home = Path.home()
    if ctx.target_dir.resolve().parent == home.resolve():
        for name in ("zoe-frontier-os", "zoe_frontier_os"):
            sibling = home / name
            if sibling.is_dir() and os.access(sibling, os.R_OK):
                assert not find_md_files(sibling), f"Sibling repo {sibling} contains .md files"

    git_dir = ctx.target_dir / ".git"
    if git_dir.is_dir():
        proc = subprocess.run(
            ["git", "-C", str(ctx.target_dir), "log", "-n", "10", "--format=%B"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            assert "Co-Authored-By:" not in proc.stdout, "Found forbidden Co-Authored-By trailer"
