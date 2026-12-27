"""Clean-room Hershey Vector Stroke-Font Engine & graphz.tbl Binary Codec.

Implements the binary layout and rendering architecture used by GSX/DR Graph
Hershey stroke fonts:
  - Fixed 388-byte font descriptor records (194 little-endian 16-bit words)
  - 128-byte CP/M sector addressing (sector = offset // 128, rem = offset % 128)
  - Per-glyph stroke records packed as 16-bit (dx, dy, pen_down) tuples
  - 20-vector polyline flush buffer, rotation, scale, justification, and clipping

Ships an original clean-room geometric ASCII stroke table (0x20..0x7E) with
zero copyrighted glyph data.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from typing import Sequence

from .muldiv import NDC_MAX, NDC_MIN, clamp_ndc, cohen_sutherland_clip_int

FONT_DESCRIPTOR_BYTES = 388  # 194 * 2 bytes
FONT_HEADER_WORDS = 2
FONT_OFFSET_BASE = 67        # character index offset inside 194-word table
CPM_SECTOR_BYTES = 128
MAX_VECTOR_BATCH = 20
TABLE_MAGIC = b"ZOEHSH01"


@dataclass(frozen=True)
class StrokeGlyph:
    """Clean-room vector glyph composed of pen-up/pen-down polylines in 0..8 grid units."""

    char: str
    advance: int
    strokes: tuple[tuple[tuple[int, int], ...], ...]


def _build_cleanroom_ascii_glyphs() -> dict[int, StrokeGlyph]:
    """Original minimalist geometric vector strokes for ASCII 0x20..0x7E (0..6 x 0..8 grid)."""
    raw: dict[str, list[list[tuple[int, int]]]] = {
        " ": [],
        "!": [[(3, 8), (3, 3)], [(3, 1), (3, 0)]],
        '"': [[(2, 8), (2, 6)], [(4, 8), (4, 6)]],
        "#": [[(2, 8), (1, 0)], [(5, 8), (4, 0)], [(0, 5), (6, 5)], [(0, 3), (6, 3)]],
        "$": [[(5, 7), (1, 7), (1, 4), (5, 4), (5, 1), (1, 1)], [(3, 8), (3, 0)]],
        "%": [[(1, 7), (1, 6)], [(5, 2), (5, 1)], [(1, 1), (5, 7)]],
        "&": [[(5, 0), (1, 5), (1, 7), (3, 8), (4, 7), (4, 5), (1, 2), (2, 0), (4, 0), (5, 3)]],
        "'": [[(3, 8), (3, 6)]],
        "(": [[(4, 8), (2, 6), (2, 2), (4, 0)]],
        ")": [[(2, 8), (4, 6), (4, 2), (2, 0)]],
        "*": [[(3, 7), (3, 1)], [(1, 6), (5, 2)], [(1, 2), (5, 6)]],
        "+": [[(3, 7), (3, 1)], [(0, 4), (6, 4)]],
        ",": [[(3, 2), (2, 0)]],
        "-": [[(1, 4), (5, 4)]],
        ".": [[(3, 1), (3, 0)]],
        "/": [[(1, 0), (5, 8)]],
        "0": [[(1, 0), (5, 0), (5, 8), (1, 8), (1, 0)], [(1, 1), (5, 7)]],
        "1": [[(2, 6), (3, 8), (3, 0)], [(1, 0), (5, 0)]],
        "2": [[(1, 7), (2, 8), (4, 8), (5, 7), (5, 5), (1, 1), (1, 0), (5, 0)]],
        "3": [[(1, 7), (2, 8), (4, 8), (5, 7), (5, 5), (3, 4), (5, 3), (5, 1), (4, 0), (2, 0), (1, 1)]],
        "4": [[(4, 0), (4, 8), (1, 3), (5, 3)]],
        "5": [[(5, 8), (1, 8), (1, 5), (4, 5), (5, 4), (5, 1), (4, 0), (1, 0)]],
        "6": [[(5, 8), (2, 8), (1, 6), (1, 1), (2, 0), (4, 0), (5, 1), (5, 4), (4, 5), (1, 5)]],
        "7": [[(1, 8), (5, 8), (2, 0)]],
        "8": [[(2, 4), (1, 5), (1, 7), (2, 8), (4, 8), (5, 7), (5, 5), (4, 4), (2, 4), (1, 3), (1, 1), (2, 0), (4, 0), (5, 1), (5, 3), (4, 4)]],
        "9": [[(5, 4), (2, 4), (1, 5), (1, 7), (2, 8), (4, 8), (5, 7), (5, 1), (4, 0), (1, 0)]],
        ":": [[(3, 6), (3, 5)], [(3, 2), (3, 1)]],
        ";": [[(3, 6), (3, 5)], [(3, 2), (2, 0)]],
        "<": [[(5, 7), (1, 4), (5, 1)]],
        "=": [[(1, 5), (5, 5)], [(1, 3), (5, 3)]],
        ">": [[(1, 7), (5, 4), (1, 1)]],
        "?": [[(1, 7), (2, 8), (4, 8), (5, 7), (5, 5), (3, 4), (3, 3)], [(3, 1), (3, 0)]],
        "@": [[(4, 3), (2, 3), (2, 5), (4, 5), (4, 2), (5, 2), (5, 7), (1, 7), (1, 1), (4, 1)]],
        "A": [[(1, 0), (3, 8), (5, 0)], [(2, 3), (4, 3)]],
        "B": [[(1, 0), (1, 8), (4, 8), (5, 7), (5, 5), (4, 4), (1, 4)], [(4, 4), (5, 3), (5, 1), (4, 0), (1, 0)]],
        "C": [[(5, 7), (4, 8), (2, 8), (1, 7), (1, 1), (2, 0), (4, 0), (5, 1)]],
        "D": [[(1, 0), (1, 8), (4, 8), (5, 6), (5, 2), (4, 0), (1, 0)]],
        "E": [[(5, 8), (1, 8), (1, 0), (5, 0)], [(1, 4), (4, 4)]],
        "F": [[(5, 8), (1, 8), (1, 0)], [(1, 4), (4, 4)]],
        "G": [[(5, 7), (4, 8), (2, 8), (1, 7), (1, 1), (2, 0), (4, 0), (5, 1), (5, 4), (3, 4)]],
        "H": [[(1, 0), (1, 8)], [(5, 0), (5, 8)], [(1, 4), (5, 4)]],
        "I": [[(2, 8), (4, 8)], [(3, 8), (3, 0)], [(2, 0), (4, 0)]],
        "J": [[(2, 8), (5, 8)], [(4, 8), (4, 1), (3, 0), (2, 0), (1, 1)]],
        "K": [[(1, 0), (1, 8)], [(5, 8), (1, 4), (5, 0)]],
        "L": [[(1, 8), (1, 0), (5, 0)]],
        "M": [[(1, 0), (1, 8), (3, 4), (5, 8), (5, 0)]],
        "N": [[(1, 0), (1, 8), (5, 0), (5, 8)]],
        "O": [[(2, 0), (4, 0), (5, 1), (5, 7), (4, 8), (2, 8), (1, 7), (1, 1), (2, 0)]],
        "P": [[(1, 0), (1, 8), (4, 8), (5, 7), (5, 5), (4, 4), (1, 4)]],
        "Q": [[(2, 0), (4, 0), (5, 1), (5, 7), (4, 8), (2, 8), (1, 7), (1, 1), (2, 0)], [(3, 2), (5, 0)]],
        "R": [[(1, 0), (1, 8), (4, 8), (5, 7), (5, 5), (4, 4), (1, 4)], [(3, 4), (5, 0)]],
        "S": [[(5, 7), (4, 8), (2, 8), (1, 7), (1, 5), (5, 3), (5, 1), (4, 0), (2, 0), (1, 1)]],
        "T": [[(1, 8), (5, 8)], [(3, 8), (3, 0)]],
        "U": [[(1, 8), (1, 1), (2, 0), (4, 0), (5, 1), (5, 8)]],
        "V": [[(1, 8), (3, 0), (5, 8)]],
        "W": [[(1, 8), (2, 0), (3, 4), (4, 0), (5, 8)]],
        "X": [[(1, 8), (5, 0)], [(1, 0), (5, 8)]],
        "Y": [[(1, 8), (3, 4), (5, 8)], [(3, 4), (3, 0)]],
        "Z": [[(1, 8), (5, 8), (1, 0), (5, 0)]],
        "[": [[(4, 8), (2, 8), (2, 0), (4, 0)]],
        "\\": [[(1, 8), (5, 0)]],
        "]": [[(2, 8), (4, 8), (4, 0), (2, 0)]],
        "^": [[(1, 6), (3, 8), (5, 6)]],
        "_": [[(1, 0), (5, 0)]],
        "`": [[(2, 8), (4, 6)]],
        "{": [[(4, 8), (3, 7), (3, 5), (2, 4), (3, 3), (3, 1), (4, 0)]],
        "|": [[(3, 8), (3, 0)]],
        "}": [[(2, 8), (3, 7), (3, 5), (4, 4), (3, 3), (3, 1), (2, 0)]],
        "~": [[(1, 4), (2, 5), (4, 3), (5, 4)]],
    }
    glyphs: dict[int, StrokeGlyph] = {}
    for code in range(0x20, 0x7F):
        ch = chr(code)
        key = ch.upper() if ch.islower() else ch
        polylines = raw.get(key, raw["?"])
        if ch.islower():
            # Scale lowercase into x-height 0..5 cleanly
            scaled = tuple(
                tuple((x, (y * 5) // 8) for (x, y) in poly)
                for poly in polylines
            )
            glyphs[code] = StrokeGlyph(char=ch, advance=7, strokes=scaled)
        else:
            glyphs[code] = StrokeGlyph(
                char=ch,
                advance=7,
                strokes=tuple(tuple(poly) for poly in polylines),
            )
    return glyphs


DEFAULT_CLEANROOM_GLYPHS: dict[int, StrokeGlyph] = _build_cleanroom_ascii_glyphs()


def pack_font_table_binary(
    glyphs: dict[int, StrokeGlyph] | None = None,
    *,
    scale_num: int = 8,
    baseline: int = 0,
    top: int = 8,
    width: int = 7,
) -> bytes:
    """Compile a clean-room stroke glyph set into a binary graphz.tbl image.

    Binary layout:
      [0..15]:   8-byte magic + uint16 nfonts + uint16 fdpos + uint16 cdpos + uint16 reserved
      [fdpos..]: nfonts * 388-byte font descriptors (194 little-endian int16 words)
                 word 0: pack(scale_num, baseline), word 1: pack(top, width)
                 word (code - 0x20 + 2): byte offset from cdpos to glyph stroke record (0 if empty)
      [cdpos..]: glyph records: uint16 nwords followed by nwords * uint16 packed (pen_down<<15 | x<<8 | y)
    """
    table = glyphs or DEFAULT_CLEANROOM_GLYPHS
    fdpos = 128  # Sector-aligned (1 CP/M sector header)
    cdpos = fdpos + FONT_DESCRIPTOR_BYTES
    # Pad cdpos to next 128-byte CP/M sector
    if cdpos % CPM_SECTOR_BYTES:
        cdpos += CPM_SECTOR_BYTES - (cdpos % CPM_SECTOR_BYTES)

    fnt_words = [0] * (FONT_DESCRIPTOR_BYTES // 2)
    fnt_words[0] = ((scale_num & 0xFF) << 8) | (baseline & 0xFF)
    fnt_words[1] = ((top & 0xFF) << 8) | (width & 0xFF)

    char_blob = bytearray()
    # Reserve offset 0 as sentinel (no strokes)
    char_blob.extend(b"\x00\x00")

    for code in range(0x20, 0x7F):
        g = table.get(code)
        slot = (code - 0x20) + FONT_HEADER_WORDS
        if g is None or not g.strokes or slot >= len(fnt_words):
            continue
        fnt_words[slot] = len(char_blob)
        words: list[int] = []
        for poly in g.strokes:
            for idx, (x, y) in enumerate(poly):
                pen = 0 if idx == 0 else 1
                words.append((pen << 15) | ((x & 0x7F) << 8) | (y & 0xFF))
        char_blob.extend(struct.pack("<H", len(words)))
        for w in words:
            char_blob.extend(struct.pack("<H", w))

    header = bytearray(TABLE_MAGIC)
    header.extend(struct.pack("<HHHH", 1, fdpos, cdpos, 0))
    header.extend(b"\x00" * (fdpos - len(header)))

    desc = bytearray(struct.pack(f"<{len(fnt_words)}H", *fnt_words))
    desc.extend(b"\x00" * (cdpos - fdpos - len(desc)))
    return bytes(header + desc + char_blob)


class HersheyFontEngine:
    """Clean-room Hershey binary table reader and NDC polyline stroke renderer."""

    def __init__(self, table_bytes: bytes | None = None) -> None:
        self.raw = table_bytes if table_bytes is not None else pack_font_table_binary()
        if len(self.raw) < 16 or self.raw[:8] != TABLE_MAGIC:
            raise ValueError("invalid clean-room Hershey table magic")
        self.nfonts, self.fdpos, self.cdpos, _ = struct.unpack_from("<HHHH", self.raw, 8)
        self._cached_font: int = -1
        self._fnt_words: tuple[int, ...] = ()
        self.scale_num = 8
        self.baseline = 0
        self.top = 8
        self.width = 7
        self._load_font(0)

    def _read_sector_slice(self, byte_offset: int, length: int) -> bytes:
        """Read using CP/M 128-byte sector + intra-sector offset arithmetic."""
        sector = byte_offset // CPM_SECTOR_BYTES
        rem = byte_offset - sector * CPM_SECTOR_BYTES
        start = sector * CPM_SECTOR_BYTES + rem
        return self.raw[start : start + length]

    def _load_font(self, font_id: int) -> None:
        if not (0 <= font_id < self.nfonts):
            raise ValueError(f"font_id {font_id} out of range [0, {self.nfonts})")
        if self._cached_font == font_id:
            return
        buf = self._read_sector_slice(self.fdpos + font_id * FONT_DESCRIPTOR_BYTES, FONT_DESCRIPTOR_BYTES)
        words = struct.unpack(f"<{FONT_DESCRIPTOR_BYTES // 2}H", buf)
        self._fnt_words = words
        self.scale_num = (words[0] >> 8) & 0xFF
        self.baseline = words[0] & 0xFF
        self.top = (words[1] >> 8) & 0xFF
        self.width = words[1] & 0xFF
        self._cached_font = font_id

    def decode_glyph_strokes(self, ch: str, font_id: int = 0) -> list[list[tuple[int, int]]]:
        """Decode a single ASCII character into local stroke polylines."""
        self._load_font(font_id)
        code = ord(ch)
        if not (0x20 <= code <= 0x7E):
            return []
        slot = (code - 0x20) + FONT_HEADER_WORDS
        rel = self._fnt_words[slot]
        if rel == 0:
            return []
        hdr = self._read_sector_slice(self.cdpos + rel, 2)
        (nwords,) = struct.unpack("<H", hdr)
        payload = self._read_sector_slice(self.cdpos + rel + 2, nwords * 2)
        words = struct.unpack(f"<{nwords}H", payload)

        polylines: list[list[tuple[int, int]]] = []
        cur: list[tuple[int, int]] = []
        for w in words:
            pen_down = (w >> 15) & 1
            x = (w >> 8) & 0x7F
            y = w & 0xFF
            if pen_down == 0:
                if len(cur) >= 2:
                    polylines.append(cur)
                cur = [(x, y)]
            else:
                cur.append((x, y))
        if len(cur) >= 2:
            polylines.append(cur)
        return polylines

    def render_text_polylines(
        self,
        text: str,
        x_ndc: int,
        y_ndc: int,
        *,
        hsize: int = 80,
        vsize: int = 80,
        rotation_deg: float = 0.0,
        hjust: int = 0,  # 0=left, 1=center, 2=right
        vjust: int = 0,  # 0=bottom, 1=center, 2=top
        clip_rect: tuple[int, int, int, int] = (NDC_MIN, NDC_MIN, NDC_MAX, NDC_MAX),
        font_id: int = 0,
    ) -> list[tuple[tuple[int, int], ...]]:
        """Render a string into clipped NDC polylines (chunked to <= MAX_VECTOR_BATCH segments)."""
        clean = text.replace("\u2014", "-")
        total_w = len(clean) * self.width * hsize
        total_h = self.top * vsize
        ox = -total_w / 2.0 if hjust == 1 else (-float(total_w) if hjust == 2 else 0.0)
        oy = -total_h / 2.0 if vjust == 1 else (-float(total_h) if vjust == 2 else 0.0)

        rad = math.radians(rotation_deg)
        cos_a, sin_a = math.cos(rad), math.sin(rad)
        xmin, ymin, xmax, ymax = clip_rect

        out: list[tuple[tuple[int, int], ...]] = []
        for idx, ch in enumerate(clean):
            cursor_x = idx * self.width * hsize
            for poly in self.decode_glyph_strokes(ch, font_id=font_id):
                pts_ndc: list[tuple[int, int]] = []
                for gx, gy in poly:
                    lx = ox + cursor_x + gx * hsize
                    ly = oy + (gy - self.baseline) * vsize
                    rx = x_ndc + lx * cos_a - ly * sin_a
                    ry = y_ndc + lx * sin_a + ly * cos_a
                    pts_ndc.append((clamp_ndc(rx), clamp_ndc(ry)))
                # Clip per segment and enforce MAX_VECTOR_BATCH polyline cap
                batch: list[tuple[int, int]] = []
                for seg_i in range(len(pts_ndc) - 1):
                    clipped = cohen_sutherland_clip_int(
                        pts_ndc[seg_i][0], pts_ndc[seg_i][1],
                        pts_ndc[seg_i + 1][0], pts_ndc[seg_i + 1][1],
                        xmin, ymin, xmax, ymax,
                    )
                    if clipped is None:
                        if len(batch) >= 2:
                            out.append(tuple(batch))
                        batch = []
                        continue
                    p0, p1 = (clipped[0], clipped[1]), (clipped[2], clipped[3])
                    if not batch:
                        batch = [p0, p1]
                    elif batch[-1] == p0 and len(batch) < MAX_VECTOR_BATCH:
                        batch.append(p1)
                    else:
                        out.append(tuple(batch))
                        batch = [p0, p1]
                if len(batch) >= 2:
                    out.append(tuple(batch))
        return out
