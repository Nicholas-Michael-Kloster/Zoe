# MAISON ZOE CARBON v5.0 - 3D & 4D ADDITIVE MANUFACTURING PROCESS SHEET
**Release Policy:** 100% Free Open Release (No Price) | **Scope:** Non-Clinical Assistive & Computational Prototyping (`advisory_only=True`)

## 1. Tier A: Micro-Laser Powder Bed Fusion (u-LPBF / DMLS) - Structural Titanium (`UCC-01`, Track A, `MZ-01`, `MZ-05`, `MZ-A4`)
- **Feedstock:** Spherical plasma-atomized `Ti-6Al-4V ELI` (Grade 23, `ASTM F3001` / `ASTM F136`), PSD `5 - 15 um` (jewelry crowns/capsules) and `15 - 45 um` (exoskeleton ribs & hand chassis), `O < 0.13 wt%`.
- **Laser & Layer Profile:** `15 um` layer thickness (`UCC-01`, `Track A`, `DHM-01`), `65 W` Yb-fiber spot (`35 um`), `850 mm/s` scan speed, `67 deg` inter-layer hatch rotation under `< 100 ppm O2` high-purity argon.
- **Thermal Stress-Relief & Surface Finish:**
  1. Vacuum anneal at `720 C` (`10^-5 mbar`) for `120 min`, furnace cool `< 200 C`.
  2. `UCC-01` sealing: Pulsed Nd:YAG seam weld under argon purge (`< 42 C` peak magnet core temperature so `N52` never approaches its `80 C` max operating point).
  3. Electropolishing in non-HF choline-chloride / ethylene-glycol bath to mirror/satin `Ra < 0.18 um` (`< 0.20 um` target), followed by `ASTM F86` nitric/citric passivation.

## 2. Tier B: 4D Micro-DLP Shape-Memory Polymer & Liquid Crystal Elastomer (`Track B Cuffs`, `MZ-04 Ring Liners`, `MZ-09 Iris`)
- **Body-Heat Adaptive Cuff Formulation (`Tg = 34.5 C +/- 0.8 C`):**
  - Oligomer Base: `62 wt%` aliphatic urethane diacrylate (`CN9002` / biocompatible medical grade) + `24 wt%` isobornyl acrylate (`IBOA`) + `12 wt%` n-butyl acrylate (`BA` chain-flexibilizer tuning `Tg` strictly to `34.5 C`) + `2.0 wt%` `TPO-L` (`385 nm` biocompatible photoinitiator).
  - Measured Storage Modulus Step: `E_glassy = 90 MPa` (`20 C` easy open placement) -> `E_rubbery = 3.5 MPa` (`35.5 C` vermilion contact), recovering `95%` programmed curvature in `13.2 s` (`< 15 s`) with distributed clamping pressure `2.007 - 1.9 kPa` (`< 2.5 kPa` capillary-safe ceiling).
- **Micro-DLP Slicing &Zone-3 Wet-Grip Micro-Pillars:**
  - `15 um` Z-layers, `385 nm` UV projection (`8.5 mW/cm^2`, `1.8 s/layer`).
  - Zone 3 inner jaw tips pattern `80 um` diameter x `120 um` tall hexagonal pillars (`140 um` pitch), evacuating saliva/moisture boundary film for `1.019 N` (`> 0.90 N`) lateral shear retention.
- **MZ-09 Photo-Responsive Radial LCE Iris (`u-SLA`, `5 um` alignment):**
  - RM257 diacrylate mesogen (`1.0 eq`) + EDDET dithiol (`0.78 eq`) + bis-azobenzene/spiropyran crosslinker (`0.22 eq`), radially aligned before `405 nm` photopolymerization. Reversible constriction `6.35 mm -> 2.35 mm` in `1.68 s` under `> 2,500 lux` daylight.

## 3. Tier C: Direct-Ink-Writing (DIW) 4D Magneto-Active Elastomer (`UCC-01` & `DHM-01` Haptic Pads)
- **Formulation:** Medical-grade platinum-cured / UV-silicone (`Silbione` / `Ecoflex` Shore `25A`) compounded at `30.0 wt%` with `5 um` mean-diameter hard-magnetic `Nd2Fe14B` microparticles pre-encapsulated in `2 um` `Parylene-C` corrosion barrier + `1.5 wt%` fumed silica rheological modifier.
- **Pre-Magnetization & `JIG-MAG-01` Orientation:**
  1. Impulse-magnetize `NdFeB` ink cartridge inside a `3.0 T` pulse magnetizer.
  2. Extrude through a `150 um` tapered non-metallic nozzle (`220 kPa`, `8 mm/s`) directly into the 4-well stage of **`JIG-MAG-01`** (`8-segment Halbach ring`, uniform `B = 180 mT` in-plane field) while curing under `365/405 nm` UV LED (`60 s`) to lock horizontal remanent magnetization `M_r`.
- **Verified Actuation:** `95.6 um` shear deflection (`50 - 150 um` target) under `150 Hz` `25 ms` glasses rim pulses while rim temperature stays at `34.94 C` (`< 38.0 C`).

## 4. ISO 10993 Biocompatibility Post-Cure & Extraction Protocol (Mandatory Before Skin Contact)
1. **Ultrasonic Solvent Extraction:** `2 x 15 min` agitation in `99.9%` USP isopropanol (`IPA`) to extract all unreacted monomer/photoinitiator, followed by `15 min` sterile deionized water ultrasonic rinse.
2. **UV + Thermal Post-Cure:** `30 min` under nitrogen purge at `60 C` (`405 nm + 365 nm` dual-band chamber) to reach `> 98.5%` double-bond conversion (`FTIR` verified).
3. **MZ-09 Zwitterionic Grafting:** `90 s` UV-ozone plasma activation on `Ra < 15 nm` PMMA corneal dome followed by `60 min` surface-initiated graft polymerization in `0.5 M` `MPC` (`2-methacryloyloxyethyl phosphorylcholine`) aqueous bath, yielding a `25 um` super-hydrophilic tear-vault brush (water contact angle `< 12 deg`).
4. **Routine Care:** Washable in sterile `0.9% NaCl` saline and mild fragrance-free castile soap (`IP68` hermetic rating). Never autoclave `N52` magnetic cores (`T_max = 75 C`; use ethylene oxide `EtO` or cold sterile `70% IPA` / `H2O2` wipe).
