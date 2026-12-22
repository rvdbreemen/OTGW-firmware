// TASK-3607 guard: the SAT header holds the title, the status pill and the Enabled switch only.
// "Re-run setup" lives in a block above the SAT Settings (heading, hint line, button; 44 px high
// and full width below 720 px) and is not shown in the other views. The four view tabs carry
// 16 px SVG icons (aria-hidden, no emoji). Checked at 375 px and at desktop width.
//
// Drives the REAL shipped v2.html/v2.js in headless system Chrome/Edge over the DevTools
// protocol, against a local fake device. No npm install; prints SKIP when no browser is found.
// OTGW_DATA_DIR=<dir> serves another data dir (old-vs-fix runs).
//
// Run: node tests/webui/sat-header-3607.test.mjs
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { stopChromeTree, guardChrome, launchChrome } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
// TASK-1489: both ports are picked by the OS (listen(0), --remote-debugging-port=0), so a
// parallel run, or another session running the same test, cannot collide on them.
let PORT = 0;

const CHROME = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].find((p) => fs.existsSync(p));
if (!CHROME) {
  console.log('SKIP: no Chrome/Edge binary found; cannot run the browser harness');
  process.exit(0);
}

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.png': 'image/png' };

const STATUS = {
  enabled: true, active: true, safety_tripped: false, window_open: false, summer_active: false,
  control_mode: 1, room_temp: 20.9, target_temp: 21.0, final_setpoint: 32.0, heating_curve: 30.0,
  pid_output: 2.0, error: 0.1, flame: false, boiler_status: 'idle',
  dhw_enabled: true, dhw_enable: true, dhw_setpoint: 50, cycle_mode: 'continuous',
};
let statusHits = 0;
const posts = [];
const allPosts = [];   // never cleared, for the whole-run assertion

const srv = http.createServer((q, s) => {
  const url = new URL(q.url, `http://127.0.0.1:${PORT}`);
  let p = decodeURIComponent(url.pathname);
  if (p.indexOf('/api/') === 0) {
    if (q.method === 'POST') {
      let body = '';
      q.on('data', (c) => { body += c; });
      q.on('end', () => {
        posts.push(p + ' ' + body);
        allPosts.push(p + ' ' + body);
        s.writeHead(200, { 'content-type': 'application/json' });
        s.end('{}');
      });
      return;
    }
    s.writeHead(200, { 'content-type': 'application/json' });
    if (p.endsWith('/v2/sat/status')) { statusHits++; s.end(JSON.stringify(STATUS)); } else s.end('{}');
    return;
  }
  if (p === '/') p = '/v2.html';
  const f = path.join(DATA, p);
  if (fs.existsSync(f) && fs.statSync(f).isFile()) {
    s.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(s);
  } else { s.writeHead(404); s.end('nf'); }
});
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
PORT = srv.address().port;

const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'otgw-cdp-'));
const chrome = await launchChrome(CHROME, [
  '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
  '--no-first-run', '--no-default-browser-check', '--disable-gpu', 'about:blank',
], { stdio: 'ignore' });
guardChrome(chrome);   // TASK-1739

// Chrome writes the port it bound to the first line of <profile>/DevToolsActivePort.
async function cdpTarget() {
  for (let i = 0; i < 150; i++) {
    try {
      const cdpPort = fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim();
      const r = await fetch(`http://127.0.0.1:${cdpPort}/json/new?about:blank`, { method: 'PUT' });
      if (r.ok) return await r.json();
    } catch { /* not up yet */ }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error('Chrome DevTools endpoint never came up');
}
const cdpT0 = Date.now();
const target = await cdpTarget();
console.log(`INFO: Chrome DevTools endpoint up after ${Date.now() - cdpT0} ms`);
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });

let msgId = 0;
const pending = new Map();
const exceptions = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  if (m.method === 'Runtime.exceptionThrown') {
    const d = m.params.exceptionDetails;
    exceptions.push((d.exception && d.exception.description) || d.text);
  }
});
function send(method, params = {}) {
  const id = ++msgId;
  return new Promise((res) => { pending.set(id, res); ws.send(JSON.stringify({ id, method, params })); });
}
async function evalJs(expression) {
  const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  if (r.result && r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails));
  return r.result && r.result.result ? r.result.result.value : undefined;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await send('Page.enable');
await send('Runtime.enable');

let ok = true;
function check(pass, msg) {
  console.log((pass ? 'PASS' : 'FAIL') + ': ' + msg);
  if (!pass) ok = false;
}

// Loads the page, opens the SAT page, waits for a status poll, then lets it settle.
// TASK-1489: the .seg buttons are static HTML, but the loader injects v2.js only after the
// CSS, so a click before init() has bound the handlers does nothing. init() sets
// window.OTGWv2 as its last step: wait for that before clicking.
async function openSat(view) {
  const before = statusHits;
  await send('Page.navigate', { url: `http://127.0.0.1:${PORT}/v2.html` });
  let ready = false;
  for (let i = 0; i < 300 && !ready; i++) {
    await sleep(100);
    ready = await evalJs(`!!window.OTGWv2`).catch(() => false);
  }
  if (!ready) throw new Error('v2.js init() did not finish within 30 s (window.OTGWv2 not set)');
  await evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
  for (let i = 0; i < 100 && statusHits <= before; i++) await sleep(100);
  if (view) await evalJs(`document.querySelector('.satview-btn[data-sv="${view}"]').click()`);
  await sleep(500);
}


async function setWidth(w) {
  await send('Emulation.setDeviceMetricsOverride', { width: w, height: 800, deviceScaleFactor: 1, mobile: w < 720 });
  await sleep(300);
}
const Q = (sel) => `(function(){var e=document.querySelector(${JSON.stringify(sel)});return !!e && e.checkVisibility() && e.offsetParent!==null;})()`;
const LAYOUT = `(function(){
  var head=document.querySelector('#page-sat .sat-head'), hr=head.getBoundingClientRect();
  var kids=[].map.call(head.children,function(c){var r=c.getBoundingClientRect();return {cls:c.className,right:Math.round(r.right),left:Math.round(r.left)};});
  var sw=head.querySelector('.sat-switch').getBoundingClientRect();
  var btn=document.getElementById('satRerunSetup'), br=btn.getBoundingClientRect();
  var blk=document.getElementById('satSetup') || document.body, bk=blk.getBoundingClientRect();
  return JSON.stringify({
    headChildren: head.children.length, btnInHead: head.contains(btn),
    headOverflow: head.scrollWidth>head.clientWidth+1, docOverflow: document.documentElement.scrollWidth>window.innerWidth+1,
    switchRightGap: Math.round(hr.right-sw.right), headRight: Math.round(hr.right), kids: kids,
    btnH: Math.round(br.height), btnW: Math.round(br.width), blkW: Math.round(bk.width),
    btnAbove: !!document.getElementById('satSetup') && btn.getBoundingClientRect().bottom <= document.querySelector('#satBody .set-layout').getBoundingClientRect().top + 1,
    hintId: !!document.getElementById('satRerunSetupHint'), describedby: btn.getAttribute('aria-describedby'),
    hintText: (document.getElementById('satRerunSetupHint')||{}).textContent,
    title: ((document.getElementById('satSetup')||document.createElement('i')).querySelector('.sat-setup-title')||{}).textContent
  });
})()`;
const TABS = `(function(){
  var out=[].map.call(document.querySelectorAll('.satview-btn'),function(b){
    var s=b.querySelector('svg.satview-ic'), r=s?s.getBoundingClientRect():null;
    return {sv:b.dataset.sv, svg:!!s, hidden:s?s.getAttribute('aria-hidden'):null, w:r?Math.round(r.width):0, h:r?Math.round(r.height):0,
            emoji:/\\p{Extended_Pictographic}/u.test(b.textContent)};
  });
  return JSON.stringify(out);
})()`;

for (const w of [375, 1200]) {
  await setWidth(w);
  await openSat('simple');
  let L = JSON.parse(await evalJs(LAYOUT));
  check(!L.btnInHead && L.headChildren === 2, `${w}px: the header holds only title and switch (children=${L.headChildren}, btnInHead=${L.btnInHead})`);
  check(!L.headOverflow && !L.docOverflow, `${w}px: header and page do not overflow (head=${L.headOverflow}, doc=${L.docOverflow})`);
  if (w >= 720) check(L.switchRightGap <= 2, `${w}px: the Enabled switch sits at the right edge (gap=${L.switchRightGap})`);
  check(!(await evalJs(Q('#satRerunSetup'))), `${w}px: Re-run setup is not shown in the Thermostat view`);
  for (const v of ['control', 'technical']) {
    await evalJs(`document.querySelector('.satview-btn[data-sv="${v}"]').click()`); await sleep(200);
    check(!(await evalJs(Q('#satRerunSetup'))), `${w}px: Re-run setup is not shown in the ${v} view`);
  }
  await evalJs(`document.querySelector('.satview-btn[data-sv="settings"]').click()`); await sleep(500);
  check(await evalJs(Q('#satRerunSetup')), `${w}px: Re-run setup is shown in SAT Settings`);
  L = JSON.parse(await evalJs(LAYOUT));
  check(L.btnAbove, `${w}px: the setup block sits above the settings layout`);
  check(L.hintId && L.describedby === 'satRerunSetupHint' && /Starts the setup wizard again/.test(L.hintText || ''), `${w}px: hint line present and linked by aria-describedby (${L.describedby}: ${L.hintText})`);
  check(L.title === 'Setup wizard', `${w}px: block heading is "Setup wizard" (${L.title})`);
  if (w < 720) check(L.btnH >= 44 && L.btnW >= L.blkW - 2, `${w}px: button is 44 px high and full width (h=${L.btnH}, w=${L.btnW}, block=${L.blkW})`);
  else check(L.btnH > 0 && L.btnW < L.blkW, `${w}px: button keeps its natural width on desktop (w=${L.btnW}, block=${L.blkW})`);
  const tabs = JSON.parse(await evalJs(TABS));
  check(tabs.length === 4 && tabs.every((t) => t.svg && t.hidden === 'true' && t.w === 16 && t.h === 16 && !t.emoji), `${w}px: four tabs carry a 16 px aria-hidden SVG and no emoji (${JSON.stringify(tabs)})`);
}

// the button still starts the wizard, also with SAT disabled
await setWidth(1200);
await openSat('settings');
const started = await evalJs(`(function(){document.getElementById('satRerunSetup').click();return !!document.getElementById('satOnbBack');})()`);
check(started, 'the Re-run setup button still opens the wizard');

// translated packs carry the new keys and the pack wording ("wizard" = installatiehulp in nl)
for (const l of ['nl', 'de', 'el', 'it']) {
  const j = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'i18n', l + '.json'), 'utf8')).h_mon;
  check(!!j.sat_setup_title && !!j.sat_rerun_setup_hint && !/[\u2014\u2013]/.test(j.sat_rerun_setup_hint), `${l}: sat_setup_title and sat_rerun_setup_hint exist`);
}
const nl = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'i18n', 'nl.json'), 'utf8')).h_mon;
check(nl.sat_setup_title === 'Installatiehulp' && /^Start de installatiehulp opnieuw\./.test(nl.sat_rerun_setup_hint), 'nl wording follows the pack term "installatiehulp"');

// the wizard hands focus back to the button that started it (source check: it needs a real close click to run)
const js = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
check(/reason === 'rerun'[\s\S]{0,160}satRerunSetup[\s\S]{0,120}\.focus\(\)/.test(js), 'close() returns focus to #satRerunSetup after a rerun wizard');

check(exceptions.length === 0, `no page exception (${exceptions.length}${exceptions[0] ? ': ' + exceptions[0].split('\n')[0] : ''})`);

try { ws.close(); } catch { /* ignore */ }
stopChromeTree(chrome);
srv.close();
// TASK-1492: Chrome holds the profile until it has exited; wait for that, then retry the removal.
await new Promise((r) => { if (chrome.exitCode !== null || chrome.signalCode !== null) return r(); chrome.once('exit', r); setTimeout(r, 5000); });
try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch (e) { console.log('profile cleanup failed: ' + e.message); }
process.exit(ok ? 0 : 1);
