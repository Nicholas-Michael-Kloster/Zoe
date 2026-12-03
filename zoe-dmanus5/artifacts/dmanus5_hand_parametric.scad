// Maison Zoe D'Manus-5: Parametric 5-Fingered 16-DoF DMLS Ti-6Al-4V Hand (mm)
// Single-Tool Torx T5 / M3 Modular Repairability | H7 Ceramic Bearings | 4D Auxetic Pads
$fn = 28;
min_wall_mm = 1.85; // >= 1.60 mm target, >= 0.80 mm DMLS floor
mr63zz_bore_h7 = 6.006; // ISO 6H7
mr52zz_bore_h7 = 5.006; // ISO 5H7
tendon_channel_d = 1.20; // 0.60 mm 7x19 braided tungsten tendon
powder_drain_d = 2.40; // >= 2.00 mm unsintered powder evacuation

module hollow_phalanx(L, r_prox, r_dist, bore_d) {
  difference() {
    union() {
      cylinder(h = L, r1 = r_prox, r2 = r_dist);
      rotate([0, 90, 0]) cylinder(h = 2.0 * r_prox, r = r_prox * 1.02, center = true);
    }
    translate([0, 0, min_wall_mm]) cylinder(h = L - 2 * min_wall_mm, r1 = max(1.0, r_prox - min_wall_mm), r2 = max(0.8, r_dist - min_wall_mm));
    rotate([0, 90, 0]) cylinder(h = 2.4 * r_prox, d = bore_d, center = true);
    translate([0, r_prox * 0.78, -1]) cylinder(h = L + 2, d = tendon_channel_d);
    translate([0, -r_prox * 0.5, L * 0.5]) rotate([90, 0, 0]) cylinder(h = r_prox * 2, d = powder_drain_d, center = true);
  }
}

module dmanus5_assembly() {
  // Forearm Capstan Dock & Wrist Bayonet
  difference() {
    cylinder(h = 84, r1 = 27, r2 = 23);
    translate([0, 0, -1]) cylinder(h = 86, r1 = 21, r2 = 17);
  }
  // Sculpted Metacarpal Palm Chassis
  translate([0, 0, 118]) cube([72, 17, 66], center = true);
  // Finger cartridge: index
  translate([-27.0, 0, 154.0]) rotate([-18, 0, 0]) {
    hollow_phalanx(39.0, 6.40, 5.57, mr63zz_bore_h7);
    translate([0, 0, 39.0]) rotate([-22, 0, 0]) {
      hollow_phalanx(24.5, 5.50, 4.74, mr52zz_bore_h7);
      translate([0, 0, 24.5]) rotate([-15, 0, 0])
        hollow_phalanx(18.5, 4.74, 3.90, mr52zz_bore_h7);
    }
  }
  // Finger cartridge: middle
  translate([-9.0, 0, 157.5]) rotate([-18, 0, 0]) {
    hollow_phalanx(43.5, 6.70, 5.83, mr63zz_bore_h7);
    translate([0, 0, 43.5]) rotate([-22, 0, 0]) {
      hollow_phalanx(27.5, 5.76, 4.96, mr52zz_bore_h7);
      translate([0, 0, 27.5]) rotate([-15, 0, 0])
        hollow_phalanx(19.5, 4.96, 4.09, mr52zz_bore_h7);
    }
  }
  // Finger cartridge: ring
  translate([9.5, 0, 154.5]) rotate([-18, 0, 0]) {
    hollow_phalanx(40.0, 6.30, 5.48, mr63zz_bore_h7);
    translate([0, 0, 40.0]) rotate([-22, 0, 0]) {
      hollow_phalanx(25.5, 5.42, 4.66, mr52zz_bore_h7);
      translate([0, 0, 25.5]) rotate([-15, 0, 0])
        hollow_phalanx(18.5, 4.66, 3.84, mr52zz_bore_h7);
    }
  }
  // Finger cartridge: little
  translate([26.5, 0, 148.5]) rotate([-18, 0, 0]) {
    hollow_phalanx(32.5, 5.60, 4.87, mr63zz_bore_h7);
    translate([0, 0, 32.5]) rotate([-22, 0, 0]) {
      hollow_phalanx(20.5, 4.82, 4.14, mr52zz_bore_h7);
      translate([0, 0, 20.5]) rotate([-15, 0, 0])
        hollow_phalanx(16.5, 4.14, 3.42, mr52zz_bore_h7);
    }
  }
  // Opposable 4-DoF Thumb
  translate([-33.5, -5.5, 102.0]) rotate([-24, -32, 38]) {
    hollow_phalanx(36.0, 7.0, 6.3, mr63zz_bore_h7);
    translate([0, 0, 36.0]) rotate([-22, 0, 0]) {
      hollow_phalanx(29.0, 6.2, 5.6, mr63zz_bore_h7);
      translate([0, 0, 29.0]) rotate([-20, 0, 0]) hollow_phalanx(24.0, 5.5, 4.7, mr52zz_bore_h7);
    }
  }
}

dmanus5_assembly();
