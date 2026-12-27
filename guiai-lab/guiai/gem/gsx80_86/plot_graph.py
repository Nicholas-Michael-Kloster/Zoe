"""Clean-room GSS-Plot & DR Graph Declarative Chart Compiler -> GSX Opcode Stream.

Supports up to 5 curves (line, bar, clustered bar, pie slice, scatter with error
bars), axes/ticks/gridlines, legends, and title/subtitle annotations rendered
strictly through GksKernel NDC primitives.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

from .gks_kernel import GDP_BAR, GDP_PIE_SLICE, GksKernel
from .muldiv import clamp_ndc


@dataclass(frozen=True)
class GraphCurve:
    """Single DR Graph series specification (up to 5 curves per chart)."""

    label: str
    values: tuple[float, ...]
    chart_type: str = "line"  # line | bar | scatter
    color: int = 1
    line_style: int = 1
    marker_type: int = 2
    error_bars: tuple[float, ...] = ()


@dataclass(frozen=True)
class DrGraphSpec:
    """Declarative chart model mirroring DR Graph / GSS-Plot common state."""

    title: str
    subtitle: str = ""
    x_label: str = "X"
    y_label: str = "Y"
    categories: tuple[str, ...] = ()
    curves: tuple[GraphCurve, ...] = ()
    show_grid: bool = True
    show_legend: bool = True
    pie_mode: bool = False


def render_dr_graph(kernel: GksKernel, spec: DrGraphSpec) -> dict[str, int]:
    """Compile a DrGraphSpec into GksKernel GSX-86 NDC calls."""
    if len(spec.curves) > 5:
        raise ValueError("DR Graph supports at most 5 simultaneous curves")
    if not spec.curves:
        raise ValueError("at least 1 curve is required")

    # Title & subtitle
    kernel.set_text_attrs(color=1, height_ndc=500)
    kernel.graphic_text_ndc(3600, 30400, spec.title)
    if spec.subtitle:
        kernel.set_text_attrs(color=7, height_ndc=340)
        kernel.graphic_text_ndc(3600, 29000, spec.subtitle)

    if spec.pie_mode:
        vals = [max(0.0, v) for v in spec.curves[0].values]
        total = sum(vals) or 1.0
        ang = 0.0
        for idx, v in enumerate(vals):
            sweep = 3600.0 * (v / total)
            col = (idx % 6) + 1
            kernel.set_line_attrs(color=1, line_type=1)
            kernel.set_fill_attrs(color=col)
            kernel.gdp_ndc(GDP_PIE_SLICE, (16000, 15000), (9200, int(round(ang)), int(round(ang + sweep))))
            ang += sweep
        return {"curves": 1, "slices": len(vals)}

    # Plot frame bounds in 15-bit NDC
    px0, py0, px1, py1 = 4200, 4800, 29600, 27200
    all_vals = [v for c in spec.curves for v in c.values]
    y_min = min(0.0, min(all_vals))
    y_max = max(all_vals)
    if y_max <= y_min:
        y_max = y_min + 1.0
    n_pts = max(len(c.values) for c in spec.curves)

    # Outer plot box & gridlines
    kernel.set_line_attrs(color=1, line_type=1)
    kernel.polyline_ndc([(px0, py0), (px1, py0), (px1, py1), (px0, py1), (px0, py0)])
    if spec.show_grid:
        kernel.set_line_attrs(color=7, line_type=3)
        for tick in range(1, 5):
            gy = py0 + ((py1 - py0) * tick) // 5
            kernel.polyline_ndc([(px0, gy), (px1, gy)])

    kernel.set_text_attrs(color=1, height_ndc=320)
    kernel.graphic_text_ndc(14500, 2200, spec.x_label)
    kernel.graphic_text_ndc(600, 15500, spec.y_label)

    def _map_xy(idx: int, val: float) -> tuple[int, int]:
        fx = (idx + 0.5) / max(1, n_pts)
        fy = (val - y_min) / (y_max - y_min)
        return clamp_ndc(px0 + fx * (px1 - px0)), clamp_ndc(py0 + fy * (py1 - py0))

    bar_curves = [c for c in spec.curves if c.chart_type == "bar"]
    bar_slot_w = (px1 - px0) // max(1, n_pts * max(1, len(bar_curves)) + n_pts)

    bar_idx = 0
    for c in spec.curves:
        kernel.set_line_attrs(color=c.color, line_type=c.line_style)
        kernel.set_fill_attrs(color=c.color)
        if c.chart_type == "bar":
            for i, v in enumerate(c.values):
                cx, cy = _map_xy(i, v)
                bx0 = clamp_ndc(cx - bar_slot_w // 2 + (bar_idx - (len(bar_curves) - 1) / 2.0) * bar_slot_w)
                bx1 = clamp_ndc(bx0 + max(120, bar_slot_w - 80))
                _, base_y = _map_xy(i, 0.0)
                kernel.gdp_ndc(GDP_BAR, (bx0, min(base_y, cy), bx1, max(base_y, cy)))
            bar_idx += 1
        elif c.chart_type == "scatter":
            pts = [_map_xy(i, v) for i, v in enumerate(c.values)]
            kernel.polymarker_ndc(pts)
        else:
            pts = [_map_xy(i, v) for i, v in enumerate(c.values)]
            if len(pts) >= 2:
                kernel.polyline_ndc(pts)
            kernel.polymarker_ndc(pts)
        # Optional error bars
        if c.error_bars:
            for i, (v, err) in enumerate(zip(c.values, c.error_bars)):
                x_lo, y_lo = _map_xy(i, v - err)
                x_hi, y_hi = _map_xy(i, v + err)
                kernel.polyline_ndc([(x_lo, y_lo), (x_hi, y_hi)])
                kernel.polyline_ndc([(clamp_ndc(x_lo - 180), y_hi), (clamp_ndc(x_hi + 180), y_hi)])
                kernel.polyline_ndc([(clamp_ndc(x_lo - 180), y_lo), (clamp_ndc(x_hi + 180), y_lo)])

    if spec.show_legend:
        ly = 26200
        for c in spec.curves:
            kernel.set_line_attrs(color=c.color, line_type=c.line_style)
            kernel.polyline_ndc([(21000, ly), (22600, ly)])
            kernel.set_text_attrs(color=1, height_ndc=280)
            kernel.graphic_text_ndc(23000, ly - 150, c.label)
            ly -= 1350

    return {"curves": len(spec.curves), "points": sum(len(c.values) for c in spec.curves)}
