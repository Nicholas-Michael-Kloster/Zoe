"""Digital Research GEM Spatial IR scene builders for Zoe-GEM OS v2 Unification."""

from __future__ import annotations

import math
import textwrap
from typing import Any

from ..model import Scene

# Authentic Digital Research GEM/3 & ViewMAX palette colors (WCAG AA >= 4.5:1)
_C_BG = "#ffffff"
_C_INK = "#000000"
_C_CHROME = "#adaaad"
_C_MUTED = "#525552"
_C_BADGE_BG = "#eeecee"
_C_BLUE = "#0000ad"
_C_TEAL = "#005c5f"
_C_GREEN = "#006000"
_C_CRIMSON = "#9e0000"
_C_GOLD = "#4a3b00"
_C_PURPLE = "#7d007d"

_SUITE_ACCENT: dict[int, str] = {
    1: _C_CRIMSON,
    2: _C_BLUE,
    3: _C_TEAL,
    4: _C_PURPLE,
    5: _C_GREEN,
    6: _C_GOLD,
}


def append_overview_cards(
    objects: list[dict[str, Any]],
    card_ids: list[str],
    status: dict[str, Any],
    comps: list[dict[str, Any]],
) -> None:
    """Append symmetrical 3x2 GEM suite cards for Suites 1-6."""
    coords_grid = [
        (460, 1340, 4220, 4080),
        (4520, 1340, 8280, 4080),
        (8580, 1340, 12340, 4080),
        (460, 4300, 4220, 7120),
        (4520, 4300, 8280, 7120),
        (8580, 4300, 12340, 7120),
    ]
    for s, (x1, y1, x2, y2) in zip(status["suites"], coords_grid):
        sid = int(s["id"])
        s_acc = _SUITE_ACCENT[sid]
        cid = f"suite_card_{sid}"
        card_ids.append(cid)
        folded_tag = f" (+{s['folded_count']} folded)" if s.get("folded_count") else ""
        objects.extend([
            {
                "id": cid,
                "type": "rectangle",
                "role": "suite_card",
                "bounds": [x1, y1, x2, y2],
                "fill": _C_BG,
                "stroke": _C_INK,
                "width": 18,
            },
            {
                "id": f"suite_hdr_{sid}",
                "type": "rectangle",
                "role": "suite_header",
                "bounds": [x1, y1, x2, y1 + 320],
                "fill": s_acc,
                "stroke": _C_INK,
                "width": 16,
            },
            {
                "id": f"suite_title_{sid}",
                "type": "text",
                "role": "suite_title",
                "position": [x1 + 110, y1 + 205],
                "text": f"Suite {sid} · {s['name']}",
                "size": 95,
                "stroke": _C_BG,
            },
            {
                "id": f"suite_meta_{sid}",
                "type": "text",
                "role": "suite_meta",
                "position": [x1 + 110, y1 + 510],
                "text": f"{s['present_count']}/{s['component_count']} live{folded_tag} · {', '.join(s['primary_sisters'])}",
                "size": 92,
                "stroke": _C_MUTED,
            },
        ])
        s_comps = [c for c in comps if int(c["suite"]) == sid]
        visible = s_comps[:8] if len(s_comps) > 9 else s_comps[:9]
        row_y = y1 + 750
        for c in visible:
            label = f"{c['index']:02d}. {c['source_id']} -> {c['os_unit']}"
            objects.append({
                "id": f"suite_{sid}_item_{c['index']}",
                "type": "text",
                "role": "component_row",
                "position": [x1 + 120, row_y],
                "text": label,
                "size": 96,
                "stroke": _C_INK,
            })
            row_y += 205
        if len(s_comps) > 9:
            objects.append({
                "id": f"suite_{sid}_more",
                "type": "text",
                "role": "component_more",
                "position": [x1 + 120, row_y],
                "text": f"... +{len(s_comps) - 8} more unified units",
                "size": 96,
                "stroke": _C_MUTED,
            })


def _wrap_summary_lines(summary: str, width: int = 82) -> list[str]:
    wrapped = textwrap.wrap(
        summary.strip(),
        width=width,
        break_long_words=False,
        break_on_hyphens=False,
    )
    if not wrapped:
        return [""]
    if len(wrapped) <= 3:
        return wrapped
    tail = textwrap.shorten(" ".join(wrapped[2:]), width=width, placeholder="...")
    return [wrapped[0], wrapped[1], tail]


def append_suite_detail_cards(
    objects: list[dict[str, Any]],
    card_ids: list[str],
    s_comps: list[dict[str, Any]],
    accent: str,
) -> None:
    """Append adaptive 2-column component detail cards fitting up to 14 units cleanly."""
    rows = max(1, math.ceil(len(s_comps) / 2))
    if rows <= 5:
        card_h, gap_y = 1000, 180
    elif rows == 6:
        card_h, gap_y = 840, 120
    else:
        card_h, gap_y = 740, 100

    card_w = 5760
    badge_w = 1360
    right_x_off = 1460
    unit_y = int(card_h * 0.44)
    sis_y = int(card_h * 0.72)
    hdr_y = int(card_h * 0.22)
    sum_y0 = int(card_h * 0.40)
    sum_step = int(card_h * 0.13)
    src_y = int(card_h * 0.88)

    for idx, c in enumerate(s_comps):
        col = idx % 2
        row = idx // 2
        x1 = 460 + col * (card_w + 360)
        y1 = 1320 + row * (card_h + gap_y)
        if y1 + card_h > 7280:
            break
        cid = f"comp_card_{c['index']}"
        card_ids.append(cid)
        unit_txt = str(c["os_unit"])
        hdr_txt = f"#{c['index']:02d} {c['source_id']} · {c['role_title']}"
        src_txt = f"{c['source_path']} ({'OK' if c['source_present'] else 'MISSING'})"
        objects.extend([
            {
                "id": cid,
                "type": "rectangle",
                "role": "component_card",
                "bounds": [x1, y1, x1 + card_w, y1 + card_h],
                "fill": _C_BG,
                "stroke": _C_INK,
                "width": 16,
            },
            {
                "id": f"comp_badge_{c['index']}",
                "type": "rectangle",
                "role": "unit_badge",
                "bounds": [x1, y1, x1 + badge_w, y1 + card_h],
                "fill": _C_BADGE_BG,
                "stroke": _C_INK,
                "width": 12,
            },
            {
                "id": f"comp_stripe_{c['index']}",
                "type": "rectangle",
                "role": "unit_accent_stripe",
                "bounds": [x1, y1, x1 + 90, y1 + card_h],
                "fill": accent,
                "stroke": _C_INK,
                "width": 10,
            },
            {
                "id": f"comp_unit_{c['index']}",
                "type": "text",
                "role": "unit_name",
                "position": [x1 + 145, y1 + unit_y],
                "text": unit_txt,
                "size": 108 if len(unit_txt) <= 12 else 96,
                "stroke": accent,
            },
            {
                "id": f"comp_sis_{c['index']}",
                "type": "text",
                "role": "sister_name",
                "position": [x1 + 145, y1 + sis_y],
                "text": str(c["sister"]).upper(),
                "size": 95,
                "stroke": _C_INK,
            },
            {
                "id": f"comp_hdr_{c['index']}",
                "type": "text",
                "role": "component_title",
                "position": [x1 + right_x_off, y1 + hdr_y],
                "text": hdr_txt,
                "size": 84 if len(hdr_txt) <= 84 else 76,
                "stroke": _C_INK,
            },
        ])
        for li, line in enumerate(_wrap_summary_lines(str(c["summary"]))):
            objects.append({
                "id": f"comp_sum_{c['index']}_{li}",
                "type": "text",
                "role": "component_summary",
                "position": [x1 + right_x_off, y1 + sum_y0 + li * sum_step],
                "text": line,
                "size": 76,
                "stroke": _C_MUTED,
            })
        objects.append({
            "id": f"comp_src_{c['index']}",
            "type": "text",
            "role": "component_source",
            "position": [x1 + right_x_off, y1 + src_y],
            "text": src_txt,
            "size": 84,
            "stroke": _C_GREEN if c["source_present"] else _C_CRIMSON,
        })


def build_v2_unified_os_scene(
    module: str,
    title: str,
    suite_filter: int | None,
    status: dict[str, Any],
    comps: list[dict[str, Any]],
    contract: str,
) -> tuple[Scene, dict[str, Any]]:
    """Assemble and return the verified GEM Spatial IR Scene and report dict."""
    accent = _SUITE_ACCENT.get(suite_filter or 0, _C_BLUE)
    counts = status["distinct_unit_counts"]
    info = (
        f"Active: {status['sources_present']}/{status['total_components']} (+{status['folded_count']} folded)  |  "
        f"SYS: {counts['sys']}  |  ACC: {counts['acc']}  |  "
        f"APP: {counts['app']}  |  Sisters: {len(status['sisters_covered'])}/9  |  Offline $0.00"
    )
    objects: list[dict[str, Any]] = [
        {
            "id": "gem_menubar",
            "type": "rectangle",
            "role": "menubar",
            "bounds": [0, 0, 12800, 360],
            "fill": _C_CHROME,
            "stroke": _C_INK,
            "width": 16,
        },
        {
            "id": "gem_menu_left",
            "type": "text",
            "role": "menu_text",
            "position": [180, 240],
            "text": "Desk   File   View   Suites   Sisters   Ablation   Airlock",
            "size": 145,
            "stroke": _C_INK,
        },
        {
            "id": "gem_menu_right",
            "type": "text",
            "role": "menu_badge",
            "position": [9200, 240],
            "text": f"Zoe-GEM OS v2 · {status['sources_present']}/{status['total_components']} Unified",
            "size": 140,
            "stroke": _C_BLUE,
        },
        {
            "id": "gem_window_frame",
            "type": "rectangle",
            "role": "window",
            "bounds": [240, 500, 12560, 7380],
            "fill": _C_BG,
            "stroke": _C_INK,
            "width": 20,
        },
        {
            "id": "gem_window_titlebar",
            "type": "rectangle",
            "role": "titlebar",
            "bounds": [240, 500, 12560, 880],
            "fill": accent,
            "stroke": _C_INK,
            "width": 20,
        },
        {
            "id": "gem_window_title_text",
            "type": "text",
            "role": "title",
            "position": [420, 740],
            "text": title,
            "size": 150,
            "stroke": _C_BG,
        },
        {
            "id": "gem_info_bar",
            "type": "rectangle",
            "role": "infobar",
            "bounds": [240, 880, 12560, 1180],
            "fill": _C_CHROME,
            "stroke": _C_INK,
            "width": 12,
        },
        {
            "id": "gem_info_text",
            "type": "text",
            "role": "info",
            "position": [420, 1080],
            "text": info,
            "size": 125,
            "stroke": _C_INK,
        },
    ]
    card_ids: list[str] = []
    if suite_filter is None:
        append_overview_cards(objects, card_ids, status, comps)
    else:
        s_comps = [c for c in comps if int(c["suite"]) == suite_filter]
        append_suite_detail_cards(objects, card_ids, s_comps, accent)

    constraints: list[dict[str, Any]] = [{"type": "inside_canvas", "object": "*"}]
    if len(card_ids) > 1:
        constraints.append({"type": "nonoverlap", "objects": card_ids})

    scene = Scene.from_dict({
        "schema_version": 1,
        "id": f"zoe-os-{module}",
        "title": title,
        "prompt": "Zoe is Creative Intelligence of Western origin meaning 'life.'",
        "canvas": {"width": 12800, "height": 7600},
        "objects": objects,
        "constraints": constraints,
    })
    return scene, {
        "contract": contract,
        "module": module,
        "suite_filter": suite_filter,
        "status": status,
    }
