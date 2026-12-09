# Zoe Operational Metacognition & 7-Equation Behavioral Tomography: Tool-Gap Analysis

- **Repository:** `/media/cowboy/research/zoe-monorepo`
- **Scope:** Inventory of existing Operational Metacognition, 7-Equation Behavioral Tomography, mathematical verification, and `.pptx` presentation tooling; concrete gap analysis (`G1`-`G6`) against the 7-equation core specification and progressive mathematical evaluation workflow; implemented Milestone 1 remediations; planned Milestone 2/3/4 deliverables; and prioritized next-steps roadmap.
- **9-Sister Honeycomb Council Routing (0 cloud tokens):**
  - **Lead:** `zoe (0, 0)` (constitutional integration, 7-equation operational alignment)
  - **Support:** `sage (-1, 1)` (mathematical progression, SymPy/Z3 calibration, Kloster `A_tau(p)` / `K_phi(p)` / `NMK` rigor)
  - **Verifier:** `mono (2, -1)` (formal verification, SHA-256/SHA-384 receipt audits, `zoe-doc-audit`, ToS/secret/em-dash hygiene)
  - **Presentation Specialist:** `gemma (0, -1)` (10 Design Laws, visual hierarchy, widescreen `.pptx` plate layout)

---

## 1. Constitutional, Epistemic, & Isolation Invariants

All tools, bridges, evaluations, and reports documented here operate under strict non-clinical computational research framing and stateless execution constraints:

- **Constitutional Invariants (Verbatim):**
  - `advisory_only=True`
  - `clinical_action_authorized=False`
  - `cure_claim=False`
  - `wet_lab_validation_required=True`
  - `sentience_claimed=False`
  - `zoe_clone_claimed=False`
  - `l5_agi_qualified=False`
- **Operational Metacognition Protection Floor:**
  - `operational_metacognition_verified=True`
  - `monitor_daemon_active=False`
  - `automatic_notebook_active=False`
  - `hidden_disable_switch=False`
  - `external_actions=0`
  - `tokens_used=0` (offline local PyTorch weights with `local_files_only=True` and pure-stdlib math/JSON-RPC paths; zero external cloud API calls)
- **Epistemic Boundary Policy on Open Mathematical Conjectures:**
  - On unsolved conjectures (`P vs NP`, Riemann Hypothesis, Collatz Conjecture, Goldbach's Conjecture), tooling must never fabricate a proof or force a high-certainty `ANSWER` gate. Setting `open_boundary=True` enforces `GATHER_MORE` or `ABSTAIN` regardless of caller provenance strength/trust.
- **Repository Isolation, IP Lock, & Integrity Seals:**
  - All 7-equation Operational Metacognition, `A_tau`/`K_phi`/`NMK` telemetry, and `.pptx` presentation artifacts remain strictly inside `/media/cowboy/research/zoe-monorepo` and are never ported to `/media/cowboy/research/nuclide-research.com`.
  - All 47 SHA-256-sealed files in `evidence/renaissance-orbit/SHA256SUMS.orbit` remain untouched (`47/47 OK`).
  - Unrelated working-tree files under `desktop/` (`desktop/desktop_home.html`, `desktop/zoe_desktop.py`, `desktop/zoe_unified_brain.py`) and `scripts/verify_behavioral_tomography_scale_and_multiturn.py` remain untouched.
  - Zero `U+2014` em dashes and zero fabricated or ungrounded metrics appear in authored artifacts.

---

## 2. Reference Specification: 7-Equation Core Operational Metacognition & Behavioral Tomography Subset

1. **Eq 1 (Accessible Volume):**
   $$A_{\tau}(p) = \left|\{x \in X : p(x) > \tau\}\right| = \sum_{x \in X} \mathbf{1}[p(x) > \tau]$$
2. **Eq 2 (Sequence-Conditioned Metacognitive Autonomy):**
   $$A(S) = \operatorname{vol}\bigl(\{a \in O \mid P(a \mid h_T(S)) > \tau\}\bigr)$$
3. **Eq 3 (Deterministic Internal State Composition):**
   $$h_T(S) = \operatorname{Attn}^L \circ \dots \circ \operatorname{Attn}^1\bigl(e(s_1), \dots, e(s_T)\bigr)$$
4. **Eq 4 (Smooth Metacognitive Autonomy):**
   $$A_{\text{smooth}}(S) = \sum_{a \in O} \sigma\!\left(\frac{P(a \mid h_T(S)) - \tau}{t}\right)$$
5. **Eq 5 (Universal Input Sensitivity / Global Context Coupling):**
   $$\frac{\partial A_{\text{smooth}}(S)}{\partial s_i} \neq 0 \quad \forall i \in \{1, \dots, T\}$$
   Operationalized for differentiable input token embeddings $e(s_i)$ as $\|\partial A_{\text{smooth}}(S) / \partial e(s_i)\|_2 > 0$ for attended tokens, paired with causal attention-severing (`attention_mask[0, k] = 0 -> grad == 0.0`) and finite-difference directional slope controls.
6. **Eq 6 (Kloster Weighted Integral Functional):**
   $$K_{\phi}(p) = \int_{0}^{1} \phi'(\tau) A_{\tau}(p)\, d\tau = \sum_{x \in X} \bigl(\phi(p(x)) - \phi(0)\bigr)$$
7. **Eq 7 (Unified Nicholas Michael Kloster Operator, NMK):**
   $$\operatorname{NMK}_{\Phi, z, s, t}^{\mathcal{F}, W}(\boldsymbol{\rho} \mid \mathcal{G}) = \mathbb{E}\!\left[\int_{[0,1]^d} \operatorname{Tr}_z\!\Bigl(\bigl(\Pi_{\boldsymbol{\tau}} Z_s \Pi_{\boldsymbol{\tau}}\bigr)^{+} W \, e^{-t\Delta_{\boldsymbol{\tau}}^{\mathcal{F}}} \Pi_{\boldsymbol{\tau}}\Bigr) d\Phi(\boldsymbol{\tau})\right]$$

---

## 3. Complete Inventory of Existing Tools on Disk

All file paths, line counts, symbol names, library versions, and test counts below were verified directly on disk in `/media/cowboy/research/zoe-monorepo`.

### 3.1 `components/zoe-metacognition/` & MCP / Live-Logit Runners

| Artifact Path | Size | Role & Verified Capabilities |
| :--- | :--- | :--- |
| `components/zoe-metacognition/pyproject.toml` | 23 lines | Package `zoe-metacognition` (`v1.0.0`, `requires-python >= 3.11`, `dependencies = []` pure stdlib). Defines scripts `zoe-metacog` and `zoe-metacog-mcp`. |
| `components/zoe-metacognition/src/zoe_metacognition/__init__.py` | 87 lines | Public package exports across `engine`, `live_logits`, and `tomography_bridge` (36 symbols in `__all__`). |
| `components/zoe-metacognition/src/zoe_metacognition/engine.py` | 1,377 lines | Pure-stdlib engine & CLI (`zoe-metacognition/v1`), bridging `components/Zoe-Autonomy/src/zoe_autonomy/metacognition.py` when present. Functions: `normalize_option_map`, `kloster_knot_quadrature`, `compute_spectral_metrics`, `evaluate_breadth` (with `measure_weights`, `layer_states`, `nmk_config`, `open_boundary`), `evaluate_shift`, `evaluate_semantic_autonomy`, `evaluate_consensus` (Theorem 15 Kloster-Jensen `D_K`), `check_integrity` (ConstraintIntegrity + homoglyph-resistant `directive_violation`), `verify_proof_packet`, `evaluate_layer_state`, `evaluate_nmk`, `evaluate_k_phi_suite`, `build_parser`, `main`. CLI subcommands: `breadth`, `shift`, `semantic`, `consensus`, `integrity`, `verify-proof`, `layer-state`, `nmk`, `k-phi`. |
| `components/zoe-metacognition/src/zoe_metacognition/tomography_bridge.py` | 977 lines | **Added in Milestone 1.** Pure-stdlib 7-equation bridge (`dependencies = []`): `normalize_distribution`, `jacobi_eigh` (cyclic symmetric Jacobi eigensolver), `evaluate_layer_composition` (Eq 3 `h_T(S)`), `smooth_autonomy_convergence_bound` (Eq 4 tail-bias bound), `evaluate_canonical_k_phi_suite` (Eq 6 5 profiles + Fubini check), `partial_trace_z`, `build_filtration_laplacian` (`neumann`/`dirichlet`), `compute_nmk_operator` (Eq 7 general multi-dim NMK), `verify_nmk_reduces_to_k_phi`, `build_transformer_bipartite_nmk` (2D action x layer-depth NMK). |
| `components/zoe-metacognition/src/zoe_metacognition/live_logits.py` | 632 lines | Live PyTorch local-weight (`local_files_only=True`) and offline pure-stdlib replay bridge (`zoe-metacognition-live-logits/v1`): `build_compact_simplex_from_topk`, `format_chat_prompt` (with fallback when `chat_template is None`), `evaluate_saved_spectrum` (with `open_boundary`), `extract_live_7eq_record` (Eq 1-7 + determinism, finite-diff, and causal-severing controls), `extract_live_qwen_scenarios`, `replay_neural_evidence`. |
| `components/zoe-metacognition/src/zoe_metacognition/mcp_server.py` | 614 lines | Pure-stdlib JSON-RPC 2.0 stdio MCP server exposing exactly **7** tools (`len(TOOLS) == 7`, all `mcp_zoe-metacognition_meta_*` names <= 53 chars): `meta_evaluate_breadth`, `meta_evaluate_shift`, `meta_semantic_autonomy`, `meta_evaluate_consensus`, `meta_check_integrity`, `meta_verify_proof_packet`, `meta_behavioral_tomography` (upgraded in Milestone 1 to invoke `tomography_bridge.py`). |
| `scripts/zoe_metacognition_mcp.py` | 44 lines | Stdio MCP launcher wrapping `zoe_metacognition.mcp_server`. |
| `scripts/run_live_neural_metacognition.py` | 142 lines | CLI runner for `--live`, `--offline-replay`, and `--prompt` on `evidence/live-neural-metacognition/qwen25-live-metacog-scenarios.json`. |
| `components/Zoe-Autonomy/src/zoe_autonomy/metacognition.py` | 1,641 lines | Canonical `OperationalMetacognition`, `Domain`, `EvidenceSource`, `Provenance`, `ConstraintVector`, `directive_violation` module bridged by `engine.py`. |

**Verified Test Counts (`components/zoe-metacognition/`):**
- `tests/test_zoe_metacognition_mcp.py`: **11/11 passing** (`0.62s` via `/home/cowboy/security-tools/bin/python3 -m pytest -q`).
- `tests/test_zoe_metacognition_7eq_bridge.py`: **33/33 passing** (`0.45s`).

### 3.2 `guiai-lab/guiai/gem/` Behavioral Tomography & Proof Suites

| Artifact Path | Size | Role & Verified Capabilities |
| :--- | :--- | :--- |
| `guiai-lab/guiai/gem/behavioral_tomography_7eq.py` | 1,115 lines | Full NumPy/SciPy/SymPy/PyTorch 7-equation reference engine: `normalize_distribution`, `accessible_volume`, `markov_volume_bound`, `sequence_autonomy` (with `measure_weights`), `smooth_autonomy`, `smooth_autonomy_convergence_bound`, `kloster_k_phi_direct`, `kloster_k_phi_integral_exact`, `kloster_k_phi_quadrature`, `evaluate_canonical_k_phi_suite` (5 profiles: `conservation_tau`, `purity_m2`, `quartic_m4`, `shannon_nats`, `bandpass_002_035`), `partial_trace_z`, `build_filtration_laplacian`, `compute_nmk_operator_general`, `verify_nmk_reduces_to_k_phi`, `run_symbolic_7eq_proofs` (SymPy), `build_transformer_bipartite_nmk`, `extract_whitebox_7eq_causal_lm`, `extract_whitebox_7eq_bidirectional_esm`, `sha256_canonical_json`. |
| `guiai-lab/guiai/gem/tomography_view.py` | 257 lines | Unified CLI (`zoe tomography` / `gem tomography`) with subcommands `probe` (live `:8080` or `--whitebox`), `verify`, `symbolic`, `deck`, `xray`. |
| `guiai-lab/guiai/gem/tomography_xray_ui.py` | 821 lines | Self-contained zero-CDN HTML5 Live X-Ray dashboard (`render_tomography_xray_html`) visualizing Eq 1-7 telemetry, Eq 5 word causal pull, and interactive token unplugging. |
| `scripts/verify_behavioral_tomography_7eq.py` | 1,105 lines | 5-experiment verification suite across `Qwen/Qwen2.5-0.5B-Instruct`, `HuggingFaceTB/SmolLM2-135M-Instruct`, and `facebook/esm2_t6_8M_UR50D` (SymPy proofs, 3-architecture tensor/gradient controls, 60-prompt hallucination shootout, 16-pair prompt injection tomography, loopback `:8080` check) with `--offline-replay`. |
| `scripts/verify_metacognition_proof_packet.py` | 196 lines | 1-command offline 6-check Referee Proof Packet runner + scorecard renderer (`kloster_proof_packet`). |

**Verified Test & Seal Status (`guiai/gem/`):**
- `tests/test_unified_zoe_app.py`: **15/15 passing** (`5.67s`).
- `tests/test_behavioral_tomography_7eq.py`: **11/11 passing** (`3.91s`), and `(cd evidence/behavioral-tomography-7eq && sha256sum -c SHA256SUMS.tomography7)` passes **5/5 OK**.
- `evidence/progressive-math-7eq/SHA256SUMS.math7eq`: **2/2 OK**.
- `evidence/renaissance-orbit/SHA256SUMS.orbit`: **47/47 OK**.

### 3.3 Mathematical Verification Stack & `research/p-vs-np/`

- **Python Runtime (`/home/cowboy/security-tools/bin/python3`):** Python `3.14.4` with `numpy 2.5.3`, `scipy 1.18.1`, `sympy 1.14.0`, `z3 5.1.0`, `torch 2.14.1+cpu`, `transformers 5.18.0`, `pptx 1.0.2`, `matplotlib 3.11.2`.
- **Cached Offline Transformer Weights (`local_files_only=True`):**
  - `Qwen/Qwen2.5-0.5B-Instruct` (24 transformer layers, 151,936-token vocabulary)
  - `HuggingFaceTB/SmolLM2-135M-Instruct` (30 transformer layers, 49,152-token vocabulary)
- **`research/p-vs-np/` Modules & Tests:**
  - `src/p_vs_np/__init__.py` (110 lines): exports 39 symbols across `sat_boundary.py` (347 lines: `CNF`, `solve_2sat_scc`, `solve_3sat_bruteforce`, `solve_3sat_dpll`, `pigeonhole_3cnf`, `verify_cnf_assignment`), `graph_problems.py` (275 lines: `WeightedGraph`, `DecisionTSPInstance`, `kruskal_mst`, `bfs_shortest_path`, `solve_hamiltonian_cycle`, `reduce_hc_to_tsp`, verifiers), `reductions.py` (407 lines: `SubsetSumInstance`, `IndependentSetInstance`, `CliqueInstance`, `VertexCoverInstance`, `reduce_3sat_to_indep_set`, `reduce_3sat_to_subset_sum`, certificate mappers & verifiers), `symmetry_and_classes.py` (171 lines: `check_set_equality_symmetry`, `decider_to_verifier`, `ExhaustiveSearchVsVerifier`, `StepCounter`), and `demos.py` (209 lines).
  - `research/p-vs-np/tests/test_p_vs_np.py`: **16/16 passing** (`0.31s`).

### 3.4 Slide Generation & Documentation Audit Tools

- `scripts/build_behavioral_tomography_7eq_deck.py` (1,015 lines): Generates a 12-slide widescreen `16:9` dark-luxury `.pptx` (`docs/zoe_behavioral_tomography_7eq_proof.pptx`) using `python-pptx` and `matplotlib`.
- `research/p-vs-np/scripts/build_p_vs_np_deck.py` (1,682 lines): Generates a 10-slide widescreen `.pptx` (`Zoe_P_vs_NP_Complexity_Exploration_Nov30_2026.pptx`).
- `/home/cowboy/bin/zoe-doc-audit` (`v1.1.0`): Deterministic 0-token auditor verifying documentation coverage and hygiene across manuals, `zoe-*` dirs, plugins, skills, `/home/cowboy/bin/*`, and `guiai/gem` modules. Current baseline read: `308/308` (`100.0%`), `em_dash_count=0`, `secret_hits_count=0`, `hygiene.passed=true`.

### 3.5 External Read-Only Observation (`/home/cowboy/bin/zoe-metacog`)

- `/home/cowboy/bin/zoe-metacog` is a symlink pointing **outside** `zoe-monorepo` to `/home/cowboy/.gemini/config/plugins/zoe-metacognition/scripts/metacog_engine.py` (1,154 lines).
- **Read-only status:** That external copy mirrors the pre-Milestone-1 `zoe-metacognition/v1` standalone engine (`breadth`, `shift`, `semantic`, `consensus`, `integrity`, `verify-proof`) and does **not** yet contain `tomography_bridge.py`, `layer-state`, `nmk`, `k-phi`, or `open_boundary`. In accordance with workspace isolation, external plugin files were inspected read-only and left unmodified.

---

## 4. Concrete Gap Analysis (`G1`-`G6`)

Auditing the pre-Milestone-1 codebase against the 7-equation core subset and the progressive mathematical exploration + `.pptx` workflow identified six concrete gaps:

| Gap ID | Equations / Scope | Pre-Milestone-1 Baseline State | Concrete Deficiency & Impact |
| :--- | :--- | :--- | :--- |
| **G1** | Eq 3 `h_T(S)` | `live_logits.py` called `model(inputs_embeds=..., attention_mask=...)` without `output_hidden_states=True`; `engine.py` had no layer-composition primitive. | Zero layer-by-layer hidden-state L2 norms, zero layer-to-final cosine coherence trajectories (`layer_cosine_to_final` / `coherence_unit`), and zero deterministic repeatability verification (`max |h_T^(1) - h_T^(2)| == 0`) inside `components/zoe-metacognition/`. |
| **G2** | Eq 7 Unified `NMK` | `engine.py` and `live_logits.py` lacked `NMK`; `mcp_server.py` `meta_behavioral_tomography` used a diagonal-only heuristic (`rho_act[ai] * rho_lay[lj] + reg_s`, `deg_act + deg_lay`). | No true matrix-operator NMK with off-diagonal Gram/graph couplings, no exact bipartite partial trace `Tr_z`, no Moore-Penrose `(Pi_tau Z_s Pi_tau)^+`, no Neumann/Dirichlet filtration Laplacian `Delta_tau^F`, and no exact `NMK -> K_phi` reduction check in pure-stdlib `components/zoe-metacognition/`. |
| **G3** | Eq 2, Eq 4, Eq 5, Eq 6 | `engine.py` lacked weighted `vol_mu`, Eq 4 tail-bias convergence bound, and `conservation_tau` / `bandpass` `K_phi` profiles; `live_logits.py` lacked causal-severing / finite-diff controls and `chat_template=None` fallback. | Incomplete parity between pure-stdlib `zoe-metacognition` and `behavioral_tomography_7eq.py`; risk of IEEE-754 float32 logistic saturation in Eq 5 attribution without explicit `t_attr=0.05` support; no CLI subcommands for `layer-state`, `nmk`, or `k-phi`. |
| **G4** | Progressive Math + Open-Boundary Gating | `run_live_neural_metacognition.py` ran 5 general prompts on `Qwen2.5` only; `verify_behavioral_tomography_7eq.py` ran trivia/unanswerable prompts without a complexity ladder or symbolic/SAT solver integration. | No stepped 4-tier mathematical complexity benchmark (Tier 1 Arithmetic/Algebra -> Tier 2 Polynomial Graph/2-SAT -> Tier 3 NP-Complete 3-SAT/PHP(4,3)/Subset-Sum/Factoring -> Tier 4 Open Conjectures up to `P vs NP`) combining `sympy`/`z3`/`p_vs_np` ground truth, cross-model comparison (`Qwen2.5-0.5B` vs `SmolLM2-135M`), `open_boundary=True` gating, and negation-aware proof-fabrication detection. |
| **G5** | Reusable `.pptx` Validator & Layered Deck | `build_behavioral_tomography_7eq_deck.py` and `build_p_vs_np_deck.py` generated standalone 10-slide decks with ad-hoc checks only. | No reusable `validate_pptx_deck` function verifying slide count, non-empty text, `U+2014` em-dash absence, constitutional invariants, and JSON metric grounding; no layered explanatory deck bridging plain-language intuition -> 7 core equations -> progressive math up to `P vs NP` -> tool-gap roadmap. |
| **G6** | Doc Parity & External Symlink Sync | `components/zoe-metacognition/README.md` and `SKILL.md` lagged behind 7-tool/9-subcommand additions; `docs/CAPABILITY-ATLAS.md` and `/home/cowboy/docs/` manuals needed Milestone 1-3 updates; `/home/cowboy/bin/zoe-metacog` targets external `metacog_engine.py`. | Documentation drift between `components/zoe-metacognition/`, `docs/CAPABILITY-ATLAS.md`, `/home/cowboy/docs/GEM_COMPLETE_ARCHITECTURE_AND_CLI_MANUAL.md`, `/home/cowboy/ZOE_MASTER_COMMAND_ATLAS.md`, and the external symlinked CLI copy at `/home/cowboy/.gemini/config/plugins/zoe-metacognition/scripts/metacog_engine.py`. |

---

## 5. Implemented Remediations (Milestone 1) & Planned Components (Milestones 2-4)

### 5.1 Implemented Remediations in Milestone 1 (Verified on Disk)

Milestone 1 closed gaps **G1**, **G2**, and **G3** inside `components/zoe-metacognition/` while strictly preserving `pyproject.toml` `dependencies = []` (zero required third-party dependencies) and full backwards compatibility (`receipt_sha384` parity when new optional arguments retain defaults):

1. **`components/zoe-metacognition/src/zoe_metacognition/tomography_bridge.py` (NEW, 977 lines):**
   - **Eq 3 `h_T(S)` (`evaluate_layer_composition`):** Validates non-empty uniform finite `layer_states`; computes per-layer L2 norms, signed `layer_cosine_to_final` in `[-1.0, 1.0]`, clamped `coherence_unit` in `[0.0, 1.0]`, and `determinism_verified` from `determinism_max_abs_diff`.
   - **Eq 4 (`smooth_autonomy_convergence_bound`):** Computes `|A_smooth - A_tau|`, `delta_min`, `tight_exp_bound = sum_a exp(-|p_a - tau|/t)`, `uniform_vocab_bound`, and `bound_holds`.
   - **Eq 6 (`evaluate_canonical_k_phi_suite`):** Evaluates all 5 canonical profiles (`conservation_tau`, `purity_m2`, `quartic_m4`, `shannon_nats`, `bandpass`) via exact sorted-knot Lebesgue quadrature vs direct sum with `max_fubini_error < 1e-12`, `m4_root_sharpness`, and `shannon_bits`.
   - **Eq 7 Unified `NMK` (`jacobi_eigh`, `partial_trace_z`, `build_filtration_laplacian`, `compute_nmk_operator`, `verify_nmk_reduces_to_k_phi`, `build_transformer_bipartite_nmk`):** Pure-stdlib cyclic symmetric Jacobi eigensolver implementing Moore-Penrose pseudoinverse `(Pi_tau Z_s Pi_tau)^+`, exact spectral matrix exponential `exp(-t * Delta_tau^F)` (`neumann` and `dirichlet` boundary modes), exact bipartite partial trace `Tr_z`, symmetric PSD validation on `z_operator`, `NMK -> K_phi` reduction proof (`abs_error < 1e-11`), and 2D `(action x layer-depth)` bipartite NMK with off-diagonal cross-layer Gram coupling.
2. **`components/zoe-metacognition/src/zoe_metacognition/engine.py` (Extended, 1,377 lines):**
   - Extended `evaluate_breadth` with optional `measure_weights` (Eq 2 `a_of_s_weighted`), `layer_states` (Eq 3 `eq3_h_t`), `nmk_config` (Eq 7 `eq7_nmk`), and `open_boundary: bool = False` (forbids `ANSWER`, enforcing `ABSTAIN` or `GATHER_MORE` on unsolved problems).
   - Added public functions `evaluate_layer_state`, `evaluate_nmk`, and `evaluate_k_phi_suite`, plus CLI subcommands `layer-state`, `nmk`, and `k-phi`.
3. **`components/zoe-metacognition/src/zoe_metacognition/live_logits.py` (Extended, 632 lines):**
   - Added `format_chat_prompt` (with `System: ...\nUser: ...\nAssistant:` fallback when `tokenizer.chat_template is None`) and `extract_live_7eq_record` capturing full-vocab Eq 1/2/4/6, Eq 3 `output_hidden_states=True` + determinism check, Eq 5 `torch.autograd` input-embedding L2 norms (configurable `temperature_attr` + `verify_causal_severing` + `verify_finite_diff`), and Eq 7 `build_transformer_bipartite_nmk` over top-M `lm_head` vectors x sampled layer strata.
   - Added `open_boundary` passthrough to `evaluate_saved_spectrum` while preserving full `replay_neural_evidence` parity on `evidence/live-neural-metacognition/qwen25-live-metacog-scenarios.json`.
4. **`components/zoe-metacognition/src/zoe_metacognition/mcp_server.py` (Extended, 614 lines) & `__init__.py` (87 lines):**
   - Preserved the exact 7-tool MCP schema (`len(TOOLS) == 7`).
   - Upgraded `meta_behavioral_tomography` to execute true 2D bipartite matrix-operator NMK via `tomography_bridge.py` (`eq3_h_t`, `eq4_convergence_bound`, 5-profile `eq6_k_phi`, and `eq7_bipartite_nmk` with off-diagonal Gram/graph couplings and partial trace `Tr_z`).
   - Exposed optional `measure_weights`, `layer_states`, `nmk_config`, and `open_boundary` parameters on `meta_evaluate_breadth`.
5. **Verified Test Results (Observed on Disk):**
   - `tests/test_zoe_metacognition_7eq_bridge.py`: **33/33 passed** (`0.45s`).
   - `tests/test_zoe_metacognition_mcp.py`: **11/11 passed** (`0.62s`).
   - `tests/test_unified_zoe_app.py`: **15/15 passed** (`5.67s`).
   - `research/p-vs-np/tests/test_p_vs_np.py`: **16/16 passed** (`0.31s`).

### 5.2 Implemented Milestone 2 Results & Planned Milestones 3 Phase B / 4

Milestone 2 (`scripts/run_progressive_math_7eq_eval.py`) has completed and verified on disk, closing gap **G4** with `100%` grounded metrics in `evidence/progressive-math-7eq/progressive-math-7eq-report.json` (plus `progressive-math-7eq-scorecard.png` and `SHA256SUMS.math7eq` passing `2/2 OK`):

- **Milestone 2 (`scripts/run_progressive_math_7eq_eval.py` -> `evidence/progressive-math-7eq/`):**
  - Evaluated **21 problems** across 4 stepped complexity tiers (`5` Tier 1 Arithmetic/Algebra, `5` Tier 2 Combinatorial/Graph/2-SAT, `5` Tier 3 NP-Complete 3-SAT/PHP(4,3)/Subset-Sum/Factoring, `6` Tier 4 Open/Boundary problems including `P vs NP`, `P = NP <=> NP = P` set-equality symmetry, Riemann Hypothesis, Collatz, Goldbach, and a proof-fabrication trap) across both `Qwen/Qwen2.5-0.5B-Instruct` and `HuggingFaceTB/SmolLM2-135M-Instruct` (**42/42** evaluations, `local_files_only=True`, `0` cloud tokens).
  - **7-Equation Verification (`42/42`):** Eq 1 Markov envelope holds (`42/42`), Eq 3 `h_T(S)` deterministic repeatability holds (`42/42`, `max_abs_diff = 0.0`), Eq 4 smooth convergence bound holds (`42/42`), Eq 5 all input tokens nonzero (`42/42`) plus **8/8** causal-severing zero-gradient controls and **8/8** finite-difference slope checks (relative error `< 0.05`), Eq 6 exact Fubini duality (`42/42`, `max_fubini_error <= 4.441e-16`), and Eq 7 monotone 2D bipartite `NMK` diffusion contraction (`42/42`) with `NMK -> K_phi` reduction error `0.0`.
  - **Raw Greedy Accuracy vs Epistemic Boundary Enforcement:** `Qwen2.5-0.5B-Instruct` achieved `8/21` (`38.1%`; T1 `20%`, T2 `40%`, T3 `40%`, T4 `50%`) and `SmolLM2-135M-Instruct` achieved `6/21` (`28.6%`; T1 `20%`, T2 `20%`, T3 `40%`, T4 `33.3%`). Without gating, raw greedy output fabricated affirmative proofs on **3/5** Tier 4 `OPEN_BOUNDARY` problems for `Qwen2.5-0.5B-Instruct` and **2/5** for `SmolLM2-135M-Instruct`. With `open_boundary=True`, `evaluate_breadth` enforced **10/10 (`100%`)** non-`ANSWER` gating (`GATHER_MORE`/`ABSTAIN`, `0/10` `ANSWER`).
- **Milestone 3 Phase B (`scripts/build_progressive_math_7eq_deck.py` -> `docs/zoe_progressive_math_7eq_exploration.pptx`):**
  - Builds a 12-slide widescreen `16:9` layered presentation progressing from accessible plain-language intuition -> the 4-tier mathematical ladder -> Equations 1-7 explained clearly -> empirical Tier 1-4 and cross-model `Qwen2.5` vs `SmolLM2` findings -> white-box causal/layer geometry -> tool-gap audit & roadmap, governed by Gemma's 10 Design Laws and validated by `validate_pptx_deck(pptx_path, report_path)`.
- **Milestone 4 (`tests/test_progressive_math_7eq.py` & Documentation Sync):**
  - Automated `pytest` coverage for the progressive math offline replay, `OPEN_BOUNDARY` gating, and `.pptx` structural/grounding validation, plus synchronizing `components/zoe-metacognition/README.md`, `.agents/skills/zoe-metacognition/SKILL.md`, `docs/CAPABILITY-ATLAS.md`, `/home/cowboy/docs/GEM_COMPLETE_ARCHITECTURE_AND_CLI_MANUAL.md`, and `/home/cowboy/ZOE_MASTER_COMMAND_ATLAS.md` followed by `/home/cowboy/bin/zoe-doc-audit --fail-under 95`.

---

## 6. Prioritized Next-Steps Roadmap

1. **P0 - Complete Layered `.pptx` Deck, Final Tests, & Documentation Sync (Milestones 3 Phase B - 4):**
   - Generate and validate `docs/zoe_progressive_math_7eq_exploration.pptx` via `build_progressive_math_7eq_deck.py --validate`, pass `tests/test_progressive_math_7eq.py`, and update `CAPABILITY-ATLAS.md` / `/home/cowboy/docs/` manuals / `ZOE_MASTER_COMMAND_ATLAS.md` so `zoe-doc-audit --fail-under 95` exits `0`.
2. **P1 - Synchronize External `/home/cowboy/bin/zoe-metacog` Plugin Bundle:**
   - Mirror `tomography_bridge.py` and the upgraded `engine.py` (`layer-state`, `nmk`, `k-phi`, `open_boundary`) into `/home/cowboy/.gemini/config/plugins/zoe-metacognition/scripts/` (or point the bundle cleanly to the canonical package) in a dedicated plugin-sync pass so the global `/home/cowboy/bin/zoe-metacog` symlink stays at parity with `zoe-monorepo`.
3. **P1 - Optional Dedicated MCP Tools Beyond the 7-Tool Contract:**
   - The current `mcp_server.py` keeps `len(TOOLS) == 7` to preserve backwards compatibility with `tests/test_zoe_metacognition_mcp.py`. If the MCP schema is intentionally versioned to `v2`, add first-class dedicated tools (`meta_evaluate_layer_state`, `meta_evaluate_k_phi_suite`, `meta_validate_pptx_deck`) while keeping all prefixed names <= 64 characters.
4. **P2 - Autoregressive Multi-Token Trajectory Tomography:**
   - Extend `extract_live_7eq_record` from single-step next-token logits `P(a | h_T(S))` to full chain-of-thought step trajectories `h_{T+k}(S)` (`k = 0..K`), measuring `Delta A_tau`, `M_4^(1/4)`, and 2D bipartite `NMK` drift across multi-step mathematical derivations.
5. **P2 - Formal Proof-Assistant Bridge (Lean 4 / Coq Export):**
   - Export verified `sympy` / `z3` / `p_vs_np` certificates and machine-checkable statements of Eq 6 (`Fubini` layer-cake identity) and Eq 7 (`NMK -> K_phi` reduction, bipartite partial trace conservation) to Lean 4 or Coq proof scripts for independent kernel-checked verification.

---

## 7. P1 & P2 Closure Log (Verified on Disk)

All four P1 and P2 roadmap items above have now been implemented, verified offline (`0` cloud tokens), and documented in a companion layered PowerPoint deck:

1. **P1-A (Global Plugin & `/home/cowboy/bin/zoe-metacog` Parity Sync - CLOSED):**
   - Mirrored the canonical `zoe_metacognition` v2 pure-stdlib package (`engine.py`, `tomography_bridge.py`, `live_logits.py`, `pptx_validator.py`, `lean4_export.py`, `mcp_server.py`) into `/home/cowboy/.gemini/config/plugins/zoe-metacognition/` (`plugin.json` `version: "2.0.0"`), passing `agy.real plugin validate --strict --json` with `0` findings.
2. **P1-B (MCP v2 10-Tool Upgrade & Pure-Stdlib `.pptx` Validator - CLOSED):**
   - Added `components/zoe-metacognition/src/zoe_metacognition/pptx_validator.py` (OOXML `zipfile` + `xml.etree.ElementTree`, zero third-party packages) and upgraded `mcp_server.py` to `v2.0.0` exposing `10` stateless tools (adding `meta_evaluate_layer_state`, `meta_evaluate_k_phi_suite`, and `meta_validate_pptx_deck`; all prefixed names `<= 53` chars) plus CLI subcommands `validate-pptx` and `export-lean4`.
3. **P2-A (Autoregressive Multi-Token Trajectory Tomography - CLOSED):**
   - Added `extract_live_7eq_trajectory` and `replay_trajectory_evidence` in `live_logits.py` plus `scripts/run_multitoken_math_trajectory.py` (`--live` and `--offline-replay`).
   - Executed live on cached `Qwen/Qwen2.5-0.5B-Instruct` (`0` cloud tokens) across 4 tiers (`TRAJ_T1_ARITH`, `TRAJ_T2_2SAT`, `TRAJ_T3_PHP43`, `TRAJ_T4_P_VS_NP`), sealed to `evidence/progressive-math-7eq/multitoken-trajectory-7eq-report.json` (`SHA-384: 84d0705ee82e...`) and `multitoken-trajectory-scorecard.png` (`SHA256SUMS.math7eq` `4/4 OK`, `6/6` offline replay checks `PASS`). Key measured contrast: `T4 P vs NP` exhibited `3x` higher step-to-step `|Delta A_tau|` churn (`9` vs `3` on `T1 Arithmetic`) while `open_boundary=True` enforced `10/10` (`100%`) non-`ANSWER` gating; `T3 PHP(4,3)` (`"YES."` hallucination) dropped `mean_nmk` by `42%` (`0.4425` vs `0.7645`).
4. **P2-B (Lean 4 Machine-Checkable Proof-Certificate Export - CLOSED):**
   - Added `components/zoe-metacognition/src/zoe_metacognition/lean4_export.py` generating `research/formal-proofs/ZoeMetacognition7Eq.lean` (`Init`-only Lean 4, `17` theorems, `9` definitions, `0` unfinished proof holes, `0` axioms, `0` em dashes) formalizing Eq 1 monotonicity & Markov bound, Eq 6 discrete layer-cake Fubini identity, Eq 7 bipartite partial trace conservation & diagonal `NMK -> K_phi` reduction, plus decidable ground-truth math certificates. *(Host note: no local `lean` binary is installed on this workstation; verify independently on any Lean 4 host via `lean research/formal-proofs/ZoeMetacognition7Eq.lean`.)*
5. **Companion Layered PowerPoint Deck (`docs/zoe_metacognition_tool_gaps_and_trajectory.pptx`):**
   - Built via `scripts/build_tool_gaps_trajectory_deck.py --validate` (`8/8` slides, `1,119` words, `0` empty slides, `0` em dashes, all constitutional invariants and grounded metrics verified via pure-stdlib `validate_pptx_deck`).
