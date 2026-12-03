"""
Zoe Anatomia Vitruviana 4D - 1-Click Blender Studio Scene Script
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

# Organize imported anatomical layers into clean Da Vinci Collections
for name in ("Layer1_Osteology", "Layer2_Myology_Ecorche", "Layer3_Anatomical_Envelope", "Layer4_4D_Auxetic_Drapery"):
    obj = bpy.data.objects.get(name)
    if obj:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.shade_smooth()

# Rembrandt 3-Point Renaissance Atelier Lighting
def add_light(name, loc, energy, color, size=1.2):
    data = bpy.data.lights.new(name=name, type="AREA")
    data.energy = energy
    data.color = color
    data.size = size
    obj = bpy.data.objects.new(name=name, object_data=data)
    obj.location = loc
    bpy.context.collection.objects.link(obj)
    return obj

add_light("Key_Warm_Gold", (2.2, -2.4, 2.5), 180.0, (1.0, 0.91, 0.78), 1.4)
add_light("Rim_Ruby_Rose", (-2.0, 2.0, 2.2), 110.0, (0.95, 0.36, 0.44), 1.1)
add_light("Fill_Cool_Vellum", (-2.2, -1.8, 1.3), 60.0, (0.78, 0.86, 1.0), 2.0)

cam_data = bpy.data.cameras.new("Atelier_Camera")
cam_data.lens = 65.0
cam_obj = bpy.data.objects.new("Atelier_Camera", cam_data)
cam_obj.location = (0.0, -3.4, 1.05)
cam_obj.rotation_euler = (math.radians(86.0), 0.0, 0.0)
bpy.context.collection.objects.link(cam_obj)
scene.camera = cam_obj
print("Zoe Anatomia Vitruviana 4D loaded cleanly in Blender.")
