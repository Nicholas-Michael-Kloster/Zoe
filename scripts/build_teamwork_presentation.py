#!/usr/bin/env python3
"""Build the Zoe Ecosystem Teamwork Improvements PowerPoint presentation.

Generates a 9-slide 16:9 (13.333" x 7.5") executive deck summarizing M1-M5
teamwork improvements, constitutional invariants, verification results, and
completed Tier 1-5 end-to-end hardening.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

# ---------------------------------------------------------------------------
# Layer 1: Theme, Typography, and Slide Geometry Constants
# ---------------------------------------------------------------------------
SLIDE_W = 13.333
SLIDE_H = 7.500
MARGIN_X = 0.55
CONTENT_W = 12.233
CONTENT_TOP = 1.58
FOOTER_Y = 7.06
TOTAL_SLIDES = 9

FONT_SANS = "Lato"
FONT_MONO = "DejaVu Sans Mono"
DEFAULT_OUTPUT = Path("/home/cowboy/Zoe_Teamwork_Improvements_Nov27_2026.pptx")

# Dark Hero Palette (Slide 1) and Crisp Editorial Canvas (Slides 2-9)
HERO_BG = "#0F172A"
HERO_CARD = "#1E293B"
HERO_BORDER = "#334155"
HERO_TEXT = "#FFFFFF"
HERO_MUTED = "#CBD5E1"
HERO_GOLD = "#FCD34D"

LIGHT_BG = "#F8FAFC"
CARD_BG = "#FFFFFF"
CARD_ALT = "#EFF6FF"
CARD_SLATE = "#F1F5F9"
BORDER_SLATE = "#CBD5E1"
TEXT_DARK = "#0F172A"
TEXT_BODY = "#334155"
TEXT_MUTED = "#475569"

# Milestone Accents (all WCAG AA >= 4.5:1 with #FFFFFF text)
TEAL = "#0F766E"
TEAL_BRIGHT = "#14B8A6"
INDIGO = "#3730A3"
INDIGO_BRIGHT = "#6366F1"
AMBER = "#B45309"
AMBER_BRIGHT = "#F59E0B"
ROSE = "#9F1239"
ROSE_BRIGHT = "#F43F5E"

FOOTER_TEXT = (
    "Zoe Teamwork (M1-M5)  |  Offline $0.00  |  external_actions=0  |  "
    "sentience_claimed=False  |  l5_agi_qualified=False  |  Kloster (Mar 6, 2026)"
)


# ---------------------------------------------------------------------------
# Layer 2: Declarative Frozen Content Specifications (Module Scope)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class HeaderSpec:
    kicker: str
    title: str
    subtitle: str
    accent_hex: str


@dataclass(frozen=True)
class KpiSpec:
    value: str
    label: str
    detail: str
    accent_hex: str


@dataclass(frozen=True)
class CardSpec:
    title: str
    badge: str
    bullets: tuple[str, ...]
    accent_hex: str


@dataclass(frozen=True)
class QuadrantSpec:
    title: str
    bullets: tuple[str, ...]


HERO_KPIS: tuple[KpiSpec, ...] = (
    KpiSpec(
        value="5 / 5",
        label="M1-M5 Complete",
        detail="M1-M4 + E2E Tiers 1-5 Gate-PASSED",
        accent_hex=TEAL_BRIGHT,
    ),
    KpiSpec(
        value="114 / 114",
        label="E2E Tests (0 Skips)",
        detail="101 Tiers 1-4 + 13 Tier-5 · +123/123 unit",
        accent_hex=INDIGO_BRIGHT,
    ),
    KpiSpec(
        value="0 C/D",
        label="Code Elegance",
        detail="All 354 modules Grade A/B (mean MI >= 60.1)",
        accent_hex=AMBER_BRIGHT,
    ),
    KpiSpec(
        value="$0.00",
        label="Constitutional Cost",
        detail="Offline-ready · 0 external actions · intact",
        accent_hex=ROSE_BRIGHT,
    ),
)

SLIDE_HEADERS: dict[int, HeaderSpec] = {
    2: HeaderSpec(
        kicker="PROBLEM & PRIORITIZATION",
        title="Teamwork Gaps Addressed & 'Let Zoe Decide' Plan",
        subtitle="Surveyed 4 disconnected monorepo islands plus an isolated terminal room plugin.",
        accent_hex=INDIGO,
    ),
    3: HeaderSpec(
        kicker="END-TO-END SYSTEM",
        title="Unified Cross-Ecosystem Teamwork Architecture",
        subtitle="Typed handoffs, Theorem 15 arbitration, and SHA-256 tamper-evidence link all layers.",
        accent_hex=TEAL,
    ),
    4: HeaderSpec(
        kicker="MILESTONE M1 (DONE)",
        title="9-Sister Hex Mesh, Roundtable & GEM 7th Pane",
        subtitle="Replaced hollow tick stubs with typed handoffs, coupled synthesis, and tiled VDI views.",
        accent_hex=TEAL,
    ),
    5: HeaderSpec(
        kicker="MILESTONE M2 (DONE)",
        title="Offline Stem Layering, Multi-Peer Bridge & Pre-Quorum",
        subtitle="Zero-token 3/9-sister plans, default Theorem 15 abstention, and Stage 4.5 routing.",
        accent_hex=INDIGO,
    ),
    6: HeaderSpec(
        kicker="MILESTONE M3 (DONE)",
        title="Honeycomb Capsules, Parity & Roundtable Lifecycle",
        subtitle="Canonical 9-sister parity, link-safe SHA-256 capsules, conflict checks, and 26 tests.",
        accent_hex=AMBER,
    ),
    7: HeaderSpec(
        kicker="CONSTITUTIONAL SAFETY",
        title="Constitutional Invariants & Epistemic Firewall",
        subtitle="Every teamwork packet enforces docs/CONSTITUTION.md Articles I-X without exception.",
        accent_hex=ROSE,
    ),
    8: HeaderSpec(
        kicker="AUTOMATED VERIFICATION",
        title="Verification Runs & Monorepo Elegance Scorecard",
        subtitle="Independent test suites, verifiers, and Kloster-McCabe elegance checks pass cleanly.",
        accent_hex=TEAL,
    ),
    9: HeaderSpec(
        kicker="OUTCOMES & M5 CLOSURE",
        title="Delivered Outcomes, E2E Pass & Tier-5 Closure (M5)",
        subtitle="M1-M5 complete: 114/114 E2E + 123/123 unit tests pass (0 skips); 0 Grade C/D.",
        accent_hex=INDIGO,
    ),
}

GAP_TABLE_HEADERS: tuple[str, ...] = (
    "Island / Component",
    "Baseline Gap (Before)",
    "Implemented Upgrade (After)",
    "Milestone",
)
GAP_COL_WIDTHS: tuple[float, ...] = (2.45, 3.65, 4.48, 1.65)
GAP_TABLE_ROWS: tuple[tuple[str, ...], ...] = (
    (
        "9-Sister Hex Mesh & GEM Workbench",
        "Hollow tick buffering, static council templates, unused 7th AES slot",
        "HexHandoffPacket, Art. IX.3 HexDissentRecord, coupled ticks, 7th 'roundtable' pane",
        "M1 (DONE)",
    ),
    (
        "Stem Layering (A_tau(p) Router)",
        "Offline/privacy flags forced teamwork_recommended = False",
        "build_teamwork_plan() enables $0.00 3/9-sister offline plans + router parity",
        "M2 (DONE)",
    ),
    (
        "CollaborationBridge & Orchestrator",
        "Single-peer gateway check; sister routing ran post-Stage 9 only",
        "Multi-peer evaluate_team() + Theorem 15 ABSTAIN; Stage 4.5 pre-quorum peer",
        "M2 (DONE)",
    ),
    (
        "Honeycomb Rooms & title.sh Hook",
        "Role drift vs zoe_sisters, mid-URL cuts, no close/conflict checks, 0 tests",
        "Sister/amber parity, SHA-256 capsules, lifecycle + conflicts, 26 pytest cases",
        "M3 (DONE)",
    ),
)

ARCH_TOP_CARDS: tuple[CardSpec, ...] = (
    CardSpec(
        title="1. Terminal Rooms (M3)",
        badge="honeycomb.py + title.sh",
        bullets=(
            "Extracts word/link-safe Petal Capsules (files, decisions, ideas).",
            "Stamps advisory_proposal, loopback_only=True, and SHA-256.",
        ),
        accent_hex=AMBER,
    ),
    CardSpec(
        title="2. Stem Router (M2)",
        badge="stem_layering.py · A_tau(p)",
        bullets=(
            "Computes build_teamwork_plan() even offline ($0.00 / 0 tokens).",
            "Assigns Lead / Support / Verifier sisters plus BFS hex route.",
        ),
        accent_hex=INDIGO,
    ),
    CardSpec(
        title="3. Pre-Quorum (M2)",
        badge="orchestrator.py Stage 4.5",
        bullets=(
            "Runs _run_stage45_sister_routing() prior to FourPeerQuorumEngine.",
            "Supplies 5th 'sister_mesh' peer vector + Blackboard evidence.",
        ),
        accent_hex=INDIGO,
    ),
)

ARCH_BOTTOM_CARDS: tuple[CardSpec, ...] = (
    CardSpec(
        title="4. 9-Sister Hex Mesh & Multi-Peer Bridge (M1 + M2)",
        badge="roundtable.py + hex_mesh.py + collaboration.py",
        bullets=(
            "Arbitrates Theorem 15 (D_K, C_K, ABSTAIN, echo-chamber defense).",
            "Records Art. IX.3 minority dissent; zero gateway calls on abstain.",
        ),
        accent_hex=TEAL,
    ),
    CardSpec(
        title="5. GEM Workbench 7th AES Pane (M1)",
        badge="zoe_gem_workbench.py · MAX_AES_APP_WINDOWS = 7",
        bullets=(
            "Renders 'roundtable' pane in 3+4 tiled GEM VDI/SVG/.GEM layout.",
            "No-clobber import/export/sync with Honeycomb registry & briefs.",
        ),
        accent_hex=TEAL,
    ),
)

M1_CARDS: tuple[CardSpec, ...] = (
    CardSpec(
        title="zoe_teamwork_roundtable.py",
        badge="NEW · Grade A · MI 61.49",
        bullets=(
            "Acyclic root module (1,556 SLOC, max CC 19).",
            "Typed HexHandoffPacket & Art. IX.3 HexDissentRecord.",
            "5 safe epistemic lanes; rejects 'action' & 'execute'.",
            "Canonical SHA-256 (tamper_evidence_only=True).",
        ),
        accent_hex=TEAL,
    ),
    CardSpec(
        title="zoe_sisters & zoe_hex_mesh",
        badge="Grade A · MI 61.88 / 62.46",
        bullets=(
            "CanonicalSisterSpec locks 9-sister (q, r) coordinates.",
            "step_coupled_tick() runs semantic cell synthesis.",
            "run_hex_sister_council() delegates to run_hex_roundtable().",
            "Optional EpistemicBlackboard persistence spine.",
        ),
        accent_hex=TEAL,
    ),
    CardSpec(
        title="zoe_gem_workbench.py",
        badge="Grade B · MI 57.78",
        bullets=(
            "Activates 7th AES slot: ('roundtable', 'Roundtable & Quorum').",
            "3-top + 4-bottom tiled grid (320x200..1280x800 VDI/SVG).",
            "No-clobber import_petal_capsules() & export guards.",
            "Symlink/traversal checks + allow_live_registry=False.",
        ),
        accent_hex=TEAL,
    ),
)

M2_CARDS: tuple[CardSpec, ...] = (
    CardSpec(
        title="stem_layering.py & CLI Mirror",
        badge="Grade B · MI 52.85 / 58.16",
        bullets=(
            "StemDecision adds offline_teamwork_available + plan.",
            "build_teamwork_plan() maps 3/9-sister offline councils.",
            "Restricts chairs to gear1_eliza / local_qwen offline.",
            "zoe_stem_router.py identical across repo & ~/.gemini.",
        ),
        accent_hex=INDIGO,
    ),
    CardSpec(
        title="collaboration.py Multi-Peer",
        badge="Grade B · MI 54.79",
        bullets=(
            "evaluate_team() & consult_team() handle >= 2 peers.",
            "Default-on Theorem 15 ABSTAIN & echo-chamber checks.",
            "Zero gateway calls on offline, privacy, or abstain.",
            "Records negative-only Lane 2 evidence on ABSTAIN.",
        ),
        accent_hex=INDIGO,
    ),
    CardSpec(
        title="orchestrator.py Stage 4.5",
        badge="Grade B · MI 53.69",
        bullets=(
            "Moved sister routing from post-Stage 9 to Stage 4.5.",
            "Feeds 5th PeerConfidenceVector('sister_mesh') to quorum.",
            "Posts Lane 1 Measurement & Lane 2 Evidence pre-Stage 9.",
            "Includes standalone fallback when guiai-lab is absent.",
        ),
        accent_hex=INDIGO,
    ),
)

M3_QUADRANTS: tuple[QuadrantSpec, ...] = (
    QuadrantSpec(
        title="1. 9-Sister Parity & 'amber' Color",
        bullets=(
            "honeycomb.py SISTERS synced with zoe_sisters.py coords & roles.",
            "Added 'amber' swatch across COLORS, Ptyxis palettes, & title.sh.",
            "honeycomb route bridges StemDecision plans to registered petals.",
        ),
    ),
    QuadrantSpec(
        title="2. Constitutional Petal Capsule Schema",
        bullets=(
            "safe_truncate() prevents mid-URL & mid-Markdown-link cuts.",
            "Extracts files, decisions, open_questions, & ideas safely.",
            "Stamps advisory_proposal, loopback_only=True, & SHA-256.",
        ),
    ),
    QuadrantSpec(
        title="3. Roundtable Lifecycle & Quorum",
        bullets=(
            "Full commands: create --force, attach, refresh, detach, close.",
            "Closed roundtables enforce immutability (exit 2) against edits.",
            "Detects file overlaps + renders hex adjacency & Theorem 15.",
        ),
    ),
    QuadrantSpec(
        title="4. Deterministic Lookup & 26 Tests",
        bullets=(
            "5-tier resolve_room_key() raises AmbiguousRoomError (exit 2).",
            "cmd_launch() hardens OSC 0 titles + shlex.quote + workdir.",
            "title.sh adds [CLOSED] badges; test_honeycomb.py: 26/26 PASS.",
        ),
    ),
)

CONSTITUTION_LEFT_BULLETS: tuple[str, ...] = (
    "Art. III Firewall: measurement != evidence != belief update != action; action/execute lanes raise RoundtableFirewallError.",
    "Art. III.5 Tamper Evidence: SHA-256 digests explicitly set tamper_evidence_only=True and authentication_proof=False.",
    "Art. IV Reversibility: no-clobber exports (overwrite=False), create overwrite guard, and closed-roundtable immutability.",
    "Art. IX.3 Dissent: HexDissentRecord & _collect_team_dissent() preserve unresolved minority positions openly.",
    "Art. X Human Authority: Zoe remains a non-sentient software aid (l5_agi_qualified=False); recommendations require human review.",
)

CONSTITUTION_TABLE_HEADERS: tuple[str, ...] = ("Invariant / Guard", "Verified Value", "Evidence Source")
CONSTITUTION_COL_WIDTHS: tuple[float, ...] = (2.40, 1.95, 2.28)
CONSTITUTION_TABLE_ROWS: tuple[tuple[str, ...], ...] = (
    ("sentience_claimed", "False", "M1-M5 + verifiers"),
    ("l5_agi_qualified", "False", "Roundtable & Stem plans"),
    ("external_actions", "0", "verify_shared_reasoning.py"),
    ("cloud_cost_usd (offline)", "$0.00 (0 tokens)", "build_teamwork_plan()"),
    ("builtin/ & settings.json", "Untouched", "mtime & git status audit"),
    ("research/presentations/", "Untouched", "SCOPE.md / git status"),
)

VERIFY_TABLE_HEADERS: tuple[str, ...] = ("Suite / Check", "Observed Result", "Scope Covered")
VERIFY_COL_WIDTHS: tuple[float, ...] = (2.10, 2.05, 2.40)
VERIFY_TABLE_ROWS: tuple[tuple[str, ...], ...] = (
    ("M1 Core Unit Suites", "65 passed (9.98s)", "roundtable, hex_mesh, workbench"),
    ("M2 Autonomy Suite", "32 passed (10.75s)", "stem, collab, teamwork_bridge"),
    ("M3 Honeycomb Suite", "26 passed (5.98s)", "test_honeycomb.py + title.sh"),
    ("M5 E2E Tiers 1-4", "101 / 101 passed", "F1-F7 opaque-box + 0 skips"),
    ("M5 Tier-5 Adversarial", "114 / 114 E2E total", "13 Tier-5 + 13 runtime fixes"),
    ("M2 Verifiers & Guards", "PASS · 0 mutations", "47 blackboard entries · isolated"),
)

ELEGANCE_KPIS: tuple[tuple[str, str, str], ...] = (
    ("354", "Files Scanned", TEAL),
    ("183 / 171", "Grade A / B", INDIGO),
    ("0 C/D", "Zero Low Grades", AMBER),
)

ELEGANCE_LINES: tuple[str, ...] = (
    "zoe_hex_mesh.py                Grade A  62.46",
    "zoe_teamwork_roundtable.py     Grade A  61.49",
    "zoe_sisters.py                 Grade A  61.88",
    "build_teamwork_presentation.py Grade A  65.14",
    "title.sh                       Grade A  60.39",
    "workbench.py / honeycomb.py    Grade B  57.8 / 57.2",
    "stem / collab / orchestrator   Grade B  52.8 - 54.8",
)

OUTCOMES_BULLETS: tuple[str, ...] = (
    "Unification: Connected 9-Sister mesh, GEM 7th pane, stem_layering, CollaborationBridge, SharedReasoningOrchestrator, and honeycomb-rooms.",
    "Safety & Rigor: Default-on Theorem 15 ABSTAIN, Art. IX.3 dissent ledgers, SHA-256 tamper-evidence, and $0.00 offline councils.",
    "Deliverables: docs/TEAMWORK-IMPROVEMENTS.md, scripts/build_teamwork_presentation.py, and this 9-slide rendered & reviewed .pptx deck.",
)

M5_BULLETS: tuple[str, ...] = (
    "Phase 1 (Tiers 1-4): 101 / 101 opaque-box E2E tests passed (37 + 37 + 21 + 6; 0 skips).",
    "Phase 2 (Tier 5): 13 adversarial E2E tests added -> 114 / 114 E2E + 123 / 123 unit tests passed (0 skips).",
    "Hardening & Gate: 13 runtime gaps + 7 E2E tightenings remediated; NO_HIGH_OR_MEDIUM_GAPS / APPROVE / CLEAN.",
)

ATTRIBUTION_LINE = (
    "Attribution: Nicholas Michael Kloster (March 6, 2026) for A_tau(p) & Kloster-Jensen divergence  |  "
    "Gary Kildall & Digital Research contributors for GEM / GSX / Atari TOS desktop lineage."
)

SPEAKER_NOTES: dict[int, str] = {
    1: "Slide 1 introduces the Zoe Ecosystem Teamwork Improvements across M1-M5, highlighting 114/114 E2E tests, zero external actions, and $0.00 offline execution.",
    2: "Slide 2 summarizes the 4 disconnected monorepo islands and isolated Honeycomb plugin prioritized under 'let Zoe decide'.",
    3: "Slide 3 traces end-to-end data flow from Honeycomb Petal Capsules through Stem-Layering, Stage 4.5, Hex Mesh/Bridge, and the 7th GEM AES pane.",
    4: "Slide 4 covers Milestone M1: the acyclic zoe_teamwork_roundtable core, 9-sister hex coupling, and 7th AES pane.",
    5: "Slide 5 covers Milestone M2: offline 0-token teamwork plans, multi-peer CollaborationBridge abstention, and Stage 4.5 pre-quorum routing.",
    6: "Slide 6 covers Milestone M3: Honeycomb 9-sister parity, amber palette, link-safe SHA-256 capsules, lifecycle commands, and 26 unit tests.",
    7: "Slide 7 details docs/CONSTITUTION.md Articles I-X enforcement, epistemic firewall lanes, and untouched protected paths.",
    8: "Slide 8 presents verified M1-M5 unit, verifier, and E2E test counts alongside the Kloster-McCabe code elegance audit across all 354 monorepo modules.",
    9: "Slide 9 summarizes delivered M1-M5 outcomes, Phase 1 (101/101 Tiers 1-4) and Phase 2 (114/114 E2E, 123/123 unit, Tier-5 hardening) closure, and attributions.",
}


# ---------------------------------------------------------------------------
# Layer 3: Low-Level python-pptx Primitives (Small, Low Cyclomatic Complexity)
# ---------------------------------------------------------------------------
def _rgb(hex_color: str) -> RGBColor:
    """Convert '#RRGGBB' hex string into a python-pptx RGBColor."""
    clean = hex_color.lstrip("#")
    return RGBColor(int(clean[0:2], 16), int(clean[2:4], 16), int(clean[4:6], 16))


def _set_bg(slide, hex_color: str) -> None:
    """Set solid background color on a slide."""
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(hex_color)


def _add_rect(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    *,
    fill_hex: str,
    border_hex: str | None = None,
    border_pt: float = 1.0,
    rounded: bool = False,
):
    """Add a styled rectangle or rounded rectangle shape."""
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill_hex)
    if border_hex is not None:
        shape.line.color.rgb = _rgb(border_hex)
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    return shape


def _add_textbox(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    text: str,
    *,
    font_name: str = FONT_SANS,
    font_size: float = 11.5,
    color_hex: str = TEXT_BODY,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    valign: MSO_ANCHOR = MSO_ANCHOR.TOP,
    line_spacing: float = 1.15,
):
    """Add a word-wrapped textbox enforcing the >= 11pt minimum floor."""
    safe_size = max(11.0, float(font_size))
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    lines = text.split("\n")
    for idx, line in enumerate(lines):
        para = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = line_spacing
        run = para.add_run()
        run.text = line
        run.font.name = font_name
        run.font.size = Pt(safe_size)
        run.font.bold = bold
        run.font.color.rgb = _rgb(color_hex)
    return box


def _add_bullets(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    bullets: tuple[str, ...],
    *,
    font_size: float = 11.5,
    color_hex: str = TEXT_BODY,
    space_after_pt: float = 6.0,
) -> None:
    """Render clean bulleted paragraphs inside a bounded card region."""
    safe_size = max(11.0, float(font_size))
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, item in enumerate(bullets):
        para = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        para.line_spacing = 1.15
        para.space_after = Pt(space_after_pt)
        run = para.add_run()
        run.text = f"•  {item}"
        run.font.name = FONT_SANS
        run.font.size = Pt(safe_size)
        run.font.color.rgb = _rgb(color_hex)


def _add_header_chrome(slide, header: HeaderSpec, slide_num: int) -> None:
    """Render consistent editorial header chrome on Slides 2-9."""
    # Top accent bar + pill kicker + slide number counter
    _add_rect(slide, 0.0, 0.0, SLIDE_W, 0.08, fill_hex=header.accent_hex)
    _add_rect(slide, MARGIN_X, 0.24, 3.25, 0.30, fill_hex=header.accent_hex, rounded=True)
    _add_textbox(
        slide,
        MARGIN_X + 0.06,
        0.24,
        3.13,
        0.30,
        header.kicker,
        font_size=11.0,
        color_hex=HERO_TEXT,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_textbox(
        slide,
        11.68,
        0.24,
        1.10,
        0.30,
        f"{slide_num} / {TOTAL_SLIDES}",
        font_name=FONT_MONO,
        font_size=11.0,
        color_hex=TEXT_MUTED,
        bold=True,
        align=PP_ALIGN.RIGHT,
        valign=MSO_ANCHOR.MIDDLE,
    )
    # Main slide title, subtitle, and subtle divider rule
    _add_textbox(slide, MARGIN_X, 0.58, CONTENT_W, 0.44, header.title, font_size=24.0, color_hex=TEXT_DARK, bold=True)
    _add_textbox(slide, MARGIN_X, 1.04, CONTENT_W, 0.34, header.subtitle, font_size=12.5, color_hex=TEXT_MUTED)
    _add_rect(slide, MARGIN_X, 1.44, CONTENT_W, 0.02, fill_hex=BORDER_SLATE)


def _add_footer(slide) -> None:
    """Render standardized >= 11pt footer along bottom margin."""
    _add_rect(slide, MARGIN_X, 6.98, CONTENT_W, 0.015, fill_hex=BORDER_SLATE)
    _add_textbox(
        slide,
        MARGIN_X,
        7.04,
        CONTENT_W,
        0.32,
        FOOTER_TEXT,
        font_size=11.0,
        color_hex=TEXT_MUTED,
        valign=MSO_ANCHOR.MIDDLE,
    )


def _set_notes(slide, notes_text: str) -> None:
    """Attach speaker notes to a slide."""
    notes_frame = slide.notes_slide.notes_text_frame
    notes_frame.text = notes_text


# ---------------------------------------------------------------------------
# Layer 4: Reusable Composite Slide Widgets
# ---------------------------------------------------------------------------
def _style_table_cell(
    cell,
    text: str,
    *,
    fill_hex: str,
    color_hex: str,
    bold: bool = False,
    font_size: float = 11.0,
) -> None:
    """Apply clean fill, padding, and >= 11pt typography to one table cell."""
    cell.fill.solid()
    cell.fill.fore_color.rgb = _rgb(fill_hex)
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.10)
    cell.margin_right = Inches(0.10)
    cell.margin_top = Inches(0.06)
    cell.margin_bottom = Inches(0.06)
    tf = cell.text_frame
    tf.word_wrap = True
    para = tf.paragraphs[0]
    para.line_spacing = 1.12
    run = para.add_run()
    run.text = text
    run.font.name = FONT_SANS
    run.font.size = Pt(max(11.0, font_size))
    run.font.bold = bold
    run.font.color.rgb = _rgb(color_hex)


def _add_styled_table(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: tuple[str, ...],
    rows: tuple[tuple[str, ...], ...],
    col_widths: tuple[float, ...],
    *,
    header_hex: str,
) -> None:
    """Build a bordered light-editorial table with alternating row tints."""
    shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    table = shape.table
    for col_idx, col_w in enumerate(col_widths):
        table.columns[col_idx].width = Inches(col_w)
    # Style header row
    for col_idx, title in enumerate(headers):
        _style_table_cell(table.cell(0, col_idx), title, fill_hex=header_hex, color_hex=HERO_TEXT, bold=True)
    # Style body rows with subtle zebra striping
    for row_idx, row in enumerate(rows, start=1):
        bg = CARD_BG if row_idx % 2 == 1 else CARD_SLATE
        for col_idx, val in enumerate(row):
            _style_table_cell(
                table.cell(row_idx, col_idx),
                val,
                fill_hex=bg,
                color_hex=TEXT_DARK if col_idx == 0 else TEXT_BODY,
                bold=(col_idx == 0),
            )


def _add_pillar_card(slide, left: float, top: float, width: float, height: float, spec: CardSpec) -> None:
    """Render a vertical milestone pillar card with solid header, badge, and bullets."""
    _add_rect(slide, left, top, width, height, fill_hex=CARD_BG, border_hex=BORDER_SLATE, rounded=False)
    _add_rect(slide, left, top, width, 0.56, fill_hex=spec.accent_hex)
    _add_textbox(
        slide,
        left + 0.12,
        top + 0.04,
        width - 0.24,
        0.48,
        spec.title,
        font_size=13.5,
        color_hex=HERO_TEXT,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_rect(slide, left + 0.14, top + 0.68, width - 0.28, 0.34, fill_hex=CARD_SLATE, border_hex=BORDER_SLATE)
    _add_textbox(
        slide,
        left + 0.18,
        top + 0.68,
        width - 0.36,
        0.34,
        spec.badge,
        font_name=FONT_MONO,
        font_size=11.0,
        color_hex=spec.accent_hex,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_bullets(slide, left + 0.12, top + 1.12, width - 0.24, height - 1.24, spec.bullets, font_size=11.5)


def _add_quadrant_card(slide, left: float, top: float, width: float, height: float, spec: QuadrantSpec) -> None:
    """Render one quadrant card for M3 Honeycomb capabilities."""
    _add_rect(slide, left, top, width, height, fill_hex=CARD_BG, border_hex=BORDER_SLATE)
    _add_rect(slide, left, top, width, 0.09, fill_hex=AMBER)
    _add_textbox(slide, left + 0.14, top + 0.16, width - 0.28, 0.36, spec.title, font_size=13.5, color_hex=TEXT_DARK, bold=True)
    _add_bullets(slide, left + 0.14, top + 0.56, width - 0.28, height - 0.64, spec.bullets, font_size=11.5)


def _add_hero_kpi_card(slide, left: float, top: float, width: float, height: float, kpi: KpiSpec) -> None:
    """Render one dark-slate KPI summary card on the Hero Cover."""
    _add_rect(slide, left, top, width, height, fill_hex=HERO_CARD, border_hex=HERO_BORDER)
    _add_rect(slide, left, top, width, 0.08, fill_hex=kpi.accent_hex)
    _add_textbox(slide, left + 0.14, top + 0.18, width - 0.28, 0.56, kpi.value, font_size=28.0, color_hex=HERO_TEXT, bold=True)
    _add_textbox(slide, left + 0.14, top + 0.80, width - 0.28, 0.34, kpi.label, font_size=13.0, color_hex=kpi.accent_hex, bold=True)
    _add_textbox(slide, left + 0.14, top + 1.18, width - 0.28, 0.78, kpi.detail, font_size=11.0, color_hex=HERO_MUTED)


# ---------------------------------------------------------------------------
# Layer 5: 9 Focused Slide Builders + Deck Orchestrator + CLI
# ---------------------------------------------------------------------------
def _build_slide_1(slide) -> None:
    """Slide 1: Dark Hero Cover with 4 KPI cards and attribution."""
    _set_bg(slide, HERO_BG)
    _add_rect(slide, 0.65, 0.56, 3.85, 0.38, fill_hex=HERO_CARD, border_hex=AMBER_BRIGHT, rounded=True)
    _add_textbox(
        slide,
        0.72,
        0.56,
        3.70,
        0.38,
        "ZOE ECOSYSTEM  ·  NOV 27, 2026",
        font_size=11.0,
        color_hex=HERO_GOLD,
        bold=True,
        align=PP_ALIGN.CENTER,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_textbox(slide, 0.65, 1.24, 12.00, 0.90, "Unifying Zoe Multi-Agent Teamwork", font_size=36.0, color_hex=HERO_TEXT, bold=True)
    _add_textbox(
        slide,
        0.65,
        2.22,
        11.80,
        0.95,
        "From four disconnected monorepo islands and isolated terminal rooms to one typed, Theorem 15-arbitrated, offline-capable constitutional architecture.",
        font_size=16.0,
        color_hex=HERO_MUTED,
    )
    for idx, kpi in enumerate(HERO_KPIS):
        _add_hero_kpi_card(slide, 0.65 + idx * 3.12, 3.68, 2.86, 2.15, kpi)
    # Bottom deliverables and constitutional attribution strip
    _add_rect(slide, 0.65, 6.24, 12.03, 0.86, fill_hex=HERO_CARD, border_hex=HERO_BORDER)
    _add_textbox(
        slide,
        0.80,
        6.30,
        11.75,
        0.74,
        "Deliverables: docs/TEAMWORK-IMPROVEMENTS.md  |  scripts/build_teamwork_presentation.py  |  Zoe_Teamwork_Improvements_Nov27_2026.pptx\n"
        + ATTRIBUTION_LINE,
        font_size=11.0,
        color_hex=HERO_MUTED,
    )


def _build_slide_2(slide) -> None:
    """Slide 2: Teamwork Gaps Addressed & 'Let Zoe Decide' Prioritization."""
    _add_styled_table(
        slide,
        MARGIN_X,
        1.58,
        CONTENT_W,
        4.32,
        GAP_TABLE_HEADERS,
        GAP_TABLE_ROWS,
        GAP_COL_WIDTHS,
        header_hex=INDIGO,
    )
    # Bottom takeaway rationale banner
    _add_rect(slide, MARGIN_X, 6.06, CONTENT_W, 0.78, fill_hex=CARD_ALT, border_hex=BORDER_SLATE)
    _add_rect(slide, MARGIN_X, 6.06, 0.10, 0.78, fill_hex=INDIGO)
    _add_textbox(
        slide,
        MARGIN_X + 0.22,
        6.12,
        CONTENT_W - 0.36,
        0.66,
        "Prioritization Rationale: Connecting GEM, Zoe-Autonomy, and Honeycomb eliminates structural isolation across all 10 runtime components while preserving CONSTITUTION.md $0.00 offline execution and backward-compatible APIs.",
        font_size=11.5,
        color_hex=TEXT_DARK,
        valign=MSO_ANCHOR.MIDDLE,
    )


def _build_slide_3(slide) -> None:
    """Slide 3: Unified Cross-Ecosystem Teamwork Architecture."""
    # Top row: 3 connected pipeline stages
    for idx, spec in enumerate(ARCH_TOP_CARDS):
        x = MARGIN_X + idx * 4.26
        _add_pillar_card(slide, x, 1.58, 3.70, 2.28, spec)
        if idx < 2:
            _add_textbox(
                slide,
                x + 3.72,
                2.44,
                0.52,
                0.44,
                "→",
                font_size=20.0,
                color_hex=TEXT_DARK,
                bold=True,
                align=PP_ALIGN.CENTER,
                valign=MSO_ANCHOR.MIDDLE,
            )
    # Vertical flow connectors linking pipeline to convergence row
    for arrow_x in (2.20, 6.46, 10.72):
        _add_textbox(slide, arrow_x, 3.86, 0.44, 0.38, "↓", font_size=18.0, color_hex=TEAL, bold=True, align=PP_ALIGN.CENTER)
    # Bottom row: 2 convergence panels
    _add_pillar_card(slide, MARGIN_X, 4.26, 5.90, 2.58, ARCH_BOTTOM_CARDS[0])
    _add_pillar_card(slide, 6.88, 4.26, 5.90, 2.58, ARCH_BOTTOM_CARDS[1])


def _build_slide_4(slide) -> None:
    """Slide 4: M1 — 9-Sister Hex Mesh, Roundtable & GEM 7th Pane."""
    for idx, spec in enumerate(M1_CARDS):
        _add_pillar_card(slide, MARGIN_X + idx * 4.18, 1.58, 3.86, 5.26, spec)


def _build_slide_5(slide) -> None:
    """Slide 5: M2 — Offline Stem Layering, Multi-Peer Bridge & Pre-Quorum."""
    for idx, spec in enumerate(M2_CARDS):
        _add_pillar_card(slide, MARGIN_X + idx * 4.18, 1.58, 3.86, 5.26, spec)


def _build_slide_6(slide) -> None:
    """Slide 6: M3 — Honeycomb Rooms, Capsules & Roundtable Lifecycle."""
    positions = ((MARGIN_X, 1.58), (6.84, 1.58), (MARGIN_X, 4.34), (6.84, 4.34))
    for (x, y), spec in zip(positions, M3_QUADRANTS):
        _add_quadrant_card(slide, x, y, 5.94, 2.50, spec)


def _build_slide_7(slide) -> None:
    """Slide 7: Constitutional Invariants & Epistemic Firewall."""
    _add_rect(slide, MARGIN_X, 1.58, 5.30, 5.26, fill_hex=CARD_BG, border_hex=BORDER_SLATE)
    _add_rect(slide, MARGIN_X, 1.58, 5.30, 0.56, fill_hex=ROSE)
    _add_textbox(
        slide,
        MARGIN_X + 0.14,
        1.62,
        5.02,
        0.48,
        "Epistemic & Dissent Firewall (Art. III / IX.3 / X)",
        font_size=13.5,
        color_hex=HERO_TEXT,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_bullets(slide, MARGIN_X + 0.12, 2.26, 5.06, 4.46, CONSTITUTION_LEFT_BULLETS, font_size=11.5, space_after_pt=8.0)
    _add_styled_table(
        slide,
        6.15,
        1.58,
        6.63,
        5.26,
        CONSTITUTION_TABLE_HEADERS,
        CONSTITUTION_TABLE_ROWS,
        CONSTITUTION_COL_WIDTHS,
        header_hex=ROSE,
    )


def _build_slide_8(slide) -> None:
    """Slide 8: Automated Verification Runs & Monorepo Elegance Scorecard."""
    _add_styled_table(
        slide,
        MARGIN_X,
        1.58,
        6.55,
        5.26,
        VERIFY_TABLE_HEADERS,
        VERIFY_TABLE_ROWS,
        VERIFY_COL_WIDTHS,
        header_hex=INDIGO,
    )
    # Right panel: Kloster-McCabe Code Elegance Scorecard
    rx = 7.35
    rw = 5.43
    _add_rect(slide, rx, 1.58, rw, 5.26, fill_hex=CARD_BG, border_hex=BORDER_SLATE)
    _add_rect(slide, rx, 1.58, rw, 0.56, fill_hex=TEAL)
    _add_textbox(
        slide,
        rx + 0.14,
        1.62,
        rw - 0.28,
        0.48,
        "Monorepo Code Elegance Audit",
        font_size=13.5,
        color_hex=HERO_TEXT,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    for idx, (val, lbl, col) in enumerate(ELEGANCE_KPIS):
        kx = rx + 0.16 + idx * 1.73
        _add_rect(slide, kx, 2.28, 1.63, 0.98, fill_hex=CARD_SLATE, border_hex=BORDER_SLATE)
        _add_rect(slide, kx, 2.28, 1.63, 0.06, fill_hex=col)
        _add_textbox(slide, kx + 0.06, 2.38, 1.51, 0.44, val, font_size=18.0, color_hex=TEXT_DARK, bold=True, align=PP_ALIGN.CENTER)
        _add_textbox(slide, kx + 0.06, 2.86, 1.51, 0.34, lbl, font_size=11.0, color_hex=TEXT_MUTED, align=PP_ALIGN.CENTER)
    _add_textbox(
        slide,
        rx + 0.16,
        3.38,
        rw - 0.32,
        0.64,
        "Mean MI >= 60.1  |  parse_errors = 0  |  Theorem 4 SymPy 250/250 verified",
        font_size=11.5,
        color_hex=TEXT_DARK,
        bold=True,
    )
    _add_rect(slide, rx + 0.16, 4.04, rw - 0.32, 2.66, fill_hex=CARD_SLATE, border_hex=BORDER_SLATE)
    _add_textbox(
        slide,
        rx + 0.22,
        4.12,
        rw - 0.44,
        2.52,
        "\n".join(ELEGANCE_LINES),
        font_name=FONT_MONO,
        font_size=11.0,
        color_hex=TEXT_DARK,
        line_spacing=1.18,
    )


def _build_slide_9(slide) -> None:
    """Slide 9: Delivered Outcomes, E2E Pass & Tier-5 Closure (M5)."""
    # Left card: Delivered M1-M5 Outcomes
    _add_rect(slide, MARGIN_X, 1.58, 5.90, 4.44, fill_hex=CARD_BG, border_hex=BORDER_SLATE)
    _add_rect(slide, MARGIN_X, 1.58, 5.90, 0.56, fill_hex=TEAL)
    _add_textbox(
        slide,
        MARGIN_X + 0.14,
        1.62,
        5.62,
        0.48,
        "Delivered Outcomes (M1-M5 Complete)",
        font_size=13.5,
        color_hex=HERO_TEXT,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_bullets(slide, MARGIN_X + 0.12, 2.26, 5.66, 3.64, OUTCOMES_BULLETS, font_size=11.5, space_after_pt=8.0)

    # Right card: M5 E2E Gate & Tier-5 Closure
    _add_rect(slide, 6.85, 1.58, 5.93, 4.44, fill_hex=CARD_BG, border_hex=BORDER_SLATE)
    _add_rect(slide, 6.85, 1.58, 5.93, 0.56, fill_hex=INDIGO)
    _add_textbox(
        slide,
        6.99,
        1.62,
        5.65,
        0.48,
        "M5 E2E Gate & Tier-5 Closure (DONE)",
        font_size=13.5,
        color_hex=HERO_TEXT,
        bold=True,
        valign=MSO_ANCHOR.MIDDLE,
    )
    _add_bullets(slide, 6.97, 2.26, 5.69, 3.64, M5_BULLETS, font_size=11.5, space_after_pt=8.0)

    # Bottom attribution & verification command bar
    _add_rect(slide, MARGIN_X, 6.14, CONTENT_W, 0.72, fill_hex=CARD_SLATE, border_hex=BORDER_SLATE)
    _add_rect(slide, MARGIN_X, 6.14, 0.10, 0.72, fill_hex=TEXT_DARK)
    _add_textbox(
        slide,
        MARGIN_X + 0.20,
        6.18,
        CONTENT_W - 0.34,
        0.64,
        ATTRIBUTION_LINE,
        font_size=11.0,
        color_hex=TEXT_DARK,
        valign=MSO_ANCHOR.MIDDLE,
    )


SLIDE_BUILDERS: tuple[Callable[[object], None], ...] = (
    _build_slide_1,
    _build_slide_2,
    _build_slide_3,
    _build_slide_4,
    _build_slide_5,
    _build_slide_6,
    _build_slide_7,
    _build_slide_8,
    _build_slide_9,
)


def build_deck(output_path: Path = DEFAULT_OUTPUT) -> Path:
    """Create the 9-slide widescreen presentation and save it to ``output_path``."""
    prs = Presentation()
    prs.slide_width = Inches(SLIDE_W)
    prs.slide_height = Inches(SLIDE_H)
    blank_layout = prs.slide_layouts[6]

    for slide_num, builder in enumerate(SLIDE_BUILDERS, start=1):
        slide = prs.slides.add_slide(blank_layout)
        if slide_num > 1:
            _set_bg(slide, LIGHT_BG)
            _add_header_chrome(slide, SLIDE_HEADERS[slide_num], slide_num)
        builder(slide)
        if slide_num > 1:
            _add_footer(slide)
        _set_notes(slide, SPEAKER_NOTES[slide_num])

    resolved = Path(output_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(resolved))
    return resolved


def build_parser() -> argparse.ArgumentParser:
    """Build CLI argument parser for presentation generation."""
    parser = argparse.ArgumentParser(description="Build Zoe Teamwork Improvements PPTX deck.")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Destination .pptx file (default: {DEFAULT_OUTPUT})",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning exit status 0 on success."""
    args = build_parser().parse_args(argv)
    out = build_deck(args.output)
    print(f"Wrote presentation: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
