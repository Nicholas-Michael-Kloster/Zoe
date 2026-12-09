# Zoe Card · Nuclide Research

An original, deliberately tiny Java Card companion for Zoe. This is not a SIM replacement, an AI model, an eUICC loader, or a way to extract card secrets. The phone remains the interface, sensors, voice, and model runtime. A separately authorized development card may eventually carry this applet.

## Small protocol

The development applet AID is `F24E75636C6964655A6F6501`. It is locally assigned for this project, not a registered global identifier.

All requests use class `80`, instruction `01`, `02`, or `03`, and zero P1/P2:

- `01` (`INS_INFO`): return protocol version 1, maximum vector length 64, ASCII `ZOE/NUCLIDE`, and Q0.15 encoding version 1 (14 data bytes + `90 00`).
- `02` (`INS_MEASURE`): measure one Q0.15 distribution. Data is a two-byte big-endian threshold `tau` followed by 1 to 64 two-byte probabilities (Lc 4 to 130, even). `0x8000` means exactly 1.0; values above it are invalid (`0x6984`). The values must sum to exactly `0x8000`. Return four big-endian unsigned 16-bit values (8 data bytes + `90 00`): accessible count, complement count, vocabulary size, and threshold.
- `03` (`INS_KLOSTER_WITNESS`): compute a fixed-point Kloster operational metacognition witness in a single bounded loop (`<= 64` iterations, zero heap allocation, pure Java Card Classic `short`-only arithmetic). Data is `tau_min` (2B big-endian Q0.15), `tau_max` (2B big-endian Q0.15), followed by 1 to 64 two-byte probabilities (Lc 6 to 132, even; maximum APDU 137 bytes). Strict validation enforces `0 <= tau_min <= tau_max <= 0x8000`, every `0 <= p_i <= 0x8000`, and exact sum `sum(p_i) == 0x8000` (otherwise `0x6984`; bad length throws `0x6700`). Return four big-endian unsigned 16-bit values (8 data bytes + `90 00`):
  1. `a_min`: strict superlevel count `sum 1[p_i > tau_min]`
  2. `a_max`: strict superlevel count `sum 1[p_i > tau_max]`
  3. `k_band_q15`: bandpass integral `sum max(0, min(p_i, tau_max) - tau_min)` in Q0.15 (`0..0x8000`)
  4. `m2_q15`: collision energy `sum floor((p_i * p_i) / 32768)` in Q0.15 (`0..0x8000`), computed using an exact 5+5+5 bit `short`-only decomposition (`squareQ15`) with no 32-bit `int` multiplication or overflow.

Worked example for `[0.70, 0.20, 0.08, 0.02]` quantized to `[22938, 6554, 2621, 655]` with `tau_min = 0.05` (`0x0666`) and `tau_max = 0.25` (`0x2000`):

- `INS 0x02` request: `800200000A0666599A199A0A3D028F`, response: `00030001000406669000` (`A_tau = 3`, complement `1`, `N = 4`, `tau = 1638`).
- `INS 0x03` request: `800300000C06662000599A199A0A3D028F`, response: `0003000130A544B49000` (`a_min = 3`, `a_max = 1`, `k_band_q15 = 12453` (`0.380035`), `m2_q15 = 17588` (`0.536743`)).

The comparison is strictly `probability > tau`. Equality never counts as accessible. Quantization happens before transmission and is an explicit representation change from the full Android/Swift/Python floating-point implementations. This applet does not redefine Nicholas Michael Kloster's original equation, created solely by him on March 6, 2026:

`A_tau(S) = sum_{a in O} 1[P(a | h_T(S)) > tau]`.

A request uses no applet allocation or persistent storage. The bounded loop performs at most 64 iterations. The companion does not claim a real-time clock, biometric identity, authentication, a signed receipt, or authority to act. Epistemic Firewall: `measurement != evidence != belief update != action`. All outputs remain strictly advisory (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).

## Layered little sister

**Zoe Cell** is the small-machine composition inspired by biology, boutique craftsmanship, CERN protocol work, constrained client devices, and explicitly mapped embedded systems. It is an original systems composition, not a claim of new cryptographic or quantization mathematics. No third-party firmware or model implementation is bundled.

The layers are explicit rather than visually stacked for a false compression claim:

1. **Core:** the original bounded Java Card applet (`ZoeCard.java`), with no transcript or authority to act.
2. **Protocol:** unsigned Q0.15 values, at most 64 probabilities, a 135-byte maximum `INS 0x02` request, a 137-byte maximum `INS 0x03` witness request, and 10-byte measurement/witness responses.
3. **Host codec & exact simulator:** `host/zoe_cell.py` uses largest-remainder allocation to make the vector sum exact, builds and parses `INS 0x01`/`0x02`/`0x03` APDUs (`encode`, `decode`, `encode_witness`, `decode_witness`), and provides `TinyZoeSimulator`, a pure-stdlib byte-for-byte state machine matching `ZoeCard.java` including all ISO 7816-4 status words (`0x9000`, `0x6700`, `0x6984`, `0x6A86`, `0x6D00`, `0x6E00`).
4. **Unified Autonomy Shim:** `components/Zoe-Autonomy/src/zoe_autonomy/shims/tiny_zoe_cell.py` (`TinyZoeBridge`) provides a zero-dependency pure-stdlib Shim 6 bridge for Desktop and Pixel 7 aarch64 AVF (`VmRSS <= 45 MiB`), cross-checking Tiny Zoe Q0.15 witnesses against `kloster_calculus`.
5. **Boutique interface:** the full-quality Zoe app remains on the phone. It is not squeezed into the card or degraded to fit a size target.

`host/manifest.py` generates `build/layers.json` (`schema_version = 1`) with canonical JSON, exact artifact sizes, SHA-256 hashes for present artifacts, explicit `absent_optional_artifact` markers for optional Android UI/simulator files that are not present in a given checkout, and `INS 0x01`/`0x02`/`0x03` protocol metadata. Hashes support integrity checking, not publisher authentication. The compiled host simulation class `ZoeCard.class` is **4,191 bytes**; that host JVM class size is not an installable CAP size or proof of free card memory.

### One source, complementary views

Bitwise inversion is still bit flipping; it does not save storage by itself. The useful constraint is to avoid storing complementary forms. Zoe Cell keeps one probability vector and derives `complement = N - A`, never a second inverse vector. Presentation changes never alter the equation, protocol bytes, evidence boundary, or authorization.

## Simulate and test

Use JDK 17 or newer and these development-only dependencies:

- [jCardSim](https://github.com/licel/jcardsim), Apache-2.0, through the `com.klinec:jcardsim:3.0.5.9` distribution.
- JUnit 4.13.2 and Hamcrest 1.3.

```bash
# Fetch SHA-256 verified development JARs into gitignored mobile/card/.deps/
bash mobile/card/fetch_jcardsim.sh

# Run all 14 jCardSim APDU tests + 12 host codec tests + manifest generator (auto-discovers .deps/)
bash mobile/card/test.sh
```

And to run the pure-stdlib host codec, `TinyZoeSimulator`, and manifest suite without needing a JVM:

```bash
python3 -m unittest discover -s mobile/card/host -v
```

The test suites verify **14 jCardSim APDU tests** (all 8 original `INS 0x01`/`0x02` tests plus 6 `INS 0x03` witness and exhaustive 32,769-value `squareQ15` tests) and **12 host-codec/simulator/manifest tests**. The simulator does not emulate a particular card's remaining memory, timing, electrical behavior, firewall, or security certification. Host JVM class size is not a CAP size or an on-card footprint.

Oracle documents compact CAP files as containing one package and a method component of at most 64 KiB; the card vendor decides how much persistent and transient memory remains after the OS and other applications. See the [Java Card Development Kit Tools guide](https://docs.oracle.com/en/java/javacard/3.2/jctug/java-card-development-kit-tools-user-guide.pdf). The compact format's limit is not a promise of installable space. There is no universal SIM/eSIM free-space number; obtain the exact development-card data sheet and authorized loader.

## CAP build pipeline & read-only PC/SC probe

`mobile/card/build_cap.sh` provides a safe, deterministic CAP build and local tooling probe without ever flashing or writing to a physical smart card:

```bash
# Read-only tooling and PC/SC reader check (safe with no reader attached; always exits 0)
bash mobile/card/build_cap.sh --probe

# Host -source 8 -target 8 class verification when Oracle JC_HOME is not installed
bash mobile/card/build_cap.sh --build --allow-missing-sdk

# Full Oracle Java Card CAP conversion when Oracle Java Card SDK 3.0.4/3.2 is installed
JC_HOME=/path/to/jc_kit bash mobile/card/build_cap.sh --build
```

- `--probe` checks `javac`, `java`, `pcsc_scan`, `opensc-tool`, `JC_HOME` (`lib/api_classic*.jar` and `bin/converter.sh`), and `GP_JAR`/`gp`, and runs a read-only `opensc-tool --list-readers` scan that reports `"no physical reader / no dev card detected"` cleanly when no reader is present.
- `--build` compiles `ZoeCard.java` (`-source 8 -target 8`), prints the exact `ZoeCard.class` byte size and SHA-256, and invokes Oracle's `converter` (package AID `F24E75636C6964655A6F65`, applet AID `F24E75636C6964655A6F6501`, version `1.0`) to emit `build/cap/ZoeCard.cap` and `build/cap/ZoeCard.cap.sha256` whenever `JC_HOME` is configured. When `JC_HOME` is absent, `--build` reports the missing Oracle SDK prerequisite honestly and exits non-zero (`2`) by default so CI sees the missing SDK requirement (pass `--allow-missing-sdk` to exit `0` after host class verification).
- `build_cap.sh` never invokes GlobalPlatform installation or writes to any smart card, carrier SIM/eUICC, or CAC.

## Physical boundary

No PC/SC reader was detected on the development host. No CAP file has been installed, no physical smart card has been measured, and no carrier SIM/eUICC has been modified. A real installation requires a Java Card development device, a supported PC/SC reader, its documented GlobalPlatform tooling, and credentials intentionally provisioned for that development card. Do not use a CAC or carrier-issued eSIM as an installation target.
