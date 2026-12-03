"""Maison Zoe - Sculptor-Grade Printable Anatomy & Interlocking Couture CAD Engine (v3.0).

"Zoe Maison as in a Sculptor" - Generates 11 closed, positive-volume, 100% watertight
2-manifold DMLS Ti-6Al-4V and SLS TPU-90A assemblies pairing sculpted organic human
body parts (derived from CC0 1.0 Vitruvian human surface topology) with physically
interlocking high-fashion stabilizing & sensor-calibration wearables:

  - Paired Body-Part <-> Wearable Architecture:
      Print a functional sculpted anatomical zone (e.g. MZ-A4 Forearm & 5-Fingered Hand),
      then slide/click sculptural titanium & champagne-gold stabilizer rings (MZ-04) and
      kinetic wrist cuff (MZ-03) onto precision phalanx & wrist docking channels to:
        1. Mechanically stabilize joints and tendon-sheath routing,
        2. Accelerate biometric/kinematic adaptation via passive N52 Hall-flux & IMU
           calibration fiducials (non-clinical ergonomic metrology), and
        3. Style the anatomy as museum-grade Parisian haute-couture jewelry.
  - Single-Tool Standard: One Torx T5 / M3 driver disassembles every seam (zero glue).
  - Multi-Material 3MF & Dual-Metal GLB: Every assembly tags each vertex with its
    structural role (0.0 = Anatomical Body Part, 1.0 = Interlocking Couture Wearable,
    0.5 = Precision Torx / Ceramic Bearing / Hall-Flux Fiducial Hardware) plus exact
    3D mechanical docking vectors for live 60 FPS WebGL2 Dock/Undock inspection and
    separate-object .3MF slicer import.

Constitutional & Branding Invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""

from __future__ import annotations

import functools
import hashlib
import json
import math
import pathlib
import struct
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy.spatial import cKDTree

CONSTITUTIONAL_INVARIANTS = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
    "open_edition": True,
    "modular_repairability_standard": "Single-Tool Torx T5 / M3 Captive Fasteners & Interlocking Wearable Calibration Docks (Zero Permanent Adhesives)",
}

TI6AL4V_DENSITY_G_CM3 = 4.43
PA12_DENSITY_G_CM3 = 1.01
TPU90A_DENSITY_G_CM3 = 1.18

ENGINE_DIR = pathlib.Path(__file__).resolve().parent
ANATOMY_NPZ_PATH = ENGINE_DIR / "zoe_sculptor_anatomy_cc0.npz"


@dataclass
class SolidMesh:
    """Watertight oriented closed triangle mesh in millimeters (Z-up print bed)."""

    name: str
    vertices: np.ndarray                 # (N, 3) float32 in mm
    faces: np.ndarray                    # (M, 3) uint32 CCW outward
    roles: Optional[np.ndarray] = None   # (N,) float32: 0=Body, 1=Wearable, 0.5=Hardware
    dock_vec: Optional[np.ndarray] = None  # (N, 3) float32 in mm: wearable undock displacement


def with_role(
    mesh: SolidMesh,
    role: float,
    dock: Tuple[float, float, float] | np.ndarray = (0.0, 0.0, 0.0),
) -> SolidMesh:
    n = len(mesh.vertices)
    r = np.full(n, float(role), dtype=np.float32)
    dv = np.broadcast_to(np.asarray(dock, dtype=np.float32), (n, 3)).copy()
    return SolidMesh(name=mesh.name, vertices=mesh.vertices, faces=mesh.faces, roles=r, dock_vec=dv)


def merge_solids(name: str, parts: List[SolidMesh]) -> SolidMesh:
    vs, fs, rs, dvs = [], [], [], []
    off = 0
    for p in parts:
        n = len(p.vertices)
        if n == 0 or len(p.faces) == 0:
            continue
        vs.append(p.vertices.astype(np.float32))
        fs.append(p.faces.astype(np.uint32) + off)
        rs.append(
            p.roles.astype(np.float32)
            if p.roles is not None and len(p.roles) == n
            else np.zeros(n, dtype=np.float32)
        )
        dvs.append(
            p.dock_vec.astype(np.float32)
            if p.dock_vec is not None and len(p.dock_vec) == n
            else np.zeros((n, 3), dtype=np.float32)
        )
        off += n
    return SolidMesh(
        name=name,
        vertices=np.vstack(vs),
        faces=np.vstack(fs),
        roles=np.concatenate(rs),
        dock_vec=np.vstack(dvs),
    )


def verify_watertight_manifold(mesh: SolidMesh) -> Dict[str, object]:
    """Exact topological and volumetric audit for industrial 3D/4D printability."""
    v = mesh.vertices.astype(np.float64)
    f = mesh.faces.astype(np.int64)
    assert np.isfinite(v).all(), f"Non-finite vertices in {mesh.name}"
    assert len(f) > 0, f"Empty faces in {mesh.name}"

    e0 = f[:, [0, 1]]
    e1 = f[:, [1, 2]]
    e2 = f[:, [2, 0]]
    directed = np.vstack([e0, e1, e2])
    undirected = np.sort(directed, axis=1)
    _, counts = np.unique(undirected, axis=0, return_counts=True)
    boundary_edges = int(np.sum(counts == 1))
    non_manifold_edges = int(np.sum(counts > 2))

    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    signed_vol_mm3 = float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)
    area_mm2 = float(0.5 * np.sum(np.linalg.norm(np.cross(v1 - v0, v2 - v0), axis=1)))
    dims = v.max(axis=0) - v.min(axis=0)
    vol_cm3 = abs(signed_vol_mm3) / 1000.0

    wearable_tris = 0
    body_tris = int(len(f))
    if mesh.roles is not None and len(mesh.roles) == len(v):
        tri_role = mesh.roles[f].mean(axis=1)
        wearable_tris = int(np.sum(tri_role >= 0.35))
        body_tris = int(len(f)) - wearable_tris

    return {
        "watertight": boundary_edges == 0 and non_manifold_edges == 0,
        "oriented_positive": signed_vol_mm3 > 0.0,
        "boundary_edges": boundary_edges,
        "non_manifold_edges": non_manifold_edges,
        "vertices": int(len(v)),
        "triangles": int(len(f)),
        "body_triangles": body_tris,
        "wearable_triangles": wearable_tris,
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


def compute_vertex_normals(v: np.ndarray, f: np.ndarray) -> np.ndarray:
    v64 = v.astype(np.float64)
    v0, v1, v2 = v64[f[:, 0]], v64[f[:, 1]], v64[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(v64)
    np.add.at(vn, f[:, 0], fn)
    np.add.at(vn, f[:, 1], fn)
    np.add.at(vn, f[:, 2], fn)
    return np.divide(vn, np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12))


# =============================================================================
# SCULPTOR TOPOLOGY ENGINE: LOOP SUBDIVISION + EXACT PLANAR MANIFOLD CLIPPING
# =============================================================================
@functools.lru_cache(maxsize=1)
def _load_sculptor_reference() -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict, cKDTree, np.ndarray, cKDTree]:
    data = np.load(ANATOMY_NPZ_PATH)
    v_full = data["v_full_mm"].astype(np.float64)
    f_body = data["f_body"].astype(np.int32)
    v_arm = data["v_arm_upright_mm"].astype(np.float64)
    f_arm = data["f_arm_upright"].astype(np.int32)
    meta = json.loads(bytes(data["meta_json"]).decode("utf-8"))
    vn_full = compute_vertex_normals(v_full, f_body)
    tree = cKDTree(v_full)
    # Torso/head/pelvis-only KDTree (excludes hanging arms below shoulder Z=1315)
    torso_mask = ~((np.abs(v_full[:, 0]) > 166.0) & (v_full[:, 2] < 1315.0) & (v_full[:, 2] > 760.0))
    torso_indices = np.where(torso_mask)[0]
    tree_torso = (cKDTree(v_full[torso_indices]), torso_indices)
    return v_full, f_body, v_arm, f_arm, meta, tree, vn_full, tree_torso


@functools.lru_cache(maxsize=1)
def _load_subdivided_body() -> Tuple[np.ndarray, np.ndarray]:
    v_full, f_body, *_ = _load_sculptor_reference()
    return loop_subdivide_mesh(v_full, f_body)


def loop_subdivide_mesh(v: np.ndarray, f: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    """One level of smooth Loop subdivision preserving exact manifold topology."""
    v64 = np.asarray(v, dtype=np.float64)
    f32 = np.asarray(f, dtype=np.int32)
    nv = len(v64)

    edge_opp: Dict[Tuple[int, int], List[int]] = {}
    nbrs: List[set] = [set() for _ in range(nv)]
    for a, b, c in f32:
        ia, ib, ic = int(a), int(b), int(c)
        nbrs[ia].update((ib, ic))
        nbrs[ib].update((ia, ic))
        nbrs[ic].update((ia, ib))
        for u, w, op in ((ia, ib, ic), (ib, ic, ia), (ic, ia, ib)):
            ek = (u, w) if u < w else (w, u)
            edge_opp.setdefault(ek, []).append(op)

    out_v = np.zeros((nv + len(edge_opp), 3), dtype=np.float64)
    for i in range(nv):
        nb = list(nbrs[i])
        k = len(nb)
        if k < 3:
            out_v[i] = v64[i]
            continue
        bnd = [j for j in nb if len(edge_opp[(i, j) if i < j else (j, i)]) == 1]
        if len(bnd) == 2:
            out_v[i] = 0.75 * v64[i] + 0.125 * (v64[bnd[0]] + v64[bnd[1]])
        else:
            beta = 3.0 / 16.0 if k == 3 else 3.0 / (8.0 * k)
            smooth = (1.0 - k * beta) * v64[i] + beta * v64[nb].sum(axis=0)
            out_v[i] = 0.20 * v64[i] + 0.80 * smooth

    edge_idx: Dict[Tuple[int, int], int] = {}
    cursor = nv
    for ek, opps in edge_opp.items():
        u, w = ek
        if len(opps) == 2:
            pt = 0.375 * (v64[u] + v64[w]) + 0.125 * (v64[opps[0]] + v64[opps[1]])
        else:
            pt = 0.5 * (v64[u] + v64[w])
        edge_idx[ek] = cursor
        out_v[cursor] = pt
        cursor += 1

    out_f = np.empty((len(f32) * 4, 3), dtype=np.int32)
    for ti, (a, b, c) in enumerate(f32):
        ia, ib, ic = int(a), int(b), int(c)
        eab = edge_idx[(ia, ib) if ia < ib else (ib, ia)]
        ebc = edge_idx[(ib, ic) if ib < ic else (ic, ib)]
        eca = edge_idx[(ic, ia) if ic < ia else (ia, ic)]
        base = ti * 4
        out_f[base] = (ia, eab, eca)
        out_f[base + 1] = (ib, ebc, eab)
        out_f[base + 2] = (ic, eca, ebc)
        out_f[base + 3] = (eab, ebc, eca)
    return out_v, out_f


def _ear_clip_2d(pts2d: np.ndarray) -> List[Tuple[int, int, int]]:
    """Exact 2D ear-clipping triangulation for arbitrary simple planar cut loops."""
    m0 = len(pts2d)
    if m0 < 3:
        return []
    area2 = sum(
        pts2d[i, 0] * pts2d[(i + 1) % m0, 1] - pts2d[(i + 1) % m0, 0] * pts2d[i, 1]
        for i in range(m0)
    )
    idxs = list(range(m0))
    flip = area2 < 0.0
    if flip:
        idxs.reverse()

    tris: List[Tuple[int, int, int]] = []
    guard = 0
    max_guard = m0 * m0 + 32
    while len(idxs) > 3 and guard < max_guard:
        guard += 1
        ear_found = False
        m = len(idxs)
        for k in range(m):
            i0, i1, i2 = idxs[(k - 1) % m], idxs[k], idxs[(k + 1) % m]
            p0, p1, p2 = pts2d[i0], pts2d[i1], pts2d[i2]
            cross = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
            if cross <= 1e-10:
                continue
            inside = False
            for j in idxs:
                if j in (i0, i1, i2):
                    continue
                pj = pts2d[j]
                c0 = (p1[0] - p0[0]) * (pj[1] - p0[1]) - (p1[1] - p0[1]) * (pj[0] - p0[0])
                c1 = (p2[0] - p1[0]) * (pj[1] - p1[1]) - (p2[1] - p1[1]) * (pj[0] - p1[0])
                c2 = (p0[0] - p2[0]) * (pj[1] - p2[1]) - (p0[1] - p2[1]) * (pj[0] - p2[0])
                if c0 >= -1e-10 and c1 >= -1e-10 and c2 >= -1e-10:
                    inside = True
                    break
            if not inside:
                tris.append((i0, i1, i2) if not flip else (i0, i2, i1))
                idxs.pop(k)
                ear_found = True
                break
        if not ear_found:
            best_k = max(
                range(m),
                key=lambda k: (
                    (pts2d[idxs[k], 0] - pts2d[idxs[(k - 1) % m], 0])
                    * (pts2d[idxs[(k + 1) % m], 1] - pts2d[idxs[(k - 1) % m], 1])
                    - (pts2d[idxs[k], 1] - pts2d[idxs[(k - 1) % m], 1])
                    * (pts2d[idxs[(k + 1) % m], 0] - pts2d[idxs[(k - 1) % m], 0])
                ),
            )
            i0, i1, i2 = idxs[(best_k - 1) % m], idxs[best_k], idxs[(best_k + 1) % m]
            tris.append((i0, i1, i2) if not flip else (i0, i2, i1))
            idxs.pop(best_k)
    if len(idxs) == 3:
        tris.append((idxs[0], idxs[1], idxs[2]) if not flip else (idxs[0], idxs[2], idxs[1]))
    return tris


def _clip_single_plane(v: np.ndarray, f: np.ndarray, p0: np.ndarray, n_keep: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    n = np.asarray(n_keep, dtype=np.float64)
    n /= np.linalg.norm(n)
    p0_arr = np.asarray(p0, dtype=np.float64)
    d = (v - p0_arr) @ n
    d[np.abs(d) < 1e-6] = 1e-6

    verts = list(v)
    edge_cut: Dict[Tuple[int, int], int] = {}

    def get_cut(i: int, j: int) -> int:
        ek = (i, j) if i < j else (j, i)
        if ek not in edge_cut:
            di, dj = d[ek[0]], d[ek[1]]
            t = di / (di - dj)
            edge_cut[ek] = len(verts)
            verts.append(verts[ek[0]] * (1.0 - t) + verts[ek[1]] * t)
        return edge_cut[ek]

    new_f: List[List[int]] = []
    cut_next: Dict[int, int] = {}
    for tri in f:
        i0, i1, i2 = int(tri[0]), int(tri[1]), int(tri[2])
        p_0, p_1, p_2 = d[i0] > 0.0, d[i1] > 0.0, d[i2] > 0.0
        cnt = int(p_0) + int(p_1) + int(p_2)
        if cnt == 3:
            new_f.append([i0, i1, i2])
        elif cnt == 1:
            if p_1:
                i0, i1, i2 = i1, i2, i0
            elif p_2:
                i0, i1, i2 = i2, i0, i1
            c01 = get_cut(i0, i1)
            c20 = get_cut(i2, i0)
            new_f.append([i0, c01, c20])
            cut_next[c20] = c01
        elif cnt == 2:
            if not p_0:
                i0, i1, i2 = i1, i2, i0
            elif not p_1:
                i0, i1, i2 = i2, i0, i1
            c12 = get_cut(i1, i2)
            c20 = get_cut(i2, i0)
            new_f.append([i0, i1, c12])
            new_f.append([i0, c12, c20])
            cut_next[c20] = c12

    out_n = -n
    ref = np.array([1.0, 0.0, 0.0]) if abs(out_n[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    u_ax = np.cross(ref, out_n)
    u_ax /= np.linalg.norm(u_ax)
    v_ax = np.cross(out_n, u_ax)

    visited = set()
    for start in list(cut_next.keys()):
        if start in visited:
            continue
        loop: List[int] = []
        cur = start
        while cur not in visited and cur in cut_next:
            visited.add(cur)
            loop.append(cur)
            cur = cut_next[cur]
        if len(loop) >= 3:
            pts2d = np.array(
                [[np.dot(verts[idx] - p0_arr, u_ax), np.dot(verts[idx] - p0_arr, v_ax)] for idx in loop],
                dtype=np.float64,
            )
            for a_l, b_l, c_l in _ear_clip_2d(pts2d):
                new_f.append([loop[a_l], loop[b_l], loop[c_l]])

    v_arr = np.asarray(verts, dtype=np.float64)
    f_arr = np.asarray(new_f, dtype=np.int32)
    used = np.unique(f_arr)
    remap = np.full(len(v_arr), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    return v_arr[used], remap[f_arr]


def _select_connected_component_near(v: np.ndarray, f: np.ndarray, target_pt: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    adj: List[List[int]] = [[] for _ in range(len(v))]
    for ti, (a, b, c) in enumerate(f):
        ia, ib, ic = int(a), int(b), int(c)
        adj[ia].extend((ib, ic))
        adj[ib].extend((ia, ic))
        adj[ic].extend((ia, ib))

    seed_v = int(np.argmin(np.linalg.norm(v - np.asarray(target_pt, dtype=np.float64), axis=1)))
    seen = np.zeros(len(v), dtype=bool)
    stack = [seed_v]
    seen[seed_v] = True
    while stack:
        cur = stack.pop()
        for nb in adj[cur]:
            if not seen[nb]:
                seen[nb] = True
                stack.append(nb)

    keep_f = f[seen[f[:, 0]]]
    used = np.unique(keep_f)
    remap = np.full(len(v), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    return v[used], remap[keep_f]


def extract_sculpted_body_zone(
    planes: List[Tuple[Tuple[float, float, float], Tuple[float, float, float]]],
    select_pt: Tuple[float, float, float],
    subdivide: bool = False,
) -> SolidMesh:
    """Slices a closed watertight anatomical zone from Zoe's sculpted 1.680 m CC0 surface."""
    if subdivide:
        v_work, f_work = _load_subdivided_body()
    else:
        v_work, f_work, *_ = _load_sculptor_reference()

    for p0, n_keep in planes:
        v_work, f_work = _clip_single_plane(v_work, f_work, np.asarray(p0), np.asarray(n_keep))
    v_work, f_work = _select_connected_component_near(v_work, f_work, np.asarray(select_pt))
    f_u32 = _ensure_outward(v_work.astype(np.float32), f_work.astype(np.uint32))
    return with_role(SolidMesh(name="body_zone", vertices=v_work.astype(np.float32), faces=f_u32), role=0.0)


def solidify_sculpted_wearable_shell(
    z_min: float,
    z_max: float,
    x_max: float = 172.0,
    thickness_mm: float = 2.4,
    smooth_subdivide: bool = True,
) -> SolidMesh:
    """Extracts a hollow, comfort-beveled, 100% watertight wearable anatomical shell."""
    v_full, f_body, _, _, _, _, vn_full, _ = _load_sculptor_reference()
    fc = v_full[f_body].mean(axis=1)
    mask = (fc[:, 2] > z_min) & (fc[:, 2] < z_max) & (np.abs(fc[:, 0]) < x_max)
    f = f_body[mask].copy()

    for _ in range(14):
        if len(f) == 0:
            break
        edge_to_f: Dict[Tuple[int, int], List[int]] = {}
        for ti, (a, b, c) in enumerate(f):
            for u, w in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
                ek = (u, w) if u < w else (w, u)
                edge_to_f.setdefault(ek, []).append(ti)
        adj: List[List[int]] = [[] for _ in range(len(f))]
        for flist in edge_to_f.values():
            if len(flist) == 2:
                adj[flist[0]].append(flist[1])
                adj[flist[1]].append(flist[0])
        best_comp: List[int] = []
        seen = np.zeros(len(f), dtype=bool)
        for i in range(len(f)):
            if seen[i]:
                continue
            st = [i]; seen[i] = True; comp = [i]
            while st:
                x = st.pop()
                for nb in adj[x]:
                    if not seen[nb]:
                        seen[nb] = True; st.append(nb); comp.append(nb)
            if len(comp) > len(best_comp):
                best_comp = comp
        f = f[sorted(best_comp)]

        edge_cnt: Dict[Tuple[int, int], int] = {}
        for a, b, c in f:
            for u, w in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
                ek = (u, w) if u < w else (w, u)
                edge_cnt[ek] = edge_cnt.get(ek, 0) + 1
        bnd_deg: Dict[int, int] = {}
        for (u, w), cnt in edge_cnt.items():
            if cnt == 1:
                bnd_deg[u] = bnd_deg.get(u, 0) + 1
                bnd_deg[w] = bnd_deg.get(w, 0) + 1
        bad_v = {vx for vx, dg in bnd_deg.items() if dg != 2}
        if not bad_v:
            break
        f = f[[ti for ti, (a, b, c) in enumerate(f) if int(a) not in bad_v and int(b) not in bad_v and int(c) not in bad_v]]

    used = np.unique(f)
    remap = np.full(len(v_full), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    vp = v_full[used].copy()
    fp = remap[f]
    np_v = vn_full[used].copy()

    # Smooth锯/sawtooth boundary loops into liquid-smooth couture hems!
    dir_set = {(int(a), int(b)) for a, b, c in fp} | {(int(b), int(c)) for a, b, c in fp} | {(int(c), int(a)) for a, b, c in fp}
    bnd_next: Dict[int, int] = {}
    bnd_prev: Dict[int, int] = {}
    for u, w in dir_set:
        if (w, u) not in dir_set:
            bnd_next[u] = w
            bnd_prev[w] = u

    z_mid_shell = 0.5 * (z_min + z_max)
    # Level boundary Z to crisp sculpted corset/girdle hem curves first, then smooth tangentially
    for bv in bnd_next:
        bx, by, bz = vp[bv]
        if bz > z_mid_shell:
            # Graceful sculpted underbust / upper waist arch
            vp[bv, 2] = z_max - 6.0 * math.cos(min(1.0, abs(bx) / max(x_max, 1.0)) * math.pi * 0.5) * (1.0 if by < 0 else -0.4)
        else:
            # Classic Parisian V-tapered anterior corset point & smooth dorsal curve
            ant_v = -14.0 * math.exp(-((bx / 52.0) ** 2)) if by < 0 else -4.0 * math.exp(-((bx / 60.0) ** 2))
            vp[bv, 2] = z_min + ant_v

    for _ in range(6):
        vp_new = vp.copy()
        for bv in bnd_next:
            prv = bnd_prev.get(bv, bv)
            nxt = bnd_next.get(bv, bv)
            vp_new[bv] = 0.50 * vp[bv] + 0.25 * (vp[prv] + vp[nxt])
        vp = vp_new

    n = len(vp)
    verts = np.vstack([vp, vp - np_v * thickness_mm])
    f_out = fp.copy()
    f_in = fp[:, [0, 2, 1]] + n
    rim_f = []
    for u, w in dir_set:
        if (w, u) not in dir_set:
            rim_f.append([u, u + n, w + n])
            rim_f.append([u, w + n, w])
    faces = np.vstack([f_out, f_in, np.asarray(rim_f, dtype=np.int32)])
    if smooth_subdivide:
        verts, faces = loop_subdivide_mesh(verts, faces)
    f_u32 = _ensure_outward(verts.astype(np.float32), faces.astype(np.uint32))
    return with_role(SolidMesh(name="wearable_shell", vertices=verts.astype(np.float32), faces=f_u32), role=0.0)


# =============================================================================
# SCULPTURAL COUTURE WEARABLE & INTERLOCKING JEWELRY PRIMITIVES
# =============================================================================
def _smooth_curve(pts: np.ndarray, steps_per_seg: int = 6) -> np.ndarray:
    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) < 3:
        return np.vstack([pts[0] * (1.0 - t) + pts[-1] * t for t in np.linspace(0.0, 1.0, steps_per_seg + 1)])
    out = []
    n = len(pts)
    for i in range(n - 1):
        p0 = pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[i + 1]
        p3 = pts[min(n - 1, i + 2)]
        ts = np.linspace(0.0, 1.0, steps_per_seg, endpoint=(i == n - 2))
        for t in ts:
            t2, t3 = t * t, t * t * t
            pt = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            out.append(pt)
    return np.asarray(out, dtype=np.float64)


def snap_curve_to_body(
    query_pts: np.ndarray,
    offset_mm: float = 2.0,
    k_nn: int = 12,
    torso_only: bool = True,
    smooth_passes: int = 3,
) -> Tuple[np.ndarray, np.ndarray]:
    """Projects a 3D curve smoothly onto Zoe's real sculpted anatomical body surface + normal."""
    v_full, _, _, _, _, tree, vn_full, tree_torso = _load_sculptor_reference()
    q = np.asarray(query_pts, dtype=np.float64)
    if torso_only:
        t_kd, t_map = tree_torso
        dists, local_idxs = t_kd.query(q, k=k_nn)
        idxs = t_map[local_idxs]
    else:
        dists, idxs = tree.query(q, k=k_nn)
    w = 1.0 / np.maximum(dists, 4.0) ** 2
    w /= w.sum(axis=1, keepdims=True)
    surf_p = np.einsum("ij,ijk->ik", w, v_full[idxs])
    surf_n = np.einsum("ij,ijk->ik", w, vn_full[idxs])
    for _ in range(smooth_passes):
        if len(surf_p) >= 4:
            sp_sm = surf_p.copy()
            sn_sm = surf_n.copy()
            sp_sm[1:-1] = 0.50 * surf_p[1:-1] + 0.25 * (surf_p[:-2] + surf_p[2:])
            sn_sm[1:-1] = 0.50 * surf_n[1:-1] + 0.25 * (surf_n[:-2] + surf_n[2:])
            surf_p, surf_n = sp_sm, sn_sm
    surf_n /= np.maximum(np.linalg.norm(surf_n, axis=1, keepdims=True), 1e-12)
    return surf_p + surf_n * offset_mm, surf_n


def make_conformal_couture_ribbon(
    pts: np.ndarray,
    normals: np.ndarray,
    half_width: np.ndarray | float,
    half_thick: np.ndarray | float,
    n_ring: int = 12,
    closed_loop: bool = False,
    taper_ends: bool = True,
    super_exp: float = 0.78,
) -> SolidMesh:
    """Lofts an organic sculpted haute-couture blade aligned to exact surface normals."""
    pts = np.asarray(pts, dtype=np.float64)
    nrms = np.asarray(normals, dtype=np.float64)
    m = len(pts)
    hw = np.full(m, float(half_width)) if np.isscalar(half_width) else np.asarray(half_width, dtype=np.float64).copy()
    ht = np.full(m, float(half_thick)) if np.isscalar(half_thick) else np.asarray(half_thick, dtype=np.float64).copy()

    if taper_ends and not closed_loop and m >= 5:
        u = np.linspace(0.0, 1.0, m)
        env = np.minimum(1.0, np.sin(math.pi * u) * 2.4 + 0.36)
        hw = hw * env
        ht = ht * (0.65 + 0.35 * env)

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

    angles = np.linspace(0.0, 2.0 * math.pi, n_ring, endpoint=False)
    verts = []
    b_vecs = np.zeros_like(pts)
    n_vecs = np.zeros_like(pts)
    for i in range(m):
        ni = nrms[i] - np.dot(nrms[i], tans[i]) * tans[i]
        nl = np.linalg.norm(ni)
        if nl < 1e-6:
            ref = np.array([0.0, 0.0, 1.0]) if abs(tans[i, 2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            ni = np.cross(tans[i], ref)
            nl = np.linalg.norm(ni)
        ni /= max(nl, 1e-12)
        bi = np.cross(tans[i], ni)
        bi /= max(np.linalg.norm(bi), 1e-12)
        if i > 0 and np.dot(bi, b_vecs[i - 1]) < 0.0:
            bi = -bi
            ni = -ni
        b_vecs[i] = bi
        n_vecs[i] = ni
        for a in angles:
            ca, sa = math.cos(a), math.sin(a)
            px = math.copysign(abs(ca) ** super_exp, ca) * hw[i]
            # Subtle central sculptural spine crest on outer face (sa > 0)
            crest = 1.16 if sa > 0.0 else 0.86
            py = math.copysign(abs(sa) ** super_exp, sa) * ht[i] * crest
            verts.append(pts[i] + px * bi + py * ni)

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
        c0 = len(verts)
        verts.append(pts[0] - tans[0] * (min(hw[0], ht[0]) * 0.72))
        c1 = len(verts)
        verts.append(pts[-1] + tans[-1] * (min(hw[-1], ht[-1]) * 0.72))
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            faces.append([c0, jn, j])
            base = (m - 1) * n_ring
            faces.append([c1, base + j, base + jn])

    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="couture_ribbon", vertices=v_arr, faces=f_arr)


def make_closed_swept_tube(
    pts: np.ndarray,
    rx: np.ndarray | float,
    ry: np.ndarray | float,
    n_ring: int = 12,
    closed_loop: bool = False,
    ref_up: np.ndarray | None = None,
) -> SolidMesh:
    """Parallel-transport swept organic sculptural contour."""
    pts = np.asarray(pts, dtype=np.float64)
    m = len(pts)
    rx_arr = np.full(m, float(rx)) if np.isscalar(rx) else np.asarray(rx, dtype=np.float64)
    ry_arr = np.full(m, float(ry)) if np.isscalar(ry) else np.asarray(ry, dtype=np.float64)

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
            k = v / s
            ang = math.atan2(s, np.clip(c, -1.0, 1.0))
            np_prev = n1[i - 1]
            n1[i] = np_prev * math.cos(ang) + np.cross(k, np_prev) * math.sin(ang) + k * np.dot(k, np_prev) * (1.0 - math.cos(ang))
        n1[i] -= np.dot(n1[i], tans[i]) * tans[i]
        n1[i] /= max(np.linalg.norm(n1[i]), 1e-12)
        n2[i] = np.cross(tans[i], n1[i])

    angles = np.linspace(0.0, 2.0 * math.pi, n_ring, endpoint=False)
    verts = []
    for i in range(m):
        for a in angles:
            ca, sa = math.cos(a), math.sin(a)
            px = math.copysign(abs(ca) ** 0.86, ca) * rx_arr[i]
            py = math.copysign(abs(sa) ** 0.86, sa) * ry_arr[i]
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
        c0 = len(verts)
        verts.append(pts[0] - tans[0] * (min(rx_arr[0], ry_arr[0]) * 0.55))
        c1 = len(verts)
        verts.append(pts[-1] + tans[-1] * (min(rx_arr[-1], ry_arr[-1]) * 0.55))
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
    n_seg: int = 18,
    bevel: float = 0.22,
) -> SolidMesh:
    """Chamfered horological bearing seat, Torx T5 boss, or Hall-flux fiducial bezel."""
    c = np.asarray(center, dtype=np.float64)
    z = np.asarray(axis, dtype=np.float64)
    z /= max(np.linalg.norm(z), 1e-12)
    ref = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    x = np.cross(z, ref)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)

    ang = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    hh = 0.5 * height
    bv = min(bevel * height, (r_outer - r_inner) * 0.30, hh * 0.40)
    profile = [
        (r_outer - bv, hh),
        (r_outer, hh - bv),
        (r_outer, -hh + bv),
        (r_outer - bv, -hh),
        (r_inner + bv, -hh),
        (r_inner, -hh + bv),
        (r_inner, hh - bv),
        (r_inner + bv, hh),
    ]
    verts = []
    for r, zh in profile:
        for a in ang:
            verts.append(c + r * (math.cos(a) * x + math.sin(a) * y) + zh * z)
    faces = []
    nr = len(profile)
    for ri in range(nr):
        rj = (ri + 1) % nr
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            p00 = ri * n_seg + k
            p01 = ri * n_seg + kn
            p10 = rj * n_seg + k
            p11 = rj * n_seg + kn
            faces.append([p00, p01, p11])
            faces.append([p00, p11, p10])
    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="horology_bezel", vertices=v_arr, faces=f_arr)


def make_faceted_plinth_disc(
    center: np.ndarray,
    axis: np.ndarray,
    r_top: float,
    r_bot: float,
    height: float,
    n_seg: int = 24,
) -> SolidMesh:
    """Chamfered sculptor's circular/dodecagonal bayonet plinth (0 open edges)."""
    c = np.asarray(center, dtype=np.float64)
    z = np.asarray(axis, dtype=np.float64)
    z /= max(np.linalg.norm(z), 1e-12)
    ref = np.array([1.0, 0.0, 0.0]) if abs(z[0]) < 0.85 else np.array([0.0, 1.0, 0.0])
    x = np.cross(z, ref)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)

    hh = 0.5 * height
    ch = min(height * 0.22, r_top * 0.12)
    levels = [
        (-hh, r_bot - ch),
        (-hh + ch, r_bot),
        (hh - ch, r_top),
        (hh, r_top - ch),
    ]
    ang = np.linspace(0.0, 2.0 * math.pi, n_seg, endpoint=False)
    verts = []
    for zh, rad in levels:
        for a in ang:
            verts.append(c + rad * (math.cos(a) * x + math.sin(a) * y) + zh * z)
    bot_c = len(verts)
    verts.append(c - hh * z)
    top_c = len(verts)
    verts.append(c + hh * z)

    faces = []
    for li in range(len(levels) - 1):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            a0 = li * n_seg + k
            b0 = li * n_seg + kn
            a1 = (li + 1) * n_seg + k
            b1 = (li + 1) * n_seg + kn
            faces.append([a0, b0, b1])
            faces.append([a0, b1, a1])
    top_off = (len(levels) - 1) * n_seg
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        faces.append([bot_c, kn, k])
        faces.append([top_c, top_off + k, top_off + kn])

    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="bayonet_plinth", vertices=v_arr, faces=f_arr)


def make_sculpted_eyeball_sphere(center: np.ndarray, forward: np.ndarray, radius: float = 11.6) -> SolidMesh:
    """Closed 2-manifold anatomical globe with subtle 1.0 mm corneal dome for classical busts."""
    c = np.asarray(center, dtype=np.float64)
    fwd = np.asarray(forward, dtype=np.float64)
    fwd /= max(np.linalg.norm(fwd), 1e-12)
    ref = np.array([0.0, 0.0, 1.0]) if abs(fwd[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    rx = np.cross(fwd, ref)
    rx /= np.linalg.norm(rx)
    ry = np.cross(rx, fwd)

    n_lat, n_lon = 10, 18
    verts = [c - radius * fwd]
    for i in range(1, n_lat):
        th = -0.5 * math.pi + math.pi * (i / n_lat)
        ct, st = math.cos(th), math.sin(th)
        cornea = 0.9 * max(0.0, (st - 0.72) / 0.28) ** 1.5
        r_loc = radius + cornea
        for j in range(n_lon):
            ph = 2.0 * math.pi * (j / n_lon)
            verts.append(c + r_loc * (ct * math.cos(ph) * rx + ct * math.sin(ph) * ry + st * fwd))
    north = len(verts)
    verts.append(c + (radius + 0.9) * fwd)

    faces = []
    for j in range(n_lon):
        jn = (j + 1) % n_lon
        faces.append([0, 1 + jn, 1 + j])
    for i in range(n_lat - 2):
        r0 = 1 + i * n_lon
        r1 = 1 + (i + 1) * n_lon
        for j in range(n_lon):
            jn = (j + 1) % n_lon
            faces.append([r0 + j, r0 + jn, r1 + jn])
            faces.append([r0 + j, r1 + jn, r1 + j])
    last = 1 + (n_lat - 2) * n_lon
    for j in range(n_lon):
        jn = (j + 1) % n_lon
        faces.append([north, last + j, last + jn])

    v_arr = np.asarray(verts, dtype=np.float32)
    f_arr = _ensure_outward(v_arr, np.asarray(faces, dtype=np.uint32))
    return SolidMesh(name="corneal_globe", vertices=v_arr, faces=f_arr)


def make_sculpted_vertebra_medallion(
    center: np.ndarray,
    up_axis: np.ndarray,
    out_normal: np.ndarray,
    width_mm: float = 34.0,
    height_mm: float = 22.0,
    depth_mm: float = 11.0,
    role: float = 1.0,
    dock: Tuple[float, float, float] | np.ndarray = (0.0, 0.0, 0.0),
) -> List[SolidMesh]:
    """Organic butterfly-winged anatomical vertebral couture shell + spinous crest + MR63ZZ barrel."""
    c = np.asarray(center, dtype=np.float64)
    up = np.asarray(up_axis, dtype=np.float64)
    up /= np.linalg.norm(up)
    nrm = np.asarray(out_normal, dtype=np.float64)
    nrm -= np.dot(nrm, up) * up
    nrm /= max(np.linalg.norm(nrm), 1e-12)
    lat = np.cross(up, nrm)

    out: List[SolidMesh] = []
    # Contoured bilateral butterfly wings sweeping smoothly into central spinous crest
    us = np.linspace(-1.0, 1.0, 19)
    wing_pts = np.array([
        c + u * (width_mm * 0.5) * lat
        + nrm * (depth_mm * 0.36 * math.cos(u * math.pi * 0.5) ** 1.4)
        + up * (height_mm * 0.16 * math.cos(u * math.pi))
        for u in us
    ])
    wing_nrms = np.tile(nrm, (len(us), 1))
    hw = (height_mm * 0.42) * (0.68 + 0.32 * np.cos(us * math.pi) ** 2)
    ht = (depth_mm * 0.28) * (0.72 + 0.28 * np.cos(us * math.pi * 0.5))
    out.append(with_role(make_conformal_couture_ribbon(wing_pts, wing_nrms, hw, ht, n_ring=12), role=role, dock=dock))

    # Sculpted dorsal spinous fin crest
    fin_pts = np.array([
        c + up * (height_mm * 0.38) + nrm * (depth_mm * 0.20),
        c + up * (height_mm * 0.02) + nrm * (depth_mm * 0.78),
        c - up * (height_mm * 0.40) + nrm * (depth_mm * 0.28),
    ])
    out.append(with_role(make_conformal_couture_ribbon(_smooth_curve(fin_pts, 4), np.tile(lat, (9, 1)), 3.2, 2.4, n_ring=10), role=role, dock=dock))

    # Recessed MR63ZZ ceramic hinge barrel
    out.append(with_role(
        make_hollow_cylinder_ring(c + up * (height_mm * 0.44) + nrm * (depth_mm * 0.16), lat, 1.6, 3.8, width_mm * 0.42, n_seg=14),
        role=0.5,
        dock=dock,
    ))
    return out


def make_phalanx_couture_ring(
    center: np.ndarray,
    finger_axis: np.ndarray,
    dorsal_normal: np.ndarray,
    r_x: float,
    r_y: float,
    style: str = "knuckle_x_bridge",
    dock: Tuple[float, float, float] | np.ndarray = (0.0, 0.0, 0.0),
) -> List[SolidMesh]:
    """High-fashion interlocking phalanx stabilizer & Hall-flux calibration jewelry ring."""
    c = np.asarray(center, dtype=np.float64)
    z = np.asarray(finger_axis, dtype=np.float64)
    z /= max(np.linalg.norm(z), 1e-12)
    n_dors = np.asarray(dorsal_normal, dtype=np.float64)
    n_dors -= np.dot(n_dors, z) * z
    if np.linalg.norm(n_dors) < 1e-6:
        n_dors = np.array([0.0, -1.0, 0.0]) - np.dot(np.array([0.0, -1.0, 0.0]), z) * z
    n_dors /= np.linalg.norm(n_dors)
    lat = np.cross(z, n_dors)

    parts: List[SolidMesh] = []

    def band_curve(z_off: float, chevron_mm: float = 0.0, split_deg: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
        if split_deg > 0.0:
            g = math.radians(split_deg * 0.5)
            angs = np.linspace(g, 2.0 * math.pi - g, 44)
        else:
            angs = np.linspace(0.0, 2.0 * math.pi, 40, endpoint=False)
        pts, nrms = [], []
        for a in angs:
            # a=0 is dorsal (+n_dors)
            ca, sa = math.cos(a), math.sin(a)
            dir_v = ca * n_dors + sa * lat
            pts.append(c + r_x * sa * lat + r_y * ca * n_dors + (z_off + chevron_mm * ca) * z)
            nrms.append(dir_v)
        return np.asarray(pts), np.asarray(nrms)

    if style == "knuckle_x_bridge":
        # Centerpiece X-Cross PIP Stabilizer & Dual Hall-Flux Calibration Ring (Hasselblad hero ring!)
        for z_off, chv in ((-6.8, -1.6), (6.8, 1.6)):
            b_pts, b_nrms = band_curve(z_off, chevron_mm=chv, split_deg=0.0)
            parts.append(with_role(
                make_conformal_couture_ribbon(b_pts, b_nrms, 1.85, 1.35, n_ring=12, closed_loop=True, taper_ends=False),
                role=1.0, dock=dock,
            ))
            # Dorsal Hall-flux N52 calibration bezel on each band
            bz_c = c + (r_y + 1.15) * n_dors + (z_off + chv) * z
            parts.append(with_role(make_hollow_cylinder_ring(bz_c, n_dors, 1.05, 2.55, 1.8, n_seg=16), role=0.5, dock=dock))

        # Crossed X sculptural ribbons across the dorsal knuckle
        for sgn in (-1.0, 1.0):
            ts = np.linspace(-1.0, 1.0, 17)
            x_pts = np.array([
                c + (r_x + 0.9) * math.sin(sgn * 0.62 * t) * lat
                + (r_y + 1.35) * math.cos(0.62 * t) * n_dors
                + (7.2 * t) * z
                for t in ts
            ])
            x_nrms = np.array([math.sin(sgn * 0.62 * t) * lat + math.cos(0.62 * t) * n_dors for t in ts])
            parts.append(with_role(make_conformal_couture_ribbon(x_pts, x_nrms, 1.55, 1.15, n_ring=10), role=1.0, dock=dock))
        # Central X pivot medallion
        parts.append(with_role(make_hollow_cylinder_ring(c + (r_y + 1.55) * n_dors, n_dors, 1.1, 2.9, 2.1, n_seg=16), role=0.5, dock=dock))

    elif style == "double_hinge":
        # Architectural Double-Band Lateral Hinge Stabilizer Ring
        for z_off in (-5.2, 5.2):
            b_pts, b_nrms = band_curve(z_off, chevron_mm=0.9 if z_off > 0 else -0.9, split_deg=16.0)
            parts.append(with_role(
                make_conformal_couture_ribbon(b_pts, b_nrms, 1.75, 1.30, n_ring=12, closed_loop=False, taper_ends=False),
                role=1.0, dock=dock,
            ))
        for side in (-1.0, 1.0):
            st_pts = np.array([
                c + side * (r_x + 0.85) * lat + 1.8 * n_dors - 5.4 * z,
                c + side * (r_x + 1.35) * lat + 2.2 * n_dors,
                c + side * (r_x + 0.85) * lat + 1.8 * n_dors + 5.4 * z,
            ])
            parts.append(with_role(make_conformal_couture_ribbon(_smooth_curve(st_pts, 4), np.tile(side * lat, (9, 1)), 1.5, 1.15, n_ring=10), role=1.0, dock=dock))
            parts.append(with_role(make_hollow_cylinder_ring(c + side * (r_x + 1.3) * lat + 2.0 * n_dors, lat, 0.9, 2.1, 2.0, n_seg=14), role=0.5, dock=dock))
        parts.append(with_role(make_hollow_cylinder_ring(c + (r_y + 1.2) * n_dors + 5.8 * z, n_dors, 0.95, 2.35, 1.7, n_seg=14), role=0.5, dock=dock))

    else:
        # Sculpted Split-Chevron Calibration Ring w/ Dorsal Bezel
        b_pts, b_nrms = band_curve(0.0, chevron_mm=1.8, split_deg=14.0)
        parts.append(with_role(
            make_conformal_couture_ribbon(b_pts, b_nrms, 2.15, 1.40, n_ring=12, closed_loop=False, taper_ends=False),
            role=1.0, dock=dock,
        ))
        parts.append(with_role(make_hollow_cylinder_ring(c + (r_y + 1.25) * n_dors + 1.8 * z, n_dors, 1.0, 2.45, 1.8, n_seg=16), role=0.5, dock=dock))

    return parts


# =============================================================================
# 01. MZ-A0: COMPLETE SCULPTED VITRUVIAN FIGURE & INTERLOCKING COUTURE PARURE
# =============================================================================
def build_full_human_anatomy_chassis() -> Tuple[SolidMesh, Dict[str, object]]:
    """Complete 1:4 Atelier Sculpted Vitruvian Figure wearing Interlocking Couture Parure."""
    v_full, f_body, _, _, meta_ref, *_ = _load_sculptor_reference()
    jf = meta_ref["joints_full_mm"]
    scale = 0.25  # 1,680 mm -> 420 mm 1:4 Atelier Edition (scales 4x cleanly to 1:1)

    parts: List[SolidMesh] = []

    # 1. Sculpted Watertight Vitruvian Body (26,756 smooth organic triangles, 0 open edges!)
    v_sc = (v_full * scale).astype(np.float32)
    f_sc = _ensure_outward(v_sc, f_body.astype(np.uint32))
    parts.append(with_role(SolidMesh(name="vitruvian_sculpted_body", vertices=v_sc, faces=f_sc), role=0.0))

    # Classical sculpted corneal globes inside eyelids
    for ek in ("eye.L", "eye.R"):
        ec = np.asarray(jf[ek][0], dtype=np.float64) * scale
        parts.append(with_role(make_sculpted_eyeball_sphere(ec, np.array([0.0, -1.0, 0.0]), radius=2.95), role=0.0))

    # Sculptor's chamfered circular atelier plinth under grounded soles (Z = -3.2..0.6 mm)
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, -4.0, -1.3]), np.array([0.0, 0.0, 1.0]), r_top=52.0, r_bot=56.0, height=3.8, n_seg=32),
        role=0.5,
    ))

    # 2. Interlocking Couture Parure Conformal to Zoe's Sculpted Body (role=1.0 w/ live dock vectors!)
    # 2a. Sculpted Cervical-Clavicle Couture Yoke
    for side in (-1.0, 1.0):
        q_clav = np.array([
            [side * 16.0, -42.0, 1345.0],
            [side * 58.0, -34.0, 1362.0],
            [side * 112.0, -12.0, 1358.0],
            [side * 150.0, 16.0, 1336.0],
        ])
        sp, sn = snap_curve_to_body(_smooth_curve(q_clav, 5), offset_mm=3.5)
        parts.append(with_role(
            make_conformal_couture_ribbon(sp * scale, sn, 2.3, 0.95, n_ring=10),
            role=1.0, dock=(side * 7.0, -8.0, 9.0),
        ))

    # 2b. Conformal 8-Rib Sculptural Spine Corset + Sternal Shield
    for rz in np.linspace(1070.0, 1275.0, 4):
        for side in (-1.0, 1.0):
            angs = np.linspace(math.radians(-78.0), math.radians(78.0), 14)
            q_rib = np.array([
                [side * 145.0 * math.cos(a), -110.0 * math.sin(a), rz - 18.0 * (1.0 - abs(math.sin(a)))]
                for a in angs
            ])
            sp, sn = snap_curve_to_body(q_rib, offset_mm=3.2)
            parts.append(with_role(
                make_conformal_couture_ribbon(sp * scale, sn, 1.55, 0.85, n_ring=8),
                role=1.0, dock=(side * 11.0, -6.0, 0.0),
            ))
    # Sternal couture spine & dorsal vertebral medallions
    q_stern = np.array([[0.0, -130.0, z] for z in np.linspace(1060.0, 1285.0, 12)])
    sp_st, sn_st = snap_curve_to_body(q_stern, offset_mm=3.8)
    parts.append(with_role(make_conformal_couture_ribbon(sp_st * scale, sn_st, 2.4, 1.0, n_ring=10), role=1.0, dock=(0.0, -14.0, 0.0)))

    # 2c. Conformal Iliac Hip Couture Belt
    for side in (-1.0, 1.0):
        angs = np.linspace(math.radians(-82.0), math.radians(82.0), 14)
        q_hip = np.array([[side * 165.0 * math.cos(a), -115.0 * math.sin(a), 945.0 + 26.0 * math.cos(a)] for a in angs])
        sp_h, sn_h = snap_curve_to_body(q_hip, offset_mm=3.2)
        parts.append(with_role(make_conformal_couture_ribbon(sp_h * scale, sn_h, 1.8, 0.9, n_ring=8), role=1.0, dock=(side * 10.0, -4.0, -2.0)))

    # 2d. Bilateral Kinetic Wrist Cuffs & Phalanx Stabilizer Rings on Zoe's Sculpted Hands!
    for side_k, sgn in (("L", 1.0), ("R", -1.0)):
        w_h = np.asarray(jf[f"wrist.{side_k}"][0]) * scale
        w_t = np.asarray(jf[f"wrist.{side_k}"][1]) * scale
        w_ax = w_t - w_h
        w_ax /= max(np.linalg.norm(w_ax), 1e-12)
        parts.append(with_role(
            make_hollow_cylinder_ring(w_h - w_ax * 4.0, w_ax, 6.2, 8.1, 9.5, n_seg=18),
            role=1.0, dock=(sgn * 10.0, -8.0, -6.0),
        ))
        for fi in (2, 3, 4):
            fh = np.asarray(jf[f"finger{fi}-1.{side_k}"][0]) * scale
            ft = np.asarray(jf[f"finger{fi}-1.{side_k}"][1]) * scale
            fax = ft - fh
            fnrm = fax / max(np.linalg.norm(fax), 1e-12)
            rc = 0.52 * fh + 0.48 * ft
            parts.append(with_role(
                make_hollow_cylinder_ring(rc, fnrm, 1.95, 2.85, 2.4, n_seg=14),
                role=1.0, dock=tuple((fnrm * 14.0).tolist()),
            ))

    mesh = merge_solids("maison_zoe_full_human_anatomy", parts)
    meta = {
        "piece_id": "MZ-A0-ANATOMY-FULL",
        "sister_slot": "01 · Zoe",
        "title": "Maison Zoe Sculpted Vitruvian Figure & Interlocking Couture Parure (1:4 / 1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Grade 23 + Burnished Champagne-Gold PVD Couture Wearables",
        "min_wall_mm": 2.2,
        "paired_wearable_system": "Full sculpted Vitruvian anatomy paired with conformal clavicle yoke, 8-rib spine corset, iliac belt, kinetic wrist cuffs & phalanx stabilizer rings",
        "hardware_bom": [
            "Sculpted 26,756-tri CC0 Vitruvian anatomy + interlocking surface-conformal couture wearables",
            "Single Torx T5 / M3 driver disassembles modular zones and wearable clasps (zero glue)",
            "Embedded passive N52 Hall-flux & IMU alignment seats in wrist cuffs, collar yoke & finger rings",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver + Slide-Lock Wearable Calibration Docks",
            "captive_fasteners": "28 captive M3 / M2.5 Ti-6Al-4V fasteners across modular bays",
            "expansion_bays": "6 anatomical bayonet seams + 10 conformal wearable stabilizer & sensor docks",
            "replaceable_cartridges": "Every couture ring, wrist cuff, corset rib, and bearing cartridge swaps independently",
            "swap_time_sec": 60,
        },
    }
    return mesh, meta


# =============================================================================
# 02. MZ-A1: SCULPTED CRANIAL-CLAVICULAR BUST & CERVICAL CALIBRATION COLLAR
# =============================================================================
def build_cranial_cervical_module() -> Tuple[SolidMesh, Dict[str, object]]:
    """1:1 Classical Sculpted Portrait Bust + Interlocking Cervical-Clavicular Calibration Collar."""
    _, _, _, _, meta_ref, *_ = _load_sculptor_reference()
    jf = meta_ref["joints_full_mm"]

    # Slice classical Canova-style cranial-neck-clavicle bust (Z >= 1352 mm, |X| <= 122 mm -> height ~ 330 mm -> scaled 0.78x Atelier Portrait Bust <= 258 mm!)
    bust = extract_sculpted_body_zone(
        planes=[
            ((0.0, 0.0, 1352.0), (0.0, 0.0, 1.0)),
            ((-124.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
            ((124.0, 0.0, 0.0), (-1.0, 0.0, 0.0)),
        ],
        select_pt=(0.0, -40.0, 1560.0),
        subdivide=False,
    )
    parts: List[SolidMesh] = [bust]

    # Classical sculpted corneal globes seated cleanly inside eyelids
    for ek in ("eye.L", "eye.R"):
        ec = np.asarray(jf[ek][0], dtype=np.float64)
        parts.append(with_role(make_sculpted_eyeball_sphere(ec, np.array([0.0, -1.0, 0.0]), radius=11.7), role=0.0))

    # Machined base Torx T5 bayonet pedestal under clavicular bust cut
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([0.0, -10.0, 1348.5]), np.array([0.0, 0.0, 1.0]), r_top=82.0, r_bot=88.0, height=8.0, n_seg=32),
        role=0.5,
    ))

    # Interlocking Conformal Clavicle-Cervical Collar & Crown Calibration Tiara Arc!
    angs = np.linspace(math.radians(-150.0), math.radians(150.0), 38)
    q_neck = np.array([
        [82.0 * math.sin(a), -82.0 * math.cos(a), 1408.0 + 18.0 * (1.0 - math.cos(a)) * 0.5]
        for a in angs
    ])
    sp_n, sn_n = snap_curve_to_body(q_neck, offset_mm=3.2)
    parts.append(with_role(
        make_conformal_couture_ribbon(sp_n, sn_n, 8.8, 2.8, n_ring=14, taper_ends=True),
        role=1.0, dock=(0.0, -28.0, 18.0),
    ))
    # Clavicular drape wings across the portrait bust shoulders
    for side in (-1.0, 1.0):
        q_cl = np.array([[side * (18.0 + 96.0 * t), -88.0 + 58.0 * t, 1364.0 + 14.0 * math.sin(t * math.pi)] for t in np.linspace(0.0, 1.0, 18)])
        sp_c, sn_c = snap_curve_to_body(q_cl, offset_mm=3.4)
        parts.append(with_role(
            make_conformal_couture_ribbon(sp_c, sn_c, 7.6, 2.6, n_ring=12, taper_ends=True),
            role=1.0, dock=(side * 16.0, -22.0, 14.0),
        ))
    # Sculptural Crown Tiara IMU/Optical Calibration Arc over Zoe's brow & temples
    t_angs = np.linspace(math.radians(-115.0), math.radians(115.0), 32)
    q_tiara = np.array([[88.0 * math.sin(a), -88.0 * math.cos(a), 1618.0 - 24.0 * abs(math.sin(a))] for a in t_angs])
    sp_ti, sn_ti = snap_curve_to_body(q_tiara, offset_mm=2.6)
    parts.append(with_role(
        make_conformal_couture_ribbon(sp_ti, sn_ti, 4.6, 2.2, n_ring=12, taper_ends=True),
        role=1.0, dock=(0.0, -20.0, 24.0),
    ))
    parts.append(with_role(
        make_hollow_cylinder_ring(sp_ti[len(sp_ti) // 2] + sn_ti[len(sp_ti) // 2] * 1.4, sn_ti[len(sp_ti) // 2], 1.8, 4.6, 3.2, n_seg=16),
        role=0.5, dock=(0.0, -20.0, 24.0),
    ))

    merged = merge_solids("maison_zoe_cranial_cervical_module", parts)
    z0 = float(merged.vertices[:, 2].min())
    merged.vertices[:, 2] -= z0
    # Scale cleanly to 0.75x Gallery Bust Edition (252 mm tall -> fits EOS M290/M300 <= 260 mm!)
    merged.vertices *= 0.75
    if merged.dock_vec is not None:
        merged.dock_vec *= 0.75

    meta = {
        "piece_id": "MZ-A1-CRANIUM",
        "sister_slot": "02 · Gemma",
        "title": "Maison Zoe Sculpted Portrait Bust & Interlocking Cervical Calibration Collar (1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Grade 23 Bust + Champagne-Gold PVD Cervical-Temporal Calibration Wearables",
        "min_wall_mm": 3.0,
        "paired_wearable_system": "Sculpted 1:1 cranial-clavicular bust paired with surface-conformal cervical posture collar & temporal IMU alignment arcs",
        "hardware_bom": [
            "Machined C7 Torx T5 bayonet base with 4x captive M3 titanium fasteners",
            "Conformal dual-band cervical stabilizer collar with recessed N52 / IMU reference seats",
            "Bilateral temporal calibration cuffs for rapid vestibular & optical alignment",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver + Keyed Cervical Collar Dock",
            "captive_fasteners": "6 captive M3 titanium bosses",
            "expansion_bays": "C7 32 mm Bayonet Base + Keyed Cervical Stabilizer Seat + Dual Temporal Sensor Arcs",
            "replaceable_cartridges": "Cervical calibration collar, temporal arcs, and base bayonet bearing race",
            "swap_time_sec": 45,
        },
    }
    return merged, meta


# =============================================================================
# 03. MZ-01: SCULPTED THORACIC TORSO & INTERLOCKING 12-RIB SPINE CORSET (LOOK 01)
# =============================================================================
def build_titanium_spine_corset() -> Tuple[SolidMesh, Dict[str, object]]:
    """1:1 Sculpted Hourglass Thoracic Torso Shell + Interlocking 12-Rib Couture Spine Corset."""
    # 1. Hollow 2.2 mm comfort-beveled sculpted underbust hourglass corset liner shell!
    torso = solidify_sculpted_wearable_shell(z_min=1018.0, z_max=1224.0, x_max=142.0, thickness_mm=2.2, smooth_subdivide=True)
    parts: List[SolidMesh] = [torso]

    # 2. Interlocking 12-Rib Couture Exoskeleton molded directly to Zoe's real ribcage & waist!
    zs_stern = np.linspace(1024.0, 1218.0, 24)
    q_stern = np.array([[0.0, -145.0, z] for z in zs_stern])
    sp_st, sn_st = snap_curve_to_body(q_stern, offset_mm=3.8)
    u_st = np.linspace(0.0, 1.0, len(zs_stern))
    hw_st = 13.0 + 6.5 * np.sin(u_st * math.pi) ** 1.2
    parts.append(with_role(
        make_conformal_couture_ribbon(sp_st, sn_st, hw_st, 3.0, n_ring=14, taper_ends=True),
        role=1.0, dock=(0.0, -28.0, 0.0),
    ))

    # 6 Pairs (12 blades) of flowing anatomical titanium ribs wrapping around the hourglass waist
    rib_zs = np.linspace(1038.0, 1212.0, 6)
    for idx, rz in enumerate(rib_zs):
        t = idx / 5.0
        for side in (-1.0, 1.0):
            angs = np.linspace(math.radians(11.0), math.radians(166.0), 22)
            q_rib = np.array([
                [
                    side * 155.0 * math.sin(a),
                    -145.0 * math.cos(a),
                    rz - 16.0 * math.sin(a) + 10.0 * (0.5 - t) * math.sin(a * 1.5),
                ]
                for a in angs
            ])
            sp_r, sn_r = snap_curve_to_body(q_rib, offset_mm=3.4)
            u = np.linspace(0.0, 1.0, len(angs))
            hw_r = 7.0 - 2.2 * np.sin(u * math.pi * 0.65)
            parts.append(with_role(
                make_conformal_couture_ribbon(sp_r, sn_r, hw_r, 2.4, n_ring=12, taper_ends=True),
                role=1.0, dock=(side * 22.0, -14.0, 0.0),
            ))
            parts.append(with_role(
                make_hollow_cylinder_ring(sp_r[1] + sn_r[1] * 1.4, sn_r[1], 1.5, 3.8, 3.2, n_seg=14),
                role=0.5, dock=(side * 22.0, -14.0, 0.0),
            ))

    for side in (-1.0, 1.0):
        q_flank = np.array([[side * 155.0, -10.0, z] for z in np.linspace(1032.0, 1210.0, 18)])
        sp_f, sn_f = snap_curve_to_body(q_flank, offset_mm=3.8)
        parts.append(with_role(
            make_conformal_couture_ribbon(sp_f, sn_f, 6.0, 2.5, n_ring=12, taper_ends=True),
            role=1.0, dock=(side * 24.0, 0.0, 0.0),
        ))

    for vz in np.linspace(1040.0, 1210.0, 7):
        sp_v, sn_v = snap_curve_to_body(np.array([[0.0, 130.0, vz]]), offset_mm=3.6, smooth_passes=0)
        parts.extend(make_sculpted_vertebra_medallion(
            sp_v[0], np.array([0.0, 0.0, 1.0]), sn_v[0],
            width_mm=36.0, height_mm=22.0, depth_mm=10.0,
            role=1.0, dock=(0.0, 26.0, 0.0),
        ))

    merged = merge_solids("maison_zoe_titanium_spine_corset", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-01-CORSET",
        "sister_slot": "03 · Tosi",
        "title": "Maison Zoe Sculpted Thoracic Core & Interlocking 12-Rib Spine Corset (1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Grade 23 Exoskeleton + Breathable SLS TPU-90A Anatomical Liner",
        "min_wall_mm": 2.2,
        "paired_wearable_system": "Sculpted hourglass thoracic-lumbar anatomical shell interlocked with 12 conformal titanium rib blades, sternal shield & 7 butterfly vertebral medallions",
        "hardware_bom": [
            "12x captive M3 Torx T5 sternal rib fasteners + 7x MR63ZZ hybrid ceramic vertebral bearings",
            "Conformal anatomical inner liner shell with strain-calibration channels",
            "Non-clinical computational ergonomic design study (advisory_only=True)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver - Ribs, Sternal Shield & Liner Separate Cleanly",
            "captive_fasteners": "12 anterior M3 Torx rib screws + 7 dorsal hinge pins",
            "expansion_bays": "Dorsal Butterfly-Vertebra Rail + 12 Keyed Sternal Rib Seats",
            "replaceable_cartridges": "Individual sculpted rib blades, MR63ZZ bearings & inner torso liner",
            "swap_time_sec": 60,
        },
    }
    return merged, meta


# =============================================================================
# 04. MZ-A3: SCULPTED PELVIC GIRDLE & INTERLOCKING ILIAC COUTURE CORSETIERE
# =============================================================================
def build_pelvic_girdle_module() -> Tuple[SolidMesh, Dict[str, object]]:
    """1:1 Sculpted Wearable Pelvic-Hip Shell + Interlocking Iliac Stabilizer Girdle."""
    pelvis = solidify_sculpted_wearable_shell(z_min=868.0, z_max=1014.0, x_max=162.0, thickness_mm=2.4, smooth_subdivide=True)
    parts: List[SolidMesh] = [pelvis]

    # Interlocking Conformal Iliac Crest Couture Arches & Hip-Axis IMU Calibration Rings
    for side in (-1.0, 1.0):
        for z_band, w_mm in ((982.0, 9.5), (928.0, 7.8)):
            angs = np.linspace(math.radians(14.0), math.radians(166.0), 22)
            q_il = np.array([
                [side * 165.0 * math.sin(a), -135.0 * math.cos(a), z_band - 28.0 * math.cos(a)]
                for a in angs
            ])
            sp_i, sn_i = snap_curve_to_body(q_il, offset_mm=3.5)
            parts.append(with_role(
                make_conformal_couture_ribbon(sp_i, sn_i, w_mm, 2.7, n_ring=12, taper_ends=True),
                role=1.0, dock=(side * 22.0, -8.0, 0.0),
            ))
        # Lateral Hip-Gimbal Calibration Ring (6804 ceramic bearing & gait IMU seat)
        sp_hip, sn_hip = snap_curve_to_body(np.array([[side * 168.0, -6.0, 908.0]]), offset_mm=4.2)
        parts.append(with_role(
            make_hollow_cylinder_ring(sp_hip[0], sn_hip[0], 13.5, 22.0, 7.5, n_seg=22),
            role=0.5, dock=(side * 26.0, 0.0, 0.0),
        ))

    # Anterior Pubic Couture Medallion & Sacral Butterfly Anchor
    q_ant = np.array([[0.0, -140.0, z] for z in np.linspace(868.0, 968.0, 12)])
    sp_a, sn_a = snap_curve_to_body(q_ant, offset_mm=3.8)
    parts.append(with_role(make_conformal_couture_ribbon(sp_a, sn_a, 14.0, 3.0, n_ring=12), role=1.0, dock=(0.0, -24.0, 0.0)))

    for sz in (905.0, 955.0):
        sp_s, sn_s = snap_curve_to_body(np.array([[0.0, 140.0, sz]]), offset_mm=3.8)
        parts.extend(make_sculpted_vertebra_medallion(sp_s[0], np.array([0.0, 0.0, 1.0]), sn_s[0], width_mm=44.0, height_mm=26.0, depth_mm=11.0, role=1.0, dock=(0.0, 24.0, 0.0)))

    merged = merge_solids("maison_zoe_pelvic_girdle_module", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-A3-PELVIS",
        "sister_slot": "04 · Mono",
        "title": "Maison Zoe Sculpted Pelvic Girdle & Interlocking Iliac Stabilizer (1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Grade 23 + Champagne-Gold Iliac Couture Stabilizer Bands",
        "min_wall_mm": 3.2,
        "paired_wearable_system": "Sculpted anatomical pelvic-hip chassis paired with dual conformal iliac crest bands & bilateral hip-axis gait calibration rings",
        "hardware_bom": [
            "2x 6804 hybrid ceramic hip-axis calibration rings + 8 captive M3 Torx T5 fasteners",
            "Conformal iliac load-transfer couture arches & sacral butterfly docks",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver - Iliac Bands & Hip Rings Unbolt Cleanly",
            "captive_fasteners": "8 captive M3 titanium bosses",
            "expansion_bays": "L4 Lumbar Interface + Dual Hip Calibration Rings + Sacral Dock",
            "replaceable_cartridges": "Bilateral hip bearing/IMU rings, anterior medallion & iliac arches",
            "swap_time_sec": 60,
        },
    }
    return merged, meta


# =============================================================================
# 05. MZ-A4: HERO PIECE - SCULPTED FOREARM & 5-FINGERED HAND + STABILIZER RINGS
# =============================================================================
def build_arm_dmanus5_module() -> Tuple[SolidMesh, Dict[str, object]]:
    """1:1 Sculpted Printable Hand & Forearm + Interlocking Phalanx Stabilizer & Calibration Rings."""
    _, _, v_arm, f_arm, meta_ref, *_ = _load_sculptor_reference()
    jh = meta_ref["joints_hand_mm"]

    # 1. Smooth 1x Loop-subdivided sculpted forearm, wrist, palm & 5 fingers (cut cleanly at Z >= 8 mm)
    v_sub, f_sub = loop_subdivide_mesh(v_arm, f_arm)
    v_hand, f_hand = _clip_single_plane(v_sub, f_sub, np.array([0.0, 0.0, 8.0]), np.array([0.0, 0.0, 1.0]))
    v_hand, f_hand = _select_connected_component_near(v_hand, f_hand, np.array([0.0, 0.0, 140.0]))

    # Machine subtle 0.45 mm annular seating channels into the sculpted fingers at the ring docks!
    ring_targets = [
        ("finger3-1.R", "finger3-2.R", 0.72, "knuckle_x_bridge"),  # Middle finger X-bridge PIP ring
        ("finger2-1.R", "finger2-2.R", 0.58, "double_hinge"),      # Index finger double-band stabilizer
        ("finger4-1.R", "finger4-1.R", 0.52, "split_chevron"),     # Ring finger chevron split ring
        ("finger1-1.R", "finger1-1.R", 0.55, "split_chevron"),     # Thumb MCP stabilizer ring
    ]
    hand_parts: List[SolidMesh] = []
    ring_parts: List[SolidMesh] = []
    arm_tree = cKDTree(v_hand)

    for b_lo, b_hi, frac, r_style in ring_targets:
        h0 = np.asarray(jh[b_lo][0], dtype=np.float64)
        t0 = np.asarray(jh[b_lo][1], dtype=np.float64)
        t1 = np.asarray(jh[b_hi][1], dtype=np.float64)
        if b_lo == b_hi:
            rc = (1.0 - frac) * h0 + frac * t0
            f_ax = t0 - h0
        else:
            rc = t0  # Right on the PIP knuckle joint to stabilize flexion!
            f_ax = t1 - h0
        f_ax /= max(np.linalg.norm(f_ax), 1e-12)

        # Measure true local finger radius from the sculpted hand vertices around rc!
        rel = v_hand - rc
        along = rel @ f_ax
        radial_vec = rel - np.outer(along, f_ax)
        rad_dist = np.linalg.norm(radial_vec, axis=1)
        band_mask = (np.abs(along) < 6.5) & (rad_dist < 16.0)
        local_r = float(np.percentile(rad_dist[band_mask], 56)) if np.any(band_mask) else 8.2

        # Subtle precision machined ring-docking groove on the printed titanium finger!
        groove_w = np.exp(-((along / 4.2) ** 2)) * (rad_dist < 16.0)
        rad_unit = np.divide(radial_vec, np.maximum(rad_dist[:, None], 1e-9))
        v_hand = v_hand - rad_unit * (0.42 * groove_w[:, None])

        # Slide/undock vector glides the ring straight off the fingertip along its exact finger axis!
        dock_v = tuple((f_ax * 54.0).tolist())
        ring_parts.extend(make_phalanx_couture_ring(
            center=rc,
            finger_axis=f_ax,
            dorsal_normal=np.array([0.0, -1.0, 0.0]),
            r_x=local_r + 0.15,
            r_y=local_r + 0.12,
            style=r_style,
            dock=dock_v,
        ))

    f_hand_u32 = _ensure_outward(v_hand.astype(np.float32), f_hand.astype(np.uint32))
    hand_parts.append(with_role(SolidMesh(name="sculpted_hand", vertices=v_hand.astype(np.float32), faces=f_hand_u32), role=0.0))

    # 2. Chamfered Circular Horological Bayonet Plinth at Z = 0..11 mm (matching Hasselblad editorial plate!)
    base_xy = v_hand[v_hand[:, 2] < 14.0].mean(axis=0)
    hand_parts.append(with_role(
        make_faceted_plinth_disc(np.array([base_xy[0], base_xy[1], 5.5]), np.array([0.0, 0.0, 1.0]), r_top=37.5, r_bot=41.5, height=11.0, n_seg=28),
        role=0.5,
    ))

    # 3. Interlocking Kinetic Wrist Calibration Cuff (Z ~ 74..106 mm around sculpted wrist!)
    wrist_mask = (v_hand[:, 2] > 72.0) & (v_hand[:, 2] < 104.0)
    w_pts = v_hand[wrist_mask]
    w_cx, w_cy = float(w_pts[:, 0].mean()), float(w_pts[:, 1].mean())
    w_rx = float(np.percentile(np.abs(w_pts[:, 0] - w_cx), 92)) + 2.4
    w_ry = float(np.percentile(np.abs(w_pts[:, 1] - w_cy), 92)) + 2.4

    cuff_angs = np.linspace(math.radians(-148.0), math.radians(148.0), 40)
    for z_c, hw_c in ((76.0, 3.2), (90.0, 4.2), (104.0, 3.0)):
        c_pts = np.array([[w_cx + w_rx * math.sin(a), w_cy - w_ry * math.cos(a), z_c + 2.5 * math.cos(a)] for a in cuff_angs])
        c_nrms = np.array([[math.sin(a), -math.cos(a), 0.0] for a in cuff_angs])
        ring_parts.append(with_role(
            make_conformal_couture_ribbon(c_pts, c_nrms, hw_c, 1.85, n_ring=12, taper_ends=True),
            role=1.0, dock=(0.0, -34.0, -12.0),
        ))
    # 5 Dorsal MR52ZZ ceramic bearing & strain-calibration bridges on wrist cuff
    for ba in np.linspace(math.radians(-52.0), math.radians(52.0), 5):
        n_b = np.array([math.sin(ba), -math.cos(ba), 0.0])
        b_pts = np.array([
            [w_cx + w_rx * math.sin(ba), w_cy - w_ry * math.cos(ba), 75.5],
            [w_cx + (w_rx + 2.8) * math.sin(ba), w_cy - (w_ry + 2.8) * math.cos(ba), 90.0],
            [w_cx + w_rx * math.sin(ba), w_cy - w_ry * math.cos(ba), 104.5],
        ])
        ring_parts.append(with_role(
            make_conformal_couture_ribbon(_smooth_curve(b_pts, 4), np.tile(n_b, (9, 1)), 2.2, 1.5, n_ring=10),
            role=1.0, dock=(0.0, -34.0, -12.0),
        ))
        ring_parts.append(with_role(
            make_hollow_cylinder_ring(b_pts[1] + n_b * 1.1, n_b, 1.3, 3.2, 2.6, n_seg=16),
            role=0.5, dock=(0.0, -34.0, -12.0),
        ))

    merged = merge_solids("maison_zoe_arm_dmanus5_module", hand_parts + ring_parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-A4-ARM-HAND",
        "sister_slot": "05 · Tetra & Gemma",
        "title": "Maison Zoe Sculpted 5-Fingered Hand & Interlocking Stabilizer Ring Parure (1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Sculpted Hand + Champagne-Gold PVD Stabilizer Rings & Kinetic Cuff",
        "min_wall_mm": 2.2,
        "paired_wearable_system": "Printable sculpted 5-fingered hand with precision phalanx docking grooves + 4 interlocking stabilizer/Hall-flux calibration rings & kinetic wrist cuff",
        "hardware_bom": [
            "4x Interlocking sculptural phalanx stabilizer rings (X-bridge PIP, double-hinge, chevron & thumb MCP) with N52 Hall-flux calibration bezels",
            "1x Conformal kinetic wrist calibration cuff with 5x MR52ZZ hybrid ceramic bearings",
            "Chamfered 37.5 mm Torx T5 bayonet forearm base; .3MF separates Hand & Rings for independent or multi-metal printing",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Slide-Lock Phalanx Ring Grooves + Single Torx T5 Wrist Bayonet",
            "captive_fasteners": "Captive M3 wrist bayonet + tool-free slide-on phalanx calibration rings",
            "expansion_bays": "4 Keyed Phalanx Ring Stabilizer Channels + Radial Wrist Calibration Cuff Dock",
            "replaceable_cartridges": "Every stabilizer ring, Hall-flux fiducial bezel & MR52ZZ wrist bearing swaps in < 30 s",
            "swap_time_sec": 30,
        },
    }
    return merged, meta


# =============================================================================
# 06. MZ-A5: SCULPTED LOWER LIMB & 5-TOED FOOT + ANKLE STABILIZER CUFF
# =============================================================================
def build_lower_limb_foot_module() -> Tuple[SolidMesh, Dict[str, object]]:
    """1:1 Sculpted Calf, Ankle & 5-Toed Foot + Interlocking Malleolar Stabilizer Cuff."""
    leg = extract_sculpted_body_zone(
        planes=[
            ((0.0, 0.0, 322.0), (0.0, 0.0, -1.0)),
            ((0.0, 0.0, 0.0), (-1.0, 0.0, 0.0)),  # Right leg resides in X < 0
        ],
        select_pt=(-155.0, 0.0, 120.0),
        subdivide=True,
    )
    parts: List[SolidMesh] = [leg]

    v_leg = leg.vertices.astype(np.float64)
    top_pts = v_leg[v_leg[:, 2] > 314.0]
    top_c = top_pts.mean(axis=0)
    parts.append(with_role(
        make_faceted_plinth_disc(np.array([top_c[0], top_c[1], 323.5]), np.array([0.0, 0.0, 1.0]), r_top=46.0, r_bot=49.0, height=7.0, n_seg=26),
        role=0.5,
    ))

    # Interlocking Malleolar Ankle Horology Cuff & Instep Arch Stabilizer
    leg_tree = cKDTree(v_leg)
    vn_leg = compute_vertex_normals(v_leg, leg.faces.astype(np.int32))

    def snap_leg(q_pts: np.ndarray, off: float = 3.0) -> Tuple[np.ndarray, np.ndarray]:
        d, idx = leg_tree.query(q_pts, k=8)
        w = 1.0 / np.maximum(d, 0.5) ** 2
        w /= w.sum(axis=1, keepdims=True)
        sp = np.einsum("ij,ijk->ik", w, v_leg[idx])
        sn = np.einsum("ij,ijk->ik", w, vn_leg[idx])
        sn /= np.maximum(np.linalg.norm(sn, axis=1, keepdims=True), 1e-12)
        return sp + sn * off, sn

    ank_pts = v_leg[(v_leg[:, 2] > 78.0) & (v_leg[:, 2] < 118.0)]
    acx, acy = float(ank_pts[:, 0].mean()), float(ank_pts[:, 1].mean())
    angs = np.linspace(math.radians(-150.0), math.radians(150.0), 34)
    for z_a, hw_a in ((88.0, 5.8), (112.0, 5.2)):
        qa = np.array([[acx + 48.0 * math.sin(a), acy - 52.0 * math.cos(a), z_a] for a in angs])
        spa, sna = snap_leg(qa, off=3.2)
        parts.append(with_role(
            make_conformal_couture_ribbon(spa, sna, hw_a, 2.3, n_ring=12, taper_ends=True),
            role=1.0, dock=(0.0, -28.0, 12.0),
        ))
    # Bilateral malleolar IMU/bearing medallions + dorsal instep stabilizer stirrup
    for side in (-1.0, 1.0):
        spm, snm = snap_leg(np.array([[acx + side * 46.0, acy + 4.0, 96.0]]), off=3.8)
        parts.append(with_role(make_hollow_cylinder_ring(spm[0], snm[0], 4.5, 9.8, 5.0, n_seg=18), role=0.5, dock=(side * 16.0, -18.0, 8.0)))

    q_instep = np.array([[acx + 42.0 * math.sin(a), acy - 75.0 * math.cos(a) - 24.0, 54.0 + 22.0 * math.cos(a)] for a in np.linspace(-1.2, 1.2, 18)])
    spi, sni = snap_leg(q_instep, off=2.8)
    parts.append(with_role(make_conformal_couture_ribbon(spi, sni, 5.4, 2.1, n_ring=12), role=1.0, dock=(0.0, -30.0, 10.0)))

    merged = merge_solids("maison_zoe_lower_limb_foot_module", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-A5-LEG-FOOT",
        "sister_slot": "06 · Eliza",
        "title": "Maison Zoe Sculpted Lower Limb, 5-Toed Foot & Malleolar Stabilizer (1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Sculpted Limb + Champagne-Gold Malleolar Ankle & Instep Stabilizer",
        "min_wall_mm": 3.2,
        "paired_wearable_system": "Sculpted calf, Achilles & 5-toed foot paired with interlocking malleolar ankle cuff & dorsal instep gait-calibration arch",
        "hardware_bom": [
            "Proximal tibial Torx T5 coupling flange with captive M3 fasteners",
            "Conformal malleolar ankle cuff + bilateral IMU/ceramic bearing medallions",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver - Ankle Cuff & Tibial Bayonet Unbolt Cleanly",
            "captive_fasteners": "8 captive M3 titanium screws",
            "expansion_bays": "Proximal Tibial Bayonet + Dual Malleolar Gait-Sensor Docks + Instep Stirrup",
            "replaceable_cartridges": "Malleolar stabilizer bands, instep stirrup & ankle sensor medallions",
            "swap_time_sec": 60,
        },
    }
    return merged, meta


# =============================================================================
# 07. MZ-02: SCULPTED 4D RE-ENTRANT AUXETIC COLLAR (-22 DEG, SADDLE-CONTOURED)
# =============================================================================
def build_4d_auxetic_collar() -> Tuple[SolidMesh, Dict[str, object]]:
    """Sculptural 2-Tier Clavicle-Saddle 4D Re-Entrant Auxetic Honeycomb Collar (-22 deg)."""
    parts: List[SolidMesh] = []
    n_cells = 20
    gap = math.radians(14.0)
    # Open clasp at anterior (-Y -> -pi/2), sweeping smoothly around neck saddle
    a_start = -math.pi * 0.5 + gap * 0.5
    a_end = math.pi * 1.5 - gap * 0.5
    angles = np.linspace(a_start, a_end, n_cells + 1)

    def collar_pt(ang: float, u_z: float, r_off: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
        # Anatomical oval neck + graceful clavicle flare on lower edge
        flare = max(0.0, 1.0 - u_z) ** 1.35
        rx = 66.0 + 13.0 * flare + r_off
        ry = 62.0 + 11.0 * flare + r_off
        # Saddle wave dipping gently at throat & nape, rising gracefully over trapezius
        saddle_z = -8.5 * math.cos(2.0 * (ang + math.pi * 0.5)) * (0.4 + 0.6 * flare)
        z = saddle_z + u_z * 46.0
        pt = np.array([rx * math.cos(ang), ry * math.sin(ang), z], dtype=np.float64)
        nrm = np.array([math.cos(ang) / rx, math.sin(ang) / ry, 0.22 * flare], dtype=np.float64)
        nrm /= np.linalg.norm(nrm)
        return pt, nrm

    rim_angs = np.linspace(a_start, a_end, 96)
    for u_z, rw in ((0.0, 2.5), (0.50, 1.75), (1.0, 2.3)):
        r_pts_n = [collar_pt(a, u_z) for a in rim_angs]
        parts.append(with_role(
            make_conformal_couture_ribbon(
                np.array([p for p, _ in r_pts_n]),
                np.array([n for _, n in r_pts_n]),
                rw, 1.85, n_ring=12, taper_ends=False,
            ),
            role=0.0,
        ))

    # 2-Tier Re-Entrant Auxetic Bowtie Cells (-22 deg negative Poisson lattice!)
    for tier, (uz0, uz1) in enumerate(((0.0, 0.50), (0.50, 1.0))):
        uzm = 0.5 * (uz0 + uz1)
        for i in range(n_cells):
            a0, a1 = angles[i], angles[i + 1]
            da = a1 - a0
            am = 0.5 * (a0 + a1)
            p_bl, n_bl = collar_pt(a0, uz0)
            p_tl, _ = collar_pt(a0, uz1)
            p_br, n_br = collar_pt(a1, uz0)
            p_tr, _ = collar_pt(a1, uz1)
            p_ml, n_ml = collar_pt(a0 + 0.27 * da, uzm, r_off=2.1)
            p_mr, n_mr = collar_pt(a1 - 0.27 * da, uzm, r_off=2.1)
            p_mc, n_mc = collar_pt(am, uzm, r_off=-1.5)
            parts.append(with_role(make_conformal_couture_ribbon(_smooth_curve(np.array([p_bl, p_ml, p_tl]), 3), np.tile(n_ml, (7, 1)), 1.55, 1.55, n_ring=8, taper_ends=False), role=0.0))
            parts.append(with_role(make_conformal_couture_ribbon(_smooth_curve(np.array([p_ml, p_mc, p_mr]), 3), np.tile(n_mc, (7, 1)), 1.45, 1.45, n_ring=8, taper_ends=False), role=0.0))
            if i == n_cells - 1:
                parts.append(with_role(make_conformal_couture_ribbon(_smooth_curve(np.array([p_br, p_mr, p_tr]), 3), np.tile(n_mr, (7, 1)), 1.55, 1.55, n_ring=8, taper_ends=False), role=0.0))

    # Interlocking Champagne-Gold Sculpted Clasp Pods & N52 Calibration Bezels at Anterior Split
    for idx_e, end_ang in enumerate((a_start, a_end)):
        sgn = 1.0 if idx_e == 0 else -1.0
        cl_pts_n = [collar_pt(end_ang, u, r_off=1.2) for u in np.linspace(-0.03, 1.03, 12)]
        parts.append(with_role(
            make_conformal_couture_ribbon(
                np.array([p for p, _ in cl_pts_n]),
                np.array([n for _, n in cl_pts_n]),
                5.4, 3.6, n_ring=12, taper_ends=True,
            ),
            role=1.0, dock=(sgn * 14.0, -16.0, 0.0),
        ))
        for u_m in (0.26, 0.74):
            pm, nm = collar_pt(end_ang, u_m, r_off=2.4)
            parts.append(with_role(
                make_hollow_cylinder_ring(pm, nm, 1.8, 4.2, 4.2, n_seg=16),
                role=0.5, dock=(sgn * 14.0, -16.0, 0.0),
            ))

    merged = merge_solids("maison_zoe_4d_auxetic_collar", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-02-COLLAR",
        "sister_slot": "07 · Sage",
        "title": "Maison Zoe 2-Tier Saddle-Contoured 4D Auxetic Collar & Calibration Clasp",
        "recommended_process": "SLS TPU-90A 4D Auxetic Lattice + DMLS Ti-6Al-4V / Gold Magnetic Calibration Clasps",
        "min_wall_mm": 1.65,
        "auxetic_reentrant_deg": -22.0,
        "paired_wearable_system": "Clavicle-saddle 4D auxetic collar (-22 deg, nu_eff < 0) that keys onto MZ-A1 or human neck for zero-pinch postural & IMU alignment",
        "hardware_bom": [
            "4x N52 4x2 mm neodymium clasp & Hall-flux calibration magnets in sculpted anterior clasp pods",
            "2-tier 40-cell re-entrant auxetic honeycomb contoured to anatomical trapezius/clavicle saddle",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Tool-Free Slide-Keyed Magnetic Clasp Pods",
            "captive_fasteners": "4 press-fit N52 neodymium clasp & fiducial pods",
            "expansion_bays": "Anterior Split Calibration Clasp keys directly onto MZ-A1 & MZ-06",
            "replaceable_cartridges": "Both sculpted metal clasp pods & N52 magnets swap independently",
            "swap_time_sec": 25,
        },
    }
    return merged, meta


# =============================================================================
# 08. MZ-03: SCULPTED KINETIC WRIST CALIBRATION CUFF (HOROLOGICAL BRIDGE)
# =============================================================================
def build_kinetic_cuff() -> Tuple[SolidMesh, Dict[str, object]]:
    """Sculpted Ergonomic Saddle Wrist Cuff + Interlocking 5-Bearing Horological Calibration Bridge."""
    parts: List[SolidMesh] = []
    gap = math.radians(52.0)
    # Palmar split at +Y (+pi/2), sculpted dorsal horological crown facing -Y (-pi/2)!
    angs = np.linspace(-math.pi * 1.5 + gap * 0.5, math.pi * 0.5 - gap * 0.5, 72)
    rx, ry = 32.5, 25.5

    def cuff_surf(ang: float, z_off: float, r_add: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
        dorsal_w = max(0.0, -math.sin(ang))  # Peaks at -pi/2 (dorsal front!)
        flare = 1.0 + 0.07 * (abs(z_off) / 24.0) ** 2
        x = (rx * flare + r_add) * math.cos(ang)
        y = (ry * flare + r_add) * math.sin(ang)
        z = z_off * (1.0 + 0.16 * dorsal_w)
        nrm = np.array([math.cos(ang) / rx, math.sin(ang) / ry, 0.0], dtype=np.float64)
        nrm /= np.linalg.norm(nrm)
        return np.array([x, y, z], dtype=np.float64), nrm

    # 1. Inner Anatomical Satin-Titanium Cuff Frame (role=0.0)
    for z_off, hw in ((-23.0, 3.8), (-9.0, 2.6), (9.0, 2.6), (23.0, 3.8)):
        pn = [cuff_surf(a, z_off) for a in angs]
        parts.append(with_role(
            make_conformal_couture_ribbon(
                np.array([p for p, _ in pn]),
                np.array([n for _, n in pn]),
                hw, 2.1, n_ring=14, taper_ends=True,
            ),
            role=0.0,
        ))
    # Palmar comfort terminal bars with Torx T5 clasp bosses
    for idx_e, ea in enumerate((angs[0], angs[-1])):
        epn = [cuff_surf(ea, z) for z in np.linspace(-23.0, 23.0, 12)]
        parts.append(with_role(
            make_conformal_couture_ribbon(np.array([p for p, _ in epn]), np.array([n for _, n in epn]), 3.6, 2.5, n_ring=12),
            role=0.0,
        ))

    # 2. Interlocking Dorsal Horological Calibration Bridge & 5 MR52ZZ Ceramic Bearing Crowns (role=1.0)
    bridge_angs = np.linspace(-math.pi * 0.82, -math.pi * 0.18, 5)
    for ba in bridge_angs:
        bpn = [cuff_surf(ba, z, r_add=2.6 * math.cos((z / 24.0) * math.pi * 0.5)) for z in np.linspace(-23.5, 23.5, 15)]
        parts.append(with_role(
            make_conformal_couture_ribbon(
                np.array([p for p, _ in bpn]),
                np.array([n for _, n in bpn]),
                2.5, 1.8, n_ring=12, taper_ends=True,
            ),
            role=1.0, dock=(0.0, -18.0, 0.0),
        ))
        pm, nm = cuff_surf(ba, 0.0, r_add=3.6)
        parts.append(with_role(
            make_hollow_cylinder_ring(pm, nm, 2.2, 4.7, 3.6, n_seg=18),
            role=0.5, dock=(0.0, -18.0, 0.0),
        ))

    # Sculpted central dorsal horological raceway bezel uniting the 5 ceramic bearings
    race_angs = np.linspace(-math.pi * 0.88, -math.pi * 0.12, 36)
    for z_r in (-6.2, 6.2):
        rpn = [cuff_surf(a, z_r, r_add=2.4) for a in race_angs]
        parts.append(with_role(
            make_conformal_couture_ribbon(np.array([p for p, _ in rpn]), np.array([n for _, n in rpn]), 2.1, 1.6, n_ring=12),
            role=1.0, dock=(0.0, -18.0, 0.0),
        ))

    merged = merge_solids("maison_zoe_kinetic_cuff", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-03-CUFF",
        "sister_slot": "08 · Flora",
        "title": "Maison Zoe Sculpted Kinetic Wrist Cuff & Calibration Bridge (1:1)",
        "recommended_process": "DMLS Ti-6Al-4V Saddle Frame + Champagne-Gold PVD 5-Bearing Horological Bridge",
        "min_wall_mm": 2.1,
        "paired_wearable_system": "Worn standalone on human wrist or docked onto MZ-A4 printed forearm to bridge wrist IMU/strain telemetry with phalanx stabilizer rings",
        "hardware_bom": [
            "5x MR52ZZ miniature hybrid ceramic bearings (2x5x2.5 mm) in dorsal horological raceway",
            "0.6 mm braided tungsten micro-tendon bridges + captive Torx T5 calibration bridge mounts",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 Driver - Dorsal 5-Bearing Calibration Bridge Detaches Cleanly",
            "captive_fasteners": "5 replaceable MR52ZZ bearing pins + 2 dorsal bridge screws",
            "expansion_bays": "24 mm Forearm-to-Hand Bayonet Interface + 5 Dorsal Horology Seats",
            "replaceable_cartridges": "Dorsal calibration bridge, MR52ZZ bearings & tungsten micro-tendons",
            "swap_time_sec": 35,
        },
    }
    return merged, meta


# =============================================================================
# 09. MZ-04: SCULPTURAL PHALANX STABILIZER & SENSOR-CALIBRATION RING SUITE
# =============================================================================
def build_architectural_split_ring(inner_diam_mm: float = 17.3) -> Tuple[SolidMesh, Dict[str, object]]:
    """Articulated Phalanx Stabilizer & Hall-Flux Calibration Ring (US 7 / 17.3 mm ID)."""
    r_in = inner_diam_mm * 0.5
    parts: List[SolidMesh] = []

    # 1. Inner Contoured Comfort-Fit Titanium Phalanx Cradle Sleeves (role=0.0)
    gap = math.radians(12.0)
    angs = np.linspace(math.pi * 0.5 + gap * 0.5, math.pi * 2.5 - gap * 0.5, 64)
    for z_band, sgn in ((-5.4, -1.0), (5.4, 1.0)):
        pts, nrms = [], []
        for a in angs:
            dorsal = max(0.0, -math.sin(a))
            r_loc = r_in + 1.25
            pts.append([r_loc * math.cos(a), r_loc * math.sin(a), z_band + sgn * 1.4 * dorsal])
            nrms.append([math.cos(a), math.sin(a), 0.0])
        parts.append(with_role(
            make_conformal_couture_ribbon(np.asarray(pts), np.asarray(nrms), 2.1, 1.25, n_ring=14, taper_ends=True),
            role=0.0,
        ))

    # 2. Interlocking Champagne-Gold X-Cross Stabilizer Crown & Dual Hall-Flux Bezels (role=1.0)
    for sgn in (-1.0, 1.0):
        ts = np.linspace(-1.0, 1.0, 21)
        x_pts, x_nrms = [], []
        for t in ts:
            a = -math.pi * 0.5 + sgn * 0.68 * t
            r_x = r_in + 2.35
            x_pts.append([r_x * math.cos(a), r_x * math.sin(a), 6.2 * t])
            x_nrms.append([math.cos(a), math.sin(a), 0.0])
        parts.append(with_role(
            make_conformal_couture_ribbon(np.asarray(x_pts), np.asarray(x_nrms), 1.85, 1.20, n_ring=12, taper_ends=True),
            role=1.0, dock=(0.0, -8.5, 0.0),
        ))
    # Lateral hinge stabilizer struts
    for side in (-1.0, 1.0):
        l_pts = np.array([
            [side * (r_in + 2.1), -1.5, -5.6],
            [side * (r_in + 2.5), -2.2, 0.0],
            [side * (r_in + 2.1), -1.5, 5.6],
        ])
        parts.append(with_role(
            make_conformal_couture_ribbon(_smooth_curve(l_pts, 4), np.tile(np.array([side, 0.0, 0.0]), (9, 1)), 1.65, 1.15, n_ring=10),
            role=1.0, dock=(side * 6.0, 0.0, 0.0),
        ))

    # Central pivot & dual dorsal N52 Hall-flux calibration bezels (role=0.5)
    for z_bz, ro in ((-6.6, 2.35), (0.0, 2.75), (6.6, 2.35)):
        parts.append(with_role(
            make_hollow_cylinder_ring(np.array([0.0, -(r_in + 2.45), z_bz]), np.array([0.0, -1.0, 0.0]), 0.95, ro, 1.9, n_seg=18),
            role=0.5, dock=(0.0, -8.5, 0.0),
        ))

    merged = merge_solids("maison_zoe_split_ring", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-04-RING",
        "sister_slot": "09 · Lumen",
        "title": "Maison Zoe Articulated Phalanx Stabilizer & Calibration Ring (US 7 / 17.3 mm)",
        "recommended_process": "DMLS Ti-6Al-4V Comfort Cradle + Burnished 18k/Champagne-Gold PVD X-Stabilizer Crown",
        "min_wall_mm": 2.3,
        "paired_wearable_system": "Fits both human fingers (US 4-13 parametric) and MZ-A4 / D'Manus-5 printed phalanx grooves to stabilize PIP joints and calibrate Hall-flux sensors faster",
        "hardware_bom": [
            "Twin comfort-beveled Ti-6Al-4V phalanx cradles + X-cross sculptural stabilizer bridge",
            "Dual dorsal 2.5 mm N52 Hall-flux fiducial bezels for instant ReSkin / pose calibration",
            "Parametric inner_diam_mm resizes cleanly across US 4 through US 13",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Slide-Keyed Phalanx Channel + Replaceable Crown Bezels",
            "captive_fasteners": "Central micro-pivot + 2 press-fit Hall-flux fiducial bezels",
            "expansion_bays": "Internal keyed comfort rail mates directly with MZ-A4 printed fingers",
            "replaceable_cartridges": "Dorsal X-stabilizer crown & passive N52 Hall-flux fiducials",
            "swap_time_sec": 15,
        },
    }
    return merged, meta


# =============================================================================
# 10. MZ-05: SCULPTED DORSAL SPINAL RECOVERY TENSEGRITY EXOSKELETON (LOOK 04)
# =============================================================================
def build_dorsal_spinal_harness() -> Tuple[SolidMesh, Dict[str, object]]:
    """MZ-05: Surface-Molded 11-Vertebra Butterfly Column & Scapular Saddles (Look 04)."""
    parts: List[SolidMesh] = []

    # 1. 11 Sculpted Anatomical Butterfly-Vertebra Shells molded along Zoe's exact C7-L1 spine!
    z_vals = np.linspace(1088.0, 1348.0, 11)
    spine_anchors = []
    for idx, vz in enumerate(z_vals):
        t = idx / 10.0
        sp_v, sn_v = snap_curve_to_body(np.array([[0.0, 130.0, vz]]), offset_mm=3.5)
        spine_anchors.append((sp_v[0], sn_v[0]))
        w_v = 34.0 + 8.0 * math.sin(t * math.pi)
        parts.extend(make_sculpted_vertebra_medallion(
            sp_v[0], np.array([0.0, 0.0, 1.0]), sn_v[0],
            width_mm=w_v, height_mm=23.5, depth_mm=11.5,
            role=0.0, dock=(0.0, 0.0, 0.0),
        ))

    # Twin continuous sculpted paraspinal titanium ribbons uniting the 11 vertebral shells
    for side in (-1.0, 1.0):
        q_para = np.array([[side * 12.5, 130.0, z] for z in np.linspace(1084.0, 1352.0, 26)])
        sp_p, sn_p = snap_curve_to_body(q_para, offset_mm=2.8, k_nn=18, smooth_passes=10)
        parts.append(with_role(make_conformal_couture_ribbon(sp_p, sn_p, 4.2, 2.6, n_ring=10), role=0.0))

    # 2. Interlocking Surface-Molded Scapular Couture Saddles & Over-Shoulder Arches (Look 04!)
    for side in (-1.0, 1.0):
        # Sweeps from anterior clavicle crest over acromion and down across the shoulder blade!
        ts = np.linspace(0.0, 1.0, 28)
        q_scap = np.array([
            [
                side * (92.0 + 48.0 * math.sin(t * math.pi * 0.85)),
                -58.0 * (1.0 - t) ** 1.6 + 115.0 * (t ** 0.85),
                1356.0 + 18.0 * math.sin(t * math.pi * 0.55) - 165.0 * (t ** 1.35),
            ]
            for t in ts
        ])
        sp_sc, sn_sc = snap_curve_to_body(q_scap, offset_mm=4.2)
        hw_sc = 11.5 - 3.0 * ts
        parts.append(with_role(
            make_conformal_couture_ribbon(sp_sc, sn_sc, hw_sc, 3.2, n_ring=14, taper_ends=True),
            role=1.0, dock=(side * 24.0, 14.0, 12.0),
        ))

        # Recessed Torx T5 & cape-drape anchor bosses along scapular saddle
        for k_idx in (4, 13, 22):
            parts.append(with_role(
                make_hollow_cylinder_ring(sp_sc[k_idx] + sn_sc[k_idx] * 1.8, sn_sc[k_idx], 1.65, 4.4, 4.0, n_seg=16),
                role=0.5, dock=(side * 24.0, 14.0, 12.0),
            ))

        # 4 Sculpted Diagonal Braided-Tungsten Tensegrity Cables w/ Swaged Ferrules per side
        pair_indices = [(10, 6), (8, 12), (5, 19), (2, 25)]
        for sp_i, yk_i in pair_indices:
            p0 = spine_anchors[sp_i][0] + np.array([side * 13.0, 2.0, 0.0])
            p1 = sp_sc[yk_i] - np.array([side * 4.0, 0.0, 0.0])
            mid = 0.5 * (p0 + p1)
            sp_mid, sn_mid = snap_curve_to_body(mid[None, :], offset_mm=5.5)
            cable_curve = _smooth_curve(np.array([p0, sp_mid[0], p1]), 6)
            parts.append(with_role(
                make_closed_swept_tube(cable_curve, 1.85, 1.85, n_ring=10),
                role=1.0, dock=(side * 16.0, 12.0, 6.0),
            ))
            vec = p1 - p0
            vn_u = vec / max(np.linalg.norm(vec), 1e-9)
            for ep in (cable_curve[2], cable_curve[-3]):
                parts.append(with_role(
                    make_hollow_cylinder_ring(ep, vn_u, 1.2, 3.4, 6.5, n_seg=14),
                    role=0.5, dock=(side * 16.0, 12.0, 6.0),
                ))

    merged = merge_solids("maison_zoe_dorsal_spinal_harness", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-05-SPINAL-HARNESS",
        "sister_slot": "10 · Tetra & Zoe",
        "title": "Maison Zoe Sculpted Dorsal Spinal Recovery Tensegrity Exoskeleton (Look 04)",
        "recommended_process": "DMLS Ti-6Al-4V Butterfly Vertebral Column + Champagne-Gold Scapular Saddles",
        "min_wall_mm": 2.1,
        "paired_wearable_system": "11 anatomical butterfly vertebral shells molded to C7-L1 kyphosis interlocked with over-shoulder scapular couture saddles & 8 tensegrity cables",
        "hardware_bom": [
            "11x MR63ZZ hybrid ceramic vertebral hinge bearings + captive M3 Torx T5 pins",
            "8x braided tungsten tensegrity cables with swaged ferrules + 6 scapular cape bosses",
            "Non-clinical computational ergonomic design study (advisory_only=True)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver (Zero Permanent Adhesives)",
            "captive_fasteners": "17 captive M3 Torx T5 titanium pins & scapular saddle bosses",
            "expansion_bays": "Bilateral Scapular Cape-Drape Rails & C7 Collar Yoke Dock (mates w/ MZ-06)",
            "replaceable_cartridges": "Every butterfly vertebra, MR63ZZ bearing, scapular saddle & cable",
            "swap_time_sec": 60,
        },
    }
    return merged, meta


# =============================================================================
# 11. MZ-06: SCULPTED CERVICAL-CLAVICLE COUTURE YOKE (ANATOMIA PORTRAIT)
# =============================================================================
def build_cervical_clavicle_yoke() -> Tuple[SolidMesh, Dict[str, object]]:
    """MZ-06: Surface-Conformal Cervical Collar, S-Curved Clavicle Wings & Acromial Rings (Look 03)."""
    parts: List[SolidMesh] = []

    # 1. Sculpted Open-Front C6-T1 Cervical Saddle Collar molded directly onto Zoe's neck base!
    # Anterior split at -Y (-pi/2); sweeps smoothly around sides & back of neck
    gap = math.radians(44.0)
    angs = np.linspace(-math.pi * 0.5 + gap * 0.5, math.pi * 1.5 - gap * 0.5, 44)
    q_neck = np.array([
        [66.0 * math.cos(a), 66.0 * math.sin(a), 1378.0 + 26.0 * (1.0 + math.sin(a)) * 0.5]
        for a in angs
    ])
    sp_n, sn_n = snap_curve_to_body(q_neck, offset_mm=3.6)
    parts.append(with_role(
        make_conformal_couture_ribbon(sp_n, sn_n, 8.2, 3.2, n_ring=14, taper_ends=True),
        role=0.0,
    ))

    # 2. Interlocking Flowing Bifurcated Clavicle Couture Wings & Acromial Shoulder Rings!
    for side in (-1.0, 1.0):
        # Lower S-curved clavicular wing sweeping from sternal notch (-Y) to acromion (+/-X = 152)
        ts = np.linspace(0.0, 1.0, 26)
        q_clav = np.array([
            [
                side * (20.0 + 128.0 * t),
                -95.0 + 78.0 * (t ** 1.25),
                1338.0 + 24.0 * math.sin(t * math.pi * 0.65) - 6.0 * t,
            ]
            for t in ts
        ])
        sp_c, sn_c = snap_curve_to_body(q_clav, offset_mm=3.8)
        hw_c = 10.8 - 2.6 * ts
        parts.append(with_role(
            make_conformal_couture_ribbon(sp_c, sn_c, hw_c, 3.0, n_ring=14, taper_ends=True),
            role=1.0, dock=(side * 22.0, -16.0, 8.0),
        ))

        # Upper trapezius bifurcation rib uniting neck collar cleanly into acromion
        q_trap = np.array([
            [side * (56.0 + 88.0 * t), -14.0 + 18.0 * t, 1384.0 - 32.0 * (t ** 1.1)]
            for t in np.linspace(0.0, 1.0, 18)
        ])
        sp_t, sn_t = snap_curve_to_body(q_trap, offset_mm=3.8)
        parts.append(with_role(
            make_conformal_couture_ribbon(sp_t, sn_t, 6.8, 2.7, n_ring=12, taper_ends=True),
            role=1.0, dock=(side * 22.0, -16.0, 8.0),
        ))

        # Sculpted Acromial Couture Shoulder Ring (drapes smoothly over deltoid crown as in Look 03!)
        r_angs = np.linspace(0.0, 2.0 * math.pi, 36, endpoint=False)
        q_ring = np.array([
            [side * (150.0 + 20.0 * math.cos(a)), -6.0 + 22.0 * math.sin(a), 1344.0 - 8.0 * math.cos(a)]
            for a in r_angs
        ])
        sp_rg, sn_rg = snap_curve_to_body(q_ring, offset_mm=4.2)
        parts.append(with_role(
            make_conformal_couture_ribbon(sp_rg, sn_rg, 5.2, 2.8, n_ring=12, closed_loop=True, taper_ends=False),
            role=1.0, dock=(side * 22.0, -16.0, 8.0),
        ))

        # Twin Recessed Torx T5 Sternal Clasp Bosses on anterior clavicle tips (exact match to Look 03!)
        for k_b in (2, 6):
            parts.append(with_role(
                make_hollow_cylinder_ring(sp_c[k_b] + sn_c[k_b] * 1.6, sn_c[k_b], 1.65, 4.2, 3.4, n_seg=16),
                role=0.5, dock=(side * 22.0, -16.0, 8.0),
            ))

    merged = merge_solids("maison_zoe_cervical_clavicle_yoke", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-06-CERVICAL-YOKE",
        "sister_slot": "11 · Gemma & Zoe",
        "title": "Maison Zoe Sculpted Cervical-Clavicle Couture Yoke (Anatomia Portrait)",
        "recommended_process": "DMLS Ti-6Al-4V Neck Saddle + Champagne-Gold Clavicle Wings & Acromial Rings",
        "min_wall_mm": 2.4,
        "paired_wearable_system": "Surface-molded cervical saddle collar interlocked with bifurcated S-curved clavicle wings & acromial shoulder rings (mates directly with MZ-A1 & MZ-05)",
        "hardware_bom": [
            "4x recessed M3 Torx T5 sternal-clavicle fasteners + IMU posture fiducial seats",
            "Bilateral sculpted acromial couture rings for Venetian velvet drape or MZ-05 tension cables",
            "Non-clinical computational ergonomic design study (advisory_only=True)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Single Torx T5 / M3 Driver (Zero Permanent Adhesives)",
            "captive_fasteners": "4 recessed M3 Torx T5 anterior sternal-clavicle titanium bosses",
            "expansion_bays": "Bilateral Acromial Drape/Harness Rings + C7 Neck Saddle Dock",
            "replaceable_cartridges": "Left/right clavicle wing assemblies & breathable silicone neck liner",
            "swap_time_sec": 35,
        },
    }
    return merged, meta


# =============================================================================
# 12. MZ-07: ORIS-15 SMART-GLASSES LIP PIERCING & SPEECH-MOTOR SUITE (META/SPECS)
# =============================================================================
def _make_labret_stud_1to1(
    surf_pt: np.ndarray,
    out_normal: np.ndarray,
    gauge_r_mm: float = 0.80,
    post_len_mm: float = 7.5,
    bezel_r_mm: float = 2.05,
    dock_scale: float = 24.0,
) -> List[SolidMesh]:
    """1:1 ASTM F136 Ti-6Al-4V flat-back comfort-disc labret stud + hexagonal N52/IR crown."""
    p = np.asarray(surf_pt, dtype=np.float64)
    n = np.asarray(out_normal, dtype=np.float64)
    n /= max(np.linalg.norm(n), 1e-12)
    dock_v = tuple((n * dock_scale).tolist())

    p_in = p - n * (post_len_mm - 1.2)
    p_out = p + n * 1.4
    return [
        with_role(make_faceted_plinth_disc(p_in, n, r_top=2.3, r_bot=2.5, height=1.1, n_seg=18), role=1.0, dock=dock_v),
        with_role(make_closed_swept_tube(np.array([p_in, p_out]), gauge_r_mm, gauge_r_mm, n_ring=12), role=1.0, dock=dock_v),
        with_role(make_faceted_plinth_disc(p_out + n * 0.9, n, r_top=bezel_r_mm * 0.86, r_bot=bezel_r_mm, height=1.9, n_seg=6), role=1.0, dock=dock_v),
        with_role(make_hollow_cylinder_ring(p_out + n * 1.95, n, 0.55, bezel_r_mm * 0.68, 0.85, n_seg=12), role=0.5, dock=dock_v),
    ]


def _make_magnetic_commissure_clip(
    surf_pt: np.ndarray,
    out_normal: np.ndarray,
    lat_dir: np.ndarray,
    dock_scale: float = 28.0,
) -> List[SolidMesh]:
    """Non-pierced U-spring magnetic Dahlia commissure clip for speech-motor symmetry coaching."""
    p = np.asarray(surf_pt, dtype=np.float64)
    n = np.asarray(out_normal, dtype=np.float64)
    n /= max(np.linalg.norm(n), 1e-12)
    lat = np.asarray(lat_dir, dtype=np.float64)
    lat -= np.dot(lat, n) * n
    lat /= max(np.linalg.norm(lat), 1e-12)
    dock_v = tuple((n * dock_scale + lat * 12.0).tolist())

    u_pts = _smooth_curve(np.array([
        p - lat * 2.5 - n * 3.2,
        p + lat * 5.8 - n * 2.6,
        p + lat * 7.2,
        p + lat * 5.8 + n * 2.4,
        p - lat * 1.2 + n * 1.8,
    ]), 4)
    nrms = np.tile(n, (len(u_pts), 1))
    return [
        with_role(make_conformal_couture_ribbon(u_pts, nrms, 1.55, 0.95, n_ring=10, taper_ends=True), role=1.0, dock=dock_v),
        with_role(make_faceted_plinth_disc(p - lat * 1.0 + n * 2.4, n, r_top=1.95, r_bot=2.25, height=1.8, n_seg=14), role=1.0, dock=dock_v),
        with_role(make_hollow_cylinder_ring(p - lat * 1.0 + n * 3.35, n, 0.55, 1.55, 0.85, n_seg=12), role=0.5, dock=dock_v),
    ]


def build_oris_lip_piercing_suite() -> Tuple[SolidMesh, Dict[str, object]]:
    """MZ-07: Oris-15 Smart-Glasses Lip Piercing & Speech-Motor Biofeedback CAD Suite."""
    x_mid = 9.8
    face_zone = extract_sculpted_body_zone(
        planes=[
            ((0.0, 0.0, 1474.0), (0.0, 0.0, 1.0)),
            ((0.0, 0.0, 1584.0), (0.0, 0.0, -1.0)),
            ((x_mid - 58.0, 0.0, 0.0), (1.0, 0.0, 0.0)),
            ((x_mid + 58.0, 0.0, 0.0), (-1.0, 0.0, 0.0)),
            ((0.0, -108.0, 0.0), (0.0, -1.0, 0.0)),
        ],
        select_pt=(x_mid, -155.0, 1525.0),
        subdivide=True,
    )
    parts: List[SolidMesh] = [face_zone]

    parts.append(with_role(
        make_faceted_plinth_disc(np.array([x_mid, -124.0, 1471.5]), np.array([0.0, 0.0, 1.0]), r_top=36.0, r_bot=40.0, height=6.0, n_seg=28),
        role=0.5,
    ))

    # Smart-Glasses Nose-Bridge & Lower Rim Sensor Reference Arc (Meta Ray-Ban / Snap SPECS)
    for side in (-1.0, 1.0):
        rim_angs = np.linspace(0.0, 2.0 * math.pi, 36, endpoint=False)
        lc = np.array([x_mid + side * 31.0, -142.0, 1566.0])
        rim_pts = np.array([
            [lc[0] + 22.5 * math.cos(a), lc[1] + 2.2 * math.sin(a), lc[2] + 16.5 * math.sin(a) * (0.88 if math.sin(a) < 0 else 1.0)]
            for a in rim_angs
        ])
        rim_nrms = np.tile(np.array([0.0, -1.0, 0.0]), (len(rim_angs), 1))
        parts.append(with_role(
            make_conformal_couture_ribbon(rim_pts, rim_nrms, 1.9, 1.6, n_ring=10, closed_loop=True, taper_ends=False),
            role=0.5,
        ))
        parts.append(with_role(
            make_hollow_cylinder_ring(lc + np.array([side * 22.0, -2.0, 9.5]), np.array([0.0, -0.85, -0.52]), 1.2, 3.1, 2.6, n_seg=16),
            role=0.5,
        ))
        parts.append(with_role(
            make_faceted_plinth_disc(np.array([x_mid + side * 9.2, -138.0, 1558.0]), np.array([side * 0.5, -0.86, 0.0]), r_top=2.4, r_bot=2.8, height=2.2, n_seg=14),
            role=0.5,
        ))
    bridge_pts = _smooth_curve(np.array([
        [x_mid - 9.5, -143.5, 1569.0],
        [x_mid, -147.0, 1571.5],
        [x_mid + 9.5, -143.5, 1569.0],
    ]), 5)
    parts.append(with_role(make_closed_swept_tube(bridge_pts, 2.1, 1.8, n_ring=10), role=0.5))

    stud_sites = [
        (np.array([[x_mid, -162.0, 1526.5]]), 0.80, 2.15),
        (np.array([[x_mid + 15.5, -158.0, 1524.5]]), 0.62, 1.80),
        (np.array([[x_mid - 15.5, -158.0, 1524.5]]), 0.62, 1.80),
        (np.array([[x_mid + 13.5, -158.0, 1503.5]]), 0.65, 1.90),
        (np.array([[x_mid - 13.5, -158.0, 1503.5]]), 0.65, 1.90),
    ]
    for q_pt, gr, br in stud_sites:
        sp_l, sn_l = snap_curve_to_body(q_pt, offset_mm=0.2, k_nn=6, smooth_passes=0)
        parts.extend(_make_labret_stud_1to1(sp_l[0], sn_l[0], gauge_r_mm=gr, bezel_r_mm=br, dock_scale=26.0))

    sp_vl_top, sn_vl_top = snap_curve_to_body(np.array([[x_mid, -162.0, 1511.2]]), offset_mm=0.3, k_nn=6, smooth_passes=0)
    sp_vl_bot, sn_vl_bot = snap_curve_to_body(np.array([[x_mid, -160.0, 1500.8]]), offset_mm=0.3, k_nn=6, smooth_passes=0)
    vl_mid = 0.5 * (sp_vl_top[0] + sp_vl_bot[0]) - sn_vl_top[0] * 2.4
    vl_curve = _smooth_curve(np.array([sp_vl_top[0] + sn_vl_top[0] * 1.4, vl_mid, sp_vl_bot[0] + sn_vl_bot[0] * 1.4]), 6)
    vl_dock = tuple((sn_vl_top[0] * 26.0).tolist())
    parts.append(with_role(make_closed_swept_tube(vl_curve, 0.72, 0.72, n_ring=12), role=1.0, dock=vl_dock))
    for ep, en in ((vl_curve[0], sn_vl_top[0]), (vl_curve[-1], sn_vl_bot[0])):
        parts.append(with_role(make_faceted_plinth_disc(ep + en * 0.6, en, r_top=1.65, r_bot=1.85, height=1.7, n_seg=12), role=1.0, dock=vl_dock))

    for side in (-1.0, 1.0):
        sp_dh, sn_dh = snap_curve_to_body(np.array([[x_mid + side * 22.8, -152.0, 1515.0]]), offset_mm=0.2, k_nn=6, smooth_passes=0)
        parts.extend(_make_magnetic_commissure_clip(sp_dh[0], sn_dh[0], np.array([side, 0.0, 0.0]), dock_scale=28.0))

    merged = merge_solids("maison_zoe_oris_lip_piercing_suite", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-07-ORIS-PIERCINGS",
        "sister_slot": "12 · Lumen & Sage",
        "title": "Maison Zoe Oris-15 Smart-Glasses Lip Piercing & Speech-Motor Suite",
        "recommended_process": "CNC / DMLS ASTM F136 Implant-Grade Ti-6Al-4V ELI + 18k Champagne-Gold PVD Bezels",
        "min_wall_mm": 1.20,
        "open_free_download": True,
        "paired_wearable_system": "Battery-free 16G/14G ASTM F136 titanium lip piercings (Medusa, Vertical Labret, Snake/Angel/Canine Bites) & non-pierced Dahlia magnetic clips tracked at 90-200 Hz by Meta Glasses / Snap SPECS for L2 language pronunciation & speech-motor symmetry biofeedback",
        "supported_15_placements": [
            "Medusa", "Jestrum", "Monroe", "Madonna", "Labret", "Vertical Labret", "Ashley",
            "Snake Bites", "Spider Bites", "Shark Bites", "Dolphin Bites", "Angel Bites",
            "Dahlia Bites", "Canine Bites", "Cyber Bites",
        ],
        "hardware_bom": [
            "ASTM F136 Ti-6Al-4V ELI 16G (1.2 mm) & 14G (1.6 mm) internally-threaded/threadless flat-back comfort labrets + curved barbell",
            "Hermetically laser-welded 2.0x1.0 mm N52 micro-dipoles + 6-facet retro-IR optical crowns (zero battery on lip)",
            "2x Non-pierced U-spring Dahlia commissure magnetic clips + Smart-Glasses nose-bridge gradiometer reference frame",
            "Free open CAD download; strictly non-clinical computational research prototype (advisory_only=True)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Threadless Push-Pin / M0.9 Jewelers Fit + Non-Pierced Magnetic Clips",
            "captive_fasteners": "Interchangeable 0.4 g, 1.2 g & 2.0 g progressive resistance top bezels",
            "expansion_bays": "All 15 canonical perioral placements + Meta/SPECS optical & magnetometer fusion",
            "replaceable_cartridges": "Flat-back comfort discs, faceted N52/IR crowns & magnetic commissure clips",
            "swap_time_sec": 10,
        },
    }
    return merged, meta


# =============================================================================
# 13. MZ-08: AURIS COUTURE HEARING-ASSIST & LIVE-TRANSLATION EARRINGS
# =============================================================================
def build_auris_translation_earrings() -> Tuple[SolidMesh, Dict[str, object]]:
    """MZ-08: Matched Left/Right Pair of Sculptural Hearing-Assist & Translation Ear-Cuff Earrings."""
    parts: List[SolidMesh] = []

    for side in (-1.0, 1.0):
        cx = side * 26.0
        ts = np.linspace(0.0, 1.0, 32)
        saddle_pts = np.array([
            [
                cx + side * (5.5 * math.sin(t * math.pi)),
                -6.0 * math.cos(t * math.pi * 1.15) + 11.5 * math.sin(t * math.pi * 0.85),
                66.0 - 30.0 * t + 8.5 * math.sin(t * math.pi),
            ]
            for t in ts
        ])
        saddle_nrms = np.array([[side * 0.65, 0.76 * math.sin(t * math.pi - 0.4), 0.15] for t in ts])
        saddle_nrms /= np.linalg.norm(saddle_nrms, axis=1, keepdims=True)
        hw_s = 3.2 + 2.8 * np.sin(ts * math.pi * 0.82) ** 1.3
        ht_s = 2.0 + 1.4 * np.sin(ts * math.pi * 0.80)
        parts.append(with_role(
            make_conformal_couture_ribbon(saddle_pts, saddle_nrms, hw_s, ht_s, n_ring=14, taper_ends=True),
            role=0.0,
        ))
        parts.append(with_role(
            make_faceted_plinth_disc(saddle_pts[18] - np.array([side * 1.8, 0.0, 0.0]), np.array([-side, 0.0, 0.0]), r_top=4.6, r_bot=5.4, height=2.6, n_seg=20),
            role=0.0,
        ))

        dock_e = (side * 12.0, -14.0, -18.0)
        loop_angs = np.linspace(0.0, 2.0 * math.pi, 40, endpoint=False)
        loop_pts = np.array([
            [
                cx - side * 1.6 + side * 2.2 * math.cos(a),
                -3.5 + 10.5 * math.cos(a),
                51.5 + 15.5 * math.sin(a),
            ]
            for a in loop_angs
        ])
        loop_nrms = np.tile(np.array([-side * 0.85, -0.52, 0.0]), (len(loop_angs), 1))
        parts.append(with_role(
            make_conformal_couture_ribbon(loop_pts, loop_nrms, 1.55, 1.25, n_ring=12, closed_loop=True, taper_ends=False),
            role=1.0, dock=dock_e,
        ))

        parts.append(with_role(
            make_hollow_cylinder_ring(np.array([cx - side * 1.4, -3.5, 33.2]), np.array([side, 0.0, 0.0]), 1.35, 2.85, 2.0, n_seg=16),
            role=0.5, dock=dock_e,
        ))

        p_angs = np.linspace(0.0, 2.0 * math.pi, 44, endpoint=False)
        pend_pts = []
        for a in p_angs:
            u_bot = 0.5 * (1.0 - math.sin(a))
            w_y = 4.2 + 5.8 * (u_bot ** 0.85)
            z_p = 17.8 + 13.8 * math.sin(a)
            pend_pts.append([cx - side * 1.4, -3.5 + w_y * math.cos(a), z_p])
        pend_nrms = np.tile(np.array([side, 0.0, 0.0]), (len(p_angs), 1))
        parts.append(with_role(
            make_conformal_couture_ribbon(np.asarray(pend_pts), pend_nrms, 1.65, 1.35, n_ring=12, closed_loop=True, taper_ends=False),
            role=1.0, dock=dock_e,
        ))
        for s_y in (-1.0, 1.0):
            fl_pts = _smooth_curve(np.array([
                [cx - side * 1.4, -3.5 + s_y * 6.8, 22.0],
                [cx - side * 1.4, -3.5 + s_y * 10.8, 13.0],
                [cx - side * 1.4, -3.5 + s_y * 8.6, 6.2],
            ]), 4)
            parts.append(with_role(
                make_conformal_couture_ribbon(fl_pts, np.tile(np.array([side, 0.0, 0.0]), (len(fl_pts), 1)), 1.5, 1.25, n_ring=10),
                role=1.0, dock=dock_e,
            ))

        for lz in np.linspace(8.0, 26.5, 7):
            u_b = (28.5 - lz) / 22.0
            half_span = 3.2 + 3.8 * max(0.0, u_b) ** 0.85
            lv_pts = np.array([
                [cx - side * 1.4, -3.5 - half_span, lz],
                [cx - side * 0.8, -3.5, lz + 0.8],
                [cx - side * 1.4, -3.5 + half_span, lz],
            ])
            parts.append(with_role(
                make_conformal_couture_ribbon(_smooth_curve(lv_pts, 3), np.tile(np.array([side, 0.0, 0.0]), (7, 1)), 0.85, 0.95, n_ring=8, taper_ends=False),
                role=1.0, dock=dock_e,
            ))

        for mz in (8.5, 26.5):
            parts.append(with_role(
                make_hollow_cylinder_ring(np.array([cx - side * 0.4, -3.5, mz]), np.array([side, 0.0, 0.0]), 0.65, 1.85, 1.4, n_seg=14),
                role=0.5, dock=dock_e,
            ))

    merged = merge_solids("maison_zoe_auris_translation_earrings", parts)
    merged.vertices[:, 2] -= float(merged.vertices[:, 2].min())

    meta = {
        "piece_id": "MZ-08-AURIS-EARRINGS",
        "sister_slot": "13 · Lumen & Eliza",
        "title": "Maison Zoe Auris Hearing-Assist & Live-Translation Couture Earrings (Pair)",
        "recommended_process": "DMLS Ti-6Al-4V Mastoid Conduction Saddles + 18k Champagne-Gold PVD Acoustic Chandeliers",
        "min_wall_mm": 1.50,
        "open_free_download": True,
        "paired_wearable_system": "Featherweight (4.6 g) behind-the-ear mastoid bone-conduction & open-concha ear-cuff earrings with 18 mm endfire dual-MEMS beamforming louvers synced via BLE LE Audio (LC3) to Meta Glasses / Snap SPECS for hard-of-hearing clarity & < 25 ms live translation",
        "hardware_bom": [
            "Matched Left + Right Ti-6Al-4V helix-to-mastoid saddles (zero earlobe tug) + mastoid piezo/cartilage transducers",
            "4x digital MEMS microphones (18 mm vertical endfire baseline per earring) + BLE 5.3 LE Audio LC3 / Auracast SoC",
            "Bilateral directional micro-LRA haptic alerts (left/right speaker localization) + 28 mAh solid-state micro-cell",
            "Free open CAD download; strictly non-clinical assistive audio/translation research design (advisory_only=True)",
        ],
        "repairability": {
            "score": "10/10",
            "single_tool": "Articulated Jump-Ring Release + Snap-Open Mastoid Battery/Transducer Cap",
            "captive_fasteners": "2 micro-Torx T3 service screws per mastoid saddle",
            "expansion_bays": "Interchangeable acoustic chandelier pendants + BLE LE Audio Auracast pairing",
            "replaceable_cartridges": "28 mAh micro-cell, MEMS acoustic mesh guard & silicone mastoid comfort pad",
            "swap_time_sec": 30,
        },
    }
    return merged, meta


# =============================================================================
# INDUSTRIAL EXPORTERS: BINARY STL, MULTI-OBJECT 3MF, OBJ, PARAMETRIC SCAD, GLB
# =============================================================================
def export_stl(mesh: SolidMesh, path: pathlib.Path) -> None:
    v = mesh.vertices.astype("<f4")
    f = mesh.faces.astype(np.int32)
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    fl = np.linalg.norm(fn, axis=1, keepdims=True)
    fn = np.divide(fn, np.maximum(fl, 1e-12)).astype("<f4")
    rec = np.zeros(len(f), dtype=[("n", "<f4", 3), ("v0", "<f4", 3), ("v1", "<f4", 3), ("v2", "<f4", 3), ("a", "<u2")])
    rec["n"] = fn
    rec["v0"] = v0
    rec["v1"] = v1
    rec["v2"] = v2
    with open(path, "wb") as fp:
        hdr = f"Maison Zoe Sculptor CAD v3.0 - {mesh.name} (mm, 2-manifold)".encode("ascii")[:80]
        fp.write(hdr.ljust(80, b" "))
        fp.write(struct.pack("<I", len(f)))
        fp.write(rec.tobytes())


def _submesh_xml_object(obj_id: int, obj_name: str, v: np.ndarray, f: np.ndarray) -> str:
    used = np.unique(f)
    remap = np.full(len(v), -1, dtype=np.int32)
    remap[used] = np.arange(len(used), dtype=np.int32)
    v_sub = v[used]
    f_sub = remap[f]
    v_xml = "\n".join(f'          <vertex x="{x:.4f}" y="{y:.4f}" z="{z:.4f}" />' for x, y, z in v_sub)
    t_xml = "\n".join(f'          <triangle v1="{a}" v2="{b}" v3="{c}" />' for a, b, c in f_sub)
    return (
        f'    <object id="{obj_id}" name="{obj_name}" type="model">\n'
        f"      <mesh>\n        <vertices>\n{v_xml}\n        </vertices>\n"
        f"        <triangles>\n{t_xml}\n        </triangles>\n      </mesh>\n    </object>"
    )


def export_3mf(mesh: SolidMesh, path: pathlib.Path) -> None:
    """Exports ISO 3MF with separate Body-Part & Interlocking-Wearable objects for multi-material/split slicing."""
    v = mesh.vertices
    f = mesh.faces
    objs_xml = []
    items_xml = []

    if mesh.roles is not None and len(mesh.roles) == len(v):
        tri_role = mesh.roles[f].mean(axis=1)
        f_body = f[tri_role < 0.25]
        f_wear = f[tri_role >= 0.25]
        if len(f_body) > 0 and len(f_wear) > 0:
            objs_xml.append(_submesh_xml_object(1, f"{mesh.name}_Anatomical_Body_Part", v, f_body))
            objs_xml.append(_submesh_xml_object(2, f"{mesh.name}_Interlocking_Couture_Wearable", v, f_wear))
            items_xml.extend(['    <item objectid="1" />', '    <item objectid="2" />'])

    if not objs_xml:
        objs_xml.append(_submesh_xml_object(1, mesh.name, v, f))
        items_xml.append('    <item objectid="1" />')

    model_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
        f'  <metadata name="Title">{mesh.name}</metadata>\n'
        '  <metadata name="Designer">Nicholas Michael Kloster - NuClide Research / Maison Zoe Sculptor Atelier</metadata>\n'
        "  <resources>\n"
        + "\n".join(objs_xml)
        + "\n  </resources>\n  <build>\n"
        + "\n".join(items_xml)
        + "\n  </build>\n</model>\n"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />\n'
        '  <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />\n'
        "</Types>\n"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />\n'
        "</Relationships>\n"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("3D/3dmodel.model", model_xml)


def export_obj(mesh: SolidMesh, path: pathlib.Path) -> None:
    lines = [
        f"# Maison Zoe Sculptor Couture CAD v3.0 - {mesh.name}",
        "# Units: millimeters (Z-up) | Topology: Watertight 2-Manifold",
        f"o {mesh.name}",
    ]
    for x, y, z in mesh.vertices:
        lines.append(f"v {x:.4f} {y:.4f} {z:.4f}")
    if mesh.roles is not None and len(mesh.roles) == len(mesh.vertices):
        tri_role = mesh.roles[mesh.faces].mean(axis=1)
        for g_name, mask in (("Anatomical_Body_Part", tri_role < 0.25), ("Interlocking_Couture_Wearable", tri_role >= 0.25)):
            sub_f = mesh.faces[mask]
            if len(sub_f) > 0:
                lines.append(f"g {g_name}")
                for a, b, c in sub_f:
                    lines.append(f"f {int(a) + 1} {int(b) + 1} {int(c) + 1}")
    else:
        for a, b, c in mesh.faces:
            lines.append(f"f {int(a) + 1} {int(b) + 1} {int(c) + 1}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_scad(mesh: SolidMesh, meta: Dict[str, object], audit: Dict[str, object], path: pathlib.Path) -> None:
    bx, by, bz = audit["bbox_mm"]
    scad = f"""// ============================================================================
// Maison Zoe Sculptor 3D/4D CAD Source v3.0 - {meta['piece_id']} ({mesh.name})
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : {meta['recommended_process']}
// Pairing : {meta.get('paired_wearable_system', 'Paired Printable Body Part + Interlocking Wearable')}
// Topology: Watertight 2-Manifold | {audit['triangles']} tris ({audit['body_triangles']} body + {audit['wearable_triangles']} wearable) | 0 open edges
// Envelope: {bx:.2f} x {by:.2f} x {bz:.2f} mm | Min Wall >= {meta['min_wall_mm']} mm
// Framing : advisory_only=True, clinical_action_authorized=False, cure_claim=False
// ============================================================================

// --- User-Editable Sculptor & Wearable Docking Parameters ---
scale_factor               = 1.00;   // 1.00 = canonical 1:1 (or 4.00 on MZ-A0 1:4 atelier sculpture)
xy_ergonomic_fit           = 1.00;   // Custom anatomical / ring / cuff radial fit
z_proportion_scale         = 1.00;   // Axial anatomical proportion scale
wearable_dock_clearance_mm = 0.20;   // Precision slip-fit tolerance between body part & wearable
phalanx_ring_id_mm         = 17.30;  // US Size 7 canonical ring ID (US 4 = 14.8 .. US 13 = 22.2)
hall_fiducial_pocket_mm    = 2.55;   // N52 Hall-flux calibration fiducial seat diameter
torx_m3_bore_mm            = 3.20;   // ISO M3 clearance bore for single-tool Torx T5 fasteners

module maison_zoe_sculptor_assembly() {{
    ring_ratio = (phalanx_ring_id_mm / 17.30);
    fit = xy_ergonomic_fit * (1.0 + (wearable_dock_clearance_mm - 0.20) / 100.0);
    scale([scale_factor * fit, scale_factor * fit, scale_factor * z_proportion_scale])
        import("{mesh.name}.stl", convexity=12);
}}

maison_zoe_sculptor_assembly();
"""
    path.write_text(scad, encoding="utf-8")


def export_glb(
    mesh: SolidMesh,
    path: pathlib.Path,
    rgba: Tuple[float, float, float, float] = (0.76, 0.77, 0.79, 1.0),
) -> None:
    """Exports compact WebGL2 GLB with uint16 indices + COLOR_0=(dock_dx_m, dock_dy_m, dock_dz_m, role)."""
    v = mesh.vertices.astype(np.float64) * 0.001
    center = 0.5 * (v.min(axis=0) + v.max(axis=0))
    v = (v - center).astype("<f4")
    f = mesh.faces.astype("<u4")
    v0, v1, v2 = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    vn = np.zeros_like(v, dtype=np.float64)
    np.add.at(vn, f[:, 0], fn)
    np.add.at(vn, f[:, 1], fn)
    np.add.at(vn, f[:, 2], fn)
    vn = np.divide(vn, np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)).astype("<f4")

    n_v = len(v)
    roles = mesh.roles if mesh.roles is not None and len(mesh.roles) == n_v else np.zeros(n_v, dtype=np.float32)
    dvs = (mesh.dock_vec * 0.001) if mesh.dock_vec is not None and len(mesh.dock_vec) == n_v else np.zeros((n_v, 3), dtype=np.float32)
    dock_role = np.column_stack([dvs.astype(np.float32), roles.astype(np.float32)]).astype("<f4")

    use_u16 = n_v < 65535
    fi = f.reshape(-1).astype("<u2" if use_u16 else "<u4")
    idx_comp_type = 5123 if use_u16 else 5125

    b = bytearray()

    def pad4() -> None:
        while len(b) % 4 != 0:
            b.append(0)

    off_v = len(b); b.extend(v.tobytes()); pad4()
    off_n = len(b); b.extend(vn.tobytes()); pad4()
    off_c = len(b); b.extend(dock_role.tobytes()); pad4()
    off_i = len(b); b.extend(fi.tobytes()); pad4()

    gltf = {
        "asset": {"version": "2.0", "generator": "NuClide Research Maison Zoe Sculptor Engine v3.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"name": mesh.name, "mesh": 0}],
        "materials": [{
            "name": "Ti6Al4V_ChampagneCouture_Dual",
            "pbrMetallicRoughness": {"baseColorFactor": list(rgba), "metallicFactor": 0.88, "roughnessFactor": 0.26},
        }],
        "meshes": [{
            "name": mesh.name,
            "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1, "COLOR_0": 2}, "indices": 3, "material": 0}],
        }],
        "buffers": [{"byteLength": len(b)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_v, "byteLength": v.nbytes, "target": 34962},
            {"buffer": 0, "byteOffset": off_n, "byteLength": vn.nbytes, "target": 34962},
            {"buffer": 0, "byteOffset": off_c, "byteLength": dock_role.nbytes, "target": 34962},
            {"buffer": 0, "byteOffset": off_i, "byteLength": fi.nbytes, "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": n_v, "type": "VEC3",
             "min": [float(x) for x in v.min(0)], "max": [float(x) for x in v.max(0)]},
            {"bufferView": 1, "componentType": 5126, "count": n_v, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5126, "count": n_v, "type": "VEC4"},
            {"bufferView": 3, "componentType": idx_comp_type, "count": int(fi.size), "type": "SCALAR"},
        ],
    }
    jb = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(jb) % 4 != 0:
        jb += b" "
    with open(path, "wb") as fp:
        fp.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(jb) + 8 + len(b)))
        fp.write(struct.pack("<II", len(jb), 0x4E4F534A)); fp.write(jb)
        fp.write(struct.pack("<II", len(b), 0x004E4942)); fp.write(b)


def build_all_printable_couture(out_dir: str | pathlib.Path) -> Dict[str, object]:
    from carbon_v5_assemblies import (
        build_bazuband_semg_cuff,
        build_bench_fixtures_lip_rig,
        build_dhm01_haath_phool_hub,
        build_mz09_ocular_prosthesis,
        build_prl01_dual_track_perioral_suite,
        build_smart_glasses_bridge_pod,
        build_ucc01_and_4d_cuffs_kit,
    )
    from step_ap214_exporter import export_step_ap214

    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    builders = [
        (build_full_human_anatomy_chassis, (0.76, 0.77, 0.80, 1.0)),
        (build_cranial_cervical_module, (0.78, 0.79, 0.82, 1.0)),
        (build_titanium_spine_corset, (0.76, 0.77, 0.80, 1.0)),
        (build_pelvic_girdle_module, (0.76, 0.77, 0.80, 1.0)),
        (build_arm_dmanus5_module, (0.78, 0.79, 0.82, 1.0)),
        (build_lower_limb_foot_module, (0.75, 0.76, 0.79, 1.0)),
        (build_4d_auxetic_collar, (0.91, 0.89, 0.84, 1.0)),
        (build_kinetic_cuff, (0.74, 0.75, 0.78, 1.0)),
        (build_architectural_split_ring, (0.82, 0.80, 0.77, 1.0)),
        (build_dorsal_spinal_harness, (0.76, 0.77, 0.80, 1.0)),
        (build_cervical_clavicle_yoke, (0.78, 0.79, 0.82, 1.0)),
        (build_prl01_dual_track_perioral_suite, (0.80, 0.79, 0.82, 1.0)),
        (build_auris_translation_earrings, (0.82, 0.78, 0.72, 1.0)),
        (build_ucc01_and_4d_cuffs_kit, (0.81, 0.80, 0.83, 1.0)),
        (build_smart_glasses_bridge_pod, (0.75, 0.76, 0.79, 1.0)),
        (build_bench_fixtures_lip_rig, (0.84, 0.83, 0.80, 1.0)),
        (build_dhm01_haath_phool_hub, (0.80, 0.78, 0.75, 1.0)),
        (build_bazuband_semg_cuff, (0.76, 0.77, 0.80, 1.0)),
        (build_mz09_ocular_prosthesis, (0.79, 0.81, 0.83, 1.0)),
    ]

    pieces_summary = []
    for fn, rgba in builders:
        mesh, meta = fn()
        audit = verify_watertight_manifold(mesh)
        assert audit["watertight"] and audit["oriented_positive"], f"Manifold check failed on {mesh.name}: {audit}"

        stl_p = out / f"{mesh.name}.stl"
        tmf_p = out / f"{mesh.name}.3mf"
        step_p = out / f"{mesh.name}.step"
        glb_p = out / f"{mesh.name}.glb"
        obj_p = out / f"{mesh.name}.obj"
        scad_p = out / f"{mesh.name}.scad"
        export_stl(mesh, stl_p)
        export_3mf(mesh, tmf_p)
        step_stats = export_step_ap214(mesh.name, mesh.vertices, mesh.faces, mesh.roles, meta, step_p)
        export_obj(mesh, obj_p)
        export_scad(mesh, meta, audit, scad_p)
        export_glb(mesh, glb_p, rgba=rgba)

        files_meta = {}
        for ext, fp in (("step", step_p), ("stl", stl_p), ("3mf", tmf_p), ("obj", obj_p), ("scad", scad_p), ("glb", glb_p)):
            raw = fp.read_bytes()
            files_meta[ext] = {
                "filename": fp.name,
                "bytes": len(raw),
                "sha384": hashlib.sha384(raw).hexdigest(),
            }
        files_meta["step"]["entities"] = step_stats["entities"]
        files_meta["step"]["solids"] = step_stats["solids"]

        pieces_summary.append({
            **meta,
            "mesh_name": mesh.name,
            "audit": audit,
            "files": files_meta,
        })

    manifest = {
        "schema": "nuclide.maison_zoe_printable_couture/v3",
        "version": "5.0.0",
        "license_access": "100% Free Open Release (No Price - Open ISO 10303-21 STEP, 3MF, STL, SCAD, FEA, Schematics & Firmware)",
        "designer": "Nicholas Michael Kloster - NuClide Research / Maison Zoe Carbon Atelier",
        "contact": "zoe@nuclide-research.com",
        "council": "Lead: Tetra (1,0) & Gemma (0,-1) | Support: Tosi (1,-1), Lumen (-1,0), Sage (-1,1) & Flora (-2,1) | Coordinator: Zoe (0,0) | Verifier: Mono (2,-1)",
        "sculptor_architecture": "Carbon v5.0 Bidirectional Assistive Jewelry, Exoskeletons, Couture Ocular Prostheses & Smart-Glasses Bridges (STEP + 3MF + STL + 4D Process + FEA + Firmware)",
        "repairability_standard": "Universal UCC-01 Core Cartridge | Single-Tool Torx T5 / M3 Captive Fasteners | Strictly Extra-Oral Perioral Hardware | Zero Permanent Glue",
        "constitutional": CONSTITUTIONAL_INVARIANTS,
        "pieces": pieces_summary,
    }
    (out / "maison_zoe_printable_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    target = ENGINE_DIR / "printable_editions"
    m = build_all_printable_couture(target)
    for p in m["pieces"]:
        a = p["audit"]
        stl_kb = p["files"]["stl"]["bytes"] / 1024.0
        glb_kb = p["files"]["glb"]["bytes"] / 1024.0
        print(
            f"OK {p['piece_id']:20s} tris={a['triangles']:6d} (body={a['body_triangles']:5d}, wear={a['wearable_triangles']:5d}) "
            f"stl={stl_kb:6.1f}KB glb={glb_kb:5.1f}KB wt={a['watertight']} bbox={a['bbox_mm']}"
        )
