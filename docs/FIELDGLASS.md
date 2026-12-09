# Zoe Fieldglass - Phone-to-Telemetry & Specimen Field Instrument

**Live Interactive Showcase (31 Specimens):** [https://nicholas-michael-kloster.github.io/fieldglass/](https://nicholas-michael-kloster.github.io/fieldglass/)
**Standalone Repo & DIY Teaching Guide:** [https://github.com/Nicholas-Michael-Kloster/fieldglass](https://github.com/Nicholas-Michael-Kloster/fieldglass) · [HOW_IT_WORKS.md](https://github.com/Nicholas-Michael-Kloster/fieldglass/blob/main/HOW_IT_WORKS.md)

## Overview

`guiai.gem.zoe_fieldglass` (`FIELDGLASS_CONTRACT = "zoe-fieldglass/v1"`, `FIELDGLASS_UPLOAD_CONTRACT = "zoe-fieldglass-upload/v1"`) connects real-world 4K phone captures directly to Zoe's native GEM modules (`guiai.gem.chiasm`, `guiai.gem.zoe_braille_studio`, `guiai.gem.render`, and `guiai.gem.eliza_vision_chat`):

1. **Sharpest 4K Frame Auto-Selection** - discrete 2D Laplacian edge variance (`laplacian_sharpness`) picks the crispest frame in any video window.
2. **Perspective Deskew + Gaussian Illumination Division** - flattens angled book/specimen photos and erases uneven lamp shadows (`gray / gaussian_filter(gray, sigma=45)`).
3. **Scalable Vector SVG + 2x4 Unicode Braille** - thread-safe OO Matplotlib (`Figure` + `FigureCanvasSVG`) two-tone `contourf` archival engraving + `BrailleCanvas` Bayer-dithered terminal specimens.
4. **Live Kloster $A_{\tau}(p_t)$ Telemetry & Causal Chiasm** - measures $A_{\tau}(p) = |\{x \in X : p(x) > \tau\}| = \sum_{x \in X} \mathbf{1}[p(x) > \tau]$ alongside Shannon $H_1$, Renyi $H_2$, quartic purity $M_4^{1/4}$, and `guiai.gem.chiasm` Persistent Filtration Tomography.
5. **Streaming Video Upload & Zoe Recall (`127.0.0.1:8765`)** - streams MP4, MOV, M4V, WebM, MKV, and AVI clips from Android (`research.zoetic.zoe`) or the browser workbench (`/fieldglass`), extracts artifacts, runs optional offline/BYOK Zoe Vision analysis, and records recallable `subject="fieldglass_video"` memory facts in `ZoeElizaEngine`.
6. **Loopback USB Phone Showcase** - Range-capable (`206 Partial Content`) `127.0.0.1` HTTP servers (`:8765` artifact routes and `:8776` static showcase) + `adb reverse` for zero-cloud playback on Android/Pixel devices.

## Workstation Video Upload Pipeline (`:8765`)

Served by `guiai.gem.eliza_view` + `guiai.gem._eliza_routes` over strict loopback (`127.0.0.1` / `localhost` / `[::1]` Host & Origin validation):

- **`GET /fieldglass`** - zero-CDN self-contained HTML5 workbench (drag-and-drop / file picker, live XHR progress bar, cancel support, video player, sharpest frame, archival plate, SVG, Causal Chiasm SVG, 2x4 Braille, and "Ask Zoe About This Video" `/api/chat` bar). Embeddable inside Zoe Desktop (`desktop/desktop_home.html` `paneFieldglass`, launchable via `python3 desktop/zoe_desktop.py --start fieldglass`).
- **`POST /api/fieldglass/upload`** - Python 3.14-safe bounded streaming `multipart/form-data` and raw binary (`video/*`) uploader (up to `512 MiB` default via `MAX_FIELDGLASS_UPLOAD_BYTES`, configurable up to `2.5 GiB` via `ZOE_FIELDGLASS_MAX_UPLOAD_BYTES`), with `64 MiB` free-disk headroom check (`507`), container magic-byte validation (`ftyp`, EBML, `RIFF....AVI `), `0700` staging under `<state_dir>/fieldglass_jobs/<job_id>`, and `ingest_fieldglass_video()`.
- **`GET /api/fieldglass/videos`** - lists up to 50 newest `job_manifest.json` records.
- **`GET` & `HEAD /api/fieldglass/artifact/<job_id>/<filename>`** - allowlisted, symlink-free artifact serving with `Accept-Ranges: bytes` and HTTP `206 Partial Content` scrubbing across `source.{mp4,mov,m4v,webm,mkv,avi}`, `sharpest_frame.png`, `sharpest_preview.jpg`, `plate_archival.png`, `specimen.svg`, `chiasm.svg`, `braille.txt`, `chiasm_report.json`, and `job_manifest.json`.
- **Zoe Conversation Recall** - `ZoeElizaEngine._search_user_notes` and `_dispatch_gear2_reply` in `components/Zoe-Autonomy/src/zoe_autonomy/zoe_eliza.py` query `subject="fieldglass_video"` alongside user notes so `/api/chat` turns recall uploaded videos naturally.

## Zoe Android App Integration (`research.zoetic.zoe`)

- **`FieldglassClient.java`** - pure-Java streaming client (`setFixedLengthStreamingMode(long)`, 64 KiB buffer, `512 MiB` upload cap, `128 MiB` Talk inline cap, `ElizaGemClient.validateEndpoint`, `AblationDefensiveShield.redactSecretsForEgress`).
- **`FieldglassActivity.java`** - Material 3 activity accessible from Talk attach sheet, Welcome canvas, Nav Drawer, Home Shell, and direct Android `ACTION_SEND` (`video/*`) share sheet. Includes `Pick Video`, `Record Video`, instant 100% offline 5-frame sharpness + Kloster $A_{0.08}$ + ML Kit preview, live upload progress + cancel, recent uploads list, and **"Ask Zoe in Talk"**.
- **`MediaChatHelper.java` & `ConversationHeaderView.java`** - `analyzeVideoUri` samples up to 5 keyframes (`10%, 30%, 50%, 70%, 90%`) with deterministic Laplacian-like sharpness and Kloster $A_{0.08}$ luminance breadth, preserves `sourceUri`, and routes Talk video attachments `<= 128 MiB` through `FieldglassClient.uploadVideo(...)` when `:8765` is reachable (with clean fallback to BYOK / `/api/vision-chat` / local LLM / offline ML Kit).
- **One-Step Pixel Launcher:** `scripts/zoe-fieldglass-pixel` ensures `:8765` is running, configures `adb reverse tcp:8765 tcp:8765`, and opens `FieldglassActivity`.

## CLI Usage

```bash
# Module info & showcase URLs
zoe-fieldglass info

# Print any image as 2x4 Unicode Braille
zoe-fieldglass braille path/to/specimen.png --cols 64

# Clean lighting + trace vector SVG + export Braille
zoe-fieldglass plate path/to/specimen.png -o out/ --title "FIG. 30 · SPIRANTHES ELATA"

# Serve showcase locally over loopback (with HTTP 206 video Range scrubbing)
zoe-fieldglass serve out/ --port 8776

# Launch Fieldglass on connected Google Pixel over USB ADB reverse (:8765)
bash scripts/zoe-fieldglass-pixel
```

## Verification

```bash
/home/cowboy/security-tools/bin/pytest \
  guiai-lab/tests/test_fieldglass_upload.py \
  components/Zoe-Autonomy/tests/test_zoe_fieldglass.py -v
```

## Constitutional Invariants
- `advisory_only = True` · `clinical_action_authorized = False` · `cure_claim = False` · `wet_lab_validation_required = True` · `sentience_claimed = False` · `zoe_clone_claimed = False` · `l5_agi_qualified = False` · `auto_flash_allowed = False` · `flight_control_authorized = False` · `external_actions = 0` · `tokens_used = 0` (`$0.00` offline default).
