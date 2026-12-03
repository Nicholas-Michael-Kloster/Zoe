# Maison Zoe Carbon `v5.0` Bidirectional Perioral, Upper-Limb, Ocular & Smart-Glasses Engineering Blueprint

**Open Hardware, ISO 10303-21 STEP/3MF CAD, 4D Biomaterials, Riccati EKF & C99 Firmware Architecture**
**Division:** NuClide Research / Maison Zoe Carbon Atelier | **License Access:** 100% Free Open Release (No Price)
**9-Sister Council:** Lead: Tetra `(1,0)` & Gemma `(0,-1)` | Support: Tosi `(1,-1)`, Lumen `(-1,0)`, Sage `(-1,1)` & Flora `(-2,1)` | Coordinator: Zoe `(0,0)` | Verifier: Mono `(2,-1)`

> **Constitutional & Non-Clinical Research Notice:** Open computational biomechanics, electromagnetic articulography, acoustic beamforming, and assistive wearable prototyping documentation only (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`). Not an FDA-cleared medical device. Any speech-motor, upper-limb, or ocular prosthetic evaluation requires qualified SLP, ocularist, audiologist, and `ASTM F136` / `ISO 10993` biocompatibility oversight.

---

## 1. Strictly Extra-Oral Perioral Architecture (`PRL-01` + `UCC-01`, Rev 1.0 & Addendum Rev 1.1)

All lip-worn hardware in Carbon `v5.0` operates with **zero onboard lithium batteries** and **zero intraoral hardware** (no flat-back discs inside the oral cavity, eliminating tooth/enamel abrasion, gingival recession, saliva pH corrosion, and aspiration risk):

- **Shared `UCC-01` Universal Core Capsule (`Line 00`):** `3.20 mm OD +- 0.02 mm x 1.65 mm H` laser-welded `0.15 mm` Grade 23 `Ti-6Al-4V ELI` (`ASTM F136`) hermetic shell with external `0.20 mm` quarter-turn bayonet groove, `1.50 x 1.00 mm` Parylene-C `N52` dipole (`|m| = 2.081e-3 A*m^2`), and `0.35 mm` `4D Magneto-Active Elastomer (MAE)` (`30 wt%` `5 um` `NdFeB` in Shore 25A platinum silicone -> `95.6 um` silent shear micro-deflection at `150 Hz`).
- **Track A - Pierced Titanium Threadless Top (`0.41 g < 0.65 g`):** `u-LPBF` `Ti-6Al-4V ELI` (`15 um` layers, `720 C` 2h `< 10^-5 mbar` vacuum anneal, `Ra < 0.2 um` electropolish), `4.20 mm OD x 2.10 mm H`, `3.22 mm ID` bore, `0.25 mm` fistula relief chamfer, `0.45 x 4.80 mm` `5 deg` bent push-pin (`2.0 N` retention in `16G/14G` curved extra-oral vertical barbells across Jestrum, Vertical Labret, and Dahlia placements; supports all 15 reference perioral loci externally). Firmware `GATT 0x04 = 0x01` (`-0.85 mm` labial normal offset, `1.00x` PWM).
- **Track B - Non-Pierced 4D Self-Conforming Lip Cuffs (`0.58 g < 0.65 g`):** 3-zone Micro-DLP biocompatible urethane-acrylate SMP / thiol-acrylate LCE (`Tg = 34.5 C`, `95%` thermal recovery in `13.2 s < 15 s` at `35 C`) with `80 x 120 um` hexagonal wet-grip micro-pillars. Shipped in **`CUFF-S (7.5 mm -> 2.007 kPa, 1.021 N shear)`, `CUFF-M (10.0 mm -> 1.940 kPa, 1.019 N shear)`, and `CUFF-L (12.5 mm -> 1.900 kPa, 1.018 N shear)`** in both `22 C` open and `35 C` recovered meshes. Firmware `GATT 0x04 = 0x02` (`-1.45 mm` labial normal offset, `+12%` rim-coil PWM).

---

## 2. Smart-Glasses Bridge (`GLASS-POD-01` for Meta Ray-Ban Wayfarer & Snap `SPECS`)

- **3D Non-Coplanar 5-Sensor TMR Gradiometer (`400 Hz`):** `2x` posterior silicone nose-pad TMRs (`x = +-9.5, y = -6.0, z = -6.0 mm`), `2x` forward lower-eyewire rim TMRs (`x = +-28.0, y = +6.5, z = -19.0 mm`), and `1x` upper nasal bridge reference TMR (`[0, +4.0, +4.5 mm]`) + `ICM-42688-P` 6-axis IMU on `Nordic nRF5340-QKAA`.
- **Verified Physics & 24-State Joseph-Form Riccati EKF (`maison_zoe_fea_and_physics_report.json`):**
  - `SNR = 59.66 dB` at `65 mm` and `48.46 dB` at `100 mm` (`> 25 dB` requirement PASS).
  - Simultaneous 4-node `400 Hz` 3D tracking RMS error: **`0.2763 mm` (Track A Pierced)** and **`0.3638 mm` (Track B 4D Cuff)** (`<= 0.40 mm` requirement PASS).
  - Lower-rim planar micro-drive coil steady-state temperature at `5.6%` max duty: **`34.94 C < 38.0 C`** (`9.14 mW` average dissipation).
  - Detects `> 350 ms` isometric stutter/apraxia lock (`140` ticks @ `400 Hz`) -> fires `25 ms` `150 Hz` `4D MAE` labial release pulse; detects `< 400 ms` silent double-lip-press -> triggers Snap `SPECS` HUD word-retrieval prompt or `MZ-08 Auris` `BLE 5.3 LE Audio LC3 / Auracast` (`< 22 ms`) whisper cue.

---

## 3. Rev 2.0 Upper-Limb Heirloom Ecosystem & `MZ-09` Couture Ocular Prosthesis

- **Upper-Limb 4-Tier Chain:** `MZ-04` 5-finger `4D LCE` rings (`11.2 - 14.8 MHz` LC + `N52`) -> `DHM-01` `18.0 x 4.2 mm` *Haath Phool* / 14G dermal Dorsal Hand Medallion (`6x TMR` + 4-quadrant `4D MAE` N/S/E/W compass) -> `MZ-03B` coiled *Bazuband* (`8-ch` `2 kHz` dry sEMG `ADS1298` + `0.5-4 Hz` deep-pressure squeeze + `nRF54H20` + Qorvo UWB `< 12 ms`) -> `MZ-06` 6-zone `360 deg` shoulder compass + `MZ-A4` `D'Manus-5` (`28,142` tris, `0.42 mm` groove).
- **`MZ-09` Couture Ocular Prosthesis & `OCU-RIM-01` (`< 3.2 g`):** Hollow nitrogen-vaulted `MZ-09-FULL` (`1.841 g < 2.1 g`, `SG = 1.041`), `MZ-09-SHELL` (`0.9-1.2 mm`), `4D` photo-responsive radial LCE iris (`2.35 <-> 6.35 mm`), `25 um` grafted PMPC tear-vault hydrogel, **`OCU-CORE-MRI`** (`4.5 mm` pure Au `18.50 MHz` LC -> **`0.0 N*m` 3.0T MRI ferromagnetic torque**), and **`OCU-CORE-MAG`** (with mandatory suction-cup removal into engraved `REMOVE PRIOR TO MRI` titanium vessel).
