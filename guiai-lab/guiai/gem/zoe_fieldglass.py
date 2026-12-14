#!/usr/bin/env python3
"""Zoe Fieldglass - Phone-to-Telemetry & Botanical Specimen Field Instrument (0 Cloud Tokens).

Bridges real-world 4K phone captures into Zoe's native GEM stack:
  1. Laplacian focus-scored 4K frame extraction
  2. 4-corner perspective homography + Gaussian illumination division (shadow eraser)
  3. Two-tone contour-traced scalable vector SVG + 2x4 Unicode Braille via `zoe_braille_studio`
  4. Real-time Kloster A_tau(p_t) = sum_x 1[p_t(x) > tau] telemetry overlay video
  5. Direct `guiai.gem.chiasm` Causal Chiasm & Persistent Filtration Tomography GEM Scene SVG
  6. Range-capable loopback showcase server (127.0.0.1) & USB ADB Pixel pusher

Commercial companion documentation & showcase:
  https://www.nuclide-research.com/ablation

Constitutional invariants:
  auto_flash_allowed=False · clinical_action_authorized=False
  flight_control_authorized=False · sentience_claimed=False · tokens_used=0
"""

from __future__ import annotations

import argparse
import base64
from datetime import datetime, timezone
import hashlib
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any, Callable, Mapping, Sequence
import uuid

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from .chiasm import (
    CONTRACT as CHIASM_CONTRACT,
    _line,
    _polyline,
    _rectangle,
    _text,
    causal_chiasm,
    hud_stamp_objects,
    persistent_filtration_tomography,
)
from .model import Scene
from .qualia import BACKGROUND, CYAN, GOLD, MUTED, PANEL, RED, TEXT
from .render import write_svg
from .visual_language import woven_diamond
from .zoe_braille_studio import BrailleCanvas

FIELDGLASS_CONTRACT = "zoe-fieldglass/v1"
FIELDGLASS_UPLOAD_CONTRACT = "zoe-fieldglass-upload/v1"
FIELDGLASS_SHOWCASE_URL = "https://www.nuclide-research.com/ablation"
FIELDGLASS_REPO_URL = "https://www.nuclide-research.com/ablation"

MAX_FIELDGLASS_UPLOAD_BYTES = 536_870_912  # 512 MiB default
MAX_FIELDGLASS_UPLOAD_HARD_CAP_BYTES = 2_684_354_560  # 2.5 GiB ceiling
FIELDGLASS_DISK_HEADROOM_BYTES = 67_108_864  # 64 MiB free-space headroom

ALLOWED_VIDEO_EXTENSIONS: tuple[str, ...] = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")

RAW_VIDEO_CONTENT_TYPES: dict[str, str] = {
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
    "video/x-m4v": ".m4v",
    "video/webm": ".webm",
    "video/x-matroska": ".mkv",
    "video/x-msvideo": ".avi",
    "video/avi": ".avi",
    "application/octet-stream": "",
}

JOB_ID_RE = re.compile(r"^fg_[A-Za-z0-9_-]+$")
_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")

ARTIFACT_ALLOWLIST: frozenset[str] = frozenset({
    "source.mp4",
    "source.mov",
    "source.webm",
    "source.mkv",
    "source.avi",
    "source.m4v",
    "sharpest_frame.png",
    "sharpest_preview.jpg",
    "plate_archival.png",
    "specimen.svg",
    "chiasm.svg",
    "braille.txt",
    "chiasm_report.json",
    "job_manifest.json",
})

ARTIFACT_MIME_TYPES: dict[str, str] = {
    ".mp4": "video/mp4",
    ".m4v": "video/mp4",
    ".mov": "video/quicktime",
    ".webm": "video/webm",
    ".mkv": "video/x-matroska",
    ".avi": "video/x-msvideo",
    ".svg": "image/svg+xml; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".json": "application/json; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
}

FIELDGLASS_CONSTITUTIONAL_FLAGS: dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "auto_flash_allowed": False,
    "flight_control_authorized": False,
    "external_actions": 0,
}

TONAL_STATES: tuple[str, ...] = (
    "deep_shadow",
    "ink_linework",
    "dark_midtone",
    "botanical_mid",
    "warm_sepia",
    "aged_paper",
    "bright_cream",
    "paper_highlight",
)

_DOT_BITS: tuple[tuple[int, int], ...] = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)

_BAYER_4X4 = np.array(
    [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]],
    dtype=np.float32,
) / 16.0

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")


def a_tau(p: np.ndarray | Sequence[float], tau: float) -> int:
    """Strict superlevel-set volume: A_tau(p) = |{x in X : p(x) > tau}|."""
    return int(np.sum(np.asarray(p, dtype=np.float64) > float(tau)))


def shannon_h1(p: np.ndarray | Sequence[float]) -> float:
    arr = np.asarray(p, dtype=np.float64)
    nz = arr[arr > 0]
    return float(-np.sum(nz * np.log2(nz))) if len(nz) else 0.0


def renyi_h2(p: np.ndarray | Sequence[float]) -> float:
    arr = np.asarray(p, dtype=np.float64)
    return float(-math.log2(max(float(np.sum(arr * arr)), 1e-12)))


def quartic_purity_m4(p: np.ndarray | Sequence[float]) -> float:
    arr = np.asarray(p, dtype=np.float64)
    return float(np.sum(arr ** 4) ** 0.25)


def normalize_dist(d: dict[str, float]) -> dict[str, float]:
    clean = {k: max(float(v), 1e-9) for k, v in d.items()}
    total = sum(clean.values())
    norm = {k: v / total for k, v in clean.items()}
    max_k = max(norm, key=lambda k: norm[k])
    norm[max_k] = 1.0 - sum(v for k, v in norm.items() if k != max_k)
    return norm


def luminance_to_8state(p256: np.ndarray) -> dict[str, float]:
    arr = np.asarray(p256, dtype=np.float64)
    if arr.shape[0] != 256:
        raise ValueError(f"expected 256-bin luminance histogram, got {arr.shape}")
    return normalize_dist({
        name: float(arr[idx * 32 : (idx + 1) * 32].sum())
        for idx, name in enumerate(TONAL_STATES)
    })


def laplacian_sharpness(image: Image.Image) -> float:
    gray = image.convert("L")
    w, h = gray.size
    crop = gray.crop((int(w * 0.10), int(h * 0.12), int(w * 0.92), int(h * 0.88)))
    crop.thumbnail((720, 1280))
    return float(ndimage.laplace(np.asarray(crop, dtype=np.float32)).var())


def extract_sharpest_frame(
    video_path: str | Path,
    out_png: str | Path,
    *,
    start_sec: float = 0.0,
    duration_sec: float = 2.0,
    sample_fps: int = 8,
) -> dict[str, Any]:
    src = Path(video_path).expanduser().resolve()
    dst = Path(out_png).expanduser().resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        cdir = Path(tmp)
        subprocess.run(
            [
                "ffmpeg", "-v", "error", "-ss", f"{start_sec:.3f}", "-t", f"{duration_sec:.3f}",
                "-i", str(src), "-vf", f"fps={sample_fps}", "-q:v", "2",
                str(cdir / "cand_%04d.jpg"),
            ],
            check=True,
        )
        cands = sorted(cdir.glob("cand_*.jpg"))
        if not cands:
            raise RuntimeError(f"No frames extracted from {src}")
        scored = []
        for idx, p in enumerate(cands):
            with Image.open(p) as im:
                scored.append((laplacian_sharpness(im), start_sec + idx / float(sample_fps)))
        best_sc, best_ts = max(scored, key=lambda x: x[0])
    subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{best_ts:.3f}", "-i", str(src), "-frames:v", "1", "-y", str(dst)],
        check=True,
    )
    with Image.open(dst) as out_im:
        size = list(out_im.size)
    return {"out_png": str(dst), "timestamp_sec": round(best_ts, 3), "sharpness": round(best_sc, 2), "size": size}


def perspective_deskew(
    image: Image.Image,
    corners_norm: Sequence[tuple[float, float]],
    *,
    out_size: tuple[int, int] = (1500, 2250),
) -> Image.Image:
    if len(corners_norm) != 4:
        raise ValueError("corners_norm must be 4 normalized (x, y) points: TL, TR, BR, BL")
    w, h = image.size
    src_pts = [(x * w, y * h) for x, y in corners_norm]
    ow, oh = out_size
    dst_pts = [(0.0, 0.0), (float(ow), 0.0), (float(ow), float(oh)), (0.0, float(oh))]
    matrix = []
    for (x, y), (u, v) in zip(dst_pts, src_pts):
        matrix.append([x, y, 1.0, 0.0, 0.0, 0.0, -u * x, -u * y])
        matrix.append([0.0, 0.0, 0.0, x, y, 1.0, -v * x, -v * y])
    coeffs = [float(c) for c in np.linalg.solve(np.asarray(matrix, dtype=np.float64), np.asarray([c for pt in src_pts for c in pt], dtype=np.float64))]
    return image.transform((ow, oh), Image.Transform.PERSPECTIVE, coeffs, resample=Image.Resampling.BICUBIC)


def clean_illumination(
    image: Image.Image,
    *,
    sigma: float = 45.0,
    paper_cutoff: float = 0.925,
    ink_floor: float = 0.36,
    gamma: float = 1.18,
) -> tuple[np.ndarray, Image.Image, Image.Image]:
    """Erase uneven lamp shadows via Gaussian background division."""
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    bg = ndimage.gaussian_filter(gray, sigma=sigma)
    norm = np.clip(gray / np.maximum(bg, 15.0), 0.0, 1.15)
    ink = np.power(np.clip((paper_cutoff - norm) / max(1e-3, paper_cutoff - ink_floor), 0.0, 1.0), gamma)
    paper_rgb = np.array([246.0, 241.0, 228.0], dtype=np.float32)
    ink_rgb = np.array([26.0, 24.0, 21.0], dtype=np.float32)
    archival = (paper_rgb * (1.0 - ink[..., None]) + ink_rgb * ink[..., None]).clip(0, 255).astype(np.uint8)
    bw = ((1.0 - ink) * 255.0).clip(0, 255).astype(np.uint8)
    return ink, Image.fromarray(archival), Image.fromarray(bw)


def ink_to_braille_canvas(ink_map: np.ndarray, *, cols: int = 72) -> list[str]:
    """Render a [0..1] ink field onto Zoe's native 2x4 `BrailleCanvas` with Bayer 4x4 dithering."""
    cols = max(16, min(120, int(cols)))
    ah, aw = ink_map.shape
    w_px = cols * 2
    h_px = max(8, (int(round(w_px * (ah / max(1, aw)))) // 4) * 4)
    boosted = ndimage.grey_dilation(ink_map, size=(3, 3))
    small = np.asarray(
        Image.fromarray((boosted * 255.0).clip(0, 255).astype(np.uint8)).resize((w_px, h_px), Image.Resampling.BOX),
        dtype=np.float32,
    ) / 255.0
    canvas = BrailleCanvas(w_px, h_px)
    for y in range(h_px):
        for x in range(w_px):
            v = float(small[y, x])
            on = (v > 0.24) or (v > 0.09 and v > 0.09 + 0.18 * _BAYER_4X4[y & 3, x & 3])
            canvas.set_px(x, y, on)
    return canvas.render()


def trace_ink_to_svg(
    ink_map: np.ndarray,
    svg_path: str | Path,
    *,
    title: str = "ZOE FIELDGLASS SPECIMEN",
    subtitle: str = "Contour-traced archival botanical vector",
    vec_width: int = 680,
) -> Path:
    from matplotlib.backends.backend_svg import FigureCanvasSVG
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle

    dst = Path(svg_path).expanduser().resolve()
    dst.parent.mkdir(parents=True, exist_ok=True)
    mask = ink_map > 0.16
    labeled, n_comp = ndimage.label(mask)
    if n_comp > 0:
        sizes = ndimage.sum(mask, labeled, range(1, n_comp + 1))
        cleaned = np.where((sizes >= 4)[labeled - 1] & mask, ink_map, 0.0)
    else:
        cleaned = ink_map
    ah, aw = cleaned.shape
    vec_h = max(16, int(round(ah * (vec_width / max(1, aw)))))
    small = np.asarray(
        Image.fromarray((cleaned * 255.0).clip(0, 255).astype(np.uint8)).resize((vec_width, vec_h), Image.Resampling.BOX),
        dtype=np.float32,
    ) / 255.0
    smooth = ndimage.gaussian_filter(small, sigma=0.55)
    fig = Figure(figsize=(8.0, 11.2), dpi=100, facecolor="#f6f1e4")
    FigureCanvasSVG(fig)
    ax = fig.add_axes([0.05, 0.10, 0.90, 0.85], facecolor="#f6f1e4")
    ax.contourf(smooth, levels=[0.075, 0.21, 1.2], colors=["#786f5f", "#1b1916"])
    ax.set_xlim(0, vec_width - 1)
    ax.set_ylim(vec_h - 1, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.patches.append(Rectangle((0.028, 0.022), 0.944, 0.956, fill=False, edgecolor="#8c7f68", linewidth=1.2, transform=fig.transFigure))
    fig.text(0.5, 0.064, title, ha="center", va="center", fontsize=11.5, fontweight="bold", family="serif", color="#1b1916")
    fig.text(0.5, 0.042, subtitle, ha="center", va="center", fontsize=8.2, style="italic", family="serif", color="#524a3d")
    fig.savefig(dst, format="svg", facecolor=fig.get_facecolor())
    return dst


def build_fieldglass_chiasm_scene(
    episodes_8: Sequence[dict[str, float]],
    per_sec_a004: Sequence[int],
    per_sec_a010: Sequence[int],
    *,
    title: str = "ZOE FIELDGLASS · CAUSAL CHIASM & A_tau(p_t) TOMOGRAPHY",
    subtitle: str = "Kloster Operational Metacognition on Real Field Capture",
    nexus_sec: int | None = None,
    tau: float = 0.10,
    invariant_tau: float = 0.14,
) -> tuple[Scene, dict[str, Any]]:
    """Plug Fieldglass episode distributions directly into `guiai.gem.chiasm` & build a GEM `Scene`."""
    episodes_norm = [normalize_dist(ep) for ep in episodes_8]
    mid = nexus_sec if nexus_sec is not None else max(1, len(episodes_norm) // 2)
    mid = max(1, min(len(episodes_norm) - 1, mid)) if len(episodes_norm) > 1 else 0

    past_avg = normalize_dist({s: float(np.mean([ep[s] for ep in episodes_norm[: max(1, mid)]])) for s in TONAL_STATES})
    fut_avg = normalize_dist({s: float(np.mean([ep[s] for ep in episodes_norm[mid:]])) for s in TONAL_STATES})
    chiasm = causal_chiasm(past_avg, fut_avg, tau=tau, horizon=max(1, len(episodes_norm) - mid))
    tomography = persistent_filtration_tomography(
        episodes_norm,
        thresholds=(0.04, 0.08, 0.12, 0.18, 0.25, 0.35, 0.50),
        invariant_tau=invariant_tau,
    )

    width, height = 1400, 1000
    objects: list[dict[str, Any]] = [
        _rectangle("background", [0, 0, width, height], BACKGROUND, BACKGROUND, 0),
        _rectangle("panel-chiasm", [28, 96, 686, 520], RED, PANEL, 2),
        _rectangle("panel-filtration", [714, 96, 1372, 520], "#294058", PANEL, 1),
        _rectangle("panel-trajectory", [28, 544, 1372, 926], "#294058", PANEL, 1),
        _text("title", [28, 44], title, 24, RED),
        _text("subtitle", [28, 74], subtitle, 14, GOLD),
    ]
    cx, cy = 357, 308
    objects.extend([
        _text("p1-title", [48, 128], f"01 / CAUSAL CHIASM NEXUS (t = {mid}s)", 16, CYAN),
        _text("p1-past", [52, 164], f"PAST A_{tau:.2f} = {chiasm['past_accessible_volume']}", 13, CYAN),
        _text("p1-fut", [450, 164], f"FUTURE A_{tau:.2f} = {chiasm['future_accessible_volume']}", 13, GOLD),
    ])
    for idx, (dy, col_l, col_r) in enumerate([(-92, CYAN, GOLD), (-44, CYAN, RED), (44, GOLD, CYAN), (92, RED, GOLD)]):
        objects.append(_polyline(f"fg-l-{idx}", [[88, cy + dy], [cx - 48, cy + dy * 0.35], [cx, cy]], col_l, 2))
        objects.append(_polyline(f"fg-r-{idx}", [[cx, cy], [cx + 48, cy - dy * 0.35], [626, cy - dy]], col_r, 2))
    objects.extend(woven_diamond("fg-nexus-gem", [cx, cy], 32, RED))
    ei = chiasm["effective_information_bits"]
    ei_str = f"{ei:.4f}" if isinstance(ei, (int, float)) else "n/a"
    objects.append(_text("p1-cap", [48, 488], f"EI = {ei_str} bits · shift = {chiasm['chiasm_shift']:+d} · glyph = {chiasm['presence_glyph']}", 13, TEXT))

    objects.append(_text("p2-title", [734, 128], f"02 / PERSISTENT FILTRATION TOMOGRAPHY ({len(episodes_norm)} EPISODES)", 16, CYAN))
    scores = tomography["persistence_scores"]
    for idx, (state, score) in enumerate(sorted(scores.items(), key=lambda kv: -kv[1])):
        by = 188 + idx * 36
        bw = max(8, int(min(1.0, score / 0.55) * 340))
        is_inv = state in tomography["structural_invariants"]
        col = RED if is_inv else CYAN
        objects.extend([
            _text(f"p2-st-{idx}", [738, by + 16], state, 12, TEXT),
            _rectangle(f"p2-bar-{idx}", [885, by + 2, 885 + bw, by + 22], col, col, 1),
            _text(f"p2-val-{idx}", [895 + bw, by + 17], f"P={score:.3f}", 12, GOLD if is_inv else MUTED),
        ])

    gx0, gy0, gx1, gy1 = 92, 628, 1330, 868
    objects.append(_text("p3-title", [48, 578], "03 / KLOSTER ACCESSIBLE VOLUME TRAJECTORY A_tau(p_t)", 16, CYAN))
    objects.append(_rectangle("p3-grid", [gx0, gy0, gx1, gy1], "#294058", "#0c1420", 1))
    n_eps = max(1, len(per_sec_a010) - 1)
    fx = gx0 + (min(mid, n_eps) / n_eps) * (gx1 - gx0)
    objects.append(_line("p3-nexus", [fx, gy0], [fx, gy1], RED, 2))
    objects.append(_polyline("p3-c004", [[gx0 + (t / n_eps) * (gx1 - gx0), gy1 - min(1.0, v / 160.0) * (gy1 - gy0 - 14) - 6] for t, v in enumerate(per_sec_a004)], CYAN, 2))
    objects.append(_polyline("p3-c010", [[gx0 + (t / n_eps) * (gx1 - gx0), gy1 - min(1.0, v / 50.0) * (gy1 - gy0 - 14) - 6] for t, v in enumerate(per_sec_a010)], GOLD, 3))
    objects.extend(hud_stamp_objects("fieldglass", 1062, 18, chiasm["future_accessible_volume"], tau, chiasm["presence_glyph"]))
    objects.append(_text("footer", [28, 968], "Zoe Fieldglass · 0 cloud tokens · executed=False · sentience_claimed=False", 13, MUTED))

    scene = Scene.from_dict({
        "schema_version": 1,
        "id": "zoe-fieldglass-chiasm",
        "title": title,
        "canvas": {"width": width, "height": height},
        "objects": objects,
        "constraints": [{"type": "inside_canvas", "object": "*"}],
    })
    report = {
        "contract": FIELDGLASS_CONTRACT,
        "chiasm_contract": CHIASM_CONTRACT,
        "showcase_url": FIELDGLASS_SHOWCASE_URL,
        "repo_url": FIELDGLASS_REPO_URL,
        "nexus_sec": mid,
        "chiasm": chiasm,
        "tomography": tomography,
        "scene_sha256": scene.digest(),
        "auto_flash_allowed": False,
        "clinical_action_authorized": False,
        "flight_control_authorized": False,
        "sentience_claimed": False,
        "executed": False,
        "tokens_used": 0,
    }
    report["report_sha256"] = hashlib.sha256(
        json.dumps(report, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return scene, report


def serve_showcase_loopback(root: str | Path, *, port: int = 8776) -> None:
    """Serve a Fieldglass showcase on 127.0.0.1 with HTTP 206 Range support for video scrubbing."""
    root_str = str(Path(root).expanduser().resolve())

    class _RangeHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=root_str, **kwargs)

        def send_head(self):
            path = self.translate_path(self.path)
            if os.path.isdir(path) or not os.path.isfile(path):
                return super().send_head()
            rh = self.headers.get("Range")
            if not rh:
                return super().send_head()
            m = _RANGE_RE.match(rh.strip())
            if not m:
                return super().send_head()
            f = open(path, "rb")
            size = os.fstat(f.fileno()).st_size
            start = int(m.group(1)) if m.group(1) else 0
            end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
            if start > end or start >= size:
                f.close()
                self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                return None
            length = end - start + 1
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self.send_header("Content-type", self.guess_type(path))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(length))
            self.end_headers()
            f.seek(start)
            self._rem = length
            return f

        def copyfile(self, source, outputfile):
            rem = getattr(self, "_rem", None)
            if rem is None:
                return super().copyfile(source, outputfile)
            self._rem = None
            while rem > 0:
                chunk = source.read(min(65536, rem))
                if not chunk:
                    break
                outputfile.write(chunk)
                rem -= len(chunk)

    srv = ThreadingHTTPServer(("127.0.0.1", int(port)), _RangeHandler)
    print(f"Zoe Fieldglass showcase live at http://127.0.0.1:{port}/ (root={root_str})", flush=True)
    srv.serve_forever()


def main(argv: Sequence[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="zoe-fieldglass", description="Zoe Fieldglass - Phone-to-Telemetry & Specimen Instrument")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="Print Fieldglass contract and public showcase links")

    p_br = sub.add_parser("braille", help="Render any local image as 2x4 Unicode Braille via Zoe BrailleCanvas")
    p_br.add_argument("image")
    p_br.add_argument("--cols", type=int, default=64)

    p_pl = sub.add_parser("plate", help="Clean illumination + trace SVG + export 2x4 Braille from a photo")
    p_pl.add_argument("image")
    p_pl.add_argument("-o", "--out-dir", default="fieldglass_out")
    p_pl.add_argument("--title", default="ZOE FIELDGLASS SPECIMEN")
    p_pl.add_argument("--cols", type=int, default=72)

    p_srv = sub.add_parser("serve", help="Serve a showcase directory over loopback HTTP (Range-capable)")
    p_srv.add_argument("directory", nargs="?", default=".")
    p_srv.add_argument("--port", type=int, default=8776)

    args = p.parse_args(argv)
    if args.cmd == "info":
        print(json.dumps({
            "contract": FIELDGLASS_CONTRACT,
            "showcase_url": FIELDGLASS_SHOWCASE_URL,
            "repo_url": FIELDGLASS_REPO_URL,
            "tokens_used": 0,
            "sentience_claimed": False,
        }, indent=2))
        return 0
    if args.cmd == "braille":
        with Image.open(Path(args.image).expanduser()) as im:
            ink, _, _ = clean_illumination(im)
        for row in ink_to_braille_canvas(ink, cols=args.cols):
            print(row)
        return 0
    if args.cmd == "plate":
        src = Path(args.image).expanduser().resolve()
        out = Path(args.out_dir).expanduser().resolve()
        out.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as im:
            ink, arch, bw = clean_illumination(im)
        arch.save(out / f"{src.stem}_archival.png")
        bw.save(out / f"{src.stem}_ink_bw.png")
        svg = trace_ink_to_svg(ink, out / f"{src.stem}.svg", title=args.title)
        lines = ink_to_braille_canvas(ink, cols=args.cols)
        (out / f"{src.stem}_braille.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(json.dumps({"svg": str(svg), "braille_rows": len(lines)}, indent=2))
        return 0
    if args.cmd == "serve":
        serve_showcase_loopback(args.directory, port=args.port)
        return 0
    return 1


def get_max_fieldglass_upload_bytes() -> int:
    """Return configured upload size cap in bytes (default 512 MiB, hard cap 2.5 GiB)."""
    raw = os.environ.get("ZOE_FIELDGLASS_MAX_UPLOAD_BYTES", "").strip()
    if not raw:
        return MAX_FIELDGLASS_UPLOAD_BYTES
    try:
        parsed = int(raw)
    except ValueError:
        return MAX_FIELDGLASS_UPLOAD_BYTES
    return max(1, min(parsed, MAX_FIELDGLASS_UPLOAD_HARD_CAP_BYTES))


def resolve_fieldglass_jobs_root(engine_state_dir: str | Path | None = None) -> Path:
    """Resolve 0700 staging root for Fieldglass video jobs (never inside <zoe_root>/state)."""
    env_dir = os.environ.get("ZOE_FIELDGLASS_DIR", "").strip()
    if env_dir:
        root = Path(env_dir).expanduser().resolve()
    elif engine_state_dir is not None:
        root = Path(engine_state_dir).expanduser().resolve() / "fieldglass_jobs"
    else:
        state_env = os.environ.get("ZOE_STATE_DIR", "").strip()
        if state_env:
            root = Path(state_env).expanduser().resolve() / "fieldglass_jobs"
        else:
            root = (Path.home() / ".zoe" / "eliza" / "fieldglass_jobs").resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(root, 0o700)
    except OSError:
        pass
    return root


def new_fieldglass_job_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    suffix = uuid.uuid4().hex[:6]
    return f"fg_{stamp}_{suffix}"


def sanitize_video_filename(raw_name: str | None, *, fallback_ext: str = ".mp4") -> tuple[str, str]:
    """Sanitize uploaded filename and validate extension against ALLOWED_VIDEO_EXTENSIONS."""
    base = str(raw_name or "").replace("\\", "/").split("/")[-1].strip()
    if base in ("", ".", "..") or "\x00" in base:
        base = ""
    cleaned = _SAFE_FILENAME_RE.sub("_", base).strip("._")
    ext = Path(cleaned).suffix.lower() if cleaned else ""
    if ext:
        if ext not in ALLOWED_VIDEO_EXTENSIONS:
            raise ValueError(f"Unsupported video extension {ext!r}; allowed: {ALLOWED_VIDEO_EXTENSIONS}")
    else:
        ext = fallback_ext if fallback_ext in ALLOWED_VIDEO_EXTENSIONS else ".mp4"
        stem = cleaned or "fieldglass_upload"
        cleaned = f"{stem}{ext}"
    if len(cleaned) > 120:
        stem = Path(cleaned).stem[: 120 - len(ext)] or "video"
        cleaned = f"{stem}{ext}"
    return cleaned, ext


def validate_video_magic(header: bytes, *, ext: str | None = None) -> str | None:
    """Validate container magic bytes on first <=32 bytes; returns canonical container type or None."""
    if not header or len(header) < 8:
        return None
    if header[4:8] == b"ftyp":
        if ext in (".mp4", ".mov", ".m4v"):
            return ext
        return ".mp4"
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        if ext in (".webm", ".mkv"):
            return ext
        return ".webm"
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"AVI ":
        return ".avi"
    return None


def probe_video_metadata(video_path: str | Path) -> dict[str, Any]:
    """Probe duration, width, height, and codec via ffprobe with graceful fallback."""
    src = Path(video_path)
    meta: dict[str, Any] = {"duration_sec": 0.0, "width": 0, "height": 0, "codec": "unknown"}
    ffprobe_bin = shutil.which("ffprobe")
    if not ffprobe_bin:
        return meta
    try:
        proc = subprocess.run(
            [
                ffprobe_bin,
                "-v", "quiet",
                "-print_format", "json",
                "-show_format",
                "-show_streams",
                str(src),
            ],
            capture_output=True,
            text=True,
            timeout=15.0,
            check=False,
        )
        if proc.returncode != 0 or not proc.stdout.strip():
            return meta
        doc = json.loads(proc.stdout)
        fmt = doc.get("format") or {}
        streams = doc.get("streams") or []
        v_stream = next((s for s in streams if isinstance(s, dict) and s.get("codec_type") == "video"), None)
        raw_dur = fmt.get("duration") or (v_stream.get("duration") if v_stream else None)
        if raw_dur is not None:
            try:
                dur = float(raw_dur)
                if math.isfinite(dur) and dur >= 0.0:
                    meta["duration_sec"] = round(dur, 3)
            except (TypeError, ValueError):
                pass
        if v_stream:
            meta["width"] = int(v_stream.get("width") or 0)
            meta["height"] = int(v_stream.get("height") or 0)
            meta["codec"] = str(v_stream.get("codec_name") or "unknown")
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError, ValueError, TypeError):
        return meta
    return meta


def _image_luminance_stats(image: Image.Image) -> tuple[dict[str, float], int, int]:
    gray = image.convert("L")
    arr = np.asarray(gray, dtype=np.uint8)
    hist, _ = np.histogram(arr, bins=256, range=(0, 256))
    p256 = hist.astype(np.float64) / max(1, int(hist.sum()))
    p8 = luminance_to_8state(p256)
    return p8, a_tau(p256, 0.004), a_tau(p256, 0.010)


def _sample_video_frames(
    src_video: Path,
    cdir: Path,
    *,
    duration_sec: float,
    sample_fps: int,
) -> list[tuple[Path, float]]:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return []
    sample_fps = max(1, min(15, int(sample_fps)))
    if duration_sec > 0.25:
        eff_fps = min(float(sample_fps), 15.0 / max(duration_sec, 0.25))
        eff_fps = max(0.2, eff_fps)
        cmd = [
            ffmpeg_bin, "-v", "error",
            "-i", str(src_video),
            "-vf", f"fps={eff_fps:.4f}",
            "-frames:v", "16",
            "-y", str(cdir / "cand_%04d.png"),
        ]
        try:
            subprocess.run(cmd, capture_output=True, timeout=30.0, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    cands = sorted(cdir.glob("cand_*.png"))
    if not cands:
        try:
            subprocess.run(
                [ffmpeg_bin, "-v", "error", "-i", str(src_video), "-frames:v", "1", "-y", str(cdir / "cand_0001.png")],
                capture_output=True,
                timeout=15.0,
                check=False,
            )
            cands = sorted(cdir.glob("cand_*.png"))
        except (OSError, subprocess.TimeoutExpired):
            cands = []
    if not cands:
        return []
    count = len(cands)
    if duration_sec > 0.0 and count > 1:
        return [(p, round((idx / max(1, count - 1)) * duration_sec, 3)) for idx, p in enumerate(cands)]
    return [(p, round(idx / float(sample_fps), 3)) for idx, p in enumerate(cands)]


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _parse_bool_flag(raw: Any, *, default: bool = False) -> bool:
    if isinstance(raw, bool):
        return raw
    if raw is None:
        return default
    low = str(raw).strip().lower()
    if low in ("1", "true", "yes", "on"):
        return True
    if low in ("0", "false", "no", "off"):
        return False
    return default


def ingest_fieldglass_video(
    video_path: str | Path,
    *,
    job_id: str,
    job_dir: str | Path,
    original_filename: str,
    size_bytes: int | None = None,
    sha256_hex: str | None = None,
    prompt: str = "",
    title: str = "",
    sister: str = "zoe",
    analyze_vision: bool = True,
    allow_cloud: bool = False,
    cols: int = 64,
    sample_fps: int = 4,
    offline_reply_fn: Callable[[str], str] | None = None,
) -> dict[str, Any]:
    """Run Fieldglass sharpest-frame, illumination, SVG, Braille, Chiasm, and optional Zoe Vision pipeline."""
    src_video = Path(video_path).resolve()
    out_dir = Path(job_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        os.chmod(out_dir, 0o700)
    except OSError:
        pass

    actual_size = int(size_bytes if size_bytes is not None else src_video.stat().st_size)
    video_sha256 = sha256_hex or _file_sha256(src_video)
    clean_prompt = " ".join(str(prompt or "").split()).strip()[:2000]
    clean_title = " ".join(str(title or "").split()).strip()[:120] or f"Fieldglass: {original_filename}"
    cols_clamped = max(24, min(96, int(cols)))
    fps_clamped = max(1, min(15, int(sample_fps)))

    probe = probe_video_metadata(src_video)
    duration_sec = float(probe.get("duration_sec") or 0.0)
    width = int(probe.get("width") or 0)
    height = int(probe.get("height") or 0)

    episodes_8: list[dict[str, float]] = []
    per_sec_a004: list[int] = []
    per_sec_a010: list[int] = []
    best_frame_path: Path | None = None
    best_score = -1.0
    best_ts = 0.0
    sampled_count = 0

    with tempfile.TemporaryDirectory(prefix="fg_frames_") as ftmp:
        cdir = Path(ftmp)
        sampled = _sample_video_frames(src_video, cdir, duration_sec=duration_sec, sample_fps=fps_clamped)
        sampled_count = len(sampled)
        for cand_path, ts in sampled:
            try:
                with Image.open(cand_path) as im:
                    if width == 0 or height == 0:
                        width, height = im.size
                    sc = laplacian_sharpness(im)
                    ep8, c004, c010 = _image_luminance_stats(im)
                    episodes_8.append(ep8)
                    per_sec_a004.append(c004)
                    per_sec_a010.append(c010)
                    if sc >= best_score:
                        best_score = sc
                        best_ts = ts
                        best_frame_path = cand_path
            except Exception:
                continue

        sharpest_png = out_dir / "sharpest_frame.png"
        if best_frame_path is not None and best_frame_path.is_file():
            with Image.open(best_frame_path) as best_im:
                best_rgb = best_im.convert("RGB")
                best_rgb.save(sharpest_png, format="PNG")
        else:
            fallback_w = width or 320
            fallback_h = height or 240
            fallback_im = Image.new("RGB", (min(fallback_w, 640), min(fallback_h, 480)), (24, 30, 42))
            draw = ImageDraw.Draw(fallback_im)
            draw.rectangle([16, 16, fallback_im.width - 17, fallback_im.height - 17], outline=(92, 225, 230), width=2)
            draw.text((28, 32), f"ZOE FIELDGLASS FALLBACK: {original_filename[:32]}", fill=(242, 198, 94))
            fallback_im.save(sharpest_png, format="PNG")
            if best_score < 0.0:
                best_score = laplacian_sharpness(fallback_im)
            ep8, c004, c010 = _image_luminance_stats(fallback_im)
            episodes_8.append(ep8)
            per_sec_a004.append(c004)
            per_sec_a010.append(c010)

    sharpest_preview = out_dir / "sharpest_preview.jpg"
    with Image.open(sharpest_png) as s_im:
        if width == 0 or height == 0:
            width, height = s_im.size
        sharpest_p8, _, _ = _image_luminance_stats(s_im)
        prev_im = s_im.convert("RGB")
        prev_im.thumbnail((1280, 1280), Image.Resampling.LANCZOS)
        prev_im.save(sharpest_preview, format="JPEG", quality=88)

        ink, archival, _bw = clean_illumination(s_im)
        archival.save(out_dir / "plate_archival.png", format="PNG")

    trace_ink_to_svg(
        ink,
        out_dir / "specimen.svg",
        title=clean_title[:64],
        subtitle=f"Sharpest frame @ {best_ts:.2f}s | {width}x{height} | 0 cloud tokens",
    )
    braille_lines = ink_to_braille_canvas(ink, cols=cols_clamped)
    (out_dir / "braille.txt").write_text("\n".join(braille_lines) + "\n", encoding="utf-8")
    braille_preview = "\n".join(braille_lines[:10])

    if len(episodes_8) == 1:
        episodes_8.append(dict(episodes_8[0]))
        per_sec_a004.append(per_sec_a004[0])
        per_sec_a010.append(per_sec_a010[0])

    scene, chiasm_report = build_fieldglass_chiasm_scene(
        episodes_8,
        per_sec_a004,
        per_sec_a010,
        title=f"ZOE FIELDGLASS - {clean_title[:48]}",
        subtitle=f"{original_filename} | {width}x{height} | {duration_sec:.2f}s | 0 cloud tokens",
    )
    write_svg(scene, out_dir / "chiasm.svg", width=1400)
    (out_dir / "chiasm_report.json").write_text(
        json.dumps(chiasm_report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    p8_vals = [sharpest_p8[s] for s in TONAL_STATES]
    tau_val = 0.08
    k_a_tau = a_tau(p8_vals, tau_val)
    h1_val = round(shannon_h1(p8_vals), 4)
    h2_val = round(renyi_h2(p8_vals), 4)
    m4_val = round(quartic_purity_m4(p8_vals), 4)
    dom_state = max(sharpest_p8, key=lambda k: sharpest_p8[k])
    presence_glyph = str((chiasm_report.get("chiasm") or {}).get("presence_glyph") or "^_^")

    from .eliza_vision_chat import resolve_sister, run_vision_chat

    sister_spec = resolve_sister(sister)
    scene_context = (
        f"Fieldglass video {original_filename} ({width}x{height}, {duration_sec:.2f}s, "
        f"{sampled_count} frames sampled, sharpest at {best_ts:.2f}s, "
        f"Laplacian sharpness={best_score:.2f}, Kloster A_0.08={k_a_tau}/8, "
        f"dominant tone={dom_state}, glyph={presence_glyph})."
    )
    vision_prompt = clean_prompt or "Analyze this uploaded Fieldglass video and summarize key visual details."
    provider = "fieldglass_offline_telemetry"
    offline_fallback = True
    tokens_used = 0

    if analyze_vision:
        preview_b64 = base64.b64encode(sharpest_preview.read_bytes()).decode("ascii")
        vres = run_vision_chat(
            {
                "prompt": vision_prompt,
                "scene_context": scene_context,
                "image_b64": preview_b64,
                "mime_type": "image/jpeg",
                "sister": sister_spec.key,
                "allow_cloud": bool(allow_cloud),
            },
            offline_reply_fn=offline_reply_fn,
        )
        zoe_reply = str(vres.get("reply") or scene_context).replace("\u2014", " - ")
        provider = str(vres.get("provider") or "eliza_offline_vision")
        offline_fallback = bool(vres.get("offline_fallback", True))
        tokens_used = 0 if offline_fallback else int(vres.get("tokens_used", 0) or 0)
    else:
        zoe_reply = (
            f"{sister_spec.name} Fieldglass offline telemetry: {scene_context} "
            f"Archival plate, SVG contour, Braille canvas, and Causal Chiasm saved."
        )

    ext = src_video.suffix.lower()
    source_name = f"source{ext}"
    artifacts = {
        "video_url": f"/api/fieldglass/artifact/{job_id}/{source_name}",
        "preview_url": f"/api/fieldglass/artifact/{job_id}/sharpest_preview.jpg",
        "plate_url": f"/api/fieldglass/artifact/{job_id}/plate_archival.png",
        "svg_url": f"/api/fieldglass/artifact/{job_id}/specimen.svg",
        "chiasm_svg_url": f"/api/fieldglass/artifact/{job_id}/chiasm.svg",
        "braille_url": f"/api/fieldglass/artifact/{job_id}/braille.txt",
        "report_url": f"/api/fieldglass/artifact/{job_id}/job_manifest.json",
    }

    manifest: dict[str, Any] = {
        "ok": True,
        "contract": FIELDGLASS_UPLOAD_CONTRACT,
        "job_id": job_id,
        "title": clean_title,
        "prompt": clean_prompt,
        "filename": original_filename,
        "source_artifact": source_name,
        "size_bytes": actual_size,
        "sha256": video_sha256,
        "codec": str(probe.get("codec") or "unknown"),
        "duration_sec": round(duration_sec, 3),
        "width": int(width),
        "height": int(height),
        "frame_count_sampled": int(sampled_count),
        "sharpest_timestamp_sec": round(float(best_ts), 3),
        "laplacian_sharpness": round(float(best_score), 2),
        "kloster_a_tau": int(k_a_tau),
        "tau": tau_val,
        "shannon_h1": h1_val,
        "renyi_h2": h2_val,
        "quartic_purity_m4": m4_val,
        "dominant_tonal_state": dom_state,
        "presence_glyph": presence_glyph,
        "braille_preview": braille_preview,
        "zoe_reply": zoe_reply,
        "sister": sister_spec.key,
        "provider": provider,
        "offline_fallback": offline_fallback,
        "memory_recorded": False,
        "artifacts": artifacts,
        "artifact_sha256": {
            "sharpest_frame.png": _file_sha256(sharpest_png),
            "sharpest_preview.jpg": _file_sha256(sharpest_preview),
            "plate_archival.png": _file_sha256(out_dir / "plate_archival.png"),
            "specimen.svg": _file_sha256(out_dir / "specimen.svg"),
            "chiasm.svg": _file_sha256(out_dir / "chiasm.svg"),
            "braille.txt": _file_sha256(out_dir / "braille.txt"),
            "chiasm_report.json": _file_sha256(out_dir / "chiasm_report.json"),
        },
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "created_at_epoch": time.time(),
        **dict(FIELDGLASS_CONSTITUTIONAL_FLAGS),
        "tokens_used": tokens_used,
    }
    (out_dir / "job_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def list_fieldglass_jobs(jobs_root: str | Path, *, limit: int = 50) -> list[dict[str, Any]]:
    """Return newest-first Fieldglass upload manifests bounded by limit (default 50)."""
    root = Path(jobs_root)
    if not root.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for entry in root.iterdir():
        if entry.is_symlink() or not entry.is_dir():
            continue
        if not JOB_ID_RE.match(entry.name):
            continue
        manifest_path = entry / "job_manifest.json"
        if manifest_path.is_symlink() or not manifest_path.is_file():
            continue
        try:
            doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(doc, dict) and doc.get("job_id") == entry.name:
            items.append(doc)
    items.sort(key=lambda d: (float(d.get("created_at_epoch") or 0.0), str(d.get("job_id") or "")), reverse=True)
    return items[: max(1, min(50, int(limit)))]


def resolve_fieldglass_artifact(jobs_root: str | Path, job_id: str, filename: str) -> tuple[Path, str]:
    """Validate job_id + artifact filename against allowlist and reject symlinks/traversal."""
    if not JOB_ID_RE.match(str(job_id or "")):
        raise ValueError("invalid fieldglass job_id")
    if filename not in ARTIFACT_ALLOWLIST or "/" in filename or "\\" in filename or ".." in filename or "\x00" in filename:
        raise PermissionError("disallowed fieldglass artifact filename")
    root = Path(jobs_root).resolve()
    job_dir = root / job_id
    if job_dir.is_symlink():
        raise PermissionError("symlink job directory is not permitted")
    if not job_dir.is_dir():
        raise FileNotFoundError("fieldglass job not found")
    artifact_path = job_dir / filename
    if artifact_path.is_symlink():
        raise PermissionError("symlink artifact is not permitted")
    resolved_artifact = artifact_path.resolve()
    if resolved_artifact.parent != job_dir.resolve():
        raise PermissionError("artifact path escapes job directory")
    if not resolved_artifact.is_file():
        raise FileNotFoundError("fieldglass artifact not found")
    mime_type = ARTIFACT_MIME_TYPES.get(resolved_artifact.suffix.lower(), "application/octet-stream")
    return resolved_artifact, mime_type


_FIELDGLASS_WEB_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe Fieldglass - Video Upload &amp; Telemetry Workbench</title>
  <style>
    :root {
      --bg: #070709;
      --chrome: #0E1012;
      --panel: #141418;
      --panel-hi: #1A1A20;
      --border: rgba(233, 227, 211, 0.10);
      --border-strong: rgba(135, 188, 202, 0.28);
      --mineral: #2E6E86;
      --mineral-mid: #4E9CB9;
      --mineral-light: #87BCCA;
      --bone: #E9E3D3;
      --caustic-grad: linear-gradient(100deg, #2E6E86 0%, #87BCCA 52%, #E9E3D3 100%);
      --active-bg: rgba(46, 110, 134, 0.20);
      --active-border: rgba(135, 188, 202, 0.55);
      --input-bg: rgba(14, 16, 18, 0.88);
      --shadow-soft: 0 14px 40px rgba(0, 0, 0, 0.45);
      --cyan: #87BCCA;
      --ruby: #d96b7c;
      --gold: #d6c38d;
      --mint: #8fc7a6;
      --text: #F5F5F7;
      --text-sec: #C4C4CE;
      --muted: #A1A6AE;
    }
    html[data-theme="bone"] {
      --bg: #E9E3D3;
      --chrome: #F3EFE4;
      --panel: #F3EFE4;
      --panel-hi: #FAF7F0;
      --border: rgba(14, 16, 18, 0.12);
      --border-strong: rgba(46, 110, 134, 0.36);
      --caustic-grad: linear-gradient(100deg, #0E1012 0%, #2E6E86 65%, #4E9CB9 100%);
      --active-bg: rgba(46, 110, 134, 0.14);
      --active-border: #2E6E86;
      --input-bg: #FAF7F0;
      --shadow-soft: 0 12px 30px rgba(14, 16, 18, 0.08);
      --cyan: #2E6E86;
      --ruby: #a43748;
      --gold: #7d6322;
      --mint: #246a49;
      --text: #0E1012;
      --text-sec: #2A2E33;
      --muted: #4A4E54;
    }
    * { box-sizing: border-box; }
    html, body {
      margin: 0; padding: 0; min-height: 100vh;
      background: var(--bg); color: var(--text);
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Inter", "Segoe UI", Roboto, system-ui, sans-serif;
      line-height: 1.56;
      -webkit-font-smoothing: antialiased;
    }
    html[data-embed="1"] .topbar { display: none !important; }
    .wrap {
      max-width: 820px; margin: 0 auto; padding: 18px 18px 32px;
      display: flex; flex-direction: column; gap: 16px;
    }
    .topbar {
      display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
      background: var(--chrome); border: 1px solid var(--border); border-radius: 20px; padding: 14px 18px;
      box-shadow: var(--shadow-soft);
    }
    .topbar-brand { display: flex; align-items: center; gap: 12px; }
    .squircle-glyph {
      width: 40px; height: 40px; border-radius: 12px;
      background: var(--panel); border: 1px solid var(--border-strong);
      display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    }
    .topbar h1 {
      margin: 0; font-size: 1.2rem; font-weight: 600; letter-spacing: -0.01em;
      background: var(--caustic-grad); -webkit-background-clip: text; background-clip: text; -webkit-text-fill-color: transparent;
    }
    .pill {
      display: inline-flex; align-items: center; padding: 4px 11px; border-radius: 999px;
      border: 1px solid var(--border); background: var(--panel);
      font-size: 0.74rem; color: var(--mint); font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .nav { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
    .btn {
      cursor: pointer; border: 1px solid var(--border); border-radius: 999px;
      min-height: 40px; padding: 0 16px; font-size: 0.84rem; font-weight: 600;
      background: var(--panel-hi); color: var(--text); text-decoration: none;
      display: inline-flex; align-items: center; justify-content: center; gap: 6px;
      transition: border-color 0.14s ease, background 0.14s ease;
    }
    .btn:hover { border-color: var(--mineral-mid); background: var(--active-bg); }
    .btn.primary {
      border-color: var(--active-border);
      background: linear-gradient(135deg, #2E6E86, #4E9CB9);
      color: #F5F5F7;
      box-shadow: 0 6px 18px rgba(46, 110, 134, 0.28);
    }
    .btn.primary:hover { filter: brightness(1.08); }
    .btn.danger { border-color: rgba(217, 107, 124, 0.48); background: rgba(217, 107, 124, 0.12); color: var(--ruby); }
    .card {
      background: var(--panel); border: 1px solid var(--border); border-radius: 22px;
      padding: 20px 22px; display: flex; flex-direction: column; gap: 14px;
      box-shadow: var(--shadow-soft);
    }
    .card h2 {
      margin: 0; font-size: 0.94rem; font-weight: 600; color: var(--cyan); letter-spacing: 0.2px;
    }
    .dropzone {
      border: 1.5px dashed var(--border-strong); border-radius: 16px; padding: 22px 16px;
      text-align: center; background: var(--chrome); cursor: pointer;
      transition: border-color 0.15s ease, background 0.15s ease;
    }
    .dropzone.dragover { border-color: var(--mineral-mid); background: var(--active-bg); }
    .field { display: flex; flex-direction: column; gap: 5px; font-size: 0.78rem; color: var(--muted); font-weight: 600; }
    .field input[type="text"], .field select, .field textarea {
      border-radius: 12px; border: 1px solid var(--border);
      background: var(--input-bg); color: var(--text);
      padding: 9px 12px; font-size: 0.86rem; font-family: inherit;
    }
    .field select {
      appearance: none; -webkit-appearance: none;
      background-color: var(--panel-hi); color: var(--text);
      min-height: 44px; padding-right: 30px; cursor: pointer;
      background-image:
        linear-gradient(45deg, transparent 50%, var(--muted) 50%),
        linear-gradient(135deg, var(--muted) 50%, transparent 50%);
      background-position: calc(100% - 14px) 50%, calc(100% - 9px) 50%;
      background-size: 5px 5px, 5px 5px; background-repeat: no-repeat;
    }
    .field select option, .field select optgroup { background-color: var(--panel); color: var(--text); }
    .field textarea { min-height: 64px; resize: vertical; }
    .row2 { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    @media (max-width: 680px) { .row2 { grid-template-columns: 1fr; } }
    .checks { display: flex; gap: 14px; flex-wrap: wrap; font-size: 0.8rem; color: var(--muted); min-height: 44px; align-items: center; }
    .checks label { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
    .progress-wrap { width: 100%; height: 6px; border-radius: 999px; background: var(--chrome); border: 1px solid var(--border); overflow: hidden; }
    .progress-bar { width: 0%; height: 100%; background: var(--caustic-grad); transition: width 0.12s linear; }
    .kv-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
    @media (max-width: 640px) { .kv-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
    .kv {
      background: var(--chrome); border: 1px solid var(--border); border-radius: 12px;
      padding: 8px 10px; font-size: 0.72rem; color: var(--muted);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .kv strong { display: block; margin-top: 2px; font-size: 0.82rem; color: var(--cyan); word-break: break-word; }
    .tabs { display: flex; gap: 6px; flex-wrap: wrap; }
    .tab-btn {
      cursor: pointer; border: 1px solid var(--border); border-radius: 999px;
      min-height: 36px; padding: 5px 12px; font-size: 0.78rem; font-weight: 600;
      background: var(--chrome); color: var(--muted);
    }
    .tab-btn.active { border-color: var(--active-border); color: var(--text); background: var(--active-bg); }
    .viewer {
      background: var(--chrome); border: 1px solid var(--border); border-radius: 14px;
      padding: 10px; min-height: 220px; display: flex; align-items: center; justify-content: center; overflow: auto;
    }
    .viewer img, .viewer video { max-width: 100%; max-height: 360px; border-radius: 8px; display: block; }
    .viewer pre { margin: 0; font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.72rem; color: var(--mint); white-space: pre; overflow-x: auto; width: 100%; }
    .reply-box {
      background: var(--chrome); border: 1px solid var(--border); border-left: 3px solid var(--mineral-mid);
      border-radius: 12px; padding: 11px 13px; font-size: 0.85rem; line-height: 1.5; white-space: pre-wrap; color: var(--text-sec);
    }
    .recent-list { display: flex; flex-direction: column; gap: 8px; max-height: 240px; overflow-y: auto; }
    .recent-item {
      cursor: pointer; background: var(--chrome); border: 1px solid var(--border);
      border-radius: 12px; padding: 9px 12px; display: flex; justify-content: space-between;
      align-items: center; gap: 10px; font-size: 0.8rem; color: var(--text-sec);
    }
    .recent-item:hover { border-color: var(--mineral-mid); background: var(--active-bg); color: var(--text); }
    details.nuclide-drawer {
      background: var(--panel); border: 1px solid var(--border); border-radius: 18px; overflow: hidden;
    }
    details.nuclide-drawer[open] { border-color: var(--border-strong); }
    summary.nuclide-drawer-summary {
      list-style: none; display: flex; align-items: center; justify-content: space-between; gap: 10px;
      min-height: 48px; padding: 12px 18px; cursor: pointer; font-size: 0.88rem; font-weight: 600;
      color: var(--text-sec); background: var(--chrome); user-select: none;
    }
    summary.nuclide-drawer-summary::-webkit-details-marker { display: none; }
    summary.nuclide-drawer-summary::after { content: "+"; font-size: 1rem; font-weight: 700; color: var(--mineral-light); }
    details.nuclide-drawer[open] > summary.nuclide-drawer-summary::after { content: "-"; }
    html[data-theme="bone"] summary.nuclide-drawer-summary::after { color: var(--mineral); }
    .drawer-body { padding: 16px 18px; display: flex; flex-direction: column; gap: 12px; border-top: 1px solid var(--border); }
    .ask-row { display: flex; gap: 8px; }
    .ask-row input {
      flex: 1; border-radius: 999px; border: 1px solid var(--border);
      background: var(--input-bg); color: var(--text); padding: 9px 14px; font-size: 0.86rem;
    }
    .footer {
      font-size: 0.72rem; color: var(--muted); text-align: center;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      border-top: 1px solid var(--border); padding-top: 10px;
    }
  </style>
</head>
<body>
  <div class="wrap">
    <header class="topbar">
      <div class="topbar-brand">
        <div class="squircle-glyph" aria-hidden="true">
          <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="#87BCCA" stroke-width="1.8">
            <rect x="3" y="5" width="18" height="14" rx="4"/>
            <circle cx="12" cy="12" r="3"/>
          </svg>
        </div>
        <div>
          <h1>Zoe Fieldglass</h1>
        </div>
      </div>
      <div class="nav">
        <span class="pill" id="fgContractPill">zoe-fieldglass-upload/v1</span>
        <a class="btn" href="/">Eliza-GEM Atelier</a>
        <a class="btn" href="/orbit">Observatory</a>
      </div>
    </header>

    <section class="card" aria-label="Upload Video to Zoe Fieldglass">
      <h2>1. Fieldglass Audit &amp; Video Ingestion</h2>
      <div class="dropzone" id="dropZone">
        <div style="font-weight:700;color:var(--cyan);margin-bottom:4px;">Drop MP4, MOV, WebM, MKV, or AVI here</div>
        <div style="font-size:0.78rem;color:var(--muted);" id="fileLabel">or click to choose a video file (streaming up to 512 MiB)</div>
        <input id="videoInput" type="file" accept="video/*,.mp4,.mov,.m4v,.webm,.mkv,.avi" style="display:none;" />
      </div>

      <div class="row2">
        <label class="field" for="titleInput">
          Specimen / Video Title
          <input id="titleInput" type="text" maxlength="120" placeholder="Optional title (e.g. Pixel 7 Lab Capture)" />
        </label>
        <label class="field" for="sisterSelect">
          9-Sister Lens
          <select id="sisterSelect">
            <option value="zoe">Zoe (0,0) - Lead</option>
            <option value="lumen">Lumen (-1,0) - Media Optics</option>
            <option value="gemma">Gemma (0,-1) - GEM Vector</option>
            <option value="tetra">Tetra (1,0) - Spatial</option>
            <option value="flora">Flora (-2,1) - Botanical</option>
            <option value="sage">Sage (-1,1) - Math</option>
            <option value="eliza">Eliza (0,1) - Offline</option>
            <option value="mono">Mono (2,-1) - Verifier</option>
            <option value="tosi">Tosi (1,-1) - Runtime</option>
            <option value="clara">Clara - Epistemic Peer</option>
          </select>
        </label>
      </div>

      <label class="field" for="promptInput">
        Prompt / Audit Focus for Zoe
        <textarea id="promptInput" maxlength="2000" placeholder="Analyze this video with Fieldglass and summarize key visual details."></textarea>
      </label>

      <div class="row2">
        <div class="checks">
          <label><input type="checkbox" id="analyzeVisionChk" checked /> Analyze Vision</label>
          <label><input type="checkbox" id="allowCloudChk" /> Allow Cloud</label>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;justify-content:flex-end;align-items:center;">
          <button type="button" class="btn primary" id="uploadBtn">Run Audit / Upload Video</button>
          <button type="button" class="btn danger" id="cancelBtn" disabled>Cancel</button>
        </div>
      </div>

      <div style="display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap;">
        <span class="pill" id="statusPill">Ready ($0.00 offline default)</span>
      </div>
      <div class="progress-wrap"><div class="progress-bar" id="progressBar"></div></div>
    </section>

    <section class="card" aria-label="Fieldglass Findings Feed">
      <h2>2. Findings &amp; Telemetry Summary</h2>
      <div class="reply-box" id="zoeReplyBox">Upload a video or pick a recent job in the drawer below to inspect Fieldglass frames, SVG contours, Braille, Causal Chiasm tomography, and Zoe recall.</div>
      <div class="kv-grid">
        <div class="kv">Job ID<strong id="kvJob">--</strong></div>
        <div class="kv">Resolution / Duration<strong id="kvDims">--</strong></div>
        <div class="kv">Sharpest Frame / Lap<strong id="kvSharp">--</strong></div>
        <div class="kv">Kloster A_0.08<strong id="kvAtau">--</strong></div>
        <div class="kv">Presence Glyph<strong id="kvGlyph">--</strong></div>
        <div class="kv">Provider / Memory<strong id="kvProv">--</strong></div>
      </div>
      <div class="ask-row">
        <input id="askZoeInput" type="text" placeholder="Ask Zoe about the uploaded video (backed by ZoeUnifiedMemory)..." />
        <button type="button" class="btn primary" id="askZoeBtn">Ask Zoe</button>
      </div>
      <div class="reply-box" id="chatReplyBox" style="display:none;"></div>
    </section>

    <details class="nuclide-drawer" id="fieldglassArtifactsDrawer">
      <summary class="nuclide-drawer-summary">Secondary Artifacts (Frame, Archival Plate, SVG, Chiasm, Braille) &amp; Recent Jobs</summary>
      <div class="drawer-body">
        <div class="tabs" id="artifactTabs">
          <button type="button" class="tab-btn active" data-tab="video">Video</button>
          <button type="button" class="tab-btn" data-tab="preview">Sharpest Frame</button>
          <button type="button" class="tab-btn" data-tab="plate">Archival Plate</button>
          <button type="button" class="tab-btn" data-tab="svg">Specimen SVG</button>
          <button type="button" class="tab-btn" data-tab="chiasm">Chiasm SVG</button>
          <button type="button" class="tab-btn" data-tab="braille">2x4 Braille</button>
        </div>
        <div class="viewer" id="artifactViewer">
          <div style="color:var(--muted);font-size:0.84rem;">No video artifact selected yet.</div>
        </div>
        <h2 style="margin:6px 0 0;font-size:0.9rem;color:var(--cyan);">Recent Uploaded Videos</h2>
        <div class="recent-list" id="recentList">
          <div style="font-size:0.8rem;color:var(--muted);">Loading uploaded Fieldglass videos...</div>
        </div>
      </div>
    </details>

    <footer class="footer">
      Zoe Fieldglass | advisory_only=True | clinical_action_authorized=False | cure_claim=False | wet_lab_validation_required=True | sentience_claimed=False | zoe_clone_claimed=False | l5_agi_qualified=False | tokens_used=0
    </footer>
  </div>

  <script>
    (function () {
      var root = (typeof document !== "undefined" && document.documentElement) ? document.documentElement : null;
      if (root && typeof window !== "undefined") {
        if (window.location && typeof URLSearchParams === "function") {
          var sp = new URLSearchParams(window.location.search || "");
          if (sp.get("embed") === "1" && typeof root.setAttribute === "function") {
            root.setAttribute("data-embed", "1");
          }
          var qTheme = sp.get("theme");
          if (qTheme === "bone" && typeof root.setAttribute === "function") {
            root.setAttribute("data-theme", "bone");
          } else if (qTheme === "obsidian" && typeof root.removeAttribute === "function") {
            root.removeAttribute("data-theme");
          }
        }
        function isLoopbackOrigin(origin) {
          if (!origin || origin === "null") return false;
          try {
            if (typeof URL !== "function") return false;
            var u = new URL(origin);
            if (u.protocol !== "http:" && u.protocol !== "https:") return false;
            var h = (u.hostname || "").toLowerCase();
            return h === "127.0.0.1" || h === "localhost" || h === "[::1]" || h === "::1";
          } catch (e) {
            return false;
          }
        }
        if (typeof window.addEventListener === "function") {
          window.addEventListener("message", function (ev) {
            if (!ev || !isLoopbackOrigin(ev.origin)) return;
            var d = ev.data;
            if (!d || d.type !== "zoe-theme-sync") return;
            if (d.theme === "bone" && typeof root.setAttribute === "function") {
              root.setAttribute("data-theme", "bone");
            } else if (d.theme === "obsidian" && typeof root.removeAttribute === "function") {
              root.removeAttribute("data-theme");
            }
          });
        }
      }

      const dropZone = document.getElementById("dropZone");
      const videoInput = document.getElementById("videoInput");
      const fileLabel = document.getElementById("fileLabel");
      const uploadBtn = document.getElementById("uploadBtn");
      const cancelBtn = document.getElementById("cancelBtn");
      const statusPill = document.getElementById("statusPill");
      const progressBar = document.getElementById("progressBar");
      const recentList = document.getElementById("recentList");
      const artifactViewer = document.getElementById("artifactViewer");
      let selectedFile = null;
      let currentJob = null;
      let activeTab = "video";
      let activeXhr = null;

      function setFile(file) {
        selectedFile = file || null;
        if (selectedFile) {
          const mb = (selectedFile.size / (1024 * 1024)).toFixed(2);
          fileLabel.textContent = selectedFile.name + " (" + mb + " MiB)";
        } else {
          fileLabel.textContent = "or click to choose a video file (streaming up to 512 MiB)";
        }
      }

      dropZone.addEventListener("click", function () { videoInput.click(); });
      videoInput.addEventListener("change", function (e) {
        setFile(e.target && e.target.files && e.target.files[0]);
      });
      dropZone.addEventListener("dragover", function (e) {
        e.preventDefault();
        dropZone.classList.add("dragover");
      });
      dropZone.addEventListener("dragleave", function () {
        dropZone.classList.remove("dragover");
      });
      dropZone.addEventListener("drop", function (e) {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
          setFile(e.dataTransfer.files[0]);
        }
      });

      function renderArtifact() {
        artifactViewer.textContent = "";
        if (!currentJob || !currentJob.artifacts) {
          const msg = document.createElement("div");
          msg.style.color = "var(--muted)";
          msg.textContent = "No video artifact selected yet.";
          artifactViewer.appendChild(msg);
          return;
        }
        const arts = currentJob.artifacts;
        if (activeTab === "video") {
          const v = document.createElement("video");
          v.controls = true;
          v.preload = "metadata";
          v.src = arts.video_url;
          artifactViewer.appendChild(v);
        } else if (activeTab === "preview" || activeTab === "plate" || activeTab === "svg" || activeTab === "chiasm") {
          const img = document.createElement("img");
          img.alt = activeTab;
          if (activeTab === "preview") img.src = arts.preview_url;
          else if (activeTab === "plate") img.src = arts.plate_url;
          else if (activeTab === "svg") img.src = arts.svg_url;
          else img.src = arts.chiasm_svg_url;
          artifactViewer.appendChild(img);
        } else if (activeTab === "braille") {
          const pre = document.createElement("pre");
          pre.textContent = currentJob.braille_preview || "Loading Braille...";
          artifactViewer.appendChild(pre);
          fetch(arts.braille_url).then(function (r) { return r.text(); }).then(function (txt) {
            pre.textContent = txt;
          }).catch(function () {});
        }
      }

      function showJob(job) {
        currentJob = job;
        document.getElementById("kvJob").textContent = job.job_id || "--";
        document.getElementById("kvDims").textContent = String(job.width || 0) + "x" + String(job.height || 0) + " / " + String(job.duration_sec || 0) + "s";
        document.getElementById("kvSharp").textContent = String(job.sharpest_timestamp_sec || 0) + "s (Lap " + String(job.laplacian_sharpness || 0) + ")";
        document.getElementById("kvAtau").textContent = String(job.kloster_a_tau !== undefined ? job.kloster_a_tau : "--") + " (H1=" + String(job.shannon_h1 || 0) + ")";
        document.getElementById("kvGlyph").textContent = job.presence_glyph || "^_^";
        document.getElementById("kvProv").textContent = String(job.provider || "offline") + " (mem=" + String(Boolean(job.memory_recorded)) + ")";
        document.getElementById("zoeReplyBox").textContent = job.zoe_reply || "Processed.";
        renderArtifact();
      }

      document.querySelectorAll("[data-tab]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          activeTab = btn.getAttribute("data-tab") || "video";
          document.querySelectorAll("[data-tab]").forEach(function (b) { b.classList.remove("active"); });
          btn.classList.add("active");
          renderArtifact();
        });
      });

      async function loadRecentJobs() {
        try {
          const resp = await fetch("/api/fieldglass/videos");
          const doc = await resp.json();
          recentList.textContent = "";
          const jobs = Array.isArray(doc.jobs) ? doc.jobs : [];
          if (!jobs.length) {
            const empty = document.createElement("div");
            empty.style.color = "var(--muted)";
            empty.style.fontSize = "0.8rem";
            empty.textContent = "No uploaded videos yet.";
            recentList.appendChild(empty);
            return;
          }
          jobs.forEach(function (j) {
            const row = document.createElement("div");
            row.className = "recent-item";
            const left = document.createElement("span");
            left.textContent = (j.filename || j.job_id) + " (" + String(j.width || 0) + "x" + String(j.height || 0) + ")";
            const right = document.createElement("span");
            right.className = "pill";
            right.textContent = "A_0.08=" + String(j.kloster_a_tau || 0);
            row.appendChild(left);
            row.appendChild(right);
            row.addEventListener("click", function () { showJob(j); });
            recentList.appendChild(row);
          });
        } catch (err) {
          recentList.textContent = "Failed to load recent jobs: " + String(err);
        }
      }

      uploadBtn.addEventListener("click", function () {
        if (!selectedFile) {
          statusPill.textContent = "Choose a video file first";
          return;
        }
        const fd = new FormData();
        fd.append("prompt", document.getElementById("promptInput").value || "Analyze this video with Fieldglass and summarize key visual details.");
        fd.append("title", document.getElementById("titleInput").value || selectedFile.name);
        fd.append("sister", document.getElementById("sisterSelect").value || "zoe");
        fd.append("analyze_vision", document.getElementById("analyzeVisionChk").checked ? "true" : "false");
        fd.append("allow_cloud", document.getElementById("allowCloudChk").checked ? "true" : "false");
        fd.append("video", selectedFile, selectedFile.name);

        const xhr = new XMLHttpRequest();
        activeXhr = xhr;
        uploadBtn.disabled = true;
        cancelBtn.disabled = false;
        progressBar.style.width = "0%";
        statusPill.textContent = "Uploading...";

        xhr.upload.onprogress = function (ev) {
          if (ev.lengthComputable && ev.total > 0) {
            const pct = Math.round((ev.loaded / ev.total) * 100);
            progressBar.style.width = pct + "%";
            statusPill.textContent = "Uploading " + pct + "% (" + (ev.loaded / (1024 * 1024)).toFixed(1) + " MiB)";
          }
        };
        xhr.onload = function () {
          uploadBtn.disabled = false;
          cancelBtn.disabled = true;
          activeXhr = null;
          try {
            const doc = JSON.parse(xhr.responseText || "{}");
            if (xhr.status >= 200 && xhr.status < 300 && doc.ok) {
              progressBar.style.width = "100%";
              statusPill.textContent = "Complete (" + doc.job_id + ")";
              showJob(doc);
              loadRecentJobs();
            } else {
              statusPill.textContent = "HTTP " + xhr.status + ": " + (doc.error || "Upload failed");
            }
          } catch (e) {
            statusPill.textContent = "Parse error (HTTP " + xhr.status + ")";
          }
        };
        xhr.onerror = function () {
          uploadBtn.disabled = false;
          cancelBtn.disabled = true;
          activeXhr = null;
          statusPill.textContent = "Network error during upload";
        };
        xhr.onabort = function () {
          uploadBtn.disabled = false;
          cancelBtn.disabled = true;
          activeXhr = null;
          statusPill.textContent = "Upload cancelled";
          progressBar.style.width = "0%";
        };
        xhr.open("POST", "/api/fieldglass/upload", true);
        xhr.send(fd);
      });

      cancelBtn.addEventListener("click", function () {
        if (activeXhr) activeXhr.abort();
      });

      document.getElementById("askZoeBtn").addEventListener("click", async function () {
        const inp = document.getElementById("askZoeInput");
        const out = document.getElementById("chatReplyBox");
        const raw = (inp.value || "").trim();
        if (!raw) return;
        out.style.display = "block";
        out.textContent = "Asking Zoe via /api/chat...";
        const msg = currentJob ? (raw + " (fieldglass " + currentJob.filename + " " + currentJob.job_id + ")") : raw;
        try {
          const resp = await fetch("/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ message: msg })
          });
          const doc = await resp.json();
          out.textContent = doc.reply || doc.error || "No reply.";
        } catch (err) {
          out.textContent = "Chat error: " + String(err);
        }
      });

      loadRecentJobs();
    })();
  </script>
</body>
</html>
"""


def render_fieldglass_web_html() -> bytes:
    """Render self-contained zero-CDN Fieldglass Video Upload & Telemetry HTML5 workbench."""
    return _FIELDGLASS_WEB_HTML.encode("utf-8")


__all__ = [
    "ALLOWED_VIDEO_EXTENSIONS",
    "ARTIFACT_ALLOWLIST",
    "ARTIFACT_MIME_TYPES",
    "FIELDGLASS_CONSTITUTIONAL_FLAGS",
    "FIELDGLASS_CONTRACT",
    "FIELDGLASS_DISK_HEADROOM_BYTES",
    "FIELDGLASS_REPO_URL",
    "FIELDGLASS_SHOWCASE_URL",
    "FIELDGLASS_UPLOAD_CONTRACT",
    "JOB_ID_RE",
    "MAX_FIELDGLASS_UPLOAD_BYTES",
    "MAX_FIELDGLASS_UPLOAD_HARD_CAP_BYTES",
    "RAW_VIDEO_CONTENT_TYPES",
    "TONAL_STATES",
    "a_tau",
    "build_fieldglass_chiasm_scene",
    "clean_illumination",
    "extract_sharpest_frame",
    "get_max_fieldglass_upload_bytes",
    "ingest_fieldglass_video",
    "ink_to_braille_canvas",
    "laplacian_sharpness",
    "list_fieldglass_jobs",
    "luminance_to_8state",
    "main",
    "new_fieldglass_job_id",
    "normalize_dist",
    "perspective_deskew",
    "probe_video_metadata",
    "quartic_purity_m4",
    "render_fieldglass_web_html",
    "renyi_h2",
    "resolve_fieldglass_artifact",
    "resolve_fieldglass_jobs_root",
    "sanitize_video_filename",
    "serve_showcase_loopback",
    "shannon_h1",
    "trace_ink_to_svg",
    "validate_video_magic",
]
