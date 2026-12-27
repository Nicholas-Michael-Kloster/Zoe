"""Clean-room GSX-80 BDOS #115 and GSX-86 Layered INT 0xE0/0xE1 GDOS Runtime.

Models:
  - GSX-80 BDOS trap #115 (0x73) with 5-slot 11-byte assignment table (.PRL swap)
  - GSX-86 INT 224/225 (CL=115, CH[7..4]=Layer 0..MAXPROC, CH[3..0]=Func 0..7)
  - BNF-faithful ASSIGN.SYS filespec parser rejecting wildcards and traversal
  - Layer-1 Character I/O PassThrough (Subfunctions 0..6 over virtual channels)
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import re
from typing import Any, Protocol

# Authentic architectural constants
BDOS_GSX_CALL = 115  # 0x73
INT_CPM86_BDOS = 0xE0  # 224
INT_CPM86_AUX = 0xE1  # 225

# GSX-86 CH[3..0] function codes
FUNC_KILL_LAYER = 0
FUNC_BIND_INDIRECT = 1
FUNC_BIND_FCB = 2
FUNC_BIND_DIRECT = 3
FUNC_DISPATCH_DRIVER = 4
FUNC_PASS_THROUGH = 5
FUNC_RETURN_LAYER_PTR = 6
FUNC_RETURN_MAX_LAYER = 7

# ASSIGN.SYS error codes (AH register)
ASSIGN_OK = -1
ASSIGN_ERR_NOT_FOUND = 0
ASSIGN_ERR_SYNTAX = 1
ASSIGN_ERR_ID_NOT_FOUND = 2
ASSIGN_ERR_CLOSE = 3
ASSIGN_ERR_DRIVER_MISSING = 4

# Layer-1 Character I/O subfunctions (BH register)
COMM_RESET = 0
COMM_RX_STATUS = 1
COMM_RX_WAIT = 2
COMM_RX_POLL = 3
COMM_RESERVED = 4
COMM_TX_STATUS = 5
COMM_TX_WAIT = 6

# GSX-80 assignment table capacity (5 entries * 11 bytes = 55 bytes)
GSX80_MAX_ASSIGN_SLOTS = 5

_VALID_DRIVE_RE = re.compile(r"^[A-Pa-p@]$")
_VALID_NAME_RE = re.compile(r"^[A-Za-z0-9!#$%&'()+_\-`{}~^]{1,8}$")
_VALID_EXT_RE = re.compile(r"^[A-Za-z0-9!#$%&'()+_\-`{}~^]{0,3}$")


@dataclass(frozen=True)
class CpmFilespec:
    """Validated CP/M 8.3 filespec parsed from ASSIGN.SYS."""

    drive: str  # '@' (default) or 'A'..'P'
    name: str
    ext: str

    @property
    def canonical(self) -> str:
        prefix = "" if self.drive == "@" else f"{self.drive}:"
        return f"{prefix}{self.name}.{self.ext}" if self.ext else f"{prefix}{self.name}"

    def to_fcb9(self) -> bytes:
        """Encode 9-byte GSX-80 FCB prefix (1-byte drive code + 8-byte padded name)."""
        drv_byte = 0 if self.drive == "@" else (ord(self.drive) - ord("A") + 1)
        return bytes([drv_byte]) + self.name.ljust(8, " ").encode("ascii")[:8]


@dataclass(frozen=True)
class AssignEntry:
    """Single parsed ASSIGN.SYS workstation/procedure mapping."""

    proc_id: int
    filespec: CpmFilespec
    comment: str = ""


class AssignSysError(ValueError):
    """Structured ASSIGN.SYS parse or lookup error carrying authentic AH code."""

    def __init__(self, ah_code: int, message: str) -> None:
        super().__init__(message)
        self.ah_code = ah_code


def parse_cpm_filespec(token: str, default_ext: str = "PRL") -> CpmFilespec:
    """Parse a strict CP/M filespec rejecting wildcards (*, ?) and path traversal."""
    raw = token.strip()
    if not raw:
        raise AssignSysError(ASSIGN_ERR_SYNTAX, "empty filespec token")
    if any(ch in raw for ch in ("*", "?", "/", "\\", "..")):
        raise AssignSysError(ASSIGN_ERR_SYNTAX, f"wildcards or path separators forbidden in filespec: {raw!r}")

    drive = "@"
    rest = raw
    if ":" in raw:
        if raw.count(":") > 1 or raw.index(":") != 1:
            raise AssignSysError(ASSIGN_ERR_SYNTAX, f"malformed drive specifier: {raw!r}")
        dchar = raw[0]
        if not _VALID_DRIVE_RE.match(dchar):
            raise AssignSysError(ASSIGN_ERR_SYNTAX, f"invalid CP/M drive letter: {dchar!r}")
        drive = dchar.upper()
        rest = raw[2:]

    if "." in rest:
        if rest.count(".") > 1:
            raise AssignSysError(ASSIGN_ERR_SYNTAX, f"multiple dots in filespec: {raw!r}")
        name_part, ext_part = rest.split(".", 1)
        ext = ext_part.upper()
    else:
        name_part = rest
        ext = default_ext.upper()

    name = name_part.upper()
    if not _VALID_NAME_RE.match(name):
        raise AssignSysError(ASSIGN_ERR_SYNTAX, f"invalid CP/M filename stem: {name!r}")
    if not _VALID_EXT_RE.match(ext):
        raise AssignSysError(ASSIGN_ERR_SYNTAX, f"invalid CP/M extension: {ext!r}")
    return CpmFilespec(drive=drive, name=name, ext=ext)


def parse_assign_sys(text: str, default_ext: str = "CMD") -> dict[int, AssignEntry]:
    """Parse an ASSIGN.SYS table into {proc_id: AssignEntry}."""
    table: dict[int, AssignEntry] = {}
    for lineno, raw_line in enumerate(text.splitlines(), 1):
        comment = ""
        line = raw_line
        if ";" in line:
            line, comment = line.split(";", 1)
            comment = comment.strip()
        line = line.strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) < 2:
            raise AssignSysError(ASSIGN_ERR_SYNTAX, f"ASSIGN.SYS line {lineno}: expected '<id> <filespec>'")
        try:
            proc_id = int(parts[0], 10)
        except ValueError as exc:
            raise AssignSysError(ASSIGN_ERR_SYNTAX, f"ASSIGN.SYS line {lineno}: non-integer id {parts[0]!r}") from exc
        if not (0 <= proc_id <= 65535):
            raise AssignSysError(ASSIGN_ERR_SYNTAX, f"ASSIGN.SYS line {lineno}: id out of 16-bit range")
        fspec = parse_cpm_filespec(parts[1], default_ext=default_ext)
        table[proc_id] = AssignEntry(proc_id=proc_id, filespec=fspec, comment=comment)
    return table


class GsxDriverCallable(Protocol):
    """Uniform clean-room GIOS driver dispatch interface."""

    driver_name: str

    def dispatch(
        self,
        contrl: list[int],
        intin: list[int],
        ptsin: list[int],
    ) -> tuple[list[int], list[int], list[int]]:
        ...


@dataclass
class VirtualSerialChannel:
    """Deterministic in-memory character I/O channel for GSX-86 Layer-1 Comm."""

    channel_id: int
    rx_queue: deque[int] = field(default_factory=deque)
    tx_queue: deque[int] = field(default_factory=deque)
    assigned: bool = True

    def push_rx(self, data: bytes) -> None:
        for b in data:
            self.rx_queue.append(b)

    def drain_tx(self) -> bytes:
        out = bytes(self.tx_queue)
        self.tx_queue.clear()
        return out


@dataclass
class GdosLayerSlot:
    """Single slot in the GSX-86 GDOS layer table (0..MAXPROC)."""

    layer_id: int
    bound_mode: str = "UNBOUND"  # UNBOUND | INDIRECT | FCB | DIRECT
    proc_id: int | None = None
    filespec: CpmFilespec | None = None
    driver: GsxDriverCallable | None = None
    base_segment: int = 0
    module_paragraphs: int = 0


class Gsx80BdosTrap:
    """Clean-room GSX-80 BDOS #115 trap and 5-slot .PRL driver swapper."""

    def __init__(
        self,
        assign_table: dict[int, AssignEntry],
        driver_registry: dict[str, GsxDriverCallable],
        default_ws_id: int = 1,
    ) -> None:
        if len(assign_table) > GSX80_MAX_ASSIGN_SLOTS:
            raise ValueError(f"GSX-80 inline assignment table holds at most {GSX80_MAX_ASSIGN_SLOTS} entries")
        self.assign_table = dict(assign_table)
        self.driver_registry = dict(driver_registry)
        self.current_ws_id: int | None = None
        self.current_driver: GsxDriverCallable | None = None
        self.bdos_passthrough_calls: list[int] = []
        self.swap_log: list[tuple[int, str]] = []
        if default_ws_id in self.assign_table:
            self._swap_driver(default_ws_id)

    def _swap_driver(self, ws_id: int) -> None:
        entry = self.assign_table.get(ws_id)
        if entry is None:
            return
        key = entry.filespec.name
        drv = self.driver_registry.get(key) or self.driver_registry.get(entry.filespec.canonical)
        if drv is None:
            raise AssignSysError(ASSIGN_ERR_DRIVER_MISSING, f"GSX-80 .PRL driver not registered: {entry.filespec.canonical}")
        self.current_ws_id = ws_id
        self.current_driver = drv
        self.swap_log.append((ws_id, entry.filespec.canonical))

    def bdos_call(
        self,
        func_c: int,
        contrl: list[int] | None = None,
        intin: list[int] | None = None,
        ptsin: list[int] | None = None,
    ) -> dict[str, Any]:
        """Trap C==115 for GSX, forwarding all other CP/M-80 BDOS calls."""
        if func_c != BDOS_GSX_CALL:
            self.bdos_passthrough_calls.append(func_c)
            return {"trapped": False, "bdos_func": func_c}

        c_arr = list(contrl or [0, 0, 0, 0, 0, 0])
        i_arr = list(intin or [])
        p_arr = list(ptsin or [])
        if c_arr and c_arr[0] == 1 and i_arr:
            req_ws = i_arr[0]
            if req_ws != self.current_ws_id and req_ws in self.assign_table:
                self._swap_driver(req_ws)
        if self.current_driver is None:
            raise RuntimeError("GSX-80 BDOS #115 called with no driver loaded")
        out_c, intout, ptsout = self.current_driver.dispatch(c_arr, i_arr, p_arr)
        return {
            "trapped": True,
            "ws_id": self.current_ws_id,
            "driver": self.current_driver.driver_name,
            "contrl": out_c,
            "intout": intout,
            "ptsout": ptsout,
        }


class Gsx86GdosRuntime:
    """Clean-room GSX-86 INT 0xE0/0xE1 layered GDOS dispatcher + Layer-1 Comm."""

    def __init__(
        self,
        max_layers: int = 8,
        assign_sys_text: str | None = None,
        driver_registry: dict[str, GsxDriverCallable] | None = None,
    ) -> None:
        self.max_layers = max(2, min(15, max_layers))
        self.layers: dict[int, GdosLayerSlot] = {
            idx: GdosLayerSlot(layer_id=idx) for idx in range(self.max_layers + 1)
        }
        self.assign_sys_text = assign_sys_text
        self.assign_table: dict[int, AssignEntry] = (
            parse_assign_sys(assign_sys_text, default_ext="CMD") if assign_sys_text is not None else {}
        )
        self.driver_registry: dict[str, GsxDriverCallable] = dict(driver_registry or {})
        self.channels: dict[int, VirtualSerialChannel] = {
            0: VirtualSerialChannel(0),
            1: VirtualSerialChannel(1),
        }
        self.trap_log: list[dict[str, Any]] = []

    def int_gdos(
        self,
        int_num: int,
        cl: int,
        ch: int,
        *,
        dx: int = 0,
        bx: int = 0,
        filespec: CpmFilespec | None = None,
        driver: GsxDriverCallable | None = None,
        contrl: list[int] | None = None,
        intin: list[int] | None = None,
        ptsin: list[int] | None = None,
    ) -> dict[str, Any]:
        """Dispatch INT 0xE0 / 0xE1 with CL=115, CH[7..4]=Layer, CH[3..0]=Func."""
        if int_num not in (INT_CPM86_BDOS, INT_CPM86_AUX):
            raise ValueError(f"unsupported interrupt vector {int_num:#x}")
        if cl != BDOS_GSX_CALL:
            return {"trapped": False, "int": int_num, "cl": cl}

        layer_id = (ch >> 4) & 0x0F
        func_id = ch & 0x0F
        if layer_id > self.max_layers:
            return {"trapped": True, "ok": False, "error": "ILLEGAL_LAYER", "layer": layer_id, "func": func_id}

        slot = self.layers[layer_id]
        rec: dict[str, Any] = {"int": int_num, "layer": layer_id, "func": func_id}

        if func_id == FUNC_KILL_LAYER:
            slot.bound_mode = "UNBOUND"
            slot.proc_id = None
            slot.filespec = None
            slot.driver = None
            rec.update({"trapped": True, "ok": True, "action": "KILL_LAYER"})
        elif func_id == FUNC_BIND_INDIRECT:
            if self.assign_sys_text is None:
                rec.update({"trapped": True, "ok": False, "ah": ASSIGN_ERR_NOT_FOUND, "error": "ASSIGN.SYS not found"})
            elif dx not in self.assign_table:
                rec.update({"trapped": True, "ok": False, "ah": ASSIGN_ERR_ID_NOT_FOUND, "error": f"proc id {dx} not in ASSIGN.SYS"})
            else:
                entry = self.assign_table[dx]
                drv = self.driver_registry.get(entry.filespec.name) or self.driver_registry.get(entry.filespec.canonical)
                if drv is None:
                    rec.update({"trapped": True, "ok": False, "ah": ASSIGN_ERR_DRIVER_MISSING, "error": f"driver missing: {entry.filespec.canonical}"})
                else:
                    slot.bound_mode = "INDIRECT"
                    slot.proc_id = dx
                    slot.filespec = entry.filespec
                    slot.driver = drv
                    slot.base_segment = 0x2000 + layer_id * 0x0400
                    slot.module_paragraphs = 0x0200
                    rec.update({"trapped": True, "ok": True, "bound": entry.filespec.canonical, "driver": drv.driver_name})
        elif func_id == FUNC_BIND_FCB:
            if filespec is None:
                rec.update({"trapped": True, "ok": False, "ah": ASSIGN_ERR_SYNTAX, "error": "missing FCB filespec"})
            else:
                drv = self.driver_registry.get(filespec.name) or self.driver_registry.get(filespec.canonical)
                if drv is None:
                    rec.update({"trapped": True, "ok": False, "ah": ASSIGN_ERR_DRIVER_MISSING, "error": f"driver missing: {filespec.canonical}"})
                else:
                    slot.bound_mode = "FCB"
                    slot.filespec = filespec
                    slot.driver = drv
                    rec.update({"trapped": True, "ok": True, "bound": filespec.canonical, "driver": drv.driver_name})
        elif func_id == FUNC_BIND_DIRECT:
            if driver is None:
                rec.update({"trapped": True, "ok": False, "error": "missing direct driver callable"})
            else:
                slot.bound_mode = "DIRECT"
                slot.driver = driver
                rec.update({"trapped": True, "ok": True, "driver": driver.driver_name})
        elif func_id == FUNC_DISPATCH_DRIVER:
            if slot.bound_mode == "UNBOUND" or slot.driver is None:
                rec.update({"trapped": True, "ok": False, "error": "UNBOUND_LAYER"})
            else:
                out_c, intout, ptsout = slot.driver.dispatch(
                    list(contrl or [0, 0, 0, 0, 0, 0]),
                    list(intin or []),
                    list(ptsin or []),
                )
                rec.update({
                    "trapped": True,
                    "ok": True,
                    "driver": slot.driver.driver_name,
                    "contrl": out_c,
                    "intout": intout,
                    "ptsout": ptsout,
                })
        elif func_id == FUNC_PASS_THROUGH:
            if layer_id == 1:
                rec.update(self._comm_passthrough(bx=bx, dx=dx))
            elif slot.bound_mode == "UNBOUND" or slot.driver is None:
                # Authentic GSX-86 performed BDOS 0 crash; clean-room preempts cleanly
                rec.update({"trapped": True, "ok": False, "error": "UNBOUND_LAYER_PASSTHROUGH_PREEMPTED"})
            else:
                out_c, intout, ptsout = slot.driver.dispatch(
                    list(contrl or [0, 0, 0, 0, 0, 0]),
                    list(intin or []),
                    list(ptsin or []),
                )
                rec.update({"trapped": True, "ok": True, "contrl": out_c, "intout": intout, "ptsout": ptsout})
        elif func_id == FUNC_RETURN_LAYER_PTR:
            rec.update({
                "trapped": True,
                "ok": True,
                "layer_entry": {
                    "layer_id": slot.layer_id,
                    "bound_mode": slot.bound_mode,
                    "proc_id": slot.proc_id,
                    "base_segment": slot.base_segment,
                    "module_paragraphs": slot.module_paragraphs,
                },
            })
        elif func_id == FUNC_RETURN_MAX_LAYER:
            rec.update({"trapped": True, "ok": True, "max_layers": self.max_layers})
        else:
            rec.update({"trapped": True, "ok": False, "error": f"ILLEGAL_FUNC_{func_id}"})

        self.trap_log.append(rec)
        return rec

    def _comm_passthrough(self, *, bx: int, dx: int) -> dict[str, Any]:
        """Execute GSX-86 Layer-1 Character I/O PassThrough (BH=subfunc, BL=channel)."""
        subfunc = (bx >> 8) & 0xFF
        chan_id = bx & 0xFF
        ch = self.channels.get(chan_id)
        if ch is None or not ch.assigned:
            return {"trapped": True, "ok": True, "ready": False, "datum": dx, "channel": chan_id, "subfunc": subfunc}
        if subfunc == COMM_RESET:
            ch.rx_queue.clear()
            ch.tx_queue.clear()
            return {"trapped": True, "ok": True, "ready": True, "channel": chan_id, "subfunc": subfunc}
        if subfunc == COMM_RX_STATUS:
            return {"trapped": True, "ok": True, "ready": bool(ch.rx_queue), "datum": dx, "channel": chan_id, "subfunc": subfunc}
        if subfunc in (COMM_RX_WAIT, COMM_RX_POLL):
            if ch.rx_queue:
                val = ch.rx_queue.popleft()
                return {"trapped": True, "ok": True, "ready": True, "datum": val, "channel": chan_id, "subfunc": subfunc}
            return {"trapped": True, "ok": True, "ready": False, "datum": dx, "channel": chan_id, "subfunc": subfunc}
        if subfunc == COMM_TX_STATUS:
            return {"trapped": True, "ok": True, "ready": True, "channel": chan_id, "subfunc": subfunc}
        if subfunc == COMM_TX_WAIT:
            ch.tx_queue.append(dx & 0xFF)
            return {"trapped": True, "ok": True, "ready": True, "datum": dx & 0xFF, "channel": chan_id, "subfunc": subfunc}
        return {"trapped": True, "ok": False, "error": f"RESERVED_COMM_SUBFUNC_{subfunc}"}
