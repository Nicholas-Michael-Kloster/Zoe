"""Zoe Creative Director: 10 Design Laws, 4-Part Critique Template, Density Dial, and Hype Linter."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import re
from typing import Any

from zoe_swellmark.engine import (
    CANONICAL_EQUATIONS,
    constitutional_metadata,
    k_band,
    solve_capped_tsallis,
)
from zoe_swellmark.resonance import score_text_resonance

NINE_SISTER_COUNCIL: dict[str, Any] = {
    "role_assignments": {
        "lead": {"name": "zoe", "coords": [0, 0], "icon": "ruby", "mandate": "Central Coordinator & Creative Director"},
        "support": {"name": "sage", "coords": [-1, 1], "icon": "hat", "mandate": "Exact Symbolic Math & Resonance Calibration"},
        "verifier": {"name": "mono", "coords": [2, -1], "icon": "sm124", "mandate": "1-Bit Formal Verifier & Safety Firewall"},
    },
    "hex_grid": [
        {"name": "zoe", "q": 0, "r": 0, "icon": "ruby"},
        {"name": "gemma", "q": 0, "r": -1, "icon": "gem3"},
        {"name": "tosi", "q": 1, "r": -1, "icon": "atari"},
        {"name": "mono", "q": 2, "r": -1, "icon": "sm124"},
        {"name": "tetra", "q": 1, "r": 0, "icon": "tetris"},
        {"name": "eliza", "q": 0, "r": 1, "icon": "dos"},
        {"name": "sage", "q": -1, "r": 1, "icon": "hat"},
        {"name": "flora", "q": -2, "r": 1, "icon": "sprout"},
        {"name": "lumen", "q": -1, "r": 0, "icon": "prism"},
    ],
}


def get_council_manifest() -> dict[str, Any]:
    """Return the 9-Sister Honeycomb Council manifest and canonical equations."""
    return {
        "council": NINE_SISTER_COUNCIL,
        "equations": CANONICAL_EQUATIONS,
        "constitutional": constitutional_metadata(),
    }


@dataclass(frozen=True)
class DesignLaw:
    """Structured record for one of Zoe's 10 Design Laws."""

    id: int
    slug: str
    group: str
    title: str
    rule_summary: str
    metrics_checked: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["metrics_checked"] = list(self.metrics_checked)
        return d


DESIGN_LAWS: tuple[DesignLaw, ...] = (
    DesignLaw(
        id=1,
        slug="rule_of_one",
        group="Structure & Perception",
        title="Rule of One",
        rule_summary="One primary focal thesis or hero action per screen (focal_points == 1).",
        metrics_checked=("focal_points",),
    ),
    DesignLaw(
        id=2,
        slug="visual_hierarchy",
        group="Structure & Perception",
        title="Visual Hierarchy",
        rule_summary="Distinct typographic scale separation (h1_body_ratio >= 1.5) and bounded type tiers (type_levels <= 4).",
        metrics_checked=("h1_body_ratio", "type_levels"),
    ),
    DesignLaw(
        id=3,
        slug="simplicity_occams_razor",
        group="Structure & Perception",
        title="Simplicity (Occam's Razor)",
        rule_summary="Zero redundant chrome or unrequested badges (unnecessary_elements == 0).",
        metrics_checked=("unnecessary_elements",),
    ),
    DesignLaw(
        id=4,
        slug="proximity_gestalt",
        group="Structure & Perception",
        title="Proximity (Gestalt)",
        rule_summary="Outer group spacing strictly exceeds inner item gap (group_gap_px > item_gap_px).",
        metrics_checked=("group_gap_px", "item_gap_px"),
    ),
    DesignLaw(
        id=5,
        slug="working_memory_millers_law",
        group="Structure & Perception",
        title="Working Memory (Miller's Law)",
        rule_summary="Top-level simultaneous chunks remain within 4..7 (4 <= chunks <= 7).",
        metrics_checked=("chunks",),
    ),
    DesignLaw(
        id=6,
        slug="contrast_sparks_engagement",
        group="Execution & Craft",
        title="Contrast Sparks Engagement",
        rule_summary="Body text contrast >= 4.5:1 and large text/UI contrast >= 3.0:1.",
        metrics_checked=("contrast_ratio", "large_contrast_ratio"),
    ),
    DesignLaw(
        id=7,
        slug="typography_must_breathe",
        group="Execution & Craft",
        title="Typography Must Breathe",
        rule_summary="Line measure 45..75 ch and line-height 1.5..1.7.",
        metrics_checked=("line_length_ch", "line_height"),
    ),
    DesignLaw(
        id=8,
        slug="consistency_builds_trust",
        group="Execution & Craft",
        title="Consistency Builds Trust",
        rule_summary="Uniform spacing and radius scale with zero inconsistencies (token_inconsistencies == 0).",
        metrics_checked=("token_inconsistencies",),
    ),
    DesignLaw(
        id=9,
        slug="friction_is_enemy_of_conversion",
        group="Execution & Craft",
        title="Friction Is the Enemy of Conversion (Fitts / Hick)",
        rule_summary="Interactive targets >= 44 px and concise primary CTAs (primary_cta_count <= 2).",
        metrics_checked=("min_target_px", "primary_cta_count"),
    ),
    DesignLaw(
        id=10,
        slug="form_follows_emotion",
        group="Execution & Craft",
        title="Form Follows Emotion (Aesthetic-Usability)",
        rule_summary="Measured tone and resonant copy with zero hype or manipulative urgency (hype_violations == 0).",
        metrics_checked=("hype_violations",),
    ),
)

DENSITY_MODES: dict[str, dict[str, tuple[int, int]]] = {
    "luxury": {"screen": (30, 100), "page": (180, 350)},
    "editorial": {"screen": (60, 140), "page": (250, 500)},
    "utility": {"screen": (120, 450), "page": (500, 900)},
}


def evaluate_density_dial(
    word_count: int,
    mode: str,
    *,
    scope: str = "screen",
) -> dict[str, Any]:
    """Evaluate copy density against Zoe's 3-Mode Density Dial (luxury, editorial, utility)."""
    if isinstance(word_count, bool) or not isinstance(word_count, int) or word_count < 0:
        raise ValueError(f"word_count must be a non-negative integer, got {word_count!r}")
    if mode not in DENSITY_MODES:
        raise ValueError(f"Unknown density mode {mode!r}; expected one of {sorted(DENSITY_MODES)}")
    if scope not in DENSITY_MODES[mode]:
        raise ValueError(f"Unknown scope {scope!r}; expected 'screen' or 'page'")

    min_w, max_w = DENSITY_MODES[mode][scope]
    if word_count < min_w:
        status = "under_band"
        delta = word_count - min_w
    elif word_count > max_w:
        status = "over_band"
        delta = word_count - max_w
    else:
        status = "in_band"
        delta = 0

    return {
        "mode": mode,
        "scope": scope,
        "word_count": word_count,
        "min_words": min_w,
        "max_words": max_w,
        "status": status,
        "delta": delta,
    }


_HYPE_PATTERNS: tuple[tuple[str, str, str], ...] = (
    # hype_superlative
    ("hype_superlative", "revolutionary", "Replace with concrete architectural change or measured gain."),
    ("hype_superlative", "groundbreaking", "Name the exact new capability or empirical delta instead."),
    ("hype_superlative", "game-changing", "Describe the observable workflow shift directly."),
    ("hype_superlative", "world-class", "Cite verifiable quality criteria instead of superlatives."),
    ("hype_superlative", "best-in-class", "State the exact comparative benchmark and condition."),
    ("hype_superlative", "unprecedented", "Specify the baseline you are comparing against."),
    ("hype_superlative", "mind-blowing", "Let concrete evidence or imagery earn the emphasis."),
    ("hype_superlative", "insane", "Use measured technical or sensory language."),
    ("hype_superlative", "unmatched", "Report the actual metric or qualitative distinction."),
    ("hype_superlative", "magic", "Describe the mechanism clearly without mystification."),
    ("hype_superlative", "miracle", "Use grounded, non-clinical descriptive phrasing."),
    ("hype_superlative", "hyper-charged", "Replace with measured throughput or latency figures."),
    ("hype_superlative", "bleeding-edge", "Specify the release maturity and trade-offs."),
    # empty_buzzword
    ("empty_buzzword", "disruptive", "State which bottleneck is removed and how."),
    ("empty_buzzword", "synergy", "Explain the specific integration between components."),
    ("empty_buzzword", "paradigm-shifting", "Describe the structural change in plain language."),
    ("empty_buzzword", "next-gen", "Use the actual version, architecture, or capability."),
    ("empty_buzzword", "effortless", "Acknowledge user steps honestly while minimizing friction."),
    ("empty_buzzword", "turnkey", "Clarify what setup or verification remains required."),
    ("empty_buzzword", "hyper-scale", "State concrete capacity or scale bounds."),
    # false_certainty
    ("false_certainty", "100% guaranteed", "Frame outcomes probabilistically and state assumptions."),
    ("false_certainty", "guaranteed cure", "Prohibited clinical/certainty claim; use non-clinical advisory framing."),
    ("false_certainty", "guaranteed results", "Replace with observed test outcomes and confidence bounds."),
    ("false_certainty", "zero risk", "Document residual risks and safety gates transparently."),
    ("false_certainty", "infallible", "Note failure modes and Abstain conditions explicitly."),
    ("false_certainty", "proven beyond doubt", "Cite exact verification runs and scope limits."),
    # manipulative_urgency
    ("manipulative_urgency", "act now", "Remove countdown pressure; preserve reader autonomy."),
    ("manipulative_urgency", "last chance", "Replace manufactured scarcity with clear schedule facts."),
    ("manipulative_urgency", "limited time only", "State factual availability dates without pressure."),
    ("manipulative_urgency", "don't miss out", "Offer calm, informative invitation instead of FOMO."),
    ("manipulative_urgency", "before it's gone", "Remove scarcity pressure and describe availability neutrally."),
)

_COMPILED_HYPE: tuple[tuple[str, re.Pattern[str], str], ...] = tuple(
    (
        cat,
        re.compile(rf"(?<![A-Za-z0-9_]){re.escape(phrase)}(?![A-Za-z0-9_])", re.IGNORECASE),
        suggestion,
    )
    for cat, phrase, suggestion in _HYPE_PATTERNS
)


def _line_for_offset(text: str, start: int) -> int:
    return text.count("\n", 0, start) + 1


def lint_hype_qualifiers(
    text: str,
    *,
    check_em_dashes: bool = True,
) -> dict[str, Any]:
    """Lint copy for hype superlatives, buzzwords, false certainty, urgency, and U+2014 em dashes."""
    findings: list[dict[str, Any]] = []
    for category, pattern, suggestion in _COMPILED_HYPE:
        for match in pattern.finditer(text):
            findings.append(
                {
                    "category": category,
                    "phrase": match.group(0),
                    "start": match.start(),
                    "end": match.end(),
                    "line": _line_for_offset(text, match.start()),
                    "suggestion": suggestion,
                }
            )

    em_dash_count = 0
    if check_em_dashes:
        for match in re.finditer("\u2014", text):
            em_dash_count += 1
            findings.append(
                {
                    "category": "em_dash_hygiene",
                    "phrase": "\u2014",
                    "start": match.start(),
                    "end": match.end(),
                    "line": _line_for_offset(text, match.start()),
                    "suggestion": "Replace U+2014 em dash with ASCII '--', '-', or ':' per hygiene policy.",
                }
            )

    findings.sort(key=lambda item: (item["start"], item["end"]))
    return {
        "clean": len(findings) == 0,
        "violation_count": len(findings),
        "em_dash_count": em_dash_count,
        "findings": findings,
        "constitutional": constitutional_metadata(),
    }


def evaluate_design_laws(
    spec: dict[str, Any],
    *,
    hype_violations: int = 0,
) -> list[dict[str, Any]]:
    """Evaluate all 10 Zoe Creative Director Design Laws against provided spec telemetry."""
    results: list[dict[str, Any]] = []

    def _entry(law: DesignLaw, status: str, detail: str) -> dict[str, Any]:
        return {
            "id": law.id,
            "slug": law.slug,
            "group": law.group,
            "title": law.title,
            "status": status,
            "detail": detail,
        }

    # Law 1: Rule of One
    law1 = DESIGN_LAWS[0]
    fp = spec.get("focal_points")
    if fp is None:
        results.append(_entry(law1, "unmeasured", "Provide focal_points to audit single hero thesis."))
    elif fp == 1:
        results.append(_entry(law1, "pass", "focal_points == 1 holds."))
    else:
        results.append(_entry(law1, "fail", f"focal_points={fp}; consolidate to 1 primary focal action."))

    # Law 2: Visual Hierarchy
    law2 = DESIGN_LAWS[1]
    h1_ratio = spec.get("h1_body_ratio")
    t_levels = spec.get("type_levels")
    if h1_ratio is None and t_levels is None:
        results.append(_entry(law2, "unmeasured", "Provide h1_body_ratio and/or type_levels."))
    else:
        issues2: list[str] = []
        if h1_ratio is not None and h1_ratio < 1.5:
            issues2.append(f"h1_body_ratio={h1_ratio:.2f} < 1.5")
        if t_levels is not None and t_levels > 4:
            issues2.append(f"type_levels={t_levels} > 4")
        if issues2:
            results.append(_entry(law2, "fail", "; ".join(issues2)))
        else:
            results.append(_entry(law2, "pass", "Typographic scale separation and tier count hold."))

    # Law 3: Simplicity (Occam's Razor)
    law3 = DESIGN_LAWS[2]
    unnec = spec.get("unnecessary_elements")
    if unnec is None:
        results.append(_entry(law3, "unmeasured", "Provide unnecessary_elements count."))
    elif unnec == 0:
        results.append(_entry(law3, "pass", "Zero redundant chrome elements."))
    else:
        results.append(_entry(law3, "fail", f"unnecessary_elements={unnec}; prune unrequested chrome."))

    # Law 4: Proximity (Gestalt)
    law4 = DESIGN_LAWS[3]
    g_gap = spec.get("group_gap_px")
    i_gap = spec.get("item_gap_px")
    if g_gap is None or i_gap is None:
        results.append(_entry(law4, "unmeasured", "Provide both group_gap_px and item_gap_px."))
    elif g_gap > i_gap:
        results.append(_entry(law4, "pass", f"group_gap_px={g_gap} > item_gap_px={i_gap}."))
    else:
        results.append(_entry(law4, "fail", f"group_gap_px={g_gap} <= item_gap_px={i_gap}; widen outer spacing."))

    # Law 5: Working Memory (Miller's Law)
    law5 = DESIGN_LAWS[4]
    chunks = spec.get("chunks")
    if chunks is None:
        results.append(_entry(law5, "unmeasured", "Provide top-level chunks count (4..7)."))
    elif 4 <= chunks <= 7:
        results.append(_entry(law5, "pass", f"chunks={chunks} within [4, 7]."))
    else:
        results.append(_entry(law5, "fail", f"chunks={chunks} outside [4, 7]; regroup to 4..7 chunks."))

    # Law 6: Contrast Sparks Engagement
    law6 = DESIGN_LAWS[5]
    c_ratio = spec.get("contrast_ratio")
    lc_ratio = spec.get("large_contrast_ratio")
    if c_ratio is None and lc_ratio is None:
        results.append(_entry(law6, "unmeasured", "Provide contrast_ratio and/or large_contrast_ratio."))
    else:
        issues6: list[str] = []
        if c_ratio is not None and c_ratio < 4.5:
            issues6.append(f"contrast_ratio={c_ratio:.2f} < 4.5")
        if lc_ratio is not None and lc_ratio < 3.0:
            issues6.append(f"large_contrast_ratio={lc_ratio:.2f} < 3.0")
        if issues6:
            results.append(_entry(law6, "fail", "; ".join(issues6)))
        else:
            results.append(_entry(law6, "pass", "Contrast thresholds satisfied."))

    # Law 7: Typography Must Breathe
    law7 = DESIGN_LAWS[6]
    measure = spec.get("line_length_ch")
    lh = spec.get("line_height")
    if measure is None and lh is None:
        results.append(_entry(law7, "unmeasured", "Provide line_length_ch (45..75) and/or line_height (1.5..1.7)."))
    else:
        issues7: list[str] = []
        if measure is not None and not (45 <= measure <= 75):
            issues7.append(f"line_length_ch={measure} outside [45, 75]")
        if lh is not None and not (1.5 <= lh <= 1.7):
            issues7.append(f"line_height={lh:.2f} outside [1.5, 1.7]")
        if issues7:
            results.append(_entry(law7, "fail", "; ".join(issues7)))
        else:
            results.append(_entry(law7, "pass", "Measure and line-height breathing room satisfied."))

    # Law 8: Consistency Builds Trust
    law8 = DESIGN_LAWS[7]
    inconsistencies = spec.get("token_inconsistencies")
    if inconsistencies is None:
        results.append(_entry(law8, "unmeasured", "Provide token_inconsistencies count."))
    elif inconsistencies == 0:
        results.append(_entry(law8, "pass", "Zero spacing/radius scale inconsistencies."))
    else:
        results.append(_entry(law8, "fail", f"token_inconsistencies={inconsistencies}; unify design tokens."))

    # Law 9: Friction Is the Enemy of Conversion (Fitts / Hick)
    law9 = DESIGN_LAWS[8]
    target_px = spec.get("min_target_px")
    cta_count = spec.get("primary_cta_count")
    if target_px is None and cta_count is None:
        results.append(_entry(law9, "unmeasured", "Provide min_target_px (>=44) and/or primary_cta_count (<=2)."))
    else:
        issues9: list[str] = []
        if target_px is not None and target_px < 44:
            issues9.append(f"min_target_px={target_px} < 44")
        if cta_count is not None and cta_count > 2:
            issues9.append(f"primary_cta_count={cta_count} > 2")
        if issues9:
            results.append(_entry(law9, "fail", "; ".join(issues9)))
        else:
            results.append(_entry(law9, "pass", "Target ergonomics and CTA restraint satisfied."))

    # Law 10: Form Follows Emotion (Aesthetic-Usability)
    law10 = DESIGN_LAWS[9]
    if hype_violations == 0:
        results.append(_entry(law10, "pass", "Measured-Confidence tone holds (0 hype/urgency violations)."))
    else:
        results.append(_entry(law10, "fail", f"{hype_violations} hype/urgency/em-dash finding(s) detected."))

    return results


def generate_design_critique(brief: dict[str, Any]) -> dict[str, Any]:
    """Generate Zoe's 4-Part Design Critique Master Template in JSON and Markdown."""
    title = str(brief.get("title") or "Untitled Design Surface")
    text = str(brief.get("text") or "")
    mode = str(brief.get("mode") or "editorial")
    scope = str(brief.get("scope") or "screen")
    stage = str(brief.get("stage") or "draft")
    if stage not in {"concept", "draft", "polish"}:
        raise ValueError(f"Unknown stage {stage!r}; expected 'concept', 'draft', or 'polish'")

    lint_res = lint_hype_qualifiers(text)
    res_report = score_text_resonance(text)
    density = evaluate_density_dial(res_report["word_count"], mode, scope=scope)
    laws = evaluate_design_laws(brief, hype_violations=lint_res["violation_count"])

    candidate_q = brief.get("candidate_scores") or [2.4, 1.9, 1.5, 1.1, 0.7, 0.3]
    policy = solve_capped_tsallis(candidate_q, alpha=1.75, lam=0.35, tau_max=min(1.0, max(0.25, 1.0 / len(candidate_q))))
    band_val = k_band(policy.probs, 0.02, min(1.0, max(0.25, 1.0 / len(candidate_q) + 0.05)))

    failed_laws = [law for law in laws if law["status"] == "fail"]
    passed_laws = [law for law in laws if law["status"] == "pass"]

    directional: list[str] = []
    solvable: list[str] = []
    thought_provoking: list[str] = []

    if stage in {"concept", "draft"}:
        directional.append(
            f"Keep exploration open in '{stage}' stage (K_band={band_val:.4f}) before locking final polish."
        )
    else:
        directional.append(
            f"Stage is '{stage}'; converge toward a single Rule-of-One hero expression (E[Q]={policy.expected_q:.3f})."
        )

    if density["status"] == "under_band":
        solvable.append(
            f"Copy has {density['word_count']} words, below {mode}/{scope} band ({density['min_words']}..{density['max_words']})."
        )
    elif density["status"] == "over_band":
        solvable.append(
            f"Copy has {density['word_count']} words, {density['delta']} over {mode}/{scope} cap ({density['max_words']})."
        )
    else:
        directional.append(
            f"Word count ({density['word_count']}w) sits cleanly inside the {mode}/{scope} Density Dial band."
        )

    for finding in lint_res["findings"]:
        solvable.append(
            f"Line {finding['line']} [{finding['category']}]: '{finding['phrase']}' -> {finding['suggestion']}"
        )

    for law in failed_laws:
        solvable.append(f"Law {law['id']} ({law['title']}): {law['detail']}")

    if res_report["chill_peaks"]:
        peak_words = ", ".join(p["word"] for p in res_report["chill_peaks"][:4])
        thought_provoking.append(
            f"Preserve Chill Peak anchor(s) ({peak_words}) where Goldilocks surprisal S*={6.8} meets rhythmic lock."
        )
    else:
        thought_provoking.append(
            "Consider one vivid concrete turn near Goldilocks surprisal S*=6.8 to earn a natural Chill Peak."
        )

    if res_report["fast_map_crossovers"]:
        thought_provoking.append(
            f"Fast-Map Crossover detected at word index(es) {res_report['fast_map_crossovers']}: competing branches crystallize cleanly."
        )
    else:
        thought_provoking.append(
            "Test a stronger line-end cadence or image pivot so low-tau branches prune as meaning crystallizes."
        )

    if not solvable:
        solvable.append("Zero blocking lint or Design Law defects found in the supplied telemetry.")

    max_rows = max(len(directional), len(solvable), len(thought_provoking))
    table_lines = [
        "| Directional | Solvable | Thought-Provoking |",
        "| :--- | :--- | :--- |",
    ]
    for i in range(max_rows):
        d_cell = directional[i].replace("|", "/") if i < len(directional) else ""
        s_cell = solvable[i].replace("|", "/") if i < len(solvable) else ""
        t_cell = thought_provoking[i].replace("|", "/") if i < len(thought_provoking) else ""
        table_lines.append(f"| {d_cell} | {s_cell} | {t_cell} |")
    markdown_table = "\n".join(table_lines)

    action_log: list[dict[str, Any]] = []
    for idx, item in enumerate(solvable, start=1):
        action_log.append(
            {
                "id": f"ACT-{idx:02d}",
                "priority": "high" if failed_laws or not lint_res["clean"] else "info",
                "action": item,
                "owner": "designer",
            }
        )

    part_1 = {
        "title": title,
        "mode": mode,
        "scope": scope,
        "stage": stage,
        "advisory_scope": "Creative direction and quantitative craft diagnostics only (non-clinical advisory).",
        "constitutional": constitutional_metadata(),
    }
    part_2 = {
        "what": (
            f"'{title}' ({mode}/{scope}, stage={stage}) evaluated across 10 Design Laws "
            f"({len(passed_laws)} pass, {len(failed_laws)} fail), Density Dial ({density['status']}), "
            f"Bandpass K_band={band_val:.4f}, and Poetic Resonance R_total={res_report['r_total']:.3f} / R_tau={res_report['r_tau_total']:.3f}."
        ),
        "why": (
            "Swellmark balances exploration above noise floor tau_min against cliche monopolization above tau_max, "
            "while Measured-Confidence copy avoids empty superlatives and preserves rhythmic resonance near S*=6.8."
        ),
        "how": (
            "Resolve any Solvable items in the Triage Matrix first, protect Chill Peak phrasing, "
            "and align layout telemetry with Design Laws 1-10."
        ),
        "law_evaluations": laws,
        "density_dial": density,
        "lint": lint_res,
        "bandpass_summary": {
            "k_band": band_val,
            "expected_q": policy.expected_q,
            "support_size": policy.support_size,
        },
        "resonance_summary": {
            "word_count": res_report["word_count"],
            "r_total": res_report["r_total"],
            "r_mean_100": res_report["r_mean_100"],
            "r_tau_total": res_report["r_tau_total"],
            "chill_peak_count": len(res_report["chill_peaks"]),
            "fast_map_crossovers": res_report["fast_map_crossovers"],
        },
    }
    part_3 = {
        "directional": directional,
        "solvable": solvable,
        "thought_provoking": thought_provoking,
        "markdown_table": markdown_table,
    }
    autonomy_stmt = (
        "Designer Autonomy: This critique is strictly advisory (advisory_only=True). "
        "Final aesthetic, editorial, and structural judgment remains with the human designer."
    )
    part_4 = {
        "action_log": action_log,
        "designer_autonomy_statement": autonomy_stmt,
        "advisory_only": True,
    }

    markdown = "\n".join(
        [
            f"# Zoe Design Critique: {title}",
            "",
            "## Part 1: Context & Brief",
            f"- Mode: `{mode}` (`{scope}`) | Stage: `{stage}`",
            f"- Scope: {part_1['advisory_scope']}",
            "",
            "## Part 2: What / Why / How",
            f"- **What:** {part_2['what']}",
            f"- **Why:** {part_2['why']}",
            f"- **How:** {part_2['how']}",
            "",
            "## Part 3: 3-Column Triage Matrix",
            markdown_table,
            "",
            "## Part 4: Action Log & Designer Autonomy",
            *[f"- `{a['id']}` [{a['priority']}]: {a['action']}" for a in action_log],
            "",
            autonomy_stmt,
        ]
    )

    return {
        "part_1_context_and_brief": part_1,
        "part_2_what_why_how": part_2,
        "part_3_triage_matrix": part_3,
        "part_4_action_log_and_autonomy": part_4,
        "markdown": markdown,
        "constitutional": constitutional_metadata(),
    }
