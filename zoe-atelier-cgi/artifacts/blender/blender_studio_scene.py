"""Zoe Da Vinci 4-Layer Atelier Studio - Blender 4.x Scene Builder (zoe-atelier-cgi/v1).

Usage:
    blender --background --python artifacts/blender/blender_studio_scene.py -- \
        --bundle viewer/atelier_bundle.json --gltf artifacts/zoe_atelier_4layer.gltf \
        --save-blend artifacts/blender/zoe_atelier_studio.blend

Constitutional Guardrails:
    advisory_only=True
    clinical_action_authorized=False
    brand_identity=Creative Intelligence
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils


COLLECTION_NAMES = {
    1: "Layer1_Osteology",
    2: "Layer2_Ecorche",
    3: "Layer3_Surface",
    4: "Layer4_Drapery",
}

MATERIAL_SPECS = {
    "mat_layer1_osteology": {
        "name": "Aged Ivory Osteology",
        "rgba": (0.878, 0.824, 0.714, 1.0),
        "roughness": 0.55,
        "metallic": 0.05,
        "subsurface": 0.05,
        "specular": 0.42,
    },
    "mat_layer2_ecorche": {
        "name": "Sanguine Myology Ecorche",
        "rgba": (0.678, 0.22, 0.192, 1.0),
        "roughness": 0.48,
        "metallic": 0.0,
        "subsurface": 0.22,
        "specular": 0.45,
    },
    "mat_layer3_surface": {
        "name": "Archival Terracotta Alabaster",
        "rgba": (0.835, 0.725, 0.635, 1.0),
        "roughness": 0.42,
        "metallic": 0.0,
        "subsurface": 0.18,
        "specular": 0.48,
    },
    "mat_layer4_drapery": {
        "name": "Renaissance Linen Mantle",
        "rgba": (0.914, 0.875, 0.796, 1.0),
        "roughness": 0.82,
        "metallic": 0.0,
        "subsurface": 0.08,
        "specular": 0.25,
    },
}


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def ensure_collection(name: str, parent=None):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        target_parent = parent if parent is not None else bpy.context.scene.collection
        target_parent.children.link(col)
    return col


def assign_principled_bsdf(mat_key: str) -> bpy.types.Material:
    existing = bpy.data.materials.get(mat_key)
    if existing is not None:
        return existing

    spec = MATERIAL_SPECS.get(mat_key, MATERIAL_SPECS["mat_layer3_surface"])
    mat = bpy.data.materials.new(name=mat_key)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    out_node.location = (300, 0)
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)
    links.new(bsdf.outputs["Surface"], out_node.inputs["Surface"])

    if "Base Color" in bsdf.inputs:
        bsdf.inputs["Base Color"].default_value = spec["rgba"]
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = spec["roughness"]
    if "Metallic" in bsdf.inputs:
        bsdf.inputs["Metallic"].default_value = spec["metallic"]
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = spec["specular"]
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = spec["specular"]
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = spec["subsurface"]
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = spec["subsurface"]
    return mat


def create_mesh_object(part: dict, pose_name: str, layer_id: int, collection, mat) -> bpy.types.Object:
    pos = part["positions"]
    idx = part["indices"]
    verts = [(pos[i] * 0.001, pos[i + 1] * 0.001, pos[i + 2] * 0.001) for i in range(0, len(pos), 3)]
    faces = [(idx[i], idx[i + 1], idx[i + 2]) for i in range(0, len(idx), 3)]

    mesh_name = f"{pose_name}_L{layer_id}_{part['part_name']}"
    mesh = bpy.data.meshes.new(name=mesh_name)
    mesh.from_pydata(verts, [], faces)
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    if "scalars" in part and part["scalars"]:
        scalars = part["scalars"]
        color_attr = mesh.color_attributes.new(name="AtelierScalar", type="FLOAT_COLOR", domain="POINT")
        for vi, s_val in enumerate(scalars):
            t = max(-1.0, min(1.0, float(s_val)))
            if t < 0.0:
                u = t + 1.0
                r = 0.16 + (0.86 - 0.16) * u
                g = 0.36 + (0.64 - 0.36) * u
                b = 0.78 + (0.24 - 0.78) * u
            else:
                r = 0.86 + (0.78 - 0.86) * t
                g = 0.64 + (0.12 - 0.64) * t
                b = 0.24 + (0.20 - 0.24) * t
            color_attr.data[vi].color = (r, g, b, 1.0)

    obj = bpy.data.objects.new(mesh_name, mesh)
    obj.data.materials.append(mat)
    collection.objects.link(obj)
    return obj


def setup_chiaroscuro_lighting_and_camera() -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    studio_col = ensure_collection("Studio_Rig")

    lights = []
    light_defs = [
        ("Key_Warm_Chiaroscuro", (0.85, 0.95, 0.80), 42.0, 0.45, (1.00, 0.94, 0.84)),
        ("Fill_Cool_Vellum", (-0.95, 0.45, 0.25), 18.0, 0.75, (0.78, 0.88, 1.00)),
        ("Rim_Backlight_Amber", (0.15, -1.10, 0.55), 32.0, 0.40, (0.98, 0.82, 0.56)),
    ]
    target = mathutils.Vector((0.0, 0.0, -0.135))
    for name, loc, energy, size, color in light_defs:
        ldata = bpy.data.lights.new(name=name, type="AREA")
        ldata.energy = energy
        ldata.size = size
        ldata.color = color
        lobj = bpy.data.objects.new(name, ldata)
        lobj.location = loc
        direction = (target - lobj.location).normalized()
        lobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        studio_col.objects.link(lobj)
        lights.append(lobj)

    cam_data = bpy.data.cameras.new("Atelier_Turntable_Cam")
    cam_data.lens = 58.0
    cam_obj = bpy.data.objects.new("Atelier_Turntable_Cam", cam_data)
    cam_obj.location = (0.52, 0.78, 0.04)
    cam_dir = (target - cam_obj.location).normalized()
    cam_obj.rotation_euler = cam_dir.to_track_quat("-Z", "Y").to_euler()
    studio_col.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    return cam_obj, lights


def build_scene(bundle_path: Path | None, gltf_path: Path | None) -> dict[str, list[str]]:
    clear_scene()
    layer_cols = {lid: ensure_collection(name) for lid, name in COLLECTION_NAMES.items()}
    mats = {key: assign_principled_bsdf(key) for key in MATERIAL_SPECS}

    created_poses = []
    if bundle_path is not None and bundle_path.is_file():
        payload = json.loads(bundle_path.read_text(encoding="utf-8"))
        default_pose = payload.get("default_pose", "contrapposto_flex")
        for pose_name, pose_entry in payload.get("poses", {}).items():
            created_poses.append(pose_name)
            pose_cols = {}
            for lid, cname in COLLECTION_NAMES.items():
                pcol = ensure_collection(f"{cname}_{pose_name}", parent=layer_cols[lid])
                pcol.hide_viewport = pose_name != default_pose
                pcol.hide_render = pose_name != default_pose
                pose_cols[lid] = pcol
            for lid in (1, 2, 3, 4):
                for part in pose_entry.get("layers", {}).get(str(lid), []):
                    mat_key = part.get("material_key", f"mat_layer{lid}_osteology")
                    mat = mats.get(mat_key, mats["mat_layer3_surface"])
                    create_mesh_object(part, pose_name, lid, pose_cols[lid], mat)
    elif gltf_path is not None and gltf_path.is_file():
        bpy.ops.import_scene.gltf(filepath=str(gltf_path))
        created_poses.append("contrapposto_flex")
    else:
        raise FileNotFoundError("Provide either --bundle viewer/atelier_bundle.json or --gltf artifacts/zoe_atelier_4layer.gltf")

    setup_chiaroscuro_lighting_and_camera()
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    return {"poses": created_poses, "collections": list(COLLECTION_NAMES.values())}


def parse_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Build Zoe Da Vinci 4-Layer Studio Blender scene.")
    parser.add_argument("--bundle", type=Path, default=Path("viewer/atelier_bundle.json"))
    parser.add_argument("--gltf", type=Path, default=Path("artifacts/zoe_atelier_4layer.gltf"))
    parser.add_argument("--save-blend", type=Path, default=None)
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args(sys.argv)
    summary = build_scene(args.bundle, args.gltf)
    if args.save_blend is not None:
        args.save_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend))
    print("Zoe Atelier Blender scene ready:", json.dumps(summary))


if __name__ == "__main__":
    main()
