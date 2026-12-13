// ============================================================================
// ZOE FOLDING WORKSTATION V2 — PART 4C: SNAP-ON RUGGED COMMS / SDR ANTENNA POD
// Parametric OpenSCAD Source (All dimensions in millimeters)
//
// Scale Architecture (1:1 Functional Scale):
//   - Outer Envelope        : 78.0 x 78.0 x 54.0 mm (r_max = 39.00 <= 40.0 mm,
//     guarantees >= 2.5 mm 360-deg clearance around 07 Mast, 03 Clicker & Hinges).
//   - Integrated -Z Bayonet : z = 0.0..14.4 mm, 1:1 72.0 mm 3-lead male twist-lock
//     bayonet collar (46.0 mm neck, 36x 0.55 mm knurled flange at z = 11.0..14.4 mm,
//     18.0 mm coaxial IF/USB bore, 3x 48-deg helical lugs at z = 0.9..5.6).
//   - Print Orientation     : Upright on z = 0 with tree supports touching
//     buildplate ONLY under the z = 11.0 mm flange overhang (matching Part 02).
//   - RF Enclosure & Boss   : 3x circumferential armor shield ribs, 10x radial
//     heatsink fins (3.2 mm thick), 19.05 mm hex wrench-flat base, 3-step
//     strain-relief collar, and coaxial SMA/BNC antenna boss (d = 3.2 mm bore).
// ============================================================================

$fn = 64;

// --- 1:1 Biomimetic Twist-Lock Male Bayonet Interface (-Z, Mates 02 & 07) ---
bayonet_flange_r        = 36.0;    // 72.0 mm OD (73.1 mm over 36 knurls)
bayonet_flange_h        = 3.4;     // z = 11.0..14.4 mm
bayonet_knurl_amp       = 0.55;
bayonet_knurl_count     = 36;
bayonet_neck_r          = 23.0;    // 46.0 mm OD (0.35 mm radial clearance in 02)
bayonet_neck_h          = 11.4;
bayonet_cable_bore_r    = 9.0;     // 18.0 mm coaxial IF/USB pass-through bore
bayonet_lug_r_in        = 22.2;
bayonet_lug_r_out       = 28.2;
bayonet_lug_arc_deg     = 48.0;
bayonet_lug_thick       = 3.2;
bayonet_lug_lead        = 1.5;

// --- Rugged Comms / SDR Enclosure Parameters (mm) ---
rf_base_r               = 37.5;
rf_base_z0              = 14.0;
rf_base_z1              = 24.0;
bore_r_inner            = 9.2;
rf_core_r               = 35.5;
rf_core_z0              = 23.6;
rf_core_z1              = 34.5;
armor_rib_r_in          = 34.5;
armor_rib_r_out         = 39.0;    // 78.0 mm max OD
armor_rib_h             = 3.0;
fin_count               = 10;
fin_thick               = 3.2;
fin_r_in                = 14.5;
fin_r_out               = 36.5;
fin_z0                  = 34.1;
fin_z1                  = 42.0;
sma_hex_r               = 11.0;    // 19.05 mm hex wrench-flat base
sma_barrel_r_in         = 1.6;     // 3.2 mm coax pin bore
sma_barrel_r_out        = 4.8;     // 3.2 mm radial wall
sma_total_z             = 54.0;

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

module comms_sdr_pod() {
    union() {
        // 1. -Z 1:1 72 mm 3-lead male twist-lock bayonet
        twistlock_bayonet_minus_z();

        // 2. Lower RF shield base (z = 14.0..24.0 mm)
        difference() {
            translate([0, 0, rf_base_z0])
                cylinder(h = rf_base_z1 - rf_base_z0, r = rf_base_r);
            translate([0, 0, rf_base_z0 - 1])
                cylinder(h = rf_base_z1 - rf_base_z0 + 2, r = bore_r_inner);
        }

        // 3. Ribbed RF enclosure core (z = 23.6..34.5 mm)
        translate([0, 0, rf_core_z0])
            cylinder(h = rf_core_z1 - rf_core_z0, r = rf_core_r);

        // 4. 3x circumferential rugged armor ribs (z = 21.5, 26.5, 31.5 mm)
        for (rz0 = [21.5, 26.5, 31.5]) {
            difference() {
                translate([0, 0, rz0])
                    cylinder(h = armor_rib_h, r = armor_rib_r_out);
                translate([0, 0, rz0 - 1])
                    cylinder(h = armor_rib_h + 2, r = armor_rib_r_in);
            }
        }

        // 5. 10x radial heatsink fins (3.2 mm thick, z = 34.1..42.0 mm)
        for (k = [0 : fin_count - 1]) {
            rotate([0, 0, k * (360 / fin_count)])
                translate([fin_r_in, -fin_thick / 2, fin_z0])
                    cube([fin_r_out - fin_r_in, fin_thick, fin_z1 - fin_z0]);
        }

        // 6. Hex wrench-flat mounting base + 3-step strain-relief collar
        translate([0, 0, fin_z0])
            cylinder(h = 40.0 - fin_z0, r = sma_hex_r, $fn = 6);
        translate([0, 0, 39.6])
            cylinder(h = 3.2, r = 9.0);
        translate([0, 0, 42.4])
            cylinder(h = 3.2, r = 7.6);
        translate([0, 0, 45.2])
            cylinder(h = 3.2, r = 6.2);

        // 7. SMA / BNC coax barrel boss (z = 48.0..54.0 mm)
        difference() {
            translate([0, 0, 48.0])
                cylinder(h = sma_total_z - 48.0, r = sma_barrel_r_out);
            translate([0, 0, 47.0])
                cylinder(h = sma_total_z - 46.0, r = sma_barrel_r_in);
        }
    }
}

comms_sdr_pod();
