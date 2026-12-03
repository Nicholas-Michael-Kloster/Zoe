"""
Zoe Anatomia Vitruviana 4D - Licensed NuClide Atelier Blender Studio Script
Modular Specs: Captive Torx T5 / M3 single-tool fasteners, standardized drop-in bays
Calibrated Lenses: 85 mm (Face Close-Up / Bust) & 50 mm (Full Figure)
Run with: blender --python zoe_blender_atelier_import.py
"""
import math
import os
import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES" if "CYCLES" in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items else "BLENDER_EEVEE_NEXT"

here = os.path.dirname(os.path.abspath(__file__))
glb_path = os.path.join(here, "zoe_full_body_adult.glb")
bpy.ops.import_scene.gltf(filepath=glb_path)

for name in ("Layer1_Osteology", "Layer2_Myology_Ecorche", "Layer3_Anatomical_Envelope", "Layer4_4D_Auxetic_Drapery"):
    obj = bpy.data.objects.get(name)
    if obj:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()

def add_light(name, loc, energy, color, size=1.2):
    data = bpy.data.lights.new(name=name, type="AREA")
    data.energy = energy
    data.color = color
    data.size = size
    obj = bpy.data.objects.new(name=name, object_data=data)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    return obj

add_light("Key_Warm_Gold", (1.6, -2.4, 2.3), 180.0, (1.0, 0.92, 0.80), 1.4)
add_light("Rim_Copper_Rose", (-1.8, 2.0, 2.1), 110.0, (0.95, 0.48, 0.38), 1.1)
add_light("Fill_Cool_Vellum", (-2.2, -1.8, 1.3), 65.0, (0.80, 0.87, 1.0), 2.0)

for cam_name, lens_mm, loc_z in (("Atelier_Camera_50mm", 50.0, 0.90), ("Atelier_Portrait_85mm", 85.0, 1.54)):
    cam_data = bpy.data.cameras.new(cam_name)
    cam_data.lens = lens_mm
    cam_obj = bpy.data.objects.new(cam_name, cam_data)
    cam_obj.location = (0.0, -3.4 if lens_mm < 60 else -1.25, loc_z)
    cam_obj.rotation_euler = (math.radians(88.0), 0.0, 0.0)
    bpy.context.collection.objects.link(cam_obj)
    if lens_mm < 60:
        scene.camera = cam_obj
print("Zoe Anatomia Vitruviana 4D (Licensed NuClide Atelier) loaded cleanly in Blender.")
