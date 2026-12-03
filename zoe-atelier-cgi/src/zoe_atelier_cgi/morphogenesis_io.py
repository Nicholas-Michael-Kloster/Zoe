"""Read-only loader for zoe-morphogenesis artifacts plus reusable 3D manifold mesh utilities."""

from __future__ import annotations

import json
import struct
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from .constants import (
    DEFAULT_MORPHOGENESIS_DIR,
    DOROTHY_MNI152_FALLBACK,
    UPSTREAM_CONTRACT_ID,
    MorphogenesisInputBundle,
)

CANONICAL_LINK_NAMES: tuple[str, ...] = (
    "cranial_sensor_bay",
    "tensegrity_core_struts",
    "tensegrity_cables",
    "auxetic_4d_thorax_shell",
    "compliant_spine_flexures",
    "soft_gripper_limbs",
    "acoustic_resonator_44",
)


def compute_face_normals_and_areas(vertices_mm: np.ndarray, faces: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Compute per-triangle unit normals and areas for (N, 3) vertices and (M, 3) faces."""
    verts = np.asarray(vertices_mm, dtype=np.float64)
    tris = np.asarray(faces, dtype=np.int64)
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    cross = np.cross(v1 - v0, v2 - v0)
    dbl_area = np.linalg.norm(cross, axis=1)
    areas = 0.5 * dbl_area
    normals = np.zeros_like(cross)
    valid = dbl_area > 1e-12
    normals[valid] = cross[valid] / dbl_area[valid, None]
    normals[~valid] = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    return normals, areas


def compute_vertex_normals(vertices_mm: np.ndarray, faces: np.ndarray) -> np.ndarray:
    """Compute area-weighted unit vertex normals for (N, 3) vertices and (M, 3) faces."""
    verts = np.asarray(vertices_mm, dtype=np.float64)
    tris = np.asarray(faces, dtype=np.int64)
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    face_cross = np.cross(v1 - v0, v2 - v0)

    v_normals = np.zeros_like(verts, dtype=np.float64)
    np.add.at(v_normals, tris[:, 0], face_cross)
    np.add.at(v_normals, tris[:, 1], face_cross)
    np.add.at(v_normals, tris[:, 2], face_cross)

    norms = np.linalg.norm(v_normals, axis=1)
    valid = norms > 1e-12
    v_normals[valid] /= norms[valid, None]
    v_normals[~valid] = np.array([0.0, 0.0, 1.0], dtype=np.float64)
    return v_normals


def compute_signed_volume_mm3(vertices_mm: np.ndarray, faces: np.ndarray) -> float:
    """Compute signed tetrahedral volume (mm^3) of a closed oriented triangle mesh."""
    verts = np.asarray(vertices_mm, dtype=np.float64)
    tris = np.asarray(faces, dtype=np.int64)
    v0 = verts[tris[:, 0]]
    v1 = verts[tris[:, 1]]
    v2 = verts[tris[:, 2]]
    return float(np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2))) / 6.0)


def compute_surface_area_mm2(vertices_mm: np.ndarray, faces: np.ndarray) -> float:
    """Compute total surface area (mm^2) of a triangle mesh."""
    _, areas = compute_face_normals_and_areas(vertices_mm, faces)
    return float(np.sum(areas))


def is_watertight_manifold(vertices_mm: np.ndarray, faces: np.ndarray, min_area_mm2: float = 1e-10) -> bool:
    """Check whether (vertices_mm, faces) is a closed oriented 2-manifold with positive signed volume."""
    verts = np.asarray(vertices_mm, dtype=np.float64)
    tris = np.asarray(faces, dtype=np.int64)
    if verts.ndim != 2 or verts.shape[1] != 3 or verts.shape[0] < 4:
        return False
    if tris.ndim != 2 or tris.shape[1] != 3 or tris.shape[0] < 4:
        return False
    if not np.all(np.isfinite(verts)):
        return False
    if np.any(tris < 0) or np.any(tris >= verts.shape[0]):
        return False
    if np.any(tris[:, 0] == tris[:, 1]) or np.any(tris[:, 1] == tris[:, 2]) or np.any(tris[:, 2] == tris[:, 0]):
        return False

    _, areas = compute_face_normals_and_areas(verts, tris)
    if np.any(areas <= min_area_mm2):
        return False

    e01 = np.stack([tris[:, 0], tris[:, 1]], axis=1)
    e12 = np.stack([tris[:, 1], tris[:, 2]], axis=1)
    e20 = np.stack([tris[:, 2], tris[:, 0]], axis=1)
    directed = np.concatenate([e01, e12, e20], axis=0)

    directed_counts = Counter((int(u), int(v)) for u, v in directed)
    if any(count != 1 for count in directed_counts.values()):
        return False
    if not all((v, u) in directed_counts for (u, v) in directed_counts):
        return False

    return compute_signed_volume_mm3(verts, tris) > 0.0


def split_mesh_by_x_sign(
    vertices_mm: np.ndarray,
    faces: np.ndarray,
) -> tuple[tuple[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]:
    """Split a bilaterally symmetric mesh into independent left (x < 0) and right (x > 0) components."""
    verts = np.asarray(vertices_mm, dtype=np.float64)
    tris = np.asarray(faces, dtype=np.int64)

    left_mask = verts[:, 0] < 0.0
    right_mask = verts[:, 0] > 0.0

    f_left_mask = np.all(left_mask[tris], axis=1)
    f_right_mask = np.all(right_mask[tris], axis=1)

    if int(np.sum(f_left_mask)) + int(np.sum(f_right_mask)) != len(tris):
        raise ValueError("Some faces straddle x == 0 and cannot be cleanly split by X sign")

    def _compact(v_mask: np.ndarray, f_mask: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        v_indices = np.where(v_mask)[0]
        if len(v_indices) == 0 or int(np.sum(f_mask)) == 0:
            raise ValueError("Empty half-mesh after splitting by X sign")
        remap = np.full(len(verts), -1, dtype=np.int64)
        remap[v_indices] = np.arange(len(v_indices), dtype=np.int64)
        sub_verts = verts[v_indices].copy()
        sub_faces = remap[tris[f_mask]].copy()
        return sub_verts, sub_faces

    return _compact(left_mask, f_left_mask), _compact(right_mask, f_right_mask)


def _deduplicate_soup(raw_tris: np.ndarray, dedup_decimals: int = 5) -> tuple[np.ndarray, np.ndarray]:
    flat = raw_tris.reshape(-1, 3).astype(np.float64)
    rounded = np.round(flat, dedup_decimals)
    unique_pts, inverse = np.unique(rounded, axis=0, return_inverse=True)
    faces = inverse.reshape(-1, 3).astype(np.int64)
    non_deg = (
        (faces[:, 0] != faces[:, 1])
        & (faces[:, 1] != faces[:, 2])
        & (faces[:, 2] != faces[:, 0])
    )
    faces = faces[non_deg]
    return unique_pts.astype(np.float64), faces.astype(np.int64)


def load_binary_stl(path: Path, dedup_decimals: int = 5) -> tuple[np.ndarray, np.ndarray]:
    """Load a binary (or ASCII fallback) STL file and deduplicate shared vertices to 1e-5 mm."""
    raw = path.read_bytes()
    if len(raw) >= 84:
        tri_count = struct.unpack("<I", raw[80:84])[0]
        expected_len = 84 + tri_count * 50
        if expected_len == len(raw) and tri_count > 0:
            rec_dtype = np.dtype([("normal", "<f4", 3), ("verts", "<f4", (3, 3)), ("attr", "<u2")])
            records = np.frombuffer(raw[84:expected_len], dtype=rec_dtype)
            return _deduplicate_soup(records["verts"], dedup_decimals=dedup_decimals)

    text = raw.decode("utf-8", errors="ignore")
    if text.lstrip().startswith("solid"):
        pts: list[list[float]] = []
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("vertex "):
                parts = stripped.split()
                if len(parts) == 4:
                    pts.append([float(parts[1]), float(parts[2]), float(parts[3])])
        if pts and len(pts) % 3 == 0:
            arr = np.asarray(pts, dtype=np.float64).reshape(-1, 3, 3)
            return _deduplicate_soup(arr, dedup_decimals=dedup_decimals)

    raise ValueError(f"Unrecognized or corrupt STL file: {path}")


def build_ellipsoid_mesh(
    center_mm: tuple[float, float, float] | np.ndarray,
    radii_mm: tuple[float, float, float] | np.ndarray,
    n_lat: int = 14,
    n_lon: int = 20,
) -> tuple[np.ndarray, np.ndarray]:
    """Build a closed watertight outward-oriented UV ellipsoid mesh."""
    c = np.asarray(center_mm, dtype=np.float64)
    r = np.asarray(radii_mm, dtype=np.float64)
    if n_lat < 4 or n_lon < 6:
        raise ValueError("n_lat >= 4 and n_lon >= 6 required for closed ellipsoid")

    verts: list[np.ndarray] = [c + np.array([0.0, 0.0, -r[2]])]
    for i in range(1, n_lat):
        phi = -0.5 * np.pi + np.pi * (i / n_lat)
        cp, sp = np.cos(phi), np.sin(phi)
        for j in range(n_lon):
            theta = 2.0 * np.pi * (j / n_lon)
            verts.append(c + np.array([r[0] * cp * np.cos(theta), r[1] * cp * np.sin(theta), r[2] * sp]))
    verts.append(c + np.array([0.0, 0.0, r[2]]))

    south_idx = 0
    north_idx = len(verts) - 1
    faces: list[list[int]] = []

    for j in range(n_lon):
        jn = (j + 1) % n_lon
        faces.append([south_idx, 1 + jn, 1 + j])

    for i in range(n_lat - 2):
        row0 = 1 + i * n_lon
        row1 = 1 + (i + 1) * n_lon
        for j in range(n_lon):
            jn = (j + 1) % n_lon
            faces.append([row0 + j, row0 + jn, row1 + jn])
            faces.append([row0 + j, row1 + jn, row1 + j])

    top_row = 1 + (n_lat - 2) * n_lon
    for j in range(n_lon):
        jn = (j + 1) % n_lon
        faces.append([north_idx, top_row + j, top_row + jn])

    return np.asarray(verts, dtype=np.float64), np.asarray(faces, dtype=np.int64)


def build_swept_tube_mesh(
    centerline_mm: np.ndarray,
    rx_mm: np.ndarray | float,
    ry_mm: np.ndarray | float,
    n_theta: int = 16,
    cap_extension_mm: float = 0.5,
) -> tuple[np.ndarray, np.ndarray]:
    """Build a closed watertight swept-ellipsoid tube along centerline_mm using parallel transport."""
    pts = np.asarray(centerline_mm, dtype=np.float64)
    k = len(pts)
    if pts.ndim != 2 or pts.shape[1] != 3 or k < 2:
        raise ValueError("centerline_mm must have shape (K>=2, 3)")
    if n_theta < 6:
        raise ValueError("n_theta must be >= 6")

    rx = np.full(k, float(rx_mm), dtype=np.float64) if np.ndim(rx_mm) == 0 else np.asarray(rx_mm, dtype=np.float64)
    ry = np.full(k, float(ry_mm), dtype=np.float64) if np.ndim(ry_mm) == 0 else np.asarray(ry_mm, dtype=np.float64)
    if rx.shape != (k,) or ry.shape != (k,):
        raise ValueError("rx_mm and ry_mm must match centerline station count")

    tangents = np.zeros_like(pts)
    for i in range(k):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == k - 1:
            t = pts[-1] - pts[-2]
        else:
            t = pts[i + 1] - pts[i - 1]
        norm = float(np.linalg.norm(t))
        tangents[i] = t / norm if norm > 1e-12 else np.array([0.0, 0.0, 1.0])

    # Parallel transport frame (N, B, T) with N x B = T
    t0 = tangents[0]
    ref = np.array([0.0, 1.0, 0.0]) if abs(t0[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
    n_vec = np.cross(ref, t0)
    n_vec /= np.linalg.norm(n_vec)
    b_vec = np.cross(t0, n_vec)
    b_vec /= np.linalg.norm(b_vec)

    normals = np.zeros_like(pts)
    binormals = np.zeros_like(pts)
    normals[0] = n_vec
    binormals[0] = b_vec

    for i in range(1, k):
        t_prev = tangents[i - 1]
        t_curr = tangents[i]
        axis = np.cross(t_prev, t_curr)
        sin_a = float(np.linalg.norm(axis))
        cos_a = float(np.clip(np.dot(t_prev, t_curr), -1.0, 1.0))
        if sin_a > 1e-10:
            u = axis / sin_a
            # Rodrigues rotation of n_vec around u
            n_vec = (
                n_vec * cos_a
                + np.cross(u, n_vec) * sin_a
                + u * np.dot(u, n_vec) * (1.0 - cos_a)
            )
        # Re-orthonormalize
        n_vec = n_vec - np.dot(n_vec, t_curr) * t_curr
        n_norm = float(np.linalg.norm(n_vec))
        if n_norm < 1e-10:
            ref2 = np.array([0.0, 1.0, 0.0]) if abs(t_curr[1]) < 0.85 else np.array([1.0, 0.0, 0.0])
            n_vec = np.cross(ref2, t_curr)
            n_norm = float(np.linalg.norm(n_vec))
        n_vec /= n_norm
        b_vec = np.cross(t_curr, n_vec)
        b_vec /= np.linalg.norm(b_vec)
        normals[i] = n_vec
        binormals[i] = b_vec

    thetas = np.linspace(0.0, 2.0 * np.pi, n_theta, endpoint=False)
    cos_t = np.cos(thetas)
    sin_t = np.sin(thetas)

    verts: list[np.ndarray] = [pts[0] - cap_extension_mm * tangents[0]]
    for i in range(k):
        ring = pts[i][None, :] + (rx[i] * cos_t)[:, None] * normals[i][None, :] + (ry[i] * sin_t)[:, None] * binormals[i][None, :]
        verts.extend(ring)
    verts.append(pts[-1] + cap_extension_mm * tangents[-1])

    start_pole = 0
    end_pole = len(verts) - 1
    faces: list[list[int]] = []

    for j in range(n_theta):
        jn = (j + 1) % n_theta
        faces.append([start_pole, 1 + jn, 1 + j])

    for i in range(k - 1):
        r0 = 1 + i * n_theta
        r1 = 1 + (i + 1) * n_theta
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            faces.append([r0 + j, r0 + jn, r1 + jn])
            faces.append([r0 + j, r1 + jn, r1 + j])

    last_ring = 1 + (k - 1) * n_theta
    for j in range(n_theta):
        jn = (j + 1) % n_theta
        faces.append([end_pole, last_ring + j, last_ring + jn])

    return np.asarray(verts, dtype=np.float64), np.asarray(faces, dtype=np.int64)


def _parse_vec(text: str | None, default: tuple[float, ...]) -> list[float]:
    if not text:
        return list(default)
    return [float(tok) for tok in text.strip().split()]


def parse_urdf_file(urdf_path: Path) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Parse links and joints from zoe_body.urdf read-only."""
    root = ET.fromstring(urdf_path.read_text(encoding="utf-8"))
    links: dict[str, dict[str, Any]] = {}
    for link_el in root.findall("link"):
        name = link_el.attrib["name"]
        inertial = link_el.find("inertial")
        origin = inertial.find("origin") if inertial is not None else None
        mass_el = inertial.find("mass") if inertial is not None else None
        inertia_el = inertial.find("inertia") if inertial is not None else None
        visual = link_el.find("visual")
        mesh_el = visual.find("geometry/mesh") if visual is not None else None
        mat_el = visual.find("material") if visual is not None else None

        links[name] = {
            "name": name,
            "mass_kg": float(mass_el.attrib["value"]) if mass_el is not None else 0.0,
            "com_m": _parse_vec(origin.attrib.get("xyz") if origin is not None else None, (0.0, 0.0, 0.0)),
            "inertia_diag": [
                float(inertia_el.attrib.get("ixx", 0.0)) if inertia_el is not None else 0.0,
                float(inertia_el.attrib.get("iyy", 0.0)) if inertia_el is not None else 0.0,
                float(inertia_el.attrib.get("izz", 0.0)) if inertia_el is not None else 0.0,
            ],
            "stl_filename": mesh_el.attrib["filename"] if mesh_el is not None else f"meshes/link_{name}.stl",
            "material": mat_el.attrib.get("name", "rigid_chassis") if mat_el is not None else "rigid_chassis",
        }

    joints: dict[str, dict[str, Any]] = {}
    for joint_el in root.findall("joint"):
        name = joint_el.attrib["name"]
        parent_el = joint_el.find("parent")
        child_el = joint_el.find("child")
        origin_el = joint_el.find("origin")
        axis_el = joint_el.find("axis")
        limit_el = joint_el.find("limit")
        joints[name] = {
            "name": name,
            "joint_type": joint_el.attrib.get("type", "fixed"),
            "parent": parent_el.attrib["link"] if parent_el is not None else "",
            "child": child_el.attrib["link"] if child_el is not None else "",
            "origin_xyz_m": _parse_vec(origin_el.attrib.get("xyz") if origin_el is not None else None, (0.0, 0.0, 0.0)),
            "axis": _parse_vec(axis_el.attrib.get("xyz") if axis_el is not None else None, (0.0, 0.0, 1.0)),
            "lower_rad": float(limit_el.attrib.get("lower", 0.0)) if limit_el is not None else 0.0,
            "upper_rad": float(limit_el.attrib.get("upper", 0.0)) if limit_el is not None else 0.0,
        }

    return links, joints


def parse_mujoco_file(mjcf_path: Path) -> dict[str, dict[str, Any]]:
    """Parse hinge joints from zoe_body_mujoco.xml read-only."""
    root = ET.fromstring(mjcf_path.read_text(encoding="utf-8"))
    joints: dict[str, dict[str, Any]] = {}
    for joint_el in root.findall(".//joint"):
        name = joint_el.attrib["name"]
        joints[name] = {
            "name": name,
            "axis": _parse_vec(joint_el.attrib.get("axis"), (0.0, 0.0, 1.0)),
            "range_rad": _parse_vec(joint_el.attrib.get("range"), (0.0, 0.0)),
            "stiffness": float(joint_el.attrib.get("stiffness", 0.0)),
            "damping": float(joint_el.attrib.get("damping", 0.0)),
        }
    return joints


def _build_deterministic_fallback_bundle(source_dir: Path) -> MorphogenesisInputBundle:
    """Create a deterministic watertight fallback bundle matching zoe-morphogenesis/v1 specifications."""
    urdf_links: dict[str, dict[str, Any]] = {
        "cranial_sensor_bay": {
            "name": "cranial_sensor_bay",
            "mass_kg": 0.311401,
            "com_m": [0.0, -0.000424, 0.115],
            "inertia_diag": [3.77051355e-4, 3.13960936e-4, 2.97614291e-4],
            "stl_filename": "meshes/link_cranial_sensor_bay.stl",
            "material": "rigid_chassis",
        },
        "tensegrity_core_struts": {
            "name": "tensegrity_core_struts",
            "mass_kg": 0.022344,
            "com_m": [0.0, 0.0, 0.0],
            "inertia_diag": [8.83469937e-5, 8.83469937e-5, 8.83469937e-5],
            "stl_filename": "meshes/link_tensegrity_core_struts.stl",
            "material": "rigid_chassis",
        },
        "tensegrity_cables": {
            "name": "tensegrity_cables",
            "mass_kg": 0.006097,
            "com_m": [0.0, 0.0, 0.0],
            "inertia_diag": [2.29775586e-5, 2.29775586e-5, 2.29775586e-5],
            "stl_filename": "meshes/link_tensegrity_cables.stl",
            "material": "soft_actuator_tendon",
        },
        "auxetic_4d_thorax_shell": {
            "name": "auxetic_4d_thorax_shell",
            "mass_kg": 0.208580,
            "com_m": [0.0, 0.0, 0.0],
            "inertia_diag": [7.57181632e-4, 7.57181632e-4, 1.07105881e-3],
            "stl_filename": "meshes/link_auxetic_4d_thorax_shell.stl",
            "material": "auxetic_4d_lattice",
        },
        "compliant_spine_flexures": {
            "name": "compliant_spine_flexures",
            "mass_kg": 0.019505,
            "com_m": [0.0, 0.004554, -0.002],
            "inertia_diag": [2.04843275e-5, 1.91818551e-5, 1.81934122e-6],
            "stl_filename": "meshes/link_compliant_spine_flexures.stl",
            "material": "compliant_flexure",
        },
        "soft_gripper_limbs": {
            "name": "soft_gripper_limbs",
            "mass_kg": 0.014171,
            "com_m": [0.0, 0.012354, 0.009298],
            "inertia_diag": [2.41427026e-6, 1.61801342e-4, 1.61452064e-4],
            "stl_filename": "meshes/link_soft_gripper_limbs.stl",
            "material": "soft_actuator_tendon",
        },
        "acoustic_resonator_44": {
            "name": "acoustic_resonator_44",
            "mass_kg": 0.013250,
            "com_m": [0.0, 0.0, 0.064],
            "inertia_diag": [6.47217745e-6, 6.47217745e-6, 1.26619003e-5],
            "stl_filename": "meshes/link_acoustic_resonator_44.stl",
            "material": "auxetic_4d_lattice",
        },
    }

    urdf_joints: dict[str, dict[str, Any]] = {
        "thorax_to_struts": {
            "name": "thorax_to_struts",
            "joint_type": "fixed",
            "parent": "auxetic_4d_thorax_shell",
            "child": "tensegrity_core_struts",
            "origin_xyz_m": [0.0, 0.0, 0.0],
            "axis": [0.0, 0.0, 1.0],
            "lower_rad": 0.0,
            "upper_rad": 0.0,
        },
        "thorax_to_cables": {
            "name": "thorax_to_cables",
            "joint_type": "fixed",
            "parent": "auxetic_4d_thorax_shell",
            "child": "tensegrity_cables",
            "origin_xyz_m": [0.0, 0.0, 0.0],
            "axis": [0.0, 0.0, 1.0],
            "lower_rad": 0.0,
            "upper_rad": 0.0,
        },
        "thorax_to_spine": {
            "name": "thorax_to_spine",
            "joint_type": "revolute",
            "parent": "auxetic_4d_thorax_shell",
            "child": "compliant_spine_flexures",
            "origin_xyz_m": [0.0, 0.0, 0.0],
            "axis": [1.0, 0.0, 0.0],
            "lower_rad": -0.785398,
            "upper_rad": 0.785398,
        },
        "spine_to_resonator": {
            "name": "spine_to_resonator",
            "joint_type": "revolute",
            "parent": "compliant_spine_flexures",
            "child": "acoustic_resonator_44",
            "origin_xyz_m": [0.0, 0.0, 0.0],
            "axis": [0.0, 1.0, 0.0],
            "lower_rad": -0.785398,
            "upper_rad": 0.785398,
        },
        "resonator_to_cranial": {
            "name": "resonator_to_cranial",
            "joint_type": "revolute",
            "parent": "acoustic_resonator_44",
            "child": "cranial_sensor_bay",
            "origin_xyz_m": [0.0, 0.0, 0.0],
            "axis": [0.0, 0.0, 1.0],
            "lower_rad": -0.785398,
            "upper_rad": 0.785398,
        },
        "thorax_to_limbs": {
            "name": "thorax_to_limbs",
            "joint_type": "revolute",
            "parent": "auxetic_4d_thorax_shell",
            "child": "soft_gripper_limbs",
            "origin_xyz_m": [0.0, 0.0, 0.0],
            "axis": [0.0, 1.0, 0.0],
            "lower_rad": -0.785398,
            "upper_rad": 0.785398,
        },
    }

    mujoco_joints: dict[str, dict[str, Any]] = {
        "spine_pitch": {"name": "spine_pitch", "axis": [1.0, 0.0, 0.0], "range_rad": [-0.75, 0.75], "stiffness": 4.5, "damping": 0.35},
        "spine_roll": {"name": "spine_roll", "axis": [0.0, 1.0, 0.0], "range_rad": [-0.60, 0.60], "stiffness": 4.5, "damping": 0.35},
        "neck_pitch": {"name": "neck_pitch", "axis": [1.0, 0.0, 0.0], "range_rad": [-0.55, 0.55], "stiffness": 3.2, "damping": 0.25},
        "cranial_yaw": {"name": "cranial_yaw", "axis": [0.0, 0.0, 1.0], "range_rad": [-0.95, 0.95], "stiffness": 2.8, "damping": 0.20},
        "limb_curl": {"name": "limb_curl", "axis": [0.0, 1.0, 0.0], "range_rad": [-0.85, 0.85], "stiffness": 1.8, "damping": 0.22},
    }

    limb_l = build_swept_tube_mesh(
        np.array([[-63.0, 0.0, 24.0], [-98.0, 8.0, 10.0], [-134.0, 22.0, -3.0]]),
        rx_mm=7.5,
        ry_mm=6.5,
    )
    limb_r = build_swept_tube_mesh(
        np.array([[63.0, 0.0, 24.0], [98.0, 8.0, 10.0], [134.0, 22.0, -3.0]]),
        rx_mm=7.5,
        ry_mm=6.5,
    )
    limbs_v = np.concatenate([limb_l[0], limb_r[0]], axis=0)
    limbs_f = np.concatenate([limb_l[1], limb_r[1] + len(limb_l[0])], axis=0)

    link_meshes_mm: dict[str, tuple[np.ndarray, np.ndarray]] = {
        "cranial_sensor_bay": build_ellipsoid_mesh((0.0, 0.0, 115.0), (38.36, 46.5, 35.96)),
        "tensegrity_core_struts": build_ellipsoid_mesh((0.0, 0.0, 0.0), (54.0, 44.0, 52.0)),
        "tensegrity_cables": build_ellipsoid_mesh((0.0, 0.0, 0.0), (56.0, 46.0, 54.0)),
        "auxetic_4d_thorax_shell": build_ellipsoid_mesh((0.0, 0.0, 0.0), (74.0, 60.0, 50.0)),
        "compliant_spine_flexures": build_swept_tube_mesh(
            np.array([[0.0, 0.0, -52.0], [0.0, 6.0, 0.0], [0.0, 2.0, 52.0]]),
            rx_mm=5.0,
            ry_mm=8.0,
        ),
        "soft_gripper_limbs": (limbs_v, limbs_f),
        "acoustic_resonator_44": build_ellipsoid_mesh((0.0, 0.0, 64.0), (34.0, 34.0, 5.5)),
    }

    stage3_metrics = {
        "all_parts_watertight": True,
        "auxetic_poisson_nu_eff": -0.44102703623725714,
        "part_count": 7,
        "stimulus_activation_phi": 0.7385,
        "total_mass_kg": 0.595348,
    }

    return MorphogenesisInputBundle(
        source_dir=source_dir,
        upstream_contract_id=UPSTREAM_CONTRACT_ID,
        dorothy_envelope=dict(DOROTHY_MNI152_FALLBACK),
        stage3_metrics=stage3_metrics,
        urdf_links=urdf_links,
        urdf_joints=urdf_joints,
        mujoco_joints=mujoco_joints,
        link_meshes_mm=link_meshes_mm,
        split_limb_meshes_mm={"soft_gripper_limb_L": limb_l, "soft_gripper_limb_R": limb_r},
        source_mode="deterministic_fallback",
        upstream_report_sha256="",
    )


def load_morphogenesis_bundle(source_dir: Path | str | None = None) -> MorphogenesisInputBundle:
    """Load zoe-morphogenesis CAD/kinematic artifacts read-only, or deterministic fallback if missing."""
    root = Path(source_dir) if source_dir is not None else DEFAULT_MORPHOGENESIS_DIR
    urdf_path = root / "artifacts" / "zoe_body.urdf"
    mjcf_path = root / "artifacts" / "zoe_body_mujoco.xml"
    report_path = root / "evidence" / "morphogenesis-report.json"
    meshes_dir = root / "artifacts" / "meshes"

    required_stls = {name: meshes_dir / f"link_{name}.stl" for name in CANONICAL_LINK_NAMES}
    if not (
        urdf_path.is_file()
        and mjcf_path.is_file()
        and report_path.is_file()
        and all(p.is_file() for p in required_stls.values())
    ):
        return _build_deterministic_fallback_bundle(root)

    report = json.loads(report_path.read_text(encoding="utf-8"))
    urdf_links, urdf_joints = parse_urdf_file(urdf_path)
    mujoco_joints = parse_mujoco_file(mjcf_path)

    link_meshes_mm: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for link_name, stl_path in required_stls.items():
        verts, faces = load_binary_stl(stl_path, dedup_decimals=5)
        link_meshes_mm[link_name] = (verts, faces)

    limb_v, limb_f = link_meshes_mm["soft_gripper_limbs"]
    limb_l, limb_r = split_mesh_by_x_sign(limb_v, limb_f)

    return MorphogenesisInputBundle(
        source_dir=root,
        upstream_contract_id=str(report.get("contract_id", UPSTREAM_CONTRACT_ID)),
        dorothy_envelope=dict(report.get("dorothy_envelope", DOROTHY_MNI152_FALLBACK)),
        stage3_metrics=dict(report.get("stage3_metrics", {})),
        urdf_links=urdf_links,
        urdf_joints=urdf_joints,
        mujoco_joints=mujoco_joints,
        link_meshes_mm=link_meshes_mm,
        split_limb_meshes_mm={"soft_gripper_limb_L": limb_l, "soft_gripper_limb_R": limb_r},
        source_mode="morphogenesis_disk_artifacts",
        upstream_report_sha256=str(report.get("provenance", {}).get("sha256", "")),
    )
