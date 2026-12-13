// ============================================================================
// ZOE FOLDING WORKSTATION V2 — PART 4A: SNAP-ON SOLAR / LiFePO4 BATTERY PUCK
// Parametric OpenSCAD Source (All dimensions in millimeters)
//
// Scale Architecture (1:1 Functional Scale):
//   - Outer Envelope        : 79.1 x 79.1 x 38.0 mm (r_max = 39.55 <= 40.0 mm,
//     guarantees >= 2.5 mm 360-deg clearance around 07 Mast, 03 Clicker & Hinges).
//   - Integrated -Z Bayonet : z = 0.0..14.4 mm, 1:1 72.0 mm 3-lead male twist-lock
//     bayonet collar (46.0 mm neck, 36x 0.55 mm knurled flange at z = 11.0..14.4 mm,
//     18.0 mm coaxial power/telemetry bore, 3x 48-deg helical lugs at z = 0.9..5.6).
//   - Print Orientation     : Upright on z = 0 with tree supports touching
//     buildplate ONLY under the z = 11.0 mm flange overhang (matching Part 02).
//   - Top Solar Interface   : 48.0 x 48.0 mm recessed solar cell pocket (3.0 mm
//     deep, z = 35.0..38.0 mm) + protective bezel + 6x convective side vents +
//     dual 18650 / LiFePO4 cradle relief ribs.
// ============================================================================

$fn = 64;

// --- 1:1 Biomimetic Twist-Lock Male Bayonet Interface (-Z, Mates 02 & 07) ---
bayonet_flange_r        = 36.0;    // 72.0 mm OD (73.1 mm over 36 knurls)
bayonet_flange_h        = 3.4;     // z = 11.0..14.4 mm
bayonet_knurl_amp       = 0.55;
bayonet_knurl_count     = 36;
bayonet_neck_r          = 23.0;    // 46.0 mm OD (0.35 mm radial clearance in 02)
bayonet_neck_h          = 11.4;    // z = 0.0..11.4 mm (0.4 mm overlap into flange)
bayonet_cable_bore_r    = 9.0;     // 18.0 mm coaxial power/telemetry bore
bayonet_lug_r_in        = 22.2;
bayonet_lug_r_out       = 28.2;    // 0.40 mm radial clearance in 02 chamber
bayonet_lug_arc_deg     = 48.0;
bayonet_lug_thick       = 3.2;
bayonet_lug_lead        = 1.5;

// --- Solar / LiFePO4 Puck Body Parameters (mm) ---
grip_rim_r              = 39.0;    // 79.1 mm OD with 36 knurls (r_max = 39.55 mm)
grip_rim_z0             = 14.0;
grip_rim_z1             = 21.0;
conduit_r_in            = 9.2;     // 18.4 mm coaxial pass-through
conduit_r_out           = 12.6;    // 3.4 mm conduit wall
vent_z0                 = 20.6;
vent_z1                 = 32.2;
cradle_bar_len          = 48.0;
cradle_bar_thick        = 3.2;
cradle_bar_y_off        = 19.0;
solar_deck_z0           = 31.8;
solar_deck_z1           = 35.0;
solar_pocket_half       = 24.0;    // 48.0 x 48.0 mm recessed cell frame
bezel_r_out             = 39.5;
bezel_z0                = 34.6;
bezel_z1                = 38.0;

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
            // 1. 46.0 mm bayonet neck (z = 0.0..11.4 mm)
            cylinder(h = bayonet_neck_h, r = bayonet_neck_r);

            // 2. 72.0 mm knurled docking flange (z = 11.0..14.4 mm)
            translate([0, 0, 11.0]) {
                cylinder(h = bayonet_flange_h, r = bayonet_flange_r);
                for (k = [0 : bayonet_knurl_count - 1]) {
                    rotate([0, 0, k * (360 / bayonet_knurl_count)])
                        translate([bayonet_flange_r - 0.5, -0.7, 0])
                            cube([bayonet_knurl_amp + 0.5, 1.4, bayonet_flange_h]);
                }
            }

            // 3. 3x 120-deg helical bayonet lugs (z = 0.9..5.6 mm)
            for (k = [0 : 2]) {
                helical_bayonet_lug(k * 120);
            }
        }
        // Central 18.0 mm coaxial cable bore
        translate([0, 0, -1])
            cylinder(h = 16.5, r = bayonet_cable_bore_r);
    }
}

module solar_battery_puck() {
    union() {
        // 1. -Z 1:1 72 mm 3-lead male twist-lock bayonet
        twistlock_bayonet_minus_z();

        // 2. Knurled grip rim & base deck (z = 14.0..21.0 mm)
        difference() {
            union() {
                translate([0, 0, grip_rim_z0])
                    cylinder(h = grip_rim_z1 - grip_rim_z0, r = grip_rim_r);
                for (k = [0 : bayonet_knurl_count - 1]) {
                    rotate([0, 0, k * (360 / bayonet_knurl_count)])
                        translate([grip_rim_r - 0.5, -0.7, grip_rim_z0])
                            cube([bayonet_knurl_amp + 0.5, 1.4, grip_rim_z1 - grip_rim_z0]);
                }
            }
            translate([0, 0, grip_rim_z0 - 1])
                cylinder(h = grip_rim_z1 - grip_rim_z0 + 2, r = conduit_r_in);
        }

        // 3. Central coaxial conduit collar (z = 20.6..32.2 mm)
        difference() {
            translate([0, 0, vent_z0])
                cylinder(h = vent_z1 - vent_z0, r = conduit_r_out);
            translate([0, 0, vent_z0 - 1])
                cylinder(h = vent_z1 - vent_z0 + 2, r = conduit_r_in);
        }

        // 4. 6x radial structural vent ribs (4.0 mm wall)
        for (k = [0 : 5]) {
            rotate([0, 0, k * 60])
                translate([12.2, -2.0, vent_z0])
                    cube([24.3, 4.0, vent_z1 - vent_z0]);
        }

        // 5. Twin 18650 / LiFePO4 cradle relief bars
        for (sy = [-1, 1]) {
            translate([-cradle_bar_len / 2, sy * cradle_bar_y_off - cradle_bar_thick / 2, vent_z0 + 0.1])
                cube([cradle_bar_len, cradle_bar_thick, 7.5]);
        }

        // 6. 6x vented perimeter arc piers (leaving 6x 24-deg convective vents)
        for (k = [0 : 5]) {
            rotate([0, 0, k * 60])
                translate([0, 0, vent_z0])
                    linear_extrude(height = vent_z1 - vent_z0)
                        difference() {
                            intersection() {
                                circle(r = 38.5);
                                polygon([[0, 0], [45 * cos(-18), 45 * sin(-18)], [45, 0], [45 * cos(18), 45 * sin(18)]]);
                            }
                            circle(r = 34.0);
                        }
        }

        // 7. Solar cell backing deck (z = 31.8..35.0 mm)
        difference() {
            translate([0, 0, solar_deck_z0])
                cylinder(h = solar_deck_z1 - solar_deck_z0, r = grip_rim_r);
            translate([0, 0, solar_deck_z0 - 1])
                cylinder(h = solar_deck_z1 - solar_deck_z0 + 2, r = conduit_r_in);
        }

        // 8. Recessed 48.0 x 48.0 mm top solar cell bezel (z = 34.6..38.0 mm)
        translate([0, 0, bezel_z0])
            difference() {
                cylinder(h = bezel_z1 - bezel_z0, r = bezel_r_out);
                translate([-solar_pocket_half, -solar_pocket_half, -1])
                    cube([solar_pocket_half * 2, solar_pocket_half * 2, bezel_z1 - bezel_z0 + 2]);
            }
    }
}

solar_battery_puck();
