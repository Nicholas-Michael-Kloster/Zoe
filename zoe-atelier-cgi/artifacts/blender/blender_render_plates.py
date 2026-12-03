"""Zoe Da Vinci 4-Layer Atelier Studio - Headless Blender Plate Renderer (zoe-atelier-cgi/v1).

Usage:
    blender --background --python artifacts/blender/blender_render_plates.py -- \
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
    available = {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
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
        ("plate_01_blender_sepia_study.png", {1, 2, 3}, "vitruvian_neutral"),
        ("plate_02_blender_clay_maquette.png", {1, 3}, "contrapposto_flex"),
        ("plate_03_blender_ecorche.png", {1, 2}, "contrapposto_flex"),
        ("plate_04_blender_draped.png", {3, 4}, "contrapposto_flex"),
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
