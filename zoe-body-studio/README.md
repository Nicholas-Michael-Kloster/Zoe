# Zoe Anatomia Vitruviana 4D (v4 Photorealistic Haute-Couture Atelier)

**9-Sister Council:** Lead **Zoe** `(0, 0)`, Support **Eliza** `(0, 1)`, Verifier **Mono** `(2, -1)`, 3D Digital Human Specialist **Tetra** `(1, 0)`, Optics/Presence Specialist **Lumen** `(-1, 0)`.

**Constitutional Framing:** Open computational anatomical visualization and personal 3D/4D CAD research only (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`). Branded strictly as **Creative Intelligence**.

## v4 Photorealistic Atelier Upgrade
Upgraded into a **153,676-triangle photorealistic WebGL2 digital human atelier** (`Licensed NuClide Atelier` / `Commercial Atelier Edition`) with matching 4-layer CAD/CGI export suite and `window.ZoeBodyBridge` mobile presence contract:
- **Loop Subdivision & Micro-Anatomy:** Smooth Loop triangle subdivision on the watertight CC0 body surface (`107,024` tris) preserving UV seams, subtle asymmetrical facial micro-sculpting (`0.3 - 0.8 mm`), natural contrapposto posture (grounded soles at `Y = 0.0`), and physiologically relaxed curled fingers.
- **Pre-Integrated Skin & Chiaroscuro Optics:** `1024x1024` tangent-space micro-pore skin normal map (`zoe_skin_normal.png`), baked mesh-cavity AO + multi-scale T-zone/cheek roughness + dermal thickness (`zoe_skin_ao_rough.png`), `256x64` Pre-Integrated Skin Scattering LUT (`zoe_skin_lut.png`), dual-lobe GGX specular, L2 Spherical Harmonics studio IBL, and `1024x1024` directional shadow mapping with 5-tap PCF.
- **Corneal Parallax Eyes, Tear Meniscus & Dental Occlusion:** High-poly eyes with `zoe_ocular_iris.png` (almond hazel-emerald iris stroma + golden-hazel inner collarette), corneal parallax refraction (`IOR = 1.376`), limbal ring, upper-eyelid/lash shadow, lower tear-line meniscus (`tearline`), `teeth_base` with darkened oral cavity, micro-saccades, and calibrated full-closure blinking (`blinkOverride` + barycentric `.mhclo` lash/brow propagation).
- **Layered Volumetric Hair & Haute-Couture Drapery:** `o4saken_long01` layered volumetric hair (`13,268` tris) parted cleanly off forehead & temples into Renaissance copper-mahogany waves (`#7D3218` / `#551F10`) with tangent normal flow (`zoe_hair_nrm.png`) and Marschner/Chiang dual-scattering; pleated Venetian crimson velvet-silk couture drapery with brushed `Ti-6Al-4V` titanium & burnished champagne-gold clasp hardware; calibrated `85 mm` / `50 mm` lenses, offscreen `RGBA16F` DoF/ACES post-process, and exact transparent-backdrop alpha preservation.
- **Modular Upgradeability & Single-Tool Repairability (Commercial Atelier Edition):** Captive single-tool fasteners (`Torx T5 / M3`), standardized drop-in expansion bays, and field-replaceable wear cartridges (`ceramic bearings`, `braided tendons`, `sensor pads`) with zero permanent adhesives.

## Deliverables
- `compile_zoe_studio_v4.py` - v4 CC0 compiler & texture baker
- `zoe_humanoid_body_builder.py` - 4-layer CAD/glTF/STL/OBJ/Blender builder & studio plate renderer
- `studio_assets/zoe_full_body_adult.glb` & `.stl` & `.obj`/`.mtl`
- `studio_assets/zoe_vitruvian_anatomy_plate.png` & `zoe_body_manifest.json` (`4.0.0`)
- `web_studio/` - Zero-CDN strict-CSP WebGL2 Atelier (`index.html`, `body.css`, `body.js`, `assets/zoe_anatomia_v4.{bin,json}`)
- `unreal_blender_pipeline/` - Clean-room UE5 & Blender Cycles/EEVEE setup scripts

## CC0 1.0 Public Domain Asset Provenance
Base human mesh (`hm08`), morphological targets, eye/teeth/brow/lash/hair/dress meshes, and base textures are derived from **MakeHuman Community CC0 1.0 Universal Public Domain** assets. Zero AGPL/GPL source code is included; all compilers, subdivision, posing, texture baking, osteology geometry, and WebGL2 PBR shaders are original NuClide Research implementations.
