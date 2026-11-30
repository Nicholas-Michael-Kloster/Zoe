"""Unit tests for GEOS64.SYS hardening, pure-Python D64/CVT/MOS 6502 verifiers, and release bundle."""

from __future__ import annotations

import json
from pathlib import Path
import struct
import sys

import pytest

from guiai.gem import zoe_gem_os
from guiai.gem.zoe_gem_os import (
    verify_c64_prg_6502,
    verify_d64_image,
    verify_geos64_static,
    verify_geos_cvt,
)
from guiai.gem.zoe_gem_os.geos64 import (
    VicIIFramebuffer,
    build_d64_image,
    build_geos_cvt,
    build_geos_gem_bundle,
    build_geos_icon_24x21,
    build_real_c64_prg,
    build_zoe_geos_gem_screen,
)
from guiai.gem.zoe_gem_os.refine import audit_python_file

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = REPO_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import verify_zoe_gem_os_suite  # noqa: E402


def _d64_offset(track: int, sector: int) -> int:
    spt = [0] + [21] * 17 + [19] * 7 + [18] * 6 + [17] * 5
    acc = sum(spt[1:track]) + sector
    return acc * 256


def _forge_canonical_artifacts() -> tuple[VicIIFramebuffer, bytes, bytes, bytes, bytes]:
    fb, gs = build_zoe_geos_gem_screen()
    icon = build_geos_icon_24x21()
    prg = build_real_c64_prg(fb)
    cvt = build_geos_cvt(icon, gs)
    d64 = build_d64_image([("ZOE-GEM", 0x82, prg), ("ZOE.CVT", 0x83, cvt)])
    return fb, gs, prg, cvt, d64


# ---------------------------------------------------------------------------
# 1. Pure-Python .D64 Parser & Verifier Tests
# ---------------------------------------------------------------------------


def test_verify_d64_image_valid_zoe_disk() -> None:
    _, _, prg, cvt, d64 = _forge_canonical_artifacts()
    rep = verify_d64_image(d64)
    assert rep["ok"] is True
    assert rep["d64_bytes"] == 174848
    assert rep["disk_name"] == "ZOE GEOS+GEM 64 "
    assert rep["disk_id"] == "ZG"
    assert rep["dos_type"] == "2A"
    assert rep["geos_signature"] == "GEOS format V1.0"
    assert rep["bam_free_sectors"] == 584
    assert rep["allocated_sectors"] == 99
    assert rep["file_count"] == 2
    assert rep["files"]["ZOE-GEM"]["sectors"] == 93
    assert rep["files"]["ZOE-GEM"]["bytes"] == 23553
    assert rep["files"]["ZOE.CVT"]["sectors"] == 4
    assert rep["files"]["ZOE.CVT"]["bytes"] == 1016
    assert "payload" not in rep["files"]["ZOE-GEM"]
    json.dumps(rep)

    rep_with = verify_d64_image(d64, include_payloads=True)
    assert rep_with["files"]["ZOE-GEM"]["payload"] == prg
    assert rep_with["files"]["ZOE.CVT"]["payload"] == cvt


def test_verify_d64_image_rejects_corrupt_sizes_and_types() -> None:
    _, _, _, _, d64 = _forge_canonical_artifacts()
    with pytest.raises(ValueError, match="bytes"):
        verify_d64_image("not-bytes")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="size"):
        verify_d64_image(d64[:-1])
    with pytest.raises(ValueError, match="size"):
        verify_d64_image(d64 + b"0")


def test_verify_d64_image_rejects_corrupt_bam_and_signatures() -> None:
    _, _, _, _, d64 = _forge_canonical_artifacts()
    bam_off = _d64_offset(18, 0)

    bad_hdr = bytearray(d64)
    bad_hdr[bam_off] = 17
    with pytest.raises(ValueError, match="BAM header"):
        verify_d64_image(bytes(bad_hdr))

    bad_sig = bytearray(d64)
    bad_sig[bam_off + 0xAD] = ord("X")
    with pytest.raises(ValueError, match="GEOS format"):
        verify_d64_image(bytes(bad_sig))

    bad_cnt = bytearray(d64)
    bad_cnt[bam_off + 4] = 1  # Track 1 free count mismatch vs bitmap
    with pytest.raises(ValueError, match="popcount"):
        verify_d64_image(bytes(bad_cnt))

    bad_unused = bytearray(d64)
    bad_unused[bam_off + 4 + 3] = 0x80  # Unused high bit on track 1 (21 sectors)
    with pytest.raises(ValueError, match="unused high bits"):
        verify_d64_image(bytes(bad_unused))


def test_verify_d64_image_rejects_bam_mismatch_cycles_crosslinks_and_oob() -> None:
    _, _, _, _, d64 = _forge_canonical_artifacts()
    bam_off = _d64_offset(18, 0)
    dir_off = _d64_offset(18, 1)

    # Mark an allocated sector (Track 1, Sector 0) as free in BAM (and bump free count)
    bad_bam_free = bytearray(d64)
    bad_bam_free[bam_off + 4] += 1
    bad_bam_free[bam_off + 4 + 1] |= 0x01
    with pytest.raises(ValueError, match="BAM vs chain mismatch"):
        verify_d64_image(bytes(bad_bam_free))

    # Mark a free sector (Track 20, Sector 0) as allocated in BAM without any file chain
    orphan_bam = bytearray(d64)
    t20_off = bam_off + 4 + (20 - 1) * 4
    orphan_bam[t20_off] -= 1
    orphan_bam[t20_off + 1] &= 0xFE
    with pytest.raises(ValueError, match="BAM vs chain mismatch"):
        verify_d64_image(bytes(orphan_bam))

    # Cycle inside ZOE-GEM sector chain: (1,1) -> (1,0)
    cyc = bytearray(d64)
    s11_off = _d64_offset(1, 1)
    cyc[s11_off] = 1
    cyc[s11_off + 1] = 0
    with pytest.raises(ValueError, match="cycle or cross-link"):
        verify_d64_image(bytes(cyc))

    # Cross-link: point ZOE.CVT start sector to (1, 0)
    xlink = bytearray(d64)
    eo2 = dir_off + 32 + 2
    xlink[eo2 + 1] = 1
    xlink[eo2 + 2] = 0
    with pytest.raises(ValueError, match="cycle or cross-link"):
        verify_d64_image(bytes(xlink))

    # OOB track in chain
    oob = bytearray(d64)
    oob[_d64_offset(1, 0)] = 36
    oob[_d64_offset(1, 0) + 1] = 0
    with pytest.raises(ValueError, match="out of bounds"):
        verify_d64_image(bytes(oob))

    # Invalid last-sector byte pointer (ns == 0)
    bad_ns = bytearray(d64)
    last_off = _d64_offset(5, 8)
    assert bad_ns[last_off] == 0
    bad_ns[last_off + 1] = 0
    with pytest.raises(ValueError, match="last-sector byte pointer"):
        verify_d64_image(bytes(bad_ns))

    # Declared sector count mismatch
    bad_decl = bytearray(d64)
    struct.pack_into("<H", bad_decl, dir_off + 2 + 28, 94)
    with pytest.raises(ValueError, match="sector count mismatch"):
        verify_d64_image(bytes(bad_decl))

    # Missing required Zoe entry
    other_d64 = build_d64_image([("OTHER.PRG", 0x82, b"ABCD")])
    assert verify_d64_image(other_d64, require_zoe_entries=False)["ok"] is True
    with pytest.raises(ValueError, match="ZOE-GEM"):
        verify_d64_image(other_d64, require_zoe_entries=True)


# ---------------------------------------------------------------------------
# 2. Pure-Python .CVT Parser & Verifier Tests
# ---------------------------------------------------------------------------


def test_verify_geos_cvt_valid_and_negative_cases() -> None:
    _, _, _, cvt, _ = _forge_canonical_artifacts()
    rep = verify_geos_cvt(cvt)
    assert rep["ok"] is True
    assert rep["cvt_bytes"] == 1016
    assert rep["blocks"] == 4
    assert rep["dir_name"] == "ZOE-GEOS+GEM"
    assert rep["magic"] == "PRG formatted GEOS file V1.0"
    assert rep["icon_bytes"] == 63
    assert 0 < rep["icon_set_pixels"] < 24 * 21
    assert rep["gstring_bytes"] == 47
    assert [op["op"] for op in rep["graphics_opcodes"]] == [0x05, 0x01, 0x03, 0x05, 0x01, 0x03, 0x07, 0x06, 0x00]
    assert rep["texts"] == ["ZOE GEOS+GEM V1.0"]
    json.dumps(rep)

    with pytest.raises(ValueError, match="bytes"):
        verify_geos_cvt(123)  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="length"):
        verify_geos_cvt(cvt[:-1])
    with pytest.raises(ValueError, match="length"):
        verify_geos_cvt(cvt[:508])
    with pytest.raises(ValueError, match="1016"):
        verify_geos_cvt(cvt + b"\xAA" * 254)

    bad_sig = bytearray(cvt)
    bad_sig[30] = ord("X")
    with pytest.raises(ValueError, match="signature"):
        verify_geos_cvt(bytes(bad_sig))

    zero_icon = bytearray(cvt)
    zero_icon[254 + 3 : 254 + 66] = bytes(63)
    with pytest.raises(ValueError, match="icon pixel count"):
        verify_geos_cvt(bytes(zero_icon))

    bad_load = bytearray(cvt)
    struct.pack_into("<H", bad_load, 254 + 69, 0x0500)
    with pytest.raises(ValueError, match="addresses"):
        verify_geos_cvt(bytes(bad_load))

    bad_vlir = bytearray(cvt)
    bad_vlir[508 + 1] = 10
    with pytest.raises(ValueError, match="VLIR"):
        verify_geos_cvt(bytes(bad_vlir))

    bad_sentinel = bytearray(cvt)
    bad_sentinel[508 + 2] = 0x01
    with pytest.raises(ValueError, match="unused VLIR"):
        verify_geos_cvt(bytes(bad_sentinel))

    # Unknown GraphicsString opcode 0x09
    bad_op = bytearray(cvt)
    bad_op[762] = 0x09
    with pytest.raises(ValueError, match="Unknown GEOS GraphicsString opcode"):
        verify_geos_cvt(bytes(bad_op))

    # OOB GraphicsString coordinates (x=400 >= 320)
    oob_xy = bytearray(cvt)
    struct.pack_into("<HB", oob_xy, 762 + 3, 400, 16)
    with pytest.raises(ValueError, match="Out-of-bounds"):
        verify_geos_cvt(bytes(oob_xy))

    # Unterminated ESC_PUTSTRING (overwrite trailing NUL of string + END)
    no_nul = bytearray(cvt)
    no_nul[762 + 45] = ord("X")
    no_nul[762 + 46] = ord("Y")
    with pytest.raises(ValueError, match="Unterminated"):
        verify_geos_cvt(bytes(no_nul))


# ---------------------------------------------------------------------------
# 3. Pure-Python 14-Opcode MOS 6502 Subset Execution Verifier Tests
# ---------------------------------------------------------------------------


def test_verify_c64_prg_6502_valid_execution() -> None:
    fb, _, prg, _, _ = _forge_canonical_artifacts()
    rep = verify_c64_prg_6502(prg)
    assert rep["ok"] is True
    assert rep["load_addr"] == 0x0801
    assert rep["sys_entry"] == 0x080D
    assert rep["steps"] == 37071
    assert rep["idle_loop_pc"] == 0x08B7
    assert rep["registers"] == {"a": 0x11, "x": 0, "y": 0, "n": 0, "z": 0, "i": 0}
    assert rep["screen_color_bytes"] == 1000
    assert rep["bitmap_bytes"] == 8000
    assert rep["vic_ii"] == {"$D011": "0x3B", "$D018": "0x18", "$D020": "0x06", "$D021": "0x0F"}
    assert rep["sid_voices_active"] == 3
    assert rep["sid_master_volume"] == 15
    assert rep["irq_friendly_idle"] is True
    assert len(rep["opcodes_executed"]) == 14
    json.dumps(rep)
    assert len(fb.screen) == 1000 and len(fb.bitmap) == 8000


def test_verify_c64_prg_6502_traps_on_headers_opcodes_and_writes() -> None:
    _, _, prg, _, _ = _forge_canonical_artifacts()

    assert len(prg) == 23553
    assert verify_c64_prg_6502(prg)["ok"] is True
    assert verify_c64_prg_6502(prg + bytes(63489 - len(prg)))["ok"] is True

    with pytest.raises(ValueError, match="length"):
        verify_c64_prg_6502(prg[:-1])
    for overflow_len in (63490, 65538):
        with pytest.raises(ValueError, match="length"):
            verify_c64_prg_6502(prg + bytes(overflow_len - len(prg)))

    bad_load = bytearray(prg)
    bad_load[0] = 0x00
    bad_load[1] = 0x09
    with pytest.raises(ValueError, match="load address"):
        verify_c64_prg_6502(bytes(bad_load))

    bad_stub = bytearray(prg)
    bad_stub[7] = ord("9")
    with pytest.raises(ValueError, match="BASIC stub"):
        verify_c64_prg_6502(bytes(bad_stub))

    # Disallowed / illegal opcodes at $080D (offset 14)
    for bad_op in (0xEA, 0x00, 0x02):
        tampered = bytearray(prg)
        tampered[14] = bad_op
        with pytest.raises(ValueError, match="unsupported or illegal opcode"):
            verify_c64_prg_6502(bytes(tampered))

    # Unpermitted writes via STA abs ($8D lo hi) at $080D
    for target in (0x0300, 0x080D, 0xD022, 0xD419, 0xE000):
        tampered = bytearray(prg)
        tampered[14:17] = bytes([0x8D, target & 0xFF, target >> 8])
        with pytest.raises(ValueError, match="unpermitted write"):
            verify_c64_prg_6502(bytes(tampered))

    # LDA (zp),Y with zp == $FF trap
    zp_wrap = bytearray(prg)
    zp_wrap[14:16] = bytes([0xB1, 0xFF])
    with pytest.raises(ValueError, match="wrap"):
        verify_c64_prg_6502(bytes(zp_wrap))

    # LDA (zp),Y OOB read at $8000 (outside [0x0801, prg_end))
    oob_read = bytearray(prg)
    oob_read[14:24] = bytes([0xA9, 0x00, 0x85, 0xFB, 0xA9, 0x80, 0x85, 0xFC, 0xB1, 0xFB])
    with pytest.raises(ValueError, match="out-of-bounds read"):
        verify_c64_prg_6502(bytes(oob_read))

    # Missing CLI before JMP $08B7 (replace CLI 0x58 with SEI 0x78 at offset 182)
    no_cli = bytearray(prg)
    assert no_cli[14 + (0x08B6 - 0x080D)] == 0x58
    no_cli[14 + (0x08B6 - 0x080D)] = 0x78
    with pytest.raises(ValueError, match="interrupts disabled"):
        verify_c64_prg_6502(bytes(no_cli))

    # Step budget exhausted
    with pytest.raises(ValueError, match="max_steps"):
        verify_c64_prg_6502(prg, max_steps=1000)

    # Tampered VIC-II border color ($D020 = 0x00 instead of 0x06)
    bad_vic = bytearray(prg)
    vic_idx = prg.index(bytes([0xA9, 0x06, 0x8D, 0x20, 0xD0]))
    bad_vic[vic_idx + 1] = 0x00
    with pytest.raises(ValueError, match="VIC-II postcondition"):
        verify_c64_prg_6502(bytes(bad_vic))

    # Zeroed SID voice gate ($D404 = 0x00)
    bad_sid = bytearray(prg)
    sid_idx = prg.index(bytes([0xA9, 0x11, 0x8D, 0x04, 0xD4]))
    bad_sid[sid_idx + 1] = 0x00
    with pytest.raises(ValueError, match="SID voice"):
        verify_c64_prg_6502(bytes(bad_sid))

    # Zeroed screen/bitmap payload PRG
    blank_fb = VicIIFramebuffer(default_fg=0, default_bg=0)
    blank_prg = build_real_c64_prg(blank_fb)
    with pytest.raises(ValueError, match="all zero"):
        verify_c64_prg_6502(blank_prg)


# ---------------------------------------------------------------------------
# 4. geos64.py Hardening, Symlink/Traversal Rejection & Release Bundle Tests
# ---------------------------------------------------------------------------


def test_framebuffer_and_builder_hardening(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        VicIIFramebuffer(default_fg=True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        VicIIFramebuffer(default_fg=16)

    fb = VicIIFramebuffer()
    # Extreme / reversed coordinates must return cleanly without hanging
    fb.set_rect_color(10, 10, 5, 5, 1, 2)
    fb.fill_rect(-10**9, -10**9, 10**9, 10**9, on=True)
    fb.frame_rect(-5000, -5000, 5000, 5000, on=False)
    fb.draw_line(-10**9, -10**9, 10**9, 10**9, on=True)
    fb.draw_line(400, 10, 500, 50, on=True)

    # to_png validation
    for bad_scale in (0, 17, True, -1):
        with pytest.raises(ValueError):
            fb.to_png(tmp_path / "x.png", scale=bad_scale)  # type: ignore[arg-type]

    for bad_path in ("", "   ", "bad\x00.png".replace("\\x00", "\0"), "../escape.png"):
        with pytest.raises(ValueError):
            fb.to_png(bad_path)  # type: ignore[arg-type]

    # Symlink rejection
    real_dir = tmp_path / "real_dir"
    real_dir.mkdir()
    sym_dir = tmp_path / "sym_dir"
    sym_dir.symlink_to(real_dir)
    with pytest.raises(ValueError, match="symlink"):
        fb.to_png(sym_dir / "out.png")
    with pytest.raises(ValueError, match="symlink"):
        build_geos_gem_bundle(sym_dir)
    with pytest.raises(ValueError, match="symlink"):
        verify_geos64_static(sym_dir)
    with pytest.raises(ValueError, match="traversal"):
        verify_geos64_static(Path("../outside"))

    nested_png = tmp_path / "nested" / "sub" / "preview.png"
    assert fb.to_png(nested_png, scale=2) is True
    assert nested_png.is_file()

    # Builder validations
    with pytest.raises(ValueError):
        build_real_c64_prg("not-a-fb")  # type: ignore[arg-type]
    mutated_screen_fb = VicIIFramebuffer()
    mutated_screen_fb.screen = [256] * 1000  # type: ignore[assignment]
    with pytest.raises(ValueError, match="bytes or bytearray"):
        build_real_c64_prg(mutated_screen_fb)
    mutated_bitmap_fb = VicIIFramebuffer()
    mutated_bitmap_fb.bitmap = [256] * 8000  # type: ignore[assignment]
    with pytest.raises(ValueError, match="bytes or bytearray"):
        build_real_c64_prg(mutated_bitmap_fb)
    with pytest.raises(ValueError):
        build_geos_cvt(b"short", b"\x00")
    with pytest.raises(ValueError):
        build_geos_cvt(bytes(63), b"")
    with pytest.raises(ValueError):
        build_geos_cvt(bytes(63), bytes(254))
    with pytest.raises(ValueError, match="at most 8"):
        build_d64_image([(f"F{i}", 0x82, b"X") for i in range(9)])
    with pytest.raises(ValueError, match="664"):
        build_d64_image([("BIG", 0x82, bytes(665 * 254))])
    with pytest.raises(ValueError, match="non-empty"):
        build_d64_image([("EMPTY", 0x82, b"")])
    with pytest.raises(ValueError, match="ASCII"):
        build_d64_image([("ZOEé", 0x82, b"A")])


def test_release_folder_and_suite_exports(tmp_path: Path) -> None:
    for sym in ("verify_d64_image", "verify_geos_cvt", "verify_c64_prg_6502"):
        assert sym in zoe_gem_os.__all__
        assert hasattr(zoe_gem_os, sym)

    geos = verify_geos64_static(tmp_path / "geos_static")
    assert geos["ok"] is True
    assert geos["d64_verified"] is True
    assert geos["cvt_verified"] is True
    assert geos["prg_6502_verified"] is True
    assert geos["prg_steps"] == 37071
    assert geos["prg_idle_loop_pc"] == 0x08B7
    json.dumps(geos)

    rel_dir = REPO_ROOT / "evidence/geos64-release"
    assert (rel_dir / "ZOE_C64.PRG").is_file()
    assert (rel_dir / "ZOE_GEOS.CVT").is_file()
    assert (rel_dir / "ZOE_GEOS_GEM.D64").is_file()
    assert (rel_dir / "zoe_geos_gem_c64_preview.png").is_file()
    assert (rel_dir / "zoe_geos_gem_manifest.json").is_file()
    assert (rel_dir / "README.md").is_file()

    assert verify_c64_prg_6502((rel_dir / "ZOE_C64.PRG").read_bytes())["ok"] is True
    assert verify_geos_cvt((rel_dir / "ZOE_GEOS.CVT").read_bytes())["ok"] is True
    assert verify_d64_image((rel_dir / "ZOE_GEOS_GEM.D64").read_bytes())["ok"] is True

    from PIL import Image
    with Image.open(rel_dir / "zoe_geos_gem_c64_preview.png") as im:
        assert im.size == (960, 600)

    readme_txt = (rel_dir / "README.md").read_text(encoding="utf-8")
    assert "7805" in readme_txt and "1980s" in readme_txt
    assert "SD2IEC" in readme_txt and "1541 Ultimate-II+" in readme_txt
    assert "Pi1541" in readme_txt and "Kung Fu Flash" in readme_txt
    assert "\u2014" not in readme_txt

    suite_rep = verify_zoe_gem_os_suite.run_suite(write_report=False)
    assert suite_rep["passed"] is True
    assert suite_rep["checks_passed"] == 10
    chk10 = suite_rep["checks"][9]
    assert chk10["name"] == "10_geos64_hal_and_refine_contracts"
    assert chk10["ok"] is True
    assert "d64=True" in chk10["detail"] and "cvt=True" in chk10["detail"] and "6502=True" in chk10["detail"]

    audit = audit_python_file(REPO_ROOT / "guiai-lab/guiai/gem/zoe_gem_os/geos64.py", max_vg=25)
    assert audit["ok"] is True
    assert audit["max_vg"] <= 25
    assert audit["em_dash_count"] == 0
