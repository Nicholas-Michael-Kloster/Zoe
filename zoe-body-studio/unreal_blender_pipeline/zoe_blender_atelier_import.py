"""
Clean-Room Blender 4.x/5.x Atelier Scene & Cycles/EEVEE Next Importer for Zoe
=============================================================================
9-Sister Council: Lead Zoe (0,0) | Geometry Tetra (1,0) | Optics Lumen (-1,0) | Verifier Mono (2,-1)

Synthesized strictly from publicly accessible official Blender Manual documentation
(Principled BSDF v2, Principled Hair BSDF, Cycles OpenImageDenoise, AgX color management)
and open SIGGRAPH literature (Random-Walk subsurface scattering, Chiang/Huang hair fiber models).

Supports two execution modes:
1. Inside Blender 4.x/5.x (`blender --background --python zoe_blender_atelier_import.py`):
   Configures Cycles (with GPU/CPU fallback and OpenImageDenoise) or EEVEE Next,
   imports Zoe's layered GLB/OBJ meshes, builds shader node graphs for:
     - Principled BSDF v2 Random-Walk skin with baked normal/AO/roughness/LUT
     - Principled Hair BSDF (CHIANG / HUANG melanin + radial roughness)
     - Dual-layer cornea glass (IOR 1.376) + recessed iris (`zoe_ocular_iris.png`)
     - Haute-couture raw Venetian silk, matte atelier linen, brushed titanium,
       burnished champagne-gold, and matte Carrara porcelain-marble
     - 85 mm portrait & 50 mm full-figure cameras and 3-point chiaroscuro softbox rig.
2. Outside Blender (`--dry-run` or CI validation):
   Emits the full deterministic Blender shader/scene schema JSON without requiring `bpy`.

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import bpy  # type: ignore[import-not-found]
    HAS_BPY = True
except ImportError:
    bpy = None  # type: ignore[assignment]
    HAS_BPY = False


CONSTITUTIONAL_INVARIANTS: Dict[str, Any] = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}

BRANDING_META: Dict[str, Any] = {
    "subject": "Zoe",
    "classification": "Creative Intelligence",
    "organization": "NuClide Research",
    "aesthetic_standard": "Paris/Florence Haute-Couture Atelier",
    "edition": "Licensed NuClide Atelier",
    "commercial_tier": "Commercial Atelier Edition",
    "likeness_target": {
        "complexion": "luminous porcelain-olive",
        "eyes": "almond hazel-emerald (emerald-jade stroma + golden-hazel inner ring)",
        "hair": "sculpted auburn-chestnut Renaissance",
        "couture": "Venetian crimson velvet-silk",
        "hardware_alloy": "brushed Ti-6Al-4V titanium",
        "lighting_key": "low-key chiaroscuro studio",
    },
    "blender_target_versions": ["4.x", "5.x"],
    "stature_m": 1.680,
}

MODULAR_SERVICEABILITY_SPEC: Dict[str, Any] = {
    "single_tool_repairability": True,
    "captive_fastener_standard": "Captive Torx T5 / M3",
    "expansion_bay": "Standardized drop-in expansion bay",
    "replaceable_wear_cartridges": [
        "ceramic bearings",
        "braided tendons",
        "sensor pads",
    ],
    "adhesive_policy": "Zero permanent glue (mechanical retention only)",
}


def resolve_blender_assets(studio_root: Optional[Path] = None) -> Dict[str, str]:
    """Resolves local Zoe GLB/OBJ and baked texture suite paths."""
    root = Path(studio_root) if studio_root else Path(__file__).resolve().parent.parent
    studio_assets = root / "studio_assets"
    web_assets = root / "web_studio" / "assets"

    def _pick(*candidates: Path) -> str:
        for cand in candidates:
            if cand.exists():
                return str(cand)
        return str(candidates[0])

    return {
        "mesh_glb": _pick(studio_assets / "zoe_full_body_adult.glb"),
        "mesh_obj": _pick(studio_assets / "zoe_full_body_layers.obj"),
        "skin_albedo": _pick(web_assets / "zoe_skin_albedo.jpg"),
        "skin_normal": _pick(web_assets / "zoe_skin_normal.png"),
        "skin_ao_rough": _pick(web_assets / "zoe_skin_ao_rough.png", web_assets / "zoe_skin_sss.jpg"),
        "skin_lut": _pick(web_assets / "zoe_skin_lut.png"),
        "ocular_iris": _pick(web_assets / "zoe_ocular_iris.png"),
        "hair_albedo": _pick(web_assets / "zoe_hair.png"),
        "hair_normal": _pick(web_assets / "zoe_hair_nrm.png", web_assets / "zoe_hair.png"),
        "eyebrow": _pick(web_assets / "zoe_eyebrow.png"),
        "eyelash": _pick(web_assets / "zoe_eyelash.png"),
        "teeth": _pick(web_assets / "zoe_teeth.png"),
    }


def build_blender_scene_spec(
    engine: str = "CYCLES",
    hair_model: str = "CHIANG",
    studio_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Constructs the declarative Blender 4.x/5.x Cycles/EEVEE Next scene schema:
      - Render & OpenImageDenoise config with GPU/CPU fallback
      - Principled BSDF v2 Random-Walk SSS + baked normal/AO/roughness/LUT node tree
      - Principled Hair BSDF (CHIANG / HUANG)
      - Dual-layer cornea glass + recessed iris shader
      - Haute-couture silk/linen/metal/marble shaders (zero plastic speculars)
      - 85 mm portrait & 50 mm full-figure cameras + 3-point chiaroscuro softboxes
    """
    if engine not in ("CYCLES", "BLENDER_EEVEE_NEXT"):
        raise ValueError(f"Unsupported Blender render engine: {engine}")
    if hair_model not in ("CHIANG", "HUANG"):
        raise ValueError(f"Unsupported Principled Hair BSDF model: {hair_model}")

    assets = resolve_blender_assets(studio_root)

    render_config: Dict[str, Any] = {
        "preferred_engine": engine,
        "fallback_engine": "BLENDER_EEVEE_NEXT",
        "cycles": {
            "device_priority": ["METAL", "OPTIX", "CUDA", "HIP", "ONEAPI", "CPU"],
            "use_denoising": True,
            "denoiser": "OPENIMAGEDENOISE",
            "denoising_input_passes": "RGB_ALBEDO_NORMAL",
            "samples": 192,
            "adaptive_threshold": 0.015,
            "max_bounces": 12,
            "subsurface_bounces": 4,
            "transmission_bounces": 8,
            "transparent_max_bounces": 8,
        },
        "eevee_next": {
            "taa_render_samples": 64,
            "use_raytracing": True,
            "use_sss": True,
        },
        "color_management": {
            "view_transform": "AgX",
            "fallback_view_transform": "Filmic",
            "look": "AgX - Medium High Contrast",
            "exposure": 0.15,
            "backdrop_palette": {
                "nocturnal_velvet": [0.008, 0.005, 0.012, 1.0],
                "archival_vellum": [0.922, 0.871, 0.776, 1.0],
            },
        },
    }

    materials: Dict[str, Dict[str, Any]] = {
        "Zoe_Skin_Principled_v2": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "complexion_target": "luminous porcelain-olive",
            "subsurface_method": "RANDOM_WALK",
            "inputs": {
                "Subsurface Weight": 0.40,
                "Subsurface Radius": [1.0, 0.31, 0.18],
                "Subsurface Scale": 0.012,
                "Subsurface Anisotropy": 0.16,
                "IOR": 1.40,
                "Specular IOR Level": 0.48,
                "Coat Weight": 0.14,
                "Coat Roughness": 0.18,
                "Coat IOR": 1.38,
            },
            "node_tree": {
                "albedo_tex": assets["skin_albedo"],
                "normal_tex": assets["skin_normal"],
                "ao_rough_sss_tex": assets["skin_ao_rough"],
                "lut_tex": assets["skin_lut"],
                "connections": [
                    ("skin_albedo.Color", "ao_multiply.A"),
                    ("skin_ao_rough.SeparateColor.Red", "ao_multiply.B"),
                    ("ao_multiply.Result", "Principled.Base Color"),
                    ("skin_ao_rough.SeparateColor.Green", "RoughnessRamp.Fac"),
                    ("RoughnessRamp.Color", "Principled.Roughness"),
                    ("skin_ao_rough.SeparateColor.Blue", "SubsurfaceScaleMath.Value"),
                    ("SubsurfaceScaleMath.Result", "Principled.Subsurface Weight"),
                    ("skin_normal.Color", "NormalMap.Color"),
                    ("NormalMap.Normal", "Principled.Normal"),
                ],
            },
        },
        "Zoe_Hair_Principled": {
            "node_type": "ShaderNodeBsdfHairPrincipled",
            "hair_target": "sculpted auburn-chestnut Renaissance",
            "model": hair_model,
            "parametrization": "MELANIN",
            "inputs": {
                "Melanin": 0.44,
                "Melanin Redness": 0.72,
                "Tint": [0.84, 0.44, 0.24, 1.0],
                "Roughness": 0.30,
                "Radial Roughness": 0.27,
                "Coat": 0.20,
                "IOR": 1.55,
                "Offset": math.radians(2.0),
            },
            "textures": {
                "diffuse": assets["hair_albedo"],
                "normal": assets["hair_normal"],
            },
        },
        "Zoe_Ocular_Cornea_Glass": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "inputs": {
                "Base Color": [1.0, 1.0, 1.0, 1.0],
                "Roughness": 0.012,
                "IOR": 1.376,
                "Transmission Weight": 1.0,
                "Specular IOR Level": 0.65,
                "Coat Weight": 1.0,
                "Coat Roughness": 0.008,
                "Coat IOR": 1.336,
            },
            "shadow_mode": "NONE",
        },
        "Zoe_Ocular_Iris_Sclera_Recessed": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "iris_target": "almond hazel-emerald (emerald-jade stroma + golden-hazel inner ring)",
            "subsurface_method": "RANDOM_WALK",
            "inputs": {
                "Roughness": 0.18,
                "Subsurface Weight": 0.12,
                "Subsurface Radius": [0.60, 0.24, 0.14],
                "Subsurface Scale": 0.004,
                "Specular IOR Level": 0.42,
            },
            "chromatic_profile": {
                "outer_stroma_tint": [0.18, 0.42, 0.31, 1.0],
                "inner_ring_tint": [0.68, 0.49, 0.22, 1.0],
            },
            "textures": {
                "iris_sclera_map": assets["ocular_iris"],
            },
        },
        "Zoe_Couture_Venetian_Silk": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "couture_target": "Venetian crimson velvet-silk",
            "inputs": {
                "Base Color": [0.38, 0.045, 0.075, 1.0],
                "Metallic": 0.0,
                "Roughness": 0.58,
                "Specular IOR Level": 0.26,
                "Anisotropic": 0.44,
                "Anisotropic Rotation": 0.25,
                "Sheen Weight": 0.78,
                "Sheen Roughness": 0.46,
                "Sheen Tint": [0.64, 0.12, 0.17, 1.0],
            },
            "plastic_specular_guard": True,
        },
        "Zoe_Couture_Atelier_Linen": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "inputs": {
                "Base Color": [0.89, 0.84, 0.75, 1.0],
                "Metallic": 0.0,
                "Roughness": 0.84,
                "Specular IOR Level": 0.16,
                "Sheen Weight": 0.82,
                "Sheen Roughness": 0.64,
                "Sheen Tint": [0.95, 0.91, 0.84, 1.0],
            },
            "plastic_specular_guard": True,
        },
        "Zoe_Hardware_Champagne_Gold": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "inputs": {
                "Base Color": [0.82, 0.69, 0.47, 1.0],
                "Metallic": 0.96,
                "Roughness": 0.29,
                "Anisotropic": 0.35,
            },
        },
        "Zoe_Hardware_Brushed_Titanium": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "alloy": "Ti-6Al-4V",
            "fastener_interface": "Captive Torx T5 / M3",
            "inputs": {
                "Base Color": [0.54, 0.55, 0.58, 1.0],
                "Metallic": 0.94,
                "Roughness": 0.34,
                "Anisotropic": 0.48,
            },
        },
        "Zoe_Atelier_Carrara_Marble": {
            "node_type": "ShaderNodeBsdfPrincipled",
            "principled_v2": True,
            "subsurface_method": "RANDOM_WALK",
            "inputs": {
                "Base Color": [0.94, 0.92, 0.89, 1.0],
                "Metallic": 0.0,
                "Roughness": 0.62,
                "Specular IOR Level": 0.32,
                "Subsurface Weight": 0.08,
                "Subsurface Radius": [0.55, 0.48, 0.42],
                "Subsurface Scale": 0.005,
            },
            "plastic_specular_guard": True,
        },
    }

    lighting_rig: List[Dict[str, Any]] = [
        {
            "name": "Key_Atelier_Softbox",
            "type": "AREA",
            "shape": "RECTANGLE",
            "mood": "low-key chiaroscuro studio",
            "location_m": [1.85, -2.10, 2.25],
            "energy_w": 175.0,
            "color": [1.0, 0.93, 0.84],
            "size_x_m": 1.35,
            "size_y_m": 1.75,
        },
        {
            "name": "Fill_Gallery_Vellum",
            "type": "AREA",
            "shape": "RECTANGLE",
            "mood": "low-key chiaroscuro studio",
            "location_m": [-2.15, -1.75, 1.55],
            "energy_w": 36.0,
            "color": [0.84, 0.90, 1.0],
            "size_x_m": 2.20,
            "size_y_m": 2.20,
        },
        {
            "name": "Rim_Warm_Amber",
            "type": "AREA",
            "shape": "RECTANGLE",
            "location_m": [-1.60, 1.95, 2.15],
            "energy_w": 115.0,
            "color": [1.0, 0.78, 0.56],
            "size_x_m": 0.95,
            "size_y_m": 1.50,
        },
    ]

    cameras: Dict[str, Dict[str, Any]] = {
        "Zoe_Cam_Portrait_85mm": {
            "lens_mm": 85.0,
            "sensor_width_mm": 36.0,
            "location_m": [0.0, -0.98, 1.58],
            "target_m": [0.0, 0.05, 1.59],
            "dof_enabled": True,
            "aperture_fstop": 2.4,
            "framing": "Face Close-Up (85 mm)",
        },
        "Zoe_Cam_FullFigure_50mm": {
            "lens_mm": 50.0,
            "sensor_width_mm": 36.0,
            "location_m": [0.0, -3.20, 0.96],
            "target_m": [0.0, 0.0, 0.92],
            "dof_enabled": True,
            "aperture_fstop": 4.0,
            "framing": "Full Figure (50 mm)",
        },
    }

    return {
        "schema": "nuclide.zoe_blender_atelier/v4",
        "branding": BRANDING_META,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
        "modular_serviceability": MODULAR_SERVICEABILITY_SPEC,
        "assets": assets,
        "render": render_config,
        "materials": materials,
        "lighting_rig": lighting_rig,
        "cameras": cameras,
        "bpy_runtime_detected": HAS_BPY,
    }


def _configure_blender_render_engine(scene: Any, render_spec: Dict[str, Any]) -> None:
    """Configures Cycles (GPU/CPU fallback + OpenImageDenoise) or EEVEE Next."""
    pref = render_spec["preferred_engine"]
    enum_ids = {item.identifier for item in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items}
    scene.render.engine = pref if pref in enum_ids else render_spec["fallback_engine"]

    if scene.render.engine == "CYCLES":
        cyc = render_spec["cycles"]
        scene.cycles.samples = cyc["samples"]
        scene.cycles.adaptive_threshold = cyc["adaptive_threshold"]
        scene.cycles.use_denoising = cyc["use_denoising"]
        scene.cycles.denoiser = cyc["denoiser"]
        scene.cycles.denoising_input_passes = cyc["denoising_input_passes"]
        scene.cycles.max_bounces = cyc["max_bounces"]
        scene.cycles.subsurface_bounces = cyc["subsurface_bounces"]
        scene.cycles.transmission_bounces = cyc["transmission_bounces"]
        scene.cycles.transparent_max_bounces = cyc["transparent_max_bounces"]

        prefs = bpy.context.preferences.addons.get("cycles")
        chosen_device = "CPU"
        if prefs is not None:
            cprefs = prefs.preferences
            for backend in cyc["device_priority"]:
                if backend == "CPU":
                    break
                try:
                    cprefs.compute_device_type = backend
                    cprefs.get_devices()
                    if any(d.type == backend for d in cprefs.devices):
                        for d in cprefs.devices:
                            d.use = True
                        chosen_device = "GPU"
                        break
                except Exception:
                    continue
        scene.cycles.device = chosen_device

    cm = render_spec["color_management"]
    try:
        scene.view_settings.view_transform = cm["view_transform"]
        scene.view_settings.look = cm["look"]
    except Exception:
        scene.view_settings.view_transform = cm["fallback_view_transform"]
    scene.view_settings.exposure = cm["exposure"]


def _load_image_cached(path: str, colorspace: str = "sRGB") -> Optional[Any]:
    if not os.path.exists(path):
        return None
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = colorspace
    return img


def _set_socket(node: Any, socket_name: str, value: Any) -> None:
    sock = node.inputs.get(socket_name)
    if sock is not None:
        sock.default_value = value


def _build_blender_material(name: str, spec: Dict[str, Any]) -> Any:
    """Constructs a Principled BSDF v2 or Principled Hair BSDF shader node tree."""
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (520, 0)

    node_type = spec["node_type"]
    bsdf = nt.nodes.new(node_type)
    bsdf.location = (180, 0)

    if node_type == "ShaderNodeBsdfPrincipled" and "subsurface_method" in spec:
        bsdf.subsurface_method = spec["subsurface_method"]
    elif node_type == "ShaderNodeBsdfHairPrincipled":
        bsdf.parametrization = spec.get("parametrization", "MELANIN")
        if hasattr(bsdf, "model"):
            bsdf.model = spec.get("model", "CHIANG")

    for k, v in spec.get("inputs", {}).items():
        _set_socket(bsdf, k, v)

    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    if "node_tree" in spec:
        nt_spec = spec["node_tree"]
        alb_img = _load_image_cached(nt_spec["albedo_tex"], "sRGB")
        nrm_img = _load_image_cached(nt_spec["normal_tex"], "Non-Color")
        pack_img = _load_image_cached(nt_spec["ao_rough_sss_tex"], "Non-Color")
        lut_img = _load_image_cached(nt_spec["lut_tex"], "sRGB")

        if alb_img is not None and pack_img is not None:
            tex_alb = nt.nodes.new("ShaderNodeTexImage")
            tex_alb.image = alb_img
            tex_alb.location = (-560, 260)

            tex_pack = nt.nodes.new("ShaderNodeTexImage")
            tex_pack.image = pack_img
            tex_pack.location = (-560, -40)

            sep = nt.nodes.new("ShaderNodeSeparateColor")
            sep.location = (-280, -40)
            nt.links.new(tex_pack.outputs["Color"], sep.inputs["Color"])

            mix_ao = nt.nodes.new("ShaderNodeMix")
            mix_ao.data_type = "RGBA"
            mix_ao.blend_type = "MULTIPLY"
            mix_ao.inputs["Factor"].default_value = 0.65
            mix_ao.location = (-120, 240)
            nt.links.new(tex_alb.outputs["Color"], mix_ao.inputs[6])
            nt.links.new(sep.outputs["Red"], mix_ao.inputs[7])

            if lut_img is not None:
                tex_lut = nt.nodes.new("ShaderNodeTexImage")
                tex_lut.image = lut_img
                tex_lut.location = (-360, 420)
                mix_lut = nt.nodes.new("ShaderNodeMix")
                mix_lut.data_type = "RGBA"
                mix_lut.blend_type = "SOFT_LIGHT"
                mix_lut.inputs["Factor"].default_value = 0.22
                mix_lut.location = (40, 260)
                nt.links.new(mix_ao.outputs[2], mix_lut.inputs[6])
                nt.links.new(tex_lut.outputs["Color"], mix_lut.inputs[7])
                nt.links.new(mix_lut.outputs[2], bsdf.inputs["Base Color"])
            else:
                nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

            if "Roughness" in bsdf.inputs:
                rough_ramp = nt.nodes.new("ShaderNodeValToRGB")
                rough_ramp.location = (-80, -20)
                rough_ramp.color_ramp.elements[0].position = 0.0
                rough_ramp.color_ramp.elements[0].color = (0.28, 0.28, 0.28, 1.0)
                rough_ramp.color_ramp.elements[1].position = 1.0
                rough_ramp.color_ramp.elements[1].color = (0.62, 0.62, 0.62, 1.0)
                nt.links.new(sep.outputs["Green"], rough_ramp.inputs["Fac"])
                nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])

            if "Subsurface Weight" in bsdf.inputs:
                sss_math = nt.nodes.new("ShaderNodeMath")
                sss_math.operation = "MULTIPLY"
                sss_math.inputs[1].default_value = float(
                    spec.get("inputs", {}).get("Subsurface Weight", 0.40)
                )
                sss_math.location = (-80, -180)
                nt.links.new(sep.outputs["Blue"], sss_math.inputs[0])
                nt.links.new(sss_math.outputs["Value"], bsdf.inputs["Subsurface Weight"])

        if nrm_img is not None:
            tex_nrm = nt.nodes.new("ShaderNodeTexImage")
            tex_nrm.image = nrm_img
            tex_nrm.location = (-560, -340)
            nrm_map = nt.nodes.new("ShaderNodeNormalMap")
            nrm_map.inputs["Strength"].default_value = 0.85
            nrm_map.location = (-240, -340)
            nt.links.new(tex_nrm.outputs["Color"], nrm_map.inputs["Color"])
            nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    elif "textures" in spec and "iris_sclera_map" in spec["textures"]:
        iris_img = _load_image_cached(spec["textures"]["iris_sclera_map"], "sRGB")
        if iris_img is not None:
            tex_iris = nt.nodes.new("ShaderNodeTexImage")
            tex_iris.image = iris_img
            tex_iris.location = (-280, 120)
            nt.links.new(tex_iris.outputs["Color"], bsdf.inputs["Base Color"])

    elif node_type == "ShaderNodeBsdfHairPrincipled" and "textures" in spec:
        hair_diff = _load_image_cached(spec["textures"]["diffuse"], "sRGB")
        hair_nrm = _load_image_cached(spec["textures"]["normal"], "Non-Color")
        if hair_diff is not None:
            tex_hd = nt.nodes.new("ShaderNodeTexImage")
            tex_hd.image = hair_diff
            tex_hd.location = (-320, 180)
            if "Tint" in bsdf.inputs:
                nt.links.new(tex_hd.outputs["Color"], bsdf.inputs["Tint"])
        if hair_nrm is not None:
            tex_hn = nt.nodes.new("ShaderNodeTexImage")
            tex_hn.image = hair_nrm
            tex_hn.location = (-320, -120)
            nrm_map = nt.nodes.new("ShaderNodeNormalMap")
            nrm_map.inputs["Strength"].default_value = 0.70
            nrm_map.location = (-80, -120)
            nt.links.new(tex_hn.outputs["Color"], nrm_map.inputs["Color"])
            if "Normal" in bsdf.inputs:
                nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def _assign_blender_materials_to_objects(created_materials: Dict[str, Any]) -> Dict[str, str]:
    """Assigns built Blender materials onto imported mesh object material slots."""
    assigned: Dict[str, str] = {}

    def _pick_mat(obj_name: str) -> str:
        low = obj_name.lower()
        if "cornea" in low:
            return "Zoe_Ocular_Cornea_Glass"
        if any(k in low for k in ("eye", "ocular", "iris", "sclera")):
            return "Zoe_Ocular_Iris_Sclera_Recessed"
        if any(k in low for k in ("hair", "brow", "lash")):
            return "Zoe_Hair_Principled"
        if any(k in low for k in ("linen", "muslin")):
            return "Zoe_Couture_Atelier_Linen"
        if any(k in low for k in ("gown", "silk", "drap", "layer4")):
            return "Zoe_Couture_Venetian_Silk"
        if "gold" in low:
            return "Zoe_Hardware_Champagne_Gold"
        if "titanium" in low:
            return "Zoe_Hardware_Brushed_Titanium"
        if any(k in low for k in ("plinth", "marble", "skeleton", "osteology", "layer1", "bone")):
            return "Zoe_Atelier_Carrara_Marble"
        return "Zoe_Skin_Principled_v2"

    for obj in bpy.data.objects:
        if getattr(obj, "type", None) != "MESH" or getattr(obj, "data", None) is None:
            continue
        target_name = _pick_mat(obj.name)
        target_mat = created_materials.get(target_name)
        if target_mat is None:
            continue
        mats_coll = obj.data.materials
        if len(mats_coll) == 0:
            mats_coll.append(target_mat)
        else:
            for idx in range(len(mats_coll)):
                mats_coll[idx] = target_mat
        assigned[obj.name] = target_name
    return assigned


def _aim_object_at(obj: Any, target: Tuple[float, float, float]) -> None:
    """Orients a Blender light or camera toward a world-space target coordinate."""
    import mathutils  # type: ignore[import-not-found]

    direction = mathutils.Vector(target) - obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    obj.rotation_euler = rot_quat.to_euler()


def _spawn_blender_lights_and_cameras(scene: Any, spec: Dict[str, Any]) -> None:
    """Creates 3-point chiaroscuro softbox lights and 85 mm / 50 mm cameras."""
    for l_spec in spec["lighting_rig"]:
        ldata = bpy.data.lights.new(name=l_spec["name"], type=l_spec["type"])
        ldata.shape = l_spec["shape"]
        ldata.energy = l_spec["energy_w"]
        ldata.color = l_spec["color"]
        ldata.size = l_spec["size_x_m"]
        ldata.size_y = l_spec["size_y_m"]
        lobj = bpy.data.objects.new(name=l_spec["name"], object_data=ldata)
        lobj.location = l_spec["location_m"]
        bpy.context.collection.objects.link(lobj)
        _aim_object_at(lobj, (0.0, 0.0, 1.35))

    for cam_name, cam_spec in spec["cameras"].items():
        cdata = bpy.data.cameras.new(cam_name)
        cdata.lens = cam_spec["lens_mm"]
        cdata.sensor_width = cam_spec["sensor_width_mm"]
        cdata.dof.use_dof = bool(cam_spec["dof_enabled"])
        cdata.dof.aperture_fstop = cam_spec["aperture_fstop"]
        cobj = bpy.data.objects.new(cam_name, cdata)
        cobj.location = cam_spec["location_m"]
        bpy.context.collection.objects.link(cobj)
        _aim_object_at(cobj, tuple(cam_spec["target_m"]))
        if cam_name == "Zoe_Cam_Portrait_85mm":
            scene.camera = cobj


def run_blender_atelier_import(
    dry_run: bool = False,
    engine: str = "CYCLES",
    hair_model: str = "CHIANG",
    studio_root: Optional[Path] = None,
    export_json: Optional[Path] = None,
) -> Dict[str, Any]:
    """Runs Blender scene construction when `bpy` is present, or emits dry-run schema."""
    spec = build_blender_scene_spec(
        engine=engine,
        hair_model=hair_model,
        studio_root=studio_root,
    )

    if dry_run or not HAS_BPY:
        spec["execution_mode"] = "dry_run" if dry_run else "dry_run_no_bpy_runtime"
        if export_json is not None:
            export_json.parent.mkdir(parents=True, exist_ok=True)
            export_json.write_text(json.dumps(spec, indent=2), encoding="utf-8")
        return spec

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    _configure_blender_render_engine(scene, spec["render"])

    glb_path = spec["assets"]["mesh_glb"]
    if os.path.exists(glb_path):
        bpy.ops.import_scene.gltf(filepath=glb_path)

    created_materials: Dict[str, Any] = {}
    for mat_name, mat_spec in spec["materials"].items():
        created_materials[mat_name] = _build_blender_material(mat_name, mat_spec)

    assigned_objects = _assign_blender_materials_to_objects(created_materials)
    _spawn_blender_lights_and_cameras(scene, spec)
    spec["live_results"] = {
        "created_materials": list(created_materials.keys()),
        "assigned_objects": assigned_objects,
    }
    spec["execution_mode"] = "blender_bpy_live"
    if export_json is not None:
        export_json.parent.mkdir(parents=True, exist_ok=True)
        export_json.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    return spec


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Clean-room Blender 4.x/5.x Zoe Atelier Cycles/EEVEE Setup"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and emit the complete Blender shader/scene JSON without bpy runtime.",
    )
    parser.add_argument(
        "--engine",
        choices=("CYCLES", "BLENDER_EEVEE_NEXT"),
        default="CYCLES",
        help="Target Blender render engine.",
    )
    parser.add_argument(
        "--hair-model",
        choices=("CHIANG", "HUANG"),
        default="CHIANG",
        help="Principled Hair BSDF scattering model.",
    )
    parser.add_argument(
        "--studio-root",
        type=Path,
        default=None,
        help="Path to zoe-body-studio root directory.",
    )
    parser.add_argument(
        "--export-json",
        type=Path,
        default=None,
        help="Optional output path for serialized Blender setup specification JSON.",
    )
    args = parser.parse_args(argv)
    result = run_blender_atelier_import(
        dry_run=args.dry_run,
        engine=args.engine,
        hair_model=args.hair_model,
        studio_root=args.studio_root,
        export_json=args.export_json,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
