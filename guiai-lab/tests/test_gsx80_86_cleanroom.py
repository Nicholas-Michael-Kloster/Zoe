"""Comprehensive clean-room test suite for guiai.gem.gsx80_86 (all 10 subsystems + C99 FFI)."""

from __future__ import annotations

from pathlib import Path
import random
import struct

import pytest

from guiai.gem import seasip_gem
from guiai.gem.gsx80_86 import CONSTITUTIONAL_INVARIANTS
from guiai.gem.gsx80_86.access10 import Access10Emulator, MODE_ALPHA, MODE_GIN
from guiai.gem.gsx80_86.cpm_tools import (
    OMF_LEDATA,
    OMF_MODEND,
    OMF_THEADR,
    build_cmd_image,
    build_omf_record,
    build_prl_image,
    parse_cmd_image,
    parse_omf_stream,
    parse_prl_image,
    simulate_unrun_fixup,
)
from guiai.gem.gsx80_86.drivers import (
    DRIVER_FAMILY_CATALOG,
    Hp7470PlotterDriver,
    Mx80RasterPrinterDriver,
    NdcSvgDriver,
    SkeletonVerifierDriver,
    Tek4014Driver,
    encode_tek4014_xy,
)
from guiai.gem.gsx80_86.gdos import (
    ASSIGN_ERR_DRIVER_MISSING,
    ASSIGN_ERR_ID_NOT_FOUND,
    ASSIGN_ERR_SYNTAX,
    AssignSysError,
    BDOS_GSX_CALL,
    COMM_RX_STATUS,
    COMM_TX_STATUS,
    FUNC_BIND_DIRECT,
    FUNC_BIND_INDIRECT,
    FUNC_DISPATCH_DRIVER,
    FUNC_KILL_LAYER,
    FUNC_PASS_THROUGH,
    FUNC_RETURN_LAYER_PTR,
    FUNC_RETURN_MAX_LAYER,
    Gsx80BdosTrap,
    Gsx86GdosRuntime,
    INT_CPM86_BDOS,
    parse_assign_sys,
)
from guiai.gem.gsx80_86.gks_kernel import (
    ESCAPE_TABLE,
    GDP_ARC,
    GDP_BAR,
    GDP_CIRCLE,
    GDP_PIE_SLICE,
    GDP_TABLE,
    GKCL,
    GKOP,
    GSX_OPCODE_TABLE,
    GksKernel,
    GksStateError,
    OP_POLYLINE,
    SGOP,
    WSAC,
    WSOP,
)
from guiai.gem.gsx80_86.halbwachs_guard import HalbwachsGsxWrapper
from guiai.gem.gsx80_86.hershey import HersheyFontEngine, pack_font_table_binary
from guiai.gem.gsx80_86.muldiv import (
    DeviceViewport,
    MulDivOverflowError,
    NDC_MAX,
    cohen_sutherland_clip_int,
    muldiv_u16,
)
from guiai.gem.gsx80_86.native.ffi import load_native_core
from guiai.gem.gsx80_86.plot_graph import DrGraphSpec, GraphCurve, render_dr_graph


def test_constitutional_invariants_preserved() -> None:
    assert CONSTITUTIONAL_INVARIANTS == {
        "advisory_only": True,
        "clinical_action_authorized": False,
        "cure_claim": False,
        "wet_lab_validation_required": True,
        "sentience_claimed": False,
        "zoe_clone_claimed": False,
        "l5_agi_qualified": False,
    }


def test_muldiv_and_c99_bit_exact_parity() -> None:
    native = load_native_core(auto_build=True)
    rng = random.Random(19830331)

    # Boundary tests + overflow detection
    assert muldiv_u16(32767, 639, 32767) == 639
    assert native.muldiv_u16(32767, 639, 32767) == (0, 639)
    with pytest.raises(MulDivOverflowError):
        muldiv_u16(100, 100, 0)
    assert native.muldiv_u16(100, 100, 0)[0] == -1
    with pytest.raises(MulDivOverflowError):
        muldiv_u16(32767, 32767, 1)
    assert native.muldiv_u16(32767, 32767, 1)[0] == -2

    # 300 randomized Python <-> C99 MulDiv parity vectors
    for _ in range(300):
        a = rng.randint(0, 65535)
        b = rng.randint(0, 65535)
        d = rng.randint(0, 65535)
        rc, q_c = native.muldiv_u16(a, b, d)
        if d == 0:
            assert rc == -1
            with pytest.raises(MulDivOverflowError):
                muldiv_u16(a, b, d)
        elif ((a * b) >> 16) >= d:
            assert rc == -2
            with pytest.raises(MulDivOverflowError):
                muldiv_u16(a, b, d)
        else:
            assert rc == 0
            assert q_c == muldiv_u16(a, b, d)

    # 200 randomized Python <-> C99 Cohen-Sutherland integer clipper parity vectors
    for _ in range(200):
        x0, y0 = rng.randint(-5000, 38000), rng.randint(-5000, 38000)
        x1, y1 = rng.randint(-5000, 38000), rng.randint(-5000, 38000)
        py_seg = cohen_sutherland_clip_int(x0, y0, x1, y1, 0, 0, NDC_MAX, NDC_MAX)
        c_seg = native.cohen_sutherland_clip(x0, y0, x1, y1, 0, 0, NDC_MAX, NDC_MAX)
        assert py_seg == c_seg
        if py_seg is not None:
            for v in py_seg:
                assert 0 <= v <= NDC_MAX

    # Tektronix 4014 10-bit bijection parity (Python <-> C99)
    for x in (0, 1, 31, 32, 511, 779, 1023):
        for y in (0, 1, 31, 32, 511, 779, 1023):
            b_py = encode_tek4014_xy(x, y)
            b_c = native.tek4014_encode_xy(x, y)
            assert b_py == b_c
            assert native.tek4014_decode_xy(b_c) == (x, y)

    # GKS draw-allowed parity
    for st in (GKCL, GKOP, WSOP, WSAC, SGOP):
        for op in range(1, 34):
            c_ok = native.gks_draw_allowed(st, op)
            if 6 <= op <= 11:
                assert c_ok == (st in (WSAC, SGOP))


def test_gdos_gsx80_bdos115_and_gsx86_layered_dispatch() -> None:
    assign_text = """
    ; Clean-room ASSIGN.SYS test table
    01 DDIBM.PRL    ; IBM Monochrome
    11 DD7470.PRL   ; HP 7470A Plotter
    21 DD4012.PRL   ; Tektronix 4012
    """
    table = parse_assign_sys(assign_text, default_ext="PRL")
    assert set(table.keys()) == {1, 11, 21}
    assert len(table[1].filespec.to_fcb9()) == 9

    # Reject wildcards and path traversal
    for bad in ("01 *.PRL", "01 DD?.PRL", "01 ../EVIL.PRL", "01 Z:IBM.PRL"):
        with pytest.raises(AssignSysError) as ei:
            parse_assign_sys(bad)
        assert ei.value.ah_code == ASSIGN_ERR_SYNTAX

    # GSX-80 BDOS #115 trap + dynamic swap on OPEN_WORKSTATION
    drv_skel = SkeletonVerifierDriver()
    drv_hp = Hp7470PlotterDriver()
    drv_tek = Tek4014Driver()
    gsx80 = Gsx80BdosTrap(table, {"DDIBM": drv_skel, "DD7470": drv_hp, "DD4012": drv_tek}, default_ws_id=1)
    assert gsx80.bdos_call(9)["trapped"] is False  # non-GSX forwarded to BDOS
    r1 = gsx80.bdos_call(BDOS_GSX_CALL, contrl=[1, 0, 0, 10, 0, 0], intin=[11, 1, 1, 1, 1, 1, 1, 1, 1, 1])
    assert r1["trapped"] and r1["driver"] == "HP7470A"
    assert gsx80.swap_log[-1] == (11, "DD7470.PRL")

    # GSX-86 INT 0xE0 layered dispatch (CH[7..4]=Layer, CH[3..0]=Func)
    gdos = Gsx86GdosRuntime(
        max_layers=6,
        assign_sys_text="01 DDIBM.CMD\n11 DD7470.CMD\n99 MISSING.CMD\n",
        driver_registry={"DDIBM": drv_skel, "DD7470": drv_hp},
    )
    assert gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, FUNC_RETURN_MAX_LAYER)["max_layers"] == 6
    # Layer 2 indirect bind -> success
    b_ok = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (2 << 4) | FUNC_BIND_INDIRECT, dx=11)
    assert b_ok["ok"] and b_ok["driver"] == "HP7470A"
    # Missing ID -> AH=2
    b_noid = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (3 << 4) | FUNC_BIND_INDIRECT, dx=777)
    assert not b_noid["ok"] and b_noid["ah"] == ASSIGN_ERR_ID_NOT_FOUND
    # Missing driver -> AH=4
    b_nodrv = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (3 << 4) | FUNC_BIND_INDIRECT, dx=99)
    assert not b_nodrv["ok"] and b_nodrv["ah"] == ASSIGN_ERR_DRIVER_MISSING
    # Dispatch on bound layer 2
    d_res = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (2 << 4) | FUNC_DISPATCH_DRIVER, contrl=[1, 0, 0, 1, 0, 0], intin=[11])
    assert d_res["ok"] and len(d_res["intout"]) == 45
    # Return layer ptr & kill layer & preempt unbound passthrough
    ptr = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (2 << 4) | FUNC_RETURN_LAYER_PTR)
    assert ptr["layer_entry"]["bound_mode"] == "INDIRECT"
    gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (2 << 4) | FUNC_KILL_LAYER)
    pt_block = gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (2 << 4) | FUNC_PASS_THROUGH)
    assert not pt_block["ok"] and "PREEMPTED" in pt_block["error"]
    # Direct bind + Layer-1 Comm status
    assert gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (3 << 4) | FUNC_BIND_DIRECT, driver=drv_tek)["ok"]
    assert gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (1 << 4) | FUNC_PASS_THROUGH, bx=(COMM_TX_STATUS << 8))["ready"]
    assert not gdos.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (1 << 4) | FUNC_PASS_THROUGH, bx=(COMM_RX_STATUS << 8))["ready"]


def test_gks_kernel_automaton_and_seasip_stream_roundtrip() -> None:
    assert len(GSX_OPCODE_TABLE) == 33
    assert len(ESCAPE_TABLE) == 16
    assert len(GDP_TABLE) == 5

    k = GksKernel()
    svg = NdcSvgDriver(width=640, height=480)
    assert k.state == GKCL
    with pytest.raises(GksStateError):
        k.polyline_ndc([(0, 0), (1000, 1000)])

    k.open_gks()
    assert k.state == GKOP
    k.open_workstation(1, svg)
    assert k.state == WSOP
    with pytest.raises(GksStateError):
        k.polyline_ndc([(0, 0), (1000, 1000)])  # must activate workstation first!

    k.activate_workstation(1)
    assert k.state == WSAC
    k.create_segment(42)
    assert k.state == SGOP
    k.set_line_attrs(line_type=2, color=2)
    k.polyline_ndc([(1000, 1000), (15000, 20000), (30000, 10000)])
    k.gdp_ndc(GDP_BAR, (4000, 4000, 10000, 12000))
    k.gdp_ndc(GDP_CIRCLE, (20000, 20000), (3000,))
    k.gdp_ndc(GDP_ARC, (20000, 20000), (4000, 0, 1800))
    k.gdp_ndc(GDP_PIE_SLICE, (12000, 22000), (3500, 0, 900))
    k.graphic_text_ndc(2000, 29000, "GSX-86 VERIFIED")
    k.close_segment()
    assert k.state == WSAC
    assert len(k.segments[42]) > 0

    esc_cells = k.escape(1, 1)
    assert esc_cells["intout"] == [25, 80]
    k.escape(1, 11, intin=(5, 12))
    assert k.escape(1, 15)["intout"] == [5, 12]

    k.deactivate_workstation(1)
    assert k.state == WSOP
    k.close_workstation(1)
    assert k.state == GKOP
    k.close_gks()
    assert k.state == GKCL

    # Binary .gsx round-trip through Zoe's seasip_gem parser and clean-room executor
    blob = k.export_gsx_stream(driver_id=1)
    parsed = seasip_gem.parse_gsx_stream(blob)
    assert parsed["valid"] and parsed["max_ndc_coord"] <= NDC_MAX
    ex_svg = seasip_gem.execute_gsx_stream(blob, driver="svg")
    assert ex_svg["stream_valid"] and "<svg" in ex_svg["svg"]
    ex_mx80 = seasip_gem.execute_gsx_stream(blob, driver="mx80")
    assert ex_mx80["ink_pixels"] > 50 and ex_mx80["escp_bytes"] > 100


def test_hershey_binary_codec_and_stroke_rendering() -> None:
    tbl = pack_font_table_binary()
    eng = HersheyFontEngine(tbl)
    assert eng.nfonts == 1
    assert len(eng.decode_glyph_strokes("A")) == 2
    polys = eng.render_text_polylines("GSX-80/86!", 4000, 16000, hsize=90, vsize=90, rotation_deg=15.0)
    assert len(polys) >= 12
    for poly in polys:
        assert 2 <= len(poly) <= 20
        for x, y in poly:
            assert 0 <= x <= NDC_MAX and 0 <= y <= NDC_MAX


def test_45_driver_taxonomy_plot_graph_and_closed_loop_tek4014_access10() -> None:
    assert len(DRIVER_FAMILY_CATALOG) == 45
    assert len({d.code for d in DRIVER_FAMILY_CATALOG}) == 45

    # Closed-loop: DR Graph -> GksKernel -> Tek4014Driver -> GDOS Layer-1 Serial -> Access10Emulator -> GksKernel2 -> NdcSvgDriver
    k1 = GksKernel()
    tek = Tek4014Driver()
    hp = Hp7470PlotterDriver()
    mx80 = Mx80RasterPrinterDriver(width=240, height=160)
    k1.open_gks()
    k1.open_workstation(1, tek)
    k1.open_workstation(2, hp)
    k1.open_workstation(3, mx80)
    k1.activate_workstation(1)
    k1.activate_workstation(2)
    k1.activate_workstation(3)

    spec = DrGraphSpec(
        title="GSX-86 BENCHMARK",
        subtitle="CLEAN-ROOM PLOT",
        x_label="QUARTER",
        y_label="THROUGHPUT",
        curves=(
            GraphCurve("LINE-A", (10.0, 25.0, 18.0, 32.0), chart_type="line", color=2, error_bars=(1.5, 2.0, 1.0, 2.5)),
            GraphCurve("BAR-B", (8.0, 14.0, 22.0, 19.0), chart_type="bar", color=3),
        ),
    )
    stats = render_dr_graph(k1, spec)
    assert stats["curves"] == 2 and stats["points"] == 8
    assert "IN;SP1;" in hp.to_hpgl() and "PD" in hp.to_hpgl()
    assert mx80.ink_pixel_count() > 100 and mx80.to_pbm().startswith(b"P4\n240 160\n")

    # Pump Tek4014 wire stream through GSX-86 Layer-1 Comm into Access-10
    gdos = Gsx86GdosRuntime()
    gdos.channels[0].push_rx(bytes(tek.wire))
    k2 = GksKernel()
    svg_out = NdcSvgDriver(width=640, height=480)
    k2.open_gks()
    k2.open_workstation(1, svg_out)
    k2.activate_workstation(1)
    emu = Access10Emulator(kernel=k2, ws_id=1)
    pumped = emu.pump_from_gdos_comm(gdos, channel=0)
    assert pumped == len(tek.wire) and pumped > 50
    assert len(emu.vectors_drawn) >= 8
    assert any("GSX-86 BENCHMARK" in txt for _, _, txt in emu.alpha_chunks)

    # GIN crosshair mode round-trip over Layer-1 TX
    emu.feed_bytes(b"\x1B\x1A")
    assert emu.mode == MODE_GIN
    gin_rep = emu.send_gin_via_gdos_comm(gdos, "A", 512, 384, channel=0)
    assert emu.mode == MODE_ALPHA
    assert gdos.channels[0].drain_tx() == gin_rep and len(gin_rep) == 5


def test_cpm_prl_cmd_unrun_and_omf86_analyzers() -> None:
    # CP/M-80 .PRL relocation
    raw_prl = build_prl_image(bytes([0xC3, 0x00, 0x01, 0xC9]), reloc_offsets={2}, bss_size=32)
    prl = parse_prl_image(raw_prl)
    relocated = prl.relocate_to_page(0xD0)
    assert relocated == bytes([0xC3, 0x00, 0xD0, 0xC9])

    # CP/M-86 .CMD + PLoad validation + UNRUN fixup simulation
    code_bytes = struct.pack("<HHH", 0x9090, 0x0000, 0x0004) + b"\x90" * 10
    data_bytes = b"GSX86_CLEANROOM\x00"
    raw_cmd = build_cmd_image([(1, code_bytes, 0), (2, data_bytes, 0)])
    cmd = parse_cmd_image(raw_cmd)
    ok_pload, msg = cmd.validate_for_gsx_pload()
    assert ok_pload and msg == "ok" and cmd.entry_offset() == 0x0000

    res = simulate_unrun_fixup(cmd, fixups=[(1, 2, 2), (1, 4, 1)], segment_bases={1: 0x2000, 2: 0x2400})
    assert res["fixups_applied"] == 2 and len(res["aux4_bytes"]) == 8
    patched_c = res["patched_groups"][1]
    assert struct.unpack_from("<H", patched_c, 2)[0] == 0x2400
    assert struct.unpack_from("<H", patched_c, 4)[0] == 0x2004

    # Reject absolute or shared groups in PLoad
    bad_cmd = parse_cmd_image(build_cmd_image([(1, code_bytes, 0x0800)]))
    assert not bad_cmd.validate_for_gsx_pload()[0]

    # Intel OMF-86 record checksums
    omf_stream = (
        build_omf_record(OMF_THEADR, b"\x05GSX86")
        + build_omf_record(OMF_LEDATA, b"\x01\x00\x00\x90\xC3")
        + build_omf_record(OMF_MODEND, b"\x00")
    )
    recs = parse_omf_stream(omf_stream)
    assert [r.name for r in recs] == ["THEADR", "LEDATA", "MODEND"]
    assert all(r.checksum_ok for r in recs)


def test_halbwachs_verification_wrapper_invariants_and_receipt_chain() -> None:
    k = GksKernel()
    gdos = Gsx86GdosRuntime()
    guard = HalbwachsGsxWrapper(k, gdos)

    # Adversarial I1: draw in GKCL must be preempted
    v1 = guard.check_draw_opcode(OP_POLYLINE, (100, 100, 200, 200))
    assert not v1.allowed and "I1" in v1.preempted_reason

    k.open_gks()
    k.open_workstation(1, SkeletonVerifierDriver())
    k.activate_workstation(1)

    # Adversarial I2: coordinate > 32767 preempted
    v2 = guard.check_draw_opcode(OP_POLYLINE, (0, 0, 40000, 100))
    assert not v2.allowed and "I2" in v2.preempted_reason
    # Legal draw allowed
    v2_ok = guard.check_draw_opcode(OP_POLYLINE, (0, 0, 32767, 100))
    assert v2_ok.allowed

    # Adversarial I3: MulDiv overflow preempted
    v3_bad, q_none = guard.check_muldiv(32767, 32767, 1)
    assert not v3_bad.allowed and q_none is None
    v3_ok, q_val = guard.check_muldiv(32767, 1023, 32767)
    assert v3_ok.allowed and q_val == 1023

    # Adversarial I4: unbound layer 4 passthrough preempted
    v4 = guard.check_gdos_passthrough(4)
    assert not v4.allowed and "I4" in v4.preempted_reason

    # Adversarial I5: wildcard ASSIGN.SYS preempted
    v5 = guard.check_assign_sys("01 *.CMD\n")
    assert not v5.allowed and "I5" in v5.preempted_reason

    # I6: Cohen-Sutherland bounds preserved
    v6, seg = guard.check_clip(-1000, -1000, 40000, 40000, 0, 0, 32767, 32767)
    assert v6.allowed and seg == (0, 0, 32767, 32767)
    assert guard.all_invariants_ok
    assert guard.verify_receipt_chain()


def test_cleanroom_ip_and_em_dash_firewall() -> None:
    """Confirm zero proprietary DRI/GSS copyright headers or U+2014 dashes exist in package."""
    pkg_dir = Path(__file__).resolve().parents[1] / "guiai" / "gem" / "gsx80_86"
    forbidden = (
        "this material is confidential and is furnished under",
        "copyright (c) 1982 graphic software systems",
        "copyright (c) 1982 digital research",
        "copyright (c) 1983  graphic software systems",
        "\u2014",
    )
    checked = 0
    for path in list(pkg_dir.rglob("*.py")) + list(pkg_dir.rglob("*.c")) + list(pkg_dir.rglob("*.md")):
        checked += 1
        text = path.read_text(encoding="utf-8").lower()
        for pat in forbidden:
            assert pat not in text, f"clean-room firewall hit {pat!r} in {path}"
    assert checked >= 11
