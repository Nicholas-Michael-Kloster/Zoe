"""Clean-room CP/M-80 .PRL, CP/M-86 .CMD / UNRUN Fixup, and Intel OMF-86 Analyzers.

Models the binary formats processed by GSX-80's page-relocatable loader,
GSX-86's PLoad .CMD loader, UNRUN's Aux4 fixup prologue injector, and the
tools/ Intel OMF-86 dump/locator utilities.
"""

from __future__ import annotations

from dataclasses import dataclass
import struct
from typing import Any

# Intel OMF-86 canonical record types (matching standard 8086 OMF spec)
OMF_RHEADR = 0x6E
OMF_REGINT = 0x70
OMF_REDATA = 0x72
OMF_THEADR = 0x80
OMF_COMENT = 0x88
OMF_MODEND = 0x8A
OMF_EXTDEF = 0x8C
OMF_PUBDEF = 0x90
OMF_SEGDEF = 0x98
OMF_GRPDEF = 0x9A
OMF_FIXUPP = 0x9C
OMF_LEDATA = 0xA0

OMF_NAMES: dict[int, str] = {
    0x6E: "RHEADR",
    0x70: "REGINT",
    0x72: "REDATA",
    0x80: "THEADR",
    0x88: "COMENT",
    0x8A: "MODEND",
    0x8C: "EXTDEF",
    0x90: "PUBDEF",
    0x98: "SEGDEF",
    0x9A: "GRPDEF",
    0x9C: "FIXUPP",
    0xA0: "LEDATA",
}

# CP/M-86 .CMD group types (GForm byte)
CMD_GFORM_NAMES: dict[int, str] = {
    1: "CODE",
    2: "DATA",
    3: "EXTRA",
    4: "STACK",
    5: "AUX1",
    6: "AUX2",
    7: "AUX3",
    8: "AUX4_FIXUP",
    9: "SHARED_CODE",
}


@dataclass(frozen=True)
class PrlImage:
    """Parsed CP/M-80 / MP/M-II .PRL page-relocatable executable."""

    code_size: int
    bss_size: int
    code: bytes
    reloc_bitmap: bytes

    def relocate_to_page(self, target_page: int) -> bytes:
        """Relocate page-base addresses using the 1-bit-per-byte MSB-first bitmap."""
        if not (0 <= target_page <= 0xFF):
            raise ValueError("CP/M-80 target page must be in 0x00..0xFF")
        delta = (target_page - 1) & 0xFF  # .PRL images are linked at base page 0x0100
        out = bytearray(self.code)
        for idx in range(self.code_size):
            byte_i = idx // 8
            bit_mask = 0x80 >> (idx % 8)
            if byte_i < len(self.reloc_bitmap) and (self.reloc_bitmap[byte_i] & bit_mask):
                out[idx] = (out[idx] + delta) & 0xFF
        return bytes(out)


def build_prl_image(code: bytes, reloc_offsets: set[int], bss_size: int = 0) -> bytes:
    """Build a valid synthetic CP/M-80 .PRL binary (256B header + code + bitmap)."""
    n = len(code)
    header = bytearray(256)
    struct.pack_into("<H", header, 1, n)
    struct.pack_into("<H", header, 4, bss_size)
    bmap_len = (n + 7) // 8
    bmap = bytearray(bmap_len)
    for off in reloc_offsets:
        if 0 <= off < n:
            bmap[off // 8] |= 0x80 >> (off % 8)
    return bytes(header + code + bmap)


def parse_prl_image(raw: bytes) -> PrlImage:
    """Parse a CP/M-80 .PRL binary verifying header and relocation bitmap size."""
    if len(raw) < 256:
        raise ValueError("PRL binary shorter than 256-byte header")
    (code_size,) = struct.unpack_from("<H", raw, 1)
    (bss_size,) = struct.unpack_from("<H", raw, 4)
    bmap_len = (code_size + 7) // 8
    needed = 256 + code_size + bmap_len
    if len(raw) < needed:
        raise ValueError(f"PRL truncated: have {len(raw)} bytes, need {needed}")
    code = raw[256 : 256 + code_size]
    bmap = raw[256 + code_size : 256 + code_size + bmap_len]
    return PrlImage(code_size=code_size, bss_size=bss_size, code=code, reloc_bitmap=bmap)


@dataclass(frozen=True)
class CmdGroupDescriptor:
    """Single 9-byte CP/M-86 .CMD header group descriptor."""

    g_form: int
    g_length_paras: int
    a_base: int
    g_min_paras: int
    g_max_paras: int

    @property
    def name(self) -> str:
        return CMD_GFORM_NAMES.get(self.g_form, f"UNKNOWN_{self.g_form}")


@dataclass(frozen=True)
class CmdImage:
    """Parsed CP/M-86 .CMD executable header & group payloads."""

    groups: tuple[CmdGroupDescriptor, ...]
    payloads: dict[int, bytes]

    def validate_for_gsx_pload(self) -> tuple[bool, str]:
        """Validate GSX-86 PLoad invariants (code group required, no absolute/shared groups)."""
        has_code = False
        for g in self.groups:
            if g.g_form == 1:
                has_code = True
            if g.a_base != 0:
                return False, f"absolute group forbidden by GSX PLoad (group={g.name}, abase={g.a_base:#x})"
            if g.g_form == 9:
                return False, "MP/M shared code group forbidden by GSX PLoad"
        if not has_code:
            return False, "missing required CODE group (GForm=1)"
        return True, "ok"

    def entry_offset(self) -> int:
        """GSX-86 PLoad rule: offset 0x0000 if DATA group present, else 0x0100."""
        has_data = any(g.g_form == 2 for g in self.groups)
        return 0x0000 if has_data else 0x0100


def build_cmd_image(groups_and_data: list[tuple[int, bytes, int]]) -> bytes:
    """Build a canonical CP/M-86 .CMD binary from [(g_form, payload_bytes, a_base), ...]."""
    if not (1 <= len(groups_and_data) <= 8):
        raise ValueError("CP/M-86 .CMD header supports 1..8 group descriptors")
    header = bytearray(128)
    body = bytearray()
    for idx, (g_form, data, a_base) in enumerate(groups_and_data):
        padded = data + b"\x00" * ((16 - (len(data) % 16)) % 16)
        paras = len(padded) // 16
        struct.pack_into("<BHHHH", header, idx * 9, g_form, paras, a_base, paras, paras)
        body.extend(padded)
    return bytes(header + body)


def parse_cmd_image(raw: bytes) -> CmdImage:
    """Parse a CP/M-86 .CMD binary header and group payloads."""
    if len(raw) < 128:
        raise ValueError("CMD binary shorter than 128-byte header")
    groups: list[CmdGroupDescriptor] = []
    payloads: dict[int, bytes] = {}
    pos = 128
    for idx in range(8):
        g_form, g_len, a_base, g_min, g_max = struct.unpack_from("<BHHHH", raw, idx * 9)
        if g_form == 0:
            break
        nbytes = g_len * 16
        if pos + nbytes > len(raw):
            raise ValueError(f"CMD group {idx} payload exceeds file length")
        groups.append(CmdGroupDescriptor(g_form, g_len, a_base, g_min, g_max))
        payloads[g_form] = raw[pos : pos + nbytes]
        pos += nbytes
    return CmdImage(groups=tuple(groups), payloads=payloads)


def simulate_unrun_fixup(
    cmd: CmdImage,
    fixups: list[tuple[int, int, int]],
    segment_bases: dict[int, int],
) -> dict[str, Any]:
    """Clean-room UNRUN Aux4 large-model fixup simulator.

    Each fixup tuple is (target_group_form, byte_offset, ref_group_form).
    Adds segment_bases[ref_group_form] to the 16-bit little-endian segment word
    at target_group[byte_offset], returning patched payloads + Aux4 fixup table.
    """
    patched = {gf: bytearray(buf) for gf, buf in cmd.payloads.items()}
    aux4_table = bytearray()
    applied = 0
    for tgt_g, off, ref_g in fixups:
        if tgt_g not in patched:
            raise ValueError(f"fixup target group {tgt_g} not in CMD")
        if ref_g not in segment_bases:
            raise ValueError(f"missing segment base for group {ref_g}")
        buf = patched[tgt_g]
        if off < 0 or off + 2 > len(buf):
            raise ValueError(f"fixup offset {off} out of bounds for group {tgt_g}")
        (old_val,) = struct.unpack_from("<H", buf, off)
        new_val = (old_val + segment_bases[ref_g]) & 0xFFFF
        struct.pack_into("<H", buf, off, new_val)
        # Compact 4-byte Aux4 relocation entry: (tgt_g, ref_g, offset_u16)
        aux4_table.extend(struct.pack("<BBH", tgt_g, ref_g, off))
        applied += 1
    return {
        "fixups_applied": applied,
        "aux4_bytes": bytes(aux4_table),
        "patched_groups": {gf: bytes(b) for gf, b in patched.items()},
    }


@dataclass(frozen=True)
class OmfRecord:
    """Single parsed Intel OMF-86 object module record."""

    rec_type: int
    name: str
    length: int
    payload: bytes
    checksum: int
    checksum_ok: bool


def build_omf_record(rec_type: int, payload: bytes) -> bytes:
    """Build an Intel OMF-86 record with valid modulo-256 checksum byte."""
    rec_len = len(payload) + 1  # payload + checksum byte
    hdr = struct.pack("<BH", rec_type & 0xFF, rec_len)
    body = hdr + payload
    chk = (-sum(body)) & 0xFF
    return body + bytes([chk])


def parse_omf_stream(raw: bytes) -> list[OmfRecord]:
    """Parse a sequence of Intel OMF-86 records verifying every modulo-256 checksum."""
    records: list[OmfRecord] = []
    pos = 0
    while pos < len(raw):
        if pos + 3 > len(raw):
            raise ValueError(f"truncated OMF header at byte {pos}")
        rec_type, rec_len = struct.unpack_from("<BH", raw, pos)
        if rec_len < 1 or pos + 3 + rec_len > len(raw):
            raise ValueError(f"invalid OMF record length {rec_len} at byte {pos}")
        chunk = raw[pos : pos + 3 + rec_len]
        payload = raw[pos + 3 : pos + 3 + rec_len - 1]
        chk = raw[pos + 3 + rec_len - 1]
        ok = (sum(chunk) & 0xFF) == 0
        records.append(
            OmfRecord(
                rec_type=rec_type,
                name=OMF_NAMES.get(rec_type, f"OMF_{rec_type:02X}"),
                length=rec_len,
                payload=payload,
                checksum=chk,
                checksum_ok=ok,
            )
        )
        pos += 3 + rec_len
    return records
