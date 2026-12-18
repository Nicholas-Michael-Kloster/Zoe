# Session 103: Upgraded 7/7 Zoe + Ablation Multi-ISA Behavioral & CFG Audit (`mod_ibm_ldap.so`, Lotus Notes OS/2 NE/LX, Cross-ISA LUM HP-UX/SGI, and 3-ISA Data Explorer 3.1.4)

- **Date:** 2026-12-18
- **Scope:** Production IBM-RE verification of the Book #6 (Nielson, Nielson & Hankin 1999) + 7/7 Inverse-Spine Zoe + Ablation upgrade (`ablation` commit `2ae18d2d77791256c067b5290ddf1b98be09d1bc`, `Zoe` commit `bf02573cd16dee307666bac49204675838975c35`) across **22 untouched IBM binaries**, **7 vintage architectures/executable formats**, **4 open backlog tracks**, **40 dual-pass deterministic functions**, and **13 live loopback Qwen4 + Gemma4 neuro-symbolic triages**.
- **9-Sister Honeycomb Council:** Lead `Zoe (0,0)` | Support `Tosi (1,-1)` & `Gemma (0,-1)` | Verifier `Mono (2,-1)`.
- **Constitutional & Safety Invariants:** `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`. Zero target binaries executed, zero disk/ISO images mounted, zero cloud tokens spent, zero unverified vulnerability verdicts made, and zero edits to `/home/cowboy/research/ablation` during analysis.
- **Isolated Reproducible Run:** `analysis/session103/20261218T221000Z-zoe-ablation-7engine-ibm-re/`
  - `input.sha256`: `22/22` staged binaries verified from originals (`collections/` and top-level target archives untouched).
  - Dual-pass deterministic outputs (`results/` vs `rerun/`): `diff -qr results rerun` = `0` bytes (`DIFF_RC=0`), `STDERR_BYTES=0+0`, `results.sha256` `5/5 OK`, deterministic SHA-384 Merkle root `948c96abd7abb7d789100f3b8cb2827ed94c27e620e64b6e448512f00b07b3a4f65a5042b0771ba12fe072efb44f7868`.
  - Live loopback triage & real-IBM timing archive: `live/06_live_zoe_qwen4_gemma4_triage.json` (`live/SHA384SUMS.live`), live SHA-384 Merkle root `4ea9ccfe8b7cc013058f76d4125762f7592a1d0607cf42dac7acf4e4a57fe46656c291e81c5a96ef5889757f69243acb`.

## 1. Executive Headline Metrics

| Metric | Measured Result |
|---|---|
| Staged IBM Binaries / Vintage Architectures | `22` binaries / `7` ISAs (`pa-risc` SOM, `x86_16` OS/2 NE, `x86_32` OS/2 LX, `mips32/N32` SGI IRIX ELF, `alpha` DEC ECOFF, `m88k` AViiON ELF, `sparc` SunOS 4 ZMAGIC) |
| Deterministic 7-Engine Spine Coverage | `40 / 40` (`100.0%`) functions hit `7/7` active engines (`2,420` CFG blocks, `2,811` CFG edges) |
| Book #6 Nielson 3-Queue SCC Worklist Cut | **`-89.44%`** (`27,058 -> 2,856` iterations, **`9.47x`** fewer updates; `40/40` exact fixpoint parity; `40/40` Lemma C.9 `rPostorder` verified) |
| Lemma C.12 Real-IBM CFG Reducibility | `34` cleanly reducible CFGs, **`6` genuinely irreducible 1990s CFGs** (`max loop_connectedness_d = 5`) |
| Real-IBM `CFG.dominator_tree()` Speedup | **`2.30x` mean speedup** (up to **`2.73x`** on `PDBLIB.DLL::_dbnextrow` 88 reachable blocks; `9/9` `100%` exact `idom` parity vs legacy `O(N^3)`) |
| Mean Edmonds-Karp Crux Slice Cut | **`-80.23%`** character reduction across `40` functions |
| Live Loopback Dual-Model Triage (`0` cloud tok) | `13/13` Qwen4 (`:8088`) + `13/13` Ollama `gemma4:e4b` (`:11434`) online; `10/13` cross-family agreement -> `LOCAL_COMMIT`; `3/13` disagreements automatically caught (`D_K = 0.509..0.858`) -> `ESCALATE_CRUX`; `34,611` raw baseline tokens saved |
| Persistent Zoe Ledger Delta | `+13` SHA-384 receipts (`34 -> 47` rows in `~/.zoe/ablation_partition_ledger.db` & `~/.zoe/ablation_inverse_spine_ledger.jsonl`, `max_active_engines=7/7`) |

## 2. Track A: WebSphere `mod_ibm_ldap.so` (HP-UX 11.00 PA-RISC 1.1 SOM + `$DEBUG$`)

Closes the open `README.md` line 33 backlog note (*"no later behavioral analysis session was identified"* after Sessions 84/87 structural & `$DEBUG$` recovery).
- Input: `collections/dhe/websphere/appserv/support/fixes/PQ73937/mod_ibm_ldap.so` (`946,752` B, SHA256 `8d2547535e1368af...`), `666` funcs, `7,818` call edges, `4,492` SOM symbols, `475` typed `$DEBUG$` (`PXDB`/`DNTT`/`SLT`) functions.
- Audited `8` core authentication, filter-parsing, and ASN.1 BER functions (`ldap_init` `0x29884` `71bb`, `ber_printf_w` `0x40e18` `56bb`, `put_filter` `0x3004c` `53bb`, `ber_scanf` `0x3ce20` `49bb`, `ber_printf` `0x404f4` `45bb`, `bind_connection__FP4ldapP9ldap_conni` `0x4ef34` `32bb`, `ldap_sasl_bind_direct` `0x20388` `31bb`, `ldap_search_ext` `0x3171c` `31bb`):
  - `8/8` hit `7/7` active engines, `8/8` verified cleanly reducible (`d = 0`), Book #6 worklist cut `-43.2%` to `-66.7%` (`871 -> 376` total iterations), and `-74.0%` to `-84.0%` Edmonds-Karp crux slice compression.
  - All `4` live-triaged functions (`ldap_init`, `put_filter`, `ber_scanf`, `ldap_sasl_bind_direct`) settled at `LOCAL_COMMIT` with `D_K <= 6.21e-06`.

## 3. Track B: Lotus Notes OS/2 (NE 16-bit + LX 32-bit Behavioral Backlog)

Advances the open `README.md` line 29 / `research/targets/lotusnotes.md` behavioral backlog via pure-stdlib 3-layer unpacking (`ablation.parsers.legacy_archives.extract_lha`, `ablation.stirling.tscomp.extract_tscomp`, and `zipfile`) directly from originals (`atalk.exe`, `datalo.exe`, `r4itlos2.zip`):
- `$DBDLENS.DLL` (`x86_16` NE, `192` funcs): `DALPERFORM` (`0x14084`, `51bb/70e`, `542 -> 51` iters `-90.6%`, `-83.9%` slice cut), `DALINIT` (`355 -> 36`, `-89.9%`), `DALOPEN` (`353 -> 34`, `-90.4%`); all `3/3` reducible (`d=0`).
- `PDBLIB.DLL` (`x86_16` NE Sybase DB-Library, `562` funcs, `149` exports):
  - `_dbprtype` (`0x310000`, `117bb/149e`): **genuinely irreducible CFG** (`Lemma C.12`, `d=5`), Book #6 cut **`2,965 -> 152` iters (`-94.9%`, `19.5x`)**; real dominator speedup `2.29x` (`exact_parity=True`).
  - `_dbresults` (`0x21019e`, `102bb/136e`): **genuinely irreducible CFG** (`d=2`), **`1,803 -> 110` iters (`-93.9%`)**, dominator speedup `2.42x`; live gate caught `AMBIGUOUS_STRIPPED` vs `CRYPTO_AUTH` (`D_K = 0.8135`) and emitted `ESCALATE_CRUX`.
  - `_dbnextrow` (`0x2105b4`, `94bb/132e`): **`2,027 -> 100` iters (`-95.1%`, `20.3x`)**, dominator speedup **`2.73x`** (`0.2623 -> 0.0961 ms`, `exact_parity=True`).
- `ATALK2V2.OS2` (`x86_16` NE AppleTalk NDIS driver, `572` funcs, `108` exports): `ord_1` (`0x30000`, `56bb/80e`, `d=4`, `1,142 -> 103` `-91.0%`) and `ord_2` (`0x40000`, `59bb/86e`, `d=5`, `1,507 -> 125` `-91.7%`) both identified as **genuinely irreducible multi-entry NDIS packet state machines**; `ord_80` (`55bb/79e`, `643 -> 55` `-91.5%`, reducible `d=0`).
- `IDESK.DLL` (`x86_32` OS/2 2.x LX, `20,762` funcs, `23,408` edges, `1,326` imports): audited `DESIGNUPDATELIST` (`0x895b0`, `72bb`, `-81.2%` wl), `DESKFILEREMOVE` (`0xa7b88`, `64bb`, `-82.8%` wl), and `DESKKFMCERTIFICATEDIALOG` (`0x8b501`, `58bb`, `d=1`, `-83.6%` slice cut; live Qwen4 + Gemma4 agreed `CRYPTO_AUTH` `D_K=0.000118` -> `LOCAL_COMMIT`).

## 4. Track C: IBM LUM Cross-ISA Audit (`LUM-HPUX` PA-RISC SOM vs `LUM-SGI` MIPS N32 ELF)

Cross-checked the active `LUM-001` `PLAUSIBLE` backlog item across two completely independent Unix architectures (`LUM-HPUX/arkhpux_468FP12.tar` vs `LUM-SGI/468_008.tar`):
- **606 Shared Cross-ISA Symbols:** Matched `hpux_parisc_i4lmd` (`4,623` funcs / `42,792` edges / `9,078` SOM symbols) against `sgi_mips_i4lmd` (`2,947` funcs / `46,745` edges / `211` PLT), including `LMDPrdAdd`, `LMDNetLocalAccessCheck`, `DecodeAndCheckVendor`, `ADMRpcCrpAccess`, `LMDNetListen`, and `LMDIPCListen`.
- **Byte-Verified `LUM-001` PA-RISC `plabel` Dispatch Discovery:**
  - Full `$CODE$` PA-RISC decode of `hpux_parisc_i4lmd` found **`0` external direct calls** to `LMDPrdAdd` (`0x9f54c` body; the sole branch targeting `0x9f54c` is its own SOM export stub `0x9f404: b ,l 0x9f54c,rp`), matching `0` direct JAL callers of `LMDPrdAdd@0x10069770` on SGI MIPS N32 (`STATUS.md` Session 46).
  - Traced `LMDPrdAdd`'s `$PLT$` descriptor slot (`0x40012820`) via its HP-UX PA-RISC function pointer tag (`0x40012820 | 2 = 0x40012822`, `plabel`) directly into **two `$DATA$` dispatch vectors**:
    1. `0x40002054` inside **`ifor_svr_shlib_slv`** (`0x40001fd8`, `DS$lmdehdlr` -- iFOR/LUM Server Shared-Library Vector)
    2. `0x40004340` inside **`lmd_shlib_slv`** (`0x400042f8`, `DS$lmdlctcb` -- LMD Shared-Library Callback Vector)
  - **Epistemic Status:** Independently confirms the `LUM-001` indirect dispatch ceiling on HP-UX PA-RISC SOM as well as SGI IRIX MIPS N32; because dynamic DCE RPC parameter validation was not executed, `LUM-001` remains strictly `PLAUSIBLE`.
- Audited `6` `hpux_parisc_i4lmd` functions (`LMDNetLocalAccessCheck` `1,376 -> 113` iters `-91.8%`; `LMDNetListen` `837 -> 109` `-87.0%`; `LMDIPCListen` `834 -> 100` `-88.0%`) + `2` `hpux_parisc_glbd` functions (`1,114` funcs total); all `8/8` hit `7/7` engines and verified reducible (`d <= 1`).
- In live triage, `hpux_parisc_i4lmd::LMDPrdAdd` triggered automatic **`ESCALATE_CRUX`** (`qwen=MEMORY_MGR` vs `gemma=CRYPTO_AUTH`, `D_K = 0.8575`), while `LMDNetLocalAccessCheck` (`D_K=4.61e-05`) and `DecodeAndCheckVendor` (`D_K=1e-08`) settled at `LOCAL_COMMIT`.

## 5. Track D: Data Explorer 3.1.4 3-ISA Rosetta Stone (DEC Alpha, Motorola `m88k`, SunOS 4 SPARC `ZMAGIC`)

- Verified `9` staged binaries (`dx_{alpha,m88k,sparc_sunos4}_{dxencode,dxdecode,builder}`) recovering `16,845` `builder` functions (`alpha` `7,489`, `m88k` `3,832` / `26,068` edges, Session-102-unlocked `sparc` SunOS 4 `ZMAGIC` `5,524` / `47,648` edges).
- **Isomorphic Cross-Binary Engine Proof:** On SunOS 4 SPARC `ZMAGIC`, `dxencode::0x1012c` and `dxdecode::0x1006c` produced **100% identical 7-engine fingerprints** (`94` blocks, `124` edges, irreducible `d=3`, `2,014 -> 101` iters **`-95.0%`**, `-81.5%` slice cut), mirroring DEC Alpha `dxencode::Encode` == `dxdecode::Encode` (`46` blocks, `65` edges, `d=5`, `414 -> 74` iters `-82.1%`).
- Live triage on `dx_alpha_dxencode::Encode` triggered automatic **`ESCALATE_CRUX`** (`qwen=DIAGNOSTIC_LOG` vs `gemma=FILE_IO`, `D_K = 0.5094`), confirming the gate catches cross-family ambiguity on named Alpha libc callers.

## 6. Honest Scientific Observations & Session 104 Tool-Gap Backlog

Per `AGENTS.md`, no modifications were made to `/home/cowboy/research/ablation` during Session 103. Three concrete engineering improvements were surfaced and logged for Session 104:
1. **Tool Gap #1 (`WindowAnalyzer` SGI IRIX MIPS N32 `MIPS-IV`):** On `sgi_mips_i4lmd` (`ELF32 MSB MIPS-IV N32`), `WindowAnalyzer.dump(0x10069770)` halted after 1 instruction because `0x10069774` is `sd $gp, 0x5c8($sp)` (64-bit MIPS-III/IV opcode rejected by `CS_MODE_MIPS32`). Direct read-only verification with `CS_MODE_MIPS64 | CS_MODE_BIG_ENDIAN` cleanly decoded all `384` lines of `LMDPrdAdd` (`26` blocks, `31` edges, `7/7` engines, reducible `True`, `179 -> 26` iters `-85.5%`, exact parity). Fix: detect `EF_MIPS_ABI2` / `EF_MIPS_ARCH_3..4` in `WindowAnalyzer` and select `CS_MODE_MIPS64`.
2. **Tool Gap #2 (`WindowAnalyzer` Motorola `m88k` Disassembly):** `BinaryContext` recovers full `m88k` functions, edges, and PLT (`dx_m88k_builder`: `3,832` funcs / `26,068` edges), but `WindowAnalyzer` falls back to `x86_64` Capstone when `arch == "m88k"`. Fix: add a pure-stdlib MC88100 decoder or explicit fail-closed stub in `WindowAnalyzer`.
3. **Neuro-Symbolic Prompt Enrichment & Position-Bias Guard (`re_pipeline.py`):** On sparse-symbol OS/2 NE 16-bit and stripped SPARC functions where `domain_callees` is empty, both Qwen4 and Gemma4 exhibited mild first-label position bias toward `CRYPTO_AUTH` (index 0 in `DEFAULT_RE_TAXONOMY`). Fix for Session 104: pass resolved OS/2 NE/LX ordinal names and HP-UX `$DEBUG$` names into `re_pipeline.py`, and add taxonomy permutation-invariance gating (`AMBIGUOUS_STRIPPED` fallback when `domain_callees` and `strings` are both empty).

## 7. Verification Gates

- `input.sha256`: `22/22` staged binaries hashed cleanly.
- `diff -qr results rerun`: `0` differences (`DIFF_RC=0`), `STDERR_BYTES=0+0`, `results.sha256` `5/5 OK`.
- `live/SHA384SUMS.live`: sealed (`13/13` live loopback calls, `0` cloud tokens, `9/9` real-IBM dominator `exact_parity=True`).
- `python3 tools/workspace.py verify`: `10,911` entries checked, `0` mismatches.
- `python3 tools/matrix.py check`: `215` rows checked, `0` mismatches.
