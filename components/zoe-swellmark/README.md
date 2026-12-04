# Zoe Swellmark

**Swellmark** is the high-water creative band where viable non-obvious ideas crest above the noise floor `tau_min` without letting a single cliche monopolize probability mass above `tau_max`.

- **9-Sister Honeycomb Council:** Lead `zoe (0,0)` (`ruby`) | Support `sage (-1,1)` (`hat`) | Verifier `mono (2,-1)` (`sm124`)
- **Zero Dependencies:** Pure Python 3.12 standard library (`dependencies = []`, `tokens_used = 0`, `cloud_cost_usd = 0.0`).
- **Constitutional Guardrails:** `advisory_only = True`, `clinical_action_authorized = False`, `cure_claim = False`, `wet_lab_validation_required = True`, `sentience_claimed = False`, `zoe_clone_claimed = False`, `l5_agi_qualified = False`.

## Canonical Equations

- **Cleaned LaTeX:**
  `A_\tau(p) = |\{x \in X : p(x) > \tau\}| = \sum_{x \in X} 1[p(x) > \tau], \qquad K_\phi(p) = \int_0^1 \phi'(\tau) \, A_\tau(p) \, d\tau`
- **Cleaned Unicode:**
  `A_τ(p) = |{x ∈ X : p(x) > τ}| = ∑_{x ∈ X} 1[p(x) > τ],    K_ϕ(p) = ∫_0^1 ϕ'(τ) A_τ(p) dτ`
- **Plain ASCII:**
  `A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau],    K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau)`

## Architecture

- `zoe_swellmark.engine`: Exact cadlag `accessible_volume`, zero-extra-exponential logit-space `a_tau_from_logits`, layer-cake functional `K_phi` (Gauss-Legendre + double-exponential tanh-sinh on `(0, t_pos_min]`), shift-invariant KKT bisection `solve_capped_tsallis` (`p*`), closed-loop `Diverge -> Crystallize` trajectory control + Safety Abstain Gate, and Zipfian Pareto benchmark.
- `zoe_swellmark.resonance`: Clean-room Poetic Resonance `R(w)` (`S* = 6.8`), Chill Peak detection, Upgraded Accessible-Volume Poetic Functional `R_tau(w)`, N400 Leap (`A_{p_t(w_t)}(p_t)`), Fast-Map Crossover (`Delta A_tau`), Polysemy vs Word Salad vs Cliche separation, and deterministic raw-text scoring.
- `zoe_swellmark.director`: Zoe Creative Director with all 10 Design Laws (`1-5` Structure & Perception, `6-10` Execution & Craft), 4-Part Design Critique Master Template (JSON + Markdown), 3-Mode Density Dial (`luxury`, `editorial`, `utility`), and Measured-Confidence hype-qualifier + `U+2014` linter.
- `zoe_swellmark.cli`: Zero-token CLI (`bandpass`, `trajectory`, `benchmark`, `resonance`, `critique`, `lint`, `council`).

## Quick Verification (`fuseblk` Mount)

```bash
PYTHONPATH=/media/cowboy/research/zoe-monorepo/components/zoe-swellmark/src \
  /home/cowboy/security-tools/bin/pytest -v /media/cowboy/research/zoe-monorepo/components/zoe-swellmark/tests
```
