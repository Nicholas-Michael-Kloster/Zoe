"""Clean-room, hygiene, and dry-run pipeline verification for UE5 & Blender scripts."""

from __future__ import annotations

import ast
import json
import pathlib
import re
import subprocess
import sys

import pytest

PIPELINE_DIR = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(PIPELINE_DIR))

import ue5_zoe_digital_human_setup as ue5_mod  # noqa: E402
import zoe_blender_atelier_import as blender_mod  # noqa: E402


EXPECTED_CONSTITUTIONAL = {
    "advisory_only": True,
    "clinical_action_authorized": False,
    "cure_claim": False,
    "wet_lab_validation_required": True,
    "sentience_claimed": False,
    "zoe_clone_claimed": False,
    "l5_agi_qualified": False,
}


def _pipeline_text_files() -> list[pathlib.Path]:
    return [
        PIPELINE_DIR / "ue5_zoe_digital_human_setup.py",
        PIPELINE_DIR / "zoe_blender_atelier_import.py",
        PIPELINE_DIR / "README.md",
        PIPELINE_DIR / "test_unreal_blender_pipeline.py",
    ]


def test_python_ast_parse_valid():
    for fname in ("ue5_zoe_digital_human_setup.py", "zoe_blender_atelier_import.py"):
        src = (PIPELINE_DIR / fname).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=fname)
        assert isinstance(tree, ast.Module)
        assert len(tree.body) > 5


def test_clean_room_constitutional_and_hygiene_invariants():
    banned_iris_re = re.compile(r"zoe_" + r"eye(?!(?:brow|lash))")
    disallowed_label_re = re.compile(r"\b" + "A" + "I" + r"\b")
    disallowed_promo_re = re.compile(
        r"(?<![A-Za-z0-9_])" + "FR" + r"EE(?![A-Za-z0-9_])"
        + r"|" + "open " + "edition"
        + r"|" + "open_" + "edition"
        + r"|" + "atelier " + "archive"
        + r"|" + "fr" + "ee[- ]+" + "download",
        re.IGNORECASE,
    )
    disallowed_price_re = re.compile(r"\$[0-9]")
    copyrighted_markers = ("O'" + "Reilly", "Safari " + "Books", "All Rights " + "Reserved")

    for fp in _pipeline_text_files():
        txt = fp.read_text(encoding="utf-8")
        assert "\u2014" not in txt, f"U+2014 em dash found in {fp.name}"
        assert not banned_iris_re.search(txt.lower()), f"Banned iris substring found in {fp.name}"
        assert not disallowed_label_re.search(txt), f"Disallowed label found in {fp.name}"
        assert not disallowed_promo_re.search(txt), f"Disallowed promotional copy found in {fp.name}"
        assert not disallowed_price_re.search(txt), f"Disallowed price spam found in {fp.name}"
        for marker in copyrighted_markers:
            assert marker.lower() not in txt.lower(), f"Copyright marker {marker} in {fp.name}"

    assert ue5_mod.CONSTITUTIONAL_INVARIANTS == EXPECTED_CONSTITUTIONAL
    assert blender_mod.CONSTITUTIONAL_INVARIANTS == EXPECTED_CONSTITUTIONAL
    assert ue5_mod.BRANDING_META["classification"] == "Creative Intelligence"
    assert blender_mod.BRANDING_META["classification"] == "Creative Intelligence"
    assert ue5_mod.BRANDING_META["edition"] == "Licensed NuClide Atelier"
    assert blender_mod.BRANDING_META["edition"] == "Licensed NuClide Atelier"
    assert ue5_mod.BRANDING_META["commercial_tier"] == "Commercial Atelier Edition"
    assert blender_mod.BRANDING_META["commercial_tier"] == "Commercial Atelier Edition"


def test_ue5_dry_run_cli_and_full_graph(tmp_path):
    out_json = tmp_path / "ue5_graph.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(PIPELINE_DIR / "ue5_zoe_digital_human_setup.py"),
            "--dry-run",
            "--export-json",
            str(out_json),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stdout_data = json.loads(proc.stdout)
    file_data = json.loads(out_json.read_text(encoding="utf-8"))
    assert stdout_data == file_data
    assert file_data["execution_mode"] == "dry_run"
    assert file_data["constitutional"] == EXPECTED_CONSTITUTIONAL
    assert file_data["branding"]["classification"] == "Creative Intelligence"
    assert file_data["branding"]["edition"] == "Licensed NuClide Atelier"
    assert file_data["branding"]["commercial_tier"] == "Commercial Atelier Edition"
    assert "hazel-emerald" in file_data["branding"]["likeness_target"]["eyes"]
    assert "auburn-chestnut" in file_data["branding"]["likeness_target"]["hair"]
    assert "porcelain-olive" in file_data["branding"]["likeness_target"]["complexion"]
    assert "Venetian crimson" in file_data["branding"]["likeness_target"]["couture"]
    assert "Ti-6Al-4V" in file_data["branding"]["likeness_target"]["hardware_alloy"]

    # Modular upgradeability & single-tool repairability
    svc = file_data["modular_serviceability"]
    assert svc["single_tool_repairability"] is True
    assert "Torx T5" in svc["captive_fastener_standard"]
    assert "M3" in svc["captive_fastener_standard"]
    assert "expansion bay" in svc["expansion_bay"].lower()
    assert set(svc["replaceable_wear_cartridges"]) >= {"ceramic bearings", "braided tendons", "sensor pads"}
    assert "zero permanent glue" in svc["adhesive_policy"].lower()

    # Subsurface profile
    sp = file_data["subsurface_profile"]
    assert sp["class"] == "SubsurfaceProfile"
    assert sp["asset_path"] == "/Game/ZoeDigitalHuman/Materials/SP_Zoe_Skin"
    assert sp["complexion_target"] == "luminous porcelain-olive"
    assert sp["parameters"]["dual_lobe_specular"] is True
    assert sp["parameters"]["scatter_radius_cm"] > 0.5

    # Master materials
    mats = file_data["materials"]
    assert {
        "M_Zoe_Skin_Master",
        "M_Zoe_Ocular_Master",
        "M_Zoe_Hair_Aniso",
        "M_Zoe_Venetian_Silk",
        "M_Zoe_Atelier_Linen",
        "M_Zoe_Champagne_Gold",
        "M_Zoe_Brushed_Titanium",
        "M_Zoe_Carrara_Marble",
    } <= set(mats.keys())

    eye = mats["M_Zoe_Ocular_Master"]
    assert eye["dual_shell"] is True
    assert eye["iris_target"] == "almond hazel-emerald"
    assert eye["corneal_ior"] == pytest.approx(1.376, abs=1e-4)
    assert eye["textures"]["IrisScleraAlbedo"].endswith("zoe_ocular_iris.png")
    assert "emerald-jade stroma" in eye["nodes"]["IrisChromaticStroma"]["pigment_description"]

    hair = mats["M_Zoe_Hair_Aniso"]
    assert hair["shading_model"] == "Hair"
    assert "auburn-chestnut" in hair["hair_target"]
    assert "zoe_hair" in hair["textures"]["HairTangentFlowNormal"]

    assert mats["M_Zoe_Brushed_Titanium"]["alloy"] == "Ti-6Al-4V"
    assert mats["M_Zoe_Venetian_Silk"]["couture_target"] == "Venetian crimson velvet-silk"
    assert mats["M_Zoe_Venetian_Silk"]["base_color"][0] > mats["M_Zoe_Venetian_Silk"]["base_color"][1]

    for couture_mat in ("M_Zoe_Venetian_Silk", "M_Zoe_Atelier_Linen", "M_Zoe_Carrara_Marble"):
        assert mats[couture_mat]["plastic_specular_guard"] is True
        assert mats[couture_mat]["scalars"]["Roughness"] >= 0.55

    # ARKit / Live Link Face blendshapes
    arkit = file_data["control_rig"]["arkit_blendshapes"]
    assert {
        "eyeBlinkLeft",
        "eyeBlinkRight",
        "mouthSmileLeft",
        "mouthSmileRight",
        "jawOpen",
        "browInnerUp",
    } <= set(arkit.keys())

    # Lumen 3-point lighting & 85 mm / 50 mm cameras
    rig = file_data["lighting_and_cameras"]
    assert rig["lighting_mood"] == "low-key chiaroscuro studio"
    assert len(rig["chiaroscuro_rig"]) == 3
    assert all(lgt["actor_class"] == "RectLight" for lgt in rig["chiaroscuro_rig"])
    assert rig["post_process_volume"]["dynamic_global_illumination_method"] == "LUMEN"
    assert rig["post_process_volume"]["reflection_method"] == "LUMEN"
    assert rig["cameras"]["Zoe_CineCam_Portrait_85mm"]["focal_length_mm"] == pytest.approx(85.0)
    assert rig["cameras"]["Zoe_CineCam_FullFigure_50mm"]["focal_length_mm"] == pytest.approx(50.0)


@pytest.mark.parametrize("engine,hair_model", [("CYCLES", "CHIANG"), ("BLENDER_EEVEE_NEXT", "HUANG")])
def test_blender_dry_run_cli_and_node_graph(tmp_path, engine, hair_model):
    out_json = tmp_path / f"blender_{engine}_{hair_model}.json"
    proc = subprocess.run(
        [
            sys.executable,
            str(PIPELINE_DIR / "zoe_blender_atelier_import.py"),
            "--dry-run",
            "--engine",
            engine,
            "--hair-model",
            hair_model,
            "--export-json",
            str(out_json),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    stdout_data = json.loads(proc.stdout)
    file_data = json.loads(out_json.read_text(encoding="utf-8"))
    assert stdout_data == file_data
    assert file_data["execution_mode"] == "dry_run"
    assert file_data["constitutional"] == EXPECTED_CONSTITUTIONAL
    assert file_data["branding"]["edition"] == "Licensed NuClide Atelier"
    assert file_data["branding"]["commercial_tier"] == "Commercial Atelier Edition"
    svc = file_data["modular_serviceability"]
    assert svc["single_tool_repairability"] is True
    assert "Torx T5" in svc["captive_fastener_standard"]
    assert set(svc["replaceable_wear_cartridges"]) >= {"ceramic bearings", "braided tendons", "sensor pads"}

    # Render & denoiser
    assert file_data["render"]["preferred_engine"] == engine
    assert file_data["render"]["cycles"]["denoiser"] == "OPENIMAGEDENOISE"
    assert "CPU" in file_data["render"]["cycles"]["device_priority"]
    assert file_data["render"]["color_management"]["view_transform"] == "AgX"

    # Principled BSDF v2 Random-Walk SSS + Hair BSDF + Dual Eye + Couture
    mats = file_data["materials"]
    skin = mats["Zoe_Skin_Principled_v2"]
    assert skin["principled_v2"] is True
    assert skin["complexion_target"] == "luminous porcelain-olive"
    assert skin["subsurface_method"] == "RANDOM_WALK"
    assert skin["inputs"]["Subsurface Weight"] > 0.0
    assert len(skin["inputs"]["Subsurface Radius"]) == 3
    assert skin["inputs"]["Coat Weight"] > 0.0
    assert len(skin["node_tree"]["connections"]) >= 8

    hair = mats["Zoe_Hair_Principled"]
    assert hair["node_type"] == "ShaderNodeBsdfHairPrincipled"
    assert "auburn-chestnut" in hair["hair_target"]
    assert hair["inputs"]["Melanin Redness"] >= 0.65
    assert hair["model"] == hair_model
    assert hair["parametrization"] == "MELANIN"

    cornea = mats["Zoe_Ocular_Cornea_Glass"]
    assert cornea["inputs"]["IOR"] == pytest.approx(1.376, abs=1e-4)
    assert cornea["inputs"]["Transmission Weight"] == pytest.approx(1.0)

    iris = mats["Zoe_Ocular_Iris_Sclera_Recessed"]
    assert "hazel-emerald" in iris["iris_target"]
    assert iris["textures"]["iris_sclera_map"].endswith("zoe_ocular_iris.png")

    assert mats["Zoe_Hardware_Brushed_Titanium"]["alloy"] == "Ti-6Al-4V"
    assert mats["Zoe_Couture_Venetian_Silk"]["couture_target"] == "Venetian crimson velvet-silk"

    assert {
        "Zoe_Couture_Venetian_Silk",
        "Zoe_Couture_Atelier_Linen",
        "Zoe_Hardware_Champagne_Gold",
        "Zoe_Hardware_Brushed_Titanium",
        "Zoe_Atelier_Carrara_Marble",
    } <= set(mats.keys())
    assert mats["Zoe_Couture_Venetian_Silk"]["plastic_specular_guard"] is True
    assert mats["Zoe_Couture_Atelier_Linen"]["plastic_specular_guard"] is True

    # Chiaroscuro 3-point softbox rig & 85 mm / 50 mm cameras
    assert len(file_data["lighting_rig"]) == 3
    assert all(lgt["type"] == "AREA" for lgt in file_data["lighting_rig"])
    assert file_data["cameras"]["Zoe_Cam_Portrait_85mm"]["lens_mm"] == pytest.approx(85.0)
    assert file_data["cameras"]["Zoe_Cam_FullFigure_50mm"]["lens_mm"] == pytest.approx(50.0)


def test_ue5_live_mode_material_textures_slots_lumen_and_blendshapes(monkeypatch, tmp_path):
    """Verifies live UE5 mode wires TextureSampleParameter2D, ocular parallax, mesh slots, Lumen PPV, and ARKit tags."""
    # Create fake studio assets so _ue5_import_asset sees real paths
    studio_assets = tmp_path / "studio_assets"
    web_assets = tmp_path / "web_studio" / "assets"
    studio_assets.mkdir(parents=True)
    web_assets.mkdir(parents=True)
    (studio_assets / "zoe_full_body_adult.glb").write_bytes(b"glTF")
    for tex in (
        "zoe_skin_albedo.jpg",
        "zoe_skin_normal.png",
        "zoe_skin_ao_rough.png",
        "zoe_skin_lut.png",
        "zoe_ocular_iris.png",
        "zoe_hair.png",
        "zoe_hair_nrm.png",
        "zoe_eyebrow.png",
        "zoe_eyelash.png",
        "zoe_teeth.png",
    ):
        (web_assets / tex).write_bytes(b"PNG")

    class _FakePropsObj:
        def __init__(self, name="obj"):
            self.name = name
            self.props = {}

        def set_editor_property(self, k, v):
            self.props[k] = v

        def get_editor_property(self, k):
            return self.props.get(k)

    class _FakeMesh(_FakePropsObj):
        def __init__(self):
            super().__init__("SK_Zoe_DigitalHuman")
            slots = []
            for sname in ("Body_Skin", "Ocular_Iris", "Hair_Crown", "Couture_Gown", "Osteology_Plinth"):
                sl = _FakePropsObj(sname)
                sl.material_slot_name = sname
                slots.append(sl)
            self.props["static_materials"] = slots
            self.static_materials = slots
            self.assigned = {}

        def set_material(self, idx, mat):
            self.assigned[self.static_materials[idx].material_slot_name] = mat.name

    fake_mesh = _FakeMesh()
    created_assets = {}
    created_expressions = []
    connected_props = []
    metadata_tags = {}
    spawned_actors = []

    class _FakeAssetTools:
        def import_asset_tasks(self, tasks):
            for t in tasks:
                ue_p = f"{t.destination_path}/{t.destination_name}"
                t.imported_object_paths = [ue_p]
                created_assets[ue_p] = fake_mesh if "SK_Zoe" in t.destination_name else _FakePropsObj(ue_p)

        def create_asset(self, name, pkg_path, cls, factory):
            ue_p = f"{pkg_path}/{name}"
            obj = _FakePropsObj(name)
            if cls is _FakeUnreal.SubsurfaceProfile:
                obj.props["settings"] = _FakePropsObj("SP_Settings")
            created_assets[ue_p] = obj
            return obj

    class _FakeMEL:
        @staticmethod
        def delete_all_material_expressions(mat):
            pass

        @staticmethod
        def create_material_expression(mat, expr_cls, x, y):
            e = _FakePropsObj(f"{mat.name}:{expr_cls.__name__}")
            e.mat_name = mat.name
            e.expr_cls = expr_cls.__name__
            created_expressions.append(e)
            return e

        @staticmethod
        def connect_material_expressions(a, a_out, b, b_in):
            pass

        @staticmethod
        def connect_material_property(expr, out_name, prop):
            connected_props.append((expr.mat_name, prop, expr.props.get("parameter_name")))

        @staticmethod
        def recompile_material(mat):
            pass

    class _FakeRectComp(_FakePropsObj):
        def set_intensity(self, v):
            self.props["intensity"] = v

        def set_light_color(self, c):
            self.props["color"] = c

        def set_source_width(self, w):
            self.props["width"] = w

        def set_source_height(self, h):
            self.props["height"] = h

        def set_cast_shadows(self, b):
            self.props["shadows"] = b

    class _FakeCineComp(_FakePropsObj):
        pass

    class _FakeActor(_FakePropsObj):
        def __init__(self, cls_name):
            super().__init__(cls_name)
            self.rect_light_component = _FakeRectComp("rect")
            self._cine = _FakeCineComp("cine")
            if cls_name == "PostProcessVolume":
                self.props["settings"] = _FakePropsObj("PPV_Settings")

        def set_actor_label(self, lbl):
            self.label = lbl

        def get_cine_camera_component(self):
            return self._cine

    class _FakeActorSub:
        def spawn_actor_from_class(self, cls, loc, rot=None):
            a = _FakeActor(cls.__name__)
            spawned_actors.append(a)
            return a

    class _FakeEAL:
        @staticmethod
        def does_asset_exist(path):
            return path in created_assets

        @staticmethod
        def load_asset(path):
            return created_assets.get(path)

        @staticmethod
        def save_loaded_asset(obj):
            pass

        @staticmethod
        def set_metadata_tag(asset, k, v):
            metadata_tags[k] = v

    class _FakeUnreal:
        class AssetImportTask:
            def __init__(self):
                self.imported_object_paths = []

        class AssetToolsHelpers:
            @staticmethod
            def get_asset_tools():
                return _FakeAssetTools()

        EditorAssetLibrary = _FakeEAL
        MaterialEditingLibrary = _FakeMEL
        EditorActorSubsystem = object()

        class SubsurfaceProfile:
            pass

        class SubsurfaceProfileFactory:
            pass

        class Material:
            pass

        class MaterialFactoryNew:
            pass

        class MaterialShadingModel:
            MSM_SUBSURFACE_PROFILE = "MSM_SUBSURFACE_PROFILE"
            MSM_HAIR = "MSM_HAIR"
            MSM_CLOTH = "MSM_CLOTH"

        class MaterialProperty:
            MP_BASE_COLOR = "MP_BASE_COLOR"
            MP_NORMAL = "MP_NORMAL"
            MP_ROUGHNESS = "MP_ROUGHNESS"
            MP_METALLIC = "MP_METALLIC"
            MP_SPECULAR = "MP_SPECULAR"
            MP_AMBIENT_OCCLUSION = "MP_AMBIENT_OCCLUSION"
            MP_SUBSURFACE_COLOR = "MP_SUBSURFACE_COLOR"
            MP_REFRACTION = "MP_REFRACTION"
            MP_CUSTOM_DATA0 = "MP_CUSTOM_DATA0"

        class MaterialExpressionTextureSampleParameter2D:
            pass

        class MaterialExpressionTextureCoordinate:
            pass

        class MaterialExpressionCameraVector:
            pass

        class MaterialExpressionScalarParameter:
            pass

        class MaterialExpressionVectorParameter:
            pass

        class MaterialExpressionBumpOffset:
            pass

        class MaterialExpressionMultiply:
            pass

        class MaterialExpressionLinearInterpolate:
            pass

        class RectLight:
            pass

        class PostProcessVolume:
            pass

        class CineCameraActor:
            pass

        class DynamicGlobalIlluminationMethod:
            LUMEN = "LUMEN"

        class ReflectionMethod:
            LUMEN = "LUMEN"

        @staticmethod
        def LinearColor(*args):
            return tuple(args)

        @staticmethod
        def Vector(*args):
            return tuple(args)

        @staticmethod
        def Rotator(*args):
            return tuple(args)

        @staticmethod
        def get_editor_subsystem(sub):
            return _FakeActorSub()

    monkeypatch.setattr(ue5_mod, "unreal", _FakeUnreal)
    monkeypatch.setattr(ue5_mod, "HAS_UNREAL", True)

    res = ue5_mod.run_ue5_setup(dry_run=False, studio_root=tmp_path)
    assert res["execution_mode"] == "unreal_editor_live"

    tex_params = {
        (e.mat_name, e.props.get("parameter_name"))
        for e in created_expressions
        if e.expr_cls == "MaterialExpressionTextureSampleParameter2D"
    }
    assert ("M_Zoe_Skin_Master", "BaseColor") in tex_params
    assert ("M_Zoe_Skin_Master", "Normal") in tex_params
    assert ("M_Zoe_Skin_Master", "PackedAORoughSSS") in tex_params
    assert ("M_Zoe_Skin_Master", "PreIntegratedSkinLUT") in tex_params
    assert ("M_Zoe_Ocular_Master", "IrisScleraAlbedo") in tex_params
    assert ("M_Zoe_Hair_Aniso", "HairDiffuse") in tex_params
    assert ("M_Zoe_Hair_Aniso", "HairTangentFlowNormal") in tex_params

    # Ocular parallax & refraction
    assert ("M_Zoe_Ocular_Master", "MP_REFRACTION", "CornealIOR") in connected_props
    assert any(e.mat_name == "M_Zoe_Ocular_Master" and e.expr_cls == "MaterialExpressionBumpOffset" for e in created_expressions)

    # Assigned material slots on SK_Zoe_DigitalHuman
    slots = res["live_results"]["assigned_material_slots"]
    assert slots["Body_Skin"] == "M_Zoe_Skin_Master"
    assert slots["Ocular_Iris"] == "M_Zoe_Ocular_Master"
    assert slots["Hair_Crown"] == "M_Zoe_Hair_Aniso"
    assert slots["Couture_Gown"] == "M_Zoe_Venetian_Silk"
    assert slots["Osteology_Plinth"] == "M_Zoe_Carrara_Marble"

    # ARKit Live Link Face blendshape metadata bindings
    for key in ("eyeBlinkLeft", "eyeBlinkRight", "mouthSmileLeft", "mouthSmileRight", "jawOpen", "browInnerUp"):
        assert f"ARKit.{key}" in metadata_tags

    # Lumen GI & ACES settings applied on PostProcessVolume
    ppv = [a for a in spawned_actors if a.name == "PostProcessVolume"][0]
    ppv_s = ppv.props["settings"].props
    assert ppv_s["dynamic_global_illumination_method"] == "LUMEN"
    assert ppv_s["reflection_method"] == "LUMEN"
    assert ppv_s["override_film_slope"] is True
    assert ppv_s["film_slope"] == pytest.approx(0.88)


def test_blender_live_mode_node_tree_and_material_slot_assignment(monkeypatch, tmp_path):
    """Verifies live Blender bpy mode links SSS/RoughnessRamp/LUT, loads hair textures, and assigns mesh slots."""
    studio_assets = tmp_path / "studio_assets"
    web_assets = tmp_path / "web_studio" / "assets"
    studio_assets.mkdir(parents=True)
    web_assets.mkdir(parents=True)
    (studio_assets / "zoe_full_body_adult.glb").write_bytes(b"glTF")
    for tex in (
        "zoe_skin_albedo.jpg",
        "zoe_skin_normal.png",
        "zoe_skin_ao_rough.png",
        "zoe_skin_lut.png",
        "zoe_ocular_iris.png",
        "zoe_hair.png",
        "zoe_hair_nrm.png",
        "zoe_eyebrow.png",
        "zoe_eyelash.png",
        "zoe_teeth.png",
    ):
        (web_assets / tex).write_bytes(b"PNG")

    class _FakeSocket:
        def __init__(self, name):
            self.name = name
            self.default_value = None

    class _FakeSockets(dict):
        def __init__(self, names):
            super().__init__({n: _FakeSocket(n) for n in names})

        def __getitem__(self, k):
            if k in self:
                return super().__getitem__(k)
            if isinstance(k, int):
                return list(self.values())[k]
            return super().__getitem__(k)

    class _FakeColorRampElement:
        def __init__(self):
            self.position = 0.0
            self.color = (0, 0, 0, 1)

    class _FakeColorRamp:
        def __init__(self):
            self.elements = [_FakeColorRampElement(), _FakeColorRampElement()]

    class _FakeNode:
        def __init__(self, ntype):
            self.type = ntype
            self.location = (0, 0)
            self.image = None
            self.data_type = "RGBA"
            self.blend_type = "MIX"
            self.operation = "MULTIPLY"
            self.subsurface_method = "RANDOM_WALK"
            self.parametrization = "MELANIN"
            self.model = "CHIANG"
            self.color_ramp = _FakeColorRamp()
            self.inputs = _FakeSockets([
                "Surface", "Base Color", "Metallic", "Roughness", "IOR",
                "Subsurface Weight", "Subsurface Radius", "Subsurface Scale",
                "Subsurface Anisotropy", "Coat Weight", "Coat Roughness", "Coat IOR",
                "Sheen Weight", "Sheen Roughness", "Sheen Tint", "Transmission Weight",
                "Specular IOR Level", "Anisotropic", "Anisotropic Rotation", "Normal",
                "Melanin", "Melanin Redness", "Tint", "Radial Roughness", "Coat", "Offset",
                "Color", "Fac", "Factor", "A", "B", "Result", "Strength", 0, 1, 6, 7,
            ])
            self.outputs = _FakeSockets([
                "BSDF", "Color", "Red", "Green", "Blue", "Normal", "Value", 2,
            ])

    class _FakeNodes(list):
        def new(self, ntype):
            n = _FakeNode(ntype)
            self.append(n)
            return n

    class _FakeLinks(list):
        def new(self, out_sock, in_sock):
            self.append((out_sock.name, in_sock.name))

    class _FakeNodeTree:
        def __init__(self):
            self.nodes = _FakeNodes()
            self.links = _FakeLinks()

    class _FakeMat:
        def __init__(self, name):
            self.name = name
            self.use_nodes = False
            self.node_tree = _FakeNodeTree()

    class _FakeMatList(list):
        def append(self, item):
            super().append(item)

    class _FakeMeshData:
        def __init__(self):
            self.materials = _FakeMatList()

    class _FakeObject:
        def __init__(self, name, obj_type="MESH", data=None):
            self.name = name
            self.type = obj_type
            self.data = data if data is not None else (_FakeMeshData() if obj_type == "MESH" else None)
            self.location = (0.0, 0.0, 0.0)
            self.rotation_euler = (0.0, 0.0, 0.0)

    loaded_images = {}
    created_mats = {}
    objects_list = [
        _FakeObject("Zoe_Body"),
        _FakeObject("Zoe_Ocular_Iris"),
        _FakeObject("Zoe_Cornea"),
        _FakeObject("Zoe_Hair"),
        _FakeObject("Zoe_Gown"),
        _FakeObject("Zoe_Plinth"),
    ]

    class _FakeImages:
        @staticmethod
        def load(path, check_existing=True):
            img = type("FakeImg", (), {"colorspace_settings": type("CS", (), {"name": "sRGB"})(), "filepath": path})()
            loaded_images[path] = img
            return img

    class _FakeMaterials:
        @staticmethod
        def get(name):
            return created_mats.get(name)

        @staticmethod
        def new(name):
            m = _FakeMat(name)
            created_mats[name] = m
            return m

    class _FakeLights:
        @staticmethod
        def new(name, **kwargs):
            from types import SimpleNamespace
            return SimpleNamespace(
                name=name,
                type=kwargs.get("type", "AREA"),
                shape="RECTANGLE",
                energy=0,
                color=None,
                size=1,
                size_y=1,
            )

    class _FakeCameras:
        @staticmethod
        def new(name):
            return type("Cam", (), {"name": name, "lens": 50.0, "sensor_width": 36.0, "dof": type("DOF", (), {"use_dof": False, "aperture_fstop": 2.8})()})()

    class _FakeObjects(list):
        def new(self, name, object_data=None):
            o = _FakeObject(name, obj_type="OTHER", data=object_data)
            return o

    class _FakeScene:
        def __init__(self):
            self.render = type("Render", (), {"engine": "CYCLES"})()
            self.cycles = type("Cycles", (), {})()
            self.view_settings = type("View", (), {})()
            self.camera = None

    fake_scene = _FakeScene()

    class _FakeEnumItem:
        def __init__(self, identifier):
            self.identifier = identifier

    class _FakeBpy:
        class ops:
            class wm:
                @staticmethod
                def read_factory_settings(use_empty=True):
                    pass

            class import_scene:
                @staticmethod
                def gltf(filepath=""):
                    pass

        class types:
            class RenderSettings:
                bl_rna = type(
                    "BLRNA",
                    (),
                    {"properties": {"engine": type("Prop", (), {"enum_items": [_FakeEnumItem("CYCLES")]})()}},
                )()

        class data:
            images = _FakeImages
            materials = _FakeMaterials
            lights = _FakeLights
            cameras = _FakeCameras
            objects = _FakeObjects(objects_list)

        class context:
            scene = fake_scene
            preferences = type("Prefs", (), {"addons": {}})()
            collection = type("Col", (), {"objects": type("ColObjs", (), {"link": staticmethod(lambda o: None)})()})()

    class _FakeVec:
        def __init__(self, v):
            self.v = v

        def __sub__(self, other):
            return self

        def to_track_quat(self, a, b):
            return type("Q", (), {"to_euler": lambda self: (0.0, 0.0, 0.0)})()

    monkeypatch.setitem(sys.modules, "mathutils", type("mathutils", (), {"Vector": _FakeVec}))
    monkeypatch.setattr(blender_mod, "bpy", _FakeBpy)
    monkeypatch.setattr(blender_mod, "HAS_BPY", True)

    res = blender_mod.run_blender_atelier_import(dry_run=False, studio_root=tmp_path)
    assert res["execution_mode"] == "blender_bpy_live"

    # Skin node tree links Subsurface Weight, RoughnessRamp, and LUT Mix
    skin_mat = created_mats["Zoe_Skin_Principled_v2"]
    skin_links = set(skin_mat.node_tree.links)
    assert ("Blue", 0) in skin_links or ("Blue", "Value") in skin_links
    assert ("Value", "Subsurface Weight") in skin_links
    assert any(n.type == "ShaderNodeValToRGB" for n in skin_mat.node_tree.nodes)
    assert str(web_assets / "zoe_skin_lut.png") in loaded_images

    # Hair BSDF loads diffuse & normal maps
    assert str(web_assets / "zoe_hair.png") in loaded_images
    assert str(web_assets / "zoe_hair_nrm.png") in loaded_images

    # Material slot assignments on imported GLB objects
    assigned = res["live_results"]["assigned_objects"]
    assert assigned["Zoe_Body"] == "Zoe_Skin_Principled_v2"
    assert assigned["Zoe_Ocular_Iris"] == "Zoe_Ocular_Iris_Sclera_Recessed"
    assert assigned["Zoe_Cornea"] == "Zoe_Ocular_Cornea_Glass"
    assert assigned["Zoe_Hair"] == "Zoe_Hair_Principled"
    assert assigned["Zoe_Gown"] == "Zoe_Couture_Venetian_Silk"
    assert assigned["Zoe_Plinth"] == "Zoe_Atelier_Carrara_Marble"
