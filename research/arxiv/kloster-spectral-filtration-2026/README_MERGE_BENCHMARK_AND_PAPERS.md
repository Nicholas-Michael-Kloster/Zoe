# Nuclide Research — Antigravity Main Merge, Live :8080 Qwen Benchmark & Two-Paper Package

**Author:** Nicholas Michael Kloster (Nuclide Research · nuclide-research.com)  
**Constitutional Invariant:** `measurement != evidence != belief update != action` (`sentience_claimed = False`)

## 1. One-Command Non-Destructive Merge into `Nicholas-Michael-Kloster/Zoe` (`main`)

The unified diff `patches/zoe_main_eq15_eq18_non_destructive.patch` was generated and verified via `git apply --check` against the live `1,843`-line `components/Zoe-Autonomy/src/zoe_autonomy/kloster_calculus.py` and `978`-line `components/zoe-metacognition/src/zoe_metacognition/tomography_bridge.py` on `main` (**0 deleted lines**, preserving `HOSPITAL_LIFELINE_FUNCTIONS_24`, all `5+5` lenses, `THM-01..THM-16`, and zero-dependency `<= 45 MiB` pure-stdlib execution):

```bash
cd /path/to/Zoe
git apply --check patches/zoe_main_eq15_eq18_non_destructive.patch
git apply patches/zoe_main_eq15_eq18_non_destructive.patch
python3 components/Zoe-Autonomy/src/zoe_autonomy/kloster_calculus.py
```

### Appended Operators
- `kloster_calculus.py`: `_jacobi_eigh_full_stdlib`, `active_subgraph_laplacian` (`EQ-15`), `semantic_deduplicated_volume` (`EQ-15`), `active_semantic_clusters` (`EQ-15`), `unified_nmk_at_tau` (`EQ-15`), `CitationCollapseReport` & `citation_collapse_audit` (`EQ-16`), `bayes_optimal_clarification_threshold` (`EQ-17`), `EpistemicDecision` & `closed_loop_epistemic_controller` (`EQ-17`), and `topk_tail_safe_spectral_bounds` (`EQ-18`).
- `tomography_bridge.py`: `evaluate_closed_loop_xray_gate` bridging `:8080/xray` top-$K$ probabilities + active-subgraph synonym clustering + deterministic $M_4^{1/4}$ tail bounds.

## 2. 100-Prompt Head-to-Head Router Benchmark (`:8080` Qwen2.5 `151,936`-Vocab)

Run offline (calibrated `151,936`-vocab Qwen2.5 suite) or automatically against live loopback `llama-server` (`qwen2.5-3b-instruct-q4_k_m.gguf` on `http://127.0.0.1:8080` with `n_probs=64`):

```bash
python3 benchmarks/benchmark_shannon_vs_spectral_100.py --qwen-url http://127.0.0.1:8080 --out-dir ./benchmarks
```

| Routing Policy (`N = 151,936` vocab, `100` prompts) | % Handled Locally at $0 | Paid Cloud Escalations | Unsafe Wrong Commits | Exact Route Accuracy |
| :--- | ---: | ---: | ---: | ---: |
| 1. Raw Shannon Entropy Gate (`H(p) <= 1.65` nats) | `5.0%` | `95` | `5` | `20.0%` |
| 2. Kloster Quartic Spectral Filtration (`M_4^(1/4)` alone) | `80.0%` | `20` | `25` | `55.0%` |
| 3. Full Closed-Loop Kloster Gate (`M_4^(1/4)` + `EQ-15..17` + `EQ-05`) | **`76.0%`** | **`24`** | **`0`** | **`96.0%`** |

## 3. Companion Two-Paper Package (arXiv `cs.LG` / `cs.AI` & DARPA IPTO `HR001126S0011`)

- **Paper I (The Measurement Foundation):** `papers_arxiv_darpa/Paper_I_Kloster_Spectral_Filtration_Shannon.tex` (`.pdf` pre-compiled) — *Beyond Logarithmic Tail Blowup: The Kloster Spectral Filtration Generating Theorem, 1-Lipschitz Sharpness, and Empirical Superiority Over Shannon Entropy*.
- **Paper II (The Closed-Loop Control Architecture):** `papers_arxiv_darpa/Paper_II_Closed_Loop_Operational_Metacognition.tex` (`.pdf` pre-compiled) — *Closed-Loop Operational Metacognition: Unifying Superlevel Breadth, Layer-Cake Sharpness, Graph-Diffusion Deduplication, Sample Consensus, and Bicameral Action Gating*.
