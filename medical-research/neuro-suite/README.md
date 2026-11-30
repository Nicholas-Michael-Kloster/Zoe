# Neuro-Oncology & Migraine Computational Research Suite (`neuro_suite`)

> **Non-Clinical Computational Research Disclaimer:** This software is open computational biomedical research and personal workflow tooling only (`advisory_only=True`, `clinical_action_authorized=False`, `sentience_claimed=False`). It does **NOT** provide medical advice, clinical diagnosis, radiology interpretation, or treatment recommendations. Always verify any clinical trial, pharmacology, genomic, or neuroimaging findings with a qualified physician, neuro-oncologist, neurologist, radiologist, or licensed pharmacist.

---

## 1. Architecture & Shared Core (`neuro_suite`)

`neuro_suite` (v0.1.0, Python `>=3.10`) unifies 8 zero-simulation computational neuro-oncology and migraine research builds into one installable package (`neuro-suite` console script and `python3 -m neuro_suite`), backed by a pure-stdlib shared core (`neuro_suite/core/`):

- `neuro_suite.core.http`: Pure-stdlib `urllib.request` client with custom `User-Agent`, per-host rate-limit throttling, and selective exponential backoff (retrying transient network errors, HTTP 429, and 5xx responses only; never retrying HTTP 400 or 404), raising typed `ApiError`, `HttpNotFoundError`, or `HttpRateLimitError`.
- `neuro_suite.core.cns_mpo`: Canonical Pfizer Wager et al. (2010/2016) `0.0 - 6.0` CNS-MPO calculator and passive blood-brain barrier (BBB) permeability classifier (`HIGH_CNS_LIKELY >= 4.0`).
- `neuro_suite.core.formatting`: `U+2014` em-dash sanitization (`strip_em_dashes`, `assert_no_em_dashes`), standardized JSON envelope (`build_json_envelope`, `dumps_json`), `NON_CLINICAL_DISCLAIMER`, and Markdown header/footer helpers.
- `neuro_suite.core.validation`: Strict `ValidationError(ValueError)` guards, 51-jurisdiction `US_STATES` normalization, disjoint `US_CENSUS_REGIONS` mapping (`Northeast`, `Midwest`, `South`, `West`), numeric range checks, and strict ISO-8601 date/timestamp validation.

### 9-Sisters Provenance Registry

Coordinated internally under **Zoe `(0, 0)`** (Central Coordinator & Constitutional Lead; `advisory_only=True`, `clinical_action_authorized=False`, `sentience_claimed=False`):

| Build | Subcommand (Aliases) | Sister & Coords | Standalone Shim | Primary Data / Subsystem | Privacy Profile |
|---:|---|---|---|---|---|
| 1 | `trials` | Gemma `(0, -1)` | `find_trials.py` | NIH ClinicalTrials.gov v2 API | Zero-tracking, local-first brief |
| 2 | `timeline` | Eliza `(0, 1)` | - | Local SQLite/JSON + 1-page Letter PDF | Strictly zero-cloud, offline-capable |
| 3 | `biobert-bench` | Sage `(-1, 1)` | - | `bio-bert` + UniProtKB + NCBI ClinVar | Local open-source benchmark suite |
| 4 | `dossier` (`dossier-filter`) | Tosi `(1, -1)` | - | `neuro_oncology_live` 4-pillar JSONs / live APIs | Local deterministic public-data filtering |
| 5 | `clash-audit` | Mono `(2, -1)` | `fda_clash_auditor.py` | OpenFDA + NLM DailyMed + NLM RxNorm + EBI ChEMBL | Local read-only audit, `advisory_only=True` |
| 6 | `bbb-miner` | Flora `(-2, 1)` | `flora_bbb_drug_miner.py` | EBI ChEMBL Phase 4 + ClinicalTrials.gov v2 | Reproducible public API query + local report |
| 7 | `mri-diff` | Tetra `(1, 0)` | - | Local NIfTI-1/DICOM or cached NiiVue/TCIA datasets | Strictly zero-cloud local imaging math |
| 8 | `shield` | Lumen `(-1, 0)` | `fl41_migraine_shield.py` | GNOME `gsettings`, PyQt6 overlay, PipeWire `wpctl`/`pw-play` | 100% local OS daemon, zero telemetry |

---

## 2. Setup, Installation & Environment Diagnostics

### Python Environment & Editable Install

Always invoke Python and `pytest` through `/home/cowboy/security-tools/bin/python3` (Python 3.14.4 with `setuptools`, `pytest 9.1.1`, `numpy`, `scipy`, `matplotlib`, `pypdf`, `pillow`, `PyQt6`, `torch`, `transformers`).

> **Runner Note:** Do **NOT** use bare `/home/cowboy/.local/bin/pytest` on `PATH`, which fails with an `ImportError` on `_console_main`. Always run `/home/cowboy/security-tools/bin/python3 -m pytest`.

Install `neuro_suite` in editable mode:

```bash
/home/cowboy/security-tools/bin/python3 -m pip install --no-build-isolation --no-deps -e /home/cowboy/medical_research/real_tools
```

Verify the entry points:

```bash
/home/cowboy/security-tools/bin/neuro-suite --version
/home/cowboy/security-tools/bin/neuro-suite --help
/home/cowboy/security-tools/bin/python3 -m neuro_suite --help
```

### Dependencies & System Tools

- **Core (`dependencies = []`)**: Pure Python standard library (`>=3.10`).
- **Optional extras (`pyproject.toml`)**:
  - `viz`: `numpy>=1.24`, `scipy>=1.11`, `matplotlib>=3.8`, `pypdf>=4.0`, `pillow>=10.0` (used by Builds 1, 2, 7)
  - `semantic`: `torch>=2.0`, `transformers>=4.40` (optional for Build 3 `--mode semantic`)
  - `ui`: `PyQt6>=6.4` (optional for Build 8 `--gui` multi-monitor overlay)
  - `imaging`: `nibabel>=5.0`, `pydicom>=2.4` (optional; Build 7 includes built-in pure-Python NIfTI-1 and uncompressed DICOM readers when absent)
  - `dev`: `pytest>=7.0`
- **System binaries** (probed by `doctor`): `gsettings`, `wpctl`, `pw-play`, `pdftoppm`, `pdftotext`, `pdflatex`.

### Environment Diagnostics (`doctor`, `info`)

```bash
# Offline Python, dependency, binary, bio-bert, and PDF backend check
neuro-suite doctor
neuro-suite doctor --json

# Probe all 5 live public scientific/regulatory API endpoints (15s timeout, 1 retry)
neuro-suite doctor --json --ping-apis

# Show suite metadata, non-clinical framing, and 9-Sisters build registry
neuro-suite info
neuro-suite info --json
```

### PyQt6 Desktop Workbench (`neuro-suite gui` & `neuro_workbench.py`)

Unifies **Zoe `(0, 0)`** (interactive flat-topped 9-Sisters Honeycomb Command Center + live/offline `doctor` diagnostics) and all 8 Sister tabs (`gemma`, `eliza`, `sage`, `tosi`, `mono`, `flora`, `tetra`, `lumen`) with 1-click **Dark-Observatory** <-> **FL-41 Rose-Amber** theme switching, cancellable background `QThread` workers, and strict non-clinical advisory framing (`advisory_only=True`, `clinical_action_authorized=False`, `sentience_claimed=False`).

```bash
# Launch interactive PyQt6 Desktop Workbench (requires X11/Wayland or QT_QPA_PLATFORM=offscreen)
neuro-suite gui --theme dark --tab zoe
/home/cowboy/security-tools/bin/python3 /home/cowboy/medical_research/real_tools/neuro_workbench.py --dry-run-shield

# Capture deterministic offscreen PNG screenshots + layout_audit.json across all 9 tabs
QT_QPA_PLATFORM=offscreen neuro-suite gui --theme fl41 --size 1440x900 --dry-run-shield --screenshot-dir ./gui_shots
```

---

## 3. CLI Contract: Exit Codes & Standardized JSON Envelope

Every `neuro-suite` and standalone shim invocation obeys a strict exit code contract and never emits uncaught Python tracebacks:

- `0`: Success
- `1`: Runtime, external API, I/O, missing runtime dependency, or desktop subsystem failure (clean error message to `stderr`)
- `2`: Invalid CLI arguments, missing required subcommand/action, or input `ValidationError` (clean error message to `stderr`)

### Standardized JSON Envelope

Every JSON payload is serialized via `neuro_suite.core.formatting.dumps_json(build_json_envelope(...))` and guarantees:

- `source` (`str`)
- `retrieved_utc` (ISO-8601 UTC string ending in `Z`)
- `disclaimer` (explicit non-clinical computational research framing, stating it is not medical advice)
- `advisory_only: true`
- `clinical_action_authorized: false`
- `sentience_claimed: false`
- Zero `U+2014` em dashes in JSON, Markdown, stdout, stderr, or PDF outputs.

### Per-Subcommand Stdout Conventions

Note the default stdout behavior across builds:
- `trials`, `dossier` (`dossier-filter`), and `clash-audit` print **Markdown** to stdout by default, and emit the JSON envelope to stdout when `--json` is passed.
- `timeline` (all actions) and `shield` (`--on`, `--off`, `--status`, `--stop-daemon`, `--systemd-unit --json`) emit JSON envelopes to stdout (`shield --systemd-unit` without `--json` prints the raw systemd unit file).
- `bbb-miner` emits the JSON envelope to stdout by default when `--out-json` is omitted; when `--out-json` is specified without `--out-md`, it prints a Markdown preview (`[:3200]`) to stdout and a `[DONE ...]` summary to stderr (no `--json` flag needed).
- `mri-diff` emits JSON to stdout when `--json` is passed OR when both `--out-json` and `--out-md` are omitted; otherwise it prints the plain-English Markdown report to stdout.
- `biobert-bench` prints a concise text summary to stdout (use `--out-json` / `--out-md` to write full structured reports; it does not take a `--json` flag).

---

## 4. Reference for All 8 Unified Builds

### Build 1: `trials` (Gemma `(0, -1)`) - Clinical Trial & Biomarker Matcher

Queries actively recruiting U.S. brain tumor trials from NIH ClinicalTrials.gov v2 (paginating past client-side limits when filtering by phase, and supporting local `--cache` fallback + 1-page printable Letter PDF brief).

| Flag | Type / Choices | Default | Description |
|---|---|---|---|
| `--tumor` | `str` (required) | - | Tumor condition (e.g., `glioblastoma`, `meningioma`, `glioma`) |
| `--marker` | `str` | `None` | Optional biomarker or therapy keyword (e.g., `MGMT`, `IDH1`, `NF2`, `SSTR2`) |
| `--state` | `str` | `None` | U.S. state filter (2-letter code like `MO`, `TX` or full name) |
| `--phase` | `str` | `None` | Phase filter (`EARLY_PHASE1`, `PHASE1`, `PHASE2`, `PHASE3`, `PHASE4`, `NA`, or aliases like `2`, `II`) |
| `--limit` | `int` (`1..50`) | `12` | Maximum studies to return |
| `--cache` | `path` | `None` | Local JSON cache path (Build 1 JSON, `clinical_trials_live.json`, or raw `studies` JSON) |
| `--out-md` | `path` | `None` | Write Markdown brief to file |
| `--out-json` | `path` | `None` | Write standardized JSON envelope to file |
| `--out-pdf` | `path` | `None` | Write 1-page printable Letter PDF brief |
| `--json` | flag | `False` | Emit JSON envelope to stdout instead of Markdown |

```bash
neuro-suite trials --tumor glioblastoma --marker MGMT --state MO --phase PHASE3 --limit 10 --out-pdf ./trials_brief.pdf --json
```

---

### Build 2: `timeline` (Eliza `(0, 1)`) - Privacy-First Headache/Migraine & Med Timeline

Strictly zero-cloud local SQLite diary and 1-page Letter clinician PDF generator (`advisory_only=True`). Rejects personal PII patterns (emails, SSNs, phone numbers, tagged person IDs) with exit code `2` and includes the non-PII fixture `fixtures/timeline_demo.json` (`DEMO_CASE_01`).

Sub-actions (`neuro-suite timeline <action> ...`):
- `init --db <path>`
- `log-headache --db <path> --timestamp <iso> --severity <0..10> [--aura] [--triggers <csv>] [--notes <str>]`
- `log-med --db <path> --timestamp <iso> --drug <str> --dose <str> [--taper-day <1..3650>] [--notes <str>]`
- `import-json --db <path> --input <path>`
- `summary --db <path> [--days <1..3650>] [--out-json <path>]`
  - Emits both nested `date_window` / `headache_metrics` / `medication_metrics` and top-level summary fields (`headache_count`, `peak_severity`, `mean_severity`, `aura_count`, `med_event_count`, `active_medications`).
- `export-pdf --db <path> --out-pdf <path> [--days <1..3650>] [--label <non_pii_id>]` (default label: `DEMO_CASE_01`, strictly 1-page Letter PDF)

```bash
neuro-suite timeline init --db ./diary.sqlite
neuro-suite timeline import-json --db ./diary.sqlite --input /home/cowboy/medical_research/real_tools/fixtures/timeline_demo.json
neuro-suite timeline summary --db ./diary.sqlite --days 30 --out-json ./summary.json
neuro-suite timeline export-pdf --db ./diary.sqlite --out-pdf ./clinician_brief.pdf --label DEMO_CASE_01
```

---

### Build 3: `biobert-bench` (Sage `(-1, 1)`) - `bio-bert` UniProt/ClinVar Benchmarks

Benchmarks the unsealed `bio-bert` component on UniProtKB Swiss-Prot ortholog vs paralog/decoy pairs and NCBI ClinVar Pathogenic vs Benign missense variants, reporting Precision, Recall, F1, ROC-AUC, PR-AUC, and threshold sweep calibration.

| Flag | Type / Choices | Default | Description |
|---|---|---|---|
| `--genes` | `csv` | 12 UniProt / 5 ClinVar neuro genes | Comma-separated gene symbols (e.g., `IDH1,BRAF,TP53`) |
| `--mode` | `jaccard \| semantic` | `jaccard` | Scoring backend (`jaccard` k-mer or `semantic` ESM2 / DNABERT-2) |
| `--seq-type` | `protein \| dna \| rna` | `protein` | Sequence alphabet passed to `bio-bert` |
| `--cache-dir` | `path` | `None` | Directory for deterministic JSON caching and offline replay (`uniprot_sequences.json`, `clinvar_variants.json`) |
| `--out-json` | `path` | `None` | Write full JSON benchmark report |
| `--out-md` | `path` | `None` | Write full Markdown benchmark report |

**`bio-bert` & HuggingFace Caveats:**
- `bio-bert` is loaded dynamically from `/media/cowboy/research/zoe-monorepo/components/bio-bert` (override with the `BIOBERT_PATH` environment variable) without modifying `zoe-monorepo`.
- `--mode jaccard` requires no ML weights and runs cleanly offline with `--cache-dir`.
- `--mode semantic` uses `ESM2Encoder` / `NucleotideEncoder` from `bio-bert`, requiring `torch` + `transformers` and HuggingFace Hub pretrained weights (downloaded on first run or served from a pre-populated local HuggingFace cache when offline; missing weights offline exit cleanly with code `1`).

```bash
neuro-suite biobert-bench --genes IDH1,BRAF,TP53 --mode jaccard --seq-type protein --cache-dir ./biobert_cache --out-json ./biobert.json --out-md ./biobert.md
```

---

### Build 4: `dossier` / `dossier-filter` (Tosi `(1, -1)`) - Filter Live Dossier by Subtype & U.S. Region

Cross-filters the 4-pillar `neuro_oncology_live` evidence dossier (`clinical_trials_live.json`, `chembl_bbb_cns_mpo.json`, `uniprot_biobert_homology.json`, `pubmed_evidence_live.json`) and automatically recovers truncated `us_states_sample[:10]` entries via per-NCT ClinicalTrials.gov v2 fallback or `--refresh`.

| Flag | Type / Choices | Default | Description |
|---|---|---|---|
| `--data-dir` | `path` | `/home/cowboy/medical_research/neuro_oncology_live` | Directory containing the 4-pillar JSON files |
| `--subtype` | `str` | `None` | Subtype filter (`meningioma`, `idh_glioma`, `gbm`, `edema_headache`, `glioma`, or keyword) |
| `--state` | `str` | `None` | U.S. state filter (2-letter code or full name) |
| `--region` | `Northeast \| Midwest \| South \| West` | `None` | U.S. Census region filter |
| `--min-sites` | `int` (`>= 0`) | `None` | Minimum U.S. trial site count |
| `--min-mpo` | `float` (`0.0..6.0`) | `None` | Minimum Wager CNS-MPO score for drugs |
| `--gene` | `str` | `None` | Gene/target symbol filter across all 4 pillars |
| `--refresh` | flag | `False` | Re-fetch live 4-pillar data (with full `us_states`) into `--out-dir` or `~/.cache/neuro_suite/dossier` |
| `--no-live-fallback` | flag | `False` | Disable per-NCT ClinicalTrials.gov v2 fallback when cached `us_states_sample` is truncated |
| `--out-dir` | `path` | `None` | Output directory for `dossier_filtered.json` & `dossier_filtered.md` (when `--out-json`/`--out-md` are omitted) and for `--refresh` pillar JSONs |
| `--out-json` | `path` | `None` | Explicit filtered JSON envelope output path |
| `--out-md` | `path` | `None` | Explicit filtered Markdown report output path |
| `--json` | flag | `False` | Emit JSON envelope to stdout instead of Markdown |

```bash
neuro-suite dossier --subtype edema_headache --region Midwest --out-dir ./dossier_out --json
```

---

### Build 5: `clash-audit` (Mono `(2, -1)`) - FDA Polypharmacy, CYP450 & Seizure Clash Auditor

Audits 2+ distinct medications against live FDA OpenFDA drug labels, EBI ChEMBL physicochemical CNS-MPO, and optional NLM RxNorm (`rxcui.json`, `properties.json`, `related.json` - never the defunct `/interaction/` endpoint) and NLM DailyMed (`spls.json` + SPL XML fallback). Performs subject-scoped CYP450/P-gp/BCRP/UGT substrate/inhibitor/inducer parsing and flags 6 clash categories (`seizure_threshold`, `cyp_pk_clash`, `serotonergic`, `bleeding_gi`, `qt_prolongation`, `cns_sedation`) with FDA `set_id` provenance receipts.

| Flag / Arg | Type | Default | Description |
|---|---|---|---|
| `drugs` | positional (`2+` distinct names) | required | Generic or brand medication names |
| `--use-rxnorm` | flag | `False` | Normalize brand/generic names via NLM RxNorm |
| `--use-dailymed` | flag | `False` | Verify SPL `set_id` and section text via NLM DailyMed |
| `--out-md` | `path` | `None` | Write Markdown audit sheet |
| `--out-json` | `path` | `None` | Write JSON envelope |
| `--json` | flag | `False` | Emit JSON envelope to stdout instead of Markdown |

```bash
neuro-suite clash-audit temozolomide levetiracetam dexamethasone rimegepant --use-rxnorm --use-dailymed --out-json ./clash.json
```

---

### Build 6: `bbb-miner` (Flora `(-2, 1)`) - FDA-Approved Drug-Repurposing & BBB Bioactivity Miner

Screens FDA-approved (Phase 4) small molecules in EBI ChEMBL with Wager CNS-MPO `>= --min-mpo` against 9 neuro-oncology and migraine targets (`PTK2`, `AURKA`, `SMO`, `KDR`, `EGFR`, `AKT1`, `TRPV1`, `CALCRL`, `SSTR2`, or custom ChEMBL target IDs) with `IC50`/`Ki`/`Kd <= --max-nm`, then cross-checks top hits on ClinicalTrials.gov v2.

| Flag | Type | Default | Description |
|---|---|---|---|
| `--min-mpo` | `float` (`0.0..6.0`) | `4.0` | Minimum Wager CNS-MPO BBB score |
| `--max-nm` | `float` (`> 0`) | `500.0` | Maximum wet-lab `IC50`/`Ki`/`Kd` in nM |
| `--top-check` | `int` (`>= 0`) | `25` | Top hits to cross-check live on ClinicalTrials.gov v2 |
| `--targets` | `csv` | all 9 targets | Comma-separated gene symbols or ChEMBL target IDs (e.g., `EGFR,SMO,CHEMBL279`) |
| `--out-json` | `path` | `None` | Write JSON envelope (omitting prints JSON to stdout; supplying prints Markdown preview to stdout) |
| `--out-md` | `path` | `None` | Write Markdown report |

```bash
neuro-suite bbb-miner --min-mpo 4.0 --max-nm 500 --top-check 10 --targets EGFR,SMO,AKT1 --out-json ./bbb.json --out-md ./bbb.md
```

---

### Build 7: `mri-diff` (Tetra `(1, 0)`) - Zero-Cloud 3D Brain MRI Diff & Plain-English Translator

Computes longitudinal 3D volumetric, intensity, Dice overlap, centroid shift, and midline shift metrics with 3-plane axial/coronal/sagittal PNG overlays and plain-English radiology glossary translations.

| Flag | Type / Choices | Default | Description |
|---|---|---|---|
| `--baseline` | `path` | `None` | Local baseline MRI (`.nii`, `.nii.gz`, `.hdr`, `.dcm`, or DICOM directory) |
| `--followup` | `path` | `None` | Local follow-up MRI (`.nii`, `.nii.gz`, `.hdr`, `.dcm`, or DICOM directory) |
| `--fetch-public` | `niivue-t1-gd \| niivue-t1-t2 \| tcia-upenn-gbm` | `None` | Download/cache an open-access public MRI dataset before running local diff (mutually exclusive with `--baseline`/`--followup`) |
| `--cache-dir` | `path` | `fixtures/mri_cache` | Cache directory for `--fetch-public` (falls back to `~/.cache/neuro_suite/mri_cache` if repo path is read-only) |
| `--threshold-z` | `float` (`> 0`) | `2.0` | Positive robust MAD z-score threshold for ROI segmentation |
| `--report-text` | `str` or `path` | `None` | Optional inline radiology text or path to a text file for glossary explanation |
| `--out-json` | `path` | `None` | Write standardized JSON envelope |
| `--out-md` | `path` | `None` | Write plain-English Markdown report |
| `--out-png` | `path` | `None` | Write 3-plane axial/coronal/sagittal PNG overlay |
| `--json` | flag | `False` | Emit JSON envelope to stdout (also default when `--out-json` and `--out-md` are both omitted) |

**Imaging Readers & Zero-Cloud Guarantee:**
- **Pure-Python NIfTI-1 & DICOM Readers:** Built-in pure-Python NIfTI-1 (`.nii`/`.nii.gz`/`.hdr` via `gzip`/`struct`) and uncompressed DICOM readers work with zero third-party imaging packages; `nibabel` and `pydicom` are used automatically when installed (compressed DICOM transfer syntaxes require `pydicom` plus pixel codecs).
- **Strict Zero-Cloud Execution:** Running with `--baseline` and `--followup` performs **zero network calls**. Only `--fetch-public` downloads and caches open-access NiiVue or TCIA `UPENN-GBM` datasets locally before running local 3D math and plain-English translation.

```bash
# Strictly zero-cloud local diff
neuro-suite mri-diff --baseline ./t1_base.nii.gz --followup ./t1_fu.nii.gz --out-png ./overlay.png --out-md ./diff.md

# Download/cache open-access NiiVue dataset then run local diff
neuro-suite mri-diff --fetch-public niivue-t1-t2 --out-json ./niivue.json --out-png ./niivue.png
```

---

### Build 8: `shield` (Lumen `(-1, 0)`) - FL-41 Optical + Acoustic Migraine Shield OS Daemon

Offline local desktop light and sound attenuation utility for photophobia and phonophobia workflow comfort (non-clinical workflow tool; not medical advice).

Required mutually exclusive action (choose one):
- `--on`: Enable GNOME Night Light warm color temperature and PipeWire audio ceiling
- `--off`: Restore prior GNOME Night Light and PipeWire volume state
- `--status`: Print current display, PipeWire, and daemon shield status as JSON
- `--gui`: Launch PyQt6 control dock and multi-monitor FL-41 rose-amber translucent overlay
- `--daemon`: Run continuous headless shield daemon with `fcntl.flock` PID lockfile, audio ceiling watchdog, and `SIGTERM`/`SIGINT` state restoration
- `--stop-daemon`: Send `SIGTERM` to the running daemon and wait for clean shutdown
- `--systemd-unit`: Print a `systemd --user` unit file for running the daemon

Optional flags:
- `--level {mild,standard,deep}` (default `standard`: `mild` 2900K / alpha 32 / vol 0.55; `standard` 2350K / alpha 54 / vol 0.45; `deep` 1850K / alpha 78 / vol 0.35)
- `--max-vol <0.05..1.0>` (overrides preset PipeWire sink ceiling)
- `--dry-run` (isolates all mutations into `<dry-run:memory>` unless `--state-file` is passed; never mutates live GNOME/PipeWire)
- `--chime` (plays or dry-run simulates a gentle local migraine-safe audio chime via `pw-play`/`aplay`)
- `--state-file <path>` (overrides `~/.cache/fl41_migraine_shield_state.json`)
- `--pid-file <path>` (overrides `~/.cache/fl41_migraine_shield.pid`)
- `--out-json <path>` (write JSON output envelope to file)
- `--json` (wrap `--systemd-unit` output in a standardized JSON envelope)

**OS Subsystem & Headless Caveats:**
- Uses GNOME `gsettings` (`org.gnome.settings-daemon.plugins.color`) for Night Light, PipeWire `wpctl` / `pw-play` for audio ceiling & chimes, and `PyQt6` for multi-monitor Wayland/X11 translucent FL-41 overlays.
- `--gui` enforces an explicit headless guard: if neither `DISPLAY` nor `WAYLAND_DISPLAY` (nor `QT_QPA_PLATFORM=offscreen`) is set, it exits cleanly with code `1` and an informative `stderr` message. Use `QT_QPA_PLATFORM=offscreen` in automated tests.
- Always pass `--dry-run` (and custom `--state-file` / `--pid-file`) during automated testing to avoid mutating live desktop settings.

```bash
neuro-suite shield --on --level deep --max-vol 0.40 --dry-run --chime --state-file ./shield_state.json
neuro-suite shield --systemd-unit
```

---

## 5. Standalone Backward-Compatible Shims (4 Scripts)

All 4 original standalone scripts remain directly executable at `/home/cowboy/medical_research/real_tools/` while delegating to `neuro_suite.builds.*` with preserved CLI flags, exit codes (`0`/`1`/`2`), and public Python symbols:

- `find_trials.py` -> Build 1 (`trials`)
  ```bash
  /home/cowboy/security-tools/bin/python3 /home/cowboy/medical_research/real_tools/find_trials.py --tumor meningioma --state MO --limit 5
  ```
- `fda_clash_auditor.py` -> Build 5 (`clash-audit`)
  ```bash
  /home/cowboy/security-tools/bin/python3 /home/cowboy/medical_research/real_tools/fda_clash_auditor.py temozolomide levetiracetam --use-rxnorm
  ```
- `flora_bbb_drug_miner.py` -> Build 6 (`bbb-miner`)
  ```bash
  /home/cowboy/security-tools/bin/python3 /home/cowboy/medical_research/real_tools/flora_bbb_drug_miner.py --min-mpo 4.0 --max-nm 500 --top-check 10
  ```
- `fl41_migraine_shield.py` -> Build 8 (`shield`)
  ```bash
  /home/cowboy/security-tools/bin/python3 /home/cowboy/medical_research/real_tools/fl41_migraine_shield.py --status --dry-run
  ```

---

## 6. Testing & Verification Guide

Always run tests with `/home/cowboy/security-tools/bin/python3 -m pytest` (never bare `pytest`).

### Unit & Integration Tests (`tests/`)

```bash
# Offline unit suite (works from any working directory)
cd /home/cowboy/medical_research/real_tools
/home/cowboy/security-tools/bin/python3 -m pytest tests -m "not live" -v

# Full unit + live API tests (run sequentially)
/home/cowboy/security-tools/bin/python3 -m pytest tests -v

# Static type checking
/home/cowboy/security-tools/bin/python3 -m mypy neuro_suite tests find_trials.py fda_clash_auditor.py flora_bbb_drug_miner.py fl41_migraine_shield.py
```

### Opaque-Box E2E Suite (`tests_e2e/`)

Run live E2E tests **sequentially** (without `-n auto`) so external scientific APIs do not trigger HTTP 429 rate limits:

```bash
cd /home/cowboy/medical_research/real_tools

# Offline / zero-cloud E2E tests (94 items)
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m offline -v

# Live API E2E tests (38 items, sequential)
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m live_api -v

# Tier filters
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m tier1 -v
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m tier2 -v
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m tier3 -v
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m tier4 -v

# Safe desktop dry-run subset
/home/cowboy/security-tools/bin/python3 -m pytest tests_e2e -m desktop_dry_run -v
```

---

## 7. Privacy, Formatting Hygiene & R3 Workspace Isolation

- **Zero `U+2014` Em Dashes:** Automated checks in `tests/test_hygiene_isolation.py` and `tests_e2e` enforce zero `U+2014` characters across all Python source files, documentation, CLI stdout/stderr, JSON envelopes, Markdown reports, and PDFs.
- **Zero Personal PII & Zero Sentience Claims:** Build 2 (`timeline`) rejects PII tokens (`email`, `SSN`, `phone`, tagged person IDs) with exit code `2`, and all outputs declare `sentience_claimed=False`.
- **R3 Workspace Isolation:** No build, fixture, or test ever reads, writes, or modifies sealed external documentation directories or any SHA-256-sealed evidence manifests in `/media/cowboy/research/zoe-monorepo`.
