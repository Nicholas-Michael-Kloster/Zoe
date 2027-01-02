"""Unified command-line front door for Zoe.

Provides direct product commands (`zoe start`, `zoe gate`, `zoe bandpass`,
`zoe verify-protocol`, `zoe spine`, `zoe sisters`, `zoe check`, `zoe version`)
with zero required third-party dependencies, and transparently forwards extended
workbench subcommands to `guiai.gem.unified_cli` when available.
"""

from __future__ import annotations

import argparse
import importlib
import json
import os
import socket
import subprocess
import sys
from pathlib import Path
from typing import Any, Sequence

from . import CONSTITUTIONAL_INVARIANTS, __version__
from .gate import (
    DEFAULT_DK_THRESHOLD,
    DEFAULT_PHI4_THRESHOLD,
    DEFAULT_TAU,
    bicameral_stagnation_gate,
    build_preset,
    evaluate_whitebox_gate,
    get_default_calibrator,
    solve_cluster_bandpass_kkt,
    theorem4_clone_amplification,
)
from .protocol_gate import parse_key_types, run_protocol_verification_demo, verify_cipher_term
from .sisters import SISTERS, route_task
from .spine import analyze_cfg_with_spine, run_spine_demo
from .layered_brain import (
    ZoeCrystalSubstrate,
    build_zoe_layered_status,
    is_nontrivial_ast_python,
    run_csk4_self_benchmark,
    run_mach6_probe,
)
from .ten_trillion import (
    build_scale10t_status,
    run_10t_engine,
    verify_isa_parity,
)
from .ltb_braided import (
    build_ltb_status,
    run_ltb_engine,
    verify_ltb_isa_parity,
)
from .bio_helix import (
    build_bio_helix_status,
    run_bio_helix_engine,
    verify_bio_helix_isa_parity,
)
from .unified_helix import (
    build_deep_bio_helix_status,
    build_unified_helix_status,
    run_deep_bio_helix_c99,
    run_unified_helix_verification,
)

_PRODUCT_COMMANDS = frozenset({
    "start",
    "gate",
    "bandpass",
    "verify-protocol",
    "spine",
    "sisters",
    "crystals",
    "csk4",
    "mach6",
    "scale10t",
    "braided",
    "helix",
    "bio-helix",
    "check",
    "version",
})


def _find_repo_root() -> Path | None:
    """Locate a Zoe repository checkout containing desktop/zoe_desktop.py."""
    candidates: list[Path] = []
    env_root = os.environ.get("ZOE_ROOT")
    if env_root:
        candidates.append(Path(env_root))
    pkg_parent = Path(__file__).resolve().parents[1]
    candidates.extend([pkg_parent, Path.cwd(), Path.home() / "Zoe"])
    for cand in candidates:
        if (cand / "desktop" / "zoe_desktop.py").is_file():
            return cand
    return None


def _probe_port(port: int, timeout: float = 0.15) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _parse_probs(raw: str) -> list[float]:
    parts = [chunk.strip() for chunk in raw.replace(";", ",").split(",") if chunk.strip()]
    if not parts:
        raise ValueError("Provide a comma-separated list of numeric values, e.g. 0.85,0.08,0.04,0.03")
    return [float(x) for x in parts]


def _parse_labels(raw: str) -> list[str]:
    parts = [chunk.strip() for chunk in raw.replace(";", ",").split(",") if chunk.strip()]
    if not parts:
        raise ValueError("Provide a comma-separated list of labels.")
    return parts


def _cmd_gate(args: argparse.Namespace) -> int:
    note = ""
    if args.probs:
        probs = _parse_probs(args.probs)
    else:
        probs, note = build_preset(args.preset)

    peer_probs = _parse_probs(args.peer_probs) if args.peer_probs else None
    result = evaluate_whitebox_gate(
        probs,
        tau=args.tau,
        phi4_threshold=args.phi4_min,
        dk_threshold=args.dk_max,
        peer_probs=peer_probs,
        top_k_only=args.top_k,
        vocab_size=args.vocab_size,
    )
    if note:
        result["preset"] = args.preset
        result["preset_note"] = note
    if args.clone_error_p is not None:
        result["theorem4_clone_amplification"] = theorem4_clone_amplification(
            args.clone_error_p,
            n_clones=args.clones,
            distinct_families=args.families,
        )
    if args.a_tau_history:
        result["bicameral_stagnation_gate"] = bicameral_stagnation_gate(
            _parse_probs(args.a_tau_history),
            args.info_gain_bits,
            eps_bits=args.eps_bits,
        )

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Zoe White-Box Gate v{__version__}")
    if note:
        print(f"  Preset         : {args.preset} ({note})")
    print(f"  Verdict        : {result['verdict']}")
    print(f"  Vocab / p_max  : N={result['vocab_size']} | p_max={result['p_max']:.4f}")
    print(f"  A_tau (tau={result['tau']:.2f}): {result['a_tau']} viable options")
    print(f"  Sharpness Phi4 : {result['phi4']:.4f} (threshold >= {args.phi4_min:.2f})")
    print(f"  Calibrated Conf: {result['calibrated_confidence']:.4f} ({result['calibration']['schema']})")
    print(f"  Shannon H(p)   : {result['shannon_bits']:.4f} bits (comparison only)")
    if result["consensus"] is not None:
        print(f"  Brier D_K      : {result['consensus']['d_k_normalized']:.4f} (threshold <= {args.dk_max:.2f})")
    print(f"  Reason         : {result['reason']}")
    return 0


def _cmd_bandpass(args: argparse.Namespace) -> int:
    if args.scores:
        scores = _parse_probs(args.scores)
        clusters = _parse_labels(args.clusters) if args.clusters else None
    else:
        scores = [4.0, 4.0, 4.0, 4.0, 3.2, 3.1, 3.0, 2.9, 2.8]
        clusters = _parse_labels(args.clusters) if args.clusters else ["A", "A", "A", "A", "B", "C", "D", "E", "F"]

    cb = solve_cluster_bandpass_kkt(
        scores,
        cluster_ids=clusters,
        alpha=args.alpha,
        tau_min=args.tau_min,
        tau_max=args.tau_max,
    )
    clone_doc = theorem4_clone_amplification(
        args.clone_error_p,
        n_clones=args.clones,
        distinct_families=args.families,
    )
    a_hist = _parse_probs(args.a_tau_history) if args.a_tau_history else [3.0, 3.0, 3.0]
    stag_doc = bicameral_stagnation_gate(a_hist, args.info_gain_bits, eps_bits=args.eps_bits)

    report = {
        "version": __version__,
        "cluster_bandpass_kkt": cb,
        "theorem4_clone_amplification": clone_doc,
        "bicameral_stagnation_gate": stag_doc,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }
    if args.json:
        print(json.dumps(report, indent=2))
        return 0

    print(f"Zoe Paper #40 Cluster-Quotiented Bandpass & Clone Gate v{__version__}")
    print(f"  Clusters       : {cb['surviving_clusters']}/{cb['cluster_count']} surviving (max_prob={cb['max_cluster_prob']:.4f} <= {cb['effective_tau_max']:.4f})")
    print(f"  Tail Leak      : {cb['tail_leak_pct']:.2f}% | Vendi={cb['vendi_score']:.4f} (>= {cb['vendi_lower_bound']:.4f})")
    print(f"  Thm 4 Clones   : P_maj-p={clone_doc['majority_minus_base']:+.4f} | tau_max_cap={clone_doc['tau_max_family_cap']:.4f}")
    print(f"  EQ-05 DPI Gate : {stag_doc['verdict']} (halt={stag_doc['halt']})")
    return 0


def _cmd_verify_protocol(args: argparse.Namespace) -> int:
    if args.cipher and not args.demo:
        key_env = parse_key_types(args.key_types)
        prims = _parse_labels(args.primitives) if args.primitives else []
        result = verify_cipher_term(args.cipher, key_env, declared_primitives=prims)
    else:
        result = run_protocol_verification_demo()

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Zoe Paper #41 Protocol Verification Gate v{__version__}")
    if result["mode"] == "cipher_check":
        print(f"  Cipher         : {result['cipher']} (key_slot={result['key_slot']})")
        print(f"  Peng Eq.(18)   : {result['strict_peng_eq18_accepts']}")
        print(f"  Galois KeyTerm*: {result['repaired_galois_kinded_accepts']}")
        print(f"  EQ-05 Lowering : {result['eq05_lowering_route']}")
    else:
        print(f"  All Checks     : {'PASS' if result['all_checks_passed'] else 'FAIL'}")
        print(f"  Yahalom {result['yahalom_session_key_cipher']['cipher']}: Peng={result['yahalom_session_key_cipher']['strict_peng_eq18_accepts']} -> KeyTerm*={result['yahalom_session_key_cipher']['repaired_galois_kinded_accepts']}")
        print(f"  Abelian DH MITM: exposed={result['dolev_yao_unauth_dh_mitm']['false_safety_gap_exposed']}")
        print(f"  EQ-05 DH Route : {result['eq05_lowering_gate']['diffie_hellman_route']}")
    return 0


def _cmd_spine(args: argparse.Namespace) -> int:
    if args.cfg_json and not args.demo:
        cfg_payload = json.loads(Path(args.cfg_json).read_text(encoding="utf-8"))
        result = analyze_cfg_with_spine(cfg_payload)
    else:
        result = run_spine_demo()

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    zf = result["zuse_flowgraph"]
    lf = result["leighton_semiring_fold"]
    obs = result["halbwachs_synchronous_observer"]
    print(f"Zoe 8-Book Inverse-Reasoning Spine v{__version__}")
    print(f"  Zuse Flowgraph : |N|={zf['node_count']} |E|={zf['edge_count']} MCC-V2={zf['mcc_v2']} primes={zf['prime_count']}")
    print(f"  Leighton Fold  : steps={lf['step_count']} log_depth={lf['log_depth']} A={lf['A_hex']} B={lf['B_hex']}")
    print(f"  Yao Lower Bound: {result['hromkovic_yao_cut_lower_bound_bits']} bits")
    print(f"  Safety Observer: {obs['gate']} (A_tau={obs['a_tau_bounds']})")
    print(f"  Mattern Receipt: {str(result['receipt_sha384'])[:24]}...")
    return 0


def _cmd_sisters(args: argparse.Namespace) -> int:
    if args.list or not args.task:
        rows = [
            {"name": s.name, "seat": list(s.seat), "tau": s.tau, "gamma": s.gamma, "role": s.role}
            for s in SISTERS
        ]
        if args.json:
            print(json.dumps({"sisters": rows, "count": len(rows)}, indent=2))
            return 0
        print("Zoe 9-Sister Honeycomb Council:")
        for s in SISTERS:
            print(f"  {s.name:<6} seat={str(s.seat):<8} tau={s.tau:.2f} gamma={s.gamma:.1f}  {s.role}")
        return 0

    task_text = " ".join(args.task).strip()
    routed = route_task(task_text)
    if args.json:
        print(json.dumps(routed, indent=2))
        return 0

    c = routed["council"]
    print(f"Task     : {task_text}")
    print(f"Lead     : {c['lead']['name']} {tuple(c['lead']['seat'])} - {c['lead']['role']}")
    print(f"Support  : {c['support']['name']} {tuple(c['support']['seat'])} - {c['support']['role']}")
    print(f"Verifier : {c['verifier']['name']} {tuple(c['verifier']['seat'])} - {c['verifier']['role']}")
    print("Tokens   : 0 cloud tokens")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    repo_root = _find_repo_root()
    gate_probe = evaluate_whitebox_gate(build_preset("tail100k")[0])
    gate_ok = (
        gate_probe["verdict"] == "COMMIT_LOCAL"
        and gate_probe["a_tau"] == 1
        and gate_probe["calibrated_confidence"] >= 0.5
    )
    cal = get_default_calibrator()
    cb_probe = solve_cluster_bandpass_kkt(
        [4.0, 4.0, 4.0, 4.0, 3.2, 3.1, 3.0, 2.9],
        cluster_ids=["A", "A", "A", "A", "B", "C", "D", "E"],
        tau_max=0.25,
    )
    bandpass_ok = cb_probe["tail_leak"] == 0.0 and cb_probe["vendi_bound_satisfied"]
    proto_ok = run_protocol_verification_demo()["all_checks_passed"]
    spine_ok = run_spine_demo()["all_checks_passed"]
    layered_status = build_zoe_layered_status(repo_root=repo_root, run_csk4_check=True)
    scale10t_status = build_scale10t_status()
    ltb_status = build_ltb_status()
    bio_helix_status = build_bio_helix_status()
    crystals_ok = bool(layered_status["crystals"]["ok"])
    csk4_ok = bool(layered_status["lever4_csk4"]["ready"])
    mach6_ready = bool(layered_status["mach6_16b"]["binary_ready"])
    scale10t_ready = bool(scale10t_status["avx512_binary_ready"])
    ltb_ready = bool(ltb_status["avx512_binary_ready"])
    bio_helix_ready = bool(bio_helix_status["avx512_binary_ready"])
    all_ok = bool(gate_ok and bandpass_ok and proto_ok and spine_ok and crystals_ok and csk4_ok)

    guiai_available = False
    try:
        importlib.import_module("guiai.gem.unified_cli")
        guiai_available = True
    except Exception:
        if repo_root is not None and (repo_root / "guiai-lab" / "guiai").is_dir():
            guiai_available = True

    loopback_services = {
        "desktop_8770": _probe_port(8770),
        "qwen4_8088": _probe_port(8088),
        "xray_8080": _probe_port(8080),
        "ollama_11434": _probe_port(11434),
    }

    report: dict[str, Any] = {
        "version": __version__,
        "python": sys.version.split()[0],
        "whitebox_gate_selftest": "PASS" if gate_ok else "FAIL",
        "calibration_sha256": cal.payload_sha256,
        "paper40_bandpass_selftest": "PASS" if bandpass_ok else "FAIL",
        "paper41_protocol_selftest": "PASS" if proto_ok else "FAIL",
        "inverse_spine_selftest": "PASS" if spine_ok else "FAIL",
        "crystals_44_selftest": "PASS" if crystals_ok else "FAIL",
        "crystals_total": layered_status["crystals"]["total_crystals"],
        "l0_base_djs_drift": layered_status["crystals"]["l0_base_djs_drift"],
        "lever4_csk4_selftest": "PASS" if csk4_ok else "FAIL",
        "mach6_16b_binary_ready": mach6_ready,
        "scale10t_engine_ready": scale10t_ready,
        "ltb_braided_engine_ready": ltb_ready,
        "bio_helix_1t_layer_ready": bio_helix_ready,
        "repo_checkout": str(repo_root) if repo_root else None,
        "desktop_app_available": repo_root is not None,
        "gem_workbench_available": guiai_available,
        "loopback_services": loopback_services,
        "invariants": dict(CONSTITUTIONAL_INVARIANTS),
    }

    if args.json:
        print(json.dumps(report, indent=2))
        return 0 if all_ok else 1

    print(f"Zoe v{__version__} environment check")
    print(f"  Python           : {report['python']}")
    print(f"  White-Box Gate   : {report['whitebox_gate_selftest']} (100k-token tail check: A_0.16=1, Phi_4=0.85)")
    print(f"  Paper #40 / #41  : bandpass={report['paper40_bandpass_selftest']} | protocol={report['paper41_protocol_selftest']} | spine={report['inverse_spine_selftest']}")
    print(f"  L0->L4 / CSK4    : crystals={report['crystals_total']} ({report['crystals_44_selftest']}, drift={report['l0_base_djs_drift']}) | csk4={report['lever4_csk4_selftest']} | mach6_16b={'READY' if mach6_ready else 'BUILD_WITH_MAKE'} | scale10t={'READY' if scale10t_ready else 'BUILD_WITH_MAKE'} | ltb={'READY' if ltb_ready else 'BUILD_WITH_MAKE'} | bio-helix={'READY' if bio_helix_ready else 'BUILD_WITH_MAKE'}")
    print(f"  Desktop App      : {'available' if report['desktop_app_available'] else 'not found in cwd (download portable bundle or clone repo)'}")
    print(f"  GEM Workbench    : {'available' if guiai_available else 'optional (install guiai-lab)'}")
    active = [name for name, up in loopback_services.items() if up]
    print(f"  Local Services   : {', '.join(active) if active else 'none currently running (run `zoe start`)'}")
    return 0 if all_ok else 1


def _cmd_crystals(args: argparse.Namespace) -> int:
    sub = ZoeCrystalSubstrate()
    if args.query:
        res = sub.lookup(args.query)
        payload = {"ok": True, "lookup": res, "summary": sub.summary()}
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            if res["hit"]:
                c = res["crystal"]
                print(f"HIT [{res['mode']}] ({res['match_kind']}, {res['elapsed_ms']} ms)")
                print(f"  item_id  : {c.get('item_id')} ({c.get('domain')})")
                print(f"  response : {c.get('verified_response')}")
                print(f"  verifier : {c.get('verifier_reason')} | sha384={str(c.get('crystal_sha384', ''))[:24]}...")
            else:
                print(f"MISS [{res['mode']}] ({res['elapsed_ms']} ms) - escalate to L0->L4 multi-family consensus.")
        return 0
    if args.check_pot:
        chk = is_nontrivial_ast_python(args.check_pot)
        if args.json:
            print(json.dumps(chk, indent=2))
        else:
            print(f"F17 AST PoT Gate: nontrivial={chk['nontrivial']} ({chk['reason']})")
        return 0 if chk["nontrivial"] else 1
    rows = sub.list_crystals(domain=args.domain, limit=args.limit)
    summary = sub.summary()
    if args.json:
        print(json.dumps({"summary": summary, "crystals": rows}, indent=2))
        return 0 if summary["ok"] else 1
    print(f"Zoe L0->L4 Crystal Substrate: {summary['total_crystals']} verified crystals (drift={summary['l0_base_djs_drift']})")
    print(f"  Domains : {summary['domains']}")
    if args.list:
        for c in rows:
            print(f"  {c['crystal_key'][:12]} | {str(c.get('domain', '')):7s} | {str(c.get('item_id', '')):14s} | {str(c.get('verified_response', ''))[:40]}")
    return 0 if summary["ok"] else 1


def _cmd_csk4(args: argparse.Namespace) -> int:
    rep = run_csk4_self_benchmark(rows=args.rows, cols=args.cols)
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    sw = rep["superweight_cliff"]
    fl = rep["flat_spectrum_counterexample"]
    print(f"Zoe Lever-4 CSK4 Keystone-FP16 + INT4 Proof: {'PASS' if rep['ok'] else 'FAIL'} ({rep['elapsed_ms']} ms)")
    print(f"  Super-weight cliff : naive D_JS={sw['naive_int4']['max_djs_bits']:.4f} -> CSK4 D_JS={sw['lever4_csk4']['max_djs_bits']:.4f} bits ({sw['empirical_mse_reduction_x']}x MSE cut, rho={sw['meta']['dynamic_range_collapse_rho']}x)")
    print(f"  Flat counterexample: bypass={fl['meta']['flat_spectrum_bypass']} (keystones={fl['meta']['keystone_count']})")
    print(f"  CRC-32C 1-bit flip : tamper_rejected={sw['tamper_1bit_rejected']}")
    return 0 if rep["ok"] else 1


def _cmd_mach6(args: argparse.Namespace) -> int:
    repo_root = _find_repo_root()
    if args.status:
        st = build_zoe_layered_status(repo_root=repo_root, run_csk4_check=False)
        if args.json:
            print(json.dumps(st["mach6_16b"], indent=2))
        else:
            m = st["mach6_16b"]
            print(f"Zoe Cycle 24 16B Quarter-L1 Mach Swarm v6: binary_ready={m['binary_ready']}")
            if m["cycle24_1b_sealed"] and m["cycle24_summary"]:
                c24 = m["cycle24_summary"]
                print(f"  Sealed Receipt : {c24['max_live_sessions_passed']:,} live sessions / {c24['max_live_c99_cells_passed']:,} cells ({c24['peak_cell_steps_per_sec']:,.1f} step/s)")
        return 0
    rep = run_mach6_probe(
        sessions=args.sessions,
        threads=args.threads,
        reserve_mib=args.reserve_mib,
        repo_root=repo_root,
        max_sessions_cap=max(1_000_000, int(args.sessions)),
    )
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    print(f"Zoe Mach v6 16B Live Probe: {'PASS' if rep['ok'] else 'FAIL'} ({rep['requested_sessions']:,} sessions in {rep['elapsed_ms']} ms)")
    if rep.get("error"):
        print(f"  Error: {rep['error']}")
    return 0 if rep["ok"] else 1


def _cmd_scale10t(args: argparse.Namespace) -> int:
    if args.status:
        st = build_scale10t_status()
        if args.json:
            print(json.dumps(st, indent=2))
        else:
            print(f"Zoe Cycle 25 10T Compositional Engine: avx512={st['avx512_binary_ready']} scalar={st['scalar_binary_ready']}")
            for r in st["ladder_specs"]:
                print(f"  {r['rung']:9s} : {r['virtual_params']:>18,} virtual ({r['experts']:>9,} experts) | {r['physical_params']:>10,} phys ({r['compression_x']:,.2f}x)")
        return 0 if st["ok"] else 1
    if args.parity:
        par = verify_isa_parity(sweep=args.sweep, threads=args.threads)
        if args.json:
            print(json.dumps(par, indent=2))
        else:
            print(f"Zoe 10T ISA Bit-Parity (AVX-512F vs ISO C99 Scalar): {'PASS' if par['ok'] else 'FAIL'} | avx={par.get('digest_avx')} scalar={par.get('digest_scalar')}")
        return 0 if par["ok"] else 1
    rep = run_10t_engine(
        rung=args.rung,
        sweep=args.sweep,
        threads=args.threads,
        scalar=args.scalar,
    )
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    print(f"Zoe Cycle 25 10T Compositional Engine [{rep.get('isa_backend')} / {rep.get('crc_backend')}]: {'PASS' if rep['ok'] else 'FAIL'}")
    for r in rep.get("rungs", []):
        o = r["dense_oracle"]
        a = r["aags_loop"]
        s = r["sweep"]
        print(
            f"  {r['rung']:9s} | {r['virtual_params']:>18,} virtual ({r['physical_fp32_mib']:6.2f} MiB, {r['param_compression_x']:,.2f}x)"
            f" | oracle err={o['max_abs_err']:.2e} ({o['speedup_x']:.1f}x)"
            f" | AAGS V={a['v_initial']:.1f}->{a['v_final']:.4f} ({a['contraction_ratio_x']:,.0f}x, L0_drift=0, poison_blocked={a['poison_blocked_ok']})"
            f" | sweep={s['virtual_tparams_per_sec']:.3f} TParams/s"
        )
    f19 = rep.get("counterexample_f19") or {}
    if f19:
        print(f"  F19 Limit | isotropic_resid={f19.get('isotropic_residual_sq_frac', 0.0)*100:.2f}% (flat floor {f19.get('theoretical_flat_floor_frac', 0.0)*100:.2f}%) vs structured={f19.get('structured_residual_sq_frac', 0.0):.2e}")
    return 0 if rep["ok"] else 1


def _cmd_braided(args: argparse.Namespace) -> int:
    if getattr(args, "unified", False):
        if args.status:
            st = build_unified_helix_status()
            if args.json:
                print(json.dumps(st, indent=2))
            else:
                hi = st["highlights"]
                print(f"Zoe Unified {st['architecture_name']}: ready={st['all_engines_ready']}")
                print(f"  THPB      : {hi['thpb_single_layer_virtual_params']:,} (1L) -> {hi['thpb_6layer_virtual_params']:,} (6L)")
                print(f"  Bio-Helix : {hi['bio_helix_single_layer_experts']:,} experts in 1 layer ({hi['bio_helix_active_kib']:.0f} KiB L2, {hi['bio_helix_flop_cut_x']}x FLOP cut)")
            return 0 if st["ok"] else 1
        rep = run_unified_helix_verification(
            fast=not getattr(args, "full", False),
            threads=args.threads,
            include_parity=True,
        )
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            print(f"Zoe Unified {rep['architecture_name']} ({rep['mode']}): {'PASS' if rep['ok'] else 'FAIL'} | sha384={rep['receipt_sha384'][:24]}...")
        return 0 if rep["ok"] else 1
    if args.status:
        st = build_ltb_status()
        if args.json:
            print(json.dumps(st, indent=2))
        else:
            print(f"Zoe Cycle 26 Trillion Helix Performance Braiding: avx512={st['avx512_binary_ready']} scalar={st['scalar_binary_ready']}")
            for t in st["tier_specs"]:
                print(f"  {t['name']:22s} : {t['virtual_params']:>19,} virtual ({t['phys_fp32_mib']:7.2f} MiB FP32)")
        return 0 if st["ok"] else 1
    if args.parity:
        par = verify_ltb_isa_parity(sweep=args.sweep, threads=args.threads)
        if args.json:
            print(json.dumps(par, indent=2))
        else:
            print(f"Trillion Helix Performance Braiding ISA Parity (AVX-512F vs ISO C99 Scalar): {'PASS' if par['ok'] else 'FAIL'} | avx={par.get('digest_avx')} scalar={par.get('digest_scalar')}")
        return 0 if par["ok"] else 1
    rep = run_ltb_engine(
        layers=args.layers,
        e_stage=args.e_stage,
        sweep=args.sweep,
        threads=args.threads,
        skip_oracle=args.skip_oracle,
        scalar=args.scalar,
    )
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    st = rep["stack"]
    f19 = rep["f19_braiding_closure"]
    iso = f19["braided_iso_resid_ladder"]
    ora = rep["dense_oracle_64mib"]
    a = rep["aags_loop"]
    sw = rep["sweep"]
    print(f"Zoe Cycle 26 Trillion Helix Performance Braiding [{rep.get('isa_backend')} / {rep.get('crc_backend')}]: {'PASS' if rep['ok'] else 'FAIL'}")
    print(f"  Stack     : {st['layers']} layer(s) | {st['virtual_params_total']:,} virtual ({st['physical_fp32_mib']:.2f} MiB, {st['param_compression_x']:,.2f}x)")
    print(f"  F19 Break : cross {f19['unbraided_kron_cross_resid']*100:.2f}% -> {f19['braided_t1_cross_resid']:.2e} | iso T1={iso['T1']*100:.2f}% T2={iso['T2']*100:.2f}% T4={iso['T4']*100:.2f}% T8={iso['T8_universal']:.2e}")
    if ora.get("executed"):
        print(f"  64MiB Ora : max_abs_err={ora['max_abs_err']:.2e} ({ora['speedup_x']:.1f}x faster than literal 4096x4096 dense)")
    print(f"  AAGS Loop : V={a['v_initial']:.1f}->{a['v_final']:.6f} ({a['contraction_ratio_x']:,.0f}x, cos={a['cosine_after']:.6f}, L0_drift=0, poison_blocked={a['poison_blocked_ok']})")
    print(f"  Sweep     : {sw['virtual_param_ops']:,} virtual param-ops in {sw['elapsed_sec']:.3f}s ({sw['virtual_tparams_per_sec']:.3f} TParams/s, {sw['physical_gflops']:.2f} GFLOP/s)")
    return 0 if rep["ok"] else 1


def _cmd_bio_helix(args: argparse.Namespace) -> int:
    if getattr(args, "deep", False):
        if args.status:
            st = build_deep_bio_helix_status()
            if args.json:
                print(json.dumps(st, indent=2))
            else:
                print(
                    f"Zoe Cycle 29 Deep Bio-Helix C99: avx512={st['avx512_binary_ready']} "
                    f"scalar={st['scalar_binary_ready']} compiled_pack={st['compiled_qwen05b_pack_ready']}"
                )
            return 0 if st["ok"] else 1
        rep = run_deep_bio_helix_c99(
            pack_path=getattr(args, "pack", None),
            iters=max(1, int(getattr(args, "iters", 100))),
            threads=max(1, int(getattr(args, "threads", 4))),
            verify_parity=True,
        )
        if args.json:
            print(json.dumps(rep, indent=2))
        else:
            ax = rep.get("avx512") or {}
            print(
                f"Zoe Cycle 29/30 Deep Bio-Helix C99 [{rep.get('mode')} | {ax.get('isa_backend')} | threads={rep.get('threads', 1)}]: "
                f"{'PASS' if rep.get('ok') else 'FAIL'} | crc_bit_exact={rep.get('crc_bit_exact')} "
                f"max_norm_ratio={ax.get('max_layer_norm_ratio')} tok/s={ax.get('tokens_per_sec')} us/tok={ax.get('us_per_token')}"
            )
        return 0 if rep.get("ok") else 1
    if args.status:
        st = build_bio_helix_status()
        if args.json:
            print(json.dumps(st, indent=2))
        else:
            sp_ = st["single_layer_spec"]
            print(f"Zoe Cycle 27 {st['architecture_name']}: avx512={st['avx512_binary_ready']} scalar={st['scalar_binary_ready']}")
            print(f"  1 Single Layer : {sp_['experts_in_one_layer']:,} cooperative spliced experts ({sp_['phys_fp32_mib']:.2f} MiB FP32, {sp_['active_expert_kib']:.0f} KiB L2, {sp_['flop_cut_exact_x']}x FLOP cut)")
        return 0 if st["ok"] else 1
    if args.parity:
        par = verify_bio_helix_isa_parity(sweep=args.sweep, threads=args.threads)
        if args.json:
            print(json.dumps(par, indent=2))
        else:
            print(f"Bio-Helix ISA Bit-Parity (AVX-512F vs ISO C99 Scalar): {'PASS' if par['ok'] else 'FAIL'} | avx={par.get('digest_avx')} scalar={par.get('digest_scalar')}")
        return 0 if par["ok"] else 1
    rep = run_bio_helix_engine(
        e_stage=args.e_stage,
        sweep=args.sweep,
        threads=args.threads,
        skip_oracle=args.skip_oracle,
        scalar=args.scalar,
    )
    if args.json:
        print(json.dumps(rep, indent=2))
        return 0 if rep["ok"] else 1
    sl = rep["single_layer"]
    ora = rep["dense_oracle_64mib"]
    co = rep["cooperative_helpers"]
    f20 = rep["canalization_and_f20"]
    sw = rep["sweep"]
    print(f"Zoe Cycle 27 {rep['architecture_name']} [{rep.get('isa_backend')} / {rep.get('crc_backend')}]: {'PASS' if rep['ok'] else 'FAIL'}")
    print(f"  1 Layer   : {sl['experts_in_one_layer']:,} experts in ONE layer ({sl['physical_fp32_mib']:.2f} MiB FP32, {sl['active_expert_kib']:.0f} KiB active, {sl['flop_cut_exact_x']}x FLOP cut)")
    if ora.get("executed"):
        print(f"  64MiB Ora : max_abs_err={ora['max_abs_err']:.2e} ({ora['speedup_x']:.1f}x faster, homeostasis={ora['homeostasis_out_over_in_norm']:.4f})")
    print(f"  Helpers   : V={co['v_solo']:.1f}->{co['v_quaternary_final']:.6f} ({co['contraction_ratio_x']:,.0f}x, cos={co['cosine_quaternary']:.6f}, FRTM={co['frtm_recruit_prob_hard']:.3f}/{co['frtm_recruit_prob_calm']:.4f}, clone_inh={co['lat_inhib_clone_weight']:.3f}<{co['lat_inhib_orth_weight']:.3f})")
    print(f"  Canal/F20 : Q4={f20['canalization_ratio_q4']:.3f} Q3_KO={f20['knockout_ratio_q3']:.3f} (cos={f20['knockout_cosine_preserved']:.4f}) | F20_clone={f20['f20_collapse_ratio']:.3f} | Hill_chatter={f20['hill_undamped_chatter_amp']:.3f}->damped {f20['hill_damped_residual_amp']:.4f}")
    print(f"  Sweep     : {sw['virtual_param_ops']:,} virtual param-ops in {sw['elapsed_sec']:.3f}s ({sw['virtual_tparams_per_sec']:.3f} TParams/s)")
    return 0 if rep["ok"] else 1


def _cmd_start(args: argparse.Namespace) -> int:
    repo_root = _find_repo_root()
    if repo_root is None:
        print(
            "Zoe Desktop runtime (desktop/zoe_desktop.py) was not found in the current directory or ZOE_ROOT.\n"
            "Clone https://github.com/Nicholas-Michael-Kloster/Zoe or download the portable Zoe Desktop archive "
            "from GitHub Releases, then run `zoe start`.",
            file=sys.stderr,
        )
        return 2

    cmd = [sys.executable, str(repo_root / "desktop" / "zoe_desktop.py")]
    if args.port:
        cmd.extend(["--port", str(args.port)])
    if args.headless:
        cmd.append("--headless")
    if args.browser:
        cmd.append("--browser")
    if args.autostart_companions:
        cmd.append("--autostart-companions")
    if args.status:
        cmd.append("--status")
    if args.json:
        cmd.append("--json")
    return subprocess.call(cmd, cwd=str(repo_root))


def _forward_to_guiai(argv: Sequence[str]) -> int | None:
    """Delegate extended subcommands to guiai.gem.unified_cli if installed or in checkout."""
    repo_root = _find_repo_root()
    if repo_root is not None:
        guiai_dir = str(repo_root / "guiai-lab")
        if os.path.isdir(guiai_dir) and guiai_dir not in sys.path:
            sys.path.insert(0, guiai_dir)
    try:
        mod = importlib.import_module("guiai.gem.unified_cli")
    except Exception:
        return None
    return int(mod.main(list(argv)))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="zoe",
        description="Zoe: Local AI assistant, unified desktop workbench, and white-box control engine.",
    )
    parser.add_argument("--version", action="version", version=f"zoe {__version__}")
    sub = parser.add_subparsers(dest="command")

    p_start = sub.add_parser("start", help="Launch the Zoe Unified Desktop app")
    p_start.add_argument("--port", type=int, default=8770, help="Loopback TCP port (default: 8770)")
    p_start.add_argument("--headless", action="store_true", help="Serve on 127.0.0.1 without opening a window")
    p_start.add_argument("--browser", action="store_true", help="Open in standalone browser app window")
    p_start.add_argument("--autostart-companions", action="store_true", help="Also boot optional companion services")
    p_start.add_argument("--status", action="store_true", help="Print local stack status and exit")
    p_start.add_argument("--json", action="store_true", help="Emit JSON output (with --status)")
    p_start.set_defaults(func=_cmd_start)

    p_gate = sub.add_parser("gate", help="Run the Operational Metacognition white-box gate")
    p_gate.add_argument("--probs", help="Comma-separated probability vector (e.g. 0.85,0.08,0.05,0.02)")
    p_gate.add_argument(
        "--preset",
        choices=("focused", "tail100k", "tie3", "flat"),
        default="tail100k",
        help="Built-in probability preset (default: tail100k)",
    )
    p_gate.add_argument("--peer-probs", help="Optional second model probability vector for Theorem 15 consensus")
    p_gate.add_argument("--tau", type=float, default=DEFAULT_TAU, help="Accessible Volume threshold (default: 0.16)")
    p_gate.add_argument("--phi4-min", type=float, default=DEFAULT_PHI4_THRESHOLD, help="Minimum quartic sharpness")
    p_gate.add_argument("--dk-max", type=float, default=DEFAULT_DK_THRESHOLD, help="Maximum Brier disagreement")
    p_gate.add_argument("--top-k", action="store_true", help="Treat --probs as unnormalized Top-K probabilities")
    p_gate.add_argument("--vocab-size", type=int, default=None, help="Full vocabulary size N for Top-K bounds")
    p_gate.add_argument("--clone-error-p", type=float, default=None, help="Optional Paper #40 Theorem 4 base error p")
    p_gate.add_argument("--clones", type=int, default=3, help="Voter count for Theorem 4 clone check (default: 3)")
    p_gate.add_argument("--families", type=int, default=1, help="Distinct model families K_families (default: 1)")
    p_gate.add_argument("--a-tau-history", default=None, help="Optional comma-separated A_tau history for EQ-05 DPI gate")
    p_gate.add_argument("--info-gain-bits", type=float, default=0.0, help="External information gain in bits")
    p_gate.add_argument("--eps-bits", type=float, default=0.02, help="Minimum bits threshold for EQ-05 DPI gate")
    p_gate.add_argument("--json", action="store_true", help="Emit JSON output")
    p_gate.set_defaults(func=_cmd_gate)

    p_bp = sub.add_parser("bandpass", help="Run Paper #40 Cluster-Quotiented Bandpass KKT, Clone & DPI Stagnation gates")
    p_bp.add_argument("--scores", default=None, help="Comma-separated candidate quality scores")
    p_bp.add_argument("--clusters", default=None, help="Optional comma-separated cluster IDs matching --scores")
    p_bp.add_argument("--alpha", type=float, default=1.75, help="Tsallis exponent alpha > 1 (default: 1.75)")
    p_bp.add_argument("--tau-min", type=float, default=0.02, help="Sub-floor noise cutoff tau_min (default: 0.02)")
    p_bp.add_argument("--tau-max", type=float, default=0.25, help="Cluster monopoly ceiling tau_max (default: 0.25)")
    p_bp.add_argument("--clone-error-p", type=float, default=0.60, help="Base error p for Theorem 4 clone check")
    p_bp.add_argument("--clones", type=int, default=3, help="Clone voter count (default: 3)")
    p_bp.add_argument("--families", type=int, default=1, help="Distinct model families K_families (default: 1)")
    p_bp.add_argument("--a-tau-history", default=None, help="Comma-separated A_tau trajectory for EQ-05 DPI gate")
    p_bp.add_argument("--info-gain-bits", type=float, default=0.005, help="External information gain in bits")
    p_bp.add_argument("--eps-bits", type=float, default=0.02, help="EQ-05 DPI stagnation threshold in bits")
    p_bp.add_argument("--json", action="store_true", help="Emit JSON output")
    p_bp.set_defaults(func=_cmd_bandpass)

    p_proto = sub.add_parser("verify-protocol", help="Run Paper #41 Galois-Kinded KeyTerm*, Abelian DH & EQ-05 protocol gate")
    p_proto.add_argument("--demo", action="store_true", help="Run full Paper #41 protocol verification showcase")
    p_proto.add_argument("--cipher", default=None, help="SPDL encryption term, e.g. '{Nb}Kab'")
    p_proto.add_argument("--key-types", default=None, help="Comma-separated Name:Type declarations, e.g. 'Kab:SessionKey,Nb:Nonce'")
    p_proto.add_argument("--primitives", default=None, help="Optional comma-separated primitives for EQ-05 lowering gate")
    p_proto.add_argument("--json", action="store_true", help="Emit JSON output")
    p_proto.set_defaults(func=_cmd_verify_protocol)

    p_spine = sub.add_parser("spine", help="Run the 8-Book Inverse-Reasoning Spine (Zuse, Leighton, Yao, Shapiro, Halbwachs, Mattern)")
    p_spine.add_argument("--demo", action="store_true", help="Run built-in 8-book Inverse Spine demonstration")
    p_spine.add_argument("--cfg-json", default=None, help="Path to JSON CFG/disassembly payload")
    p_spine.add_argument("--json", action="store_true", help="Emit JSON output")
    p_spine.set_defaults(func=_cmd_spine)

    p_sisters = sub.add_parser("sisters", help="Consult the deterministic 0-token 9-Sister router")
    p_sisters.add_argument("task", nargs="*", help="Task summary to route across the 9 Sisters")
    p_sisters.add_argument("--list", action="store_true", help="List all 9 Sisters and their hex coordinates")
    p_sisters.add_argument("--json", action="store_true", help="Emit JSON output")
    p_sisters.set_defaults(func=_cmd_sisters)

    p_crystals = sub.add_parser("crystals", help="Inspect, verify, and query Zoe's 44-crystal L0->L4 substrate")
    p_crystals.add_argument("--list", action="store_true", help="List verified crystals")
    p_crystals.add_argument("--domain", default=None, help="Filter by domain (math, coding, systems)")
    p_crystals.add_argument("--query", default=None, help="Lookup crystal_key, item_id, or canonical prompt")
    p_crystals.add_argument("--check-pot", default=None, help="Run Counterexample F17 AST non-trivial PoT gate on Python snippet")
    p_crystals.add_argument("--limit", type=int, default=64, help="Max rows returned")
    p_crystals.add_argument("--json", action="store_true", help="Emit JSON output")
    p_crystals.set_defaults(func=_cmd_crystals)

    p_csk4 = sub.add_parser("csk4", help="Run Lever-4 CSK4 Keystone-FP16 + INT4 super-weight cliff rescue & CRC-32C tamper proof")
    p_csk4.add_argument("--rows", type=int, default=32, help="Matrix rows (default: 32)")
    p_csk4.add_argument("--cols", type=int, default=64, help="Matrix cols (default: 64)")
    p_csk4.add_argument("--json", action="store_true", help="Emit JSON output")
    p_csk4.set_defaults(func=_cmd_csk4)

    p_mach6 = sub.add_parser("mach6", help="Run 16-byte Quarter-L1 C99 Mach Swarm v6 probe or inspect sealed 1B-session receipt")
    p_mach6.add_argument("--sessions", type=int, default=65536, help="Live simultaneous sessions to execute (default: 65536)")
    p_mach6.add_argument("--threads", type=int, default=4, help="Worker threads (default: 4)")
    p_mach6.add_argument("--reserve-mib", type=int, default=1024, help="Free RAM reserve guard in MiB (default: 1024)")
    p_mach6.add_argument("--status", action="store_true", help="Show Mach v6 readiness and sealed 1B-session receipt without running")
    p_mach6.add_argument("--json", action="store_true", help="Emit JSON output")
    p_mach6.set_defaults(func=_cmd_mach6)

    p_10t = sub.add_parser("scale10t", help="Run Cycle 25 1B -> 1T -> 10T Compositional Kronecker-CSK4 Engine & AAGS loop")
    p_10t.add_argument("--rung", choices=["1B", "1T", "10T", "ladder"], default="ladder", help="Scale rung to verify (default: ladder)")
    p_10t.add_argument("--sweep", type=int, default=1000, help="Routed experts to execute in sweep (default: 1000)")
    p_10t.add_argument("--threads", type=int, default=4, help="Worker threads (default: 4)")
    p_10t.add_argument("--scalar", action="store_true", help="Use portable ISO C99 scalar binary instead of AVX-512F")
    p_10t.add_argument("--parity", action="store_true", help="Verify bit-exact CRC-32C parity between AVX-512F and scalar C99")
    p_10t.add_argument("--status", action="store_true", help="Show 10T engine readiness and ladder specs without executing")
    p_10t.add_argument("--json", action="store_true", help="Emit JSON output")
    p_10t.set_defaults(func=_cmd_scale10t)

    p_ltb = sub.add_parser("braided", aliases=["helix"], help="Run Cycle 26 Trillion Helix Performance Braiding (16.78T->100.66T) & F19 closure")
    p_ltb.add_argument("--layers", type=int, default=1, help="Number of deep braided layers (1=16.78T, 6=100.66T)")
    p_ltb.add_argument("--e-stage", type=int, default=100, help="Banks per braid stage (100 => 1,000,000 experts/layer)")
    p_ltb.add_argument("--sweep", type=int, default=1000, help="Stack evaluations to sweep (default: 1000)")
    p_ltb.add_argument("--threads", type=int, default=4, help="Worker threads (default: 4)")
    p_ltb.add_argument("--skip-oracle", action="store_true", help="Skip 64 MiB dense oracle materialization")
    p_ltb.add_argument("--scalar", action="store_true", help="Use portable ISO C99 scalar binary instead of AVX-512F")
    p_ltb.add_argument("--parity", action="store_true", help="Verify bit-exact CRC-32C parity between AVX-512F and scalar C99")
    p_ltb.add_argument("--unified", action="store_true", help="Run unified THPB + Bio-Helix + Scale10T verification suite")
    p_ltb.add_argument("--full", action="store_true", help="With --unified, run full 1T-expert & 10T-bank allocation instead of fast smoke")
    p_ltb.add_argument("--status", action="store_true", help="Show LTB braided engine readiness without executing")
    p_ltb.add_argument("--json", action="store_true", help="Emit JSON output")
    p_ltb.set_defaults(func=_cmd_braided)

    p_bh = sub.add_parser("bio-helix", help="Run Cycle 27 Bio-Helix 1-Trillion-Expert Single-Layer Cooperative Engine & F20 proof")
    p_bh.add_argument("--e-stage", type=int, default=1000, help="Exons per Radix-8 stage (1000 => 1,000,000,000,000 experts in 1 layer)")
    p_bh.add_argument("--sweep", type=int, default=2000, help="Routed experts to sweep (default: 2000)")
    p_bh.add_argument("--threads", type=int, default=4, help="Worker threads (default: 4)")
    p_bh.add_argument("--skip-oracle", action="store_true", help="Skip 64 MiB dense oracle materialization")
    p_bh.add_argument("--scalar", action="store_true", help="Use portable ISO C99 scalar binary instead of AVX-512F")
    p_bh.add_argument("--parity", action="store_true", help="Verify bit-exact CRC-32C parity between AVX-512F and scalar C99")
    p_bh.add_argument("--deep", action="store_true", help="Run Cycle 29/30 Deep Multi-Layer Bio-Helix C99 AVX-512 + pthread runtime / compiled .zbh29 bridge")
    p_bh.add_argument("--pack", type=str, default=None, help="Optional .zbh29 pack path or shorthand ('0.5b', '1.5b') for --deep")
    p_bh.add_argument("--iters", type=int, default=100, help="Benchmark iterations for --deep compiled pack (default: 100)")
    p_bh.add_argument("--status", action="store_true", help="Show Bio-Helix readiness without executing")
    p_bh.add_argument("--json", action="store_true", help="Emit JSON output")
    p_bh.set_defaults(func=_cmd_bio_helix)

    p_check = sub.add_parser("check", help="Verify local Zoe installation, math gate, and loopback services")
    p_check.add_argument("--json", action="store_true", help="Emit JSON output")
    p_check.set_defaults(func=_cmd_check)

    p_ver = sub.add_parser("version", help="Print Zoe version")
    p_ver.set_defaults(func=lambda _a: (print(f"zoe {__version__}") or 0))
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    if not raw:
        _build_parser().print_help()
        return 0
    first = raw[0]
    if first not in _PRODUCT_COMMANDS and first not in ("-h", "--help", "--version"):
        forwarded = _forward_to_guiai(raw)
        if forwarded is not None:
            return forwarded
    parser = _build_parser()
    args = parser.parse_args(raw)
    if not hasattr(args, "func"):
        parser.print_help()
        return 0
    return int(args.func(args))


def main_gate(argv: Sequence[str] | None = None) -> int:
    raw = list(sys.argv[1:] if argv is None else argv)
    return main(["gate", *raw])


if __name__ == "__main__":
    raise SystemExit(main())
