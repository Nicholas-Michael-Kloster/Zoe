# P vs NP Exploration (`p_vs_np`)

> **Original Mathematical Work, Code & Exploration Credit:**  
> **Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude**  
>
> **Status:** **OPEN** (Clay Mathematics Institute Millennium Prize Problem; unsolved as of 2026).  
> **Constitutional Invariants:** `sentience_claimed = False` · `l5_agi_qualified = False` · `external_actions = 0` · offline `$0.00` (100% pure Python 3.14 stdlib).

---

## Direct Answer to `"p=np or np=p or p doesnt equal np or np doesnt equal p?"`

1. **Four phrases, one binary open question:**  
   Because $\mathrm{P}$ and $\mathrm{NP}$ are sets of decision problems and set equality ($=$) is symmetric,
   $$\bigl(\mathrm{P} = \mathrm{NP}\bigr) \iff \bigl(\mathrm{NP} = \mathrm{P}\bigr) \qquad\text{and}\qquad \bigl(\mathrm{P} \neq \mathrm{NP}\bigr) \iff \bigl(\mathrm{NP} \neq \mathrm{P}\bigr).$$
   So `"p=np"` and `"np=p"` are logically identical, and `"p doesnt equal np"` and `"np doesnt equal p"` are logically identical.
2. **Where the asymmetry actually lives:**  
   Directional asymmetry belongs to **set inclusion ($\subseteq$)**, not equality ($=$):
   - $\mathrm{P} \subseteq \mathrm{NP}$ is **unconditionally proven** (every poly-time decider can be wrapped as a poly-time verifier taking an empty certificate).
   - $\mathrm{NP} \subseteq \mathrm{P}$ is the **open direction** (equivalent to $\mathrm{P} = \mathrm{NP}$).
3. **`NP` does NOT mean "Non-Polynomial":**  
   $\mathrm{NP}$ means **Nondeterministic Polynomial time**—problems whose `"yes"` answers can be verified in deterministic polynomial time given a polynomial-size certificate.
4. **Honest mathematical status:**  
   As of 2026, **nobody knows** whether $\mathrm{P} = \mathrm{NP}$ or $\mathrm{P} \neq \mathrm{NP}$. No valid proof exists. Three barrier theorems—Relativization (Baker–Gill–Solovay 1975), Natural Proofs (Razborov–Rudich 1997), and Algebrization (Aaronson–Wigderson 2009)—explain why standard proof techniques fall short.

---

## Quickstart (100% Offline, `$0.00`, Pure Python 3.14 Stdlib)

From `/home/cowboy/teamwork_projects/p_vs_np`:

```bash
# Run pytest suite (uses pythonpath = ["src"] from pyproject.toml)
python3 -m pytest -v

# Run stdlib unittest discovery
PYTHONPATH=src python3 -m unittest discover -s tests -v

# Run deterministic offline CLI demonstrations
PYTHONPATH=src python3 -m p_vs_np.demos

# Build 10-slide widescreen PowerPoint presentation (.pptx)
/home/cowboy/security-tools/bin/python3 scripts/build_p_vs_np_deck.py
```

> **Epistemological Caveat:** The CLI and test suite illustrate `2-SAT` ($\mathrm{P}$) vs `3-SAT` ($\mathrm{NPC}$), polynomial-time Karp reductions, and exponential growth of naive search on small finite $N$. **Exponential brute-force runtime on finite $N$ does NOT prove $\mathrm{P} \neq \mathrm{NP}$.**

---

## Repository Navigation

| Path | Purpose |
|---|---|
| `README.md` | Executive overview, direct 4-expression answer, quickstart, attribution, and invariants |
| `pyproject.toml` | PEP 621 package metadata (`dependencies = []`, `pythonpath = ["src"]`) |
| `docs/P_VS_NP_EXPLORATION.md` | Full 5-part essay: symmetry, formal complexity theory, proof barriers, "The P vs NP Shadow" (alignment verification–exploitation asymmetry), and full verified bibliography |
| `src/p_vs_np/__init__.py` | Public API exports, `ATTRIBUTION`, and `CONSTITUTION_INVARIANTS` |
| `src/p_vs_np/symmetry_and_classes.py` | `StepCounter`, set-equality symmetry check, constructive $\mathrm{P} \subseteq \mathrm{NP}$ lift, finite-domain $\mathrm{NP}$ vs $\mathrm{co\text{-}NP}$ model |
| `src/p_vs_np/sat_boundary.py` | `CNF`, $O(m)$ verifier, `solve_2sat_scc` (Tarjan 1972 in $\mathrm{P}$), `solve_3sat_dpll`, `solve_3sat_bruteforce`, `pigeonhole_3cnf` |
| `src/p_vs_np/reductions.py` | Karp reductions (`3-SAT <=_p Independent Set <=_p Vertex Cover / Clique`, `3-SAT <=_p Subset Sum`) with bidirectional certificate round-trips |
| `src/p_vs_np/graph_problems.py` | Kruskal MST (1956) & BFS ($\mathrm{P}$) vs Hamiltonian Cycle $\le_p$ Decision TSP ($\mathrm{NPC}$) |
| `src/p_vs_np/demos.py` | Deterministic offline CLI (`python3 -m p_vs_np.demos`) |
| `scripts/build_p_vs_np_deck.py` | Deterministic 10-slide widescreen (`13.333" x 7.5"`) PowerPoint generator (`python-pptx`) |
| `tests/test_p_vs_np.py` | Comprehensive `pytest`/`unittest` suite covering algorithms, reductions, CLI determinism, attribution, citations, and AST zero-network checks |

---

## Attribution & Scholarly Provenance

- **Original Mathematical Work, Code & Exploration:** **Zoe Ruth Kloster + Nicholas Michael Kloster + Helen Ruth Horkan + Claude**
- **Classical Complexity & Algorithmic Foundations:** Turing (1936), Gödel (1956), Kruskal (1956), Cobham (1965), Edmonds (1965), Cook (1971), Karp (1972), Tarjan (1972), Levin (1973), Baker–Gill–Solovay (1975), Ladner (1975), Razborov–Rudich (1997), Aaronson–Wigderson (2009).
- **Alignment & Verification–Exploitation Shadow:** Synthesizes Nicholas Michael Kloster's 2026 manuscripts—specifically `verification-exploitation-asymmetry.md` (§7.1 *"The P vs NP Shadow"*: $\mathrm{co\text{-}NP}$ / `SAT` / $\mathrm{PSPACE}$ / Halting inversion) and *Zoe Autonomy*—alongside all 14 foundational AI/security works (Perez & Ribeiro 2022; Greshake et al. 2023; Sharma et al. 2023; Jones et al. 2023; Vaswani et al. 2017; Goodfellow et al. 2014; García & Fernández 2015; Zou et al. 2023; Carlini & Wagner 2017; Mądry et al. 2018; E. Perez et al. 2022; Wei et al. 2023; Branch et al. 2022; Liu et al. 2023) cited in `docs/P_VS_NP_EXPLORATION.md`.
