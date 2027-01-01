// TASK-3826: the Home page keeps a room temperature that has ended (OTGW32 without a thermostat, SAT off, a room
// temperature sent over MQTT). The value arrives as a live MsgID 24 frame and those stop; the page window is the same
// as the graph's (roomAt, GROOM_STALE_MS = 270 s), the page clock is skewed here so it passes in seconds.
//   a  after the value ends, Home shows "—" without a reload and without any extra request
//   b  a new value that comes in is shown
//   c  a thermostat that keeps reporting stays visible
//
// Drives the REAL shipped v2.html/v2.js in headless Chrome against a fake device with a WebSocket that sends MsgID 24
// frames. Point OTGW_DATA_DIR at an older copy of data/ to see it red.
//
// Run: node --test tests/webui/home-room-ended-3826.test.mjs
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { launchChrome, guardChrome, stopChromeTree } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DATA = process.env.OTGW_DATA_DIR || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'data');
const CHROME = [
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].find((p) => fs.existsSync(p));
if (!CHROME) { console.log('SKIP: no Chrome/Edge binary found; cannot run the browser harness'); process.exit(0); }

const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.png': 'image/png' };
const SRCNAME = { T: 'Thermostat' };
const wsLine = (frame) => '11:00:00.000000 ' + SRCNAME[frame[0]].padEnd(18) + ' ' + frame + '   1 Write-Data';
// f8.8 payload of MsgID 24, thermostat write-data: 'T' + type/write-data byte (0x10) + msgid 0x18 + hb + lb
const roomFrame = (deg) => 'T1018' + ((Math.round(deg * 256)) & 0xffff).toString(16).toUpperCase().padStart(4, '0');
function wsText(s, text) {
  const p = Buffer.from(text, 'utf8');
  const head = p.length < 126 ? Buffer.from([0x81, p.length]) : Buffer.from([0x81, 126, p.length >> 8, p.length & 0xff]);
  s.write(Buffer.concat([head, p]));
}

let otmonGets = 0;
const wsSocks = new Set();
const srv = http.createServer((q, s) => {
  const u = new URL(q.url, 'http://127.0.0.1');
  const p = decodeURIComponent(u.pathname);
  const js = (o) => { s.writeHead(200, { 'content-type': 'application/json' }); s.end(JSON.stringify(o)); };
  if (p.endsWith('/v2/sat/status')) return js({ sat: { enabled: false, active: false } });
  if (p.endsWith('/v2/health')) return js({ health: { otgwconnected: false, otcommandinterface: 'OT-Direct' } });
  if (p.endsWith('/v2/otgw/otmonitor')) { otmonGets++; return js({ otmonitor: {} }); }
  if (p.indexOf('/api/') === 0) return js({});
  const f = path.join(DATA, p === '/' ? '/v2.html' : p);
  if (fs.existsSync(f) && fs.statSync(f).isFile()) { s.writeHead(200, { 'content-type': MIME[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(s); }
  else { s.writeHead(404); s.end('nf'); }
});
srv.on('upgrade', (q, sock) => {
  const key = q.headers['sec-websocket-key'];
  if (!key) { sock.destroy(); return; }
  const accept = crypto.createHash('sha1').update(key + '258EAFA5-E914-47DA-95CA-C5AB0DC85B11').digest('base64');
  sock.write('HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: ' + accept + '\r\n\r\n');
  wsSocks.add(sock);
  sock.on('data', (b) => { if ((b[0] & 0x0f) === 8) sock.end(Buffer.from([0x88, 0x00])); });
  sock.on('error', () => {});
  sock.on('close', () => wsSocks.delete(sock));
});
await new Promise((r) => srv.listen(0, '127.0.0.1', r));
const PORT = srv.address().port;

const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'otgw-cdp-'));
const chrome = await launchChrome(CHROME, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`,
  '--no-first-run', '--no-default-browser-check', '--disable-gpu', '--window-size=1400,1000', 'about:blank'], { stdio: 'ignore' });
guardChrome(chrome);
const cdpPort = () => fs.readFileSync(path.join(profile, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim();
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
  if (r.result && r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails).slice(0, 300));
  return r.result && r.result.result ? r.result.result.value : undefined;
};
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const until = async (expr, ms = 10000) => { const t0 = Date.now(); while (Date.now() - t0 < ms) { if (await evalJs(expr)) return true; await sleep(100); } return false; };
const roomText = (id = 'aRoom') => evalJs(`document.getElementById('${id}').textContent`);
const feed = (deg) => { const line = wsLine(roomFrame(deg)); for (const s of wsSocks) wsText(s, line); };

let ok = true;
const check = (c, m) => { console.log((c ? 'PASS: ' : 'FAIL: ') + m); if (!c) ok = false; };

await send('Page.enable'); await send('Runtime.enable');
await send('Page.addScriptToEvaluateOnNewDocument', { source: `(function(){ var o = Date.now; window.__skew = 0; Date.now = function(){ return o.call(Date) + window.__skew; }; })();` });
await send('Page.navigate', { url: `http://127.0.0.1:${PORT}/v2.html` });
check(await until(`document.readyState === 'complete' && !!document.getElementById('aRoom')`, 15000), 'page loaded');
for (let i = 0; i < 100 && wsSocks.size === 0; i++) await sleep(100);
check(wsSocks.size > 0, 'the page opened the live WebSocket');

feed(19.8);
check(await until(`document.getElementById('aRoom').textContent === '19.8°'`, 8000), `a room temperature from a MsgID 24 frame is shown (${await roomText()})`);

// a: the value ends (no frame for more than 270 s on the page clock): Home shows no value, with no extra request
// TASK-4011: the page asks otmonitor once by itself, 2 s after it opened. Count only after that request, or a slow start is
// taken for an extra one. otmonTick() runs every 2 s, for the first time 2 to 4 s after the start, and notices the end only when
// an earlier tick saw the value: so wait for one tick before the clock jumps, and count for one whole tick after the value went.
for (let i = 0; i < 150 && otmonGets === 0; i++) await sleep(100);
check(otmonGets > 0, 'the page made its own otmonitor request at the start');
await sleep(2500);
check(await roomText() === '19.8°', `the room temperature is still shown just before it ends (${await roomText()})`);
const otmonBefore = otmonGets;
await evalJs(`window.__skew = 280000`);
for (const s of wsSocks) wsText(s, '{"type":"keepalive"}');   // as the gateway does every 30 s; the page closes a link that is silent for 90 s
check(await until(`document.getElementById('aRoom').textContent === '—'`, 8000), `ended room temperature: Home shows no value without a reload (${await roomText()})`);
await sleep(2500);
check(otmonGets === otmonBefore, `ended room temperature: no extra otmonitor request (${otmonGets - otmonBefore})`);
await evalJs(`document.querySelector('.vp-item[data-design="b"]').click()`); await sleep(500);
check(await until(`document.getElementById('bRoom').textContent === '—'`, 3000), `design b also shows no value (${await roomText('bRoom')})`);
await evalJs(`document.querySelector('.vp-item[data-design="a"]').click()`); await sleep(300);

// b: a new value that comes in is shown again
feed(21.4);
check(await until(`document.getElementById('aRoom').textContent === '21.4°'`, 5000), `a new room temperature is shown again (${await roomText()})`);

// c: a thermostat that keeps reporting stays visible (each frame restarts the age; 200 s < 270 s)
await evalJs(`window.__skew = 0`);
feed(20.5);
check(await until(`document.getElementById('aRoom').textContent === '20.5°'`, 5000), `thermostat value shown (${await roomText()})`);
await evalJs(`window.__skew = 200000`); feed(20.5);
await evalJs(`window.__skew = 400000`);
await sleep(3000);
check(await roomText() === '20.5°', `thermostat that keeps reporting stays visible (${await roomText()})`);

check(exceptions.length === 0, `no uncaught page exceptions (${exceptions.join(' ; ')})`);
console.log(ok ? '\n0 failures' : '\nsome failures');
try { ws.close(); } catch { /* ignore */ }
stopChromeTree(chrome); srv.close();
setTimeout(() => process.exit(ok ? 0 : 1), 200);
