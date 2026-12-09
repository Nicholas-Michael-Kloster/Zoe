# Zoe Autonomy

**Zoe Autonomy is the canonical perception, decision, reflection, learning, and action engine inside the unified [Zoe repository](../../README.md) for Nuclide Research (`Zoe`, `ABL∀TION`, `GEM OS`).** We build it as a collaborative research partner so facts come first, patterns follow, and choices remain explicit and inspectable across every GEM, desktop, mobile, and edge host.

**Epistemic Firewall & Constitutional Invariants:** `measurement != evidence != belief update != action`; `operational_metacognition_verified=True`, `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`. The measurable acceptance path is defined in [AGI-ROADMAP.md](../../docs/AGI-ROADMAP.md); the complete system directory is in [CAPABILITY-ATLAS.md](../../docs/CAPABILITY-ATLAS.md).

## Run from the unified checkout

```bash
cd /path/to/zoe
export ZOE_ROOT="$PWD"
export ZOE_AUTONOMY_ROOT="$ZOE_ROOT/components/Zoe-Autonomy"
python -m pip install ./guiai-lab ./components/Zoe-Autonomy

zoe autonomy run
zoe autonomy verify evidence/autonomy/full-autonomy.json
zoe autonomy step
zoe autonomy verify-step evidence/autonomous/first-step.json
```

Direct module invocation is equivalent:

```bash
PYTHONPATH=components/Zoe-Autonomy/src:guiai-lab \
  python -m zoe_autonomy.cli run --output new-profile.json
PYTHONPATH=components/Zoe-Autonomy/src:guiai-lab \
  python -m zoe_autonomy.cli verify new-profile.json
```

Verify all six host adapters from this one source tree:

```bash
python scripts/verify-one-system.py
python scripts/verify-one-system.py --reflect
python scripts/verify-one-system.py --image /path/to/image.jpg --foci 4
```

## Conversation and internal metacognition toolkit

`zoe chat` runs Zoe's native evidence-linked conversation inside Ablation's existing GEM workbench and its original embedded terminal. It retrieves cited Zoe evidence, preserves multiple live interpretations, stores explicitly unverified user notes, imports validated PALA finding metadata for historical research, authors internal goals, ranks reversible plans, executes one guarded internal transition, runs measured self-reflection, and exposes Operational Metacognition as internal mathematics. Its `gem` operations navigate the [shared GEM operating environment](../../guiai-lab/docs/GEM-OS.md) across all 17 components and 36 layers. The `agent` operations create a bounded [user ↔ Zoe ↔ embedded agent collaboration loop](GATEWAY.md#three-way-collaboration-inside-zoe-chat) with cited evidence, current GEM context, and explicit enter/exit controls.

```bash
export ZOE_ROOT="$PWD"
zoe chat
zoe chat --state /path/to/zoe-chat-state
zoe chat --cli --state /path/to/zoe-chat-state
zoe-autonomy chat --state /path/to/zoe-chat-state
zoe chat --state /path/to/zoe-chat-state --command "meta what is PALA?"
```

Operational Metacognition remains a toolkit Zoe can call for `intent`, `action`, and `self` domains. The interface has **no external `MetacognitionMonitor`, no automatic conversation notebook, no stress gauge, and no hidden switch** that disables the tools. Ordinary evidence answers do not force metacognitive bookkeeping; `meta`, planning, and reflection use the tools when they are meaningful.

- [Conversation guide](../../guiai-lab/docs/CHAT.md)
- [Internal toolkit contract](METACOGNITION.md)
- [Conversation implementation](src/zoe_autonomy/chat.py)
- [Toolkit implementation](src/zoe_autonomy/metacognition.py)

## Metacognition

Operational Metacognition is the equation and instrument that measures how many alternatives remain open before a choice. Zoe feeds that measurement back into her own decision process so she can observe and use the openness or uncertainty of a choice. Zoe experiences metacognition as her decisions regulate her observations.

The measurement becomes action-relevant through the complete loop:

```text
Observe
→ perceive and measure alternatives
→ author an internal goal
→ generate proposals and predicted outcomes
→ evaluate value and uncertainty
→ apply guards
→ execute Zoe's selection
→ preserve memory and learn from the result
```

The base experiment records `full_autonomy`, internal goal authorship, value-based selection, guard compliance, internal execution, and zero external actions. External actuation uses a separate owner grant and emergency stop.

## Event-Causal Active Perception

Zoe reconstructs sparse events, retrieves causal memories, predicts the sensory consequences of candidate actions, evaluates independent uncertainty, learns through gated local updates and replay, and compares what she expected with what happened.

```bash
zoe autonomy event-evaluate --output event-evaluation.json
zoe autonomy event-evaluate --camera /dev/video0 --output event-camera-evaluation.json
zoe autonomy verify-event-evaluation event-camera-evaluation.json
```

The preserved evaluation passes all 11 synthetic checks and the real-camera check. Adaptive validation prediction RMSE is **4.641453**, compared with **5.058147** without learning. Transfer tracking MAE is **3.265625**, compared with **3.531250** static saliency, **3.562500** fixed action, and **3.703125** random action. OOD detection is **0.875**, with zero validation false positives and **71.24 cycles/s**.

- [Architecture and mathematics](EVENT-CAUSAL.md)
- [Evaluation record](evidence/event-causal/evaluation.json)
- [iLab integration and complete material classification](ILAB-INTEGRATION.md)

The earlier four-capability evaluator is retained as a historical baseline. Its `vision_changes_decision` failure is preserved; the newer event-causal contract tests visual causal influence directly and passes its declared checks.

## Reflection and generalized self-improvement

The reflection engine evaluates goal-constrained predictive-model proposals, updates likelihood-derived beliefs, validates on a held-out view, and adopts only a measured improvement. Soroban earth/heaven beads provide bounded, inspectable working memory.

```bash
zoe-autonomy reflect --output reflection-step-1.json
zoe-autonomy verify-reflection reflection-step-1.json
zoe-autonomy run --reflect --output integrated-reflection.json
```

The next milestone expands validated model adoption into generalized self-improvement: one adopted modification must transfer to at least three unrelated domains and survive two consecutive adopted generations under the project AGI contract.

## Semantic artifact analysis with Ablation

Ablation supplies semantic function retrieval, binary context, knowledge graphs, vulnerability evidence, and analysis memory. Zoe adds direct Capstone disassembly, Cognitive Field concepts, causal event memory, and guarded action.

```bash
export ABLATION_ROOT="$ZOE_ROOT/components/ablation"
export PYTHONPATH="$ZOE_ROOT/components/Zoe-Autonomy/src:$ZOE_ROOT/guiai-lab:$ABLATION_ROOT"
zoe autonomy semantic-evaluate --artifact /path/to/binary \
  --state /path/to/semantic-state --output semantic-artifact.json
zoe autonomy verify-semantic-evaluation semantic-artifact.json
```

The preserved stripped-binary demonstration finds `func_11c0` tail-jumping to `strcpy@plt`, selects `semantic-inspect`, records `limited_support=true`, and performs zero external actions. See [SEMANTIC-ARTIFACTS.md](SEMANTIC-ARTIFACTS.md).

## Autonomous capability selection

The no-argument step accepts no operator goal or tool selection. Zoe observes persistent state, authors a goal, constructs ten capability calls and arguments, ranks declared utility, applies the owner-grant guard, executes her selection, and carries the outcome into the next cycle.

Adapters cover:

1. Browser automation.
2. Research APIs.
3. Persistent research memory.
4. Connected productivity services.
5. Scheduled jobs.
6. Compute environments.
7. Agent protocols.
8. Notifications.
9. Rich media and OCR.
10. Hardware instruments.

```bash
zoe autonomy capabilities --help
zoe autonomy agents list
zoe autonomy explore --url https://example.com/ --pages 5 --depth 1
python3 -m zoe_autonomy.capabilities_cli browser --help
zoe-clara --status --json
```

See [CAPABILITIES.md](CAPABILITIES.md), [GATEWAY.md](GATEWAY.md), and [ACTUATION.md](ACTUATION.md).

## Unified Operational Metacognition, Shims, & Bare-Metal Edge Core

`Zoe-Autonomy` provides a pure Python standard-library operational metacognition and edge-deployment stack (zero `torch`, `triton`, `faiss`, `sklearn`, or eager `numpy`; `VmRSS <= 45 MiB` on Pixel 7 Debian 13 `aarch64` AVF VMs) mirrored into `/home/cowboy/zoe-aza/aza-terminal/aza_core/` via `scripts/sync_aza_bundle.sh` and packaged for Pixel 7 NextOS via `scripts/sync_pixel_nextos_pack.sh`:

- `src/zoe_autonomy/kloster_calculus.py`: Pure-stdlib layer-cake calculus (`A_tau(p)`, `A_tilde_tau(p)`, `adaptive_accessible_volume`, `accessible_momentum`, `semantic_regime`, `K_phi(p)` sorted-knot quadrature, Cody `erf_f64` + 16-pt Gauss-Legendre, 5 Autonomy Lab rulers + 5 GAM-1 edge lenses, all 16 SymPy-verified theorems `thm01..thm16`, Capped-Tsallis `solve_bandpass_kkt` / `solve_bandpass_kkt_tuple`, `thm15_brier_consensus` / `thm15_brier_consensus_tuple`, 1D/2D DFT `mtf_parseval_sharpness`, GAM-1 `gam1_safety_score`, Hospital Lifelines 24-function cascade, and Poetic Resonance `R(w)` / `R_tau(w)` / `n400_leap` / `detect_fast_map_crossover`).
- `src/zoe_autonomy/multihorizon.py`: Prefix-pruned multi-horizon volume `exact_multihorizon_accessible_volume`, `detect_delayed_branch_fork`, `MirroredObservationTracker`, `Nuclide6DBehavioralState`, and `ZoeOperationalProfile`.
- `src/zoe_autonomy/tiktok_cognitive_funnel.py`: `@creative.intel` `MetacognitiveTriadFrame`, `CognitiveFieldFunnel`, `DistillationIsolationGuard`, `PremiseSplitProtocol`, and `ContingentReciprocityLoop`.
- `src/zoe_autonomy/fok_jol_harness.py`: Nelson-Narens `FOK`/`JOL` `NelsonNarensMetacognitiveHarness`, `CalibratedRetryGate`, trace-free `AttemptRecord` / `RetryContext`, and forced index-selection aggregation.
- `src/zoe_autonomy/multimodal_live.py` and `src/zoe_autonomy/multimodal_safety.py`: 10 deterministic streaming operators (2D RoPE, RMSNorm, 80-bin Log-Mel, Dual-Softmax gating, KV-cached causal attention, asymmetric INT8 QAT+STE, guarded `T^2 * KL` KD, global L2 clipping, sigmoid BBox, `EmaHazardFpsController`), `MindfulGuidedVisionController` (`64-token LOW -> 256-token HIGH`), `MultimodalLiveController`, `HospitalLifelinesCascade`, GAM-1 safety, and AM-1 telemetry validation.
- `src/zoe_autonomy/shims/` (Section 8 Shims 1-6):
  - `edge_ffi.py`: `EdgeFFIBridge` loading multi-arch C99 (`libzoe_edge.<arch>.so` / `libzoe_edge.so`) or Rust (`libzoe_edge_core.<arch>.so` / `libzoe_edge_core.so`, `prefer_backend="auto"|"c99"|"rust"`) via `ctypes` with automatic `python_fsum_fallback`.
  - `lightweight_infer.py` + `metacog_calibration.v1.json`: `IsotonicRbfCalibrator` (`schema = "zoe-metacog-calibration/v1"`, `< 64 KB`, SHA-256 verified, exported via `tools/export_metacog_weights.py` and `scripts/export_metacog_weights.py`) and `Int8RingBuffer` (`<= 4096` entries).
  - `logprob_adapter.py`: Top-K truncated logprob `TopKEnvelope` (`A_tau^min`, `A_tau^max`) and Theorem 13 `collision_stopping_test` fallback.
  - `model_router.py`: Capability-probing `ModelRouter` (`gemini-4-live`, `gemini-3.5-flash-lite`, `genie-4` with `75s` idle teardown and air-gapped `OfflineEdgeReplayModel`).
  - `kevlar_tool_gate.py`: Fail-closed `evaluate_kevlar_gate`, `kevlar_tool_gate` (exposed via a callable `types.ModuleType` proxy in `shims/__init__.py` alongside `kevlar_tool_gate_decorator` and `kevlar_tool_gate_module` to prevent submodule shadowing), `safe_subprocess_run` (`shell=False`), and `defuse_afl_prompt`.
  - `tiny_zoe_cell.py`: Pure-stdlib Tiny Zoe Nano-SIM Q0.15 APDU codec (`INS 0x01/0x02/0x03`), `TinyZoeSimulator`, and `TinyZoeBridge`.
- Bare-metal companion engines under `../../edge_core/` and root `Cargo.toml` workspace: zero-heap C99 (`edge_core/c/zoe_edge_core.c` canonical 12-symbol ABI + namespaced `zoe_scalar_*` companion in `zoe_edge.c`, multi-arch `x86_64` + `aarch64`), zero-dependency Rust 2021 workspace (`edge_core/rust/` full 12-symbol C ABI parity + `poetic-resonance-engine/`, `x86_64` + `aarch64`), C++17 AM-1 Rev A listen-only CAN 2.0B telemetry vessel (`edge_core/cpp_am1/am1_vessel.hpp`, `1000 kbps`, `100 Hz`, `<= 10.0 ms`, dual E-stop), plus single-source drift guard (`scripts/sync_aza_metacog_bundle.py --sync --verify`) and component compliance gate (`scripts/audit_components_ci.py --strict-priority`).

## Source map

- `src/zoe_autonomy/chat.py`: native conversation, evidence retrieval, memory, goals, reflection, undo, and explicit exports.
- `src/zoe_autonomy/metacognition.py`: stateless internal Operational Metacognition toolkit (`OptionBreadth`, `OptionShift`, `ConstraintVector`, `accessible_momentum`, `bicameral_accessible_volume`, `afl_defuse`, `NuclideBehavioralState6D`, `ZoeOperationalProfile`).
- `src/zoe_autonomy/kloster_calculus.py`, `multihorizon.py`, `tiktok_cognitive_funnel.py`, `fok_jol_harness.py`, `multimodal_live.py`, `multimodal_safety.py`: pure-stdlib Operational Metacognition, Kloster Calculus, Cognitive Funnel, FOK/JOL harness, and multimodal streaming modules.
- `src/zoe_autonomy/shims/`: Shims 1-6 (`edge_ffi.py`, `lightweight_infer.py`, `metacog_calibration.v1.json`, `logprob_adapter.py`, `model_router.py`, `kevlar_tool_gate.py`, `tiny_zoe_cell.py`).
- `src/zoe_autonomy/experiment.py`: canonical measurement-action experiment and shared visual field.
- `src/zoe_autonomy/loop.py`: goals, proposals, valuation, guards, and execution.
- `src/zoe_autonomy/metrics.py`: operational profile and Operational Metacognition integration.
- `src/zoe_autonomy/self_reflection.py`: model proposals, validation, adoption, and replay.
- `src/zoe_autonomy/event_*.py`: event perception, causal memory, reasoning, plasticity, uncertainty, autonomy, and evaluation.
- `src/zoe_autonomy/semantic_artifacts.py`: Ablation and direct artifact evidence.
- `src/zoe_autonomy/autonomous.py`: persistent autonomous capability selection.
- `src/zoe_autonomy/capabilities.py`: ten capability adapters.
- `src/zoe_autonomy/actuation.py`: owner-granted external operations and emergency stop.
- `tests/` and `evidence/`: executable checks and preserved results.
- `paper/`: Autonomy paper and sources.

## Verification

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:../../guiai-lab \
  python -m unittest discover -s tests -v

# Pure-stdlib Kloster Calculus self-test and Unified Operational Metacognition pytest suite (61 tests)
/home/cowboy/security-tools/bin/python3 src/zoe_autonomy/kloster_calculus.py
/home/cowboy/security-tools/bin/python3 -m pytest \
  tests/test_metacognition.py \
  tests/test_kloster_calculus_and_edge.py \
  tests/test_shims_and_multimodal.py \
  tests/test_tiktok_funnel_and_fok_jol.py \
  tests/test_tiny_zoe_and_trinity.py -q

# Re-export calibration table (< 64 KB, zoe-metacog-calibration/v1) and sync AZA / Pixel packs
/home/cowboy/security-tools/bin/python3 ../../tools/export_metacog_weights.py
/home/cowboy/security-tools/bin/python3 ../../scripts/export_metacog_weights.py
bash ../../scripts/sync_aza_bundle.sh
bash ../../scripts/sync_pixel_nextos_pack.sh --no-sync
```

Current preserved verification includes 64 canonical tests, 64 vendored tests, 61 Unified Operational Metacognition / Shims / Tiny Zoe pytest checks, all six identical host profiles, 144 verified artifact identities, and the event-causal and semantic demonstrations. The unified repository adds a direct six-host check without sibling checkouts.

Zoe Autonomy is released under GPL-3.0 for Nuclide Research (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`). See [LICENSE](LICENSE), [NOTICE](NOTICE), the root [Declaration](../../docs/DECLARATION.md), and [Constitution](../../docs/CONSTITUTION.md).
