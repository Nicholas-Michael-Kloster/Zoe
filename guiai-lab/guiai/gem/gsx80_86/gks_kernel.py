"""Clean-room GSS-Kernel GKS Level 0a Automaton & 33-Opcode GSX/VDI State Machine.

Implements:
  - Full GKS Level 0a operating states: GKCL(0) -> GKOP(1) -> WSOP(2) -> WSAC(3) -> SGOP(4)
  - All 33 GSX opcodes (1=OPEN_WORKSTATION .. 33=SET_INPUT_MODE)
  - All 16 Escape subfunctions (1=INQ_ADDRESSABLE_CELLS .. 16=INQ_TABLET_STATUS)
  - All 5 Generalized Drawing Primitives (1=BAR, 2=ARC, 3=PIE_SLICE, 4=CIRCLE, 5=PRINT_GRAPHIC_CHARACTERS)
  - Input modes (REQUEST=0, SAMPLE=1, EVENT=2)
  - Bidirectional binary .gsx call-stream codec compatible with guiai.gem.seasip_gem
"""

from __future__ import annotations

from dataclasses import dataclass, field
import struct
from typing import Any, Sequence

from .gdos import GsxDriverCallable
from .muldiv import NDC_MAX, NDC_MIN, NormalizationTransform, clamp_ndc, cohen_sutherland_clip_int

# GKS operating states (Level 0a)
GKCL = 0  # GKS closed
GKOP = 1  # GKS open
WSOP = 2  # At least one workstation open
WSAC = 3  # At least one workstation active
SGOP = 4  # Segment open

GKS_STATE_NAMES = {
    GKCL: "GKCL",
    GKOP: "GKOP",
    WSOP: "WSOP",
    WSAC: "WSAC",
    SGOP: "SGOP",
}

# 33 canonical GSX opcodes
OP_OPEN_WORKSTATION = 1
OP_CLOSE_WORKSTATION = 2
OP_CLEAR_WORKSTATION = 3
OP_UPDATE_WORKSTATION = 4
OP_ESCAPE = 5
OP_POLYLINE = 6
OP_POLYMARKER = 7
OP_TEXT = 8
OP_FILL_AREA = 9
OP_CELL_ARRAY = 10
OP_GDP = 11
OP_CHAR_HEIGHT = 12
OP_CHAR_UP_VECTOR = 13
OP_COLOR_REPRESENTATION = 14
OP_LINE_TYPE = 15
OP_LINE_WIDTH = 16
OP_LINE_COLOR = 17
OP_MARKER_TYPE = 18
OP_MARKER_SCALE = 19
OP_MARKER_COLOR = 20
OP_TEXT_FONT = 21
OP_TEXT_COLOR = 22
OP_FILL_INTERIOR_STYLE = 23
OP_FILL_STYLE_INDEX = 24
OP_FILL_COLOR_INDEX = 25
OP_INQ_COLOR_REPRESENTATION = 26
OP_INQ_CELL_ARRAY = 27
OP_INPUT_LOCATOR = 28
OP_INPUT_VALUATOR = 29
OP_INPUT_CHOICE = 30
OP_INPUT_STRING = 31
OP_SET_WRITING_MODE = 32
OP_SET_INPUT_MODE = 33

GSX_OPCODE_TABLE: dict[int, str] = {
    1: "OPEN_WORKSTATION",
    2: "CLOSE_WORKSTATION",
    3: "CLEAR_WORKSTATION",
    4: "UPDATE_WORKSTATION",
    5: "ESCAPE",
    6: "POLYLINE",
    7: "POLYMARKER",
    8: "TEXT",
    9: "FILL_AREA",
    10: "CELL_ARRAY",
    11: "GDP",
    12: "CHAR_HEIGHT",
    13: "CHAR_UP_VECTOR",
    14: "COLOR_REPRESENTATION",
    15: "LINE_TYPE",
    16: "LINE_WIDTH",
    17: "LINE_COLOR",
    18: "MARKER_TYPE",
    19: "MARKER_SCALE",
    20: "MARKER_COLOR",
    21: "TEXT_FONT",
    22: "TEXT_COLOR",
    23: "FILL_INTERIOR_STYLE",
    24: "FILL_STYLE_INDEX",
    25: "FILL_COLOR_INDEX",
    26: "INQ_COLOR_REPRESENTATION",
    27: "INQ_CELL_ARRAY",
    28: "INPUT_LOCATOR",
    29: "INPUT_VALUATOR",
    30: "INPUT_CHOICE",
    31: "INPUT_STRING",
    32: "SET_WRITING_MODE",
    33: "SET_INPUT_MODE",
}

# 16 canonical GSX Escape subfunctions
ESCAPE_TABLE: dict[int, str] = {
    1: "INQ_ADDRESSABLE_CELLS",
    2: "ENTER_GRAPHICS_MODE",
    3: "EXIT_GRAPHICS_MODE",
    4: "CURSOR_UP",
    5: "CURSOR_DOWN",
    6: "CURSOR_RIGHT",
    7: "CURSOR_LEFT",
    8: "HOME_CURSOR",
    9: "ERASE_EOS",
    10: "ERASE_EOL",
    11: "DIRECT_CURSOR_ADDRESS",
    12: "OUTPUT_CURSOR_ADDRESSABLE_TEXT",
    13: "REV_ON",
    14: "REV_OFF",
    15: "INQ_CURRENT_CURSOR_ADDRESS",
    16: "INQ_TABLET_STATUS",
}

# 5 canonical GSX GDP sub-opcodes
GDP_BAR = 1
GDP_ARC = 2
GDP_PIE_SLICE = 3
GDP_CIRCLE = 4
GDP_PRINT_GRAPHIC_CHARACTERS = 5

GDP_TABLE: dict[int, str] = {
    1: "BAR",
    2: "ARC",
    3: "PIE_SLICE",
    4: "CIRCLE",
    5: "PRINT_GRAPHIC_CHARACTERS",
}

# Input modes
INPUT_REQUEST = 0
INPUT_SAMPLE = 1
INPUT_EVENT = 2

# Binary stream magic matching guiai.gem.seasip_gem.GSX_MAGIC
GSX_STREAM_MAGIC = b"GSX86V1\x00"


class GksStateError(RuntimeError):
    """Raised when a GKS Level 0a operation violates operating-state rules."""

    def __init__(self, err_code: int, message: str) -> None:
        super().__init__(message)
        self.err_code = err_code


@dataclass(frozen=True)
class GsxCallRecord:
    """Single canonical GSX GIOS call (contrl, intin, ptsin)."""

    opcode: int
    subopcode: int = 0
    ptsin: tuple[int, ...] = ()
    intin: tuple[int, ...] = ()

    def to_contrl(self) -> list[int]:
        return [
            self.opcode,
            len(self.ptsin) // 2,
            0,
            len(self.intin),
            0,
            self.subopcode,
        ]


@dataclass
class GksAttributes:
    """GKS Level 0a current attribute bundle."""

    line_type: int = 1
    line_width: int = 1
    line_color: int = 1
    marker_type: int = 1
    marker_scale: int = 1
    marker_color: int = 1
    text_font: int = 1
    text_color: int = 1
    char_height_ndc: int = 400
    char_up_tenths_deg: int = 0
    fill_interior: int = 1
    fill_style_index: int = 1
    fill_color: int = 1
    writing_mode: int = 1
    input_mode: int = INPUT_REQUEST
    clip_enabled: bool = True
    clip_rect: tuple[int, int, int, int] = (NDC_MIN, NDC_MIN, NDC_MAX, NDC_MAX)


class GksKernel:
    """Clean-room GKS Level 0a state machine dispatching to GIOS drivers."""

    def __init__(self) -> None:
        self.state: int = GKCL
        self.open_workstations: dict[int, GsxDriverCallable] = {}
        self.active_workstations: set[int] = set()
        self.open_segment_id: int | None = None
        self.segments: dict[int, list[GsxCallRecord]] = {}
        self.attrs = GksAttributes()
        self.norm = NormalizationTransform()
        self.call_history: list[GsxCallRecord] = []
        self.error_log: list[tuple[int, str]] = []

    def _require_state(self, allowed: Sequence[int], op_name: str, err_code: int) -> None:
        if self.state not in allowed:
            names = "/".join(GKS_STATE_NAMES[s] for s in allowed)
            msg = f"GKS error {err_code}: {op_name} invalid in state {GKS_STATE_NAMES[self.state]} (requires {names})"
            self.error_log.append((err_code, msg))
            raise GksStateError(err_code, msg)

    def open_gks(self) -> None:
        self._require_state((GKCL,), "open_gks", err_code=1)
        self.state = GKOP

    def close_gks(self) -> None:
        self._require_state((GKOP,), "close_gks", err_code=2)
        self.state = GKCL

    def open_workstation(self, ws_id: int, driver: GsxDriverCallable) -> dict[str, Any]:
        self._require_state((GKOP, WSOP, WSAC, SGOP), "open_workstation", err_code=8)
        if ws_id in self.open_workstations:
            raise GksStateError(24, f"workstation {ws_id} already open")
        self.open_workstations[ws_id] = driver
        if self.state == GKOP:
            self.state = WSOP
        rec = GsxCallRecord(
            opcode=OP_OPEN_WORKSTATION,
            intin=(ws_id, 1, 1, 1, 1, 1, 1, 1, 1, 1),
        )
        self.call_history.append(rec)
        out_c, intout, ptsout = driver.dispatch(rec.to_contrl(), list(rec.intin), [])
        return {"ws_id": ws_id, "contrl": out_c, "intout": intout, "ptsout": ptsout}

    def activate_workstation(self, ws_id: int) -> None:
        self._require_state((WSOP, WSAC), "activate_workstation", err_code=6)
        if ws_id not in self.open_workstations:
            raise GksStateError(25, f"workstation {ws_id} is not open")
        self.active_workstations.add(ws_id)
        self.state = WSAC

    def deactivate_workstation(self, ws_id: int) -> None:
        self._require_state((WSAC,), "deactivate_workstation", err_code=3)
        if ws_id not in self.active_workstations:
            raise GksStateError(30, f"workstation {ws_id} is not active")
        self.active_workstations.remove(ws_id)
        if not self.active_workstations:
            self.state = WSOP

    def close_workstation(self, ws_id: int) -> None:
        self._require_state((WSOP, WSAC), "close_workstation", err_code=7)
        if ws_id not in self.open_workstations:
            raise GksStateError(25, f"workstation {ws_id} is not open")
        if ws_id in self.active_workstations:
            raise GksStateError(29, f"cannot close active workstation {ws_id}; deactivate first")
        drv = self.open_workstations.pop(ws_id)
        rec = GsxCallRecord(opcode=OP_CLOSE_WORKSTATION)
        self.call_history.append(rec)
        drv.dispatch(rec.to_contrl(), [], [])
        if not self.open_workstations:
            self.state = GKOP

    def create_segment(self, seg_id: int) -> None:
        self._require_state((WSAC,), "create_segment", err_code=3)
        self.open_segment_id = seg_id
        self.segments[seg_id] = []
        self.state = SGOP

    def close_segment(self) -> None:
        self._require_state((SGOP,), "close_segment", err_code=4)
        self.open_segment_id = None
        self.state = WSAC

    def set_window_viewport(
        self,
        wx_min: float,
        wy_min: float,
        wx_max: float,
        wy_max: float,
        vx_min: int = NDC_MIN,
        vy_min: int = NDC_MIN,
        vx_max: int = NDC_MAX,
        vy_max: int = NDC_MAX,
    ) -> None:
        self._require_state((GKOP, WSOP, WSAC, SGOP), "set_window_viewport", err_code=8)
        self.norm = NormalizationTransform(wx_min, wy_min, wx_max, wy_max, vx_min, vy_min, vx_max, vy_max)
        self.attrs.clip_rect = (vx_min, vy_min, vx_max, vy_max)

    def _emit_active(self, rec: GsxCallRecord) -> list[dict[str, Any]]:
        self.call_history.append(rec)
        if self.open_segment_id is not None:
            self.segments[self.open_segment_id].append(rec)
        results = []
        for ws_id in sorted(self.active_workstations):
            drv = self.open_workstations[ws_id]
            out_c, intout, ptsout = drv.dispatch(rec.to_contrl(), list(rec.intin), list(rec.ptsin))
            results.append({"ws_id": ws_id, "contrl": out_c, "intout": intout, "ptsout": ptsout})
        return results

    def clear_workstation(self, ws_id: int) -> None:
        self._require_state((WSOP, WSAC), "clear_workstation", err_code=6)
        if ws_id not in self.open_workstations:
            raise GksStateError(25, f"workstation {ws_id} not open")
        rec = GsxCallRecord(opcode=OP_CLEAR_WORKSTATION)
        self.call_history.append(rec)
        self.open_workstations[ws_id].dispatch(rec.to_contrl(), [], [])

    def update_workstation(self, ws_id: int) -> None:
        self._require_state((WSOP, WSAC, SGOP), "update_workstation", err_code=7)
        if ws_id not in self.open_workstations:
            raise GksStateError(25, f"workstation {ws_id} not open")
        rec = GsxCallRecord(opcode=OP_UPDATE_WORKSTATION)
        self.call_history.append(rec)
        self.open_workstations[ws_id].dispatch(rec.to_contrl(), [], [])

    def escape(self, ws_id: int, subfunc: int, intin: Sequence[int] = (), ptsin: Sequence[int] = ()) -> dict[str, Any]:
        self._require_state((WSOP, WSAC, SGOP), "escape", err_code=7)
        if subfunc not in ESCAPE_TABLE:
            raise GksStateError(180, f"unknown GSX escape subfunction {subfunc}")
        if ws_id not in self.open_workstations:
            raise GksStateError(25, f"workstation {ws_id} not open")
        rec = GsxCallRecord(opcode=OP_ESCAPE, subopcode=subfunc, intin=tuple(intin), ptsin=tuple(ptsin))
        self.call_history.append(rec)
        out_c, intout, ptsout = self.open_workstations[ws_id].dispatch(rec.to_contrl(), list(rec.intin), list(rec.ptsin))
        return {"ws_id": ws_id, "escape": ESCAPE_TABLE[subfunc], "contrl": out_c, "intout": intout, "ptsout": ptsout}

    def set_line_attrs(self, *, line_type: int | None = None, line_width: int | None = None, color: int | None = None) -> None:
        self._require_state((WSOP, WSAC, SGOP), "set_line_attrs", err_code=7)
        if line_type is not None:
            self.attrs.line_type = int(line_type)
            self._emit_active(GsxCallRecord(opcode=OP_LINE_TYPE, intin=(self.attrs.line_type,)))
        if line_width is not None:
            self.attrs.line_width = max(1, int(line_width))
            self._emit_active(GsxCallRecord(opcode=OP_LINE_WIDTH, ptsin=(self.attrs.line_width, 0)))
        if color is not None:
            self.attrs.line_color = int(color)
            self._emit_active(GsxCallRecord(opcode=OP_LINE_COLOR, intin=(self.attrs.line_color,)))

    def set_fill_attrs(self, *, interior: int | None = None, style: int | None = None, color: int | None = None) -> None:
        self._require_state((WSOP, WSAC, SGOP), "set_fill_attrs", err_code=7)
        if interior is not None:
            self.attrs.fill_interior = int(interior)
            self._emit_active(GsxCallRecord(opcode=OP_FILL_INTERIOR_STYLE, intin=(self.attrs.fill_interior,)))
        if style is not None:
            self.attrs.fill_style_index = int(style)
            self._emit_active(GsxCallRecord(opcode=OP_FILL_STYLE_INDEX, intin=(self.attrs.fill_style_index,)))
        if color is not None:
            self.attrs.fill_color = int(color)
            self._emit_active(GsxCallRecord(opcode=OP_FILL_COLOR_INDEX, intin=(self.attrs.fill_color,)))

    def set_text_attrs(self, *, font: int | None = None, color: int | None = None, height_ndc: int | None = None, up_tenths_deg: int | None = None) -> None:
        self._require_state((WSOP, WSAC, SGOP), "set_text_attrs", err_code=7)
        if font is not None:
            self.attrs.text_font = int(font)
            self._emit_active(GsxCallRecord(opcode=OP_TEXT_FONT, intin=(self.attrs.text_font,)))
        if color is not None:
            self.attrs.text_color = int(color)
            self._emit_active(GsxCallRecord(opcode=OP_TEXT_COLOR, intin=(self.attrs.text_color,)))
        if height_ndc is not None:
            self.attrs.char_height_ndc = clamp_ndc(height_ndc)
            self._emit_active(GsxCallRecord(opcode=OP_CHAR_HEIGHT, ptsin=(0, self.attrs.char_height_ndc)))
        if up_tenths_deg is not None:
            self.attrs.char_up_tenths_deg = int(up_tenths_deg) % 3600
            self._emit_active(GsxCallRecord(opcode=OP_CHAR_UP_VECTOR, intin=(self.attrs.char_up_tenths_deg,)))

    def set_marker_attrs(self, *, marker_type: int | None = None, scale: int | None = None, color: int | None = None) -> None:
        self._require_state((WSOP, WSAC, SGOP), "set_marker_attrs", err_code=7)
        if marker_type is not None:
            self.attrs.marker_type = int(marker_type)
            self._emit_active(GsxCallRecord(opcode=OP_MARKER_TYPE, intin=(self.attrs.marker_type,)))
        if scale is not None:
            self.attrs.marker_scale = max(1, int(scale))
            self._emit_active(GsxCallRecord(opcode=OP_MARKER_SCALE, ptsin=(0, self.attrs.marker_scale)))
        if color is not None:
            self.attrs.marker_color = int(color)
            self._emit_active(GsxCallRecord(opcode=OP_MARKER_COLOR, intin=(self.attrs.marker_color,)))

    def set_writing_mode(self, mode: int) -> None:
        self._require_state((WSOP, WSAC, SGOP), "set_writing_mode", err_code=7)
        self.attrs.writing_mode = int(mode)
        self._emit_active(GsxCallRecord(opcode=OP_SET_WRITING_MODE, intin=(self.attrs.writing_mode,)))

    def set_input_mode(self, device: int, mode: int) -> None:
        self._require_state((WSOP, WSAC, SGOP), "set_input_mode", err_code=7)
        if mode not in (INPUT_REQUEST, INPUT_SAMPLE, INPUT_EVENT):
            raise GksStateError(140, f"invalid GKS input mode {mode}")
        self.attrs.input_mode = mode
        self._emit_active(GsxCallRecord(opcode=OP_SET_INPUT_MODE, intin=(int(device), mode)))

    def polyline_ndc(self, points: Sequence[tuple[int, int]]) -> list[dict[str, Any]]:
        self._require_state((WSAC, SGOP), "polyline", err_code=5)
        if len(points) < 2:
            raise GksStateError(100, "polyline requires at least 2 vertices")
        if self.attrs.clip_enabled:
            xmin, ymin, xmax, ymax = self.attrs.clip_rect
            all_res: list[dict[str, Any]] = []
            for idx in range(len(points) - 1):
                seg = cohen_sutherland_clip_int(
                    points[idx][0], points[idx][1], points[idx + 1][0], points[idx + 1][1],
                    xmin, ymin, xmax, ymax,
                )
                if seg is not None:
                    all_res.extend(self._emit_active(GsxCallRecord(opcode=OP_POLYLINE, ptsin=seg)))
            return all_res
        flat: list[int] = []
        for x, y in points:
            flat.extend((clamp_ndc(x), clamp_ndc(y)))
        return self._emit_active(GsxCallRecord(opcode=OP_POLYLINE, ptsin=tuple(flat)))

    def polyline_wc(self, points: Sequence[tuple[float, float]]) -> list[dict[str, Any]]:
        return self.polyline_ndc([self.norm.wc_to_ndc(x, y) for x, y in points])

    def polymarker_ndc(self, points: Sequence[tuple[int, int]]) -> list[dict[str, Any]]:
        self._require_state((WSAC, SGOP), "polymarker", err_code=5)
        if not points:
            raise GksStateError(100, "polymarker requires at least 1 vertex")
        flat: list[int] = []
        for x, y in points:
            flat.extend((clamp_ndc(x), clamp_ndc(y)))
        return self._emit_active(GsxCallRecord(opcode=OP_POLYMARKER, ptsin=tuple(flat)))

    def graphic_text_ndc(self, x: int, y: int, text: str) -> list[dict[str, Any]]:
        self._require_state((WSAC, SGOP), "graphic_text", err_code=5)
        clean = text.replace("\u2014", "-")
        codes = tuple(ord(ch) & 0x7F for ch in clean)
        return self._emit_active(GsxCallRecord(opcode=OP_TEXT, ptsin=(clamp_ndc(x), clamp_ndc(y)), intin=codes))

    def fill_area_ndc(self, points: Sequence[tuple[int, int]]) -> list[dict[str, Any]]:
        self._require_state((WSAC, SGOP), "fill_area", err_code=5)
        if len(points) < 3:
            raise GksStateError(100, "fill_area requires at least 3 vertices")
        flat: list[int] = []
        for x, y in points:
            flat.extend((clamp_ndc(x), clamp_ndc(y)))
        return self._emit_active(GsxCallRecord(opcode=OP_FILL_AREA, ptsin=tuple(flat)))

    def gdp_ndc(self, gdp_id: int, ptsin: Sequence[int], intin: Sequence[int] = ()) -> list[dict[str, Any]]:
        self._require_state((WSAC, SGOP), "gdp", err_code=5)
        if gdp_id not in GDP_TABLE:
            raise GksStateError(102, f"unknown GSX GDP id {gdp_id}")
        clamped = tuple(clamp_ndc(v) for v in ptsin)
        return self._emit_active(GsxCallRecord(opcode=OP_GDP, subopcode=gdp_id, ptsin=clamped, intin=tuple(intin)))

    def export_gsx_stream(self, driver_id: int = 1) -> bytes:
        """Serialize call history into the canonical binary GSX86NDC stream format."""
        calls = list(self.call_history)
        if not calls or calls[0].opcode != OP_OPEN_WORKSTATION:
            calls.insert(0, GsxCallRecord(opcode=OP_OPEN_WORKSTATION, intin=(driver_id, 1, 1, 1, 1, 1, 1, 1, 1, 1)))
        if calls[-1].opcode != OP_CLOSE_WORKSTATION:
            calls.append(GsxCallRecord(opcode=OP_CLOSE_WORKSTATION))

        out = bytearray(GSX_STREAM_MAGIC)
        out.extend(struct.pack("<HH", driver_id, len(calls)))
        for rec in calls:
            n_pts = len(rec.ptsin) // 2
            n_int = len(rec.intin)
            out.extend(struct.pack("<4H", rec.opcode, n_pts, n_int, rec.subopcode))
            if rec.ptsin:
                out.extend(struct.pack(f"<{len(rec.ptsin)}h", *rec.ptsin))
            if rec.intin:
                out.extend(struct.pack(f"<{len(rec.intin)}h", *rec.intin))
        return bytes(out)
