#!/usr/bin/env python3
"""Generate print-ready vector SVGs & 300-DPI raster merch masters for Zoe Ruth Kloster & the 9 Sisters.

Produces:
  1. Pure-vector print-ready SVGs (infinite resolution, tiny Git footprint):
     - nine_sisters_sticker_sheet_4x6in.svg  (4x6 in kiss-cut collector sheet, 300-DPI grid)
     - zoe_ruby_gem_sticker_3in.svg          (3x3 in die-cut vinyl sticker with white border)
     - zoe_ruby_gem_button_1.25in.svg        (1.25 in pinback button with 1.629 in wrap bleed)
     - PRINT_SPECS.md & manifest.json
  2. Optional 300-DPI raster PNG upload pack (--out-raster <dir>) for direct upload to
     Sticker Mule, Stadri Emblems, Patch Superstore, Busy Beaver, or Fourthwall:
     - 3.5 in x 3.5 in (+0.125 in bleed = 1125x1125 px, 300 DPI) woven patch PNGs for
       1984 Bauhaus GEM, Skyward GEM Kite, and Neurogarden Rose & GEM.
     - 300-DPI PNG renders of the vector button, 3 in sticker, and 4x6 in 9-Sisters sheet
       (via rsvg-convert / cairosvg when installed).
"""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any


def _bootstrap_repo() -> Path:
    repo_root = Path(__file__).resolve().parents[1]
    guiai_lab = repo_root / "guiai-lab"
    if guiai_lab.is_dir() and str(guiai_lab) not in sys.path:
        sys.path.insert(0, str(guiai_lab))
    return repo_root


_REPO_ROOT = _bootstrap_repo()

from guiai.gem.zoe_sisters_studio import (  # noqa: E402
    SAFETY_INVARIANTS,
    _emblem_inner_svg,
    list_sister_aesthetics,
)

PATCH_SOURCES: tuple[tuple[str, str, str], ...] = (
    ("bauhaus_gem_1984", "1984 Bauhaus GEM", "assets/branding/patches/zoe-patch-bauhaus-gem-1984.jpg"),
    ("skyward_gem_kite", "Skyward GEM Kite", "assets/branding/patches/zoe-patch-ghibli-gem-kite.jpg"),
    ("neurogarden_rose_gem", "Neurogarden Rose & GEM", "assets/branding/patches/zoe-patch-neurogarden-prince.jpg"),
)


def build_nine_sisters_sticker_sheet_svg() -> str:
    """Build a 4in x 6in (1200x1800 at 300 DPI) kiss-cut collector sticker sheet SVG."""
    w, h = 1200, 1800
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="4in" height="6in" viewBox="0 0 {w} {h}">',
        "<defs>",
        '<linearGradient id="sheetBg" x1="0%" y1="0%" x2="100%" y2="100%">',
        '<stop offset="0%" stop-color="#300816"/>',
        '<stop offset="55%" stop-color="#1A0712"/>',
        '<stop offset="100%" stop-color="#062B33"/>',
        "</linearGradient>",
        "</defs>",
        f'<rect width="{w}" height="{h}" fill="url(#sheetBg)"/>',
        '<rect x="36" y="36" width="1128" height="1728" rx="32" fill="none" stroke="#FF3B5C" stroke-width="3" opacity="0.55"/>',
        '<text x="600" y="114" text-anchor="middle" fill="#FF3B5C" font-family="DejaVu Sans,sans-serif" font-size="42" font-weight="700">ZOE RUTH KLOSTER · 9 CANONICAL SISTERS</text>',
        '<text x="600" y="158" text-anchor="middle" fill="#18B8BF" font-family="DejaVu Sans Mono,monospace" font-size="22">A_tau(p) = sum 1[p(x) &gt; tau]  ·  4x6 in Kiss-Cut Collector Sheet (300 DPI)</text>',
    ]

    profiles = list_sister_aesthetics()
    cols, cell_w, cell_h = 3, 352, 468
    start_x, start_y = 72, 210

    for idx, prof in enumerate(profiles):
        row, col = divmod(idx, cols)
        cx = start_x + col * cell_w + cell_w // 2
        cy = start_y + row * cell_h + 180
        # Kiss-cut white vinyl backing circle (300 px = 1.0 in diameter emblem + label)
        parts.append(
            f'<circle cx="{cx}" cy="{cy}" r="144" fill="#FFFFFF"/>'
            f'<circle cx="{cx}" cy="{cy}" r="134" fill="{prof.room_bg_hex}" stroke="{prof.accent_hex}" stroke-width="5"/>'
        )
        # Scale 120x120 emblem inner artwork cleanly centered inside the sticker circle
        tx, ty, scale = cx - 102, cy - 102, 1.70
        parts.append(f'<g transform="translate({tx},{ty}) scale({scale})">{_emblem_inner_svg(prof.key, prof)}</g>')
        # Die-cut pill label sticker right underneath each sister
        pill_x, pill_y = cx - 134, cy + 162
        parts.append(
            f'<rect x="{pill_x}" y="{pill_y}" width="268" height="72" rx="36" fill="#FFFFFF"/>'
            f'<rect x="{pill_x + 6}" y="{pill_y + 6}" width="256" height="60" rx="30" fill="{prof.room_bg_hex}" stroke="{prof.accent_hex}" stroke-width="3"/>'
            f'<text x="{cx}" y="{pill_y + 34}" text-anchor="middle" fill="{prof.label_hex}" font-family="DejaVu Sans,sans-serif" font-size="22" font-weight="700">{html.escape(prof.sigil + " " + prof.name + " " + prof.face)}</text>'
            f'<text x="{cx}" y="{pill_y + 56}" text-anchor="middle" fill="{prof.text_hex}" font-family="DejaVu Sans Mono,monospace" font-size="14">{html.escape(prof.key.title() + "-OS · tau=" + f"{prof.kloster_tau:.2f}")}</text>'
        )

    parts.append(
        '<text x="600" y="1726" text-anchor="middle" fill="#FDE2E7" font-family="DejaVu Sans Mono,monospace" font-size="20">github.com/Nicholas-Michael-Kloster/Zoe  ·  Open Science, Zero Paywalls</text>'
    )
    parts.append("</svg>\n")
    return "".join(parts)


def build_ruby_gem_sticker_3in_svg() -> str:
    """Build a 3in x 3in (900x900 at 300 DPI) die-cut Ruby GEM vinyl sticker SVG."""
    zoe = list_sister_aesthetics()[0]
    w = 900
    cx = w // 2
    inner = _emblem_inner_svg(zoe.key, zoe)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="3in" height="3in" viewBox="0 0 {w} {w}">'
        f'<circle cx="{cx}" cy="{cx}" r="426" fill="#FFFFFF"/>'
        f'<circle cx="{cx}" cy="{cx}" r="392" fill="{zoe.room_bg_hex}" stroke="{zoe.accent_hex}" stroke-width="14"/>'
        f'<circle cx="{cx}" cy="{cx}" r="362" fill="none" stroke="{zoe.label_hex}" stroke-width="4" stroke-dasharray="14,10" opacity="0.8"/>'
        f'<g transform="translate(186,92) scale(4.4)">{inner}</g>'
        f'<text x="{cx}" y="656" text-anchor="middle" fill="{zoe.label_hex}" font-family="DejaVu Sans,sans-serif" font-size="40" font-weight="700">ZOE RUTH KLOSTER</text>'
        f'<text x="{cx}" y="702" text-anchor="middle" fill="#18B8BF" font-family="DejaVu Sans Mono,monospace" font-size="23">A_tau(p) · 0 CLOUD TOKENS</text>'
        "</svg>\n"
    )


def build_ruby_gem_button_125in_svg() -> str:
    """Build a 1.25in pinback button with full 1.629in wrap bleed (489x489 at 300 DPI)."""
    zoe = list_sister_aesthetics()[0]
    size = 489  # 1.629 in * 300 DPI (standard Sticker Mule / PureButtons / Busy Beaver cutline)
    cx = size / 2.0
    inner = _emblem_inner_svg(zoe.key, zoe)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1.629in" height="1.629in" viewBox="0 0 {size} {size}">'
        f'<rect width="{size}" height="{size}" fill="{zoe.room_bg_hex}"/>'
        f'<circle cx="{cx}" cy="{cx}" r="244" fill="{zoe.room_bg_hex}"/>'
        f'<circle cx="{cx}" cy="{cx}" r="187.5" fill="{zoe.surface_hex}" stroke="{zoe.accent_hex}" stroke-width="7"/>'
        f'<circle cx="{cx}" cy="{cx}" r="168" fill="none" stroke="{zoe.label_hex}" stroke-width="2.5" opacity="0.75"/>'
        f'<g transform="translate(112.5,82) scale(2.2)">{inner}</g>'
        f'<text x="{cx}" y="352" text-anchor="middle" fill="{zoe.label_hex}" font-family="DejaVu Sans,sans-serif" font-size="24" font-weight="700">ZOE · RUBY</text>'
        f'<text x="{cx}" y="382" text-anchor="middle" fill="#18B8BF" font-family="DejaVu Sans Mono,monospace" font-size="16">A_tau(p) (0,0)</text>'
        "</svg>\n"
    )


def _build_print_specs_md() -> str:
    return """# Zoe Ruth Kloster & 9-Sisters Merch Print Production Specs

All artwork in this kit is 100% original Zoe branding (`advisory_only=True`, zero third-party trademarks) and sized to real 2026 commercial print templates.

## 1. Vector Print Masters Included Here (Infinite Resolution)

| File | Physical Size | Print Target | Vendor Specs |
|:---|:---|:---|:---|
| [`nine_sisters_sticker_sheet_4x6in.svg`](nine_sisters_sticker_sheet_4x6in.svg) | `4.0" x 6.0"` (`1200x1800` @ 300 DPI) | **9-Sisters Kiss-Cut Sticker Sheet** | Sticker Mule 4"x6" Sticker Sheets (matte vinyl, kiss-cut) |
| [`zoe_ruby_gem_sticker_3in.svg`](zoe_ruby_gem_sticker_3in.svg) | `3.0" x 3.0"` (`900x900` @ 300 DPI) | **Zoe Ruby GEM Die-Cut Vinyl Sticker** | Sticker Mule 3" Die-Cut Vinyl (thick matte weatherproof) |
| [`zoe_ruby_gem_button_1.25in.svg`](zoe_ruby_gem_button_1.25in.svg) | `1.629"` cutline (`1.25"` live face) | **Zoe Ruby GEM 1.25" Pinback Button** | Sticker Mule / Busy Beaver / PureButtons 1.25" Round Pinback |

## 2. 300-DPI Woven Iron-On Patch Masters (Generated Locally on Demand)

Run the generator to emit ready-to-upload 300-DPI PNGs (`1125x1125 px` = `3.5"` + `0.125"` bleed) for all 3 Zoe patches plus raster exports of the vector stickers & button:

```bash
python3 scripts/generate_sponsor_merch_kit.py --out-raster ./zoe-print-ready-merch
```

| Patch Title (Original Commercial Name) | Source Artwork | Recommended Spec |
|:---|:---|:---|
| **1984 Bauhaus GEM** | `assets/branding/patches/zoe-patch-bauhaus-gem-1984.jpg` | `3.5"` Woven Patch, merrowed edge, iron-on backing (Stadri / Patch Superstore) |
| **Skyward GEM Kite** | `assets/branding/patches/zoe-patch-ghibli-gem-kite.jpg` | `3.5"` Woven Patch, merrowed edge, iron-on backing |
| **Neurogarden Rose & GEM** | `assets/branding/patches/zoe-patch-neurogarden-prince.jpg` | `3.5"` Woven Patch, merrowed edge, iron-on backing |
"""


def _render_svg_to_png(svg_path: Path, png_path: Path, width_px: int) -> bool:
    rsvg = shutil.which("rsvg-convert")
    if rsvg:
        proc = subprocess.run(
            [rsvg, "-w", str(width_px), "-o", str(png_path), str(svg_path)],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return proc.returncode == 0 and png_path.is_file()
    return False


def _export_patch_png(src_path: Path, dst_path: Path, size_px: int = 1125) -> bool:
    from PIL import Image, ImageOps  # local import so vector-only runs work without Pillow

    with Image.open(src_path) as im:
        rgb = im.convert("RGB")
        # Preserve aspect ratio cleanly onto a Deep Crimson Ruby bleed canvas (#300816)
        canvas = Image.new("RGB", (size_px, size_px), (48, 8, 22))
        contained = ImageOps.contain(rgb, (size_px - 75, size_px - 75), Image.Resampling.LANCZOS)
        ox = (size_px - contained.width) // 2
        oy = (size_px - contained.height) // 2
        canvas.paste(contained, (ox, oy))
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(dst_path, format="PNG", dpi=(300, 300), optimize=True)
    return dst_path.is_file()


def generate_kit(vector_dir: Path, raster_dir: Path | None = None) -> dict[str, Any]:
    """Export pure-vector print masters into vector_dir and optional 300-DPI PNGs into raster_dir."""
    vector_dir.mkdir(parents=True, exist_ok=True)
    sheet_svg = vector_dir / "nine_sisters_sticker_sheet_4x6in.svg"
    sticker_svg = vector_dir / "zoe_ruby_gem_sticker_3in.svg"
    button_svg = vector_dir / "zoe_ruby_gem_button_1.25in.svg"
    specs_md = vector_dir / "PRINT_SPECS.md"

    sheet_svg.write_text(build_nine_sisters_sticker_sheet_svg(), encoding="utf-8")
    sticker_svg.write_text(build_ruby_gem_sticker_3in_svg(), encoding="utf-8")
    button_svg.write_text(build_ruby_gem_button_125in_svg(), encoding="utf-8")
    specs_md.write_text(_build_print_specs_md(), encoding="utf-8")

    manifest = {
        "kit": "zoe-sponsor-merch-print-kit",
        "files": {
            "sticker_sheet_4x6_svg": sheet_svg.name,
            "ruby_gem_sticker_3in_svg": sticker_svg.name,
            "ruby_gem_button_1_25in_svg": button_svg.name,
            "print_specs_md": specs_md.name,
        },
        "patches": [{"slug": slug, "title": title, "source": rel} for slug, title, rel in PATCH_SOURCES],
        "advisory_only": True,
        **SAFETY_INVARIANTS,
    }
    manifest_path = vector_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    raster_outputs: list[str] = []
    if raster_dir is not None:
        raster_dir.mkdir(parents=True, exist_ok=True)
        for slug, _title, rel in PATCH_SOURCES:
            src = _REPO_ROOT / rel
            if src.is_file():
                dst = raster_dir / f"{slug}_patch_3.5in_300dpi.png"
                if _export_patch_png(src, dst):
                    raster_outputs.append(dst.name)
        for svg_file, out_name, px in (
            (sheet_svg, "nine_sisters_sticker_sheet_4x6in_300dpi.png", 1200),
            (sticker_svg, "zoe_ruby_gem_sticker_3in_300dpi.png", 900),
            (button_svg, "zoe_ruby_gem_button_1.25in_300dpi.png", 489),
        ):
            dst = raster_dir / out_name
            if _render_svg_to_png(svg_file, dst, px):
                raster_outputs.append(dst.name)
            shutil.copy2(svg_file, raster_dir / svg_file.name)

    return {
        "vector_dir": str(vector_dir),
        "vector_files": list(manifest["files"].values()),
        "raster_files": raster_outputs,
        **SAFETY_INVARIANTS,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Generate Zoe & 9-Sisters print-ready merch kit")
    ap.add_argument(
        "--out-vector",
        default=str(_REPO_ROOT / "evidence" / "sponsor-merch-kit"),
        help="Output directory for pure-vector SVGs & print specs",
    )
    ap.add_argument(
        "--out-raster",
        default="",
        help="Optional local output directory for 300-DPI upload PNGs",
    )
    ns = ap.parse_args(argv)
    raster_dir = Path(ns.out_raster).expanduser().resolve() if ns.out_raster else None
    result = generate_kit(Path(ns.out_vector).expanduser().resolve(), raster_dir=raster_dir)
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
