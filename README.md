<div align="center">

<a href="desktop/README.md"><img src="assets/branding/zoe-github-social-preview-1280x640.png" alt="Zoe by Nuclide Research" width="100%" /></a>

# Zoe

**Checks whether a language model actually knows the answer before it replies, and runs a local AI workbench built around that check.**

[Quick start](#quick-start) · [The confidence gate](#the-confidence-gate) · [The workbench](#the-local-workbench) · [What's in this repo](#whats-in-this-repo) · [Tests](#tests-and-verification) · [Docs](#documentation) · [Website](https://www.nuclide-research.com/zoe)

</div>

<table>
<tr>
<td align="center" width="50%">
<a href="desktop/README.md"><img src="assets/showcase/zoe-unified-desktop-tour.gif" alt="Zoe desktop workbench: chat, proof drawer, live model X-ray, and service controls" width="100%" /></a><br/>
<sub><strong>Zoe desktop workbench</strong> · local chat, proof drawer, live model X-ray</sub>
</td>
<td align="center" width="50%">
<a href="https://nicholas-michael-kloster.github.io/Zoe/"><img src="assets/showcase/zoe-3d-brain-observatory-tour.gif" alt="Dorothy 3D brain observatory with MRI slicing" width="100%" /></a><br/>
<sub><strong>Dorothy 3D Brain Observatory</strong> · open it in your browser</sub>
</td>
</tr>
</table>

## Overview

Zoe is not a language model. It reads the token probabilities that a model has already computed and decides whether the answer can be trusted before anyone sees it. If the probabilities are settled, a free local model answers. If they are split, Zoe asks a model from a different family to cross-check. If the model is guessing, Zoe stops and escalates.

This repository is a monorepo with three layers:

1. **The confidence gate** (`zoe_cli/`): a small Python package with no dependencies, plus C99 and Rust ports. It runs anywhere.
2. **The local workbench** (`desktop/`, `guiai-lab/`, `components/Zoe-Autonomy/`): a desktop app that wraps local and cloud models, voice, research tools, and the 3D brain atlas, all gated per turn and served on loopback only.
3. **Research, apps, and studios**: papers, a visual archive, mobile apps, a brain atlas, science and creative studios, and earlier standalone projects imported with their history.

## Quick start

Requires Python 3.10 or newer.

```bash
git clone https://github.com/Nicholas-Michael-Kloster/Zoe.git && cd Zoe
./install.sh                 # pip install -e . and the guiai-lab package

zoe gate --preset tail100k   # score a built-in probability distribution
zoe crystals --query gsm8k_0027  # 0-token SLEEP_CALM lookup across 44 SHA-384 crystals
zoe csk4                     # Lever-4 CSK4 FP16/INT4 cliff rescue + CRC-32C tamper proof
zoe mach6 --sessions 65536   # 16-byte Quarter-L1 C99 Mach v6 live oracle & swap probe
zoe scale10t --rung ladder   # 1B -> 1T -> 10T compositional Kronecker-CSK4 & AAGS engine
zoe helix --layers 1         # Trillion Helix Performance Braiding (16.78T 1L / 100.66T 6L)
zoe bio-helix --e-stage 1000 # Bio-Helix: 1.0 Trillion cooperative braided experts in 1 layer
zoe check                    # self-tests plus a probe of local services
zoe start                    # open the workbench at 127.0.0.1:8770
```

`zoe gate` and `zoe check` need nothing beyond Python. `zoe start` needs a clone of this repository, because it runs `desktop/zoe_desktop.py`.

## The confidence gate

Shannon entropy, the usual uncertainty measure, misreads modern vocabularies of 100,000+ tokens. A model that is 85% sure of one token, with the other 15% spread thinly over 100,000 tokens, scores 3.1 bits, which reads as heavy uncertainty.

Zoe counts how many tokens are actually in contention. That count is the **accessible volume**:

$$A_\tau(p) = \left|\{x : p(x) > \tau\}\right|$$

It combines that count with two more signals:

| Signal | Measures | Default |
| :--- | :--- | :--- |
| $A_\tau(p)$ | Tokens above the threshold $\tau$ | $\tau = 0.16$ |
| $\Phi_4(p) = (\sum p_i^4)^{1/4}$ | How peaked the distribution is, ignoring the long tail | commit needs $\ge 0.60$ |
| $D_K$ | Brier disagreement between two model families, with no ground truth needed | commit needs $\le 0.24$ |

The verdict rule:

| Verdict | Condition | Action |
| :--- | :--- | :--- |
| `COMMIT_LOCAL` | $A_\tau = 1$, $\Phi_4 \ge 0.60$, $D_K \le 0.24$ | Let the local model answer |
| `DELIBERATE` | Two or more tokens compete, or the check fails | Cross-check with another model family |
| `ABSTAIN_ESCALATE` | $A_\tau = 0$ | Stop and escalate |

At $\tau = 0.16$, the top 16 logprobs determine $A_\tau$ exactly. No token outside the top 16 can exceed $1/16 = 0.0625$, so no full-vocabulary scan is needed.

```text
$ zoe gate --preset tail100k
Zoe White-Box Gate v1.1.0
  Preset         : tail100k (Decisive 85% winner with 15% probability dust across 100,000 tail tokens (Shannon inflates to ~3.1 bits; A_0.16 stays 1 and Phi_4 stays 0.85))
  Verdict        : COMMIT_LOCAL
  Vocab / p_max  : N=100001 | p_max=0.8500
  A_tau (tau=0.16): 1 viable options
  Sharpness Phi4 : 0.8500 (threshold >= 0.60)
  Calibrated Conf: 1.0000 (zoe-metacog-calibration/v1)
  Shannon H(p)   : 3.1013 bits (comparison only)
  Reason         : One sharp option above tau=0.16 (A_tau=1, Phi_4=0.8500 >= 0.60, D_K=0.0000 <= 0.24, P_cal=1.0000). Safe for zero-cost local commit.
```

Pass your own distribution with `--probs 0.85,0.10,0.05`, add a second model's distribution with `--peer-probs`, or use `--top-k --vocab-size N` for truncated logprobs. The calibrated confidence comes from a small isotonic table shipped in `zoe_cli/data/`, not from a validated probability model. The math, theorems, and benchmark history are in [docs/METACOGNITION.md](docs/METACOGNITION.md).

The same gate is implemented in zero-heap C99 and Rust in `edge_core/` ([README](edge_core/README.md)), checked against the Python version to within 1e-12.

## The local workbench

`zoe start` opens the Zoe desktop: a single Python process that serves a web UI on `127.0.0.1:8770` inside a GTK/WebKit window, or a browser app window as a fallback. It groups its panes into four spaces:

- **Zoe:** chat with an in-process local model (Qwen2.5-0.5B by default), a proof drawer showing each answer's evidence and gate verdict, voice input (faster-whisper), and speech (Kokoro).
- **Research:** a live view of the model's probabilities and equations, the Dorothy 3D brain, a documentation browser, and research labs.
- **ABL∀TION:** a hub for the separate reverse-engineering tool when it is installed.
- **GEM OS & Devices:** service controls, health checks, and device bridges.

A model router (`desktop/zoe_model_router.py`) covers local models, Ollama on `:11434`, and opt-in cloud providers. Cloud escalation stays off unless you turn it on. Every route is bound to loopback and checks the Host and Origin headers.

Some panes talk to optional companion services: voice on `:8766` and `:8767`, video call on `:8769`, Clara on `:8768`, and a local LLM on `:8080`. Several of these start from checkouts outside this repository, so on a fresh machine those panes show the service as offline. `zoe start --status` lists what is running. See [desktop/README.md](desktop/README.md) for every pane, route, and launcher, and for the Linux, Windows, and macOS packages.

### Extended CLI and GEM

Any `zoe` subcommand beyond the core ones is forwarded to `guiai-lab` ([README](guiai-lab/README.md)):

```bash
zoe list                 # the registered components and whether each is present
zoe launch <id>          # open one of them
gem demo --output /tmp/gem-demo   # render and verify a sample GEM scene
```

**GEM** here means the project's Geometric Environment Manager ([GEM.md](guiai-lab/GEM.md)). It turns bounded JSON drawings into SVG, PNG, and GEM VDI metafiles, then checks their geometry arithmetically. It is inspired by Digital Research's 1985 GEM desktop. It is not an emulator and contains none of the original code.

### Autonomy and metacognition engine

- [`components/Zoe-Autonomy/`](components/Zoe-Autonomy/README.md): the perception, decision, reflection, and action loop, with the `OperationalMetacognition` implementation (`zoe-autonomy` CLI).
- [`components/zoe-metacognition/`](components/zoe-metacognition/README.md): a stateless wrapper with a `zoe-metacog` CLI and an MCP server exposing 14 `meta_*` tools.
- [`components/next-token-predictability/`](components/next-token-predictability/README.md): the original accessible-volume research, saved distributions, and verification scripts.

## What's in this repo

| Path | What it is | Status |
| :--- | :--- | :--- |
| `zoe_cli/` | The `zoe` command and the confidence gate | Works anywhere, stdlib only |
| `edge_core/`, `poetic-resonance-engine/` | C99, C++, and Rust ports of the gate math plus the Zoe-1 in-loop C99 sampler (`edge_core/zoe_sampler_bridge.py`) | Parity-tested |
| `desktop/` | The workbench server, UI, model router, single-process Zoe-1 unified runtime (`desktop/zoe_unified_runtime.py`, `zoe1-unified-runtime/v3.0` with 5 modular F16 GGUF LoRAs including `lumen_voice`, C99 `libzoe_edge.so`, OpenAI `/v1/chat/completions` `logprobs`, bounded GBNF 15-tool grammar, local `zoe1-neural` and `zoe1-body` silent WAV studio, and `zoe1-model-bundle/v3.0` SHA-384 sealing of `voice_genome.json`), and packaging | Works locally; some services need separate checkouts |
| `guiai-lab/` | GEM, the extended `zoe` CLI, and many views and studios | Core works; much is prototype |
| `components/` | 60 parts: the autonomy and metacognition engine, GEM hosts, AI-security tools, research archives, and stubs for separately licensed tools | Mixed; see [docs/MONOREPO.md](docs/MONOREPO.md) |
| [`dorothy-brain-observatory/`](dorothy-brain-observatory/README.md) | Offline WebGL2 brain atlas built from population templates (MNI152, AAL, CIT168) | Published to GitHub Pages |
| [`mobile/`](mobile/README.md) | Android app (beta), iOS SwiftUI source, Windows Trinity app, a Java Card simulator | Android builds; iOS is source only |
| `companions/` | Vendored copies of zoe-voice, the acoustic bridge, and creative toys ([manifest](companions/MANIFEST.json)) | Working, tied to a local setup |
| [`medical-research/neuro-suite/`](medical-research/neuro-suite/README.md) | CLI and GUI for trial search, drug-interaction checks, and MRI diffs over public APIs | Working; not medical advice |
| `zoe-cephalopod-embodiment/`, `zoe-morphogenesis/`, `zoe-body-studio/`, `zoe-cellgemma-mech/` | Procedural body, CAD, and simulation studios | Design exercises, not validated hardware |
| `zoe-couture-printable/`, `zoe-atelier-cgi/`, `zoe-dmanus5/`, `zoe-university-odyssey/` | Creative mesh generators and an open-access paper harvester | Showcase; outputs committed |
| `research/` | Papers, LaTeX sources, the visual archive, and slide decks ([papers](research/papers/README.md), [presentations](research/presentations/README.md)) | Archive; not peer reviewed |
| `singularity/` | A dashboard for the author's own local services | Machine-specific |
| `docs/`, `evidence/`, `scripts/`, `tests/` | Documentation, regenerated results with checksums, verifiers, and test suites | See below |
| `assets/`, `config/`, `tools/` | Images and branding, system manifests, research harnesses | |

[ABL∀TION](https://github.com/Nicholas-Michael-Kloster/ablation), Nuclide Research's AI-assisted reverse-engineering framework, is a separate project. Zoe runs without it. When both are installed, the workbench connects to it automatically.

## Tests and verification

```bash
pip install -e ".[dev]"
pytest tests/test_zoe_cli_package.py                      # CLI and gate
pytest tests/test_zoe_sampler_bridge.py tests/test_zoe_unified_runtime.py tests/test_zoe1_v2_pipeline.py tests/test_zoe1_blind_audit.py  # Zoe-1 C99 sampler, GGUF embedder, F16 LoRAs, bounded GBNF, unified v3.0 runtime
bash edge_core/verify_all_edge.sh                         # C99 (41/41 + 41/41) / ARM64 / Rust (15/15 + 4/4) match Python
python3 scripts/verify_metacognition_proof_packet.py      # offline proof packet (needs numpy, matplotlib)
sha256sum -c evidence/renaissance-orbit/SHA256SUMS.orbit  # sealed source and evidence hashes
```

Each subproject under `components/`, `mobile/`, `companions/`, and the studio folders has its own tests; run them from that folder. Most `scripts/verify_*.py` files rewrite their JSON output in `evidence/` when they run. The checksums detect tampering; they do not prove a claim.

## Documentation

| Document | Contents |
| :--- | :--- |
| [docs/INDEX.md](docs/INDEX.md) | Map of every document in the repo |
| [docs/METACOGNITION.md](docs/METACOGNITION.md) | The accessible-volume math, theorems, and verifiers |
| [docs/CAPABILITY-ATLAS.md](docs/CAPABILITY-ATLAS.md) | Each claim linked to its code, tests, and evidence |
| [docs/CONSTITUTION.md](docs/CONSTITUTION.md) | Design rules, starting with `measurement != evidence != belief update != action` |
| [docs/MONOREPO.md](docs/MONOREPO.md) | Which projects were imported, from where, and at which revision |
| [docs/RESEARCH-CHRONICLE.md](docs/RESEARCH-CHRONICLE.md) | Build history |
| [docs/NINE-SISTERS.md](docs/NINE-SISTERS.md) | The nine reviewer personas used by `zoe sisters` |
| [docs/CREATIVE-GALLERY.md](docs/CREATIVE-GALLERY.md) | Creative work, kept separate from scientific figures |
| [research/presentations/README.md](research/presentations/README.md) | Slide decks and the visual anthology |
| [desktop/README.md](desktop/README.md) | Workbench panes, routes, and desktop packages |

A book-length technical archive covering related repositories is at [Zoe-Master](https://github.com/Nicholas-Michael-Kloster/Zoe-Master).

---

<div align="center">

*Zoe (Nuclide Research) by **Nicholas Michael Kloster**, built in tribute to **Gary** and **Dorothy McEwen Kildall** ("Metacognition is achieved.").*

*Non-clinical computational research software (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).*

[GPL-3.0 License](LICENSE) · [Notice](NOTICE) · [Constitution](docs/CONSTITUTION.md) · [Sponsors](docs/SPONSORS.md)

</div>
