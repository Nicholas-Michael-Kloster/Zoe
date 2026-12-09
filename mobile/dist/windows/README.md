# Zoe Trinity · native Windows (Nuclide Research)

**A real Win32 x86_64 desktop application (not a browser wrapper, Python launcher, .NET app, or Electron bundle).** The portable `ZoeTrinity.exe` contains the three-plane measurement kernel (`INS 0x02` and `INS 0x03` Kloster witness parity), native interface, optional verified journal, and bounded local phone-link server accepting `"android"`, `"apple"`, `"laptop"`, `"nextos"`, and `"aza"` sources. Python is required only for the separate browser-deck implementation, not for this app.

## Constitutional & Epistemic Boundary

- **Epistemic Firewall:** `measurement != evidence != belief update != action`
- **Constitutional Flags:** `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.

## Run on Windows

Requirements: **64-bit Windows 10 or 11**. No compiler, Python, .NET, LLVM runtime, or administrator installation is required by the portable application.

1. Copy `ZoeTrinity.exe` to a folder you trust.
2. Open it. The local phone-link server starts **off**.
3. Measure locally with **Measure together**, or choose **Start local link** to allow local connections.
4. Use **Export JSON** for an explicit file export.

The executable is currently unsigned. Windows SmartScreen or antivirus may warn about an unrecognized new binary; do not bypass a warning unless you independently trust and verify the artifact. Compare its SHA-256 hash with `SHA256SUMS.txt`. Production code signing and a real Windows installer remain release work.

## Google Pixel + Windows

With ADB installed and the Pixel connected over USB:

```bat
adb reverse tcp:8767 tcp:8767
```

Choose **Start local link** in Windows Zoe Trinity, then open **Trinity** in Zoe on the Pixel and choose **Connect laptop**. Either side can measure. The Windows server binds to `127.0.0.1` by default; ADB reverse maps the phone's loopback port without exposing a LAN listener.

Remove the mapping afterward if desired:

```bat
adb reverse --remove tcp:8767
```

## Apple + Windows trusted Wi-Fi

Use an explicit private Windows IPv4 address and a pairing code of at least 16 characters:

```bat
set ZOE_TRINITY_PAIR=choose-a-long-local-pairing-code
ZoeTrinity.exe --lan 192.168.1.10 --start-server
```

Replace the example IP with the Windows machine's actual address. In Apple Trinity, enter that URL and pairing code. Pairing is not encryption; use only a trusted local network and non-sensitive experiments. No hotspot, firewall rule, VPN, or public relay is created by Zoe. Windows may separately prompt for network firewall permission; the user controls that decision.

For a console-free local server without the desktop window:

```bat
ZoeTrinity.exe --headless
```

Add `--duration 60` for an automatic stop after 60 seconds. Close the desktop window or interrupt the headless process to stop the server.

## Protocol parity (`INS 0x02` + `INS 0x03` Kloster Witness)

- Accepted `source` identifiers on `POST /api/measure` and `POST /api/reset`: `"android"`, `"apple"`, `"laptop"`, `"nextos"`, `"aza"`.
- `POST /api/measure` accepts an optional `tauMax` (or `tau_max`, default `0.25`) alongside `probabilities` and `tau`.
- Every measurement emits additive `"kloster"` JSON fields (`tauMin`, `tauMax`, `kBand`, `m2`, `m2Sqrt`, `m4Quartic`, `aMin`, `aMax`, `kBandQ15`, `m2Q15`, `witnessRequest`, `witnessResponse`, `epistemicFirewall`, `constitutional`) computed with exact 5+5+5-bit `square_q15` matching `ZoeCard.java` bit-for-bit across all 32,769 Q0.15 values (`0..32768`), while preserving 100% compatibility with existing JSON fields and legacy journal chain reloads.
- Worked example (`[0.70, 0.20, 0.08, 0.02]`, `tau_min = 0.05`, `tau_max = 0.25`):
  - `INS 0x02`: `800200000A0666599A199A0A3D028F` -> `00030001000406669000`
  - `INS 0x03`: `800300000C06662000599A199A0A3D028F` -> `0003000130A544B49000` (`aMin = 3`, `aMax = 1`, `kBandQ15 = 12453`, `m2Q15 = 17588`)

## Optional long-term memory

Tiny remains stateless. Add a laptop journal explicitly:

```bat
ZoeTrinity.exe --memory "%USERPROFILE%\Documents\zoe-trinity.jsonl"
```

The journal is append-only, sequence-linked, SHA-256-hashed canonical JSON, bounded to 10,000 events and 64 MiB. Loading verifies every hash and recomputes every measurement (including legacy pre-`kloster` journals and new `kloster`-enabled journals). **Fresh view** appends a reset rather than deleting history. Hash chaining is tamper evidence, not authentication or encryption. On Windows, file access is governed by the containing folder's NTFS ACL; the POSIX `0600` claim used on Linux does not apply. Choose a private folder and use one server process per journal.

## Native interface

The Win32/GDI interface uses Georgia and Consolas, porcelain panels, the Zoe woven diamond, chalice/hourglass geometry, and PLACES microcopy. Standard Windows edit controls and buttons remain in the interaction path. No camera, microphone, accessibility capture, telemetry, cloud account, model download, or autonomous action is used by Trinity.

## Build reproducibly

The implementation is C++17 in `native/`:

- `json.*`: bounded JSON parser and canonical serializer.
- `sha256.*`: SHA-256 for journal integrity.
- `trinity_core.*`: exact decimal/Q0.15 measurement (`INS 0x02` and `INS 0x03` Kloster witness), state, and journal recovery.
- `http_server.*`: bounded Winsock phone-link API with Host/Origin/protocol/pair checks and optional `tauMax`.
- `win_main.cpp`: native window, controls, geometry, and explicit exports.

Cross-compile from Linux with CMake and LLVM-MinGW (on hosts where `/media/cowboy/research` is mounted `noexec`, extract LLVM-MinGW and place `BUILD_DIR` on an executable filesystem such as `/tmp`):

```bash
mkdir -p /tmp/llvm-mingw
tar -xf /media/cowboy/research/llvm-mingw-20261104-ucrt-ubuntu-22.04-x86_64.tar.xz -C /tmp/llvm-mingw
export ZOE_MINGW_ROOT=/tmp/llvm-mingw/llvm-mingw-20261104-ucrt-ubuntu-22.04-x86_64
export BUILD_DIR=/tmp/zoe_trinity_win_build
cmake -S mobile/windows -B "$BUILD_DIR" \
  -DCMAKE_TOOLCHAIN_FILE=mobile/windows/toolchain-llvm-mingw.cmake \
  -DZOE_MINGW_ROOT="$ZOE_MINGW_ROOT" \
  -DCMAKE_BUILD_TYPE=Release
cmake --build "$BUILD_DIR" --parallel 4
WINEDEBUG=-all wine "$BUILD_DIR/trinity_core_tests.exe"
```

The verified development toolchain was [LLVM-MinGW 20261104 / LLVM 23.1.5](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261104), UCRT Ubuntu x86_64 archive, SHA-256 `919380403de87dca3c581c2053230cd298af5e891286628ba0613b7fed370926`. Portable binaries and `SHA256SUMS.txt` are stored in `mobile/dist/windows`.

A native Linux core build also runs the same tests without Wine:

```bash
g++ -O2 -std=c++17 -Wall -Wextra -Wpedantic \
  -Imobile/windows/native \
  mobile/windows/native/json.cpp \
  mobile/windows/native/sha256.cpp \
  mobile/windows/native/trinity_core.cpp \
  mobile/windows/native/tests.cpp \
  -pthread -o /tmp/trinity_linux_tests && /tmp/trinity_linux_tests
```

## Verification boundaries

Current development checks cover all 6 native core suites on Linux and Windows/Wine (including exhaustive 32,769-value Q0.15 `square_q15` parity, `INS 0x02`/`INS 0x03` APDU fixtures, `"nextos"`/`"aza"` sources, concurrent submissions, legacy and new journal reload, and tamper rejection), the actual Windows server API under Wine, and a captured native window. Ablation reports no suspicious PE markers; a separate PE import listing shows Windows system and UCRT dependencies rather than LLVM runtime DLLs.

**Wine is not Windows.** The portable app still needs a real Windows 10/11 run, signing, SmartScreen reputation, supported-device checks, large-text/accessibility review, and a physical Pixel-to-Windows connection. Apple still requires Xcode and an iPhone. No production release or perfect-security claim is made.
