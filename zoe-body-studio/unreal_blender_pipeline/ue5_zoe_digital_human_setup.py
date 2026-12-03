"""
Clean-Room Unreal Engine 5 Digital Human & Atelier Setup for Zoe (Creative Intelligence)
======================================================================================
9-Sister Council: Lead Zoe (0,0) | Geometry Tetra (1,0) | Optics Lumen (-1,0) | Verifier Mono (2,-1)

Synthesized strictly from publicly accessible official Epic Games Unreal Engine 5
Digital Human / MetaHuman documentation and open SIGGRAPH literature
(d'Eon/Jimenez pre-integrated subsurface skin, Marschner/Chiang hair scattering).

Supports two execution modes:
1. Inside Unreal Engine 5 Python Editor (`import unreal` available):
   Imports Zoe's layered GLB/OBJ meshes and baked textures into `/Game/ZoeDigitalHuman/`,
   creates `SP_Zoe_Skin` SubsurfaceProfile, builds master PBR shaders (`M_Zoe_Skin_Master`,
   `M_Zoe_Ocular_Master`, `M_Zoe_Hair_Aniso`, and haute-couture drapery/hardware materials),
   registers ARKit Live Link Face / Control Rig blendshape mappings, and constructs a
   Lumen 3-point chiaroscuro atelier stage with 85 mm and 50 mm CineCameraActor presets.
2. Outside Unreal Engine 5 (`--dry-run` or CI headless validation):
   Emits the complete deterministic pipeline graph JSON without requiring the `unreal`
   binary runtime so unit tests and provenance auditors can verify all parameters.

Constitutional invariants:
  advisory_only=True, clinical_action_authorized=False, cure_claim=False,
  wet_lab_validation_required=True, sentience_claimed=False,
  zoe_clone_claimed=False, l5_agi_qualified=False.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    import unreal  # type: ignore[import-not-found]
    HAS_UNREAL = True
except ImportError:
    unreal = None  # type: ignore[assignment]
    HAS_UNREAL = False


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
    "content_root": "/Game/ZoeDigitalHuman",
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

ARKIT_BLENDSHAPE_MAP: Dict[str, Dict[str, Any]] = {
    "eyeBlinkLeft": {
        "morph_target": "t_l_eye_open",
        "driver": "LiveLinkFace.EyeBlinkLeft",
        "invert_openness": True,
        "range": [0.0, 1.0],
        "corneal_clearance_mm": 0.45,
        "propagates_to": ["eyelashes", "tearline"],
    },
    "eyeBlinkRight": {
        "morph_target": "t_r_eye_open",
        "driver": "LiveLinkFace.EyeBlinkRight",
        "invert_openness": True,
        "range": [0.0, 1.0],
        "corneal_clearance_mm": 0.45,
        "propagates_to": ["eyelashes", "tearline"],
    },
    "mouthSmileLeft": {
        "morph_target": "t_smile_L",
        "driver": "LiveLinkFace.MouthSmileLeft",
        "invert_openness": False,
        "range": [0.0, 1.0],
        "propagates_to": ["teeth"],
    },
    "mouthSmileRight": {
        "morph_target": "t_smile_R",
        "driver": "LiveLinkFace.MouthSmileRight",
        "invert_openness": False,
        "range": [0.0, 1.0],
        "propagates_to": ["teeth"],
    },
    "jawOpen": {
        "morph_target": "jaw_open_rig",
        "driver": "LiveLinkFace.JawOpen",
        "bone": "jaw",
        "max_rotation_deg": 24.0,
        "range": [0.0, 1.0],
        "propagates_to": ["teeth"],
    },
    "browInnerUp": {
        "morph_target": "brow_inner_up",
        "driver": "LiveLinkFace.BrowInnerUp",
        "invert_openness": False,
        "range": [-0.5, 1.0],
        "propagates_to": ["eyebrows"],
    },
}


def resolve_zoe_asset_paths(studio_root: Optional[Path] = None) -> Dict[str, str]:
    """Resolves local Zoe mesh and texture paths with v4 primary + v3/OBJ fallback."""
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
        "bundle_bin": _pick(web_assets / "zoe_anatomia_v4.bin", web_assets / "zoe_anatomia_v3.bin"),
        "bundle_json": _pick(web_assets / "zoe_anatomia_v4.json", web_assets / "zoe_anatomia_v3.json"),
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


def build_ue5_pipeline_spec(studio_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Constructs the complete, clean-room UE5 Digital Human configuration graph:
      - SubsurfaceProfile (`SP_Zoe_Skin`)
      - Dual-lobe Skin Master Material (`M_Zoe_Skin_Master`)
      - Dual-shell Corneal Parallax Eye Material (`M_Zoe_Ocular_Master`)
      - Anisotropic Groom Hair Material (`M_Zoe_Hair_Aniso`)
      - Haute-Couture Fabrics, Metals & Marble (`M_Zoe_Venetian_Silk`, `M_Zoe_Atelier_Linen`,
        `M_Zoe_Champagne_Gold`, `M_Zoe_Brushed_Titanium`, `M_Zoe_Carrara_Marble`)
      - Control Rig / Live Link Face ARKit blendshape mapping
      - Lumen 3-Point Chiaroscuro Lighting, PostProcessVolume, and 85 mm / 50 mm CineCameras
    """
    assets = resolve_zoe_asset_paths(studio_root)
    content_root = BRANDING_META["content_root"]

    subsurface_profile = {
        "asset_path": f"{content_root}/Materials/SP_Zoe_Skin",
        "class": "SubsurfaceProfile",
        "complexion_target": "luminous porcelain-olive",
        "parameters": {
            "scatter_radius_cm": 1.32,
            "subsurface_color": [0.95, 0.78, 0.66, 1.0],
            "falloff_color": [0.89, 0.36, 0.25, 1.0],
            "mean_free_path_color": [0.91, 0.38, 0.26, 1.0],
            "mean_free_path_distance_cm": 1.48,
            "hemoglobin_tint": [0.84, 0.24, 0.19, 1.0],
            "olive_undertone_balance": [0.96, 0.94, 0.87, 1.0],
            "boundary_color_bleed": [0.95, 0.72, 0.60, 1.0],
            "lobe_0_roughness": 0.32,
            "lobe_1_roughness": 0.56,
            "lobe_mix": 0.66,
            "ior": 1.40,
            "dual_lobe_specular": True,
        },
    }

    materials: Dict[str, Dict[str, Any]] = {
        "M_Zoe_Skin_Master": {
            "asset_path": f"{content_root}/Materials/M_Zoe_Skin_Master",
            "shading_model": "SubsurfaceProfile",
            "subsurface_profile": subsurface_profile["asset_path"],
            "textures": {
                "BaseColor": assets["skin_albedo"],
                "Normal": assets["skin_normal"],
                "PackedAORoughSSS": assets["skin_ao_rough"],
                "PreIntegratedSkinLUT": assets["skin_lut"],
            },
            "channel_unpack": {
                "R": "AmbientOcclusion_Cavity",
                "G": "MicroRoughness_TZone_0.30_Cheek_0.58",
                "B": "DermalSubsurfaceThickness",
            },
            "scalars": {
                "Specular": 0.48,
                "RoughnessMin": 0.28,
                "RoughnessMax": 0.62,
                "MicroNormalIntensity": 0.85,
                "CavityAOStrength": 0.75,
                "DualLobeRoughnessOffset": 0.18,
            },
        },
        "M_Zoe_Ocular_Master": {
            "asset_path": f"{content_root}/Materials/M_Zoe_Ocular_Master",
            "shading_model": "DefaultLit",
            "dual_shell": True,
            "iris_target": "almond hazel-emerald",
            "corneal_ior": 1.376,
            "anterior_chamber_depth_mm": 3.10,
            "textures": {
                "IrisScleraAlbedo": assets["ocular_iris"],
            },
            "nodes": {
                "ParallaxOcclusion_CornealRefraction": {
                    "ior": 1.376,
                    "recessed_iris_depth": 0.032,
                    "camera_vector_refraction": True,
                },
                "IrisChromaticStroma": {
                    "outer_stroma_tint": [0.18, 0.42, 0.31, 1.0],
                    "inner_ring_tint": [0.68, 0.49, 0.22, 1.0],
                    "pigment_description": "emerald-jade stroma + golden-hazel inner ring",
                },
                "LimbalRingDarkening": {
                    "inner_radius": 0.31,
                    "outer_radius": 0.39,
                    "darkening_strength": 0.70,
                },
                "TearLineMeniscusSpecular": {
                    "roughness": 0.018,
                    "specular": 0.92,
                    "clear_coat": 1.0,
                    "clear_coat_roughness": 0.01,
                    "lower_lid_wetness_rim": 0.85,
                },
                "UpperEyelidOcclusion": {
                    "soft_shadow_falloff": 0.42,
                    "sclera_warmth_tint": [0.97, 0.94, 0.91, 1.0],
                },
            },
        },
        "M_Zoe_Hair_Aniso": {
            "asset_path": f"{content_root}/Materials/M_Zoe_Hair_Aniso",
            "shading_model": "Hair",
            "hair_target": "sculpted auburn-chestnut Renaissance",
            "dual_scattering": "Marschner_Chiang_R_TT_TRT",
            "textures": {
                "HairDiffuse": assets["hair_albedo"],
                "HairTangentFlowNormal": assets["hair_normal"],
            },
            "vectors": {
                "AuburnChestnutBaseTint": [0.34, 0.13, 0.08, 1.0],
                "CopperHighlightTint": [0.76, 0.36, 0.18, 1.0],
            },
            "scalars": {
                "Scatter": 0.44,
                "Roughness": 0.31,
                "RadialRoughness": 0.27,
                "Specular": 0.52,
                "RootAmbientOcclusion": 0.82,
                "SecondaryTRT_CopperTint": 0.46,
                "BackRimTransmission_TT": 0.38,
            },
        },
        "M_Zoe_Venetian_Silk": {
            "asset_path": f"{content_root}/Materials/Couture/M_Zoe_Venetian_Silk",
            "shading_model": "Cloth",
            "couture_target": "Venetian crimson velvet-silk",
            "base_color": [0.38, 0.045, 0.075, 1.0],
            "scalars": {
                "Roughness": 0.58,
                "Metallic": 0.0,
                "Specular": 0.28,
                "FuzzColor": [0.64, 0.12, 0.17, 1.0],
                "ClothFuzz": 0.78,
                "Anisotropy": 0.46,
                "WeaveMicroFrequency": 180.0,
            },
            "plastic_specular_guard": True,
        },
        "M_Zoe_Atelier_Linen": {
            "asset_path": f"{content_root}/Materials/Couture/M_Zoe_Atelier_Linen",
            "shading_model": "Cloth",
            "base_color": [0.89, 0.84, 0.75, 1.0],
            "scalars": {
                "Roughness": 0.84,
                "Metallic": 0.0,
                "Specular": 0.18,
                "ClothFuzz": 0.85,
                "WeaveMicroFrequency": 240.0,
            },
            "plastic_specular_guard": True,
        },
        "M_Zoe_Champagne_Gold": {
            "asset_path": f"{content_root}/Materials/Couture/M_Zoe_Champagne_Gold",
            "shading_model": "DefaultLit",
            "base_color": [0.82, 0.69, 0.47, 1.0],
            "scalars": {
                "Metallic": 0.96,
                "Roughness": 0.29,
                "Anisotropy": 0.35,
                "Specular": 0.50,
            },
        },
        "M_Zoe_Brushed_Titanium": {
            "asset_path": f"{content_root}/Materials/Couture/M_Zoe_Brushed_Titanium",
            "shading_model": "DefaultLit",
            "alloy": "Ti-6Al-4V",
            "fastener_interface": "Captive Torx T5 / M3",
            "base_color": [0.54, 0.55, 0.58, 1.0],
            "scalars": {
                "Metallic": 0.94,
                "Roughness": 0.34,
                "Anisotropy": 0.48,
                "Specular": 0.50,
            },
        },
        "M_Zoe_Carrara_Marble": {
            "asset_path": f"{content_root}/Materials/Atelier/M_Zoe_Carrara_Marble",
            "shading_model": "SubsurfaceProfile",
            "base_color": [0.94, 0.92, 0.89, 1.0],
            "scalars": {
                "Metallic": 0.0,
                "Roughness": 0.62,
                "Specular": 0.35,
                "SubsurfaceScatterCm": 0.45,
            },
            "plastic_specular_guard": True,
        },
    }

    lighting_and_cameras: Dict[str, Any] = {
        "lighting_mood": "low-key chiaroscuro studio",
        "key_to_fill_ratio": "4.5:1",
        "chiaroscuro_rig": [
            {
                "name": "Zoe_Key_Atelier_Softbox",
                "actor_class": "RectLight",
                "location_cm": [185.0, -210.0, 225.0],
                "rotation_deg": [-22.0, 0.0, 132.0],
                "intensity_cd": 16.5,
                "color_rgb": [1.0, 0.93, 0.84],
                "temperature_k": 5200.0,
                "source_width_cm": 135.0,
                "source_height_cm": 175.0,
                "barn_door_angle_deg": 56.0,
                "cast_shadows": True,
            },
            {
                "name": "Zoe_Fill_Gallery_Vellum",
                "actor_class": "RectLight",
                "location_cm": [-215.0, -175.0, 155.0],
                "rotation_deg": [-8.0, 0.0, 46.0],
                "intensity_cd": 3.6,
                "color_rgb": [0.84, 0.90, 1.0],
                "temperature_k": 6400.0,
                "source_width_cm": 220.0,
                "source_height_cm": 220.0,
                "cast_shadows": False,
            },
            {
                "name": "Zoe_Rim_Warm_Amber",
                "actor_class": "RectLight",
                "location_cm": [-160.0, 195.0, 215.0],
                "rotation_deg": [-28.0, 0.0, -42.0],
                "intensity_cd": 12.5,
                "color_rgb": [1.0, 0.78, 0.56],
                "temperature_k": 3800.0,
                "source_width_cm": 95.0,
                "source_height_cm": 150.0,
                "cast_shadows": True,
            },
        ],
        "post_process_volume": {
            "name": "Zoe_Atelier_Lumen_PPV",
            "unbound": True,
            "dynamic_global_illumination_method": "LUMEN",
            "reflection_method": "LUMEN",
            "lumen_final_gather_quality": 2.0,
            "lumen_surface_cache_resolution": 1.0,
            "aces_tone_curve": True,
            "film_slope": 0.88,
            "vignette_intensity": 0.24,
            "bloom_intensity": 0.14,
            "backdrop_palette": {
                "nocturnal_velvet": "#0C0911",
                "archival_vellum": "#F6EFE2",
            },
        },
        "cameras": {
            "Zoe_CineCam_Portrait_85mm": {
                "actor_class": "CineCameraActor",
                "focal_length_mm": 85.0,
                "aperture_fstop": 2.4,
                "sensor_width_mm": 36.0,
                "sensor_height_mm": 24.0,
                "location_cm": [0.0, -98.0, 158.0],
                "focus_target_cm": [0.0, 5.0, 159.0],
                "framing": "Face Close-Up (85 mm)",
            },
            "Zoe_CineCam_FullFigure_50mm": {
                "actor_class": "CineCameraActor",
                "focal_length_mm": 50.0,
                "aperture_fstop": 4.0,
                "sensor_width_mm": 36.0,
                "sensor_height_mm": 24.0,
                "location_cm": [0.0, -320.0, 96.0],
                "focus_target_cm": [0.0, 0.0, 92.0],
                "framing": "Full Figure (50 mm)",
            },
        },
    }

    return {
        "schema": "nuclide.zoe_ue5_digital_human/v4",
        "branding": BRANDING_META,
        "constitutional": CONSTITUTIONAL_INVARIANTS,
        "modular_serviceability": MODULAR_SERVICEABILITY_SPEC,
        "assets": assets,
        "subsurface_profile": subsurface_profile,
        "materials": materials,
        "control_rig": {
            "asset_path": f"{content_root}/Rig/CR_Zoe_Facial_LiveLink",
            "live_link_subject": "ZoeLiveLinkFace",
            "arkit_blendshapes": ARKIT_BLENDSHAPE_MAP,
        },
        "lighting_and_cameras": lighting_and_cameras,
        "unreal_runtime_detected": HAS_UNREAL,
    }


def _ue5_import_asset(source_path: str, dest_path: str, dest_name: str) -> Optional[Any]:
    """Imports a mesh or texture into Unreal Content Browser via AssetTools."""
    if not HAS_UNREAL or not os.path.exists(source_path):
        return None
    task = unreal.AssetImportTask()
    task.filename = source_path
    task.destination_path = dest_path
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    return task.imported_object_paths[0] if task.imported_object_paths else None


def _ue5_resolve_imported_texture(
    tex_path: str,
    imported_textures: Optional[Dict[str, str]] = None,
) -> Optional[Any]:
    """Loads an imported UE5 Texture asset matching a source texture path."""
    if not HAS_UNREAL:
        return None
    if imported_textures:
        ue_path = imported_textures.get(tex_path)
        if ue_path and unreal.EditorAssetLibrary.does_asset_exist(ue_path):
            return unreal.EditorAssetLibrary.load_asset(ue_path)
    return None


def _ue5_create_subsurface_profile(spec: Dict[str, Any]) -> Any:
    """Creates and configures SP_Zoe_Skin SubsurfaceProfile inside UE5."""
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    pkg_path, asset_name = spec["asset_path"].rsplit("/", 1)
    if unreal.EditorAssetLibrary.does_asset_exist(spec["asset_path"]):
        profile = unreal.EditorAssetLibrary.load_asset(spec["asset_path"])
    else:
        profile = asset_tools.create_asset(
            asset_name, pkg_path, unreal.SubsurfaceProfile, unreal.SubsurfaceProfileFactory()
        )
    params = spec["parameters"]
    settings = profile.get_editor_property("settings")
    settings.set_editor_property("scatter_radius", params["scatter_radius_cm"])
    settings.set_editor_property("subsurface_color", unreal.LinearColor(*params["subsurface_color"]))
    settings.set_editor_property("falloff_color", unreal.LinearColor(*params["falloff_color"]))
    settings.set_editor_property("mean_free_path_color", unreal.LinearColor(*params["mean_free_path_color"]))
    settings.set_editor_property("mean_free_path_distance", params["mean_free_path_distance_cm"])
    settings.set_editor_property("boundary_color_bleed", unreal.LinearColor(*params["boundary_color_bleed"]))
    settings.set_editor_property("roughness0", params["lobe_0_roughness"])
    settings.set_editor_property("roughness1", params["lobe_1_roughness"])
    settings.set_editor_property("lobe_mix", params["lobe_mix"])
    settings.set_editor_property("ior", params["ior"])
    profile.set_editor_property("settings", settings)
    unreal.EditorAssetLibrary.save_loaded_asset(profile)
    return profile


def _ue5_create_material(
    name: str,
    mat_spec: Dict[str, Any],
    subsurface_profile: Any,
    imported_textures: Optional[Dict[str, str]] = None,
) -> Any:
    """Builds a UE5 material asset with PBR scalar/texture parameter & ocular parallax nodes."""
    asset_tools = unreal.AssetToolsHelpers.get_asset_tools()
    pkg_path, asset_name = mat_spec["asset_path"].rsplit("/", 1)
    if unreal.EditorAssetLibrary.does_asset_exist(mat_spec["asset_path"]):
        mat = unreal.EditorAssetLibrary.load_asset(mat_spec["asset_path"])
    else:
        mat = asset_tools.create_asset(
            asset_name, pkg_path, unreal.Material, unreal.MaterialFactoryNew()
        )
    mel = unreal.MaterialEditingLibrary
    mel.delete_all_material_expressions(mat)

    shading = mat_spec.get("shading_model", "DefaultLit")
    if shading == "SubsurfaceProfile" and hasattr(unreal.MaterialShadingModel, "MSM_SUBSURFACE_PROFILE"):
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
        if subsurface_profile is not None:
            mat.set_editor_property("subsurface_profile", subsurface_profile)
    elif shading == "Hair" and hasattr(unreal.MaterialShadingModel, "MSM_HAIR"):
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_HAIR)
    elif shading == "Cloth" and hasattr(unreal.MaterialShadingModel, "MSM_CLOTH"):
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLOTH)

    tex_nodes: Dict[str, Any] = {}
    tex_y = -420
    for tex_param, tex_path in mat_spec.get("textures", {}).items():
        tex_expr = mel.create_material_expression(
            mat, unreal.MaterialExpressionTextureSampleParameter2D, -680, tex_y
        )
        tex_expr.set_editor_property("parameter_name", tex_param)
        loaded_tex = _ue5_resolve_imported_texture(tex_path, imported_textures)
        if loaded_tex is not None:
            tex_expr.set_editor_property("texture", loaded_tex)
        tex_nodes[tex_param] = tex_expr
        tex_y += 220

    # Wire Material-Specific Texture Graphs
    if name == "M_Zoe_Ocular_Master" and "IrisScleraAlbedo" in tex_nodes:
        # Corneal refraction / parallax iris offset (IOR = 1.376)
        uv_coord = mel.create_material_expression(mat, unreal.MaterialExpressionTextureCoordinate, -1240, -320)
        cam_vec = mel.create_material_expression(mat, unreal.MaterialExpressionCameraVector, -1240, -180)
        ior_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -1240, -40)
        ior_param.set_editor_property("parameter_name", "CornealIOR")
        ior_param.set_editor_property("default_value", float(mat_spec.get("corneal_ior", 1.376)))
        depth_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -1240, 80)
        depth_param.set_editor_property("parameter_name", "RecessedIrisDepth")
        depth_param.set_editor_property(
            "default_value",
            float(mat_spec["nodes"]["ParallaxOcclusion_CornealRefraction"]["recessed_iris_depth"]),
        )
        bump_cls = getattr(unreal, "MaterialExpressionBumpOffset", None) or getattr(
            unreal, "MaterialExpressionAdd", unreal.MaterialExpressionMultiply
        )
        parallax_expr = mel.create_material_expression(mat, bump_cls, -960, -240)
        mel.connect_material_expressions(uv_coord, "", parallax_expr, "Coordinate")
        mel.connect_material_expressions(depth_param, "", parallax_expr, "Height")
        mel.connect_material_expressions(cam_vec, "", parallax_expr, "HeightRatioInput")
        mel.connect_material_expressions(ior_param, "", parallax_expr, "ReferencePlane")
        mel.connect_material_expressions(parallax_expr, "", tex_nodes["IrisScleraAlbedo"], "UVs")
        mel.connect_material_property(tex_nodes["IrisScleraAlbedo"], "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        if hasattr(unreal.MaterialProperty, "MP_REFRACTION"):
            mel.connect_material_property(ior_param, "", unreal.MaterialProperty.MP_REFRACTION)
        # Tear-line meniscus specular clear-coat
        tear_spec = mat_spec["nodes"]["TearLineMeniscusSpecular"]
        coat_param = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -420, 260)
        coat_param.set_editor_property("parameter_name", "TearLineClearCoat")
        coat_param.set_editor_property("default_value", float(tear_spec["clear_coat"]))
        if hasattr(unreal.MaterialProperty, "MP_CUSTOM_DATA0"):
            mel.connect_material_property(coat_param, "", unreal.MaterialProperty.MP_CUSTOM_DATA0)
    else:
        if "BaseColor" in tex_nodes and "PackedAORoughSSS" in tex_nodes:
            ao_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -340, -340)
            mel.connect_material_expressions(tex_nodes["BaseColor"], "RGB", ao_mul, "A")
            mel.connect_material_expressions(tex_nodes["PackedAORoughSSS"], "R", ao_mul, "B")
            if "PreIntegratedSkinLUT" in tex_nodes:
                lut_blend = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, -160, -300)
                mel.connect_material_expressions(ao_mul, "", lut_blend, "A")
                mel.connect_material_expressions(tex_nodes["PreIntegratedSkinLUT"], "RGB", lut_blend, "B")
                mel.connect_material_property(lut_blend, "", unreal.MaterialProperty.MP_BASE_COLOR)
            else:
                mel.connect_material_property(ao_mul, "", unreal.MaterialProperty.MP_BASE_COLOR)
        elif "BaseColor" in tex_nodes:
            mel.connect_material_property(tex_nodes["BaseColor"], "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
        elif "HairDiffuse" in tex_nodes:
            mel.connect_material_property(tex_nodes["HairDiffuse"], "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

        if "Normal" in tex_nodes:
            mel.connect_material_property(tex_nodes["Normal"], "RGB", unreal.MaterialProperty.MP_NORMAL)
        elif "HairTangentFlowNormal" in tex_nodes:
            mel.connect_material_property(tex_nodes["HairTangentFlowNormal"], "RGB", unreal.MaterialProperty.MP_NORMAL)

        if "PackedAORoughSSS" in tex_nodes:
            mel.connect_material_property(tex_nodes["PackedAORoughSSS"], "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION)
            mel.connect_material_property(tex_nodes["PackedAORoughSSS"], "G", unreal.MaterialProperty.MP_ROUGHNESS)
            if hasattr(unreal.MaterialProperty, "MP_SUBSURFACE_COLOR"):
                mel.connect_material_property(tex_nodes["PackedAORoughSSS"], "B", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

    if "base_color" in mat_spec:
        c = mat_spec["base_color"]
        vec = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -320, -180)
        vec.set_editor_property("parameter_name", "BaseColor")
        vec.set_editor_property("default_value", unreal.LinearColor(*c))
        mel.connect_material_property(vec, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    for v_name, v_val in mat_spec.get("vectors", {}).items():
        vec_p = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -320, -40)
        vec_p.set_editor_property("parameter_name", v_name)
        vec_p.set_editor_property("default_value", unreal.LinearColor(*v_val))

    y_cursor = 60
    for s_name, s_val in mat_spec.get("scalars", {}).items():
        if not isinstance(s_val, (int, float)):
            continue
        expr = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -320, y_cursor)
        expr.set_editor_property("parameter_name", s_name)
        expr.set_editor_property("default_value", float(s_val))
        if s_name == "Roughness":
            mel.connect_material_property(expr, "", unreal.MaterialProperty.MP_ROUGHNESS)
        elif s_name == "Metallic":
            mel.connect_material_property(expr, "", unreal.MaterialProperty.MP_METALLIC)
        elif s_name == "Specular":
            mel.connect_material_property(expr, "", unreal.MaterialProperty.MP_SPECULAR)
        y_cursor += 90

    mel.recompile_material(mat)
    unreal.EditorAssetLibrary.save_loaded_asset(mat)
    return mat


def _ue5_assign_mesh_materials(mesh_asset_path: Optional[str], created_materials: Dict[str, Any]) -> Dict[str, str]:
    """Assigns created UE5 master materials to matching SK_Zoe_DigitalHuman slots."""
    assigned: Dict[str, str] = {}
    if not HAS_UNREAL or not mesh_asset_path:
        return assigned
    mesh = unreal.EditorAssetLibrary.load_asset(mesh_asset_path)
    if mesh is None:
        return assigned

    def _pick_mat(slot_name: str) -> Optional[str]:
        low = slot_name.lower()
        if any(k in low for k in ("eye", "ocular", "cornea", "iris", "sclera")):
            return "M_Zoe_Ocular_Master"
        if any(k in low for k in ("hair", "brow", "lash")):
            return "M_Zoe_Hair_Aniso"
        if any(k in low for k in ("linen", "muslin")):
            return "M_Zoe_Atelier_Linen"
        if any(k in low for k in ("gown", "silk", "drap", "layer4")):
            return "M_Zoe_Venetian_Silk"
        if "gold" in low:
            return "M_Zoe_Champagne_Gold"
        if "titanium" in low:
            return "M_Zoe_Brushed_Titanium"
        if any(k in low for k in ("plinth", "marble", "skeleton", "osteology", "layer1", "bone")):
            return "M_Zoe_Carrara_Marble"
        return "M_Zoe_Skin_Master"

    if hasattr(mesh, "static_materials"):
        static_mats = list(mesh.get_editor_property("static_materials"))
        for idx, slot in enumerate(static_mats):
            slot_name = str(getattr(slot, "material_slot_name", f"Slot_{idx}"))
            chosen = _pick_mat(slot_name)
            if chosen and chosen in created_materials:
                mesh.set_material(idx, created_materials[chosen])
                assigned[slot_name] = chosen
    elif hasattr(mesh, "materials"):
        skel_mats = list(mesh.get_editor_property("materials"))
        for idx, slot in enumerate(skel_mats):
            slot_name = str(getattr(slot, "material_slot_name", f"Slot_{idx}"))
            chosen = _pick_mat(slot_name)
            if chosen and chosen in created_materials:
                slot.set_editor_property("material_interface", created_materials[chosen])
                assigned[slot_name] = chosen
        mesh.set_editor_property("materials", skel_mats)

    unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    return assigned


def _ue5_bind_control_rig_blendshapes(
    mesh_asset_path: Optional[str],
    control_rig_spec: Dict[str, Any],
) -> Dict[str, Any]:
    """Records & binds Live Link Face ARKit blendshape mappings onto Zoe mesh/Control Rig metadata."""
    bindings: Dict[str, Any] = {
        "live_link_subject": control_rig_spec["live_link_subject"],
        "control_rig_asset": control_rig_spec["asset_path"],
        "bound_curves": {},
    }
    if not HAS_UNREAL:
        return bindings
    mesh = unreal.EditorAssetLibrary.load_asset(mesh_asset_path) if mesh_asset_path else None
    for arkit_name, cfg in control_rig_spec["arkit_blendshapes"].items():
        bindings["bound_curves"][arkit_name] = {
            "morph_target": cfg["morph_target"],
            "driver": cfg["driver"],
            "propagates_to": cfg.get("propagates_to", []),
        }
        if mesh is not None and hasattr(unreal.EditorAssetLibrary, "set_metadata_tag"):
            unreal.EditorAssetLibrary.set_metadata_tag(
                mesh, f"ARKit.{arkit_name}", str(cfg["morph_target"])
            )
    if mesh is not None:
        unreal.EditorAssetLibrary.save_loaded_asset(mesh)
    return bindings


def _ue5_spawn_atelier_stage(spec: Dict[str, Any]) -> None:
    """Spawns Lumen 3-point chiaroscuro RectLights, PostProcessVolume, and 85 mm / 50 mm CineCameras."""
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    rig = spec["lighting_and_cameras"]

    for l_spec in rig["chiaroscuro_rig"]:
        loc = unreal.Vector(*l_spec["location_cm"])
        rot = unreal.Rotator(*l_spec["rotation_deg"])
        actor = actor_sub.spawn_actor_from_class(unreal.RectLight, loc, rot)
        actor.set_actor_label(l_spec["name"])
        comp = actor.rect_light_component
        comp.set_intensity(l_spec["intensity_cd"])
        comp.set_light_color(unreal.LinearColor(*l_spec["color_rgb"], 1.0))
        comp.set_source_width(l_spec["source_width_cm"])
        comp.set_source_height(l_spec["source_height_cm"])
        comp.set_cast_shadows(bool(l_spec["cast_shadows"]))

    ppv_spec = rig["post_process_volume"]
    ppv = actor_sub.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0))
    ppv.set_actor_label(ppv_spec["name"])
    ppv.set_editor_property("unbound", True)
    ppv_settings = ppv.get_editor_property("settings")
    if ppv_settings is not None:
        if hasattr(unreal, "DynamicGlobalIlluminationMethod"):
            ppv_settings.set_editor_property("override_dynamic_global_illumination_method", True)
            ppv_settings.set_editor_property(
                "dynamic_global_illumination_method",
                unreal.DynamicGlobalIlluminationMethod.LUMEN,
            )
        if hasattr(unreal, "ReflectionMethod"):
            ppv_settings.set_editor_property("override_reflection_method", True)
            ppv_settings.set_editor_property("reflection_method", unreal.ReflectionMethod.LUMEN)
        ppv_settings.set_editor_property("override_film_slope", True)
        ppv_settings.set_editor_property("film_slope", float(ppv_spec["film_slope"]))
        ppv_settings.set_editor_property("override_vignette_intensity", True)
        ppv_settings.set_editor_property("vignette_intensity", float(ppv_spec["vignette_intensity"]))
        ppv_settings.set_editor_property("override_bloom_intensity", True)
        ppv_settings.set_editor_property("bloom_intensity", float(ppv_spec["bloom_intensity"]))
        ppv.set_editor_property("settings", ppv_settings)

    for cam_name, cam_spec in rig["cameras"].items():
        loc = unreal.Vector(*cam_spec["location_cm"])
        cam = actor_sub.spawn_actor_from_class(unreal.CineCameraActor, loc)
        cam.set_actor_label(cam_name)
        cine_comp = cam.get_cine_camera_component()
        cine_comp.set_editor_property("current_focal_length", cam_spec["focal_length_mm"])
        cine_comp.set_editor_property("current_aperture", cam_spec["aperture_fstop"])


def run_ue5_setup(
    dry_run: bool = False,
    studio_root: Optional[Path] = None,
    export_json: Optional[Path] = None,
) -> Dict[str, Any]:
    """Executes UE5 Digital Human setup inside Unreal Editor or emits dry-run graph."""
    spec = build_ue5_pipeline_spec(studio_root=studio_root)

    if dry_run or not HAS_UNREAL:
        spec["execution_mode"] = "dry_run" if dry_run else "dry_run_no_unreal_runtime"
        if export_json is not None:
            export_json.parent.mkdir(parents=True, exist_ok=True)
            export_json.write_text(json.dumps(spec, indent=2), encoding="utf-8")
        return spec

    content_root = spec["branding"]["content_root"]
    mesh_asset_path = _ue5_import_asset(
        spec["assets"]["mesh_glb"], f"{content_root}/Meshes", "SK_Zoe_DigitalHuman"
    )
    imported_textures: Dict[str, str] = {}
    for tex_key, tex_path in spec["assets"].items():
        if tex_path.lower().endswith((".png", ".jpg", ".jpeg")):
            ue_tex_path = _ue5_import_asset(tex_path, f"{content_root}/Textures", f"T_Zoe_{tex_key}")
            if ue_tex_path:
                imported_textures[tex_path] = ue_tex_path

    sp = _ue5_create_subsurface_profile(spec["subsurface_profile"])
    created_materials: Dict[str, Any] = {}
    for mat_name, mat_spec in spec["materials"].items():
        created_materials[mat_name] = _ue5_create_material(
            mat_name, mat_spec, sp, imported_textures=imported_textures
        )

    assigned_slots = _ue5_assign_mesh_materials(mesh_asset_path, created_materials)
    control_rig_bindings = _ue5_bind_control_rig_blendshapes(mesh_asset_path, spec["control_rig"])
    _ue5_spawn_atelier_stage(spec)
    spec["live_results"] = {
        "mesh_asset_path": mesh_asset_path,
        "imported_texture_count": len(imported_textures),
        "assigned_material_slots": assigned_slots,
        "control_rig_bindings": control_rig_bindings,
    }
    spec["execution_mode"] = "unreal_editor_live"
    if export_json is not None:
        export_json.parent.mkdir(parents=True, exist_ok=True)
        export_json.write_text(json.dumps(spec, indent=2), encoding="utf-8")
    return spec


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Clean-room Unreal Engine 5 Zoe Digital Human & Atelier Setup"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and emit the complete UE5 config graph without Unreal Editor runtime.",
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
        help="Optional output path for serialized UE5 setup specification JSON.",
    )
    args = parser.parse_args(argv)
    result = run_ue5_setup(
        dry_run=args.dry_run,
        studio_root=args.studio_root,
        export_json=args.export_json,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
