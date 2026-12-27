#!/usr/bin/env python3
"""Independent offline verifier for the clean-room GSX-80/86 Virtual Device Interface Suite.

Compiles the C99 FFI core (libzoe_gsx_core.so), runs 8 end-to-end verification checks
covering all 10 GSX-80/86 subsystems, exports deterministic proof artifacts (.gsx, .svg,
.hpgl, .pbm, graphz.tbl) into evidence/gem-os/gsx80_86/, and writes a SHA-384 receipt
ledger to evidence/gem-os/gsx80-86-suite-report.json.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import random
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "guiai-lab"))

from guiai.gem import seasip_gem
from guiai.gem.gsx80_86 import CONSTITUTIONAL_INVARIANTS
from guiai.gem.gsx80_86.access10 import Access10Emulator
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
)
from guiai.gem.gsx80_86.gdos import (
    BDOS_GSX_CALL,
    FUNC_BIND_INDIRECT,
    Gsx80BdosTrap,
    Gsx86GdosRuntime,
    INT_CPM86_BDOS,
    parse_assign_sys,
)
from guiai.gem.gsx80_86.gks_kernel import GksKernel, OP_POLYLINE
from guiai.gem.gsx80_86.halbwachs_guard import HalbwachsGsxWrapper
from guiai.gem.gsx80_86.hershey import HersheyFontEngine, pack_font_table_binary
from guiai.gem.gsx80_86.muldiv import NDC_MAX, cohen_sutherland_clip_int, muldiv_u16
from guiai.gem.gsx80_86.native.ffi import build_native_core, load_native_core
from guiai.gem.gsx80_86.plot_graph import DrGraphSpec, GraphCurve, render_dr_graph


def _sha384(data: bytes) -> str:
    return hashlib.sha384(data).hexdigest()


def main() -> int:
    out_dir = REPO_ROOT / "evidence" / "gem-os" / "gsx80_86"
    out_dir.mkdir(parents=True, exist_ok=True)
    checks: list[dict] = []

    # 1. C99 native build & 500-vector Python <-> C99 bit-exact parity
    so_path = build_native_core(force=True)
    native = load_native_core(auto_build=False)
    rng = random.Random(19830120)
    parity_ok = True
    for _ in range(500):
        a, b, d = rng.randint(0, 65535), rng.randint(0, 65535), rng.randint(1, 65535)
        rc, q_c = native.muldiv_u16(a, b, d)
        if ((a * b) >> 16) >= d:
            parity_ok = parity_ok and (rc == -2)
        else:
            parity_ok = parity_ok and (rc == 0 and q_c == muldiv_u16(a, b, d))
    for _ in range(250):
        pts = [rng.randint(-4000, 36000) for _ in range(4)]
        if cohen_sutherland_clip_int(*pts, 0, 0, NDC_MAX, NDC_MAX) != native.cohen_sutherland_clip(*pts, 0, 0, NDC_MAX, NDC_MAX):
            parity_ok = False
    checks.append({"name": "c99_ffi_bit_exact_parity_750_vectors", "passed": parity_ok, "detail": f"so={so_path.name}"})

    # 2. GSX-80 BDOS #115 & GSX-86 INT 0xE0 layered dispatch
    tbl = parse_assign_sys("01 DDIBM.PRL\n11 DD7470.PRL\n", default_ext="PRL")
    gsx80 = Gsx80BdosTrap(tbl, {"DDIBM": SkeletonVerifierDriver(), "DD7470": Hp7470PlotterDriver()}, default_ws_id=1)
    r80 = gsx80.bdos_call(BDOS_GSX_CALL, contrl=[1, 0, 0, 10, 0, 0], intin=[11] + [1] * 9)
    gdos86 = Gsx86GdosRuntime(assign_sys_text="01 DDIBM.CMD\n11 DD7470.CMD\n", driver_registry={"DD7470": Hp7470PlotterDriver()})
    r86 = gdos86.int_gdos(INT_CPM86_BDOS, BDOS_GSX_CALL, (2 << 4) | FUNC_BIND_INDIRECT, dx=11)
    checks.append({
        "name": "gsx80_bdos115_and_gsx86_layered_gdos",
        "passed": bool(r80["trapped"] and r80["driver"] == "HP7470A" and r86["ok"]),
        "detail": f"gsx80_swaps={len(gsx80.swap_log)} gsx86_layer2={r86.get('bound')}",
    })

    # 3. Hershey clean-room binary table round-trip
    h_bytes = pack_font_table_binary()
    (out_dir / "cleanroom_graphz.tbl").write_bytes(h_bytes)
    h_eng = HersheyFontEngine(h_bytes)
    h_polys = h_eng.render_text_polylines("DIGITAL RESEARCH GSX-86", 2000, 20000, hsize=70, vsize=70)
    checks.append({
        "name": "hershey_graphz_tbl_codec_and_strokes",
        "passed": len(h_polys) >= 20 and len(h_bytes) > 512,
        "detail": f"table_bytes={len(h_bytes)} stroke_polylines={len(h_polys)}",
    })

    # 4. DR Graph / GSS-Plot rendered across 4 live backends + .gsx export
    k = GksKernel()
    svg_drv = NdcSvgDriver(width=800, height=560)
    tek_drv = Tek4014Driver()
    hp_drv = Hp7470PlotterDriver()
    mx80_drv = Mx80RasterPrinterDriver(width=320, height=200)
    k.open_gks()
    for wid, drv in ((1, svg_drv), (2, tek_drv), (3, hp_drv), (4, mx80_drv)):
        k.open_workstation(wid, drv)
        k.activate_workstation(wid)
    render_dr_graph(
        k,
        DrGraphSpec(
            title="GSX-86 CLEAN-ROOM BENCHMARK",
            subtitle="15-BIT INTEGER NDC PIPELINE",
            x_label="SERIES",
            y_label="VALUE",
            curves=(
                GraphCurve("TRAJECTORY", (12.0, 28.0, 21.0, 35.0, 30.0), chart_type="line", color=2, error_bars=(1.5, 2.0, 1.5, 2.5, 1.0)),
                GraphCurve("VOLUME", (9.0, 18.0, 24.0, 20.0, 27.0), chart_type="bar", color=3),
            ),
        ),
    )
    for wid in (1, 2, 3, 4):
        k.deactivate_workstation(wid)
        k.close_workstation(wid)
    k.close_gks()

    gsx_blob = k.export_gsx_stream(driver_id=1)
    svg_bytes = svg_drv.to_svg().encode("utf-8")
    hpgl_bytes = hp_drv.to_hpgl().encode("ascii")
    pbm_bytes = mx80_drv.to_pbm()
    (out_dir / "gsx86_benchmark.gsx").write_bytes(gsx_blob)
    (out_dir / "gsx86_benchmark.svg").write_bytes(svg_bytes)
    (out_dir / "gsx86_benchmark.hpgl").write_bytes(hpgl_bytes)
    (out_dir / "gsx86_benchmark_mx80.pbm").write_bytes(pbm_bytes)

    parsed = seasip_gem.parse_gsx_stream(gsx_blob)
    checks.append({
        "name": "dr_graph_4_backends_and_gsx_stream",
        "passed": bool(parsed["valid"] and mx80_drv.ink_pixel_count() > 200 and len(hpgl_bytes) > 64),
        "detail": f"calls={parsed['call_count']} mx80_ink={mx80_drv.ink_pixel_count()} drivers_cataloged={len(DRIVER_FAMILY_CATALOG)}",
    })

    # 5. Closed-loop Tek4014 -> Layer-1 GDOS Serial -> Access-10 -> GksKernel -> SVG
    gdos_comm = Gsx86GdosRuntime()
    gdos_comm.channels[0].push_rx(bytes(tek_drv.wire))
    k_a10 = GksKernel()
    svg_a10 = NdcSvgDriver(width=800, height=560, monochrome=True)
    k_a10.open_gks()
    k_a10.open_workstation(1, svg_a10)
    k_a10.activate_workstation(1)
    emu = Access10Emulator(kernel=k_a10, ws_id=1)
    pumped = emu.pump_from_gdos_comm(gdos_comm, channel=0)
    (out_dir / "access10_roundtrip.svg").write_bytes(svg_a10.to_svg().encode("utf-8"))
    checks.append({
        "name": "tek4014_to_access10_closed_loop_roundtrip",
        "passed": pumped == len(tek_drv.wire) and len(emu.vectors_drawn) >= 10,
        "detail": f"wire_bytes={pumped} vectors={len(emu.vectors_drawn)} alpha_chunks={len(emu.alpha_chunks)}",
    })

    # 6. CP/M .PRL + .CMD/UNRUN + OMF-86 binary analyzers
    prl_rel = parse_prl_image(build_prl_image(bytes([0xC3, 0x00, 0x01, 0xC9]), {2})).relocate_to_page(0xC0)
    cmd = parse_cmd_image(build_cmd_image([(1, b"\x90\x90\x00\x00" + b"\x90" * 12, 0), (2, b"DATA" * 4, 0)]))
    unrun = simulate_unrun_fixup(cmd, [(1, 2, 2)], {1: 0x2000, 2: 0x2400})
    omf = parse_omf_stream(build_omf_record(OMF_THEADR, b"\x03GSX") + build_omf_record(OMF_LEDATA, b"\x01\x00\x00\x90") + build_omf_record(OMF_MODEND, b"\x00"))
    checks.append({
        "name": "cpm_prl_cmd_unrun_and_omf86_analyzers",
        "passed": prl_rel[2] == 0xC0 and cmd.validate_for_gsx_pload()[0] and unrun["fixups_applied"] == 1 and all(r.checksum_ok for r in omf),
        "detail": f"prl_page=0x{prl_rel[2]:02X} unrun_fixups={unrun['fixups_applied']} omf_records={len(omf)}",
    })

    # 7. Halbwachs synchronous verification wrapper P' = P -> B (I1..I6)
    k_g = GksKernel()
    guard = HalbwachsGsxWrapper(k_g, Gsx86GdosRuntime())
    v_i1 = guard.check_draw_opcode(OP_POLYLINE, (0, 0, 100, 100))
    v_i3, _ = guard.check_muldiv(32767, 32767, 1)
    v_i4 = guard.check_gdos_passthrough(5)
    v_i5 = guard.check_assign_sys("01 *.CMD")
    v_i6, _ = guard.check_clip(-500, 100, 40000, 100, 0, 0, 32767, 32767)
    ok_hal = (not v_i1.allowed) and (not v_i3.allowed) and (not v_i4.allowed) and (not v_i5.allowed) and v_i6.allowed and guard.all_invariants_ok and guard.verify_receipt_chain()
    checks.append({
        "name": "halbwachs_wrapper_invariants_I1_to_I6",
        "passed": ok_hal,
        "detail": f"ticks={len(guard.receipts)} head_sha384={guard.head_sha384[:16]}",
    })

    # 8. Clean-room IP & zero em-dash firewall check
    pkg_dir = REPO_ROOT / "guiai-lab" / "guiai" / "gem" / "gsx80_86"
    hits = []
    for f in list(pkg_dir.rglob("*.py")) + list(pkg_dir.rglob("*.c")) + list(pkg_dir.rglob("*.md")):
        txt = f.read_text(encoding="utf-8").lower()
        for pat in ("this material is confidential", "copyright (c) 1982 graphic software", "copyright (c) 1982 digital research", "\u2014"):
            if pat in txt:
                hits.append(f"{f.name}:{pat}")
    checks.append({
        "name": "cleanroom_ip_and_hygiene_firewall",
        "passed": len(hits) == 0,
        "detail": f"hits={len(hits)}",
    })

    artifacts = {}
    for p in sorted(out_dir.iterdir()):
        if p.is_file():
            artifacts[p.name] = {"bytes": p.stat().st_size, "sha384": _sha384(p.read_bytes())}

    all_pass = all(c["passed"] for c in checks)
    report = {
        "contract": "zoe-gsx80-86-suite-verifier/v1",
        "constitutional": CONSTITUTIONAL_INVARIANTS,
        "passed": all_pass,
        "checks_passed": sum(1 for c in checks if c["passed"]),
        "checks_total": len(checks),
        "checks": checks,
        "artifacts": artifacts,
    }
    report_path = REPO_ROOT / "evidence" / "gem-os" / "gsx80-86-suite-report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"passed": all_pass, "checks_passed": report["checks_passed"], "checks_total": report["checks_total"]}, indent=2))
    return 0 if all_pass else 1


if __name__ == "__main__":
    raise SystemExit(main())
