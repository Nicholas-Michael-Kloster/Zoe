# Zoe-GEM OS v2 + GEOS64.SYS Commodore 64 Release Folder

> **CRITICAL HARDWARE SAFETY WARNING (ORIGINAL 1980s C64 POWER SUPPLIES):**
> **NEVER power on a vintage Commodore 64 using an original 1980s epoxy-potted C64 power supply ("brick" PSU) without first measuring the +5V DC rail under load or installing an external over-voltage protector ("C64 Saver").**
> The 7805 linear voltage regulator inside aging Commodore 64 PSUs frequently fails short-circuit / high-voltage, sending **+5.8V to +12V** directly onto the +5V logic rail and **permanently destroying irreplaceable MOS 6510 CPU, PLA (906114-01), DRAM, VIC-II, and SID 6581 chips**.
> Use a modern regulated replacement PSU (such as Keelog, Electroware, or Ray Carlsen) or a verified C64 Saver crowbar circuit before inserting any SD card, cartridge, or IEC drive.

---

## 1. Release Contents (`evidence/geos64-release/`)

All binaries in this folder are forged offline (`auto_flash_allowed=False`, `sentience_claimed=False`, `external_actions=0`, `tokens_used=0`) and verified byte-for-byte with pure-Python `.D64`, `.CVT`, and strict 14-opcode MOS 6502 execution verifiers (`guiai/gem/zoe_gem_os/geos64.py`):

| File | Size | SHA-256 | Role |
|---|---:|---|---|
| `ZOE_C64.PRG` | 23,553 bytes | `6c7a446806c1da9c6fedb6a29e3a31671634e69737631f0a80f6cd4e021e3e47` | MOS 6510 executable (`$0801` load, `10 SYS 2061` -> `$080D`), initializes VIC-II 320x200 Hi-Res Bitmap (`$D011=$3B`, `$D018=$18`, `$D020=$06`, `$D021=$0F`), copies 1,000 color bytes (`$0400-$07E7`) + 8,000 bitmap bytes (`$2000-$3F3F`), plays 3-voice SID Cmaj7 chord (`$D400-$D418`), and enters `CLI; JMP $08B7` IRQ-friendly idle loop. |
| `ZOE_GEOS.CVT` | 1,016 bytes | `4e758766782205678e7d7e96b2f70ec04c2369cb2b3d2ad6e726af1c8f29f476` | Berkeley Softworks GEOS Convert V1.0 (`PRG formatted GEOS file V1.0`) VLIR container with 254-byte Info Block, 24x21 (63-byte) Zoe Rose-Hexagon sprite icon, and `$C136` `GraphicsString` opcode stream. |
| `ZOE_GEOS_GEM.D64` | 174,848 bytes | `29977bcfba5536f6cb44792a84260e51bc56d409e0282a8c79c70a18bef9655f` | 35-track (683-sector) Commodore 1541 disk image with Track 18 BAM (`GEOS format V1.0`, `584` free sectors, `99` allocated sectors) containing `ZOE-GEM` (`0x82` PRG, 93 sectors) and `ZOE.CVT` (`0x83` USR, 4 sectors). |
| `zoe_geos_gem_c64_preview.png` | 960x600 PNG | - | 3x nearest-neighbor Colodore palette preview of the 320x200 VIC-II Hi-Res Bitmap framebuffer. |
| `zoe_geos_gem_manifest.json` | JSON | - | Deterministic build manifest, GEOS Kernal jump table vectors (`$C100-$C274`), SHA-256 digests, and constitutional honesty invariants. |

---

## 2. SD-Card Hardware Loading Instructions (Manual User Copy Only)

`auto_flash_allowed` is `False`. Copy the files manually to your FAT32 SD/microSD card on a host computer before inserting media into your Commodore 64 hardware.

### Option A: SD2IEC
1. Format an SD card as FAT32 and copy `ZOE_GEOS_GEM.D64` and `ZOE_C64.PRG` to the root directory (or a subfolder such as `/ZOE/`).
2. With the C64 powered off (using a safe PSU!), connect the SD2IEC to the IEC serial port and tape/user port power.
3. Power on the C64. Using your file browser (`FB64` / CBM-FileBrowser) or BASIC commands:
   - Mount the `.D64` image: `OPEN1,8,15,"CD:ZOE_GEOS_GEM.D64":CLOSE1`
   - Load and run the native 6510 program:
     ```basic
     LOAD "ZOE-GEM",8,1
     RUN
     ```
   - Alternatively, load `ZOE_C64.PRG` directly from the FAT32 folder without mounting the `.D64`.

### Option B: 1541 Ultimate-II+ / Ultimate 64
1. Copy `ZOE_GEOS_GEM.D64` and `ZOE_C64.PRG` onto your USB stick or microSD card.
2. Press the **Menu** button (middle button on 1541U-II+) to open the Ultimate file browser.
3. Highlight `ZOE_GEOS_GEM.D64` and select **Mount & Run** (or highlight `ZOE_C64.PRG` and choose **Run PRG**).
4. Note: 1541 Ultimate-II+ provides cycle-exact 1541 emulation and REU support for running GEOS 2.0 directly from `.D64` images.

### Option C: Pi1541
1. Copy `ZOE_GEOS_GEM.D64` into the `/1541/` directory on the Raspberry Pi microSD card.
2. Boot the Pi1541, use the OLED display and tactile buttons to select and mount `ZOE_GEOS_GEM.D64` on device `#8`.
3. On the C64 BASIC prompt, type:
   ```basic
   LOAD "ZOE-GEM",8,1
   RUN
   ```

### Option D: Kung Fu Flash
1. Copy `ZOE_C64.PRG` to the Kung Fu Flash microSD card.
2. Insert the cartridge into the C64 expansion port while powered off, then power on.
3. Select `ZOE_C64.PRG` from the Kung Fu Flash cartridge menu for instant direct RAM injection and execution (`10 SYS 2061`).

### Using `ZOE.CVT` Inside GEOS 2.0
1. Boot Commodore 64 **GEOS 2.0** (deskTop) on Drive `A:` (device `#8`).
2. Mount `ZOE_GEOS_GEM.D64` on Drive `B:` (device `#9`) or copy `ZOE.CVT` onto a GEOS-formatted disk.
3. Launch **CONVERT 2.5** (Berkeley Softworks / Maurice Randall conversion utility) inside GEOS, select `ZOE.CVT`, and convert it to native GEOS VLIR application `ZOE-GEOS+GEM`.

---

## 3. Offline Re-Verification Commands

From the repository root:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=guiai-lab /home/cowboy/security-tools/bin/python3 -m pytest -p no:cacheprovider -v guiai-lab/tests/test_geos64_6502_verifier.py
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=guiai-lab /home/cowboy/security-tools/bin/python3 scripts/verify_zoe_gem_os_suite.py --no-write
```
