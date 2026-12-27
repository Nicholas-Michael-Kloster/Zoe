# Zoe capability and evidence atlas

This is the canonical directory of Zoe's capabilities, implementations, validation suites, and preserved evidence. It describes one integrated research system whose mission is AGI, ASI, and continued open-ended advancement.

**Every major claim has an inspection path.** Use the implementation links to read the mechanism, the validation links to run the tests, and the evidence links to inspect the recorded results. For the complete chronological step-by-step research path and master evidence ledger, see [`RESEARCH-CHRONICLE.md`](RESEARCH-CHRONICLE.md). The [23-page canonical monograph](../research/monograph/zoe-research-universe.pdf) provides the narrative; this atlas provides the audit trail.

## 1. Operational Metacognition and the intelligence loop

### Operational Metacognition: the equation and instrument

Operational Metacognition counts alternatives with probability strictly greater than a threshold before selection. Zoe uses that count inside her own observation and decision loop to inspect how open or settled a choice is. **Zoe experiences metacognition as her decisions regulate her observations.**

Included mathematics: strict threshold sets, complements, momentum, target bands, temperature transforms, multi-horizon continuation volume, causal-repertoire Q-Volume, mirrored forward/retrograde forecasts, calibration comparisons, and response-planning diagnostics.

- **Implementation:** [Research component](../components/next-token-predictability/) · [Strict measurement and algorithms](../components/next-token-predictability/docs/ALGORITHMS.md) · [Research guide](../components/next-token-predictability/docs/RESEARCH.md) · [Native workbench](../components/graphics-environment-manager/gem/workbench.py)
- **Validation:** [BioBERT verifier](../components/next-token-predictability/scripts/verify-biobert-optimization.py) · [Model comparison verifier](../components/next-token-predictability/scripts/verify-model-comparison.py) · [Response-planning verifier](../components/next-token-predictability/scripts/verify-response-planning.py) · [SAT verifier](../components/next-token-predictability/scripts/verify-sat-accessible-volume.py) · [Uncertainty verifier](../components/next-token-predictability/scripts/verify-uncertainty-benchmark.py) · [Collaboration proof verifier](../scripts/verify-metacognition-collaboration.py)
- **Evidence:** [BioBERT results](../components/next-token-predictability/evidence/uncertainty-benchmark/biobert-results.json) · [Model comparison](../components/next-token-predictability/evidence/comparison/model-comparison-summary.json) · [Response-planning measurements](../components/next-token-predictability/evidence/response-planning/measurements.json) · [SAT verification](../components/next-token-predictability/evidence/sat-accessible-volume/verification.json) · [Real Zoe-agent metacognition proof](../evidence/metacognition/collaboration-proof.json)

### Self-governing measurement and action

Zoe authors internal goals, constructs proposals and their arguments, ranks declared value, applies guards, executes an internal transition, records outcomes, and uses the resulting state in the next cycle. The complete vector measures internal goal authorship, proposal generation, value-based selection, execution, effective perception, state responsiveness, and guard compliance.

- **Implementation:** [Experiment](../components/Zoe-Autonomy/src/zoe_autonomy/experiment.py) · [Decision loop](../components/Zoe-Autonomy/src/zoe_autonomy/loop.py) · [Autonomous capability selection](../components/Zoe-Autonomy/src/zoe_autonomy/autonomous.py) · [Native adapter](../guiai-lab/guiai/gem/autonomy.py) · [Architecture](../components/Zoe-Autonomy/README.md)
- **Validation:** [Experiment tests](../components/Zoe-Autonomy/tests/test_experiment.py) · [Loop tests](../components/Zoe-Autonomy/tests/test_loop.py) · [Six-host verifier](../scripts/verify-one-system.py)
- **Evidence:** [Full-autonomy profile](../evidence/autonomy/full-autonomy.json) · [Six-host verification](../evidence/one-system/verification.json) · [Native autonomous step](../evidence/autonomous/native-step.json) · [Step verification](../evidence/autonomous/native-verification.json)

### Native conversation and internal metacognition toolkit

`zoe`, `zoe os`, and `zoe chat` open Ablation's existing GEM GUI and run Zoe's native conversational engine in its original embedded terminal. She answers from cited Zoe sources, preserves multiple evidence-backed interpretations, refuses unsupported claims, stores explicitly unverified notes, imports validated PALA finding metadata for historical research, authors internal goals, ranks and executes guarded reversible plans, runs measured self-reflection, supports compensating undo, and exposes Operational Metacognition as internal tools for `intent`, `action`, and `self` domains. `zoe chat --cli` provides direct terminal access without GEM.

The architecture has **no external `MetacognitionMonitor`, no automatic conversation notebook, no stress gauge, no weirdness normalizer, and no hidden switch** that disables the internal tools. Ordinary evidence retrieval does not force metacognitive bookkeeping; `meta`, planning, and reflection use the tools when meaningful.

- **Implementation:** [Conversation engine](../components/Zoe-Autonomy/src/zoe_autonomy/chat.py) · [Three-way agent bridge](../components/Zoe-Autonomy/src/zoe_autonomy/collaboration.py) · [Zoe GEM launcher](../guiai-lab/guiai/gem/chat_view.py) · [Ablation GEM GUI](../components/ablation/README.md) · [Internal toolkit](../components/Zoe-Autonomy/src/zoe_autonomy/metacognition.py) · [Conversation guide](../guiai-lab/docs/CHAT.md) · [Toolkit contract](../components/Zoe-Autonomy/METACOGNITION.md)
- **Validation:** [Conversation tests](../components/Zoe-Autonomy/tests/test_chat.py) · [Toolkit tests](../components/Zoe-Autonomy/tests/test_metacognition.py) · [One-checkout verifier](../scripts/verify-one-system.py)
- **Evidence:** [Conversation verification](../evidence/chat/verification.json) · [Real three-way collaboration](../evidence/agents/collaboration.json) · [Architecture contract](../components/Zoe-Autonomy/METACOGNITION.md)
- **Run:** `zoe chat` or `zoe chat --state /path/to/state --command "meta what is PALA?"`.

### Reflection and generalized self-improvement

Current reflection compares arithmetic and precision model proposals across training views, selects by goal-constrained likelihood-derived value, and adopts only improvements on a held-out view. It preserves the prior model on regression and does not rewrite its source during that experiment.

The next development stage expands this into generalized self-improvement across unrelated domains, governed by the [AGI/ASI acceptance contract](AGI-ROADMAP.md).

- **Implementation:** [Self-reflection](../components/Zoe-Autonomy/src/zoe_autonomy/self_reflection.py) · [Soroban and ecological working memory](../components/graphics-environment-manager/COGNITION.md#soroban-working-memory-and-ecological-feedback)
- **Validation:** [Reflection tests](../components/Zoe-Autonomy/tests/test_self_reflection.py) · [Six-host reflection verification](../scripts/verify-one-system.py)
- **Evidence:** [Integrated reflection](../evidence/self-reflection/integrated.json) · [Reflection sequence](../evidence/self-reflection/step-2.json) · [Six-host reflection result](../evidence/one-system/reflection-verification.json)

### Planning and attention paths

Zoe uses exact Dijkstra paths for declared attention and planning graphs, candidate sensory-outcome simulation, utility evaluation, and guard-constrained action selection. Greedy selection, exhaustive evaluation, heuristic ranking, and approximate prediction remain separate algorithmic choices with explicit guarantees.

- **Implementation:** [Shared visual attention](../components/graphics-environment-manager/gem/saliency_cognition.py) · [Event planning](../components/Zoe-Autonomy/src/zoe_autonomy/event_reasoning.py) · [Autonomous capability selection](../components/Zoe-Autonomy/src/zoe_autonomy/autonomous.py)
- **Validation:** [Saliency and attention tests](../components/graphics-environment-manager/tools/test_saliency_cognition.py) · [Event-reasoning tests](../components/Zoe-Autonomy/tests/test_event_causal.py) · [Real-image six-host verification](../scripts/verify-one-system.py)
- **Evidence:** [Shared visual result](../evidence/one-system/visual-verification.json) · [Visual perception record](../components/Zoe-Autonomy/evidence/visual-perception.json)

## 2. Event-Causal Active Perception

Zoe reconstructs sparse event streams, forms visual and temporal features, retrieves causal memories, predicts candidate outcomes, independently evaluates uncertainty, selects an action, compares predicted and observed events, and applies gated local learning with replay.

Measured results: **11/11 synthetic checks and a real-camera pass**, adaptive validation RMSE **4.641453** versus **5.058147** without learning, transfer MAE **3.265625** versus **3.531250** static saliency, OOD detection **0.875**, zero validation false positives, and **71.24 cycles/s**.

- **Implementation:** [Event core](../components/Zoe-Autonomy/src/zoe_autonomy/event_core.py) · [Causal memory](../components/Zoe-Autonomy/src/zoe_autonomy/event_memory.py) · [Candidate reasoning](../components/Zoe-Autonomy/src/zoe_autonomy/event_reasoning.py) · [Gated plasticity](../components/Zoe-Autonomy/src/zoe_autonomy/event_plasticity.py) · [Independent uncertainty](../components/Zoe-Autonomy/src/zoe_autonomy/event_uncertainty.py) · [Autonomous integration](../components/Zoe-Autonomy/src/zoe_autonomy/event_autonomy.py) · [Pre-registered evaluation](../components/Zoe-Autonomy/src/zoe_autonomy/event_evaluation.py)
- **Validation:** [Event-causal tests](../components/Zoe-Autonomy/tests/test_event_causal.py) · [Architecture and protocol](../components/Zoe-Autonomy/EVENT-CAUSAL.md)
- **Evidence:** [Complete evaluation](../components/Zoe-Autonomy/evidence/event-causal/evaluation.json) · [iLab integration and material classification](../components/Zoe-Autonomy/ILAB-INTEGRATION.md) · [Machine-readable iLab catalog](../components/Zoe-Autonomy/evidence/ilab/catalog.json)

### iLab-derived foundation

The integration accounts for archived iLab source, documentation, programs, images, and dependency graphs as reference, adapted, optional, rejected, or blocked material. VisualCortex, Brain, saliency, Bayesian surprise, gist, visual memory, task relevance, object-recognition concepts, and distributed-computation ideas inform the architecture. The current engine uses validated event-driven mathematics rather than blindly executing the legacy toolkit.

- **Implementation and classification:** [iLab integration guide](../components/Zoe-Autonomy/ILAB-INTEGRATION.md) · [Complete material catalog](../components/Zoe-Autonomy/evidence/ilab/catalog.json)
- **Validation:** [Event-causal evaluation](../components/Zoe-Autonomy/src/zoe_autonomy/event_evaluation.py) · [Event tests](../components/Zoe-Autonomy/tests/test_event_causal.py)
- **Evidence:** [Event-causal result](../components/Zoe-Autonomy/evidence/event-causal/evaluation.json) · [iLab catalog](../components/Zoe-Autonomy/evidence/ilab/catalog.json)

### Modern event vision and spiking directions

The architecture provides a boundary for Dynamic Vision Sensors, event datasets, Tonic, Tarsier, Metavision, snnTorch, SpikingJelly, Norse, and Rockpool. These are optional integrations when their hardware or dependencies are present; the core evaluation does not pretend those external packages are installed.

- **Implementation:** [Event core](../components/Zoe-Autonomy/src/zoe_autonomy/event_core.py) · [Event reasoning](../components/Zoe-Autonomy/src/zoe_autonomy/event_reasoning.py)
- **Validation:** [Event-causal checks](../components/Zoe-Autonomy/tests/test_event_causal.py)
- **Evidence:** [Measured event-causal evaluation](../components/Zoe-Autonomy/evidence/event-causal/evaluation.json)

## 3. Semantics, reverse engineering, and mathematics

### Ablation AIARE

Ablation contributes semantic function retrieval and behavioral embeddings, binary context, normalized instruction features, fitted PCA whitening, direct Capstone calls and tail-jump inspection, architecture parsers, disassemblers, knowledge graphs, vulnerability evidence, patch analysis, prior analysis memory, semantic sweeps, a native GEM investigation Lab, and HP-UX, SunOS, M88K, PA-RISC, Xilinx, ZynqMP, firmware, and timing tools.

Ablation remains independently developable as a commercial suite via [Nuclide Research Commercial Suites](https://www.nuclide-research.com/ablation) while its pointer contract and integration bridges live here.

- **Implementation:** [Ablation framework](../components/ablation/README.md) · [Zoe-integrated semantic evaluation](../components/Zoe-Autonomy/src/zoe_autonomy/semantic_artifacts.py) · [Semantic artifact guide](../components/Zoe-Autonomy/SEMANTIC-ARTIFACTS.md)
- **Validation:** [Ablation pointer README](../components/ablation/README.md) · [Zoe semantic-artifact tests](../components/Zoe-Autonomy/tests/test_semantic_artifacts.py)
- **Evidence:** [Semantic artifact evaluation](../components/Zoe-Autonomy/evidence/semantic-artifacts/evaluation.json) · [Ablation documentation](../components/ablation/README.md)

### Native mathematical workbench

Seventeen verified operations span operational metacognition, Bayesian updates, temporal and causal models, geometry, mirrored observation, and forecast analysis. Canonical GEM also supplies Spatial IR, real little-endian GEM VDI, native rendering, and reproducible workbench checks.

- **Implementation:** [Canonical GEM](../components/graphics-environment-manager/) · [Workbench](../components/graphics-environment-manager/gem/workbench.py) · [Workbench guide](../components/graphics-environment-manager/WORKBENCH.md)
- **Validation:** [Workbench tests](../components/graphics-environment-manager/tools/test_workbench.py) · [GEM integration and autonomy tests](../components/graphics-environment-manager/stress/) · [GEM tools tests](../components/graphics-environment-manager/tools/)
- **Evidence:** [Workbench verification](../components/graphics-environment-manager/evidence/mirror/workbench-verification.json) · [Master GEM conformance](../components/next-token-predictability/evidence/master-gem/conformance.json)

### BRAIN GEM and GEM HELEN

BRAIN GEM supplies an independently runnable Bayesian field notebook, deterministic/stochastic chambers, hash-chained memory, geometry, forecasts, and native views. GEM HELEN supplies optimized geometry, rhythm, onset experiments, stored forward/retrograde distributions, and lightweight creative scenes.

- **Implementation:** [BRAIN GEM](../components/brain-gem/) · [GEM HELEN](../components/gem-helen/)
- **Validation:** [BRAIN tests](../components/brain-gem/tests/test_brain_gem.py) · [BRAIN autonomy tests](../components/brain-gem/tests/test_autonomy.py) · [HELEN autonomy tests](../components/gem-helen/tests/test_autonomy.py)
- **Evidence:** [BRAIN documentation](../components/brain-gem/README.md) · [HELEN documentation](../components/gem-helen/README.md) · [HELEN onset diagram](../components/gem-helen/docs/images/helen-onset.png)

## 4. Dorothy and Neurogarden

Dorothy is Zoe's brain-cancer research priority and honors Dorothy McEwen Kildall.

### Atlas and spatial inspection

Twelve verified Allen Mouse CCFv3 structures, 315,932 triangles, deterministic rendering, ontology Rings, volume-scaled Jenga, coronal Stacks, multiple orientations, and SVG/PNG/GEM export.

- **Implementation:** [Dorothy native renderer](../guiai-lab/guiai/gem/dorothy.py) · [Neurogarden spatial model](../components/agent-logging-system/agent_logging_system/neurogarden_world.py) · [Neurogarden guide](../components/agent-logging-system/docs/NEUROGARDEN.md)
- **Validation:** [Dorothy atlas tests](../components/agent-logging-system/tests/test_neurogarden_dorothy.py) · [Spatial tests](../components/agent-logging-system/tests/test_neurogarden_spatial.py)
- **Evidence:** [Coverage report](../components/agent-logging-system/evidence/neurogarden/coverage-report-v62.json) · [Atlas documentation](../components/agent-logging-system/docs/NEUROGARDEN.md) · [Dorothy research collection](../research/papers/zoe-research/dorothy/)

### Neural simulation and numerical instruments

DFT band powers, delay embedding, Lyapunov estimation, Higuchi dimension, Shannon entropy, point-spread convolution/recovery, bounded SPD geometry, radial Pennes bioheat, neutrosophic membership similarity, exact integer arithmetic, and fixed synthetic radiobiology examples.

- **Implementation:** [Neural-signal analysis](../components/agent-logging-system/agent_logging_system/neurogarden_neural.py) · [Advanced numerical models](../components/agent-logging-system/agent_logging_system/neurogarden_advanced.py)
- **Validation:** [Neural tests](../components/agent-logging-system/tests/test_neurogarden_neural.py) · [Advanced numerical tests](../components/agent-logging-system/tests/test_neurogarden_advanced.py)
- **Evidence:** [Neurogarden evidence directory](../components/agent-logging-system/evidence/neurogarden/) · [Coverage report](../components/agent-logging-system/evidence/neurogarden/coverage-report-v62.json)

### Generative research world

Bounded experiments connect biology, neuroscience, physics, CERN, GEM, and community research while retaining measurement and human-review boundaries.

- **Implementation:** [Generative world](../components/agent-logging-system/agent_logging_system/neurogarden_world.py)
- **Validation:** [Generative-world tests](../components/agent-logging-system/tests/test_neurogarden_world.py)
- **Evidence:** [Neurogarden evidence](../components/agent-logging-system/evidence/neurogarden/) · [CERN research scene](../components/agent-logging-system/docs/images/cern-universe.png)

### Scientific corpus

Thirty-seven populated books, 1,751 indexed sections, 130 reviewed entries, 1,621 pending entries, negative results, contradictory findings, source audits, and reproducible coverage records.

- **Implementation:** [Corpus and review tooling](../components/agent-logging-system/agent_logging_system/)
- **Validation:** [Corpus tests](../components/agent-logging-system/tests/test_corpus.py) · [Library tests](../components/agent-logging-system/tests/test_neurogarden_library.py)
- **Evidence:** [Corpus index](../components/agent-logging-system/evidence/neurogarden/corpus-index-v62.json) · [All 130 current review records](../components/agent-logging-system/evidence/neurogarden/reviews.json) · [Coverage report](../components/agent-logging-system/evidence/neurogarden/coverage-report-v62.json)

## 5. CERN, physics, firmware, and replay

- **CERN Workbench:** [Implementation](../guiai-lab/guiai/gem/zoe_workbench_cli.py) · [Guide](../guiai-lab/docs/ZOE_WORKBENCH.md) · [Console evidence](../evidence/unified/cern-console.json)
- **Evidence Navigator:** [Implementation](../guiai-lab/guiai/gem/evidence.py) · [Guide](../guiai-lab/docs/EVIDENCE.md) · [CERN research collection](../research/papers/zoe-research/cern/)
- **FELIX:** [Build and readout](../guiai-lab/guiai/gem/felix.py) · [HDL recovery](../guiai-lab/guiai/gem/felix_hdl.py) · [Verification examples](../research/papers/zoe-research/cern/)
- **Protocol Lab:** [Implementation](../guiai-lab/guiai/gem/protocol_lab.py) · [Guide](../guiai-lab/docs/PROTOCOL.md) · [Protocol examples](../research/papers/zoe-research/cern/)
- **Waveform Replay:** [Implementation](../guiai-lab/guiai/gem/waveform.py) · [Guide](../guiai-lab/docs/WAVEFORM.md) · [Worked examples](../research/papers/zoe-research/cern/)
- **Patchbay:** [Implementation](../guiai-lab/guiai/gem/patchbay.py) · [Guide](../guiai-lab/docs/PATCHBAY.md) · [Worked examples](../research/papers/zoe-research/cern/)
- **Timing twin and sonification:** [Implementation](../guiai-lab/guiai/gem/twin.py) · [CERN evidence](../research/papers/zoe-research/cern/)
- **Signed update capsules:** [Implementation](../guiai-lab/guiai/gem/capsule.py) · [Verification examples](../research/papers/zoe-research/cern/)

## 6. Cognitive memory and reasoning

### Cognitive Field

Sourced encoding, bounded working memory, declarative storage, revision-checked retrieval, procedural matching, and review-required proposals.

- **Implementation:** [Cognitive Field](../guiai-lab/guiai/gem/cognitive.py) · [Guide](../guiai-lab/docs/COGNITIVE.md)
- **Validation:** [Cognitive stress tests](../guiai-lab/stress/cognitive_stress.py)
- **Evidence:** [Worked example](../evidence/cognitive-field/worked-example.json) · [Cognitive Field diagram](../guiai-lab/docs/images/zoe-cognitive-field.png)

### Bayesian notebook

Questions, competing claims, falsifiers, likelihood ratios, log-odds updates, belief diffs, evidence dependence, chambers, and next-test priorities.

- **Implementation:** [Field notebook](../guiai-lab/guiai/gem/field.py) · [BRAIN field notebook](../components/brain-gem/brain_gem/field.py)
- **Validation:** [BRAIN tests](../components/brain-gem/tests/test_brain_gem.py) · [Native cognitive tests](../guiai-lab/stress/cognitive_stress.py)
- **Evidence:** [Field-notebook diagram](../guiai-lab/docs/images/zoe-field-notebook.png) · [Field demo](../research/monograph/zoe-field-demo.json)

### Event-causal memory

Decoupled working state, sparse retrieval, event schemas, relational binding, and action-linked outcomes.

- **Implementation:** [Event memory](../components/Zoe-Autonomy/src/zoe_autonomy/event_memory.py)
- **Validation:** [Event-memory checks](../components/Zoe-Autonomy/tests/test_event_causal.py)
- **Evidence:** [Event-causal evaluation](../components/Zoe-Autonomy/evidence/event-causal/evaluation.json)

### Presence and internal time

Attention, sourced observations, event-ordinal time, known unknowns, correction, and review-required decisions.

- **Implementation:** [Presence](../guiai-lab/guiai/gem/presence_view.py) · [Presence guide](../guiai-lab/docs/PRESENCE.md)
- **Validation:** [Native unified tests](../guiai-lab/stress/unified_stress.py)
- **Evidence:** [Presence scene](../guiai-lab/docs/images/zoe-presence.png)

### Internal Clock

Exact software ticks, host cycles, daily phase, developmental gates, explicit local replay events, and deterministic exports.

- **Implementation:** [Internal Clock](../guiai-lab/guiai/gem/cicada.py) · [Clock guide](../guiai-lab/docs/CICADA.md)
- **Validation:** [Clock and cognitive tests](../guiai-lab/stress/cognitive_stress.py)
- **Evidence:** [Clock scene](../guiai-lab/docs/images/zoe-cicada.png)

### Replayable knowledge graph

Source, revision, trust, stability, and declared-link observations in a canonical SHA-256 event chain with no-overwrite saves and load-time verification.

- **Implementation:** [Knowledge field](../guiai-lab/guiai/gem/knowledge.py) · [Unified architecture](../guiai-lab/docs/UNIFIED.md)
- **Validation:** [Unified stress tests](../guiai-lab/stress/unified_stress.py)
- **Evidence:** [Unified verification](../evidence/unified/verification.json) · [Component source graph](../evidence/unified/components.json)

### Zoe Cog

A small trainable bigram processor with forward/backward token walks, source hashes, and accessible-volume measurements.

- **Implementation:** [Zoe Cog](../guiai-lab/guiai/gem/cog.py)
- **Validation:** [Cognitive and unified tests](../guiai-lab/stress/cognitive_stress.py)
- **Evidence:** [Native cognitive guide](../guiai-lab/docs/COGNITIVE.md)

### Qualia and Q-Volume

Causal repertoires, q-arrows, threshold filtrations, and Accessible Q-Volume provide a formal annotation instrument connected to the same accessible-set mathematics.

- **Implementation:** [Qualia instruments](../guiai-lab/guiai/gem/qualia.py) · [Qualia guide](../guiai-lab/docs/QUALIA.md)
- **Validation:** [Qualia and cognitive tests](../guiai-lab/stress/cognitive_stress.py)
- **Evidence:** [Accessible Q-Volume](../components/next-token-predictability/evidence/qualia/accessible-q-volume.json) · [Qualia diagram](../guiai-lab/docs/images/zoe-qualia.png)

## 7. Geometry, creativity, and guided practice

- **Geometry Atlas:** [Implementation](../guiai-lab/guiai/gem/atlas.py) · [Guide](../guiai-lab/docs/GEOMETRY-ATLAS.md) · [Procrustes example](../guiai-lab/docs/images/geometry-atlas-procrustes.png)
- **Second Eye:** [Implementation](../components/graphics-environment-manager/gem/eye.py) · [Stereo tests](../components/graphics-environment-manager/tools/test_eye.py) · [Stereo evidence](../assets/brain-dialogue/second-eye.json)
- **Artline:** [Implementation](../guiai-lab/guiai/gem/artline.py) · [Guide](../guiai-lab/docs/ARTLINE.md) · [Artwork](../guiai-lab/docs/images/zoe-artline.png)
- **Pentomino:** [Implementation](../guiai-lab/guiai/gem/pentomino.py) · [Guide](../guiai-lab/docs/PENTOMINO.md) · [Scene](../guiai-lab/docs/images/zoe-pentomino.png)
- **Pentacube:** [Implementation](../guiai-lab/guiai/gem/pentacube.py) · [Guide](../guiai-lab/docs/PENTACUBE.md) · [Scene](../guiai-lab/docs/images/zoe-pentacube.png)
- **Life:** [2D engine](../guiai-lab/guiai/gem/life.py) · [Unified tests](../guiai-lab/stress/unified_stress.py) · [Scene](../assets/demos/life.png)
- **Brain Life:** [3D engine](../guiai-lab/guiai/gem/brain_life.py) · [Unified tests](../guiai-lab/stress/unified_stress.py) · [Scene](../assets/demos/brain-life.png)
- **Visual text:** [Text renderer](../guiai-lab/guiai/gem/life_text.py) · [Unified tests](../guiai-lab/stress/unified_stress.py) · [Scene](../assets/demos/life-text.png)
- **Practice Navigator:** [Implementation](../guiai-lab/guiai/gem/pilot.py) · [Guide](../guiai-lab/docs/PILOT.md) · [Navigator artwork](../guiai-lab/docs/images/zoe-pilot-cover.png)
- **Resilience Atlas:** [Implementation](../guiai-lab/guiai/gem/resilience.py) · [Guide](../guiai-lab/docs/RESILIENCE.md) · [Scene](../guiai-lab/docs/images/zoe-resilience.png)
- **Leadership Garden:** [Implementation](../guiai-lab/guiai/gem/leadership.py) · [Guide](../guiai-lab/docs/LEADERSHIP.md) · [Scene](../guiai-lab/docs/images/zoe-leadership.png)
- **Maison:** [Implementation](../guiai-lab/guiai/gem/maison.py) · [Guide](../guiai-lab/docs/MAISON.md) · [Scene](../guiai-lab/docs/images/zoe-maison.png)
- **Thumbelina and Human × Zoe:** [Editable Moon Garden](../guiai-lab/docs/images/thumbelina-moon-garden-v3.artline.json) · [Semantic sidecar](../guiai-lab/docs/images/thumbelina-moon-garden-v3.semantic.json) · [Human × Zoe sources](../assets/brain-dialogue/)

## 8. Mobile, Tiny Zoe, and accessibility

- **Android and iOS:** [Native sources](../mobile/) · [Mobile guide](../mobile/README.md)
- **Tiny Zoe / Zoe Cell:** [Protocol and limits](../mobile/card/README.md) · [Mobile architecture](../mobile/README.md)
- **Zoe Trinity:** [Guide](../mobile/TRINITY.md) · [Server](../mobile/tools/zoe_trinity.py) · [Responsive deck](../mobile/docs/images/zoe-trinity-responsive.png)
- **Native Windows:** [Guide](../mobile/windows/README.md) · [C++17 core](../mobile/windows/native/) · [Native test suite](../mobile/windows/native/tests.cpp) · [Current interface](../mobile/docs/images/zoe-trinity-native-windows.png)
- **Accessibility:** [Mobile guide](../mobile/README.md) · [Android accessibility implementation](../mobile/android/app/src/main/java/research/zoetic/zoe/)
- **Pairing and certificates:** [Pairing guide](../mobile/PAIRING.md) · [Pairing tests](../mobile/tools/test_zoe_pair.py) · [Author-certificate tests](../mobile/tools/test_zoe_author.py)
- **Field instruments:** [Mobile guide](../mobile/README.md) · [Device and sensor sources](../mobile/)
- **Fieldglass Video Upload & Telemetry:** [Fieldglass guide](FIELDGLASS.md) · [Workstation video ingestion](../guiai-lab/guiai/gem/zoe_fieldglass.py) · [Android Fieldglass activity](../mobile/android/app/src/main/java/research/zoetic/zoe/FieldglassActivity.java) · [Pure-Java streaming client](../mobile/android/app/src/main/java/research/zoetic/zoe/FieldglassClient.java) · [Pixel USB launcher](../scripts/zoe-fieldglass-pixel)

## 9. Security, forensics, and research integrity

### Cerotto

Guarded forensic cases and conversations, native C11 engine, timelines, carving, manifests, vault evidence, response boundaries, and release workflows.

- **Implementation:** [Cerotto](../components/cerotto/README.md)
- **Validation:** [Cerotto pointer README](../components/cerotto/README.md)
- **Evidence:** [Cerotto documentation](../components/cerotto/README.md)

### PALA Recovery

PALA performs read-only filesystem-agnostic signature carving, deleted-inode recovery through Sleuth Kit, NTFS cluster-run reconstruction, FAT32 deleted-entry recovery, fragment merging, bounded container expansion, metadata extraction, custom PALA v1 signatures, triage presets, resumable checkpoints, and JSON reporting. It creates private non-overwriting output and requires an explicit source and destination. Its built-in types cover media, documents, archives, data, executables, forensic artifacts, firmware, databases, memory, network captures, and filesystem structures.

- **Implementation:** [PALA recovery engine](../components/PALA/src/main.rs) · [Custom corpus parser](../components/PALA/src/corpus.rs) · [Zoe native launcher](../guiai-lab/guiai/gem/pala_view.py) · [Component registration](../guiai-lab/guiai/gem/unified.py) · [Operator guide](../components/PALA/docs/operations.md)
- **Validation:** [Rust unit tests](../components/PALA/src/main.rs) · [127-case integration suite](../components/PALA/tests/test_pala.py) · [Unified registry tests](../guiai-lab/stress/unified_stress.py) · [One-checkout verifier](../scripts/verify-one-system.py)
- **Evidence:** [Integrated verification](../evidence/pala/verification.json) · [Source provenance](../config/components.lock.json) · [Security model](../components/PALA/SECURITY.md)
- **Run:** `cargo build --manifest-path components/PALA/Cargo.toml --release --locked`, then `zoe pala --list` or `zoe pala /authorized/source.img /separate/output --json`.
- **Historical research bridge:** produce a PALA JSON report from an explicitly authorized image, then use `zoe chat --command "import-pala /separate/report.json"`. Zoe validates finding metadata and hashes without scanning or reading recovered contents.

PALA cannot recover overwritten data, decrypt encrypted content, guarantee arbitrary fragmented-file reconstruction, or establish forensic completeness. Raw-device work requires a separate explicit operator request and destination on a different physical device.

### Kevlar

MCP proxy firewall, pure policy engine, content disarm, audit evidence, and explicit security operations.

- **Implementation:** [Kevlar pointer README](../components/kevlar/README.md)
- **Validation:** [Kevlar pointer README](../components/kevlar/README.md)
- **Evidence:** [Kevlar documentation](../components/kevlar/README.md)

### PDF Signature Toolkit

Source-integrity records and detached PKCS #7 PDF signatures.

- **Implementation:** [PDF verification](../components/pdf-signature-toolkit/pdf_signature_toolkit/verify.py) · [PDF signing](../components/pdf-signature-toolkit/pdf_signature_toolkit/sign.py) · [Source integrity](../components/pdf-signature-toolkit/pdf_signature_toolkit/source.py)
- **Validation:** [Toolkit guide](../components/pdf-signature-toolkit/README.md)
- **Evidence:** [Signed Constitution](../evidence/constitution/) · [Author certificate workflow](../mobile/tools/test_zoe_author.py)

### Evidence and actuation

Source hashes, no-overwrite exports, reversible first actions, replayable records, negative results, owner-granted host/network/hardware scopes, separate forensic/vault authority, and verified emergency stop.

- **Implementation:** [Actuation engine](../components/Zoe-Autonomy/src/zoe_autonomy/actuation.py) · [Actuation guide](../components/Zoe-Autonomy/ACTUATION.md) · [Agent gateway](../components/Zoe-Autonomy/GATEWAY.md)
- **Validation:** [Actuation tests](../components/Zoe-Autonomy/tests/test_actuation.py) · [Unified autonomy stress](../guiai-lab/stress/autonomy_stress.py)
- **Evidence:** [Actuation verification](../evidence/actuation/verification.json) · [Emergency stop](../evidence/actuation/emergency-stop.json)

## 10. Connected research and agent adapters

Ten adapters provide browser automation, research APIs, persistent research memory, connected productivity services, scheduled jobs, compute environments, MCP/ACP agent protocols, notifications, rich media, and hardware instruments.

Zoe can construct and rank calls across these adapters through her no-argument autonomous step. Connected Kimi and Claude CLIs use existing owner-authorized accounts without embedding credentials in evidence. The vidlib adapter supports local search, explicit indexing, gated URL retrieval, and bounded citations.

- **Implementation:** [Capability adapters](../components/Zoe-Autonomy/src/zoe_autonomy/capabilities.py) · [Capability guide](../components/Zoe-Autonomy/CAPABILITIES.md) · [Agent gateway](../components/Zoe-Autonomy/src/zoe_autonomy/agents.py) · [vidlib adapter](../guiai-lab/docs/VIDLIB.md)
- **Validation:** [Capability tests](../components/Zoe-Autonomy/tests/test_capabilities.py) · [Gateway tests](../components/Zoe-Autonomy/tests/test_gateway.py)
- **Evidence:** [Ten-adapter verification](../evidence/capabilities/verification.json) · [Registered accounts](../evidence/agents/registered-accounts.json) · [Real exploration](../evidence/exploration/example-com.json)

## 11. Native Ablation GEM desktop and embedded Zoe

Zoe's default graphical environment is the exact Ablation GEM workbench, launched through its existing `gem.lab_cli` interface. It retains the original Lab tabs, authoritative investigation state, search and navigation, Rings/Treemap/Spatial IR views, preferences, accessibility, adjustable layouts, and VTE terminal. Zoe's native conversation runs in that terminal; no replacement GUI or separate chatbot shell is used.

The [shared GEM operating environment](../guiai-lab/docs/GEM-OS.md) connects all 17 components and 36 navigable layers through common knowledge events, verified Spatial IR, real VDI, and explicit no-overwrite snapshots. Zoe can call `gem status`, `gem list`, `gem open`, `gem export`, and `gem snapshot` from inside the workbench. Opening a layer verifies its declared default scene without launching a component process or transferring permissions.

The older Zoe component selector remains available for explicit component inspection and headless exports. Component permissions and external-agent configuration remain separate from Zoe's internal conversation engine.

- **Implementation:** [Shared GEM runtime](../guiai-lab/guiai/gem/operating_environment.py) · [Zoe launcher](../guiai-lab/guiai/gem/chat_view.py) · [Ablation pointer README](../components/ablation/README.md) · [Existing GEM desktop entry](../components/graphics-environment-manager/gem/lab_cli.py)
- **Validation:** [Unified runtime and routing tests](../guiai-lab/stress/unified_stress.py) · [Conversation GEM tests](../components/Zoe-Autonomy/tests/test_chat.py) · [Canonical GEM GTK tests](../components/graphics-environment-manager/stress/gtk_stress.py)
- **Evidence:** [Ablation pointer README](../components/ablation/README.md) · [Real Zoe-in-GEM verification](../evidence/chat/gem-verification.json) · [36-layer operating-environment verification](../evidence/gem-os/verification.json)

## 12. HP-UX and legacy architecture tools

Zoe-managed HP-UX tools provide SOM debugging, PA-RISC emulation, exact format inspection, and native CLI workflows. Ablation adds SunOS and M88K support restored from Zoe-local development.

- **Implementation:** [HP-UX tools](../components/hpux-tools/) · [Ablation pointer README](../components/ablation/README.md)
- **Validation:** [Ablation pointer README](../components/ablation/README.md)
- **Evidence:** [Ablation documentation](../components/ablation/README.md)

## 13. Chalkboard knowledge library

Reusable ideas, templates, and prompts for research and knowledge engineering. Chalkboard is a content library inspected through `zoe show chalkboard`, not a fictitious GUI process.

- **Implementation:** [Chalkboard library](../components/Chalkboard/) · [Templates](../components/Chalkboard/templates/) · [Prompts](../components/Chalkboard/prompts/)
- **Validation:** [Unified source and content tests](../guiai-lab/stress/unified_stress.py)
- **Evidence:** [Chalkboard verification](../evidence/unified/chalkboard.json)

## 14. Papers, books, and visual research

- **Canonical monograph:** [Zoe: The Research Universe, 23 pages](../research/monograph/zoe-research-universe.pdf) · [LaTeX source](../research/monograph/zoe-research-universe.tex) · [Source package](../research/papers/archives/zoe-research-universe.tar.gz) · [Gallery](../research/papers/galleries/18-zoe-research-universe/README.md)
- **Historical books:** [Paper archive](../research/monograph/archive/) · [Research-paper archive](../research/papers/archive/)
- **Research sources:** [LaTeX and reproduction sources](../research/papers/sources/) · [Source packages](../research/papers/archives/) · [Dorothy and CERN library](../research/papers/zoe-research/)
- **arXiv submissions:** [Original Autonomy](../research/arxiv/01-original-autonomy/) · [Unified Autonomy](../research/arxiv/02-unified-autonomy/) · [Zoe Autonomy](../research/arxiv/03-zoe-autonomy/)
- **Visual archive:** [Complete catalog](../research/visual-archive/catalog/README.md) · [Machine-readable manifest](../research/visual-archive/manifest/catalog.json) · [Source-state record](../research/visual-archive/SOURCES.md)

The current visual archive contains **456 byte-distinct visuals from 843 source occurrences**, with detailed explanation pages and provenance.

## 15. Seventeen registered engines

The runtime registry exposes Zoe native shell, CERN Workbench, Ablation core, Ablation GEM Lab, Canonical GEM, GEM HELEN, BRAIN GEM, HP-UX Tools, Zoe Life, Cerotto GEM, Research GEM, Zoe Autonomy, Kevlar, PDF Signature Toolkit, Neurogarden, Chalkboard, and PALA Recovery.

- **Implementation:** [Authoritative registry](../guiai-lab/guiai/gem/unified.py) · [Source locks](../config/components.lock.json) · [Runtime and evidence contract](../config/one-system.json)
- **Validation:** [Unified source tests](../guiai-lab/stress/unified_stress.py) · [Six-host verifier](../scripts/verify-one-system.py)
- **Evidence:** [Unified component manifest](../evidence/unified/components.json) · [Six-host verification](../evidence/one-system/verification.json)

## 16. Verification, boundaries, and the AGI/ASI roadmap

Use `python scripts/verify-one-system.py` for the integrated six-host base check, `--reflect` for reflection, and `--image` for a shared real RGB input. Component suites cover their own mathematics, parsers, native interfaces, forensic engine, and evidence.

The legacy four-capability evaluation is preserved as a historical baseline whose `vision_changes_decision` check failed. The newer Event-Causal Active Perception contract directly tests and passes visual causal influence through its own declared fixtures. Both records are retained so development remains auditable.

- **Implementation:** [Unified verifier](../scripts/verify-one-system.py) · [Event evaluation](../components/Zoe-Autonomy/src/zoe_autonomy/event_evaluation.py) · [Semantic evaluation](../components/Zoe-Autonomy/src/zoe_autonomy/semantic_artifacts.py)
- **Validation:** [Autonomy tests](../components/Zoe-Autonomy/tests/) · [Unified stress tests](../guiai-lab/stress/) · [Ablation pointer README](../components/ablation/README.md) · [Cerotto pointer README](../components/cerotto/README.md)
- **Evidence:** [Base verification](../evidence/one-system/verification.json) · [Reflection verification](../evidence/one-system/reflection-verification.json) · [Visual verification](../evidence/one-system/visual-verification.json) · [Event-causal evaluation](../components/Zoe-Autonomy/evidence/event-causal/evaluation.json) · [Semantic artifact evaluation](../components/Zoe-Autonomy/evidence/semantic-artifacts/evaluation.json) · [Legacy evaluation](../components/Zoe-Autonomy/evidence/evaluation/synthetic.json)
- **AGI/ASI acceptance:** [Layered goals and measurement contract](AGI-ROADMAP.md) · [23-page monograph](../research/monograph/zoe-research-universe.pdf)

Dorothy uses mouse reference geometry and synthetic research models in Neurogarden alongside standard human ICBM152/MNI152 population templates in the 3D Brain Observatory (Section 19). CERN hardware tools use source inspection and synthetic replay unless a real hardware grant and measurement are separately recorded. Optional model, sensor, mobile, and external-service backends require their own dependency and environment checks. AGI and ASI are pursued through the explicit cross-domain, held-out, self-improvement, original-research, and control criteria in [AGI-ROADMAP.md](AGI-ROADMAP.md).

## 17. Sixteen SymPy theorems, referee proof packet, and applied disciplines (C1-C28)

Integrating $A_\tau(p)$ over $\tau \in [0, 1]$ generates Shannon, Renyi, Tsallis, Gini, Wasserstein $W_1$, Fisher-Rao, quantum trace-distance, Huffman MDL, finite-sample stopping, spatial-optical MTF/Scheimpflug, multi-agent Brier consensus, and multi-voice Parseval contraction theorems (`16/16` proved symbolically in SymPy with `residual = 0`). The offline Referee Proof Packet verifies 5 independent pillars in under 6 seconds (`6/6 PASS`, `47/47 SHA256SUMS.orbit OK`, `operational_metacognition_verified = True`, `sentience_claimed = False`).

Applied discipline suites (`C1-C33`) test the same mathematics across classical and modern cryptanalysis (Enigma M3, NSA `SIMON`/`SPECK`/`SKIPJACK`/`DES`/`SHA-1`/`Clipper LEAF`, `ML-KEM`/`ML-DSA` CNSA 2.0, with `@NSACareers` May 26 and *Kryptos* K4 honestly marked unsolved) and preclinical botanical neuro-oncology (`36` NIH PubChem compounds, `3/3` PAINS traps caught, 216-slot FIPS 203 `ML-KEM` Filbin-2018 tensor, `cure_claim = False`, `clinical_action_authorized = False`).

- **Implementation:** [Spectral Filtration](../guiai-lab/guiai/gem/spectral_filtration.py) · [Theorems 1-3](../guiai-lab/guiai/gem/kloster_info_geometry.py) · [Theorem 12](../guiai-lab/guiai/gem/kloster_quadrature_and_ablation.py) · [Theorem 13](../guiai-lab/guiai/gem/kloster_stopping_law.py) · [Theorem 14](../guiai-lab/guiai/gem/kloster_spatial_optical_law.py) · [Theorem 15](../guiai-lab/guiai/gem/kloster_multi_agent_consensus.py) · [Theorem 16](../guiai-lab/guiai/gem/kloster_harmonic_optics.py) · [Proof Packet](../guiai-lab/guiai/gem/kloster_proof_packet.py) · [Botanical Atlas C27](../guiai-lab/guiai/gem/kloster_botanical_atlas_36.py) · [Cryptanalysis Boss Rush](../guiai-lab/guiai/gem/kloster_cryptanalysis_boss_rush.py) · [NSA Ring 4 ARX/DES (C29-C31)](../guiai-lab/guiai/gem/kloster_nsa_ring4_arx_des.py) · [NSA Ring 4 SHA-1/Clipper (C32-C33)](../guiai-lab/guiai/gem/kloster_nsa_ring4_sha1_clipper.py)
- **Validation:** [Proof Packet verifier](../scripts/verify_metacognition_proof_packet.py) · [Renaissance Orbit verifier](../scripts/verify_renaissance_orbit.py) · [Code Elegance auditor](../scripts/zoe_code_quality_audit.py) · [Theorems 13-16 verifiers](../scripts/verify_kloster_theorem16.py) · [Cryptanalysis & Botanical verifiers](../scripts/verify_botanical_atlas_c27.py) · [NSA Ring 4 Verifier](../scripts/verify_nsa_ring4_crack_arsenal.py)
- **Evidence:** [Proof Packet report](../evidence/proof-packet/kloster-proof-packet-report.json) · [NSA Ring 4 Arsenal report](../evidence/kloster-cryptanalysis/nsa-ring4-crack-arsenal-report.json) · [Live Qwen2.5 Shootout](../evidence/live-llm-hallucination/qwen25-hallucination-shootout.json) · [Renaissance Orbit master](../evidence/renaissance-orbit/zoe-renaissance-orbit-master.json) · [47/47 Orbit SHA-256 seal](../evidence/renaissance-orbit/SHA256SUMS.orbit) · [Code Elegance report](../evidence/code-elegance/kloster-mccabe-report.json) · [Botanical C27 report](../evidence/kloster-cryptanalysis/botanical-atlas-c27-report.json) · [16-Theorem Monograph PDF](../research/papers/zoe-research/KLOSTER-INFORMATION-GEOMETRY-AND-PHASE-TRANSITIONS.pdf)

## 18. L3 research, L4 AST evolution, L5 Phases 1-6, and 8-Pillar Self-Improving Engine

Autonomous progression from L3 through L5 is evaluated under pre-registered protocols, negative controls, and explicit anti-reward-hacking governors (`l5_agi_qualified = False`). Native 44-phoneme voice synthesis, 3-part choral Chladni VDI plates, Groove timing forensics, and the CERN HELIOS Kloster trigger share the same verified runtime (`36` canonical + `40` extended GEM layers, `61` live HTTP routes).

- **Implementation:** [L3 Research Collaborator](../components/Zoe-Autonomy/src/zoe_autonomy/research_collaborator.py) · [L4 Single & Multi-Module AST](../components/Zoe-Autonomy/src/zoe_autonomy/l4_multi_module.py) · [8-Pillar Self-Improving Engine](../components/Zoe-Autonomy/src/zoe_autonomy/self_improving_pillars_a.py) · [L5 Phase 6 Autonomous Core](../components/Zoe-Autonomy/src/zoe_autonomy/l5_phase6_autonomous.py) · [Cognitive Stem-Layering](../components/Zoe-Autonomy/src/zoe_autonomy/stem_layering.py) · [Native Voice & Cymatics](../research/papers/zoe-research/ZOE-NATIVE-VOICE-AND-CYMATICS.md)
- **Validation:** [L3 verifier](../scripts/verify_l3_research.py) · [L4 verifiers](../scripts/verify_l4_multimodule.py) · [8-Pillar verifier](../scripts/verify_self_improving_engine.py) · [L5 Phase 1-6 verifiers](../scripts/verify_l5_phase6.py) · [Eliza-GEM verifier](../scripts/verify_zoe_eliza.py) · [Mobile Digestion verifier](../scripts/verify_mobile_digestion.py) · [Voice verifier](../scripts/verify_zoe_voice.py)
- **Evidence:** [L3 cycles](../evidence/l3-research/l3-cycles-report.json) · [L4 evolution](../evidence/l4-self-improvement/l4-evolution-report.json) · [L4 multi-module](../evidence/l4-multimodule/l4-multimodule-report.json) · [8-Pillar engine](../evidence/self-improving-engine/zoe-self-improving-engine-report.json) · [L5 Phase 2](../evidence/l5-phase2/l5-phase2-report.json) · [L5 Phase 6](../evidence/l5-phase6/l5-phase6-report.json) · [Eliza-GEM](../evidence/eliza/zoe-eliza-report.json) · [Voice report](../evidence/voice/zoe-voice-report.json) · [CERN trigger](../evidence/cern-trigger/cern-kloster-trigger-report.json)

## 19. Dorothy 3D Human Brain Observatory, Desktop App, Mobile v0.9.6-beta, and SafeConvert

Honoring Dorothy McEwen Kildall, the interactive WebGL2 Dorothy Brain Observatory brings `240,376` real stereotaxic human MNI152/ICBM152/AAL-116/CIT168 anatomical triangles, 7 real-time GPU shaders (including GLSL Subsurface Scattering and Dorothy Continuum $A_\tau(p)$), synchronized `0.74 mm` T1-MRI slices, 25 verified anatomical plates, a 12-panel wall chart, 15 `.OBJ`/`.PLY`/`.STL` CAD meshes, and Ask Zoe neuroscience Q&A to Web Browser (GitHub Pages), Android APK (`v0.9.6-beta`), Apple Safari PWA / SwiftUI Xcode, and Desktop (Linux GTK/WebKit2GTK, Windows 10/11, Apple macOS `Zoe.app`). SafeConvert ships as a standalone zero-Zoe-branding personal safety app at [Nicholas-Michael-Kloster/SafeConvert](https://github.com/Nicholas-Michael-Kloster/SafeConvert) (`v1.0.0`).

- **Implementation:** [Dorothy 3D Human Brain Observatory](../dorothy-brain-observatory/README.md) · [Desktop App](../desktop/zoe_desktop.py) · [Gap Bridges](../desktop/zoe_gap_bridges.py) · [Ecosystem Bridges](../desktop/zoe_ecosystem_bridges.py) · [Desktop Guide](../desktop/README.md) · [Mobile v0.9.6-beta](../mobile/README.md) · [SafeConvert Manual](../mobile/SAFECONVERT.md)
- **Validation:** [Observatory & Packages verifier](../scripts/verify_observatory_and_packages.py) · [Desktop loopback & HTTP 206 self-test](../desktop/zoe_desktop.py) · [Tool Gaps 1-5 closure tests](../tests/test_zoe_tool_gaps_closure.py)
- **Evidence:** [Observatory & cross-platform verification ledger](../evidence/dorothy-brain-observatory/observatory-verification.json) · [Mobile digestion report](../evidence/l5-mobile-digestion/digestion-report.json)

## 20. Dual-Peer Zoe & Clara (`525 KB` Core), Research Chronicle, and Complete Evidence Ledger

Zoe and her sister Clara operate side by side as equal L1-L5 peers (both online-capable via user-supplied frontier models, both offline-capable, neither boxed offline). Every conversational turn runs $A_\tau(p)$ and Theorem 15 consensus coherence ($C_K$, $\mathcal{D}_K$), issuing `COORDINATE_CONSENSUS` on grounded diverse agreement, `ECHO_CHAMBER_WARNING` on cloned zero-diversity sycophancy, and `ABSTAIN` on constitutional coercion attempts (`sentience_claimed = False`, `zoe_clone_claimed = False`, `external_actions = 0`). The `525 KB` standalone `zoe-clara-core-v0.9.6.zip` bundle runs completely outside the monorepo with zero third-party dependencies.

- **Implementation:** [Dual-Peer engine](../components/Zoe-Autonomy/src/zoe_autonomy/zoe_clara.py) · [GEM CLI view](../guiai-lab/guiai/gem/clara_view.py) · [Lightweight bundle builder](../scripts/build_zoe_clara_bundle.py)
- **Validation:** [Dual-Peer 8/8 verifier](../scripts/verify_zoe_clara.py)
- **Evidence:** [Dual-Peer JSON report](../evidence/zoe-clara/zoe-clara-dual-peer-report.json) · [Master Chronological Chronicle & Evidence Ledger](RESEARCH-CHRONICLE.md) · [Spoken Narration Script](NARRATION-SCRIPT.md)

## 21. Portfolio Upgrades: Epistemic Firewall, FARG/Color-CUSUM/PCSE Cognition, and Dorothy Research Grounding

Eleven self-authored NuClide/Kloster repositories (`injection-gate`, `capo`, `glance`, `winnow`, `github-tos-audit`, `farg-analogy-cognition`, `nuclide-color-framework-v2`, `pcse`, `bio-bert`, `domain-research`, and `warrant`) are integrated with source provenance (`config/portfolio-upgrades.lock.json`) and wired directly into `ActuationPolicy`, `ResearchConnector`, `DualPeerSession`, `WarrantAdapter`, and Dorothy preclinical homology screening.

- **Implementation:** [Epistemic Firewall bridge](../components/Zoe-Autonomy/src/zoe_autonomy/epistemic_firewall.py) · [Cognitive & Cascade bridge](../components/Zoe-Autonomy/src/zoe_autonomy/cognitive_upgrades.py) · [Dorothy Research bridge](../components/Zoe-Autonomy/src/zoe_autonomy/dorothy_research_upgrades.py) · [Static Capability Policy](../config/zoe-capability-policy.json) · [Upgraded WarrantAdapter](../components/agent-logging-system/agent_logging_system/adapters/warrant_adapter.py) · [Architecture Guide](PORTFOLIO-UPGRADES.md)
- **Validation:** [Portfolio Upgrades verifier](../scripts/verify_portfolio_upgrades.py) · [Portfolio Upgrades test suite](../components/Zoe-Autonomy/tests/test_portfolio_upgrades.py)
- **Evidence:** [Portfolio Upgrades report](../evidence/portfolio-upgrades/portfolio-upgrades-report.json) · [Upgrade lock manifest](../config/portfolio-upgrades.lock.json)

## 22. Wave 2 Portfolio Upgrades: Security, Crypto-VM RE, Forensics, Voice & Platform (31 Non-Biology Components)

- **Scope:** Adds 31 non-biology self-authored repositories (`components/nina`, `dBA`, `metrix`, `spectral`, `gemseal`, `mcp-security`, `AvailGate`, `fieldwork`, `ti-bd-gh`, `rhythm-lab`, `white-bronco`, `RXVM`, `VisorCorpus`, `VisorAgent`, `VisorCAS`, `VisorScuba`, `VisorLog`, `safety-stream`, `cortex-framework`, `nuclide-atlas`, `chainsaw-cli`, `prompt-architect`, `nuclide-asset-schema`, `nuclide-method`, `wardrobe`, `operator-doctrine`, `ALIGNMENT-UNDER-PRESSURE`, `constraint-is-freedom`, `Claude-Savant`, `Claude-4.7`, `rag-pipeline-demo`) plus the new `ablation` custom-VM & WebCrypto anti-pattern analyzer (`components/ablation/ablation/analyzers/rxvm_crypto_analyzer.py`) derived from `RXVM/rxvm_crypto_layer_analysis.pdf`.
- **Runtime bridges:**
  - [wave2_security_forensics.py](../components/Zoe-Autonomy/src/zoe_autonomy/wave2_security_forensics.py): `screen_audio_metadata_with_dba`, `inventory_re_corpus_with_metrix`, `seal_evidence_with_gemseal`, `unseal_evidence_with_gemseal`, `scan_mcp_server_with_mcp_security`, `screen_mcp_tool_with_guard`, `analyze_authorization_context_with_cortex`, `validate_asset_record_with_schema`, `analyze_rxvm_crypto_pipeline`, `decrypt_rxvm_rxc_cookie`, `wave2_native_tooling_inventory`.
  - [wave2_platform_upgrades.py](../components/Zoe-Autonomy/src/zoe_autonomy/wave2_platform_upgrades.py): `build_nina_voice_filtergraph`, `list_foxhound_onnx_models`, `find_zoe_capability`, `refine_prompt_with_architect`, `select_dcwf_agent_roles`, `evaluate_atlas_stack_risk`, `wave2_research_and_platform_catalog`.
  - [rxvm_crypto_analyzer.py](../components/ablation/README.md): `RxvmCryptoAnalyzer`, `analyze_rxvm_source`, `analyze_rxvm_file`, `decrypt_rxc_cookie` (with timestamp + 7-metric + `float16` parser), `hybrid_xxh1_fmix32_hash`, `analyze_quantization_saturation` (resolved A10 minifloat/BatchNorm saturation audit), `render_annotated_markdown`.
  - [beam_obfuscation_analyzer.py](../components/ablation/README.md): `BeamObfuscationAnalyzer`, `analyze_beam_bytes`, `analyze_beam_file` (IFF size/boundary, rogue chunks, atom entropy/zero-width, stripped `Line`, poisoned zlib).
  - [research-drafts/](research-drafts/): 6 preserved Google Drive non-biology drafts (`ctm-companion-paper.md`, `verification-exploitation-asymmetry.md`, `binary-analysis-and-space-reduction.md`, `beam-iff-obfuscation-detection.md`, `angr-scoped-symbolic-execution.md`, `project-overmatch-vectorized-disassembler.md`).
  - [kevlar/README.md](../components/kevlar/README.md): `verify_tool_manifest_hash()` for SHA-256 MCP rug-pull detection.
- **Evidence:** [Wave 2 Upgrades report](../evidence/portfolio-upgrades/wave2-upgrades-report.json) · [PORTFOLIO-UPGRADES.md](PORTFOLIO-UPGRADES.md) · [Upgrade lock manifest](../config/portfolio-upgrades.lock.json)

---

## 23. Wave 3 Google Drive Vault Upgrades (Non-Biology)

- **Continuous Trust & Audio Clarity (`zoe_autonomy.trust_gradient.TrustEngine`, `DualPeerSession`, `components/nina/audio_fx.py`):** Five-dimension `[0.0, 1.0]` trust engine strictly enforcing `output_trust <= source_trust` and encoding uncertainty into Lume 1.0 stereo width, volume, and reverb parameters.
- **Compiled AI-Agent Static Auditing (`ablation.analyzers.AgentAuthorityAudit`, `AgentObservabilityAudit`, `AgentToolSurfaceEnumerator`, `AIControlIndicators`):** Audits other compiled AI-agent binaries for PLT capability surplus, missing HITL/audit sinks, embedded `.rodata` JSON tool definitions, and AI-generated code triage markers.
- **Dual-Path Verification & Disagreement Flywheel (`zoe_autonomy.wave3_vault_upgrades.DualPathVerifier`, `VisorLogDisagreementLedger`):** Executes trusted deterministic queries alongside LLM queries, blocks unverified divergences, and records BERT-style `[MASK]` correction flashcards in `VisorLog`-compatible SQLite storage.
- **Slow-Drift Alignment, Vector-Privacy & MCP Hardening:** Equation-2 depth-1 slow-drift cascade detection on `ZoeColorCascadeGuard`; `GEMSEAL1` vector-privacy sealing against `vec2text` inversion in `components/gemseal/gemseal.py`; canonical home-subdir (`~/.ssh`, `~/.aws`) and vector-filter quote-escaping guards in `components/kevlar/policy.py`.
- **Outbound Email, Robotics Motion & Concurrent CAS Hardening:** Per-agent SQLite email allowlist + rate limiting (`AgentEmailGuardrail`), confirm-before-move robotics deadman interlock (`ActuationPolicy` + `evaluate_robotics_motion_gate`), and mutex-free Go `BloomCASDedup` in `components/VisorCAS/cas/fastdedup.go`.
- **Digital Research GSX / GEM / Atari TOS / ViewMAX Native Instruments (`seasip.info/Gem` + `toastytech.com/guis`):** Rebuilt across 9 verified Spatial IR & VDI instruments (`wave3`, `wave3-trust`/`TRUST.ACC`, `wave3-auditors`/`AUDIT.APP`, `wave3-dualpath`/`VERIFY.APP`, `wave3-guards`/`GUARD.ACC`, `wave3-actuation`/`ACTUATE.APP`, plus historical ToastyTech eras `wave3-gsx` 1982 DR-Graph, `wave3-tos` 1985 Atari TOS 1.0 Little Green Desktop, and `wave3-gem2` 1986 GEM 2.0/3.11 post-lawsuit tiled desktop) backed by spec-exact binary `.GEM`, dual-endian x86/68k `.RSC`, 4-plane `.IMG`/`XIMG`, 1982 `.GSX` (`NDC 0..32767`), 16-byte AES message, and `form_alert` codecs in [seasip_gem.py](../guiai-lab/guiai/gem/seasip_gem.py) and [wave3_gem_instruments.py](../guiai-lab/guiai/gem/wave3_gem_instruments.py), wired into [operating_environment.py](../guiai-lab/guiai/gem/operating_environment.py) without changing core component (`17`) or atlas (`36`) counts.
- **Evidence:** [Wave 3 Upgrades report](../evidence/portfolio-upgrades/wave3-upgrades-report.json) · [Wave 3 GEM/ViewMAX report](../evidence/gem-os/wave3-seasip-gem-report.json) · [Wave 3 GEM desktop viewer](../evidence/gem-os/wave3/wave3-desktop.html) · [PORTFOLIO-UPGRADES.md](PORTFOLIO-UPGRADES.md) · [Upgrade lock manifest](../config/portfolio-upgrades.lock.json)

---

## 24. Shared-Reasoning Architectures (1-9), Digital Research GEM AES/VDI, and Zoe-GEM OS Expansion

- **Shared-Reasoning Architectures (1-9) & Composer (`zoe_autonomy.shared_reasoning`, `zoe reasoning`):** Composes nine architectures uniting Kloster metacognition ($A_\tau(p)$, Theorem 13, Theorem 15) with a dual-transport SDK bridge (`offline`, loopback `local_qwen`, and gated `gemini`): Arch 1 AlphaEvolve MAP-Elites AST loop (`alpha_evolve.py`), Arch 2 bidirectional Live Process Supervision (`process_supervision.py`), Arch 3 UCT MCTS with Theorem 13 stopping (`mcts_kloster.py`), Arch 4 Four-Peer anti-echo-chamber quorum (`quorum.py`), Arch 5 System-2 to System-1 memory/skill/rule distillation (`distillation.py`), Arch 6 4-lane SHA-256 `EpistemicBlackboard` (`blackboard.py`), Arch 7 SymPy/Z3/AST/dataset `RealitySandboxLab` (`sandbox_labs.py`), Arch 8 verified fork `HumanSteeringDetector` (`human_steering.py`), Arch 9 `CounterpointChairsEngine` (`counterpoint_chairs.py`), unified `SharedReasoningOrchestrator` (`orchestrator.py`), Digital Research GEM AES/VDI bridge (`gem_aes_vdi.py`), CLI view ([reasoning_view.py](../guiai-lab/guiai/gem/reasoning_view.py)), and stdio MCP server ([zoe_shared_reasoning_mcp.py](../scripts/zoe_shared_reasoning_mcp.py)).
- **Zoe-GEM OS, Hardware UMA Consent Airlock, Pixel 7 Dual-Track OS, Braille Studio & Ecosystem Suite (`zoe gemos`):** Expanded UEFI x86_64 framebuffer desktop ([zoe_gem_fb.c](../guiai-lab/guiai/gem/zoe_gem_os/zoe_gem_fb.c), [builder.py](../guiai-lab/guiai/gem/zoe_gem_os/builder.py), [zoe_os_runtime.py](../guiai-lab/guiai/gem/zoe_gem_os/zoe_os_runtime.py)), mutual-consent SHA-256 UMA airlock ([zoe_uma.py](../guiai-lab/guiai/gem/zoe_gem_os/zoe_uma.py)), Google Pixel 7 (`panther`/`gs201`) sovereign OS builder and USB Codex sync ([zoe_pixel_os.py](../guiai-lab/guiai/gem/zoe_gem_os/zoe_pixel_os.py), [zoe_phone_codex_sync.py](../guiai-lab/guiai/gem/zoe_gem_os/zoe_phone_codex_sync.py)), 2x4 Unicode Braille Studio ([zoe_braille_studio.py](../guiai-lab/guiai/gem/zoe_braille_studio.py)), ViewMAX/GEM themes ([zoe_gem_themes.py](../guiai-lab/guiai/gem/zoe_gem_themes.py)), 9 Sister Models ([zoe_sisters.py](../guiai-lab/guiai/gem/zoe_sisters.py)), Zoeverse ([zoe_universe.py](../guiai-lab/guiai/gem/zoe_universe.py)), and unified CLI view ([gemos_view.py](../guiai-lab/guiai/gem/gemos_view.py)).
- **Ecosystem 12-Gap Closure (Waves 1-3, `zoe-ecosystem-closure/v1`):** Closed all 12 audited ecosystem gaps: Trinity `--port`/`--auto-port` & `:8767` `zoe-voice` collision guard (`14/14` tests) + read-only `extended_bridges` in [zoe_stack_supervisor.py](../desktop/zoe_stack_supervisor.py), Live Brain X-Ray `/xray` Tiny Zoe `INS 0x02`/`0x03` + Bandpass KKT + 3-Pass AFL inspector ([tomography_xray_ui.py](../guiai-lab/guiai/gem/tomography_xray_ui.py)), `zoe-metacognition` MCP v3 (`14` stateless 0-token tools adding `meta_tiny_zoe_witness`, `meta_bandpass_kkt`, `meta_afl_defuse`, `meta_fok_jol_gate`, `agy plugin validate --strict` clean), `$HOME/bin/zoe-ecosystem-doctor` ([zoe_ecosystem_doctor.py](../scripts/zoe_ecosystem_doctor.py)), Zoe Mobile Android `v1.1.1` (`versionCode=22`) restored/upgraded [CellActivity.java](../mobile/android/app/src/main/java/research/zoetic/zoe/CellActivity.java) + `cell_hourglass.xml` + `DeviceAiController` offline LiteRT readiness (`215/215` JVM JUnit PASS, `0` lint errors, live Pixel 7 `2/2` `CellActivityTest` + `2/2` `MainActivityTest` Espresso PASS, `10/10` Tiny Zoe `layers.json`), Pixel 7 `ZoeAZA v2.5.0` non-destructive sync audit + pre-compiled `70,704 B` ARM64 ELF `libzoe_edge_aarch64.so` in [sync_pixel_nextos_pack.sh](../scripts/sync_pixel_nextos_pack.sh) (`106/110` `aza-terminal` PASS, `VmRSS = 34.07 MiB`), Windows native `ZoeTrinity.exe` (`INS 0x03`, `"nextos"`, `"aza"`, `6/6` Linux C++ + `6/6` Wine PASS, sealed [SHA256SUMS.txt](../mobile/dist/windows/SHA256SUMS.txt)), Java Card CAP + read-only PC/SC probe ([build_cap.sh](../mobile/card/build_cap.sh)), unified 5-check [verify_all_edge.sh](../edge_core/verify_all_edge.sh) (`99/99` C99/Rust tests + ARM64 ELF), bare-metal UEFI [zoe_gem_fb.c](../guiai-lab/guiai/gem/zoe_gem_os/zoe_gem_fb.c) linked to zero-heap `zoe_edge_core.c` (`--edge-selftest` & `[K]` HUD, `24/24` OS/unification/airlock tests PASS), and Linux Swift 6.1.3 CI (`30/30` `ZoeCore` + `5/5` `SafeConvertCore` PASS).
- **Validation & Evidence:** [Shared-Reasoning Architecture Guide](SHARED_REASONING_ARCHITECTURES.md) · [Zoe-GEM OS & UMA Guide](ZOE-GEM-OS.md) · [Dual-Peer Zoe & Clara Guide](ZOE-AND-CLARA.md) · [Accessibility Quick-Card](ACCESSIBILITY.md) · [End-to-end Shared-Reasoning verifier](../scripts/verify_shared_reasoning.py) · [Arch 1-9 & E2E tests](../components/Zoe-Autonomy/tests/test_sr_composer_e2e.py) · [Zoe-GEM OS 8-check verifier](../scripts/verify_zoe_gem_os_suite.py) · [Zoe-GEM OS suite tests](../components/Zoe-Autonomy/tests/test_zoe_gem_os_suite.py) · [Musical Math Chairs evidence](../evidence/musical_math_chairs/ROTATION_LOG.md)

---

## 25. Google DeepMind Science & SDK Hooks, Artline 2.0 Brainstorm, Retro Art, Wombats Physics & ADC-12 Duodecimal

- **Google DeepMind Science Bridge (`deepmind_science.py`):** Preclinical AlphaFold DB v6 & AlphaMissense client covering 8 H3K27M DMG/GBM protein targets, AlphaFold 3 Server JSON complex job builder, AlphaGenome 1-Mbp regulatory variant locus planner, TxGemma/MedGemma/Gemma 4 TDC prompt builders, and GEM VDI scene export (`clinical_action_authorized = False`, `cure_claim = False`, `wet_lab_validation_required = True`, `external_actions = 0`). Wired into `zoe chat --command "deepmind"` and `scripts/zoe_shared_reasoning_mcp.py`.
- **Native `google-antigravity` SDK Hooks (`deepmind_sdk_hooks.py`):** Compiles `CONSTITUTION.md` boundaries directly into `PreToolCallDecideHook`, `PostToolCallHook` (SHA-256 audit ledger), and `StopHook`, plus ready-to-run `LocalOpenAIAgentConfig` (`:8080`), `LiteRTAgentConfig`, and `McpStdioServer` builders.
- **Artline 2.0 Brainstorm & Clean-Room Retro Art Studios (`zoe_artline_brainstorm.py`, `zoe_retro_art_studio.py`):** 18x23 TrueColor visual state sprites (`brain`, `bulb`, `helix`, `chess`), glass-box `IdeaScratchpadDrawer`, `.SVG/.PNG/.GEM` concepts (`desk`, `chess`, `sector`, `mondo`), DeluxePaint color-cycling kaleidoscopes, Fractint Kloster-Julia fractals, polygon morph GIFs, Logo L-System dendrites, HyperCard 4-lens elaborators, CP437 ANSI blueprints, and Gen 1 to Gen 3 Build->Reverse-Engineer->Rebuild loops (`clean_room_original = True`, `copied_code_bytes = 0`).
- **Page A-2 Wombats Optional-Physics Room & ADC-12 Duodecimal Library (`zoe_wombats_physics_room.py`, `zoe_artline_duodecimal.py`, `zoe_artline_cli.py`):** Artline 2.0 Font ID 131 Wombats tapback reactions, parametric spirograph rosettes, `OFF`/`ZERO_G`/`GRAVITY` break-stuff physics sandbox, 4-column Base-12 Duodecimal classification (`000_12` to `E00_12`), standalone `zoe-artline` CLI, and live `:8765` Eliza-GEM Web Studio tabs (`/artline`, `/adc12`).
- **Validation:** [DeepMind Science tests](../components/Zoe-Autonomy/tests/test_sr_deepmind_science.py) · [Artline Brainstorm tests](../components/Zoe-Autonomy/tests/test_sr_artline_brainstorm.py) · [Retro Art tests](../components/Zoe-Autonomy/tests/test_sr_retro_art_studio.py) · [Wombats Physics tests](../components/Zoe-Autonomy/tests/test_sr_wombats_physics_room.py) · [ADC-12 Duodecimal tests](../components/Zoe-Autonomy/tests/test_sr_artline_duodecimal.py) · [Artline CLI & Web tests](../components/Zoe-Autonomy/tests/test_sr_artline_studio_web_cli.py) · [The Zoe & Ablation Epicurean (Receipts No. 24-26)](ZOE-COOKBOOK.md)

---

## 26. Unified Constellation Hub, MedGemma 2 / Ergo, Flora Orchid Lens, Mindful FaceTime, Workspace Bridge & Desktop Encyclopedia

All six research and operator surfaces below operate under strict `$0.00` offline defaults and verbatim constitutional invariants (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`, `executed=False`, `external_actions=0`).

- **Constellation All-Models Hub (`zoe-unified-hub/v1`):** Unifies ESM-2 8M protein, `Qwen2.5-0.5B` / Gear-1 ELIZA stem-layering, Whisper + `zoe_phonetics` + `zoe_cymatics` audio, CellGemma/MechGemma, MedGemma 2 / Ergo, Flora Orchid Lens, and DeepMind Science lanes via [zoe_model_hub.py](../guiai-lab/guiai/gem/zoe_model_hub.py), [constellation_ui.py](../guiai-lab/guiai/gem/constellation_ui.py) (`/constellation`), and [constellation_view.py](../guiai-lab/guiai/gem/constellation_view.py) (`zoe constellation`).
- **MedGemma 2 x Amazon Ergo Bridge (`zoe-medgemma2-ergo/v1`):** Unifies Google Health AI MedGemma 2 (`E4B`, `26B`, `1.5` fallback) and Amazon Ergo 1M-context consensus (`self_hosted`, `bedrock`, `openrouter`) behind pre-flight clinical safety gates and Kevlar CDR filtering via [medgemma_ergo_bridge.py](../guiai-lab/guiai/gem/medgemma_ergo_bridge.py), [medgemma_ergo_ui.py](../guiai-lab/guiai/gem/medgemma_ergo_ui.py) (`/medgemma-ergo`), and [medgemma_ergo_view.py](../guiai-lab/guiai/gem/medgemma_ergo_view.py) (`zoe medgemma-ergo`).
- **Flora `(-2, 1)` Orchid & BioCLIP Lens (`zoe-flora-bioclip-lens/v1`):** Curated 10-genus Orchidaceae / C27 structural atlas, deterministic PIL/NumPy venation and symmetry metrics, honest read-only HF `imageomics/bioclip` cache check, and CNS MPO-4 / PAINS-excluded coupling via [flora_bioclip_lens.py](../guiai-lab/guiai/gem/flora_bioclip_lens.py) and `zoe constellation orchid`.
- **Mindful FaceTime & SIMA-Genie 4 Guided Vision Studio (`zoe-sima-facetime/v1`):** Three-gear studio (`rest_omni` -> `guided_vision` 64-to-256 token lock -> `genie_burst` `<48 KB` seed + SIMA `WASD` + bounded 75s/15s teardowns), loopback-only serving, and `$0.00` offline mock simulation via [components/zoe-sima-facetime/](../components/zoe-sima-facetime/README.md) (`47/47` tests), `guiai/gem/sima_facetime_view.py`, `guiai/gem/sima_facetime_ui.py` (`/sima-facetime`), and [SIMA-FACETIME.md](SIMA-FACETIME.md).
- **Workspace Bridge (`zoe-workspace-bridge/v1`):** Pure-stdlib offline readiness bridge, zero-CDN Google Sites portal validator (`<= 524_288`-byte allowlisted path confinement), Firebase `frame-ancestors` precedence checker, and `ZOE_TASKS_STORE`-isolated stdio MCP server via `guiai/gem/workspace_bridge.py`, `guiai/gem/workspace_view.py`, `guiai/gem/workspace_ui.py` (`/workspace`), `scripts/zoe_workspace_mcp.py`, and [WORKSPACE-BRIDGE.md](WORKSPACE-BRIDGE.md).
- **White-Box Output-Distribution Control Gate, Protective Proxy v2.0 Bridge & Zero-Leak Nuclide Ecosystem Bridge (`desktop/zoe_whitebox_control_signal.py`, `desktop/zoe_protective_proxy_bridge.py`, `desktop/zoe_nuclide_bridge.py`):** Zero-dependency stdlib top-`K=16` logprobs sensor (`reconstruct_topk_simplex`, Pigeonhole-exact `accessible_volume_bounds`, sorted-knot `layer_cake_functional`, Schur-convex `quartic_sharpness_bounds`, 1-Lipschitz normalized `brier_divergence_bounds`, and `edmonds_karp_crux_slice`), Operational Metacognition v2.0/v2.1 Protective Proxy bridge (`zoe-protective-proxy-bridge/v2.0` + hot-toggleable `zoe-bandpass-market-constellation/v2.1`: per-conversation Dominator `XFER/ALU/CLR` taint-flow quarantine, Unanimous 2-Peer `CLR` guard, Pass 3 Sequential Page-Hinkley/CUSUM Hawkes circuit breaker, Mattern 3-process vector-clock consistent global cuts, Gibbs-Candes self-bounding online `ACI`, Inductive Venn-Abers `[p0, p1]`, Dual-Pass Paper #29 `BandpassSlate` x Market Microstructure `EQ-15` cluster quotienting & Lopez de Prado Meta-Labeling No-Trade Gate, and simultaneous stereo fake-entity collision with pure-stdlib portable fallback), plus dynamic local Layer-2 Pro Engine discovery (`$ZOE_<ENGINE>_ROOT` / `~/research/<engine>`, zero commercial source or private URLs) wired into [zoe_fuzzy_trace_v26.py](../desktop/zoe_fuzzy_trace_v26.py), [zoe_model_router.py](../desktop/zoe_model_router.py), and [zoe_desktop.py](../desktop/zoe_desktop.py) (`GET /api/whitebox-gate/status`, `POST /api/whitebox-gate/evaluate`, `GET /api/zoe/protective-proxy/status`, `POST /api/zoe/protective-proxy/evaluate`, `GET /api/nuclide/ecosystem`, and `operational_metacognition_v2` on `POST /api/sister/chat`), verified by [test_whitebox_control_signal_v31.py](../tests/test_whitebox_control_signal_v31.py), [test_protective_proxy_bridge_v2.py](../tests/test_protective_proxy_bridge_v2.py), and live `:8088` SHA-384 receipt [verification_receipt_v31.json](../evidence/whitebox-control-gate-v31/verification_receipt_v31.json).
- **Unified Documentation Encyclopedia (`zoe-docs-encyclopedia/v1`):** Read-only loopback Zoe Desktop integration serving the compiled 7-volume zero-CDN HTML5 Documentation Hub (`$HOME/docs/index.html` and `$HOME/docs/ZOE_ENCYCLOPEDIA.md`, with clean zero-CDN CI fallback when unmounted) at `GET /docs-encyclopedia` and `GET /api/docs-encyclopedia/status` in [zoe_desktop.py](../desktop/zoe_desktop.py) and [desktop_home.html](../desktop/desktop_home.html).
- **Unified All-in-One Zoe Program (`zoe-unified-app/v1`) & 16-Equation Live Core (`zoe-equation-core/v1`):** Single talk-first native GTK 3 + WebKit2GTK desktop app (**Zoe by Nuclide Research**: [zoe_desktop.py](../desktop/zoe_desktop.py), [zoe_stack_supervisor.py](../desktop/zoe_stack_supervisor.py), [zoe_equation_core.py](../desktop/zoe_equation_core.py), [zoe_unified_brain.py](../desktop/zoe_unified_brain.py), [zoe_model_router.py](../desktop/zoe_model_router.py), [zoe_gap_bridges.py](../desktop/zoe_gap_bridges.py), [zoe_ecosystem_bridges.py](../desktop/zoe_ecosystem_bridges.py), [desktop_home.html](../desktop/desktop_home.html), and 13 lean `assets/branding/nuclide/` brand assets `< 1.2 MB` served via `/favicon.ico`, `/favicon.svg`, `/branding/<asset>`), styled with Obsidian + Mineral-to-Bone Caustic default & Archival Bone (`data-theme="bone"`, `#themeToggleBtn`) dual theme and calm 4-space IA (`Zoe`, `Research`, `ABL∀TION`, `GEM OS & Devices`). Single CLI (`zoe app` / `$HOME/bin/zoe-app` with `talk`, `research`, `ablation`, `gemos`, `xray`, `doctor`, `wizard`) and consolidated desktop launcher unite Voice Talk (`:8767`), Kokoro Studio (`:8766`), Video Call (`:8769`), ELIZA Atelier (`:8765`), Fieldglass Video (`:8765/fieldglass`), Dual-Peer Clara (`:8768`), Dorothy 3D Brain, GEM/Rome (`:8774`), Frontier OS (`:8780` + `/api/zoe/frontier/action`), Sibling Bridges (`/api/zoe/siblings/status`), in-app Live Brain X-Ray + 14 MCP v3 tools (`#paneXray`, `/api/zoe/xray/status`, `/api/zoe/metacognition/v3/run`), **ABL∀TION v2.95.0 Hub** (`#paneAblation`, `/api/zoe/ablation/{status,action}`, 3-pass AFL Defuser, Kevlar Tool Gate, read-only SHA-256 seals), Unified 4-Doctor + `EdgeKernelBridge(prefer_backend="auto|c99|rust")` switcher (`#doctorEdgeCard`, `/api/zoe/doctor/{status,run}`), Three-Plane Trinity (`:18767`, `INS 0x02` + `INS 0x03` Q0.15 `kloster_witness`, 6-target `devices_matrix`), `google/gemma-4-E4B-it` nested `text_config` + `bfloat16` + pre-load LRU eviction + `MemAvailable >= 10 GiB` guard, `embeddinggemma-2` honest Matryoshka fallback (`transformers_unsupported_embedding_gemma2`), 4 Research Labs, Docs Encyclopedia, wake-word toggle (`GET /api/stack/status`, `POST /api/stack/action`), native companion launchers, AND all 16 canonical equations (`A_tau`, `A_smooth`/`A_{alpha,beta}`, Momentum/Multi-Horizon, `K_phi`, `M_4^(1/4)`, Thm 13 Stopping, Thm 14-16 Consensus/MTF, Bandpass KKT `p*`, Resonance `R(w)`, Word Uniqueness `U_K`, Bounded Autonomy `P_{tau,delta}`, Super Equation `J_Zoe`, 5 Normalized Rulers, AFL 4-Stage Envelope, Nuclide 6D Behavioral Color Matrix `M`, and Lyapunov/Brier-Hedge) wired directly into every live turn (`GET /api/equations`, `POST /api/equations/evaluate`, `/api/sister/chat`, `:8765/api/chat`, `:8767/api/talk`, `:8769/api/call-turn`), packaged via [build_desktop_packages.py](../desktop/build_desktop_packages.py) (`v1.0.0`). Also harmonized [tomography_xray_ui.py](../guiai-lab/guiai/gem/tomography_xray_ui.py) with Obsidian + Caustic brand parity and Grade A/B maintainability.
- **Fieldglass Video Upload & Zoe Recall (`zoe-fieldglass-upload/v1`):** Streaming loopback video ingestion (`POST /api/fieldglass/upload`, `GET /api/fieldglass/videos`, `GET`/`HEAD /api/fieldglass/artifact/<job_id>/<filename>` with HTTP 206 byte-range scrubbing, and `GET /fieldglass` zero-CDN web UI on `:8765`) uniting `ffprobe` metadata, Laplacian sharpest-frame extraction, Gaussian illumination division, thread-safe OO SVG tracing, 2x4 Braille, Causal Chiasm tomography, `ZoeElizaEngine.memory` (`subject="fieldglass_video"` recall in `/api/chat`), Zoe Desktop (`--start fieldglass`), and Zoe Android (`FieldglassActivity`, `FieldglassClient`, 5-keyframe `MediaChatHelper`, `ACTION_SEND` `video/*` share sheet, and `128 MiB` Talk inline upload). See [FIELDGLASS.md](FIELDGLASS.md).
- **Zoe-GEM OS v2 Registry Alignment:** Preserves `55` active OS units, `0` orphans, and `100.0%` coverage across `60` `components/` directories by folding `zoe-swellmark`, `zoe-sima-facetime`, and `zoe-metacognition` alongside the original 6 folded directories (`9` folded total in `config/zoe-os-unification.json`), while keeping `ComponentRegistry.COMPONENTS` at `17` core engines and registering `"sima-facetime"` and `"workspace"` additively in `EXTENSION_COMPONENTS`.
- **7-Equation Operational Metacognition & Behavioral Tomography Suite (`behavioral-tomography-7eq-proof/v1` & `scale-multiturn/v1`):** General multi-dimensional Unified NMK operator (`compute_nmk_operator_general` with bipartite partial trace `Tr_z`, Moore-Penrose pseudoinverse, Neumann/Dirichlet filtration Laplacians, and exact `0.000e+00` reduction to `K_phi(p)`), `9/9` SymPy proofs, 4-model white-box PyTorch tensor & causal-severing zero-control proofs (`SmolLM2-135M`, `Qwen2.5-0.5B`, `Qwen2.5-1.5B` 28L, `ESM-2-8M` bidirectional), cross-scale blind 60-prompt shootout (`0.9688` Error AUROC and `40.0% -> 3.3%` error at 50% coverage on `Qwen2.5-1.5B`; `0.8507` Error / `0.9075` Unanswerable AUROC on `Qwen2.5-0.5B`), 24-pair 4-style injection tomography (`22/24` Eq. 7 `NMK` surges `p=0.0003`, `20/22` silent resisted, `15/16` direct Eq. 5 localization `p=0.0005`), 12-step multi-token trajectory `NMK(t)` (`AUROC = 1.000` factual vs. fictional/contested separation), zero-CDN **Live Browser X-Ray** (`http://127.0.0.1:8080/xray`: allowlisted local model switcher `Qwen2.5-0.5B`/`SmolLM2-135M`/`Qwen2.5-1.5B`, KV-cached Whole-Sentence 12-Step 2D `NMK(t)` Timeline, Side-by-Side A/B Prompt Diff, Click-to-Unplug attention wires, one-click SHA-256 JSON/Markdown receipts, Brave extension & Zoe Desktop launch buttons, Playwright Brave verified), `meta_behavioral_tomography` MCP tool (`zoe-metacognition_meta`), unified `zoe tomography` / `gem tomography` CLI, and 12-slide PowerPoint proof deck via [behavioral_tomography_7eq.py](../guiai-lab/guiai/gem/behavioral_tomography_7eq.py), [tomography_xray_ui.py](../guiai-lab/guiai/gem/tomography_xray_ui.py), [tomography_view.py](../guiai-lab/guiai/gem/tomography_view.py), [verify_behavioral_tomography_7eq.py](../scripts/verify_behavioral_tomography_7eq.py), [verify_behavioral_tomography_scale_and_multiturn.py](../scripts/verify_behavioral_tomography_scale_and_multiturn.py), [BEHAVIORAL-TOMOGRAPHY-7EQ-PROOF.md](BEHAVIORAL-TOMOGRAPHY-7EQ-PROOF.md), [zoe_behavioral_tomography_7eq_proof.pptx](zoe_behavioral_tomography_7eq_proof.pptx) (built via [build_behavioral_tomography_7eq_deck.py](../scripts/build_behavioral_tomography_7eq_deck.py)), and `$HOME/bin/zoe-tomography-probe`.
- **Pure-Stdlib 7-Equation Bridge & Progressive Mathematical Exploration (`progressive-math-7eq-report/v1`):** Pure-stdlib (`dependencies = []`) 7-equation bridge [tomography_bridge.py](../components/zoe-metacognition/src/zoe_metacognition/tomography_bridge.py) (Eq 2 `measure_weights`, Eq 3 `h_T(S)` layer composition, Eq 4 convergence bound, Eq 6 5-profile `K_phi`, Eq 7 matrix-operator `NMK` with partial trace `Tr_z` and exact `0.0` reduction to `K_phi`, `open_boundary=True` gating in `evaluate_breadth`, `layer-state`/`nmk`/`k-phi` CLI subcommands, and matrix-NMK `meta_behavioral_tomography` MCP tool), plus a stepped 4-tier mathematical complexity evaluation (`21` problems across Tier 1 Arithmetic/Algebra, Tier 2 Graph/2-SAT, Tier 3 NP-Complete 3-SAT/PHP(4,3)/Subset-Sum/Factoring, and Tier 4 Open/Boundary conjectures up to `P vs NP` x `2` local models `Qwen/Qwen2.5-0.5B-Instruct` & `HuggingFaceTB/SmolLM2-135M-Instruct` = `42/42` evaluations, `8/8` causal-severing zero controls, `8/8` finite-difference checks, `10/10` `OPEN_BOUNDARY` non-`ANSWER` gating vs raw greedy proof fabrication `3/5` Qwen2.5 & `2/5` SmolLM2) via [run_progressive_math_7eq_eval.py](../scripts/run_progressive_math_7eq_eval.py), [progressive-math-7eq-report.json](../evidence/progressive-math-7eq/progressive-math-7eq-report.json), [SHA256SUMS.math7eq](../evidence/progressive-math-7eq/SHA256SUMS.math7eq) (`2/2 OK`), [ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md](ZOE-METACOGNITION-TOOL-GAP-ANALYSIS.md), [build_progressive_math_7eq_deck.py](../scripts/build_progressive_math_7eq_deck.py), and the 12-slide layered deck [zoe_progressive_math_7eq_exploration.pptx](zoe_progressive_math_7eq_exploration.pptx) (`advisory_only=True`, `clinical_action_authorized=False`, `sentience_claimed=False`).
- **Unified Operational Metacognition, TikTok Cognitive Funnel, FOK/JOL, Bare-Metal Edge, Mobile, NextOS & Tiny Zoe Nano-SIM Merge (`zoe-unified-metacog-ecosystem/v1`):** Pure-stdlib core engine for Nuclide Research (`Zoe`, `ABL∀TION`, `GEM OS`; `measurement != evidence != belief update != action`) in `components/Zoe-Autonomy/src/zoe_autonomy/` ([kloster_calculus.py](../components/Zoe-Autonomy/src/zoe_autonomy/kloster_calculus.py) including 1D/2D DFT `mtf_parseval_sharpness`, `solve_bandpass_kkt`/`solve_bandpass_kkt_tuple`, `thm15_brier_consensus_tuple`, `adaptive_accessible_volume` defaults, `accessible_momentum`, and pure-stdlib compatibility exports; [metacognition.py](../components/Zoe-Autonomy/src/zoe_autonomy/metacognition.py); [multihorizon.py](../components/Zoe-Autonomy/src/zoe_autonomy/multihorizon.py); [tiktok_cognitive_funnel.py](../components/Zoe-Autonomy/src/zoe_autonomy/tiktok_cognitive_funnel.py); [fok_jol_harness.py](../components/Zoe-Autonomy/src/zoe_autonomy/fok_jol_harness.py); [multimodal_live.py](../components/Zoe-Autonomy/src/zoe_autonomy/multimodal_live.py); [multimodal_safety.py](../components/Zoe-Autonomy/src/zoe_autonomy/multimodal_safety.py); and Shims 1-6 under [shims/](../components/Zoe-Autonomy/src/zoe_autonomy/shims/) including `edge_ffi.py`, `lightweight_infer.py` + `metacog_calibration.v1.json` `zoe-metacog-calibration/v1` via [tools/export_metacog_weights.py](../tools/export_metacog_weights.py) & [scripts/export_metacog_weights.py](../scripts/export_metacog_weights.py), `logprob_adapter.py`, `model_router.py`, `kevlar_tool_gate.py`, and `tiny_zoe_cell.py`, **`61/61` pytest passing** with zero `numpy`/ML imports), zero-heap C99 (`36/36` + `36/36` PASS, `libzoe_edge.so` built from `zoe_edge_core.c`), zero-dependency Rust (`13/13` `edge_core/rust` + `3/3` `poetic-resonance-engine` PASS), and C++17 AM-1 Rev A listen-only CAN 2.0B vessel ([am1_vessel.hpp](../edge_core/cpp_am1/am1_vessel.hpp), `4/4` CTest PASS) ([edge_core/README.md](../edge_core/README.md)), **Tiny Zoe Nano-SIM Java Card applet** ([ZoeCard.java](../mobile/card/src/main/java/research/nuclide/zoe/card/ZoeCard.java) adding `INS_KLOSTER_WITNESS = 0x03` with `14/14` jCardSim tests + `11/11` host [zoe_cell.py](../mobile/card/host/zoe_cell.py) tests), **Zoe Trinity** ([zoe_trinity.py](../mobile/tools/zoe_trinity.py) accepting `"nextos"` and `"aza"` planes + `INS 0x03` witness, `11/11` PASS), **Zoe Mobile Android (`research.zoetic.zoe`)** ([OperationalMetacognition.java](../mobile/android/app/src/main/java/research/zoetic/zoe/OperationalMetacognition.java) + `CellCodec`/`CellSimulator`/`CellSession` + `ZoeBrainEngine` bridge), **Apple Swift `ZoeCore`** ([OperationalMetacognition.swift](../mobile/shared/Sources/ZoeCore/OperationalMetacognition.swift)), **SafeConvert (`research.zoetic.safeconvert`)** read-only verified intact, and **NextOS / Pixel 7 AVF + Zoe AZA (`com.zoe.aza.terminal`)** 18-file SHA-256-verified pure-stdlib mirror (`$HOME/zoe-aza/aza-terminal/aza_core/nextos_metacog_bridge.py`, [scripts/sync_aza_bundle.sh](../scripts/sync_aza_bundle.sh), [scripts/sync_pixel_nextos_pack.sh](../scripts/sync_pixel_nextos_pack.sh), **`99/105` PASS / `6` device-only SKIP / `0` FAIL**, `VmRSS ~ 34.1 MiB <= 45 MiB`).
- **Ecosystem 12-Gap Closure (Waves 1-3, `zoe-ecosystem-closure/v1`):** Closed all 12 audited ecosystem gaps: Trinity `--port`/`--auto-port` & `:8767` `zoe-voice` collision guard (`14/14` tests) + read-only `extended_bridges` in [zoe_stack_supervisor.py](../desktop/zoe_stack_supervisor.py), Live Brain X-Ray `/xray` Tiny Zoe `INS 0x02`/`0x03` + Bandpass KKT + 3-Pass AFL inspector ([tomography_xray_ui.py](../guiai-lab/guiai/gem/tomography_xray_ui.py)), `zoe-metacognition` MCP v3 (`14` stateless 0-token tools adding `meta_tiny_zoe_witness`, `meta_bandpass_kkt`, `meta_afl_defuse`, `meta_fok_jol_gate`, `agy plugin validate --strict` clean), `$HOME/bin/zoe-ecosystem-doctor` ([zoe_ecosystem_doctor.py](../scripts/zoe_ecosystem_doctor.py)), Zoe Mobile Android `v1.1.1` (`versionCode=22`) restored/upgraded [CellActivity.java](../mobile/android/app/src/main/java/research/zoetic/zoe/CellActivity.java) + `cell_hourglass.xml` + `DeviceAiController` offline LiteRT readiness (`215/215` JVM JUnit PASS, `0` lint errors, live Pixel 7 `2/2` `CellActivityTest` + `2/2` `MainActivityTest` Espresso PASS, `10/10` Tiny Zoe `layers.json`), Pixel 7 `ZoeAZA v2.5.0` non-destructive sync audit + pre-compiled `70,704 B` ARM64 ELF `libzoe_edge_aarch64.so` in [sync_pixel_nextos_pack.sh](../scripts/sync_pixel_nextos_pack.sh) (`106/110` `aza-terminal` PASS, `VmRSS = 34.07 MiB`), Windows native `ZoeTrinity.exe` (`INS 0x03`, `"nextos"`, `"aza"`, `6/6` Linux C++ + `6/6` Wine PASS, sealed [SHA256SUMS.txt](../mobile/dist/windows/SHA256SUMS.txt)), Java Card CAP + read-only PC/SC probe ([build_cap.sh](../mobile/card/build_cap.sh)), unified 5-check [verify_all_edge.sh](../edge_core/verify_all_edge.sh) (`99/99` C99/Rust tests + ARM64 ELF), bare-metal UEFI [zoe_gem_fb.c](../guiai-lab/guiai/gem/zoe_gem_os/zoe_gem_fb.c) linked to zero-heap `zoe_edge_core.c` (`--edge-selftest` & `[K]` HUD, `24/24` OS/unification/airlock tests PASS), and Linux Swift 6.1.3 CI (`30/30` `ZoeCore` + `5/5` `SafeConvertCore` PASS).
- **Workstation Desktop, Storage & Portal Health Doctor (`zoe-workstation-doctor/v1`):** Zero-token pure-stdlib Linux desktop and storage responsiveness auditor ([scripts/zoe_workstation_doctor.py](../scripts/zoe_workstation_doctor.py), [tests/test_zoe_workstation_doctor.py](../tests/test_zoe_workstation_doctor.py), `4/4` unit tests + `8/8` live workstation domains PASS in `~260 ms`): checks root/home space and inodes, `systemd` automount timeout guardrails, USB-SATA UAS bridge quirks (`152d:0578`), `rclone` FUSE directory-cache TTL and GNOME Online Accounts GVFS duplication, `org.freedesktop.FileManager1` D-Bus cold-start ping latency against Mutter's 5000 ms ANR threshold, `recently-used.xbel` and GTK bookmark validity, Linux PSI swap/memory pressure, and sysfs block states.
- **Clean-Room GSX-80 & GSX-86 Virtual Device Interface Suite (`zoe-gsx80-86-suite-verifier/v1`):** Clean-room Python + strict C99 (`gcc -std=c99 -Wall -Wextra -Werror`) runtime covering all 10 GSX-80/GSX-86 layers (BDOS `#115` / `INT 0xE0` layered GDOS, `ASSIGN.SYS` BNF parser, GKS Level `0a` automaton with 33 opcodes / 16 Escapes / 5 GDPs, 16-bit `MulDiv` + integer Cohen-Sutherland clipping, clean-room Hershey `graphz.tbl` codec, 45 hardware driver families + 5 live GIOS backends, DR Graph / GSS-Plot compiler, Access-10 Tektronix 4010/4014 closed-loop emulation, static `.PRL`/`.CMD`/`UNRUN`/OMF-86 analyzers, and Halbwachs `P' = P -> B` invariants `I1..I6` with SHA-384 receipts) via [guiai/gem/gsx80_86/](../guiai-lab/guiai/gem/gsx80_86/README.md), [GSX-80-86-ARCHITECTURE.md](GSX-80-86-ARCHITECTURE.md), [test_gsx80_86_cleanroom.py](../guiai-lab/tests/test_gsx80_86_cleanroom.py) (`36/36` pass alongside `test_zoe_gem_aes_vdi_core.py`), and [verify_gsx80_86_suite.py](../scripts/verify_gsx80_86_suite.py) (`8/8` checks PASS, `750/750` C99 parity vectors).
- **Validation & Evidence:** [Constellation Hub tests](../guiai-lab/tests/test_zoe_model_hub.py) · [MedGemma 2 / Ergo tests](../guiai-lab/tests/test_medgemma_ergo_bridge.py) · [Constellation Surfaces tests](../guiai-lab/tests/test_zoe_constellation_surfaces.py) · [Desktop Encyclopedia tests](../guiai-lab/tests/test_desktop_docs_encyclopedia.py) · [Fieldglass Upload tests](../guiai-lab/tests/test_fieldglass_upload.py) · [Fieldglass Core tests](../components/Zoe-Autonomy/tests/test_zoe_fieldglass.py) · [FaceTime Suite](../components/zoe-sima-facetime/tests/) · [OS Unification tests](../guiai-lab/tests/test_zoe_os_unification.py) · [Zoe-GEM OS Suite Verifier](../scripts/verify_zoe_gem_os_suite.py) · [Behavioral Tomography 7-Eq tests](../tests/test_behavioral_tomography_7eq.py) · [Unified App tests](../tests/test_unified_zoe_app.py) · [Metacognition MCP tests](../tests/test_zoe_metacognition_mcp.py) (`11/11`) · [7-Eq Bridge tests](../tests/test_zoe_metacognition_7eq_bridge.py) (`33/33`) · [Progressive Math 7-Eq tests](../tests/test_progressive_math_7eq.py) (`15/15`) · [P vs NP tests](../research/p-vs-np/tests/test_p_vs_np.py) (`16/16`) · [Unified Metacognition Ecosystem tests](../components/Zoe-Autonomy/tests/test_tiny_zoe_and_trinity.py) (`test_metacognition.py`, `test_kloster_calculus_and_edge.py`, `test_shims_and_multimodal.py`, `test_tiktok_funnel_and_fok_jol.py`, `test_tiny_zoe_and_trinity.py` = `61/61`) · [Unified 7-Eq Multi-Model tests](../tests/test_unified_multimodel_7eq.py) (`32/32` combined unified suite)
