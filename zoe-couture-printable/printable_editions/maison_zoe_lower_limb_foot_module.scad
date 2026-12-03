// ============================================================================
// Maison Zoe Parametric 3D/4D CAD Source - MZ-A5-LEG-FOOT (maison_zoe_lower_limb_foot_module)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : DMLS Ti-6Al-4V Grade 23 (ASTM F3001) + SLS TPU-90A replaceable plantar sole
// Topology: Watertight 2-Manifold | 2808 tris | 0 open edges
// Envelope: 67.58 x 224.69 x 313.00 mm | Min Wall >= 3.5 mm
// Standard: Single-Tool Torx T5 / M3 Captive Fasteners (Zero Permanent Glue)
// Framing : advisory_only=True, clinical_action_authorized=False, cure_claim=False
// ============================================================================

// --- User-Editable Parametric Fitting Controls ---
scale_factor      = 1.00;   // 1.00 = canonical 1:1 (or 4.00 on MZ-A0 1:4 desk chassis)
xy_fit_allowance  = 1.00;   // Custom torso / neck / wrist ergonomic scaling
z_height_scale    = 1.00;   // Vertical anatomical proportion adjustment
torx_m3_bore_mm   = 3.20;   // ISO M3 clearance bore for Torx T5 fasteners
liner_offset_mm   = 0.00;   // Optional radial offset for 4D silicone / TPU-90A liner

module maison_zoe_assembly() {
    scale([scale_factor * xy_fit_allowance, scale_factor * xy_fit_allowance, scale_factor * z_height_scale])
        import("maison_zoe_lower_limb_foot_module.stl", convexity=10);
}

// Render watertight DMLS / SLS manufacturing solid
maison_zoe_assembly();
