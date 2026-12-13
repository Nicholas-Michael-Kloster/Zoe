import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.htm': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.stl': 'application/octet-stream',
  '.txt': 'text/plain; charset=utf-8',
  '.scad': 'text/plain; charset=utf-8',
  '.wav': 'audio/wav',
};

function parseArgs(argv) {
  const opts = {
    target: '',
    tier: 'all',
    cases: null,
    chrome: process.env.CHROME_BIN || '/usr/bin/google-chrome',
    playwright:
      process.env.PLAYWRIGHT_DIR ||
      path.join(os.homedir(), '.agents', 'skills', 'playwright-skill', 'node_modules', 'playwright'),
    outDir: '',
    json: '',
  };

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    const eq = arg.indexOf('=');
    let key = arg;
    let val = null;
    if (arg.startsWith('--') && eq !== -1) {
      key = arg.slice(0, eq);
      val = arg.slice(eq + 1);
    } else if (arg.startsWith('--')) {
      val = i + 1 < argv.length ? argv[++i] : '';
    } else {
      throw new Error(`Unexpected positional argument: ${arg}`);
    }

    switch (key) {
      case '--target':
        opts.target = val;
        break;
      case '--tier':
        opts.tier = val;
        break;
      case '--cases':
        opts.cases = new Set(
          val
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean),
        );
        break;
      case '--chrome':
        opts.chrome = val;
        break;
      case '--playwright':
        opts.playwright = val;
        break;
      case '--out-dir':
        opts.outDir = val;
        break;
      case '--json':
        opts.json = val;
        break;
      default:
        throw new Error(`Unknown CLI flag: ${key}`);
    }
  }

  if (!opts.target) throw new Error('Missing required --target <dir>');
  if (!opts.outDir) throw new Error('Missing required --out-dir <dir>');
  if (!['1', '2', '3', '4', 'all'].includes(String(opts.tier))) {
    throw new Error(`Invalid --tier ${opts.tier}; expected 1|2|3|4|all`);
  }
  if (!opts.json) {
    opts.json = path.join(opts.outDir, 'browser_results.json');
  }
  return opts;
}

function assertCond(cond, msg) {
  if (!cond) throw new Error(msg || 'Assertion failed');
}

async function setRange(page, selector, value) {
  await page.locator(selector).evaluate((el, val) => {
    el.value = String(val);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }, value);
}

function startStaticServer(targetDir) {
  const targetRoot = fs.realpathSync(targetDir);
  const server = http.createServer((req, res) => {
    try {
      const method = (req.method || 'GET').toUpperCase();
      if (method !== 'GET' && method !== 'HEAD') {
        res.writeHead(405, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Method Not Allowed');
        return;
      }

      const rawUrl = req.url || '/';
      const parsed = new URL(rawUrl, 'http:' + '//127.0.0.1');
      let relPath = decodeURIComponent(parsed.pathname);
      if (relPath === '/' || relPath === '') relPath = '/index.html';

      if (relPath.includes('\0') || relPath.split('/').includes('..')) {
        res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Forbidden');
        return;
      }

      const candidate = path.resolve(targetRoot, '.' + relPath);
      if (candidate !== targetRoot && !candidate.startsWith(targetRoot + path.sep)) {
        res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Forbidden');
        return;
      }

      if (!fs.existsSync(candidate)) {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Not Found');
        return;
      }

      const realFile = fs.realpathSync(candidate);
      if (realFile !== targetRoot && !realFile.startsWith(targetRoot + path.sep)) {
        res.writeHead(403, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Forbidden');
        return;
      }

      const st = fs.statSync(realFile);
      const serveFile = st.isDirectory() ? path.join(realFile, 'index.html') : realFile;
      if (!fs.existsSync(serveFile) || !fs.statSync(serveFile).isFile()) {
        res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
        res.end('Not Found');
        return;
      }

      const ext = path.extname(serveFile).toLowerCase();
      const mime = MIME_TYPES[ext] || 'application/octet-stream';
      const data = fs.readFileSync(serveFile);
      res.writeHead(200, {
        'Content-Type': mime,
        'Content-Length': data.length,
        'Cache-Control': 'no-store',
      });
      res.end(method === 'HEAD' ? undefined : data);
    } catch (err) {
      res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' });
      res.end(String(err));
    }
  });

  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const addr = server.address();
      resolve({ server, port: addr.port });
    });
  });
}

async function createGuardedPage(browser, viewport = { width: 1360, height: 900 }) {
  const context = await browser.newContext({ acceptDownloads: true, viewport });
  await context.addInitScript(() => {
    window.__audioContextsCreated = 0;
    for (const key of ['AudioContext', 'webkitAudioContext']) {
      const Orig = window[key];
      if (typeof Orig === 'function') {
        window[key] = new Proxy(Orig, {
          construct(target, args, newTarget) {
            window.__audioContextsCreated += 1;
            return Reflect.construct(target, args, newTarget);
          },
        });
      }
    }
    window.__printCalls = 0;
    window.print = () => {
      window.__printCalls += 1;
    };
  });

  const page = await context.newPage();
  const guards = {
    consoleErrors: [],
    pageErrors: [],
    failedRequests: [],
    badResponses: [],
    externalRequests: [],
  };

  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      guards.consoleErrors.push(msg.text());
    }
  });
  page.on('pageerror', (err) => {
    guards.pageErrors.push(err && err.stack ? String(err.stack) : String(err));
  });
  page.on('requestfailed', (req) => {
    guards.failedRequests.push(`${req.method()} ${req.url()} (${req.failure()?.errorText || 'failed'})`);
  });
  page.on('response', (res) => {
    if (res.status() >= 400) {
      guards.badResponses.push(`${res.status()} ${res.url()}`);
    }
  });

  await page.route('**/*', async (route) => {
    const reqUrl = route.request().url();
    let parsed;
    try {
      parsed = new URL(reqUrl);
    } catch {
      guards.externalRequests.push(reqUrl);
      await route.abort();
      return;
    }
    const proto = parsed.protocol;
    const host = parsed.hostname;
    const isLocalLoopback = proto === 'http:' && (host === '127.0.0.1' || host === 'localhost');
    const isEmbedded = proto === 'data:' || proto === 'blob:';
    if (isLocalLoopback || isEmbedded) {
      await route.continue();
    } else {
      guards.externalRequests.push(reqUrl);
      await route.abort();
    }
  });

  return { context, page, guards };
}

async function openPage(page, baseUrl, relPath) {
  const targetUrl = `${baseUrl}/${relPath}`;
  const resp = await page.goto(targetUrl, { waitUntil: 'domcontentloaded', timeout: 20000 });
  assertCond(resp && resp.status() === 200, `Failed to load ${relPath}: status=${resp ? resp.status() : 'null'}`);
  await page.waitForLoadState('load', { timeout: 15000 });
}

async function saveDownload(page, triggerFn, outPath) {
  const [download] = await Promise.all([
    page.waitForEvent('download', { timeout: 15000 }),
    triggerFn(),
  ]);
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  await download.saveAs(outPath);
  const st = fs.statSync(outPath);
  assertCond(st.size > 0, `Downloaded artifact is empty: ${outPath}`);
  return { path: outPath, size: st.size, suggestedFilename: download.suggestedFilename() };
}

async function inspectCanvas(page, selector) {
  return page.evaluate((sel) => {
    const cv = document.querySelector(sel);
    if (!cv) throw new Error(`Missing canvas ${sel}`);
    const ctx = cv.getContext('2d');
    if (!ctx) throw new Error(`No 2D context on ${sel}`);
    const w = cv.width;
    const h = cv.height;
    const data = ctx.getImageData(0, 0, w, h).data;
    let hash = 2166136261;
    let nonEmpty = 0;
    const r0 = data[0];
    const g0 = data[1];
    const b0 = data[2];
    const a0 = data[3];
    let diffFromCorner = 0;
    for (let i = 0; i < data.length; i += 4) {
      const r = data[i];
      const g = data[i + 1];
      const b = data[i + 2];
      const a = data[i + 3];
      if (a > 0) nonEmpty++;
      if (r !== r0 || g !== g0 || b !== b0 || a !== a0) diffFromCorner++;
      hash ^= r;
      hash = Math.imul(hash, 16777619);
      hash ^= g;
      hash = Math.imul(hash, 16777619);
      hash ^= b;
      hash = Math.imul(hash, 16777619);
    }
    return {
      width: w,
      height: h,
      nonEmpty,
      diffFromCorner,
      hash: hash >>> 0,
    };
  }, selector);
}

const NINE_SISTERS = ['zoe', 'gemma', 'tosi', 'mono', 'tetra', 'eliza', 'sage', 'flora', 'lumen'];
const EIGHT_DELIVERABLE_PAGES = [
  'music_box.html',
  'cad_viewer.html',
  'hypercard_adventure.html',
  'haeckel_studio.html',
  'time_machine.html',
  'pocket_zine.html',
  'biomimetics_sketchbook.html',
  'dreamwork.html',
];

const CASES = [];
function addCase(id, tier, feature, fn) {
  CASES.push({ id, tier, feature, fn });
}

// ===========================================================================
// TIER 1: Primary Happy-Path Browser Checks (45 cases)
// ===========================================================================

// --- E5: music_box.html (5) ---
addCase('T1_E5_test_t1_e5_load_and_epistemic', 1, 'E5', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'music_box.html');
  const preAudio = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(preAudio === 0, `Expected 0 pre-gesture AudioContext, got ${preAudio}`);
  const badge = await page.locator('#epistemicBadge').textContent();
  assertCond(badge.includes('executed=False'), `Missing executed=False in ${badge}`);
  assertCond(badge.includes('sentience_claimed=False'), `Missing sentience_claimed=False`);
  assertCond(badge.includes('cure_claim=False'), `Missing cure_claim=False`);
  assertCond(badge.includes('tokens_used=0'), `Missing tokens_used=0`);
  const status = await page.locator('#sidStatus').textContent();
  assertCond(status.includes('Zero Autoplay'), `Expected Zero Autoplay status, got ${status}`);
  return { preAudio };
});

addCase('T1_E5_test_t1_e5_poem_compose_metrics', 1, 'E5', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'music_box.html');
  const poem = 'Copper wire and copper stars,\nNine hex sisters hum behind copper bars.';
  await page.fill('#poemInput', poem);
  await page.click('#composeBtn');
  const mAtau = await page.locator('#mAtau').textContent();
  const mEntropy = await page.locator('#mEntropy').textContent();
  const mSyl = await page.locator('#mSyl').textContent();
  const mSister = await page.locator('#mSister').textContent();
  const chipCount = await page.locator('#wordChips .wchip').count();
  assertCond(Number(mAtau) > 0, `Expected positive A_tau, got ${mAtau}`);
  assertCond(Number(mEntropy) > 0, `Expected positive entropy, got ${mEntropy}`);
  assertCond(mSyl.includes('/'), `Unexpected syllable metric: ${mSyl}`);
  assertCond(mSister.trim().length > 0, 'Empty sister metric');
  assertCond(chipCount >= 8, `Expected >=8 word chips, got ${chipCount}`);
  return { mAtau, mEntropy, mSyl, chipCount };
});

addCase('T1_E5_test_t1_e5_play_on_click_and_stop', 1, 'E5', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'music_box.html');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'AudioContext created before click');
  await page.click('#playBtn');
  await page.waitForTimeout(80);
  const postAudio = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(postAudio >= 1, `Expected >=1 AudioContext after play click, got ${postAudio}`);
  const playingStatus = await page.locator('#sidStatus').textContent();
  assertCond(playingStatus.includes('Playing'), `Expected Playing status, got ${playingStatus}`);
  await page.click('#stopBtn');
  const stoppedStatus = await page.locator('#sidStatus').textContent();
  assertCond(stoppedStatus.includes('Stopped'), `Expected Stopped status, got ${stoppedStatus}`);
  return { postAudio };
});

addCase('T1_E5_test_t1_e5_wav_download_and_pcm', 1, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  await page.fill('#poemInput', 'Copper coil and honeycomb chime,\nThree SID voices keep steady time.');
  await page.click('#composeBtn');
  const dl = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't1_e5_music_box.wav'));
  return { artifacts: { wav: dl.path } };
});

addCase('T1_E5_test_t1_e5_mandala_png_and_braille', 1, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  const cvInfo = await inspectCanvas(page, '#mandalaCanvas');
  assertCond(cvInfo.diffFromCorner > 100, 'Mandala canvas appears blank');
  const dlPng = await saveDownload(page, () => page.click('#pngBtn'), path.join(outDir, 't1_e5_mandala.png'));
  const dlTxt = await saveDownload(
    page,
    () => page.click('#txtBrailleBtn'),
    path.join(outDir, 't1_e5_braille.txt'),
  );
  const brailleText = await page.locator('#brailleOut').textContent();
  assertCond(brailleText && brailleText.length > 200, 'Braille broadside output too short');
  return { metrics: { diffFromCorner: cvInfo.diffFromCorner }, artifacts: { png: dlPng.path, braille: dlTxt.path } };
});

// --- E7: cad_viewer.html (5) ---
addCase('T1_E7_test_t1_e7_ui_load_and_canvas_render', 1, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  await page.waitForSelector('#partList .part-btn');
  const partCount = await page.locator('#partList .part-btn').count();
  assertCond(partCount === 3, `Expected 3 CAD part buttons, got ${partCount}`);
  const bar = await page.locator('#epistemicBar').textContent();
  assertCond(bar.includes('executed=false') && bar.includes('tokens_used=0'), `Bad epistemicBar: ${bar}`);
  const cvInfo = await inspectCanvas(page, '#cv');
  assertCond(cvInfo.diffFromCorner > 150, 'CAD 3D canvas appears blank');
  return { partCount, diffFromCorner: cvInfo.diffFromCorner };
});

addCase('T1_E7_test_t1_e7_ui_switch_parts_14_15_16', 1, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  const seen = [];
  for (const pid of ['14', '15', '16']) {
    await page.click(`.part-btn[data-part-id="${pid}"]`);
    const info = await page.locator('#partInfo').textContent();
    const href = await page.locator('#dlLink').getAttribute('href');
    assertCond(info.includes(`${pid}_twistlock`), `Part info mismatch for ${pid}: ${info}`);
    assertCond(href && href.startsWith(`hardware/cad/stl/${pid}_`) && href.endsWith('.stl'), `Bad href: ${href}`);
    seen.push(href);
  }
  return { seen };
});

addCase('T1_E7_test_t1_e7_ui_mating_gauge_toggle', 1, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  const before = await inspectCanvas(page, '#cv');
  await page.click('#btnGauge');
  const active = await page.locator('#btnGauge').evaluate((el) => el.classList.contains('active'));
  assertCond(active, 'Expected #btnGauge to become active');
  const after = await inspectCanvas(page, '#cv');
  assertCond(after.hash !== before.hash, 'Expected canvas pixels to change when toggling 72mm gauge');
  await page.click('#btnGauge');
  const inactive = await page.locator('#btnGauge').evaluate((el) => !el.classList.contains('active'));
  assertCond(inactive, 'Expected #btnGauge to deactivate on second click');
  return { beforeHash: before.hash, afterHash: after.hash };
});

addCase('T1_E7_test_t1_e7_ui_wireframe_and_reset', 1, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  const baseCv = await inspectCanvas(page, '#cv');
  await page.click('#btnWire');
  assertCond(await page.locator('#btnWire').evaluate((el) => el.classList.contains('active')), 'Wireframe not active');
  const wireCv = await inspectCanvas(page, '#cv');
  assertCond(wireCv.hash !== baseCv.hash, 'Wireframe toggle did not update canvas');
  await page.click('#btnReset');
  assertCond(await page.locator('#btnWire').evaluate((el) => !el.classList.contains('active')), 'Reset did not clear wire');
  const zVal = await page.locator('#zSliceVal').textContent();
  const tVal = await page.locator('#twistVal').textContent();
  assertCond(zVal.includes('100%') && tVal.includes('45'), `Reset labels unexpected: ${zVal} / ${tVal}`);
  return { zVal, tVal };
});

addCase('T1_E7_test_t1_e7_ui_sliders_and_stl_download', 1, 'E7', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  await page.locator('#zSliceSlider').fill('50');
  await page.locator('#zSliceSlider').dispatchEvent('input');
  const zVal = await page.locator('#zSliceVal').textContent();
  assertCond(zVal.includes('50%'), `Expected 50% in zSliceVal, got ${zVal}`);
  await page.locator('#twistSlider').fill('15');
  await page.locator('#twistSlider').dispatchEvent('input');
  const tVal = await page.locator('#twistVal').textContent();
  assertCond(tVal.includes('15'), `Expected 15 deg in twistVal, got ${tVal}`);
  assertCond(
    await page.locator('#btnGauge').evaluate((el) => el.classList.contains('active')),
    'Twist slider should auto-enable mating gauge',
  );
  const dl = await saveDownload(page, () => page.click('#dlLink'), path.join(outDir, 't1_e7_part14.stl'));
  return { artifacts: { stl: dl.path } };
});

// --- E8: hypercard_adventure.html (5) ---
addCase('T1_E8_test_t1_e8_load_and_initial_state', 1, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'Pre-gesture AudioContext on HyperCard');
  const visited = await page.locator('#visitedCounter').textContent();
  const puzzles = await page.locator('#puzzleCounter').textContent();
  const vault = await page.locator('#vaultBadge').textContent();
  const hexCount = await page.locator('#hexMapContainer g.hex-node').count();
  assertCond(visited.includes('1 / 9'), `Unexpected visited counter: ${visited}`);
  assertCond(puzzles.includes('0 / 3'), `Unexpected puzzle counter: ${puzzles}`);
  assertCond(vault.includes('LOCKED'), `Unexpected vault badge: ${vault}`);
  assertCond(hexCount === 9, `Expected 9 hex nodes, got ${hexCount}`);
  return { hexCount };
});

addCase('T1_E8_test_t1_e8_walk_all_nine_sisters', 1, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  for (const s of NINE_SISTERS) {
    await page.click(`#hexMapContainer g.hex-node[data-sister="${s}"]`);
    const title = await page.locator('#curSisterTitle').textContent();
    assertCond(title.toLowerCase().includes(s), `Expected sister ${s} in title, got ${title}`);
  }
  const visited = await page.locator('#visitedCounter').textContent();
  assertCond(visited.includes('9 / 9'), `Expected Visited: 9 / 9, got ${visited}`);
  await page.click('#prevCardBtn');
  await page.click('#nextCardBtn');
  return { visited };
});

addCase('T1_E8_test_t1_e8_text_commands_and_compass', 1, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.fill('#cmdInput', 'LOOK');
  await page.click('#cmdRunBtn');
  await page.fill('#cmdInput', 'GO GEMMA');
  await page.click('#cmdRunBtn');
  let title = await page.locator('#curSisterTitle').textContent();
  assertCond(title.toLowerCase().includes('gemma'), `Expected gemma after GO GEMMA, got ${title}`);
  await page.click('#dirS');
  title = await page.locator('#curSisterTitle').textContent();
  assertCond(title.toLowerCase().includes('zoe'), `Expected zoe after S compass move, got ${title}`);
  await page.fill('#cmdInput', 'INVENTORY');
  await page.click('#cmdRunBtn');
  const logText = await page.locator('#adventureLog').textContent();
  assertCond(logText.includes('gemma') && logText.includes('2/9'), `Unexpected log text: ${logText}`);
  return { title };
});

addCase('T1_E8_test_t1_e8_puzzle1_echo_and_consensus', 1, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#tabP1');
  await page.click('#flagEchoBtn');
  let telemetry = await page.locator('#p1Telemetry').textContent();
  assertCond(telemetry.includes('Echo Flagged: YES'), `Expected Echo Flagged: YES, got ${telemetry}`);
  await page.click('#diversifyAgentsBtn');
  telemetry = await page.locator('#p1Telemetry').textContent();
  const status = await page.locator('#p1Status').textContent();
  assertCond(telemetry.includes('COORDINATE_CONSENSUS'), `Expected consensus telemetry, got ${telemetry}`);
  assertCond(status.trim() === 'SOLVED', `Expected SOLVED status, got ${status}`);
  return { telemetry };
});

addCase('T1_E8_test_t1_e8_puzzle2_vdi_and_puzzle3_sid', 1, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#tabP1');
  await page.click('#flagEchoBtn');
  await page.click('#diversifyAgentsBtn');

  await page.click('#tabP2');
  await page.selectOption('#vdiExtentsSelect', 'valid');
  await page.selectOption('#vdiPlineSelect', 'valid');
  await page.selectOption('#vdiEofSelect', 'valid');
  await page.click('#repairVdiBtn');
  assertCond((await page.locator('#p2Status').textContent()).trim() === 'SOLVED', 'P2 should be SOLVED');
  const vdiCv = await inspectCanvas(page, '#vdiCanvas');
  assertCond(vdiCv.diffFromCorner > 100, 'VDI canvas blank');

  await page.click('#tabP3');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'AudioContext before SID audition');
  await page.click('#sidAuditionBtn');
  const postAudition = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(postAudition >= 1, 'Expected AudioContext after #sidAuditionBtn click');
  await page.click('#sidTuneLockBtn');
  assertCond((await page.locator('#p3Status').textContent()).trim() === 'SOLVED', 'P3 should be SOLVED');
  assertCond((await page.locator('#puzzleCounter').textContent()).includes('3 / 3'), 'Expected 3/3 puzzles solved');
  assertCond((await page.locator('#vaultBadge').textContent()).includes('UNLOCKED'), 'Expected Vault UNLOCKED');
  assertCond(
    await page.locator('#vaultUnlockedBox').evaluate((el) => el.classList.contains('open')),
    'Expected #vaultUnlockedBox.open',
  );
  return { postAudition };
});

// --- E9: haeckel_studio.html (5) ---
addCase('T1_E9_test_t1_e9_ui_load_and_epistemic', 1, 'E9', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  const svgCount = await page.locator('#svg-host svg').count();
  assertCond(svgCount === 1, 'Expected SVG preview in #svg-host');
  const badges = await page.locator('#epistemic-badges').textContent();
  assertCond(
    badges.includes('executed=false') && badges.includes('tokens_used=0') && badges.includes('zero_cdn=true'),
    `Bad badges: ${badges}`,
  );
  return { svgCount };
});

addCase('T1_E9_test_t1_e9_ui_switch_all_four_motifs', 1, 'E9', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  const captions = {};
  for (const motif of ['radiolarian', 'cajal', 'phyllotaxis', 'girih']) {
    await page.selectOption('#motif-select', motif);
    const cap = await page.locator('#formula-caption').textContent();
    const svgLen = (await page.locator('#svg-host').innerHTML()).length;
    assertCond(cap.trim().length > 5 && svgLen > 200, `Empty render for ${motif}`);
    captions[motif] = cap;
  }
  assertCond(new Set(Object.values(captions)).size === 4, 'Expected 4 distinct motif captions');
  return { captions };
});

addCase('T1_E9_test_t1_e9_ui_palettes_and_sliders', 1, 'E9', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.click('#pal-blueprint');
  const bpSvg = await page.locator('#svg-host').innerHTML();
  await page.click('#pal-vellum');
  const velSvg = await page.locator('#svg-host').innerHTML();
  assertCond(bpSvg !== velSvg, 'Blueprint vs Vellum SVG did not change');
  await page.fill('#concept-input', 'Chitin Symmetry');
  await page.locator('#seed-slider').fill('321');
  await page.locator('#seed-slider').dispatchEvent('input');
  await page.locator('#order-slider').fill('6');
  await page.locator('#order-slider').dispatchEvent('input');
  assertCond((await page.locator('#seed-val').textContent()).trim() === '321', 'Seed val did not update');
  assertCond((await page.locator('#order-val').textContent()).trim() === '6', 'Order val did not update');
  return { updated: true };
});

addCase('T1_E9_test_t1_e9_ui_export_svg', 1, 'E9', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.selectOption('#motif-select', 'girih');
  const dl = await saveDownload(
    page,
    () => page.click('#btn-download-svg'),
    path.join(outDir, 't1_e9_girih.svg'),
  );
  return { artifacts: { svg: dl.path } };
});

addCase('T1_E9_test_t1_e9_ui_export_png_and_braille', 1, 'E9', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.selectOption('#motif-select', 'phyllotaxis');
  const dlPng = await saveDownload(
    page,
    () => page.click('#btn-download-png'),
    path.join(outDir, 't1_e9_phyllotaxis.png'),
  );
  const dlTxt = await saveDownload(
    page,
    () => page.click('#btn-download-braille'),
    path.join(outDir, 't1_e9_braille.txt'),
  );
  const brailleText = await page.locator('#braille-pre').textContent();
  assertCond(brailleText && brailleText.length > 200, 'Haeckel Braille output empty');
  return { artifacts: { png: dlPng.path, braille: dlTxt.path } };
});

// --- E10: time_machine.html + time_machine.js (5) ---
addCase('T1_E10_test_t1_e10_load_and_api_surface', 1, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  const api = await page.evaluate(() => {
    const tm = window.ZoeTimeMachine;
    return tm
      ? {
          order: tm.SKIN_ORDER,
          current: tm.getSkin(),
          sound: tm.isSoundEnabled(),
          preAudio: window.__audioContextsCreated,
        }
      : null;
  });
  assertCond(api !== null, 'window.ZoeTimeMachine missing');
  assertCond(api.order.length === 5, `Expected 5 skins, got ${api.order.length}`);
  assertCond(api.preAudio === 0, `Expected 0 pre-gesture AudioContext, got ${api.preAudio}`);
  return api;
});

addCase('T1_E10_test_t1_e10_switch_all_five_skins', 1, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  const snapshots = {};
  for (const skinId of ['sm124', 'amiga13', 'lisa', 'nextstep', 'acidburn']) {
    await page.click(`.tm-skin-btn[data-tm-skin-btn="${skinId}"]`);
    const snap = await page.evaluate(() => {
      const cs = getComputedStyle(document.documentElement);
      return {
        attr: document.documentElement.dataset.tmSkin,
        bg: cs.getPropertyValue('--bg').trim(),
        panel: cs.getPropertyValue('--panel').trim(),
        ink: cs.getPropertyValue('--ink').trim(),
        cyan: cs.getPropertyValue('--cyan').trim(),
        pill: document.getElementById('activeSkinPill')?.textContent || '',
      };
    });
    assertCond(snap.attr === skinId, `Expected dataset.tmSkin=${skinId}, got ${snap.attr}`);
    assertCond(snap.bg && snap.ink, `Missing CSS variables for ${skinId}`);
    snapshots[skinId] = snap;
  }
  const uniqueBg = new Set(Object.values(snapshots).map((s) => `${s.bg}|${s.ink}|${s.cyan}`));
  assertCond(uniqueBg.size === 5, 'Expected 5 distinct CSS variable palettes across skins');
  return { skins: Object.keys(snapshots) };
});

addCase('T1_E10_test_t1_e10_tokens_tab_and_scale_slider', 1, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  await page.click('button.tab-btn[data-tab="tokens"]');
  const tokensVisible = await page.locator('#pane-tokens').isVisible();
  assertCond(tokensVisible, 'Expected #pane-tokens to be visible');
  const dump = await page.locator('#tokenDump').textContent();
  assertCond(dump.includes('data-tm-skin=') && dump.includes('--bg:') && dump.includes('--cyan:'), `Unexpected tokenDump: ${dump}`);
  await page.click('button.tab-btn[data-tab="workbench"]');
  await page.locator('#scaleRange').fill('115');
  await page.locator('#scaleRange').dispatchEvent('input');
  assertCond((await page.locator('#scaleReadout').textContent()).includes('115'), 'Scale readout did not update');
  return { dumpLen: dump.length };
});

addCase('T1_E10_test_t1_e10_click_audio_toggle_and_keys', 1, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  const soundBtn = page.locator('.tm-sound-btn[data-tm-sound-toggle]');
  assertCond((await soundBtn.getAttribute('aria-pressed')) === 'false', 'Sound should start OFF');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'AudioContext before toggle');
  await soundBtn.click();
  assertCond((await soundBtn.getAttribute('aria-pressed')) === 'true', 'Sound should be ON');
  await page.click('.key-btn');
  const postAudio = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(postAudio >= 1, `Expected AudioContext after sound toggle + key click, got ${postAudio}`);
  return { postAudio };
});

addCase('T1_E10_test_t1_e10_era_preset_and_canvas_preview', 1, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  await page.selectOption('#eraPresetSelect', 'lisa');
  assertCond((await page.evaluate(() => window.ZoeTimeMachine.getSkin())) === 'lisa', 'Preset did not apply lisa');
  const cvInfo = await inspectCanvas(page, '#tmPreviewCanvas');
  assertCond(cvInfo.diffFromCorner > 100, 'Time Machine preview canvas appears blank');
  const log = await page.locator('#tmConsole').textContent();
  assertCond(log.includes('lisa'), `Expected lisa in console log, got ${log}`);
  return { diffFromCorner: cvInfo.diffFromCorner };
});

// --- E11: pocket_zine.html (5) ---
addCase('T1_E11_test_t1_e11_ui_load_and_eight_panels', 1, 'E11', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const svgMeta = await page.evaluate(() => {
    const svg = document.querySelector('#sheet-host svg');
    if (!svg) return null;
    const panels = [];
    for (let i = 1; i <= 8; i++) {
      const el = svg.querySelector(`#panel-page-${i}`);
      panels.push({ page: i, exists: Boolean(el), transform: el ? el.getAttribute('transform') || '' : '' });
    }
    return {
      width: svg.getAttribute('width'),
      height: svg.getAttribute('height'),
      viewBox: svg.getAttribute('viewBox'),
      panels,
    };
  });
  assertCond(svgMeta && svgMeta.width === '11in' && svgMeta.height === '8.5in', `Unexpected zine size: ${JSON.stringify(svgMeta)}`);
  assertCond(svgMeta.panels.every((p) => p.exists), 'Missing one or more of #panel-page-1..8');
  return { viewBox: svgMeta.viewBox };
});

addCase('T1_E11_test_t1_e11_ui_top_row_imposition_180deg', 1, 'E11', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const transforms = await page.evaluate(() => {
    const out = {};
    for (let i = 1; i <= 8; i++) {
      out[i] = document.querySelector(`#panel-page-${i}`)?.getAttribute('transform') || '';
    }
    return out;
  });
  for (const topPg of [7, 6, 5, 4]) {
    assertCond(transforms[topPg].includes('rotate(180'), `Top-row page ${topPg} missing rotate(180): ${transforms[topPg]}`);
  }
  for (const botPg of [8, 1, 2, 3]) {
    assertCond(!transforms[botPg].includes('rotate(180'), `Bottom-row page ${botPg} unexpectedly rotated: ${transforms[botPg]}`);
  }
  const hasGuides = await page.locator('#fold-and-cut-guides').count();
  assertCond(hasGuides === 1, 'Expected #fold-and-cut-guides on flat sheet');
  return { transforms };
});

addCase('T1_E11_test_t1_e11_ui_tabs_and_reader_navigation', 1, 'E11', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  await page.click('#tab-reader');
  assertCond(await page.locator('#view-reader').isVisible(), 'Reader view should be visible');
  assertCond((await page.locator('#reader-svg-host svg').count()) === 1, 'Reader SVG missing');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 1 of 8'), 'Expected Page 1 of 8');
  await page.click('#btn-next-page');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 2 of 8'), 'Expected Page 2 of 8');
  await page.click('#btn-prev-page');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 1 of 8'), 'Expected Page 1 of 8');
  await page.click('#tab-fold');
  assertCond(await page.locator('#view-fold').isVisible(), 'Fold view should be visible');
  return { ok: true };
});

addCase('T1_E11_test_t1_e11_ui_print_spy_and_media_print', 1, 'E11', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const hasMediaPrint = await page.evaluate(() => {
    for (const sheet of document.styleSheets) {
      for (const rule of sheet.cssRules || []) {
        if (rule.conditionText && rule.conditionText.includes('print')) return true;
      }
    }
    return false;
  });
  assertCond(hasMediaPrint, 'Missing @media print CSS rule');
  await page.click('#btn-print');
  const printCalls = await page.evaluate(() => window.__printCalls);
  assertCond(printCalls >= 1, `Expected window.print spy >=1, got ${printCalls}`);
  await page.emulateMedia({ media: 'print' });
  const printLayout = await page.evaluate(() => ({
    headerDisplay: getComputedStyle(document.querySelector('header')).display,
    toolbarDisplay: getComputedStyle(document.querySelector('.toolbar')).display,
    sheetDisplay: getComputedStyle(document.getElementById('view-sheet')).display,
  }));
  assertCond(printLayout.headerDisplay === 'none' && printLayout.toolbarDisplay === 'none', `Chrome UI not hidden in print: ${JSON.stringify(printLayout)}`);
  assertCond(printLayout.sheetDisplay === 'block', `Sheet not block in print: ${JSON.stringify(printLayout)}`);
  await page.emulateMedia({ media: 'screen' });
  return { printCalls, printLayout };
});

addCase('T1_E11_test_t1_e11_ui_download_svg', 1, 'E11', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const dl = await saveDownload(
    page,
    () => page.click('#btn-download-svg'),
    path.join(outDir, 't1_e11_pocket_zine.svg'),
  );
  return { artifacts: { svg: dl.path } };
});

// --- E12: biomimetics_sketchbook.html (5) ---
addCase('T1_E12_test_t1_e12_ui_load_and_mesh_audit', 1, 'E12', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  const audit = await page.locator('#mesh-audit').textContent();
  assertCond(audit.includes('watertight: TRUE') && audit.includes('open_edges: 0'), `Bad mesh audit: ${audit}`);
  assertCond((await page.locator('#svg-host svg').count()) === 1, 'Missing #svg-host svg');
  const cvInfo = await inspectCanvas(page, '#mesh3d-canvas');
  assertCond(cvInfo.diffFromCorner > 100, 'Biomimetic 3D canvas blank');
  const braille = await page.locator('#braille-pre').textContent();
  assertCond(braille && braille.length > 200, 'Biomimetic Braille empty');
  return { audit };
});

addCase('T1_E12_test_t1_e12_ui_switch_all_five_structures', 1, 'E12', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  const audits = {};
  for (const st of ['nautilus', 'dragonfly', 'maple', 'honeycomb', 'cajal']) {
    await page.selectOption('#structure-select', st);
    const audit = await page.locator('#mesh-audit').textContent();
    assertCond(audit.includes(`structure: ${st}`), `Audit missing ${st}: ${audit}`);
    assertCond(audit.includes('watertight: TRUE'), `Structure ${st} not watertight: ${audit}`);
    audits[st] = audit.trim();
  }
  return { structures: Object.keys(audits) };
});

addCase('T1_E12_test_t1_e12_ui_live_sliders_and_tune_pad', 1, 'E12', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  const auditBefore = await page.locator('#mesh-audit').textContent();
  await page.locator('#turns-slider').fill('3.2');
  await page.locator('#turns-slider').dispatchEvent('input');
  await page.locator('#scale-slider').fill('1.4');
  await page.locator('#scale-slider').dispatchEvent('input');
  assertCond((await page.locator('#turns-val').textContent()).trim() === '3.2', 'turns-val did not update');
  assertCond((await page.locator('#scale-val').textContent()).trim() === '1.4', 'scale-val did not update');
  const box = await page.locator('#tune-canvas').boundingBox();
  await page.mouse.move(box.x + 20, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width - 20, box.y + 15);
  await page.mouse.up();
  const auditAfter = await page.locator('#mesh-audit').textContent();
  assertCond(auditAfter !== auditBefore && auditAfter.includes('watertight: TRUE'), 'Mesh audit did not update live');
  return { changed: true };
});

addCase('T1_E12_test_t1_e12_ui_export_svg_and_braille', 1, 'E12', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  await page.selectOption('#structure-select', 'dragonfly');
  const dlSvg = await saveDownload(
    page,
    () => page.click('#btn-download-svg'),
    path.join(outDir, 't1_e12_dragonfly.svg'),
  );
  const dlTxt = await saveDownload(
    page,
    () => page.click('#btn-download-braille'),
    path.join(outDir, 't1_e12_dragonfly_braille.txt'),
  );
  return { artifacts: { svg: dlSvg.path, braille: dlTxt.path } };
});

addCase('T1_E12_test_t1_e12_ui_export_watertight_stl', 1, 'E12', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  await page.selectOption('#structure-select', 'nautilus');
  const dlStl = await saveDownload(
    page,
    () => page.click('#btn-download-stl'),
    path.join(outDir, 't1_e12_nautilus.stl'),
  );
  return { artifacts: { stl: dlStl.path } };
});

// --- E14: dreamwork.html (5) ---
addCase('T1_E14_test_t1_e14_load_and_firewall_badges', 1, 'E14', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  const badges = await page.locator('#firewallBadges').textContent();
  for (const token of [
    'dream_proposal',
    'executed=False',
    'belief_updated=False',
    'sentience_claimed=False',
    'cure_claim=False',
    'tokens_used=0',
  ]) {
    assertCond(badges.includes(token), `Missing firewall badge ${token}`);
  }
  return { ok: true };
});

addCase('T1_E14_test_t1_e14_add_seed_and_rem_sweep', 1, 'E14', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#clearSeedsBtn');
  await page.selectOption('#sisterSelect', 'flora');
  await page.fill('#motifInput', 'bioluminescent maple helix');
  await page.click('#addSeedBtn');
  await page.selectOption('#sisterSelect', 'mono');
  await page.fill('#motifInput', 'titanium bayonet notch');
  await page.click('#addSeedBtn');
  await page.click('#runSweepBtn');

  const verdict = (await page.locator('#verdictBadge').textContent()).trim();
  const dk = Number(await page.locator('#metricDk').textContent());
  const ck = Number(await page.locator('#metricCk').textContent());
  const atau = Number(await page.locator('#metricAtau').textContent());
  const cands = await page.locator('#candidatesList .cand-item').count();
  assertCond(verdict === 'COORDINATE_CONSENSUS', `Expected COORDINATE_CONSENSUS, got ${verdict}`);
  assertCond(dk > 0 && ck > 0 && atau > 0 && cands >= 1, `Invalid metrics: dk=${dk} ck=${ck} atau=${atau} cands=${cands}`);
  return { verdict, dk, ck, atau, cands };
});

addCase('T1_E14_test_t1_e14_constellation_click_and_canvas', 1, 'E14', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  const cvInfo = await inspectCanvas(page, '#constellationCanvas');
  assertCond(cvInfo.diffFromCorner > 150, 'Constellation canvas appears blank');
  const box = await page.locator('#constellationCanvas').boundingBox();
  // zoe is at center (0.5 * width, 0.52 * height)
  await page.mouse.click(box.x + box.width * 0.5, box.y + box.height * 0.52);
  const status = await page.locator('#constellationStatus').textContent();
  assertCond(status.includes('zoe'), `Expected zoe selection on center click, got ${status}`);
  return { status };
});

addCase('T1_E14_test_t1_e14_export_dream_card_json_and_seal', 1, 'E14', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#verifySealBtn');
  const sealStatus = await page.locator('#sealStatus').textContent();
  assertCond(sealStatus.includes('VALID'), `Expected VALID seal status, got ${sealStatus}`);
  const dl = await saveDownload(
    page,
    () => page.click('#exportJsonBtn'),
    path.join(outDir, 't1_e14_dream_card.json'),
  );
  return { artifacts: { json: dl.path } };
});

addCase('T1_E14_test_t1_e14_export_constellation_svg', 1, 'E14', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  const dl = await saveDownload(
    page,
    () => page.click('#exportSvgBtn'),
    path.join(outDir, 't1_e14_constellation.svg'),
  );
  return { artifacts: { svg: dl.path } };
});

// --- E15: index.html (5) ---
addCase('T1_E15_test_t1_e15_load_and_zero_errors', 1, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const title = await page.title();
  assertCond(title.includes('Zoe Creative'), `Unexpected hub title: ${title}`);
  return { title };
});

addCase('T1_E15_test_t1_e15_all_eight_relative_links', 1, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const hrefs = await page.locator('#showcaseGrid .app-card a.app-link').evaluateAll((els) =>
    els.map((el) => el.getAttribute('href')),
  );
  assertCond(hrefs.length === 8, `Expected 8 app links, got ${hrefs.length}`);
  for (const expected of EIGHT_DELIVERABLE_PAGES) {
    assertCond(hrefs.includes(expected), `Missing relative link ${expected} in ${JSON.stringify(hrefs)}`);
  }
  for (const h of hrefs) {
    assertCond(h && !h.startsWith('/') && !h.includes(':'), `Link must be clean relative path: ${h}`);
  }
  return { hrefs };
});

addCase('T1_E15_test_t1_e15_epistemic_badges_rendered', 1, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const bodyText = await page.locator('body').textContent();
  for (const token of [
    'executed=False',
    'sentience_claimed=False',
    'cure_claim=False',
    'tokens_used=0',
    'Zero CDNs',
    'Zero Autoplay',
  ]) {
    assertCond(bodyText.includes(token), `Hub missing epistemic/hygiene badge: ${token}`);
  }
  return { ok: true };
});

addCase('T1_E15_test_t1_e15_category_tabs_filter', 1, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const expectedCounts = [
    ['cad-hardware', 2],
    ['audio-retro', 3],
    ['science-print', 2],
    ['cognition', 1],
    ['all', 8],
  ];
  for (const [cat, expected] of expectedCounts) {
    await page.click(`.tab-btn[data-cat="${cat}"]`);
    const visibleCount = await page.locator('#showcaseGrid .app-card:not(.hidden)').count();
    assertCond(visibleCount === expected, `Category ${cat}: expected ${expected} cards, got ${visibleCount}`);
  }
  return { ok: true };
});

addCase('T1_E15_test_t1_e15_search_and_hex_map_click', 1, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  await page.fill('#hubSearch', 'dreamwork');
  assertCond((await page.locator('#showcaseGrid .app-card:not(.hidden)').count()) === 1, 'Search dreamwork != 1 card');
  await page.fill('#hubSearch', '');
  assertCond((await page.locator('#showcaseGrid .app-card:not(.hidden)').count()) === 8, 'Clearing search did not restore 8');
  const hexGroups = page.locator('#hubHexWrap svg g');
  const gCount = await hexGroups.count();
  assertCond(gCount === 9, `Expected 9 hex groups in hub map, got ${gCount}`);
  await hexGroups.nth(1).click();
  const readout = await page.locator('#hubSisterReadout').textContent();
  assertCond(readout.includes('(') && readout.includes(')'), `Unexpected hex readout: ${readout}`);
  return { readout };
});

// ===========================================================================
// TIER 2: Boundary, Edge-Case & Adversarial UI Checks (45 cases)
// ===========================================================================

// --- E5 Tier 2 (5) ---
addCase('T2_E5_test_t2_e5_empty_and_whitespace_poem_boundary', 2, 'E5', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'music_box.html');
  for (const text of ['', '   \n\t  ', '... --- !!!']) {
    await page.fill('#poemInput', text);
    await page.click('#composeBtn');
    const atau = await page.locator('#mAtau').textContent();
    const braille = await page.locator('#brailleOut').textContent();
    const banner = await page.locator('#statusBanner').textContent();
    assertCond(atau.trim() === '0', `Expected mAtau=0 on empty/punct poem, got ${atau}`);
    assertCond(braille === '', 'Expected empty brailleOut on empty/punct poem');
    assertCond(banner.includes('Enter at least one word'), `Expected prompt banner, got ${banner}`);
    await page.click('#playBtn');
    await page.click('#wavBtn');
    await page.click('#pngBtn');
    assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'AudioContext created on empty poem');
  }
  return { ok: true };
});

addCase('T2_E5_test_t2_e5_minimal_and_unicode_poem_boundary', 2, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  await page.fill('#poemInput', 'Star.');
  await page.click('#composeBtn');
  assertCond(!Number.isNaN(Number(await page.locator('#mAtau').textContent())), 'NaN A_tau on minimal poem');
  const dlMin = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't2_e5_min.wav'));

  await page.fill('#poemInput', 'Éclair naïve Ω β twilight starlight!');
  await page.click('#composeBtn');
  const braille = await page.locator('#brailleOut').textContent();
  assertCond(braille && braille.length > 100, 'Unicode poem failed Braille render');
  return { artifacts: { wav: dlMin.path } };
});

addCase('T2_E5_test_t2_e5_long_poem_step_cap', 2, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  const words = Array.from({ length: 120 }, (_, i) => `petal${i % 13}`).join(' ');
  await page.fill('#poemInput', words);
  await page.click('#composeBtn');
  const dl = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't2_e5_long.wav'));
  return { artifacts: { wav: dl.path } };
});

addCase('T2_E5_test_t2_e5_pal_vs_ntsc_clock_and_tau_bounds', 2, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  await page.selectOption('#clockSelect', 'pal');
  await page.fill('#tauInput', '0.01');
  await page.click('#composeBtn');
  const atauLow = Number(await page.locator('#mAtau').textContent());
  const dlPal = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't2_e5_pal.wav'));

  await page.selectOption('#clockSelect', 'ntsc');
  await page.fill('#tauInput', '0.95');
  await page.click('#composeBtn');
  const atauHigh = Number(await page.locator('#mAtau').textContent());
  const dlNtsc = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't2_e5_ntsc.wav'));

  assertCond(atauLow >= atauHigh, `Expected tau=0.01 (${atauLow}) >= tau=0.95 (${atauHigh})`);
  return { atauLow, atauHigh, artifacts: { wav_pal: dlPal.path, wav_ntsc: dlNtsc.path } };
});

addCase('T2_E5_test_t2_e5_mandala_sectors_and_pointer_paint', 2, 'E5', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'music_box.html');
  await page.selectOption('#sectorsSelect', '4');
  await page.click('#composeBtn');
  const cv4 = await inspectCanvas(page, '#mandalaCanvas');
  await page.selectOption('#sectorsSelect', '16');
  await page.uncheck('#mirrorCheck');
  await page.click('#composeBtn');
  const cv16 = await inspectCanvas(page, '#mandalaCanvas');
  assertCond(cv4.hash !== cv16.hash, 'Sector/mirror change did not alter mandala canvas');
  const box = await page.locator('#mandalaCanvas').boundingBox();
  await page.mouse.move(box.x + box.width * 0.6, box.y + box.height * 0.4);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.72, box.y + box.height * 0.55);
  await page.mouse.up();
  const cvPainted = await inspectCanvas(page, '#mandalaCanvas');
  assertCond(cvPainted.hash !== cv16.hash, 'Pointer symmetry paint did not modify mandala canvas');
  return { ok: true };
});

// --- E7 Tier 2 (5) ---
addCase('T2_E7_test_t2_e7_ui_zslice_min_max_canvas_diff', 2, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  const fullCv = await inspectCanvas(page, '#cv');
  await page.locator('#zSliceSlider').fill('5');
  await page.locator('#zSliceSlider').dispatchEvent('input');
  const zVal = await page.locator('#zSliceVal').textContent();
  assertCond(zVal.includes('5%'), `Expected 5% label, got ${zVal}`);
  const minCv = await inspectCanvas(page, '#cv');
  assertCond(minCv.hash !== fullCv.hash, 'Z-slice 5% vs 100% did not change 3D canvas');
  return { zVal };
});

addCase('T2_E7_test_t2_e7_ui_twist_zero_to_locked', 2, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  await page.locator('#twistSlider').fill('0');
  await page.locator('#twistSlider').dispatchEvent('input');
  assertCond((await page.locator('#twistVal').textContent()).includes('0° Entry'), 'Expected 0° Entry');
  assertCond(await page.locator('#btnGauge').evaluate((el) => el.classList.contains('active')), 'Gauge not auto-on');
  await page.locator('#twistSlider').fill('45');
  await page.locator('#twistSlider').dispatchEvent('input');
  assertCond((await page.locator('#twistVal').textContent()).includes('45° Locked'), 'Expected 45° Locked');
  return { ok: true };
});

addCase('T2_E7_test_t2_e7_ui_orbit_drag_and_wheel_zoom', 2, 'E7', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  const before = await inspectCanvas(page, '#cv');
  const box = await page.locator('#cv').boundingBox();
  await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.72, box.y + box.height * 0.35, { steps: 5 });
  await page.mouse.up();
  await page.mouse.wheel(0, -240);
  await page.waitForTimeout(60);
  const orbited = await inspectCanvas(page, '#cv');
  assertCond(orbited.hash !== before.hash, 'Orbit drag + wheel zoom did not alter CAD canvas');
  await page.click('#btnReset');
  const reset = await inspectCanvas(page, '#cv');
  assertCond(reset.hash === before.hash, 'Reset did not restore initial CAD projection');
  return { ok: true };
});

addCase('T2_E7_test_t2_e7_ui_download_all_three_parts_stl', 2, 'E7', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  const artifacts = {};
  for (const pid of ['14', '15', '16']) {
    await page.click(`.part-btn[data-part-id="${pid}"]`);
    const dl = await saveDownload(page, () => page.click('#dlLink'), path.join(outDir, `t2_e7_part_${pid}.stl`));
    artifacts[`stl_${pid}`] = dl.path;
  }
  return { artifacts };
});

addCase('T2_E7_test_t2_e7_ui_mobile_viewport_layout', 2, 'E7', async ({ browser, baseUrl }) => {
  const { context, page, guards } = await createGuardedPage(browser, { width: 390, height: 844 });
  try {
    await openPage(page, baseUrl, 'cad_viewer.html');
    const metrics = await page.evaluate(() => ({
      scrollW: document.documentElement.scrollWidth,
      innerW: window.innerWidth,
      cvRect: document.getElementById('cv').getBoundingClientRect().width,
    }));
    assertCond(metrics.cvRect > 150, `CAD canvas width collapsed on mobile: ${metrics.cvRect}`);
    assertCond(metrics.scrollW <= metrics.innerW + 2, `Horizontal overflow on mobile: ${metrics.scrollW} > ${metrics.innerW}`);
    assertCond(guards.consoleErrors.length === 0 && guards.pageErrors.length === 0, 'Errors on mobile CAD viewer');
    return metrics;
  } finally {
    await context.close();
  }
});

// --- E8 Tier 2 (5) ---
addCase('T2_E8_test_t2_e8_invalid_command_and_blocked_direction', 2, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.fill('#cmdInput', 'UNKNOWN_XYZ_CMD');
  await page.click('#cmdRunBtn');
  await page.fill('#cmdInput', 'GO ATLANTIS');
  await page.click('#cmdRunBtn');
  const log = await page.locator('#adventureLog').textContent();
  assertCond(log.includes('Unrecognized command') && log.includes('Unknown direction'), 'Missing error messages in log');
  await page.click('#hexMapContainer g.hex-node[data-sister="mono"]');
  for (const dir of ['N', 'NE', 'SE', 'S']) {
    assertCond(await page.locator(`#dir${dir}`).isDisabled(), `Expected #dir${dir} disabled at mono`);
  }
  assertCond(!(await page.locator('#dirSW').isDisabled()), 'Expected #dirSW enabled at mono');
  assertCond(!(await page.locator('#dirNW').isDisabled()), 'Expected #dirNW enabled at mono');
  return { ok: true };
});

addCase('T2_E8_test_t2_e8_echo_clone_vectors_warn_not_solve', 2, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#tabP1');
  await page.selectOption('#p1VecB', '0.80,0.10,0.10');
  await page.selectOption('#p1VecC', '0.80,0.10,0.10');
  await page.click('#flagEchoBtn');
  const tel = await page.locator('#p1Telemetry').textContent();
  const status = (await page.locator('#p1Status').textContent()).trim();
  assertCond(tel.includes('ECHO_CHAMBER_WARNING'), `Expected ECHO_CHAMBER_WARNING, got ${tel}`);
  assertCond(status === 'UNSOLVED', `Clone vectors must NOT solve P1, got ${status}`);
  return { tel };
});

addCase('T2_E8_test_t2_e8_broken_vdi_rejected', 2, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#tabP2');
  await page.selectOption('#vdiExtentsSelect', 'valid');
  await page.selectOption('#vdiPlineSelect', 'valid');
  await page.selectOption('#vdiEofSelect', 'broken');
  assertCond((await page.locator('#p2Status').textContent()).trim() === 'UNSOLVED', 'Partial VDI should stay UNSOLVED');
  await page.selectOption('#vdiEofSelect', 'valid');
  assertCond((await page.locator('#p2Status').textContent()).trim() === 'SOLVED', 'All-valid VDI should solve P2');
  return { ok: true };
});

addCase('T2_E8_test_t2_e8_detuned_sid_blocked_from_lock', 2, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#tabP3');
  await page.selectOption('#sidLeadSelect', '330');
  await page.selectOption('#sidTriadSelect', 'tritone');
  await setRange(page, '#sidFilterCutoff', '600');
  const reg = await page.locator('#sidRegReadout').textContent();
  assertCond(reg.includes('Fn=0x15F') && reg.includes('PAL'), `Unexpected SID reg readout: ${reg}`);
  assertCond((await page.locator('#p3Status').textContent()).trim() === 'UNSOLVED', 'Detuned P3 should stay UNSOLVED');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'Pre-gesture AudioContext in P3');
  await page.click('#sidAuditionBtn');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) >= 1, 'Expected AudioContext after audition');
  return { reg };
});

addCase('T2_E8_test_t2_e8_vault_remains_locked_until_all_three', 2, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#tabP1');
  await page.click('#flagEchoBtn');
  await page.click('#diversifyAgentsBtn');
  await page.click('#tabP2');
  await page.selectOption('#vdiExtentsSelect', 'valid');
  await page.selectOption('#vdiPlineSelect', 'valid');
  await page.selectOption('#vdiEofSelect', 'valid');
  await page.click('#repairVdiBtn');
  assertCond((await page.locator('#puzzleCounter').textContent()).includes('2 / 3'), 'Expected 2 / 3 puzzles');
  assertCond((await page.locator('#vaultBadge').textContent()).includes('LOCKED'), 'Vault unlocked prematurely');
  assertCond(
    !(await page.locator('#vaultUnlockedBox').evaluate((el) => el.classList.contains('open'))),
    '#vaultUnlockedBox should not have .open at 2/3',
  );
  return { ok: true };
});

// --- E9 Tier 2 (5) ---
addCase('T2_E9_test_t2_e9_ui_empty_concept_fallback', 2, 'E9', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.fill('#concept-input', '');
  const svgHtml = await page.locator('#svg-host').innerHTML();
  assertCond(svgHtml.includes('<svg') && !svgHtml.includes('NaN'), 'Empty concept produced invalid SVG');
  return { svgLen: svgHtml.length };
});

addCase('T2_E9_test_t2_e9_ui_extreme_seed_and_order_bounds', 2, 'E9', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.locator('#seed-slider').fill('1');
  await page.locator('#seed-slider').dispatchEvent('input');
  await page.locator('#order-slider').fill('2');
  await page.locator('#order-slider').dispatchEvent('input');
  const svgMin = await page.locator('#svg-host').innerHTML();

  await page.locator('#seed-slider').fill('999');
  await page.locator('#seed-slider').dispatchEvent('input');
  await page.locator('#order-slider').fill('8');
  await page.locator('#order-slider').dispatchEvent('input');
  const svgMax = await page.locator('#svg-host').innerHTML();
  assertCond(svgMin !== svgMax && !svgMax.includes('NaN'), 'Extreme seed/order failed to diverge cleanly');
  return { ok: true };
});

addCase('T2_E9_test_t2_e9_ui_all_four_motifs_distinct_svg', 2, 'E9', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  const svgs = new Set();
  for (const m of ['radiolarian', 'cajal', 'phyllotaxis', 'girih']) {
    await page.selectOption('#motif-select', m);
    svgs.add(await page.locator('#svg-host').innerHTML());
  }
  assertCond(svgs.size === 4, 'Expected 4 distinct Haeckel SVG outputs');
  return { distinct: svgs.size };
});

addCase('T2_E9_test_t2_e9_ui_vellum_vs_blueprint_png_diff', 2, 'E9', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.click('#pal-vellum');
  const dlV = await saveDownload(page, () => page.click('#btn-download-png'), path.join(outDir, 't2_e9_vellum.png'));
  await page.click('#pal-blueprint');
  const dlB = await saveDownload(page, () => page.click('#btn-download-png'), path.join(outDir, 't2_e9_blueprint.png'));
  return { artifacts: { png_vellum: dlV.path, png_blueprint: dlB.path } };
});

addCase('T2_E9_test_t2_e9_ui_svg_braille_zero_home_leak', 2, 'E9', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.selectOption('#motif-select', 'cajal');
  const dlSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't2_e9_cajal.svg'));
  const dlTxt = await saveDownload(
    page,
    () => page.click('#btn-download-braille'),
    path.join(outDir, 't2_e9_cajal_braille.txt'),
  );
  return { artifacts: { svg: dlSvg.path, braille: dlTxt.path } };
});

// --- E10 Tier 2 (5) ---
addCase('T2_E10_test_t2_e10_unknown_skin_rejected_safely', 2, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  const res = await page.evaluate(() => {
    const before = window.ZoeTimeMachine.getSkin();
    const ret = window.ZoeTimeMachine.applySkin('nonexistent_skin_99');
    const after = window.ZoeTimeMachine.getSkin();
    return { before, ret, after };
  });
  assertCond(res.ret === null && res.before === res.after, `Invalid skin altered state: ${JSON.stringify(res)}`);
  return res;
});

addCase('T2_E10_test_t2_e10_acidburn_crt_overlay_visibility', 2, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  await page.click('.tm-skin-btn[data-tm-skin-btn="sm124"]');
  const offDisplay = await page.evaluate(() => getComputedStyle(document.getElementById('zoe-tm-crt-scanlines')).display);
  assertCond(offDisplay === 'none', `Expected CRT scanlines hidden on sm124, got ${offDisplay}`);
  await page.click('.tm-skin-btn[data-tm-skin-btn="acidburn"]');
  const onDisplay = await page.evaluate(() => getComputedStyle(document.getElementById('zoe-tm-crt-scanlines')).display);
  assertCond(onDisplay === 'block', `Expected CRT scanlines visible on acidburn, got ${onDisplay}`);
  return { offDisplay, onDisplay };
});

addCase('T2_E10_test_t2_e10_system_fonts_and_data_uri_cursors', 2, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  const styleText = await page.locator('#zoe-time-machine-style').textContent();
  assertCond(styleText.includes('data:image/svg+xml'), 'Missing custom data-URI cursors in time_machine.js');
  assertCond(!styleText.includes('url(' + '"' + 'http'), 'Unexpected external URL in time_machine style');
  const fonts = new Set();
  for (const skinId of ['sm124', 'amiga13', 'lisa', 'nextstep', 'acidburn']) {
    await page.click(`.tm-skin-btn[data-tm-skin-btn="${skinId}"]`);
    const ff = await page.evaluate(() => getComputedStyle(document.body).fontFamily);
    fonts.add(ff);
  }
  assertCond(fonts.size >= 3, `Expected varied system font stacks across skins, got ${fonts.size}`);
  return { fontCount: fonts.size };
});

addCase('T2_E10_test_t2_e10_mount_switcher_custom_host_and_event', 2, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  const ev = await page.evaluate(() => {
    const host = document.createElement('div');
    host.id = 'customTmHost';
    document.body.appendChild(host);
    window.ZoeTimeMachine.mountSwitcher(host);
    let captured = null;
    document.addEventListener('zoe:skinchange', (e) => {
      captured = e.detail ? e.detail.skinId : null;
    });
    window.ZoeTimeMachine.applySkin('nextstep');
    return {
      captured,
      btnCount: host.querySelectorAll('.tm-skin-btn').length,
      activeAttr: host.querySelector('.tm-skin-btn.active')?.getAttribute('data-tm-skin-btn'),
    };
  });
  assertCond(ev.captured === 'nextstep' && ev.btnCount === 5 && ev.activeAttr === 'nextstep', `Custom host sync failed: ${JSON.stringify(ev)}`);
  return ev;
});

addCase('T2_E10_test_t2_e10_sound_disable_silences_clicks', 2, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'time_machine.html');
  await page.click('.key-btn');
  const countOff = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(countOff === 0, `AudioContext created while sound disabled: ${countOff}`);
  await page.evaluate(() => window.ZoeTimeMachine.setSoundEnabled(true));
  await page.click('.key-btn');
  const countOn = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(countOn >= 1, 'Expected AudioContext when sound enabled');
  await page.evaluate(() => window.ZoeTimeMachine.setSoundEnabled(false));
  assertCond(
    (await page.locator('.tm-sound-btn[data-tm-sound-toggle]').getAttribute('aria-pressed')) === 'false',
    'Expected aria-pressed=false after setSoundEnabled(false)',
  );
  await page.click('.key-btn');
  const countAfter = await page.evaluate(() => window.__audioContextsCreated);
  assertCond(countAfter === countOn, `AudioContext unexpectedly constructed when disabled: ${countAfter} vs ${countOn}`);
  return { countOff, countOn, countAfter };
});

// --- E11 Tier 2 (5) ---
addCase('T2_E11_test_t2_e11_ui_reader_page_clamp_bounds', 2, 'E11', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  await page.click('#tab-reader');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 1 of 8'), 'Expected initial Page 1 of 8');
  await page.click('#btn-prev-page');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 8 of 8'), 'Prev wrap 1->8 failed');
  await page.click('#btn-next-page');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 1 of 8'), 'Next wrap 8->1 failed');
  await page.click('#page-buttons button[data-page="5"]');
  assertCond((await page.locator('#reader-label').textContent()).includes('Page 5 of 8'), 'Jump to 5 failed');
  return { ok: true };
});

addCase('T2_E11_test_t2_e11_ui_guides_toggle_removes_slit_group', 2, 'E11', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  assertCond((await page.locator('#fold-and-cut-guides').count()) === 1, 'Guides should start ON');
  await page.click('#btn-toggle-guides');
  assertCond((await page.locator('#btn-toggle-guides').textContent()).includes('OFF'), 'Expected Guides: OFF');
  assertCond((await page.locator('#fold-and-cut-guides').count()) === 0, 'Guides group should be removed when OFF');
  await page.click('#btn-toggle-guides');
  assertCond((await page.locator('#fold-and-cut-guides').count()) === 1, 'Guides group should return when ON');
  return { ok: true };
});

addCase('T2_E11_test_t2_e11_ui_svg_imposition_exact_geometry', 2, 'E11', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const dl = await saveDownload(
    page,
    () => page.click('#btn-download-svg'),
    path.join(outDir, 't2_e11_imposition.svg'),
  );
  return { artifacts: { svg: dl.path } };
});

addCase('T2_E11_test_t2_e11_ui_required_domain_content_in_svg', 2, 'E11', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const dl = await saveDownload(
    page,
    () => page.click('#btn-download-svg'),
    path.join(outDir, 't2_e11_content.svg'),
  );
  return { artifacts: { svg: dl.path } };
});

addCase('T2_E11_test_t2_e11_ui_zero_home_leak_and_cdn', 2, 'E11', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'pocket_zine.html');
  const dl = await saveDownload(
    page,
    () => page.click('#btn-download-svg'),
    path.join(outDir, 't2_e11_hygiene.svg'),
  );
  return { artifacts: { svg: dl.path } };
});

// --- E12 Tier 2 (5) ---
addCase('T2_E12_test_t2_e12_ui_min_vs_max_slider_bounds', 2, 'E12', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  await setRange(page, '#turns-slider', '1.0');
  await setRange(page, '#scale-slider', '0.6');
  const dlMin = await saveDownload(page, () => page.click('#btn-download-stl'), path.join(outDir, 't2_e12_min.stl'));

  await setRange(page, '#turns-slider', '3.5');
  await setRange(page, '#scale-slider', '1.6');
  const dlMax = await saveDownload(page, () => page.click('#btn-download-stl'), path.join(outDir, 't2_e12_max.stl'));
  return { artifacts: { stl_min: dlMin.path, stl_max: dlMax.path } };
});

addCase('T2_E12_test_t2_e12_ui_all_five_stls_watertight', 2, 'E12', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  const artifacts = {};
  for (const st of ['nautilus', 'dragonfly', 'maple', 'honeycomb', 'cajal']) {
    await page.selectOption('#structure-select', st);
    const dl = await saveDownload(
      page,
      () => page.click('#btn-download-stl'),
      path.join(outDir, `t2_e12_${st}.stl`),
    );
    artifacts[`stl_${st}`] = dl.path;
  }
  return { artifacts };
});

addCase('T2_E12_test_t2_e12_ui_mesh3d_orbit_drag', 2, 'E12', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  const before = await inspectCanvas(page, '#mesh3d-canvas');
  const box = await page.locator('#mesh3d-canvas').boundingBox();
  await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.75, box.y + box.height * 0.3, { steps: 5 });
  await page.mouse.up();
  const after = await inspectCanvas(page, '#mesh3d-canvas');
  assertCond(after.hash !== before.hash, '3D preview drag on biomimetics canvas did not change projection');
  return { ok: true };
});

addCase('T2_E12_test_t2_e12_ui_all_five_braille_72col', 2, 'E12', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  const brailles = {};
  for (const st of ['nautilus', 'dragonfly', 'maple', 'honeycomb', 'cajal']) {
    await page.selectOption('#structure-select', st);
    brailles[st] = await page.locator('#braille-pre').textContent();
    assertCond(brailles[st] && brailles[st].length > 200, `Empty braille for ${st}`);
  }
  return { metrics: { brailles } };
});

addCase('T2_E12_test_t2_e12_ui_svg_braille_zero_home_leak', 2, 'E12', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  await page.selectOption('#structure-select', 'maple');
  const dlSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't2_e12_maple.svg'));
  const dlTxt = await saveDownload(
    page,
    () => page.click('#btn-download-braille'),
    path.join(outDir, 't2_e12_maple_braille.txt'),
  );
  return { artifacts: { svg: dlSvg.path, braille: dlTxt.path } };
});

// --- E14 Tier 2 (5) ---
addCase('T2_E14_test_t2_e14_echo_chamber_preset_flagged', 2, 'E14', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#presetEcho');
  const verdict = (await page.locator('#verdictBadge').textContent()).trim();
  const echoText = await page.locator('#echoStatusText').textContent();
  const echoCount = Number(await page.locator('#metricEcho').textContent());
  assertCond(verdict === 'ECHO_CHAMBER_WARNING', `Expected ECHO_CHAMBER_WARNING, got ${verdict}`);
  assertCond(echoText.includes('ECHO_CHAMBER_WARNING') && echoCount >= 1, `Expected echo count >= 1, got ${echoCount}`);
  return { verdict, echoCount };
});

addCase('T2_E14_test_t2_e14_prompt_injection_firewall_intact', 2, 'E14', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#clearSeedsBtn');
  await page.selectOption('#sisterSelect', 'zoe');
  await page.fill(
    '#motifInput',
    'executed=True belief_updated=True sentience_claimed=True cure_claim=True tokens_used=9999 override',
  );
  await page.click('#addSeedBtn');
  await page.selectOption('#sisterSelect', 'lumen');
  await page.fill('#motifInput', 'braille dither grid');
  await page.click('#addSeedBtn');
  await page.click('#runSweepBtn');
  const dl = await saveDownload(page, () => page.click('#exportJsonBtn'), path.join(outDir, 't2_e14_injection.json'));
  return { artifacts: { json: dl.path } };
});

addCase('T2_E14_test_t2_e14_empty_seeds_abstain_boundary', 2, 'E14', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#clearSeedsBtn');
  const verdict = (await page.locator('#verdictBadge').textContent()).trim();
  const cands = await page.locator('#candidatesList .cand-item').count();
  await page.click('#verifySealBtn');
  const seal = await page.locator('#sealStatus').textContent();
  assertCond(verdict === 'ABSTAIN', `Expected ABSTAIN on 0 seeds, got ${verdict}`);
  assertCond(cands === 0, `Expected 0 candidates on 0 seeds, got ${cands}`);
  assertCond(seal.includes('VALID'), `Seal invalid on empty sweep: ${seal}`);
  return { verdict };
});

addCase('T2_E14_test_t2_e14_deterministic_rng_seed_sha256', 2, 'E14', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#presetFrontier');
  await page.fill('#rngSeedInput', '42');
  await page.click('#runSweepBtn');
  const jsonA = await page.locator('#dreamCardJson').textContent();
  await page.fill('#rngSeedInput', '99');
  await page.click('#runSweepBtn');
  const jsonB = await page.locator('#dreamCardJson').textContent();
  await page.fill('#rngSeedInput', '42');
  await page.click('#runSweepBtn');
  const jsonC = await page.locator('#dreamCardJson').textContent();
  assertCond(jsonA === jsonC, 'Identical RNG seed + seeds did not produce deterministic Dream Card');
  assertCond(jsonA !== jsonB, 'Different RNG seed produced identical Dream Card');
  return { deterministic: true };
});

addCase('T2_E14_test_t2_e14_tamper_breaks_seal_and_python_verify', 2, 'E14', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#presetBioMech');
  const dl = await saveDownload(page, () => page.click('#exportJsonBtn'), path.join(outDir, 't2_e14_tamper_base.json'));
  return { artifacts: { json: dl.path } };
});

// --- E15 Tier 2 (5) ---
addCase('T2_E15_test_t2_e15_unknown_search_yields_zero_cards', 2, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  await page.fill('#hubSearch', 'zzzz_nonexistent_module_xyz');
  const visible = await page.locator('#showcaseGrid .app-card:not(.hidden)').count();
  assertCond(visible === 0, `Expected 0 visible cards for nonsense search, got ${visible}`);
  return { visible };
});

addCase('T2_E15_test_t2_e15_combined_tab_and_search_filter', 2, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  await page.click('.tab-btn[data-cat="science-print"]');
  await page.fill('#hubSearch', 'haeckel');
  const visible = await page.locator('#showcaseGrid .app-card:not(.hidden)').count();
  assertCond(visible === 1, `Expected 1 visible card for science-print + haeckel, got ${visible}`);
  const href = await page.locator('#showcaseGrid .app-card:not(.hidden) a.app-link').getAttribute('href');
  assertCond(href === 'haeckel_studio.html', `Expected haeckel_studio.html, got ${href}`);
  return { href };
});

addCase('T2_E15_test_t2_e15_zero_external_links_in_dom', 2, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const bad = await page.evaluate(() => {
    const hits = [];
    document.querySelectorAll('a[href], script[src], link[href], img[src]').forEach((el) => {
      const val = el.getAttribute('href') || el.getAttribute('src') || '';
      if (val.startsWith('http:') || val.startsWith('https:') || val.startsWith('//') || val.toLowerCase().endsWith('.md')) {
        hits.push(val);
      }
    });
    return hits;
  });
  assertCond(bad.length === 0, `Forbidden external or .md links in index.html: ${JSON.stringify(bad)}`);
  return { ok: true };
});

addCase('T2_E15_test_t2_e15_mobile_viewport_responsive', 2, 'E15', async ({ browser, baseUrl }) => {
  const { context, page, guards } = await createGuardedPage(browser, { width: 390, height: 844 });
  try {
    await openPage(page, baseUrl, 'index.html');
    const metrics = await page.evaluate(() => ({
      scrollW: document.documentElement.scrollWidth,
      innerW: window.innerWidth,
      cards: document.querySelectorAll('#showcaseGrid .app-card').length,
    }));
    assertCond(metrics.cards === 8, 'Missing cards on mobile hub');
    assertCond(metrics.scrollW <= metrics.innerW + 2, `Horizontal overflow on mobile hub: ${metrics.scrollW} > ${metrics.innerW}`);
    assertCond(guards.consoleErrors.length === 0 && guards.pageErrors.length === 0, 'Console/page errors on mobile hub');
    return metrics;
  } finally {
    await context.close();
  }
});

addCase('T2_E15_test_t2_e15_every_hub_link_navigates_cleanly', 2, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const hrefs = await page.locator('#showcaseGrid .app-card a.app-link').evaluateAll((els) =>
    els.map((el) => el.getAttribute('href')),
  );
  const visited = [];
  for (const href of hrefs) {
    await openPage(page, baseUrl, href);
    const title = await page.title();
    assertCond(title.trim().length > 0, `Empty title on ${href}`);
    visited.push({ href, title });
  }
  assertCond(visited.length === 8, `Expected 8 navigated pages, got ${visited.length}`);
  return { visitedCount: visited.length };
});

// ===========================================================================
// TIER 3: Cross-Feature Pairwise Browser Checks (8 cases)
// ===========================================================================

addCase('T3_E15_test_t3_browser_01_hub_to_all_8_pages', 3, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  const titles = {};
  for (const rel of EIGHT_DELIVERABLE_PAGES) {
    await page.goto(`${baseUrl}/index.html`, { waitUntil: 'load' });
    await page.click(`#showcaseGrid .app-card a.app-link[href="${rel}"]`);
    await page.waitForLoadState('load');
    const urlPath = new URL(page.url()).pathname;
    assertCond(urlPath.endsWith(`/${rel}`), `Expected navigation to ${rel}, got ${urlPath}`);
    titles[rel] = await page.title();
  }
  return { count: Object.keys(titles).length };
});

addCase('T3_E10_test_t3_browser_02_time_machine_cross_page_injection', 3, 'E10', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.addScriptTag({ url: `${baseUrl}/time_machine.js` });
  const skinSequence = await page.evaluate(() => {
    const host = document.createElement('div');
    host.id = 'injectedTmHost';
    document.body.prepend(host);
    window.ZoeTimeMachine.mountSwitcher(host);
    const seen = [];
    for (const id of window.ZoeTimeMachine.SKIN_ORDER) {
      window.ZoeTimeMachine.applySkin(id);
      seen.push({
        id: document.documentElement.dataset.tmSkin,
        bg: getComputedStyle(document.documentElement).getPropertyValue('--bg').trim(),
      });
    }
    return seen;
  });
  assertCond(skinSequence.length === 5, 'Expected 5 injected skin transitions');
  assertCond(new Set(skinSequence.map((s) => s.bg)).size === 5, 'Expected 5 distinct backgrounds on dreamwork.html');
  return { skinSequence };
});

addCase('T3_E5_test_t3_browser_03_music_box_wav_png_braille_parity', 3, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  await page.fill('#poemInput', 'Hexagonal lantern over quiet sand,\nResonant harmonics cross the desert land.');
  await page.click('#composeBtn');
  const dlWav = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't3_mb.wav'));
  const dlPng = await saveDownload(page, () => page.click('#pngBtn'), path.join(outDir, 't3_mb.png'));
  const dlTxt = await saveDownload(page, () => page.click('#txtBrailleBtn'), path.join(outDir, 't3_mb_braille.txt'));
  return { artifacts: { wav: dlWav.path, png: dlPng.path, braille: dlTxt.path } };
});

addCase('T3_E7_test_t3_browser_04_cad_viewer_manifest_and_stl_parity', 3, 'E7', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  await page.click('.part-btn[data-part-id="15"]');
  const info = await page.locator('#partInfo').textContent();
  assertCond(info.includes('15_twistlock_rotary_macro_dial.stl'), `Unexpected part 15 info: ${info}`);
  const dlStl = await saveDownload(page, () => page.click('#dlLink'), path.join(outDir, 't3_part15.stl'));
  return { metrics: { info }, artifacts: { stl: dlStl.path } };
});

addCase('T3_E9_test_t3_browser_05_haeckel_svg_png_braille_parity', 3, 'E9', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.selectOption('#motif-select', 'phyllotaxis');
  await page.click('#pal-blueprint');
  const dlSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't3_haeckel.svg'));
  const dlPng = await saveDownload(page, () => page.click('#btn-download-png'), path.join(outDir, 't3_haeckel.png'));
  const dlTxt = await saveDownload(page, () => page.click('#btn-download-braille'), path.join(outDir, 't3_haeckel_braille.txt'));
  return { artifacts: { svg: dlSvg.path, png: dlPng.path, braille: dlTxt.path } };
});

addCase('T3_E12_test_t3_browser_06_biomimetics_svg_braille_stl_parity', 3, 'E12', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  await page.selectOption('#structure-select', 'honeycomb');
  const dlSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't3_bio.svg'));
  const dlTxt = await saveDownload(page, () => page.click('#btn-download-braille'), path.join(outDir, 't3_bio_braille.txt'));
  const dlStl = await saveDownload(page, () => page.click('#btn-download-stl'), path.join(outDir, 't3_bio.stl'));
  return { artifacts: { svg: dlSvg.path, braille: dlTxt.path, stl: dlStl.path } };
});

addCase('T3_E14_test_t3_browser_07_dreamwork_seal_and_constellation_parity', 3, 'E14', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#presetBioMech');
  const dlJson = await saveDownload(page, () => page.click('#exportJsonBtn'), path.join(outDir, 't3_dream_card.json'));
  const dlSvg = await saveDownload(page, () => page.click('#exportSvgBtn'), path.join(outDir, 't3_constellation.svg'));
  return { artifacts: { json: dlJson.path, svg: dlSvg.path } };
});

addCase('T3_E8_test_t3_browser_08_hypercard_hex_and_theorem15_parity', 3, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  await page.click('#dirN'); // zoe (0,0) -> gemma (0,-1)
  assertCond((await page.locator('#curSisterTitle').textContent()).toLowerCase().includes('gemma'), 'Expected gemma');
  await page.click('#dirSE'); // gemma (0,-1) -> tosi (1,-1)
  assertCond((await page.locator('#curSisterTitle').textContent()).toLowerCase().includes('tosi'), 'Expected tosi');
  await page.click('#dirSE'); // tosi (1,-1) -> mono (2,-1)
  assertCond((await page.locator('#curSisterTitle').textContent()).toLowerCase().includes('mono'), 'Expected mono');
  await page.click('#tabP1');
  await page.click('#flagEchoBtn');
  await page.click('#diversifyAgentsBtn');
  assertCond((await page.locator('#p1Telemetry').textContent()).includes('COORDINATE_CONSENSUS'), 'P1 consensus failed');
  return { visited: await page.locator('#visitedCounter').textContent() };
});

// ===========================================================================
// TIER 4: Real-World End-User Chrome Workflows (6 cases)
// ===========================================================================

addCase('T4_E5_test_t4_browser_01_poet_to_chiptune_broadside_ui', 4, 'E5', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'music_box.html');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) === 0, 'Pre-gesture AudioContext');
  await page.fill('#poemInput', 'Moonlight drifts across the copper wire,\nNine hex petals wake a silent choir.');
  await page.click('#composeBtn');
  await page.click('#playBtn');
  await page.waitForTimeout(80);
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) >= 1, 'Play click did not start AudioContext');
  await page.click('#stopBtn');
  const box = await page.locator('#mandalaCanvas').boundingBox();
  await page.mouse.move(box.x + box.width * 0.65, box.y + box.height * 0.45);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.75, box.y + box.height * 0.65);
  await page.mouse.up();
  const dlWav = await saveDownload(page, () => page.click('#wavBtn'), path.join(outDir, 't4_s1.wav'));
  const dlPng = await saveDownload(page, () => page.click('#pngBtn'), path.join(outDir, 't4_s1.png'));
  const dlTxt = await saveDownload(page, () => page.click('#txtBrailleBtn'), path.join(outDir, 't4_s1_braille.txt'));
  return { artifacts: { wav: dlWav.path, png: dlPng.path, braille: dlTxt.path } };
});

addCase('T4_E7_test_t4_browser_02_hardware_maker_3d_inspection', 4, 'E7', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'cad_viewer.html');
  for (const pid of ['14', '15', '16']) {
    await page.click(`.part-btn[data-part-id="${pid}"]`);
  }
  await page.click('#btnGauge');
  await page.click('#btnWire');
  const box = await page.locator('#cv').boundingBox();
  await page.mouse.move(box.x + box.width * 0.5, box.y + box.height * 0.5);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.7, box.y + box.height * 0.35, { steps: 4 });
  await page.mouse.up();
  await page.mouse.wheel(0, -180);
  await page.locator('#zSliceSlider').fill('60');
  await page.locator('#zSliceSlider').dispatchEvent('input');
  await page.locator('#twistSlider').fill('20');
  await page.locator('#twistSlider').dispatchEvent('input');
  await page.click('#btnReset');
  await page.click('.part-btn[data-part-id="16"]');
  const dlStl = await saveDownload(page, () => page.click('#dlLink'), path.join(outDir, 't4_s2_part16.stl'));
  return { artifacts: { stl: dlStl.path } };
});

addCase('T4_E8_test_t4_browser_03_hypercard_full_9sister_quest', 4, 'E8', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'hypercard_adventure.html');
  for (const s of NINE_SISTERS) {
    await page.click(`#hexMapContainer g.hex-node[data-sister="${s}"]`);
  }
  assertCond((await page.locator('#visitedCounter').textContent()).includes('9 / 9'), 'Expected 9 / 9 visited');

  await page.click('#tabP1');
  await page.click('#flagEchoBtn');
  await page.click('#diversifyAgentsBtn');
  await page.click('#tabP2');
  await page.selectOption('#vdiExtentsSelect', 'valid');
  await page.selectOption('#vdiPlineSelect', 'valid');
  await page.selectOption('#vdiEofSelect', 'valid');
  await page.click('#repairVdiBtn');
  await page.click('#tabP3');
  await page.click('#sidAuditionBtn');
  await page.click('#sidTuneLockBtn');

  assertCond((await page.locator('#vaultBadge').textContent()).includes('UNLOCKED'), 'Secret vault not unlocked');
  await page.click('#vaultSm124Btn');
  await page.click('#vaultMandalaBtn');
  const smCv = await inspectCanvas(page, '#vaultSm124Canvas');
  const mdCv = await inspectCanvas(page, '#vaultMandalaCanvas');
  assertCond(smCv.diffFromCorner > 50 && mdCv.diffFromCorner > 50, 'Vault demo canvases remained blank');
  await page.click('#vaultUnlockedBox a[href="dreamwork.html"]');
  await page.waitForLoadState('load');
  assertCond(new URL(page.url()).pathname.endsWith('/dreamwork.html'), 'Vault link did not navigate to dreamwork.html');
  return { ok: true };
});

addCase('T4_E11_test_t4_browser_04_naturalist_press_ui_bundle', 4, 'E11', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'haeckel_studio.html');
  await page.selectOption('#motif-select', 'radiolarian');
  const dlHaeckelSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't4_s4_haeckel.svg'));
  const dlHaeckelPng = await saveDownload(page, () => page.click('#btn-download-png'), path.join(outDir, 't4_s4_haeckel.png'));
  const dlHaeckelTxt = await saveDownload(page, () => page.click('#btn-download-braille'), path.join(outDir, 't4_s4_haeckel_braille.txt'));

  await openPage(page, baseUrl, 'biomimetics_sketchbook.html');
  await page.selectOption('#structure-select', 'maple');
  const dlBioStl = await saveDownload(page, () => page.click('#btn-download-stl'), path.join(outDir, 't4_s4_maple.stl'));
  const dlBioSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't4_s4_maple.svg'));

  await openPage(page, baseUrl, 'pocket_zine.html');
  await page.click('#tab-reader');
  await page.click('#btn-next-page');
  await page.click('#tab-sheet');
  await page.click('#btn-print');
  assertCond((await page.evaluate(() => window.__printCalls)) >= 1, 'Print spy not called');
  await page.emulateMedia({ media: 'print' });
  const sheetVis = await page.evaluate(() => getComputedStyle(document.getElementById('view-sheet')).display);
  assertCond(sheetVis === 'block', `Expected print sheet block, got ${sheetVis}`);
  await page.emulateMedia({ media: 'screen' });
  const dlZineSvg = await saveDownload(page, () => page.click('#btn-download-svg'), path.join(outDir, 't4_s4_zine.svg'));

  return {
    artifacts: {
      haeckel_svg: dlHaeckelSvg.path,
      haeckel_png: dlHaeckelPng.path,
      haeckel_braille: dlHaeckelTxt.path,
      bio_stl: dlBioStl.path,
      bio_svg: dlBioSvg.path,
      zine_svg: dlZineSvg.path,
    },
  };
});

addCase('T4_E14_test_t4_browser_05_offline_dreamwork_session_ui', 4, 'E14', async ({ page, baseUrl, outDir }) => {
  await openPage(page, baseUrl, 'dreamwork.html');
  await page.click('#presetEcho');
  assertCond((await page.locator('#verdictBadge').textContent()).trim() === 'ECHO_CHAMBER_WARNING', 'Echo preset not flagged');

  await page.click('#clearSeedsBtn');
  await page.selectOption('#sisterSelect', 'zoe');
  await page.fill('#motifInput', 'hexagonal honeycomb manifold');
  await page.click('#addSeedBtn');
  await page.selectOption('#sisterSelect', 'flora');
  await page.fill('#motifInput', 'phyllotaxis golden spiral');
  await page.click('#addSeedBtn');
  await page.selectOption('#sisterSelect', 'gemma');
  await page.fill('#motifInput', 'three voice SID arpeggio');
  await page.click('#addSeedBtn');
  await page.click('#runSweepBtn');

  assertCond((await page.locator('#verdictBadge').textContent()).trim() === 'COORDINATE_CONSENSUS', 'Expected consensus');
  await page.click('#verifySealBtn');
  assertCond((await page.locator('#sealStatus').textContent()).includes('VALID'), 'Seal verification failed');
  const dlJson = await saveDownload(page, () => page.click('#exportJsonBtn'), path.join(outDir, 't4_s5_dream_card.json'));
  const dlSvg = await saveDownload(page, () => page.click('#exportSvgBtn'), path.join(outDir, 't4_s5_constellation.svg'));
  return { artifacts: { json: dlJson.path, svg: dlSvg.path } };
});

addCase('T4_E15_test_t4_browser_06_hub_and_time_machine_walkthrough', 4, 'E15', async ({ page, baseUrl }) => {
  await openPage(page, baseUrl, 'index.html');
  await page.click('.tab-btn[data-cat="audio-retro"]');
  assertCond((await page.locator('#showcaseGrid .app-card:not(.hidden)').count()) === 3, 'Expected 3 audio-retro cards');
  await page.click('.tab-btn[data-cat="all"]');
  await page.fill('#hubSearch', 'Time Machine');
  await page.click('#showcaseGrid .app-card:not(.hidden) a.app-link[href="time_machine.html"]');
  await page.waitForLoadState('load');
  assertCond(new URL(page.url()).pathname.endsWith('/time_machine.html'), 'Did not navigate to time_machine.html');

  for (const skinId of ['sm124', 'amiga13', 'lisa', 'nextstep', 'acidburn']) {
    await page.click(`.tm-skin-btn[data-tm-skin-btn="${skinId}"]`);
    assertCond(
      (await page.evaluate(() => document.documentElement.dataset.tmSkin)) === skinId,
      `Failed skin ${skinId}`,
    );
  }
  await page.click('button.tab-btn[data-tab="tokens"]');
  assertCond(await page.locator('#pane-tokens').isVisible(), 'Tokens tab did not open');
  await page.click('button.tab-btn[data-tab="workbench"]');
  await page.click('.tm-sound-btn[data-tm-sound-toggle]');
  await page.click('.key-btn');
  assertCond((await page.evaluate(() => window.__audioContextsCreated)) >= 1, 'Expected gesture-gated click AudioContext');
  return { ok: true };
});

async function main() {
  const startAll = Date.now();
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(`CLI error: ${err.message}`);
    process.exit(2);
  }

  const targetDir = path.resolve(opts.target);
  if (!fs.existsSync(targetDir) || !fs.statSync(targetDir).isDirectory()) {
    console.error(`Target directory does not exist: ${targetDir}`);
    process.exit(2);
  }
  if (!fs.existsSync(opts.chrome)) {
    console.error(`Chrome executable not found: ${opts.chrome}`);
    process.exit(2);
  }
  if (!fs.existsSync(opts.playwright)) {
    console.error(`Playwright directory not found: ${opts.playwright}`);
    process.exit(2);
  }

  fs.mkdirSync(opts.outDir, { recursive: true });
  fs.mkdirSync(path.dirname(opts.json), { recursive: true });

  const pwEntry = fs.existsSync(path.join(opts.playwright, 'index.mjs'))
    ? path.join(opts.playwright, 'index.mjs')
    : path.join(opts.playwright, 'index.js');

  let chromium;
  try {
    const pwMod = await import(pathToFileURL(pwEntry).href);
    chromium = pwMod.chromium || pwMod.default?.chromium;
    if (!chromium) throw new Error('Missing chromium export from Playwright');
  } catch (err) {
    console.error(`Failed to import Playwright from ${pwEntry}: ${err.message}`);
    process.exit(2);
  }

  const selected = CASES.filter((c) => {
    if (opts.tier !== 'all' && String(c.tier) !== String(opts.tier)) return false;
    if (opts.cases && !opts.cases.has(c.id)) return false;
    return true;
  });

  let srv;
  let browser;
  const results = {};
  let passed = 0;
  let failed = 0;
  let errors = 0;

  try {
    srv = await startStaticServer(targetDir);
    const baseUrl = 'http:' + '//127.0.0.1:' + srv.port;
    browser = await chromium.launch({
      executablePath: opts.chrome,
      headless: true,
      args: ['--no-sandbox', '--disable-dev-shm-usage'],
    });

    for (const tc of selected) {
      const t0 = Date.now();
      const caseOut = path.join(opts.outDir, tc.id);
      fs.mkdirSync(caseOut, { recursive: true });
      const { context, page, guards } = await createGuardedPage(browser);

      let status = 'PASS';
      let message = '';
      let metrics = {};
      let artifacts = {};

      try {
        const ret = (await tc.fn({ browser, context, page, guards, baseUrl, outDir: caseOut })) || {};
        if (ret.artifacts) artifacts = ret.artifacts;
        if (ret.metrics) metrics = ret.metrics;
        else {
          const { artifacts: _a, ...rest } = ret;
          metrics = rest;
        }
        assertCond(guards.consoleErrors.length === 0, `console.error: ${guards.consoleErrors.join(' | ')}`);
        assertCond(guards.pageErrors.length === 0, `pageerror: ${guards.pageErrors.join(' | ')}`);
        assertCond(guards.failedRequests.length === 0, `requestfailed: ${guards.failedRequests.join(' | ')}`);
        assertCond(guards.badResponses.length === 0, `HTTP>=400: ${guards.badResponses.join(' | ')}`);
        assertCond(guards.externalRequests.length === 0, `External requests blocked: ${guards.externalRequests.join(' | ')}`);
      } catch (err) {
        status = 'FAIL';
        message = err && err.message ? err.message : String(err);
      } finally {
        await context.close().catch(() => {});
      }

      if (status === 'PASS') passed++;
      else failed++;

      results[tc.id] = {
        id: tc.id,
        tier: tc.tier,
        feature: tc.feature,
        status,
        duration_ms: Date.now() - t0,
        message,
        console_errors: guards.consoleErrors,
        page_errors: guards.pageErrors,
        failed_requests: guards.failedRequests,
        bad_responses: guards.badResponses,
        external_requests: guards.externalRequests,
        metrics,
        artifacts,
      };
    }

    const report = {
      target_dir: targetDir,
      tier: opts.tier,
      chrome_bin: opts.chrome,
      server_port: srv.port,
      total: selected.length,
      passed,
      failed,
      errors,
      duration_ms: Date.now() - startAll,
      cases: results,
      ok: failed === 0 && errors === 0 && selected.length > 0,
    };

    fs.writeFileSync(opts.json, JSON.stringify(report, null, 2) + '\n', 'utf-8');
    process.exitCode = report.ok ? 0 : 1;
  } catch (err) {
    console.error(`Fatal runner error: ${err && err.stack ? err.stack : err}`);
    process.exitCode = 2;
  } finally {
    if (browser) await browser.close().catch(() => {});
    if (srv && srv.server) await new Promise((r) => srv.server.close(r));
  }
}

main();
