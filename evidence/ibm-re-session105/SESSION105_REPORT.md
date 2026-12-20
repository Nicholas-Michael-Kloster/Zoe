# Session 105: 6-Format Multi-ISA IBM-RE Behavioral Audit (TWS 3-ISA Rosetta, Net.Data NUMA-Q, Bare-Metal x86-16 ROMs, and PowerPC CHRP/IPLROM)

- **Date:** 2026-12-20
- **Ablation Commit:** `eac96b8205c55f627fd48ffa5d8b6e46ca6d1919` (`v2.97.0` with all 4 Session 104 tool-gap closures active; zero edits to `/home/cowboy/research/ablation` during analysis per `IBM-RE/AGENTS.md` Rule #5)
- **9-Sister Honeycomb Council:** Lead `Zoe (0,0)` | Support `Tetra (1,0)` | Verifier `Mono (2,-1)`
- **Constitutional & Scope Guardrails:** `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`. Strictly non-executing read-only static analysis; zero target binaries executed, zero disk/ISO images mounted, zero cloud tokens spent, zero unverified vulnerability verdicts made.
- **Isolated Run Directory:** `analysis/session105/20261220T003000Z-tws-netdata-rom-iplrom-6isa/`
  - `input.sha256`: `22/22` pinned binaries verified (`OK`).
  - Dual-pass deterministic proof (`results/` vs `rerun/`): `RC1=0`, `RC2=0`, `diff -qr results rerun` = `0` bytes (`DIFF_RC=0`), `STDERR_BYTES=0+0`, `results.sha256` `5/5 OK`, deterministic SHA-384 Merkle root `ff916ed0f0773b0b27b2593f7279bc9f4b743a4a32c341e0613549cefc20cba5e111b11ce4a4ef573704024ff4e1796c`.
  - Live loopback triage & dominator proof: `live/06_live_session105_triage_and_dom.json` (`live/SHA384SUMS.live` `OK`).

## 1. Aggregate Deterministic & Live Results

| Metric | Measured Result | Verification |
| :--- | :--- | :--- |
| Pinned Untouched IBM Binaries | `22` across `5` CPU ISAs (`alpha`, `mips32/N32`, `ppc32`, `x86_16`, `x86_32`) & `6` formats | `input.sha256` `22/22 OK` |
| Functions Audited (Dual-Pass) | `45` (`1,712` reachable blocks, `3,395` CFG edges) | `diff -qr results rerun` = `0` |
| `7/7` Active Inverse-Spine Engines | `44 / 45` (`1` single-block Option ROM jump trampoline `_rom0_init_target`) | `44/44` exact fixpoint parity |
| Book #6 Nielson 3-Queue SCC Worklist Cut | **`-90.13%`** (`36,583 -> 3,610` iterations, **`10.13x`** fewer updates) | `44/44` Lemma C.9 `rPostorder` verified |
| Edmonds-Karp Crux Slice Cut | **`-82.49%`** mean across all `45` functions | Deterministic min-cut |
| Real Bare-Metal Irreducible CFGs Found | **`3`** (`cd7200::sub_227c0` `d=11`, `cd7200::sub_2b420` `d=8`, `7527v122::sub_110d2` `d=4`) | Lemma C.12 exact |
| Real-IBM Book #6 Dominator Speedup | **`2.12x` mean** across `8/8` multi-block CFGs (peak **`3.93x`** on MIPS-IV N32 `send_the_mailBDMFT`) | `8/8` `100%` exact `idom` parity |
| Live Loopback Triage (`Qwen4` + `Gemma4`) | `14/14` functions (`5` `LOCAL_COMMIT`, `9` `ESCALATE_CRUX`, **`3/3` sparse-evidence catches**), **`44,873` baseline tokens saved** | `0` cloud tokens, ledger `55 -> 69` rows |

## 2. Per-Track Observed Findings

### Track A: TWS-ExoticPlatforms `8.3.0-FP0008` 3-ISA Rosetta Stone (`18` functions)
- **Platforms:** SGI IRIX MIPS-IV N32 (`e_flags=0x30000024`), Compaq Tru64 OSF/1 Alpha ECOFF (`0x0183`), and Sequent DYNIX/ptx ELF32 i386 across `bin/netman`, `bin/mailman`, and `bin/batchman`.
- **Cross-ISA Symbol Parity:** `4,504` shared named symbols in `netman`, `4,740` in `mailman`, `4,747` in `batchman` between SGI IRIX MIPS-IV N32 and Tru64 Alpha ECOFF. All 3 ports statically embed `OpenSSL 0.9.8j` (`MaestroCat`).
- **Session 104 Gap #1 Field Confirmation:** All `6/6` brand-new unseen SGI IRIX MIPS-IV N32 TWS functions decoded full `384/384` instruction windows cleanly (zero halts); `irix_mailman::send_the_mailBDMFT` reached `94/104` blocks with `-94.9%` worklist reduction (`3,229 -> 166`) and **`3.93x`** dominator speedup (`0.4380 -> 0.1115 ms`).
- **Live 3-ISA Rosetta Stone Triage:** `dynix_netman::sec_make_file` committed `FILE_IO` (`D_K=0.0425`, matching Alpha `sec_make_file` `FILE_IO/FILE_IO`), and `alpha_batchman::TWS_SSL_connect` committed `NET_IPC_RPC` (`D_K=0.0444`).

### Track B: IBM Net.Data v7.2 Sequent NUMA-Q CGI Web-to-DB2 Gateway (`10` functions)
- **Binaries:** `cgi-bin/db2www` + `libdtwcgi.so` (`1,548` funcs, `3,939` strings, internal banner `Net.Data Version 7.1`), `libdtwsql.so`, `libdtwsys.so` (DYNIX/ptx ELF32 i386).
- **Results:** `10/10` hit `7/7` engines, `-89.77%` Book #6 worklist cut (`7,742 -> 792`), `-84.25%` slice cut.
- **Recovered Behavior:** `libdtwcgi::DTWSendMail` implements an embedded SMTP client (`analyzeMessageText`, `ConnectToServer`, `CheckResponse`); `libdtwsql::process_stored_procedure` (`45/53` blocks, `-92.4%` wl) achieved exact live consensus `DATABASE_SQL / DATABASE_SQL` (`D_K=6.49e-06 -> LOCAL_COMMIT`); `libdtwsys::sub_3c71_sys_dispatch` (`58/71` blocks) ran `2,298 -> 228` iters (`-90.1%`, `1.64x` dom).

### Track C: Bare-Metal x86-16 Embedded ROMs (`8` functions + 4-Revision Diff)
- **4-Revision IBM 7526 NEC V25 Evolution (`1987,1996`, `131,072` B each):**
  - `7526b323.bin -> 7526b325.bin`: `105,879` B (`80.78%`, `30/32` 4 KiB blocks shifted).
  - `7526b325.bin -> 7526b331.bin`: `104,596` B (`79.80%`, `31/32` 4 KiB blocks shifted).
  - `7526b331.bin -> 7526B341.BIN`: **`16,895` B (`12.89%`, `25/32` 4 KiB blocks)** - targeted maintenance patch!
  - `7527v122.bin -> pft0121m.bin`: `104,055` B (`79.39%`, `32/32` 4 KiB blocks).
- **Massive Book #6 Worklist Cuts:** Overall **`-94.76%`** (`10,200 -> 534`, `19.1x`), peaking at `-97.1%` (`3,499 -> 100`) on `7526b323::sub_191f4_comm_handler` (`2.09x` dom) and `-95.7%` (`2,068 -> 90`) on irreducible `d=4` `7527v122::sub_110d2_panel_svc` (`1.94x` dom).
- **Live Sparse-Evidence Guard Validation:** Both stripped `7526b323::sub_191f4` (`0` anchors) and `7527v122::sub_110d2` (`0` anchors) saw Qwen4 & Gemma4 collapse to blind `CRYPTO_AUTH` (`D_K <= 5.01e-06`), and Session 104's `sparse_evidence_guard` caught BOTH live (`sparse=True -> ESCALATE_CRUX`)!

### Track D: Bare-Metal PowerPC Firmware (`cd7200` CHRP PPC32 + 1997 RS/6000 XCOFF `IPLROM`, `9` functions)
- **`ppc_iplrom_1997.xcoff` (`764` funcs, `714` intact named symbols, `3,814` call edges):** `100%` block reachability on `init_tftp_read` (`40/40`), `init_net_boot` (`61/61`, `store_params_in_IPLCB`), `iplc` (`56/56`, `platform_decider`, `full_cache_flush`), `setup_initialization_block` (`22/22`, `read_reg32`, `write_reg32`), and `net_error_handler` (`79/79`, `ether_open`, `fddi_open`, `1.60x` dom). Both `do_bootp` (`D_K=0.00262`) and `init_tftp_read` (`D_K=0.000708`) achieved live `LOCAL_COMMIT NET_IPC_RPC`!
- **`ppc_cd7200_bootfile.exe` (Sectionless CHRP PPC32):** Uncovered two genuinely irreducible PowerPC bare-metal CFGs: `sub_227c0_diag_loader` (**`d=11`**, `2,614 -> 158` = `-94.0%` wl) and `sub_2b420_device_io` (**`d=8`**, `71/71` blocks, `1,310 -> 95` = `-92.8%` wl, **`2.29x` dom**). On stripped `sub_44e0_chrp_boot` (`0` anchors), `sparse_evidence_guard` fired its 3rd live catch (`CRYPTO_AUTH` `D_K=1.41e-06 -> ESCALATE_CRUX`).

## 3. Three New Field Tool Gaps Surfaced (Logged Read-Only for Future Closure)

1. **S105 Gap #1 (Tru64 Alpha ECOFF `.got` Symbol Resolution in `re_pipeline.py`):** Alpha indirect calls through `.got` (`0x14003e7a8`, `0x140042b10`) appear as raw hex addresses in `domain_callees` rather than resolving through `_alpha_got_calls` / ECOFF symbol tables.
2. **S105 Gap #2 (XCOFF32 `.data`/`.rodata` String Extraction in `WindowAnalyzer._load_xcoff()`):** `ppc_iplrom_1997.xcoff` exposed `714` symbols in `BinaryContext` but only `1` string in `WindowAnalyzer.strings`.
3. **S105 Gap #3 (`x86_16` Bare-Metal ROM Trampoline & Jump-Table CFG Following):** `rom_madge_multi.rom::_rom0_init_target` (`0x15: jmp 0x12c`) and `7526b323::sub_aa32` (`81` `BinaryContext` callees, `1/4` CFG blocks) need 16-bit trampoline following and indirect dispatch awareness in `build_intra_function_cfg()`.
