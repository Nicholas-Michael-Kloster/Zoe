"""Watertight manifold verification and open CAD / robotics exporters."""

from __future__ import annotations

import ast
import math
import struct
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from .cad_4d import MeshPart, MorphologyAssembly, MorphogenesisParams, _mesh_manifold_stats
from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID, MATERIAL_ZONES


def verify_mesh_manifold(vertices: np.ndarray, faces: np.ndarray) -> dict[str, Any]:
    """Verify watertightness, edge-manifold closure, positive volume, and Euler invariant."""
    return _mesh_manifold_stats(vertices, faces)


def _write_single_binary_stl(
    path: Path,
    header_label: str,
    parts: list[MeshPart],
) -> Path:
    total_tris = sum(int(p.faces.shape[0]) for p in parts)
    raw_header = header_label.encode("ascii", errors="replace")[:80]
    if raw_header.lower().startswith(b"solid"):
        raw_header = b"zoe-" + raw_header
    header = raw_header.ljust(80, b"\x00")[:80]

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<I", total_tris))
        for part in parts:
            v = np.asarray(part.vertices, dtype=np.float32)
            n = np.asarray(part.normals, dtype=np.float32)
            f = np.asarray(part.faces, dtype=np.int64)
            v0 = v[f[:, 0]]
            v1 = v[f[:, 1]]
            v2 = v[f[:, 2]]
            for idx in range(f.shape[0]):
                handle.write(
                    struct.pack(
                        "<12fH",
                        float(n[idx, 0]),
                        float(n[idx, 1]),
                        float(n[idx, 2]),
                        float(v0[idx, 0]),
                        float(v0[idx, 1]),
                        float(v0[idx, 2]),
                        float(v1[idx, 0]),
                        float(v1[idx, 1]),
                        float(v1[idx, 2]),
                        float(v2[idx, 0]),
                        float(v2[idx, 1]),
                        float(v2[idx, 2]),
                        0,
                    )
                )
    return path


def export_binary_stl(
    assembly: MorphologyAssembly,
    path: str | Path,
    per_part_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Export IEEE-754 binary .stl in mm (combined assembly plus optional per-link .stl files)."""
    out_path = Path(path)
    _write_single_binary_stl(
        out_path,
        f"zoe-morphogenesis/v1 stage={assembly.params.stage} unit=mm",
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
                f"zoe-morphogenesis/v1 part={part.name} unit=mm",
                [part],
            )
            part_paths[part.name] = str(link_path)

    return {
        "combined_stl": str(out_path),
        "triangle_count": sum(int(p.faces.shape[0]) for p in assembly.parts),
        "per_part_stls": part_paths,
        "unit": "mm",
    }


def _ensure_link_stls(assembly: MorphologyAssembly, mesh_dir: Path) -> dict[str, str]:
    """Ensure per-part binary .stl files exist in mesh_dir and return part -> filename map."""
    mesh_dir.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, str] = {}
    for part in assembly.parts:
        link_name = f"link_{part.name}.stl"
        plain_name = f"{part.name}.stl"
        if (mesh_dir / link_name).is_file():
            mapping[part.name] = link_name
        elif (mesh_dir / plain_name).is_file():
            mapping[part.name] = plain_name
        else:
            _write_single_binary_stl(
                mesh_dir / link_name,
                f"zoe-morphogenesis/v1 part={part.name} unit=mm",
                [part],
            )
            mapping[part.name] = link_name
    return mapping


def export_obj(assembly: MorphologyAssembly, path: str | Path) -> dict[str, Any]:
    """Export Wavefront .obj + companion .mtl in millimeters."""
    obj_path = Path(path)
    obj_path.parent.mkdir(parents=True, exist_ok=True)
    mtl_path = obj_path.with_suffix(".mtl")

    mtl_lines = [
        f"# Zoe Morphogenesis ({CONTRACT_ID}) Material Library",
        "# Creative Intelligence non-clinical CAD sandbox",
        "",
    ]
    for zone_name, zinfo in MATERIAL_ZONES.items():
        r, g, b, a = zinfo["rgba"]
        mtl_lines.extend(
            [
                f"newmtl {zone_name}",
                f"Ka {r * 0.2:.4f} {g * 0.2:.4f} {b * 0.2:.4f}",
                f"Kd {r:.4f} {g:.4f} {b:.4f}",
                "Ks 0.2500 0.2500 0.2500",
                "Ns 64.0000",
                f"d {a:.4f}",
                "illum 2",
                "",
            ]
        )
    mtl_path.write_text("\n".join(mtl_lines), encoding="utf-8")

    obj_lines = [
        f"# Zoe Morphogenesis ({CONTRACT_ID}) Wavefront OBJ (unit: mm)",
        f"mtllib {mtl_path.name}",
        "",
    ]
    v_offset = 1
    n_offset = 1
    for part in assembly.parts:
        obj_lines.append(f"o {part.name}")
        obj_lines.append(f"usemtl {part.material_zone}")
        verts = part.vertices
        norms = part.normals
        faces = part.faces
        for vx, vy, vz in verts:
            obj_lines.append(f"v {vx:.6f} {vy:.6f} {vz:.6f}")
        for nx, ny, nz in norms:
            obj_lines.append(f"vn {nx:.6f} {ny:.6f} {nz:.6f}")
        for f_idx, (i0, i1, i2) in enumerate(faces):
            vn = n_offset + f_idx
            obj_lines.append(
                f"f {v_offset + int(i0)}//{vn} {v_offset + int(i1)}//{vn} {v_offset + int(i2)}//{vn}"
            )
        obj_lines.append("")
        v_offset += int(verts.shape[0])
        n_offset += int(faces.shape[0])

    obj_path.write_text("\n".join(obj_lines), encoding="utf-8")
    return {
        "obj": str(obj_path),
        "mtl": str(mtl_path),
        "unit": "mm",
        "parts": len(assembly.parts),
    }


def export_3mf(assembly: MorphologyAssembly, path: str | Path) -> dict[str, Any]:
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
        '  <metadata name="Title">Zoe Morphogenesis 4D Body</metadata>',
        f'  <metadata name="Application">{CONTRACT_ID} (Creative Intelligence)</metadata>',
        f'  <metadata name="AdvisoryOnly">{CONSTITUTIONAL_FLAGS["advisory_only"]}</metadata>',
        "  <resources>",
        '    <basematerials id="1">',
    ]
    for zname in zone_names:
        color = MATERIAL_ZONES[zname]["color_hex"]
        model_lines.append(f'      <base name="{zname}" displaycolor="{color}"/>')
    model_lines.append("    </basematerials>")

    build_items: list[str] = []
    for part_idx, part in enumerate(assembly.parts, start=2):
        pindex = zone_index[part.material_zone]
        model_lines.append(
            f'    <object id="{part_idx}" name="{part.name}" type="model" '
            f'pid="1" pindex="{pindex}">'
        )
        model_lines.append("      <mesh>")
        model_lines.append("        <vertices>")
        for vx, vy, vz in part.vertices:
            model_lines.append(f'          <vertex x="{vx:.6f}" y="{vy:.6f}" z="{vz:.6f}"/>')
        model_lines.append("        </vertices>")
        model_lines.append("        <triangles>")
        for v1, v2, v3 in part.faces:
            model_lines.append(
                f'          <triangle v1="{int(v1)}" v2="{int(v2)}" v3="{int(v3)}"/>'
            )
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

    # Validate OPC ZIP and XML structure on disk
    with zipfile.ZipFile(out_path, "r") as zf:
        names = set(zf.namelist())
        required = {"[Content_Types].xml", "_rels/.rels", "3D/3dmodel.model"}
        if not required.issubset(names):
            raise ValueError(f"3MF archive missing required entries: {required - names}")
        for entry in required:
            ET.fromstring(zf.read(entry).decode("utf-8"))

    return {
        "3mf": str(out_path),
        "unit": "millimeter",
        "object_count": len(assembly.parts),
        "material_count": len(zone_names),
    }


def export_openscad(
    params: MorphogenesisParams,
    assembly: MorphologyAssembly,
    path: str | Path,
) -> dict[str, Any]:
    """Export parametric OpenSCAD .scad script in millimeters with 4D controls."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    theta_deg = math.degrees(assembly.metrics["auxetic_theta_rad"])
    tensegrity_r = assembly.tensegrity_state.radius_mm
    stage_scale = params.stage_scale()
    phi = params.stimulus_activation()
    span = assembly.dorothy_envelope["span_mm"]

    scad = f"""// Zoe Morphogenesis ({CONTRACT_ID}) - Parametric 4D CAD Source (unit: mm)
// Constitutional Notice: advisory_only=True, clinical_action_authorized=False, Creative Intelligence research sandbox

$fn = 36;

// --- 4D Morphogenetic & Stimulus Parameters ---
stage = {params.stage};
stage_t = {params.stage_t:.6f};
stage_scale = {stage_scale:.6f};
stim_thermal = {params.stimulus_thermal:.6f};
stim_photonic = {params.stimulus_photonic:.6f};
stim_hydration = {params.stimulus_hydration:.6f};
stim_load_n = {params.stimulus_load_n:.6f};
stim_phi = {phi:.6f};
cranial_scale = {params.cranial_scale:.6f};
auxetic_theta_deg = {theta_deg:.6f};
tensegrity_radius_mm = {tensegrity_r:.6f};
mni152_span_mm = [{span[0]:.3f}, {span[1]:.3f}, {span[2]:.3f}];

module auxetic_reentrant_cell(l_mm = 12.0, h_ratio = 1.6, theta_deg = auxetic_theta_deg, depth_mm = 4.2) {{
    w = l_mm * cos(theta_deg);
    h = l_mm * h_ratio;
    dip = l_mm * sin(theta_deg);
    linear_extrude(height = depth_mm, center = true)
        difference() {{
            polygon(points = [
                [-w, -0.5 * h],
                [0, -0.5 * h - dip],
                [w, -0.5 * h],
                [w, 0.5 * h],
                [0, 0.5 * h + dip],
                [-w, 0.5 * h]
            ]);
            offset(r = -1.6)
                polygon(points = [
                    [-w, -0.5 * h],
                    [0, -0.5 * h - dip],
                    [w, -0.5 * h],
                    [w, 0.5 * h],
                    [0, 0.5 * h + dip],
                    [-w, 0.5 * h]
                ]);
        }}
}}

module tensegrity_icosa_core(r_mm = tensegrity_radius_mm, strut_r = 2.8 * stage_scale) {{
    s_mm = 0.5 * r_mm;
    for (sz = [-s_mm, s_mm])
        translate([0, 0, sz]) rotate([0, 90, 0])
            cylinder(h = 2 * r_mm, r = strut_r, center = true);
    for (sx = [-s_mm, s_mm])
        translate([sx, 0, 0]) rotate([90, 0, 0])
            cylinder(h = 2 * r_mm, r = strut_r, center = true);
    for (sy = [-s_mm, s_mm])
        translate([0, sy, 0])
            cylinder(h = 2 * r_mm, r = strut_r, center = true);
}}

module compliant_flexure_joint(height_mm = 18.0 * stage_scale, width_mm = 22.0 * stage_scale, thick_mm = 9.0 * stage_scale) {{
    cube([width_mm, thick_mm, height_mm], center = true);
}}

module soft_tendon_limb(side = 1, arm_len_mm = 86.0 * stage_scale) {{
    curl = 0.55 + 0.95 * (0.5 * stim_photonic + 0.5 * stim_hydration);
    for (k = [0 : 10]) {{
        t = k / 10;
        ang = curl * pow(t, 1.25) * 57.2958;
        translate([side * (tensegrity_radius_mm * 0.9 + arm_len_mm * t * cos(0.42 * ang)),
                   24.0 * stage_scale * sin(ang),
                   24.0 * stage_scale - 18.0 * stage_scale * t])
            sphere(r = (6.0 - 2.2 * t) * stage_scale);
    }}
}}

module acoustic_resonator_44(major_r = 29.0 * stage_scale * (1.0 + 0.08 * stim_phi), minor_r = 4.6 * stage_scale) {{
    for (i = [0 : 43]) {{
        a = i * 360 / 44;
        rotate([0, 0, a])
            translate([major_r, 0, 64.0 * stage_scale])
                sphere(r = minor_r * (1.0 + 0.14 * cos(11 * a)));
    }}
}}

module zoe_4d_body() {{
    // Cranial sensor bay anchored to MNI152 span
    translate([0, 0, 115.0 * stage_scale * cranial_scale])
        scale([0.56 * cranial_scale * stage_scale, 0.56 * cranial_scale * stage_scale, 0.56 * cranial_scale * stage_scale])
            resize(mni152_span_mm)
                sphere(r = 50);

    color("#94A3B8") tensegrity_icosa_core();
    color("#F43F5E") acoustic_resonator_44();

    // Auxetic thorax ring of re-entrant cells
    color("#F43F5E")
    for (k = [0 : 7]) {{
        rotate([0, 0, k * 45])
            translate([tensegrity_radius_mm * 0.96, 0, 0])
                rotate([90, 0, 90])
                    auxetic_reentrant_cell();
    }}

    // Compliant spine flexures
    color("#18B8BF")
    for (s_idx = [-2 : 2]) {{
        translate([0, 0, s_idx * 22.0 * stage_scale])
            compliant_flexure_joint();
    }}

    // Bilateral soft manipulator limbs
    color("#F8CC30") {{
        soft_tendon_limb(1);
        soft_tendon_limb(-1);
    }}
}}

zoe_4d_body();
"""
    # Balanced delimiter check
    if scad.count("{") != scad.count("}") or scad.count("(") != scad.count(")"):
        raise ValueError("Generated OpenSCAD script has unbalanced delimiters")

    out_path.write_text(scad, encoding="utf-8")
    return {
        "scad": str(out_path),
        "unit": "mm",
        "bytes": out_path.stat().st_size,
    }


def export_dxf_flexure_pattern(params: MorphogenesisParams, path: str | Path) -> dict[str, Any]:
    """Export valid ASCII R12 (AC1009) .dxf flat-foldable auxetic/kirigami pattern in mm."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    phi = params.stimulus_activation()
    stage_scale = params.stage_scale()
    theta_rad = -0.58 + 0.36 * phi
    rib_l = 12.0 * stage_scale
    rib_h = 1.6 * rib_l
    dx = rib_l * math.cos(theta_rad)
    dip = rib_l * math.sin(theta_rad)  # negative for re-entrant

    entities: list[str] = []

    def add_line(layer: str, x0: float, y0: float, x1: float, y1: float) -> None:
        entities.extend(
            [
                "0",
                "LINE",
                "8",
                layer,
                "10",
                f"{x0:.4f}",
                "20",
                f"{y0:.4f}",
                "30",
                "0.0",
                "11",
                f"{x1:.4f}",
                "21",
                f"{y1:.4f}",
                "31",
                "0.0",
            ]
        )

    cols = 4
    rows = 3
    pitch_x = 2.0 * dx + 4.0 * stage_scale
    pitch_y = rib_h + 2.0 * dip + 14.0 * stage_scale
    for r in range(rows):
        for c in range(cols):
            cx = (c - 0.5 * (cols - 1)) * pitch_x
            cy = (r - 0.5 * (rows - 1)) * pitch_y
            # 6-edge closed re-entrant bowtie cut profile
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
            # Central compliant flexure fold score line
            add_line("FOLD_FLEXURE", cx - 0.8 * dx, cy, cx + 0.8 * dx, cy)

    # Outer sheet boundary
    half_w = 0.5 * cols * pitch_x + 8.0
    half_h = 0.5 * rows * pitch_y + 8.0
    sheet = [(-half_w, -half_h), (half_w, -half_h), (half_w, half_h), (-half_w, half_h)]
    for i in range(4):
        add_line("CUT_OUTLINE", sheet[i][0], sheet[i][1], sheet[(i + 1) % 4][0], sheet[(i + 1) % 4][1])

    dxf_lines = [
        "0",
        "SECTION",
        "2",
        "HEADER",
        "9",
        "$ACADVER",
        "1",
        "AC1009",
        "9",
        "$INSUNITS",
        "70",
        "4",
        "0",
        "ENDSEC",
        "0",
        "SECTION",
        "2",
        "TABLES",
        "0",
        "TABLE",
        "2",
        "LAYER",
        "70",
        "3",
        "0",
        "LAYER",
        "2",
        "CUT_AUXETIC",
        "70",
        "0",
        "62",
        "1",
        "6",
        "CONTINUOUS",
        "0",
        "LAYER",
        "2",
        "FOLD_FLEXURE",
        "70",
        "0",
        "62",
        "4",
        "6",
        "CONTINUOUS",
        "0",
        "LAYER",
        "2",
        "CUT_OUTLINE",
        "70",
        "0",
        "62",
        "7",
        "6",
        "CONTINUOUS",
        "0",
        "ENDTAB",
        "0",
        "ENDSEC",
        "0",
        "SECTION",
        "2",
        "ENTITIES",
        *entities,
        "0",
        "ENDSEC",
        "0",
        "EOF",
        "",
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
    """Compute SI mass (kg) and positive-definite diagonal inertia tensor (kg*m^2)."""
    density = float(MATERIAL_ZONES[part.material_zone]["density_kg_m3"])
    vol_mm3 = max(float(stats["signed_volume_mm3"]), 1.0)
    mass_kg = max(vol_mm3 * 1e-9 * density, 1e-4)

    pts_m = part.vertices * 0.001
    centered = pts_m - pts_m.mean(axis=0, keepdims=True)
    # Vertex second moments approximate diagonal inertia tensor cleanly in SI kg*m^2
    var_xyz = np.mean(centered**2, axis=0)
    ixx = max(float(mass_kg * (var_xyz[1] + var_xyz[2])), 1e-8)
    iyy = max(float(mass_kg * (var_xyz[0] + var_xyz[2])), 1e-8)
    izz = max(float(mass_kg * (var_xyz[0] + var_xyz[1])), 1e-8)
    return mass_kg, (ixx, iyy, izz)


def export_urdf(
    assembly: MorphologyAssembly,
    mesh_dir_rel: str,
    path: str | Path,
) -> dict[str, Any]:
    """Export ROS/URDF XML with mm->m 0.001 scaling and SI inertia tensors."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mesh_dir = out_path.parent / mesh_dir_rel
    stl_map = _ensure_link_stls(assembly, mesh_dir)
    part_by_name = {p.name: p for p in assembly.parts}

    rel_prefix = mesh_dir_rel.rstrip("/")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<robot name="zoe_morphogenesis_body">',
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
        mesh_file = f"{rel_prefix}/{stl_map[part.name]}" if rel_prefix else stl_map[part.name]
        lines.extend(
            [
                f'  <link name="{part.name}">',
                "    <inertial>",
                f'      <origin xyz="{com_m[0]:.6f} {com_m[1]:.6f} {com_m[2]:.6f}" rpy="0 0 0"/>',
                f'      <mass value="{mass_kg:.6f}"/>',
                f'      <inertia ixx="{ixx:.8e}" ixy="0.0" ixz="0.0" '
                f'iyy="{iyy:.8e}" iyz="0.0" izz="{izz:.8e}"/>',
                "    </inertial>",
                "    <visual>",
                '      <origin xyz="0 0 0" rpy="0 0 0"/>',
                "      <geometry>",
                f'        <mesh filename="{mesh_file}" scale="0.001 0.001 0.001"/>',
                "      </geometry>",
                f'      <material name="{part.material_zone}"/>',
                "    </visual>",
                "    <collision>",
                '      <origin xyz="0 0 0" rpy="0 0 0"/>',
                "      <geometry>",
                f'        <mesh filename="{mesh_file}" scale="0.001 0.001 0.001"/>',
                "      </geometry>",
                "    </collision>",
                "  </link>",
            ]
        )

    # Articulated kinematic tree rooted at auxetic_4d_thorax_shell
    joints = [
        ("thorax_to_struts", "fixed", "auxetic_4d_thorax_shell", "tensegrity_core_struts", (0, 0, 0), "0 0 1"),
        ("thorax_to_cables", "fixed", "auxetic_4d_thorax_shell", "tensegrity_cables", (0, 0, 0), "0 0 1"),
        ("thorax_to_spine", "revolute", "auxetic_4d_thorax_shell", "compliant_spine_flexures", (0, 0, 0), "1 0 0"),
        ("spine_to_resonator", "revolute", "compliant_spine_flexures", "acoustic_resonator_44", (0, 0, 0), "0 1 0"),
        ("resonator_to_cranial", "revolute", "acoustic_resonator_44", "cranial_sensor_bay", (0, 0, 0), "0 0 1"),
        ("thorax_to_limbs", "revolute", "auxetic_4d_thorax_shell", "soft_gripper_limbs", (0, 0, 0), "0 1 0"),
    ]
    for jname, jtype, parent, child, origin_m, axis in joints:
        if parent not in part_by_name or child not in part_by_name:
            continue
        lines.append(f'  <joint name="{jname}" type="{jtype}">')
        lines.append(f'    <parent link="{parent}"/>')
        lines.append(f'    <child link="{child}"/>')
        lines.append(f'    <origin xyz="{origin_m[0]:.6f} {origin_m[1]:.6f} {origin_m[2]:.6f}" rpy="0 0 0"/>')
        if jtype == "revolute":
            lines.append(f'    <axis xyz="{axis}"/>')
            lines.append('    <limit lower="-0.785398" upper="0.785398" effort="12.0" velocity="3.14159"/>')
            lines.append('    <dynamics damping="0.15" friction="0.02"/>')
        lines.append("  </joint>")

    lines.append("</robot>")
    urdf_text = "\n".join(lines) + "\n"
    out_path.write_text(urdf_text, encoding="utf-8")

    # Validate XML and verify every referenced mesh file exists on disk
    root = ET.fromstring(urdf_text)
    referenced_meshes = [el.attrib["filename"] for el in root.findall(".//mesh")]
    for rel_mesh in referenced_meshes:
        resolved = (out_path.parent / rel_mesh).resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"URDF references missing mesh file: {resolved}")

    return {
        "urdf": str(out_path),
        "link_count": len(assembly.parts),
        "mesh_count": len(referenced_meshes),
        "unit": "m",
    }


def export_mujoco_xml(
    assembly: MorphologyAssembly,
    mesh_dir_rel: str,
    path: str | Path,
) -> dict[str, Any]:
    """Export MuJoCo MJCF .xml with mm->m 0.001 mesh scaling, tendons, actuators, and sensors."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mesh_dir = out_path.parent / mesh_dir_rel
    stl_map = _ensure_link_stls(assembly, mesh_dir)

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<mujoco model="zoe_morphogenesis_4d">',
        f'  <compiler angle="radian" coordinate="local" meshdir="{mesh_dir_rel}"/>',
        '  <option timestep="0.002" gravity="0 0 -9.81" integrator="RK4"/>',
        "  <asset>",
    ]
    for part in assembly.parts:
        lines.append(
            f'    <mesh name="mesh_{part.name}" file="{stl_map[part.name]}" scale="0.001 0.001 0.001"/>'
        )
    for zname, zinfo in MATERIAL_ZONES.items():
        r, g, b, a = zinfo["rgba"]
        lines.append(f'    <material name="mat_{zname}" rgba="{r:.3f} {g:.3f} {b:.3f} {a:.3f}"/>')
    lines.append("  </asset>")

    lines.extend(
        [
            "  <worldbody>",
            '    <light pos="0.3 -0.5 0.9" dir="-0.3 0.5 -0.9" diffuse="0.9 0.9 0.9"/>',
            '    <geom name="floor" type="plane" pos="0 0 -0.25" size="1.5 1.5 0.05" rgba="0.12 0.14 0.18 1"/>',
            '    <body name="zoe_thorax_root" pos="0 0 0">',
        ]
    )

    def _inertial_line(part_name: str, indent: str) -> str:
        part = next(p for p in assembly.parts if p.name == part_name)
        stats = assembly.metrics["per_part"][part_name]
        mass_kg, (ixx, iyy, izz) = _part_si_inertial(part, stats)
        com = part.vertices.mean(axis=0) * 0.001
        return (
            f'{indent}<inertial pos="{com[0]:.6f} {com[1]:.6f} {com[2]:.6f}" '
            f'mass="{mass_kg:.6f}" diaginertia="{ixx:.8e} {iyy:.8e} {izz:.8e}"/>'
        )

    def _geom_line(part_name: str, indent: str) -> str:
        part = next(p for p in assembly.parts if p.name == part_name)
        return (
            f'{indent}<geom name="geom_{part_name}" type="mesh" '
            f'mesh="mesh_{part_name}" material="mat_{part.material_zone}" '
            f'contype="1" conaffinity="1"/>'
        )

    lines.append(_inertial_line("auxetic_4d_thorax_shell", "      "))
    lines.append(_geom_line("auxetic_4d_thorax_shell", "      "))
    lines.append(_geom_line("tensegrity_core_struts", "      "))
    lines.append(_geom_line("tensegrity_cables", "      "))
    lines.append('      <site name="site_thorax_top" pos="0 0 0.045" size="0.004"/>')
    lines.append('      <site name="site_thorax_bot" pos="0 0 -0.045" size="0.004"/>')
    lines.append('      <body name="spine_flexure_body" pos="0 0 0">')
    lines.append(_inertial_line("compliant_spine_flexures", "        "))
    lines.append('        <joint name="spine_pitch" type="hinge" axis="1 0 0" range="-0.75 0.75" stiffness="4.5" damping="0.35"/>')
    lines.append('        <joint name="spine_roll" type="hinge" axis="0 1 0" range="-0.60 0.60" stiffness="4.5" damping="0.35"/>')
    lines.append(_geom_line("compliant_spine_flexures", "        "))
    lines.append('        <body name="resonator_collar_body" pos="0 0 0">')
    lines.append(_inertial_line("acoustic_resonator_44", "          "))
    lines.append('          <joint name="neck_pitch" type="hinge" axis="1 0 0" range="-0.55 0.55" stiffness="3.2" damping="0.25"/>')
    lines.append(_geom_line("acoustic_resonator_44", "          "))
    lines.append('          <body name="cranial_bay_body" pos="0 0 0">')
    lines.append(_inertial_line("cranial_sensor_bay", "            "))
    lines.append('            <joint name="cranial_yaw" type="hinge" axis="0 0 1" range="-0.95 0.95" stiffness="2.8" damping="0.20"/>')
    lines.append(_geom_line("cranial_sensor_bay", "            "))
    lines.append('            <site name="site_cranial_imu" pos="0 0 0.115" size="0.005"/>')
    lines.append("          </body>")
    lines.append("        </body>")
    lines.append("      </body>")
    lines.append('      <body name="soft_limbs_body" pos="0 0 0">')
    lines.append(_inertial_line("soft_gripper_limbs", "        "))
    lines.append('        <joint name="limb_curl" type="hinge" axis="0 1 0" range="-0.85 0.85" stiffness="1.8" damping="0.22"/>')
    lines.append(_geom_line("soft_gripper_limbs", "        "))
    lines.append('        <site name="site_limb_tip" pos="0.095 0.02 0.01" size="0.005"/>')
    lines.append("      </body>")
    lines.append("    </body>")
    lines.append("  </worldbody>")

    lines.extend(
        [
            "  <tendon>",
            '    <spatial name="tensegrity_axial_tendon" width="0.002" stiffness="120.0" damping="1.5">',
            '      <site site="site_thorax_bot"/>',
            '      <site site="site_thorax_top"/>',
            '      <site site="site_cranial_imu"/>',
            "    </spatial>",
            '    <spatial name="soft_gripper_tendon" width="0.002" stiffness="65.0" damping="0.8">',
            '      <site site="site_thorax_top"/>',
            '      <site site="site_limb_tip"/>',
            "    </spatial>",
            "  </tendon>",
            "  <actuator>",
            '    <position name="act_spine_pitch" joint="spine_pitch" kp="18.0" ctrlrange="-0.75 0.75"/>',
            '    <position name="act_spine_roll" joint="spine_roll" kp="18.0" ctrlrange="-0.60 0.60"/>',
            '    <position name="act_neck_pitch" joint="neck_pitch" kp="14.0" ctrlrange="-0.55 0.55"/>',
            '    <position name="act_cranial_yaw" joint="cranial_yaw" kp="12.0" ctrlrange="-0.95 0.95"/>',
            '    <position name="act_limb_curl" joint="limb_curl" kp="10.0" ctrlrange="-0.85 0.85"/>',
            "  </actuator>",
            "  <sensor>",
            '    <jointpos name="sens_spine_pitch_pos" joint="spine_pitch"/>',
            '    <jointvel name="sens_spine_pitch_vel" joint="spine_pitch"/>',
            '    <touch name="sens_limb_touch" site="site_limb_tip"/>',
            '    <accelerometer name="sens_cranial_accel" site="site_cranial_imu"/>',
            '    <tendonpos name="sens_axial_tendon_len" tendon="tensegrity_axial_tendon"/>',
            "  </sensor>",
            "</mujoco>",
        ]
    )

    mjcf_text = "\n".join(lines) + "\n"
    out_path.write_text(mjcf_text, encoding="utf-8")

    # Validate XML and verify every referenced mesh file exists inside mesh_dir
    root = ET.fromstring(mjcf_text)
    mesh_els = root.findall("./asset/mesh")
    for el in mesh_els:
        fpath = (mesh_dir / el.attrib["file"]).resolve()
        if not fpath.is_file():
            raise FileNotFoundError(f"MuJoCo MJCF references missing mesh file: {fpath}")

    return {
        "mujoco_xml": str(out_path),
        "mesh_count": len(mesh_els),
        "tendon_count": len(root.findall("./tendon/spatial")),
        "actuator_count": len(root.findall("./actuator/position")),
        "sensor_count": len(root.findall("./sensor/*")),
        "unit": "m",
    }


def export_cadquery_step_recipe(params: MorphogenesisParams, path: str | Path) -> dict[str, Any]:
    """Emit an optional ast.parse-verified CadQuery B-Rep .step recipe script."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    phi = params.stimulus_activation()
    stage_scale = params.stage_scale()
    radius_mm = 65.0 * stage_scale * (1.0 + 0.08 * phi)

    recipe = f'''"""Optional CadQuery B-Rep STEP export recipe for Zoe Morphogenesis ({CONTRACT_ID}).

Run only in an environment where cadquery / OCCT is installed:
    python3 cadquery_step_recipe.py --out zoe_morphogenesis_4d.step
"""

from __future__ import annotations

import argparse
from pathlib import Path

STAGE = {params.stage}
STAGE_T = {params.stage_t:.6f}
STIMULUS_PHI = {phi:.6f}
THORAX_RADIUS_MM = {radius_mm:.6f}
CRANIAL_SCALE = {params.cranial_scale:.6f}


def build_step_assembly(out_step: Path) -> Path:
    import cadquery as cq  # type: ignore

    assy = cq.Assembly()
    cranial = (
        cq.Workplane("XY")
        .transformed(offset=(0.0, 0.0, 115.0 * {stage_scale:.6f} * CRANIAL_SCALE))
        .sphere(38.0 * {stage_scale:.6f} * CRANIAL_SCALE)
    )
    thorax = (
        cq.Workplane("XY")
        .circle(THORAX_RADIUS_MM)
        .circle(max(12.0, THORAX_RADIUS_MM - 4.2 * {stage_scale:.6f}))
        .extrude(84.0 * {stage_scale:.6f}, both=True)
    )
    resonator = (
        cq.Workplane("XY")
        .transformed(offset=(0.0, 0.0, 64.0 * {stage_scale:.6f}))
        .circle(33.5 * {stage_scale:.6f})
        .circle(24.5 * {stage_scale:.6f})
        .extrude(8.0 * {stage_scale:.6f}, both=True)
    )
    assy.add(cranial, name="cranial_sensor_bay", color=cq.Color("#94A3B8"))
    assy.add(thorax, name="auxetic_4d_thorax_shell", color=cq.Color("#F43F5E"))
    assy.add(resonator, name="acoustic_resonator_44", color=cq.Color("#18B8BF"))
    out_step.parent.mkdir(parents=True, exist_ok=True)
    assy.save(str(out_step))
    return out_step


def main() -> None:
    parser = argparse.ArgumentParser(description="Optional CadQuery STEP export for Zoe Morphogenesis")
    parser.add_argument("--out", type=Path, default=Path("zoe_morphogenesis_4d.step"))
    args = parser.parse_args()
    build_step_assembly(args.out)


if __name__ == "__main__":
    main()
'''
    ast.parse(recipe)
    out_path.write_text(recipe, encoding="utf-8")
    return {
        "cadquery_recipe": str(out_path),
        "ast_verified": True,
        "unit": "mm",
    }
