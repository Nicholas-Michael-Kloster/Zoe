"""R4: Haeckel x Math "Factual-Aesthetic" Lithograph Studio (pure Python stdlib).

Generates 19th-century scientific lithograph plates across 4 procedural motif
families (radiolarian, cajal, phyllotaxis, girih) in vellum or blueprint palettes,
exporting crisp vector .SVG, pure-stdlib RGBA .PNG, and 72-column 2x4 Unicode
Braille plates with mathematical captions and epistemic metadata.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import json
import math
from pathlib import Path
import random
import sys
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import creative_common as cc

__all__ = [
    "GOLDEN_RATIO",
    "GOLDEN_ANGLE_DEG",
    "GOLDEN_ANGLE_RAD",
    "MOTIFS",
    "PALETTES",
    "deterministic_seed",
    "generate_plate",
    "render_svg",
    "render_png",
    "render_braille",
]

GOLDEN_RATIO: float = 1.61803398875
GOLDEN_ANGLE_DEG: float = 137.50776405
GOLDEN_ANGLE_RAD: float = math.radians(GOLDEN_ANGLE_DEG)

MOTIFS: tuple[str, ...] = ("radiolarian", "cajal", "phyllotaxis", "girih")

PALETTES: dict[str, dict[str, Any]] = {
    "vellum": {
        "name": "vellum",
        "bg": "#f5efe0",
        "bg_rgb": (245, 239, 224),
        "bg_edge": "#ebe1ca",
        "ink": "#221e1a",
        "ink_rgb": (34, 30, 26),
        "teal": "#1d5b6b",
        "teal_rgb": (29, 91, 107),
        "coral": "#b84a39",
        "coral_rgb": (184, 74, 57),
        "ochre": "#c6983a",
        "ochre_rgb": (198, 152, 58),
        "muted": "#6b6052",
        "muted_rgb": (107, 96, 82),
    },
    "blueprint": {
        "name": "blueprint",
        "bg": "#0e2c58",
        "bg_rgb": (14, 44, 88),
        "bg_edge": "#091c3e",
        "ink": "#ecf5ff",
        "ink_rgb": (236, 245, 255),
        "teal": "#8adaff",
        "teal_rgb": (138, 218, 255),
        "coral": "#ffdc80",
        "coral_rgb": (255, 220, 128),
        "ochre": "#72b8ff",
        "ochre_rgb": (114, 184, 255),
        "muted": "#9ab8dc",
        "muted_rgb": (154, 184, 220),
    },
}

# 5x7 crisp pixel bitmap font for pure-stdlib PNG headers/captions
_FONT_5X7: dict[str, tuple[str, ...]] = {
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10011", "10101", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "00100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "|": ("00100", "00100", "00100", "00100", "00100", "00100", "00100"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "[": ("01110", "01000", "01000", "01000", "01000", "01000", "01110"),
    "]": ("01110", "00010", "00010", "00010", "00010", "00010", "01110"),
    "^": ("00100", "01010", "10001", "00000", "00000", "00000", "00000"),
}


def deterministic_seed(concept: str) -> int:
    """Compute FNV-1a 32-bit deterministic seed matching ScientificVisualSubstrate."""
    if not isinstance(concept, str):
        raise ValueError(f"concept must be str, got {type(concept).__name__}")
    trimmed = concept.strip()
    if not trimmed:
        return 1899
    h = 0x811C9DC5
    for ch in trimmed.lower():
        h ^= ord(ch) & 0xFFFF
        h = (h * 16777619) & 0xFFFFFFFF
    return h & 0x7FFFFFFF


@dataclass
class _Scene:
    """Normalized [-1, 1] procedural vector scene feeding SVG, PNG, and Braille."""

    motif: str
    title: str
    plate_code: str
    caption: str
    formula: str
    sister_id: str
    seed: int
    order: int
    segments: list[tuple[float, float, float, float, str, float]] = field(default_factory=list)
    circles: list[tuple[float, float, float, str, str | None, float]] = field(default_factory=list)
    polylines: list[tuple[list[tuple[float, float]], str, float, bool]] = field(default_factory=list)
    beziers: list[tuple[float, float, float, float, float, float, str, float]] = field(default_factory=list)

    def add_line(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        role: str = "ink",
        width: float = 1.4,
    ) -> None:
        self.segments.append((x0, y0, x1, y1, role, width))

    def add_circle(
        self,
        cx: float,
        cy: float,
        r: float,
        stroke_role: str = "ink",
        fill_role: str | None = None,
        width: float = 1.2,
    ) -> None:
        self.circles.append((cx, cy, r, stroke_role, fill_role, width))

    def add_polyline(
        self,
        pts: list[tuple[float, float]],
        role: str = "ink",
        width: float = 1.2,
        closed: bool = False,
    ) -> None:
        if len(pts) >= 2:
            self.polylines.append((pts, role, width, closed))

    def add_quad_bezier(
        self,
        x0: float,
        y0: float,
        cx: float,
        cy: float,
        x1: float,
        y1: float,
        role: str = "teal",
        width: float = 1.2,
    ) -> None:
        self.beziers.append((x0, y0, cx, cy, x1, y1, role, width))


def _build_radiolarian(seed: int, order: int) -> _Scene:
    n = max(4, min(24, 2 * max(2, order) + 2))
    rng = random.Random(seed ^ 0x51A7)
    phase_offset = (seed % 360) * math.pi / 180.0 * 0.05
    scene = _Scene(
        motif="radiolarian",
        title=f"ACTINOMMA RADIOLARIAN  D_{n}",
        plate_code="TAB. I · HAECKEL 1899",
        caption=f"Dihedral silica lattice D_{n} · 4 geodesic rings · {n} radial spicules",
        formula=f"D_{n}: r_m = (0.22,0.36,0.58,0.82)R, theta_k = 2*pi*k/{n}",
        sister_id="flora",
        seed=seed,
        order=order,
    )

    ring_radii = (0.20, 0.36, 0.58, 0.80)
    ring_pts: list[list[tuple[float, float]]] = []
    for idx, r in enumerate(ring_radii):
        phase = phase_offset + (math.pi / n if idx % 2 == 1 else 0.0)
        pts: list[tuple[float, float]] = []
        for k in range(n):
            theta = phase + (2.0 * math.pi * k) / n
            jitter = 1.0 + (rng.uniform(-0.025, 0.025) if idx >= 2 else 0.0)
            pts.append((r * jitter * math.cos(theta), r * jitter * math.sin(theta)))
        ring_pts.append(pts)
        role = "ink" if idx in (0, 2) else "teal"
        scene.add_circle(0.0, 0.0, r, stroke_role=role, width=1.6 if idx == 2 else 1.1)
        scene.add_polyline(pts, role=role, width=1.25, closed=True)

    # Geodesic diagonal struts between concentric rings
    for idx in range(len(ring_pts) - 1):
        inner = ring_pts[idx]
        outer = ring_pts[idx + 1]
        role = "ochre" if idx == 1 else "ink"
        for k in range(n):
            p0 = inner[k]
            p1 = outer[k]
            p2 = outer[(k + 1) % n]
            scene.add_line(p0[0], p0[1], p1[0], p1[1], role=role, width=1.05)
            scene.add_line(p0[0], p0[1], p2[0], p2[1], role="muted", width=0.85)

    # Radial spicules + barbed forks + quadratic Bezier petal lobes
    for k in range(n):
        theta = phase_offset + (2.0 * math.pi * k) / n
        ct, st = math.cos(theta), math.sin(theta)
        r_tip = 0.96 if (k % 2 == 0 or n <= 8) else 0.89
        scene.add_line(0.18 * ct, 0.18 * st, r_tip * ct, r_tip * st, role="ink", width=1.5)
        # Barb ticks near spicule tips
        if r_tip > 0.90:
            bx, by = 0.84 * ct, 0.84 * st
            nx, ny = -st, ct
            scene.add_line(bx, by, 0.90 * ct + 0.045 * nx, 0.90 * st + 0.045 * ny, role="coral", width=1.0)
            scene.add_line(bx, by, 0.90 * ct - 0.045 * nx, 0.90 * st - 0.045 * ny, role="coral", width=1.0)

        theta_next = phase_offset + (2.0 * math.pi * (k + 1)) / n
        theta_mid = 0.5 * (theta + theta_next)
        x0, y0 = 0.58 * math.cos(theta), 0.58 * math.sin(theta)
        x1, y1 = 0.58 * math.cos(theta_next), 0.58 * math.sin(theta_next)
        cx, cy = 0.87 * math.cos(theta_mid), 0.87 * math.sin(theta_mid)
        scene.add_quad_bezier(x0, y0, cx, cy, x1, y1, role="coral" if k % 2 == 0 else "teal", width=1.3)

    # Central phyllotaxis medullary pores
    n_pores = min(48, 12 + order * 4)
    for k in range(1, n_pores + 1):
        rp = 0.17 * math.sqrt(k / n_pores)
        tp = k * GOLDEN_ANGLE_RAD + phase_offset
        pr = 0.012 + 0.008 * (1.0 - k / (n_pores + 1))
        scene.add_circle(rp * math.cos(tp), rp * math.sin(tp), pr, stroke_role="teal", fill_role="ochre", width=0.8)

    scene.add_circle(0.0, 0.0, 0.025, stroke_role="ink", fill_role="coral", width=1.1)
    return scene


def _build_cajal(seed: int, order: int) -> _Scene:
    """Iterative (non-recursive) Ramon y Cajal pyramidal/Purkinje dendritic arbor."""
    depth = max(2, min(8, int(order)))
    rng = random.Random(seed ^ 0xCA7A)
    scene = _Scene(
        motif="cajal",
        title=f"CAJAL PURKINJE ARBOR  d={depth}",
        plate_code="TAB. II · CAJAL 1899",
        caption=f"Iterative Golgi-stain dendritic tree · depth={depth} · 50 um bar",
        formula=f"L_d = L_0 * 0.74^d, w_d = w_0 * 0.72^d, order={depth}",
        sister_id="flora",
        seed=seed,
        order=order,
    )

    # Pyramidal/Purkinje soma polygon near lower center
    soma_cx, soma_cy = 0.0, 0.62
    soma_pts = [
        (soma_cx, soma_cy - 0.13),
        (soma_cx + 0.085, soma_cy - 0.01),
        (soma_cx + 0.06, soma_cy + 0.10),
        (soma_cx, soma_cy + 0.12),
        (soma_cx - 0.06, soma_cy + 0.10),
        (soma_cx - 0.085, soma_cy - 0.01),
    ]
    scene.add_polyline(soma_pts, role="ink", width=2.0, closed=True)
    scene.add_circle(soma_cx, soma_cy + 0.01, 0.036, stroke_role="coral", fill_role="ochre", width=1.1)

    # Descending axon + collateral twigs
    scene.add_line(soma_cx, soma_cy + 0.12, soma_cx, 0.86, role="ink", width=1.6)
    scene.add_line(soma_cx, 0.78, -0.22, 0.85, role="muted", width=1.0)
    scene.add_line(soma_cx, 0.80, 0.20, 0.86, role="muted", width=1.0)

    # Iterative LIFO/BFS arborization queue (never uses Python call stack recursion)
    # (x, y, angle_rad, length, width, level)
    queue: list[tuple[float, float, float, float, float, int]] = [
        (soma_cx, soma_cy - 0.12, -math.pi * 0.5, 0.34, 3.2, 0),
        (soma_cx - 0.065, soma_cy - 0.03, -math.pi * 0.72, 0.21, 2.0, 1),
        (soma_cx + 0.065, soma_cy - 0.03, -math.pi * 0.28, 0.21, 2.0, 1),
    ]
    max_segments = 1800
    seg_count = 0
    idx = 0
    while idx < len(queue) and seg_count < max_segments:
        x0, y0, ang, length, width, lvl = queue[idx]
        idx += 1

        # Slight organic curve via 2-step polyline segment
        mid_ang = ang + rng.uniform(-0.08, 0.08)
        xm = x0 + 0.5 * length * math.cos(mid_ang)
        ym = y0 + 0.5 * length * math.sin(mid_ang)
        x1 = xm + 0.5 * length * math.cos(ang + rng.uniform(-0.07, 0.07))
        y1 = ym + 0.5 * length * math.sin(ang + rng.uniform(-0.07, 0.07))

        role = "ink" if lvl <= 2 else ("teal" if lvl <= 4 else "coral")
        scene.add_line(x0, y0, xm, ym, role=role, width=max(0.75, width))
        scene.add_line(xm, ym, x1, y1, role=role, width=max(0.70, width * 0.92))
        seg_count += 1

        if lvl + 1 >= depth or length < 0.022:
            # Terminal synaptic bouton
            if x1 * x1 + y1 * y1 < 0.96 * 0.96:
                scene.add_circle(x1, y1, 0.011 + 0.004 * (width > 1.3), stroke_role="coral", fill_role="ochre", width=0.8)
            continue

        # Branch into 2 (or occasionally 3 at trunk) daughter dendrites
        n_children = 3 if (lvl == 0 and depth >= 4) else 2
        spread = math.radians(24.0 + 3.0 * min(depth, 6))
        if n_children == 3:
            offsets = (-spread * 0.88, 0.0, spread * 0.88)
        else:
            offsets = (-spread * (0.65 + 0.2 * rng.random()), spread * (0.65 + 0.2 * rng.random()))

        for off in offsets:
            child_ang = ang + off + rng.uniform(-0.10, 0.10)
            # Gentle upward phototropic bias
            child_ang = 0.88 * child_ang + 0.12 * (-math.pi * 0.5)
            child_len = length * rng.uniform(0.68, 0.78)
            child_w = max(0.70, width * 0.72)
            if abs(x1) < 0.92 and -0.92 < y1 < 0.85:
                queue.append((x1, y1, child_ang, child_len, child_w, lvl + 1))

    # 50 um scale bar at bottom right
    scene.add_line(0.54, 0.84, 0.84, 0.84, role="ink", width=2.0)
    scene.add_line(0.54, 0.82, 0.54, 0.86, role="ink", width=1.4)
    scene.add_line(0.84, 0.82, 0.84, 0.86, role="ink", width=1.4)
    return scene


def _build_phyllotaxis(seed: int, order: int) -> _Scene:
    count = max(34, min(377, int(order) * 42))
    phase = ((seed % 360) * math.pi / 180.0) * 0.1
    scene = _Scene(
        motif="phyllotaxis",
        title=f"VOGEL PHYLLOTAXIS  N={count}",
        plate_code="TAB. III · FIBONACCI (13,21)",
        caption=f"Golden angle 137.507764 deg · N={count} florets · (13, 21) parastichies",
        formula="r_k = c*sqrt(k), theta_k = k * 137.507764 deg, F_7=13, F_8=21",
        sister_id="flora",
        seed=seed,
        order=order,
    )

    max_r = 0.86
    pts: list[tuple[float, float]] = []
    for k in range(1, count + 1):
        r = max_r * math.sqrt(k / count)
        theta = k * GOLDEN_ANGLE_RAD + phase
        pts.append((r * math.cos(theta), r * math.sin(theta)))

    # Counter-rotating Fibonacci parastichy spirals: 13 and 21
    for step, role in ((13, "teal"), (21, "coral")):
        for arm in range(step):
            arm_pts = [pts[idx] for idx in range(arm, len(pts), step)]
            if len(arm_pts) >= 2:
                scene.add_polyline(arm_pts, role=role, width=1.05, closed=False)

    # Botanical enclosing ring
    scene.add_circle(0.0, 0.0, 0.91, stroke_role="ink", width=1.5)
    scene.add_circle(0.0, 0.0, 0.94, stroke_role="muted", width=0.8)

    # Graded florets
    for k, (x, y) in enumerate(pts, start=1):
        t = k / count
        floret_r = 0.015 + 0.022 * math.sqrt(t)
        if k % 21 == 0:
            fill_r = "coral"
        elif k % 13 == 0:
            fill_r = "teal"
        else:
            fill_r = "ochre"
        scene.add_circle(x, y, floret_r, stroke_role="ink", fill_role=fill_r, width=0.9)

    return scene


def _line_intersect_2d(
    p1: tuple[float, float],
    d1: tuple[float, float],
    p2: tuple[float, float],
    d2: tuple[float, float],
) -> tuple[float, float] | None:
    det = d1[0] * d2[1] - d1[1] * d2[0]
    if abs(det) < 1e-8:
        return None
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    t = (dx * d2[1] - dy * d2[0]) / det
    return (p1[0] + t * d1[0], p1[1] + t * d1[1])


def _hankin_polygon_straps(
    poly: list[tuple[float, float]],
    alpha_deg: float,
    strap_offset: float,
) -> tuple[list[tuple[float, float, float, float]], list[tuple[float, float, float, float]]]:
    """Generate Hankin polygons-in-contact star rays & double-line strapwork inside a convex polygon."""
    n = len(poly)
    alpha = math.radians(max(32.0, min(76.0, alpha_deg)))
    cx = sum(p[0] for p in poly) / n
    cy = sum(p[1] for p in poly) / n

    mids: list[tuple[float, float]] = []
    rays_l: list[tuple[float, float]] = []
    rays_r: list[tuple[float, float]] = []

    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        mx, my = 0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])
        ex, ey = b[0] - a[0], b[1] - a[1]
        elen = math.hypot(ex, ey) or 1.0
        tx, ty = ex / elen, ey / elen
        # Inward unit normal toward polygon centroid
        nx, ny = -ty, tx
        if nx * (cx - mx) + ny * (cy - my) < 0.0:
            nx, ny = -nx, -ny
        ca, sa = math.cos(alpha), math.sin(alpha)
        # Two Hankin rays emanating inward at angle alpha to edge
        dl = (tx * ca + nx * sa, ty * ca + ny * sa)
        dr = (-tx * ca + nx * sa, -ty * ca + ny * sa)
        mids.append((mx, my))
        rays_l.append(dl)
        rays_r.append(dr)

    primary: list[tuple[float, float, float, float]] = []
    double_lines: list[tuple[float, float, float, float]] = []

    for i in range(n):
        j = (i + 1) % n
        # Ray from edge i (towards j) meets ray from edge j (towards i)
        hit = _line_intersect_2d(mids[i], rays_l[i], mids[j], rays_r[j])
        if hit is None:
            continue
        for start, end in ((mids[i], hit), (mids[j], hit)):
            primary.append((start[0], start[1], end[0], end[1]))
            vx, vy = end[0] - start[0], end[1] - start[1]
            vlen = math.hypot(vx, vy) or 1.0
            px, py = (-vy / vlen) * strap_offset, (vx / vlen) * strap_offset
            double_lines.append((start[0] + px, start[1] + py, end[0] + px, end[1] + py))
            double_lines.append((start[0] - px, start[1] - py, end[0] - px, end[1] - py))

    return primary, double_lines


def _build_girih(seed: int, order: int) -> _Scene:
    """Mughal/Persian D_10 Girih decagonal strapwork & star rosettes via Hankin method."""
    alpha_deg = 54.0 + ((seed % 5) - 2) * 2.0
    rings = 1 if order <= 3 else 2
    scene = _Scene(
        motif="girih",
        title=f"GIRIH DECAGONAL STRAPWORK  D_10",
        plate_code="TAB. IV · HANKIN POLYGONS",
        caption=f"D_10 decagonal tiling · Hankin contact alpha={alpha_deg:.1f} deg · rings={rings}",
        formula=f"D_10 Hankin rays at alpha={alpha_deg:.1f} deg, {{10/3}} & {{10/4}} stars",
        sister_id="tetra",
        seed=seed,
        order=order,
    )

    def _decagon(cx: float, cy: float, r: float, rot: float) -> list[tuple[float, float]]:
        return [
            (cx + r * math.cos(rot + 2.0 * math.pi * k / 10.0), cy + r * math.sin(rot + 2.0 * math.pi * k / 10.0))
            for k in range(10)
        ]

    tiles: list[list[tuple[float, float]]] = []
    r0 = 0.34 if rings == 2 else 0.48
    tiles.append(_decagon(0.0, 0.0, r0, math.pi / 10.0))

    # Ring 1: 10 edge-adjacent polygons (5 decagonal rosettes + 5 pentagons)
    inradius0 = r0 * math.cos(math.pi / 10.0)
    for k in range(10):
        ang = 2.0 * math.pi * k / 10.0 + math.pi / 5.0
        if k % 2 == 0:
            r_sub = r0 * 0.62
            dist = inradius0 + r_sub * math.cos(math.pi / 10.0)
            tiles.append(_decagon(dist * math.cos(ang), dist * math.sin(ang), r_sub, ang))
        else:
            r_pent = r0 * 0.44
            dist = inradius0 + r_pent * math.cos(math.pi / 5.0)
            pent = [
                (
                    dist * math.cos(ang) + r_pent * math.cos(ang + math.pi + 2.0 * math.pi * m / 5.0),
                    dist * math.sin(ang) + r_pent * math.sin(ang + math.pi + 2.0 * math.pi * m / 5.0),
                )
                for m in range(5)
            ]
            tiles.append(pent)

    if rings >= 2:
        # Outer decagonal star ring
        r_outer = r0 * 0.56
        dist2 = r0 * 1.98
        for k in range(10):
            ang = 2.0 * math.pi * k / 10.0
            tiles.append(_decagon(dist2 * math.cos(ang), dist2 * math.sin(ang), r_outer, ang + math.pi / 10.0))

    # Outer architectural circle frame
    scene.add_circle(0.0, 0.0, 0.93, stroke_role="muted", width=1.0)
    scene.add_circle(0.0, 0.0, 0.90, stroke_role="ink", width=1.3)

    # Render faint tile polygons + interlaced double-line Hankin strapwork
    for tidx, poly in enumerate(tiles):
        scene.add_polyline(poly, role="muted", width=0.65, closed=True)
        primary, double_lines = _hankin_polygon_straps(poly, alpha_deg=alpha_deg, strap_offset=0.014)
        for x0, y0, x1, y1 in double_lines:
            scene.add_line(x0, y0, x1, y1, role="ink", width=1.2)
        role_center = "coral" if tidx == 0 else ("teal" if tidx % 2 == 1 else "ochre")
        for x0, y0, x1, y1 in primary:
            scene.add_line(x0, y0, x1, y1, role=role_center, width=0.95)

    # Central {10/3} star rosette
    star_pts: list[tuple[float, float]] = []
    for k in range(10):
        idx = (k * 3) % 10
        ang = math.pi / 10.0 + 2.0 * math.pi * idx / 10.0
        star_pts.append((0.18 * math.cos(ang), 0.18 * math.sin(ang)))
    scene.add_polyline(star_pts, role="coral", width=1.3, closed=True)
    return scene


def _build_scene(motif: str, *, seed: int = 42, order: int = 5) -> _Scene:
    if not isinstance(motif, str):
        raise ValueError(f"motif must be str, got {type(motif).__name__}")
    key = motif.strip().lower()
    if key not in MOTIFS:
        raise ValueError(f"Unknown Haeckel motif {motif!r}; expected one of {MOTIFS}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    if isinstance(order, bool) or not isinstance(order, int) or order < 1 or order > 12:
        raise ValueError("order must be an integer in [1, 12]")

    if key == "radiolarian":
        return _build_radiolarian(seed, order)
    if key == "cajal":
        return _build_cajal(seed, order)
    if key == "phyllotaxis":
        return _build_phyllotaxis(seed, order)
    return _build_girih(seed, order)


def _resolve_palette(palette: str) -> dict[str, Any]:
    if not isinstance(palette, str):
        raise ValueError(f"palette must be str, got {type(palette).__name__}")
    key = palette.strip().lower()
    if key not in PALETTES:
        raise ValueError(f"Unknown palette {palette!r}; expected one of {tuple(PALETTES)}")
    return PALETTES[key]


def render_svg(
    motif: str,
    *,
    seed: int = 42,
    size: int = 512,
    order: int = 5,
    palette: str = "vellum",
) -> str:
    """Render a Haeckel x Math lithograph plate as a standalone zero-script SVG."""
    if isinstance(size, bool) or not isinstance(size, int) or size < 32:
        raise ValueError("size must be an integer >= 32")
    scene = _build_scene(motif, seed=seed, order=order)
    pal = _resolve_palette(palette)

    w = size
    h = size
    cx = w * 0.5
    cy = h * 0.48
    scale = min(w, h) * 0.36

    def _px(nx: float) -> float:
        return cx + nx * scale

    def _py(ny: float) -> float:
        return cy + ny * scale

    stroke_scale = max(0.35, size / 512.0)

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
        f'  <title>{xml_escape(scene.title)}</title>',
        f'  <desc>{xml_escape(scene.caption)} | executed=false sentience_claimed=false cure_claim=false tokens_used=0</desc>',
        '  <defs>',
        '    <radialGradient id="plateGlow" cx="50%" cy="48%" r="58%">',
        f'      <stop offset="0%" stop-color="{pal["bg"]}" />',
        f'      <stop offset="100%" stop-color="{pal["bg_edge"]}" />',
        '    </radialGradient>',
        '  </defs>',
        f'  <rect x="0" y="0" width="{w}" height="{h}" fill="url(#plateGlow)" />',
        f'  <rect x="{w*0.03:.2f}" y="{h*0.03:.2f}" width="{w*0.94:.2f}" height="{h*0.94:.2f}" fill="none" stroke="{pal["ink"]}" stroke-width="{max(0.8, 1.5*stroke_scale):.2f}" />',
        f'  <rect x="{w*0.045:.2f}" y="{h*0.045:.2f}" width="{w*0.91:.2f}" height="{h*0.91:.2f}" fill="none" stroke="{pal["muted"]}" stroke-width="{max(0.5, 0.8*stroke_scale):.2f}" />',
    ]

    # Geometry primitives
    for x0, y0, x1, y1, role, lw in scene.segments:
        col = pal[role]
        parts.append(
            f'  <line x1="{_px(x0):.2f}" y1="{_py(y0):.2f}" x2="{_px(x1):.2f}" y2="{_py(y1):.2f}" '
            f'stroke="{col}" stroke-width="{max(0.45, lw * stroke_scale):.2f}" stroke-linecap="round" />'
        )

    for pts, role, lw, closed in scene.polylines:
        col = pal[role]
        tag = "polygon" if closed else "polyline"
        coord_str = " ".join(f"{_px(x):.2f},{_py(y):.2f}" for x, y in pts)
        parts.append(
            f'  <{tag} points="{coord_str}" fill="none" stroke="{col}" '
            f'stroke-width="{max(0.45, lw * stroke_scale):.2f}" stroke-linejoin="round" stroke-linecap="round" />'
        )

    for x0, y0, qx, qy, x1, y1, role, lw in scene.beziers:
        col = pal[role]
        parts.append(
            f'  <path d="M {_px(x0):.2f} {_py(y0):.2f} Q {_px(qx):.2f} {_py(qy):.2f} {_px(x1):.2f} {_py(y1):.2f}" '
            f'fill="none" stroke="{col}" stroke-width="{max(0.45, lw * stroke_scale):.2f}" stroke-linecap="round" />'
        )

    for ccx, ccy, rr, s_role, f_role, lw in scene.circles:
        s_col = pal[s_role]
        f_col = pal[f_role] if f_role else "none"
        parts.append(
            f'  <circle cx="{_px(ccx):.2f}" cy="{_py(ccy):.2f}" r="{max(0.5, rr * scale):.2f}" '
            f'fill="{f_col}" stroke="{s_col}" stroke-width="{max(0.4, lw * stroke_scale):.2f}" />'
        )

    # Archival typography & epistemic metadata footer
    hdr_fs = max(7.0, 12.5 * stroke_scale)
    cap_fs = max(5.5, 9.5 * stroke_scale)
    sub_fs = max(5.0, 8.0 * stroke_scale)
    parts.extend([
        f'  <text x="{w*0.065:.2f}" y="{h*0.088:.2f}" fill="{pal["muted"]}" font-family="Georgia, serif" font-size="{cap_fs:.2f}" letter-spacing="1.2">{xml_escape(scene.plate_code)}</text>',
        f'  <text x="{w*0.935:.2f}" y="{h*0.088:.2f}" text-anchor="end" fill="{pal["muted"]}" font-family="monospace" font-size="{sub_fs:.2f}">SEED {seed} · ORD {order}</text>',
        f'  <text x="{w*0.5:.2f}" y="{h*0.885:.2f}" text-anchor="middle" fill="{pal["ink"]}" font-family="Georgia, serif" font-weight="bold" font-size="{hdr_fs:.2f}" letter-spacing="0.8">{xml_escape(scene.title)}</text>',
        f'  <text x="{w*0.5:.2f}" y="{h*0.916:.2f}" text-anchor="middle" fill="{pal["teal"]}" font-family="monospace" font-size="{cap_fs:.2f}">{xml_escape(scene.caption)}</text>',
        f'  <text x="{w*0.5:.2f}" y="{h*0.942:.2f}" text-anchor="middle" fill="{pal["muted"]}" font-family="monospace" font-size="{sub_fs:.2f}">executed=false | sentience_claimed=false | cure_claim=false | tokens_used=0</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def _blend_px(
    buf: bytearray,
    w: int,
    h: int,
    x: int,
    y: int,
    rgb: tuple[int, int, int],
    alpha: float,
) -> None:
    if alpha <= 0.0 or x < 0 or x >= w or y < 0 or y >= h:
        return
    if alpha > 1.0:
        alpha = 1.0
    idx = (y * w + x) * 4
    inv = 1.0 - alpha
    buf[idx] = int(buf[idx] * inv + rgb[0] * alpha + 0.5)
    buf[idx + 1] = int(buf[idx + 1] * inv + rgb[1] * alpha + 0.5)
    buf[idx + 2] = int(buf[idx + 2] * inv + rgb[2] * alpha + 0.5)
    buf[idx + 3] = 255


def _draw_aa_segment(
    buf: bytearray,
    w: int,
    h: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    radius: float,
    rgb: tuple[int, int, int],
) -> None:
    pad = radius + 1.5
    vx = x1 - x0
    vy = y1 - y0
    len2 = vx * vx + vy * vy
    if len2 <= 1e-12:
        min_x = max(0, int(math.floor(x0 - pad)))
        max_x = min(w - 1, int(math.ceil(x0 + pad)))
        min_y = max(0, int(math.floor(y0 - pad)))
        max_y = min(h - 1, int(math.ceil(y0 + pad)))
        for py in range(min_y, max_y + 1):
            dy0 = py - y0
            for px in range(min_x, max_x + 1):
                cov = radius + 0.65 - math.hypot(px - x0, dy0)
                if cov > 0.0:
                    _blend_px(buf, w, h, px, py, rgb, min(1.0, cov))
        return

    # Walk along Y rows and clamp X span cleanly to segment band
    min_y = max(0, int(math.floor(min(y0, y1) - pad)))
    max_y = min(h - 1, int(math.ceil(max(y0, y1) + pad)))
    if abs(vy) < 1e-6:
        min_x = max(0, int(math.floor(min(x0, x1) - pad)))
        max_x = min(w - 1, int(math.ceil(max(x0, x1) + pad)))
        for py in range(min_y, max_y + 1):
            dy0 = py - y0
            for px in range(min_x, max_x + 1):
                dx0 = px - x0
                t = dx0 / vx
                if t < 0.0:
                    t = 0.0
                elif t > 1.0:
                    t = 1.0
                dist = math.hypot(dx0 - t * vx, dy0)
                cov = radius + 0.65 - dist
                if cov > 0.0:
                    _blend_px(buf, w, h, px, py, rgb, min(1.0, cov))
        return

    x_pad = pad * math.hypot(vx, vy) / max(1e-6, abs(vy)) + pad
    for py in range(min_y, max_y + 1):
        dy0 = py - y0
        t_row = dy0 / vy
        t_clamped = 0.0 if t_row < 0.0 else (1.0 if t_row > 1.0 else t_row)
        xc = x0 + t_clamped * vx
        rx0 = max(0, int(math.floor(xc - x_pad)))
        rx1 = min(w - 1, int(math.ceil(xc + x_pad)))
        for px in range(rx0, rx1 + 1):
            dx0 = px - x0
            t = (dx0 * vx + dy0 * vy) / len2
            if t < 0.0:
                t = 0.0
            elif t > 1.0:
                t = 1.0
            dist = math.hypot(dx0 - t * vx, dy0 - t * vy)
            cov = radius + 0.65 - dist
            if cov > 0.0:
                _blend_px(buf, w, h, px, py, rgb, min(1.0, cov))


def _draw_aa_circle(
    buf: bytearray,
    w: int,
    h: int,
    cx: float,
    cy: float,
    r: float,
    stroke_r: float,
    stroke_rgb: tuple[int, int, int],
    fill_rgb: tuple[int, int, int] | None,
) -> None:
    band = stroke_r + 0.8
    pad = r + band + 0.8
    min_y = max(0, int(math.floor(cy - pad)))
    max_y = min(h - 1, int(math.ceil(cy + pad)))
    r_out = r + band
    r_in = max(0.0, r - band)
    r_out2 = r_out * r_out
    r_in2 = r_in * r_in

    for py in range(min_y, max_y + 1):
        dy = py - cy
        dy2 = dy * dy
        if dy2 > r_out2:
            continue
        x_out = math.sqrt(r_out2 - dy2)
        if fill_rgb is not None or dy2 >= r_in2:
            rx0 = max(0, int(math.floor(cx - x_out)))
            rx1 = min(w - 1, int(math.ceil(cx + x_out)))
            for px in range(rx0, rx1 + 1):
                dist = math.hypot(px - cx, dy)
                if fill_rgb is not None:
                    fcov = r + 0.5 - dist
                    if fcov > 0.0:
                        _blend_px(buf, w, h, px, py, fill_rgb, min(1.0, fcov))
                scov = stroke_r + 0.65 - abs(dist - r)
                if scov > 0.0:
                    _blend_px(buf, w, h, px, py, stroke_rgb, min(1.0, scov))
        else:
            x_in = math.sqrt(r_in2 - dy2)
            for s0, s1 in ((cx - x_out, cx - x_in), (cx + x_in, cx + x_out)):
                rx0 = max(0, int(math.floor(s0)))
                rx1 = min(w - 1, int(math.ceil(s1)))
                for px in range(rx0, rx1 + 1):
                    dist = math.hypot(px - cx, dy)
                    scov = stroke_r + 0.65 - abs(dist - r)
                    if scov > 0.0:
                        _blend_px(buf, w, h, px, py, stroke_rgb, min(1.0, scov))


def _draw_bitmap_text(
    buf: bytearray,
    w: int,
    h: int,
    text: str,
    cx: int,
    y0: int,
    rgb: tuple[int, int, int],
    scale: int = 1,
) -> None:
    clean = text.upper()
    char_w = 6 * scale
    total_w = len(clean) * char_w - scale
    x_start = cx - total_w // 2
    for ci, ch in enumerate(clean):
        glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
        gx0 = x_start + ci * char_w
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            _blend_px(buf, w, h, gx0 + rx * scale + sx, y0 + ry * scale + sy, rgb, 1.0)


def _rasterize_scene(
    scene: _Scene,
    pal: dict[str, Any],
    size: int,
    *,
    include_frame: bool = True,
) -> bytearray:
    w = size
    h = size
    bg_r, bg_g, bg_b = pal["bg_rgb"]
    buf = bytearray([bg_r, bg_g, bg_b, 255]) * (w * h)

    cx = w * 0.5
    cy = h * (0.48 if include_frame else 0.50)
    scale = min(w, h) * (0.36 if include_frame else 0.44)
    stroke_scale = max(0.55, size / 512.0)

    def _px(nx: float) -> float:
        return cx + nx * scale

    def _py(ny: float) -> float:
        return cy + ny * scale

    if include_frame:
        x_a, x_b = int(round(w * 0.03)), int(round(w * 0.97))
        y_a, y_b = int(round(h * 0.03)), int(round(h * 0.97))
        ink_rgb = pal["ink_rgb"]
        _draw_aa_segment(buf, w, h, x_a, y_a, x_b, y_a, 0.7, ink_rgb)
        _draw_aa_segment(buf, w, h, x_b, y_a, x_b, y_b, 0.7, ink_rgb)
        _draw_aa_segment(buf, w, h, x_b, y_b, x_a, y_b, 0.7, ink_rgb)
        _draw_aa_segment(buf, w, h, x_a, y_b, x_a, y_a, 0.7, ink_rgb)

    for x0, y0, x1, y1, role, lw in scene.segments:
        rad = max(0.55, 0.55 * lw * stroke_scale)
        _draw_aa_segment(buf, w, h, _px(x0), _py(y0), _px(x1), _py(y1), rad, pal[f"{role}_rgb"])

    for pts, role, lw, closed in scene.polylines:
        rad = max(0.55, 0.55 * lw * stroke_scale)
        rgb = pal[f"{role}_rgb"]
        limit = len(pts) if closed else len(pts) - 1
        for i in range(limit):
            p0 = pts[i]
            p1 = pts[(i + 1) % len(pts)]
            _draw_aa_segment(buf, w, h, _px(p0[0]), _py(p0[1]), _px(p1[0]), _py(p1[1]), rad, rgb)

    for x0, y0, qx, qy, x1, y1, role, lw in scene.beziers:
        rad = max(0.55, 0.55 * lw * stroke_scale)
        rgb = pal[f"{role}_rgb"]
        steps = 12
        px_prev, py_prev = _px(x0), _py(y0)
        for s in range(1, steps + 1):
            t = s / steps
            mt = 1.0 - t
            nx = mt * mt * x0 + 2.0 * mt * t * qx + t * t * x1
            ny = mt * mt * y0 + 2.0 * mt * t * qy + t * t * y1
            px_cur, py_cur = _px(nx), _py(ny)
            _draw_aa_segment(buf, w, h, px_prev, py_prev, px_cur, py_cur, rad, rgb)
            px_prev, py_prev = px_cur, py_cur

    for ccx, ccy, rr, s_role, f_role, lw in scene.circles:
        stroke_r = max(0.45, 0.5 * lw * stroke_scale)
        f_rgb = pal[f"{f_role}_rgb"] if f_role else None
        _draw_aa_circle(buf, w, h, _px(ccx), _py(ccy), max(0.6, rr * scale), stroke_r, pal[f"{s_role}_rgb"], f_rgb)

    if include_frame and size >= 192:
        tscale = 2 if size >= 440 else 1
        _draw_bitmap_text(buf, w, h, scene.title, w // 2, int(h * 0.87), pal["ink_rgb"], scale=tscale)
        _draw_bitmap_text(buf, w, h, scene.plate_code, w // 2, int(h * 0.055), pal["muted_rgb"], scale=1)

    return buf


def render_png(
    motif: str,
    *,
    seed: int = 42,
    size: int = 512,
    order: int = 5,
    palette: str = "vellum",
) -> bytes:
    """Render a Haeckel x Math lithograph plate as pure-stdlib RGBA PNG bytes."""
    if isinstance(size, bool) or not isinstance(size, int) or size < 32:
        raise ValueError("size must be an integer >= 32")
    scene = _build_scene(motif, seed=seed, order=order)
    pal = _resolve_palette(palette)
    rgba = _rasterize_scene(scene, pal, size, include_frame=True)
    return cc.encode_rgba_png(size, size, rgba)


def render_braille(
    motif: str,
    *,
    seed: int = 42,
    order: int = 5,
    palette: str = "vellum",
    cols: int = 72,
    rows_chars: int = 24,
    border: bool = True,
) -> str:
    """Render a Haeckel x Math plate onto a 72-column 2x4 Unicode Braille canvas."""
    scene = _build_scene(motif, seed=seed, order=order)
    pal = _resolve_palette(palette)

    canvas = cc.BrailleCanvas(cols=cols, rows_chars=rows_chars)
    w, h = canvas.width, canvas.height
    cx, cy = w * 0.5, h * 0.5
    scale = min(w, h) * 0.45

    def _bx(nx: float) -> float:
        return cx + nx * scale

    def _by(ny: float) -> float:
        return cy + ny * scale

    # First pass: grayscale rasterization + Bayer 4x4 dithering (invert on vellum)
    raster = _rasterize_scene(scene, pal, 144, include_frame=False)
    # Normalize background luminance strictly to 255 (vellum) / 0 (blueprint) so paper stays clean
    bg_lum = 0.299 * pal["bg_rgb"][0] + 0.587 * pal["bg_rgb"][1] + 0.114 * pal["bg_rgb"][2]
    lum_grid: list[list[float]] = []
    for y in range(h):
        sy = min(143, (y * 144) // h)
        row_vals: list[float] = []
        for x in range(w):
            sx = min(143, (x * 144) // w)
            idx = (sy * 144 + sx) * 4
            lum = 0.299 * raster[idx] + 0.587 * raster[idx + 1] + 0.114 * raster[idx + 2]
            if abs(lum - bg_lum) < 4.0:
                lum = 255.0 if palette == "vellum" else 0.0
            row_vals.append(lum)
        lum_grid.append(row_vals)

    canvas.dither_grayscale(lum_grid, h, w, max_val=255.0, invert=(palette == "vellum"))

    # Second pass: reinforce crisp primary strokes so thin spicules/dendrites never drop dots
    for x0, y0, x1, y1, role, lw in scene.segments:
        if lw >= 1.2 or role == "ink":
            canvas.draw_line(_bx(x0), _by(y0), _bx(x1), _by(y1), on=True, thickness=1.2)
    for pts, role, lw, closed in scene.polylines:
        if lw >= 1.1 or role == "ink":
            limit = len(pts) if closed else len(pts) - 1
            for i in range(limit):
                p0, p1 = pts[i], pts[(i + 1) % len(pts)]
                canvas.draw_line(_bx(p0[0]), _by(p0[1]), _bx(p1[0]), _by(p1[1]), on=True, thickness=1.1)
    for ccx, ccy, rr, s_role, _f_role, lw in scene.circles:
        if rr * scale >= 3.0 and (lw >= 1.1 or s_role == "ink"):
            canvas.draw_circle(_bx(ccx), _by(ccy), rr * scale, fill=False, on=True)

    return canvas.render(border=border, title=scene.title if border else None)


def generate_plate(
    motif: str,
    *,
    seed: int = 42,
    size: int = 512,
    order: int = 5,
    palette: str = "vellum",
    concept: str | None = None,
) -> dict[str, Any]:
    """Generate SVG, RGBA PNG bytes, 72-col Braille, caption, and epistemic metadata."""
    resolved_seed = deterministic_seed(concept) if concept is not None else seed
    scene = _build_scene(motif, seed=resolved_seed, order=order)
    _resolve_palette(palette)
    svg = render_svg(motif, seed=resolved_seed, size=size, order=order, palette=palette)
    png_bytes = render_png(motif, seed=resolved_seed, size=size, order=order, palette=palette)
    braille = render_braille(motif, seed=resolved_seed, order=order, palette=palette)
    meta = cc.epistemic_metadata(
        tool="haeckel_studio",
        motif=scene.motif,
        palette=palette.strip().lower(),
        seed=resolved_seed,
        order=order,
        size=size,
        sister=scene.sister_id,
    )
    return {
        "motif": scene.motif,
        "palette": palette.strip().lower(),
        "seed": resolved_seed,
        "size": size,
        "order": order,
        "title": scene.title,
        "plate_code": scene.plate_code,
        "caption": scene.caption,
        "formula": scene.formula,
        "svg": svg,
        "png_bytes": png_bytes,
        "braille": braille,
        "metadata": meta,
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="R4 Haeckel x Math Lithograph Studio (pure stdlib)")
    p.add_argument("--motif", default="radiolarian", help=f"Motif family: {', '.join(MOTIFS)}")
    p.add_argument("--palette", default="vellum", help="Palette: vellum or blueprint")
    p.add_argument("--seed", type=int, default=42, help="Integer PRNG seed")
    p.add_argument("--concept", default=None, help="Optional concept string hashed via FNV-1a")
    p.add_argument("--size", type=int, default=512, help="Square SVG/PNG pixel dimension (>= 32)")
    p.add_argument("--order", type=int, default=5, help="Complexity / recursion order (1..12)")
    p.add_argument("--out-dir", default=".", help="Output directory when emitting files")
    p.add_argument("--svg", default=None, help="Explicit output SVG path")
    p.add_argument("--png", default=None, help="Explicit output PNG path")
    p.add_argument("--braille", default=None, help="Explicit output Braille .txt path")
    p.add_argument("--json", default=None, help="Explicit output metadata .json path")
    p.add_argument("--format", choices=("all", "svg", "png", "braille", "json"), default="all")
    p.add_argument("--all", action="store_true", help="Render all 4 motif families into --out-dir")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.motif.strip().lower() not in MOTIFS:
        print(f"Error: unknown motif {args.motif!r}; valid: {', '.join(MOTIFS)}", file=sys.stderr)
        return 2
    if args.palette.strip().lower() not in PALETTES:
        print(f"Error: unknown palette {args.palette!r}; valid: vellum, blueprint", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    motifs_to_run = MOTIFS if args.all else (args.motif.strip().lower(),)

    for motif in motifs_to_run:
        plate = generate_plate(
            motif,
            seed=args.seed,
            size=args.size,
            order=args.order,
            palette=args.palette,
            concept=args.concept,
        )
        explicit_only = any([args.svg, args.png, args.braille, args.json]) and not args.all
        if args.svg or (not explicit_only and args.format in ("all", "svg")):
            svg_path = Path(args.svg) if (args.svg and not args.all) else (out_dir / f"{motif}.svg")
            svg_path.parent.mkdir(parents=True, exist_ok=True)
            svg_path.write_text(plate["svg"], encoding="utf-8")
        if args.png or (not explicit_only and args.format in ("all", "png")):
            png_path = Path(args.png) if (args.png and not args.all) else (out_dir / f"{motif}.png")
            png_path.parent.mkdir(parents=True, exist_ok=True)
            png_path.write_bytes(plate["png_bytes"])
        if args.braille or (not explicit_only and args.format in ("all", "braille")):
            br_path = Path(args.braille) if (args.braille and not args.all) else (out_dir / f"{motif}_braille.txt")
            br_path.parent.mkdir(parents=True, exist_ok=True)
            br_path.write_text(plate["braille"] + "\n", encoding="utf-8")
        if args.json or (not explicit_only and args.format in ("all", "json")):
            js_path = Path(args.json) if (args.json and not args.all) else (out_dir / f"{motif}.json")
            js_path.parent.mkdir(parents=True, exist_ok=True)
            summary = {
                "motif": plate["motif"],
                "palette": plate["palette"],
                "seed": plate["seed"],
                "size": plate["size"],
                "order": plate["order"],
                "title": plate["title"],
                "caption": plate["caption"],
                "formula": plate["formula"],
                "metadata": plate["metadata"],
            }
            js_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
