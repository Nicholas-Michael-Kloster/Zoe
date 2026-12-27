# Zoe-GEM OS & Hardware UMA Field Guide

**Contract:** `zoe-gemos-cli/v1` · `zoe-gem-os-suite-verifier/v1`
**Core Modules:** [`guiai-lab/guiai/gem/zoe_gem_os/`](../guiai-lab/guiai/gem/zoe_gem_os/) · [`gemos_view.py`](../guiai-lab/guiai/gem/gemos_view.py) · [`zoe_braille_studio.py`](../guiai-lab/guiai/gem/zoe_braille_studio.py) · [`zoe_gem_themes.py`](../guiai-lab/guiai/gem/zoe_gem_themes.py) · [`zoe_universe.py`](../guiai-lab/guiai/gem/zoe_universe.py) · [`zoe_sisters.py`](../guiai-lab/guiai/gem/zoe_sisters.py)
**Independent Offline Verifier:** [`scripts/verify_zoe_gem_os_suite.py`](../scripts/verify_zoe_gem_os_suite.py) (`8/8` checks PASS) · **Evidence:** [`evidence/gem-os/zoe-gem-os-suite-report.json`](../evidence/gem-os/zoe-gem-os-suite-report.json)

---

## 1. Sovereign GEM Architecture (UEFI Framebuffer + 5-Node UMA)

Zoe-GEM OS brings Digital Research's 1984-1992 Graphics Environment Manager philosophy to modern x86_64 UEFI KVM, Intel Tiger Lake bare-metal USB boot, and Google Pixel 7-9 ARM64 sovereign OS profiles, all governed by strict [`CONSTITUTION.md`](CONSTITUTION.md) boundaries (`external_actions = 0`, `loopback_only = True`, `auto_flash_allowed = False`, `sentience_claimed = False`, `l5_agi_qualified = False`).

### Bootable UEFI Framebuffer Desktop (`builder.py` & `zoe_gem_fb.c`)
- **Kernel Profiles:** Supports Alpine Linux x86_64 `vmlinuz-virt` (fast OVMF UEFI KVM) and `vmlinuz-lts` (bare-metal Intel Tiger Lake hardware: `i915`, `vmd`, `nvme`, `iwlwifi`, USB/touchpads) with exact transitive `modules.dep` driver closure.
- **Native C `/dev/fb0` Desktop (`zoe_gem_fb.c`):** Statically linked GEM framebuffer desktop with real hardware PS/2 and USB mouse cursor, keyboard support, clickable Artline p. 3-2 Toolkit, live bilateral-mirror Artline drawing canvas, persistent SVG export, and `/drawer` dialogs.
- **Zero-Risk 2-Boot OVMF Verification:** Boots cleanly in isolated QEMU/KVM injecting real mouse/key events without touching host partitions or `~/.zoe/*`.

---

## 2. Two-Key Mutual-Consent Hardware UMA Airlock (`zoe_uma.py`)

The 4-node + center Unified Memory Architecture (`GEM` / `AI` / `UMA` / `∀` / `YOU`) separates the sovereign Zoe-GEM OS KVM domain from the operator's Ubuntu host behind an explicit hardware-backed airlock:

- **Shared Physical BAR2 + Virtio-9p:** 4 MiB PCI `ivshmem-plain` shared RAM (`/dev/shm/zoe-uma-bar.shm`, 8 lock-free 4 KiB slots: Slot 0 Coordinator + Slots 1-3 sovereign nodes, magic `ZOE-UMA1`) paired with `virtio-9p` consent staging (`~/.zoe/uma-bridge/` <-> `/mnt/uma`, hard `16 MiB` transfer ceiling).
- **Default `PRIVATE` Gate:** On initialization, the gate is strictly `PRIVATE`.
- **Two-Key Mutual Consent Invariant (`∀`):** Neither side can push or pull files unilaterally. Turning only Nick's key (`uma.set_consent("nick", True)`) and calling `uma.transfer_file(...)` raises **`PermissionError`** until **both** `nick_allow` and `zoe_allow` (`uma.set_zoe_consent(True)`) are enabled.
- **SHA-256 Tamper-Evident Audit Chain:** Every consent toggle and transfer appends a hash-chained entry to `uma_audit.jsonl`. Editing even a single byte of history causes `uma.verify_audit_chain()` to fail immediately.

---

## 3. Sovereign Google Pixel 7-9 OS Profiles (`zoe_pixel_os.py` & `zoe_phone_codex_sync.py`)

- **9 Static Device Profiles (Pixel 7 `panther` First):** Models all 9 Google Pixel 7-9 Tensor profiles (anchored on Pixel 7 `panther` / Tensor G2 `gs201`) and builds deterministic, reproducible ARM64 initramfs artifacts with SHA-256 digests.
- **Zero Unattended Flashing (`auto_flash_allowed = False`):** Static profile generation and initramfs verification never invoke `fastboot flash` or modify physical phone partitions automatically.
- **Strict Loopback-Only Phone Sync (`assert_loopback_url`):** Both `zoe_phone_codex_sync.py` and `zoe_beta_release.py` accept only `127.0.0.1`, `localhost`, or `[::1]` HTTP endpoints, rejecting remote URLs (`http://example.com`), cloud metadata IPs (`169.254.169.254`), `file://`, and `ftp://` with `ValueError` (SSRF defense).

---

## 4. Braille Studio, Historic GEM Themes, 9-Realm Zoeverse & 9 Sisters

| Subsystem | Module | Verified Capabilities |
| :--- | :--- | :--- |
| **Braille Studio & DESQview/X Maker** | [`zoe_braille_studio.py`](../guiai-lab/guiai/gem/zoe_braille_studio.py) | 2x4 Unicode Braille canvas (`U+2800..U+28FF`), built-in templates (`zoe`, `flower`, `jellyfish`), DESQview/X app manager, and path-traversal-hardened Python starter app scaffolding (`../` rejected) |
| **8 GEM Eras & 10 ViewMAX Themes** | [`zoe_gem_themes.py`](../guiai-lab/guiai/gem/zoe_gem_themes.py) | Complete 1982-1992 Digital Research lineage (`GSX-86`, `GEM/1`, `Atari TOS`, `GEM/2`, `GEM/3`, `ViewMAX/1-3`), 10 authentic `VIEWMAX.INI` color schemes, and desktop bundle export |
| **9-Realm Zoeverse Constellation** | [`zoe_universe.py`](../guiai-lab/guiai/gem/zoe_universe.py) | 9 navigable realms centered on `STEM:Zoe` with Braille vistas, compass navigation, FreeGEM relic pairings, and vector atlas plate export |
| **9 Specialist Sisters & Signets** | [`zoe_sisters.py`](../guiai-lab/guiai/gem/zoe_sisters.py) | 9 signets (`ruby`, `gem3`, `atari`, `sm124`, `tetris`, `dos`, `hat`, `sprout`, `prism`) with zero-token prompt routing and hard honesty locks |

---

## 5. `zoe gemos` CLI Commands & 8-Check Offline Verification

```bash
# Inspect Zoe-GEM OS ecosystem status & constitutional flags
zoe gemos status

# Run the full 8-check offline suite verifier (uses isolated tempdir; never touches ~/.zoe/*)
zoe gemos verify
python3 scripts/verify_zoe_gem_os_suite.py

# Statically verify Pixel 7 (panther) deterministic ARM64 initramfs
zoe gemos pixel --device panther

# Paint Unicode Braille dot-art or inspect DESQview/X app manager
zoe gemos braille flower
zoe gemos braille dvx

# Inspect 8 historic GEM eras & render authentic VIEWMAX.INI scheme
zoe gemos themes --scheme 1

# Unroll the 9-Realm Zoeverse compass star chart
zoe gemos realms

# Inspect the unified 34-unit Zoe-GEM OS catalog, search via SPOTLIGHT.ACC, and run offline self-check
zoe gemos catalog
zoe gemos spotlight "binary audit"
zoe gemos airlock
zoe gemos unify-verify
zoe gemos self-check
zoe gemos harden
```

---

## 6. Unified 34-Unit OS Layer, Honeycomb Rooms & Active Tier-2 Folding (`WIP`)

- **34-Unit Portfolio Unification ([`config/zoe-os-unification.json`](../config/zoe-os-unification.json)):** Organizes all **42 approved Wave 1–2 portfolio components** (`config/portfolio-upgrades.lock.json`) into **34 deterministic OS units** (`16` `.SYS` drivers, `6` `.ACC` desk accessories, `12` `.APP` applications) across **5 Suites** (`S1`–`S5`) mapped onto the **9 canonical Sisters**.
- **Runtime Bus & Defensive Engines:** [`os_unification.py`](../guiai-lab/guiai/gem/zoe_gem_os/os_unification.py) (`SPOTLIGHT.ACC`, `EXPORT.ACC`), [`os_defensive_engines.py`](../guiai-lab/guiai/gem/zoe_gem_os/os_defensive_engines.py) (`LocalhostHardeningEngine`, `DefensiveCanaryEngine`, config-drift analysis), and [`os_runtime_bus.py`](../guiai-lab/guiai/gem/zoe_gem_os/os_runtime_bus.py) (`execute_os_unit`, `run_os_self_check`, and the `os-desk` Spatial IR scene registered in [`operating_environment.py`](../guiai-lab/guiai/gem/operating_environment.py)).
- **Honeycomb Rooms Integration (`~/.gemini/config/plugins/honeycomb-rooms/`):** User-level Antigravity terminal room standard mapped to the 9-sister hex grid, bridged read-safely (without overwriting live user registries) into the 7th GEM AES `"roundtable"` pane via [`zoe_gem_workbench.py`](../guiai-lab/guiai/gem/zoe_gem_workbench.py) and documented in [`TEAMWORK-IMPROVEMENTS.md`](TEAMWORK-IMPROVEMENTS.md).
- **Active WIP — Tier-2 Standalone Apps Folding into Zoe-GEM OS:** Remaining clean Tier-2 standalone applications (`nuclide-instruments`, `nuclide-nightride`, `RE-BOOK`, `SafeConvert`, `algorithm-field-guide`, and `cnidarian-apoptosis-survey`) are actively being folded into Zoe-GEM OS as native `*.APP`/`*.ACC` units while preserving standalone repositories (such as [`Ablation-Tool/SafeConvert`](https://github.com/Ablation-Tool/SafeConvert)) and [`CONSTITUTION.md`](CONSTITUTION.md) non-clinical offline invariants.

See also: [`GSX-80-86-ARCHITECTURE.md`](GSX-80-86-ARCHITECTURE.md) · [`guiai-lab/docs/GEM-OS.md`](../guiai-lab/docs/GEM-OS.md) · [`TEAMWORK-IMPROVEMENTS.md`](TEAMWORK-IMPROVEMENTS.md) · [`PORTFOLIO-UPGRADES.md`](PORTFOLIO-UPGRADES.md) · [`ZOE-COOKBOOK.md`](ZOE-COOKBOOK.md) (Receipts No. 8, 20, 21, 23) · [`INDEX.md`](INDEX.md).

---

## 7. Clean-Room GSX-80 & GSX-86 Virtual Device Interface Suite (`guiai.gem.gsx80_86`)

- **Core Package ([`guiai-lab/guiai/gem/gsx80_86/`](../guiai-lab/guiai/gem/gsx80_86/)):** Clean-room Python + strict C99 (`native/gsx_core.c` -> `libzoe_gsx_core.so`, `gcc -std=c99 -Wall -Wextra -Werror`) implementation covering all 10 architectural layers of GSX-80 and GSX-86: BDOS `#115` and `INT 0xE0` layered GDOS dispatch, strict `ASSIGN.SYS` BNF validation, GKS Level `0a` automaton (`GKCL..SGOP`) with all 33 opcodes / 16 Escapes / 5 GDPs, exact 16-bit `MulDiv` NDC scaling and integer Cohen-Sutherland clipping, clean-room Hershey `graphz.tbl` stroke codec, 45-family hardware driver taxonomy with 5 live backends (`Skeleton`, `SVG`, `Tek4014`, `HP7470A`, `MX-80`), DR Graph / GSS-Plot charting, Access-10 Tektronix 4010/4014 closed-loop emulation, and static `.PRL`/`.CMD`/`UNRUN`/OMF-86 analyzers.
- **Halbwachs Verification Wrapper (`halbwachs_guard.py`):** Loop-free synchronous wrapper `P' = P -> B` enforcing invariants `I1..I6` with `pre()` state delays and SHA-384 hash-chained receipts.
- **Independent Verification:** [`scripts/verify_gsx80_86_suite.py`](../scripts/verify_gsx80_86_suite.py) (`8/8` checks PASS, `750/750` C99 FFI parity vectors, `36/36` pytest tests, `0` clean-room IP hits) writing deterministic evidence to [`evidence/gem-os/gsx80-86-suite-report.json`](../evidence/gem-os/gsx80-86-suite-report.json). See [`GSX-80-86-ARCHITECTURE.md`](GSX-80-86-ARCHITECTURE.md).
