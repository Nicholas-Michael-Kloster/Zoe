"""Clean-room GSX Hardware Driver Taxonomy (45 Families) & 5 Live GIOS Backends.

Implements:
  - Structured catalog of all 45 hardware driver families present in GSX-80/86
  - 5 executable clean-room GIOS backends sharing contrl/intin/ptsin dispatch:
      1. SkeletonVerifierDriver   (sskeldd capability inquiry + call trace)
      2. NdcSvgDriver             (15-bit integer NDC -> crisp SVG plate)
      3. Tek4014Driver            (Tektronix 4010/4014 4-byte 10-bit wire stream)
      4. Hp7470PlotterDriver      (HP-GL IN;SP;PU;PD;PA; pen plotter commands)
      5. Mx80RasterPrinterDriver  (1-bit raster framebuffer + Cohen-Sutherland +
                                   Bresenham + 8-pin ESC/P strip & PBM export)
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any

from .gks_kernel import (
    GDP_ARC,
    GDP_BAR,
    GDP_CIRCLE,
    GDP_PIE_SLICE,
    OP_CLEAR_WORKSTATION,
    OP_CLOSE_WORKSTATION,
    OP_ESCAPE,
    OP_FILL_AREA,
    OP_FILL_COLOR_INDEX,
    OP_GDP,
    OP_LINE_COLOR,
    OP_LINE_TYPE,
    OP_OPEN_WORKSTATION,
    OP_POLYLINE,
    OP_POLYMARKER,
    OP_TEXT,
    OP_TEXT_COLOR,
    OP_UPDATE_WORKSTATION,
)
from .hershey import HersheyFontEngine
from .muldiv import DeviceViewport, NDC_MAX, cohen_sutherland_clip_int, muldiv_u16


@dataclass(frozen=True)
class DriverFamilySpec:
    """Catalog record for one historical GSX-80/86 device driver family."""

    code: str
    category: str  # terminal | plotter | display_adapter | printer | core
    hardware: str
    max_x: int
    max_y: int
    colors: int


DRIVER_FAMILY_CATALOG: tuple[DriverFamilySpec, ...] = (
    # CRT Vector & Raster Terminals (16)
    DriverFamilySpec("dd100v", "terminal", "ID Systems ID-100V Color Terminal", 607, 479, 8),
    DriverFamilySpec("dd2647", "terminal", "HP 2647A Graphics Terminal", 719, 359, 2),
    DriverFamilySpec("dd4012", "terminal", "Tektronix 4010/4012 Storage Tube", 1023, 779, 2),
    DriverFamilySpec("dd4025", "terminal", "Tektronix 4025 Raster Terminal", 639, 479, 2),
    DriverFamilySpec("dd4027", "terminal", "Tektronix 4027 Color Terminal", 639, 479, 8),
    DriverFamilySpec("dd512", "terminal", "AED 512 Color Framebuffer Terminal", 511, 482, 16),
    DriverFamilySpec("dd6211", "terminal", "Ramtek 6211 Colorgraphics Terminal", 639, 479, 16),
    DriverFamilySpec("ddaret", "terminal", "Digital Engineering Retro-Graphics (ADM/Tek40xx)", 639, 479, 2),
    DriverFamilySpec("ddfcg", "terminal", "Florida Computer Graphics Beacon Terminal", 639, 479, 16),
    DriverFamilySpec("ddgn2a", "terminal", "GEN.II Retro-Graphics Variant A", 639, 479, 2),
    DriverFamilySpec("ddgn2b", "terminal", "GEN.II Retro-Graphics Variant B", 639, 479, 2),
    DriverFamilySpec("ddgn2c", "terminal", "GEN.II Retro-Graphics Variant C", 639, 479, 2),
    DriverFamilySpec("ddgn2d", "terminal", "GEN.II Retro-Graphics Variant D", 639, 479, 2),
    DriverFamilySpec("ddgn2e", "terminal", "Televideo 910 GEN.II Retro-Graphics", 639, 479, 2),
    DriverFamilySpec("ddtr24", "terminal", "Transiac TR1024 High-Res Terminal", 1023, 779, 2),
    DriverFamilySpec("ddv125", "terminal", "DEC VT125 ReGIS Graphics Terminal", 767, 239, 4),
    DriverFamilySpec("ddv185", "terminal", "DEC VT185 Graphics Terminal", 767, 239, 4),
    DriverFamilySpec("ddv550", "terminal", "Visual 550 Tek4010/VT100 Terminal", 767, 584, 2),
    DriverFamilySpec("ddvret", "terminal", "DEC VT100 Retro-Graphics Terminal", 639, 479, 2),
    # Pen Plotters (9)
    DriverFamilySpec("dd4662", "plotter", "Tektronix 4662 Interactive Digital Plotter", 4095, 2729, 8),
    DriverFamilySpec("dd7220", "plotter", "HP 7220C/T Multi-Pen Flatbed Plotter", 15999, 11399, 8),
    DriverFamilySpec("dd7470", "plotter", "HP 7470A Two-Pen HP-GL Plotter", 10299, 7649, 2),
    DriverFamilySpec("ddbtur", "plotter", "Bascom-Turner 1100 Plotter", 3999, 2999, 2),
    DriverFamilySpec("ddhi3m", "plotter", "Houston Instrument HIPLOT DMP-3M/4M", 10399, 7599, 6),
    DriverFamilySpec("ddhi7m", "plotter", "Houston Instrument HIPLOT DMP-7M/29", 15999, 10999, 8),
    DriverFamilySpec("ddstrb", "plotter", "Strobe 100/200 Drum Plotter", 1999, 1599, 2),
    DriverFamilySpec("ddw636", "plotter", "Watanabe WX4636 Pen Plotter", 3800, 2600, 6),
    DriverFamilySpec("ddw675", "plotter", "Watanabe WX4675 Six-Pen Plotter", 3800, 2600, 6),
    # Microcomputer Display Adapters (10)
    DriverFamilySpec("ddadvn", "display_adapter", "NorthStar Advantage Integrated Graphics", 639, 239, 2),
    DriverFamilySpec("ddcsa1", "display_adapter", "IBM PC Control Systems Artist I", 1023, 767, 16),
    DriverFamilySpec("ddibm", "display_adapter", "IBM PC CGA High-Resolution Monochrome (640x200)", 639, 199, 2),
    DriverFamilySpec("ddibm1", "display_adapter", "IBM PC CGA Init Support Module", 639, 199, 2),
    DriverFamilySpec("ddibmc", "display_adapter", "IBM PC CGA Medium-Resolution Color (320x200)", 319, 199, 4),
    DriverFamilySpec("ddorch", "display_adapter", "Orchid Technology Monochrome Graphics (720x350)", 719, 349, 2),
    DriverFamilySpec("ddotrn", "display_adapter", "Otrona Attache Portable Graphics", 319, 239, 2),
    DriverFamilySpec("ddplus", "display_adapter", "Plantronics Colorplus 16-Color IBM PC", 639, 199, 16),
    DriverFamilySpec("ddplus1", "display_adapter", "Plantronics Colorplus Init Support Module", 639, 199, 16),
    DriverFamilySpec("ddtipg", "display_adapter", "Texas Instruments Professional Computer", 719, 299, 8),
    # Raster Dot-Matrix & Line Printers (7)
    DriverFamilySpec("ddids", "printer", "IDS 460/560 Paper Tiger Monochrome Printer", 671, 791, 2),
    DriverFamilySpec("ddidsc", "printer", "IDS Prism Color Dot-Matrix Printer", 671, 791, 8),
    DriverFamilySpec("ddmx80", "printer", "Epson MX-80 Graftrax Dot-Matrix Printer", 479, 575, 2),
    DriverFamilySpec("ddokid", "printer", "Okidata Microline 84/92 Dot-Matrix Printer", 575, 575, 2),
    DriverFamilySpec("ddprtx", "printer", "Printronix P300/P600 Line Matrix Printer", 791, 791, 2),
    DriverFamilySpec("mx80asm", "printer", "Epson MX-80 Native 8080 ASM Clipper & Strip Rasterizer", 479, 575, 2),
    DriverFamilySpec("printer", "printer", "Shared Printer Display-List Encoder", 479, 575, 2),
)

assert len(DRIVER_FAMILY_CATALOG) == 45

_PALETTE = {
    0: "#FFFFFF",
    1: "#111111",
    2: "#1D4ED8",
    3: "#DB2777",
    4: "#059669",
    5: "#D97706",
    6: "#0891B2",
    7: "#4B5563",
}


class BaseGsxDriver:
    """Common GIOS open-workstation capability response and state bookkeeping."""

    driver_name = "base"

    def __init__(self, max_x: int = 639, max_y: int = 479, colors: int = 8) -> None:
        self.viewport = DeviceViewport(max_x=max_x, max_y=max_y)
        self.colors = colors
        self.line_color = 1
        self.line_type = 1
        self.fill_color = 1
        self.text_color = 1
        self.trace: list[dict[str, Any]] = []
        self.cursor_row = 1
        self.cursor_col = 1

    def _work_out(self) -> tuple[list[int], list[int]]:
        intout = [0] * 45
        intout[0] = self.viewport.max_x
        intout[1] = self.viewport.max_y
        intout[2] = 0  # scalable device
        intout[3] = self.viewport.pixel_w_um
        intout[4] = self.viewport.pixel_h_um
        intout[5] = 1  # char heights
        intout[6] = 5  # line types
        intout[7] = 1  # line widths
        intout[8] = 5  # marker types
        intout[13] = self.colors
        intout[14] = 5  # 5 GDPs supported
        ptsout = [8, 12, 8, 12, 1, 0, 1, 0, 8, 8, 8, 8]
        return intout, ptsout

    def dispatch(
        self,
        contrl: list[int],
        intin: list[int],
        ptsin: list[int],
    ) -> tuple[list[int], list[int], list[int]]:
        op = contrl[0] if contrl else 0
        sub = contrl[5] if len(contrl) > 5 else 0
        self.trace.append({"op": op, "sub": sub, "n_pts": len(ptsin) // 2, "n_int": len(intin)})
        out_c = list(contrl) + [0] * max(0, 6 - len(contrl))

        if op == OP_OPEN_WORKSTATION:
            io, po = self._work_out()
            out_c[2] = len(po) // 2
            out_c[4] = len(io)
            return out_c, io, po
        if op == OP_LINE_COLOR and intin:
            self.line_color = intin[0]
        elif op == OP_LINE_TYPE and intin:
            self.line_type = intin[0]
        elif op == OP_FILL_COLOR_INDEX and intin:
            self.fill_color = intin[0]
        elif op == OP_TEXT_COLOR and intin:
            self.text_color = intin[0]
        elif op == OP_ESCAPE:
            return self._handle_escape(out_c, sub, intin)
        else:
            self._render_op(op, sub, intin, ptsin)
        return out_c, [], []

    def _handle_escape(self, out_c: list[int], sub: int, intin: list[int]) -> tuple[list[int], list[int], list[int]]:
        if sub == 1:  # INQ_ADDRESSABLE_CELLS
            out_c[4] = 2
            return out_c, [25, 80], []
        if sub == 8:  # HOME_CURSOR
            self.cursor_row, self.cursor_col = 1, 1
        elif sub == 11 and len(intin) >= 2:  # DIRECT_CURSOR_ADDRESS
            self.cursor_row, self.cursor_col = max(1, intin[0]), max(1, intin[1])
        elif sub == 15:  # INQ_CURRENT_CURSOR_ADDRESS
            out_c[4] = 2
            return out_c, [self.cursor_row, self.cursor_col], []
        elif sub == 16:  # INQ_TABLET_STATUS
            out_c[4] = 1
            return out_c, [0], []
        return out_c, [], []

    def _render_op(self, op: int, sub: int, intin: list[int], ptsin: list[int]) -> None:
        pass


class SkeletonVerifierDriver(BaseGsxDriver):
    """Clean-room sskeldd verification driver recording exact opcode sequences."""

    driver_name = "SKELETON"


class NdcSvgDriver(BaseGsxDriver):
    """Clean-room 15-bit integer NDC -> SVG plate renderer (zero external deps)."""

    driver_name = "NDC_SVG"

    def __init__(self, width: int = 800, height: int = 600, monochrome: bool = False) -> None:
        super().__init__(max_x=width - 1, max_y=height - 1, colors=2 if monochrome else 8)
        self.width = width
        self.height = height
        self.monochrome = monochrome
        self.elements: list[str] = []
        self._hershey = HersheyFontEngine()

    def _stroke_hex(self, cidx: int) -> str:
        if self.monochrome:
            return "#FFFFFF" if cidx == 0 else "#111111"
        return _PALETTE.get(cidx, "#111111")

    def _pt_svg(self, nx: int, ny: int) -> tuple[int, int]:
        dx, dy = self.viewport.ndc_to_dc(nx, ny)
        return dx, self.viewport.max_y - dy

    def _dash_attr(self) -> str:
        if self.line_type == 2:
            return ' stroke-dasharray="6,4"'
        if self.line_type == 3:
            return ' stroke-dasharray="2,3"'
        return ""

    def _render_op(self, op: int, sub: int, intin: list[int], ptsin: list[int]) -> None:
        if op == OP_CLEAR_WORKSTATION:
            self.elements.clear()
        elif op == OP_POLYLINE and len(ptsin) >= 4:
            pts = " ".join(
                f"{sx},{sy}"
                for sx, sy in (self._pt_svg(ptsin[i], ptsin[i + 1]) for i in range(0, len(ptsin), 2))
            )
            self.elements.append(
                f'<polyline fill="none" stroke="{self._stroke_hex(self.line_color)}" stroke-width="1.2"{self._dash_attr()} points="{pts}" />'
            )
        elif op == OP_POLYMARKER and len(ptsin) >= 2:
            col = self._stroke_hex(self.line_color)
            for i in range(0, len(ptsin), 2):
                sx, sy = self._pt_svg(ptsin[i], ptsin[i + 1])
                self.elements.append(f'<line x1="{sx-3}" y1="{sy}" x2="{sx+3}" y2="{sy}" stroke="{col}" stroke-width="1.2" />')
                self.elements.append(f'<line x1="{sx}" y1="{sy-3}" x2="{sx}" y2="{sy+3}" stroke="{col}" stroke-width="1.2" />')
        elif op == OP_FILL_AREA and len(ptsin) >= 6:
            pts = " ".join(
                f"{sx},{sy}"
                for sx, sy in (self._pt_svg(ptsin[i], ptsin[i + 1]) for i in range(0, len(ptsin), 2))
            )
            col = self._stroke_hex(self.fill_color)
            self.elements.append(f'<polygon fill="{col}" fill-opacity="0.22" stroke="{col}" stroke-width="1.0" points="{pts}" />')
        elif op == OP_TEXT and len(ptsin) >= 2 and intin:
            txt = "".join(chr(c) for c in intin if 32 <= c <= 126)
            polys = self._hershey.render_text_polylines(txt, ptsin[0], ptsin[1], hsize=55, vsize=65)
            col = self._stroke_hex(self.text_color)
            for poly in polys:
                pts = " ".join(f"{sx},{sy}" for sx, sy in (self._pt_svg(x, y) for x, y in poly))
                self.elements.append(f'<polyline fill="none" stroke="{col}" stroke-width="1.1" points="{pts}" />')
        elif op == OP_GDP:
            if sub == GDP_BAR and len(ptsin) >= 4:
                x0, y0 = self._pt_svg(min(ptsin[0], ptsin[2]), max(ptsin[1], ptsin[3]))
                x1, y1 = self._pt_svg(max(ptsin[0], ptsin[2]), min(ptsin[1], ptsin[3]))
                col = self._stroke_hex(self.fill_color)
                self.elements.append(
                    f'<rect x="{x0}" y="{y0}" width="{max(1, x1-x0)}" height="{max(1, y1-y0)}" fill="{col}" fill-opacity="0.25" stroke="{col}" stroke-width="1.1" />'
                )
            elif sub == GDP_CIRCLE and len(ptsin) >= 2 and intin:
                cx, cy = self._pt_svg(ptsin[0], ptsin[1])
                rx = muldiv_u16(intin[0], self.viewport.max_x, NDC_MAX)
                self.elements.append(
                    f'<circle cx="{cx}" cy="{cy}" r="{max(1, rx)}" fill="none" stroke="{self._stroke_hex(self.line_color)}" stroke-width="1.2" />'
                )
            elif sub in (GDP_ARC, GDP_PIE_SLICE) and len(ptsin) >= 2 and len(intin) >= 3:
                cx_n, cy_n = ptsin[0], ptsin[1]
                rad, beg, end = intin[0], intin[1] / 10.0, intin[2] / 10.0
                steps = 24
                verts = []
                if sub == GDP_PIE_SLICE:
                    verts.append(self._pt_svg(cx_n, cy_n))
                for s in range(steps + 1):
                    ang = math.radians(beg + (end - beg) * (s / steps))
                    px = max(0, min(NDC_MAX, int(round(cx_n + rad * math.cos(ang)))))
                    py = max(0, min(NDC_MAX, int(round(cy_n + rad * math.sin(ang)))))
                    verts.append(self._pt_svg(px, py))
                if sub == GDP_PIE_SLICE:
                    verts.append(self._pt_svg(cx_n, cy_n))
                pts = " ".join(f"{sx},{sy}" for sx, sy in verts)
                tag = "polygon" if sub == GDP_PIE_SLICE else "polyline"
                fill = f'"{self._stroke_hex(self.fill_color)}" fill-opacity="0.22"' if sub == GDP_PIE_SLICE else '"none"'
                self.elements.append(f'<{tag} fill={fill} stroke="{self._stroke_hex(self.line_color)}" stroke-width="1.1" points="{pts}" />')

    def to_svg(self) -> str:
        body = "\n  ".join(self.elements)
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.width}" height="{self.height}" '
            f'viewBox="0 0 {self.width} {self.height}">\n'
            f'  <rect width="{self.width}" height="{self.height}" fill="#FFFFFF" />\n'
            f'  {body}\n</svg>\n'
        )


def encode_tek4014_xy(x: int, y: int) -> bytes:
    """Encode 10-bit Tektronix 4010/4014 (x, y) in [0, 1023]^2 to 4 wire bytes."""
    if not (0 <= x <= 1023 and 0 <= y <= 1023):
        raise ValueError(f"Tek4014 coords out of 10-bit range: ({x}, {y})")
    return bytes([
        0x20 | ((y >> 5) & 0x1F),
        0x60 | (y & 0x1F),
        0x20 | ((x >> 5) & 0x1F),
        0x40 | (x & 0x1F),
    ])


class Tek4014Driver(BaseGsxDriver):
    """Clean-room Tektronix 4010/4012/4014 GIOS driver emitting authentic 7-bit wire streams."""

    driver_name = "TEK4014"

    def __init__(self) -> None:
        super().__init__(max_x=1023, max_y=779, colors=2)
        self.wire = bytearray()

    def _render_op(self, op: int, sub: int, intin: list[int], ptsin: list[int]) -> None:
        if op == OP_CLEAR_WORKSTATION:
            self.wire.extend(b"\x1B\x0C")  # ESC FF (erase screen)
        elif op == OP_POLYLINE and len(ptsin) >= 4:
            self.wire.append(0x1D)  # GS: enter graph vector mode (first coord is dark vector move)
            for i in range(0, len(ptsin), 2):
                dx, dy = self.viewport.ndc_to_dc(ptsin[i], ptsin[i + 1])
                self.wire.extend(encode_tek4014_xy(dx, dy))
            self.wire.append(0x1F)  # US: return to alpha mode
        elif op == OP_TEXT and len(ptsin) >= 2 and intin:
            dx, dy = self.viewport.ndc_to_dc(ptsin[0], ptsin[1])
            self.wire.append(0x1D)
            self.wire.extend(encode_tek4014_xy(dx, dy))
            self.wire.append(0x1F)
            self.wire.extend(bytes(c & 0x7F for c in intin if 32 <= c <= 126))
        elif op in (OP_UPDATE_WORKSTATION, OP_CLOSE_WORKSTATION):
            self.wire.append(0x1F)


class Hp7470PlotterDriver(BaseGsxDriver):
    """Clean-room HP 7470A HP-GL pen plotter driver (10300 x 7650 plotter units)."""

    driver_name = "HP7470A"

    def __init__(self) -> None:
        super().__init__(max_x=10299, max_y=7649, colors=2)
        self.commands: list[str] = ["IN;", "SP1;"]
        self._active_pen = 1

    def _ensure_pen(self, color: int) -> None:
        pen = 1 if (color % 2 == 1) else 2
        if pen != self._active_pen:
            self._active_pen = pen
            self.commands.append(f"SP{pen};")

    def _render_op(self, op: int, sub: int, intin: list[int], ptsin: list[int]) -> None:
        if op == OP_CLEAR_WORKSTATION:
            self.commands = ["IN;", "SP1;"]
            self._active_pen = 1
        elif op == OP_POLYLINE and len(ptsin) >= 4:
            self._ensure_pen(self.line_color)
            x0, y0 = self.viewport.ndc_to_dc(ptsin[0], ptsin[1])
            self.commands.append(f"PU{x0},{y0};")
            coords = []
            for i in range(2, len(ptsin), 2):
                dx, dy = self.viewport.ndc_to_dc(ptsin[i], ptsin[i + 1])
                coords.append(f"{dx},{dy}")
            self.commands.append(f"PD{','.join(coords)};PU;")
        elif op == OP_GDP and sub == GDP_BAR and len(ptsin) >= 4:
            self._ensure_pen(self.fill_color)
            x0, y0 = self.viewport.ndc_to_dc(ptsin[0], ptsin[1])
            x1, y1 = self.viewport.ndc_to_dc(ptsin[2], ptsin[3])
            self.commands.append(f"PU{x0},{y0};PD{x1},{y0},{x1},{y1},{x0},{y1},{x0},{y0};PU;")
        elif op == OP_CLOSE_WORKSTATION:
            self.commands.append("PU;SP0;")

    def to_hpgl(self) -> str:
        return "".join(self.commands)


class Mx80RasterPrinterDriver(BaseGsxDriver):
    """Clean-room Epson MX-80 1-bit rasterizer (Cohen-Sutherland + Bresenham + ESC/P strips)."""

    driver_name = "MX80_RASTER"

    def __init__(self, width: int = 320, height: int = 200) -> None:
        super().__init__(max_x=width - 1, max_y=height - 1, colors=2)
        self.width = width
        self.height = height
        self.fb = bytearray(width * height)

    def _plot(self, x: int, y: int) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            # Flip Y so row 0 is top of page
            row = (self.height - 1) - y
            self.fb[row * self.width + x] = 1

    def _draw_line(self, x0: int, y0: int, x1: int, y1: int) -> None:
        clipped = cohen_sutherland_clip_int(x0, y0, x1, y1, 0, 0, self.width - 1, self.height - 1)
        if clipped is None:
            return
        x0, y0, x1, y1 = clipped
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        while True:
            self._plot(x0, y0)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy

    def _render_op(self, op: int, sub: int, intin: list[int], ptsin: list[int]) -> None:
        if op == OP_CLEAR_WORKSTATION:
            for i in range(len(self.fb)):
                self.fb[i] = 0
        elif op == OP_POLYLINE and len(ptsin) >= 4:
            for i in range(0, len(ptsin) - 2, 2):
                x0, y0 = self.viewport.ndc_to_dc(ptsin[i], ptsin[i + 1])
                x1, y1 = self.viewport.ndc_to_dc(ptsin[i + 2], ptsin[i + 3])
                self._draw_line(x0, y0, x1, y1)
        elif op == OP_GDP and sub == GDP_BAR and len(ptsin) >= 4:
            x0, y0 = self.viewport.ndc_to_dc(min(ptsin[0], ptsin[2]), min(ptsin[1], ptsin[3]))
            x1, y1 = self.viewport.ndc_to_dc(max(ptsin[0], ptsin[2]), max(ptsin[1], ptsin[3]))
            self._draw_line(x0, y0, x1, y0)
            self._draw_line(x1, y0, x1, y1)
            self._draw_line(x1, y1, x0, y1)
            self._draw_line(x0, y1, x0, y0)

    def ink_pixel_count(self) -> int:
        return sum(self.fb)

    def to_escp_strips(self) -> bytes:
        """Encode framebuffer into Epson MX-80 ESC 'K' 8-pin vertical raster strips."""
        out = bytearray()
        n1 = self.width & 0xFF
        n2 = (self.width >> 8) & 0xFF
        for strip_y in range(0, self.height, 8):
            out.extend(bytes([0x1B, ord("K"), n1, n2]))
            for x in range(self.width):
                col_byte = 0
                for bit in range(8):
                    ry = strip_y + bit
                    if ry < self.height and self.fb[ry * self.width + x]:
                        col_byte |= 1 << (7 - bit)
                out.append(col_byte)
            out.extend(b"\r\n")
        return bytes(out)

    def to_pbm(self) -> bytes:
        """Export portable 1-bit Netpbm P4 binary image."""
        header = f"P4\n{self.width} {self.height}\n".encode("ascii")
        rows = bytearray()
        for y in range(self.height):
            cur = 0
            bits = 0
            for x in range(self.width):
                cur = (cur << 1) | self.fb[y * self.width + x]
                bits += 1
                if bits == 8:
                    rows.append(cur)
                    cur = 0
                    bits = 0
            if bits:
                rows.append(cur << (8 - bits))
        return header + bytes(rows)
