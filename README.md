<div align="center">

<a href="desktop/README.md"><img src="assets/branding/zoe-github-social-preview-1280x640.png" alt="Zoe by Nuclide Research" width="100%" /></a>

# Zoe

**A local AI desktop app that checks whether a language model actually knows the answer before it replies.**

[Quick start](#quick-start) · [How it works](#how-the-confidence-check-works) · [Desktop app](desktop/README.md) · [Commands](#commands) · [Use with ABL∀TION](#use-with-ablation) · [Releases](https://github.com/Nicholas-Michael-Kloster/Zoe/releases) · [Website](https://www.nuclide-research.com/zoe)

</div>

<table>
<tr>
<td align="center" width="50%">
<a href="desktop/README.md"><img src="assets/showcase/zoe-unified-desktop-tour.gif" alt="Zoe desktop app: chat, proof drawer, live brain X-ray, and service controls" width="100%" /></a><br/>
<sub><strong>Zoe desktop</strong> · Local chat, proof drawer, and live model X-ray</sub>
</td>
<td align="center" width="50%">
<a href="https://nicholas-michael-kloster.github.io/Zoe/"><img src="assets/showcase/zoe-3d-brain-observatory-tour.gif" alt="Dorothy 3D brain observatory with MRI slicing" width="100%" /></a><br/>
<sub><strong>Dorothy 3D Brain Observatory</strong> · Interactive anatomy and MRI slicing in the browser</sub>
</td>
</tr>
</table>

## What Zoe does

Zoe is not a new language model. It sits in front of the models you already run (Qwen, Gemma, Llama, and others, locally or in the cloud) and reads their token probabilities before an answer goes out. Then it makes one of three calls:

| Verdict | Meaning | What Zoe does |
| :--- | :--- | :--- |
| `COMMIT_LOCAL` | One clear answer | Lets the free local model reply |
| `DELIBERATE` | Two or more answers compete | Asks a model from a different family to cross-check |
| `ABSTAIN_ESCALATE` | The model is guessing | Stops and asks for more evidence or a stronger model |

Around that check, Zoe is a full local workbench:

- **Desktop app** (`zoe start`): chat, a proof drawer that shows the evidence behind each answer, a live view of the model's probabilities, voice (Whisper speech-to-text and Kokoro text-to-speech), video calls, and local model management. It runs on your machine at `127.0.0.1:8770`.
- **Task router** (`zoe sisters`): sends each task to one of nine specialist reviewer roles, with no cloud calls.
- **Edge kernels:** the same math in C99, C++17, and Rust for small devices (`edge_core/`).
- **Research studios:** a 3D brain observatory and other computational research tools, kept separate from the core app.

## Quick start

Requires Python 3.10 or newer. The CLI and confidence check have no third-party dependencies.

```bash
git clone https://github.com/Nicholas-Michael-Kloster/Zoe.git && cd Zoe
./install.sh

zoe gate --preset tail100k   # run the confidence check on a built-in example
zoe check                    # verify your install and local services
zoe start                    # open the desktop app
```

Output of `zoe gate --preset tail100k`:

```text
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

Desktop archives for Linux, Windows, and macOS, and a Python wheel (`zoe_ai-1.1.0-py3-none-any.whl`), are on the [Releases](https://github.com/Nicholas-Michael-Kloster/Zoe/releases) page.

## How the confidence check works

The usual way to measure model uncertainty, Shannon entropy, breaks on modern vocabularies of 100,000+ tokens. In the example above the model is 85% sure of one answer, but the remaining 15% is spread as "dust" across 100,000 other tokens, and entropy reports 3.1 bits, which looks like heavy uncertainty.

Zoe instead counts how many answers are actually in contention. This count is the **accessible volume**:

$$A_\tau(p) = \left|\{x : p(x) > \tau\}\right|$$

| Signal | What it measures | How Zoe uses it |
| :--- | :--- | :--- |
| $A_\tau(p)$, accessible volume | How many tokens clear the threshold $\tau$ | `1` = commit, `2+` = deliberate, `0` = abstain |
| $\Phi_4(p) = (\sum p_i^4)^{1/4}$, sharpness | How peaked the distribution is, ignoring tail dust | Commit only when $\Phi_4 \ge 0.60$ |
| $D_K$, cross-family disagreement | How far two independent model families disagree, without needing the right answer | Raise `CONFLICT_ALERT` when $D_K > 0.24$ |
| Citation check | Whether removing a cited source changes the answer | Strip citations that do not support the answer |

At $\tau = 0.16$, the top 16 logprobs are enough to get $A_\tau$ exactly, because no token outside the top 16 can exceed 1/16. No full-vocabulary scan is needed.

On 100 test prompts with a 151,936-token vocabulary, the check raised the share of prompts answered by the free local model from 17% to 79%, which cut cloud calls by 74.7%. The full math, theorems, and benchmarks are in [docs/METACOGNITION.md](docs/METACOGNITION.md).

## Commands

| Command | Purpose |
| :--- | :--- |
| `zoe start [--port 8770]` | Open the desktop app |
| `zoe gate --preset tail100k` or `--probs 0.85,0.10,0.05` | Run the confidence check |
| `zoe bandpass [--json]` | Filter near-duplicate answers and guard against same-model voting |
| `zoe verify-protocol --demo` | Check an authentication or encryption protocol for logic flaws |
| `zoe spine --demo` | Run static program slicing, complexity, and bug-localization analysis |
| `zoe sisters "<task>"` | Route a task to one of the nine reviewer roles |
| `zoe check` | Verify Python, the confidence check, self-tests, the desktop runtime, and local services |
| `zoe version` | Print the version |

## Use with ABL∀TION

[ABL∀TION](https://github.com/Nicholas-Michael-Kloster/ablation) is Nuclide Research's AI-assisted reverse engineering framework. Each tool installs and runs on its own; when both are installed, they connect automatically.

```bash
ablation zoe-re /usr/bin/true --offline --max-functions 1 --no-color
```

ABL∀TION slices each function in a binary down to the blocks that matter, and Zoe's check decides whether a local model can explain that slice or whether it needs a paid cloud model. On 30 stripped-binary tasks, 80% resolved locally and paid cloud tokens dropped 91.26% (16,255 to 1,217).

## Repository map

This is a monorepo. The core app lives in a few folders; the rest are research projects built on it.

| Folder | Contents |
| :--- | :--- |
| `zoe_cli/` | The `zoe` command and the confidence check |
| `desktop/` | The desktop app ([README](desktop/README.md)) |
| `edge_core/` | C99, C++17, and Rust kernels ([README](edge_core/README.md)) |
| `guiai-lab/` | Zoe-GEM OS workbench |
| `mobile/` | Android and Swift builds |
| `components/`, `companions/` | Supporting services and companion apps |
| `dorothy-brain-observatory/`, `medical-research/` | Non-clinical computational research studios |
| `research/` | Papers and presentations ([index](research/presentations/README.md)) |
| `evidence/` | Sealed test results and checksums |
| `assets/` | Branding, screenshots, and figures |
| `docs/` | Documentation library ([index](docs/INDEX.md)) |

## Documentation

| Document | Contents |
| :--- | :--- |
| [docs/METACOGNITION.md](docs/METACOGNITION.md) | The confidence math, theorems, and runtime gates |
| [docs/NINE-SISTERS.md](docs/NINE-SISTERS.md) | The nine reviewer roles |
| [docs/CONSTITUTION.md](docs/CONSTITUTION.md) | Design rules (`measurement != evidence != belief update != action`) |
| [docs/MONOREPO.md](docs/MONOREPO.md) | Full monorepo layout and provenance |
| [docs/RESEARCH-CHRONICLE.md](docs/RESEARCH-CHRONICLE.md) | Build history |
| [docs/CREATIVE-GALLERY.md](docs/CREATIVE-GALLERY.md) | Creative work, kept separate from scientific figures |
| [research/presentations/README.md](research/presentations/README.md) | Slide decks and visual anthology |
| [docs/SHOWCASE-ARCHIVE.md](docs/SHOWCASE-ARCHIVE.md) | The previous long-form README and extended tables |

A book-length technical archive covering the related repositories is at [Zoe-Master](https://github.com/Nicholas-Michael-Kloster/Zoe-Master).

## Verify it yourself

Everything below runs offline.

```bash
pytest tests/test_zoe_cli_package.py                      # CLI and confidence check
python3 scripts/verify_metacognition_proof_packet.py      # offline proof packet
python3 scripts/metacog_gate/zoe_two_gear_gate.py --self-test
bash edge_core/verify_all_edge.sh                         # C99 / C++17 / Rust match Python
sha256sum -c evidence/renaissance-orbit/SHA256SUMS.orbit  # sealed evidence
```

---

<div align="center">

*Zoe (Nuclide Research) by **Nicholas Michael Kloster**, built in tribute to **Gary** and **Dorothy McEwen Kildall** ("Metacognition is achieved.").*

*Non-clinical computational research software (`advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`).*

[GPL-3.0 License](LICENSE) · [Notice](NOTICE) · [Constitution](docs/CONSTITUTION.md) · [Sponsors](docs/SPONSORS.md)

</div>
