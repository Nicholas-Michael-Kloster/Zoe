---
name: zoe-swellmark
description: Mesoscopic Bandpass Creativity Optimization (A_tau, K_phi, Capped-Tsallis p*), Closed-Loop Diverge -> Crystallize control, Clean-Room Poetic Resonance R(w) and R_tau(w), and Zoe Creative Director (10 Design Laws, 4-Part Critique Template, 3-Mode Density Dial, Measured-Confidence linter).
---

# Zoe Swellmark (Zoe Core Skill)

Use **Zoe Swellmark** (`components/zoe-swellmark`) when designing, optimizing, naming, critiquing, or verifying creative exploration and editorial surfaces at zero cloud tokens (`tokens_used = 0`, `advisory_only = True`).

- **9-Sister Honeycomb Council:** Lead `zoe (0,0)` (`ruby`) | Support `sage (-1,1)` (`hat`) | Verifier `mono (2,-1)` (`sm124`)
- **`/teamwork` by Default:** For substantive multi-file builds or refactors, decompose work with `/teamwork` and 9-Sister council routing.

> **Mount constraint (`fuseblk`):** `/media/cowboy/research/zoe-monorepo` resides on `fuseblk` (no POSIX `+x` permission bits). Always invoke scripts and tests explicitly via `/home/cowboy/security-tools/bin/python3` and `/home/cowboy/security-tools/bin/pytest`.

## Canonical Equations

- **Cleaned LaTeX:**
  `A_\tau(p) = |\{x \in X : p(x) > \tau\}| = \sum_{x \in X} 1[p(x) > \tau], \qquad K_\phi(p) = \int_0^1 \phi'(\tau) \, A_\tau(p) \, d\tau`
- **Cleaned Unicode:**
  `A_τ(p) = |{x ∈ X : p(x) > τ}| = ∑_{x ∈ X} 1[p(x) > τ],    K_ϕ(p) = ∫_0^1 ϕ'(τ) A_τ(p) dτ`
- **Plain ASCII:**
  `A_tau(p) = |{x in X : p(x) > tau}| = sum_{x in X} 1[p(x) > tau],    K_phi(p) = int_0^1 phi'(tau) A_tau(p) d(tau)`

## Zero-Token CLI Usage (from `/media/cowboy/research/zoe-monorepo`)

```bash
PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  bandpass --q "2.5,1.9,1.4,0.8,0.3" --alpha 1.75 --lam 0.35 --tau-min 0.02 --tau-max 0.25 --json

PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  trajectory --q "[2.8, 1.9, 1.5, 1.1, 0.7, 0.3]" --t-bridge 3 --t-horizon 6 --json

PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  benchmark --json

PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  resonance --text "Salt wind gathers over quiet stone." --json

PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  critique --title "Amber Tide Atelier" --text "Salt wind gathers over quiet stone." --mode luxury --json

PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  lint --text "Measured telemetry for calm review." --strict --json

PYTHONPATH=components/zoe-swellmark/src /home/cowboy/security-tools/bin/python3 -m zoe_swellmark.cli \
  council --json
```

## Constitutional & Hygiene Invariants

- Non-clinical computational advisory only: `advisory_only=True`, `clinical_action_authorized=False`, `cure_claim=False`, `wet_lab_validation_required=True`, `sentience_claimed=False`, `zoe_clone_claimed=False`, `l5_agi_qualified=False`.
- Zero personal names, zero `U+2014` em dashes, and pure Python 3.12 stdlib only (`dependencies = []`).
