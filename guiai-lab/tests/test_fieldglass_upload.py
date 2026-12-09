"""Comprehensive unit & live HTTP tests for Fieldglass video upload, Range serving, memory recall, and web UI."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import http.client
import json
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[2]
for rel in ("guiai-lab", "components/Zoe-Autonomy/src", "desktop"):
    p = str(ROOT / rel)
    if p not in sys.path:
        sys.path.insert(0, p)

from guiai.gem import zoe_fieldglass as fg  # noqa: E402
from guiai.gem.eliza_view import create_server  # noqa: E402


def _make_sample_mp4(dst: Path, *, duration: float = 0.6) -> bytes:
    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        proc = subprocess.run(
            [
                ffmpeg_bin,
                "-v", "error",
                "-f", "lavfi",
                "-i", f"testsrc=duration={duration}:size=160x120:rate=8",
                "-pix_fmt", "yuv420p",
                "-y", str(dst),
            ],
            capture_output=True,
            check=False,
        )
        if proc.returncode == 0 and dst.is_file() and dst.stat().st_size > 128:
            return dst.read_bytes()
    # Synthetic valid ftyp MP4 header fallback if ffmpeg unavailable
    payload = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + (b"\x00" * 128)
    dst.write_bytes(payload)
    return payload


def _build_multipart(parts: list[tuple[str, str | None, str | None, bytes]], boundary: str) -> bytes:
    out = bytearray()
    b_bytes = boundary.encode("ascii")
    for name, filename, ctype, data in parts:
        out.extend(b"--" + b_bytes + b"\r\n")
        if filename is not None:
            out.extend(f'Content-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'.encode("utf-8"))
        else:
            out.extend(f'Content-Disposition: form-data; name="{name}"\r\n'.encode("utf-8"))
        if ctype is not None:
            out.extend(f"Content-Type: {ctype}\r\n".encode("utf-8"))
        out.extend(b"\r\n")
        out.extend(data)
        out.extend(b"\r\n")
    out.extend(b"--" + b_bytes + b"--\r\n")
    return bytes(out)


def _http_request(
    base: str,
    path: str,
    *,
    method: str = "GET",
    data: bytes | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(base + path, data=data, method=method, headers=dict(headers or {}))
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return int(resp.status), {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except urllib.error.HTTPError as err:
        with err:
            return int(err.code), {k.lower(): v for k, v in err.headers.items()}, err.read()


@pytest.fixture()
def fieldglass_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    state_dir = tmp_path / "eliza_state"
    monkeypatch.setenv("ZOE_STATE_DIR", str(state_dir))
    monkeypatch.delenv("ZOE_FIELDGLASS_DIR", raising=False)
    monkeypatch.delenv("ZOE_FIELDGLASS_MAX_UPLOAD_BYTES", raising=False)
    srv, engine, lock = create_server(ROOT, state_dir=state_dir, host="127.0.0.1", port=0)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        yield base, state_dir, engine, lock
    finally:
        srv.shutdown()
        srv.server_close()


def test_magic_bytes_and_filename_sanitization() -> None:
    assert fg.validate_video_magic(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00") == ".mp4"
    assert fg.validate_video_magic(b"\x00\x00\x00\x14ftypqt  \x00\x00\x00\x00", ext=".mov") == ".mov"
    assert fg.validate_video_magic(b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81\x01\x42\xf7\x81") == ".webm"
    assert fg.validate_video_magic(b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81", ext=".mkv") == ".mkv"
    assert fg.validate_video_magic(b"RIFF\x24\x00\x00\x00AVI LIST") == ".avi"
    assert fg.validate_video_magic(b"not a video header") is None

    clean, ext = fg.sanitize_video_filename("../../etc/PXL 2026.mp4")
    assert clean == "PXL_2026.mp4" and ext == ".mp4"
    clean_no_ext, ext2 = fg.sanitize_video_filename("camera_clip", fallback_ext=".mov")
    assert clean_no_ext == "camera_clip.mov" and ext2 == ".mov"
    with pytest.raises(ValueError):
        fg.sanitize_video_filename("payload.exe")


def test_thread_safe_concurrent_svg_rendering(tmp_path: Path) -> None:
    ink = np.zeros((120, 160), dtype=np.float32)
    ink[20:100, 40:120] = 0.75

    def _render(idx: int) -> Path:
        return fg.trace_ink_to_svg(ink, tmp_path / f"concurrent_{idx}.svg", title=f"Specimen {idx}", vec_width=160)

    with ThreadPoolExecutor(max_workers=8) as pool:
        paths = list(pool.map(_render, range(8)))
    for p in paths:
        assert p.is_file()
        txt = p.read_text(encoding="utf-8")
        assert "<svg" in txt and "\u2014" not in txt


def test_multipart_upload_chunk_split_boundary_and_memory_recall(
    fieldglass_server,
    tmp_path: Path,
) -> None:
    base, state_dir, _engine, _lock = fieldglass_server
    mp4_bytes = _make_sample_mp4(tmp_path / "specimen_clip.mp4")

    # Pad video field with benign MP4 tail or place >64 KiB field before boundary so boundary spans 64 KiB chunk edge
    boundary = "ZoeBoundaryChunkSplit12345"
    # Construct preamble/padding so the video part crosses the 65536-byte boundary cleanly
    pad_bytes = b"\x00" * (65500 - len(mp4_bytes) if len(mp4_bytes) < 65500 else 0)
    video_blob = mp4_bytes + pad_bytes

    # Order 1: video BEFORE prompt/sister
    body1 = _build_multipart(
        [
            ("video", "pixel_orchid_walk.mp4", "video/mp4", video_blob),
            ("prompt", None, None, b"Describe the specimen lighting and sharpness."),
            ("title", None, None, b"Orchid Field Walk"),
            ("sister", None, None, b"lumen"),
            ("analyze_vision", None, None, b"true"),
            ("allow_cloud", None, None, b"false"),
        ],
        boundary,
    )
    st, hdrs, raw = _http_request(
        base,
        "/api/fieldglass/upload",
        method="POST",
        data=body1,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    assert st == 200, raw.decode("utf-8", "replace")
    doc = json.loads(raw.decode("utf-8"))
    assert doc["ok"] is True
    assert doc["contract"] == "zoe-fieldglass-upload/v1"
    assert doc["filename"] == "pixel_orchid_walk.mp4"
    assert doc["size_bytes"] == len(video_blob)
    assert doc["sister"] == "lumen"
    assert doc["memory_recorded"] is True
    assert doc["tokens_used"] == 0
    assert doc["advisory_only"] is True
    assert doc["clinical_action_authorized"] is False
    assert doc["cure_claim"] is False
    assert doc["wet_lab_validation_required"] is True
    assert doc["sentience_claimed"] is False
    assert doc["zoe_clone_claimed"] is False
    assert doc["l5_agi_qualified"] is False
    assert "\u2014" not in json.dumps(doc)

    # Staging dir lives under state_dir/fieldglass_jobs/<job_id> (0700), never <zoe_root>/state
    job_dir = state_dir / "fieldglass_jobs" / doc["job_id"]
    assert job_dir.is_dir()
    assert (job_dir.stat().st_mode & 0o777) == 0o700
    assert not (ROOT / "state" / "fieldglass_jobs" / doc["job_id"]).exists()
    for fname in (
        "source.mp4",
        "sharpest_frame.png",
        "sharpest_preview.jpg",
        "plate_archival.png",
        "specimen.svg",
        "chiasm.svg",
        "braille.txt",
        "chiasm_report.json",
        "job_manifest.json",
    ):
        assert (job_dir / fname).is_file(), f"missing artifact {fname}"

    # Order 2: text fields BEFORE file field
    body2 = _build_multipart(
        [
            ("prompt", None, None, b"Check botanical symmetry."),
            ("sister", None, None, b"flora"),
            ("allow_cloud", None, None, b"false"),
            ("file", "second_clip.mp4", "video/mp4", mp4_bytes),
        ],
        boundary,
    )
    st2, _h2, raw2 = _http_request(
        base,
        "/api/fieldglass/upload",
        method="POST",
        data=body2,
        headers={"Content-Type": f'multipart/form-data; boundary="{boundary}"'},
    )
    assert st2 == 200, raw2.decode("utf-8", "replace")
    doc2 = json.loads(raw2.decode("utf-8"))
    assert doc2["sister"] == "flora"

    # Listing returns newest first
    st_list, _hl, raw_list = _http_request(base, "/api/fieldglass/videos")
    assert st_list == 200
    list_doc = json.loads(raw_list.decode("utf-8"))
    assert list_doc["ok"] is True
    assert len(list_doc["jobs"]) >= 2
    assert list_doc["jobs"][0]["job_id"] == doc2["job_id"]

    # Zoe memory recall via /api/chat
    st_rec, _hr, raw_rec = _http_request(
        base,
        "/api/chat",
        method="POST",
        data=json.dumps({"message": "recall pixel_orchid_walk"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    assert st_rec == 200
    rec_doc = json.loads(raw_rec.decode("utf-8"))
    assert rec_doc["mode"] == "memory_recall"
    assert "pixel_orchid_walk.mp4" in rec_doc["reply"]

    st_q, _hq, raw_q = _http_request(
        base,
        "/api/chat",
        method="POST",
        data=json.dumps({"message": "What Fieldglass video pixel_orchid_walk did I upload?"}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    assert st_q == 200
    q_doc = json.loads(raw_q.decode("utf-8"))
    assert q_doc["mode"] == "memory_recall"
    assert "pixel_orchid_walk.mp4" in q_doc["reply"]


def test_raw_binary_upload_head_and_range_serving_and_guards(
    fieldglass_server,
    tmp_path: Path,
) -> None:
    base, state_dir, _eng, _lk = fieldglass_server
    mp4_bytes = _make_sample_mp4(tmp_path / "raw.mp4")

    st, _hdrs, raw = _http_request(
        base,
        "/api/fieldglass/upload",
        method="POST",
        data=mp4_bytes,
        headers={
            "Content-Type": "video/mp4",
            "X-Filename": "pixel_raw_stream.mp4",
            "X-Prompt": "Summarize raw binary clip.",
            "X-Title": "Raw Stream Clip",
            "X-Sister": "zoe",
            "X-Analyze-Vision": "true",
            "X-Allow-Cloud": "false",
        },
    )
    assert st == 200, raw.decode("utf-8", "replace")
    doc = json.loads(raw.decode("utf-8"))
    job_id = doc["job_id"]
    vid_url = doc["artifacts"]["video_url"]
    assert vid_url == f"/api/fieldglass/artifact/{job_id}/source.mp4"

    # HEAD metadata
    st_head, h_head, b_head = _http_request(base, vid_url, method="HEAD")
    assert st_head == 200
    assert h_head.get("accept-ranges") == "bytes"
    assert int(h_head.get("content-length", "0")) == len(mp4_bytes)
    assert h_head.get("content-type") == "video/mp4"
    assert b_head == b""

    # HTTP 206 Partial Content byte range
    st_rng, h_rng, b_rng = _http_request(base, vid_url, headers={"Range": "bytes=0-31"})
    assert st_rng == 206
    assert h_rng.get("content-range") == f"bytes 0-31/{len(mp4_bytes)}"
    assert len(b_rng) == 32
    assert b_rng == mp4_bytes[:32]

    # Invalid / out-of-range returns 416
    st_416, _h416, _b416 = _http_request(base, vid_url, headers={"Range": f"bytes={len(mp4_bytes) + 10}-{len(mp4_bytes) + 20}"})
    assert st_416 == 416

    # Path traversal & disallowed artifact rejection
    for bad_path in (
        f"/api/fieldglass/artifact/{job_id}/../job_manifest.json",
        f"/api/fieldglass/artifact/{job_id}/etc_passwd",
        "/api/fieldglass/artifact/bad_id/source.mp4",
    ):
        st_bad, _hb, _bb = _http_request(base, bad_path)
        assert st_bad in (400, 403, 404)

    # Symlink rejection inside artifact directory
    job_dir = state_dir / "fieldglass_jobs" / job_id
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("secret", encoding="utf-8")
    (job_dir / "braille.txt").unlink()
    (job_dir / "braille.txt").symlink_to(secret_file)
    st_sym, _hs, _bs = _http_request(base, f"/api/fieldglass/artifact/{job_id}/braille.txt")
    assert st_sym == 403

    # Non-loopback Host/Origin rejection
    st_host, _hh, _bh = _http_request(base, "/api/fieldglass/videos", headers={"Host": "evil.example:8765"})
    assert st_host == 403
    st_orig, _ho, _bo = _http_request(
        base,
        "/api/fieldglass/upload",
        method="POST",
        data=mp4_bytes,
        headers={"Content-Type": "video/mp4", "Origin": "https://evil.example"},
    )
    assert st_orig == 403


def test_upload_error_cleanup_413_507_and_premature_eof(
    fieldglass_server,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    base, state_dir, _eng, _lk = fieldglass_server
    jobs_root = state_dir / "fieldglass_jobs"

    # 1. Magic-byte rejection cleans up partial staging dir
    st_bad, _hb, raw_bad = _http_request(
        base,
        "/api/fieldglass/upload",
        method="POST",
        data=b"NOT_A_REAL_VIDEO_STREAM_AT_ALL",
        headers={"Content-Type": "video/mp4", "X-Filename": "fake.mp4"},
    )
    assert st_bad == 400
    assert "magic" in json.loads(raw_bad.decode("utf-8"))["error"].lower()
    assert not jobs_root.exists() or list(jobs_root.iterdir()) == []

    # 2. Oversize Content-Length returns 413 with Connection: close BEFORE reading body
    monkeypatch.setenv("ZOE_FIELDGLASS_MAX_UPLOAD_BYTES", "1024")
    host_port = base.split("://", 1)[1]
    host, port_s = host_port.split(":")
    with socket.create_connection((host, int(port_s)), timeout=5) as sock:
        req_hdr = (
            f"POST /api/fieldglass/upload HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            f"Content-Type: video/mp4\r\n"
            f"Content-Length: 4096\r\n\r\n"
        ).encode("ascii")
        sock.sendall(req_hdr)
        resp = sock.recv(4096).decode("utf-8", "replace")
    assert "413" in resp.splitlines()[0]
    assert "connection: close" in resp.lower()
    monkeypatch.delenv("ZOE_FIELDGLASS_MAX_UPLOAD_BYTES", raising=False)

    # 3. Premature EOF cleans up partial staging dir and returns 400
    with socket.create_connection((host, int(port_s)), timeout=5) as sock:
        boundary = "PrematureEofBoundary"
        partial = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="video"; filename="cut.mp4"\r\n'
            f"Content-Type: video/mp4\r\n\r\n"
        ).encode("utf-8") + b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00"
        req_hdr = (
            f"POST /api/fieldglass/upload HTTP/1.1\r\n"
            f"Host: {host_port}\r\n"
            f"Content-Type: multipart/form-data; boundary={boundary}\r\n"
            f"Content-Length: {len(partial) + 5000}\r\n\r\n"
        ).encode("ascii")
        sock.sendall(req_hdr + partial)
        sock.shutdown(socket.SHUT_WR)
        resp_eof = sock.recv(4096).decode("utf-8", "replace")
    assert "400" in resp_eof.splitlines()[0]
    assert not jobs_root.exists() or list(jobs_root.iterdir()) == []

    # 4. Low disk space returns 507 Insufficient Storage
    fake_usage = shutil._ntuple_diskusage(total=100_000_000, used=99_900_000, free=100_000)
    monkeypatch.setattr(shutil, "disk_usage", lambda _p: fake_usage)
    mp4_bytes = _make_sample_mp4(tmp_path / "lowdisk.mp4")
    st_507, _h507, _b507 = _http_request(
        base,
        "/api/fieldglass/upload",
        method="POST",
        data=mp4_bytes,
        headers={"Content-Type": "video/mp4", "X-Filename": "lowdisk.mp4"},
    )
    assert st_507 == 507


def test_fieldglass_web_html_zero_cdn_embeddable_and_desktop_wiring(fieldglass_server) -> None:
    base, _sd, _eng, _lk = fieldglass_server
    st, hdrs, raw = _http_request(base, "/fieldglass")
    assert st == 200
    assert "text/html" in hdrs.get("content-type", "")
    assert "x-frame-options" not in hdrs or hdrs["x-frame-options"].upper() != "DENY"
    assert "frame-ancestors 'none'" not in hdrs.get("content-security-policy", "").lower()

    html = raw.decode("utf-8")
    assert "\u2014" not in html
    for bad in ("&" + "mdash;", "&#" + "8212;", "&#x" + "2014;", "https://cdn", "http://cdn", "unpkg.com", "jsdelivr.net", "cdnjs."):
        assert bad not in html.lower()
    for inv in (
        "advisory_only=True",
        "clinical_action_authorized=False",
        "cure_claim=False",
        "wet_lab_validation_required=True",
        "sentience_claimed=False",
        "zoe_clone_claimed=False",
        "l5_agi_qualified=False",
        "tokens_used=0",
    ):
        assert inv in html

    node_bin = shutil.which("node")
    if node_bin:
        scripts = re.findall(r"<script[^>]*>(.*?)</script>", html, flags=re.DOTALL | re.IGNORECASE)
        assert len(scripts) == 1
        proc = subprocess.run([node_bin, "--check", "-"], input=scripts[0], text=True, capture_output=True, check=False)
        assert proc.returncode == 0, proc.stderr

    # Verify desktop_home.html and zoe_desktop.py wiring
    desk_html = (ROOT / "desktop" / "desktop_home.html").read_text(encoding="utf-8")
    assert "\u2014" not in desk_html
    assert 'id="navBtnFieldglass"' in desk_html
    assert 'id="paneFieldglass" data-pane="fieldglass"' in desk_html
    assert "if (paneKey === 'fieldglass')" in desk_html
    assert "getServiceBaseUrl('eliza', 'http://127.0.0.1:8765') + '/fieldglass'" in desk_html

    desk_py = (ROOT / "desktop" / "zoe_desktop.py").read_text(encoding="utf-8")
    assert "\u2014" not in desk_py
    assert '"fieldglass"' in desk_py


def test_chunked_transfer_encoding_upload_and_head_loopback_guards(
    fieldglass_server,
    tmp_path: Path,
) -> None:
    """Regression: FieldglassClient falls back to Transfer-Encoding: chunked when URI size is -1,
    and all Fieldglass HEAD routes must enforce loopback Host/Origin checks (403)."""
    base, state_dir, _eng, _lk = fieldglass_server
    host_port = base.split("://", 1)[1]
    host, port_s = host_port.split(":")
    port = int(port_s)

    # 1. HEAD on /api/fieldglass/videos and /fieldglass must reject untrusted Host/Origin with 403
    for head_path in ("/api/fieldglass/videos", "/fieldglass"):
        conn_h = http.client.HTTPConnection(host, port, timeout=10)
        try:
            conn_h.request("HEAD", head_path, headers={"Host": "evil.example:8765"})
            resp_h = conn_h.getresponse()
            resp_h.read()
            assert resp_h.status == 403, f"HEAD {head_path} with untrusted Host returned {resp_h.status}"
        finally:
            conn_h.close()

    # 2. Transfer-Encoding: chunked multipart upload (used by FieldglassClient when ContentResolver size == -1)
    mp4_bytes = _make_sample_mp4(tmp_path / "chunked_unknown_size.mp4")
    boundary = "ZoeFieldglassChunkedTest"
    body = _build_multipart(
        [
            ("prompt", None, None, b"Analyze chunked stream."),
            ("sister", None, None, b"zoe"),
            ("video", "chunked_unknown_size.mp4", "video/mp4", mp4_bytes),
        ],
        boundary,
    )
    chunk_size = 1024
    chunked_wire = bytearray()
    for off in range(0, len(body), chunk_size):
        piece = body[off : off + chunk_size]
        chunked_wire.extend(f"{len(piece):x}\r\n".encode("ascii") + piece + b"\r\n")
    chunked_wire.extend(b"0\r\n\r\n")

    conn = http.client.HTTPConnection(host, port, timeout=30)
    try:
        conn.putrequest("POST", "/api/fieldglass/upload")
        conn.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
        conn.putheader("Transfer-Encoding", "chunked")
        conn.putheader("Accept", "application/json")
        conn.endheaders()
        conn.send(bytes(chunked_wire))
        resp = conn.getresponse()
        raw_resp = resp.read()
        assert resp.status == 200, f"Chunked upload returned {resp.status}: {raw_resp.decode('utf-8', 'replace')}"
        doc = json.loads(raw_resp.decode("utf-8"))
        assert doc["ok"] is True
        assert doc["size_bytes"] == len(mp4_bytes)
        disk_sha = (state_dir / "fieldglass_jobs" / doc["job_id"] / "source.mp4").read_bytes()
        assert len(disk_sha) == len(mp4_bytes)
    finally:
        conn.close()

