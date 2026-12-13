"""R7: Natural Philosophy & Biomimetics Sketchbook (pure Python stdlib).

Pure-math interactive bio-inspired engineering lab supporting 5 biological
structures:
  1. nautilus   (equiangular logarithmic spiral cam)
  2. dragonfly  (Voronoi / structural truss wing mesh)
  3. maple      (samara autorotation airfoil; alias: maple_seed)
  4. honeycomb  (hexagonal cell lattice)
  5. cajal      (dendritic branching tree coupon; alias: cajal_tree)

Exports 19th-century museum .SVG, 72-column 2x4 Unicode Braille plates,
JSON metadata with epistemic invariants, and watertight binary .STL coupons
via stl_watertight.SolidMesh (100% pure stdlib, works with numpy=None).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import random
import struct
import sys
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import creative_common as cc
import stl_watertight as sw

__all__ = [
    "STRUCTURES",
    "STRUCTURE_ALIASES",
    "resolve_structure",
    "generate_specimen",
    "build_mesh",
    "render_museum_svg",
    "render_braille",
]

STRUCTURES: tuple[str, ...] = ("nautilus", "dragonfly", "maple", "honeycomb", "cajal")
STRUCTURE_ALIASES: dict[str, str] = {
    "maple_seed": "maple",
    "cajal_tree": "cajal",
}


def resolve_structure(name: str) -> str:
    """Normalize structure name or alias, raising ValueError if unknown."""
    if not isinstance(name, str):
        raise ValueError(f"structure must be str, got {type(name).__name__}")
    key = name.strip().lower()
    key = STRUCTURE_ALIASES.get(key, key)
    if key not in STRUCTURES:
        valid = ", ".join(STRUCTURES) + " (aliases: maple_seed, cajal_tree)"
        raise ValueError(f"Unknown biomimetic structure {name!r}; expected {valid}")
    return key


@dataclass
class _Specimen2D:
    """2D museum projection lines/polygons/circles derived directly from 3D geometry."""

    structure: str
    title: str
    latin_name: str
    plate_num: str
    formula: str
    caption: str
    sister_id: str
    bounds: tuple[float, float, float, float]  # xmin, ymin, xmax, ymax in mm
    polygons: list[tuple[list[tuple[float, float]], str, str | None, float]] = field(default_factory=list)
    lines: list[tuple[float, float, float, float, str, float]] = field(default_factory=list)
    circles: list[tuple[float, float, float, str, str | None, float]] = field(default_factory=list)


def _add_oriented_strut(
    mesh: sw.SolidMesh,
    p0: tuple[float, float],
    p1: tuple[float, float],
    width: float,
    z0: float,
    z1: float,
    *,
    inset0: float = 0.0,
    inset1: float = 0.0,
) -> bool:
    """Add a closed 3D rectangular prism strut trimmed strictly inside endpoint nodes."""
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length <= inset0 + inset1 + 0.6:
        return False
    ux, uy = dx / length, dy / length
    ax = p0[0] + ux * inset0
    ay = p0[1] + uy * inset0
    bx = p1[0] - ux * inset1
    by = p1[1] - uy * inset1
    mx = 0.5 * (ax + bx)
    my = 0.5 * (ay + by)
    seg_len = math.hypot(bx - ax, by - ay)
    if seg_len <= 0.5:
        return False
    ang_deg = math.degrees(math.atan2(dy, dx))
    hw = max(0.35, 0.5 * width)
    mesh.add_box(
        mx - 0.5 * seg_len,
        my - hw,
        z0,
        mx + 0.5 * seg_len,
        my + hw,
        z1,
        rot_z_deg=ang_deg,
        cx=mx,
        cy=my,
    )
    return True


def _build_nautilus(
    *,
    turns: float,
    thickness: float,
    depth: int,
    cells: int,
    scale: float,
) -> tuple[sw.SolidMesh, _Specimen2D]:
    del depth, cells
    s = max(0.4, min(3.0, float(scale)))
    t_turns = max(1.0, min(3.5, float(turns)))
    thick = max(1.0, min(10.0, float(thickness)))

    r_bore = 3.0 * s
    r_base = 34.0 * s
    z_base = max(1.1, 0.55 * thick * s)
    h_rib = max(2.0, 1.8 * thick * s)

    mesh = sw.SolidMesh()
    # Bored circular base disc (solid annulus: r_in=r_bore, r_out=r_base)
    mesh.add_annulus(r_bore, r_base, 0.0, z_base, segs=64)

    # Central drive collar (offset slightly outside r_bore so no boundary edge sharing)
    mesh.add_tube(3.3 * s, 5.4 * s, z_base - 0.42, z_base + h_rib + 0.9, segs=48)

    # Equiangular logarithmic spiral cam scroll: r(theta) = a * exp(b * theta)
    a = 6.2 * s
    r_end = r_base - 2.6 * s
    theta_max = 2.0 * math.pi * t_turns
    b = math.log(max(1.4, r_end / a)) / theta_max
    w_half = max(0.70, 0.42 * thick * s)
    n_steps = max(40, int(round(t_turns * 36)))
    z_bot = z_base - 0.30
    z_top = z_base + h_rib

    rings: list[list[tuple[float, float, float]]] = []
    centerline: list[tuple[float, float]] = []
    for k in range(n_steps + 1):
        th = (theta_max * k) / n_steps
        r = a * math.exp(b * th)
        ct, st = math.cos(th), math.sin(th)
        cx, cy = r * ct, r * st
        centerline.append((cx, cy))
        r_in = max(5.6 * s, r - w_half)
        r_out = r + w_half
        rings.append([
            (r_in * ct, r_in * st, z_bot),
            (r_out * ct, r_out * st, z_bot),
            (r_out * ct, r_out * st, z_top),
            (r_in * ct, r_in * st, z_top),
        ])
    mesh.add_lofted_rings(rings, cap_ends=True)

    # Chamber septa struts across consecutive spiral whorls
    n_septa = max(4, min(18, int(round(t_turns * 5))))
    septa_lines: list[tuple[float, float, float, float]] = []
    for j in range(1, n_septa + 1):
        th = (theta_max * j) / (n_septa + 0.5)
        r_outer = a * math.exp(b * th)
        th_prev = th - 2.0 * math.pi
        r_inner = a * math.exp(b * th_prev) if th_prev >= 0.0 else 5.2 * s
        if r_outer - r_inner > 3.2 * s:
            ct, st = math.cos(th), math.sin(th)
            p0 = (r_inner * ct, r_inner * st)
            p1 = (r_outer * ct, r_outer * st)
            _add_oriented_strut(
                mesh,
                p0,
                p1,
                max(1.0, 0.85 * w_half),
                z_base - 0.36,
                z_base + h_rib * 0.68,
                inset0=0.45 * s,
                inset1=0.45 * s,
            )
            septa_lines.append((p0[0], p0[1], p1[0], p1[1]))

    spec = _Specimen2D(
        structure="nautilus",
        title="NAUTILUS POMPILIUS · LOGARITHMIC CAM",
        latin_name="Nautilus pompilius (Equiangular Spiral)",
        plate_num="FIG. I · CEPHALOPOD CAM",
        formula=f"r(theta) = {a:.1f} * exp({b:.3f}*theta), turns={t_turns:.2f}",
        caption=f"Logarithmic spiral cam · {t_turns:.2f} turns · {n_septa} chamber septa · {r_bore*2:.1f} mm bore",
        sister_id="flora",
        bounds=(-r_base, -r_base, r_base, r_base),
    )
    spec.circles.append((0.0, 0.0, r_base, "#221e1a", "#efe6d1", 1.5))
    spec.circles.append((0.0, 0.0, r_bore, "#221e1a", "#ffffff", 1.2))
    spec.circles.append((0.0, 0.0, 5.4 * s, "#1d5b6b", None, 1.0))
    for i in range(len(centerline) - 1):
        spec.lines.append((centerline[i][0], centerline[i][1], centerline[i + 1][0], centerline[i + 1][1], "#b84a39", 2.0))
    for x0, y0, x1, y1 in septa_lines:
        spec.lines.append((x0, y0, x1, y1, "#1d5b6b", 1.1))

    return mesh, spec


def _clip_poly_halfplane(
    poly: list[tuple[float, float]],
    nx: float,
    ny: float,
    d: float,
) -> list[tuple[float, float]]:
    """Clip 2D convex polygon to half-plane nx*x + ny*y <= d."""
    if not poly:
        return []
    out: list[tuple[float, float]] = []
    n = len(poly)
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        da = nx * a[0] + ny * a[1] - d
        db = nx * b[0] + ny * b[1] - d
        in_a = da <= 1e-9
        in_b = db <= 1e-9
        if in_a and in_b:
            out.append(b)
        elif in_a and not in_b:
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        elif not in_a and in_b:
            t = da / (da - db)
            out.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            out.append(b)
    return out


def _point_in_poly(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if ((y0 > y) != (y1 > y)) and (x < (x1 - x0) * (y - y0) / ((y1 - y0) or 1e-12) + x0):
            inside = not inside
    return inside


def _build_dragonfly(
    *,
    turns: float,
    thickness: float,
    depth: int,
    cells: int,
    scale: float,
) -> tuple[sw.SolidMesh, _Specimen2D]:
    del turns, depth
    s = max(0.4, min(3.0, float(scale)))
    thick = max(1.0, min(10.0, float(thickness)))
    n_cells = max(2, min(8, int(cells)))
    n_seeds = max(8, min(32, n_cells * 5))

    span = 76.0 * s
    chord = 24.0 * s
    z_base = max(1.0, 0.48 * thick * s)
    h_rib = max(1.6, 0.85 * thick * s)

    # Smooth airfoil wing planform polygon (convex-ish rounded dragonfly forewing)
    planform: list[tuple[float, float]] = []
    n_pts = 28
    for i in range(n_pts):
        th = (2.0 * math.pi * i) / n_pts
        u = 0.5 * (1.0 + math.cos(th))  # 0..1 along span
        x = (u - 0.5) * span
        # Taper toward root (u=0) and rounded tip (u=1)
        envelope = math.sin(math.pi * (0.12 + 0.80 * u))
        half_c = chord * (0.22 + 0.34 * envelope)
        y = half_c * math.sin(th) + 1.8 * s * math.sin(math.pi * u)
        planform.append((x, y))

    mesh = sw.SolidMesh()
    mesh.add_extruded_polygon(planform, 0.0, z_base)

    # Leading-edge costal spar along upper wing margin
    spar_rings: list[list[tuple[float, float, float]]] = []
    z_spar_bot = z_base - 0.38
    z_spar_top = z_base + h_rib + 0.55
    for k in range(16):
        u = 0.06 + 0.88 * (k / 15.0)
        x = (u - 0.5) * span
        y_top = chord * (0.22 + 0.34 * math.sin(math.pi * (0.12 + 0.80 * u))) + 1.8 * s * math.sin(math.pi * u) - 1.6 * s
        hw = max(0.6, (1.25 - 0.45 * u) * s)
        spar_rings.append([
            (x, y_top - hw, z_spar_bot),
            (x, y_top + hw, z_spar_bot),
            (x, y_top + hw, z_spar_top),
            (x, y_top - hw, z_spar_top),
        ])
    mesh.add_lofted_rings(spar_rings, cap_ends=True)

    # Seed Voronoi centers strictly inside wing planform
    rng = random.Random(1899 + n_seeds * 17)
    seeds: list[tuple[float, float]] = []
    for i in range(n_seeds):
        u = (i + 0.5) / n_seeds
        sx = (u - 0.5) * span * 0.80
        sy = rng.uniform(-0.22, 0.22) * chord
        if _point_in_poly(sx, sy, planform):
            seeds.append((sx, sy))
        else:
            seeds.append((sx * 0.7, 0.0))

    # Compute Voronoi cells via half-plane clipping against wing inset polygon
    inset_box = [
        (-span * 0.43, -chord * 0.38),
        (span * 0.43, -chord * 0.38),
        (span * 0.43, chord * 0.36),
        (-span * 0.43, chord * 0.36),
    ]
    raw_edges: list[tuple[tuple[float, float], tuple[float, float]]] = []
    for i, si in enumerate(seeds):
        poly = list(inset_box)
        for j, sj in enumerate(seeds):
            if i == j:
                continue
            nx = sj[0] - si[0]
            ny = sj[1] - si[1]
            d = 0.5 * (sj[0] * sj[0] + sj[1] * sj[1] - si[0] * si[0] - si[1] * si[1])
            poly = _clip_poly_halfplane(poly, nx, ny, d)
            if len(poly) < 3:
                break
        if len(poly) >= 3:
            for k in range(len(poly)):
                a = poly[k]
                b = poly[(k + 1) % len(poly)]
                if _point_in_poly(0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]), planform):
                    raw_edges.append((a, b))

    # Deduplicate vertices within merge_tol >= 1.5 mm
    merge_tol = 1.65 * s
    nodes: list[tuple[float, float]] = []

    def _merge_vertex(pt: tuple[float, float]) -> int:
        for idx, np_pt in enumerate(nodes):
            if math.hypot(pt[0] - np_pt[0], pt[1] - np_pt[1]) < merge_tol:
                return idx
        nodes.append(pt)
        return len(nodes) - 1

    unique_edges: set[tuple[int, int]] = set()
    for a, b in raw_edges:
        ia = _merge_vertex(a)
        ib = _merge_vertex(b)
        if ia != ib:
            pair = (ia, ib) if ia < ib else (ib, ia)
            unique_edges.add(pair)

    w_rib = max(0.85, 0.48 * thick * s)
    r_node = max(0.90, 0.72 * w_rib)
    z_node_bot = z_base - 0.42
    z_node_top = z_base + h_rib + 0.32
    z_strut_bot = z_base - 0.30
    z_strut_top = z_base + h_rib

    active_nodes: set[int] = set()
    drawn_lines: list[tuple[float, float, float, float]] = []
    for sidx, (ia, ib) in enumerate(sorted(unique_edges)):
        pa = nodes[ia]
        pb = nodes[ib]
        dz_b = (sidx + 1) * 0.0013
        dz_t = (sidx + 1) * 0.0017
        if _add_oriented_strut(
            mesh,
            pa,
            pb,
            w_rib,
            z_strut_bot + (dz_b % 0.08),
            z_strut_top - (dz_t % 0.08),
            inset0=0.35 * r_node,
            inset1=0.35 * r_node,
        ):
            active_nodes.add(ia)
            active_nodes.add(ib)
            drawn_lines.append((pa[0], pa[1], pb[0], pb[1]))

    for idx in sorted(active_nodes):
        nx, ny = nodes[idx]
        mesh.add_cylinder(r_node, z_node_bot, z_node_top, segs=14, cx=nx, cy=ny)

    spec = _Specimen2D(
        structure="dragonfly",
        title="ANISOPTERA WING · VORONOI TRUSS",
        latin_name="Anisoptera (Odonata Venation Truss)",
        plate_num="FIG. II · WING MEMBRANE",
        formula=f"Voronoi cells={len(seeds)}, nodes={len(active_nodes)}, ribs={len(drawn_lines)}",
        caption=f"Voronoi venation wing truss · {len(drawn_lines)} struts · span={span:.1f} mm",
        sister_id="tetra",
        bounds=(-span * 0.55, -chord * 0.65, span * 0.55, chord * 0.65),
    )
    spec.polygons.append((planform, "#221e1a", "#edf3ef", 1.5))
    for x0, y0, x1, y1 in drawn_lines:
        spec.lines.append((x0, y0, x1, y1, "#1d5b6b", 1.15))
    for idx in sorted(active_nodes):
        spec.circles.append((nodes[idx][0], nodes[idx][1], r_node * 0.55, "#b84a39", "#c6983a", 0.7))

    return mesh, spec


def _build_maple(
    *,
    turns: float,
    thickness: float,
    depth: int,
    cells: int,
    scale: float,
) -> tuple[sw.SolidMesh, _Specimen2D]:
    del turns, depth, cells
    s = max(0.4, min(3.0, float(scale)))
    thick = max(1.0, min(10.0, float(thickness)))

    span = 72.0 * s
    chord_max = 21.0 * s
    min_tip_chord = max(2.8, 3.6 * s)
    min_te_thick = max(0.90, 0.40 * thick * s)
    max_camber_thick = max(2.2, 1.35 * thick * s)

    mesh = sw.SolidMesh()

    # Lofted flat-bottomed cambered samara wing blade
    n_span = 22
    wing_rings: list[list[tuple[float, float, float]]] = []
    outline_top: list[tuple[float, float]] = []
    outline_bot: list[tuple[float, float]] = []

    for i in range(n_span + 1):
        u = i / n_span
        x = u * span
        # Samara planform: narrow at nutlet root, widest at u~0.68, rounded tip >= min_tip_chord
        c = min_tip_chord + (chord_max - min_tip_chord) * math.sin(math.pi * (0.08 + 0.84 * u)) ** 0.85
        y_le = 3.5 * s * (1.0 - u) + 1.4 * s * math.sin(math.pi * u)
        y_te = y_le - c
        outline_top.append((x, y_le))
        outline_bot.append((x, y_te))

        t_max = max(min_te_thick + 0.5, max_camber_thick * (1.0 - 0.52 * u))
        twist_rad = math.radians(7.5 * u)
        ctw, stw = math.cos(twist_rad), math.sin(twist_rad)
        ymid = 0.5 * (y_le + y_te)

        # 6-point closed airfoil loop (CCW in YZ cross-section)
        profile_yz = [
            (y_le, 0.35 * min_te_thick),
            (y_le - 0.25 * c, t_max),
            (y_le - 0.65 * c, 0.72 * t_max),
            (y_te, min_te_thick),
            (y_te, 0.0),
            (y_le - 0.35 * c, 0.0),
        ]
        ring: list[tuple[float, float, float]] = []
        for py, pz in profile_yz:
            dy = py - ymid
            ry = ymid + dy * ctw - pz * stw
            rz = max(0.0, dy * stw + pz * ctw) + 0.15
            # Shift slightly upward so trailing edge remains strictly >= 0.8 mm thick
            if pz > 0.0:
                rz = max(rz, min_te_thick + 0.15)
            else:
                rz = 0.05
            ring.append((x, ry, rz))
        wing_rings.append(ring)

    mesh.add_lofted_rings(wing_rings, cap_ends=True)

    # Weighted seed nutlet pod at root (x in [-4*s, 11*s]) overlapping wing root
    pod_rings: list[list[tuple[float, float, float]]] = []
    n_pod_x = 12
    n_pod_seg = 16
    for ix in range(n_pod_x + 1):
        v = ix / n_pod_x
        px = -4.0 * s + 15.0 * s * v
        rad_y = max(1.2, 4.8 * s * math.sin(math.pi * (0.14 + 0.72 * v)))
        rad_z = max(1.0, (2.2 + 0.6 * thick) * s * math.sin(math.pi * (0.14 + 0.72 * v)))
        cy_pod = 2.0 * s
        cz_pod = rad_z * 0.85 + 0.2
        ring = []
        for k in range(n_pod_seg):
            ang = (2.0 * math.pi * k) / n_pod_seg
            ring.append((px, cy_pod + rad_y * math.cos(ang), max(0.0, cz_pod + rad_z * math.sin(ang))))
        pod_rings.append(ring)
    mesh.add_lofted_rings(pod_rings, cap_ends=True)

    wing_poly = outline_top + list(reversed(outline_bot))
    spec = _Specimen2D(
        structure="maple",
        title="ACER SAMARA · AUTOROTATION AIRFOIL",
        latin_name="Acer saccharum (Samara Wing)",
        plate_num="FIG. III · AERODYNAMIC SAMARA",
        formula=f"span={span:.1f}mm, max_chord={chord_max:.1f}mm, min_te={min_te_thick:.2f}mm",
        caption=f"Cambered samara airfoil + weighted nutlet pod · span={span:.1f} mm",
        sister_id="flora",
        bounds=(-6.0 * s, -chord_max * 0.95, span * 1.04, chord_max * 0.45),
    )
    spec.polygons.append((wing_poly, "#221e1a", "#f4ecd6", 1.5))
    spec.circles.append((3.5 * s, 2.0 * s, 4.8 * s, "#b84a39", "#d8b47c", 1.2))
    # Dorsal venation lines
    for frac in (0.25, 0.50, 0.75):
        idx = int(frac * n_span)
        spec.lines.append((2.0 * s, 2.0 * s, outline_bot[idx][0], outline_bot[idx][1] + 1.0 * s, "#1d5b6b", 0.9))

    return mesh, spec


def _build_honeycomb(
    *,
    turns: float,
    thickness: float,
    depth: int,
    cells: int,
    scale: float,
) -> tuple[sw.SolidMesh, _Specimen2D]:
    del turns
    s = max(0.4, min(3.0, float(scale)))
    thick = max(1.0, min(10.0, float(thickness)))
    n_cells = max(1, min(6, int(cells)))
    n_depth = max(1, min(6, int(depth)))

    rings = 1 if n_cells <= 2 else (2 if n_cells <= 4 else 3)
    cell_r = 7.6 * s if rings <= 2 else 6.2 * s
    wall_w = max(1.1, 0.72 * thick * s)
    r_node = 0.62 * wall_w
    z_base = max(1.0, 0.5 * thick * s)
    h_wall = max(2.0, 2.0 * n_depth * s + 0.5 * thick * s)

    # Axial hex centers (flat-topped)
    centers: list[tuple[float, float]] = []
    for q in range(-rings, rings + 1):
        for r in range(-rings, rings + 1):
            if abs(q + r) <= rings:
                cx = cell_r * 1.5 * q
                cy = cell_r * math.sqrt(3.0) * (r + 0.5 * q)
                centers.append((cx, cy))

    # Base hexagon covering entire lattice
    outer_r = (rings * 1.75 + 1.25) * cell_r
    base_hex = [
        (outer_r * math.cos(math.radians(60 * k)), outer_r * math.sin(math.radians(60 * k)))
        for k in range(6)
    ]

    mesh = sw.SolidMesh()
    mesh.add_extruded_polygon(base_hex, 0.0, z_base)

    # Deduplicate hex corners and edges cleanly
    node_map: dict[tuple[int, int], int] = {}
    nodes: list[tuple[float, float]] = []
    unique_edges: set[tuple[int, int]] = set()

    def _get_node(px: float, py: float) -> int:
        key = (round(px * 20.0), round(py * 20.0))
        if key not in node_map:
            node_map[key] = len(nodes)
            nodes.append((px, py))
        return node_map[key]

    for cx, cy in centers:
        corner_ids: list[int] = []
        for k in range(6):
            ang = math.radians(60 * k)
            corner_ids.append(_get_node(cx + cell_r * math.cos(ang), cy + cell_r * math.sin(ang)))
        for k in range(6):
            a = corner_ids[k]
            b = corner_ids[(k + 1) % 6]
            pair = (a, b) if a < b else (b, a)
            unique_edges.add(pair)

    z_node_bot = z_base - 0.42
    z_node_top = z_base + h_wall + 0.34
    z_strut_bot = z_base - 0.30
    z_strut_top = z_base + h_wall

    for nx, ny in nodes:
        mesh.add_cylinder(r_node, z_node_bot, z_node_top, segs=12, cx=nx, cy=ny)

    drawn_lines: list[tuple[float, float, float, float]] = []
    for sidx, (ia, ib) in enumerate(sorted(unique_edges)):
        pa, pb = nodes[ia], nodes[ib]
        dz_b = (sidx + 1) * 0.0013
        dz_t = (sidx + 1) * 0.0017
        if _add_oriented_strut(
            mesh,
            pa,
            pb,
            wall_w,
            z_strut_bot + (dz_b % 0.08),
            z_strut_top - (dz_t % 0.08),
            inset0=0.35 * r_node,
            inset1=0.35 * r_node,
        ):
            drawn_lines.append((pa[0], pa[1], pb[0], pb[1]))

    spec = _Specimen2D(
        structure="honeycomb",
        title="APIS MELLIFERA · HEXAGONAL LATTICE",
        latin_name="Apis mellifera (120-deg Minimal Wall)",
        plate_num="FIG. IV · CELLULAR LATTICE",
        formula=f"rings={rings}, cells={len(centers)}, wall={wall_w:.2f}mm, h={h_wall:.1f}mm",
        caption=f"Hexagonal cellular lattice · {len(centers)} cells · {len(drawn_lines)} shared walls",
        sister_id="zoe",
        bounds=(-outer_r, -outer_r, outer_r, outer_r),
    )
    spec.polygons.append((base_hex, "#221e1a", "#f5ebd2", 1.5))
    for x0, y0, x1, y1 in drawn_lines:
        spec.lines.append((x0, y0, x1, y1, "#c6983a", 2.0))
        spec.lines.append((x0, y0, x1, y1, "#221e1a", 0.7))

    return mesh, spec


def _build_cajal(
    *,
    turns: float,
    thickness: float,
    depth: int,
    cells: int,
    scale: float,
) -> tuple[sw.SolidMesh, _Specimen2D]:
    del turns, cells
    s = max(0.4, min(3.0, float(scale)))
    thick = max(1.0, min(10.0, float(thickness)))
    n_depth = max(1, min(5, int(depth)))

    r_disc = 34.0 * s
    z_base = max(1.0, 0.50 * thick * s)
    h_tree = max(2.2, 1.45 * thick * s)

    mesh = sw.SolidMesh()
    mesh.add_cylinder(r_disc, 0.0, z_base, segs=64)

    soma_x, soma_y = 0.0, -r_disc * 0.58
    r_soma = max(2.4, 3.2 * s)
    mesh.add_cylinder(r_soma, z_base - 0.42, z_base + h_tree + 0.75, segs=24, cx=soma_x, cy=soma_y)

    # Iterative dendritic branching tree (no recursion)
    spread = math.radians(26.0)
    trunk_w = max(1.4, 1.05 * thick * s)
    trunk_len = 16.0 * s
    # (x0, y0, angle_rad, length, width, level)
    queue: list[tuple[float, float, float, float, float, int]] = [
        (soma_x, soma_y, math.pi * 0.5, trunk_len, trunk_w, 0),
    ]
    nodes: list[tuple[float, float, float, int]] = [(soma_x, soma_y, r_soma * 0.7, 0)]
    branches: list[tuple[tuple[float, float], tuple[float, float], float, int]] = []
    idx = 0
    while idx < len(queue) and len(branches) < 120:
        x0, y0, ang, length, width, lvl = queue[idx]
        idx += 1
        x1 = x0 + length * math.cos(ang)
        y1 = y0 + length * math.sin(ang)
        # Keep strictly inside medallion disc with margin
        if math.hypot(x1, y1) > r_disc - 3.0 * s:
            scale_in = (r_disc - 3.2 * s) / max(1e-6, math.hypot(x1, y1))
            x1 *= scale_in
            y1 *= scale_in
        r_node = max(0.85, 0.65 * width)
        nodes.append((x1, y1, r_node, lvl + 1))
        branches.append(((x0, y0), (x1, y1), width, lvl))

        if lvl + 1 < n_depth and length > 4.2 * s:
            for sign in (-1.0, 1.0):
                child_ang = ang + sign * spread * (0.9 + 0.08 * lvl)
                child_len = length * 0.72
                child_w = max(1.0, width * 0.74)
                queue.append((x1, y1, child_ang, child_len, child_w, lvl + 1))

    for nx, ny, rn, lvl in nodes[1:]:
        z_top = z_base + h_tree * (0.86 ** lvl) + 0.34
        mesh.add_cylinder(rn, z_base - 0.42, z_top, segs=12, cx=nx, cy=ny)

    for sidx, (p0, p1, w, lvl) in enumerate(branches):
        dz_b = (sidx + 1) * 0.0013
        dz_t = (sidx + 1) * 0.0017
        z_top = z_base + h_tree * (0.86 ** lvl) - (dz_t % 0.08)
        inset = max(0.35, 0.32 * w)
        _add_oriented_strut(
            mesh,
            p0,
            p1,
            max(0.95, w),
            z_base - 0.30 + (dz_b % 0.08),
            z_top,
            inset0=inset,
            inset1=inset,
        )

    spec = _Specimen2D(
        structure="cajal",
        title="CAJAL PYRAMIDAL NEURON · ARBOR",
        latin_name="Ramón y Cajal Dendritic Tree",
        plate_num="FIG. V · GOLGI DENDRITE",
        formula=f"depth={n_depth}, branches={len(branches)}, decay=0.72",
        caption=f"Dendritic arborization coupon · depth={n_depth} · {len(branches)} branches · r={r_disc:.1f} mm",
        sister_id="flora",
        bounds=(-r_disc, -r_disc, r_disc, r_disc),
    )
    spec.circles.append((0.0, 0.0, r_disc, "#221e1a", "#f4ecd8", 1.5))
    spec.circles.append((soma_x, soma_y, r_soma, "#221e1a", "#b84a39", 1.2))
    for p0, p1, w, _lvl in branches:
        spec.lines.append((p0[0], p0[1], p1[0], p1[1], "#221e1a", max(1.0, w * 0.9)))
    for nx, ny, rn, lvl in nodes[1:]:
        if lvl >= n_depth:
            spec.circles.append((nx, ny, rn * 0.65, "#b84a39", "#c6983a", 0.8))

    return mesh, spec


def _build_specimen_internal(
    structure: str,
    *,
    turns: float = 2.2,
    thickness: float = 2.4,
    depth: int = 3,
    cells: int = 3,
    scale: float = 1.0,
) -> tuple[sw.SolidMesh, _Specimen2D]:
    canon = resolve_structure(structure)
    if canon == "nautilus":
        return _build_nautilus(turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale)
    if canon == "dragonfly":
        return _build_dragonfly(turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale)
    if canon == "maple":
        return _build_maple(turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale)
    if canon == "honeycomb":
        return _build_honeycomb(turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale)
    return _build_cajal(turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale)


def build_mesh(
    structure: str,
    *,
    turns: float = 2.2,
    thickness: float = 2.4,
    depth: int = 3,
    cells: int = 3,
    scale: float = 1.0,
) -> sw.SolidMesh:
    """Build watertight SolidMesh for the requested biological structure."""
    mesh, _ = _build_specimen_internal(
        structure, turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale
    )
    return mesh


def _encode_binary_stl_bytes(tris: list[tuple[tuple[float, float, float], ...]], header_label: str) -> bytes:
    clean = header_label.encode("ascii", errors="replace")[:80]
    header = clean.ljust(80, b" ")
    chunks = [header, struct.pack("<I", len(tris))]
    for v0, v1, v2 in tris:
        ax, ay, az = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
        bx, by, bz = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
        nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
        nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
        if nlen > 1e-12:
            nx, ny, nz = nx / nlen, ny / nlen, nz / nlen
        else:
            nx, ny, nz = 0.0, 0.0, 0.0
        chunks.append(
            struct.pack(
                "<12fH",
                nx, ny, nz,
                v0[0], v0[1], v0[2],
                v1[0], v1[1], v1[2],
                v2[0], v2[1], v2[2],
                0,
            )
        )
    return b"".join(chunks)


def render_museum_svg(
    spec: _Specimen2D,
    mesh_report: dict[str, Any],
    *,
    width: int = 800,
    height: int = 620,
) -> str:
    """Render a 19th-century natural-history museum plate SVG."""
    xmin, ymin, xmax, ymax = spec.bounds
    span_x = max(1e-6, xmax - xmin)
    span_y = max(1e-6, ymax - ymin)
    pad_l, pad_r, pad_t, pad_b = 70.0, 70.0, 90.0, 130.0
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b
    sc = min(plot_w / span_x, plot_h / span_y)
    cx_mm = 0.5 * (xmin + xmax)
    cy_mm = 0.5 * (ymin + ymax)
    cx_px = width * 0.5
    cy_px = pad_t + plot_h * 0.5

    def _px(x: float) -> float:
        return cx_px + (x - cx_mm) * sc

    def _py(y: float) -> float:
        return cy_px - (y - cy_mm) * sc

    vol = mesh_report["signed_volume_cm3"]
    tris = mesh_report["triangles"]
    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'  <title>{xml_escape(spec.title)}</title>',
        f'  <desc>{xml_escape(spec.caption)} | executed=false sentience_claimed=false cure_claim=false tokens_used=0</desc>',
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#f5efe0" />',
        f'  <rect x="18" y="18" width="{width-36}" height="{height-36}" fill="none" stroke="#221e1a" stroke-width="1.6" />',
        f'  <rect x="26" y="26" width="{width-52}" height="{height-52}" fill="none" stroke="#6b6052" stroke-width="0.9" />',
        f'  <text x="44" y="54" fill="#6b6052" font-family="Georgia, serif" font-size="13" letter-spacing="1.2">{xml_escape(spec.plate_num)}</text>',
        f'  <text x="{width-44}" y="54" text-anchor="end" fill="#1d5b6b" font-family="monospace" font-size="11">WATERTIGHT · {tris} TRIS · {vol:.3f} cm^3</text>',
        f'  <line x1="44" y1="66" x2="{width-44}" y2="66" stroke="#c8bea8" stroke-width="0.9" />',
    ]

    for poly, s_col, f_col, lw in spec.polygons:
        pstr = " ".join(f"{_px(x):.2f},{_py(y):.2f}" for x, y in poly)
        parts.append(
            f'  <polygon points="{pstr}" fill="{f_col or "none"}" stroke="{s_col}" stroke-width="{lw:.2f}" stroke-linejoin="round" />'
        )
    for x0, y0, x1, y1, col, lw in spec.lines:
        parts.append(
            f'  <line x1="{_px(x0):.2f}" y1="{_py(y0):.2f}" x2="{_px(x1):.2f}" y2="{_py(y1):.2f}" '
            f'stroke="{col}" stroke-width="{lw:.2f}" stroke-linecap="round" />'
        )
    for ccx, ccy, rr, s_col, f_col, lw in spec.circles:
        parts.append(
            f'  <circle cx="{_px(ccx):.2f}" cy="{_py(ccy):.2f}" r="{max(1.0, rr * sc):.2f}" '
            f'fill="{f_col or "none"}" stroke="{s_col}" stroke-width="{lw:.2f}" />'
        )

    # 10 mm engineering scale bar
    bar_mm = 10.0
    bar_px = bar_mm * sc
    bx1 = width - 48.0
    bx0 = bx1 - bar_px
    by = height - 88.0
    parts.extend([
        f'  <line x1="{bx0:.1f}" y1="{by:.1f}" x2="{bx1:.1f}" y2="{by:.1f}" stroke="#221e1a" stroke-width="2" />',
        f'  <line x1="{bx0:.1f}" y1="{by-5:.1f}" x2="{bx0:.1f}" y2="{by+5:.1f}" stroke="#221e1a" stroke-width="1.4" />',
        f'  <line x1="{bx1:.1f}" y1="{by-5:.1f}" x2="{bx1:.1f}" y2="{by+5:.1f}" stroke="#221e1a" stroke-width="1.4" />',
        f'  <text x="{0.5*(bx0+bx1):.1f}" y="{by-8:.1f}" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="10">10 mm</text>',
        f'  <text x="{width*0.5:.1f}" y="{height-76:.1f}" text-anchor="middle" fill="#221e1a" font-family="Georgia, serif" font-weight="bold" font-size="16">{xml_escape(spec.title)}</text>',
        f'  <text x="{width*0.5:.1f}" y="{height-56:.1f}" text-anchor="middle" fill="#1d5b6b" font-family="monospace" font-size="11">{xml_escape(spec.latin_name)} · {xml_escape(spec.formula)}</text>',
        f'  <text x="{width*0.5:.1f}" y="{height-38:.1f}" text-anchor="middle" fill="#6b6052" font-family="monospace" font-size="9.5">executed=false | sentience_claimed=false | cure_claim=false | tokens_used=0</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def render_braille(spec: _Specimen2D, *, cols: int = 72, rows_chars: int = 24) -> str:
    """Render 2D museum projection onto a 72-column 2x4 Unicode Braille plate."""
    canvas = cc.BrailleCanvas(cols=cols, rows_chars=rows_chars)
    xmin, ymin, xmax, ymax = spec.bounds
    span_x = max(1e-6, xmax - xmin)
    span_y = max(1e-6, ymax - ymin)
    sc = min((canvas.width - 8) / span_x, (canvas.height - 6) / span_y)
    cx_mm = 0.5 * (xmin + xmax)
    cy_mm = 0.5 * (ymin + ymax)
    cx_b = canvas.width * 0.5
    cy_b = canvas.height * 0.5

    def _bx(x: float) -> float:
        return cx_b + (x - cx_mm) * sc

    def _by(y: float) -> float:
        return cy_b - (y - cy_mm) * sc

    for poly, _scol, _fcol, _lw in spec.polygons:
        for i in range(len(poly)):
            p0, p1 = poly[i], poly[(i + 1) % len(poly)]
            canvas.draw_line(_bx(p0[0]), _by(p0[1]), _bx(p1[0]), _by(p1[1]), on=True, thickness=1.1)

    for x0, y0, x1, y1, _col, lw in spec.lines:
        canvas.draw_line(_bx(x0), _by(y0), _bx(x1), _by(y1), on=True, thickness=max(1.0, min(1.5, lw)))

    for ccx, ccy, rr, _scol, fcol, _lw in spec.circles:
        rb = rr * sc
        if rb >= 1.5:
            canvas.draw_circle(_bx(ccx), _by(ccy), rb, fill=(fcol is not None and rb < 3.0), on=True)

    return canvas.render(border=True, title=spec.title)


def generate_specimen(
    structure: str,
    *,
    turns: float = 2.2,
    thickness: float = 2.4,
    depth: int = 3,
    cells: int = 3,
    scale: float = 1.0,
) -> dict[str, Any]:
    """Generate watertight SolidMesh, STL bytes, museum SVG, 72-col Braille, and epistemic metadata."""
    mesh, spec = _build_specimen_internal(
        structure, turns=turns, thickness=thickness, depth=depth, cells=cells, scale=scale
    )
    tris = mesh.triangles
    report = sw.verify_mesh(tris, _force_stdlib=True)
    if not report["watertight"] or report["signed_volume_cm3"] <= 0.0:
        raise RuntimeError(f"Generated non-watertight mesh for {structure}: {report}")
    stl_bytes = _encode_binary_stl_bytes(tris, f"Zoe Biomimetics: {spec.structure}")
    svg = render_museum_svg(spec, report)
    braille = render_braille(spec)
    meta = cc.epistemic_metadata(
        tool="biomimetics_sketchbook",
        structure=spec.structure,
        sister=spec.sister_id,
        triangles=report["triangles"],
        watertight=report["watertight"],
        signed_volume_cm3=report["signed_volume_cm3"],
    )
    return {
        "structure": spec.structure,
        "title": spec.title,
        "latin_name": spec.latin_name,
        "formula": spec.formula,
        "caption": spec.caption,
        "mesh": mesh,
        "mesh_report": report,
        "stl_bytes": stl_bytes,
        "svg": svg,
        "braille": braille,
        "metadata": meta,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="R7 Natural Philosophy & Biomimetics Sketchbook")
    p.add_argument(
        "--structure",
        default="nautilus",
        help="Biological structure: nautilus, dragonfly, maple (maple_seed), honeycomb, cajal (cajal_tree)",
    )
    p.add_argument("--out-dir", default=".", help="Output directory")
    p.add_argument("--svg", default=None, help="Explicit .svg output path")
    p.add_argument("--stl", default=None, help="Explicit .stl output path")
    p.add_argument("--braille", default=None, help="Explicit Braille .txt output path")
    p.add_argument("--json", default=None, help="Explicit metadata .json output path")
    p.add_argument("--format", choices=("all", "svg", "stl", "braille", "json"), default="all")
    p.add_argument("--all", action="store_true", help="Export all 5 biological structures into --out-dir")
    p.add_argument("--turns", type=float, default=2.2, help="Nautilus spiral turns (1.0..3.5)")
    p.add_argument("--thickness", type=float, default=2.4, help="Feature thickness / wall scale (mm)")
    p.add_argument("--depth", type=int, default=3, help="Tree branching depth / honeycomb wall height")
    p.add_argument("--cells", type=int, default=3, help="Voronoi/Honeycomb cell density parameter")
    p.add_argument("--scale", type=float, default=1.0, help="Uniform coupon scale factor")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    try:
        canon = resolve_structure(args.structure)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    targets = STRUCTURES if args.all else (canon,)

    for name in targets:
        res = generate_specimen(
            name,
            turns=args.turns,
            thickness=args.thickness,
            depth=args.depth,
            cells=args.cells,
            scale=args.scale,
        )
        explicit_only = any([args.svg, args.stl, args.braille, args.json]) and not args.all
        if args.svg or (not explicit_only and args.format in ("all", "svg")):
            svg_path = Path(args.svg) if (args.svg and not args.all) else (out_dir / f"{name}.svg")
            svg_path.parent.mkdir(parents=True, exist_ok=True)
            svg_path.write_text(res["svg"], encoding="utf-8")
        if args.stl or (not explicit_only and args.format in ("all", "stl")):
            stl_path = Path(args.stl) if (args.stl and not args.all) else (out_dir / f"{name}.stl")
            stl_path.parent.mkdir(parents=True, exist_ok=True)
            stl_path.write_bytes(res["stl_bytes"])
        if args.braille or (not explicit_only and args.format in ("all", "braille")):
            br_path = Path(args.braille) if (args.braille and not args.all) else (out_dir / f"{name}_braille.txt")
            br_path.parent.mkdir(parents=True, exist_ok=True)
            br_path.write_text(res["braille"] + "\n", encoding="utf-8")
        if args.json or (not explicit_only and args.format in ("all", "json")):
            js_path = Path(args.json) if (args.json and not args.all) else (out_dir / f"{name}.json")
            js_path.parent.mkdir(parents=True, exist_ok=True)
            summary = {
                "structure": res["structure"],
                "title": res["title"],
                "latin_name": res["latin_name"],
                "formula": res["formula"],
                "caption": res["caption"],
                "mesh_report": res["mesh_report"],
                "metadata": res["metadata"],
            }
            js_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
