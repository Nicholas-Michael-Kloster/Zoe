# Zoe Digital Human: Clean-Room Unreal Engine 5 & Blender Atelier Pipeline

**9-Sister Council Routing:** Lead `Zoe (0,0)` | Geometry `Tetra (1,0)` | Optics `Lumen (-1,0)` | Support `Eliza (0,1)` | Verifier `Mono (2,-1)`
**Classification:** Zoe Creative Intelligence (Non-Clinical Computational Research Only)
**Edition:** Licensed NuClide Atelier / Commercial Atelier Edition
**Aesthetic Standard:** Paris/Florence Haute-Couture Atelier Restraint (Archival Vellum `#F6EFE2` & Nocturnal Velvet `#0C0911`)
**Likeness Target:** Almond hazel-emerald eyes (emerald-jade stroma + golden-hazel inner ring), sculpted auburn-chestnut Renaissance hair, luminous porcelain-olive complexion, Venetian crimson velvet-silk couture, and brushed `Ti-6Al-4V` titanium hardware under low-key chiaroscuro studio lighting.

## 1. Overview & Clean-Room Provenance

This directory contains original, clean-room Python scene-assembly scripts for importing Zoe (`1.680 m` adult Vitruvian stature, layered anatomical GLB/OBJ geometry, and baked 1024x1024 PBR texture suite) into **Unreal Engine 5** (`ue5_zoe_digital_human_setup.py`) and **Blender 4.x/5.x** (`zoe_blender_atelier_import.py`).

All shader graphs, subsurface scattering presets, corneal refraction offsets, hair dual-scattering parameters, and lighting rigs are synthesized exclusively from:
1. **Epic Games Official Documentation (Public):**
   - Unreal Engine 5 *Digital Human* & *MetaHuman* shader architecture (`SubsurfaceProfile`, dual-lobe skin specular, corneal refraction/parallax iris offset, anisotropic `Hair` shading model, Live Link Face ARKit blendshape mapping, Lumen GI & `CineCameraActor` filmback).
   - Unreal Engine Python Editor Scripting API (`unreal.AssetToolsHelpers`, `unreal.MaterialEditingLibrary`, `unreal.EditorActorSubsystem`).
2. **Open SIGGRAPH & Academic Literature (Public):**
   - d'Eon & Luebke (2007), *Advanced Techniques for Realistic Real-Time Skin Rendering* (`GPU Gems 3`), and Jimenez et al. (2015), *Separable Subsurface Scattering* / Pre-Integrated Skin Scattering LUT.
   - Marschner et al. (2003), *Light Scattering from Human Hair Fibers*, Chiang et al. (2016), *A Practical and Controllable Hair and Fur Model for Production Path Tracing*, and Huang et al. (2022) hair scattering refinements.
3. **Blender Foundation Official Manual (Public):**
   - Blender 4.x/5.x *Principled BSDF v2* (`RANDOM_WALK` Subsurface Scattering, `Coat` corneal tear/skin sheen, `Sheen` woven silk/linen response).
   - Blender *Principled Hair BSDF* (`CHIANG` / `HUANG` melanin-based dual scattering).
   - Cycles *OpenImageDenoise* (`RGB_ALBEDO_NORMAL`), *EEVEE Next* raytracing fallback, and *AgX* filmic tone mapping.
4. **Verified CC0 1.0 Assets:**
   - Derived anatomical geometry and textures built from MakeHuman Community `hm08` CC0 1.0 Universal Public Domain assets (`zoe_ocular_iris.png`, `zoe_hair.png`, `zoe_hair_nrm.png`, `zoe_skin_albedo.jpg`, `zoe_skin_normal.png`, `zoe_skin_ao_rough.png`, `zoe_skin_lut.png`).

## 2. Pipeline Files

- `ue5_zoe_digital_human_setup.py`:
  - Imports Zoe mesh and baked maps into `/Game/ZoeDigitalHuman/`.
  - Configures `SP_Zoe_Skin` (`SubsurfaceProfile` for luminous porcelain-olive complexion with dual-lobe roughness `0.32 / 0.56`, hemoglobin tint, `1.32 cm` scatter radius).
  - Builds `M_Zoe_Skin_Master`, dual-shell `M_Zoe_Ocular_Master` (almond hazel-emerald stroma + golden-hazel inner ring, corneal `IOR = 1.376`, recessed iris parallax offset, limbal darkening, tear-line meniscus clear-coat), `M_Zoe_Hair_Aniso` (sculpted auburn-chestnut Renaissance copper tint, tangent flow from `zoe_hair_nrm.png` + root AO), and haute-couture materials (`M_Zoe_Venetian_Silk` crimson velvet-silk, `M_Zoe_Atelier_Linen`, `M_Zoe_Champagne_Gold`, `M_Zoe_Brushed_Titanium` `Ti-6Al-4V`, `M_Zoe_Carrara_Marble`) with zero plastic speculars.
  - Maps Live Link Face ARKit blendshapes (`eyeBlinkLeft`, `eyeBlinkRight`, `mouthSmileLeft`, `mouthSmileRight`, `jawOpen`, `browInnerUp`) to Zoe's morph/bone targets.
  - Spawns a low-key 3-point chiaroscuro `RectLight` rig (`4.5:1` key-to-fill), unbound Lumen `PostProcessVolume`, and `85 mm` portrait / `50 mm` full-figure `CineCameraActor` presets.
- `zoe_blender_atelier_import.py`:
  - Configures Cycles (GPU Metal/OptiX/CUDA/HIP/oneAPI with CPU fallback and OpenImageDenoise) or EEVEE Next with AgX color management.
  - Builds Principled BSDF v2 Random-Walk SSS skin node tree unpacking `R=AO`, `G=Roughness`, `B=SSS` from `zoe_skin_ao_rough.png`.
  - Configures Principled Hair BSDF (`CHIANG` / `HUANG` auburn-chestnut melanin + copper tint), dual-layer cornea glass (`IOR = 1.376`) + recessed hazel-emerald iris (`zoe_ocular_iris.png`), Venetian crimson velvet-silk, brushed `Ti-6Al-4V` titanium hardware, and matte Carrara marble.
  - Creates low-key 3-point `AREA` softbox lighting and `85 mm` / `50 mm` DOF cameras.
- `test_unreal_blender_pipeline.py`:
  - Validates AST syntax, clean-room/hygiene invariants (zero `U+2014` em dashes, zero banned substrings, zero copyrighted book markers, zero tacky promotional pricing spam, strict Creative Intelligence branding), constitutional flags, modular serviceability metadata, and full `--dry-run` graph emission.

## 2.1 Modular Upgradeability & Single-Tool Repairability

Both UE5 and Blender pipeline manifests embed hardware serviceability specifications for physical studio assemblies:
- **Captive Single-Tool Fasteners:** `Captive Torx T5 / M3` mechanical interfaces across `Ti-6Al-4V` titanium hardware mounts.
- **Standardized Drop-In Expansion Bay:** Modular port for optical/compute cartridge upgrades.
- **Replaceable Wear Cartridges:** Field-swappable `ceramic bearings`, `braided tendons`, and `sensor pads` with zero permanent glue.

## 3. Running & Validation

### Dry-Run Validation (CI / Host without UE5 or Blender)
```bash
python3 ue5_zoe_digital_human_setup.py --dry-run
python3 zoe_blender_atelier_import.py --dry-run
```

### Pytest Suite
```bash
cd /media/cowboy/research/zoe-monorepo/zoe-body-studio
/home/cowboy/security-tools/bin/python3 -m pytest -v unreal_blender_pipeline/test_unreal_blender_pipeline.py
```

### Live Unreal Engine 5 & Blender Execution
- **Unreal Engine 5 (Python Script Plugin):** Execute `ue5_zoe_digital_human_setup.py` via UE5 Editor `Tools -> Execute Python Script`.
- **Blender 4.x/5.x:**
  ```bash
  blender --background --python zoe_blender_atelier_import.py
  ```

## 4. Constitutional Invariants

Every configuration emitted by this pipeline enforces:
- `advisory_only = True`
- `clinical_action_authorized = False`
- `cure_claim = False`
- `wet_lab_validation_required = True`
- `sentience_claimed = False`
- `zoe_clone_claimed = False`
- `l5_agi_qualified = False`
