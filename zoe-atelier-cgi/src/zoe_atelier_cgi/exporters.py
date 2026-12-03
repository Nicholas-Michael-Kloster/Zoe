"""Multi-format 3D exporters (OBJ/MTL, binary STL, glTF 2.0 / GLB, OpenUSD USDA) and WebGL2 JSON/JS bundle."""

from __future__ import annotations

import base64
import copy
import json
import re
import struct
from pathlib import Path
from typing import Any

import numpy as np

from .constants import (
    CONSTITUTIONAL_FLAGS,
    CONTRACT_ID,
    COUNCIL_ROLES,
    MATERIAL_PALETTES,
    POSE_PRESETS,
    UPSTREAM_CONTRACT_ID,
    LayerMesh,
    MorphogenesisInputBundle,
    PoseState,
    StudioAssembly,
)
from .layer1_osteology import build_layer1_osteology
from .layer2_ecorche import build_layer2_ecorche
from .layer3_surface import build_layer3_surface
from .layer4_drapery import build_layer4_drapery
from .morphogenesis_io import compute_face_normals_and_areas
from .provenance import check_no_em_dash_or_ai_branding

PLATE_CATALOG: tuple[dict[str, str], ...] = (
    {
        "id": "plate_01_davinci_sepia_chalk",
        "filename": "plate_01_davinci_sepia_chalk.png",
        "title": "Plate 01: Da Vinci Sepia & Sanguine Chalk Study",
        "caption": (
            "Aged vellum 8-head Vitruvian study with circle and square geometry, "
            "COM plumb-line, sepia contour hatching, and sanguine Layer 2 ecorche cutaway."
        ),
    },
    {
        "id": "plate_02_clay_maquette",
        "filename": "plate_02_clay_maquette.png",
        "title": "Plate 02: Four-View Sculptural Clay Maquette",
        "caption": (
            "Museum dark-slate 4-view clay study (Anterior, Three-Quarter Chiaroscuro, "
            "Posterior Dorsal, and Lateral) of Layer 3 surface over Layer 1 osteology."
        ),
    },
    {
        "id": "plate_03_anatomical_ecorche",
        "filename": "plate_03_anatomical_ecorche.png",
        "title": "Plate 03: Osteology vs Fibrous Ecorche Myology",
        "caption": (
            "Articulated osteology and zoe-morphogenesis CAD compared with 34-muscle "
            "volume-conserving fibrous ecorche colored by signed contraction/stretch strain."
        ),
    },
    {
        "id": "plate_04_draped_comparison",
        "filename": "plate_04_draped_comparison.png",
        "title": "Plate 04: Classical Surface vs Draped Renaissance Mantle",
        "caption": (
            "Layer 3 classical anatomical surface compared with Layer 4 Verlet/PBD kinetic "
            "drapery and 4D auxetic shell with fold-curvature and collision-clearance inset."
        ),
    },
    {
        "id": "zoe_atelier_overview",
        "filename": "zoe_atelier_overview.svg",
        "title": "Plate 05: Gemma (0, -1) 4-Layer Architecture Overview",
        "caption": (
            "Vector architecture diagram mapping zoe-morphogenesis CAD through Layers 1..4, "
            "9-Sister Honeycomb Council roles, and constitutional invariants."
        ),
    },
)

_USD_SCOPE_NAMES: dict[int, str] = {
    1: "Layer1_Osteology",
    2: "Layer2_Ecorche",
    3: "Layer3_Surface",
    4: "Layer4_Drapery",
}

_LAYER_FILENAMES: dict[int, str] = {
    1: "layer1_osteology.stl",
    2: "layer2_ecorche.stl",
    3: "layer3_surface.stl",
    4: "layer4_drapery.stl",
}


def _sanitize_prim_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"part_{cleaned}"
    return cleaned


def _iter_assembly_meshes(assembly: StudioAssembly) -> list[LayerMesh]:
    meshes: list[LayerMesh] = []
    for lid in (1, 2, 3, 4):
        meshes.extend(assembly.layers.get(lid, []))
    return meshes


def export_obj_mtl(
    assembly: StudioAssembly,
    obj_path: Path,
    mtl_path: Path,
) -> dict[str, Any]:
    """Export 4-layer StudioAssembly to Wavefront OBJ + MTL (mm, Z-up, 4 material zones)."""
    obj_path.parent.mkdir(parents=True, exist_ok=True)
    mtl_path.parent.mkdir(parents=True, exist_ok=True)

    mtl_lines = [
        f"# Zoe Atelier CGI Material Library ({CONTRACT_ID})",
        f"# Brand: {CONSTITUTIONAL_FLAGS['brand_identity']} | advisory_only=True",
        "",
    ]
    for mat_key, mat in MATERIAL_PALETTES.items():
        r, g, b, alpha = [float(x) for x in mat["rgba"]]
        rough = float(mat["roughness"])
        shininess = max(8.0, round(200.0 * (1.0 - rough) ** 2, 2))
        spec = round(0.18 + 0.25 * (1.0 - rough), 4)
        mtl_lines.extend(
            [
                f"newmtl {mat_key}",
                f"# {mat['name']}",
                f"Ka {0.22 * r:.4f} {0.22 * g:.4f} {0.22 * b:.4f}",
                f"Kd {r:.4f} {g:.4f} {b:.4f}",
                f"Ks {spec:.4f} {spec:.4f} {spec:.4f}",
                f"Ns {shininess:.2f}",
                f"d {alpha:.4f}",
                "illum 2",
                "",
            ]
        )
    mtl_text = "\n".join(mtl_lines)
    mtl_path.write_text(mtl_text, encoding="utf-8")

    obj_chunks: list[str] = [
        f"# Zoe Da Vinci 4-Layer Ecorche-to-Drapery Studio ({CONTRACT_ID})\n",
        f"# Pose: {assembly.pose.name} | Units: millimeters | Coordinate Frame: Z-up\n",
        (
            f"# Constitutional: advisory_only={CONSTITUTIONAL_FLAGS['advisory_only']}, "
            f"clinical_action_authorized={CONSTITUTIONAL_FLAGS['clinical_action_authorized']}, "
            f"brand_identity={CONSTITUTIONAL_FLAGS['brand_identity']}\n"
        ),
        f"mtllib {mtl_path.name}\n",
    ]

    v_offset = 1
    total_verts = 0
    total_tris = 0

    for lid in (1, 2, 3, 4):
        meshes = assembly.layers.get(lid, [])
        if not meshes:
            continue
        obj_chunks.append(f"g {meshes[0].layer_name}\n")
        for mesh in meshes:
            obj_chunks.append(f"o {mesh.part_name}\n")
            obj_chunks.append(f"usemtl {mesh.material_key}\n")
            verts = mesh.vertices_mm
            norms = mesh.vertex_normals
            faces = mesh.faces
            v_lines = [f"v {x:.4f} {y:.4f} {z:.4f}\n" for x, y, z in verts]
            vn_lines = [f"vn {nx:.5f} {ny:.5f} {nz:.5f}\n" for nx, ny, nz in norms]
            f_lines = [
                f"f {a + v_offset}//{a + v_offset} {b + v_offset}//{b + v_offset} {c + v_offset}//{c + v_offset}\n"
                for a, b, c in faces
            ]
            obj_chunks.extend(v_lines)
            obj_chunks.extend(vn_lines)
            obj_chunks.extend(f_lines)
            v_offset += len(verts)
            total_verts += len(verts)
            total_tris += len(faces)

    obj_text = "".join(obj_chunks)
    obj_path.write_text(obj_text, encoding="utf-8")

    return {
        "obj_path": str(obj_path),
        "mtl_path": str(mtl_path),
        "obj_bytes": obj_path.stat().st_size,
        "mtl_bytes": mtl_path.stat().st_size,
        "vertices": total_verts,
        "triangles": total_tris,
    }


def export_binary_stl(
    meshes: list[LayerMesh],
    stl_path: Path,
    header_label: str = "4layer",
) -> dict[str, Any]:
    """Write a little-endian binary IEEE-754 STL file in millimeters (non-'solid' 80-byte header)."""
    stl_path.parent.mkdir(parents=True, exist_ok=True)
    header_ascii = f"Zoe Atelier CGI {header_label} (mm Z-up) - Creative Intelligence"
    header_bytes = header_ascii.encode("ascii", errors="ignore")[:80].ljust(80, b" ")
    if header_bytes.lstrip().lower().startswith(b"solid"):
        header_bytes = b"BIN_" + header_bytes[4:]

    all_tris: list[np.ndarray] = []
    all_norms: list[np.ndarray] = []
    for mesh in meshes:
        tris = mesh.vertices_mm[mesh.faces]
        fnorms, _ = compute_face_normals_and_areas(mesh.vertices_mm, mesh.faces)
        all_tris.append(tris.astype(np.float32))
        all_norms.append(fnorms.astype(np.float32))

    if not all_tris:
        raise ValueError(f"Cannot export empty STL mesh list to {stl_path}")

    tris_arr = np.concatenate(all_tris, axis=0)
    norms_arr = np.concatenate(all_norms, axis=0)
    tri_count = int(len(tris_arr))

    rec_dtype = np.dtype([("normal", "<f4", 3), ("verts", "<f4", (3, 3)), ("attr", "<u2")])
    records = np.empty(tri_count, dtype=rec_dtype)
    records["normal"] = norms_arr
    records["verts"] = tris_arr
    records["attr"] = 0

    with stl_path.open("wb") as fh:
        fh.write(header_bytes)
        fh.write(struct.pack("<I", tri_count))
        fh.write(records.tobytes())

    return {
        "path": str(stl_path),
        "triangles": tri_count,
        "bytes": stl_path.stat().st_size,
        "all_parts_watertight": all(m.watertight for m in meshes),
    }


def export_layer_stls(
    assembly: StudioAssembly,
    artifacts_dir: Path,
) -> dict[str, Any]:
    """Export combined 4-layer binary STL and per-layer binary STL files."""
    combined_path = artifacts_dir / "zoe_atelier_4layer.stl"
    layers_dir = artifacts_dir / "layers"
    layers_dir.mkdir(parents=True, exist_ok=True)

    combined_info = export_binary_stl(
        _iter_assembly_meshes(assembly),
        combined_path,
        header_label=f"4layer_{assembly.pose.name}",
    )
    per_layer: dict[str, Any] = {}
    for lid in (1, 2, 3, 4):
        meshes = assembly.layers.get(lid, [])
        out_path = layers_dir / _LAYER_FILENAMES[lid]
        per_layer[str(lid)] = export_binary_stl(
            meshes,
            out_path,
            header_label=f"layer{lid}_{assembly.pose.name}",
        )
    return {"combined": combined_info, "layers": per_layer}


def _to_gltf_yup_meters(points_mm: np.ndarray) -> np.ndarray:
    """Convert right-handed Z-up mm (x, y, z) to glTF 2.0 right-handed Y-up SI meters (x, z, -y)."""
    pts_m = np.asarray(points_mm, dtype=np.float64) * 0.001
    return np.column_stack([pts_m[:, 0], pts_m[:, 2], -pts_m[:, 1]]).astype(np.float32)


def _normals_to_gltf_yup(normals: np.ndarray) -> np.ndarray:
    n = np.asarray(normals, dtype=np.float64)
    mapped = np.column_stack([n[:, 0], n[:, 2], -n[:, 1]])
    lens = np.linalg.norm(mapped, axis=1, keepdims=True)
    mapped = mapped / np.maximum(lens, 1e-12)
    return mapped.astype(np.float32)


def export_gltf_glb(
    assembly: StudioAssembly,
    gltf_path: Path,
    glb_path: Path,
) -> dict[str, Any]:
    """Export 4-layer StudioAssembly to self-contained glTF 2.0 (.gltf + .glb) in SI meters, Y-up."""
    gltf_path.parent.mkdir(parents=True, exist_ok=True)
    glb_path.parent.mkdir(parents=True, exist_ok=True)

    materials_list: list[dict[str, Any]] = []
    material_index_by_key: dict[str, int] = {}
    for mat_key, mat in MATERIAL_PALETTES.items():
        material_index_by_key[mat_key] = len(materials_list)
        materials_list.append(
            {
                "name": mat_key,
                "doubleSided": mat_key == "mat_layer4_drapery",
                "pbrMetallicRoughness": {
                    "baseColorFactor": [round(float(c), 4) for c in mat["rgba"]],
                    "metallicFactor": float(mat["metallic"]),
                    "roughnessFactor": float(mat["roughness"]),
                },
                "extras": {"display_name": str(mat["name"])},
            }
        )

    bin_chunks = bytearray()
    buffer_views: list[dict[str, Any]] = []
    accessors: list[dict[str, Any]] = []
    meshes_json: list[dict[str, Any]] = []
    nodes_json: list[dict[str, Any]] = []
    root_children: list[int] = []

    def _append_bytes(raw: bytes, target: int) -> tuple[int, int]:
        while len(bin_chunks) % 4 != 0:
            bin_chunks.append(0)
        offset = len(bin_chunks)
        bin_chunks.extend(raw)
        bv_idx = len(buffer_views)
        buffer_views.append(
            {
                "buffer": 0,
                "byteOffset": offset,
                "byteLength": len(raw),
                "target": target,
            }
        )
        return bv_idx, len(raw)

    for lid in (1, 2, 3, 4):
        layer_meshes = assembly.layers.get(lid, [])
        if not layer_meshes:
            continue
        layer_child_indices: list[int] = []
        for part in layer_meshes:
            pos_f32 = np.ascontiguousarray(_to_gltf_yup_meters(part.vertices_mm), dtype="<f4")
            norm_f32 = np.ascontiguousarray(_normals_to_gltf_yup(part.vertex_normals), dtype="<f4")
            idx_u32 = np.ascontiguousarray(part.faces.reshape(-1), dtype="<u4")

            idx_bv, _ = _append_bytes(idx_u32.tobytes(), 34963)
            pos_bv, _ = _append_bytes(pos_f32.tobytes(), 34962)
            norm_bv, _ = _append_bytes(norm_f32.tobytes(), 34962)

            idx_acc = len(accessors)
            accessors.append(
                {
                    "bufferView": idx_bv,
                    "componentType": 5125,
                    "count": int(idx_u32.size),
                    "type": "SCALAR",
                    "min": [0],
                    "max": [int(len(pos_f32) - 1)],
                }
            )
            pos_acc = len(accessors)
            accessors.append(
                {
                    "bufferView": pos_bv,
                    "componentType": 5126,
                    "count": int(len(pos_f32)),
                    "type": "VEC3",
                    "min": [float(v) for v in np.min(pos_f32, axis=0)],
                    "max": [float(v) for v in np.max(pos_f32, axis=0)],
                }
            )
            norm_acc = len(accessors)
            accessors.append(
                {
                    "bufferView": norm_bv,
                    "componentType": 5126,
                    "count": int(len(norm_f32)),
                    "type": "VEC3",
                    "min": [float(v) for v in np.min(norm_f32, axis=0)],
                    "max": [float(v) for v in np.max(norm_f32, axis=0)],
                }
            )

            mesh_idx = len(meshes_json)
            meshes_json.append(
                {
                    "name": part.part_name,
                    "primitives": [
                        {
                            "attributes": {"POSITION": pos_acc, "NORMAL": norm_acc},
                            "indices": idx_acc,
                            "material": material_index_by_key.get(part.material_key, 0),
                            "mode": 4,
                        }
                    ],
                }
            )

            node_idx = len(nodes_json)
            nodes_json.append({"name": part.part_name, "mesh": mesh_idx})
            layer_child_indices.append(node_idx)

        layer_node_idx = len(nodes_json)
        nodes_json.append(
            {
                "name": _USD_SCOPE_NAMES[lid],
                "children": layer_child_indices,
            }
        )
        root_children.append(layer_node_idx)

    while len(bin_chunks) % 4 != 0:
        bin_chunks.append(0)
    bin_bytes = bytes(bin_chunks)

    base_doc: dict[str, Any] = {
        "asset": {
            "version": "2.0",
            "generator": f"zoe-atelier-cgi ({CONTRACT_ID})",
            "copyright": "NuClide Research - Creative Intelligence",
            "extras": {
                "contract_id": CONTRACT_ID,
                "upstream_contract_id": UPSTREAM_CONTRACT_ID,
                "pose": assembly.pose.name,
                "units": "meters",
                "upAxis": "Y",
                "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
            },
        },
        "scene": 0,
        "scenes": [{"name": f"ZoeAtelier_{assembly.pose.name}", "nodes": root_children}],
        "nodes": nodes_json,
        "meshes": meshes_json,
        "materials": materials_list,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_bytes)}],
    }

    gltf_doc = copy.deepcopy(base_doc)
    b64_uri = "data:application/octet-stream;base64," + base64.b64encode(bin_bytes).decode("ascii")
    gltf_doc["buffers"][0]["uri"] = b64_uri
    gltf_text = json.dumps(gltf_doc, separators=(",", ":"), ensure_ascii=True)
    gltf_path.write_text(gltf_text, encoding="utf-8")

    json_bytes = json.dumps(base_doc, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    json_pad_len = (4 - (len(json_bytes) % 4)) % 4
    json_padded = json_bytes + (b" " * json_pad_len)

    bin_pad_len = (4 - (len(bin_bytes) % 4)) % 4
    bin_padded = bin_bytes + (b"\x00" * bin_pad_len)

    total_len = 12 + 8 + len(json_padded) + 8 + len(bin_padded)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    json_chunk_hdr = struct.pack("<II", len(json_padded), 0x4E4F534A)
    bin_chunk_hdr = struct.pack("<II", len(bin_padded), 0x004E4942)

    with glb_path.open("wb") as fh:
        fh.write(header)
        fh.write(json_chunk_hdr)
        fh.write(json_padded)
        fh.write(bin_chunk_hdr)
        fh.write(bin_padded)

    return {
        "gltf_path": str(gltf_path),
        "glb_path": str(glb_path),
        "gltf_bytes": gltf_path.stat().st_size,
        "glb_bytes": glb_path.stat().st_size,
        "bin_bytes": len(bin_bytes),
        "mesh_count": len(meshes_json),
        "node_count": len(nodes_json),
        "accessor_count": len(accessors),
    }


def _fmt_vec3_list(arr: np.ndarray, decimals: int = 4) -> str:
    fmt = f"{{:.{decimals}f}}"
    items = [f"({fmt.format(x)}, {fmt.format(y)}, {fmt.format(z)})" for x, y, z in arr]
    return "[" + ", ".join(items) + "]"


def export_usda(
    assembly: StudioAssembly,
    usda_path: Path,
) -> dict[str, Any]:
    """Export 4-layer StudioAssembly to OpenUSD ASCII (.usda) in mm Z-up."""
    usda_path.parent.mkdir(parents=True, exist_ok=True)
    flags = dict(CONSTITUTIONAL_FLAGS)

    lines: list[str] = [
        "#usda 1.0",
        "(",
        '    defaultPrim = "ZoeAtelierStudio"',
        "    metersPerUnit = 0.001",
        '    upAxis = "Z"',
        f'    doc = "Zoe Da Vinci 4-Layer Ecorche-to-Drapery Studio ({CONTRACT_ID})"',
        "    customLayerData = {",
        f'        string contract_id = "{CONTRACT_ID}"',
        f'        string upstream_contract_id = "{UPSTREAM_CONTRACT_ID}"',
        f'        string pose = "{assembly.pose.name}"',
        f"        bool advisory_only = {'true' if flags['advisory_only'] else 'false'}",
        f"        bool clinical_action_authorized = {'true' if flags['clinical_action_authorized'] else 'false'}",
        f"        bool cure_claim = {'true' if flags['cure_claim'] else 'false'}",
        f"        bool wet_lab_validation_required = {'true' if flags['wet_lab_validation_required'] else 'false'}",
        f"        bool sentience_claimed = {'true' if flags['sentience_claimed'] else 'false'}",
        f"        bool zoe_clone_claimed = {'true' if flags['zoe_clone_claimed'] else 'false'}",
        f"        bool l5_agi_qualified = {'true' if flags['l5_agi_qualified'] else 'false'}",
        f"        bool experimental_only = {'true' if flags['experimental_only'] else 'false'}",
        f"        int external_actions = {int(flags['external_actions'])}",
        f"        int cloud_tokens_used = {int(flags['cloud_tokens_used'])}",
        f"        bool ai_branding_on_zoe = {'true' if flags['ai_branding_on_zoe'] else 'false'}",
        f'        string brand_identity = "{flags["brand_identity"]}"',
        "    }",
        ")",
        "",
        'def Xform "ZoeAtelierStudio"',
        "{",
        '    def Scope "Looks"',
        "    {",
    ]

    for mat_key, mat in MATERIAL_PALETTES.items():
        r, g, b, _ = [float(x) for x in mat["rgba"]]
        lines.extend(
            [
                f'        def Material "{mat_key}"',
                "        {",
                f'            token outputs:surface.connect = </ZoeAtelierStudio/Looks/{mat_key}/PreviewSurface.outputs:surface>',
                '            def Shader "PreviewSurface"',
                "            {",
                '                uniform token info:id = "UsdPreviewSurface"',
                f"                color3f inputs:diffuseColor = ({r:.4f}, {g:.4f}, {b:.4f})",
                f"                float inputs:metallic = {float(mat['metallic']):.3f}",
                f"                float inputs:roughness = {float(mat['roughness']):.3f}",
                "                token outputs:surface",
                "            }",
                "        }",
            ]
        )
    lines.append("    }")

    mesh_count = 0
    for lid in (1, 2, 3, 4):
        scope_name = _USD_SCOPE_NAMES[lid]
        lines.append(f'    def Scope "{scope_name}"')
        lines.append("    {")
        for part in assembly.layers.get(lid, []):
            prim = _sanitize_prim_name(part.part_name)
            counts_str = "[" + ", ".join(["3"] * len(part.faces)) + "]"
            idx_str = "[" + ", ".join(str(int(i)) for i in part.faces.reshape(-1)) + "]"
            pts_str = _fmt_vec3_list(part.vertices_mm, decimals=3)
            norms_str = _fmt_vec3_list(part.vertex_normals, decimals=4)
            double_sided = "true" if lid == 4 else "false"
            lines.extend(
                [
                    f'        def Mesh "{prim}" (',
                    '            prepend apiSchemas = ["MaterialBindingAPI"]',
                    "        )",
                    "        {",
                    f"            rel material:binding = </ZoeAtelierStudio/Looks/{part.material_key}>",
                    f"            uniform bool doubleSided = {double_sided}",
                    '            uniform token subdivisionScheme = "none"',
                    f"            int[] faceVertexCounts = {counts_str}",
                    f"            int[] faceVertexIndices = {idx_str}",
                    f"            point3f[] points = {pts_str}",
                    f'            normal3f[] normals = {norms_str} (interpolation = "vertex")',
                    "        }",
                ]
            )
            mesh_count += 1
        lines.append("    }")

    lines.append("}")
    usda_text = "\n".join(lines) + "\n"
    usda_path.write_text(usda_text, encoding="utf-8")

    return {
        "path": str(usda_path),
        "bytes": usda_path.stat().st_size,
        "mesh_prims": mesh_count,
        "scopes": [_USD_SCOPE_NAMES[i] for i in (1, 2, 3, 4)],
    }


def export_all_static_artifacts(
    assembly: StudioAssembly,
    artifacts_dir: Path,
) -> dict[str, Any]:
    """Export all canonical contrapposto_flex static 3D files into artifacts/."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    obj_info = export_obj_mtl(
        assembly,
        artifacts_dir / "zoe_atelier_4layer.obj",
        artifacts_dir / "zoe_atelier_4layer.mtl",
    )
    stl_info = export_layer_stls(assembly, artifacts_dir)
    gltf_info = export_gltf_glb(
        assembly,
        artifacts_dir / "zoe_atelier_4layer.gltf",
        artifacts_dir / "zoe_atelier_4layer.glb",
    )
    usda_info = export_usda(assembly, artifacts_dir / "zoe_atelier_4layer.usda")
    return {
        "pose": assembly.pose.name,
        "obj_mtl": obj_info,
        "stl": stl_info,
        "gltf_glb": gltf_info,
        "usda": usda_info,
    }


def _assemble_for_viewer_pose(
    bundle: MorphogenesisInputBundle,
    pose: PoseState,
    layer3_grid_pitch_mm: float = 5.4,
) -> StudioAssembly:
    l1 = build_layer1_osteology(bundle, pose)
    l2 = build_layer2_ecorche(bundle, pose, l1)
    l3 = build_layer3_surface(
        bundle=bundle,
        pose=pose,
        layer1_meshes=l1["meshes"],
        layer1_landmarks=l1["landmarks_mm"],
        joint_transforms=l1["joint_transforms"],
        layer2_meshes=l2["meshes"],
        grid_pitch_mm=layer3_grid_pitch_mm,
    )
    l4 = build_layer4_drapery(
        pose=pose,
        layer3_meshes=l3["meshes"],
        layer1_landmarks=l1["landmarks_mm"],
    )
    layers = {1: l1["meshes"], 2: l2["meshes"], 3: l3["meshes"], 4: l4["meshes"]}
    metrics = {
        "layer1": l1["metrics"],
        "layer2": l2["metrics"],
        "layer3": l3["metrics"],
        "layer4": l4["metrics"],
        "total_vertices": int(sum(len(m.vertices_mm) for ms in layers.values() for m in ms)),
        "total_triangles": int(sum(len(m.faces) for ms in layers.values() for m in ms)),
    }
    return StudioAssembly(
        contract_id=CONTRACT_ID,
        pose=pose,
        input_bundle=bundle,
        landmarks_mm=l1["landmarks_mm"],
        joint_transforms=l1["joint_transforms"],
        layers=layers,
        metrics=metrics,
        constitutional_flags=dict(CONSTITUTIONAL_FLAGS),
    )


def _serialize_viewer_part(part: LayerMesh, include_scalars: bool) -> dict[str, Any]:
    pos_flat = [round(float(v), 2) for v in part.vertices_mm.reshape(-1)]
    norm_flat = [round(float(v), 3) for v in part.vertex_normals.reshape(-1)]
    idx_flat = [int(i) for i in part.faces.reshape(-1)]
    entry: dict[str, Any] = {
        "part_name": part.part_name,
        "material_key": part.material_key,
        "watertight": bool(part.watertight),
        "positions": pos_flat,
        "normals": norm_flat,
        "indices": idx_flat,
    }
    if include_scalars and part.scalar_field is not None:
        entry["scalars"] = [round(float(s), 3) for s in part.scalar_field]
    return entry


def _build_viewer_pose_entry(assembly: StudioAssembly) -> dict[str, Any]:
    l1m = assembly.metrics["layer1"]
    l2m = assembly.metrics["layer2"]
    l3m = assembly.metrics["layer3"]
    l4m = assembly.metrics["layer4"]

    l2_meshes = assembly.layers[2]
    max_abs_strain = max(
        (float(np.max(np.abs(m.scalar_field))) for m in l2_meshes if m.scalar_field is not None),
        default=0.0,
    )

    flat_metrics: dict[str, Any] = {
        "layer1": l1m,
        "layer2": l2m,
        "layer3": l3m,
        "layer4": l4m,
        "total_vertices": assembly.metrics["total_vertices"],
        "total_triangles": assembly.metrics["total_triangles"],
        "layer4_min_clearance_mm": round(float(l4m["min_clearance_mm"]), 4),
        "layer3_min_clearance_mm": round(float(l3m["min_clearance_mm"]), 4),
        "layer2_load_delta_l2_mm": round(float(l2m["load_l2_delta_mm"]), 4),
        "layer2_max_delta_mm": round(float(l2m["load_max_delta_mm"]), 4),
        "layer2_max_abs_strain": round(max_abs_strain, 4),
        "layer2_volume_error_ratio": round(float(l2m["max_volume_rel_error"]), 6),
    }

    layers_dict: dict[str, list[dict[str, Any]]] = {}
    for lid in (1, 2, 3, 4):
        include_scalars = lid in (2, 4)
        layers_dict[str(lid)] = [_serialize_viewer_part(p, include_scalars) for p in assembly.layers[lid]]

    landmarks_rounded = {
        k: [round(float(c), 2) for c in coords]
        for k, coords in assembly.landmarks_mm.items()
    }
    com_rounded = [round(float(c), 2) for c in l1m["overall_com_mm"]]

    return {
        "pose": assembly.pose.to_dict(),
        "landmarks_mm": landmarks_rounded,
        "com_mm": com_rounded,
        "metrics": flat_metrics,
        "layers": layers_dict,
    }


def build_viewer_bundle(
    bundle: MorphogenesisInputBundle,
    *,
    pose_names: tuple[str, ...] = tuple(POSE_PRESETS.keys()),
    default_pose: str = "contrapposto_flex",
    layer3_grid_pitch_mm: float = 5.4,
    plate_url_prefix: str = "./assets/plates/",
    portrait_path: str = "./assets/zoe-official-portrait.jpg",
    precomputed_assemblies: dict[str, StudioAssembly] | None = None,
) -> dict[str, Any]:
    """Build compact WebGL2 studio payload matching viewer/viewer.js schema across all poses."""
    prefix = plate_url_prefix.rstrip("/")
    plates = [
        {
            "id": spec["id"],
            "title": spec["title"],
            "caption": spec["caption"],
            "src": f"{prefix}/{spec['filename']}",
        }
        for spec in PLATE_CATALOG
    ]

    poses_payload: dict[str, Any] = {}
    for pose_name in pose_names:
        if precomputed_assemblies and pose_name in precomputed_assemblies:
            asm = precomputed_assemblies[pose_name]
        else:
            asm = _assemble_for_viewer_pose(
                bundle,
                PoseState.from_preset(pose_name),
                layer3_grid_pitch_mm=layer3_grid_pitch_mm,
            )
        poses_payload[pose_name] = _build_viewer_pose_entry(asm)

    council_json = {k: {ck: (list(cv) if isinstance(cv, tuple) else cv) for ck, cv in v.items()} for k, v in COUNCIL_ROLES.items()}

    payload: dict[str, Any] = {
        "contract_id": CONTRACT_ID,
        "upstream_contract_id": bundle.upstream_contract_id,
        "upstream_source_mode": bundle.source_mode,
        "constitutional_flags": dict(CONSTITUTIONAL_FLAGS),
        "council_roles": council_json,
        "portrait_path": portrait_path,
        "plates": plates,
        "default_pose": default_pose if default_pose in poses_payload else next(iter(poses_payload)),
        "poses": poses_payload,
    }
    violations = check_no_em_dash_or_ai_branding(payload)
    if violations:
        raise ValueError("Viewer bundle failed hygiene check: " + "; ".join(violations))
    return payload


def write_viewer_bundle(
    bundle: MorphogenesisInputBundle,
    viewer_dir: Path,
    *,
    pose_names: tuple[str, ...] = tuple(POSE_PRESETS.keys()),
    default_pose: str = "contrapposto_flex",
    layer3_grid_pitch_mm: float = 5.4,
    plate_url_prefix: str = "./assets/plates/",
    portrait_path: str = "./assets/zoe-official-portrait.jpg",
    precomputed_assemblies: dict[str, StudioAssembly] | None = None,
) -> dict[str, Any]:
    """Write viewer/atelier_bundle.json and viewer/atelier-data.js cleanly."""
    viewer_dir.mkdir(parents=True, exist_ok=True)
    payload = build_viewer_bundle(
        bundle,
        pose_names=pose_names,
        default_pose=default_pose,
        layer3_grid_pitch_mm=layer3_grid_pitch_mm,
        plate_url_prefix=plate_url_prefix,
        portrait_path=portrait_path,
        precomputed_assemblies=precomputed_assemblies,
    )

    compact_json = json.dumps(payload, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    json_path = viewer_dir / "atelier_bundle.json"
    js_path = viewer_dir / "atelier-data.js"

    json_path.write_text(compact_json, encoding="utf-8")
    js_path.write_text(f"window.ZOE_ATELIER_DATA={compact_json};\n", encoding="utf-8")

    pose_summaries = {
        pname: {
            "total_vertices": pdata["metrics"]["total_vertices"],
            "total_triangles": pdata["metrics"]["total_triangles"],
            "layer3_min_clearance_mm": pdata["metrics"]["layer3_min_clearance_mm"],
            "layer4_min_clearance_mm": pdata["metrics"]["layer4_min_clearance_mm"],
        }
        for pname, pdata in payload["poses"].items()
    }

    return {
        "json_path": str(json_path),
        "js_path": str(js_path),
        "json_bytes": json_path.stat().st_size,
        "js_bytes": js_path.stat().st_size,
        "default_pose": payload["default_pose"],
        "poses": pose_summaries,
        "plate_count": len(payload["plates"]),
    }
