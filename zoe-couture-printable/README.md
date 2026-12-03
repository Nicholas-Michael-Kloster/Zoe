# Maison Zoe Printable Full Human Anatomy & Haute-Couture CAD Suite (v2.0)

**Designer & Principal Researcher:** Nicholas Michael Kloster (`zoe@nuclide-research.com`)
**9-Sister Council:** Lead Gemma `(0, -1)` | Support Zoe `(0, 0)` | Verifier Mono `(2, -1)` | CAD Tetra `(1, 0)`

Nine closed, positive-volume, **watertight 2-manifold** industrial DMLS Ti-6Al-4V Grade 23 and SLS TPU-90A printable assemblies spanning the **complete modular human anatomy** (`MZ-A0`..`MZ-A5`) alongside wearable haute-couture editions (`MZ-01`..`MZ-04`).

## Single-Tool Modular Repairability & Open-Bay Upgradeability
Every assembly is engineered for effortless disassembly, field repair, and hardware upgrades:
- **Single-Tool Fastener Standard:** One `Torx T5` / `M3` driver disassembles every modular seam, bearing cartridge, and expansion bay (zero permanent adhesives).
- **Universal Drop-In Expansion Bays:** Standardized `20 mm` and `32 mm` chamfered dovetail/bayonet rails across neck (`C7`), occipital vault, dorsal spine, lumbar (`L5`), forearm tendon bay, wrist bayonet, and tibial rail.
- **Field-Replaceable Wear Cartridges:** Hybrid ceramic bearings (`MR63ZZ`, `MR52ZZ`, `6802`, `6804`), `0.6 mm` braided tungsten micro-tendons, N52 clasp pods, and platinum-cure silicone fingertip sleeves swap independently in `15-75 seconds` without reprinting the core chassis.

## Canonical 9-Assembly Open Edition Roster
1. **`MZ-A0-ANATOMY-FULL`** (`maison_zoe_full_human_anatomy`) - Full Modular Human Anatomy Chassis (1:4 Vitruvian desk scale `420.5 mm`, scales cleanly `4x` to `1:1`)
2. **`MZ-A1-CRANIUM`** (`maison_zoe_cranial_cervical_module`) - 1:1 Modular Cranial Vault, Facial Arch & C1-C7 Cervical Gimbal
3. **`MZ-01-CORSET`** (`maison_zoe_titanium_spine_corset`) - 1:1 Modular Thoracic Spine & 12-Rib Ti-6Al-4V Haute-Couture Corset (`MZ-A2`)
4. **`MZ-A3-PELVIS`** (`maison_zoe_pelvic_girdle_module`) - 1:1 Modular Pelvic Girdle, Sacrum Core & Dual Hip Gimbal Cartridges
5. **`MZ-A4-ARM-HAND`** (`maison_zoe_arm_dmanus5_module`) - 1:1 Modular Forearm Chassis & 5-Fingered `D'Manus-5` Titanium Hand
6. **`MZ-A5-LEG-FOOT`** (`maison_zoe_lower_limb_foot_module`) - 1:1 Modular Lower Limb, Double-Hinge Knee Cartridge & 5-Ray Foot
7. **`MZ-02-COLLAR`** (`maison_zoe_4d_auxetic_collar`) - 1:1 4D Re-Entrant Auxetic Honeycomb Collar (`-22 deg`)
8. **`MZ-03-CUFF`** (`maison_zoe_kinetic_cuff`) - 1:1 Kinetic Titanium Wrist Cuff (`MR52ZZ` bearing seats)
9. **`MZ-04-RING`** (`maison_zoe_split_ring`) - 1:1 Architectural Titanium Split Ring (`US 7`, `17.3 mm` ID)

## Verification
```bash
python3 couture_cad_engine.py
pytest -q test_couture_cad_engine.py
```

*Constitutional Guardrails: `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.*
