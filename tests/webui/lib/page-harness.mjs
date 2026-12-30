// Shared harness for browser tests of the REAL v2.html/v2.js in headless system Chrome over
// CDP, against a fake device (same approach as v2-settings-sat-followups.test.mjs).
// OTGW_DATA_DIR points the fake device at an older copy of data/ to see a test red.
//
//   const h = await startPage({ api: (method, p, search, body) => jsonOrUndefined, width: 1280 });
//   h.evalJs(expr) / h.until(expr[, ms = 15000]) / h.shot(file) / h.log / h.exceptions / await h.close()
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn, spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
export const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', '..', 'src', 'OTGW-firmware', 'data');
// TASK-3570: the web fonts live on the OTGW site; the harness answers those requests from these copies.
export const FONT_ORIGIN = 'https://otgw.vandenbreemen.net';
export const COLLECTOR_ORIGIN = 'https://telemetry.vandenbreemen.net';   // TASK-3835
// TASK-3969 (ADR-436): v2.html fetches its language packs from here; see answerPages() below.
export const PAGES_ORIGIN = 'https://rvdbreemen.github.io';
export const FONT_DIR = path.join(HERE, '..', 'fonts');
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml' };
export const CHROME = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].find((p) => fs.existsSync(p));
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// Deadline for one CDP call (TASK-1715); OTGW_CDP_TIMEOUT_MS overrides it.
export const CDP_TIMEOUT_MS = Number(process.env.OTGW_CDP_TIMEOUT_MS) || 20000;

// TASK-1739: on Windows child.kill() ends only Chrome's browser process; its renderer, GPU and
// utility children stay behind (28 orphans seen on 2026-11-08), so stop the whole tree.
// guardChrome() also does that when the test exits early (a throw or process.exit).
export function stopChromeTree(child) {
  if (!child || child.exitCode !== null) return;
  if (process.platform === 'win32' && child.pid) {
    try { spawnSync('taskkill', ['/PID', String(child.pid), '/T', '/F'], { stdio: 'ignore', timeout: 10000 }); } catch { /* ignore */ }
  } else if (child.pid && child.__otgwGroup) {
    // TASK-1744: on Linux and macOS launchChrome() starts Chrome as the leader of its own process group, so a
    // signal to -pid reaches its renderer, GPU and utility children too; child.kill() alone ends only the browser.
    try { process.kill(-child.pid, 'SIGKILL'); } catch { /* ignore: the group is gone */ }
  }
  try { child.kill(); } catch { /* ignore */ }
}
// TASK-1765: guardChrome() stops the tree on exit and on SIGINT/SIGTERM/SIGHUP, and frees the
// Chrome slot (below) when Chrome ends. Idempotent per child.
const guarded = new WeakSet();
export function guardChrome(child, slotFile) {
  if (!child || guarded.has(child)) return child;
  guarded.add(child);
  const release = () => { if (slotFile) { try { fs.rmSync(slotFile, { force: true }); } catch { /* ignore */ } } };
  process.on('exit', () => { stopChromeTree(child); release(); });
  for (const sig of ['SIGINT', 'SIGTERM', 'SIGHUP']) {
    process.once(sig, () => { stopChromeTree(child); release(); process.exit(130); });
  }
  child.once('exit', release);
  return child;
}

// TASK-1765: machine-wide cap on concurrent test Chromes. `node --test tests/webui/*.test.mjs`
// runs every file at once, each with its own Chrome tree (638 chrome.exe, 23 GB, 2026-11-09);
// with the cap the browser files run one at a time. Default 1; OTGW_WEBUI_MAX_CHROME=N raises it
// (scripts/run_tests.py sets it to its -j). A slot is a file <tmp>/otgw-cdp-slots/<testPid>-<n>.slot;
// a slot whose test process is gone is stale and removed. The wait (default 300 s) stays below
// run_tests.py's 600 s per-file timeout, so a starved file reports this error, not a TIMEOUT.
const SLOT_DIR = path.join(os.tmpdir(), 'otgw-cdp-slots');
export const MAX_CHROME = Math.max(1, Number(process.env.OTGW_WEBUI_MAX_CHROME) || 1);
const SLOT_WAIT_MS = Number(process.env.OTGW_WEBUI_SLOT_WAIT_MS) || 300000;
const pidAlive = (pid) => { try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; } };
let slotSeq = 0;
// Counts the OTHER live test processes holding a slot: one test file may run several Chromes in
// turn (or overlap two) without blocking itself.
function liveSlots() {
  const pids = new Set();
  for (const f of fs.readdirSync(SLOT_DIR)) {
    if (!f.endsWith('.slot')) continue;
    const pid = Number(f.split('-')[0]);
    if (pid && pidAlive(pid)) { if (pid !== process.pid) pids.add(pid); }
    else { try { fs.rmSync(path.join(SLOT_DIR, f), { force: true }); } catch { /* ignore */ } }
  }
  return pids.size;
}
export async function acquireChromeSlot() {
  fs.mkdirSync(SLOT_DIR, { recursive: true });
  const t0 = Date.now(); let said = false;
  const lock = path.join(SLOT_DIR, '.lock');
  for (;;) {
    let fd = null;
    try { fd = fs.openSync(lock, 'wx'); } catch { /* another test is counting */ }
    if (fd !== null) {
      try {
        if (liveSlots() < MAX_CHROME) {
          const f = path.join(SLOT_DIR, `${process.pid}-${++slotSeq}.slot`);
          fs.writeFileSync(f, String(process.pid));
          return f;
        }
      } finally { fs.closeSync(fd); fs.rmSync(lock, { force: true }); }
    } else {
      try { if (Date.now() - fs.statSync(lock).mtimeMs > 10000) fs.rmSync(lock, { force: true }); } catch { /* gone */ }
    }
    if (!said) { said = true; console.error(`[webui] waiting for a Chrome slot (max ${MAX_CHROME}; set OTGW_WEBUI_MAX_CHROME to raise)`); }
    if (Date.now() - t0 > SLOT_WAIT_MS) {
      throw new Error(`no Chrome slot within ${SLOT_WAIT_MS} ms (max ${MAX_CHROME} concurrent test Chromes, OTGW_WEBUI_MAX_CHROME)`);
    }
    await sleep(250);
  }
}

// Start a guarded test Chrome inside a slot: use this instead of spawn(CHROME, ...).
export async function launchChrome(bin, args, opts = { stdio: 'ignore' }) {
  const slot = await acquireChromeSlot();
  let child;
  // TASK-1744: detached on POSIX makes Chrome a process group leader (stopChromeTree kills -pid); Windows unchanged.
  const posix = process.platform !== 'win32';
  try { child = spawn(bin, args, { windowsHide: true, ...(posix ? { detached: true } : {}), ...opts }); } catch (e) { fs.rmSync(slot, { force: true }); throw e; }
  if (posix) child.__otgwGroup = true;
  return guardChrome(child, slot);
}

// host: the address the fake device listens on and Chrome opens. 127.0.0.1 by default; a LAN IP makes the page a
// plain-http, non-localhost origin like a real gateway page (TASK-3241 C1).
// TASK-3645: when the start fails (no Chrome slot, no DevTools endpoint, a stalled call), stop what was already started.
// Otherwise the open server and Chrome keep the test process alive, and it holds the machine-wide test queue.
export async function startPage(opts = {}) {
  const started = {};
  try { return await openPage(opts, started); } catch (e) { if (started.stop) await started.stop(); throw e; }
}
async function openPage({ api, asset, beforeScript, width = 1400, height = 1000, page = '/v2.html', apiConnClose = false, host = '127.0.0.1', fonts = 'local', packs = 'local', collector }, started) {
  const log = [];
  let PORT = 0;
  // TASK-3835: the page can send a registration to the server of the project. No test may reach that server: Chrome cannot
  // resolve its name (--host-resolver-rules below), in every test. With collector: (request, body) => status | 'silent' a second
  // local server (another origin) takes its place; h.collected holds what it received, with the headers.
  const collected = [];
  let colSrv = null, COL = '';
  if (collector) {
    colSrv = http.createServer((q, s) => {
      const parts = [];
      q.on('data', (c) => parts.push(c));
      q.on('end', () => {
        const rec = { method: q.method, url: q.url, headers: q.headers, body: Buffer.concat(parts).toString('utf8'), at: Date.now() };
        collected.push(rec);
        const st = collector(rec);
        if (st === 'silent') return;
        s.writeHead(st, { 'content-type': 'application/json', 'access-control-allow-origin': '*' });
        s.end(st < 300 ? '{"id":"row"}' : '{"status":' + st + '}');
      });
    });
    await new Promise((r) => colSrv.listen(0, '127.0.0.1', r));
    COL = 'http://127.0.0.1:' + colSrv.address().port;
  }
  const srv = http.createServer((q, s) => {
    const u = new URL(q.url, 'http://127.0.0.1');
    const p = decodeURIComponent(u.pathname);
    let body = '';
    q.on('data', (c) => { body += c; });
    q.on('end', () => {
      if (p.indexOf('/api/') === 0) {
        log.push(q.method + ' ' + p + u.search + ' ' + body);
        const r = api ? api(q.method, p, u.search, body) : undefined;
        // A handler may answer { __reset: true } to close the connection without any response, as the
        // device's busy path does on a starved heap (TASK-2910, webAbortCurrentRequest).
        if (r && r.__reset) { if (q.socket.resetAndDestroy) q.socket.resetAndDestroy(); else q.socket.destroy(); return; }
        // A handler may answer { __raw: (request, response) => ... } to write the answer itself, e.g. one that breaks off halfway.
        if (r && typeof r.__raw === 'function') { r.__raw(q, s); return; }
        // A handler may answer { __status: 500 } to make the request fail with that HTTP status.
        // apiConnClose: answer /api/ with Connection: close, as the device's async web server does, so the browser
        // keeps no idle API socket that it would silently resend a reset GET on (TASK-2914).
        s.writeHead((r && r.__status) || 200, apiConnClose ? { 'content-type': 'application/json', connection: 'close' }
          : { 'content-type': 'application/json' });
        s.end(JSON.stringify(r === undefined ? {} : r));
        return;
      }
      if (asset && asset(p, q, s)) return;
      const f = path.join(DATA, p === '/' ? '/v2.html' : p);
      if (COL && p === '/v2.js') {
        s.writeHead(200, { 'content-type': 'text/javascript' });
        s.end(fs.readFileSync(f, 'utf8').split(COLLECTOR_ORIGIN).join(COL));
        return;
      }
      if (fs.existsSync(f) && fs.statSync(f).isFile()) {
        s.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' });
        fs.createReadStream(f).pipe(s);
      } else { s.writeHead(404); s.end('nf'); }
    });
  });
  await new Promise((r) => srv.listen(0, host, r));
  PORT = srv.address().port;
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'otgw-cdp-'));
  let chrome = null, ws = null;
  const close = started.stop = async () => {
    try { if (ws) ws.close(); } catch { /* ignore */ }
    stopChromeTree(chrome);
    srv.close();
    if (colSrv) { colSrv.close(); if (colSrv.closeAllConnections) colSrv.closeAllConnections(); }
    await sleep(300);
    try { fs.rmSync(profile, { recursive: true, force: true }); } catch { /* chrome may still hold files */ }
  };

  const cdpPort = () => fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim();
  chrome = await launchChrome(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
    '--no-first-run', '--no-default-browser-check', '--disable-gpu',
    '--host-resolver-rules=MAP ' + new URL(COLLECTOR_ORIGIN).hostname + ' ~NOTFOUND', `--window-size=${width},${height}`, 'about:blank'], { stdio: 'ignore' });
  let target = null;
  for (let i = 0; i < 100 && !target; i++) {
    try { const r = await fetch(`http://127.0.0.1:${cdpPort()}/json/new?about:blank`, { method: 'PUT' }); if (r.ok) target = await r.json(); } catch { /* not up yet */ }
    if (!target) await sleep(200);
  }
  if (!target) throw new Error('Chrome DevTools endpoint never came up');
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let msgId = 0; const pending = new Map(); const exceptions = []; const events = [];
  ws.addEventListener('message', (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    if (m.method && (m.method.startsWith('Network.') || m.method === 'Runtime.consoleAPICalled')) events.push(m);
    if (m.method === 'Runtime.exceptionThrown') exceptions.push(JSON.stringify(m.params.exceptionDetails).slice(0, 300));
    if (m.method === 'Fetch.requestPaused') (m.params.request.url.startsWith(PAGES_ORIGIN + '/') ? answerPages : answerFont)(m.params);
  });
  // TASK-3570 (ADR-361): ds-tokens.css loads the fonts from the OTGW site. A test must not depend on the internet, so
  // those requests are answered here: 'local' serves the copies in tests/webui/fonts (as the site would, CORS *),
  // 'offline' fails them, so the page falls back to the system fonts as it does without internet.
  const fontRequests = [];
  function answerFont(pr) {
    fontRequests.push(pr.request.url);
    const name = path.basename(new URL(pr.request.url).pathname);
    const file = path.join(FONT_DIR, name);
    if (fonts === 'local' && /^[a-z0-9-]+\.woff2$/.test(name) && fs.existsSync(file)) {
      send('Fetch.fulfillRequest', { requestId: pr.requestId, responseCode: 200, body: fs.readFileSync(file).toString('base64'),
        responseHeaders: [{ name: 'Content-Type', value: 'font/woff2' }, { name: 'Access-Control-Allow-Origin', value: '*' }] }).catch(() => {});
    } else {
      send('Fetch.failRequest', { requestId: pr.requestId, errorReason: 'InternetDisconnected' }).catch(() => {});
    }
  }
  // TASK-3969: the language packs come from GitHub Pages. No test may depend on that site, so 'local' answers a pack request
  // with what the fake device gives for /i18n/<lang>.json (the asset handler of the test: its status, its delay), and
  // channels.json with one release tag. 'offline' fails them, as in a browser without internet. h.pagesRequests holds the
  // addresses. A test that replaces window.fetch itself never gets here, and update.html is not touched.
  const pagesRequests = [];
  async function answerPages(pr) {
    const url = pr.request.url; pagesRequests.push(url);
    const reply = (code, body) => send('Fetch.fulfillRequest', { requestId: pr.requestId, responseCode: code, body: Buffer.from(body).toString('base64'),
      responseHeaders: [{ name: 'Content-Type', value: 'application/json' }, { name: 'Access-Control-Allow-Origin', value: '*' }] }).catch(() => {});
    if (packs === 'offline') { send('Fetch.failRequest', { requestId: pr.requestId, errorReason: 'InternetDisconnected' }).catch(() => {}); return; }
    if (url === PAGES_ORIGIN + '/OTGW-firmware/channels.json') { reply(200, '{"schema":1,"stable":null,"beta":{"tag":"v0.0.0-test"}}'); return; }
    const m = /\/OTGW-firmware\/releases\/[^/]+(\/i18n\/[a-z]+\.json)$/.exec(url);
    if (!m) { reply(404, 'nf'); return; }
    try { const r = await fetch(`http://${host}:${PORT}${m[1]}`); reply(r.status, Buffer.from(await r.arrayBuffer())); } catch { reply(502, 'nf'); }
  }
  // TASK-1715: every CDP call has a deadline. A headless Chrome that stops answering under load
  // otherwise hangs the test until the node test timeout with no hint of the cause.
  const send = (method, params = {}, timeoutMs = CDP_TIMEOUT_MS) => new Promise((res, rej) => {
    const id = ++msgId;
    const timer = setTimeout(() => {
      if (!pending.has(id)) return;
      pending.delete(id);
      rej(new Error(`CDP ${method} got no reply within ${timeoutMs} ms (Chrome stalled?)`));
    }, timeoutMs);
    pending.set(id, (m) => { clearTimeout(timer); res(m); });
    ws.send(JSON.stringify({ id, method, params }));
  });
  const evalJs = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
    return r.result && r.result.result ? r.result.result.value : undefined;
  };
  // Bounded by wall time (the old loop counted iterations, so slow evals stretched it without limit).
  // One last check at the deadline, unless the previous call already timed out. The default is 15 s:
  // callers that ignore the result relied on that stretching while a cold Chrome was slow.
  const until = async (expr, ms = 15000) => {
    const t0 = Date.now(); let stalled = false;
    while (Date.now() - t0 < ms) {
      const v = await evalJs(expr).then((x) => { stalled = false; return x; }, () => { stalled = true; return null; });
      if (v) return v;
      await sleep(100);
    }
    return stalled ? null : evalJs(expr).catch(() => null);
  };
  await send('Page.enable'); await send('Runtime.enable');
  await send('Fetch.enable', { patterns: [{ urlPattern: FONT_ORIGIN + '/*', requestStage: 'Request' }]
    .concat(page.startsWith('/v2.html') || page === '/' ? [{ urlPattern: PAGES_ORIGIN + '/*', requestStage: 'Request' }] : []) });
  await send('Network.enable');
  await send('Network.setCacheDisabled', { cacheDisabled: true });
  if (beforeScript) await send('Page.addScriptToEvaluateOnNewDocument', { source: beforeScript });
  const resize = (w, h = height) => send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: 1, mobile: false });
  await resize(width);
  await send('Page.navigate', { url: `http://${host}:${PORT}${page}` });
  await until(`document.readyState === 'complete'`);
  const shot = async (file) => {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    const img = await send('Page.captureScreenshot', { format: 'png' });
    fs.writeFileSync(file, Buffer.from(img.result.data, 'base64'));
  };
  return { PORT, log, collected, exceptions, events, fontRequests, pagesRequests, send, evalJs, until, sleep, shot, resize, close };
}
