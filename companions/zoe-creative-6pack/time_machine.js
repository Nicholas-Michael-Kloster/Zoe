/* Zoe Frontier OS — 1982-1996 Time Machine Desktop Skin Switcher (Zero-CDN) */
(function (globalScope) {
  'use strict';

  const STYLE_ID = 'zoe-time-machine-style';
  const SCANLINE_ID = 'zoe-tm-crt-scanlines';
  const SKIN_ORDER = ['sm124', 'amiga13', 'lisa', 'nextstep', 'acidburn'];

  function makeCursorUri(svgInner, hotX, hotY) {
    const svg =
      "<svg xmlns='http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg' width='24' height='24' viewBox='0 0 24 24'>" +
      svgInner +
      '</svg>';
    const encoded = svg
      .replace(/#/g, '%23')
      .replace(/</g, '%3C')
      .replace(/>/g, '%3E')
      .replace(/"/g, '%22')
      .replace(/\s+/g, ' ');
    return 'url("data:image/svg+xml,' + encoded + '") ' + hotX + ' ' + hotY + ', auto';
  }

  const SKINS = {
    sm124: {
      id: 'sm124',
      name: 'Atari ST SM124',
      era: '1985 · 1-Bit Mono (640x400)',
      shortLabel: 'SM124 1-Bit',
      fontBody: "'Courier New', 'Liberation Mono', ui-monospace, Menlo, monospace",
      vars: {
        '--bg': '#e7eae7',
        '--panel': '#ffffff',
        '--panel2': '#f5f6f4',
        '--stage': '#ffffff',
        '--border': '#111318',
        '--ink': '#111318',
        '--muted': '#3d4450',
        '--cyan': '#111318',
        '--mint': '#111318',
        '--gold': '#111318',
        '--pink': '#111318',
        '--violet': '#334155',
        '--mono': "'Courier New', 'Liberation Mono', ui-monospace, Menlo, monospace"
      },
      cursor: makeCursorUri(
        "<polygon points='2,2 2,18 6,14 9,21 12,20 9,13 15,13' fill='%23ffffff' stroke='%23111318' stroke-width='2' stroke-linejoin='miter'/>",
        2,
        2
      ),
      sound: { type: 'square', f0: 1240, f1: 620, dur: 0.022, gain: 0.06 }
    },
    amiga13: {
      id: 'amiga13',
      name: 'Amiga Workbench 1.3',
      era: '1988 · 4-Color Topaz Bevel',
      shortLabel: 'Amiga WB 1.3',
      fontBody: "'Courier New', 'Lucida Console', ui-monospace, monospace",
      vars: {
        '--bg': '#0055aa',
        '--panel': '#004488',
        '--panel2': '#003a75',
        '--stage': '#002b55',
        '--border': '#ffffff',
        '--ink': '#ffffff',
        '--muted': '#c8e1ff',
        '--cyan': '#ffd080',
        '--mint': '#ffffff',
        '--gold': '#ffd080',
        '--pink': '#ffd080',
        '--violet': '#99ccff',
        '--mono': "'Courier New', 'Lucida Console', ui-monospace, monospace"
      },
      cursor: makeCursorUri(
        "<polygon points='2,2 2,18 7,14 10,21 13,20 10,13 16,13' fill='%23ff8800' stroke='%23000000' stroke-width='2'/><rect x='2' y='2' width='3' height='3' fill='%23ffffff'/>",
        2,
        2
      ),
      sound: { type: 'triangle', f0: 880, f1: 1320, dur: 0.028, gain: 0.07 }
    },
    lisa: {
      id: 'lisa',
      name: 'Apple Lisa Office',
      era: '1983 · 1-Bit Stationery Chrome',
      shortLabel: 'Apple Lisa',
      fontBody: "'Geneva', 'Lucida Grande', system-ui, -apple-system, sans-serif",
      vars: {
        '--bg': '#dad8cf',
        '--panel': '#f7f6f0',
        '--panel2': '#efeee7',
        '--stage': '#ffffff',
        '--border': '#181818',
        '--ink': '#181818',
        '--muted': '#4c4c46',
        '--cyan': '#181818',
        '--mint': '#181818',
        '--gold': '#181818',
        '--pink': '#181818',
        '--violet': '#4c4c46',
        '--mono': "ui-monospace, Menlo, Consolas, 'Courier New', monospace"
      },
      cursor: makeCursorUri(
        "<polygon points='3,1 3,20 8,15 11,22 14,21 11,14 17,14' fill='%23ffffff' stroke='%23181818' stroke-width='1.8'/>",
        3,
        1
      ),
      sound: { type: 'square', f0: 1580, f1: 420, dur: 0.018, gain: 0.05 }
    },
    nextstep: {
      id: 'nextstep',
      name: 'NeXTSTEP Slate',
      era: '1989 · Display PostScript Grayscale',
      shortLabel: 'NeXTSTEP',
      fontBody: "'Helvetica Neue', 'Helvetica', 'Nimbus Sans', system-ui, sans-serif",
      vars: {
        '--bg': '#555555',
        '--panel': '#aaaaaa',
        '--panel2': '#949494',
        '--stage': '#cccccc',
        '--border': '#222222',
        '--ink': '#000000',
        '--muted': '#1f1f1f',
        '--cyan': '#000000',
        '--mint': '#111111',
        '--gold': '#111111',
        '--pink': '#000000',
        '--violet': '#2b2b2b',
        '--mono': "'Courier', 'Nimbus Mono PS', ui-monospace, monospace"
      },
      cursor: makeCursorUri(
        "<polygon points='2,2 2,19 7,15 10,22 13,21 10,14 16,14' fill='%23000000' stroke='%23ffffff' stroke-width='1.6'/>",
        2,
        2
      ),
      sound: { type: 'triangle', f0: 340, f1: 140, dur: 0.032, gain: 0.08 }
    },
    acidburn: {
      id: 'acidburn',
      name: 'Acid Burn Gibson CRT',
      era: '1995 · Hackers Neon Phosphor',
      shortLabel: 'Acid Burn 95',
      fontBody: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
      vars: {
        '--bg': '#030712',
        '--panel': '#091326',
        '--panel2': '#060d1b',
        '--stage': '#02050c',
        '--border': '#00f5d4',
        '--ink': '#d8fbff',
        '--muted': '#72b7c9',
        '--cyan': '#00f5d4',
        '--mint': '#34ff8c',
        '--gold': '#fee440',
        '--pink': '#ff4da6',
        '--violet': '#c77dff',
        '--mono': "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"
      },
      cursor: makeCursorUri(
        "<circle cx='12' cy='12' r='7' fill='none' stroke='%2300f5d4' stroke-width='1.6'/><line x1='12' y1='2' x2='12' y2='22' stroke='%23f72585' stroke-width='1.4'/><line x1='2' y1='12' x2='22' y2='12' stroke='%23f72585' stroke-width='1.4'/>",
        12,
        12
      ),
      sound: { type: 'sawtooth', f0: 1760, f1: 2240, dur: 0.035, gain: 0.05 }
    }
  };

  let currentSkin = 'amiga13';
  let soundEnabled = false;
  let audioCtx = null;
  let delegatedBound = false;
  let scanlineDomListenerBound = false;
  const mountedContainers = [];

  function playRetroClick(skinId) {
    if (!soundEnabled) return;
    const skin = SKINS[skinId] || SKINS[currentSkin] || SKINS.amiga13;
    const AC = globalScope.AudioContext || globalScope.webkitAudioContext;
    if (!AC) return;
    try {
      if (!audioCtx) {
        audioCtx = new AC();
      }
      if (audioCtx.state === 'suspended') {
        audioCtx.resume().catch(function () {});
      }
      const now = audioCtx.currentTime;
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = skin.sound.type;
      osc.frequency.setValueAtTime(skin.sound.f0, now);
      osc.frequency.exponentialRampToValueAtTime(Math.max(60, skin.sound.f1), now + skin.sound.dur);
      gain.gain.setValueAtTime(skin.sound.gain, now);
      gain.gain.exponentialRampToValueAtTime(0.0005, now + skin.sound.dur);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now);
      osc.stop(now + skin.sound.dur + 0.01);
    } catch (_err) {
      // Ignore audio errors in restricted headless environments.
    }
  }

  function buildSkinCss() {
    return [
      '/* Time Machine Switcher Bar */',
      '.tm-switcher-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 10px 12px; background: var(--panel2); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 12px; }',
      '.tm-switcher-title { font-size: 11px; font-weight: bold; letter-spacing: 0.04em; text-transform: uppercase; color: var(--gold); margin-right: 4px; }',
      '.tm-skin-btn { background: var(--panel); color: var(--ink); border: 1px solid var(--border); border-radius: 5px; padding: 6px 10px; cursor: pointer; font-family: inherit; font-size: 12px; font-weight: bold; }',
      '.tm-skin-btn.active { background: var(--gold); color: var(--stage); border-color: var(--border); }',
      '.tm-sound-btn { margin-left: auto; background: var(--panel); color: var(--ink); border: 1px solid var(--border); border-radius: 5px; padding: 6px 10px; cursor: pointer; font-family: inherit; font-size: 11px; font-weight: bold; }',
      '.tm-sound-btn[aria-pressed="true"] { background: var(--mint); color: var(--stage); }',
      '.tm-era-badge { font-size: 11px; color: var(--muted); }',
      '',
      '/* Shared Data-Attribute Cursor & Typography */',
      'html[data-tm-skin] body { background: var(--bg); color: var(--ink); }',
      'html[data-tm-skin="sm124"], html[data-tm-skin="sm124"] body { font-family: ' + SKINS.sm124.fontBody + '; cursor: ' + SKINS.sm124.cursor + '; }',
      'html[data-tm-skin="amiga13"], html[data-tm-skin="amiga13"] body { font-family: ' + SKINS.amiga13.fontBody + '; cursor: ' + SKINS.amiga13.cursor + '; }',
      'html[data-tm-skin="lisa"], html[data-tm-skin="lisa"] body { font-family: ' + SKINS.lisa.fontBody + '; cursor: ' + SKINS.lisa.cursor + '; }',
      'html[data-tm-skin="nextstep"], html[data-tm-skin="nextstep"] body { font-family: ' + SKINS.nextstep.fontBody + '; cursor: ' + SKINS.nextstep.cursor + '; }',
      'html[data-tm-skin="acidburn"], html[data-tm-skin="acidburn"] body { font-family: ' + SKINS.acidburn.fontBody + '; cursor: ' + SKINS.acidburn.cursor + '; }',
      '',
      '/* SM124 (Atari ST 1-Bit Mono) */',
      'html[data-tm-skin="sm124"] * { border-radius: 0 !important; }',
      'html[data-tm-skin="sm124"] header { background: #111318; color: #ffffff; border-bottom: 2px solid #111318; }',
      'html[data-tm-skin="sm124"] header .brand, html[data-tm-skin="sm124"] header .nav-links a { color: #ffffff; border-color: #ffffff; background: #111318; }',
      'html[data-tm-skin="sm124"] .card, html[data-tm-skin="sm124"] .pane, html[data-tm-skin="sm124"] .intro, html[data-tm-skin="sm124"] .shorthand-bar, html[data-tm-skin="sm124"] .tm-switcher-bar { background: #ffffff; color: #111318; border: 2px solid #111318; box-shadow: 3px 3px 0 #111318; }',
      'html[data-tm-skin="sm124"] .pill, html[data-tm-skin="sm124"] .epistemic-banner { background: #ffffff; color: #111318; border: 1px solid #111318; }',
      'html[data-tm-skin="sm124"] .tab-btn, html[data-tm-skin="sm124"] button.btn, html[data-tm-skin="sm124"] .shorthand-btn, html[data-tm-skin="sm124"] .key-btn, html[data-tm-skin="sm124"] .reg-btn, html[data-tm-skin="sm124"] .tm-skin-btn, html[data-tm-skin="sm124"] .tm-sound-btn { background: #ffffff; color: #111318; border: 1px solid #111318; box-shadow: 2px 2px 0 #111318; }',
      'html[data-tm-skin="sm124"] .tab-btn.active, html[data-tm-skin="sm124"] button.btn.primary, html[data-tm-skin="sm124"] button.btn.gold, html[data-tm-skin="sm124"] button.btn.mint, html[data-tm-skin="sm124"] button.btn.pink, html[data-tm-skin="sm124"] button.btn.active-tool, html[data-tm-skin="sm124"] .reg-btn.active, html[data-tm-skin="sm124"] .key-btn.lit, html[data-tm-skin="sm124"] .tm-skin-btn.active, html[data-tm-skin="sm124"] .tm-sound-btn[aria-pressed="true"] { background: #111318; color: #ffffff; border-color: #111318; box-shadow: 0 0 0 2px #111318; }',
      'html[data-tm-skin="sm124"] textarea.code, html[data-tm-skin="sm124"] pre.term, html[data-tm-skin="sm124"] canvas, html[data-tm-skin="sm124"] select, html[data-tm-skin="sm124"] input[type="text"] { background: #ffffff; color: #111318; border: 2px solid #111318; }',
      'html[data-tm-skin="sm124"] footer { color: #111318; border-top: 2px solid #111318; }',
      'html[data-tm-skin="sm124"] footer a { color: #111318 !important; text-decoration: underline; }',
      '',
      '/* Amiga Workbench 1.3 (Blue/White/Black/Orange Topaz) */',
      'html[data-tm-skin="amiga13"] * { border-radius: 0 !important; }',
      'html[data-tm-skin="amiga13"] header { background: #ffffff; color: #0055aa; border-bottom: 3px solid #000000; }',
      'html[data-tm-skin="amiga13"] header .brand { color: #0055aa; }',
      'html[data-tm-skin="amiga13"] header .nav-links a { background: #0055aa; color: #ffffff; border: 2px solid #000000; }',
      'html[data-tm-skin="amiga13"] .card, html[data-tm-skin="amiga13"] .pane, html[data-tm-skin="amiga13"] .intro, html[data-tm-skin="amiga13"] .shorthand-bar, html[data-tm-skin="amiga13"] .tm-switcher-bar { background: #004488; color: #ffffff; border: 2px solid #ffffff; box-shadow: inset 1px 1px 0 #ffffff, inset -1px -1px 0 #000000, 3px 3px 0 #000000; }',
      'html[data-tm-skin="amiga13"] .card h2, html[data-tm-skin="amiga13"] .shorthand-title, html[data-tm-skin="amiga13"] .tm-switcher-title { color: #ffd080; }',
      'html[data-tm-skin="amiga13"] .pill, html[data-tm-skin="amiga13"] .epistemic-banner { background: #002b55; color: #ff8800; border: 1px solid #ffffff; }',
      'html[data-tm-skin="amiga13"] .tab-btn, html[data-tm-skin="amiga13"] button.btn, html[data-tm-skin="amiga13"] .shorthand-btn, html[data-tm-skin="amiga13"] .key-btn, html[data-tm-skin="amiga13"] .reg-btn, html[data-tm-skin="amiga13"] .tm-skin-btn, html[data-tm-skin="amiga13"] .tm-sound-btn { background: #0055aa; color: #ffffff; border-top: 2px solid #ffffff; border-left: 2px solid #ffffff; border-right: 2px solid #000000; border-bottom: 2px solid #000000; }',
      'html[data-tm-skin="amiga13"] .tab-btn.active, html[data-tm-skin="amiga13"] button.btn.primary, html[data-tm-skin="amiga13"] button.btn.gold, html[data-tm-skin="amiga13"] button.btn.active-tool, html[data-tm-skin="amiga13"] .reg-btn.active, html[data-tm-skin="amiga13"] .key-btn.lit, html[data-tm-skin="amiga13"] .tm-skin-btn.active { background: #ff8800; color: #000000; border-color: #ffffff #000000 #000000 #ffffff; box-shadow: 0 0 0 1px #ffffff; }',
      'html[data-tm-skin="amiga13"] button.btn.mint, html[data-tm-skin="amiga13"] .tm-sound-btn[aria-pressed="true"] { background: #ffffff; color: #0055aa; }',
      'html[data-tm-skin="amiga13"] button.btn.pink { background: #000000; color: #ff8800; border-color: #ff8800; }',
      'html[data-tm-skin="amiga13"] textarea.code, html[data-tm-skin="amiga13"] pre.term, html[data-tm-skin="amiga13"] canvas, html[data-tm-skin="amiga13"] select, html[data-tm-skin="amiga13"] input[type="text"] { background: #002b55; color: #ffffff; border: 2px solid #ffffff; }',
      'html[data-tm-skin="amiga13"] pre.term { color: #ff8800; }',
      'html[data-tm-skin="amiga13"] footer { color: #ffffff; border-top: 2px solid #ffffff; }',
      'html[data-tm-skin="amiga13"] footer a { color: #ffffff !important; text-decoration: underline; }',
      '',
      '/* Apple Lisa (1983 Warm 1-Bit Stationery) */',
      'html[data-tm-skin="lisa"] * { border-radius: 0 !important; }',
      'html[data-tm-skin="lisa"] header { background: #f7f6f0; color: #181818; border-bottom: 2px solid #181818; }',
      'html[data-tm-skin="lisa"] header .brand { color: #181818; }',
      'html[data-tm-skin="lisa"] header .nav-links a { background: #ffffff; color: #181818; border: 1px solid #181818; }',
      'html[data-tm-skin="lisa"] .card, html[data-tm-skin="lisa"] .pane, html[data-tm-skin="lisa"] .intro, html[data-tm-skin="lisa"] .shorthand-bar, html[data-tm-skin="lisa"] .tm-switcher-bar { background: #f7f6f0; color: #181818; border: 1px solid #181818; box-shadow: 2px 2px 0 #181818; }',
      'html[data-tm-skin="lisa"] .card h2 { border-bottom: 2px solid #181818; padding-bottom: 4px; }',
      'html[data-tm-skin="lisa"] .pill, html[data-tm-skin="lisa"] .epistemic-banner { background: #ffffff; color: #181818; border: 1px solid #181818; }',
      'html[data-tm-skin="lisa"] .tab-btn, html[data-tm-skin="lisa"] button.btn, html[data-tm-skin="lisa"] .shorthand-btn, html[data-tm-skin="lisa"] .key-btn, html[data-tm-skin="lisa"] .reg-btn, html[data-tm-skin="lisa"] .tm-skin-btn, html[data-tm-skin="lisa"] .tm-sound-btn { background: #ffffff; color: #181818; border: 1px solid #181818; }',
      'html[data-tm-skin="lisa"] .tab-btn.active, html[data-tm-skin="lisa"] button.btn.primary, html[data-tm-skin="lisa"] button.btn.gold, html[data-tm-skin="lisa"] button.btn.mint, html[data-tm-skin="lisa"] button.btn.pink, html[data-tm-skin="lisa"] button.btn.active-tool, html[data-tm-skin="lisa"] .reg-btn.active, html[data-tm-skin="lisa"] .key-btn.lit, html[data-tm-skin="lisa"] .tm-skin-btn.active, html[data-tm-skin="lisa"] .tm-sound-btn[aria-pressed="true"] { background: #181818; color: #f7f6f0; box-shadow: 0 0 0 1px #181818; }',
      'html[data-tm-skin="lisa"] textarea.code, html[data-tm-skin="lisa"] pre.term, html[data-tm-skin="lisa"] canvas, html[data-tm-skin="lisa"] select, html[data-tm-skin="lisa"] input[type="text"] { background: #ffffff; color: #181818; border: 1px solid #181818; }',
      'html[data-tm-skin="lisa"] footer { color: #181818; border-top: 1px solid #181818; }',
      'html[data-tm-skin="lisa"] footer a { color: #181818 !important; text-decoration: underline; }',
      '',
      '/* NeXTSTEP Slate (1989 Sculpted Grayscale 3D Bevels) */',
      'html[data-tm-skin="nextstep"] * { border-radius: 0 !important; }',
      'html[data-tm-skin="nextstep"] header { background: #000000; color: #ffffff; border-bottom: 2px solid #aaaaaa; }',
      'html[data-tm-skin="nextstep"] header .brand { color: #ffffff; }',
      'html[data-tm-skin="nextstep"] header .nav-links a { background: #aaaaaa; color: #000000; border: 1px solid #ffffff; }',
      'html[data-tm-skin="nextstep"] .card, html[data-tm-skin="nextstep"] .pane, html[data-tm-skin="nextstep"] .intro, html[data-tm-skin="nextstep"] .shorthand-bar, html[data-tm-skin="nextstep"] .tm-switcher-bar { background: #aaaaaa; color: #000000; border: 1px solid #222222; box-shadow: inset 1px 1px 0 #ffffff, inset -1px -1px 0 #555555; }',
      'html[data-tm-skin="nextstep"] .pill, html[data-tm-skin="nextstep"] .epistemic-banner { background: #cccccc; color: #000000; border: 1px solid #333333; }',
      'html[data-tm-skin="nextstep"] .tab-btn, html[data-tm-skin="nextstep"] button.btn, html[data-tm-skin="nextstep"] .shorthand-btn, html[data-tm-skin="nextstep"] .key-btn, html[data-tm-skin="nextstep"] .reg-btn, html[data-tm-skin="nextstep"] .tm-skin-btn, html[data-tm-skin="nextstep"] .tm-sound-btn { background: #bbbbbb; color: #000000; border-top: 2px solid #ffffff; border-left: 2px solid #ffffff; border-right: 2px solid #444444; border-bottom: 2px solid #444444; }',
      'html[data-tm-skin="nextstep"] .tab-btn.active, html[data-tm-skin="nextstep"] button.btn.primary, html[data-tm-skin="nextstep"] button.btn.gold, html[data-tm-skin="nextstep"] button.btn.mint, html[data-tm-skin="nextstep"] button.btn.pink, html[data-tm-skin="nextstep"] button.btn.active-tool, html[data-tm-skin="nextstep"] .reg-btn.active, html[data-tm-skin="nextstep"] .key-btn.lit, html[data-tm-skin="nextstep"] .tm-skin-btn.active, html[data-tm-skin="nextstep"] .tm-sound-btn[aria-pressed="true"] { background: #000000; color: #ffffff; border-color: #444444 #ffffff #ffffff #444444; box-shadow: inset 1px 1px 0 #555555; }',
      'html[data-tm-skin="nextstep"] textarea.code, html[data-tm-skin="nextstep"] pre.term, html[data-tm-skin="nextstep"] canvas, html[data-tm-skin="nextstep"] select, html[data-tm-skin="nextstep"] input[type="text"] { background: #dddddd; color: #000000; border: 2px solid #333333; box-shadow: inset 1px 1px 0 #555555; }',
      'html[data-tm-skin="nextstep"] pre.term { background: #222222; color: #eeeeee; }',
      'html[data-tm-skin="nextstep"] footer { color: #eeeeee; border-top: 1px solid #aaaaaa; }',
      'html[data-tm-skin="nextstep"] footer a { color: #ffffff !important; text-decoration: underline; }',
      '',
      '/* 1995 Hackers "Acid Burn" Gibson CRT */',
      'html[data-tm-skin="acidburn"] header { background: #070e20; border-bottom: 2px solid #f72585; box-shadow: 0 0 14px rgba(247, 37, 133, 0.3); }',
      'html[data-tm-skin="acidburn"] header .brand { color: #00f5d4; text-shadow: 0 0 8px rgba(0, 245, 212, 0.45); }',
      'html[data-tm-skin="acidburn"] header .nav-links a { color: #00f5d4; border-color: #00f5d4; background: #040914; }',
      'html[data-tm-skin="acidburn"] .card, html[data-tm-skin="acidburn"] .pane, html[data-tm-skin="acidburn"] .intro, html[data-tm-skin="acidburn"] .shorthand-bar, html[data-tm-skin="acidburn"] .tm-switcher-bar { background: #081224; color: #d8fbff; border: 1px solid #00f5d4; box-shadow: 0 0 10px rgba(0, 245, 212, 0.16); }',
      'html[data-tm-skin="acidburn"] .pill, html[data-tm-skin="acidburn"] .epistemic-banner { background: #0b1930; color: #34ff8c; border: 1px solid #34ff8c; }',
      'html[data-tm-skin="acidburn"] .tab-btn, html[data-tm-skin="acidburn"] button.btn, html[data-tm-skin="acidburn"] .shorthand-btn, html[data-tm-skin="acidburn"] .key-btn, html[data-tm-skin="acidburn"] .reg-btn, html[data-tm-skin="acidburn"] .tm-skin-btn, html[data-tm-skin="acidburn"] .tm-sound-btn { background: #0b1a33; color: #d8fbff; border: 1px solid #00f5d4; }',
      'html[data-tm-skin="acidburn"] .tab-btn.active, html[data-tm-skin="acidburn"] button.btn.primary, html[data-tm-skin="acidburn"] button.btn.active-tool, html[data-tm-skin="acidburn"] .reg-btn.active, html[data-tm-skin="acidburn"] .tm-skin-btn.active { background: #00f5d4; color: #030712; border-color: #fee440; box-shadow: 0 0 8px rgba(0, 245, 212, 0.35); }',
      'html[data-tm-skin="acidburn"] button.btn.gold { background: #fee440; color: #030712; border-color: #fee440; }',
      'html[data-tm-skin="acidburn"] button.btn.mint, html[data-tm-skin="acidburn"] .tm-sound-btn[aria-pressed="true"] { background: #34ff8c; color: #030712; border-color: #34ff8c; }',
      'html[data-tm-skin="acidburn"] button.btn.pink, html[data-tm-skin="acidburn"] .key-btn.lit { background: #ff4da6; color: #080814; border-color: #ff4da6; }',
      'html[data-tm-skin="acidburn"] textarea.code { background: #02050d; color: #00f5d4; border: 1px solid #00f5d4; }',
      'html[data-tm-skin="acidburn"] pre.term { background: #010409; color: #34ff8c; border: 1px solid #34ff8c; }',
      'html[data-tm-skin="acidburn"] canvas { background: #02050c; border: 1px solid #f72585; }',
      'html[data-tm-skin="acidburn"] footer a { color: #00f5d4 !important; text-decoration: underline; }',
      '#' + SCANLINE_ID + ' { position: fixed; inset: 0; pointer-events: none; z-index: 9999; display: none; background: repeating-linear-gradient(to bottom, rgba(0, 245, 212, 0.04) 0px, rgba(0, 245, 212, 0.04) 1px, transparent 1px, transparent 3px); }',
      'html[data-tm-skin="acidburn"] #' + SCANLINE_ID + ' { display: block; }'
    ].join('\n');
  }

  function ensureScanlineOverlay() {
    if (typeof document === 'undefined') return;
    if (document.body) {
      if (!document.getElementById(SCANLINE_ID)) {
        const overlay = document.createElement('div');
        overlay.id = SCANLINE_ID;
        overlay.setAttribute('aria-hidden', 'true');
        document.body.appendChild(overlay);
      }
      return;
    }
    if (!scanlineDomListenerBound && document.addEventListener) {
      scanlineDomListenerBound = true;
      document.addEventListener(
        'DOMContentLoaded',
        function () {
          ensureScanlineOverlay();
        },
        { once: true }
      );
    }
  }

  function ensureStyleInjected() {
    if (typeof document === 'undefined') return;
    if (!document.getElementById(STYLE_ID)) {
      const style = document.createElement('style');
      style.id = STYLE_ID;
      style.textContent = buildSkinCss();
      (document.head || document.documentElement).appendChild(style);
    }
    ensureScanlineOverlay();
  }

  function syncMountedSwitchers() {
    const skin = SKINS[currentSkin];
    mountedContainers.forEach(function (container) {
      if (!container || !container.isConnected) return;
      const btns = container.querySelectorAll('[data-tm-skin-btn]');
      btns.forEach(function (btn) {
        const active = btn.getAttribute('data-tm-skin-btn') === currentSkin;
        btn.classList.toggle('active', active);
        btn.setAttribute('aria-pressed', active ? 'true' : 'false');
      });
      const soundBtn = container.querySelector('[data-tm-sound-toggle]');
      if (soundBtn) {
        soundBtn.setAttribute('aria-pressed', soundEnabled ? 'true' : 'false');
        soundBtn.textContent = soundEnabled ? 'Click Audio: ON' : 'Click Audio: OFF';
      }
      const eraBadge = container.querySelector('[data-tm-era-badge]');
      if (eraBadge && skin) {
        eraBadge.textContent = skin.name + ' (' + skin.era + ')';
      }
    });
  }

  function applySkin(id) {
    const key = String(id || '').trim().toLowerCase();
    const skin = SKINS[key];
    if (!skin) {
      if (typeof console !== 'undefined' && console.warn) {
        console.warn('ZoeTimeMachine.applySkin: unknown skin id:', id);
      }
      return null;
    }
    currentSkin = key;
    if (typeof document !== 'undefined' && document.documentElement) {
      ensureStyleInjected();
      const rootStyle = document.documentElement.style;
      Object.keys(skin.vars).forEach(function (varName) {
        rootStyle.setProperty(varName, skin.vars[varName]);
      });
      document.documentElement.dataset.tmSkin = key;
      syncMountedSwitchers();
      try {
        document.dispatchEvent(new CustomEvent('zoe:skinchange', { detail: { skinId: key, skin: skin } }));
      } catch (_err) {
        // Ignore in minimal environments lacking CustomEvent.
      }
    }
    return skin;
  }

  function getSkin() {
    return currentSkin;
  }

  function setSoundEnabled(enabled) {
    soundEnabled = Boolean(enabled);
    syncMountedSwitchers();
    return soundEnabled;
  }

  function isSoundEnabled() {
    return soundEnabled;
  }

  function bindDelegatedClickAudio() {
    if (delegatedBound || typeof document === 'undefined') return;
    delegatedBound = true;
    document.addEventListener('click', function (ev) {
      if (!soundEnabled) return;
      const target = ev.target && ev.target.closest ? ev.target.closest('button, .tab-btn, .key-btn, .shorthand-btn') : null;
      if (!target) return;
      if (target.hasAttribute('data-tm-sound-toggle') || target.hasAttribute('data-tm-skin-btn')) {
        return;
      }
      playRetroClick(currentSkin);
    });
  }

  function mountSwitcher(targetEl) {
    if (typeof document === 'undefined') return null;
    const host = typeof targetEl === 'string' ? document.querySelector(targetEl) : targetEl;
    if (!host) return null;

    ensureStyleInjected();
    bindDelegatedClickAudio();

    host.textContent = '';
    const bar = document.createElement('div');
    bar.className = 'tm-switcher-bar';
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', 'Time Machine Desktop Skin Switcher');

    const title = document.createElement('span');
    title.className = 'tm-switcher-title';
    title.textContent = 'Time Machine 1982-1996:';
    bar.appendChild(title);

    SKIN_ORDER.forEach(function (skinId) {
      const skin = SKINS[skinId];
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'tm-skin-btn' + (skinId === currentSkin ? ' active' : '');
      btn.setAttribute('data-tm-skin-btn', skinId);
      btn.setAttribute('aria-pressed', skinId === currentSkin ? 'true' : 'false');
      btn.title = skin.name + ' — ' + skin.era;
      btn.textContent = skin.shortLabel;
      btn.addEventListener('click', function () {
        applySkin(skinId);
        playRetroClick(skinId);
      });
      bar.appendChild(btn);
    });

    const eraBadge = document.createElement('span');
    eraBadge.className = 'tm-era-badge';
    eraBadge.setAttribute('data-tm-era-badge', '');
    eraBadge.textContent = SKINS[currentSkin].name + ' (' + SKINS[currentSkin].era + ')';
    bar.appendChild(eraBadge);

    const soundBtn = document.createElement('button');
    soundBtn.type = 'button';
    soundBtn.className = 'tm-sound-btn';
    soundBtn.setAttribute('data-tm-sound-toggle', '');
    soundBtn.setAttribute('aria-pressed', soundEnabled ? 'true' : 'false');
    soundBtn.textContent = soundEnabled ? 'Click Audio: ON' : 'Click Audio: OFF';
    soundBtn.addEventListener('click', function () {
      setSoundEnabled(!soundEnabled);
      if (soundEnabled) {
        playRetroClick(currentSkin);
      }
    });
    bar.appendChild(soundBtn);

    host.appendChild(bar);
    if (mountedContainers.indexOf(host) === -1) {
      mountedContainers.push(host);
    }
    syncMountedSwitchers();
    return bar;
  }

  const api = {
    SKINS: SKINS,
    SKIN_ORDER: SKIN_ORDER,
    applySkin: applySkin,
    getSkin: getSkin,
    setSoundEnabled: setSoundEnabled,
    isSoundEnabled: isSoundEnabled,
    mountSwitcher: mountSwitcher
  };

  globalScope.ZoeTimeMachine = api;
  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  }
})(typeof window !== 'undefined' ? window : globalThis);
