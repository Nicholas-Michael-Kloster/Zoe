"""Pure-stdlib watertight binary STL mesh engine and 72mm 3-lead twist-lock builder.

Implements F5 for the Zoe Creative 6-Pack (+2) Showcase using only Python stdlib
(`math`, `struct`, `pathlib`, `typing`) by default, with an optional `numpy` (`_np`)
fast-path in `verify_mesh` and `write_binary_stl` that degrades identically when
`numpy` is unavailable.
"""

from __future__ import annotations

import math
from pathlib import Path
import struct
from typing import Any, Callable, Iterable, Sequence

try:
    import numpy as _np
except ImportError:  # pragma: no cover - exercised explicitly in pure-stdlib tests
    _np = None

Vec3 = tuple[float, float, float]
Tri = tuple[Vec3, Vec3, Vec3]

__all__ = [
    "Vec3",
    "Tri",
    "SolidMesh",
    "verify_mesh",
    "write_binary_stl",
    "read_binary_stl",
    "TWISTLOCK_72MM_SPEC",
    "build_male_twistlock_bayonet",
]

TWISTLOCK_72MM_SPEC: dict[str, Any] = {
    "flange_od_mm": 72.0,
    "knurl_amp_mm": 0.55,
    "knurl_count": 36,
    "flange_h_mm": 5.0,
    "neck_od_mm": 46.0,
    "neck_h_mm": 11.0,
    "bore_id_mm": 18.0,
    "lug_count": 3,
    "lug_arc_deg": 48.0,
    "lug_r_in_mm": 22.2,
    "lug_r_out_mm": 28.2,
    "lug_taper_radial_mm": 1.2,
    "lug_z_start_mm": 5.4,
    "lug_helical_lead_mm": 1.5,
    "lug_thick_mm": 3.2,
}


def _f32(val: float) -> float:
    return struct.unpack("<f", struct.pack("<f", float(val)))[0]


def _vec3(pt: Sequence[float]) -> Vec3:
    if len(pt) != 3:
        raise ValueError(f"Expected 3D point, got length {len(pt)}")
    return (float(pt[0]), float(pt[1]), float(pt[2]))


def _signed_volume_mm3(tris: Sequence[Tri]) -> float:
    total = 0.0
    for v0, v1, v2 in tris:
        cx = v1[1] * v2[2] - v1[2] * v2[1]
        cy = v1[2] * v2[0] - v1[0] * v2[2]
        cz = v1[0] * v2[1] - v1[1] * v2[0]
        total += v0[0] * cx + v0[1] * cy + v0[2] * cz
    return total / 6.0


def _coerce_triangles(tris: SolidMesh | Iterable[Any]) -> list[Tri]:
    if isinstance(tris, SolidMesh):
        return tris.all_triangles()
    out: list[Tri] = []
    for tri in tris:
        out.append((_vec3(tri[0]), _vec3(tri[1]), _vec3(tri[2])))
    return out


def _ear_clip_2d(poly: Sequence[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Ear-clipping triangulation for a simple CCW 2D polygon."""
    n = len(poly)
    if n < 3:
        raise ValueError("Polygon requires at least 3 vertices")
    if n == 3:
        return [(0, 1, 2)]

    def _cross2(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def _point_in_tri(
        p: tuple[float, float],
        a: tuple[float, float],
        b: tuple[float, float],
        c: tuple[float, float],
    ) -> bool:
        c1 = _cross2(a, b, p)
        c2 = _cross2(b, c, p)
        c3 = _cross2(c, a, p)
        return c1 >= -1e-12 and c2 >= -1e-12 and c3 >= -1e-12

    indices = list(range(n))
    result: list[tuple[int, int, int]] = []
    guard = 0
    while len(indices) > 3 and guard < n * n:
        guard += 1
        ear_found = False
        m = len(indices)
        for pos in range(m):
            ia = indices[(pos - 1) % m]
            ib = indices[pos]
            ic = indices[(pos + 1) % m]
            pa, pb, pc = poly[ia], poly[ib], poly[ic]
            if _cross2(pa, pb, pc) <= 1e-12:
                continue
            blocked = False
            for other in indices:
                if other in (ia, ib, ic):
                    continue
                if _point_in_tri(poly[other], pa, pb, pc):
                    blocked = True
                    break
            if not blocked:
                result.append((ia, ib, ic))
                del indices[pos]
                ear_found = True
                break
        if not ear_found:
            raise ValueError("Polygon is degenerate or self-intersecting; ear clipping failed")
    if len(indices) == 3:
        result.append((indices[0], indices[1], indices[2]))
    return result


class SolidMesh:
    """Pure-stdlib watertight triangle mesh builder with analytically CCW primitives."""

    def __init__(self) -> None:
        self._tris: list[Tri] = []

    def __len__(self) -> int:
        return len(self._tris)

    @property
    def triangles(self) -> list[Tri]:
        return list(self._tris)

    def all_triangles(self) -> list[Tri]:
        return list(self._tris)

    def add_tri(self, v0: Sequence[float], v1: Sequence[float], v2: Sequence[float]) -> None:
        self._tris.append((_vec3(v0), _vec3(v1), _vec3(v2)))

    def add_quad(
        self,
        v0: Sequence[float],
        v1: Sequence[float],
        v2: Sequence[float],
        v3: Sequence[float],
    ) -> None:
        p0, p1, p2, p3 = _vec3(v0), _vec3(v1), _vec3(v2), _vec3(v3)
        self._tris.append((p0, p1, p2))
        self._tris.append((p0, p2, p3))

    def _append_closed_shell(self, shell_tris: list[Tri]) -> None:
        if not shell_tris:
            return
        if _signed_volume_mm3(shell_tris) < 0.0:
            shell_tris = [(a, c, b) for a, b, c in shell_tris]
        self._tris.extend(shell_tris)

    def add_triangles(self, tris: SolidMesh | Iterable[Any]) -> None:
        coerced = _coerce_triangles(tris)
        if not coerced:
            return
        if len(coerced) >= 4:
            self._append_closed_shell(coerced)
        else:
            self._tris.extend(coerced)

    def merge(self, other: SolidMesh) -> SolidMesh:
        if not isinstance(other, SolidMesh):
            raise TypeError(f"Expected SolidMesh, got {type(other).__name__}")
        self._tris.extend(other._tris)
        return self

    def add_box(
        self,
        x0: float,
        y0: float,
        z0: float,
        x1: float,
        y1: float,
        z1: float,
        *,
        rot_z_deg: float = 0.0,
        cx: float = 0.0,
        cy: float = 0.0,
    ) -> None:
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        if z0 > z1:
            z0, z1 = z1, z0
        if (x1 - x0) <= 1e-9 or (y1 - y0) <= 1e-9 or (z1 - z0) <= 1e-9:
            raise ValueError("Box dimensions must all be strictly positive")

        rad = math.radians(rot_z_deg)
        c_rot = math.cos(rad)
        s_rot = math.sin(rad)

        def _pt(x: float, y: float, z: float) -> Vec3:
            if rot_z_deg == 0.0:
                return (float(x), float(y), float(z))
            dx = x - cx
            dy = y - cy
            return (cx + dx * c_rot - dy * s_rot, cy + dx * s_rot + dy * c_rot, float(z))

        p000 = _pt(x0, y0, z0)
        p100 = _pt(x1, y0, z0)
        p110 = _pt(x1, y1, z0)
        p010 = _pt(x0, y1, z0)
        p001 = _pt(x0, y0, z1)
        p101 = _pt(x1, y0, z1)
        p111 = _pt(x1, y1, z1)
        p011 = _pt(x0, y1, z1)

        shell: list[Tri] = [
            # Bottom (-Z)
            (p000, p010, p110),
            (p000, p110, p100),
            # Top (+Z)
            (p001, p101, p111),
            (p001, p111, p011),
            # Front (-Y)
            (p000, p100, p101),
            (p000, p101, p001),
            # Back (+Y)
            (p010, p011, p111),
            (p010, p111, p110),
            # Left (-X)
            (p000, p001, p011),
            (p000, p011, p010),
            # Right (+X)
            (p100, p110, p111),
            (p100, p111, p101),
        ]
        self._append_closed_shell(shell)

    def add_prism_rings(
        self,
        ring0: Sequence[Sequence[float]],
        ring1: Sequence[Sequence[float]],
        *,
        cap_bottom: bool = True,
        cap_top: bool = True,
    ) -> None:
        r0 = [_vec3(p) for p in ring0]
        r1 = [_vec3(p) for p in ring1]
        n = len(r0)
        if n < 3 or len(r1) != n:
            raise ValueError("add_prism_rings requires two equal-length rings with >= 3 points")

        shell: list[Tri] = []
        for i in range(n):
            j = (i + 1) % n
            shell.append((r0[i], r0[j], r1[j]))
            shell.append((r0[i], r1[j], r1[i]))

        if cap_bottom:
            c0: Vec3 = (
                sum(p[0] for p in r0) / n,
                sum(p[1] for p in r0) / n,
                sum(p[2] for p in r0) / n,
            )
            for i in range(n):
                j = (i + 1) % n
                shell.append((c0, r0[j], r0[i]))

        if cap_top:
            c1: Vec3 = (
                sum(p[0] for p in r1) / n,
                sum(p[1] for p in r1) / n,
                sum(p[2] for p in r1) / n,
            )
            for i in range(n):
                j = (i + 1) % n
                shell.append((c1, r1[i], r1[j]))

        if cap_bottom and cap_top:
            self._append_closed_shell(shell)
        else:
            self._tris.extend(shell)

    def add_lofted_rings(
        self,
        rings: Sequence[Sequence[Sequence[float]]],
        *,
        cap_ends: bool = True,
    ) -> None:
        if len(rings) < 2:
            raise ValueError("add_lofted_rings requires at least 2 rings")
        coerced = [[_vec3(p) for p in ring] for ring in rings]
        n = len(coerced[0])
        if n < 3 or any(len(r) != n for r in coerced):
            raise ValueError("All lofted rings must have the same length >= 3")

        shell: list[Tri] = []
        for k in range(len(coerced) - 1):
            r0 = coerced[k]
            r1 = coerced[k + 1]
            for i in range(n):
                j = (i + 1) % n
                shell.append((r0[i], r0[j], r1[j]))
                shell.append((r0[i], r1[j], r1[i]))

        if cap_ends:
            r_start = coerced[0]
            r_end = coerced[-1]
            c0: Vec3 = (
                sum(p[0] for p in r_start) / n,
                sum(p[1] for p in r_start) / n,
                sum(p[2] for p in r_start) / n,
            )
            c1: Vec3 = (
                sum(p[0] for p in r_end) / n,
                sum(p[1] for p in r_end) / n,
                sum(p[2] for p in r_end) / n,
            )
            for i in range(n):
                j = (i + 1) % n
                shell.append((c0, r_start[j], r_start[i]))
                shell.append((c1, r_end[i], r_end[j]))
            self._append_closed_shell(shell)
        else:
            self._tris.extend(shell)

    def add_annulus(
        self,
        r_in: float,
        r_out: float,
        z0: float,
        z1: float,
        *,
        segs: int = 72,
        cx: float = 0.0,
        cy: float = 0.0,
        r_out_fn: Callable[[float], float] | None = None,
        r_in_fn: Callable[[float], float] | None = None,
        z1_fn: Callable[[float], float] | None = None,
        z0_fn: Callable[[float], float] | None = None,
    ) -> None:
        if segs < 3:
            raise ValueError("segs must be >= 3")
        if z0 > z1 and z0_fn is None and z1_fn is None:
            z0, z1 = z1, z0

        ob: list[Vec3] = []
        ot: list[Vec3] = []
        ib: list[Vec3] = []
        it: list[Vec3] = []
        zb_vals: list[float] = []
        zt_vals: list[float] = []

        solid_center = (r_in <= 1e-6 and r_in_fn is None)
        for i in range(segs):
            theta = (2.0 * math.pi * i) / segs
            ct = math.cos(theta)
            st = math.sin(theta)
            ro = float(r_out_fn(theta)) if r_out_fn is not None else float(r_out)
            zb = float(z0_fn(theta)) if z0_fn is not None else float(z0)
            zt = float(z1_fn(theta)) if z1_fn is not None else float(z1)
            zb_vals.append(zb)
            zt_vals.append(zt)
            ob.append((cx + ro * ct, cy + ro * st, zb))
            ot.append((cx + ro * ct, cy + ro * st, zt))
            if not solid_center:
                ri = float(r_in_fn(theta)) if r_in_fn is not None else float(r_in)
                ib.append((cx + ri * ct, cy + ri * st, zb))
                it.append((cx + ri * ct, cy + ri * st, zt))

        shell: list[Tri] = []
        if solid_center:
            cb: Vec3 = (float(cx), float(cy), sum(zb_vals) / segs)
            ct_pt: Vec3 = (float(cx), float(cy), sum(zt_vals) / segs)
            for i in range(segs):
                j = (i + 1) % segs
                shell.append((ob[i], ob[j], ot[j]))
                shell.append((ob[i], ot[j], ot[i]))
                shell.append((ct_pt, ot[i], ot[j]))
                shell.append((cb, ob[j], ob[i]))
        else:
            for i in range(segs):
                j = (i + 1) % segs
                # Outer wall
                shell.append((ob[i], ob[j], ot[j]))
                shell.append((ob[i], ot[j], ot[i]))
                # Inner bore wall
                shell.append((ib[i], it[j], ib[j]))
                shell.append((ib[i], it[i], it[j]))
                # Top ring
                shell.append((it[i], ot[i], ot[j]))
                shell.append((it[i], ot[j], it[j]))
                # Bottom ring
                shell.append((ib[i], ob[j], ob[i]))
                shell.append((ib[i], ib[j], ob[j]))
        self._append_closed_shell(shell)

    def add_cylinder(
        self,
        r: float,
        z0: float,
        z1: float,
        *,
        segs: int = 48,
        cx: float = 0.0,
        cy: float = 0.0,
    ) -> None:
        if r <= 0.0:
            raise ValueError("Cylinder radius must be > 0")
        self.add_annulus(0.0, r, z0, z1, segs=segs, cx=cx, cy=cy)

    def add_tube(
        self,
        r_in: float,
        r_out: float,
        z0: float,
        z1: float,
        *,
        segs: int = 48,
        cx: float = 0.0,
        cy: float = 0.0,
    ) -> None:
        if r_in <= 0.0 or r_out <= r_in:
            raise ValueError("Tube requires 0 < r_in < r_out")
        self.add_annulus(r_in, r_out, z0, z1, segs=segs, cx=cx, cy=cy)

    def add_arc_wedge(
        self,
        r_in: float,
        r_out: float,
        a0_deg: float,
        a1_deg: float,
        z0_start: float,
        z0_end: float,
        thick: float,
        *,
        steps: int = 18,
        cx: float = 0.0,
        cy: float = 0.0,
        taper_radial: float = 0.0,
    ) -> None:
        if steps < 1:
            raise ValueError("steps must be >= 1")
        if thick <= 0.0:
            raise ValueError("thick must be > 0")
        if r_out <= r_in:
            raise ValueError("r_out must be > r_in")

        ib: list[Vec3] = []
        it: list[Vec3] = []
        ob: list[Vec3] = []
        ot: list[Vec3] = []

        for k in range(steps + 1):
            u = k / steps
            ang = math.radians(a0_deg + (a1_deg - a0_deg) * u)
            ca = math.cos(ang)
            sa = math.sin(ang)
            zb = z0_start + (z0_end - z0_start) * u
            zt = zb + thick
            ro = r_out - taper_radial * (1.0 - u)
            ib.append((cx + r_in * ca, cy + r_in * sa, zb))
            it.append((cx + r_in * ca, cy + r_in * sa, zt))
            ob.append((cx + ro * ca, cy + ro * sa, zb))
            ot.append((cx + ro * ca, cy + ro * sa, zt))

        shell: list[Tri] = []
        for i in range(steps):
            j = i + 1
            shell.append((ob[i], ob[j], ot[j]))
            shell.append((ob[i], ot[j], ot[i]))
            shell.append((ib[i], it[j], ib[j]))
            shell.append((ib[i], it[i], it[j]))
            shell.append((it[i], ot[i], ot[j]))
            shell.append((it[i], ot[j], it[j]))
            shell.append((ib[i], ob[j], ob[i]))
            shell.append((ib[i], ib[j], ob[j]))
        # Start and end radial caps
        shell.append((ib[0], ob[0], ot[0]))
        shell.append((ib[0], ot[0], it[0]))
        shell.append((ib[-1], ot[-1], ob[-1]))
        shell.append((ib[-1], it[-1], ot[-1]))
        self._append_closed_shell(shell)

    def add_extruded_polygon(
        self,
        poly_xy: Sequence[tuple[float, float]],
        z0: float,
        z1: float,
        *,
        cx: float = 0.0,
        cy: float = 0.0,
    ) -> None:
        if z0 > z1:
            z0, z1 = z1, z0
        if (z1 - z0) <= 1e-9:
            raise ValueError("Extrusion height must be strictly positive")
        pts = [(cx + float(x), cy + float(y)) for x, y in poly_xy]
        n = len(pts)
        if n < 3:
            raise ValueError("Polygon must have >= 3 vertices")
        area2 = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
        if area2 < 0.0:
            pts.reverse()
        tris_2d = _ear_clip_2d(pts)
        shell: list[Tri] = []
        for ia, ib, ic in tris_2d:
            pa, pb, pc = pts[ia], pts[ib], pts[ic]
            shell.append(((pa[0], pa[1], z1), (pb[0], pb[1], z1), (pc[0], pc[1], z1)))
            shell.append(((pa[0], pa[1], z0), (pc[0], pc[1], z0), (pb[0], pb[1], z0)))
        for i in range(n):
            j = (i + 1) % n
            p0, p1 = pts[i], pts[j]
            b0 = (p0[0], p0[1], z0)
            b1 = (p1[0], p1[1], z0)
            t0 = (p0[0], p0[1], z1)
            t1 = (p1[0], p1[1], z1)
            shell.append((b0, b1, t1))
            shell.append((b0, t1, t0))
        self._append_closed_shell(shell)

    def add_bored_box(
        self,
        x0: float,
        y0: float,
        z0: float,
        x1: float,
        y1: float,
        z1: float,
        bore_r: float,
        *,
        cx: float | None = None,
        cy: float | None = None,
        segs: int = 48,
        radial_rings: int = 2,
    ) -> None:
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        if z0 > z1:
            z0, z1 = z1, z0
        bcx = 0.5 * (x0 + x1) if cx is None else float(cx)
        bcy = 0.5 * (y0 + y1) if cy is None else float(cy)
        if bore_r <= 0.0 or not (x0 + bore_r < bcx < x1 - bore_r and y0 + bore_r < bcy < y1 - bore_r):
            raise ValueError("Bore circle must lie strictly inside box bounds")

        base_angles = [-math.pi + (2.0 * math.pi * i) / segs for i in range(segs)]
        corner_angles = [
            math.atan2(y0 - bcy, x0 - bcx),
            math.atan2(y0 - bcy, x1 - bcx),
            math.atan2(y1 - bcy, x1 - bcx),
            math.atan2(y1 - bcy, x0 - bcx),
        ]
        all_ang = sorted(base_angles + corner_angles)
        th: list[float] = []
        for a in all_ang:
            if not th or (a - th[-1]) > 1e-4:
                th.append(a)
        if len(th) > 2 and (th[0] + 2.0 * math.pi - th[-1]) <= 1e-4:
            th.pop()

        n = len(th)
        inner_xy: list[tuple[float, float]] = []
        outer_xy: list[tuple[float, float]] = []
        for a in th:
            ca, sa = math.cos(a), math.sin(a)
            inner_xy.append((bcx + bore_r * ca, bcy + bore_r * sa))
            tx = (x1 - bcx) / ca if ca > 1e-9 else ((x0 - bcx) / ca if ca < -1e-9 else 1e9)
            ty = (y1 - bcy) / sa if sa > 1e-9 else ((y0 - bcy) / sa if sa < -1e-9 else 1e9)
            t_hit = min(tx, ty)
            outer_xy.append((bcx + t_hit * ca, bcy + t_hit * sa))

        rings_b: list[list[Vec3]] = []
        rings_t: list[list[Vec3]] = []
        for k in range(radial_rings + 1):
            u = k / radial_rings
            rb: list[Vec3] = []
            rt: list[Vec3] = []
            for i in range(n):
                px = inner_xy[i][0] * (1.0 - u) + outer_xy[i][0] * u
                py = inner_xy[i][1] * (1.0 - u) + outer_xy[i][1] * u
                rb.append((px, py, z0))
                rt.append((px, py, z1))
            rings_b.append(rb)
            rings_t.append(rt)

        shell: list[Tri] = []
        for i in range(n):
            j = (i + 1) % n
            ib0, ib1 = rings_b[0][i], rings_b[0][j]
            it0, it1 = rings_t[0][i], rings_t[0][j]
            shell.append((ib0, it1, ib1))
            shell.append((ib0, it0, it1))

            ob0, ob1 = rings_b[-1][i], rings_b[-1][j]
            ot0, ot1 = rings_t[-1][i], rings_t[-1][j]
            shell.append((ob0, ob1, ot1))
            shell.append((ob0, ot1, ot0))

            for k in range(radial_rings):
                b_in0, b_in1 = rings_b[k][i], rings_b[k][j]
                b_out0, b_out1 = rings_b[k + 1][i], rings_b[k + 1][j]
                shell.append((b_in0, b_out1, b_out0))
                shell.append((b_in0, b_in1, b_out1))

                t_in0, t_in1 = rings_t[k][i], rings_t[k][j]
                t_out0, t_out1 = rings_t[k + 1][i], rings_t[k + 1][j]
                shell.append((t_in0, t_out0, t_out1))
                shell.append((t_in0, t_out1, t_in1))

        self._append_closed_shell(shell)


def _verify_mesh_stdlib(tri_list: list[Tri]) -> dict[str, Any]:
    n_tri = len(tri_list)
    if n_tri == 0:
        return {
            "triangles": 0,
            "open_edges": 0,
            "non_manifold_edges": 0,
            "degenerate_tris": 0,
            "signed_volume_cm3": 0.0,
            "bbox_min": [0.0, 0.0, 0.0],
            "bbox_max": [0.0, 0.0, 0.0],
            "watertight": False,
        }

    edge_counts: dict[tuple[tuple[int, int, int], tuple[int, int, int]], int] = {}
    degenerate_tris = 0
    vol_mm3_6 = 0.0
    bmin = [math.inf, math.inf, math.inf]
    bmax = [-math.inf, -math.inf, -math.inf]

    for v0, v1, v2 in tri_list:
        all_coords = (
            v0[0], v0[1], v0[2],
            v1[0], v1[1], v1[2],
            v2[0], v2[1], v2[2],
        )
        if not all(math.isfinite(c) for c in all_coords):
            degenerate_tris += 1
            continue

        p0 = (_f32(v0[0]), _f32(v0[1]), _f32(v0[2]))
        p1 = (_f32(v1[0]), _f32(v1[1]), _f32(v1[2]))
        p2 = (_f32(v2[0]), _f32(v2[1]), _f32(v2[2]))

        for p in (p0, p1, p2):
            for axis in range(3):
                if p[axis] < bmin[axis]:
                    bmin[axis] = p[axis]
                if p[axis] > bmax[axis]:
                    bmax[axis] = p[axis]

        # Signed volume contribution on float32 vertices
        cx_v = p1[1] * p2[2] - p1[2] * p2[1]
        cy_v = p1[2] * p2[0] - p1[0] * p2[2]
        cz_v = p1[0] * p2[1] - p1[1] * p2[0]
        vol_mm3_6 += p0[0] * cx_v + p0[1] * cy_v + p0[2] * cz_v

        # Triangle area on float32 vertices
        e1x, e1y, e1z = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        e2x, e2y, e2z = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
        nx = e1y * e2z - e1z * e2y
        ny = e1z * e2x - e1x * e2z
        nz = e1x * e2y - e1y * e2x
        area = 0.5 * math.sqrt(nx * nx + ny * ny + nz * nz)

        q0 = (round(p0[0] * 1e4), round(p0[1] * 1e4), round(p0[2] * 1e4))
        q1 = (round(p1[0] * 1e4), round(p1[1] * 1e4), round(p1[2] * 1e4))
        q2 = (round(p2[0] * 1e4), round(p2[1] * 1e4), round(p2[2] * 1e4))
        if area <= 1e-8 or q0 == q1 or q1 == q2 or q2 == q0:
            degenerate_tris += 1

        for qa, qb in ((q0, q1), (q1, q2), (q2, q0)):
            key = (qa, qb) if qa < qb else (qb, qa)
            edge_counts[key] = edge_counts.get(key, 0) + 1

    open_edges = 0
    non_manifold_edges = 0
    for cnt in edge_counts.values():
        if cnt == 1:
            open_edges += 1
        elif cnt > 2:
            non_manifold_edges += 1

    signed_vol_cm3 = vol_mm3_6 / 6000.0
    if not all(math.isfinite(v) for v in bmin + bmax):
        bmin = [0.0, 0.0, 0.0]
        bmax = [0.0, 0.0, 0.0]

    watertight = (
        n_tri > 0
        and open_edges == 0
        and non_manifold_edges == 0
        and degenerate_tris == 0
        and signed_vol_cm3 > 0.0
    )
    return {
        "triangles": n_tri,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "degenerate_tris": degenerate_tris,
        "signed_volume_cm3": signed_vol_cm3,
        "bbox_min": [float(bmin[0]), float(bmin[1]), float(bmin[2])],
        "bbox_max": [float(bmax[0]), float(bmax[1]), float(bmax[2])],
        "watertight": watertight,
    }


def _verify_mesh_numpy(arr_f64: Any) -> dict[str, Any]:
    n_tri = int(arr_f64.shape[0])
    if n_tri == 0:
        return _verify_mesh_stdlib([])
    if not bool(_np.all(_np.isfinite(arr_f64))):
        return _verify_mesh_stdlib([
            ((float(t[0, 0]), float(t[0, 1]), float(t[0, 2])),
             (float(t[1, 0]), float(t[1, 1]), float(t[1, 2])),
             (float(t[2, 0]), float(t[2, 1]), float(t[2, 2])))
            for t in arr_f64
        ])

    f32 = arr_f64.astype(_np.float32)
    v = f32.astype(_np.float64)
    v0, v1, v2 = v[:, 0], v[:, 1], v[:, 2]
    cross = _np.cross(v1 - v0, v2 - v0)
    areas = 0.5 * _np.linalg.norm(cross, axis=1)
    vol_mm3 = float(_np.sum(_np.einsum("ij,ij->i", v0, _np.cross(v1, v2))) / 6.0)
    signed_vol_cm3 = vol_mm3 / 1000.0

    q = _np.round(v * 1e4).astype(_np.int64)
    distinct = (
        _np.any(q[:, 0] != q[:, 1], axis=1)
        & _np.any(q[:, 1] != q[:, 2], axis=1)
        & _np.any(q[:, 2] != q[:, 0], axis=1)
    )
    degenerate_tris = int(_np.sum((areas <= 1e-8) | (~distinct)))

    edge_counts: dict[tuple[tuple[int, int, int], tuple[int, int, int]], int] = {}
    for tri in q.tolist():
        p0 = (tri[0][0], tri[0][1], tri[0][2])
        p1 = (tri[1][0], tri[1][1], tri[1][2])
        p2 = (tri[2][0], tri[2][1], tri[2][2])
        for qa, qb in ((p0, p1), (p1, p2), (p2, p0)):
            key = (qa, qb) if qa < qb else (qb, qa)
            edge_counts[key] = edge_counts.get(key, 0) + 1

    open_edges = 0
    non_manifold_edges = 0
    for cnt in edge_counts.values():
        if cnt == 1:
            open_edges += 1
        elif cnt > 2:
            non_manifold_edges += 1

    pts = v.reshape(-1, 3)
    bmin = pts.min(axis=0).tolist()
    bmax = pts.max(axis=0).tolist()
    watertight = (
        n_tri > 0
        and open_edges == 0
        and non_manifold_edges == 0
        and degenerate_tris == 0
        and signed_vol_cm3 > 0.0
    )
    return {
        "triangles": n_tri,
        "open_edges": open_edges,
        "non_manifold_edges": non_manifold_edges,
        "degenerate_tris": degenerate_tris,
        "signed_volume_cm3": signed_vol_cm3,
        "bbox_min": [float(bmin[0]), float(bmin[1]), float(bmin[2])],
        "bbox_max": [float(bmax[0]), float(bmax[1]), float(bmax[2])],
        "watertight": watertight,
    }


def verify_mesh(
    tris: SolidMesh | Iterable[Any],
    *,
    _force_stdlib: bool = False,
) -> dict[str, Any]:
    """Verify float32-quantized manifoldness, degeneracy, bounding box, and signed volume."""
    if _np is not None and not _force_stdlib:
        if isinstance(tris, SolidMesh):
            raw = tris._tris
            arr = _np.asarray(raw, dtype=_np.float64) if raw else _np.zeros((0, 3, 3), dtype=_np.float64)
        else:
            arr = _np.asarray(list(tris) if not hasattr(tris, "shape") else tris, dtype=_np.float64)
            if arr.size == 0:
                arr = _np.zeros((0, 3, 3), dtype=_np.float64)
        return _verify_mesh_numpy(arr)
    return _verify_mesh_stdlib(_coerce_triangles(tris))


def write_binary_stl(
    path: str | Path,
    tris: SolidMesh | Iterable[Any],
    header_label: str = "Zoe Frontier Showcase",
    *,
    _force_stdlib: bool = False,
) -> dict[str, Any]:
    """Verify mesh watertightness + positive volume and write a standard binary STL file."""
    out_path = Path(path)
    tri_list = _coerce_triangles(tris)
    rep = verify_mesh(tri_list, _force_stdlib=_force_stdlib)
    if not rep["watertight"] or rep["signed_volume_cm3"] <= 0.0:
        raise ValueError(
            f"Refusing to write non-watertight or non-positive-volume STL ({out_path.name}): {rep}"
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    hdr = header_label.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    n_tri = len(tri_list)
    pack_rec = struct.Struct("<12fH").pack

    with out_path.open("wb") as fh:
        fh.write(hdr)
        fh.write(struct.pack("<I", n_tri))
        if _np is not None and not _force_stdlib:
            arr = _np.asarray(tri_list, dtype=_np.float64)
            f32 = arr.astype(_np.float32)
            v0, v1, v2 = arr[:, 0], arr[:, 1], arr[:, 2]
            cross = _np.cross(v1 - v0, v2 - v0)
            norms = _np.linalg.norm(cross, axis=1, keepdims=True)
            norms = _np.where(norms > 0.0, norms, 1.0)
            unit_n = (cross / norms).astype(_np.float32)
            for i in range(n_tri):
                n_i = unit_n[i]
                p0, p1, p2 = f32[i, 0], f32[i, 1], f32[i, 2]
                fh.write(
                    pack_rec(
                        float(n_i[0]), float(n_i[1]), float(n_i[2]),
                        float(p0[0]), float(p0[1]), float(p0[2]),
                        float(p1[0]), float(p1[1]), float(p1[2]),
                        float(p2[0]), float(p2[1]), float(p2[2]),
                        0,
                    )
                )
        else:
            for v0, v1, v2 in tri_list:
                e1x, e1y, e1z = v1[0] - v0[0], v1[1] - v0[1], v1[2] - v0[2]
                e2x, e2y, e2z = v2[0] - v0[0], v2[1] - v0[1], v2[2] - v0[2]
                nx = e1y * e2z - e1z * e2y
                ny = e1z * e2x - e1x * e2z
                nz = e1x * e2y - e1y * e2x
                nlen = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nlen > 0.0:
                    nx /= nlen
                    ny /= nlen
                    nz /= nlen
                fh.write(
                    pack_rec(
                        _f32(nx), _f32(ny), _f32(nz),
                        _f32(v0[0]), _f32(v0[1]), _f32(v0[2]),
                        _f32(v1[0]), _f32(v1[1]), _f32(v1[2]),
                        _f32(v2[0]), _f32(v2[1]), _f32(v2[2]),
                        0,
                    )
                )

    bmin = rep["bbox_min"]
    bmax = rep["bbox_max"]
    dims = [round(bmax[k] - bmin[k], 3) for k in range(3)]
    return {
        **rep,
        "file": out_path.name,
        "bytes": out_path.stat().st_size,
        "dims_mm": dims,
        "volume_cm3": round(rep["signed_volume_cm3"], 4),
    }


def read_binary_stl(path: str | Path) -> tuple[bytes, list[Tri]]:
    """Read a binary STL file using pure stdlib struct, returning (header_80B, triangles)."""
    in_path = Path(path)
    data = in_path.read_bytes()
    if len(data) < 84:
        raise ValueError(f"STL file too short ({len(data)} bytes): {in_path}")
    header = data[:80]
    (n_tri,) = struct.unpack_from("<I", data, 80)
    expected = 84 + n_tri * 50
    if len(data) != expected:
        raise ValueError(
            f"Binary STL size mismatch for {in_path.name}: expected {expected} bytes, got {len(data)}"
        )
    rec_struct = struct.Struct("<12fH")
    tris: list[Tri] = []
    offset = 84
    for _ in range(n_tri):
        vals = rec_struct.unpack_from(data, offset)
        offset += 50
        tris.append(
            (
                (vals[3], vals[4], vals[5]),
                (vals[6], vals[7], vals[8]),
                (vals[9], vals[10], vals[11]),
            )
        )
    return header, tris


def build_male_twistlock_bayonet(
    z_flange_base: float = 0.0,
    flange_h: float = 3.4,
    with_knurls: bool = True,
    bore_r: float = 9.0,
) -> SolidMesh:
    """Build the canonical 72mm 3-lead male twist-lock bayonet collar matching 02/07/12 1:1."""
    if flange_h <= 0.0:
        raise ValueError("flange_h must be > 0")
    if bore_r < 0.0 or bore_r >= 22.0:
        raise ValueError("bore_r must be in [0, 22.0)")

    spec = TWISTLOCK_72MM_SPEC
    flange_r = spec["flange_od_mm"] * 0.5
    knurl_amp = spec["knurl_amp_mm"]
    knurl_n = spec["knurl_count"]
    neck_r = spec["neck_od_mm"] * 0.5
    neck_h = spec["neck_h_mm"]
    lug_count = spec["lug_count"]
    lug_arc = spec["lug_arc_deg"]
    lug_r_in = spec["lug_r_in_mm"]
    lug_r_out = spec["lug_r_out_mm"]
    lug_taper = spec["lug_taper_radial_mm"]
    lug_z_start = spec["lug_z_start_mm"]
    lug_lead = spec["lug_helical_lead_mm"]
    lug_thick = spec["lug_thick_mm"]

    mesh = SolidMesh()
    z_flange_top = z_flange_base + flange_h

    # 1. 72mm outer flange (optionally 36-knurl perimeter)
    r_fn = (lambda t: flange_r + knurl_amp * math.cos(knurl_n * t)) if with_knurls else None
    mesh.add_annulus(
        bore_r,
        flange_r,
        z_flange_base,
        z_flange_top,
        segs=108 if with_knurls else 72,
        r_out_fn=r_fn,
    )

    # 2. 46mm diameter neck overlapping 0.4mm into flange (distinct non-coincident sub-shell)
    overlap = min(0.4, 0.25 * flange_h)
    mesh.add_annulus(
        bore_r,
        neck_r,
        z_flange_top - overlap,
        z_flange_top + neck_h,
        segs=72,
    )

    # 3. 3x 48-deg helical bayonet lugs overlapping 0.8mm into neck
    step_deg = 360.0 / lug_count
    for k in range(lug_count):
        a0 = k * step_deg
        mesh.add_arc_wedge(
            lug_r_in,
            lug_r_out,
            a0,
            a0 + lug_arc,
            z_flange_top + lug_z_start,
            z_flange_top + lug_z_start + lug_lead,
            lug_thick,
            steps=18,
            taper_radial=lug_taper,
        )

    return mesh
