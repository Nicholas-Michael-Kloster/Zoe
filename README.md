<div align="center">

<a href="desktop/README.md"><img src="assets/branding/zoe-github-social-preview-1280x640.png" alt="Zoe by Nuclide Research" width="100%" /></a>

<p align="center">
  <img src="https://komarev.com/ghpvc/?username=Ablation-Tool&color=grey" alt="Profile views">
</p>

# Zoe

**A local AI assistant, unified desktop workbench, and Operational Metacognition control engine that measures whether an LLM actually knows the answer before it speaks.**

[Install](#quickstart) · [Desktop App](desktop/README.md) · [How the Math Works](#how-zoe-uses-operational-metacognition) · [Use with ABL∀TION](#using-zoe-with-ablation) · [Releases (`v1.1.0`)](https://github.com/Nicholas-Michael-Kloster/Zoe/releases) · [Full Technical Archive (`Zoe-Master`)](https://github.com/Nicholas-Michael-Kloster/Zoe-Master) · [Website](https://www.nuclide-research.com/zoe)

</div>

---

<table>
<tr>
<td align="center" width="50%">
<a href="desktop/README.md"><img src="assets/showcase/zoe-unified-desktop-tour.gif" alt="Zoe Unified Desktop tour across Talk to Zoe, Proof Drawer, 9-Sister Inspector, Archival Bone theme, Live Brain X-Ray, and local service stack" width="100%" /></a><br/>
<sub><strong>Zoe Unified Desktop</strong> · Local chat, proof drawer, live brain X-ray, and stack controls</sub>
</td>
<td align="center" width="50%">
<a href="https://nicholas-michael-kloster.github.io/Zoe/"><img src="assets/showcase/zoe-3d-brain-observatory-tour.gif" alt="Dorothy 3D Human Brain Observatory WebGL2 viewer with synced MNI152 MRI clipping and biomechanics" width="100%" /></a><br/>
<sub><strong>Dorothy 3D Brain Observatory</strong> · Interactive WebGL2 anatomy and MNI152 MRI slicing</sub>
</td>
</tr>
</table>

## Quickstart

Requires **Python 3.10+** (zero required third-party dependencies for the CLI and white-box gate).

```bash
# 1. Install Zoe from source (or download the wheel / desktop archive from Releases)
git clone https://github.com/Nicholas-Michael-Kloster/Zoe.git && cd Zoe
./install.sh

# 2. Run the white-box confidence gate offline (< 1 ms, $0)
zoe gate --preset tail100k

# 3. Verify your environment and launch the Unified Desktop app
zoe check
zoe start
```

Real output from `zoe gate --preset tail100k`:

```text
Zoe White-Box Gate v1.1.0
  Preset         : tail100k (Decisive 85% winner with 15% probability dust across 100,000 tail tokens (Shannon inflates to ~3.1 bits; A_0.16 stays 1 and Phi_4 stays 0.85))
  Verdict        : COMMIT_LOCAL
  Vocab / p_max  : N=100001 | p_max=0.8500
  A_tau (tau=0.16): 1 viable options
  Sharpness Phi4 : 0.8500 (threshold >= 0.60)
  Calibrated P   : 1.0000 (RBF-SVM + Platt + PAVA isotonic)
  Shannon H(p)   : 3.1013 bits (comparison only)
  Reason         : One sharp option above tau=0.16 (A_tau=1, Phi_4=0.8500 >= 0.60, D_K=0.0000 <= 0.24, P_cal=1.0000). Safe for zero-cost local commit.
```

Portable desktop archives for **Linux**, **Windows**, and **macOS** plus the standalone Python wheel (`zoe_ai-1.1.0-py3-none-any.whl`) are published on the [GitHub Releases](https://github.com/Nicholas-Michael-Kloster/Zoe/releases) page.

---

## What Zoe Does

Zoe is **not** a new LLM. Zoe is a standalone local AI assistant, unified desktop workbench, and Operational Metacognition control engine that wraps existing language models (`Qwen`, `Gemma`, `Llama`, `SmolLM2`, or opt-in cloud models) so they stop guessing blindly. You do **not** have to install ABL∀TION to use Zoe (and ABL∀TION installs standalone too); if both are installed on the same machine, they connect automatically.

- **White-Box Pre-Selection Gate (`zoe gate`):** Reads token probability distributions before decoding locks in. Computes exact Accessible Volume $A_\tau(p)$ and zero-`log` quartic sharpness $\Phi_4(p) = M_4^{1/4}$ so a free local model commits when sharp (`COMMIT_LOCAL`), calls a second model family when split (`DELIBERATE`), or stops and requests evidence when flat (`ABSTAIN_ESCALATE`).
- **Unified Local Desktop (`zoe start`):** Single-process local workbench on `127.0.0.1:8770` with Talk to Zoe, Parallel Gist + Verbatim Proof Drawer (`EQ-15`/`EQ-16`), Live Brain X-Ray (`:8080/xray`), Voice Studio (`Whisper` + `Kokoro TTS`), Video Call, Dual-Peer Clara (`:8768`), and local model management.
- **9-Sister Honeycomb Council (`zoe sisters`):** Deterministic zero-token task routing across nine specialized roles (`Zoe`, `Gemma`, `Tosi`, `Mono`, `Tetra`, `Eliza`, `Sage`, `Flora`, `Lumen`) with distinct $(\tau_s, \gamma_s)$ review lenses and SHA-384 receipt chains.
- **Cross-Family Verification (Theorem 15):** Measures ground-truth-independent Brier disagreement $\mathcal{D}_K = \overline{M}_2 - M_2(\bar{p})$ between independent model families (for example local `Qwen4-35B-A3B` vs. `Gemma-4-E4B`) to catch correlated blind spots before an answer reaches the user.
- **Cross-Platform Runtime & Edge Core:** Runs on desktop (`desktop/`), bare-metal `C99`/`C++17`/`Rust` edge kernels (`edge_core/`, `< 1e-12` IEEE-754 parity), mobile (`mobile/android`, `mobile/shared` Swift 6), and `Zoe-GEM OS` (`guiai-lab/`), alongside non-clinical computational research studios (`dorothy-brain-observatory/`, `medical-research/neuro-suite/`).

---

## Why This Is Different

Five concrete properties separate Zoe and ABL∀TION from standard AI wrappers and multi-agent frameworks:

1. **Fixes a math bug that breaks standard AI confidence checks:** Most AI routers either ask an LLM "how confident are you?" (models bluff) or rely on Shannon entropy. On 150,000+ token vocabularies, tiny tail-dust probabilities make a confident `65%` winner read `4.26x` more uncertain than a 3-way tie. Accessible Volume $A_\tau(p)$ and zero-`log` quartic sharpness $M_4^{1/4}$ suppress tail dust at $O(N^{-3})$, lifting routing accuracy from `31.20%` to `93.20%` and cutting unsafe blind commits from `42.20%` to `4.00%` across `3,000` trials.
2. **Catches errors before the model acts, without clone voting:** Running three copies of the same backbone and taking a majority vote amplifies shared blind spots (`Theorem 4`: `70.0% -> 78.4%` error). Zoe intercepts `top_logprobs=16` before committing: exact pigeonhole math ($p_{17} \le 0.0625 < 0.16$) makes $A_{0.16}$ exact without scanning the remaining `151,920` tokens, `EQ-15` groups synonyms in `< 1 ms`, `EQ-16` catches decorative citations in `0.06 ms`, and `THM-15` cross-checks two independent model families (`Qwen4` vs. `Gemma-4`).
3. **Real cloud cost and token savings on engineering work:** Because the gate knows when a free local model already has the answer, `$0` local resolution rises from `17.0%` to `79.0%` on general prompts (`74.7%` fewer cloud calls). In binary reverse engineering with ABL∀TION, Edmonds-Karp min-cut slicing compresses functions by `72.79%`, resolves `80.0%` of tasks locally at `$0`, and cuts paid cloud tokens by `91.26%` (`16,255 -> 1,217`, and up to `96.28%` with the 8-Book Inverse Spine).
4. **Commodity hardware and local data privacy:** The same control math compiles to zero-heap `C99`, `C++17`, and `Rust` kernels using `< 45 MiB` of RAM (`< 1e-12` parity with Python), runs local `Qwen4-35B-A3B` on a laptop, and pairs with Lab Vault local redaction and 39+ ISA offline binary dissection so proprietary binaries and research data never leave your machine.
5. **Verifiable, not guesswork:** Anyone can clone the repositories and independently verify `46/46` zero-residual SymPy proofs, `646/646` ABL∀TION cyber-physical tests, `108` SHA-384-sealed evidence suites (including preserved negative controls), and `41` papers offline in seconds.

---

## How Zoe Uses Operational Metacognition

Standard Shannon entropy fails on modern 50,000 to 250,000 token vocabularies because tiny tail probabilities inflate entropy even when the model is 85% sure of one answer. Zoe replaces Shannon entropy with the **Accessible Volume** and **Layer-Cake Generating Functional**:

$$
A_\tau(p) = \left|\{x \in X : p(x) > \tau\}\right| = \sum_{x \in X} \mathbf{1}[p(x) > \tau], \qquad \mathcal{K}_\phi(p) = \int_0^1 \phi'(\tau)\,A_\tau(p)\,d\tau
$$

| Measure | What It Detects | Operational Action |
|:---|:---|:---|
| **$A_\tau(p)$ (Accessible Volume)** | Counts how many genuinely viable candidate tokens clear threshold $\tau$ (exact from Top-$16$ logprobs at $\tau = 0.16$ by the Pigeonhole Principle) | `1` = single candidate; `>= 2` = competing paths; `0` = abstain |
| **$\Phi_4(p) = (\sum p_i^4)^{1/4}$** | Zero-`log` $1$-Lipschitz sharpness immune to 100k-token tail dust | Commits locally when $A_{0.16}=1$ and $\Phi_4 \ge 0.60$ |
| **$\mathcal{D}_K$ (Theorem 15 Brier Disagreement)** | Measures divergence across two independent model families without needing ground truth | Flags conflicts (`CONFLICT_ALERT`) when $D_K > 0.24$ |
| **$\Delta V_{\text{cite}}$ (`EQ-16` Counterfactual Audit)** | Checks whether removing a cited source actually changes the model's answer | Strips decorative or unsupported citations before display |

In verified benchmarks across 100 prompts on a 151,936-token vocabulary, Zoe's local gate increased zero-cost local resolution from `17.0%` to `79.0%` (`74.7%` fewer cloud calls); in Two-Gear white-box evaluation it delivered an `18.96x` latency speedup (`421.31s -> 22.22s`) with `0` wrong commits.

---

## Using Zoe with ABL∀TION

Paired with **[ABL∀TION](https://github.com/Nicholas-Michael-Kloster/ablation)** (Nuclide Research's 39+ ISA offline binary analyzer), Zoe brings white-box math gating directly into reverse engineering:

```bash
# Run offline Gear-1 + Edmonds-Karp CFG crux slicing + Zoe white-box gate on any binary
ablation zoe-re /usr/bin/true --offline --max-functions 1 --no-color
```

```text
Zoe+Ablation RE: true (x86_64) analyzed=1 local_commits=0 escalations=0 merkle=5138cdb1f6f81c4a...
  0x2850 0x2850: action=OFFLINE_GEAR1_COMMIT label=OFFLINE slice_cut=54.41% suppressed_traces=0
```

1. **ABL∀TION** lifts and slices the binary using Edmonds-Karp max-flow/min-cut, stripping boilerplate blocks (`72.79%` mean crux compression).
2. **Zoe's White-Box Gate** scores the local model's confidence on each slice. Routine functions resolve locally at `$0` (`80.0%` zero-paid-call rate across 30 stripped-binary tasks); only genuinely ambiguous functions escalate upstream, cutting paid tokens by **`91.26%`** (`16,255 -> 1,217`).

---

## CLI Commands

| Command | Purpose |
|:---|:---|
| `zoe start [--port 8770]` | Launch the Zoe Unified Desktop app on loopback |
| `zoe gate [--preset tail100k \| --probs 0.85,0.10,0.05]` | Run the calibrated offline white-box gate (`COMMIT_LOCAL` / `DELIBERATE` / `ABSTAIN_ESCALATE`) |
| `zoe bandpass [--json]` | Run Paper `#40` Cluster-Quotiented Bandpass KKT (`0.0%` tail leak, Vendi diversity, Theorem 4 clone guard) |
| `zoe verify-protocol [--demo \| --cipher "{Nb}Kab"]` | Run Paper `#41` Galois-Kinded SPDL & Abelian Diffie-Hellman Dolev-Yao protocol verifier |
| `zoe spine [--demo \| --cfg-json <path>]` | Run the self-contained 8-Book Computer Science Inverse-Reasoning Spine (`Zuse`, `Leighton`, `Hromkovic`, `Nielson`, `Shapiro`, `Halbwachs`, `Cosnard`, `CRC`) |
| `zoe sisters "<task>"` | Route a task across the 9-Sister Honeycomb Council (`0` cloud tokens) |
| `zoe check` | Verify Python, white-box gate, Paper `#40`/`#41`/Spine self-tests, desktop runtime, and local loopback services |
| `zoe list` / `zoe gem list` / `zoe clara --serve` | Access extended GEM workbench and Dual-Peer Clara subcommands (when `guiai-lab` is installed) |

---

## Documentation, Verification & Research Archive

This repository holds the full executable software tree, proofs, and evidence suites. For a structured book-length technical breakdown across all 26 repositories, 108 evidence suites, and 41 papers, see **[Nicholas-Michael-Kloster/Zoe-Master](https://github.com/Nicholas-Michael-Kloster/Zoe-Master)**.

| Document | Contents |
|:---|:---|
| [`desktop/README.md`](desktop/README.md) | Unified Desktop app features, keyboard shortcuts, and API endpoints |
| [`edge_core/README.md`](edge_core/README.md) | Bare-metal `C99` / `C++17` / `Rust` `< 1e-12` parity kernels |
| [`docs/INDEX.md`](docs/INDEX.md) | Complete 9-shelf documentation library |
| [`docs/METACOGNITION.md`](docs/METACOGNITION.md) | Operational Metacognition math, theorems, and runtime gates |
| [`docs/NINE-SISTERS.md`](docs/NINE-SISTERS.md) | All 9 canonical sisters, hex seats, and $(\tau_s, \gamma_s)$ profiles |
| [`docs/CONSTITUTION.md`](docs/CONSTITUTION.md) | Epistemic invariants (`measurement != evidence != belief update != action`) |
| [`docs/MONOREPO.md`](docs/MONOREPO.md) | Monorepo layout, provenance, and `evidence/` / `assets/` structure |
| [`docs/RESEARCH-CHRONICLE.md`](docs/RESEARCH-CHRONICLE.md) | Chronological build history across Eras 1-5 and `research-drafts` |
| [`docs/CREATIVE-GALLERY.md`](docs/CREATIVE-GALLERY.md) | Creative gallery kept separate from scientific figures |
| [`research/presentations/README.md`](research/presentations/README.md) | Sealed technical slide decks and visual anthology |
| [`docs/SHOWCASE-ARCHIVE.md`](docs/SHOWCASE-ARCHIVE.md) | Previous full-length repository profile and extended study tables |

<details>
<summary><strong>Offline Verification Suite (Zero Cloud Tokens)</strong></summary>

```bash
pytest tests/test_zoe_cli_package.py                     # CLI & white-box gate unit suite
python3 scripts/verify_metacognition_proof_packet.py     # 6/6 referee packet offline (< 6s)
python3 scripts/metacog_gate/zoe_two_gear_gate.py --self-test
bash edge_core/verify_all_edge.sh                        # C99 / C++17 / Rust < 1e-12 parity
sha256sum -c evidence/renaissance-orbit/SHA256SUMS.orbit # 47/47 sealed evidence OK
```

</details>

---

<div align="center">

*Zoe (Nuclide Research) by **Nicholas Michael Kloster**, built in tribute to **Gary** and **Dorothy McEwen Kildall** ("Metacognition is achieved.").*

*Non-clinical computational research software (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).*

[GPL-3.0 License](LICENSE) · [Notice](NOTICE) · [Constitution](docs/CONSTITUTION.md) · [Sponsors](docs/SPONSORS.md)

</div>
