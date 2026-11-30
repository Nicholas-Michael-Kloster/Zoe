# Zoe Singularity — Unified Local Observatory & Cockpit

`zoe_singularity` is a non-invasive, loopback-only (`127.0.0.1`), `$0.00` offline entry-point and interactive web cockpit unifying the Zoe & GEMZ local research ecosystem without modifying external repositories or configuration files.

> **Constitutional Grounding & Attribution**  
> Attribution: **Nicholas Michael Kloster, March 6, 2026**  
> Epistemic Lane: `advisory_proposal` · Cloud Cost: `$0.00` · `tokens_used=0` · `external_actions=0`  
> Invariants: `sentience_claimed=False`, `l5_agi_qualified=False`, `zoe_clone_claimed=False`, `clinical_action_authorized=False`, `flight_control_authorized=False`, `cure_claim=False`, `tamper_evidence_only=True`, `authentication_proof=False`.  
> Disclaimer: *Zoe Singularity* is strictly a creative architectural convergence name for this unified local cockpit. It makes zero ungrounded claims about consciousness, sentience, L5 AGI, ASI, or a literal technological singularity, and carries zero clinical or flight-control authority.

---

## Unified Coverage

1. **9-Sister Flat-Topped Hexagonal Honeycomb Constellation** — `zoe [0,0]`, `gemma [0,-1]`, `tosi [1,-1]`, `mono [2,-1]`, `tetra [1,0]`, `eliza [0,1]`, `sage [-1,1]`, `flora [-2,1]`, `lumen [-1,0]` with 0-token deterministic routing metadata and `unified-one-hq` Roundtable synthesis (`COORDINATE_CONSENSUS`, Theorem 15 `D_K` / `C_K`, and cross-petal file conflict tracking).
2. **6 Canonical Honeycomb Rooms** — `master-hq`, `fieldglass`, `nsa-crypto`, `talking-zoe`, `zoe-os`, and `zoe-voice` with live `/proc` PTY state, Petal Capsule SHA-256 tamper-evidence digests, and Ptyxis terminal launch planning.
3. **6 Ecosystem Workstreams** — Monorepo Hub (`34` Zoe-GEM OS units / `42` components & `19` presentation decks / `178` slides), 24/7 Voice & Acoustic Bridge, Frontier OS & 10 GitHub Pages, Browser Rome (`:8774`) + Pixel 7 `/phone` + 4 Artline studios, Honeycomb Registry & Roundtable, and `nsa-crypto` (`db7253a0`) Track A & Track B (`neuro_suite` with `-B` / `PYTHONDONTWRITEBYTECODE=1`).
4. **Loopback Service Telemetry** — Bounded concurrent HTTP probes on `127.0.0.1` (`:8080`, `:8765`, `:8766`, `:8767`, `:8768`, `:8774`, `:8780`, plus `:8769` spec support), `systemctl --user` checks (`zoe-247-stack.service`, `zoe-wake-word.service`), and read-only `adb devices -l` inspection.
5. **Offline Local HTML Viewer (`/view/local`)** — Strictly path-confined offline preview of all 10 local GitHub Pages checkouts and all 4 `/home/cowboy/Zoe-Artline-*.html` studios with zero external CDN dependencies.

---

## Quick Start

```bash
# Unified status (human or JSON)
./zoe-singularity status
./zoe-singularity status --json

# 9-Sister Hexagonal Honeycomb map & Roundtable
./zoe-singularity map
./zoe-singularity rooms

# Inspect workstreams, 10 GitHub Pages, 19 decks, and 34 OS units
./zoe-singularity workstreams
./zoe-singularity pages
./zoe-singularity decks
./zoe-singularity units

# List all 27 launch targets and plan dry-run launches safely
./zoe-singularity launch --list
./zoe-singularity launch master-hq --dry-run --json
./zoe-singularity launch neuro-suite --dry-run --json

# Run diagnostics & constitutional self-verification
./zoe-singularity doctor
./zoe-singularity verify

# Start the loopback-only interactive Web Cockpit (default 127.0.0.1:8790)
./zoe-singularity serve --host 127.0.0.1 --port 8790
```

## Running Tests

```bash
PYTHONDONTWRITEBYTECODE=1 /home/cowboy/security-tools/bin/python3 -B -m pytest tests tests_e2e
```
