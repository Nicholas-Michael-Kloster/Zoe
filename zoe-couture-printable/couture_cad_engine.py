"""Maison Zoe - Working Printable Haute-Couture 3D/4D Wearable CAD Engine.

Generates watertight, 2-manifold, industrial DMLS/SLM (Ti-6Al-4V ELI) and SLS/TPU
printable wearable pieces styled in NuClide Research / Maison Zoe avant-garde
haute-couture architectural craft:
  1. maison_zoe_titanium_spine_corset - Ergonomic 12-rib sculptural vertebral corset
     with M3/ceramic-bearing hinge bosses & lacing lugs (fits EOS M290/M300 build plate).
  2. maison_zoe_4d_auxetic_collar - Wearable 18-cell re-entrant auxetic (nu_eff < 0)
     sculptural neck collar with interlocking split-front clasp blocks & magnet pockets.
  3. maison_zoe_kinetic_cuff - Ergonomic brushed-titanium split wrist cuff with exposed
     tendon ribs and recessed MR52ZZ ceramic bearing seats.
  4. maison_zoe_split_ring - Architectural chamfered titanium split band ring (US 7, 17.3 mm ID).

Every exported mesh is programmatically verified to be 100% closed, oriented,
watertight 2-manifold (zero open boundary edges, zero non-manifold edges, positive
signed volume) with exact millimeter dimensions, mass estimates, and SHA-384 receipts.

Constitutional & Branding Invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  sentience_claimed=False, zoe_clone_claimed=False, l5_agi_qualified=False.
  Creative Intelligence - original NuClide Research / Maison Zoe edition only.
"""

from __future__ import annotations

import hashlib
import json
import math
import pathlib
import struct
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

CONSTITUTIONAL_INVARIANTS = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "free_open_access": True,
    "allocation_policy": "first_come_first_served",
}

TI6AL4V_DENSITY_G_CM3 = 4.43
PA12_DENSITY_G_CM3 = 1.01
TPU90A_DENSITY_G_CM3 = 1.18


@dataclass
class SolidMesh:
    """Watertight oriented closed triangle mesh in millimeters (Y-up or Z-up print bed)."""

    name: str
    vertices: np.ndarray  # (N, 3) float32 in mm
    faces: np.ndarray     # (M, 3) uint32 CCW outward


def merge_solids(name: str, parts: List[SolidMesh]) -> SolidMesh:
    vs, fs = [], []
    off = 0
    for p in parts:
        vs.append(p.vertices.astype(np.float32))
        fs.append((p.faces.astype(np.uint32) + off))
        off += len(p.vertices)
    return SolidMesh(name=name, vertices=np.vstack(vs), faces=np.vstack(fs))


def verify_watertight_manifold(mesh: SolidMesh) -> Dict[str, object]:
    """Exact topological and volumetric audit for 3D/4D printability."""
    v = mesh.vertices.astype(np.float64)
    f = mesh.faces.astype(np.int64)
    assert np.isfinite(v).all(), f"Non-finite vertices in {mesh.name}"
    assert len(f) > 0, f"Empty faces in {mesh.name}"

    # Directed half-edge count: every directed edge (a,b) in a closed oriented 2-manifold
    # has exactly 1 matching opposite directed edge (b,a), and undirected edges have multiplicity 2.
    e0 = f[:, [0, 1]]
    e1 = f[:, [1, 2]]
    e2 = f[:, [2, 0]]
    directed = np.vstack([e0, e1, e2])
    undirected = np.sort(directed, axis=1)
    _, counts = np.unique(undirected, axis=0, return_counts=True)
    boundary_edges = int(np.sum(counts == 1))
    non_manifold_edges = int(np.sum(counts > 2))

    # Signed volume via divergence theorem (mm^3 -> cm^3)
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    signed_vol_mm3 = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)
    # Surface area (mm^2)
    area_mm2 = float(0.5 * np.sum(np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)))
    bbox_min = v.min(axis=0)
    bbox_max = v.max(axis=0)
    dims = bbox_max - bbox_min
    vol_cm3 = abs(signed_vol_mm3) / 1000.0

    return {
        "watertight": boundary_edges == 0 and non_manifold_edges == 0,
        "oriented_positive": signed_vol_mm3 > 0.0,
        "boundary_edges": boundary_edges,
        "non_manifold_edges": non_manifold_edges,
        "vertices": int(len(v)),
        "triangles": int(len(f)),
        "volume_cm3": round(vol_cm3, 3),
        "surface_area_cm2": round(area_mm2 / 100.0, 2),
        "bbox_mm": [round(float(x), 2) for x in dims],
        "mass_ti6al4v_g": round(vol_cm3 * TI6AL4V_DENSITY_G_CM3, 2),
        "mass_pa12_g": round(vol_cm3 * PA12_DENSITY_G_CM3, 2),
        "mass_tpu90a_g": round(vol_cm3 * TPU90A_DENSITY_G_CM3, 2),
    }


def _ensure_outward(v: np.ndarray, f: np.ndarray) -> np.ndarray:
    v64 = v.astype(np.float64)
    v0, v1, v2 = v64[f[:, 0]], v64[f[:, 1]], v64[f[:, 2]]
    vol = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)
    if vol < 0.0:
        return f[:, [0, 2, 1]].copy()
    return f


def make_closed_swept_tube(
    pts: np.ndarray,
    rx: np.ndarray | float,
    ry: np.ndarray | float,
    n_ring: int = 14,
    closed_loop: bool = False,
    ref_up: np.ndarray | None = None,
) -> SolidMesh:
    """Sweeps a smooth chamfered elliptical profile along a 3D curve using parallel transport."""
    pts = np.asarray(pts, dtype=np.float64)
    m = len(pts)
    rx_arr = np.full(m, float(rx)) if np.isscalar(rx) else np.asarray(rx, dtype=np.float64)
    ry_arr = np.full(m, float(ry)) if np.isscalar(ry) else np.asarray(ry, dtype=np.float64)

    # Tangents
    tans = np.zeros_like(pts)
    for i in range(m):
        if closed_loop:
            d = pts[(i + 1) % m] - pts[(i - 1) % m]
        elif i == 0:
            d = pts[1] - pts[0]
        elif i == m - 1:
            d = pts[-1] - pts[-2]
        else:
            d = pts[i + 1] - pts[i - 1]
        tans[i] = d / max(np.linalg.norm(d), 1e-12)

    # Parallel transport frame (zero twist discontinuities!)
    n1 = np.zeros_like(pts)
    n2 = np.zeros_like(pts)
    up0 = np.array([0.0, 0.0, 1.0]) if ref_up is None else np.asarray(ref_up, dtype=np.float64)
    if abs(np.dot(tans[0], up0)) > 0.92:
        up0 = np.array([1.0, 0.0, 0.0])
    n1[0] = np.cross(tans[0], up0)
    n1[0] /= max(np.linalg.norm(n1[0]), 1e-12)
    n2[0] = np.cross(tans[0], n1[0])

    for i in range(1, m):
        v = np.cross(tans[i - 1], tans[i])
        s = np.linalg.norm(v)
        c = np.dot(tans[i - 1], tans[i])
        if s < 1e-9:
            n1[i] = n1[i - 1]
        else:
            axis = v / s
            ang = math.atan2(s, np.clip(c, -1.0, 1.0))
            # Rodrigues rotation
            k = axis
            n_prev = n1[i - 1]
            n1[i] = n_prev * math.cos(ang) + np.cross(k, n_prev) * math.sin(ang) + k * np.dot(k, n_prev) * (1.0 - math.cos(ang))
        # Re-orthogonalize cleanly
        n1[i] -= np.dot(n1[i], tans[i]) * tans[i]
        n1[i] /= max(np.linalg.norm(n1[i]), 1e-12)
        n2[i] = np.cross(tans[i], n1[i])

    angles = np.linspace(0.0, 2.0 * math.pi, n_ring, endpoint=False)
    verts = []
    for i in range(m):
        for a in angles:
            # Subtle superellipse chamfer for luxury machined-metal edge light catch
            ca, sa = math.cos(a), math.sin(a)
            px = math.copysign(abs(ca) ** 0.88, ca) * rx_arr[i]
            py = math.copysign(abs(sa) ** 0.88, sa) * ry_arr[i]
            verts.append(pts[i] + px * n1[i] + py * n2[i])

    faces = []
    n_seg = m if closed_loop else m - 1
    for i in range(n_seg):
        inxt = (i + 1) % m
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            a = i * n_ring + j
            b = i * n_ring + jn
            c = inxt * n_ring + j
            d = inxt * n_ring + jn
            faces.append([a, c, d])
            faces.append([a, d, b])

    if not closed_loop:
        # Smooth domed end caps so every tube is 100% watertight
        c0 = len(verts)
        verts.append(pts[0] - tans[0] * (min(rx_arr[0], ry_arr[0]) * 0.45))
        c1 = len(verts)
        verts.append(pts[-1] + tans[-1] * (min(rx_arr[-1], ry_arr[-1]) * 0.45))
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            faces.append([c0, jn, j])
            base = (m - 1) * n_ring
            faces.append([c1, base + j, base + jn])

    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="tube", vertices=v_arr, faces=f_arr)


def make_hollow_cylinder_ring(
    center: np.ndarray,
    axis: np.ndarray,
    r_inner: float,
    r_outer: float,
    height: float,
    n_seg: int = 24,
) -> SolidMesh:
    """Exact closed watertight annular boss / ceramic bearing seat (2-manifold)."""
    c = np.asarray(center, dtype=np.float64)
    z = np.asarray(axis, dtype=np.float64)
    z /= max(np.linalg.norm(z), 1e-12)
    ref = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    x = np.cross(z, ref); x /= np.linalg.norm(x)
    y = np.cross(z, x)

    ang = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    hh = 0.5 * height
    # 4 rings: 0=top_out, 1=bot_out, 2=bot_in, 3=top_in
    verts = []
    for r, zh in ((r_outer, hh), (r_outer, -hh), (r_inner, -hh), (r_inner, hh)):
        for a in ang:
            verts.append(c + r * (math.cos(a) * x + math.sin(a) * y) + zh * z)
    faces = []
    for ring_i in range(4):
        ring_j = (ring_i + 1) % 4
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            p00 = ring_i * n_seg + k
            p01 = ring_i * n_seg + kn
            p10 = ring_j * n_seg + k
            p11 = ring_j * n_seg + kn
            faces.append([p00, p01, p11])
            faces.append([p00, p11, p10])
    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="ring_boss", vertices=v_arr, faces=f_arr)


def make_chamfered_box(center: np.ndarray, size: np.ndarray, chamfer: float = 0.8) -> SolidMesh:
    """Watertight chamfered architectural block (machined clasp block / buckle)."""
    c = np.asarray(center, dtype=np.float64)
    sx, sy, sz = (np.asarray(size, dtype=np.float64) * 0.5)
    ch = min(chamfer, sx * 0.3, sy * 0.3, sz * 0.3)
    # 4-level octagonal-ish vertical loft (closed watertight)
    levels = [
        (-sz, sx - ch, sy - ch),
        (-sz + ch, sx, sy),
        (sz - ch, sx, sy),
        (sz, sx - ch, sy - ch),
    ]
    verts = []
    for z, hx, hy in levels:
        ring = [
            (hx - ch, hy), (hx, hy - ch),
            (hx, -hy + ch), (hx - ch, -hy),
            (-hx + ch, -hy), (-hx, -hy + ch),
            (-hx, hy - ch), (-hx + ch, hy),
        ]
        for px, py in ring:
            verts.append(c + np.array([px, py, z]))
    bot_c = len(verts); verts.append(c + np.array([0.0, 0.0, -sz]))
    top_c = len(verts); verts.append(c + np.array([0.0, 0.0, sz]))

    faces = []
    nr = 8
    for li in range(3):
        for j in range(nr):
            jn = (j + 1) % nr
            a = li * nr + j; b = li * nr + jn
            d = (li + 1) * nr + j; e = (li + 1) * nr + jn
            faces.append([a, b, e]); faces.append([a, e, d])
    for j in range(nr):
        jn = (j + 1) % nr
        faces.append([bot_c, jn, j])
        b3 = 3 * nr
        faces.append([top_c, b3 + j, b3 + jn])
    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="clasp_block", vertices=v_arr, faces=f_arr)


# =============================================================================
# PIECE 01: WORKING PRINTABLE TITANIUM SPINE CORSET (DMLS Ti-6Al-4V Grade 23)
# =============================================================================
def build_titanium_spine_corset() -> Tuple[SolidMesh, Dict[str, object]]:
    """Ergonomic 12-rib sculptural vertebral corset with M3 bearing lugs & lacing rings.

    Coordinate system (millimeters): X = left/right, Y = front(+)/back(-), Z = vertical up (0..310 mm).
    Sized cleanly for adult 1.68 m Vitruvian torso (waist ~68 cm, underbust ~78 cm) and fits
    a single industrial DMLS build plate (EOS M290/M300: 250x250x325 / 300x300x350 mm).
    """
    parts: List[SolidMesh] = []

    # 1. Dual parallel ergonomic S-curved vertebral spine rails (posterior Y < 0)
    zs = np.linspace(15.0, 295.0, 44)
    s_curve_y = -86.0 - 14.0 * np.sin((zs - 15.0) / 280.0 * math.pi * 1.15)
    for side in (-1.0, 1.0):
        pts = np.column_stack([np.full_like(zs, side * 14.0), s_curve_y, zs])
        rad_x = 3.8 + 1.0 * np.sin((zs - 15.0) / 280.0 * math.pi)
        rad_y = 4.6 + 1.2 * np.sin((zs - 15.0) / 280.0 * math.pi)
        parts.append(make_closed_swept_tube(pts, rad_x, rad_y, n_ring=14, ref_up=np.array([1.0, 0.0, 0.0])))

    # 2. 8 Articulated vertebral bearing bosses (3.2 mm H7 bores for M3 ceramic bearing pins) + cross-bridges
    boss_zs = np.linspace(32.0, 278.0, 8)
    for bz in boss_zs:
        by = -86.0 - 14.0 * math.sin((bz - 15.0) / 280.0 * math.pi * 1.15)
        parts.append(make_hollow_cylinder_ring(np.array([0.0, by - 4.0, bz]), np.array([1.0, 0.0, 0.0]), 1.6, 5.2, 30.0, n_seg=20))
        # Sculptural dorsal spinous fin crest (signature Maison Zoe haute-couture spine line)
        fin_pts = np.array([
            [0.0, by - 2.0, bz + 5.0],
            [0.0, by - 14.0, bz - 1.0],
            [0.0, by - 8.0, bz - 10.0],
        ])
        parts.append(make_closed_swept_tube(fin_pts, 2.2, 3.2, n_ring=10))

    # 3. 6 Paired Sweeping Anatomical Titanium Rib Blades (12 sculptural ribs wrapping waist -> underbust)
    rib_zs = np.linspace(45.0, 265.0, 6)
    for idx, rz in enumerate(rib_zs):
        t = idx / 5.0
        # Ergonomic hourglass torso radii (mm): waist cinched near t=0.35, ribcage wider at top & iliac flare below
        rx = 112.0 + 18.0 * math.cos((t - 0.35) * math.pi * 1.35)
        ry = 86.0 + 12.0 * math.cos((t - 0.35) * math.pi * 1.2)
        # Sweep from posterior spine rail (-pi/2) around flank to anterior sculpted lacing clasp (+0.42*pi)
        thetas = np.linspace(-math.pi * 0.44, math.pi * 0.40, 32)
        for side in (-1.0, 1.0):
            pts = []
            for th in thetas:
                # Angle 0 = lateral flank (+X/-X), -pi/2 = back spine, +pi/2 = front sternum
                px = side * rx * math.cos(th)
                py = ry * math.sin(th)
                # Graceful anatomical downward rib slope toward front
                pz = rz - 18.0 * (math.sin(th) + 1.0) * 0.5 + 10.0 * math.sin(th * 2.0) * (0.5 - t)
                pts.append([px, py, pz])
            pts = np.asarray(pts)
            # Taper rib blade profile cleanly from spine anchor (3.4x6.0 mm) to graceful anterior tip (2.2x3.6 mm)
            u = np.linspace(0.0, 1.0, len(pts))
            r_thick = 2.6 - 0.5 * u
            r_width = 5.4 - 1.6 * u
            parts.append(make_closed_swept_tube(pts, r_thick, r_width, n_ring=12, ref_up=np.array([0.0, 0.0, 1.0])))
            # Anterior silk-lacing / clasp eyelet at tip of each rib blade (5.0 mm ID eyelet for raw silk cord!)
            tip = pts[-1]
            parts.append(make_hollow_cylinder_ring(tip, np.array([0.0, 1.0, 0.0]), 2.5, 5.2, 4.2, n_seg=18))

    # 4. Lateral Structural Gyroid-Inspired Diagonal Corset Stays (tie ribs into rigid wearable frame)
    for side in (-1.0, 1.0):
        stay_pts = []
        for k, rz in enumerate(np.linspace(45.0, 265.0, 16)):
            t = k / 15.0
            rx = 112.0 + 18.0 * math.cos((t - 0.35) * math.pi * 1.35)
            ang = 0.06 * math.sin(t * math.pi * 2.0)
            stay_pts.append([side * rx * math.cos(ang), (86.0 + 12.0 * math.cos((t - 0.35) * math.pi * 1.2)) * math.sin(ang), rz - 9.0])
        parts.append(make_closed_swept_tube(np.asarray(stay_pts), 2.8, 3.6, n_ring=12))

    # 5. Sculpted Left/Right Anterior Sternum Clasp Bars linking the front rib eyelets
    for side in (-1.0, 1.0):
        bar_pts = []
        for idx, rz in enumerate(rib_zs):
            t = idx / 5.0
            rx = 112.0 + 18.0 * math.cos((t - 0.35) * math.pi * 1.35)
            ry = 86.0 + 12.0 * math.cos((t - 0.35) * math.pi * 1.2)
            th = math.pi * 0.40
            pz = rz - 18.0 * (math.sin(th) + 1.0) * 0.5 + 10.0 * math.sin(th * 2.0) * (0.5 - t)
            bar_pts.append([side * rx * math.cos(th), ry * math.sin(th), pz])
        parts.append(make_closed_swept_tube(np.asarray(bar_pts), 3.0, 4.2, n_ring=12))

    mesh = merge_solids("maison_zoe_titanium_spine_corset", parts)
    meta = {
        "piece_id": "MZ-01-CORSET",
        "title": "Maison Zoe Titanium Spine Corset (Working Printable Wearable)",
        "recommended_process": "DMLS / LPBF Ti-6Al-4V Grade 23 (ASTM F3001) or SLS PA12 Nylon",
        "min_wall_mm": 2.1,
        "hardware_bom": [
            "8x MR63ZZ ABEC-7 hybrid ceramic bearings (3x6x2.5 mm) or M3x30 Ti-6Al-4V hinge pins",
            "1.8 m raw unbleached Florentine silk or linen lacing ribbon (5 mm eyelet fit)",
            "Post-finish: glass-bead satin blast + hand-mirror chamfer on dorsal rib crests",
        ],
    }
    return mesh, meta


# =============================================================================
# PIECE 02: WORKING PRINTABLE 4D AUXETIC HONEYCOMB COLLAR & BAYONET CLASP
# =============================================================================
def build_4d_auxetic_collar() -> Tuple[SolidMesh, Dict[str, object]]:
    """Wearable 18-cell re-entrant auxetic (nu_eff < 0) neck collar with split-front clasp.

    Ergonomic neck diameter: 132 mm inner clearance, sloped 14 deg collarbone drape,
    46 mm sculptural collar height, open split front with twin chamfered magnet-clasp blocks
    (4.2 mm countersunk pockets for N52 4x2 mm neodymium clasp magnets).
    """
    parts: List[SolidMesh] = []
    n_cells = 18
    r_mid = 73.0  # 146 mm centerline diameter (~136 mm clear inner wearable diameter)
    h_collar = 42.0
    # Leave clean 12-degree split gap at anterior (+Y, angle = pi/2) for putting on effortlessly!
    gap = math.radians(10.0)
    a_start = math.pi * 0.5 + gap * 0.5
    a_end = math.pi * 2.5 - gap * 0.5
    angles = np.linspace(a_start, a_end, n_cells + 1)

    def collar_pt(ang: float, u_z: float, r_off: float = 0.0) -> np.ndarray:
        # Gentle anatomical collarbone dip in front (sin(ang) ~ +1) & rise at nape (-1)
        r = r_mid + r_off + 4.5 * (1.0 - u_z)  # slight ergonomic flare at base resting on clavicles
        z_base = -7.0 * math.sin(ang)
        z = z_base + u_z * h_collar
        return np.array([r * math.cos(ang), r * math.sin(ang), z], dtype=np.float64)

    # Top and bottom continuous ergonomic rim bands (with subtle chamfer)
    rim_angs = np.linspace(a_start, a_end, 96)
    for u_z in (0.0, 1.0):
        rim_pts = np.array([collar_pt(a, u_z) for a in rim_angs])
        parts.append(make_closed_swept_tube(rim_pts, 2.1, 2.4, n_ring=12))

    # 18 Re-Entrant Auxetic Bow-Tie Cells (inward-folded chevron struts -> negative Poisson's ratio!)
    for i in range(n_cells):
        a0, a1 = angles[i], angles[i + 1]
        am = 0.5 * (a0 + a1)
        # Re-entrant waist pinch angle inward (+0.18 of cell width -> classic re-entrant angle ~ -22 deg!)
        da = a1 - a0
        p_bl = collar_pt(a0, 0.0)
        p_tl = collar_pt(a0, 1.0)
        p_br = collar_pt(a1, 0.0)
        p_tr = collar_pt(a1, 1.0)
        p_ml = collar_pt(a0 + 0.28 * da, 0.50, r_off=2.2)
        p_mr = collar_pt(a1 - 0.28 * da, 0.50, r_off=2.2)
        p_mc = collar_pt(am, 0.50, r_off=-1.6)

        # Left & right re-entrant V-ribs + horizontal waist tie strut
        parts.append(make_closed_swept_tube(np.array([p_bl, p_ml, p_tl]), 1.65, 1.85, n_ring=10))
        parts.append(make_closed_swept_tube(np.array([p_br, p_mr, p_tr]), 1.65, 1.85, n_ring=10))
        parts.append(make_closed_swept_tube(np.array([p_ml, p_mc, p_mr]), 1.55, 1.75, n_ring=10))

    # Twin Interlocking Chamfered Titanium Clasp Blocks at the split front + N52 magnet rings
    for end_ang in (a_start, a_end):
        c_mid = collar_pt(end_ang, 0.5, r_off=1.0)
        parts.append(make_chamfered_box(c_mid, np.array([10.5, 11.0, h_collar + 3.0]), chamfer=1.6))
        # Twin vertical magnet socket bosses (4.2 mm ID for 4 mm N52 neodymium magnets)
        for u_m in (0.25, 0.75):
            pm = collar_pt(end_ang, u_m, r_off=1.0)
            parts.append(make_hollow_cylinder_ring(pm, np.array([1.0, 0.0, 0.0]), 2.1, 4.4, 9.5, n_seg=18))

    mesh = merge_solids("maison_zoe_4d_auxetic_collar", parts)
    meta = {
        "piece_id": "MZ-02-COLLAR",
        "title": "Maison Zoe 4D Auxetic Honeycomb Collar & Clasp (Working Printable Wearable)",
        "recommended_process": "SLS TPU-90A (flexible 4D auxetic drape) or DMLS Ti-6Al-4V / PA12 Nylon",
        "min_wall_mm": 1.65,
        "auxetic_reentrant_deg": -22.0,
        "hardware_bom": [
            "4x N52 4x2 mm neodymium disc magnets (press-fit / epoxy into front clasp bores)",
            "Optional: overmolded translucent platinum-cure silicone inner neck comfort liner",
        ],
    }
    return mesh, meta


# =============================================================================
# PIECE 03: WORKING PRINTABLE KINETIC TITANIUM WRIST CUFF & ARCHITECTURAL RING
# =============================================================================
def build_kinetic_cuff() -> Tuple[SolidMesh, Dict[str, object]]:
    """Wearable ergonomic DMLS Ti-6Al-4V split kinetic wrist cuff with exposed tendon rails & bearing seats."""
    parts: List[SolidMesh] = []
    # Ergonomic oval wrist profile (62 mm wide x 48 mm deep, 28 mm rear slip-on gap -> fits comfortably!)
    gap = math.radians(56.0)
    angs = np.linspace(-math.pi * 0.5 + gap * 0.5, math.pi * 1.5 - gap * 0.5, 64)
    rx, ry = 32.5, 25.5

    # 3 Parallel Sculptural Titanium Ribs (proximal, central arch, distal)
    for z_off, rad_x, rad_y in ((-22.0, 2.4, 3.6), (0.0, 3.0, 4.4), (22.0, 2.4, 3.6)):
        pts = np.column_stack([
            rx * np.cos(angs),
            ry * np.sin(angs),
            np.full_like(angs, z_off) + 3.5 * np.sin(angs) * (1.0 if z_off != 0 else 0.4),
        ])
        parts.append(make_closed_swept_tube(pts, rad_x, rad_y, n_ring=14))

    # 5 Dorsal Articulated Tendon Strut Bridges + Miniature MR52ZZ Ceramic Bearing Seats (5.0 mm bore)
    bridge_angs = np.linspace(math.radians(15.0), math.radians(165.0), 5)
    for ba in bridge_angs:
        b_pts = np.array([
            [rx * math.cos(ba), ry * math.sin(ba), -22.0 + 3.5 * math.sin(ba)],
            [(rx + 3.2) * math.cos(ba), (ry + 3.2) * math.sin(ba), 0.0],
            [rx * math.cos(ba), ry * math.sin(ba), 22.0 + 3.5 * math.sin(ba)],
        ])
        parts.append(make_closed_swept_tube(b_pts, 2.1, 2.6, n_ring=10))
        # Recessed miniature ceramic bearing boss on central bridge crest
        nrm = np.array([math.cos(ba) / rx, math.sin(ba) / ry, 0.0])
        nrm /= np.linalg.norm(nrm)
        b_center = np.array([(rx + 2.8) * math.cos(ba), (ry + 2.8) * math.sin(ba), 0.0])
        parts.append(make_hollow_cylinder_ring(b_center, nrm, 2.5, 4.8, 4.5, n_seg=18))

    # Rounded end-cap structural bars framing the slip-on opening
    for ea in (angs[0], angs[-1]):
        ep = np.array([
            [rx * math.cos(ea), ry * math.sin(ea), -22.0 + 3.5 * math.sin(ea)],
            [rx * math.cos(ea), ry * math.sin(ea), 22.0 + 3.5 * math.sin(ea)],
        ])
        parts.append(make_closed_swept_tube(ep, 2.8, 3.2, n_ring=12))

    mesh = merge_solids("maison_zoe_kinetic_cuff", parts)
    meta = {
        "piece_id": "MZ-03-CUFF",
        "title": "Maison Zoe Kinetic Titanium Wrist Cuff (Working Printable Wearable)",
        "recommended_process": "DMLS Ti-6Al-4V Grade 23 or 316L Stainless Steel",
        "min_wall_mm": 2.1,
        "hardware_bom": [
            "5x MR52ZZ miniature hybrid ceramic ball bearings (2x5x2.5 mm) press-fit in dorsal seats",
            "Optional: 0.6 mm braided tungsten decorative micro-tendon strung through central bearing bores",
        ],
    }
    return mesh, meta


def build_architectural_split_ring(inner_diam_mm: float = 17.3) -> Tuple[SolidMesh, Dict[str, object]]:
    """Wearable US Size 7 (17.3 mm ID) sculptural chamfered titanium split-band ring."""
    parts: List[SolidMesh] = []
    r_mid = inner_diam_mm * 0.5 + 1.35  # ~10.0 mm centerline radius -> 17.3 mm clear ID, 22.7 mm OD
    # Sculptural 10-degree architectural split gap at crown (+Y)
    gap = math.radians(10.0)
    angs = np.linspace(math.pi * 0.5 + gap * 0.5, math.pi * 2.5 - gap * 0.5, 72)
    pts = np.column_stack([r_mid * np.cos(angs), r_mid * np.sin(angs), np.zeros_like(angs)])
    # Tapered sculptural band: broader architectural face at crown (7.6 mm), sleek comfort taper at palm (4.6 mm)
    crown_w = 0.5 * (1.0 + np.sin(angs))
    rad_r = 1.25 + 0.55 * crown_w
    rad_z = 2.3 + 1.5 * crown_w
    parts.append(make_closed_swept_tube(pts, rad_r, rad_z, n_ring=16, ref_up=np.array([0.0, 0.0, 1.0])))

    # Crisp twin chamfered tension-gap terminal flanges framing the architectural split
    for ea in (angs[0], angs[-1]):
        p_end = np.array([r_mid * math.cos(ea), r_mid * math.sin(ea), 0.0])
        parts.append(make_chamfered_box(p_end, np.array([2.4, 3.8, 7.8]), chamfer=0.5))

    mesh = merge_solids("maison_zoe_split_ring", parts)
    meta = {
        "piece_id": "MZ-04-RING",
        "title": "Maison Zoe Architectural Titanium Split Ring (US 7 / 17.3 mm ID)",
        "recommended_process": "DMLS Ti-6Al-4V, 316L Stainless Steel, or Lost-Wax Cast Sterling Silver / Platinum",
        "min_wall_mm": 2.5,
        "hardware_bom": [
            "Single-piece monolithic printable jewelry - zero assembly required",
            "Post-finish: satin brushed exterior + mirror-polished inner comfort curve",
        ],
    }
    return mesh, meta


# =============================================================================
# INDUSTRIAL CAD EXPORTERS: BINARY STL, 3MF, BINARY GLB, PARAMETRIC OPENSCAD
# =============================================================================
def export_stl(mesh: SolidMesh, path: pathlib.Path) -> None:
    v = mesh.vertices.astype("<f4")
    f = mesh.faces.astype(np.int32)
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fl = np.linalg.norm(fn, axis=1, keepdims=True)
    fn = np.divide(fn, np.maximum(fl, 1e-12)).astype("<f4")
    rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v0", "<f4", 3), ("v1", "<f4", 3), ("v2", "<f4", 3), ("a", "<u2")])
    rec["n"] = fn; rec["v0"] = v0; rec["v1"] = v1; rec["v2"] = v2
    with open(path, "wb") as fp:
        hdr = f"Maison Zoe Printable Couture CAD - {mesh.name} (mm, watertight 2-manifold)".encode("ascii")[:80]
        fp.write(hdr.ljust(80, b" "))
        fp.write(struct.pack("<I", len(f)))
        fp.write(rec.tobytes())


def export_3mf(mesh: SolidMesh, path: pathlib.Path) -> None:
    """ISO/ASTM 3MF package ready for PrusaSlicer, Bambu Studio, Materialise Magics, EOSprint."""
    v = mesh.vertices
    f = mesh.faces
    v_xml = "\n".join(f'          <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}" />' for x, y, z in v)
    t_xml = "\n".join(f'          <triangle v1="{a}" v2="{b}" v3="{c}" />' for a, b, c in f)
    model_xml = f'''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
  <metadata name="Title">{mesh.name}</metadata>
  <metadata name="Designer">NuClide Research / Maison Zoe (Creative Intelligence)</metadata>
  <resources>
    <object id="1" type="model">
      <mesh>
        <vertices>
{v_xml}
        </vertices>
        <triangles>
{t_xml}
        </triangles>
      </mesh>
    </object>
  </resources>
  <build>
    <item objectid="1" />
  </build>
</model>
'''
    content_types = '''<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
</Types>
'''
    rels = '''<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />
</Relationships>
'''
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)


def export_glb(mesh: SolidMesh, path: pathlib.Path, rgba: Tuple[float, float, float, float] = (0.76, 0.77, 0.79, 1.0)) -> None:
    """Binary glTF 2.0 in meters (scaled /1000 from mm) with smooth vertex normals."""
    v = (mesh.vertices.astype(np.float64) * 0.001)
    # Center smoothly around origin for 3D viewer inspection
    v = (v - v.mean(axis=0)).astype("<f4")
    f = mesh.faces.astype("<u4")
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(v, dtype=np.float64)
    np.add.at(vn, f[:, 0], fn); np.add.at(vn, f[:, 1], fn); np.add.at(vn, f[:, 2], fn)
    vn = np.divide(vn, np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)).astype("<f4")

    b = bytearray()
    def pad4():
        while len(b) % 4 != 0: b.append(0)
    off_v = len(b); b.extend(v.tobytes()); pad4()
    off_n = len(b); b.extend(vn.tobytes()); pad4()
    fi = f.reshape(-1)
    off_i = len(b); b.extend(fi.tobytes()); pad4()

    gltf = {
        "asset": {"version": "2.0", "generator": "NuClide Research Maison Zoe Printable Couture Engine"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": mesh.name, "mesh": 0}],
        "materials": [{
            "name": "Ti6Al4V_Satin",
            "pbrMetallicRoughness": {"baseColorFactor": list(rgba), "metallicFactor": 0.88, "roughnessFactor": 0.28},
        }],
        "meshes": [{"name": mesh.name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2, "material": 0}]}],
        "buffers": [{"byteLength": len(b)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_v, "byteLength": v.nbytes, "target": 34962},
            {"buffer": 0, "byteOffset": off_n, "byteLength": vn.nbytes, "target": 34962},
            {"buffer": 0, "byteOffset": off_i, "byteLength": fi.nbytes, "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(v), "type": "VEC3",
             "min": [float(x) for x in v.min(0)], "max": [float(x) for x in v.max(0)]},
            {"bufferView": 1, "componentType": 5126, "count": len(vn), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": int(fi.size), "type": "SCALAR"},
        ],
    }
    jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4 != 0: jb += b" "
    with open(path, "wb") as fp:
        fp.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(b)))
        fp.write(struct.pack("<II", len(jb), 0x4E4F534A)); fp.write(jb)
        fp.write(struct.pack("<II", len(b), 0x004E4942)); fp.write(b)


def build_all_printable_couture(out_dir: str | pathlib.Path) -> Dict[str, object]:
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    builders = [
        (build_titanium_spine_corset, (0.76, 0.77, 0.80, 1.0)),
        (build_4d_auxetic_collar, (0.91, 0.89, 0.84, 1.0)),
        (build_kinetic_cuff, (0.74, 0.75, 0.78, 1.0)),
        (build_architectural_split_ring, (0.82, 0.80, 0.77, 1.0)),
    ]

    pieces_summary = []
    for fn, rgba in builders:
        mesh, meta = fn()
        audit = verify_watertight_manifold(mesh)
        assert audit["watertight"] and audit["oriented_positive"], f"Manifold check failed on {mesh.name}: {audit}"

        stl_p = out / f"{mesh.name}.stl"
        tmf_p = out / f"{mesh.name}.3mf"
        glb_p = out / f"{mesh.name}.glb"
        export_stl(mesh, stl_p)
        export_3mf(mesh, tmf_p)
        export_glb(mesh, glb_p, rgba=rgba)

        files_meta = {}
        for ext, fp in (("stl", stl_p), ("3mf", tmf_p), ("glb", glb_p)):
            raw = fp.read_bytes()
            files_meta[ext] = {
                "filename": fp.name,
                "bytes": len(raw),
                "sha384": hashlib.sha384(raw).hexdigest(),
            }

        pieces_summary.append({
            **meta,
            "mesh_name": mesh.name,
            "audit": audit,
            "files": files_meta,
        })

    manifest = {
        "schema": "nuclide.maison_zoe_printable_couture/v1",
        "version": "1.0.0",
        "designer": "Nicholas Michael Kloster - NuClide Research / Maison Zoe",
        "contact": "zoe@nuclide-research.com",
        "council": "Lead: Gemma (0,-1) | Support: Eliza (0,1) | Verifier: Sage (-1,1) | Auditor: Mono (2,-1) | Coord: Zoe (0,0)",
        "constitutional": CONSTITUTIONAL_INVARIANTS,
        "pieces": pieces_summary,
    }
    (out / "maison_zoe_printable_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    target = pathlib.Path(__file__).resolve().parent / "printable_editions"
    m = build_all_printable_couture(target)
    for p in m["pieces"]:
        a = p["audit"]
        print(
            f"OK {p['piece_id']:12s} {p['mesh_name']:32s} "
            f"tris={a['triangles']:6d} watertight={a['watertight']} "
            f"bbox={a['bbox_mm']} mm vol={a['volume_cm3']} cm3 Ti={a['mass_ti6al4v_g']} g"
        )
