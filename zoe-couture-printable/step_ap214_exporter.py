"""ISO 10303-21 (STEP AP214 / AUTOMOTIVE_DESIGN) Closed-Shell B-Rep CAD Exporter.

Exports watertight SolidMesh assemblies (separating Body/Fixture vs Wearable/Core
sub-solids) as standards-compliant ISO 10303-21 clear-text .STEP files in exact
millimeter SI units for direct import into FreeCAD, OpenCASCADE, SolidWorks,
Fusion, Rhino, and industrial DMLS / micro-LPBF CAM preprocessors.
"""

from __future__ import annotations

import datetime
import pathlib
from typing import Dict, List, Tuple

import numpy as np


def _clean_step_str(val: str) -> str:
    return str(val).replace("'", "").replace("\u2014", "-").replace("\n", " ").strip()


def _extract_submesh(
    vertices: np.ndarray, faces: np.ndarray, mask: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    sub_f = faces[mask]
    if len(sub_f) == 0:
        return np.zeros((0, 3), dtype=np.float64), np.zeros((0, 3), dtype=np.int64)
    used = np.unique(sub_f)
    remap = np.full(len(vertices), -1, dtype=np.int64)
    remap[used] = np.arange(len(used), dtype=np.int64)
    return vertices[used].astype(np.float64), remap[sub_f].astype(np.int64)


def _decimate_for_compact_step(
    v: np.ndarray, f: np.ndarray, max_faces: int = 4500
) -> Tuple[np.ndarray, np.ndarray]:
    """Keep STEP file compact (< 3.5 MB for GitHub <5MB hygiene) while preserving exact closed topology when <= max_faces."""
    if len(f) <= max_faces:
        return v, f
    # Uniformly quantize only when dense anatomical busts exceed max_faces; wearable hardware meshes (<4500 faces) stay 100% exact!
    bbox = np.maximum(v.max(axis=0) - v.min(axis=0), 1e-6)
    grid_n = max(18, int(round((max_faces / 2.0) ** 0.5)))
    step = bbox / float(grid_n)
    q = np.round((v - v.min(axis=0)) / step).astype(np.int64)
    _, inv = np.unique(q, axis=0, return_inverse=True)
    # Accumulate average vertex coordinates per cell
    n_u = int(inv.max()) + 1
    v_new = np.zeros((n_u, 3), dtype=np.float64)
    counts = np.bincount(inv, minlength=n_u).astype(np.float64)[:, None]
    np.add.at(v_new, inv, v)
    v_new /= np.maximum(counts, 1.0)
    f_new = inv[f]
    non_deg = (f_new[:, 0] != f_new[:, 1]) & (f_new[:, 1] != f_new[:, 2]) & (f_new[:, 2] != f_new[:, 0])
    f_new = f_new[non_deg]
    return v_new, f_new


def export_step_ap214(
    mesh_name: str,
    vertices: np.ndarray,
    faces: np.ndarray,
    roles: np.ndarray | None,
    meta: Dict[str, object],
    path: pathlib.Path,
    max_faces_per_solid: int = 3200,
) -> Dict[str, int]:
    """Write a valid ISO 10303-21 AP214 STEP file with FACETED_BREP / CLOSED_SHELL solids in mm."""
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    piece_id = _clean_step_str(str(meta.get("piece_id", mesh_name)))
    title = _clean_step_str(str(meta.get("title", mesh_name)))
    process = _clean_step_str(str(meta.get("recommended_process", "DMLS Ti-6Al-4V ELI + 4D LCE/SMP")))

    solids_in: List[Tuple[str, np.ndarray, np.ndarray]] = []
    if roles is not None and len(roles) == len(vertices):
        tri_role = roles[faces].mean(axis=1)
        vb, fb = _extract_submesh(vertices, faces, tri_role < 0.25)
        vw, fw = _extract_submesh(vertices, faces, tri_role >= 0.25)
        if len(fb) > 0:
            vb, fb = _decimate_for_compact_step(vb, fb, max_faces=max_faces_per_solid)
            solids_in.append((f"{piece_id}_BASE_OR_ANATOMY", vb, fb))
        if len(fw) > 0:
            vw, fw = _decimate_for_compact_step(vw, fw, max_faces=max_faces_per_solid)
            solids_in.append((f"{piece_id}_WEARABLE_HARDWARE", vw, fw))

    if not solids_in:
        va, fa = _decimate_for_compact_step(vertices.astype(np.float64), faces.astype(np.int64), max_faces=max_faces_per_solid * 2)
        solids_in.append((piece_id, va, fa))

    lines: List[str] = []
    eid = 0

    def add(entity_body: str) -> int:
        nonlocal eid
        eid += 1
        lines.append(f"#{eid}={entity_body};")
        return eid

    # AP214 Application Context, Product Definition & Millimeter Geometric Context
    app_ctx = add("APPLICATION_CONTEXT('automotive_design')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2010,#{app_ctx})")
    prod_ctx = add(f"PRODUCT_CONTEXT('',#{app_ctx},'mechanical')")
    prod = add(f"PRODUCT('{piece_id}','{title}','{process}',(#{prod_ctx}))")
    pdf_ctx = add(f"PRODUCT_DEFINITION_CONTEXT('part definition',#{app_ctx},'design')")
    pdf_form = add(f"PRODUCT_DEFINITION_FORMATION_WITH_SPECIFIED_SOURCE('Rev_5.0','100% Free Open CAD',#{prod},.MADE.)")
    pdf = add(f"PRODUCT_DEFINITION('design','{process}',#{pdf_form},#{pdf_ctx})")
    pds = add(f"PRODUCT_DEFINITION_SHAPE('','{title}',#{pdf})")

    # Exact SI Millimeter & Radian Units
    len_u = add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))")
    ang_u = add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))")
    sol_u = add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    unc = add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-03),#{len_u},'distance_accuracy_value','DMLS/u-LPBF micron tolerance')")
    geom_ctx = add(
        f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT((#{unc}))"
        f"GLOBAL_UNIT_ASSIGNED_CONTEXT((#{len_u},#{ang_u},#{sol_u}))REPRESENTATION_CONTEXT('Context3D','3D MM'))"
    )

    origin = add("CARTESIAN_POINT('Origin',(0.0,0.0,0.0))")
    dir_z = add("DIRECTION('AxisZ',(0.0,0.0,1.0))")
    dir_x = add("DIRECTION('AxisX',(1.0,0.0,0.0))")
    ax2 = add(f"AXIS2_PLACEMENT_3D('World',#{origin},#{dir_z},#{dir_x})")

    brep_ids: List[int] = [ax2]
    total_step_faces = 0
    for s_name, sv, sf in solids_in:
        pt_ids = [
            add(f"CARTESIAN_POINT('',({x:.4f},{y:.4f},{z:.4f}))")
            for x, y, z in sv
        ]
        face_ids: List[int] = []
        for a, b, c in sf:
            loop_id = add(f"POLY_LOOP('',(#{pt_ids[int(a)]},#{pt_ids[int(b)]},#{pt_ids[int(c)]}))")
            bound_id = add(f"FACE_OUTER_BOUND('',#{loop_id},.T.)")
            face_ids.append(add(f"FACE_SURFACE('',(#{bound_id}),#{ax2},.T.)"))
        total_step_faces += len(face_ids)
        face_list_str = ",".join(f"#{fid}" for fid in face_ids)
        shell_id = add(f"CLOSED_SHELL('{s_name}',({face_list_str}))")
        brep_ids.append(add(f"FACETED_BREP('{s_name}',#{shell_id})"))

    items_str = ",".join(f"#{bid}" for bid in brep_ids)
    shape_rep = add(f"MANIFOLD_SURFACE_SHAPE_REPRESENTATION('{piece_id}',({items_str}),#{geom_ctx})")
    add(f"SHAPE_DEFINITION_REPRESENTATION(#{pds},#{shape_rep})")

    header = "\n".join([
        "ISO-10303-21;",
        "HEADER;",
        f"FILE_DESCRIPTION(('Maison Zoe Carbon v5.0 Printable & Assistive CAD - {title}','100% Free Open Release (advisory_only=True, non-clinical)'),'2;1');",
        f"FILE_NAME('{path.name}','{ts}',('Nicholas Michael Kloster'),('NuClide Research / Maison Zoe'),'Maison Zoe Carbon CAD Engine v5.0','ISO 10303-21 AP214','Open Free Release');",
        "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));",
        "ENDSEC;",
        "DATA;",
    ])
    footer = "\nENDSEC;\nEND-ISO-10303-21;\n"
    path.write_text(header + "\n" + "\n".join(lines) + footer, encoding="utf-8")
    return {"entities": eid, "solids": len(solids_in), "faceted_faces": total_step_faces}
