// TASK-1230 / TASK-1231 / TASK-1232 browser check of the v2 follow-ups.
//
// Drives the REAL shipped v2.html/v2.js in headless system Chrome over CDP against a
// fake device (same approach as sat-area-sensor-mapping.test.mjs), and checks:
//   1230a  typing a Wi-Fi static IP prefills mask/gateway/DNS from device/info; a bad
//          octet blocks the whole save (no POST); a fixed one saves
//   1230a  ethstaticip on a Wi-Fi-connected unit does NOT copy the Wi-Fi IP into Ethernet
//   1230b  Board mode change asks confirm(); cancel reverts, OK marks it dirty
//   1230c  the Webhook card has an OFF test that POSTs webhook/test?state=off
//   1231   BLE name prefix + ingest toggle render in Sensors > BLE, save, then rescan
//   1232a  a real mouse click on the heating curve POSTs a marker; the list delete DELETEs it
//   1232b  the DHW slider takes 35-60 from MsgID 48, and 30-60 when MsgID 48 is 0
// It also fails on any uncaught page exception and records the peak number of /api/
// requests in flight at the fake device.
//
// Run: node --test tests/webui/v2-settings-sat-followups.test.mjs
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { stopChromeTree, guardChrome, launchChrome } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
let PORT = 0;   // TASK-1489: HTTP and CDP ports are picked by the OS, so parallel runs and
                // other sessions running the same test cannot collide on them.
// Chrome started with --remote-debugging-port=0 writes the port it bound to the first
// line of <profile>/DevToolsActivePort; it throws until Chrome is up.
function cdpPort() { return fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim(); }

const CHROME = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].find((p) => fs.existsSync(p));
if (!CHROME) { console.log('SKIP: no Chrome/Edge binary found; cannot run the browser harness'); process.exit(0); }

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml' };

// GET /api/v2/settings shapes (restAPI.ino addStr/addInt/addBool: value,type,maxlen|min,max).
const S = (value, maxlen = 15) => ({ value, type: 's', maxlen });
const SETTINGS = {
  boardmode: { value: 0, type: 'i', min: 0, max: 3 },
  wifistaticip: S(''), wifisubnet: S(''), wifigateway: S(''), wifidns1: S(''), wifidns2: S(''),
  ethstaticip: { value: false, type: 'b' }, ethipaddress: S(''), ethsubnet: S(''), ethgateway: S(''), ethdns: S(''),
  webhookenable: { value: true, type: 'b' }, webhookurlon: S('http://x/on', 100), webhookurloff: S('http://x/off', 100),
  satbleenable: { value: true, type: 'b' },
  satblenameprefix: S('', 23), satblenamefilteringest: { value: false, type: 'b' },
  // TASK-1529: appliance type and the two PWM cycle settings
  satsource: { value: 1, type: 'i', min: 0, max: 3 },
  satsystem: { value: 1, type: 'i', min: 0, max: 2 },   // TASK-1542: radiators, so the experimental type asks the second warning
  satcyclesperhour: { value: 3, type: 'i', min: 3, max: 4 }, sathpcycle: { value: 1800, type: 'i', min: 1800, max: 10800 },
  satinterval: { value: 30, type: 'i', min: 10, max: 300 },
  // TASK-1530: a stale form copy (100) next to the live status value (80), as Sergeant D saw it
  satmaxmodulation: { value: 100, type: 'i', min: 0, max: 100 },
  satfireplace: { value: false, type: 'b' },   // TASK-1374
  gpiooutputsenabled: { value: true, type: 'b' }, gpiooutputstriggerbit: { value: 0, type: 'i', min: 0, max: 15 },   // TASK-1358
};
// device/info (restAPI.ino:3227-3240): ipaddress = active transport; WiFi active here.
const DEVINFO = { device: {
  ipaddress: '192.168.88.61', networkmode: 'WiFi',
  wifi_current_subnet: '255.255.255.0', wifi_current_gateway: '192.168.88.1',
  wifi_current_dns1: '192.168.88.1', wifi_current_dns2: '0.0.0.0',
  eth_current_subnet: '255.255.0.0', eth_current_gateway: '10.1.0.1', eth_current_dns: '10.1.0.1',
} };
const SAT_STATUS = { enabled: true, coefficient: 1.5, target_temp: 20, heating_system: 1, outside_temp: 8, final_setpoint: 45, dhw_setpoint: 50, control_mode: 1, max_rel_modulation: 80 };
let msg48 = (60 << 8) | 35;          // UB 60, LB 35
let markers = [];

const log = [];                       // "METHOD path body"
let inflight = 0, peak = 0;
const srv = http.createServer((q, s) => {
  const u = new URL(q.url, `http://127.0.0.1:${PORT}`);
  const p = decodeURIComponent(u.pathname);
  const api = p.indexOf('/api/') === 0;
  if (api) { inflight++; peak = Math.max(peak, inflight); }
  let body = '';
  q.on('data', (c) => { body += c; });
  q.on('end', () => {
    const json = (o, code = 200) => setTimeout(() => {   // small latency so overlaps would show
      inflight--; s.writeHead(code, { 'content-type': 'application/json' }); s.end(JSON.stringify(o));
    }, 15);
    if (api) log.push(q.method + ' ' + p + u.search + ' ' + body);
    if (p.endsWith('/v2/settings')) return q.method === 'POST' ? json({ status: 'ok' }) : json(SETTINGS);
    if (p.endsWith('/v2/device/info')) return json(DEVINFO);
    if (p.endsWith('/v2/webhook/test')) return json({ status: 'ok' });
    if (p.endsWith('/v2/sat/ble/discovery')) return json({ max_slots: 8, populated_slots: 0, sensors: [], psram: 1, ble_enable: true, risk_ack: true });
    if (p.endsWith('/v2/sat/status')) return json(SAT_STATUS);
    if (p.endsWith('/v2/otgw/messages/48')) return json({ label: 'TdhwSetUBTdhwSetLB', value: msg48, unit: '°C' });
    if (p.endsWith('/v2/sat/markers') && q.method === 'POST') {
      let b = {}; try { b = JSON.parse(body); } catch { /* keep */ }
      markers.push({ id: markers.length + 1, outside_temp: b.outside_temp, flow_temp: b.flow_temp, added: 0, label: b.label });
      return json({ status: 'ok', id: markers.length }, 201);
    }
    if (p.endsWith('/v2/sat/markers')) return json(markers);
    const del = p.match(/\/v2\/sat\/markers\/(\d+)$/);
    if (del && q.method === 'DELETE') { markers = markers.filter((m) => m.id !== +del[1]); return json({ status: 'ok' }); }
    if (api) return json({});
    const f = path.join(DATA, p === '/' ? '/v2.html' : p);
    if (fs.existsSync(f) && fs.statSync(f).isFile()) {
      s.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' });
      fs.createReadStream(f).pipe(s);
    } else { s.writeHead(404); s.end('nf'); }
  });
});
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
PORT = srv.address().port;

const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'otgw-cdp-'));
const chrome = await launchChrome(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
  '--no-first-run', '--no-default-browser-check', '--disable-gpu', '--window-size=1400,1000', 'about:blank'], { stdio: 'ignore' });
guardChrome(chrome);   // TASK-1739
let target = null;
for (let i = 0; i < 100 && !target; i++) {
  try { const r = await fetch(`http://127.0.0.1:${cdpPort()}/json/new?about:blank`, { method: 'PUT' }); if (r.ok) target = await r.json(); } catch { /* not up yet */ }
  if (!target) await new Promise((r) => setTimeout(r, 200));
}
if (!target) throw new Error('Chrome DevTools endpoint never came up');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
let msgId = 0; const pending = new Map(); const exceptions = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  if (m.method === 'Runtime.exceptionThrown') exceptions.push(JSON.stringify(m.params.exceptionDetails).slice(0, 300));
});
const send = (method, params = {}) => new Promise((res) => { const id = ++msgId; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })); });
const evalJs = async (expression) => {
  const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true });
  return r.result && r.result.result ? r.result.result.value : undefined;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(expr, ms = 5000) {
  for (let t = 0; t < ms; t += 100) { const v = await evalJs(expr).catch(() => null); if (v) return v; await sleep(100); }
  return evalJs(expr).catch(() => null);
}

let ok = true; let n = 0;
function check(pass, msg) { n++; console.log((pass ? 'PASS' : 'FAIL') + ': ' + msg); if (!pass) ok = false; }

await send('Page.enable'); await send('Runtime.enable');
await send('Page.navigate', { url: `http://127.0.0.1:${PORT}/v2.html` });
await until(`document.readyState === 'complete' && !!document.querySelector('.seg[data-page="settings"]')`);
await evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
// v2 fetches settings at boot AND on opening Settings; a late answer resets unsaved
// edits (setDirty = {}), so wait for both before editing.
for (let i = 0; i < 50 && log.filter((l) => l.startsWith('GET /api/v2/settings')).length < 2; i++) await sleep(100);
await sleep(300);
const rail = (cat) => until(`(function(){ var r = document.querySelector('.rail-item[data-cat="${cat}"]'); if (!r) return false; r.click(); return true; })()`);

// ---- 1230b board-mode confirm ----
await rail('system');
await until(`!!document.querySelector('.srow[data-key="boardmode"] select')`);
const bm = await evalJs(`(function(){
  var sel = document.querySelector('.srow[data-key="boardmode"] select'), asked = [];
  window.confirm = function (m) { asked.push(m); return false; };
  sel.value = '1'; sel.dispatchEvent(new Event('change'));
  var afterCancel = sel.value, dirtyCancel = sel.closest('.srow').classList.contains('dirty');
  window.confirm = function (m) { asked.push(m); return true; };
  sel.value = '2'; sel.dispatchEvent(new Event('change'));
  return { asked: asked.length, msg: asked[0] || '', afterCancel: afterCancel, dirtyCancel: dirtyCancel,
           afterOk: sel.value, dirtyOk: sel.closest('.srow').classList.contains('dirty') };
})()`);
check(bm && bm.asked === 2 && /non-functional/.test(bm.msg), `board mode change asks confirm() with the warning (${JSON.stringify(bm)})`);
check(bm && bm.afterCancel === '0' && !bm.dirtyCancel, 'cancel restores the previous board mode and leaves it clean');
check(bm && bm.afterOk === '2' && bm.dirtyOk, 'OK keeps the new board mode and marks it dirty');
// Leave boardmode dirty: the save below must post nothing while an IP is invalid.

// ---- 1230a Wi-Fi prefill + validation ----
await rail('network');
await until(`!!document.querySelector('.srow[data-key="wifistaticip"] input')`);
// Wi-Fi still on DHCP: an edited field with a bad octet must not save either.
const nDhcp = log.length;
await evalJs(`(function(){ var i = document.querySelector('.srow[data-key="wifigateway"] input'); i.value = '10.0.0.999'; i.dispatchEvent(new Event('input'));
  document.getElementById('btnSave').click(); })()`);
await sleep(500);
const toastDhcp = await evalJs(`(document.getElementById('toast') || {}).textContent`);
check(!log.slice(nDhcp).some((l) => l.startsWith('POST')) && /Wi-Fi Gateway: octet 4/.test(toastDhcp || ''),
  `on DHCP, a dirty bad gateway blocks the save too ("${toastDhcp}")`);
await evalJs(`(function(){ var i = document.querySelector('.srow[data-key="wifigateway"] input'); i.value = ''; i.dispatchEvent(new Event('input')); })()`);
await evalJs(`(function(){ var i = document.querySelector('.srow[data-key="wifistaticip"] input'); i.value = '192.168.88.77'; i.dispatchEvent(new Event('input')); })()`);
const pre = await until(`(function(){ var g = function (k) { var i = document.querySelector('.srow[data-key="' + k + '"] input'); return i ? i.value : null; };
  return g('wifigateway') ? { sub: g('wifisubnet'), gw: g('wifigateway'), d1: g('wifidns1'), d2: g('wifidns2') } : null; })()`);
check(pre && pre.sub === '255.255.255.0' && pre.gw === '192.168.88.1' && pre.d1 === '192.168.88.1',
  `typing a Wi-Fi static IP prefills mask/gateway/DNS1 from the lease (${JSON.stringify(pre)})`);
check(pre && pre.d2 === '', 'the 0.0.0.0 DNS2 from the lease is not copied');
const badBorder = await evalJs(`(function(){ var i = document.querySelector('.srow[data-key="wifigateway"] input');
  i.value = '192.168.88.300'; i.dispatchEvent(new Event('input')); return i.style.borderColor + '|' + i.title; })()`);
check(/octet 4/.test(badBorder || ''), `a bad octet is flagged while typing (${badBorder})`);
const postsBefore = log.filter((l) => l.startsWith('POST /api/v2/settings')).length;
await evalJs(`document.getElementById('btnSave') && document.getElementById('btnSave').click()`);
await sleep(600);
const toast = await evalJs(`(document.getElementById('toast') || {}).textContent`);
check(log.filter((l) => l.startsWith('POST /api/v2/settings')).length === postsBefore, 'a bad gateway octet blocks the whole save (no POST at all)');
check(/Wi-Fi (gateway|Gateway): octet 4/.test(toast || ''), `the toast names the bad field and octet ("${toast}")`);
await evalJs(`(function(){ var i = document.querySelector('.srow[data-key="wifigateway"] input'); i.value = '192.168.88.1'; i.dispatchEvent(new Event('input'));
  document.getElementById('btnSave').click(); })()`);
await until(`(document.getElementById('toast') || {}).textContent === 'Settings saved'`, 5000);
const saved = log.filter((l) => l.startsWith('POST /api/v2/settings')).map((l) => { try { return JSON.parse(l.slice(l.indexOf('{'))); } catch { return {}; } });
const sv = Object.fromEntries(saved.map((b) => [b.name, b.value]));
check(sv.wifistaticip === '192.168.88.77' && sv.wifisubnet === '255.255.255.0' && sv.wifigateway === '192.168.88.1' && sv.boardmode === '2',
  `a valid static group saves (${JSON.stringify(sv)})`);

// ---- 1358 GPIO output trigger bit: 16 named Statusflags bits (ADR-200) ----
await rail('outputs');
const tb = await until(`(function(){ var s = document.querySelector('.srow[data-key="gpiooutputstriggerbit"] select'); if (!s) return null;
  return { n: s.options.length, l8: s.options[8] ? s.options[8].textContent : '' }; })()`);
check(!!tb && tb.n === 16 && /Thermostat: CH enable/.test(tb.l8), `the GPIO trigger-bit select offers 16 named bits (${JSON.stringify(tb)})`);
const nTb = log.length;
await evalJs(`(function(){ var s = document.querySelector('.srow[data-key="gpiooutputstriggerbit"] select'); s.value = '8'; s.dispatchEvent(new Event('change', { bubbles: true }));
  document.getElementById('btnSave').click(); })()`);
await sleep(800);
if (process.env.OTGW_SHOT_DIR) {
  await evalJs(`document.querySelector('.srow[data-key="gpiooutputstriggerbit"]').scrollIntoView({ block: 'center' })`);
  await sleep(300);
  const img = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(process.env.OTGW_SHOT_DIR, 'trigger-bit-8.png'), Buffer.from((img.result || img).data, 'base64'));
}
const tbPost = log.slice(nTb).find((l) => /"name":"gpiooutputstriggerbit","value":"8"/.test(l));
check(!!tbPost, `saving bit 8 posts gpiooutputstriggerbit = 8 (${tbPost})`);

// ---- 1230a Ethernet on a Wi-Fi-connected unit ----
await rail('network');
await until(`!!document.querySelector('.srow[data-key="ethstaticip"] input')`);
await evalJs(`(function(){ var c = document.querySelector('.srow[data-key="ethstaticip"] input'); c.checked = true; c.dispatchEvent(new Event('change')); })()`);
const eth = await until(`(function(){ var g = function (k) { return document.querySelector('.srow[data-key="' + k + '"] input').value; };
  return g('ethsubnet') ? { ip: g('ethipaddress'), sub: g('ethsubnet'), gw: g('ethgateway') } : null; })()`);
check(eth && eth.sub === '255.255.0.0' && eth.gw === '10.1.0.1', `ethstaticip prefills mask/gateway from eth_current_* (${JSON.stringify(eth)})`);
check(eth && eth.ip === '', 'the Wi-Fi active IP is not copied into the Ethernet IP');
await evalJs(`document.getElementById('btnDiscard') && document.getElementById('btnDiscard').click()`);

// ---- 1230c webhook OFF test ----
await rail('webhook');
const whBtns = await until(`(function(){ var b = document.querySelectorAll('.wh-actions button'); return b.length ? Array.prototype.map.call(b, function (x) { return x.textContent; }) : null; })()`);
check(Array.isArray(whBtns) && whBtns.join('|') === 'Send ON test|Send OFF test', `the webhook card has ON and OFF tests (${JSON.stringify(whBtns)})`);
await evalJs(`document.querySelectorAll('.wh-actions button')[1].click()`);
const whStatus = await until(`(function(){ var s = document.querySelector('.wh-status'); return s && /OFF ok/.test(s.textContent) ? s.textContent : null; })()`);
check(log.some((l) => l.startsWith('POST /api/v2/webhook/test?state=off')), 'the OFF test POSTs webhook/test?state=off');
check(!!whStatus, `the OFF test reports the ack (${whStatus})`);

// ---- 1231 BLE name filter ----
await rail('sensors');
const ble = await until(`(function(){ var p = document.querySelector('.srow[data-key="satblenameprefix"] input'), t = document.querySelector('.srow[data-key="satblenamefilteringest"] input');
  if (!p || !t) return null; var card = p.closest('.set-group'); return { max: p.maxLength, cb: t.type, card: card && card.querySelector('h3') ? card.querySelector('h3').textContent : '' }; })()`);
check(ble && ble.max === 23 && ble.cb === 'checkbox' && ble.card === 'BLE sensors', `prefix field (maxlen 23) and ingest toggle render in the BLE sensors card (${JSON.stringify(ble)})`);
const nBefore = log.length;
await evalJs(`(function(){ var p = document.querySelector('.srow[data-key="satblenameprefix"] input'); p.value = 'ATC_'; p.dispatchEvent(new Event('input'));
  var t = document.querySelector('.srow[data-key="satblenamefilteringest"] input'); t.checked = true; t.dispatchEvent(new Event('change'));
  document.getElementById('btnSave').click(); })()`);
await until(`(document.getElementById('toast') || {}).textContent === 'Settings saved'`, 5000);
await sleep(400);
const after = log.slice(nBefore).filter((l) => l.startsWith('POST'));
check(after.some((l) => /"name":"satblenameprefix","value":"ATC_"/.test(l)) && after.some((l) => /"name":"satblenamefilteringest","value":"true"/.test(l)),
  `both BLE filter keys are POSTed (${JSON.stringify(after)})`);
const iRescan = after.findIndex((l) => l.startsWith('POST /api/v2/sat/ble/rescan'));
check(iRescan > 0 && after.slice(0, iRescan).every((l) => l.startsWith('POST /api/v2/settings')), 'a rescan follows after the settings save');

// ---- 1232 SAT: DHW bounds + markers ----
await evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
await evalJs(`(function(){ var b = document.querySelector('.satview-btn[data-sv="technical"]'); if (b) b.click(); })()`);
const dhw = await until(`(function(){ var s = document.getElementById('satDhwSlider'); return s && /MsgID 48/.test(s.title) ? s.min + '-' + s.max : null; })()`);
check(dhw === '35-60', `DHW slider takes MsgID 48 bounds 35-60 (got ${dhw})`);
const pt = await until(`(function(){ var svg = document.getElementById('satCurveBig'); if (!svg || !svg.querySelector('polyline')) return null;
  svg.scrollIntoView({ block: 'center' }); var p = svg.createSVGPoint(); p.x = 315; p.y = 270 - (50 - 20) / 65 * 240;
  p = p.matrixTransform(svg.getScreenCTM()); return { x: p.x, y: p.y }; })()`);
check(!!pt, 'the heating curve rendered');
if (pt) {
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pt.x, y: pt.y, button: 'left', clickCount: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pt.x, y: pt.y, button: 'left', clickCount: 1 });
}
const li = await until(`(function(){ var b = document.querySelector('#satMarkerList li button'); return b ? document.querySelector('#satMarkerList li').textContent : null; })()`);
const mp = log.find((l) => l.startsWith('POST /api/v2/sat/markers'));
let mb = null; try { mb = JSON.parse(mp.slice(mp.indexOf('{'))); } catch { /* keep null */ }
check(!!mb && Math.abs(mb.outside_temp - 5) <= 0.1 && Math.abs(mb.flow_temp - 50) <= 0.5 && /^Marker /.test(mb.label),
  `a click at (5° out, 50° flow) POSTs that marker (${mp})`);
check(!!li, `the new marker is listed with a delete button (${li})`);
await evalJs(`document.querySelector('#satMarkerList li button').click()`);
const gone = await until(`/No calibration markers/.test(document.getElementById('satMarkerList').textContent)`);
check(log.some((l) => l.startsWith('DELETE /api/v2/sat/markers/1')) && !!gone, 'delete sends DELETE sat/markers/1 and the list empties');
// MsgID 48 never reported -> default bounds on the next SAT visit.
msg48 = 0;
await evalJs(`document.querySelector('.seg[data-page="settings"]').click()`);
await sleep(300);
await evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
const dhw2 = await until(`(function(){ var s = document.getElementById('satDhwSlider'); return s && /^Default range/.test(s.title) ? s.min + '-' + s.max : null; })()`);
check(dhw2 === '30-60', `with MsgID 48 = 0 the slider falls back to 30-60 (got ${dhw2})`);

// ---- 1529 SAT: the PWM card shows only the cycle setting of the selected appliance type ----
// OTGW_SHOT_DIR=<dir> also saves a PNG of the PWM card per appliance type (evidence, synthetic data).
async function shotPwm(name) {
  if (!process.env.OTGW_SHOT_DIR) return;
  const r = await evalJs(`(function(){ var c = null; document.querySelectorAll('#satSetL4 .set-group h3').forEach(function (h) { if (h.textContent === 'Burner cycling (PWM)') c = h.parentNode; });
    if (!c) return null; c.scrollIntoView({ block: 'center' }); var b = c.getBoundingClientRect(); return { x: b.left, y: b.top, w: b.width, h: b.height }; })()`);
  if (!r) return;
  await sleep(300);
  const img = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(process.env.OTGW_SHOT_DIR, name), Buffer.from((img.result || img).data, 'base64'));
}
const pwmCard = `(function(){ var hs = document.querySelectorAll('#satSetL4 .set-group h3'), c = null, other = null, titles = [];
  hs.forEach(function (h) { titles.push(h.textContent); if (h.textContent === 'Burner cycling (PWM)') c = h.parentNode; if (h.textContent === 'Other') other = h.parentNode; });
  if (!c) return { titles: titles };
  var has = function (el, k) { return !!(el && el.querySelector('.srow[data-key="' + k + '"]')); };
  return { titles: titles, cph: has(c, 'satcyclesperhour'), hp: has(c, 'sathpcycle'), interval: has(c, 'satinterval'),
           otherCycle: has(other, 'satcyclesperhour') || has(other, 'sathpcycle') }; })()`;
// TASK-1550: one field "PWM cycle length" in minutes for every appliance type; the tooltip names the range of the type.
// The stored setting and its values stay as they were (satcyclesperhour 3/4, sathpcycle seconds).
const pwmField = `(function(){ var c = null; document.querySelectorAll('#satSetL4 .set-group h3').forEach(function (h) { if (h.textContent === 'Burner cycling (PWM)') c = h.parentNode; });
  if (!c) return null; var rows = c.querySelectorAll('.srow[data-key="satcyclesperhour"], .srow[data-key="sathpcycle"]');
  if (rows.length !== 1) return { rows: rows.length };
  var r = rows[0], s = r.querySelector('select'), i = r.querySelector('.sinfo'), pop = null;
  if (i) { i.dispatchEvent(new Event('mouseenter')); pop = document.getElementById('shelp'); }
  return { rows: 1, key: r.dataset.key, label: r.querySelector('.slbl').firstChild.textContent, text: r.querySelector('.slbl').textContent,
    vals: s ? Array.prototype.map.call(s.options, function (o) { return o.value; }).join() : null,
    texts: s ? Array.prototype.map.call(s.options, function (o) { return o.textContent; }).join('|') : null, help: pop ? pop.textContent : null }; })()`;
const gas = await until(`(function(){ var r = ${pwmCard}; return r.cph !== undefined ? r : null; })()`);
check(!!gas && gas.titles.indexOf('Burner cycling (PWM)') >= 0 && gas.titles.indexOf('PID / PWM') < 0, `card is titled "Burner cycling (PWM)", not "PID / PWM" (${gas && gas.titles.join('|')})`);
await shotPwm('pwm-card-gas.png');
const gasF = await evalJs(pwmField);
check(!!gasF && gasF.rows === 1 && gasF.key === 'satcyclesperhour' && gasF.label === 'PWM cycle length' && gasF.vals === '3,4' && gasF.texts === '20 min (default)|15 min',
  `gas / Auto: one field "PWM cycle length" with 20 min (3) and 15 min (4) (${JSON.stringify(gasF)})`);
check(!!gasF && /20 minutes/.test(gasF.help || '') && /15 minutes/.test(gasF.help || '') && /Appliance type/.test(gasF.help || '') && !/minimum on time/i.test(gasF.text + gasF.help) && !/Cycles per hour/.test(gasF.text),
  `gas tooltip names the range and the appliance type, no minimum-on-time hint (${JSON.stringify(gasF && gasF.help)})`);
check(!!gas && gas.cph && !gas.hp && gas.interval && !gas.otherCycle, `gas boiler: cycles per hour shown, heat-pump cycle hidden, not moved to Other (${JSON.stringify(gas)})`);
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '2'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const hp = await until(`(function(){ var r = ${pwmCard}; return r.hp ? r : null; })()`);
await shotPwm('pwm-card-heatpump.png');
const hpF = await evalJs(pwmField);
check(!!hpF && hpF.rows === 1 && hpF.key === 'sathpcycle' && hpF.label === 'PWM cycle length' && hpF.vals === '1800,2400,3600' && hpF.texts === '30 min (default)|40 min|60 min (heat pump only)',
  `heat pump: one field "PWM cycle length" with 30, 40 and 60 min (${JSON.stringify(hpF)})`);
check(!!hpF && /30 minutes/.test(hpF.help || '') && /60 minutes/.test(hpF.help || '') && /3 hour/.test(hpF.help || '') && !/minimum on time/i.test(hpF.text + hpF.help),
  `heat pump tooltip names 30/40/60 min and the 3 h type (${JSON.stringify(hpF && hpF.help)})`);
check(!!hp && hp.hp && !hp.cph && hp.interval && !hp.otherCycle, `heat pump selected: heat-pump cycle shown, cycles per hour hidden at once (${JSON.stringify(hp)})`);
const dirtySrc = await evalJs(`(function(){ var r = document.querySelector('#satSetL4 .srow[data-key="satsource"]'); return !!r && r.classList.contains('dirty') && r.querySelector('select').value === '2'; })()`);
check(dirtySrc === true, 'the re-render keeps the unsaved appliance type (dirty, still Heat Pump)');
// TASK-1531 (Sergeant D entry 188): a hybrid takes the heat-pump PWM cycle, so the card shows that field
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '3'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const hyb = await until(`(function(){ var r = ${pwmCard}; var s = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); return s && s.value === '3' && r.cph !== undefined ? r : null; })()`);
check(!!hyb && hyb.hp && !hyb.cph && !hyb.otherCycle, `hybrid selected: heat-pump cycle shown, cycles per hour hidden (${JSON.stringify(hyb)})`);
// TASK-1557 (entry 228): 60 min is offered for a heat pump, not for a hybrid (entry 188 names 1800 or 2400 s)
const hybF = await evalJs(pwmField);
check(!!hybF && hybF.rows === 1 && hybF.key === 'sathpcycle' && hybF.label === 'PWM cycle length' && hybF.texts === '30 min (default)|40 min' && /Hybrid: 30 minutes/.test(hybF.help || '') && !/60/.test(hybF.help || ''),
  `hybrid: one field with 30 and 40 min only, tooltip says so (${JSON.stringify(hybF)})`);
const hybOpts = await evalJs(`(function(){ var r = document.querySelector('#satSetL4 .srow[data-key="sathpcycle"]'); var s = r && r.querySelector('select');
  return s ? Array.prototype.map.call(s.options, function (o) { return o.value; }) : null; })()`);
check(!!hybOpts && hybOpts.join() === '1800,2400', `hybrid: cycle options are 1800 and 2400 only (${JSON.stringify(hybOpts)})`);
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '2'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const hpOpts = await until(`(function(){ var r = document.querySelector('#satSetL4 .srow[data-key="sathpcycle"]'); var s = r && r.querySelector('select');
  return s ? Array.prototype.map.call(s.options, function (o) { return o.value; }) : null; })()`);
check(!!hpOpts && hpOpts.join() === '1800,2400,3600', `heat pump: cycle options include 3600 s (${JSON.stringify(hpOpts)})`);
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '3'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
// TASK-1550: saving the minute choice writes the existing setting with the same values as before
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '2'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
await until(`(function(){ return document.querySelector('#satSetL4 .srow[data-key="sathpcycle"] select') ? 1 : null; })()`);
await evalJs(`(function(){ var s = document.querySelector('#satSetL4 .srow[data-key="sathpcycle"] select'); s.value = '3600'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const nSave1550 = log.length;
await evalJs(`document.getElementById('satBtnSave').click()`);
for (let i = 0; i < 40 && !log.slice(nSave1550).some((l) => l.startsWith('POST /api/v2/settings') && /sathpcycle/.test(l)); i++) await sleep(150);
await sleep(300);
const p1550 = Object.fromEntries(log.slice(nSave1550).filter((l) => l.startsWith('POST /api/v2/settings'))
  .map((l) => { try { const j = JSON.parse(l.slice(l.indexOf('{'))); return [j.name, '' + j.value]; } catch { return ['', '']; } }));
check(p1550.sathpcycle === '3600' && p1550.satsource === '2' && !('satcyclesperhour' in p1550), `heat pump 60 min saves sathpcycle 3600 (${JSON.stringify(p1550)})`);
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '1'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
await until(`(function(){ return document.querySelector('#satSetL4 .srow[data-key="satcyclesperhour"] select') ? 1 : null; })()`);
await evalJs(`(function(){ var s = document.querySelector('#satSetL4 .srow[data-key="satcyclesperhour"] select'); s.value = '4'; s.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const nSave1550b = log.length;
await evalJs(`document.getElementById('satBtnSave').click()`);
for (let i = 0; i < 40 && !log.slice(nSave1550b).some((l) => l.startsWith('POST /api/v2/settings') && /satcyclesperhour/.test(l)); i++) await sleep(150);
await sleep(300);
const p1550b = Object.fromEntries(log.slice(nSave1550b).filter((l) => l.startsWith('POST /api/v2/settings'))
  .map((l) => { try { const j = JSON.parse(l.slice(l.indexOf('{'))); return [j.name, '' + j.value]; } catch { return ['', '']; } }));
check(p1550b.satcyclesperhour === '4' && !('sathpcycle' in p1550b), `gas 15 min saves satcyclesperhour 4 (${JSON.stringify(p1550b)})`);
await evalJs(`(function(){ var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '3'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
// TASK-1542 (entries 195, 202-204): the experimental on/off heat-pump type in the appliance list, on any heating system,
// with Robert's warning text; on radiators a second warning must be confirmed; stored as satsource 2 + sathpcycle 10800,
// the 3-hour cycle is fixed (no cycle field)
const hint = await evalJs(`(function(){ var r = document.querySelector('#satSetL4 .srow[data-key="satsource"]'); var o = r && r.querySelector('option[value="4"]');
  return { opt: o ? o.textContent : null, hint: r ? r.textContent : '' }; })()`);
// TASK-2959 F10 (option B): the entry-204 warning shows inline while the experimental type is chosen (checked below);
// with another type the row shows the short line.
check(!!hint && /experimental/i.test(hint.opt || '') && /The \(i\) explains each type/.test(hint.hint),
  `appliance list offers the experimental 3 h type; another type shows the short hint (${JSON.stringify(hint && hint.opt)})`);
const rad = await evalJs(`(function(){ var asked = []; window.confirm = function (m) { asked.push(m); return false; };
  var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); var before = sel.value; sel.value = '4'; sel.dispatchEvent(new Event('change', { bubbles: true }));
  return { asked: asked, kept: sel.value === before }; })()`);
check(!!rad && rad.asked.length === 1 && /buffer tank: the room may overheat/.test(rad.asked[0]) && rad.kept,
  `radiators: choosing the experimental type asks the buffer-tank warning; cancel keeps the old type (${JSON.stringify(rad)})`);
await evalJs(`(function(){ window.confirm = function () { return true; }; var sel = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); sel.value = '4'; sel.dispatchEvent(new Event('change', { bubbles: true })); })()`);
const hpl = await until(`(function(){ var r = ${pwmCard}; var s = document.querySelector('#satSetL4 .srow[data-key="satsource"] select'); return s && s.value === '4' && r.cph !== undefined ? r : null; })()`, 3000);
await shotPwm('pwm-card-onoff-heatpump-3h.png');
check(!!hpl && !hpl.hp && !hpl.cph, `experimental type selected: it stays selected after the re-render and no cycle field is shown (${JSON.stringify(hpl)})`);
const warn204 = await evalJs(`(document.querySelector('#satSetL4 .srow[data-key="satsource"]') || {}).textContent || ''`);
check(/Only for on\/off heat pumps with a large thermal mass \(underfloor heating or a buffer tank\)\. Long runs of up to 3 hours\./.test(warn204),
  `experimental type selected: the entry-204 warning shows inline (${JSON.stringify(warn204.slice(0, 80))})`);
const nSave = log.length;
await evalJs(`document.getElementById('satBtnSave').click()`);
for (let i = 0; i < 40 && !log.slice(nSave).some((l) => l.startsWith('POST /api/v2/settings') && /sathpcycle/.test(l)); i++) await sleep(150);
await sleep(300);
const hpPosts = Object.fromEntries(log.slice(nSave).filter((l) => l.startsWith('POST /api/v2/settings'))
  .map((l) => { try { const b = JSON.parse(l.slice(l.indexOf('{'))); return [b.name, '' + b.value]; } catch { return ['', '']; } }));
check(hpPosts.satsource === '2' && hpPosts.sathpcycle === '10800', `saving the experimental type posts satsource 2 and sathpcycle 10800 (${JSON.stringify(hpPosts)})`);

// ---- 1530 SAT: Max relative modulation only in the Central Heating Settings card ----
const mmForm = await evalJs(`(function(){ return document.querySelectorAll('#satSetL4 .srow[data-key="satmaxmodulation"], #satSetL4 .srow[data-key="satmaxmodulation"]').length; })()`);
check(mmForm === 0, `no settings card (PWM, Other or any other) shows satmaxmodulation (${mmForm} rows)`);
const mmSl = await until(`(function(){ var s = document.getElementById('satModSlider'), r = document.getElementById('satModR'); return s && r && r.textContent !== '—' ? { v: s.value, r: r.textContent } : null; })()`);
check(!!mmSl && mmSl.v === '80' && /80 %/.test(mmSl.r), `the Central Heating Settings slider shows the live value 80 % (${JSON.stringify(mmSl)})`);
await evalJs(`(function(){ var s = document.getElementById('satModSlider'); s.value = '65'; s.dispatchEvent(new Event('input')); s.dispatchEvent(new Event('change')); })()`);
await sleep(400);
const mmPost = log.find((l) => l.startsWith('POST /api/v2/sat/settings/max_modulation'));
check(!!mmPost && /65/.test(mmPost), `moving the slider POSTs sat/settings/max_modulation 65 (${mmPost})`);

// ---- 1374 SAT: Fireplace mode switch on the SAT settings page ----
const fp = await until(`(function(){ var r = document.querySelector('.srow[data-key="satfireplace"]'); if (!r) return null; var i = r.querySelector('input[type=checkbox]'); return { label: r.textContent.indexOf('Fireplace mode') >= 0, cb: !!i }; })()`);
check(!!fp && fp.label && fp.cb, `Fireplace mode renders as a labelled switch on the SAT settings page (${JSON.stringify(fp)})`);

check(exceptions.length === 0, `no uncaught page exceptions (${exceptions.join(' ; ')})`);
console.log('peak /api/ requests in flight at the fake device: ' + peak);
check(peak <= 2, 'never more than 2 API requests in flight');

try { ws.close(); } catch { /* ignore */ }
stopChromeTree(chrome); srv.close();
// TASK-1492: Chrome holds the profile until it has exited; wait for that, then retry the removal.
await new Promise((r) => { if (chrome.exitCode !== null || chrome.signalCode !== null) return r(); chrome.once('exit', r); setTimeout(r, 5000); });
try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 }); } catch (e) { console.log('profile cleanup failed: ' + e.message); }
console.log('\n' + (ok ? 0 : 'some') + ' failures of ' + n + ' checks');
process.exit(ok ? 0 : 1);
