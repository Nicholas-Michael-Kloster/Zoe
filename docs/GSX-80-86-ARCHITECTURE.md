# Clean-Room GSX-80 & GSX-86 Architecture Guide

**Contract:** `zoe-gsx80-86-suite-verifier/v1`  
**Package:** [`guiai-lab/guiai/gem/gsx80_86/`](../guiai-lab/guiai/gem/gsx80_86/)  
**Verifier:** [`scripts/verify_gsx80_86_suite.py`](../scripts/verify_gsx80_86_suite.py) (`8/8` checks PASS)  
**Evidence:** [`evidence/gem-os/gsx80-86-suite-report.json`](../evidence/gem-os/gsx80-86-suite-report.json)

## 1. Ten-Subsystem Clean-Room Coverage

| Module | GSX Layer | Verified Capability |
| :--- | :--- | :--- |
| `muldiv.py` + `native/gsx_core.c` | `util/`, `kernel/sgdcndc` | Exact 16-bit unsigned `MulDiv(a,b,d)` with `#DE` overflow detection, 15-bit NDC `[0, 32767]` <-> DC scaling, exact integer Cohen-Sutherland clipper, C99 FFI parity |
| `gdos.py` | `gsx/gsx80`, `gsx/gsx86` | GSX-80 BDOS `#115` 5-slot `.PRL` driver swapper; GSX-86 `INT 0xE0`/`0xE1` `CL=115` layered dispatcher (`CH[7..4]` Layer, `CH[3..0]` Func `0..7`), strict `ASSIGN.SYS` BNF parser (`AH=0..4`), Layer-1 serial PassThrough (`BH=0..6`) |
| `gks_kernel.py` | `kernel/` | GKS Level `0a` state automaton (`GKCL..SGOP`), all 33 GSX opcodes, 16 Escapes, 5 GDPs, bidirectional `.gsx` binary codec compatible with `seasip_gem.py` |
| `hershey.py` | `fonts/` | Clean-room `graphz.tbl` binary codec (`388`-byte font descriptors, `128`-byte CP/M sector addressing, 20-vector flush buffer, rotation, scale, clipping) + original geometric ASCII stroke font |
| `drivers.py` | `dd/` (45 hardware families) | Structured catalog of all 45 hardware driver families + 5 live GIOS backends (`SkeletonVerifierDriver`, `NdcSvgDriver`, `Tek4014Driver`, `Hp7470PlotterDriver`, `Mx80RasterPrinterDriver` with ESC/P & PBM export) |
| `plot_graph.py` | `plot/`, `graph/` | Declarative DR Graph & GSS-Plot compiler (up to 5 curves, bars, lines, scatter, error bars, pie slices, gridlines, legends) emitting pure GSX NDC opcodes |
| `access10.py` | `access10/` | Clean-room Tektronix 4010/4012/4014 terminal state machine (`ALPHA`, `GRAPH_VECTOR`, `ESC_SEQ`, `GIN_CROSSHAIR`) closed-loop wired to `Tek4014Driver` over Layer-1 GDOS serial I/O |
| `cpm_tools.py` | `io/`, `tools/` | CP/M-80 `.PRL` page relocator, CP/M-86 `.CMD` header & `PLoad` validator, `UNRUN` Aux4 fixup simulator, and Intel OMF-86 record checksum parser |
| `halbwachs_guard.py` | Synchronous Verification | Loop-free bounded-time verification wrapper `P' = P -> B` with `pre()` state delays enforcing invariants `I1..I6` and SHA-384 hash-chained receipts |

## 2. Halbwachs Safety Invariants (`I1..I6`)

1. **`I1_NO_DRAW_OUTSIDE_WSAC`:** Rejects drawing opcodes `6..11` whenever `gksopr` is not `WSAC` or `SGOP`.
2. **`I2_NDC_15BIT_BOUND`:** Rejects any vertex outside strict integer `[0, 32767]`.
3. **`I3_MULDIV_NO_OVERFLOW`:** Preempts `d == 0` and `(a * b) >> 16 >= d` before 16-bit quotient overflow.
4. **`I4_NO_UNBOUND_LAYER_PASSTHROUGH`:** Preempts GSX-86 `Func 5` calls to `UNBOUND` non-comm layers cleanly rather than aborting via CP/M `BDOS 0`.
5. **`I5_ASSIGN_SYS_NO_WILDCARD_OR_TRAVERSAL`:** Rejects `*`, `?`, `/`, `\`, and `..` in `ASSIGN.SYS` entries (`AH=1`).
6. **`I6_CLIP_COVARIANT_BOUNDS`:** Guarantees every clipped segment emitted by integer Cohen-Sutherland lies strictly inside `[xmin, xmax] x [ymin, ymax]`.

## 3. Verification Commands

```bash
/home/cowboy/security-tools/bin/python3 -m pytest \
  /home/cowboy/research/Zoe/guiai-lab/tests/test_gsx80_86_cleanroom.py \
  /home/cowboy/research/Zoe/guiai-lab/tests/test_zoe_gem_aes_vdi_core.py -q
/home/cowboy/security-tools/bin/python3 /home/cowboy/research/Zoe/scripts/verify_gsx80_86_suite.py
/home/cowboy/security-tools/bin/python3 /home/cowboy/research/Zoe/scripts/verify_wave3_seasip_gem.py
```

## 4. Constitutional & Clean-Room Boundaries

All modules preserve `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, and `l5_agi_qualified=False`. No proprietary DRI/GSS source files are included.
