"""Clean-room Access-10 Tektronix 4010/4012/4014 Terminal Emulator State Machine.

Decodes 7-bit ASCII + Tektronix 4010/4014 control and vector sequences:
  - ALPHA mode: printable text output + CR/LF/BS/BEL/FF
  - GRAPH_VECTOR mode (entered on GS 0x1D): sticky HiY/LoY/HiX/LoX 10-bit coords
    (first coordinate after GS is a dark-vector move; subsequent pairs draw)
  - ESC_SEQ mode (entered on ESC 0x1B): ESC FF screen clear, ESC SUB GIN crosshair
  - GIN_CROSSHAIR mode: returns 5-byte (key, HiX, LoX, HiY, LoY) locator report
  - Layer-1 Serial Integration: pumps bytes through Gsx86GdosRuntime Channel 0..N
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .gdos import (
    BDOS_GSX_CALL,
    COMM_RX_POLL,
    COMM_TX_WAIT,
    FUNC_PASS_THROUGH,
    INT_CPM86_BDOS,
    Gsx86GdosRuntime,
)
from .gks_kernel import GksKernel
from .muldiv import DeviceViewport

MODE_ALPHA = "ALPHA"
MODE_GRAPH = "GRAPH_VECTOR"
MODE_ESC = "ESC_SEQ"
MODE_GIN = "GIN_CROSSHAIR"

CTRL_BEL = 0x07
CTRL_BS = 0x08
CTRL_LF = 0x0A
CTRL_FF = 0x0C
CTRL_CR = 0x0D
CTRL_SUB = 0x1A
CTRL_ESC = 0x1B
CTRL_GS = 0x1D
CTRL_US = 0x1F


@dataclass
class Access10Emulator:
    """Clean-room Tektronix 4010/4014 emulator translating wire streams into GSX calls."""

    kernel: GksKernel | None = None
    ws_id: int = 1
    viewport: DeviceViewport = field(default_factory=lambda: DeviceViewport(1023, 779))
    mode: str = MODE_ALPHA
    hi_y: int = 0
    lo_y: int = 0
    hi_x: int = 0
    lo_x: int = 0
    _seen_loy: bool = False
    _dark_vector: bool = True
    cur_x: int = 0
    cur_y: int = 779
    bell_count: int = 0
    clear_count: int = 0
    vectors_drawn: list[tuple[int, int, int, int]] = field(default_factory=list)
    alpha_chunks: list[tuple[int, int, str]] = field(default_factory=list)
    _alpha_buf: list[str] = field(default_factory=list)
    _alpha_anchor: tuple[int, int] = (0, 779)

    def _flush_alpha(self) -> None:
        if not self._alpha_buf:
            return
        text = "".join(self._alpha_buf)
        self._alpha_buf.clear()
        ax, ay = self._alpha_anchor
        self.alpha_chunks.append((ax, ay, text))
        if self.kernel is not None:
            nx, ny = self.viewport.dc_to_ndc(min(ax, self.viewport.max_x), min(ay, self.viewport.max_y))
            self.kernel.graphic_text_ndc(nx, ny, text)

    def feed_byte(self, raw_byte: int) -> None:
        b = raw_byte & 0x7F
        if self.mode == MODE_ESC:
            self.mode = MODE_ALPHA
            if b == CTRL_FF:
                self._flush_alpha()
                self.clear_count += 1
                self.cur_x, self.cur_y = 0, self.viewport.max_y
                if self.kernel is not None and self.ws_id in self.kernel.open_workstations:
                    self.kernel.clear_workstation(self.ws_id)
            elif b == CTRL_SUB:
                self._flush_alpha()
                self.mode = MODE_GIN
            return

        if b == CTRL_ESC:
            self._flush_alpha()
            self.mode = MODE_ESC
            return
        if b == CTRL_GS:
            self._flush_alpha()
            self.mode = MODE_GRAPH
            self._dark_vector = True
            self._seen_loy = False
            return
        if b == CTRL_US:
            self._flush_alpha()
            self.mode = MODE_ALPHA
            self._alpha_anchor = (self.cur_x, self.cur_y)
            return
        if b == CTRL_BEL:
            self.bell_count += 1
            return
        if b == CTRL_CR:
            self._flush_alpha()
            self.mode = MODE_ALPHA
            self.cur_x = 0
            self._alpha_anchor = (self.cur_x, self.cur_y)
            return
        if b == CTRL_LF:
            self._flush_alpha()
            self.cur_y = max(0, self.cur_y - 22)
            self._alpha_anchor = (self.cur_x, self.cur_y)
            return
        if b == CTRL_BS:
            self._flush_alpha()
            self.cur_x = max(0, self.cur_x - 14)
            self._alpha_anchor = (self.cur_x, self.cur_y)
            return

        if self.mode == MODE_GRAPH:
            tag = b & 0xE0
            val = b & 0x1F
            if tag == 0x20:
                if not self._seen_loy:
                    self.hi_y = val
                else:
                    self.hi_x = val
            elif tag == 0x60:
                self.lo_y = val
                self._seen_loy = True
            elif tag == 0x40:
                self.lo_x = val
                nx_dc = (self.hi_x << 5) | self.lo_x
                ny_dc = (self.hi_y << 5) | self.lo_y
                self._seen_loy = False
                if not self._dark_vector:
                    self.vectors_drawn.append((self.cur_x, self.cur_y, nx_dc, ny_dc))
                    if self.kernel is not None:
                        p0 = self.viewport.dc_to_ndc(
                            min(self.cur_x, self.viewport.max_x),
                            min(self.cur_y, self.viewport.max_y),
                        )
                        p1 = self.viewport.dc_to_ndc(
                            min(nx_dc, self.viewport.max_x),
                            min(ny_dc, self.viewport.max_y),
                        )
                        self.kernel.polyline_ndc([p0, p1])
                self.cur_x, self.cur_y = nx_dc, ny_dc
                self._dark_vector = False
            return

        if self.mode == MODE_ALPHA and 0x20 <= b <= 0x7E:
            if not self._alpha_buf:
                self._alpha_anchor = (self.cur_x, self.cur_y)
            self._alpha_buf.append(chr(b))
            self.cur_x = min(self.viewport.max_x, self.cur_x + 14)

    def feed_bytes(self, data: bytes) -> None:
        for b in data:
            self.feed_byte(b)
        self._flush_alpha()

    def terminate_gin(self, key: str, x: int, y: int) -> bytes:
        """Emit Tektronix 4010 GIN 5-byte locator report and return to ALPHA mode."""
        if not (0 <= x <= 1023 and 0 <= y <= 1023):
            raise ValueError("GIN coordinates out of 10-bit range")
        self.mode = MODE_ALPHA
        self.cur_x, self.cur_y = x, y
        return bytes([
            ord(key[0]) & 0x7F,
            0x20 | ((x >> 5) & 0x1F),
            0x20 | (x & 0x1F),
            0x20 | ((y >> 5) & 0x1F),
            0x20 | (y & 0x1F),
        ])

    def pump_from_gdos_comm(self, gdos: Gsx86GdosRuntime, channel: int = 0, max_bytes: int = 65536) -> int:
        """Drain bytes from GSX-86 Layer-1 Character I/O PassThrough into emulator."""
        ch_reg = (1 << 4) | FUNC_PASS_THROUGH
        bx_poll = (COMM_RX_POLL << 8) | (channel & 0xFF)
        count = 0
        while count < max_bytes:
            res = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, ch_reg, bx=bx_poll)
            if not res.get("ready"):
                break
            self.feed_byte(int(res["datum"]))
            count += 1
        self._flush_alpha()
        return count

    def send_gin_via_gdos_comm(self, gdos: Gsx86GdosRuntime, key: str, x: int, y: int, channel: int = 0) -> bytes:
        """Send GIN 5-byte report back over GSX-86 Layer-1 TX PassThrough."""
        payload = self.terminate_gin(key, x, y)
        ch_reg = (1 << 4) | FUNC_PASS_THROUGH
        bx_tx = (COMM_TX_WAIT << 8) | (channel & 0xFF)
        for b in payload:
            gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, ch_reg, bx=bx_tx, dx=b)
        return payload

    def summary(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "vectors_drawn": len(self.vectors_drawn),
            "alpha_chunks": len(self.alpha_chunks),
            "clears": self.clear_count,
            "bells": self.bell_count,
            "cursor": (self.cur_x, self.cur_y),
        }
