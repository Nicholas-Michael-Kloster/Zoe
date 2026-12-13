"""E6, E7 & E12 CAD/STL Geometry, Support Artifacts & 1:1 Twist-Lock Mating E2E Tests."""

from __future__ import annotations

from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
import re
import struct
from typing import Any
import zlib

from tests_e2e.e2e_common import (
    HOME_LEAK_RE,
    RunContext,
    check_epistemic_keys,
    parse_png_info,
    register_test,
    verify_binary_stl,
)

MAX_GITHUB_FILE_BYTES = 50_000_000

CAD_PART_SPECS: tuple[tuple[str, str, str, str], ...] = (
    (
        "14",
        "14_twistlock_solar_battery_puck.stl",
        "14_twistlock_solar_battery_puck.scad",
        "solar_battery_puck",
    ),
    (
        "15",
        "15_twistlock_rotary_macro_dial.stl",
        "15_twistlock_rotary_macro_dial.scad",
        "rotary_macro_dial_pod",
    ),
    (
        "16",
        "16_twistlock_comms_sdr_pod.stl",
        "16_twistlock_comms_sdr_pod.scad",
        "comms_sdr_pod",
    ),
)

REF_02_STL = "02_twistlock_receiver_female.stl"
REF_07_STL = "07_center_oled_chassis_cradle.stl"

BIOMIMETIC_STRUCTURES: tuple[str, ...] = (
    "nautilus",
    "dragonfly",
    "maple",
    "honeycomb",
    "cajal",
)


# ---------------------------------------------------------------------------
# Pure-Stdlib STL Parsing, Measurement & +Z Ray Signed-Winding Helpers
# ---------------------------------------------------------------------------


def _require_cad_file(ctx: RunContext, rel: str) -> Path:
    path = ctx.target_dir / rel
    assert path.is_file(), f"Missing target CAD artifact: {path}"
    return path


def _require_ref_stl(ctx: RunContext, filename: str) -> Path:
    assert ctx.ref_cad_dir.is_dir(), (
        f"Reference CAD directory not found ({ctx.ref_cad_dir}); "
        "set ZOE_REF_CAD_DIR if needed."
    )
    path = ctx.ref_cad_dir / filename
    assert path.is_file(), f"Missing reference CAD STL: {path}"
    return path


def _parse_stl_raw(
    raw: bytes,
) -> tuple[bytes, int, list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]], list[tuple[float, float, float]]]:
    if len(raw) < 84:
        raise AssertionError(f"Binary STL shorter than 84 bytes: {len(raw)}")
    header = raw[:80]
    ntri = struct.unpack_from("<I", raw, 80)[0]
    expected = 84 + 50 * ntri
    if len(raw) != expected:
        raise AssertionError(f"Binary STL size {len(raw)} != expected {expected} for {ntri} tris")

    tris: list[
        tuple[
            tuple[float, float, float],
            tuple[float, float, float],
            tuple[float, float, float],
        ]
    ] = []
    normals: list[tuple[float, float, float]] = []
    unpack = struct.unpack_from
    offset = 84
    for _ in range(ntri):
        vals = unpack("<12fH", raw, offset)
        offset += 50
        for x in vals[:12]:
            if not math.isfinite(x):
                raise AssertionError("Non-finite float encountered in binary STL")
        normals.append((vals[0], vals[1], vals[2]))
        tris.append(
            (
                (vals[3], vals[4], vals[5]),
                (vals[6], vals[7], vals[8]),
                (vals[9], vals[10], vals[11]),
            )
        )
    return header, ntri, tris, normals


@lru_cache(maxsize=16)
def _load_stl_cached(resolved_path: str, mtime_ns: int, size: int) -> tuple[
    bytes,
    int,
    tuple[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]], ...],
    tuple[tuple[float, float, float], ...],
    tuple[Any, ...],
]:
    raw = Path(resolved_path).read_bytes()
    header, ntri, tris, normals = _parse_stl_raw(raw)
    ray_tris = _compile_z_ray_triangles(tris)
    return header, ntri, tuple(tris), tuple(normals), ray_tris


def _load_stl(path: Path) -> tuple[
    bytes,
    int,
    tuple[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]], ...],
    tuple[tuple[float, float, float], ...],
    tuple[Any, ...],
]:
    st = path.stat()
    return _load_stl_cached(str(path.resolve()), st.st_mtime_ns, st.st_size)


def _compile_z_ray_triangles(
    tris: list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]
    | tuple[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]], ...],
) -> tuple[Any, ...]:
    compiled: list[Any] = []
    for v0, v1, v2 in tris:
        e1x = v1[0] - v0[0]
        e1y = v1[1] - v0[1]
        e2x = v2[0] - v0[0]
        e2y = v2[1] - v0[1]
        nz = e1x * e2y - e1y * e2x
        if abs(nz) <= 1e-12:
            continue
        xmin = min(v0[0], v1[0], v2[0])
        xmax = max(v0[0], v1[0], v2[0])
        ymin = min(v0[1], v1[1], v2[1])
        ymax = max(v0[1], v1[1], v2[1])
        zmax = max(v0[2], v1[2], v2[2])
        compiled.append(
            (
                xmin,
                xmax,
                ymin,
                ymax,
                zmax,
                v0[0],
                v0[1],
                v0[2],
                e1x,
                e1y,
                v1[2] - v0[2],
                e2x,
                e2y,
                v2[2] - v0[2],
                nz,
                1.0 / nz,
                1 if nz > 0.0 else -1,
            )
        )
    return tuple(compiled)


def _point_inside_mesh(
    ray_tris: tuple[Any, ...],
    px: float,
    py: float,
    pz: float,
) -> bool:
    """Pure-stdlib Moller-Trumbore +Z ray signed-winding inside-mesh test."""
    qx = px + 1.37e-5
    qy = py + 2.19e-5
    winding = 0
    for (
        xmin,
        xmax,
        ymin,
        ymax,
        zmax,
        v0x,
        v0y,
        v0z,
        e1x,
        e1y,
        e1z,
        e2x,
        e2y,
        e2z,
        _nz,
        inv_nz,
        sign,
    ) in ray_tris:
        if zmax <= pz or qx < xmin or qx > xmax or qy < ymin or qy > ymax:
            continue
        tx = qx - v0x
        ty = qy - v0y
        u = (tx * e2y - ty * e2x) * inv_nz
        if u < 0.0 or u > 1.0:
            continue
        v = (ty * e1x - tx * e1y) * inv_nz
        if v < 0.0 or (u + v) > 1.0:
            continue
        tz = pz - v0z
        # t = (T . (e1 x e2)) / (-nz)
        nx_raw = e1y * e2z - e1z * e2y
        ny_raw = e1z * e2x - e1x * e2z
        t = -(tx * nx_raw + ty * ny_raw + tz * _nz) * inv_nz
        if t > 1e-7:
            winding += sign
    return winding > 0


def _unique_vertices(
    tris: tuple[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]], ...],
) -> list[tuple[float, float, float]]:
    seen: set[tuple[int, int, int]] = set()
    verts: list[tuple[float, float, float]] = []
    for v0, v1, v2 in tris:
        for vx, vy, vz in (v0, v1, v2):
            key = (round(vx * 1e4), round(vy * 1e4), round(vz * 1e4))
            if key not in seen:
                seen.add(key)
                verts.append((vx, vy, vz))
    return verts


def _measure_ref_02(path: Path) -> dict[str, Any]:
    info = verify_binary_stl(path)
    assert info["watertight"], f"Reference 02 STL not watertight: {info}"
    _hdr, _ntri, _tris, _norms, ray_tris = _load_stl(path)
    z_top = info["bbox_max"][2]

    # Probe floor height at r=26.0, deg=20 (inside undercut chamber above floor)
    z_floor = 0.0
    ang20 = math.radians(20.0)
    px20, py20 = 26.0 * math.cos(ang20), 26.0 * math.sin(ang20)
    for zi in range(1, int(z_top * 20)):
        z = zi * 0.05
        if not _point_inside_mesh(ray_tris, px20, py20, z):
            z_floor = z
            break

    # Probe neck bore radius at z = max(0.5, z_floor * 0.5)
    z_neck_probe = max(0.5, z_floor * 0.5)
    r_neck_bore = 0.0
    for ri in range(1800, 2600):
        r = ri * 0.01
        if _point_inside_mesh(ray_tris, r, 0.0, z_neck_probe):
            r_neck_bore = r
            break

    # Probe undercut chamber radius at z = z_floor + 3.0
    z_ch_probe = z_floor + 3.0
    r_chamber = 0.0
    for ri in range(2400, 3200):
        r = ri * 0.01
        if _point_inside_mesh(ray_tris, r, 0.0, z_ch_probe):
            r_chamber = r
            break

    # Scan 0..359 deg at r=26.0, z=11.5 to map open entry bays vs locking ledges
    z_ledge_probe = z_top - 3.0
    bay_angles: list[int] = []
    ledge_angles: list[int] = []
    for deg in range(360):
        rad = math.radians(deg)
        inside = _point_inside_mesh(ray_tris, 26.0 * math.cos(rad), 26.0 * math.sin(rad), z_ledge_probe)
        if inside:
            ledge_angles.append(deg)
        else:
            bay_angles.append(deg)

    # Extract 120-deg periodic sector open-bay & ledge intervals
    mod_open = sorted({d % 120 for d in bay_angles})
    mod_locked = sorted({d % 120 for d in ledge_angles})

    return {
        "info": info,
        "ray_tris": ray_tris,
        "z_top": z_top,
        "z_floor": z_floor,
        "r_neck_bore": r_neck_bore,
        "r_chamber": r_chamber,
        "mod_open": mod_open,
        "mod_locked": mod_locked,
    }


def _measure_ref_07(path: Path) -> dict[str, Any]:
    info = verify_binary_stl(path)
    assert info["watertight"], f"Reference 07 STL not watertight: {info}"
    _hdr, _ntri, _tris, _norms, ray_tris = _load_stl(path)

    # Measure coaxial central bore around z=7.0
    r_bore = 0.0
    for ri in range(700, 1200):
        r = ri * 0.01
        if _point_inside_mesh(ray_tris, r, 0.0, 7.0):
            r_bore = r
            break

    # Measure central pedestal deck height at (25.0, 0.0)
    z_deck = 0.0
    for zi in range(80, 200):
        z = zi * 0.1
        if _point_inside_mesh(ray_tris, 25.0, 0.0, z):
            z_deck = z

    # Measure mast yoke keep-out along -Y at z = z_deck + 5.0
    y_mast_yoke = info["bbox_min"][1]
    for yi in range(-630, -300):
        y = yi * 0.1
        if _point_inside_mesh(ray_tris, 0.0, y, z_deck + 5.0):
            y_mast_yoke = y

    return {
        "info": info,
        "ray_tris": ray_tris,
        "r_bore": r_bore,
        "z_deck": z_deck,
        "y_mast_yoke": y_mast_yoke,
    }


def _measure_part_bayonet_and_verts(path: Path) -> dict[str, Any]:
    info = verify_binary_stl(path)
    _hdr, _ntri, tris, _norms, _ray = _load_stl(path)
    verts = _unique_vertices(tris)

    max_r = max(math.hypot(x, y) for x, y, _z in verts)

    # Flange bottom: lowest z with r >= 34.0
    flange_zs = [z for x, y, z in verts if math.hypot(x, y) >= 34.0 and z < 20.0]
    assert flange_zs, f"No 72mm bayonet flange vertices found in {path.name}"
    z_flange_bot = min(flange_zs)

    # Flange outer radius in exposed flange band [z_flange_bot, z_flange_bot + 2.9]
    flange_rs = [
        math.hypot(x, y)
        for x, y, z in verts
        if z_flange_bot - 0.05 <= z <= z_flange_bot + 2.9 and math.hypot(x, y) >= 30.0
    ]
    r_flange_max = max(flange_rs)

    # Neck radius below flange excluding lugs (find modal/max neck radius in z in [0.1, z_flange_bot - 0.2] where r <= 23.5)
    neck_band_rs = [
        math.hypot(x, y)
        for x, y, z in verts
        if 0.1 <= z <= z_flange_bot - 0.2 and 18.0 <= math.hypot(x, y) <= 23.5
    ]
    assert neck_band_rs, f"No bayonet neck vertices found in {path.name}"
    r_neck_max = max(neck_band_rs)

    # Coaxial bore inner radius in bayonet region
    bore_rs = [
        math.hypot(x, y)
        for x, y, z in verts
        if 0.1 <= z <= z_flange_bot + 3.0 and math.hypot(x, y) < 15.0
    ]
    assert bore_rs, f"No coaxial bore vertices found in {path.name}"
    r_bore_min = min(bore_rs)

    # Helical lugs: r > 24.0, z < z_flange_bot - 0.2
    lug_verts = [
        (x, y, z)
        for x, y, z in verts
        if z < z_flange_bot - 0.2 and math.hypot(x, y) > 24.0
    ]
    assert lug_verts, f"No helical bayonet lug vertices found in {path.name}"
    r_lug_max = max(math.hypot(x, y) for x, y, _z in lug_verts)

    # Cluster lug angles to verify 3x ~120-deg spacing
    lug_angles = sorted((math.degrees(math.atan2(y, x)) % 360.0) for x, y, _z in lug_verts)
    clusters: list[list[float]] = []
    for ang in lug_angles:
        if not clusters or (ang - clusters[-1][-1]) > 25.0:
            clusters.append([ang])
        else:
            clusters[-1].append(ang)
    if len(clusters) > 1 and (360.0 - clusters[-1][-1] + clusters[0][0]) <= 25.0:
        clusters[0] = [a - 360.0 for a in clusters[-1]] + clusters[0]
        clusters.pop()

    bay_verts = [
        (x, y, z)
        for x, y, z in verts
        if z < z_flange_bot - 0.05 and math.hypot(x, y) > r_bore_min + 0.1
    ]
    body_verts = [
        (x, y, z)
        for x, y, z in verts
        if z >= z_flange_bot + 2.9
    ]

    return {
        "info": info,
        "verts": verts,
        "max_r": max_r,
        "z_flange_bot": z_flange_bot,
        "r_flange_max": r_flange_max,
        "r_neck_max": r_neck_max,
        "r_bore_min": r_bore_min,
        "r_lug_max": r_lug_max,
        "lug_clusters": clusters,
        "lug_verts": lug_verts,
        "bay_verts": bay_verts,
        "body_verts": body_verts,
    }


def _rotate_translate_collision_count(
    ray_tris: tuple[Any, ...],
    pts: list[tuple[float, float, float]],
    rot_deg: float,
    dz: float,
) -> int:
    rad = math.radians(rot_deg)
    c = math.cos(rad)
    s = math.sin(rad)
    hits = 0
    for x, y, z in pts:
        rx = x * c - y * s
        ry = x * s + y * c
        if _point_inside_mesh(ray_tris, rx, ry, z + dz):
            hits += 1
    return hits


def _compute_entry_rotation_deg(ref02: dict[str, Any], part: dict[str, Any]) -> float:
    """Derive open-bay insertion rotation directly from measured 02 open bay & part lug cluster."""
    mod_open = ref02["mod_open"]
    assert mod_open, "No open entry bay detected in 02 receiver"
    # Find contiguous open arc modulo 120
    runs: list[list[int]] = []
    for d in mod_open:
        if not runs or d - runs[-1][-1] > 1:
            runs.append([d])
        else:
            runs[-1].append(d)
    if len(runs) > 1 and (120 - runs[-1][-1] + runs[0][0]) <= 1:
        runs[0] = [a - 120 for a in runs[-1]] + runs[0]
        runs.pop()
    main_bay = max(runs, key=len)
    bay_center = 0.5 * (main_bay[0] + main_bay[-1])

    # First lug cluster center modulo 120
    c0 = part["lug_clusters"][0]
    lug_center = 0.5 * (min(c0) + max(c0))
    return (bay_center - lug_center) % 120.0


def _decode_png_rgb_scanlines(raw: bytes) -> tuple[int, int, bytearray]:
    """Pure-stdlib PNG IDAT zlib decompression and filter (0..4) reconstruction."""
    info = parse_png_info(raw)
    assert info["color_type"] == 2 and info["bit_depth"] == 8 and info["interlace"] == 0, (
        f"Expected 8-bit non-interlaced RGB PNG, got {info}"
    )
    width = info["width"]
    height = info["height"]

    pos = 8
    idat_parts: list[bytes] = []
    while pos < len(raw):
        length = struct.unpack_from(">I", raw, pos)[0]
        ctype = raw[pos + 4 : pos + 8]
        if ctype == b"IDAT":
            idat_parts.append(raw[pos + 8 : pos + 8 + length])
        elif ctype == b"IEND":
            break
        pos += 12 + length

    decompressed = zlib.decompress(b"".join(idat_parts))
    row_len = width * 3
    stride = 1 + row_len
    pixels = bytearray(height * row_len)
    bpp = 3

    for row in range(height):
        src_off = row * stride
        dst_off = row * row_len
        ftype = decompressed[src_off]
        src_row = decompressed[src_off + 1 : src_off + stride]
        if ftype == 0:
            pixels[dst_off : dst_off + row_len] = src_row
        elif ftype == 1:
            for x in range(row_len):
                a = pixels[dst_off + x - bpp] if x >= bpp else 0
                pixels[dst_off + x] = (src_row[x] + a) & 0xFF
        elif ftype == 2:
            if row == 0:
                pixels[dst_off : dst_off + row_len] = src_row
            else:
                prev_off = dst_off - row_len
                for x in range(row_len):
                    pixels[dst_off + x] = (src_row[x] + pixels[prev_off + x]) & 0xFF
        elif ftype == 3:
            prev_off = dst_off - row_len
            for x in range(row_len):
                a = pixels[dst_off + x - bpp] if x >= bpp else 0
                b = pixels[prev_off + x] if row > 0 else 0
                pixels[dst_off + x] = (src_row[x] + ((a + b) >> 1)) & 0xFF
        elif ftype == 4:
            prev_off = dst_off - row_len
            for x in range(row_len):
                a = pixels[dst_off + x - bpp] if x >= bpp else 0
                b = pixels[prev_off + x] if row > 0 else 0
                c = pixels[prev_off + x - bpp] if (row > 0 and x >= bpp) else 0
                p = a + b - c
                pa = abs(p - a)
                pb = abs(p - b)
                pc = abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                pixels[dst_off + x] = (src_row[x] + pr) & 0xFF
        else:
            raise AssertionError(f"Unsupported PNG filter byte {ftype} at row {row}")

    return width, height, pixels


# ---------------------------------------------------------------------------
# Feature E6: R2 Snap-On CAD Parts 14-16 & 1:1 Twist-Lock Mating
# Tier 1 Tests (6)
# ---------------------------------------------------------------------------


@register_test(1, "E6", "Parts 14-16 STL/SCAD and generator exist, non-empty & <50MB")
def test_t1_e6_parts_14_15_16_exist_and_under_50mb(ctx: RunContext) -> None:
    _require_cad_file(ctx, "hardware/cad/generate_snap_on_pack.py")
    for _pid, stl_name, scad_name, _mod in CAD_PART_SPECS:
        stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{stl_name}")
        scad_path = _require_cad_file(ctx, f"hardware/cad/{scad_name}")
        stl_sz = stl_path.stat().st_size
        scad_sz = scad_path.stat().st_size
        assert 84 < stl_sz < MAX_GITHUB_FILE_BYTES, f"Invalid STL size for {stl_name}: {stl_sz}"
        assert 100 < scad_sz < MAX_GITHUB_FILE_BYTES, f"Invalid SCAD size for {scad_name}: {scad_sz}"


@register_test(1, "E6", "Part 14 Solar/LiFePO4 Battery Puck STL is watertight with +volume")
def test_t1_e6_part14_solar_puck_watertight_stl(ctx: RunContext) -> None:
    stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{CAD_PART_SPECS[0][1]}")
    info = verify_binary_stl(stl_path)
    assert info["watertight"], f"Part 14 STL not watertight: {info}"
    assert info["open_edges"] == 0
    assert info["non_manifold_edges"] == 0
    assert info["degenerate_tris"] == 0
    assert info["signed_volume_cm3"] > 30.0
    assert abs(info["bbox_min"][2]) < 1e-4
    assert info["bbox_max"][2] > 30.0


@register_test(1, "E6", "Part 15 Rotary Macro-Dial Pod STL is watertight with +volume")
def test_t1_e6_part15_rotary_dial_watertight_stl(ctx: RunContext) -> None:
    stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{CAD_PART_SPECS[1][1]}")
    info = verify_binary_stl(stl_path)
    assert info["watertight"], f"Part 15 STL not watertight: {info}"
    assert info["open_edges"] == 0
    assert info["non_manifold_edges"] == 0
    assert info["degenerate_tris"] == 0
    assert info["signed_volume_cm3"] > 30.0
    assert abs(info["bbox_min"][2]) < 1e-4
    assert info["bbox_max"][2] > 35.0


@register_test(1, "E6", "Part 16 Comms/SDR Antenna Pod STL is watertight with +volume")
def test_t1_e6_part16_comms_sdr_watertight_stl(ctx: RunContext) -> None:
    stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{CAD_PART_SPECS[2][1]}")
    info = verify_binary_stl(stl_path)
    assert info["watertight"], f"Part 16 STL not watertight: {info}"
    assert info["open_edges"] == 0
    assert info["non_manifold_edges"] == 0
    assert info["degenerate_tris"] == 0
    assert info["signed_volume_cm3"] > 30.0
    assert abs(info["bbox_min"][2]) < 1e-4
    assert info["bbox_max"][2] > 45.0


@register_test(1, "E6", "Parts 14-16 parametric SCAD sources define 72mm bayonet & $fn=64")
def test_t1_e6_scad_parametric_bayonet_tokens(ctx: RunContext) -> None:
    required_tokens = (
        "$fn = 64",
        "bayonet_flange_r",
        "bayonet_neck_r",
        "bayonet_cable_bore_r",
        "bayonet_lug_r_in",
        "bayonet_lug_r_out",
        "bayonet_lug_arc_deg",
        "bayonet_lug_thick",
        "bayonet_lug_lead",
        "module helical_bayonet_lug",
        "module twistlock_bayonet_minus_z",
    )
    home_str = str(Path.home())
    for _pid, _stl_name, scad_name, part_mod in CAD_PART_SPECS:
        scad_path = _require_cad_file(ctx, f"hardware/cad/{scad_name}")
        text = scad_path.read_text(encoding="utf-8")
        assert home_str not in text and not HOME_LEAK_RE.search(text), f"Home leak in {scad_name}"
        for tok in required_tokens:
            assert tok in text, f"Missing {tok!r} in {scad_name}"
        assert f"module {part_mod}" in text, f"Missing module {part_mod} in {scad_name}"


@register_test(1, "E6", "Direct STL measurement confirms 1:1 bayonet dims vs ref 02 & 07")
def test_t1_e6_direct_stl_bayonet_geometry_matches_ref_02_and_07(ctx: RunContext) -> None:
    ref02 = _measure_ref_02(_require_ref_stl(ctx, REF_02_STL))
    ref07 = _measure_ref_07(_require_ref_stl(ctx, REF_07_STL))

    assert 46.0 <= ref02["r_neck_bore"] * 2.0 <= 47.5, f"Unexpected 02 neck bore: {ref02['r_neck_bore']*2}"
    assert 56.5 <= ref02["r_chamber"] * 2.0 <= 58.0, f"Unexpected 02 chamber ID: {ref02['r_chamber']*2}"
    assert 2.0 <= ref02["z_floor"] <= 4.0, f"Unexpected 02 floor height: {ref02['z_floor']}"
    assert len(ref02["mod_open"]) >= 45 and len(ref02["mod_locked"]) >= 45
    assert ref07["r_bore"] * 2.0 >= 18.0, f"Unexpected 07 coaxial bore: {ref07['r_bore']*2}"

    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        part = _measure_part_bayonet_and_verts(_require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        flange_od = part["r_flange_max"] * 2.0
        assert 71.8 <= flange_od <= 73.5, f"{stl_name} flange OD out of 72mm range: {flange_od}"
        neck_clearance = ref02["r_neck_bore"] - part["r_neck_max"]
        assert 0.10 <= neck_clearance <= 1.20, f"{stl_name} neck radial clearance invalid: {neck_clearance}"
        lug_clearance = ref02["r_chamber"] - part["r_lug_max"]
        assert 0.10 <= lug_clearance <= 1.20, f"{stl_name} lug radial clearance invalid: {lug_clearance}"
        assert part["r_bore_min"] >= 8.95, f"{stl_name} coaxial bore < 18mm ID: {part['r_bore_min']*2}"
        assert ref07["r_bore"] >= part["r_bore_min"], (
            f"{stl_name} bore ({part['r_bore_min']*2}) exceeds 07 bore ({ref07['r_bore']*2})"
        )
        assert len(part["lug_clusters"]) == 3, f"{stl_name} expected 3 bayonet lugs, found {len(part['lug_clusters'])}"
        centers = sorted((sum(c) / len(c)) % 360.0 for c in part["lug_clusters"])
        spacings = [
            (centers[(i + 1) % 3] - centers[i]) % 360.0
            for i in range(3)
        ]
        for sp in spacings:
            assert 115.0 <= sp <= 125.0, f"{stl_name} lug angular spacing != 120 deg: {spacings}"


# ---------------------------------------------------------------------------
# Feature E6 Tier 2 Boundary & 1:1 Kinematic Mating Tests (6)
# ---------------------------------------------------------------------------


@register_test(2, "E6", "Boundary: Parts 14-16 binary STL header, exact bytes & finite floats")
def test_t2_e6_boundary_stl_header_byte_len_and_finite(ctx: RunContext) -> None:
    sigs: set[tuple[int, float]] = set()
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        path = _require_cad_file(ctx, f"hardware/cad/stl/{stl_name}")
        hdr, ntri, tris, _norms, _ray = _load_stl(path)
        hdr_text = hdr.decode("ascii", errors="strict").strip()
        assert hdr_text, f"Blank ASCII header in {stl_name}"
        assert len(tris) == ntri >= 1000
        assert path.stat().st_size == 84 + 50 * ntri
        info = verify_binary_stl(path)
        sigs.add((ntri, info["signed_volume_cm3"]))
    assert len(sigs) == 3, f"Expected 3 distinct CAD meshes, got {sigs}"


@register_test(2, "E6", "Boundary: Parts 14-16 radial envelope <=40.05mm & clears 07 mast yoke")
def test_t2_e6_boundary_radial_envelope_and_mast_keepout(ctx: RunContext) -> None:
    ref07 = _measure_ref_07(_require_ref_stl(ctx, REF_07_STL))
    mast_keepout_r = abs(ref07["y_mast_yoke"])
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        part = _measure_part_bayonet_and_verts(_require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        assert part["max_r"] <= 40.05, f"{stl_name} max_r {part['max_r']} exceeds 40.05mm"
        clearance = mast_keepout_r - part["max_r"]
        assert clearance >= 2.0, (
            f"{stl_name} mast yoke radial clearance {clearance:.2f}mm < 2.0mm "
            f"(mast={mast_keepout_r:.2f}, max_r={part['max_r']:.2f})"
        )


@register_test(2, "E6", "Mating: Parts 14-16 drop-in entry bay has zero hits against ref 02")
def test_t2_e6_mating_entry_drop_in_vs_ref_02(ctx: RunContext) -> None:
    ref02 = _measure_ref_02(_require_ref_stl(ctx, REF_02_STL))
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        part = _measure_part_bayonet_and_verts(_require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        dz_seated = ref02["z_top"] - part["z_flange_bot"]
        assert dz_seated > ref02["z_floor"], (
            f"{stl_name} neck hits 02 floor: dz_seated={dz_seated}, z_floor={ref02['z_floor']}"
        )
        rot_entry = _compute_entry_rotation_deg(ref02, part)
        for z_extra in (0.0, 4.0, 8.0):
            hits = _rotate_translate_collision_count(
                ref02["ray_tris"], part["bay_verts"], rot_entry, dz_seated + z_extra
            )
            assert hits == 0, (
                f"{stl_name} collided during entry at rot={rot_entry:.1f}, "
                f"dz={dz_seated + z_extra:.2f}: {hits} hits"
            )


@register_test(2, "E6", "Mating: Parts 14-16 seated twist sweep has zero hits against ref 02")
def test_t2_e6_mating_twist_sweep_vs_ref_02(ctx: RunContext) -> None:
    ref02 = _measure_ref_02(_require_ref_stl(ctx, REF_02_STL))
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        part = _measure_part_bayonet_and_verts(_require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        dz_seated = ref02["z_top"] - part["z_flange_bot"]
        rot_entry = _compute_entry_rotation_deg(ref02, part)
        for delta in (0.0, 6.0, 15.0, 30.0, 45.0, 54.0, 60.0, 66.0):
            ang = rot_entry + delta
            hits = _rotate_translate_collision_count(
                ref02["ray_tris"], part["bay_verts"], ang, dz_seated
            )
            assert hits == 0, (
                f"{stl_name} collided during seated twist at rot={ang:.1f}deg: {hits} hits"
            )


@register_test(2, "E6", "Mating: Parts 14-16 locked axial pull-out engages ref 02 locking ledges")
def test_t2_e6_mating_axial_pullout_retention_vs_ref_02(ctx: RunContext) -> None:
    ref02 = _measure_ref_02(_require_ref_stl(ctx, REF_02_STL))
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        part = _measure_part_bayonet_and_verts(_require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        dz_seated = ref02["z_top"] - part["z_flange_bot"]
        rot_entry = _compute_entry_rotation_deg(ref02, part)
        total_retention_hits = 0
        for delta in (50.0, 58.0):
            for pull in (6.5, 7.5):
                total_retention_hits += _rotate_translate_collision_count(
                    ref02["ray_tris"], part["lug_verts"], rot_entry + delta, dz_seated + pull
                )
        assert total_retention_hits > 0, (
            f"{stl_name} failed pull-out retention against 02 locking ledges (0 hits)"
        )


@register_test(2, "E6", "Mating: Parts 14-16 360-deg upper body sweep clears ref 07 cradle")
def test_t2_e6_mating_360_upper_body_clearance_vs_ref_07(ctx: RunContext) -> None:
    ref02 = _measure_ref_02(_require_ref_stl(ctx, REF_02_STL))
    ref07 = _measure_ref_07(_require_ref_stl(ctx, REF_07_STL))
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        part = _measure_part_bayonet_and_verts(_require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        dz_07 = ref07["z_deck"] + (ref02["z_top"] - part["z_flange_bot"])
        sample_body = part["body_verts"][::5]
        assert len(sample_body) >= 100
        for rot in range(0, 360, 45):
            hits = _rotate_translate_collision_count(ref07["ray_tris"], sample_body, float(rot), dz_07)
            assert hits == 0, f"{stl_name} upper body hit 07 cradle at rot={rot}deg: {hits} hits"


# ---------------------------------------------------------------------------
# Feature E7: R2 CAD Support Artifacts (Blueprint PNG, Manifest, Print Guide)
# Tier 1 Tests (5)
# ---------------------------------------------------------------------------


@register_test(1, "E7", "CAD support artifacts and 3D viewer exist, non-empty & <50MB")
def test_t1_e7_support_artifacts_present(ctx: RunContext) -> None:
    for rel in (
        "hardware/cad/addon_blueprint_preview.png",
        "hardware/cad/manifest.json",
        "hardware/cad/ADDON_PRINT_GUIDE.txt",
        "cad_viewer.html",
    ):
        p = _require_cad_file(ctx, rel)
        sz = p.stat().st_size
        assert 0 < sz < MAX_GITHUB_FILE_BYTES, f"Invalid size for {rel}: {sz}"


@register_test(1, "E7", "Blueprint preview PNG has valid chunks, >=800x600 & 8-bit RGB")
def test_t1_e7_blueprint_png_valid_and_sized(ctx: RunContext) -> None:
    png_path = _require_cad_file(ctx, "hardware/cad/addon_blueprint_preview.png")
    info = parse_png_info(png_path.read_bytes())
    assert info["valid"] is True
    assert info["width"] >= 800 and info["height"] >= 600, f"Unexpected blueprint dimensions: {info}"
    assert info["bit_depth"] == 8 and info["color_type"] == 2
    assert info["chunks"][0] == "IHDR" and info["chunks"][-1] == "IEND"
    assert "IDAT" in info["chunks"]


@register_test(1, "E7", "Blueprint preview PNG decoded scanlines show dark-navy aesthetic & wireframe colors")
def test_t1_e7_blueprint_png_dark_navy_aesthetic_and_contrast(ctx: RunContext) -> None:
    png_path = _require_cad_file(ctx, "hardware/cad/addon_blueprint_preview.png")
    width, height, pixels = _decode_png_rgb_scanlines(png_path.read_bytes())
    total_px = width * height
    # Stride sampling by 3 px keeps runtime fast while accurately covering full frame
    navy_px = 0
    sampled = 0
    unique_colors: set[tuple[int, int, int]] = set()
    for i in range(0, len(pixels), 9):
        r = pixels[i]
        g = pixels[i + 1]
        b = pixels[i + 2]
        sampled += 1
        if len(unique_colors) < 500:
            unique_colors.add((r, g, b))
        if b > r and b >= g and r < 40 and g < 60 and b < 90:
            navy_px += 1
    navy_ratio = navy_px / max(1, sampled)
    assert navy_ratio > 0.50, f"Blueprint dark-navy ratio {navy_ratio:.3f} <= 0.50 (total_px={total_px})"
    assert len(unique_colors) > 100, f"Blueprint lacks multi-color wireframe contrast: {len(unique_colors)}"


@register_test(1, "E7", "hardware/cad/manifest.json schema, twistlock_spec & epistemic keys valid")
def test_t1_e7_manifest_json_schema_and_epistemic(ctx: RunContext) -> None:
    manifest_path = _require_cad_file(ctx, "hardware/cad/manifest.json")
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    check_epistemic_keys(doc)
    assert doc.get("kit_part") == 4
    assert doc.get("scale_mode") == "1:1 functional"

    spec = doc.get("twistlock_spec")
    assert isinstance(spec, dict)
    assert spec.get("flange_od_mm") == 72.0
    assert spec.get("neck_od_mm") == 46.0
    assert spec.get("bore_id_mm") == 18.0
    assert spec.get("lug_count") == 3
    assert spec.get("lug_r_out_mm") == 28.2

    tols = doc.get("mating_tolerances_mm")
    assert isinstance(tols, dict) and len(tols) >= 6

    parts = doc.get("parts")
    assert isinstance(parts, list) and len(parts) == 3
    ids = [p.get("part_id") for p in parts]
    assert ids == ["14", "15", "16"]
    expected_files = [s[1] for s in CAD_PART_SPECS]
    assert [p.get("file") for p in parts] == expected_files
    for part in parts:
        check_epistemic_keys(part)
        assert part.get("scale_mode") == "1:1 functional"


@register_test(1, "E7", "ADDON_PRINT_GUIDE.txt covers Parts 14-16, twistlock orientation, slicer & BOM")
def test_t1_e7_print_guide_txt_specs_and_bom(ctx: RunContext) -> None:
    guide_path = _require_cad_file(ctx, "hardware/cad/ADDON_PRINT_GUIDE.txt")
    text = guide_path.read_text(encoding="utf-8")
    assert not HOME_LEAK_RE.search(text)
    for required in (
        "72.0 mm",
        "46.0 mm",
        "18.0 mm",
        "45 deg",
        "PETG-CF",
        "PA12",
        "0.16 mm",
        "4 walls",
        "35% Gyroid",
        "z = 0",
        "Tree supports touching buildplate ONLY",
        "18650",
        "EC11",
        "RTL-SDR",
        "SMA",
    ):
        assert required in text, f"Missing expected print guide guidance: {required!r}"
    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        assert stl_name in text, f"Missing {stl_name} in ADDON_PRINT_GUIDE.txt"


# ---------------------------------------------------------------------------
# Feature E7 Tier 2 Boundary Tests (5)
# ---------------------------------------------------------------------------


@register_test(2, "E7", "Boundary: zero .md files and zero home-dir leaks in hardware/cad")
def test_t2_e7_boundary_zero_md_and_zero_home_leaks_in_cad_dir(ctx: RunContext) -> None:
    cad_dir = ctx.target_dir / "hardware" / "cad"
    assert cad_dir.is_dir()
    home_str = str(Path.home())
    md_files = [p for p in cad_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".md"]
    assert not md_files, f"Forbidden .md files in hardware/cad: {md_files}"
    for p in cad_dir.rglob("*"):
        if p.is_file() and p.suffix.lower() in {".json", ".txt", ".scad", ".py"}:
            txt = p.read_text(encoding="utf-8", errors="replace")
            assert home_str not in txt and not HOME_LEAK_RE.search(txt), f"Home leak in {p}"


@register_test(2, "E7", "Boundary: manifest mating_tolerances_mm strictly positive & max_radius<=40mm")
def test_t2_e7_boundary_manifest_tolerances_positive_and_bounded(ctx: RunContext) -> None:
    doc = json.loads(_require_cad_file(ctx, "hardware/cad/manifest.json").read_text(encoding="utf-8"))
    for k, v in doc["mating_tolerances_mm"].items():
        assert isinstance(v, (int, float)) and v > 0.0, f"Tolerance {k} must be > 0, got {v}"
    assert doc["mating_tolerances_mm"]["cradle_07_radial_envelope_max_mm"] <= 40.0
    for part in doc["parts"]:
        assert 0.0 < part["max_radius_mm"] <= 40.0
        bmin, bmax, dims = part["bbox_min"], part["bbox_max"], part["dims_mm"]
        for ax in range(3):
            assert abs((bmax[ax] - bmin[ax]) - dims[ax]) < 1e-3


@register_test(2, "E7", "Boundary: manifest bytes, triangle count formula & SCAD file presence")
def test_t2_e7_boundary_manifest_part_bytes_and_tri_formula(ctx: RunContext) -> None:
    doc = json.loads(_require_cad_file(ctx, "hardware/cad/manifest.json").read_text(encoding="utf-8"))
    for part in doc["parts"]:
        stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{part['file']}")
        _require_cad_file(ctx, f"hardware/cad/{part['scad_source']}")
        actual_bytes = stl_path.stat().st_size
        assert part["bytes"] == actual_bytes
        assert part["triangles"] == (actual_bytes - 84) // 50
        assert part["watertight"] is True
        assert part["open_edges"] == 0
        assert part["non_manifold_edges"] == 0
        assert part["degenerate_tris"] == 0
        assert part["signed_volume_cm3"] > 0.0


@register_test(2, "E7", "Boundary: blueprint PNG unfiltered scanlines have bright accents & row variance")
def test_t2_e7_boundary_blueprint_png_unfiltered_rows_and_accents(ctx: RunContext) -> None:
    png_path = _require_cad_file(ctx, "hardware/cad/addon_blueprint_preview.png")
    width, height, pixels = _decode_png_rgb_scanlines(png_path.read_bytes())
    assert len(pixels) == width * height * 3

    bright_accents = 0
    row_luma_sums: list[int] = []
    row_len = width * 3
    for r_idx in (height // 6, height // 2, (5 * height) // 6):
        off = r_idx * row_len
        row_luma_sums.append(sum(pixels[off : off + row_len]))
    assert len(set(row_luma_sums)) >= 2, f"Sampled PNG rows unexpectedly identical: {row_luma_sums}"

    for i in range(0, len(pixels), 12):
        r, g, b = pixels[i], pixels[i + 1], pixels[i + 2]
        if max(r, g, b) >= 150:
            bright_accents += 1
    assert bright_accents > 100, f"Too few bright wireframe/label pixels: {bright_accents}"


@register_test(2, "E7", "Boundary: print guide stats match manifest & cad_viewer.html references pack")
def test_t2_e7_boundary_print_guide_matches_manifest_and_viewer_refs(ctx: RunContext) -> None:
    doc = json.loads(_require_cad_file(ctx, "hardware/cad/manifest.json").read_text(encoding="utf-8"))
    guide = _require_cad_file(ctx, "hardware/cad/ADDON_PRINT_GUIDE.txt").read_text(encoding="utf-8")
    for part in doc["parts"]:
        assert str(part["triangles"]) in guide, f"Triangle count {part['triangles']} missing in print guide"
        assert f"{part['signed_volume_cm3']:.2f}" in guide, (
            f"Volume {part['signed_volume_cm3']:.2f} missing in print guide"
        )
    viewer = _require_cad_file(ctx, "cad_viewer.html").read_text(encoding="utf-8")
    assert "manifest.json" in viewer
    for part in doc["parts"]:
        assert part["file"] in viewer, f"cad_viewer.html missing reference to {part['file']}"


# ---------------------------------------------------------------------------
# Feature E12: R7 Biomimetics 5-Structure STL Coupons (Geometry Verification)
# Tier 1 Tests (5) — unique test_t1_e12_stl_* names
# ---------------------------------------------------------------------------


def _assert_bio_specimen_stl(mod: Any, query_name: str, expected_canon: str) -> dict[str, Any]:
    res = mod.generate_specimen(query_name)
    assert res["structure"] == expected_canon
    stl_bytes = res["stl_bytes"]
    info = verify_binary_stl(stl_bytes)
    assert info["watertight"] is True, f"{expected_canon} STL not watertight: {info}"
    assert info["open_edges"] == 0
    assert info["non_manifold_edges"] == 0
    assert info["degenerate_tris"] == 0
    assert info["signed_volume_cm3"] > 0.0
    rep = res["mesh_report"]
    assert rep["triangles"] == info["triangles"]
    assert abs(rep["signed_volume_cm3"] - info["signed_volume_cm3"]) < 1e-3
    check_epistemic_keys(res["metadata"])
    return info


@register_test(1, "E12", "Biomimetics Nautilus STL coupon is watertight with epistemic metadata")
def test_t1_e12_stl_nautilus_coupon_geometry(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    _assert_bio_specimen_stl(mod, "nautilus", "nautilus")


@register_test(1, "E12", "Biomimetics Dragonfly STL coupon is watertight with epistemic metadata")
def test_t1_e12_stl_dragonfly_coupon_geometry(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    _assert_bio_specimen_stl(mod, "dragonfly", "dragonfly")


@register_test(1, "E12", "Biomimetics maple_seed alias resolves & yields watertight STL coupon")
def test_t1_e12_stl_maple_seed_alias_coupon_geometry(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    assert mod.resolve_structure("maple_seed") == "maple"
    _assert_bio_specimen_stl(mod, "maple_seed", "maple")


@register_test(1, "E12", "Biomimetics Honeycomb STL coupon is watertight with epistemic metadata")
def test_t1_e12_stl_honeycomb_coupon_geometry(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    _assert_bio_specimen_stl(mod, "honeycomb", "honeycomb")


@register_test(1, "E12", "Biomimetics cajal_tree alias resolves & yields watertight STL coupon")
def test_t1_e12_stl_cajal_tree_alias_coupon_geometry(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    assert mod.resolve_structure("cajal_tree") == "cajal"
    _assert_bio_specimen_stl(mod, "cajal_tree", "cajal")


# ---------------------------------------------------------------------------
# Feature E12 Tier 2 Boundary Tests (5) — unique test_t2_e12_stl_* names
# ---------------------------------------------------------------------------


@register_test(2, "E12", "Boundary: Biomimetics scale 0.5 < 1.0 < 1.5 preserves watertight volume order")
def test_t2_e12_stl_scale_volume_monotonicity(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    for name in BIOMIMETIC_STRUCTURES:
        vols: list[float] = []
        for sc in (0.5, 1.0, 1.5):
            info = verify_binary_stl(mod.generate_specimen(name, scale=sc)["stl_bytes"])
            assert info["watertight"] and info["signed_volume_cm3"] > 0.0
            vols.append(info["signed_volume_cm3"])
        assert vols[0] < vols[1] < vols[2], f"{name} non-monotonic scaled volumes: {vols}"


@register_test(2, "E12", "Boundary: Biomimetics 5 STL coupons rest at z>=0, fit print bed & are distinct")
def test_t2_e12_stl_z_resting_plane_and_printable_bounds(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    sigs: set[tuple[int, float]] = set()
    for name in BIOMIMETIC_STRUCTURES:
        info = verify_binary_stl(mod.generate_specimen(name)["stl_bytes"])
        assert abs(info["bbox_min"][2]) < 0.05, f"{name} does not rest on z=0: {info['bbox_min']}"
        sx = info["bbox_max"][0] - info["bbox_min"][0]
        sy = info["bbox_max"][1] - info["bbox_min"][1]
        sz = info["bbox_max"][2] - info["bbox_min"][2]
        assert 2.0 <= sx <= 150.0 and 2.0 <= sy <= 150.0 and 1.5 <= sz <= 30.0, (
            f"{name} printable bbox out of bounds: {(sx, sy, sz)}"
        )
        sigs.add((info["triangles"], info["signed_volume_cm3"]))
    assert len(sigs) == 5, f"Expected 5 distinct biomimetic STL coupons, got {sigs}"


@register_test(2, "E12", "Boundary: Biomimetics STL ASCII header, exact byte len & finite normals")
def test_t2_e12_stl_ascii_header_exact_bytes_and_finite_normals(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    for name in BIOMIMETIC_STRUCTURES:
        stl_bytes = mod.generate_specimen(name)["stl_bytes"]
        hdr, ntri, tris, normals = _parse_stl_raw(stl_bytes)
        hdr_str = hdr.decode("ascii", errors="strict")
        assert hdr_str.startswith("Zoe Biomimetics:"), f"Unexpected header for {name}: {hdr_str!r}"
        assert len(tris) == ntri == len(normals) >= 100
        for nx, ny, nz in normals:
            nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
            assert nlen == 0.0 or abs(nlen - 1.0) < 1e-3, f"Non-unit normal in {name}: {nlen}"


@register_test(2, "E12", "Boundary: build_mesh() parity matches generate_specimen() STL output")
def test_t2_e12_stl_build_mesh_vs_generate_specimen_parity(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    for name in BIOMIMETIC_STRUCTURES:
        mesh = mod.build_mesh(name)
        spec = mod.generate_specimen(name)
        stl_info = verify_binary_stl(spec["stl_bytes"])
        assert len(mesh.triangles) == spec["mesh_report"]["triangles"] == stl_info["triangles"]
        # Direct bbox & volume parity from SolidMesh triangles
        xs = [v[0] for tri in mesh.triangles for v in tri]
        ys = [v[1] for tri in mesh.triangles for v in tri]
        zs = [v[2] for tri in mesh.triangles for v in tri]
        assert abs(min(xs) - stl_info["bbox_min"][0]) < 1e-3
        assert abs(max(xs) - stl_info["bbox_max"][0]) < 1e-3
        assert abs(min(ys) - stl_info["bbox_min"][1]) < 1e-3
        assert abs(max(zs) - stl_info["bbox_max"][2]) < 1e-3


@register_test(2, "E12", "Boundary: Biomimetics extreme clamped parameters stay watertight")
def test_t2_e12_stl_clamped_boundary_params_watertight(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    cases = (
        ("nautilus", {"turns": 0.1, "thickness": 0.2}),
        ("nautilus", {"turns": 10.0, "thickness": 8.0}),
        ("dragonfly", {"cells": 0, "thickness": 0.1}),
        ("maple_seed", {"scale": 0.1}),
        ("maple_seed", {"scale": 10.0}),
        ("honeycomb", {"cells": 0, "depth": 0}),
        ("honeycomb", {"cells": 20, "depth": 20}),
        ("cajal_tree", {"depth": 0}),
        ("cajal_tree", {"depth": 20}),
    )
    for name, kwargs in cases:
        res = mod.generate_specimen(name, **kwargs)
        info = verify_binary_stl(res["stl_bytes"])
        assert info["watertight"] is True, f"Extreme params failed for {name} {kwargs}: {info}"
        assert info["signed_volume_cm3"] > 0.0


# ---------------------------------------------------------------------------
# Tier 3 Cross-Feature Pairwise Tests (3)
# ---------------------------------------------------------------------------


@register_test(3, "E6", "T3_CAD_01 E6 x E7: manifest.json matches live STL volumes, bboxes & max_r")
def test_t3_cad_e6_x_e7_manifest_vs_live_stl_geometry(ctx: RunContext) -> None:
    doc = json.loads(_require_cad_file(ctx, "hardware/cad/manifest.json").read_text(encoding="utf-8"))
    parts_by_file = {p["file"]: p for p in doc["parts"]}
    assert len(parts_by_file) == 3

    for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS:
        p_meta = parts_by_file[stl_name]
        stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{stl_name}")
        live = verify_binary_stl(stl_path)
        measured = _measure_part_bayonet_and_verts(stl_path)

        assert p_meta["bytes"] == stl_path.stat().st_size
        assert p_meta["triangles"] == live["triangles"]
        assert p_meta["open_edges"] == live["open_edges"] == 0
        assert p_meta["non_manifold_edges"] == live["non_manifold_edges"] == 0
        assert p_meta["degenerate_tris"] == live["degenerate_tris"] == 0
        assert abs(p_meta["signed_volume_cm3"] - live["signed_volume_cm3"]) < 0.01
        assert abs(p_meta["max_radius_mm"] - measured["max_r"]) < 0.01
        for ax in range(3):
            assert abs(p_meta["bbox_min"][ax] - live["bbox_min"][ax]) < 1e-3
            assert abs(p_meta["bbox_max"][ax] - live["bbox_max"][ax]) < 1e-3
            span = live["bbox_max"][ax] - live["bbox_min"][ax]
            assert abs(p_meta["dims_mm"][ax] - span) < 1e-3


@register_test(3, "E12", "T3_CAD_02 E6 x E12: Shared watertight binary STL invariants across R2 & R7")
def test_t3_cad_e6_x_e12_shared_watertight_stl_invariants(ctx: RunContext) -> None:
    mod = ctx.import_target_module("biomimetics_sketchbook")
    meshes: list[tuple[str, bytes | Path]] = [
        (stl_name, _require_cad_file(ctx, f"hardware/cad/stl/{stl_name}"))
        for _pid, stl_name, _scad_name, _mod in CAD_PART_SPECS
    ]
    for name in BIOMIMETIC_STRUCTURES:
        meshes.append((f"bio:{name}", mod.generate_specimen(name)["stl_bytes"]))

    assert len(meshes) == 8
    for label, src in meshes:
        info = verify_binary_stl(src)
        assert info["watertight"] is True, f"{label} failed shared watertight invariant: {info}"
        assert info["open_edges"] == 0
        assert info["non_manifold_edges"] == 0
        assert info["degenerate_tris"] == 0
        assert info["signed_volume_cm3"] > 0.0
        assert abs(info["bbox_min"][2]) < 0.05, f"{label} resting z != 0: {info['bbox_min']}"


@register_test(3, "E7", "T3_CAD_03 E7 x E2: CAD manifest epistemic keys & canonical JSON determinism")
def test_t3_cad_e7_x_e2_manifest_epistemic_and_canonical_json(ctx: RunContext) -> None:
    raw_text = _require_cad_file(ctx, "hardware/cad/manifest.json").read_text(encoding="utf-8")
    doc = json.loads(raw_text)
    check_epistemic_keys(doc)
    for part in doc["parts"]:
        check_epistemic_keys(part)

    canon_a = json.dumps(
        doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    reloaded = json.loads(canon_a.decode("utf-8"))
    canon_b = json.dumps(
        reloaded, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    ).encode("utf-8")
    assert canon_a == canon_b
    digest = hashlib.sha256(canon_a).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", digest) is not None


# ---------------------------------------------------------------------------
# Tier 4 Real-World Hardware Maker Scenario (1)
# ---------------------------------------------------------------------------


def _snapshot_tree(root: Path) -> dict[str, tuple[int, int]]:
    snap: dict[str, tuple[int, int]] = {}
    for p in sorted(root.rglob("*")):
        if ".git" in p.parts or "__pycache__" in p.parts:
            continue
        if p.is_file():
            st = p.stat()
            snap[str(p.relative_to(root))] = (st.st_size, st.st_mtime_ns)
    return snap


@register_test(4, "E6", "T4_CAD_01 Scenario 2: Hardware Maker Pack end-to-end inspection & read-only check")
def test_t4_cad_scenario2_hardware_maker_pack(ctx: RunContext) -> None:
    before = _snapshot_tree(ctx.target_dir)

    # 1. Inspect reference 02 & 07 receiver/cradle meshes
    ref02 = _measure_ref_02(_require_ref_stl(ctx, REF_02_STL))
    ref07 = _measure_ref_07(_require_ref_stl(ctx, REF_07_STL))

    # 2. Validate manifest, blueprint PNG, and print guide
    manifest = json.loads(_require_cad_file(ctx, "hardware/cad/manifest.json").read_text(encoding="utf-8"))
    check_epistemic_keys(manifest)
    guide = _require_cad_file(ctx, "hardware/cad/ADDON_PRINT_GUIDE.txt").read_text(encoding="utf-8")
    w, h, pixels = _decode_png_rgb_scanlines(
        _require_cad_file(ctx, "hardware/cad/addon_blueprint_preview.png").read_bytes()
    )
    assert w >= 800 and h >= 600 and len(pixels) == w * h * 3

    # 3. Inspect all 3 Snap-On Parts 14-16 end-to-end
    for part_meta in manifest["parts"]:
        check_epistemic_keys(part_meta)
        stl_name = part_meta["file"]
        scad_name = part_meta["scad_source"]
        stl_path = _require_cad_file(ctx, f"hardware/cad/stl/{stl_name}")
        scad_path = _require_cad_file(ctx, f"hardware/cad/{scad_name}")
        assert "$fn = 64" in scad_path.read_text(encoding="utf-8")
        assert stl_name in guide

        live = verify_binary_stl(stl_path)
        assert live["watertight"] and live["signed_volume_cm3"] > 0.0
        assert live["triangles"] == part_meta["triangles"]

        part = _measure_part_bayonet_and_verts(stl_path)
        assert part["max_r"] <= 40.05
        assert ref02["r_neck_bore"] > part["r_neck_max"]
        assert ref02["r_chamber"] > part["r_lug_max"]
        assert ref07["r_bore"] >= part["r_bore_min"]

        dz_seated = ref02["z_top"] - part["z_flange_bot"]
        dz_07 = ref07["z_deck"] + dz_seated
        rot_entry = _compute_entry_rotation_deg(ref02, part)

        assert _rotate_translate_collision_count(ref02["ray_tris"], part["bay_verts"], rot_entry, dz_seated) == 0
        assert _rotate_translate_collision_count(ref02["ray_tris"], part["bay_verts"], rot_entry + 54.0, dz_seated) == 0
        retention = _rotate_translate_collision_count(
            ref02["ray_tris"], part["lug_verts"], rot_entry + 54.0, dz_seated + 7.0
        )
        assert retention > 0, f"{stl_name} failed retention lock in Scenario 2"
        for rot in range(0, 360, 90):
            assert _rotate_translate_collision_count(
                ref07["ray_tris"], part["body_verts"][::8], float(rot), dz_07
            ) == 0

    after = _snapshot_tree(ctx.target_dir)
    assert before == after, "Target directory mutated during Hardware Maker Pack inspection!"
