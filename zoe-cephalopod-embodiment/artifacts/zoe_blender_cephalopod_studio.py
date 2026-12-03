"""Zoe Cephalopod 4D Embodiment - Blender Studio Scene Script (zoe-cephalopod-embodiment/v1).

Run headless or interactive when Blender is installed:
    blender --background --python zoe_blender_cephalopod_studio.py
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
    glb_path = os.path.join(here, "zoe_cephalopod_body.glb")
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
