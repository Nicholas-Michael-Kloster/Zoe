#!/usr/bin/env python3
"""Generate M3 / R2 Biomimetic Twist-Lock Snap-On Ecosystem (CAD Part 4).

Generates inside hardware/cad/:
  - stl/14_twistlock_solar_battery_puck.stl
  - stl/15_twistlock_rotary_macro_dial.stl
  - stl/16_twistlock_comms_sdr_pod.stl
  - addon_blueprint_preview.png
  - manifest.json
And synchronizes the embedded mesh/manifest payload inside cad_viewer.html.

All three accessories embed the exact 1:1 72 mm 3-lead male twist-lock bayonet
from stl_watertight.build_male_twistlock_bayonet(), oriented along -Z via the
proper rigid transform (x, -y, 14.4 - z) (det = +1) so functional hardware sits
upright on +Z within r_max <= 40.0 mm for 360-degree clearance on Part 07.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
import re
import sys
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

CAD_DIR = Path(__file__).resolve().parent
REPO_ROOT = CAD_DIR.parent.parent
STL_DIR = CAD_DIR / "stl"
VIEWER_HTML = REPO_ROOT / "cad_viewer.html"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from creative_common import EPISTEMIC_BASE  # noqa: E402
from stl_watertight import (  # noqa: E402
    TWISTLOCK_72MM_SPEC,
    SolidMesh,
    build_male_twistlock_bayonet,
    verify_mesh,
    write_binary_stl,
)


def _transform_mesh_rigid_flip_minus_z(mesh: SolidMesh, z_mirror: float = 14.4) -> SolidMesh:
    """Apply proper rigid rotation Rx(180 deg) + Tz(z_mirror): (x, -y, z_mirror - z).

    Determinant is (+1)*(-1)*(-1) = +1, so triangle winding and positive signed
    volume are preserved exactly while placing the bayonet lugs/neck on -Z.
    """
    flipped = SolidMesh()
    for v0, v1, v2 in mesh.all_triangles():
        flipped.add_tri(
            (v0[0], -v0[1], z_mirror - v0[2]),
            (v1[0], -v1[1], z_mirror - v1[2]),
            (v2[0], -v2[1], z_mirror - v2[2]),
        )
    return flipped


def _build_flipped_bayonet() -> SolidMesh:
    bay = build_male_twistlock_bayonet(
        z_flange_base=0.0,
        flange_h=3.4,
        with_knurls=True,
        bore_r=9.0,
    )
    flipped = _transform_mesh_rigid_flip_minus_z(bay, z_mirror=14.4)
    rep = verify_mesh(flipped)
    if not rep["watertight"] or rep["signed_volume_cm3"] <= 0.0:
        raise RuntimeError(f"Flipped bayonet failed watertight check: {rep}")
    return flipped


def build_part14_solar_battery_puck() -> SolidMesh:
    """Part 14: Snap-On Field Solar / LiFePO4 Battery Puck (79.1 x 79.1 x 38.0 mm)."""
    m = _build_flipped_bayonet()

    # 1. Knurled grip rim & base deck (z=14.0..21.0 overlaps 11.0..14.4 flange by 0.4 mm)
    m.add_annulus(
        9.2,
        39.0,
        14.0,
        21.0,
        segs=108,
        r_out_fn=lambda t: 39.0 + 0.55 * math.cos(36.0 * t),
    )

    # 2. Central 18.4 mm coaxial power/telemetry cable conduit (z=20.6..32.2)
    m.add_tube(9.2, 12.6, 20.6, 32.2, segs=48)

    # 3. 6x radial structural vent ribs connecting conduit to arc piers (4.0 mm wall)
    for k in range(6):
        m.add_box(12.2, -2.0, 20.6, 36.5, 2.0, 32.2, rot_z_deg=k * 60.0)

    # 4. Twin 18650 / LiFePO4 cell cradle relief bars (3.2 mm thick, distinct Z planes)
    m.add_box(-24.0, -20.6, 20.7, 24.0, -17.4, 28.2)
    m.add_box(-24.0, 17.4, 20.7, 24.0, 20.6, 28.2)

    # 5. 6x vented perimeter arc piers (4.5 mm wall, leaving 6x 24-deg side vents)
    for k in range(6):
        m.add_arc_wedge(
            34.0,
            38.5,
            k * 60.0 - 18.0,
            k * 60.0 + 18.0,
            20.6,
            20.6,
            11.6,
            steps=10,
        )

    # 6. Solar cell backing deck: outer perimeter ring + 48.4x48.4 mm bored inner floor
    #    (keeps pocket floor triangles strictly inside the bezel wall with 0.2 mm seal)
    m.add_annulus(23.6, 39.0, 31.8, 34.8, segs=96)
    m.add_bored_box(-24.2, -24.2, 31.8, 24.2, 24.2, 35.0, 9.2, segs=48, radial_rings=3)

    # 7. Recessed 48.0 x 48.0 mm top solar cell frame & protective bezel (z=34.6..38.0)
    def _square_pocket_r(theta: float) -> float:
        ca = max(1e-4, abs(math.cos(theta)))
        sa = max(1e-4, abs(math.sin(theta)))
        return min(24.0 / ca, 24.0 / sa)

    m.add_annulus(
        24.0,
        39.5,
        34.6,
        38.0,
        segs=120,
        r_in_fn=_square_pocket_r,
    )
    return m


def build_part15_rotary_macro_dial() -> SolidMesh:
    """Part 15: Snap-On Tactile Rotary Encoder & Macro-Dial Pod (80.0 x 80.0 x 40.5 mm)."""
    m = _build_flipped_bayonet()

    # 1. Lower bored base skirt (z=14.0..20.5, r_out=40.0 <= 40.0 mm max radius)
    m.add_annulus(9.2, 40.0, 14.0, 20.5, segs=96)

    # 2. Chamfered pod housing body (z=20.1..23.8, segmented floor for clean painter sort)
    def _circle_ring(radius: float, z: float, segs: int = 72) -> list[tuple[float, float, float]]:
        return [
            (
                radius * math.cos((2.0 * math.pi * i) / segs),
                radius * math.sin((2.0 * math.pi * i) / segs),
                z,
            )
            for i in range(segs)
        ]

    m.add_lofted_rings(
        [
            _circle_ring(40.0, 20.1, 72),
            _circle_ring(40.0, 21.0, 72),
            _circle_ring(37.5, 23.6, 72),
        ],
        cap_ends=True,
    )
    # Segmented switch-well floor rings (z=23.2..23.85) so no single triangle spans r=0..37.5
    m.add_annulus(12.8, 28.4, 23.2, 23.85, segs=72)

    # 3. 4-key tactile macro switch wells deck (z=23.4..27.6 -> 3.75 mm deep wells)
    m.add_annulus(28.0, 37.5, 23.4, 27.6, segs=72)
    m.add_cylinder(13.2, 23.4, 27.6, segs=48)

    # 4x diagonal quadrant dividers framing 4 open 14.0 x 14.8 mm MX/Choc switch wells
    # centered along +/-X and +/-Y (y in [-7, +7] or x in [-7, +7])
    quad_base = [
        (7.0, 7.0),
        (27.6, 7.0),
        (26.0, 12.0),
        (20.5, 20.5),
        (12.0, 26.0),
        (7.0, 27.6),
    ]
    for sx, sy in ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0)):
        poly = [(sx * px, sy * py) for px, py in quad_base]
        m.add_extruded_polygon(poly, 23.45, 27.55)

    # 4. Stepped encoder spindle & 24-detent crown collar (z=27.2..40.5)
    m.add_annulus(
        5.5,
        12.8,
        27.2,
        31.2,
        segs=72,
        r_out_fn=lambda t: 12.8 + 0.65 * math.cos(24.0 * t),
    )
    m.add_cylinder(7.8, 30.8, 35.0, segs=48)
    m.add_annulus(
        0.0,
        6.0,
        34.6,
        40.5,
        segs=72,
        r_in_fn=None,
        r_out_fn=lambda t: 6.0 + 0.35 * math.cos(24.0 * t),
    )
    return m


def build_part16_comms_sdr_pod() -> SolidMesh:
    """Part 16: Snap-On Rugged Comms / SDR Antenna Pod (78.0 x 78.0 x 54.0 mm)."""
    m = _build_flipped_bayonet()

    # 1. Lower RF shield base (z=14.0..24.0, 18.4 mm coaxial IF/USB bore)
    m.add_annulus(9.2, 37.5, 14.0, 24.0, segs=72)

    # 2. Ribbed RF enclosure core (z=23.6..34.5)
    m.add_cylinder(35.5, 23.6, 34.5, segs=72)

    # 3x circumferential rugged armor ribs (3.0 mm tall, r=34.5..39.0 mm)
    for z0 in (21.5, 26.5, 31.5):
        m.add_tube(34.5, 39.0, z0, z0 + 3.0, segs=72)

    # 3. 10x radial heatsink fins (3.2 mm thick, z=34.1..42.0)
    for k in range(10):
        m.add_box(14.5, -1.6, 34.1, 36.5, 1.6, 42.0, rot_z_deg=k * 36.0)

    # 4. SMA / BNC antenna boss & 3-step strain-relief collar (z=34.1..54.0)
    m.add_cylinder(11.0, 34.1, 40.0, segs=6)  # 19.05 mm hex wrench-flat base
    m.add_cylinder(9.0, 39.6, 42.8, segs=48)
    m.add_cylinder(7.6, 42.4, 45.6, segs=48)
    m.add_cylinder(6.2, 45.2, 48.4, segs=48)
    m.add_annulus(1.6, 4.8, 48.0, 54.0, segs=36)  # 3.2 mm wall, 3.2 mm coax bore
    return m


def _load_font(bold: bool, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
        ]
        if bold
        else [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        ]
    )
    for path_str in candidates:
        p = Path(path_str)
        if p.is_file():
            try:
                return ImageFont.truetype(str(p), size)
            except OSError:
                continue
    return ImageFont.load_default()


def render_mesh_iso_tile(
    tris_arr: np.ndarray,
    title: str,
    subtitle: str,
    base_rgb: tuple[int, int, int],
    w: int = 560,
    h: int = 430,
) -> Image.Image:
    im = Image.new("RGB", (w, h), (15, 22, 36))
    d = ImageDraw.Draw(im)

    pts = tris_arr.reshape(-1, 3)
    center = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
    t_c = tris_arr - center
    span = float(np.max(np.linalg.norm(t_c.reshape(-1, 3), axis=1)))
    if span < 1e-6:
        span = 1.0

    az, el = math.radians(38.0), math.radians(28.0)
    rz = np.array([[math.cos(az), -math.sin(az), 0.0], [math.sin(az), math.cos(az), 0.0], [0.0, 0.0, 1.0]])
    rx = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(el), -math.sin(el)], [0.0, math.sin(el), math.cos(el)]])
    rot_m = rx @ rz

    rot = np.einsum("nij,kj->nik", t_c, rot_m)
    nvec = np.cross(rot[:, 1] - rot[:, 0], rot[:, 2] - rot[:, 0])
    nlen = np.linalg.norm(nvec, axis=1, keepdims=True)
    nhat = np.divide(nvec, np.where(nlen > 1e-12, nlen, 1.0))

    light1 = np.array([0.45, -0.55, 0.70])
    light1 /= np.linalg.norm(light1)
    light2 = np.array([-0.60, 0.30, 0.50])
    light2 /= np.linalg.norm(light2)
    diff = np.clip(nhat @ light1, 0.0, 1.0) * 0.72 + np.clip(nhat @ light2, 0.0, 1.0) * 0.25 + 0.24

    depth = rot[:, :, 1].mean(axis=1)
    order = np.argsort(-depth)

    scale = min(w * 0.40, (h - 76) * 0.42) / span
    cx_p, cy_p = w * 0.5, (h + 52) * 0.52

    br, bg, bb = base_rgb
    for idx in order:
        if nhat[idx, 1] > 0.15:
            continue
        tri = rot[idx]
        poly = [(cx_p + float(tri[k, 0]) * scale, cy_p - float(tri[k, 2]) * scale) for k in range(3)]
        sh = float(min(1.15, diff[idx]))
        col = (min(255, int(br * sh)), min(255, int(bg * sh)), min(255, int(bb * sh)))
        d.polygon(poly, fill=col)

    d.rounded_rectangle([6, 6, w - 7, h - 7], radius=10, outline=(46, 68, 98), width=2)
    f_t = _load_font(True, 14)
    f_s = _load_font(False, 11)
    d.text((16, 16), title[:48], fill=(242, 196, 92), font=f_t)
    d.text((16, 37), subtitle[:64], fill=(148, 172, 198), font=f_s)
    return im


def render_summary_tile(parts: list[dict[str, Any]], w: int = 560, h: int = 430) -> Image.Image:
    im = Image.new("RGB", (w, h), (13, 20, 34))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 6, w - 7, h - 7], radius=10, outline=(234, 179, 75), width=2)
    f_t = _load_font(True, 15)
    f_b = _load_font(True, 12)
    f_v = _load_font(False, 11)
    f_s = _load_font(False, 12)

    total_tris = sum(p["triangles"] for p in parts)
    total_vol = sum(p["volume_cm3"] for p in parts)
    all_ok = all(
        p["watertight"]
        and p["open_edges"] == 0
        and p["non_manifold_edges"] == 0
        and p["degenerate_tris"] == 0
        for p in parts
    )

    d.text((18, 18), "PART 4 · SNAP-ON BAYONET ENGINEERING BLOCK", fill=(242, 196, 92), font=f_t)
    d.line([(16, 46), (w - 17, 46)], fill=(46, 68, 98), width=1)

    lines = [
        ("KIT PART 4", "14 Solar Puck · 15 Macro Dial · 16 SDR Pod", (56, 189, 248)),
        ("SCALE MODE", "1:1 Functional (72mm 3-Lead Male Bayonet)", (226, 232, 240)),
        ("MATES WITH", "02 Female Dock (46.7/57.2 ID) & 07 Cradle", (52, 211, 153)),
        ("PART 14 SOLAR", "79.1x79.1x38.0mm · 48x48 Pocket + 18650 Bay", (52, 211, 153)),
        ("PART 15 DIAL", "80.0x80.0x40.5mm · 24-Detent + 4x Key Wells", (56, 189, 248)),
        ("PART 16 SDR", "78.0x78.0x54.0mm · 10x Fins + SMA/BNC Boss", (251, 146, 60)),
        ("CLEARANCES", "Neck 0.35mm · Lugs 0.40mm · Envelope r<=40mm", (234, 179, 75)),
        ("MESH TOTALS", f"{len(parts)} STLs · {total_tris:,} tris · {total_vol:.1f} cm3", (226, 232, 240)),
        ("WATERTIGHT", "PASS: 0 Open · 0 Non-Manifold · 0 Degenerate" if all_ok else "CHECK FAILED", (52, 211, 153)),
        ("EPISTEMIC", "executed=false · tokens_used=0 · 0 CDNs", (148, 172, 198)),
    ]
    y = 60
    for k, v, col in lines:
        d.text((18, y), f"{k:14s}:", fill=(148, 172, 198), font=f_b)
        d.text((146, y + 1), v[:50], fill=col, font=f_v)
        y += 32

    d.rounded_rectangle([16, h - 42, w - 17, h - 14], radius=6, fill=(21, 32, 54), outline=(46, 68, 98), width=1)
    d.text((26, h - 34), "Open cad_viewer.html for 3D Orbit, Slice & Mating!", fill=(242, 196, 92), font=f_s)
    return im


def render_blueprint_sheet(
    tiles_spec: list[tuple[np.ndarray, dict[str, Any], tuple[int, int, int]]],
    parts: list[dict[str, Any]],
    out_png: Path,
) -> None:
    tile_w, tile_h = 560, 430
    gap = 12
    hdr_h = 62
    sheet_w = tile_w * 2 + gap * 3
    sheet_h = hdr_h + tile_h * 2 + gap * 3
    sheet = Image.new("RGB", (sheet_w, sheet_h), (10, 15, 25))
    d = ImageDraw.Draw(sheet)

    f_hdr = _load_font(True, 20)
    f_sub = _load_font(False, 12)
    d.text(
        (gap + 4, 12),
        "ZOE WORKSTATION V2 · PART 4: BIOMIMETIC TWIST-LOCK SNAP-ON PACK",
        fill=(242, 196, 92),
        font=f_hdr,
    )
    d.text(
        (gap + 4, 39),
        "1:1 Functional Scale · 72 mm 3-Lead Male Bayonet (-Z) · Mates 02 Female & 07 Cradle",
        fill=(148, 172, 198),
        font=f_sub,
    )

    tiles: list[Image.Image] = []
    for tris_arr, meta, rgb in tiles_spec:
        dims_str = " x ".join(f"{v:.1f}" for v in meta["dims_mm"])
        sub = f"{dims_str} mm | {meta['triangles']} tris | {meta['volume_cm3']:.2f} cm3 | 0 open"
        tiles.append(render_mesh_iso_tile(tris_arr, meta["label"], sub, rgb, w=tile_w, h=tile_h))
    tiles.append(render_summary_tile(parts, w=tile_w, h=tile_h))

    positions = [
        (gap, hdr_h + gap),
        (gap * 2 + tile_w, hdr_h + gap),
        (gap, hdr_h + gap * 2 + tile_h),
        (gap * 2 + tile_w, hdr_h + gap * 2 + tile_h),
    ]
    for tile, (px, py) in zip(tiles, positions):
        sheet.paste(tile, (px, py))

    out_png.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_png, format="PNG")


def encode_indexed_mesh(tris_arr: np.ndarray, rgb: tuple[int, int, int]) -> dict[str, Any]:
    """Quantize & deduplicate vertices into compact {rgb, verts, faces, center, span} payload."""
    pts = tris_arr.reshape(-1, 3)
    center = 0.5 * (pts.min(axis=0) + pts.max(axis=0))
    span = max(1e-6, float(np.max(np.linalg.norm(pts - center, axis=1))))
    norm_t = (tris_arr - center) / span

    vmap: dict[tuple[int, int, int], int] = {}
    verts: list[float] = []
    faces: list[int] = []
    for tri in norm_t:
        for p in tri:
            key = (
                int(round(float(p[0]) * 1e4)),
                int(round(float(p[1]) * 1e4)),
                int(round(float(p[2]) * 1e4)),
            )
            idx = vmap.get(key)
            if idx is None:
                idx = len(verts) // 3
                vmap[key] = idx
                verts.extend([round(float(p[0]), 4), round(float(p[1]), 4), round(float(p[2]), 4)])
            faces.append(idx)
    return {
        "rgb": list(rgb),
        "verts": verts,
        "faces": faces,
        "center": [round(float(c), 4) for c in center.tolist()],
        "span": round(span, 4),
    }


def _sync_cad_viewer(manifest_doc: dict[str, Any], viewer_meshes: dict[str, dict[str, Any]]) -> None:
    if not VIEWER_HTML.is_file():
        return
    raw = VIEWER_HTML.read_text(encoding="utf-8")
    payload = json.dumps(
        {
            "manifest": manifest_doc["parts"],
            "meta": {
                "kit_part": manifest_doc["kit_part"],
                "kit_name": manifest_doc["kit_name"],
                "twistlock_spec": manifest_doc["twistlock_spec"],
                "mating_tolerances_mm": manifest_doc["mating_tolerances_mm"],
                **EPISTEMIC_BASE,
            },
            "meshes": viewer_meshes,
        },
        allow_nan=False,
        separators=(",", ":"),
    )
    pattern = re.compile(r"/\*DATA_START\*/.*?/\*DATA_END\*/", re.DOTALL)
    replacement = f"/*DATA_START*/const DATA = {payload};/*DATA_END*/"
    if not pattern.search(raw):
        raise RuntimeError(f"Missing /*DATA_START*/.../*DATA_END*/ markers in {VIEWER_HTML.name}")
    updated = pattern.sub(lambda _m: replacement, raw, count=1)
    VIEWER_HTML.write_text(updated, encoding="utf-8")


def main() -> int:
    STL_DIR.mkdir(parents=True, exist_ok=True)

    specs = [
        {
            "part_id": "14",
            "file": "14_twistlock_solar_battery_puck.stl",
            "scad_source": "14_twistlock_solar_battery_puck.scad",
            "label": "14 · Solar / LiFePO4 Battery Puck",
            "rgb": (52, 211, 153),
            "builder": build_part14_solar_battery_puck,
            "mating_notes": (
                "79.1 x 79.1 x 38.0 mm field solar & LiFePO4 battery puck with -Z 1:1 72 mm "
                "3-lead male bayonet (z=0..14.4 mm, 18.0 mm coaxial bore), 36-knurl grip rim, "
                "6x convective side vents, dual 18650 cradle ribs, and 48x48 mm recessed solar bezel."
            ),
        },
        {
            "part_id": "15",
            "file": "15_twistlock_rotary_macro_dial.stl",
            "scad_source": "15_twistlock_rotary_macro_dial.scad",
            "label": "15 · Tactile Rotary Macro-Dial Pod",
            "rgb": (56, 189, 248),
            "builder": build_part15_rotary_macro_dial,
            "mating_notes": (
                "80.0 x 80.0 x 40.5 mm rotary encoder & 4-key mechanical macro pod with -Z 1:1 "
                "72 mm 3-lead male bayonet (z=0..14.4 mm), 45-deg chamfered skirt, 4x 14x14.8 mm "
                "MX/Choc switch wells, 24-detent crown collar, and stepped knurled encoder spindle."
            ),
        },
        {
            "part_id": "16",
            "file": "16_twistlock_comms_sdr_pod.stl",
            "scad_source": "16_twistlock_comms_sdr_pod.scad",
            "label": "16 · Rugged Comms / SDR Antenna Pod",
            "rgb": (251, 146, 60),
            "builder": build_part16_comms_sdr_pod,
            "mating_notes": (
                "78.0 x 78.0 x 54.0 mm rugged RF SDR pod with -Z 1:1 72 mm 3-lead male bayonet "
                "(z=0..14.4 mm, 18.0 mm coax IF/USB bore), 3x armor shield ribs, 10x radial "
                "heatsink fins, 19.05 mm hex wrench base, 3-step strain relief, and SMA/BNC boss."
            ),
        },
    ]

    parts_meta: list[dict[str, Any]] = []
    tiles_spec: list[tuple[np.ndarray, dict[str, Any], tuple[int, int, int]]] = []
    viewer_meshes: dict[str, dict[str, Any]] = {}

    for sp in specs:
        mesh = sp["builder"]()
        stl_path = STL_DIR / sp["file"]
        report = write_binary_stl(
            stl_path,
            mesh,
            header_label=f"Zoe V2 Part 4 - {sp['part_id']} {sp['file']}",
        )
        tris_arr = np.asarray(mesh.all_triangles(), dtype=np.float64)
        max_r = float(np.max(np.hypot(tris_arr[:, :, 0], tris_arr[:, :, 1])))

        part_entry: dict[str, Any] = {
            "file": sp["file"],
            "part_id": sp["part_id"],
            "kit_part": 4,
            "kit_group": "Part 4 · Biomimetic Twist-Lock Snap-On Ecosystem",
            "label": sp["label"],
            "scad_source": sp["scad_source"],
            "scale_mode": "1:1 functional",
            "triangles": report["triangles"],
            "open_edges": report["open_edges"],
            "non_manifold_edges": report["non_manifold_edges"],
            "degenerate_tris": report["degenerate_tris"],
            "watertight": report["watertight"],
            "signed_volume_cm3": round(report["signed_volume_cm3"], 4),
            "volume_cm3": report["volume_cm3"],
            "bbox_min": [round(v, 4) for v in report["bbox_min"]],
            "bbox_max": [round(v, 4) for v in report["bbox_max"]],
            "dims_mm": report["dims_mm"],
            "max_radius_mm": round(max_r, 3),
            "bytes": report["bytes"],
            "mating_notes": sp["mating_notes"],
            "twistlock_mating": {
                "bayonet_orientation": "-Z",
                "bayonet_z_span_mm": [0.0, 14.4],
                "flange_od_mm": TWISTLOCK_72MM_SPEC["flange_od_mm"],
                "neck_od_mm": TWISTLOCK_72MM_SPEC["neck_od_mm"],
                "bore_id_mm": TWISTLOCK_72MM_SPEC["bore_id_mm"],
                "lug_count": TWISTLOCK_72MM_SPEC["lug_count"],
                "lug_r_out_mm": TWISTLOCK_72MM_SPEC["lug_r_out_mm"],
                "mates_with": [
                    "02_twistlock_receiver_female.stl",
                    "07_center_oled_chassis_cradle.stl",
                ],
                "twist_lock_angle_deg": 45.0,
            },
            **EPISTEMIC_BASE,
        }
        parts_meta.append(part_entry)
        tiles_spec.append((tris_arr, part_entry, sp["rgb"]))
        viewer_meshes[sp["file"]] = encode_indexed_mesh(tris_arr, sp["rgb"])

        print(
            f"[OK] {sp['file']}: tris={part_entry['triangles']} "
            f"vol={part_entry['volume_cm3']:.2f}cm3 dims={part_entry['dims_mm']} "
            f"r_max={max_r:.2f}mm open={part_entry['open_edges']} deg={part_entry['degenerate_tris']}"
        )

    manifest_doc: dict[str, Any] = {
        "kit_part": 4,
        "kit_name": "Zoe Biomimetic Twist-Lock Snap-On Ecosystem (Part 4)",
        "scale_mode": "1:1 functional",
        **EPISTEMIC_BASE,
        "twistlock_spec": dict(TWISTLOCK_72MM_SPEC),
        "mating_tolerances_mm": {
            "neck_radial_clearance_mm": 0.35,
            "lug_radial_clearance_mm": 0.40,
            "entry_bay_angular_clearance_deg": 12.0,
            "axial_neck_floor_clearance_mm": 0.50,
            "axial_lug_ledge_entry_clearance_mm": 0.50,
            "twist_engagement_deg": 45.0,
            "coaxial_bore_id_mm": 18.0,
            "cradle_07_radial_envelope_max_mm": 40.0,
            "cradle_07_min_radial_clearance_mm": 2.50,
        },
        "parts": parts_meta,
    }

    manifest_path = CAD_DIR / "manifest.json"
    manifest_path.write_text(
        json.dumps(manifest_doc, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )

    preview_path = CAD_DIR / "addon_blueprint_preview.png"
    render_blueprint_sheet(tiles_spec, parts_meta, preview_path)

    _sync_cad_viewer(manifest_doc, viewer_meshes)
    print(f"[OK] Wrote {manifest_path.name}, {preview_path.name}, and synced viewer.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
