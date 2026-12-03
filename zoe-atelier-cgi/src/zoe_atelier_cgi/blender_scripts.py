"""Pure-Python generator for Blender 4.x-safe studio scene and multi-pass plate render scripts."""

from __future__ import annotations

import ast
import shutil
from pathlib import Path
from typing import Any

from .constants import CONSTITUTIONAL_FLAGS, CONTRACT_ID, MATERIAL_PALETTES
from .provenance import check_no_em_dash_or_ai_branding


def _render_blender_studio_scene_source() -> str:
    l1 = MATERIAL_PALETTES["mat_layer1_osteology"]
    l2 = MATERIAL_PALETTES["mat_layer2_ecorche"]
    l3 = MATERIAL_PALETTES["mat_layer3_surface"]
    l4 = MATERIAL_PALETTES["mat_layer4_drapery"]

    return f'''"""Zoe Da Vinci 4-Layer Atelier Studio - Blender 4.x Scene Builder ({CONTRACT_ID}).

Usage:
    blender --background --python artifacts/blender/blender_studio_scene.py -- \\
        --bundle viewer/atelier_bundle.json --gltf artifacts/zoe_atelier_4layer.gltf \\
        --save-blend artifacts/blender/zoe_atelier_studio.blend

Constitutional Guardrails:
    advisory_only={CONSTITUTIONAL_FLAGS["advisory_only"]}
    clinical_action_authorized={CONSTITUTIONAL_FLAGS["clinical_action_authorized"]}
    brand_identity={CONSTITUTIONAL_FLAGS["brand_identity"]}
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import mathutils


COLLECTION_NAMES = {{
    1: "Layer1_Osteology",
    2: "Layer2_Ecorche",
    3: "Layer3_Surface",
    4: "Layer4_Drapery",
}}

MATERIAL_SPECS = {{
    "mat_layer1_osteology": {{
        "name": "{l1['name']}",
        "rgba": {tuple(float(x) for x in l1['rgba'])},
        "roughness": {float(l1['roughness'])},
        "metallic": {float(l1['metallic'])},
        "subsurface": {float(l1['subsurface'])},
        "specular": 0.42,
    }},
    "mat_layer2_ecorche": {{
        "name": "{l2['name']}",
        "rgba": {tuple(float(x) for x in l2['rgba'])},
        "roughness": {float(l2['roughness'])},
        "metallic": {float(l2['metallic'])},
        "subsurface": {float(l2['subsurface'])},
        "specular": 0.45,
    }},
    "mat_layer3_surface": {{
        "name": "{l3['name']}",
        "rgba": {tuple(float(x) for x in l3['rgba'])},
        "roughness": {float(l3['roughness'])},
        "metallic": {float(l3['metallic'])},
        "subsurface": {float(l3['subsurface'])},
        "specular": 0.48,
    }},
    "mat_layer4_drapery": {{
        "name": "{l4['name']}",
        "rgba": {tuple(float(x) for x in l4['rgba'])},
        "roughness": {float(l4['roughness'])},
        "metallic": {float(l4['metallic'])},
        "subsurface": {float(l4['subsurface'])},
        "specular": 0.25,
    }},
}}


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

    mesh_name = f"{{pose_name}}_L{{layer_id}}_{{part['part_name']}}"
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
    layer_cols = {{lid: ensure_collection(name) for lid, name in COLLECTION_NAMES.items()}}
    mats = {{key: assign_principled_bsdf(key) for key in MATERIAL_SPECS}}

    created_poses = []
    if bundle_path is not None and bundle_path.is_file():
        payload = json.loads(bundle_path.read_text(encoding="utf-8"))
        default_pose = payload.get("default_pose", "contrapposto_flex")
        for pose_name, pose_entry in payload.get("poses", {{}}).items():
            created_poses.append(pose_name)
            pose_cols = {{}}
            for lid, cname in COLLECTION_NAMES.items():
                pcol = ensure_collection(f"{{cname}}_{{pose_name}}", parent=layer_cols[lid])
                pcol.hide_viewport = pose_name != default_pose
                pcol.hide_render = pose_name != default_pose
                pose_cols[lid] = pcol
            for lid in (1, 2, 3, 4):
                for part in pose_entry.get("layers", {{}}).get(str(lid), []):
                    mat_key = part.get("material_key", f"mat_layer{{lid}}_osteology")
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
    return {{"poses": created_poses, "collections": list(COLLECTION_NAMES.values())}}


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
'''


def _render_blender_render_plates_source() -> str:
    return f'''"""Zoe Da Vinci 4-Layer Atelier Studio - Headless Blender Plate Renderer ({CONTRACT_ID}).

Usage:
    blender --background --python artifacts/blender/blender_render_plates.py -- \\
        --bundle viewer/atelier_bundle.json --outdir evidence
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import bpy

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import blender_studio_scene as studio  # noqa: E402


def configure_render_engine(width: int = 1600, height: int = 1100) -> None:
    scene = bpy.context.scene
    available = {{e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}}
    if "CYCLES" in available:
        scene.render.engine = "CYCLES"
        scene.cycles.samples = 64
        scene.cycles.use_denoising = True
    elif "BLENDER_EEVEE_NEXT" in available:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in available:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"


def set_layer_visibility(active_layers: set[int], active_pose: str = "contrapposto_flex") -> None:
    for lid, cname in studio.COLLECTION_NAMES.items():
        col = bpy.data.collections.get(cname)
        if col is None:
            continue
        col.hide_render = lid not in active_layers
        for child in col.children:
            is_pose = child.name.endswith("_" + active_pose)
            child.hide_render = (not is_pose) or (lid not in active_layers)


def render_studio_plates(bundle_path: Path, gltf_path: Path, outdir: Path) -> list[str]:
    studio.build_scene(bundle_path, gltf_path)
    configure_render_engine()
    outdir.mkdir(parents=True, exist_ok=True)

    plate_configs = [
        ("plate_01_blender_sepia_study.png", {{1, 2, 3}}, "vitruvian_neutral"),
        ("plate_02_blender_clay_maquette.png", {{1, 3}}, "contrapposto_flex"),
        ("plate_03_blender_ecorche.png", {{1, 2}}, "contrapposto_flex"),
        ("plate_04_blender_draped.png", {{3, 4}}, "contrapposto_flex"),
    ]
    rendered: list[str] = []
    for filename, layers, pose_name in plate_configs:
        set_layer_visibility(layers, pose_name)
        out_path = outdir / filename
        bpy.context.scene.render.filepath = str(out_path)
        bpy.ops.render.render(write_still=True)
        rendered.append(str(out_path))
    return rendered


def parse_args(argv: list[str]) -> argparse.Namespace:
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    parser = argparse.ArgumentParser(description="Render Zoe Atelier plates via Blender.")
    parser.add_argument("--bundle", type=Path, default=Path("viewer/atelier_bundle.json"))
    parser.add_argument("--gltf", type=Path, default=Path("artifacts/zoe_atelier_4layer.gltf"))
    parser.add_argument("--outdir", type=Path, default=Path("evidence"))
    return parser.parse_args(argv)


def main() -> None:
    args = parse_args(sys.argv)
    paths = render_studio_plates(args.bundle, args.gltf, args.outdir)
    print("Rendered Blender plates:", paths)


if __name__ == "__main__":
    main()
'''


def validate_blender_script(path: Path) -> dict[str, Any]:
    """Verify AST validity, Blender 4.x safe patterns, and zero em-dash or branding violations."""
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    violations = check_no_em_dash_or_ai_branding(source, _path=path.name)
    if violations:
        raise ValueError(f"Blender script {path} failed hygiene check: {violations}")
    if "import_scene.obj" in source:
        raise ValueError(f"Blender script {path} must not use removed Blender 3.x import_scene.obj")
    return {
        "path": str(path),
        "bytes": path.stat().st_size,
        "ast_valid": True,
        "ast_nodes": sum(1 for _ in ast.walk(tree)),
        "hygiene_clean": True,
    }


def generate_blender_scripts(blender_dir: Path) -> dict[str, Any]:
    """Generate and validate Blender 4.x studio scene and plate-rendering Python scripts."""
    blender_dir.mkdir(parents=True, exist_ok=True)
    scene_path = blender_dir / "blender_studio_scene.py"
    render_path = blender_dir / "blender_render_plates.py"

    scene_src = _render_blender_studio_scene_source()
    render_src = _render_blender_render_plates_source()

    scene_path.write_text(scene_src, encoding="utf-8")
    render_path.write_text(render_src, encoding="utf-8")

    scene_info = validate_blender_script(scene_path)
    render_info = validate_blender_script(render_path)
    blender_bin = shutil.which("blender")

    return {
        "blender_installed": blender_bin is not None,
        "blender_executable": blender_bin or "",
        "scripts": {
            "blender_studio_scene.py": scene_info,
            "blender_render_plates.py": render_info,
        },
    }
