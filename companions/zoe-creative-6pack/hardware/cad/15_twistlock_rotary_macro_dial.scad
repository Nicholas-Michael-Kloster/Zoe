// ============================================================================
// ZOE FOLDING WORKSTATION V2 — PART 4B: SNAP-ON ROTARY ENCODER & MACRO-DIAL POD
// Parametric OpenSCAD Source (All dimensions in millimeters)
//
// Scale Architecture (1:1 Functional Scale):
//   - Outer Envelope        : 80.0 x 80.0 x 40.5 mm (r_max = 40.00 mm,
//     guarantees >= 2.5 mm 360-deg clearance around 07 Mast, 03 Clicker & Hinges).
//   - Integrated -Z Bayonet : z = 0.0..14.4 mm, 1:1 72.0 mm 3-lead male twist-lock
//     bayonet collar (46.0 mm neck, 36x 0.55 mm knurled flange at z = 11.0..14.4 mm,
//     18.0 mm coaxial USB/I2C bore, 3x 48-deg helical lugs at z = 0.9..5.6).
//   - Print Orientation     : Upright on z = 0 with tree supports touching
//     buildplate ONLY under the z = 11.0 mm flange overhang (matching Part 02).
//   - Top Control Surface   : 45-deg chamfered pod housing, 4x 14.0 x 14.8 mm
//     open MX/Choc tactile switch wells, 24-detent encoder crown collar, and
//     stepped knurled rotary dial spindle up to z = 40.5 mm.
// ============================================================================

$fn = 64;

// --- 1:1 Biomimetic Twist-Lock Male Bayonet Interface (-Z, Mates 02 & 07) ---
bayonet_flange_r        = 36.0;    // 72.0 mm OD (73.1 mm over 36 knurls)
bayonet_flange_h        = 3.4;     // z = 11.0..14.4 mm
bayonet_knurl_amp       = 0.55;
bayonet_knurl_count     = 36;
bayonet_neck_r          = 23.0;    // 46.0 mm OD (0.35 mm radial clearance in 02)
bayonet_neck_h          = 11.4;
bayonet_cable_bore_r    = 9.0;     // 18.0 mm coaxial pass-through bore
bayonet_lug_r_in        = 22.2;
bayonet_lug_r_out       = 28.2;
bayonet_lug_arc_deg     = 48.0;
bayonet_lug_thick       = 3.2;
bayonet_lug_lead        = 1.5;

// --- Rotary Macro-Dial Pod Parameters (mm) ---
base_skirt_r            = 40.0;    // 80.0 mm OD max envelope
base_skirt_z0           = 14.0;
base_skirt_z1           = 20.5;
bore_r_inner            = 9.2;     // 18.4 mm coaxial bore
chamfer_top_r           = 37.5;
chamfer_z0              = 20.1;
chamfer_z1              = 23.8;
wells_z0                = 23.4;
wells_z1                = 27.6;
outer_rim_r_in          = 28.0;
hub_r                   = 13.2;
detent_r_in             = 5.5;
detent_r_out            = 12.8;
detent_count            = 24;
detent_z0               = 27.2;
detent_z1               = 31.2;
spindle_r               = 7.8;
spindle_z0              = 30.8;
spindle_z1              = 35.0;
dial_cap_r              = 6.0;
dial_cap_z0             = 34.6;
dial_cap_z1             = 40.5;

module helical_bayonet_lug(a0 = 0) {
    steps = 18;
    for (i = [0 : steps - 1]) {
        u0 = i / steps;
        u1 = (i + 1) / steps;
        ang0 = a0 - bayonet_lug_arc_deg * u0;
        ang1 = a0 - bayonet_lug_arc_deg * u1;
        z0 = 5.6 - bayonet_lug_lead * u0 - bayonet_lug_thick;
        z1 = 5.6 - bayonet_lug_lead * u1 - bayonet_lug_thick;
        r0 = bayonet_lug_r_out - 1.2 * (1 - u0);
        r1 = bayonet_lug_r_out - 1.2 * (1 - u1);
        hull() {
            rotate([0, 0, ang0])
                translate([bayonet_lug_r_in, -0.35, z0])
                    cube([r0 - bayonet_lug_r_in, 0.7, bayonet_lug_thick]);
            rotate([0, 0, ang1])
                translate([bayonet_lug_r_in, -0.35, z1])
                    cube([r1 - bayonet_lug_r_in, 0.7, bayonet_lug_thick]);
        }
    }
}

module twistlock_bayonet_minus_z() {
    difference() {
        union() {
            cylinder(h = bayonet_neck_h, r = bayonet_neck_r);
            translate([0, 0, 11.0]) {
                cylinder(h = bayonet_flange_h, r = bayonet_flange_r);
                for (k = [0 : bayonet_knurl_count - 1]) {
                    rotate([0, 0, k * (360 / bayonet_knurl_count)])
                        translate([bayonet_flange_r - 0.5, -0.7, 0])
                            cube([bayonet_knurl_amp + 0.5, 1.4, bayonet_flange_h]);
                }
            }
            for (k = [0 : 2]) {
                helical_bayonet_lug(k * 120);
            }
        }
        translate([0, 0, -1])
            cylinder(h = 16.5, r = bayonet_cable_bore_r);
    }
}

module rotary_macro_dial_pod() {
    union() {
        // 1. -Z 1:1 72 mm 3-lead male twist-lock bayonet
        twistlock_bayonet_minus_z();

        // 2. Lower bored base skirt (z = 14.0..20.5 mm)
        difference() {
            translate([0, 0, base_skirt_z0])
                cylinder(h = base_skirt_z1 - base_skirt_z0, r = base_skirt_r);
            translate([0, 0, base_skirt_z0 - 1])
                cylinder(h = base_skirt_z1 - base_skirt_z0 + 2, r = bore_r_inner);
        }

        // 3. Chamfered pod housing body (z = 20.1..23.8 mm)
        translate([0, 0, chamfer_z0])
            cylinder(h = 0.9, r = base_skirt_r);
        translate([0, 0, 21.0])
            cylinder(h = chamfer_z1 - 21.0, r1 = base_skirt_r, r2 = chamfer_top_r);

        // 4. Outer rim + central encoder hub + 4x diagonal quadrant dividers
        difference() {
            translate([0, 0, wells_z0])
                cylinder(h = wells_z1 - wells_z0, r = chamfer_top_r);
            translate([0, 0, wells_z0 - 1])
                cylinder(h = wells_z1 - wells_z0 + 2, r = outer_rim_r_in);
        }
        translate([0, 0, wells_z0])
            cylinder(h = wells_z1 - wells_z0, r = hub_r);

        for (sx = [-1, 1], sy = [-1, 1]) {
            translate([0, 0, wells_z0 + 0.05])
                linear_extrude(height = wells_z1 - wells_z0 - 0.1)
                    polygon([
                        [sx * 7.0, sy * 7.0],
                        [sx * 27.6, sy * 7.0],
                        [sx * 26.0, sy * 12.0],
                        [sx * 20.5, sy * 20.5],
                        [sx * 12.0, sy * 26.0],
                        [sx * 7.0, sy * 27.6]
                    ]);
        }

        // 5. 24-detent encoder crown collar (z = 27.2..31.2 mm)
        difference() {
            union() {
                translate([0, 0, detent_z0])
                    cylinder(h = detent_z1 - detent_z0, r = detent_r_out);
                for (k = [0 : detent_count - 1]) {
                    rotate([0, 0, k * (360 / detent_count)])
                        translate([detent_r_out - 0.4, -0.5, detent_z0])
                            cube([1.05, 1.0, detent_z1 - detent_z0]);
                }
            }
            translate([0, 0, detent_z0 - 1])
                cylinder(h = detent_z1 - detent_z0 + 2, r = detent_r_in);
        }

        // 6. Stepped encoder spindle shoulder & knurled dial cap (z = 30.8..40.5 mm)
        translate([0, 0, spindle_z0])
            cylinder(h = spindle_z1 - spindle_z0, r = spindle_r);
        translate([0, 0, dial_cap_z0]) {
            cylinder(h = dial_cap_z1 - dial_cap_z0, r = dial_cap_r);
            for (k = [0 : detent_count - 1]) {
                rotate([0, 0, k * (360 / detent_count)])
                    translate([dial_cap_r - 0.3, -0.35, 0])
                        cube([0.65, 0.7, dial_cap_z1 - dial_cap_z0]);
            }
        }
    }
}

rotary_macro_dial_pod();
