"""GEOS64.SYS: Commodore 64 GEOS 2.0 + Digital Research GEM Binary Forge.

Generates deterministic, spec-compliant Commodore 64 + Berkeley Softworks GEOS
artifacts ready for real 1982 C64 hardware (via SD2IEC / 1541 Ultimate-II+ /
Kung Fu Flash / Pi1541) or VICE x64sc:
  1. ZOE_C64.PRG      - MOS 6510 executable (10 SYS 2061) initializing VIC-II
                        320x200 Hi-Res Bitmap mode and playing a 3-voice SID 6581/8580
                        ($D400-$D418) Cmaj7 Observatory chord.
  2. ZOE_GEOS.CVT     - Authentic GEOS Convert V1.0 VLIR container with 254-byte Info
                        Block, 24x21 (63-byte) Zoe Rose-Hexagon sprite icon, and
                        GraphicsString ($C136) opcode stream.
  3. ZOE_GEOS_GEM.D64 - Spec-compliant 174,848-byte 35-track Commodore 1541 disk image
                        with Track 18 BAM, "GEOS format V1.0" signature, directory
                        entries, and linked 254-byte sector chains.

Includes pure-Python verification for .D64 images, .CVT GEOS Convert containers,
and a strict 14-opcode MOS 6502 subset VM verifying ZOE_C64.PRG execution.

Strictly offline, auto_flash_allowed=False, external_actions=0, sentience_claimed=False.
"""

from __future__ import annotations

from collections.abc import Callable
import hashlib
import json
import math
import os
import struct
from pathlib import Path
from typing import Any

CONTRACT = "zoe-geos64-sys/v1"

# Authentic C64 Colodore 16-color palette (index 0..15)
C64_PALETTE: list[tuple[int, int, int]] = [
    (0, 0, 0),        # 0  Black
    (255, 255, 255),  # 1  White
    (129, 51, 56),    # 2  Red
    (117, 206, 200),  # 3  Cyan
    (142, 60, 151),   # 4  Purple
    (86, 172, 77),    # 5  Green
    (46, 44, 155),    # 6  Blue
    (237, 241, 113),  # 7  Yellow
    (142, 80, 41),    # 8  Orange
    (85, 56, 0),      # 9  Brown
    (196, 108, 113),  # 10 Light Red (Rose)
    (74, 74, 74),     # 11 Dark Grey
    (123, 123, 123),  # 12 Medium Grey
    (169, 255, 159),  # 13 Light Green
    (112, 109, 235),  # 14 Light Blue
    (178, 178, 178),  # 15 Light Grey
]

# Authentic GEOS Kernal Jump Table Vectors (Commodore 64 GEOS 2.0)
GEOS_KERNAL_VECTORS: dict[str, int] = {
    "InterruptMain": 0xC100,
    "InitProcesses": 0xC103,
    "HorizontalLine": 0xC118,
    "InvertLine": 0xC11B,
    "VerticalLine": 0xC121,
    "Rectangle": 0xC124,
    "FrameRectangle": 0xC127,
    "GraphicsString": 0xC136,
    "SetPattern": 0xC139,
    "PutString": 0xC145,
    "DoMenu": 0xC151,
    "DoIcons": 0xC15A,
    "MainLoop": 0xC1C4,
    "GetBlock": 0xC1E4,
    "GetFile": 0xC208,
    "DoDlgBox": 0xC256,
    "ReadRecord": 0xC274,
}

# Canonical GEOS Kernal <-> GEM AES/VDI mapping table
GEOS_GEM_BRIDGE_MAP: list[dict[str, str]] = [
    {"operation": "Draw inline geometry / text", "geos_vector": "GraphicsString ($C136)", "gem_equivalent": "v_bar / v_pline / v_gtext", "os_unit": "GEMVDI.SYS"},
    {"operation": "Set fill dither pattern", "geos_vector": "SetPattern ($C139)", "gem_equivalent": "vsf_interior / vsf_style", "os_unit": "GEMVDI.SYS"},
    {"operation": "Top pull-down menu bar", "geos_vector": "DoMenu ($C151)", "gem_equivalent": "menu_bar", "os_unit": "GEMVDI.SYS"},
    {"operation": "Desktop clickable icons", "geos_vector": "DoIcons ($C15A)", "gem_equivalent": "objc_draw / ZOE_GEM.RSC", "os_unit": "SPOTLIGHT.ACC"},
    {"operation": "Modal alert / confirmation", "geos_vector": "DoDlgBox ($C256)", "gem_equivalent": "form_alert", "os_unit": "CAPO.ACC"},
    {"operation": "Main cooperative event loop", "geos_vector": "MainLoop ($C1C4)", "gem_equivalent": "evnt_multi", "os_unit": "AUTONOMY.SYS"},
    {"operation": "Swap VLIR overlay record", "geos_vector": "ReadRecord ($C274)", "gem_equivalent": "Dynamic .ACC / .APP load", "os_unit": "MEMBUS.SYS"},
    {"operation": "1541 Fast-Loader disk read", "geos_vector": "GetBlock ($C1E4)", "gem_equivalent": "GEMDOS Fread", "os_unit": "INTAKE.SYS"},
]

FONT_5X7: dict[str, list[str]] = {
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "[": ["01110", "01000", "01000", "01000", "01000", "01000", "01110"],
    "]": ["01110", "00010", "00010", "00010", "00010", "00010", "01110"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "_": ["00000", "00000", "00000", "00000", "00000", "00000", "11111"],
    "*": ["00000", "10101", "01110", "11111", "01110", "10101", "00000"],
}

_D64_SECTORS_PER_TRACK: tuple[int, ...] = tuple([0] + [21] * 17 + [19] * 7 + [18] * 6 + [17] * 5)


def _compute_track_offsets() -> tuple[int, ...]:
    offsets = [0]
    acc = 0
    for t in range(1, 36):
        offsets.append(acc)
        acc += _D64_SECTORS_PER_TRACK[t]
    return tuple(offsets)


_D64_TRACK_OFFSET: tuple[int, ...] = _compute_track_offsets()
_D64_TOTAL_SECTORS = 683
_D64_IMAGE_BYTES = _D64_TOTAL_SECTORS * 256
_D64_DATA_SECTOR_CAPACITY = 664
_BASIC_STUB_BYTES = bytes([0x0B, 0x08, 0x0A, 0x00, 0x9E]) + b"2061" + bytes([0x00, 0x00, 0x00])


def _require_int_in_range(value: Any, low: int, high: int, *, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{label} must be an integer, got {type(value).__name__}")
    if value < low or value > high:
        raise ValueError(f"{label} must be in [{low}, {high}], got {value}")
    return value


def _validate_safe_path(path: Path | str, *, label: str = "GEOS64 path") -> Path:
    if not isinstance(path, (str, Path)):
        raise ValueError(f"{label} must be a Path or str")
    raw_str = str(path)
    if not raw_str.strip() or chr(0) in raw_str:
        raise ValueError(f"{label} must be a non-empty path without NUL bytes")
    raw = Path(raw_str).expanduser()
    if ".." in raw.parts:
        raise ValueError(f"{label} must not contain '..' traversal: {raw}")
    abs_raw = Path(os.path.normpath(os.path.abspath(raw)))
    for candidate in (raw, *raw.parents, abs_raw, *abs_raw.parents):
        if candidate.is_symlink():
            raise ValueError(f"{label} must not traverse or target a symlink: {candidate}")
    return abs_raw


def _viewport_outcode(x: float, y: float) -> int:
    code = 0
    if x < 0.0:
        code |= 1
    elif x > 319.0:
        code |= 2
    if y < 0.0:
        code |= 4
    elif y > 199.0:
        code |= 8
    return code


def _clip_step(fx0: float, fy0: float, fx1: float, fy1: float, out: int) -> tuple[float, float]:
    dx = fx1 - fx0
    dy = fy1 - fy0
    if out & 8:
        nx = fx0 + dx * (199.0 - fy0) / dy if dy != 0.0 else fx0
        return nx, 199.0
    if out & 4:
        nx = fx0 + dx * (0.0 - fy0) / dy if dy != 0.0 else fx0
        return nx, 0.0
    if out & 2:
        ny = fy0 + dy * (319.0 - fx0) / dx if dx != 0.0 else fy0
        return 319.0, ny
    ny = fy0 + dy * (0.0 - fx0) / dx if dx != 0.0 else fy0
    return 0.0, ny


def _clip_line_viewport(x0: int, y0: int, x1: int, y1: int) -> tuple[int, int, int, int] | None:
    fx0, fy0, fx1, fy1 = float(x0), float(y0), float(x1), float(y1)
    out0 = _viewport_outcode(fx0, fy0)
    out1 = _viewport_outcode(fx1, fy1)
    for _ in range(8):
        if (out0 | out1) == 0:
            cx0 = max(0, min(319, int(round(fx0))))
            cy0 = max(0, min(199, int(round(fy0))))
            cx1 = max(0, min(319, int(round(fx1))))
            cy1 = max(0, min(199, int(round(fy1))))
            return cx0, cy0, cx1, cy1
        if (out0 & out1) != 0:
            return None
        if out0:
            fx0, fy0 = _clip_step(fx0, fy0, fx1, fy1, out0)
            out0 = _viewport_outcode(fx0, fy0)
        else:
            fx1, fy1 = _clip_step(fx0, fy0, fx1, fy1, out1)
            out1 = _viewport_outcode(fx1, fy1)
    return None


class VicIIFramebuffer:
    """Authentic Commodore 64 VIC-II 320x200 Hi-Res Bitmap + 40x25 Color Matrix."""

    def __init__(self, default_fg: int = 0, default_bg: int = 15) -> None:
        fg = _require_int_in_range(default_fg, 0, 15, label="default_fg") & 0x0F
        bg = _require_int_in_range(default_bg, 0, 15, label="default_bg") & 0x0F
        self.bitmap = bytearray(8000)
        self.screen = bytearray([(fg << 4) | bg] * 1000)

    def set_cell_color(self, col: int, row: int, fg: int, bg: int) -> None:
        if 0 <= col < 40 and 0 <= row < 25:
            self.screen[row * 40 + col] = ((fg & 0x0F) << 4) | (bg & 0x0F)

    def set_rect_color(self, c0: int, r0: int, c1: int, r1: int, fg: int, bg: int) -> None:
        if c0 > c1 or r0 > r1:
            return
        cc0, cc1 = max(0, c0), min(39, c1)
        cr0, cr1 = max(0, r0), min(24, r1)
        if cc0 > cc1 or cr0 > cr1:
            return
        for r in range(cr0, cr1 + 1):
            for c in range(cc0, cc1 + 1):
                self.set_cell_color(c, r, fg, bg)

    def plot(self, x: int, y: int, on: bool = True) -> None:
        if not (0 <= x < 320 and 0 <= y < 200):
            return
        idx = (y // 8) * 320 + (x // 8) * 8 + (y & 7)
        mask = 1 << (7 - (x & 7))
        if on:
            self.bitmap[idx] |= mask
        else:
            self.bitmap[idx] &= (~mask & 0xFF)

    def fill_rect(self, x0: int, y0: int, x1: int, y1: int, on: bool = True, dither: int = 0) -> None:
        if x0 > x1 or y0 > y1:
            return
        cx0, cx1 = max(0, x0), min(319, x1)
        cy0, cy1 = max(0, y0), min(199, y1)
        if cx0 > cx1 or cy0 > cy1:
            return
        for y in range(cy0, cy1 + 1):
            for x in range(cx0, cx1 + 1):
                if dither == 1:
                    bit = ((x + y) & 1) == 0
                elif dither == 2:
                    bit = ((x & 1) == 0) and ((y & 1) == 0)
                else:
                    bit = on
                self.plot(x, y, bit)

    def frame_rect(self, x0: int, y0: int, x1: int, y1: int, on: bool = True) -> None:
        if x0 > x1 or y0 > y1:
            return
        cx0, cx1 = max(0, x0), min(319, x1)
        cy0, cy1 = max(0, y0), min(199, y1)
        if cx0 > cx1 or cy0 > cy1:
            return
        for x in range(cx0, cx1 + 1):
            if 0 <= y0 < 200:
                self.plot(x, y0, on)
            if 0 <= y1 < 200:
                self.plot(x, y1, on)
        for y in range(cy0, cy1 + 1):
            if 0 <= x0 < 320:
                self.plot(x0, y, on)
            if 0 <= x1 < 320:
                self.plot(x1, y, on)

    def draw_line(self, x0: int, y0: int, x1: int, y1: int, on: bool = True) -> None:
        clipped = _clip_line_viewport(x0, y0, x1, y1)
        if clipped is None:
            return
        cx0, cy0, cx1, cy1 = clipped
        dx = abs(cx1 - cx0)
        dy = -abs(cy1 - cy0)
        sx = 1 if cx0 < cx1 else -1
        sy = 1 if cy0 < cy1 else -1
        err = dx + dy
        x, y = cx0, cy0
        for _ in range(640):
            self.plot(x, y, on)
            if x == cx1 and y == cy1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x += sx
            if e2 <= dx:
                err += dx
                y += sy

    def draw_hex(self, cx: int, cy: int, r: int, on: bool = True) -> None:
        pts = [
            (
                int(round(cx + r * math.cos(math.radians(60 * i)))),
                int(round(cy + r * math.sin(math.radians(60 * i)))),
            )
            for i in range(6)
        ]
        for i in range(6):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % 6]
            self.draw_line(x0, y0, x1, y1, on)

    def draw_text(self, x: int, y: int, text: str, on: bool = True) -> None:
        cx = x
        for ch in text.upper():
            glyph = FONT_5X7.get(ch, FONT_5X7[" "])
            for ry, row in enumerate(glyph):
                for rx, bit in enumerate(row):
                    if bit == "1":
                        self.plot(cx + rx, y + ry, on)
            cx += 6

    def to_png(self, path: Path, scale: int = 3) -> bool:
        """Render pixel-exact Colodore PNG when Pillow is installed; returns True if written."""
        scale_val = _require_int_in_range(scale, 1, 16, label="scale")
        safe_path = _validate_safe_path(path, label="VIC-II PNG path")
        if len(self.bitmap) != 8000 or len(self.screen) != 1000:
            raise ValueError("VicIIFramebuffer buffers must be 8000 bitmap bytes and 1000 screen bytes")
        try:
            from PIL import Image
        except ImportError:
            return False
        img = Image.new("RGB", (320, 200))
        px = img.load()
        if px is None:
            raise RuntimeError("Pillow Image.load() returned None")
        for y in range(200):
            row = y // 8
            fine = y & 7
            for x in range(320):
                col = x // 8
                byte = self.bitmap[row * 320 + col * 8 + fine]
                bit = (byte >> (7 - (x & 7))) & 1
                attr = self.screen[row * 40 + col]
                c_idx = (attr >> 4) & 0x0F if bit else (attr & 0x0F)
                px[x, y] = C64_PALETTE[c_idx]
        safe_path.parent.mkdir(parents=True, exist_ok=True)
        img.resize((320 * scale_val, 200 * scale_val), Image.Resampling.NEAREST).save(safe_path)
        return True


def build_zoe_geos_gem_screen() -> tuple[VicIIFramebuffer, bytes]:
    """Compose authentic GEOS+GEM hybrid desktop on 320x200 VIC-II + GEOS GraphicsString opcodes."""
    fb = VicIIFramebuffer(default_fg=11, default_bg=15)

    fb.fill_rect(0, 16, 319, 199, dither=2)
    fb.set_rect_color(0, 2, 39, 24, fg=12, bg=15)

    # Top GEM + GEOS Pull-Down Menu Bar
    fb.fill_rect(0, 0, 319, 15, on=False)
    fb.set_rect_color(0, 0, 39, 1, fg=0, bg=1)
    fb.draw_line(0, 15, 319, 15, on=True)
    fb.draw_text(6, 4, "GEOS", on=True)
    fb.draw_text(38, 4, "DESK  FILE  SUITES  CRYPTO  SID", on=True)
    fb.draw_text(254, 4, "C64+GEMZ", on=True)

    # Main Window drop shadow & chrome (8x8 VIC-II color-cell aligned)
    fb.fill_rect(16, 176, 227, 179, on=True)
    fb.fill_rect(224, 30, 227, 179, on=True)
    fb.set_rect_color(2, 22, 28, 22, fg=0, bg=15)
    fb.set_rect_color(28, 3, 28, 22, fg=0, bg=15)

    fb.fill_rect(8, 24, 223, 175, on=False)
    fb.set_rect_color(1, 3, 27, 21, fg=0, bg=1)
    fb.frame_rect(8, 24, 223, 175, on=True)

    fb.fill_rect(9, 25, 222, 39, on=True)
    fb.set_rect_color(1, 3, 27, 4, fg=6, bg=1)
    fb.draw_text(22, 28, "ZOE GEOS+GEM V1.0 [6510/VDI]", on=False)
    fb.fill_rect(11, 27, 17, 36, on=False)
    fb.frame_rect(11, 27, 17, 36, on=True)

    fb.draw_line(8, 53, 223, 53, on=True)
    fb.draw_text(16, 43, "64KB RAM | 6 SUITES | SID 6581", on=True)

    sisters = [
        ("ZOE", 0, 0), ("GEM", 0, -1), ("TOS", 1, -1),
        ("MON", 2, -1), ("TET", 1, 0), ("ELI", 0, 1),
        ("SAG", -1, 1), ("FLO", -2, 1), ("LUM", -1, 0),
    ]
    r_hex, cx0, cy0 = 14, 116, 106
    for name, q, r in sisters:
        px = int(round(cx0 + r_hex * 1.55 * q))
        py = int(round(cy0 + r_hex * 1.75 * (r + q * 0.5)))
        fb.draw_hex(px, py, r_hex, on=True)
        if name == "ZOE":
            fb.draw_hex(px, py, r_hex - 1, on=True)
        fb.draw_text(px - 8, py - 3, name, on=True)

    fb.draw_line(8, 159, 223, 159, on=True)
    fb.draw_text(16, 164, "A_TAU OK | EXT:0 | SENTIENCE:0", on=True)

    icons = [
        ("CRYPTO.APP", 24, 2),
        ("CIPHER.APP", 64, 6),
        ("BOUNDS.SYS", 104, 4),
        ("LUME.SID", 144, 5),
    ]
    for label, y0, col_idx in icons:
        fb.fill_rect(248, y0, 303, y0 + 23, on=False)
        fb.set_rect_color(31, y0 // 8, 37, (y0 + 23) // 8, fg=col_idx, bg=1)
        fb.frame_rect(248, y0, 303, y0 + 23, on=True)
        fb.draw_hex(275, y0 + 11, 8, on=True)
        ly = y0 + 24
        fb.fill_rect(240, ly, 311, ly + 7, on=False)
        fb.set_rect_color(30, ly // 8, 38, ly // 8, fg=0, bg=1)
        fb.draw_text(246, ly + 1, label, on=True)

    fb.fill_rect(0, 184, 319, 199, on=False)
    fb.set_rect_color(0, 23, 39, 24, fg=1, bg=6)
    fb.draw_line(0, 184, 319, 184, on=True)
    fb.draw_text(8, 189, "SPOTLIGHT: TYPE GOAL | 1541 D64 READY", on=True)

    gs = bytearray()
    gs += bytes([0x05, 0x02])
    gs += bytes([0x01]) + struct.pack("<HB", 0, 16)
    gs += bytes([0x03]) + struct.pack("<HB", 319, 199)
    gs += bytes([0x05, 0x00])
    gs += bytes([0x01]) + struct.pack("<HB", 12, 24)
    gs += bytes([0x03]) + struct.pack("<HB", 218, 174)
    gs += bytes([0x07]) + struct.pack("<HB", 12, 24)
    gs += bytes([0x06]) + struct.pack("<HB", 22, 34) + b"ZOE GEOS+GEM V1.0" + bytes([0x00])
    gs += bytes([0x00])
    return fb, bytes(gs)


def build_geos_icon_24x21() -> bytes:
    """Build authentic 24x21 pixel (63 bytes = 3 bytes/row x 21 rows) GEOS desktop icon."""
    out = bytearray(63)
    for y in range(21):
        row_bits = 0
        for x in range(24):
            on = x in (0, 23) or y in (0, 20)
            dx, dy = abs(x - 11.5), abs(y - 10.0)
            if abs(max(dx * 0.866 + dy * 0.5, dy) - 6.2) < 0.9:
                on = True
            if dx < 2.0 and dy < 2.0:
                on = True
            if on:
                row_bits |= 1 << (23 - x)
        out[y * 3 + 0] = (row_bits >> 16) & 0xFF
        out[y * 3 + 1] = (row_bits >> 8) & 0xFF
        out[y * 3 + 2] = row_bits & 0xFF
    return bytes(out)


def _emit_6502_memcpy(asm: bytearray, src: int, dst: int, pages: int) -> None:
    asm.extend([
        0xA9, src & 0xFF, 0x85, 0xFB,
        0xA9, src >> 8, 0x85, 0xFC,
        0xA9, dst & 0xFF, 0x85, 0xFD,
        0xA9, dst >> 8, 0x85, 0xFE,
        0xA2, pages,
        0xA0, 0x00,
        0xB1, 0xFB,
        0x91, 0xFD,
        0xC8,
        0xD0, 0xF9,
        0xE6, 0xFC,
        0xE6, 0xFE,
        0xCA,
        0xD0, 0xF2,
    ])


def build_real_c64_prg(fb: VicIIFramebuffer) -> bytes:
    """Assemble MOS 6510 C64 .PRG (load $0801, 10 SYS 2061, VIC-II bitmap + SID chord)."""
    if not isinstance(fb, VicIIFramebuffer):
        raise ValueError("fb must be a VicIIFramebuffer instance")
    if not isinstance(fb.screen, (bytes, bytearray)) or not isinstance(fb.bitmap, (bytes, bytearray)):
        raise ValueError("fb.screen and fb.bitmap must be bytes or bytearray")
    if len(fb.screen) != 1000 or len(fb.bitmap) != 8000:
        raise ValueError(f"fb buffers must be 1000 screen bytes and 8000 bitmap bytes, got {len(fb.screen)}/{len(fb.bitmap)}")

    code = bytearray(_BASIC_STUB_BYTES)
    asm = bytearray([0x78])  # SEI
    _emit_6502_memcpy(asm, 0x4000, 0x0400, 4)
    _emit_6502_memcpy(asm, 0x4400, 0x2000, 32)
    asm.extend([
        0xA9, 0x3B, 0x8D, 0x11, 0xD0,
        0xA9, 0x18, 0x8D, 0x18, 0xD0,
        0xA9, 0x06, 0x8D, 0x20, 0xD0,
        0xA9, 0x0F, 0x8D, 0x21, 0xD0,
    ])
    sid_writes = [
        (0xD418, 0x0F),
        (0xD400, 0x25), (0xD401, 0x11), (0xD405, 0x39), (0xD406, 0xA8), (0xD404, 0x11),
        (0xD407, 0x9A), (0xD408, 0x15), (0xD40C, 0x49), (0xD40D, 0xA8), (0xD40B, 0x11),
        (0xD40E, 0x5E), (0xD40F, 0x20), (0xD413, 0x59), (0xD414, 0xA8), (0xD412, 0x11),
    ]
    for addr, val in sid_writes:
        asm.extend([0xA9, val, 0x8D, addr & 0xFF, addr >> 8])

    loop_pc = 0x080D + len(asm) + 1
    asm.extend([0x58, 0x4C, loop_pc & 0xFF, loop_pc >> 8])  # CLI; JMP loop_pc
    code += asm
    pad_to_screen = (0x4000 - 0x0801) - len(code)
    if pad_to_screen < 0:
        raise ValueError(f"6502 code section overflows $4000 screen base by {-pad_to_screen} bytes")
    code += bytes(pad_to_screen)
    code += fb.screen + bytes(24)
    code += fb.bitmap + bytes(192)
    return bytes([0x01, 0x08]) + bytes(code)


def build_geos_cvt(icon_63: bytes, gstring: bytes) -> bytes:
    """Build authentic GEOS Convert V1.0 (.CVT) file with 254-byte Info Block + VLIR index."""
    if not isinstance(icon_63, (bytes, bytearray)) or len(icon_63) != 63:
        raise ValueError("icon_63 must be bytes or bytearray of exact length 63")
    if not isinstance(gstring, (bytes, bytearray)) or not (1 <= len(gstring) <= 253):
        raise ValueError("gstring must be bytes or bytearray of length 1..253")

    hdr = bytearray(254)
    dir_entry = bytearray(30)
    dir_entry[0] = 0x83
    dir_entry[3:19] = b"ZOE-GEOS+GEM".ljust(16, bytes([0xA0]))
    dir_entry[21] = 0x01
    dir_entry[22] = 0x06
    hdr[0:30] = dir_entry
    sig = b"PRG formatted GEOS file V1.0"
    hdr[30 : 30 + len(sig)] = sig

    info = bytearray(254)
    info[0:3] = bytes([0x03, 0x15, 0xBF])
    info[3:66] = icon_63
    info[66] = 0x83
    info[67] = 0x06
    info[68] = 0x01
    struct.pack_into("<HHH", info, 69, 0x0400, 0x0400 + len(gstring), 0x0400)
    info[75:95] = b"Zoe-GEOS+GEM V1.0   "[:20]
    info[95] = 0x00
    info[96:116] = b"Nicholas Kloster    "[:20]
    note = b"Zoe-GEM OS + C64 GEOS 2.0 Hybrid VLIR App (6 Suites, 9 Sisters, Offline $0.00)"
    if len(note) > 96:
        raise ValueError("GEOS Info Block note exceeds 96-byte slot")
    info[158 : 158 + len(note)] = note

    vlir = bytearray(254)
    vlir[0] = 1
    vlir[1] = len(gstring) + 1
    for i in range(2, 254, 2):
        vlir[i] = 0x00
        vlir[i + 1] = 0xFF

    rec0 = bytearray(254)
    rec0[: len(gstring)] = gstring
    return bytes(hdr + info + vlir + rec0)


def _d64_sector_offset(track: int, sector: int) -> int:
    return (_D64_TRACK_OFFSET[track] + sector) * 256


def _d64_alloc_sector(bam: bytearray, track: int, sector: int) -> None:
    off = 4 + (track - 1) * 4
    byte_idx = off + 1 + (sector // 8)
    bit = 1 << (sector & 7)
    if bam[byte_idx] & bit:
        bam[byte_idx] &= (~bit & 0xFF)
        bam[off] -= 1


def _validate_d64_files(files: list[tuple[str, int, bytes]]) -> None:
    if not isinstance(files, (list, tuple)):
        raise ValueError("files must be a list or tuple of (fname, ftype, payload)")
    if len(files) > 8:
        raise ValueError(f"D64 single-sector Track 18 directory supports at most 8 files, got {len(files)}")
    total_sectors = 0
    for idx, entry in enumerate(files):
        if not isinstance(entry, (list, tuple)) or len(entry) != 3:
            raise ValueError(f"files[{idx}] must be a 3-tuple (fname, ftype, payload)")
        fname, ftype, payload = entry
        if not isinstance(fname, str) or not (1 <= len(fname) <= 16) or chr(0) in fname:
            raise ValueError(f"files[{idx}] fname must be 1..16 chars without NUL")
        try:
            fname.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError(f"files[{idx}] fname must be pure ASCII: {fname!r}") from exc
        _require_int_in_range(ftype, 0, 255, label=f"files[{idx}].ftype")
        if not isinstance(payload, (bytes, bytearray)) or len(payload) == 0:
            raise ValueError(f"files[{idx}] payload must be non-empty bytes or bytearray")
        total_sectors += (len(payload) + 253) // 254
    if total_sectors > _D64_DATA_SECTOR_CAPACITY:
        raise ValueError(f"D64 data payload requires {total_sectors} sectors, exceeding 664-sector capacity")


def build_d64_image(files: list[tuple[str, int, bytes]]) -> bytes:
    """Build spec-compliant 174,848-byte (683-sector, 35-track) Commodore 1541 .D64 image."""
    _validate_d64_files(files)
    disk = bytearray(_D64_IMAGE_BYTES)
    bam = bytearray(256)
    bam[0], bam[1], bam[2] = 18, 1, 0x41
    for t in range(1, 36):
        n = _D64_SECTORS_PER_TRACK[t]
        free_bits = (1 << n) - 1
        off = 4 + (t - 1) * 4
        bam[off] = n
        bam[off + 1] = free_bits & 0xFF
        bam[off + 2] = (free_bits >> 8) & 0xFF
        bam[off + 3] = (free_bits >> 16) & 0xFF

    _d64_alloc_sector(bam, 18, 0)
    _d64_alloc_sector(bam, 18, 1)

    pad_a0 = bytes([0xA0])
    bam[0x90:0xA0] = b"ZOE GEOS+GEM 64 ".ljust(16, pad_a0)
    bam[0xA0:0xA2] = pad_a0 * 2
    bam[0xA2:0xA4] = b"ZG"
    bam[0xA4] = 0xA0
    bam[0xA5:0xA7] = b"2A"
    bam[0xA7:0xAB] = pad_a0 * 4
    geos_sig = b"GEOS format V1.0"
    bam[0xAD : 0xAD + len(geos_sig)] = geos_sig

    free_list: list[tuple[int, int]] = [
        (t, s)
        for t in list(range(1, 18)) + list(range(19, 36))
        for s in range(_D64_SECTORS_PER_TRACK[t])
    ]
    cursor = 0
    dir_sec = bytearray(256)
    dir_sec[0], dir_sec[1] = 0x00, 0xFF

    for idx, (fname, ftype, payload) in enumerate(files):
        chunks = [payload[i : i + 254] for i in range(0, len(payload), 254)]
        chain = free_list[cursor : cursor + len(chunks)]
        cursor += len(chunks)
        for ci, ((t, s), chunk) in enumerate(zip(chain, chunks)):
            _d64_alloc_sector(bam, t, s)
            so = _d64_sector_offset(t, s)
            if ci + 1 < len(chain):
                disk[so], disk[so + 1] = chain[ci + 1]
            else:
                disk[so], disk[so + 1] = 0x00, len(chunk) + 1
            disk[so + 2 : so + 2 + len(chunk)] = chunk

        eo = idx * 32 + 2
        dir_sec[eo + 0] = ftype
        dir_sec[eo + 1] = chain[0][0]
        dir_sec[eo + 2] = chain[0][1]
        dir_sec[eo + 3 : eo + 19] = fname.encode("ascii").ljust(16, pad_a0)[:16]
        struct.pack_into("<H", dir_sec, eo + 28, len(chain))

    disk[_d64_sector_offset(18, 0) : _d64_sector_offset(18, 0) + 256] = bam
    disk[_d64_sector_offset(18, 1) : _d64_sector_offset(18, 1) + 256] = dir_sec
    return bytes(disk)


def _verify_d64_bam(d64_bytes: bytes | bytearray) -> tuple[str, str, str, str, dict[int, int], int]:
    bam_off = _d64_sector_offset(18, 0)
    bam = d64_bytes[bam_off : bam_off + 256]
    if bam[0] != 18 or bam[1] != 1 or bam[2] != 0x41:
        raise ValueError(f"Invalid D64 BAM header at T18S0: {bam[0:3]!r}")
    bam_bitmaps: dict[int, int] = {}
    total_free = 0
    for t in range(1, 36):
        n_sec = _D64_SECTORS_PER_TRACK[t]
        off = 4 + (t - 1) * 4
        free_cnt = bam[off]
        bitmap = bam[off + 1] | (bam[off + 2] << 8) | (bam[off + 3] << 16)
        if free_cnt > n_sec:
            raise ValueError(f"D64 BAM track {t} free count {free_cnt} exceeds {n_sec} sectors")
        if (bitmap >> n_sec) != 0:
            raise ValueError(f"D64 BAM track {t} has non-zero unused high bits: 0x{bitmap:06X}")
        if bitmap.bit_count() != free_cnt:
            raise ValueError(f"D64 BAM track {t} free count {free_cnt} != bitmap popcount {bitmap.bit_count()}")
        bam_bitmaps[t] = bitmap
        total_free += free_cnt

    if bam[0xA0:0xA2] != bytes([0xA0, 0xA0]) or bam[0xA4] != 0xA0 or bam[0xA7:0xAB] != bytes([0xA0] * 4):
        raise ValueError("Invalid D64 BAM shifted-space padding bytes around disk ID/DOS type")
    if bytes(bam[0xA5:0xA7]) != b"2A":
        raise ValueError(f"Invalid D64 DOS type: {bytes(bam[0xA5:0xA7])!r}")
    if bytes(bam[0xAD:0xBD]) != b"GEOS format V1.0":
        raise ValueError("Missing 'GEOS format V1.0' signature in D64 BAM")
    try:
        disk_name = bytes(bam[0x90:0xA0]).rstrip(bytes([0xA0])).decode("ascii", errors="strict")
        disk_id = bytes(bam[0xA2:0xA4]).decode("ascii", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("Non-ASCII D64 disk name or disk ID") from exc
    return disk_name, disk_id, "2A", "GEOS format V1.0", bam_bitmaps, total_free


def _walk_d64_directory(d64_bytes: bytes | bytearray) -> tuple[list[dict[str, Any]], set[tuple[int, int]]]:
    entries: list[dict[str, Any]] = []
    seen_names: set[str] = set()
    dir_sectors: set[tuple[int, int]] = set()
    t, s = 18, 1
    while True:
        if t != 18 or not (1 <= s < _D64_SECTORS_PER_TRACK[18]):
            raise ValueError(f"D64 directory link out of bounds: ({t}, {s})")
        if (t, s) in dir_sectors:
            raise ValueError(f"D64 directory cycle detected at ({t}, {s})")
        dir_sectors.add((t, s))
        off = _d64_sector_offset(t, s)
        sec = d64_bytes[off : off + 256]
        for slot in range(8):
            eo = slot * 32 + 2
            ftype = sec[eo]
            if ftype == 0x00:
                continue
            if (ftype & 0x80) == 0 or (ftype & 0x0F) not in (1, 2, 3, 4):
                raise ValueError(f"Invalid or unclosed D64 file type 0x{ftype:02X} in slot {slot}")
            try:
                fname = bytes(sec[eo + 3 : eo + 19]).rstrip(bytes([0xA0])).decode("ascii", errors="strict")
            except UnicodeDecodeError as exc:
                raise ValueError(f"Non-ASCII D64 directory filename in slot {slot}") from exc
            if not fname or fname in seen_names:
                raise ValueError(f"Invalid or duplicate D64 filename: {fname!r}")
            seen_names.add(fname)
            declared_sectors = struct.unpack_from("<H", sec, eo + 28)[0]
            if declared_sectors < 1:
                raise ValueError(f"D64 entry {fname!r} has declared_sectors < 1")
            entries.append({
                "file_type": ftype,
                "start_track": sec[eo + 1],
                "start_sector": sec[eo + 2],
                "fname": fname,
                "declared_sectors": declared_sectors,
            })
        nt, ns = sec[0], sec[1]
        if nt == 0:
            if ns != 0xFF:
                raise ValueError(f"D64 terminal directory sector has invalid byte count 0x{ns:02X}")
            break
        t, s = nt, ns
    return entries, dir_sectors


def _read_d64_chain(
    d64_bytes: bytes | bytearray,
    entry: dict[str, Any],
    allocated_set: set[tuple[int, int]],
) -> tuple[bytes, list[tuple[int, int]]]:
    chain: list[tuple[int, int]] = []
    payload = bytearray()
    t, s = int(entry["start_track"]), int(entry["start_sector"])
    while True:
        if not (1 <= t <= 35) or t == 18 or not (0 <= s < _D64_SECTORS_PER_TRACK[t]):
            raise ValueError(f"D64 chain sector out of bounds for {entry['fname']!r}: ({t}, {s})")
        if (t, s) in allocated_set:
            raise ValueError(f"D64 sector cycle or cross-link at ({t}, {s}) for {entry['fname']!r}")
        allocated_set.add((t, s))
        chain.append((t, s))
        off = _d64_sector_offset(t, s)
        sec = d64_bytes[off : off + 256]
        nt, ns = sec[0], sec[1]
        if nt == 0:
            if not (2 <= ns <= 255):
                raise ValueError(f"Invalid D64 last-sector byte pointer {ns} in {entry['fname']!r}")
            payload.extend(sec[2 : ns + 1])
            break
        payload.extend(sec[2:256])
        t, s = nt, ns
    if len(chain) != entry["declared_sectors"]:
        raise ValueError(
            f"D64 entry {entry['fname']!r} sector count mismatch: "
            f"chain={len(chain)} != declared={entry['declared_sectors']}"
        )
    if len(payload) == 0:
        raise ValueError(f"D64 entry {entry['fname']!r} has empty payload")
    return bytes(payload), chain


def _reconcile_d64_bam(bam_bitmaps: dict[int, int], allocated_set: set[tuple[int, int]]) -> None:
    for t in range(1, 36):
        n_sec = _D64_SECTORS_PER_TRACK[t]
        bitmap = bam_bitmaps[t]
        for s in range(n_sec):
            is_free = bool((bitmap >> s) & 1)
            is_alloc = (t, s) in allocated_set
            if is_free == is_alloc:
                raise ValueError(f"D64 BAM vs chain mismatch at track {t} sector {s}: bam_free={is_free}, allocated={is_alloc}")


def verify_d64_image(
    d64_bytes: bytes,
    *,
    require_zoe_entries: bool = True,
    include_payloads: bool = False,
) -> dict[str, Any]:
    """Parse and verify a 174,848-byte 35-track 1541 .D64 image (BAM, T18 dir, 254B chains)."""
    if not isinstance(d64_bytes, (bytes, bytearray)):
        raise ValueError("d64_bytes must be bytes or bytearray")
    if len(d64_bytes) != _D64_IMAGE_BYTES:
        raise ValueError(f"Invalid D64 size: expected {_D64_IMAGE_BYTES}, got {len(d64_bytes)}")

    disk_name, disk_id, dos_type, geos_sig, bam_bitmaps, total_free = _verify_d64_bam(d64_bytes)
    entries, dir_sectors = _walk_d64_directory(d64_bytes)
    allocated_set: set[tuple[int, int]] = {(18, 0), *dir_sectors}
    files_out: dict[str, dict[str, Any]] = {}

    for entry in entries:
        payload, chain = _read_d64_chain(d64_bytes, entry, allocated_set)
        finfo: dict[str, Any] = {
            "file_type": entry["file_type"],
            "sectors": len(chain),
            "bytes": len(payload),
            "sha256": hashlib.sha256(payload).hexdigest(),
            "chain": [list(pair) for pair in chain],
        }
        if include_payloads:
            finfo["payload"] = payload
        files_out[entry["fname"]] = finfo

    _reconcile_d64_bam(bam_bitmaps, allocated_set)
    if require_zoe_entries:
        if "ZOE-GEM" not in files_out or files_out["ZOE-GEM"]["file_type"] != 0x82:
            raise ValueError("D64 missing closed PRG entry 'ZOE-GEM' (0x82)")
        if "ZOE.CVT" not in files_out or files_out["ZOE.CVT"]["file_type"] != 0x83:
            raise ValueError("D64 missing closed USR entry 'ZOE.CVT' (0x83)")

    return {
        "contract": CONTRACT,
        "ok": True,
        "d64_bytes": len(d64_bytes),
        "disk_name": disk_name,
        "disk_id": disk_id,
        "dos_type": dos_type,
        "geos_signature": geos_sig,
        "bam_free_sectors": total_free,
        "allocated_sectors": len(allocated_set),
        "file_count": len(files_out),
        "files": files_out,
    }


def _verify_cvt_blk0(blk0: bytes) -> str:
    if blk0[0] != 0x83 or blk0[21] != 0x01 or blk0[22] != 0x06:
        raise ValueError("Invalid CVT Block 0 directory entry flags (expected 0x83, VLIR 0x01, APP 0x06)")
    try:
        dir_name = bytes(blk0[3:19]).rstrip(bytes([0xA0])).decode("ascii", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("Non-ASCII CVT directory name") from exc
    if dir_name != "ZOE-GEOS+GEM":
        raise ValueError(f"Unexpected CVT directory name: {dir_name!r}")
    if bytes(blk0[30:58]) != b"PRG formatted GEOS file V1.0":
        raise ValueError("Invalid CVT format signature in Block 0")
    return dir_name


def _verify_cvt_blk1(blk1: bytes) -> dict[str, Any]:
    if bytes(blk1[0:3]) != bytes([0x03, 0x15, 0xBF]):
        raise ValueError(f"Invalid GEOS Info Block icon header: {bytes(blk1[0:3])!r}")
    icon_63 = bytes(blk1[3:66])
    icon_set_pixels = sum(b.bit_count() for b in icon_63)
    if not (0 < icon_set_pixels < 24 * 21):
        raise ValueError(f"Invalid GEOS 24x21 icon pixel count: {icon_set_pixels}")
    if (blk1[66], blk1[67], blk1[68]) != (0x83, 0x06, 0x01):
        raise ValueError("Invalid GEOS Info Block file/GEOS/VLIR type bytes")
    load_addr, end_addr, init_addr = struct.unpack_from("<HHH", blk1, 69)
    if load_addr != 0x0400 or init_addr != 0x0400 or end_addr <= load_addr:
        raise ValueError(f"Invalid GEOS Info Block addresses: load=${load_addr:04X} end=${end_addr:04X} init=${init_addr:04X}")
    if blk1[95] != 0x00:
        raise ValueError("Missing NUL byte at GEOS Info Block offset 95")
    try:
        class_name = bytes(blk1[75:95]).decode("ascii", errors="strict").rstrip()
        author = bytes(blk1[96:116]).decode("ascii", errors="strict").rstrip()
        note = bytes(blk1[158:254]).split(bytes([0x00]), 1)[0].decode("ascii", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError("Non-ASCII GEOS Info Block metadata") from exc
    if not class_name or not author or not note:
        raise ValueError("Empty class_name, author, or note in GEOS Info Block")
    return {
        "icon_sha256": hashlib.sha256(icon_63).hexdigest(),
        "icon_set_pixels": icon_set_pixels,
        "load_addr": load_addr,
        "end_addr": end_addr,
        "init_addr": init_addr,
        "class_name": class_name,
        "author": author,
        "note": note,
    }


def _verify_cvt_header_and_info(blk0: bytes, blk1: bytes) -> dict[str, Any]:
    dir_name = _verify_cvt_blk0(blk0)
    info = _verify_cvt_blk1(blk1)
    return {"dir_name": dir_name, **info}


def _verify_cvt_vlir(blk2: bytes, expected_len: int) -> int:
    rec0_sectors, rec0_last_byte = blk2[0], blk2[1]
    if rec0_sectors != 1 or not (2 <= rec0_last_byte <= 255):
        raise ValueError(f"Invalid CVT VLIR record 0 pointer: ({rec0_sectors}, {rec0_last_byte})")
    gstring_len = rec0_last_byte - 1
    if gstring_len != expected_len or gstring_len > 254:
        raise ValueError(f"CVT VLIR gstring length {gstring_len} != Info Block span {expected_len}")
    for i in range(2, 254, 2):
        if blk2[i] != 0x00 or blk2[i + 1] != 0xFF:
            raise ValueError(f"Invalid CVT unused VLIR slot at offset {i}")
    return gstring_len


def _parse_gs_xy_op(stream: bytes, pos: int, op: int, name: str) -> tuple[dict[str, Any], int]:
    if pos + 4 > len(stream):
        raise ValueError(f"Truncated GraphicsString {name} (0x{op:02X}) at offset {pos}")
    x, y = struct.unpack_from("<HB", stream, pos + 1)
    if not (0 <= x < 320 and 0 <= y < 200):
        raise ValueError(f"Out-of-bounds GraphicsString {name} coords ({x}, {y})")
    return {"op": op, "name": name, "x": x, "y": y}, pos + 4


def _parse_gs_putstring(stream: bytes, pos: int) -> tuple[dict[str, Any], int, str]:
    if pos + 5 > len(stream):
        raise ValueError(f"Truncated GraphicsString ESC_PUTSTRING (0x06) at offset {pos}")
    x, y = struct.unpack_from("<HB", stream, pos + 1)
    if not (0 <= x < 320 and 0 <= y < 200):
        raise ValueError(f"Out-of-bounds GraphicsString ESC_PUTSTRING coords ({x}, {y})")
    nul = stream.find(0, pos + 4)
    if nul == -1:
        raise ValueError("Unterminated GraphicsString ESC_PUTSTRING text")
    raw_text = stream[pos + 4 : nul]
    if not raw_text or any(b < 32 or b >= 127 for b in raw_text):
        raise ValueError("GraphicsString ESC_PUTSTRING must be non-empty printable ASCII")
    text = raw_text.decode("ascii", errors="strict")
    return {"op": 0x06, "name": "ESC_PUTSTRING", "x": x, "y": y, "text": text}, nul + 1, text


def _verify_geos_graphics_string(stream: bytes) -> tuple[list[dict[str, Any]], list[str]]:
    xy_ops = {0x01: "MOVEPENTO", 0x03: "RECTANGLETO", 0x07: "FRAME_RECTO"}
    opcodes: list[dict[str, Any]] = []
    texts: list[str] = []
    pos = 0
    ended = False
    while pos < len(stream):
        op = stream[pos]
        if op == 0x00:
            opcodes.append({"op": 0x00, "name": "END"})
            pos += 1
            ended = True
            break
        if op == 0x05:
            if pos + 2 > len(stream) or stream[pos + 1] > 31:
                raise ValueError(f"Invalid GraphicsString NEWPATTERN at offset {pos}")
            opcodes.append({"op": 0x05, "name": "NEWPATTERN", "pattern": stream[pos + 1]})
            pos += 2
        elif op in xy_ops:
            entry, pos = _parse_gs_xy_op(stream, pos, op, xy_ops[op])
            opcodes.append(entry)
        elif op == 0x06:
            entry, pos, text = _parse_gs_putstring(stream, pos)
            opcodes.append(entry)
            texts.append(text)
        else:
            raise ValueError(f"Unknown GEOS GraphicsString opcode 0x{op:02X} at offset {pos}")
    if not ended or pos != len(stream) or len(opcodes) < 2:
        raise ValueError("Incomplete or trailing-garbage GEOS GraphicsString stream")
    return opcodes, texts


def verify_geos_cvt(cvt_bytes: bytes) -> dict[str, Any]:
    """Parse and verify a GEOS Convert V1.0 (.CVT) container and $C136 GraphicsString."""
    if not isinstance(cvt_bytes, (bytes, bytearray)):
        raise ValueError("cvt_bytes must be bytes or bytearray")
    if len(cvt_bytes) != 1016:
        raise ValueError(f"Invalid CVT byte length {len(cvt_bytes)} (expected exact 4-block 1016 bytes)")

    blk0 = cvt_bytes[0:254]
    blk1 = cvt_bytes[254:508]
    blk2 = cvt_bytes[508:762]
    blk3 = cvt_bytes[762:1016]

    info = _verify_cvt_header_and_info(blk0, blk1)
    gstring_len = _verify_cvt_vlir(blk2, info["end_addr"] - info["load_addr"])
    opcodes, texts = _verify_geos_graphics_string(bytes(blk3[:gstring_len]))
    return {
        "contract": CONTRACT,
        "ok": True,
        "cvt_bytes": len(cvt_bytes),
        "blocks": len(cvt_bytes) // 254,
        "magic": "PRG formatted GEOS file V1.0",
        "icon_bytes": 63,
        "gstring_bytes": gstring_len,
        "graphics_opcodes": opcodes,
        "texts": texts,
        **info,
    }


def _is_6502_write_allowed(addr: int) -> bool:
    if 0x00FB <= addr <= 0x00FE:
        return True
    if 0x0400 <= addr <= 0x07FF:
        return True
    if 0x2000 <= addr <= 0x3FFF:
        return True
    if addr in (0xD011, 0xD018, 0xD020, 0xD021):
        return True
    return 0xD400 <= addr <= 0xD418


_OP_LENGTHS: dict[int, int] = {
    0x78: 1,  # SEI
    0x58: 1,  # CLI
    0xC8: 1,  # INY
    0xCA: 1,  # DEX
    0xA9: 2,  # LDA #imm
    0xA2: 2,  # LDX #imm
    0xA0: 2,  # LDY #imm
    0x85: 2,  # STA zp
    0xB1: 2,  # LDA (zp),Y
    0x91: 2,  # STA (zp),Y
    0xE6: 2,  # INC zp
    0xD0: 2,  # BNE rel
    0x8D: 3,  # STA abs
    0x4C: 3,  # JMP abs
}


class _Mos6502SubsetVM:
    """Deterministic 14-opcode / 6-mode MOS 6502 subset VM with strict write allowlist."""

    def __init__(self, prg_bytes: bytes | bytearray) -> None:
        self.mem = bytearray(65536)
        payload_len = len(prg_bytes) - 2
        if payload_len < 0 or 0x0801 + payload_len > 65536:
            raise ValueError(f"C64 PRG payload overflows 64KB RAM (end=${0x0801 + payload_len:05X})")
        self.mem[0x0801 : 0x0801 + payload_len] = prg_bytes[2:]
        self.prg_end = 0x0801 + payload_len
        self.code_limit = min(0x4000, self.prg_end)
        self.pc = 0x080D
        self.a = 0
        self.x = 0
        self.y = 0
        self.n = 0
        self.z = 0
        self.i = 0
        self.steps = 0
        self.halted_idle = False
        self.written: set[int] = set()
        self.opcodes_used: set[int] = set()

    def _set_nz(self, val: int) -> int:
        v = val & 0xFF
        self.n = (v >> 7) & 1
        self.z = 1 if v == 0 else 0
        return v

    def _checked_write(self, addr: int, val: int) -> None:
        if not _is_6502_write_allowed(addr):
            raise ValueError(f"6502 trap: unpermitted write at ${addr:04X} (pc=${self.pc:04X})")
        self.mem[addr] = val & 0xFF
        self.written.add(addr)

    def _indir_y_addr(self, zp: int) -> int:
        if zp == 0xFF:
            raise ValueError(f"6502 trap: zero-page indirect pointer wrap at $FF (pc=${self.pc:04X})")
        base = self.mem[zp] | (self.mem[zp + 1] << 8)
        return (base + self.y) & 0xFFFF

    def _op_sei(self) -> None:
        self.i = 1
        self.pc += 1

    def _op_cli(self) -> None:
        self.i = 0
        self.pc += 1

    def _op_lda_imm(self) -> None:
        self.a = self._set_nz(self.mem[self.pc + 1])
        self.pc += 2

    def _op_ldx_imm(self) -> None:
        self.x = self._set_nz(self.mem[self.pc + 1])
        self.pc += 2

    def _op_ldy_imm(self) -> None:
        self.y = self._set_nz(self.mem[self.pc + 1])
        self.pc += 2

    def _op_sta_zp(self) -> None:
        self._checked_write(self.mem[self.pc + 1], self.a)
        self.pc += 2

    def _op_sta_abs(self) -> None:
        addr = self.mem[self.pc + 1] | (self.mem[self.pc + 2] << 8)
        self._checked_write(addr, self.a)
        self.pc += 3

    def _op_lda_indy(self) -> None:
        addr = self._indir_y_addr(self.mem[self.pc + 1])
        if not (0x0801 <= addr < self.prg_end):
            raise ValueError(f"6502 trap: LDA (zp),Y out-of-bounds read at ${addr:04X}")
        self.a = self._set_nz(self.mem[addr])
        self.pc += 2

    def _op_sta_indy(self) -> None:
        addr = self._indir_y_addr(self.mem[self.pc + 1])
        self._checked_write(addr, self.a)
        self.pc += 2

    def _op_iny(self) -> None:
        self.y = self._set_nz(self.y + 1)
        self.pc += 1

    def _op_dex(self) -> None:
        self.x = self._set_nz(self.x - 1)
        self.pc += 1

    def _op_inc_zp(self) -> None:
        zp = self.mem[self.pc + 1]
        val = (self.mem[zp] + 1) & 0xFF
        self._checked_write(zp, val)
        self._set_nz(val)
        self.pc += 2

    def _op_bne_rel(self) -> None:
        rel = self.mem[self.pc + 1]
        off = rel - 256 if rel >= 128 else rel
        self.pc = ((self.pc + 2 + off) & 0xFFFF) if self.z == 0 else (self.pc + 2)

    def _op_jmp_abs(self) -> None:
        tgt = self.mem[self.pc + 1] | (self.mem[self.pc + 2] << 8)
        if tgt == self.pc:
            if self.i != 0:
                raise ValueError(f"6502 trap: JMP self at ${self.pc:04X} with interrupts disabled (I=1)")
            self.halted_idle = True
        else:
            self.pc = tgt

    _DISPATCH: dict[int, Callable[[_Mos6502SubsetVM], None]] = {
        0x78: _op_sei,
        0x58: _op_cli,
        0xA9: _op_lda_imm,
        0xA2: _op_ldx_imm,
        0xA0: _op_ldy_imm,
        0x85: _op_sta_zp,
        0x8D: _op_sta_abs,
        0xB1: _op_lda_indy,
        0x91: _op_sta_indy,
        0xC8: _op_iny,
        0xCA: _op_dex,
        0xE6: _op_inc_zp,
        0xD0: _op_bne_rel,
        0x4C: _op_jmp_abs,
    }

    def step(self) -> None:
        if not (0x080D <= self.pc < self.code_limit):
            raise ValueError(f"6502 trap: PC=${self.pc:04X} outside executable bounds [$080D, ${self.code_limit:04X})")
        op = self.mem[self.pc]
        length = _OP_LENGTHS.get(op)
        if length is None:
            raise ValueError(f"6502 trap: unsupported or illegal opcode 0x{op:02X} at ${self.pc:04X}")
        if self.pc + length > self.code_limit:
            raise ValueError(f"6502 trap: instruction at ${self.pc:04X} overflows code bounds")
        self.opcodes_used.add(op)
        self._DISPATCH[op](self)
        self.steps += 1


def _verify_6502_ram_and_vic(vm: _Mos6502SubsetVM) -> None:
    if any(addr not in vm.written for addr in range(0x0400, 0x0800)):
        raise ValueError("6502 postcondition failed: not all $0400-$07FF screen bytes were written")
    if vm.mem[0x0400:0x07E8] != vm.mem[0x4000:0x43E8] or not any(vm.mem[0x0400:0x07E8]):
        raise ValueError("6502 postcondition failed: $0400-$07E7 screen colors mismatch or all zero")
    if any(addr not in vm.written for addr in range(0x2000, 0x4000)):
        raise ValueError("6502 postcondition failed: not all $2000-$3FFF bitmap bytes were written")
    if vm.mem[0x2000:0x3F40] != vm.mem[0x4400:0x6340] or not any(vm.mem[0x2000:0x3F40]):
        raise ValueError("6502 postcondition failed: $2000-$3F3F bitmap mismatch or all zero")

    vic_expected = {0xD011: 0x3B, 0xD018: 0x18, 0xD020: 0x06, 0xD021: 0x0F}
    for reg, expected in vic_expected.items():
        if reg not in vm.written or vm.mem[reg] != expected:
            raise ValueError(f"6502 VIC-II postcondition failed: ${reg:04X}=0x{vm.mem[reg]:02X} != 0x{expected:02X}")


def _verify_6502_sid(vm: _Mos6502SubsetVM) -> None:
    if 0xD418 not in vm.written or vm.mem[0xD418] != 0x0F:
        raise ValueError("6502 SID master volume $D418 != 0x0F")
    for base in (0xD400, 0xD407, 0xD40E):
        regs = (base, base + 1, base + 4, base + 5, base + 6)
        if any(r not in vm.written for r in regs):
            raise ValueError(f"6502 SID voice at ${base:04X} incomplete writes")
        if (vm.mem[base + 4] & 0x01) == 0 or (vm.mem[base] | vm.mem[base + 1]) == 0:
            raise ValueError(f"6502 SID voice at ${base:04X} not active")


def _verify_6502_postconditions(vm: _Mos6502SubsetVM) -> None:
    if not vm.halted_idle or vm.i != 0:
        raise ValueError("6502 trap: did not reach clean CLI; JMP self idle loop")
    _verify_6502_ram_and_vic(vm)
    _verify_6502_sid(vm)


def verify_c64_prg_6502(prg_bytes: bytes, max_steps: int = 500000) -> dict[str, Any]:
    """Execute a C64 .PRG in a strict 14-opcode MOS 6502 subset VM and prove postconditions."""
    if not isinstance(prg_bytes, (bytes, bytearray)):
        raise ValueError("prg_bytes must be bytes or bytearray")
    step_limit = _require_int_in_range(max_steps, 1, 10_000_000, label="max_steps")
    if not (23553 <= len(prg_bytes) <= 63489):
        raise ValueError(f"Invalid C64 PRG length {len(prg_bytes)} (expected 23553..63489)")
    load_addr = struct.unpack_from("<H", prg_bytes, 0)[0]
    if load_addr != 0x0801:
        raise ValueError(f"Invalid C64 PRG load address ${load_addr:04X} (expected $0801)")
    if bytes(prg_bytes[2:14]) != _BASIC_STUB_BYTES:
        raise ValueError("Invalid C64 PRG BASIC stub (expected '10 SYS 2061')")

    vm = _Mos6502SubsetVM(prg_bytes)
    while not vm.halted_idle:
        if vm.steps >= step_limit:
            raise ValueError(f"6502 trap: exceeded max_steps={step_limit} without reaching idle loop")
        vm.step()

    _verify_6502_postconditions(vm)
    return {
        "contract": CONTRACT,
        "ok": True,
        "load_addr": 0x0801,
        "sys_entry": 0x080D,
        "steps": vm.steps,
        "idle_loop_pc": vm.pc,
        "registers": {"a": vm.a, "x": vm.x, "y": vm.y, "n": vm.n, "z": vm.z, "i": vm.i},
        "opcodes_executed": sorted(f"0x{op:02X}" for op in vm.opcodes_used),
        "screen_color_bytes": 1000,
        "screen_sha256": hashlib.sha256(bytes(vm.mem[0x0400:0x07E8])).hexdigest(),
        "bitmap_bytes": 8000,
        "bitmap_sha256": hashlib.sha256(bytes(vm.mem[0x2000:0x3F40])).hexdigest(),
        "vic_ii": {
            "$D011": f"0x{vm.mem[0xD011]:02X}",
            "$D018": f"0x{vm.mem[0xD018]:02X}",
            "$D020": f"0x{vm.mem[0xD020]:02X}",
            "$D021": f"0x{vm.mem[0xD021]:02X}",
        },
        "sid_voices_active": 3,
        "sid_master_volume": vm.mem[0xD418] & 0x0F,
        "irq_friendly_idle": True,
    }


def build_geos_gem_bundle(out_dir: Path, *, write_preview: bool = True) -> dict[str, Any]:
    """Forge deterministic C64 GEOS+GEM artifacts (.PRG, .CVT, .D64, manifest) into `out_dir`."""
    if not isinstance(write_preview, bool):
        raise ValueError("write_preview must be a bool")
    dest = _validate_safe_path(out_dir, label="GEOS64 output directory")
    dest.mkdir(parents=True, exist_ok=True)
    fb, gstring = build_zoe_geos_gem_screen()
    icon_63 = build_geos_icon_24x21()
    prg_bytes = build_real_c64_prg(fb)
    cvt_bytes = build_geos_cvt(icon_63, gstring)
    d64_bytes = build_d64_image([
        ("ZOE-GEM", 0x82, prg_bytes),
        ("ZOE.CVT", 0x83, cvt_bytes),
    ])

    prg_path = dest / "ZOE_C64.PRG"
    cvt_path = dest / "ZOE_GEOS.CVT"
    d64_path = dest / "ZOE_GEOS_GEM.D64"
    png_path = dest / "zoe_geos_gem_c64_preview.png"
    manifest_path = dest / "zoe_geos_gem_manifest.json"

    prg_path.write_bytes(prg_bytes)
    cvt_path.write_bytes(cvt_bytes)
    d64_path.write_bytes(d64_bytes)
    preview_written = fb.to_png(png_path, scale=3) if write_preview else False

    manifest: dict[str, Any] = {
        "contract": CONTRACT,
        "os_unit": "GEOS64.SYS",
        "auto_flash_allowed": False,
        "sentience_claimed": False,
        "loopback_only": True,
        "tokens_used": 0,
        "external_actions": 0,
        "target_hardware": "Commodore 64 (MOS 6510, 64KB RAM, VIC-II 320x200, SID 6581/8580, 1541)",
        "geos_kernal_vectors": {k: f"${v:04X}" for k, v in GEOS_KERNAL_VECTORS.items()},
        "bridge_count": len(GEOS_GEM_BRIDGE_MAP),
        "artifacts": {
            "prg": {"path": str(prg_path), "bytes": len(prg_bytes), "sha256": hashlib.sha256(prg_bytes).hexdigest()},
            "cvt": {"path": str(cvt_path), "bytes": len(cvt_bytes), "sha256": hashlib.sha256(cvt_bytes).hexdigest()},
            "d64": {"path": str(d64_path), "bytes": len(d64_bytes), "sha256": hashlib.sha256(d64_bytes).hexdigest()},
            "preview_png": str(png_path) if preview_written else "",
        },
        "d64_spec_valid": len(d64_bytes) == 174848,
        "geos_disk_signature_present": b"GEOS format V1.0" in d64_bytes,
        "prg_load_addr_ok": prg_bytes[:2] == bytes([0x01, 0x08]),
        "cvt_header_ok": b"PRG formatted GEOS file V1.0" in cvt_bytes and len(cvt_bytes) == 1016,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def verify_geos64_static(out_dir: Path) -> dict[str, Any]:
    """Deterministically build and binary/6502-verify GEOS64.SYS artifacts in isolated subdirectories."""
    base = _validate_safe_path(out_dir, label="GEOS64 verify directory")
    run1 = build_geos_gem_bundle(base / "run1", write_preview=False)
    run2 = build_geos_gem_bundle(base / "run2", write_preview=False)
    deterministic = all(
        run1["artifacts"][k]["sha256"] == run2["artifacts"][k]["sha256"]
        for k in ("prg", "cvt", "d64")
    )

    prg_bytes = Path(run1["artifacts"]["prg"]["path"]).read_bytes()
    cvt_bytes = Path(run1["artifacts"]["cvt"]["path"]).read_bytes()
    d64_bytes = Path(run1["artifacts"]["d64"]["path"]).read_bytes()

    d64_rep = verify_d64_image(d64_bytes, require_zoe_entries=True, include_payloads=True)
    cvt_rep = verify_geos_cvt(cvt_bytes)
    prg_rep = verify_c64_prg_6502(prg_bytes)

    d64_prg = d64_rep["files"]["ZOE-GEM"].pop("payload")
    d64_cvt = d64_rep["files"]["ZOE.CVT"].pop("payload")
    d64_prg_rep = verify_c64_prg_6502(d64_prg)
    d64_cvt_rep = verify_geos_cvt(d64_cvt)

    d64_verified = bool(d64_rep["ok"] and d64_prg == prg_bytes and d64_cvt == cvt_bytes)
    cvt_verified = bool(cvt_rep["ok"] and d64_cvt_rep["ok"])
    prg_6502_verified = bool(prg_rep["ok"] and d64_prg_rep["ok"])

    ok = bool(
        deterministic
        and d64_verified
        and cvt_verified
        and prg_6502_verified
        and run1["d64_spec_valid"]
        and run1["geos_disk_signature_present"]
        and run1["prg_load_addr_ok"]
        and run1["cvt_header_ok"]
        and run1["auto_flash_allowed"] is False
        and run1["sentience_claimed"] is False
        and run1["external_actions"] == 0
    )
    return {
        "contract": CONTRACT,
        "os_unit": "GEOS64.SYS",
        "ok": ok,
        "deterministic": deterministic,
        "d64_verified": d64_verified,
        "cvt_verified": cvt_verified,
        "prg_6502_verified": prg_6502_verified,
        "prg_steps": prg_rep["steps"],
        "prg_idle_loop_pc": prg_rep["idle_loop_pc"],
        "d64_bytes": run1["artifacts"]["d64"]["bytes"],
        "d64_sha256": run1["artifacts"]["d64"]["sha256"],
        "prg_sha256": run1["artifacts"]["prg"]["sha256"],
        "cvt_sha256": run1["artifacts"]["cvt"]["sha256"],
        "kernal_vector_count": len(GEOS_KERNAL_VECTORS),
        "bridge_count": len(GEOS_GEM_BRIDGE_MAP),
        "auto_flash_allowed": False,
        "sentience_claimed": False,
        "external_actions": 0,
    }
