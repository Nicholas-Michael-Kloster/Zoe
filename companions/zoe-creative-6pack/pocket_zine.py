"""R6: 1-Sheet Printable Fold-Up "Pocket Frontier Zine" Generator (pure Python stdlib).

Generates an 8-page US Letter landscape (11" x 8.5", viewBox="0 0 1100 850")
single-sheet imposition SVG with:
  - Top row (upside-down via rotate(180, cx, cy)): Pages 7, 6, 5, 4
  - Bottom row (upright):                          Pages 8, 1, 2, 3
  - Center cut slit along y=425, x=275..825 and dashed fold guides
  - Kloster A_tau(p) + Theorem 15, 9-Sister Honeycomb axial (q,r) map,
    Logo/BASIC/Forth cheat sheets, Workstation V2 exploded schematic (Parts 01-16),
    Natural Philosophy / SID 6581 reference, and 4-step folding instructions.
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from typing import Any
from xml.sax.saxutils import escape as xml_escape

import creative_common as cc

__all__ = [
    "PANEL_W",
    "PANEL_H",
    "SHEET_W",
    "SHEET_H",
    "IMPOSITION_LAYOUT",
    "generate_zine_svg",
    "generate_printable_html",
    "generate_zine_bundle",
]

PANEL_W: float = 275.0
PANEL_H: float = 425.0
SHEET_W: float = 1100.0
SHEET_H: float = 850.0

# (row, col, page_number, rotated_180)
IMPOSITION_LAYOUT: tuple[tuple[int, int, int, bool], ...] = (
    (0, 0, 7, True),
    (0, 1, 6, True),
    (0, 2, 5, True),
    (0, 3, 4, True),
    (1, 0, 8, False),
    (1, 1, 1, False),
    (1, 2, 2, False),
    (1, 3, 3, False),
)


def _panel_frame(page_num: int, title: str, subtitle: str, accent: str) -> list[str]:
    return [
        f'  <rect x="8" y="8" width="259" height="409" rx="6" fill="#fcf8ee" stroke="#221e1a" stroke-width="1.3" />',
        f'  <rect x="13" y="13" width="249" height="399" rx="4" fill="none" stroke="{accent}" stroke-width="0.8" />',
        f'  <rect x="13" y="13" width="249" height="34" rx="3" fill="{accent}" />',
        f'  <text x="22" y="34" fill="#ffffff" font-family="Georgia, serif" font-weight="bold" font-size="11.5" letter-spacing="0.5">{xml_escape(title)}</text>',
        f'  <text x="254" y="33" text-anchor="end" fill="#fff4d8" font-family="monospace" font-size="9">Page {page_num}</text>',
        f'  <text x="22" y="59" fill="#5e5347" font-family="monospace" font-size="7.8">{xml_escape(subtitle)}</text>',
        f'  <line x1="20" y1="65" x2="255" y2="65" stroke="#c8bea8" stroke-width="0.8" />',
        f'  <text x="137.5" y="405" text-anchor="middle" fill="#6b6052" font-family="monospace" font-size="7">ZOE FRONTIER OS · Page {page_num} · executed=false</text>',
    ]


def _hex_points(cx: float, cy: float, r: float) -> str:
    # Flat-topped regular hexagon
    pts = []
    for k in range(6):
        ang = math.radians(60 * k)
        pts.append(f"{cx + r * math.cos(ang):.2f},{cy + r * math.sin(ang):.2f}")
    return " ".join(pts)


def _page_1_cover() -> list[str]:
    lines = _panel_frame(1, "POCKET FRONTIER ZINE", "1-SHEET FOLD-UP FIELD MANUAL", "#b84a39")
    # Ruby hex signet centerpiece
    lines.extend([
        f'  <polygon points="{_hex_points(137.5, 165, 64)}" fill="#f8ece4" stroke="#b84a39" stroke-width="2.2" />',
        f'  <polygon points="{_hex_points(137.5, 165, 50)}" fill="#f35670" fill-opacity="0.18" stroke="#221e1a" stroke-width="1.2" />',
        f'  <polygon points="{_hex_points(137.5, 165, 28)}" fill="#f35670" stroke="#221e1a" stroke-width="1.2" />',
        '  <text x="137.5" y="169" text-anchor="middle" fill="#ffffff" font-family="monospace" font-weight="bold" font-size="11">ZOE</text>',
        '  <text x="137.5" y="254" text-anchor="middle" fill="#221e1a" font-family="Georgia, serif" font-weight="bold" font-size="14">FRONTIER OS</text>',
        '  <text x="137.5" y="272" text-anchor="middle" fill="#1d5b6b" font-family="monospace" font-size="9">8-PAGE LETTER FOLDABLE</text>',
        '  <text x="137.5" y="288" text-anchor="middle" fill="#5e5347" font-family="monospace" font-size="8">9 Sisters · A_tau(p) · V2 CAD</text>',
        '  <rect x="24" y="308" width="227" height="80" rx="4" fill="#f3ecdb" stroke="#221e1a" stroke-width="0.9" />',
        '  <text x="32" y="324" fill="#221e1a" font-family="monospace" font-weight="bold" font-size="8">EPISTEMIC FIREWALL</text>',
        '  <text x="32" y="339" fill="#1d5b6b" font-family="monospace" font-size="7.6">executed = False</text>',
        '  <text x="32" y="352" fill="#1d5b6b" font-family="monospace" font-size="7.6">sentience_claimed = False</text>',
        '  <text x="32" y="365" fill="#1d5b6b" font-family="monospace" font-size="7.6">cure_claim = False</text>',
        '  <text x="32" y="378" fill="#1d5b6b" font-family="monospace" font-size="7.6">tokens_used = 0  |  zero-CDN</text>',
    ])
    return lines


def _page_2_kloster(tau: float) -> list[str]:
    lines = _panel_frame(2, "KLOSTER A_tau(p)", "THEOREM 15 & ACCESSIBLE VOLUME", "#1d5b6b")
    lines.extend([
        '  <rect x="22" y="75" width="231" height="62" rx="4" fill="#eef4f6" stroke="#1d5b6b" stroke-width="1" />',
        '  <text x="137.5" y="95" text-anchor="middle" fill="#221e1a" font-family="Georgia, serif" font-weight="bold" font-size="12">A_tau(p) = sum 1[ p(x) &gt; tau ]</text>',
        f'  <text x="137.5" y="112" text-anchor="middle" fill="#1d5b6b" font-family="monospace" font-size="8">Strict threshold (tau = {tau:.2f}, orig. 2026-03-06)</text>',
        '  <text x="137.5" y="126" text-anchor="middle" fill="#5e5347" font-family="monospace" font-size="7.5">Equality p(x) == tau strictly excluded</text>',
        '  <text x="22" y="156" fill="#221e1a" font-family="monospace" font-weight="bold" font-size="8.5">THEOREM 15 DIVERSITY &amp; COHERENCE</text>',
        '  <text x="22" y="172" fill="#221e1a" font-family="monospace" font-size="7.8">H(p) = -sum p(x) log2 p(x)</text>',
        '  <text x="22" y="186" fill="#221e1a" font-family="monospace" font-size="7.8">D_K  = JS(p_bar) = H(p_bar) - sum w_i H(p_i)</text>',
        '  <text x="22" y="200" fill="#221e1a" font-family="monospace" font-size="7.8">C_K  = 1 - D_K / H(p_bar)</text>',
        '  <text x="22" y="214" fill="#b84a39" font-family="monospace" font-size="7.8">S(w) = -log(p(w) + 1e-15)  [word surprise]</text>',
        '  <line x1="22" y1="224" x2="253" y2="224" stroke="#c8bea8" stroke-width="0.8" />',
        '  <text x="22" y="240" fill="#221e1a" font-family="monospace" font-weight="bold" font-size="8.5">ARBITRATION VERDICTS</text>',
        '  <text x="22" y="255" fill="#1d5b6b" font-family="monospace" font-size="7.6">1. COORDINATE_CONSENSUS (D_K &gt; 0, C_K &gt;= 0.45)</text>',
        '  <text x="22" y="269" fill="#b84a39" font-family="monospace" font-size="7.6">2. ECHO_CHAMBER_WARNING (D_K &lt;= 1e-9)</text>',
        '  <text x="22" y="283" fill="#6b6052" font-family="monospace" font-size="7.6">3. ABSTAIN (low coherence or &lt; 2 agents)</text>',
    ])
    # Mini bar plot showing strict p > tau cutoff
    bars = [0.34, 0.24, 0.16, 0.09, 0.08, 0.05, 0.04]
    bx0, by_base, bw, scale_h = 34.0, 378.0, 22.0, 190.0
    tau_y = by_base - tau * scale_h
    lines.append(f'  <line x1="26" y1="{by_base:.1f}" x2="246" y2="{by_base:.1f}" stroke="#221e1a" stroke-width="1" />')
    for idx, val in enumerate(bars):
        bh = val * scale_h
        bx = bx0 + idx * 30.0
        col = "#1d5b6b" if val > tau else "#c8bea8"
        lines.append(f'  <rect x="{bx:.1f}" y="{by_base - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{col}" stroke="#221e1a" stroke-width="0.7" />')
    lines.append(f'  <line x1="26" y1="{tau_y:.1f}" x2="246" y2="{tau_y:.1f}" stroke="#b84a39" stroke-width="1.1" stroke-dasharray="4,2" />')
    lines.append(f'  <text x="244" y="{tau_y - 4:.1f}" text-anchor="end" fill="#b84a39" font-family="monospace" font-size="7.2">tau={tau:.2f} (A_tau=4)</text>')
    return lines


def _page_3_sisters() -> list[str]:
    lines = _panel_frame(3, "9-SISTER HONEYCOMB", "AXIAL (q, r) HEXAGONAL TOPOLOGY", "#7b2cbf")
    # Flat-topped axial to pixel inside [24..251, 90..290]
    ox, oy = 137.5, 195.0
    hex_r = 25.0
    # Draw neighbor edges first
    drawn_edges: set[tuple[str, str]] = set()
    pos_map: dict[str, tuple[float, float]] = {}
    for s in cc.CANONICAL_SISTERS:
        px = ox + hex_r * 1.55 * s["q"]
        py = oy + hex_r * math.sqrt(3.0) * 1.02 * (s["r"] + 0.5 * s["q"])
        pos_map[s["id"]] = (px, py)
    for s in cc.CANONICAL_SISTERS:
        sid = s["id"]
        x0, y0 = pos_map[sid]
        for nb in cc.hex_neighbors(sid):
            pair = (sid, nb) if sid < nb else (nb, sid)
            if pair not in drawn_edges:
                drawn_edges.add(pair)
                x1, y1 = pos_map[nb]
                lines.append(f'  <line x1="{x0:.1f}" y1="{y0:.1f}" x2="{x1:.1f}" y2="{y1:.1f}" stroke="#8c7f70" stroke-width="1.1" />')

    for s in cc.CANONICAL_SISTERS:
        px, py = pos_map[s["id"]]
        fill = s["color"]
        lines.append(f'  <polygon points="{_hex_points(px, py, 20.0)}" fill="{fill}" fill-opacity="0.24" stroke="#221e1a" stroke-width="1.1" />')
        lines.append(f'  <text x="{px:.1f}" y="{py - 1:.1f}" text-anchor="middle" fill="#221e1a" font-family="monospace" font-weight="bold" font-size="7.5">{xml_escape(s["id"].upper())}</text>')
        lines.append(f'  <text x="{px:.1f}" y="{py + 8:.1f}" text-anchor="middle" fill="#4b4238" font-family="monospace" font-size="6.4">({s["q"]},{s["r"]})</text>')

    # Compact roster table below hex diagram
    y = 294
    for s in cc.CANONICAL_SISTERS:
        row_txt = f'{s["slot"]}. {s["id"]:<5} ({s["q"]:>2},{s["r"]:>2}) {s["signet"]:<6} {s["realm"]}'
        lines.append(f'  <text x="24" y="{y}" fill="#221e1a" font-family="monospace" font-size="7.1">{xml_escape(row_txt)}</text>')
        y += 11
    return lines


def _page_4_logo() -> list[str]:
    lines = _panel_frame(4, "LOGO TURTLE", "VECTOR GRAPHICS CHEAT SHEET", "#00875a")
    cmds = [
        ("FD n / FORWARD n", "Move forward n steps"),
        ("BK n / BACK n", "Move backward n steps"),
        ("RT a / RIGHT a", "Turn clockwise a deg"),
        ("LT a / LEFT a", "Turn counter-CW a deg"),
        ("PU / PENUP", "Lift pen (no trace)"),
        ("PD / PENDOWN", "Lower pen to draw"),
        ("HOME / CS", "Reset pos or clear"),
        ("ARC a r", "Sweep arc angle a, rad r"),
        ("SETCOLOR c", "Select palette index"),
        ("REPEAT n [ ... ]", "Loop n x w/ REPCOUNT"),
        ("MAKE \"V val", "Bind global variable"),
        ("TO POLY :N :S", "Define procedure ... END"),
    ]
    y = 84
    for cmd, desc in cmds:
        lines.append(f'  <text x="22" y="{y}" fill="#006644" font-family="monospace" font-weight="bold" font-size="7.5">{xml_escape(cmd)}</text>')
        lines.append(f'  <text x="128" y="{y}" fill="#221e1a" font-family="monospace" font-size="7.2">{xml_escape(desc)}</text>')
        y += 14

    lines.extend([
        '  <rect x="22" y="256" width="231" height="132" rx="4" fill="#eef6f1" stroke="#00875a" stroke-width="0.9" />',
        '  <text x="30" y="271" fill="#006644" font-family="monospace" font-weight="bold" font-size="7.8">TURTLE EXAMPLE: SPIRO HEX</text>',
        '  <text x="30" y="284" fill="#221e1a" font-family="monospace" font-size="7.2">REPEAT 18 [ REPEAT 6 [ FD 28 RT 60 ] RT 20 ]</text>',
    ])
    # Draw mini turtle spirograph
    tcx, tcy = 137.5, 338.0
    for k in range(18):
        ang = math.radians(k * 20)
        x1 = tcx + 36 * math.cos(ang)
        y1 = tcy + 36 * math.sin(ang)
        x2 = tcx + 36 * math.cos(ang + math.pi / 3)
        y2 = tcy + 36 * math.sin(ang + math.pi / 3)
        lines.append(f'  <polygon points="{tcx:.1f},{tcy:.1f} {x1:.1f},{y1:.1f} {x2:.1f},{y2:.1f}" fill="none" stroke="#00875a" stroke-width="0.8" />')
    return lines


def _page_5_basic_forth() -> list[str]:
    lines = _panel_frame(5, "BASIC & FORTH", "RETRO LANG & RPN STACK SHEET", "#2a5ca8")
    lines.extend([
        '  <text x="22" y="84" fill="#2a5ca8" font-family="monospace" font-weight="bold" font-size="8.6">1980s BASIC (160x100 CRT)</text>',
        '  <text x="22" y="98" fill="#221e1a" font-family="monospace" font-size="7.2">10 REM / LET X = 42 : PRINT X;</text>',
        '  <text x="22" y="111" fill="#221e1a" font-family="monospace" font-size="7.2">20 FOR I=1 TO 10 STEP 2 : NEXT I</text>',
        '  <text x="22" y="124" fill="#221e1a" font-family="monospace" font-size="7.2">30 IF X&gt;10 THEN GOSUB 100 ELSE 40</text>',
        '  <text x="22" y="137" fill="#221e1a" font-family="monospace" font-size="7.2">40 DIM A(16) : DATA 1,2 : READ V</text>',
        '  <text x="22" y="150" fill="#221e1a" font-family="monospace" font-size="7.2">50 PLOT X,Y,C : LINE X0,Y0,X1,Y1,C</text>',
        '  <text x="22" y="163" fill="#221e1a" font-family="monospace" font-size="7.2">60 SIN COS ABS INT SQR : END</text>',
        '  <line x1="22" y1="176" x2="253" y2="176" stroke="#c8bea8" stroke-width="0.9" />',
        '  <text x="22" y="192" fill="#b84a39" font-family="monospace" font-weight="bold" font-size="8.6">FORTH RPN VIRTUAL MACHINE</text>',
        '  <text x="22" y="207" fill="#221e1a" font-family="monospace" font-size="7.3">: SQ ( n -- n^2 ) DUP * ;</text>',
        '  <text x="22" y="221" fill="#221e1a" font-family="monospace" font-size="7.3">STACK: DUP  DROP  SWAP  OVER  ROT</text>',
        '  <text x="22" y="235" fill="#221e1a" font-family="monospace" font-size="7.3">MATH:  +  -  *  /  MOD  */  ABS</text>',
        '  <text x="22" y="249" fill="#221e1a" font-family="monospace" font-size="7.3">LOOP:  DO .. LOOP / +LOOP / I / J</text>',
        '  <text x="22" y="263" fill="#221e1a" font-family="monospace" font-size="7.3">CTRL:  BEGIN .. UNTIL / WHILE REPEAT</text>',
        '  <text x="22" y="277" fill="#221e1a" font-family="monospace" font-size="7.3">COND:  IF .. ELSE .. THEN  EXIT</text>',
        '  <text x="22" y="291" fill="#221e1a" font-family="monospace" font-size="7.3">MEM:   VARIABLE CONSTANT @ ! +!</text>',
        '  <text x="22" y="305" fill="#221e1a" font-family="monospace" font-size="7.3">IO:    .  .S  CR  EMIT  ."  WORDS</text>',
        '  <rect x="22" y="320" width="231" height="68" rx="4" fill="#eef2fa" stroke="#2a5ca8" stroke-width="0.9" />',
        '  <text x="30" y="336" fill="#2a5ca8" font-family="monospace" font-weight="bold" font-size="7.6">RPN STACK TRACE: 3 4 + DUP *</text>',
        '  <text x="30" y="351" fill="#221e1a" font-family="monospace" font-size="7.3">[3] -&gt; [3, 4] -&gt; [7] -&gt; [7, 7] -&gt; [49]</text>',
        '  <text x="30" y="366" fill="#5e5347" font-family="monospace" font-size="7.1">Deterministic zero-token offline execution</text>',
    ])
    return lines


def _page_6_workstation_v2() -> list[str]:
    lines = _panel_frame(6, "WORKSTATION V2", "EXPLODED SCHEMATIC (PARTS 01-16)", "#c26b17")
    # Exploded schematic blocks
    lines.extend([
        '  <rect x="24" y="75" width="227" height="122" rx="4" fill="#f7f1e3" stroke="#c26b17" stroke-width="0.9" />',
        # Top OLED Cradle (07) + Wing Doors (08, 09) + Hinges (10, 11)
        '  <rect x="38" y="92" width="32" height="44" rx="2" fill="#e5d7be" stroke="#221e1a" stroke-width="0.9" />',
        '  <text x="54" y="117" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="7">08</text>',
        '  <rect x="78" y="88" width="118" height="52" rx="3" fill="#dce8f2" stroke="#1d5b6b" stroke-width="1.2" />',
        '  <text x="137" y="112" text-anchor="middle" fill="#1d5b6b" font-family="monospace" font-weight="bold" font-size="8">07 OLED CRADLE</text>',
        '  <text x="137" y="125" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="6.8">72mm 3-Lead Receiver</text>',
        '  <rect x="204" y="92" width="32" height="44" rx="2" fill="#e5d7be" stroke="#221e1a" stroke-width="0.9" />',
        '  <text x="220" y="117" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="7">09</text>',
        # Mast (06) + Twist-Lock (01/02) + Pen-Clicker (03-05)
        '  <line x1="137" y1="140" x2="137" y2="154" stroke="#b84a39" stroke-width="1.3" stroke-dasharray="2,2" />',
        '  <rect x="108" y="154" width="58" height="15" rx="2" fill="#f3d2c6" stroke="#b84a39" stroke-width="1" />',
        '  <text x="137" y="164" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="6.8">01/02 72mm</text>',
        # Compute Blade (12) & Base (13) & R2 Snap-Ons (14-16)
        '  <rect x="42" y="174" width="60" height="16" rx="2" fill="#e5f2e8" stroke="#00875a" stroke-width="0.9" />',
        '  <text x="72" y="185" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="6.8">12 BLADE</text>',
        '  <rect x="107" y="174" width="60" height="16" rx="2" fill="#e5d7be" stroke="#221e1a" stroke-width="0.9" />',
        '  <text x="137" y="185" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="6.8">13 75Wh BASE</text>',
        '  <rect x="172" y="174" width="62" height="16" rx="2" fill="#f8e8c8" stroke="#c26b17" stroke-width="0.9" />',
        '  <text x="203" y="185" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="6.8">14-16 SNAP</text>',
    ])
    parts_list = [
        "01 Male Twist-Lock Puck (72mm 3-lead)",
        "02 Female Dock Receiver (83mm M4 PCD)",
        "03-05 Pen-Clicker Barrel, Crown & Rotor",
        "06 3-Stage D-Flat Telescoping Mast",
        "07 Center OLED Cradle (168x126x31mm)",
        "08-09 L/R Armored Wing Doors",
        "10-11 15/25/180 deg Magnetic Hinges",
        "12 Rear Compute Blade (M2.5 SBC)",
        "13 Weighted 75 Wh Folding Base",
        "14 R2 Snap-On Solar / LiFePO4 Puck",
        "15 R2 Snap-On Rotary Macro-Dial Pod",
        "16 R2 Snap-On Rugged Comms/SDR Pod",
    ]
    y = 212
    for row in parts_list:
        lines.append(f'  <text x="22" y="{y}" fill="#221e1a" font-family="monospace" font-size="7.1">{xml_escape(row)}</text>')
        y += 14.5
    return lines


def _page_7_nat_phil_sid() -> list[str]:
    lines = _panel_frame(7, "NAT PHIL & SID", "HAECKEL MATH & MOS 6581 AUDIO", "#5a468c")
    lines.extend([
        '  <text x="22" y="84" fill="#5a468c" font-family="monospace" font-weight="bold" font-size="8.2">NATURAL PHILOSOPHY GEOMETRY</text>',
        '  <text x="22" y="99" fill="#221e1a" font-family="monospace" font-size="7.3">Phyllotaxis: theta = k * 137.507764 deg</text>',
        '  <text x="22" y="113" fill="#221e1a" font-family="monospace" font-size="7.3">Nautilus:    r(t) = a * exp(b * t)</text>',
        '  <text x="22" y="127" fill="#221e1a" font-family="monospace" font-size="7.3">Girih D_10:  Hankin alpha in [36, 72] deg</text>',
        '  <text x="22" y="141" fill="#221e1a" font-family="monospace" font-size="7.3">Braille 2x4: U+2800..U+28FF (72x24)</text>',
        '  <line x1="22" y1="152" x2="253" y2="152" stroke="#c8bea8" stroke-width="0.8" />',
        '  <text x="22" y="168" fill="#b84a39" font-family="monospace" font-weight="bold" font-size="8.2">MOS 6581 SID 3-VOICE SYNTH</text>',
        '  <text x="22" y="183" fill="#221e1a" font-family="monospace" font-size="7.3">V1/V2/V3: Tri | Saw | Pulse | 23b LFSR</text>',
        '  <text x="22" y="197" fill="#221e1a" font-family="monospace" font-size="7.3">Envelope: 4-bit Attack/Decay/Sustain/Rel</text>',
        '  <text x="22" y="211" fill="#221e1a" font-family="monospace" font-size="7.3">Filter:   11-bit Cutoff SVF (LP/BP/HP)</text>',
        '  <text x="22" y="225" fill="#221e1a" font-family="monospace" font-size="7.3">Mapping:  Syllable -> Gate, A_tau -> Arp</text>',
    ])
    # Mini phyllotaxis spiral illustration
    cx, cy = 137.5, 312.0
    lines.append(f'  <circle cx="{cx:.1f}" cy="{cy:.1f}" r="66" fill="#f3effa" stroke="#5a468c" stroke-width="1" />')
    ga = math.radians(137.50776405)
    for k in range(1, 56):
        r = 58.0 * math.sqrt(k / 55.0)
        th = k * ga
        px = cx + r * math.cos(th)
        py = cy + r * math.sin(th)
        col = "#b84a39" if k % 13 == 0 else ("#1d5b6b" if k % 8 == 0 else "#5a468c")
        lines.append(f'  <circle cx="{px:.1f}" cy="{py:.1f}" r="{1.4 + 1.4*(k/55):.1f}" fill="{col}" />')
    return lines


def _page_8_folding_guide() -> list[str]:
    lines = _panel_frame(8, "FOLD & CHARTER", "1-SHEET ASSEMBLY + INVARIANTS", "#221e1a")
    steps = [
        ("STEP 1: HAMBURGER FOLD", "Fold sheet lengthwise along y=425 (printed side OUT)."),
        ("STEP 2: CENTER CUT SLIT", "Open flat, fold widthwise at x=550, cut center slit."),
        ("STEP 3: PUSH TO + CROSS", "Stand sheet on edge & push outer panels toward center."),
        ("STEP 4: WRAP BOOKLET", "Fold arms counterclockwise so Page 1 leads to 2..8."),
    ]
    y = 84
    for hdr, body in steps:
        lines.append(f'  <text x="22" y="{y}" fill="#b84a39" font-family="monospace" font-weight="bold" font-size="7.7">{xml_escape(hdr)}</text>')
        lines.append(f'  <text x="22" y="{y + 12}" fill="#221e1a" font-family="monospace" font-size="6.9">{xml_escape(body)}</text>')
        y += 30

    # Mini imposition diagram showing slit (NO rotate(180 anywhere here!)
    lines.extend([
        '  <rect x="34" y="210" width="207" height="100" fill="#fffdf6" stroke="#221e1a" stroke-width="1" />',
        '  <line x1="85.75" y1="210" x2="85.75" y2="310" stroke="#8c7f70" stroke-width="0.8" stroke-dasharray="3,2" />',
        '  <line x1="137.5" y1="210" x2="137.5" y2="310" stroke="#8c7f70" stroke-width="0.8" stroke-dasharray="3,2" />',
        '  <line x1="189.25" y1="210" x2="189.25" y2="310" stroke="#8c7f70" stroke-width="0.8" stroke-dasharray="3,2" />',
        '  <line x1="34" y1="260" x2="241" y2="260" stroke="#8c7f70" stroke-width="0.8" stroke-dasharray="3,2" />',
        '  <line x1="85.75" y1="260" x2="189.25" y2="260" stroke="#b84a39" stroke-width="2.2" />',
        '  <text x="137.5" y="255" text-anchor="middle" fill="#b84a39" font-family="monospace" font-size="6.8">CUT SLIT</text>',
        '  <text x="60" y="238" text-anchor="middle" fill="#5e5347" font-family="monospace" font-size="7.5">P7 (inv)</text>',
        '  <text x="111" y="238" text-anchor="middle" fill="#5e5347" font-family="monospace" font-size="7.5">P6 (inv)</text>',
        '  <text x="163" y="238" text-anchor="middle" fill="#5e5347" font-family="monospace" font-size="7.5">P5 (inv)</text>',
        '  <text x="215" y="238" text-anchor="middle" fill="#5e5347" font-family="monospace" font-size="7.5">P4 (inv)</text>',
        '  <text x="60" y="290" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="7.5">P8</text>',
        '  <text x="111" y="290" text-anchor="middle" fill="#b84a39" font-family="monospace" font-weight="bold" font-size="7.5">P1 COVER</text>',
        '  <text x="163" y="290" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="7.5">P2</text>',
        '  <text x="215" y="290" text-anchor="middle" fill="#221e1a" font-family="monospace" font-size="7.5">P3</text>',
        '  <rect x="22" y="324" width="231" height="64" rx="4" fill="#f2ede0" stroke="#221e1a" stroke-width="0.9" />',
        '  <text x="30" y="340" fill="#221e1a" font-family="monospace" font-weight="bold" font-size="7.6">CONSTITUTIONAL INVARIANTS</text>',
        '  <text x="30" y="354" fill="#1d5b6b" font-family="monospace" font-size="7.1">Pure stdlib · Zero CDNs · Zero .md</text>',
        '  <text x="30" y="368" fill="#1d5b6b" font-family="monospace" font-size="7.1">Non-clinical · Advisory only · Offline</text>',
    ])
    return lines


def _render_page_contents(page_num: int, tau: float) -> list[str]:
    if page_num == 1:
        return _page_1_cover()
    if page_num == 2:
        return _page_2_kloster(tau)
    if page_num == 3:
        return _page_3_sisters()
    if page_num == 4:
        return _page_4_logo()
    if page_num == 5:
        return _page_5_basic_forth()
    if page_num == 6:
        return _page_6_workstation_v2()
    if page_num == 7:
        return _page_7_nat_phil_sid()
    return _page_8_folding_guide()


def generate_zine_svg(*, tau: float = 0.08, include_guides: bool = True) -> str:
    """Generate deterministic 11x8.5 US Letter 8-page imposition SVG."""
    if not isinstance(tau, (int, float)) or isinstance(tau, bool) or not (0.0 < float(tau) < 1.0):
        raise ValueError("tau must be a finite float in (0, 1)")
    tau_f = float(tau)

    parts: list[str] = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<svg xmlns="http://www.w3.org/2000/svg" width="11in" height="8.5in" viewBox="0 0 1100 850">',
        '  <title>Pocket Frontier Zine — 1-Sheet 8-Page US Letter Imposition</title>',
        '  <desc>8-page fold-up zine (4x2 imposition, center slit, Kloster A_tau(p), 9 Sisters, Logo/BASIC/Forth, Workstation V2)</desc>',
        '  <rect x="0" y="0" width="1100" height="850" fill="#f5efe0" />',
    ]

    for row, col, page_num, is_top in IMPOSITION_LAYOUT:
        x0 = col * PANEL_W
        y0 = row * PANEL_H
        if is_top:
            cx = x0 + PANEL_W * 0.5
            cy = y0 + PANEL_H * 0.5
            parts.append(
                f'  <g id="panel-page-{page_num}" transform="translate({x0:.1f},{y0:.1f}) rotate(180,{PANEL_W*0.5:.1f},{PANEL_H*0.5:.1f})">'
            )
        else:
            parts.append(f'  <g id="panel-page-{page_num}" transform="translate({x0:.1f},{y0:.1f})">')
        parts.extend("  " + line for line in _render_page_contents(page_num, tau_f))
        parts.append("  </g>")

    if include_guides:
        parts.extend([
            '  <g id="fold-and-cut-guides">',
            '    <line x1="275" y1="0" x2="275" y2="850" stroke="#7d7265" stroke-width="1" stroke-dasharray="6,4" />',
            '    <line x1="550" y1="0" x2="550" y2="850" stroke="#7d7265" stroke-width="1" stroke-dasharray="6,4" />',
            '    <line x1="825" y1="0" x2="825" y2="850" stroke="#7d7265" stroke-width="1" stroke-dasharray="6,4" />',
            '    <line x1="0" y1="425" x2="275" y2="425" stroke="#7d7265" stroke-width="1" stroke-dasharray="6,4" />',
            '    <line x1="825" y1="425" x2="1100" y2="425" stroke="#7d7265" stroke-width="1" stroke-dasharray="6,4" />',
            '    <line x1="275" y1="425" x2="825" y2="425" stroke="#b84a39" stroke-width="2.2" stroke-dasharray="10,4" />',
            '    <rect x="442" y="414" width="216" height="22" rx="4" fill="#fffdf6" stroke="#b84a39" stroke-width="1" />',
            '    <text x="550" y="429" text-anchor="middle" fill="#b84a39" font-family="monospace" font-weight="bold" font-size="10">CENTER SLIT / CUT HERE</text>',
            '  </g>',
        ])

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def generate_printable_html(svg_text: str | None = None, *, tau: float = 0.08) -> str:
    """Return a minimal zero-CDN printable HTML wrapper with @media print US Letter CSS."""
    svg_body = svg_text if svg_text is not None else generate_zine_svg(tau=tau)
    return "\n".join([
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '  <meta charset="UTF-8">',
        "  <title>Pocket Frontier Zine — Printable Sheet</title>",
        "  <style>",
        "    @page { size: letter landscape; margin: 0; }",
        "    body { margin: 0; background: #161b22; display: flex; flex-direction: column; align-items: center; padding: 16px; }",
        "    .toolbar { margin-bottom: 12px; color: #ecf2f8; font-family: system-ui, sans-serif; }",
        "    .sheet { width: 100%; max-width: 1100px; background: #f5efe0; box-shadow: 0 8px 24px rgba(0,0,0,0.4); }",
        "    .sheet svg { width: 100%; height: auto; display: block; }",
        "    @media print {",
        "      body { background: #ffffff; padding: 0; }",
        "      .toolbar { display: none; }",
        "      .sheet { max-width: none; box-shadow: none; width: 11in; height: 8.5in; }",
        "    }",
        "  </style>",
        "</head>",
        "<body>",
        '  <div class="toolbar"><button type="button" onclick="window.print()">Print US Letter Landscape</button></div>',
        f'  <div class="sheet">{svg_body}</div>',
        "</body>",
        "</html>",
        "",
    ])


def generate_zine_bundle(*, tau: float = 0.08) -> dict[str, Any]:
    """Generate zine SVG + epistemic metadata."""
    svg = generate_zine_svg(tau=tau, include_guides=True)
    return {
        "svg": svg,
        "pages": 8,
        "sheet": "11in x 8.5in (US Letter landscape)",
        "imposition": {"top_row_180deg": [7, 6, 5, 4], "bottom_row_upright": [8, 1, 2, 3]},
        "tau": tau,
        "metadata": cc.epistemic_metadata(tool="pocket_zine", pages=8, tau=tau),
    }


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="R6 1-Sheet Printable Fold-Up Pocket Frontier Zine")
    p.add_argument("--out-dir", default=".", help="Output directory (writes pocket_frontier_zine.svg)")
    p.add_argument("--svg", default=None, help="Explicit output .svg path")
    p.add_argument("--html", default=None, help="Optional printable .html output path")
    p.add_argument("--json", default=None, help="Optional metadata .json output path")
    p.add_argument("--tau", type=float, default=0.08, help="Kloster A_tau threshold in (0, 1)")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    bundle = generate_zine_bundle(tau=args.tau)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    svg_path = Path(args.svg) if args.svg else (out_dir / "pocket_frontier_zine.svg")
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(bundle["svg"], encoding="utf-8")

    if args.html:
        html_path = Path(args.html)
        html_path.parent.mkdir(parents=True, exist_ok=True)
        html_path.write_text(generate_printable_html(bundle["svg"], tau=args.tau), encoding="utf-8")

    if args.json:
        js_path = Path(args.json)
        js_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {k: v for k, v in bundle.items() if k != "svg"}
        js_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
