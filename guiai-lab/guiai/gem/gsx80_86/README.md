# Clean-Room GSX-80 & GSX-86 Virtual Device Interface Suite (`guiai.gem.gsx80_86`)

`guiai.gem.gsx80_86` implements an original, clean-room Python + C99 runtime covering all 10 architectural layers of Digital Research / Graphic Software Systems GSX-80 and GSX-86 (1982-1984), wrapped in a loop-free Halbwachs synchronous verification kernel (`P' = P -> B`) with SHA-384 receipts.

## Architecture

```text
  GSX-80 BDOS #115 / GSX-86 INT 0xE0 (CL=115, CH[7..4]=Layer, CH[3..0]=Func)
        |
        v
  +-----------------------+     +----------------------------------------+
  | Halbwachs Wrapper P'  | --> | GKS Level 0a Automaton (GKCL..SGOP)    |
  | I1..I6 + pre() delays |     | 33 Opcodes, 16 Escapes, 5 GDPs, MulDiv |
  +-----------------------+     +----------------------------------------+
                                    |          |            |
                          +---------+          v            +----------+
                          v             Hershey Fonts                  v
                  DR Graph / GSS-Plot   (graphz.tbl)        5 Live GIOS Drivers
                                                            (Skeleton, SVG, Tek4014,
                                                             HP7470A, MX-80 Raster)
                                                                       |
                                                                       v
                                                            Access-10 Emulator
                                                            (Layer-1 Serial Loop)
```

## Quick Start & Verification

```bash
# Build strict C99 FFI core (zero warnings)
gcc -std=c99 -Wall -Wextra -Werror -O2 -shared -fPIC \
  -o guiai-lab/guiai/gem/gsx80_86/native/libzoe_gsx_core.so \
  guiai-lab/guiai/gem/gsx80_86/native/gsx_core.c

# Run unit, C99 parity, closed-loop Tek4014<->Access-10, and firewall tests
/home/cowboy/security-tools/bin/python3 -m pytest \
  guiai-lab/tests/test_gsx80_86_cleanroom.py -q

# Run independent offline verifier & generate SHA-384 evidence ledger
/home/cowboy/security-tools/bin/python3 scripts/verify_gsx80_86_suite.py
```

## Scope & Constitutional Boundaries

- **Clean-room only:** Zero proprietary Digital Research or Graphic Software Systems source files or binaries exist in this package.
- **Non-clinical framing:** `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.
- **Honest limit:** Binary `.PRL`, `.CMD`, `UNRUN`, and Intel OMF-86 modules analyze and simulate relocation layouts statically; they do not boot or execute untrusted 8080/8086 machine code on the host CPU.
