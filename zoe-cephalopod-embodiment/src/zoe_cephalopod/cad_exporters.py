"""Open CAD, glTF 2.0, URDF, MuJoCo MJCF, and Blender studio exporters for Zoe."""

from __future__ import annotations

import ast
import json
import math
import struct
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from .body_blueprint import BodyAssembly, MeshPart, _compute_vertex_normals
from .constants import (
    BODY_DOF_LIMITS,
    BODY_DOF_SPEC,
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    MATERIAL_ZONES,
)


def _write_single_binary_stl(path: Path, header_label: str, parts: list[MeshPart]) -> Path:
    total_tris = sum(int(p.faces.shape[0]) for p in parts)
    raw_header = header_label.encode("ascii", errors="replace")[:80]
    if raw_header.lower().startswith(b"solid"):
        raw_header = b"zoe-" + raw_header
    header = raw_header.ljust(80, b"\x00")[:80]

    rec_dtype = np.dtype(
        [("n", "<f4", 3), ("v0", "<f4", 3), ("v1", "<f4", 3), ("v2", "<f4", 3), ("attr", "<u2")]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<I", total_tris))
        for part in parts:
            v = np.asarray(part.vertices, dtype=np.float32)
            n = np.asarray(part.normals, dtype=np.float32)
            f = np.asarray(part.faces, dtype=np.int64)
            rec = np.zeros((f.shape[0],), dtype=rec_dtype)
            rec["n"] = n
            rec["v0"] = v[f[:, 0]]
            rec["v1"] = v[f[:, 1]]
            rec["v2"] = v[f[:, 2]]
            handle.write(rec.tobytes())
    return path


def export_sculpture_stl(assembly: BodyAssembly, path: str | Path) -> dict[str, Any]:
    """Export unified seamless continuous body sculpture STL in Z-up millimeters."""
    out_path = Path(path)
    _write_single_binary_stl(
        out_path,
        f"{CONTRACT_ID} sculpture stage={assembly.params.stage} unit=mm",
        [assembly.sculpture_mesh],
    )
    return {
        "sculpture_stl": str(out_path),
        "triangle_count": int(assembly.sculpture_mesh.faces.shape[0]),
        "vertex_count": int(assembly.sculpture_mesh.vertices.shape[0]),
        "unit": "mm",
        "frame": "Z-up",
    }


def export_binary_stl(
    assembly: BodyAssembly,
    path: str | Path,
    per_part_dir: str | Path | None = None,
    sculpture_path: str | Path | None = None,
) -> dict[str, Any]:
    """Export IEEE-754 binary .stl in Z-up mm (combined, per-link, and optional sculpture)."""
    out_path = Path(path)
    _write_single_binary_stl(
        out_path,
        f"{CONTRACT_ID} stage={assembly.params.stage} unit=mm",
        assembly.parts,
    )

    part_paths: dict[str, str] = {}
    if per_part_dir is not None:
        mesh_dir = Path(per_part_dir)
        mesh_dir.mkdir(parents=True, exist_ok=True)
        for part in assembly.parts:
            link_path = mesh_dir / f"link_{part.name}.stl"
            _write_single_binary_stl(
                link_path,
                f"{CONTRACT_ID} part={part.name} unit=mm",
                [part],
            )
            part_paths[part.name] = str(link_path)

    sc_info: dict[str, Any] = {}
    if sculpture_path is not None:
        sc_info = export_sculpture_stl(assembly, sculpture_path)

    return {
        "combined_stl": str(out_path),
        "triangle_count": sum(int(p.faces.shape[0]) for p in assembly.parts),
        "per_part_stls": part_paths,
        "unit": "mm",
        "frame": "Z-up",
        **sc_info,
    }


def _ensure_link_stls(assembly: BodyAssembly, mesh_dir: Path) -> dict[str, str]:
    mesh_dir.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    for part in assembly.parts:
        link_name = f"link_{part.name}.stl"
        if not (mesh_dir / link_name).is_file():
            _write_single_binary_stl(
                mesh_dir / link_name,
                f"{CONTRACT_ID} part={part.name} unit=mm",
                [part],
            )
        mapping[part.name] = link_name
    return mapping


def _zup_mm_to_yup_m(pts: np.ndarray) -> np.ndarray:
    """Rigid det=+1 rotation + mm->m scaling: (x, y, z)_Zup -> (0.001*x, 0.001*z, -0.001*y)_Yup."""
    arr = np.asarray(pts, dtype=np.float64)
    out = np.empty_like(arr, dtype=np.float32)
    out[:, 0] = (0.001 * arr[:, 0]).astype(np.float32)
    out[:, 1] = (0.001 * arr[:, 2]).astype(np.float32)
    out[:, 2] = (-0.001 * arr[:, 1]).astype(np.float32)
    return out


def _zup_dir_to_yup_dir(dirs: np.ndarray) -> np.ndarray:
    """Apply exact same det=+1 orthogonal rotation to unit vectors (x, y, z) -> (x, z, -y)."""
    arr = np.asarray(dirs, dtype=np.float64)
    out = np.empty_like(arr, dtype=np.float32)
    out[:, 0] = arr[:, 0].astype(np.float32)
    out[:, 1] = arr[:, 2].astype(np.float32)
    out[:, 2] = (-arr[:, 1]).astype(np.float32)
    return out


def export_glb(assembly: BodyAssembly, path: str | Path) -> dict[str, Any]:
    """Export binary glTF 2.0 (.glb) in right-handed Y-up meters with PBR + emissive accents."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bin_chunks: list[bytes] = []
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    materials: list[dict[str, Any]] = []
    meshes: list[dict[str, Any]] = []
    nodes: list[dict[str, Any]] = []
    byte_offset = 0

    def append_bin(raw: bytes, target: int) -> int:
        nonlocal byte_offset
        pad = (4 - (len(raw) % 4)) % 4
        padded = raw + (b"\x00" * pad)
        bv_idx = len(buffer_views)
        buffer_views.append(
            {
                "buffer": 0,
                "byteOffset": byte_offset,
                "byteLength": len(raw),
                "target": target,
            }
        )
        bin_chunks.append(padded)
        byte_offset += len(padded)
        return bv_idx

    export_parts = [assembly.sculpture_mesh, *assembly.parts]
    for idx, part in enumerate(export_parts):
        v_yup = np.ascontiguousarray(_zup_mm_to_yup_m(part.vertices), dtype=np.float32)
        v_norms_zup = _compute_vertex_normals(part.vertices, part.faces)
        n_yup = np.ascontiguousarray(_zup_dir_to_yup_dir(v_norms_zup), dtype=np.float32)
        f_idx = np.ascontiguousarray(part.faces.reshape(-1), dtype=np.uint32)

        bv_v = append_bin(v_yup.tobytes(), 34962)
        bv_n = append_bin(n_yup.tobytes(), 34962)
        bv_i = append_bin(f_idx.tobytes(), 34963)

        acc_v = len(accessors)
        accessors.append(
            {
                "bufferView": bv_v,
                "componentType": 5126,
                "count": int(v_yup.shape[0]),
                "type": "VEC3",
                "min": [float(x) for x in v_yup.min(axis=0)],
                "max": [float(x) for x in v_yup.max(axis=0)],
            }
        )
        acc_n = len(accessors)
        accessors.append(
            {
                "bufferView": bv_n,
                "componentType": 5126,
                "count": int(n_yup.shape[0]),
                "type": "VEC3",
            }
        )
        acc_i = len(accessors)
        accessors.append(
            {
                "bufferView": bv_i,
                "componentType": 5125,
                "count": int(f_idx.shape[0]),
                "type": "SCALAR",
            }
        )

        zinfo = MATERIAL_ZONES[part.material_zone]
        mat: dict[str, Any] = {
            "name": f"{part.name}_Mat",
            "pbrMetallicRoughness": {
                "baseColorFactor": list(zinfo["rgba"]),
                "metallicFactor": float(zinfo["metallic"]),
                "roughnessFactor": float(zinfo["roughness"]),
            },
            "emissiveFactor": list(zinfo["emissive"]),
            "doubleSided": True,
        }
        materials.append(mat)
        meshes.append(
            {
                "name": part.name,
                "primitives": [
                    {
                        "attributes": {"POSITION": acc_v, "NORMAL": acc_n},
                        "indices": acc_i,
                        "material": idx,
                    }
                ],
            }
        )
        nodes.append({"name": part.name, "mesh": idx})

    bin_blob = b"".join(bin_chunks)
    gltf = {
        "asset": {
            "version": "2.0",
            "generator": f"Zoe Cephalopod Embodiment ({CONTRACT_ID}) - Creative Intelligence",
        },
        "scene": 0,
        "scenes": [{"name": "Zoe_Cephalopod_Body", "nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "buffers": [{"byteLength": len(bin_blob)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    json_pad = (4 - (len(json_bytes) % 4)) % 4
    json_bytes += b" " * json_pad

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_blob)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    chunk0 = struct.pack("<II", len(json_bytes), 0x4E4F534A) + json_bytes
    chunk1 = struct.pack("<II", len(bin_blob), 0x004E4942) + bin_blob
    out_path.write_bytes(header + chunk0 + chunk1)

    return {
        "glb": str(out_path),
        "unit": "m",
        "frame": "Y-up",
        "node_count": len(nodes),
        "material_count": len(materials),
        "bytes": out_path.stat().st_size,
    }


def export_obj(assembly: BodyAssembly, path: str | Path) -> dict[str, Any]:
    """Export Wavefront .obj + .mtl in Z-up millimeters."""
    obj_path = Path(path)
    obj_path.parent.mkdir(parents=True, exist_ok=True)
    mtl_path = obj_path.with_suffix(".mtl")

    mtl_lines = [
        f"# Zoe Cephalopod Embodiment ({CONTRACT_ID}) Material Library",
        "# Creative Intelligence non-clinical computational research",
        "",
    ]
    for zone_name, zinfo in MATERIAL_ZONES.items():
        r, g, b, a = zinfo["rgba"]
        er, eg, eb = zinfo["emissive"]
        mtl_lines.extend(
            [
                f"newmtl {zone_name}",
                f"Ka {r * 0.2:.4f} {g * 0.2:.4f} {b * 0.2:.4f}",
                f"Kd {r:.4f} {g:.4f} {b:.4f}",
                f"Ke {er:.4f} {eg:.4f} {eb:.4f}",
                "Ks 0.2800 0.2800 0.2800",
                "Ns 72.0000",
                f"d {a:.4f}",
                "illum 2",
                "",
            ]
        )
    mtl_path.write_text("\n".join(mtl_lines), encoding="utf-8")

    obj_lines = [
        f"# Zoe Cephalopod Embodiment ({CONTRACT_ID}) Wavefront OBJ (unit: mm, Z-up)",
        f"mtllib {mtl_path.name}",
        "",
    ]
    v_offset = 1
    n_offset = 1
    for part in assembly.parts:
        obj_lines.append(f"o {part.name}")
        obj_lines.append(f"usemtl {part.material_zone}")
        for vx, vy, vz in part.vertices:
            obj_lines.append(f"v {vx:.5f} {vy:.5f} {vz:.5f}")
        for nx, ny, nz in part.normals:
            obj_lines.append(f"vn {nx:.5f} {ny:.5f} {nz:.5f}")
        for f_idx, (i0, i1, i2) in enumerate(part.faces):
            vn = n_offset + f_idx
            obj_lines.append(f"f {v_offset + int(i0)}//{vn} {v_offset + int(i1)}//{vn} {v_offset + int(i2)}//{vn}")
        obj_lines.append("")
        v_offset += int(part.vertices.shape[0])
        n_offset += int(part.faces.shape[0])

    obj_path.write_text("\n".join(obj_lines), encoding="utf-8")
    return {
        "obj": str(obj_path),
        "mtl": str(mtl_path),
        "unit": "mm",
        "frame": "Z-up",
        "parts": len(assembly.parts),
    }


def export_3mf(assembly: BodyAssembly, path: str | Path) -> dict[str, Any]:
    """Export multi-material 3MF OPC ZIP package in millimeter units and validate XML."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        '  <Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        '  <Default Extension="model" '
        'ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        "</Types>\n"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        '  <Relationship Target="/3D/3dmodel.model" Id="rel0" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n'
        "</Relationships>\n"
    )

    zone_names = list(MATERIAL_ZONES.keys())
    zone_index = {name: idx for idx, name in enumerate(zone_names)}

    model_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<model unit="millimeter" xml:lang="en-US" '
        'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">',
        '  <metadata name="Title">Zoe Cephalopod 4D Embodiment</metadata>',
        f'  <metadata name="Application">{CONTRACT_ID} (Creative Intelligence)</metadata>',
        f'  <metadata name="AdvisoryOnly">{CONSTITUTIONAL_FLAGS["advisory_only"]}</metadata>',
        "  <resources>",
        '    <basematerials id="1">',
    ]
    for zname in zone_names:
        model_lines.append(f'      <base name="{zname}" displaycolor="{MATERIAL_ZONES[zname]["color_hex"]}"/>')
    model_lines.append("    </basematerials>")

    build_items: list[str] = []
    for part_idx, part in enumerate(assembly.parts, start=2):
        pindex = zone_index[part.material_zone]
        model_lines.append(
            f'    <object id="{part_idx}" name="{part.name}" type="model" pid="1" pindex="{pindex}">'
        )
        model_lines.append("      <mesh>")
        model_lines.append("        <vertices>")
        for vx, vy, vz in part.vertices:
            model_lines.append(f'          <vertex x="{vx:.4f}" y="{vy:.4f}" z="{vz:.4f}"/>')
        model_lines.append("        </vertices>")
        model_lines.append("        <triangles>")
        for v1, v2, v3 in part.faces:
            model_lines.append(f'          <triangle v1="{int(v1)}" v2="{int(v2)}" v3="{int(v3)}"/>')
        model_lines.append("        </triangles>")
        model_lines.append("      </mesh>")
        model_lines.append("    </object>")
        build_items.append(f'    <item objectid="{part_idx}"/>')

    model_lines.append("  </resources>")
    model_lines.append("  <build>")
    model_lines.extend(build_items)
    model_lines.append("  </build>")
    model_lines.append("</model>")
    model_xml = "\n".join(model_lines) + "\n"

    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for entry_name, payload in (
            ("[Content_Types].xml", content_types_xml.encode("utf-8")),
            ("_rels/.rels", rels_xml.encode("utf-8")),
            ("3D/3dmodel.model", model_xml.encode("utf-8")),
        ):
            zi = zipfile.ZipInfo(entry_name, date_time=(2026, 1, 1, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(zi, payload)

    with zipfile.ZipFile(out_path, "r") as zf:
        names = set(zf.namelist())
        required = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
        if not required.issubset(names):
            raise ValueError(f"3MF archive missing entries: {required - names}")
        for entry in required:
            ET.fromstring(zf.read(entry).decode("utf-8"))

    return {
        "3mf": str(out_path),
        "unit": "millimeter",
        "object_count": len(assembly.parts),
        "material_count": len(zone_names),
    }


def export_openscad(assembly: BodyAssembly, path: str | Path) -> dict[str, Any]:
    """Export balanced-delimiter parametric OpenSCAD .scad source in millimeters."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    p = assembly.params
    s_g = p.growth_scale()
    phi = p.stimulus_activation()
    theta_deg = math.degrees(assembly.metrics["auxetic_theta_rad"])
    span = assembly.dorothy_envelope["span_mm"]
    t_rad = assembly.tensegrity_state.radius_mm

    scad = f"""// Zoe Cephalopod Embodiment ({CONTRACT_ID}) - Parametric 4D CAD Source (unit: mm, Z-up)
// Constitutional Notice: advisory_only=True, clinical_action_authorized=False, Creative Intelligence research

$fn = 40;

// --- 4D Morphogenetic & Stimulus Controls ---
stage = {p.stage};
stage_t = {p.stage_t:.6f};
growth_scale = {s_g:.6f};
stim_thermal = {p.stimulus_thermal:.6f};
stim_photonic = {p.stimulus_photonic:.6f};
stim_hydration = {p.stimulus_hydration:.6f};
stim_phi = {phi:.6f};
auxetic_theta_deg = {theta_deg:.6f};
tensegrity_radius_mm = {t_rad:.6f};
cranial_scale = {p.cranial_scale:.6f};
mni152_span_mm = [{span[0]:.3f}, {span[1]:.3f}, {span[2]:.3f}];

module sculpted_profile_section(rx, ry, mod_amp) {{
    polygon(points = [
        for (k = [0 : 35])
            let(a = k * 10, rmod = 1.0 + mod_amp * cos(6 * a))
                [rx * rmod * cos(a), ry * rmod * sin(a)]
    ]);
}}

module auxetic_reentrant_cell(l_mm = 12.0 * growth_scale, h_ratio = 1.6, theta_deg = auxetic_theta_deg, depth_mm = 4.0) {{
    w = l_mm * cos(theta_deg);
    h = l_mm * h_ratio;
    dip = l_mm * sin(theta_deg);
    linear_extrude(height = depth_mm, center = true)
        difference() {{
            polygon(points = [
                [-w, -0.5 * h], [0, -0.5 * h - dip], [w, -0.5 * h],
                [w, 0.5 * h], [0, 0.5 * h + dip], [-w, 0.5 * h]
            ]);
            offset(r = -1.5)
                polygon(points = [
                    [-w, -0.5 * h], [0, -0.5 * h - dip], [w, -0.5 * h],
                    [w, 0.5 * h], [0, 0.5 * h + dip], [-w, 0.5 * h]
                ]);
        }}
}}

module tensegrity_icosa_core(r_mm = tensegrity_radius_mm, strut_r = 2.6 * growth_scale) {{
    s_mm = 0.5 * r_mm;
    translate([0, 0, 1190.0 * growth_scale]) {{
        for (sz = [-s_mm, s_mm])
            translate([0, 0, sz]) rotate([0, 90, 0])
                cylinder(h = 2 * r_mm, r1 = strut_r, r2 = strut_r * 0.85, center = true);
        for (sx = [-s_mm, s_mm])
            translate([sx, 0, 0]) rotate([90, 0, 0])
                cylinder(h = 2 * r_mm, r1 = strut_r, r2 = strut_r * 0.85, center = true);
        for (sy = [-s_mm, s_mm])
            translate([0, sy, 0])
                cylinder(h = 2 * r_mm, r1 = strut_r, r2 = strut_r * 0.85, center = true);
    }}
}}

module axial_sculpted_trunk() {{
    // Continuous multi-station PCHIP-inspired anatomical hull (pelvis -> waist -> thorax -> neck -> cranium)
    stations = [
        [790, 76, 56], [855, 158, 104], [995, 114, 82], [1190, 148, 106],
        [1335, 178, 92], [1370, 68, 60], [1465, 58, 56], [1575, 70, 90], [1675, 24, 26]
    ];
    for (i = [0 : len(stations) - 2]) {{
        z0 = stations[i][0] * growth_scale;
        z1 = stations[i + 1][0] * growth_scale;
        rx0 = stations[i][1] * growth_scale;
        ry0 = stations[i][2] * growth_scale;
        rx1 = stations[i + 1][1] * growth_scale;
        ry1 = stations[i + 1][2] * growth_scale;
        hull() {{
            translate([0, 0, z0])
                linear_extrude(height = 1.0)
                    sculpted_profile_section(rx0, ry0, 0.04 * (1 + stim_phi));
            translate([0, 0, z1])
                linear_extrude(height = 1.0)
                    sculpted_profile_section(rx1, ry1, 0.04 * (1 + stim_phi));
        }}
    }}
}}

module zoe_cephalopod_4d_assembly() {{
    color("#F43F5E") axial_sculpted_trunk();
    color("#94A3B8") tensegrity_icosa_core();
    color("#18B8BF")
    for (k = [0 : 11]) {{
        rotate([0, 0, k * 30])
            translate([150.0 * growth_scale, 0, 1190.0 * growth_scale])
                rotate([90, 0, 90])
                    auxetic_reentrant_cell();
    }}
}}

zoe_cephalopod_4d_assembly();
"""
    if scad.count("{") != scad.count("}") or scad.count("(") != scad.count(")"):
        raise ValueError("Generated OpenSCAD script has unbalanced delimiters")
    out_path.write_text(scad, encoding="utf-8")
    return {"scad": str(out_path), "unit": "mm", "bytes": out_path.stat().st_size}


def export_dxf_flexure_pattern(assembly: BodyAssembly, path: str | Path) -> dict[str, Any]:
    """Export valid ASCII R12 (AC1009) .dxf flat-foldable re-entrant auxetic e-skin sheet."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    s_g = assembly.params.growth_scale()
    theta_rad = float(assembly.metrics["auxetic_theta_rad"])

    rib_l = 12.0 * s_g
    rib_h = 1.6 * rib_l
    dx = rib_l * math.cos(theta_rad)
    dip = rib_l * math.sin(theta_rad)

    entities: list[str] = []

    def add_line(layer: str, x0: float, y0: float, x1: float, y1: float) -> None:
        entities.extend(
            [
                "0", "LINE", "8", layer,
                "10", f"{x0:.4f}", "20", f"{y0:.4f}", "30", "0.0",
                "11", f"{x1:.4f}", "21", f"{y1:.4f}", "31", "0.0",
            ]
        )

    cols, rows = 5, 4
    pitch_x = 2.0 * dx + 4.0 * s_g
    pitch_y = rib_h + 2.0 * dip + 14.0 * s_g
    for r in range(rows):
        for c in range(cols):
            cx = (c - 0.5 * (cols - 1)) * pitch_x
            cy = (r - 0.5 * (rows - 1)) * pitch_y
            pts = [
                (cx - dx, cy - 0.5 * rib_h),
                (cx, cy - 0.5 * rib_h - dip),
                (cx + dx, cy - 0.5 * rib_h),
                (cx + dx, cy + 0.5 * rib_h),
                (cx, cy + 0.5 * rib_h + dip),
                (cx - dx, cy + 0.5 * rib_h),
            ]
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                add_line("CUT_AUXETIC", x0, y0, x1, y1)
            add_line("FOLD_FLEXURE", cx - 0.8 * dx, cy, cx + 0.8 * dx, cy)

    half_w = 0.5 * cols * pitch_x + 8.0
    half_h = 0.5 * rows * pitch_y + 8.0
    sheet = [(-half_w, -half_h), (half_w, -half_h), (half_w, half_h), (-half_w, half_h)]
    for i in range(4):
        add_line("CUT_OUTLINE", sheet[i][0], sheet[i][1], sheet[(i + 1) % 4][0], sheet[(i + 1) % 4][1])

    dxf_lines = [
        "0", "SECTION", "2", "HEADER", "9", "$ACADVER", "1", "AC1009", "9", "$INSUNITS", "70", "4", "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", "3",
        "0", "LAYER", "2", "CUT_AUXETIC", "70", "0", "62", "1", "6", "CONTINUOUS",
        "0", "LAYER", "2", "FOLD_FLEXURE", "70", "0", "62", "4", "6", "CONTINUOUS",
        "0", "LAYER", "2", "CUT_OUTLINE", "70", "0", "62", "7", "6", "CONTINUOUS",
        "0", "ENDTAB", "0", "ENDSEC",
        "0", "SECTION", "2", "ENTITIES", *entities, "0", "ENDSEC", "0", "EOF", "",
    ]
    out_path.write_text("\n".join(dxf_lines), encoding="utf-8")
    return {
        "dxf": str(out_path),
        "acad_version": "AC1009",
        "unit": "mm",
        "cell_count": cols * rows,
        "line_count": len(entities) // 16,
    }


def _part_si_inertial(part: MeshPart, stats: dict[str, Any]) -> tuple[float, tuple[float, float, float]]:
    density = float(MATERIAL_ZONES[part.material_zone]["density_kg_m3"])
    vol_mm3 = max(float(stats["signed_volume_mm3"]), 1.0)
    mass_kg = max(vol_mm3 * 1e-9 * density, 1e-4)
    pts_m = part.vertices * 0.001
    centered = pts_m - pts_m.mean(axis=0, keepdims=True)
    var_xyz = np.mean(centered**2, axis=0)
    ixx = max(float(mass_kg * (var_xyz[1] + var_xyz[2])), 1e-8)
    iyy = max(float(mass_kg * (var_xyz[0] + var_xyz[2])), 1e-8)
    izz = max(float(mass_kg * (var_xyz[0] + var_xyz[1])), 1e-8)
    return mass_kg, (ixx, iyy, izz)


def _pivots_m(assembly: BodyAssembly) -> dict[str, tuple[float, float, float]]:
    return {
        k: (v[0] * 0.001, v[1] * 0.001, v[2] * 0.001)
        for k, v in assembly.joint_pivots_mm.items()
    }


def _diff3(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def export_urdf(
    assembly: BodyAssembly,
    mesh_dir_rel: str,
    path: str | Path,
) -> dict[str, Any]:
    """Export ROS URDF XML in Z-up meters with all 26 DOFs and 10 named sensor frames."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mesh_dir = out_path.parent / mesh_dir_rel
    stl_map = _ensure_link_stls(assembly, mesh_dir)
    rel_prefix = mesh_dir_rel.rstrip("/")
    piv = _pivots_m(assembly)
    sock_m = {k: (v[0] * 0.001, v[1] * 0.001, v[2] * 0.001) for k, v in assembly.sensor_sockets_mm.items()}

    # Frame origin (meters) for each mesh link so visual meshes align cleanly at q=0 while pivoting at true joint
    link_pivot: dict[str, tuple[float, float, float]] = {
        "pelvis_thorax_mantle": (0.0, 0.0, 0.0),
        "tensegrity_internal_core": (0.0, 0.0, 0.0),
        "lumbar_spine_flexure": piv["lumbar"],
        "neck_binaural_collar": piv["neck"],
        "cranial_sensor_vault": piv["neck"],
        "optic_lumen_L": piv["optic_L"],
        "optic_lumen_R": piv["optic_R"],
        "upper_arm_L": piv["shoulder_L"],
        "forearm_L": piv["elbow_L"],
        "hand_eskin_L": piv["wrist_L"],
        "upper_arm_R": piv["shoulder_R"],
        "forearm_R": piv["elbow_R"],
        "hand_eskin_R": piv["wrist_R"],
        "thigh_L": piv["hip_L"],
        "shin_L": piv["knee_L"],
        "foot_eskin_L": piv["ankle_L"],
        "thigh_R": piv["hip_R"],
        "shin_R": piv["knee_R"],
        "foot_eskin_R": piv["ankle_R"],
    }

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<robot name="zoe_cephalopod_body">',
    ]
    for zname, zinfo in MATERIAL_ZONES.items():
        r, g, b, a = zinfo["rgba"]
        lines.append(f'  <material name="{zname}">')
        lines.append(f'    <color rgba="{r:.3f} {g:.3f} {b:.3f} {a:.3f}"/>')
        lines.append("  </material>")

    for part in assembly.parts:
        stats = assembly.metrics["per_part"][part.name]
        mass_kg, (ixx, iyy, izz) = _part_si_inertial(part, stats)
        com_m = part.vertices.mean(axis=0) * 0.001
        pv = link_pivot[part.name]
        com_loc = (com_m[0] - pv[0], com_m[1] - pv[1], com_m[2] - pv[2])
        mesh_off = (-pv[0], -pv[1], -pv[2])
        mesh_file = f"{rel_prefix}/{stl_map[part.name]}" if rel_prefix else stl_map[part.name]
        lines.extend(
            [
                f'  <link name="{part.name}">',
                "    <inertial>",
                f'      <origin xyz="{com_loc[0]:.6f} {com_loc[1]:.6f} {com_loc[2]:.6f}" rpy="0 0 0"/>',
                f'      <mass value="{mass_kg:.6f}"/>',
                f'      <inertia ixx="{ixx:.8e}" ixy="0.0" ixz="0.0" iyy="{iyy:.8e}" iyz="0.0" izz="{izz:.8e}"/>',
                "    </inertial>",
                "    <visual>",
                f'      <origin xyz="{mesh_off[0]:.6f} {mesh_off[1]:.6f} {mesh_off[2]:.6f}" rpy="0 0 0"/>',
                "      <geometry>",
                f'        <mesh filename="{mesh_file}" scale="0.001 0.001 0.001"/>',
                "      </geometry>",
                f'      <material name="{part.material_zone}"/>',
                "    </visual>",
                "    <collision>",
                f'      <origin xyz="{mesh_off[0]:.6f} {mesh_off[1]:.6f} {mesh_off[2]:.6f}" rpy="0 0 0"/>',
                "      <geometry>",
                f'        <mesh filename="{mesh_file}" scale="0.001 0.001 0.001"/>',
                "      </geometry>",
                "    </collision>",
                "  </link>",
            ]
        )

    # Compound gimbal coupler links (for multi-axis joints) + 10 sensor frame links
    gimbal_links = [
        "lumbar_pitch_gimbal",
        "thoracic_pitch_gimbal",
        "thoracic_mantle_upper",
        "neck_pitch_gimbal",
        "optic_L_pan_gimbal",
        "optic_R_pan_gimbal",
        "shoulder_L_pitch_gimbal",
        "shoulder_L_roll_gimbal",
        "shoulder_R_pitch_gimbal",
        "shoulder_R_roll_gimbal",
    ]
    sensor_frame_links = [
        "optic_L_frame",
        "optic_R_frame",
        "imu_6dof_frame",
        "binaural_L_frame",
        "binaural_R_frame",
        "voc_bay_frame",
        "eskin_palm_L_frame",
        "eskin_palm_R_frame",
        "eskin_sole_L_frame",
        "eskin_sole_R_frame",
    ]
    for aux_link in (*gimbal_links, *sensor_frame_links):
        lines.extend(
            [
                f'  <link name="{aux_link}">',
                "    <inertial>",
                '      <origin xyz="0 0 0" rpy="0 0 0"/>',
                '      <mass value="0.005000"/>',
                '      <inertia ixx="1.0e-6" ixy="0.0" ixz="0.0" iyy="1.0e-6" iyz="0.0" izz="1.0e-6"/>',
                "    </inertial>",
                "  </link>",
            ]
        )

    # Exact 26-DOF kinematic tree + fixed couplers + 10 sensor frames
    joints_spec: list[tuple[str, str, str, str, tuple[float, float, float]]] = [
        ("thorax_to_tensegrity", "fixed", "pelvis_thorax_mantle", "tensegrity_internal_core", (0.0, 0.0, 0.0)),
        ("spine_lumbar_pitch", "revolute", "pelvis_thorax_mantle", "lumbar_pitch_gimbal", piv["lumbar"]),
        ("spine_lumbar_roll", "revolute", "lumbar_pitch_gimbal", "lumbar_spine_flexure", (0.0, 0.0, 0.0)),
        ("spine_thoracic_pitch", "revolute", "lumbar_spine_flexure", "thoracic_pitch_gimbal", _diff3(piv["thorax"], piv["lumbar"])),
        ("spine_thoracic_yaw", "revolute", "thoracic_pitch_gimbal", "thoracic_mantle_upper", (0.0, 0.0, 0.0)),
        ("neck_pitch", "revolute", "thoracic_mantle_upper", "neck_pitch_gimbal", _diff3(piv["neck"], piv["thorax"])),
        ("neck_yaw", "revolute", "neck_pitch_gimbal", "neck_binaural_collar", (0.0, 0.0, 0.0)),
        ("neck_to_cranium", "fixed", "neck_binaural_collar", "cranial_sensor_vault", (0.0, 0.0, 0.0)),
        ("optic_L_pan", "revolute", "cranial_sensor_vault", "optic_L_pan_gimbal", _diff3(piv["optic_L"], piv["neck"])),
        ("optic_L_tilt", "revolute", "optic_L_pan_gimbal", "optic_lumen_L", (0.0, 0.0, 0.0)),
        ("optic_R_pan", "revolute", "cranial_sensor_vault", "optic_R_pan_gimbal", _diff3(piv["optic_R"], piv["neck"])),
        ("optic_R_tilt", "revolute", "optic_R_pan_gimbal", "optic_lumen_R", (0.0, 0.0, 0.0)),
    ]
    for side in ("L", "R"):
        joints_spec.extend(
            [
                (f"shoulder_{side}_pitch", "revolute", "thoracic_mantle_upper", f"shoulder_{side}_pitch_gimbal", _diff3(piv[f"shoulder_{side}"], piv["thorax"])),
                (f"shoulder_{side}_roll", "revolute", f"shoulder_{side}_pitch_gimbal", f"shoulder_{side}_roll_gimbal", (0.0, 0.0, 0.0)),
                (f"shoulder_{side}_yaw", "revolute", f"shoulder_{side}_roll_gimbal", f"upper_arm_{side}", (0.0, 0.0, 0.0)),
                (f"elbow_{side}_flex", "revolute", f"upper_arm_{side}", f"forearm_{side}", _diff3(piv[f"elbow_{side}"], piv[f"shoulder_{side}"])),
                (f"wrist_{side}_pitch", "revolute", f"forearm_{side}", f"hand_eskin_{side}", _diff3(piv[f"wrist_{side}"], piv[f"elbow_{side}"])),
                (f"hip_{side}_pitch", "revolute", "pelvis_thorax_mantle", f"thigh_{side}", piv[f"hip_{side}"]),
                (f"knee_{side}_flex", "revolute", f"thigh_{side}", f"shin_{side}", _diff3(piv[f"knee_{side}"], piv[f"hip_{side}"])),
                (f"ankle_{side}_pitch", "revolute", f"shin_{side}", f"foot_eskin_{side}", _diff3(piv[f"ankle_{side}"], piv[f"knee_{side}"])),
            ]
        )

    sensor_attachments = [
        ("sensor_optic_L", "optic_lumen_L", "optic_L_frame", _diff3(sock_m["optic_L_frame"], piv["optic_L"])),
        ("sensor_optic_R", "optic_lumen_R", "optic_R_frame", _diff3(sock_m["optic_R_frame"], piv["optic_R"])),
        ("sensor_imu_6dof", "cranial_sensor_vault", "imu_6dof_frame", _diff3(sock_m["imu_6dof_frame"], piv["neck"])),
        ("sensor_binaural_L", "cranial_sensor_vault", "binaural_L_frame", _diff3(sock_m["binaural_L_frame"], piv["neck"])),
        ("sensor_binaural_R", "cranial_sensor_vault", "binaural_R_frame", _diff3(sock_m["binaural_R_frame"], piv["neck"])),
        ("sensor_voc_bay", "cranial_sensor_vault", "voc_bay_frame", _diff3(sock_m["voc_bay_frame"], piv["neck"])),
        ("sensor_eskin_palm_L", "hand_eskin_L", "eskin_palm_L_frame", _diff3(sock_m["eskin_palm_L_frame"], piv["wrist_L"])),
        ("sensor_eskin_palm_R", "hand_eskin_R", "eskin_palm_R_frame", _diff3(sock_m["eskin_palm_R_frame"], piv["wrist_R"])),
        ("sensor_eskin_sole_L", "foot_eskin_L", "eskin_sole_L_frame", _diff3(sock_m["eskin_sole_L_frame"], piv["ankle_L"])),
        ("sensor_eskin_sole_R", "foot_eskin_R", "eskin_sole_R_frame", _diff3(sock_m["eskin_sole_R_frame"], piv["ankle_R"])),
    ]
    for jn, par, ch, org in sensor_attachments:
        joints_spec.append((jn, "fixed", par, ch, org))

    for jname, jtype, parent, child, origin_m in joints_spec:
        lines.append(f'  <joint name="{jname}" type="{jtype}">')
        lines.append(f'    <parent link="{parent}"/>')
        lines.append(f'    <child link="{child}"/>')
        lines.append(f'    <origin xyz="{origin_m[0]:.6f} {origin_m[1]:.6f} {origin_m[2]:.6f}" rpy="0 0 0"/>')
        if jtype == "revolute":
            lim = BODY_DOF_LIMITS[jname]
            ax = lim["axis"]
            lines.append(f'    <axis xyz="{ax[0]:.1f} {ax[1]:.1f} {ax[2]:.1f}"/>')
            lines.append(
                f'    <limit lower="{lim["lower"]:.4f}" upper="{lim["upper"]:.4f}" '
                f'effort="{lim["effort"]:.2f}" velocity="3.14159"/>'
            )
            lines.append(f'    <dynamics damping="{lim["damping"]:.3f}" friction="0.02"/>')
        lines.append("  </joint>")

    lines.append("</robot>")
    urdf_text = "\n".join(lines) + "\n"
    out_path.write_text(urdf_text, encoding="utf-8")

    root = ET.fromstring(urdf_text)
    referenced_meshes = [el.attrib["filename"] for el in root.findall(".//mesh")]
    for rel_mesh in referenced_meshes:
        resolved = (out_path.parent / rel_mesh).resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"URDF references missing mesh file: {resolved}")

    revolute_names = [el.attrib["name"] for el in root.findall("./joint") if el.attrib.get("type") == "revolute"]
    return {
        "urdf": str(out_path),
        "link_count": len(root.findall("./link")),
        "revolute_dof_count": len(revolute_names),
        "mesh_count": len(referenced_meshes),
        "unit": "m",
        "frame": "Z-up",
    }


def export_mujoco_xml(
    assembly: BodyAssembly,
    mesh_dir_rel: str,
    path: str | Path,
) -> dict[str, Any]:
    """Export MuJoCo MJCF XML in Z-up meters (RK4 2 ms, 26 DOFs, tendons, actuators, sensors)."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mesh_dir = out_path.parent / mesh_dir_rel
    stl_map = _ensure_link_stls(assembly, mesh_dir)
    piv = _pivots_m(assembly)
    sock_m = {k: (v[0] * 0.001, v[1] * 0.001, v[2] * 0.001) for k, v in assembly.sensor_sockets_mm.items()}
    part_by_name = {p.name: p for p in assembly.parts}

    def _inertial_xml(part_name: str, pivot: tuple[float, float, float], indent: str) -> str:
        part = part_by_name[part_name]
        stats = assembly.metrics["per_part"][part_name]
        mass_kg, (ixx, iyy, izz) = _part_si_inertial(part, stats)
        com = part.vertices.mean(axis=0) * 0.001
        cx, cy, cz = _diff3((float(com[0]), float(com[1]), float(com[2])), pivot)
        return (
            f'{indent}<inertial pos="{cx:.6f} {cy:.6f} {cz:.6f}" '
            f'mass="{mass_kg:.6f}" diaginertia="{ixx:.8e} {iyy:.8e} {izz:.8e}"/>'
        )

    def _geom_xml(part_name: str, pivot: tuple[float, float, float], indent: str) -> str:
        part = part_by_name[part_name]
        ox, oy, oz = (-pivot[0], -pivot[1], -pivot[2])
        return (
            f'{indent}<geom name="geom_{part_name}" type="mesh" pos="{ox:.6f} {oy:.6f} {oz:.6f}" '
            f'mesh="mesh_{part_name}" material="mat_{part.material_zone}" contype="1" conaffinity="1"/>'
        )

    def _joint_xml(dof: str, indent: str) -> str:
        lim = BODY_DOF_LIMITS[dof]
        ax = lim["axis"]
        return (
            f'{indent}<joint name="{dof}" type="hinge" pos="0 0 0" '
            f'axis="{ax[0]:.1f} {ax[1]:.1f} {ax[2]:.1f}" '
            f'range="{lim["lower"]:.4f} {lim["upper"]:.4f}" '
            f'stiffness="{lim["stiffness"]:.2f}" damping="{lim["damping"]:.3f}"/>'
        )

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<mujoco model="zoe_cephalopod_embodiment">',
        f'  <compiler angle="radian" coordinate="local" meshdir="{mesh_dir_rel}"/>',
        '  <option timestep="0.002" gravity="0 0 -9.81" integrator="RK4"/>',
        "  <asset>",
    ]
    for part in assembly.parts:
        lines.append(f'    <mesh name="mesh_{part.name}" file="{stl_map[part.name]}" scale="0.001 0.001 0.001"/>')
    for zname, zinfo in MATERIAL_ZONES.items():
        r, g, b, a = zinfo["rgba"]
        lines.append(f'    <material name="mat_{zname}" rgba="{r:.3f} {g:.3f} {b:.3f} {a:.3f}"/>')
    lines.append("  </asset>")

    lines.extend(
        [
            "  <worldbody>",
            '    <light pos="0.5 -1.4 2.2" dir="-0.2 0.6 -0.8" diffuse="0.92 0.90 0.88"/>',
            '    <geom name="floor" type="plane" pos="0 0 0" size="2.5 2.5 0.05" rgba="0.10 0.08 0.14 1"/>',
            '    <body name="pelvis_thorax_mantle" pos="0 0 0">',
            _inertial_xml("pelvis_thorax_mantle", (0.0, 0.0, 0.0), "      "),
            _geom_xml("pelvis_thorax_mantle", (0.0, 0.0, 0.0), "      "),
            _geom_xml("tensegrity_internal_core", (0.0, 0.0, 0.0), "      "),
            f'      <site name="site_eskin_thorax" pos="{sock_m["eskin_thorax_frame"][0]:.4f} {sock_m["eskin_thorax_frame"][1]:.4f} {sock_m["eskin_thorax_frame"][2]:.4f}" size="0.012"/>',
            f'      <site name="site_pelvis_anchor" pos="{piv["pelvis"][0]:.4f} {piv["pelvis"][1]:.4f} {piv["pelvis"][2]:.4f}" size="0.006"/>',
            f'      <body name="lumbar_spine_flexure" pos="{piv["lumbar"][0]:.6f} {piv["lumbar"][1]:.6f} {piv["lumbar"][2]:.6f}">',
            _inertial_xml("lumbar_spine_flexure", piv["lumbar"], "        "),
            _joint_xml("spine_lumbar_pitch", "        "),
            _joint_xml("spine_lumbar_roll", "        "),
            _geom_xml("lumbar_spine_flexure", piv["lumbar"], "        "),
        ]
    )

    th_rel = _diff3(piv["thorax"], piv["lumbar"])
    nk_rel = _diff3(piv["neck"], piv["thorax"])
    lines.extend(
        [
            f'        <body name="thoracic_mantle_upper" pos="{th_rel[0]:.6f} {th_rel[1]:.6f} {th_rel[2]:.6f}">',
            '          <inertial pos="0 0 0" mass="0.050000" diaginertia="1.0e-5 1.0e-5 1.0e-5"/>',
            _joint_xml("spine_thoracic_pitch", "          "),
            _joint_xml("spine_thoracic_yaw", "          "),
            '          <site name="site_thorax_top" pos="0 0 0.060" size="0.006"/>',
            f'          <body name="neck_binaural_collar" pos="{nk_rel[0]:.6f} {nk_rel[1]:.6f} {nk_rel[2]:.6f}">',
            _inertial_xml("neck_binaural_collar", piv["neck"], "            "),
            _joint_xml("neck_pitch", "            "),
            _joint_xml("neck_yaw", "            "),
            _geom_xml("neck_binaural_collar", piv["neck"], "            "),
            '            <body name="cranial_sensor_vault" pos="0 0 0">',
            _inertial_xml("cranial_sensor_vault", piv["neck"], "              "),
            _geom_xml("cranial_sensor_vault", piv["neck"], "              "),
        ]
    )
    imu_rel = _diff3(sock_m["imu_6dof_frame"], piv["neck"])
    voc_rel = _diff3(sock_m["voc_bay_frame"], piv["neck"])
    lines.append(f'              <site name="site_imu_6dof" pos="{imu_rel[0]:.4f} {imu_rel[1]:.4f} {imu_rel[2]:.4f}" size="0.006"/>')
    lines.append(f'              <site name="site_voc_bay" pos="{voc_rel[0]:.4f} {voc_rel[1]:.4f} {voc_rel[2]:.4f}" size="0.005"/>')

    for side in ("L", "R"):
        op_rel = _diff3(piv[f"optic_{side}"], piv["neck"])
        lines.extend(
            [
                f'              <body name="optic_lumen_{side}" pos="{op_rel[0]:.6f} {op_rel[1]:.6f} {op_rel[2]:.6f}">',
                _inertial_xml(f"optic_lumen_{side}", piv[f"optic_{side}"], "                "),
                _joint_xml(f"optic_{side}_pan", "                "),
                _joint_xml(f"optic_{side}_tilt", "                "),
                _geom_xml(f"optic_lumen_{side}", piv[f"optic_{side}"], "                "),
                "              </body>",
            ]
        )

    lines.extend(["            </body>", "          </body>"])

    for side in ("L", "R"):
        sh_rel = _diff3(piv[f"shoulder_{side}"], piv["thorax"])
        el_rel = _diff3(piv[f"elbow_{side}"], piv[f"shoulder_{side}"])
        wr_rel = _diff3(piv[f"wrist_{side}"], piv[f"elbow_{side}"])
        palm_rel = _diff3(sock_m[f"eskin_palm_{side}_frame"], piv[f"wrist_{side}"])
        lines.extend(
            [
                f'          <body name="upper_arm_{side}" pos="{sh_rel[0]:.6f} {sh_rel[1]:.6f} {sh_rel[2]:.6f}">',
                _inertial_xml(f"upper_arm_{side}", piv[f"shoulder_{side}"], "            "),
                _joint_xml(f"shoulder_{side}_pitch", "            "),
                _joint_xml(f"shoulder_{side}_roll", "            "),
                _joint_xml(f"shoulder_{side}_yaw", "            "),
                _geom_xml(f"upper_arm_{side}", piv[f"shoulder_{side}"], "            "),
                f'            <body name="forearm_{side}" pos="{el_rel[0]:.6f} {el_rel[1]:.6f} {el_rel[2]:.6f}">',
                _inertial_xml(f"forearm_{side}", piv[f"elbow_{side}"], "              "),
                _joint_xml(f"elbow_{side}_flex", "              "),
                _geom_xml(f"forearm_{side}", piv[f"elbow_{side}"], "              "),
                f'              <body name="hand_eskin_{side}" pos="{wr_rel[0]:.6f} {wr_rel[1]:.6f} {wr_rel[2]:.6f}">',
                _inertial_xml(f"hand_eskin_{side}", piv[f"wrist_{side}"], "                "),
                _joint_xml(f"wrist_{side}_pitch", "                "),
                _geom_xml(f"hand_eskin_{side}", piv[f"wrist_{side}"], "                "),
                f'                <site name="site_eskin_palm_{side}" pos="{palm_rel[0]:.4f} {palm_rel[1]:.4f} {palm_rel[2]:.4f}" size="0.014"/>',
                "              </body>",
                "            </body>",
                "          </body>",
            ]
        )

    lines.extend(["        </body>", "      </body>"])

    for side in ("L", "R"):
        hip_p = piv[f"hip_{side}"]
        kn_rel = _diff3(piv[f"knee_{side}"], hip_p)
        an_rel = _diff3(piv[f"ankle_{side}"], piv[f"knee_{side}"])
        sole_rel = _diff3(sock_m[f"eskin_sole_{side}_frame"], piv[f"ankle_{side}"])
        lines.extend(
            [
                f'      <body name="thigh_{side}" pos="{hip_p[0]:.6f} {hip_p[1]:.6f} {hip_p[2]:.6f}">',
                _inertial_xml(f"thigh_{side}", hip_p, "        "),
                _joint_xml(f"hip_{side}_pitch", "        "),
                _geom_xml(f"thigh_{side}", hip_p, "        "),
                f'        <body name="shin_{side}" pos="{kn_rel[0]:.6f} {kn_rel[1]:.6f} {kn_rel[2]:.6f}">',
                _inertial_xml(f"shin_{side}", piv[f"knee_{side}"], "          "),
                _joint_xml(f"knee_{side}_flex", "          "),
                _geom_xml(f"shin_{side}", piv[f"knee_{side}"], "          "),
                f'          <body name="foot_eskin_{side}" pos="{an_rel[0]:.6f} {an_rel[1]:.6f} {an_rel[2]:.6f}">',
                _inertial_xml(f"foot_eskin_{side}", piv[f"ankle_{side}"], "            "),
                _joint_xml(f"ankle_{side}_pitch", "            "),
                _geom_xml(f"foot_eskin_{side}", piv[f"ankle_{side}"], "            "),
                f'            <site name="site_eskin_sole_{side}" pos="{sole_rel[0]:.4f} {sole_rel[1]:.4f} {sole_rel[2]:.4f}" size="0.016"/>',
                "          </body>",
                "        </body>",
                "      </body>",
            ]
        )

    lines.extend(
        [
            "    </body>",
            "  </worldbody>",
            "  <tendon>",
            '    <spatial name="tensegrity_axial_tendon" width="0.003" stiffness="140.0" damping="1.5">',
            '      <site site="site_pelvis_anchor"/>',
            '      <site site="site_thorax_top"/>',
            '      <site site="site_imu_6dof"/>',
            "    </spatial>",
            '    <spatial name="arm_L_flexor_tendon" width="0.002" stiffness="65.0" damping="0.8">',
            '      <site site="site_thorax_top"/>',
            '      <site site="site_eskin_palm_L"/>',
            "    </spatial>",
            '    <spatial name="arm_R_flexor_tendon" width="0.002" stiffness="65.0" damping="0.8">',
            '      <site site="site_thorax_top"/>',
            '      <site site="site_eskin_palm_R"/>',
            "    </spatial>",
            '    <spatial name="leg_L_extensor_tendon" width="0.003" stiffness="90.0" damping="1.1">',
            '      <site site="site_pelvis_anchor"/>',
            '      <site site="site_eskin_sole_L"/>',
            "    </spatial>",
            '    <spatial name="leg_R_extensor_tendon" width="0.003" stiffness="90.0" damping="1.1">',
            '      <site site="site_pelvis_anchor"/>',
            '      <site site="site_eskin_sole_R"/>',
            "    </spatial>",
            "  </tendon>",
            "  <actuator>",
        ]
    )
    for dof in BODY_DOF_SPEC:
        lim = BODY_DOF_LIMITS[dof]
        kp = round(lim["stiffness"] * 2.2, 2)
        lines.append(
            f'    <position name="act_{dof}" joint="{dof}" kp="{kp:.2f}" '
            f'ctrlrange="{lim["lower"]:.4f} {lim["upper"]:.4f}"/>'
        )
    lines.append("  </actuator>")
    lines.append("  <sensor>")
    for dof in BODY_DOF_SPEC:
        lines.append(f'    <jointpos name="pos_{dof}" joint="{dof}"/>')
        lines.append(f'    <jointvel name="vel_{dof}" joint="{dof}"/>')
    lines.extend(
        [
            '    <touch name="touch_palm_L" site="site_eskin_palm_L"/>',
            '    <touch name="touch_palm_R" site="site_eskin_palm_R"/>',
            '    <touch name="touch_sole_L" site="site_eskin_sole_L"/>',
            '    <touch name="touch_sole_R" site="site_eskin_sole_R"/>',
            '    <touch name="touch_thorax" site="site_eskin_thorax"/>',
            '    <accelerometer name="imu_accel" site="site_imu_6dof"/>',
            '    <gyro name="imu_gyro" site="site_imu_6dof"/>',
            '    <framequat name="imu_quat" objtype="site" objname="site_imu_6dof"/>',
            '    <tendonpos name="tendon_axial_len" tendon="tensegrity_axial_tendon"/>',
            '    <tendonpos name="tendon_arm_L_len" tendon="arm_L_flexor_tendon"/>',
            '    <tendonpos name="tendon_arm_R_len" tendon="arm_R_flexor_tendon"/>',
            "  </sensor>",
            "</mujoco>",
        ]
    )

    mjcf_text = "\n".join(lines) + "\n"
    out_path.write_text(mjcf_text, encoding="utf-8")

    root = ET.fromstring(mjcf_text)
    mesh_els = root.findall("./asset/mesh")
    for el in mesh_els:
        fpath = (mesh_dir / el.attrib["file"]).resolve()
        if not fpath.is_file():
            raise FileNotFoundError(f"MuJoCo MJCF references missing mesh file: {fpath}")

    return {
        "mujoco_xml": str(out_path),
        "mesh_count": len(mesh_els),
        "joint_count": len(root.findall(".//joint")),
        "tendon_count": len(root.findall("./tendon/spatial")),
        "actuator_count": len(root.findall("./actuator/position")),
        "sensor_count": len(root.findall("./sensor/*")),
        "unit": "m",
        "frame": "Z-up",
    }


def export_blender_studio_script(glb_filename: str, path: str | Path) -> dict[str, Any]:
    """Emit an ast.parse-verified Blender bpy studio script importing Y-up .glb."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    code = f'''"""Zoe Cephalopod 4D Embodiment - Blender Studio Scene Script ({CONTRACT_ID}).

Run headless or interactive when Blender is installed:
    blender --background --python {out_path.name}
"""

from __future__ import annotations

import math
import os
import shutil
import subprocess
from pathlib import Path


def build_blender_scene(save_blend: str | None = None) -> None:
    import bpy  # type: ignore

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    engines = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    scene.render.engine = "CYCLES" if "CYCLES" in engines else "BLENDER_EEVEE_NEXT"

    here = os.path.dirname(os.path.abspath(__file__))
    glb_path = os.path.join(here, "{glb_filename}")
    bpy.ops.import_scene.gltf(filepath=glb_path)

    for obj in bpy.data.objects:
        if obj.type == "MESH":
            bpy.ops.object.select_all(action="DESELECT")
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.shade_smooth()

    def add_area_light(name: str, loc: tuple[float, float, float], energy: float, color: tuple[float, float, float], size: float = 1.2) -> None:
        data = bpy.data.lights.new(name=name, type="AREA")
        data.energy = energy
        data.color = color
        data.size = size
        obj = bpy.data.objects.new(name=name, object_data=data)
        obj.location = loc
        bpy.context.collection.objects.link(obj)

    add_area_light("Key_Warm_Gold", (2.2, -2.6, 2.3), 185.0, (1.00, 0.88, 0.72), 1.4)
    add_area_light("Rim_Zoe_Ruby", (-2.1, 2.2, 2.0), 125.0, (0.96, 0.25, 0.37), 1.1)
    add_area_light("Fill_Ocean_Teal", (-2.2, -1.8, 1.3), 70.0, (0.28, 0.78, 0.85), 1.9)

    cam_data = bpy.data.cameras.new("Atelier_Camera")
    cam_data.lens = 62.0
    cam_obj = bpy.data.objects.new("Atelier_Camera", cam_data)
    cam_obj.location = (0.0, -3.2, 0.95)
    cam_obj.rotation_euler = (math.radians(87.0), 0.0, 0.0)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    if save_blend:
        bpy.ops.wm.save_as_mainfile(filepath=save_blend)


def maybe_save_blend_via_cli(blend_out: Path) -> bool:
    """Optionally invoke system blender binary only when installed on PATH."""
    blender_bin = shutil.which("blender")
    if not blender_bin:
        return False
    subprocess.run([blender_bin, "--background", "--python", __file__], check=True)
    return blend_out.is_file()


if __name__ == "__main__":
    build_blender_scene()
'''
    ast.parse(code)
    out_path.write_text(code, encoding="utf-8")
    return {"blender_script": str(out_path), "ast_verified": True, "glb_ref": glb_filename}


def export_all_cad_artifacts(assembly: BodyAssembly, out_dir: str | Path) -> dict[str, Any]:
    """Export all CAD, glTF 2.0, URDF, MuJoCo MJCF, and Blender studio artifacts to out_dir."""
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    meshes_dir = root / "meshes"

    stl_res = export_binary_stl(
        assembly,
        root / "zoe_cephalopod_body.stl",
        per_part_dir=meshes_dir,
        sculpture_path=root / "zoe_cephalopod_sculpture.stl",
    )
    glb_res = export_glb(assembly, root / "zoe_cephalopod_body.glb")
    obj_res = export_obj(assembly, root / "zoe_cephalopod_body.obj")
    threemf_res = export_3mf(assembly, root / "zoe_cephalopod_body.3mf")
    scad_res = export_openscad(assembly, root / "zoe_cephalopod_4d.scad")
    dxf_res = export_dxf_flexure_pattern(assembly, root / "zoe_cephalopod_auxetic.dxf")
    urdf_res = export_urdf(assembly, "meshes", root / "zoe_cephalopod_body.urdf")
    mjcf_res = export_mujoco_xml(assembly, "meshes", root / "zoe_cephalopod_mujoco.xml")
    blender_res = export_blender_studio_script("zoe_cephalopod_body.glb", root / "zoe_blender_cephalopod_studio.py")

    return {
        "out_dir": str(root),
        "stl": stl_res,
        "glb": glb_res,
        "obj": obj_res,
        "3mf": threemf_res,
        "scad": scad_res,
        "dxf": dxf_res,
        "urdf": urdf_res,
        "mujoco": mjcf_res,
        "blender": blender_res,
    }
