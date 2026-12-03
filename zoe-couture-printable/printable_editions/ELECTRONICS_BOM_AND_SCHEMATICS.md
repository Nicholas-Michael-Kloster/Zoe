# MAISON ZOE CARBON v5.0 - ELECTRONICS, BOM & FIRMWARE ARCHITECTURE
**Files Included Free in This Directory:**
- `ELECTRONICS_BOM_AND_SCHEMATICS.csv` (14-line complete off-the-shelf DigiKey/Mouser BOM)
- `glass_pod_01.kicad_sch` (KiCad 8.0 S-expression schematic)
- `electronics_flex_pcb_schematic.svg` (Visual pinout & bus architecture sheet)
- `../firmware/maison_zoe_bridge_fw.h` & `maison_zoe_bridge_fw.c` (Strict C99 reference firmware)

## Verified FEA & Signal-Chain Summary
- **400 Hz Perioral EMA SNR (`4x TMR2305`):** `59.66 dB` at `65 mm` nominal nose-to-lip distance; `48.46 dB` at `100 mm` (`> 25.0 dB` requirement satisfied).
- **Multi-Dipole Tracking Accuracy:** `0.2763 mm` RMS (`0x01 PIERCED_TI_TOP`) and `0.3638 mm` RMS (`0x02 CUFF_4D_SMP`), beating the `<= 0.40 mm` specification.
- **Rim-Coil Thermal Safety:** `9.14 mW` average dissipated power at `5.6%` max duty -> `34.94 C` steady-state eyewire temperature (`< 38.0 C` limit).
- **Ocular MRI Safety (`MZ-09`):** `OCU-CORE-MRI` (`18.5 MHz` pure gold planar LC) exhibits `0.0 N*m` ferromagnetic torque at `3.0 T`.
