// ============================================================================
// Maison Zoe Parametric 3D/4D CAD Source - MZ-02-COLLAR (maison_zoe_4d_auxetic_collar)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : SLS TPU-90A (flexible 4D auxetic drape) or DMLS Ti-6Al-4V / PA12 Nylon
// Topology: Watertight 2-Manifold | 8552 tris | 0 open edges
// Envelope: 159.18 x 160.98 x 60.73 mm | Min Wall >= 1.65 mm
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
        import("maison_zoe_4d_auxetic_collar.stl", convexity=10);
}

// Render watertight DMLS / SLS manufacturing solid
maison_zoe_assembly();
