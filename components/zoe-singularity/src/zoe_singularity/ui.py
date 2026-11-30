"""Zero-CDN, loopback-only HTML/CSS/SVG/JS cockpit renderer for Zoe Singularity.

Renders a rich interactive observatory from any normalized or partial/degraded
snapshot dictionary with zero external assets, zero cloud calls, and persistent
constitutional grounding invariants.
"""

from __future__ import annotations

import html
import json
import math
import sys
import urllib.parse
from pathlib import Path
from typing import Any

from .catalog import COLORS, SISTERS

sys.dont_write_bytecode = True


def _esc(val: Any) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def _hex_polygon_points(cx: float, cy: float, radius: float) -> str:
    """Compute flat-topped hexagon SVG polygon points centered at (cx, cy)."""
    pts: list[str] = []
    for i in range(6):
        angle_rad = math.radians(60.0 * i)
        px = cx + radius * math.cos(angle_rad)
        py = cy + radius * math.sin(angle_rad)
        pts.append(f"{px:.1f},{py:.1f}")
    return " ".join(pts)


def _render_hex_svg(
    sisters_list: list[dict[str, Any]],
    rooms_by_key: dict[str, dict[str, Any]],
) -> str:
    """Render inline SVG flat-topped 9-Sister hexagonal Honeycomb map."""
    width = 620
    height = 380
    cx0 = width / 2.0
    cy0 = height / 2.0
    hex_r = 46.0
    spacing = 51.0

    sister_by_name: dict[str, dict[str, Any]] = {}
    for item in sisters_list:
        name = str(item.get("name") or item.get("id") or item.get("sister") or "")
        if name:
            sister_by_name[name] = item
    for name, cat_info in SISTERS.items():
        if name not in sister_by_name:
            sister_by_name[name] = {"name": name, **cat_info}

    occupied_by_sister: dict[str, str] = {}
    for rkey, rdata in rooms_by_key.items():
        s_name = str(rdata.get("sister") or "")
        if s_name and s_name not in occupied_by_sister:
            occupied_by_sister[s_name] = rkey

    # Draw subtle hub spokes from center (0,0) first
    spokes: list[str] = []
    polys: list[str] = []

    ordered_names = sorted(
        sister_by_name.keys(),
        key=lambda n: int(sister_by_name[n].get("slot", 99)),
    )

    for name in ordered_names:
        s = sister_by_name[name]
        coords = s.get("coords") or [s.get("q", 0), s.get("r", 0)]
        q = int(coords[0]) if len(coords) >= 1 else 0
        r = int(coords[1]) if len(coords) >= 2 else 0
        px = cx0 + spacing * 1.5 * q
        py = cy0 + spacing * math.sqrt(3.0) * (r + q / 2.0)

        accent = str(s.get("accent_hex") or s.get("hex") or "#94a3b8")
        face = str(s.get("face") or "•‿•")
        signet = str(s.get("signet") or "")
        room_key = str(s.get("room") or occupied_by_sister.get(name) or "")
        is_occupied = bool(room_key)

        if (q, r) != (0, 0):
            spokes.append(
                f'<line x1="{cx0:.1f}" y1="{cy0:.1f}" x2="{px:.1f}" y2="{py:.1f}" '
                f'stroke="#334155" stroke-width="1.5" stroke-dasharray="4 4" />'
            )

        fill = "#162032" if is_occupied else "#0d1320"
        stroke_dash = "" if is_occupied else 'stroke-dasharray="5 3"'
        stroke_w = "2.6" if name == "zoe" else ("2.1" if is_occupied else "1.4")
        seat_label = room_key if is_occupied else "OPEN SEAT"
        pts = _hex_polygon_points(px, py, hex_r)

        polys.append(
            f'<g class="hex-cell" data-sister="{_esc(name)}" data-room="{_esc(room_key)}" '
            f'onclick="selectHexSeat(\'{_esc(name)}\', \'{_esc(room_key)}\')" '
            f'style="cursor:pointer">'
            f'<polygon points="{pts}" fill="{fill}" stroke="{_esc(accent)}" '
            f'stroke-width="{stroke_w}" {stroke_dash} />'
            f'<text x="{px:.1f}" y="{py - 16:.1f}" text-anchor="middle" fill="{_esc(accent)}" '
            f'font-size="11" font-weight="700">{_esc(name.upper())} [{q},{r}]</text>'
            f'<text x="{px:.1f}" y="{py + 1:.1f}" text-anchor="middle" fill="#f8fafc" '
            f'font-size="12">{_esc(face)} · {_esc(signet)}</text>'
            f'<text x="{px:.1f}" y="{py + 18:.1f}" text-anchor="middle" '
            f'fill="{"#cbd5e1" if is_occupied else "#64748b"}" font-size="9.5">'
            f'{_esc(seat_label)}</text>'
            f"</g>"
        )

    return (
        f'<svg id="honeycomb-svg" viewBox="0 0 {width} {height}" width="100%" height="360" '
        f'role="img" aria-label="9-Sister Flat-Topped Hexagonal Honeycomb Constellation">'
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="12" fill="#070d18" />'
        f'{"".join(spokes)}'
        f'{"".join(polys)}'
        f"</svg>"
    )


def render_cockpit_html(snapshot: dict[str, Any]) -> str:
    """Render complete zero-CDN HTML5 Singularity Cockpit document."""
    rooms_raw = snapshot.get("rooms") or {}
    if isinstance(rooms_raw, dict) and "by_key" in rooms_raw:
        rooms_by_key: dict[str, dict[str, Any]] = dict(rooms_raw["by_key"])
    elif isinstance(rooms_raw, dict):
        rooms_by_key = {str(k): v for k, v in rooms_raw.items() if isinstance(v, dict)}
    elif isinstance(rooms_raw, list):
        rooms_by_key = {
            str(r.get("key") or i): r for i, r in enumerate(rooms_raw) if isinstance(r, dict)
        }
    else:
        rooms_by_key = {}

    sisters_raw = snapshot.get("sisters") or []
    if isinstance(sisters_raw, dict):
        sisters_list = [{"name": k, **v} for k, v in sisters_raw.items() if isinstance(v, dict)]
    elif isinstance(sisters_raw, list):
        sisters_list = [s for s in sisters_raw if isinstance(s, dict)]
    else:
        sisters_list = []

    roundtable = snapshot.get("roundtable") if isinstance(snapshot.get("roundtable"), dict) else {}
    workstreams = [w for w in (snapshot.get("workstreams") or []) if isinstance(w, dict)]
    ports = [p for p in (snapshot.get("ports") or []) if isinstance(p, dict)]
    systemd = [u for u in (snapshot.get("systemd") or []) if isinstance(u, dict)]
    adb = snapshot.get("adb") if isinstance(snapshot.get("adb"), dict) else {}
    pages = [p for p in (snapshot.get("pages") or []) if isinstance(p, dict)]
    artline = [a for a in (snapshot.get("artline") or []) if isinstance(a, dict)]
    decks = snapshot.get("decks") if isinstance(snapshot.get("decks"), dict) else {}
    os_units = snapshot.get("os_units") if isinstance(snapshot.get("os_units"), dict) else {}
    meta = (
        snapshot.get("constitutional_metadata")
        if isinstance(snapshot.get("constitutional_metadata"), dict)
        else {}
    )

    svg_markup = _render_hex_svg(sisters_list, rooms_by_key)

    # Render 6 Honeycomb Room Cards
    room_cards: list[str] = []
    for rkey, room in rooms_by_key.items():
        color_name = str(room.get("color") or "midnight")
        palette = COLORS.get(color_name, COLORS["midnight"])
        tb_bg = str(room.get("titlebar_bg") or palette["titlebar_bg"])
        tb_fg = str(room.get("titlebar_fg") or palette["titlebar_fg"])
        emoji = str(room.get("emoji") or "🐝")
        title = str(room.get("title") or rkey)
        sister = str(room.get("sister") or "zoe")
        mood = str(room.get("mood") or "studio")
        coords = room.get("coords") or [0, 0]
        pty_state = str(room.get("pty_state") or ("live" if room.get("live") else "closed"))
        cap = room.get("capsule") if isinstance(room.get("capsule"), dict) else {}
        cap_summary = str(cap.get("summary") or room.get("summary") or "Isolated room petal ready.")
        cap_msgs = int(cap.get("msg_count") or 0)
        cap_sha = str(cap.get("sha256") or "")[:16]
        cid = str(room.get("conversation_id") or "")

        room_cards.append(
            f'<article class="card room-card filterable" id="room-{_esc(rkey)}" '
            f'data-search="{_esc((rkey + " " + title + " " + sister + " " + mood).lower())}">'
            f'<div class="room-header" style="background:{_esc(tb_bg)};color:{_esc(tb_fg)}">'
            f'<span>{_esc(emoji)} {_esc(title)}</span>'
            f'<span class="pill">{_esc(rkey)}</span>'
            f"</div>"
            f'<div class="card-body">'
            f'<div class="meta-row">'
            f'<span>Sister: <strong>{_esc(sister)}</strong> {_esc(coords)}</span>'
            f'<span>Mood: <code>{_esc(mood)}</code></span>'
            f'<span>Color: <code>{_esc(color_name)}</code></span>'
            f'<span class="status-dot status-{_esc(pty_state)}">PTY: {_esc(pty_state)}</span>'
            f"</div>"
            f'<p class="summary-text">{_esc(cap_summary)}</p>'
            f'<div class="meta-foot">'
            f'<span title="Conversation ID">CID: <code>{_esc(cid[:12])}</code></span>'
            f'<span>Msgs: <strong>{cap_msgs}</strong></span>'
            f'<span title="Tamper-evidence SHA-256">SHA256: <code>{_esc(cap_sha or "n/a")}</code></span>'
            f"</div>"
            f'<div class="btn-row">'
            f'<button class="btn" onclick="planLaunch(\'{_esc(rkey)}\', true)">Dry-Run Plan</button>'
            f'<button class="btn btn-accent" onclick="planLaunch(\'{_esc(rkey)}\', false)">Launch Ptyxis Room</button>'
            f"</div>"
            f"</div></article>"
        )

    # Render Ports & Systemd Telemetry
    port_rows: list[str] = []
    for p in ports:
        pnum = p.get("port", "")
        pname = p.get("name") or f"Loopback :{pnum}"
        pstat = str(p.get("status") or "offline")
        plat = p.get("latency_ms")
        lat_txt = f"{plat} ms" if plat is not None else "—"
        port_rows.append(
            f'<div class="telemetry-chip status-{_esc(pstat)}">'
            f'<strong>127.0.0.1:{_esc(pnum)}</strong> · {_esc(pname)} '
            f'<span class="badge">{_esc(pstat)} ({_esc(lat_txt)})</span>'
            f"</div>"
        )

    systemd_rows: list[str] = []
    for u in systemd:
        uname = u.get("unit") or u.get("name") or "service"
        ustat = str(u.get("status") or u.get("state") or "unavailable")
        systemd_rows.append(
            f'<div class="telemetry-chip status-{_esc(ustat)}">'
            f'<code>{_esc(uname)}</code> · <span class="badge">{_esc(ustat)}</span>'
            f"</div>"
        )

    # Render 6 Workstreams
    ws_cards: list[str] = []
    for ws in workstreams:
        ws_id = str(ws.get("id") or "")
        ws_title = str(ws.get("title") or ws.get("name") or ws_id)
        ws_stat = str(ws.get("status") or "ready")
        ws_sister = str(ws.get("sister") or "zoe")
        ws_desc = str(ws.get("description") or "")
        tracks = ws.get("tracks") if isinstance(ws.get("tracks"), list) else []
        tracks_html = "".join(f'<span class="tag">{_esc(t)}</span>' for t in tracks)
        ws_cards.append(
            f'<article class="card filterable" data-search="{_esc((ws_id + " " + ws_title + " " + ws_desc).lower())}">'
            f'<div class="card-body">'
            f'<div class="meta-row"><strong>{_esc(ws_title)}</strong>'
            f'<span class="badge status-{_esc(ws_stat)}">{_esc(ws_stat)}</span></div>'
            f'<div class="meta-row"><span>ID: <code>{_esc(ws_id)}</code></span>'
            f'<span>Lead Sister: <strong>{_esc(ws_sister)}</strong></span></div>'
            f'<p class="summary-text">{_esc(ws_desc)}</p>'
            f'<div class="tag-row">{tracks_html}</div>'
            f"</div></article>"
        )

    # Render 10 GitHub Pages Cards
    page_cards: list[str] = []
    for pg in pages:
        slug = str(pg.get("slug") or "")
        ptitle = str(pg.get("title") or slug)
        entry_html = str(pg.get("primary_entry") or pg.get("entry_html") or "")
        local_path = str(pg.get("local_path") or "")
        encoded_path = urllib.parse.quote(entry_html, safe="")
        launch_tid = f"page:{slug}" if slug == "fieldglass" else slug
        page_cards.append(
            f'<article class="card filterable" data-search="{_esc((slug + " " + ptitle + " " + local_path).lower())}">'
            f'<div class="card-body">'
            f'<div class="meta-row"><strong>{_esc(ptitle)}</strong><code>{_esc(slug)}</code></div>'
            f'<div class="meta-foot"><code>{_esc(entry_html)}</code></div>'
            f'<div class="btn-row">'
            f'<button class="btn btn-accent" onclick="openLocalPreview(\'/view/local?path={_esc(encoded_path)}\', \'{_esc(ptitle)}\')">Preview Offline</button>'
            f'<a class="btn" href="/view/local?path={_esc(encoded_path)}" target="_blank" rel="noopener">Open Tab</a>'
            f'<button class="btn" onclick="planLaunch(\'{_esc(launch_tid)}\', true)">Dry-Run</button>'
            f"</div></div></article>"
        )

    # Render 4 Artline Studios
    artline_cards: list[str] = []
    for art in artline:
        apath = str(art.get("path") or art.get("local_path") or "")
        aname = str(art.get("name") or Path(apath).name)
        atitle = str(art.get("title") or aname)
        astem = Path(apath).stem if apath else aname
        encoded_art = urllib.parse.quote(apath, safe="")
        artline_cards.append(
            f'<article class="card filterable" data-search="{_esc((aname + " " + atitle).lower())}">'
            f'<div class="card-body">'
            f'<div class="meta-row"><strong>{_esc(atitle)}</strong><code>{_esc(aname)}</code></div>'
            f'<div class="meta-foot"><code>{_esc(apath)}</code></div>'
            f'<div class="btn-row">'
            f'<button class="btn btn-accent" onclick="openLocalPreview(\'/view/local?path={_esc(encoded_art)}\', \'{_esc(aname)}\')">Preview Studio</button>'
            f'<a class="btn" href="/view/local?path={_esc(encoded_art)}" target="_blank" rel="noopener">Open Tab</a>'
            f'<button class="btn" onclick="planLaunch(\'{_esc(astem)}\', true)">Dry-Run</button>'
            f"</div></div></article>"
        )

    qv = roundtable.get("quorum_verdict") if isinstance(roundtable.get("quorum_verdict"), dict) else {}
    rt_slug = str(roundtable.get("slug") or "unified-one-hq")
    rt_status = str(roundtable.get("status") or "missing")
    rt_verdict = str(qv.get("verdict") or "N/A")
    rt_dk = qv.get("d_k_disagreement", roundtable.get("d_k", "—"))
    rt_ck = qv.get("coherence_c_k", roundtable.get("c_k", "—"))
    rt_conflicts = roundtable.get("conflict_count", roundtable.get("conflicts_count", 0))

    unit_count = os_units.get("unit_count", len(os_units.get("units") or []))
    comp_count = os_units.get("expected_component_count", os_units.get("component_count", 0))
    deck_count = decks.get("deck_count", len(decks.get("decks") or []))
    slide_count = decks.get("total_slides", 0)
    adb_status = str(adb.get("status") or "unavailable")
    adb_count = int(adb.get("count") or len(adb.get("devices") or []))

    attribution = str(meta.get("attribution") or "Nicholas Michael Kloster, March 6, 2026")
    lane = str(meta.get("epistemic_lane") or "advisory_proposal")
    initial_json = json.dumps(
        {
            "generated_at": snapshot.get("generated_at"),
            "room_keys": list(rooms_by_key.keys()),
            "unit_count": unit_count,
            "component_count": comp_count,
            "deck_count": deck_count,
            "total_slides": slide_count,
        }
    ).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Zoe Singularity — Unified Local Observatory &amp; Entry-Point</title>
  <style>
    :root {{
      --bg: #070b14;
      --panel: #0f172a;
      --panel-alt: #131e35;
      --border: #1e293b;
      --fg: #e2e8f0;
      --muted: #94a3b8;
      --accent: #f35670;
      --teal: #2dd4bf;
      --gold: #facc15;
      --ok: #34d399;
      --warn: #fbbf24;
      --off: #64748b;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Ubuntu, sans-serif;
      background: var(--bg);
      color: var(--fg);
      line-height: 1.45;
    }}
    header.topbar {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 16px 24px;
      background: linear-gradient(90deg, #1a0b16 0%, #0f172a 60%, #091717 100%);
      border-bottom: 1px solid var(--border);
    }}
    .brand h1 {{ margin: 0; font-size: 1.25rem; letter-spacing: 0.02em; }}
    .brand p {{ margin: 2px 0 0; font-size: 0.82rem; color: var(--muted); }}
    .toolbar {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
    input.search-box {{
      background: #070d18;
      color: var(--fg);
      border: 1px solid #334155;
      border-radius: 6px;
      padding: 7px 11px;
      font-size: 0.85rem;
      min-width: 220px;
    }}
    main {{ max-width: 1440px; margin: 0 auto; padding: 18px 24px 40px; }}
    section {{ margin-bottom: 26px; }}
    h2 {{
      font-size: 1.02rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: #cbd5e1;
      border-bottom: 1px solid var(--border);
      padding-bottom: 6px;
      margin: 0 0 12px;
    }}
    .hero-grid {{
      display: grid;
      grid-template-columns: 1.35fr 1fr;
      gap: 16px;
    }}
    @media (max-width: 980px) {{ .hero-grid {{ grid-template-columns: 1fr; }} }}
    .panel {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 14px;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      margin-bottom: 12px;
    }}
    .kpi {{
      background: var(--panel-alt);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 12px;
    }}
    .kpi .num {{ font-size: 1.25rem; font-weight: 700; color: #f8fafc; }}
    .kpi .lbl {{ font-size: 0.76rem; color: var(--muted); }}
    .cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(330px, 1fr));
      gap: 14px;
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    .room-header {{
      padding: 9px 13px;
      font-weight: 700;
      font-size: 0.88rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
    }}
    .card-body {{ padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; flex: 1; }}
    .meta-row {{ display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; font-size: 0.8rem; color: var(--muted); }}
    .meta-foot {{ display: flex; flex-wrap: wrap; gap: 8px 12px; font-size: 0.76rem; color: var(--muted); margin-top: auto; }}
    .summary-text {{ margin: 0; font-size: 0.83rem; color: #dbeafe; }}
    .pill, .badge, .tag {{
      display: inline-block;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 0.73rem;
      background: rgba(15, 23, 42, 0.55);
      border: 1px solid #334155;
    }}
    .tag-row {{ display: flex; flex-wrap: wrap; gap: 5px; }}
    .telemetry-wrap {{ display: flex; flex-wrap: wrap; gap: 8px; }}
    .telemetry-chip {{
      background: var(--panel-alt);
      border: 1px solid var(--border);
      border-radius: 7px;
      padding: 6px 10px;
      font-size: 0.8rem;
    }}
    .status-online, .status-active, .status-live {{ border-color: #059669; color: var(--ok); }}
    .status-degraded {{ border-color: #d97706; color: var(--warn); }}
    .status-offline, .status-inactive, .status-closed, .status-unavailable {{ color: var(--muted); }}
    .btn-row {{ display: flex; flex-wrap: wrap; gap: 7px; margin-top: 6px; }}
    .btn {{
      background: #1e293b;
      color: var(--fg);
      border: 1px solid #334155;
      border-radius: 6px;
      padding: 5px 10px;
      font-size: 0.78rem;
      cursor: pointer;
      text-decoration: none;
    }}
    .btn:hover {{ border-color: #64748b; }}
    .btn-accent {{ background: #881337; border-color: #f43f5e; color: #fff1f2; }}
    #console-out {{
      background: #050811;
      border: 1px solid #1e293b;
      border-radius: 8px;
      padding: 10px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      font-size: 0.77rem;
      color: #a7f3d0;
      max-height: 150px;
      overflow: auto;
      white-space: pre-wrap;
      margin-top: 10px;
    }}
    #preview-drawer {{
      display: none;
      position: fixed;
      inset: 24px;
      background: #0b1220;
      border: 2px solid #475569;
      border-radius: 12px;
      z-index: 50;
      flex-direction: column;
      box-shadow: 0 20px 50px rgba(0, 0, 0, 0.75);
    }}
    #preview-drawer.open {{ display: flex; }}
    .drawer-bar {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding: 10px 16px;
      background: #1e293b;
      border-bottom: 1px solid #334155;
    }}
    #preview-frame {{ flex: 1; width: 100%; border: 0; background: #fff; }}
    footer.constitution-footer {{
      border-top: 1px solid var(--border);
      background: #050811;
      padding: 16px 24px;
      font-size: 0.77rem;
      color: var(--muted);
    }}
    footer.constitution-footer code {{ color: #cbd5e1; }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <h1>🌺 Zoe Singularity — Unified Local Observatory &amp; Cockpit</h1>
      <p>Loopback-only (<code>127.0.0.1</code>) · Zero-CDN · <code>$0.00</code> Offline · 9 Sisters · 6 Rooms · 6 Workstreams · 10 GitHub Pages · 4 Artline Studios</p>
    </div>
    <div class="toolbar">
      <input id="filter-input" class="search-box" type="search" placeholder="Filter rooms, sisters, pages, workstreams..." oninput="applyFilter(this.value)" />
      <button class="btn" onclick="refreshSnapshot()">Refresh Snapshot</button>
      <button class="btn" id="autopoll-btn" onclick="toggleAutoPoll()">Auto-Poll: OFF</button>
      <button class="btn" onclick="planLaunch('neuro-suite', true)">Dry-Run neuro-suite (-B)</button>
      <button class="btn" onclick="planLaunch('zoe-ears-mouth-sign', true)">Dry-Run 24/7 Voice App</button>
    </div>
  </header>

  <main>
    <section class="hero-grid">
      <div class="panel">
        <h2>9-Sister Flat-Topped Hexagonal Honeycomb Constellation</h2>
        {svg_markup}
      </div>
      <div class="panel">
        <h2>Ecosystem &amp; Roundtable Synthesis (<code>{_esc(rt_slug)}</code>)</h2>
        <div class="kpi-grid">
          <div class="kpi"><div class="num">{len(rooms_by_key)} / 9</div><div class="lbl">Occupied Honeycomb Rooms / Sister Seats</div></div>
          <div class="kpi"><div class="num">{_esc(unit_count)} / {_esc(comp_count)}</div><div class="lbl">Zoe-GEM OS Units / Components</div></div>
          <div class="kpi"><div class="num">{_esc(deck_count)} / {_esc(slide_count)}</div><div class="lbl">Presentation Decks / Total Slides</div></div>
          <div class="kpi"><div class="num">{len(pages)} + {len(artline)}</div><div class="lbl">Local GH Pages + Artline Studios</div></div>
        </div>
        <div class="meta-row">
          <span>Roundtable Status: <strong>{_esc(rt_status)}</strong></span>
          <span>Theorem 15 Verdict: <code>{_esc(rt_verdict)}</code></span>
          <span>D_K: <code>{_esc(rt_dk)}</code></span>
          <span>C_K: <code>{_esc(rt_ck)}</code></span>
          <span>Cross-Petal File Overlaps: <strong>{_esc(rt_conflicts)}</strong></span>
        </div>
        <div class="meta-row" style="margin-top:8px">
          <span>Pixel 7 ADB: <code>{_esc(adb_status)}</code> ({adb_count} device(s))</span>
          <span>0-Token Deterministic Routing: <code>tokens_used=0</code> · <code>$0.00</code></span>
        </div>
        <div id="console-out">Ready. Click any hexagon seat, Dry-Run Plan, or Preview Offline button to inspect without side effects.</div>
      </div>
    </section>

    <section>
      <h2>Loopback Service Probes &amp; 24/7 Systemd Stack (incl. :8080, :8765–:8769, :8774, :8780)</h2>
      <div class="telemetry-wrap">
        {"".join(port_rows)}
        {"".join(systemd_rows)}
      </div>
    </section>

    <section>
      <h2>6 Honeycomb Rooms (Isolated Rose Petals)</h2>
      <div class="cards-grid">
        {"".join(room_cards)}
      </div>
    </section>

    <section>
      <h2>6 Ecosystem Workstreams</h2>
      <div class="cards-grid">
        {"".join(ws_cards)}
      </div>
    </section>

    <section>
      <h2>10 Local GitHub Pages Repositories (Offline Viewer)</h2>
      <div class="cards-grid">
        {"".join(page_cards)}
      </div>
    </section>

    <section>
      <h2>4 Local Artline HTML Studios</h2>
      <div class="cards-grid">
        {"".join(artline_cards)}
      </div>
    </section>
  </main>

  <div id="preview-drawer" role="dialog" aria-label="Offline Local HTML Viewer">
    <div class="drawer-bar">
      <strong id="preview-title">Local Offline Preview</strong>
      <button class="btn" onclick="closeLocalPreview()">Close Preview</button>
    </div>
    <iframe id="preview-frame" sandbox="allow-scripts allow-same-origin" title="Offline Local Preview"></iframe>
  </div>

  <footer class="constitution-footer">
    <div>
      <strong>Constitutional Grounding &amp; Attribution:</strong> {_esc(attribution)} ·
      Epistemic Lane: <code>{_esc(lane)}</code> · Cost: <code>$0.00</code> ·
      <code>tokens_used=0</code> · <code>external_actions=0</code> · <code>loopback_only=True</code> · <code>read_only=True</code>
    </div>
    <div style="margin-top:4px">
      Invariants:
      <code>sentience_claimed=False</code> ·
      <code>l5_agi_qualified=False</code> ·
      <code>zoe_clone_claimed=False</code> ·
      <code>clinical_action_authorized=False</code> ·
      <code>flight_control_authorized=False</code> ·
      <code>cure_claim=False</code> ·
      <code>tamper_evidence_only=True</code> ·
      <code>authentication_proof=False</code>
    </div>
    <div style="margin-top:4px">
      Disclaimer: Zoe Singularity is strictly a creative architectural convergence and non-invasive local observatory.
      It makes zero ungrounded claims of consciousness, sentience, L5 AGI, ASI, or a literal technological singularity, and provides zero clinical or flight-control authority.
    </div>
  </footer>

  <script>
    const INITIAL_SUMMARY = {initial_json};
    let pollTimer = null;

    function logConsole(msg) {{
      const el = document.getElementById("console-out");
      if (el) el.textContent = msg;
    }}

    function selectHexSeat(sister, roomKey) {{
      if (roomKey) {{
        const card = document.getElementById("room-" + roomKey);
        if (card) card.scrollIntoView({{ behavior: "smooth", block: "center" }});
        logConsole("Selected occupied Honeycomb seat: sister=" + sister + " -> room=" + roomKey);
      }} else {{
        logConsole("Selected open Honeycomb seat: sister=" + sister + " (available for new petal assignment)");
      }}
    }}

    function applyFilter(query) {{
      const q = (query || "").trim().toLowerCase();
      document.querySelectorAll(".filterable").forEach((el) => {{
        const hay = el.getAttribute("data-search") || "";
        el.style.display = (!q || hay.includes(q)) ? "" : "none";
      }});
    }}

    async function planLaunch(targetId, dryRun) {{
      try {{
        const resp = await fetch("/api/launch", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify({{ target_id: targetId, dry_run: Boolean(dryRun) }})
        }});
        const data = await resp.json();
        logConsole(JSON.stringify(data, null, 2));
      }} catch (err) {{
        logConsole("Launch request error: " + String(err));
      }}
    }}

    async function refreshSnapshot() {{
      try {{
        const resp = await fetch("/api/snapshot");
        const data = await resp.json();
        const onlinePorts = (data.ports || []).filter((p) => p.status === "online").map((p) => p.port);
        logConsole(
          "Snapshot refreshed at " + (data.generated_at || "now") +
          " | rooms=" + Object.keys(data.rooms || {{}}).length +
          " | online_ports=" + JSON.stringify(onlinePorts)
        );
      }} catch (err) {{
        logConsole("Snapshot refresh failed: " + String(err));
      }}
    }}

    function toggleAutoPoll() {{
      const btn = document.getElementById("autopoll-btn");
      if (pollTimer) {{
        clearInterval(pollTimer);
        pollTimer = null;
        if (btn) btn.textContent = "Auto-Poll: OFF";
      }} else {{
        pollTimer = setInterval(refreshSnapshot, 5000);
        if (btn) btn.textContent = "Auto-Poll: 5s";
        refreshSnapshot();
      }}
    }}

    function openLocalPreview(url, title) {{
      const drawer = document.getElementById("preview-drawer");
      const frame = document.getElementById("preview-frame");
      const heading = document.getElementById("preview-title");
      if (heading) heading.textContent = "Offline Preview — " + title;
      if (frame) frame.src = url;
      if (drawer) drawer.classList.add("open");
    }}

    function closeLocalPreview() {{
      const drawer = document.getElementById("preview-drawer");
      const frame = document.getElementById("preview-frame");
      if (frame) frame.src = "about:blank";
      if (drawer) drawer.classList.remove("open");
    }}
  </script>
</body>
</html>
"""


__all__ = ["render_cockpit_html"]
