// ============================================================================
// Maison Zoe Parametric 3D/4D CAD Source - MZ-01-CORSET (maison_zoe_titanium_spine_corset)
// Designer: Nicholas Michael Kloster - NuClide Research / Maison Zoe
// Process : DMLS / LPBF Ti-6Al-4V Grade 23 (ASTM F3001) or SLS PA12 Nylon
// Topology: Watertight 2-Manifold | 11328 tris | 0 open edges
// Envelope: 266.36 x 212.97 x 283.37 mm | Min Wall >= 2.1 mm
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
        import("maison_zoe_titanium_spine_corset.stl", convexity=10);
}

// Render watertight DMLS / SLS manufacturing solid
maison_zoe_assembly();
