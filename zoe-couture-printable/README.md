# Maison Zoe - Sculptor-Grade Printable Anatomy & Interlocking Couture CAD (`v3.0.0`)

**NuClide Research - Atelier Division** | Principal Researcher: Nicholas Michael Kloster

`zoe-couture-printable` (`v3.0.0`) is the sculptor-grade generative 3D/4D CAD engine behind **Maison Zoe**, replacing primitive geometric approximations with **closed, positive-volume, 100% watertight 2-manifold organic human anatomy paired with physically interlocking stabilizing and sensor-calibration fashion wearables**.

## Core Sculptor Architecture: Paired Body Parts + Interlocking Wearables

Every assembly pairs a printable sculpted anatomical form (derived from CC0 1.0 Vitruvian human surface topology via Loop subdivision, exact planar 2D ear-clipped manifold slicing, and comfort-beveled shell solidification) with surface-conformal haute-couture wearables:

1. **Mechanical Stabilization:** Sculptural rings (`MZ-04`), kinetic cuffs (`MZ-03`), collar yokes (`MZ-06`), and ribcage/spinal exoskeletons (`MZ-01`, `MZ-05`) seat into precision channels (`0.20 mm` slip-fit tolerance + single-tool `Torx T5 / M3` fasteners) to stabilize joints and tendon-sheath routing.
2. **Accelerated Wearable & Sensor Calibration:** Embedded passive `N52` Hall-flux fiducial bezels and IMU alignment seats provide absolute spatial landmarks so tactile/kinematic wearables (such as `D'Manus-5` `ReSkin` magnetometers) self-calibrate and adapt to the wearer faster.
3. **Multi-Object Manufacturing & Dual-Metal Showroom:**
   - `.STL`: Binary industrial DMLS `Ti-6Al-4V` / SLS `PA12` / `TPU-90A` solid (`0` boundary edges, `0` non-manifold edges).
   - `.3MF`: Multi-object ISO 3MF separating `Object 1 (Anatomical_Body_Part)` and `Object 2 (Interlocking_Couture_Wearable)` so slicers can print them separately or in multi-material.
   - `.OBJ` & Parametric `.SCAD`: Editable ring sizing (`US 4-13`), ergonomic fit scaling, and wearable dock clearance (`0.20 mm`).
   - `.GLB`: Compact `uint16`-indexed WebGL2 mesh with `COLOR_0 = (dock_dx, dock_dy, dock_dz, role)` for live 60 FPS dual-metal rendering and interactive **Dock / Undock Wearables** inspection.

## Verification

```bash
/home/cowboy/security-tools/bin/python3 couture_cad_engine.py
/home/cowboy/security-tools/bin/python3 -m pytest test_couture_cad_engine.py -v
```

## Constitutional Guardrails

Strictly non-clinical computational research and sculptural ergonomic design (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).
