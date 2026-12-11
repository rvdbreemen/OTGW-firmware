// TASK-3334 (ux review of TASK-3320): the /update page in a real Chrome against a fake gateway.
//  1. The theme key: the v2 UI writes localStorage 'otgw-theme'; /update must read it (and the older 'theme') like v2.html does.
//  2. Dark theme: text on every box and the page itself is readable (contrast >= 4.5:1, computed from the rendered colours).
//  3. A failed unit read: #unitInfo is a warning (class warn, role=status), the failure note is role=alert and a Try again
//     button reads the unit again; success clears the warning and the button.
// The real update.html runs. OTGW_UPDATE_HTML=<older update.html> shows it red. OTGW_SHOT=<prefix> writes screenshots (synthetic data).
// Run: node --test tests/webui/update-page-dark-retry-3334.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = fs.readFileSync(process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html'));
const skip = CHROME ? false : 'no Chrome found';

const DEV = { device: { fwversion: '2.0.0-beta.566+abc1234', hostname: 'bench', ipaddress: '127.0.0.1', networkmode: 'WiFi', board: 'esp32-combo',
  hardware_type: 'otgw32', safeboot_available: true, app_ota_available: false, partition_layout: 'safeboot3', partition_layout_expected: 'safeboot3' } };

function gateway(state) {   // state.fail: true = device/info answers 503
  const api = (method, p) => {
    if (p === '/api/v2/device/info') return state.fail ? { __status: 503, error: 'low memory', retry_after: 1 } : DEV;
    if (p === '/api/v2/filesystem/hash-check') return { filesystem_check: { match: true, fw_hash: 'abc1234', fs_hash: 'abc1234' } };
    return {};
  };
  const asset = (p, q, s) => {
    if (p === '/update' && q.method === 'GET') { s.writeHead(200, { 'content-type': 'text/html' }); s.end(PAGE); return true; }
    return false;
  };
  return { api, asset };
}
const setKey = (k, v) => `try{localStorage.setItem('${k}','${v}')}catch(e){}`;
const shot = async (h, name) => { if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-' + name + '.png'); };

// WCAG contrast of an element's text against the colour really behind it (first opaque ancestor background, else the white canvas).
const CONTRAST = `(function(sel){
  function rgb(s){var m=s.match(/rgba?\\(([^)]+)\\)/);if(!m)return null;var p=m[1].split(',').map(Number);return {r:p[0],g:p[1],b:p[2],a:p.length>3?p[3]:1};}
  function lin(c){c/=255;return c<=0.03928?c/12.92:Math.pow((c+0.055)/1.055,2.4);}
  function L(c){return 0.2126*lin(c.r)+0.7152*lin(c.g)+0.0722*lin(c.b);}
  var e=document.querySelector(sel);if(!e)return null;
  var fg=rgb(getComputedStyle(e).color), bg={r:255,g:255,b:255}, n=e;
  while(n){var c=rgb(getComputedStyle(n).backgroundColor);if(c&&c.a>0.99){bg=c;break;}n=n.parentElement;}
  var a=L(fg),b=L(bg);return Math.round(((Math.max(a,b)+0.05)/(Math.min(a,b)+0.05))*100)/100;})`;

async function dark(h, key) {
  assert.ok(await h.until(`document.getElementById('unitInfo').textContent.indexOf('Unit ') === 0`, 30000), 'unit read ok');
  return h.evalJs(`document.documentElement.classList.contains('dark')`);
}

test('theme key: otgw-theme=dark and the older theme=dark both give the dark page', { skip, timeout: 90000 }, async () => {
  for (const k of ['otgw-theme', 'theme']) {
    const gw = gateway({ fail: false });
    const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width: 1280, beforeScript: setKey(k, 'dark') });
    try { assert.equal(await dark(h), true, k + '=dark gives html.dark'); } finally { await h.close(); }
  }
  const gw = gateway({ fail: false });
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width: 1280, beforeScript: setKey('otgw-theme', 'light') + setKey('theme', 'dark') });
  try { assert.equal(await dark(h), false, 'otgw-theme (the v2 key) wins over the older theme key'); } finally { await h.close(); }
});

for (const width of [320, 1280]) {
  test('dark theme at ' + width + ' px: page and boxes are readable (contrast >= 4.5:1), light theme unchanged', { skip, timeout: 90000 }, async () => {
    const state = { fail: true };
    const gw = gateway(state);
    const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width, beforeScript: setKey('theme', 'dark') });
    try {
      assert.ok(await h.until(`document.getElementById('unitInfo').textContent.indexOf('Could not read the unit') === 0`, 60000), 'failure message');
      const sels = { unitNote: '#unitInfo', warnNote: '#oneWarn .warn', summary: 'summary', body: 'body', ghCheck: '#ghCheck', unitRetry: '#unitRetry' };
      const got = {};
      for (const k of Object.keys(sels)) got[k] = await h.evalJs(`${CONTRAST}(${JSON.stringify(sels[k])})`);
      // every visible text link (a hidden or button-styled link such as 'Open web UI' is not a text link)
      got.links = await h.evalJs(`(function(){ var out = []; document.querySelectorAll('a[href]').forEach(function (a, i) {
        if (a.offsetParent === null || a.getAttribute('style')) return; a.setAttribute('data-c', i); out.push(${CONTRAST}('a[data-c="' + i + '"]')); }); return out; })()`);
      assert.ok(got.links.length > 0, 'the page has visible links');
      got.link = Math.min(...got.links); delete got.links; sels.link = 1;
      await shot(h, 'dark-' + width);
      for (const k of Object.keys(sels)) assert.ok(got[k] !== null && got[k] >= 4.5, k + ' contrast ' + got[k] + ' (' + JSON.stringify(got) + ')');
      const pageBg = await h.evalJs(`getComputedStyle(document.body).backgroundColor + '|' + getComputedStyle(document.documentElement).backgroundColor`);
      assert.doesNotMatch(pageBg, /rgb\(255, 255, 255\)/, 'the page itself is not white: ' + pageBg);
      assert.deepEqual(h.exceptions, []);
    } finally { await h.close(); }
  });
}

test('light theme: text stays readable (the dark rules do not leak)', { skip, timeout: 90000 }, async () => {
  const gw = gateway({ fail: false });
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width: 1280, beforeScript: setKey('otgw-theme', 'light') });
  try {
    assert.equal(await dark(h), false);
    const c = await h.evalJs(`${CONTRAST}('#unitInfo')`);
    assert.ok(c >= 7, 'light contrast ' + c);
    await shot(h, 'light-1280');
  } finally { await h.close(); }
});

test('failed read: warning style, live regions, Try again reads the unit again and clears the warning', { skip, timeout: 120000 }, async () => {
  const state = { fail: true };
  const gw = gateway(state);
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width: 320 });
  try {
    assert.ok(await h.until(`document.getElementById('unitInfo').textContent.indexOf('Could not read the unit') === 0`, 60000), 'failure message');
    const r = JSON.parse(await h.evalJs(`JSON.stringify({ cls: document.getElementById('unitInfo').className, role: document.getElementById('unitInfo').getAttribute('role'),
      alerts: document.querySelectorAll('#oneWarn [role=alert]').length, active: (document.activeElement || {}).id || document.activeElement.tagName,
      size: (function () { var b = document.getElementById('unitRetry'); var c = getComputedStyle(b); return [b.offsetWidth, b.offsetHeight, parseFloat(c.marginTop)]; })(),
      desc: (function () { var b = document.getElementById('unitRetry'); var d = document.getElementById(b.getAttribute('aria-describedby') || '-'); return d ? d.textContent : ''; })(),
      btn: !!document.getElementById('unitRetry') && document.getElementById('unitRetry').offsetParent !== null,
      text: document.getElementById('oneWarn').textContent })`));
    await shot(h, 'failed-320');
    assert.match(r.cls, /\bwarn\b/, '#unitInfo is a warning when the read failed: ' + r.cls);
    assert.equal(r.role, 'status', '#unitInfo is a live region');
    assert.equal(r.alerts, 0, 'one live region only: #unitInfo (status) announces the failure, the note is not a second alert');
    assert.ok(r.size[0] >= 24 && r.size[1] >= 24, 'Try again is at least 24x24 px (WCAG 2.2 target size): ' + r.size);
    assert.ok(r.size[2] > 0, 'Try again does not touch the text above it: margin-top ' + r.size[2]);
    assert.match(r.desc, /one-action update is off/, 'the button is described by the failure note');
    assert.notEqual(r.active, 'unitRetry', 'the first load does not steal the focus');
    assert.equal(r.btn, true, 'a Try again button is shown');
    assert.doesNotMatch(r.text, /Reload this page/, 'no instruction to reload by hand: ' + r.text);
    // Try again while the unit still fails: the button is replaced, the focus must land on the new one (not on <body>)
    await h.evalJs(`document.getElementById('unitRetry').focus(); document.getElementById('unitRetry').click()`);
    assert.ok(await h.until(`document.activeElement && document.activeElement.id === 'unitRetry' && document.getElementById('unitInfo').textContent.indexOf('Could not') === 0`, 60000),
      'focus on the new Try again after a failed retry, active: ' + (await h.evalJs(`document.activeElement.id || document.activeElement.tagName`)));
    state.fail = false;   // the unit has recovered
    await h.evalJs(`document.getElementById('unitRetry').click()`);
    assert.ok(await h.until(`document.getElementById('unitInfo').textContent.indexOf('Unit bench') === 0`, 30000), 'the unit line after Try again');
    const after = JSON.parse(await h.evalJs(`JSON.stringify({ cls: document.getElementById('unitInfo').className, btn: !!document.getElementById('unitRetry') })`));
    assert.equal(await h.evalJs(`document.activeElement.id`), 'unitInfo', 'after a successful retry the focus moves to the unit line, not to <body>');
    assert.doesNotMatch(after.cls, /\bwarn\b/, 'the warning is cleared');
    assert.equal(after.btn, false, 'the button is gone');
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});
