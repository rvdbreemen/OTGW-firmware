// TASK-3840: File Explorer asks before it clears Wi-Fi, restarts or deletes a file. Cancel sends nothing and the button works again;
// OK sends exactly one request. Drives the REAL FSexplorer.html in headless Chrome against a fake device (invented data).
// Red on the old page: it sent the request at once, without a question.
//
// Run: node --test tests/webui/confirm-before-loss-3840.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const DATA = process.env.OTGW_DATA_DIR || path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'src', 'OTGW-firmware', 'data');
// The English text of v2.js, so the two pages cannot drift apart.
const V2 = fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8');
const en = (key) => { const m = [...V2.matchAll(new RegExp(`^\\s*"${key}": ("(?:[^"\\\\]|\\\\.)*")`, 'gm'))]; assert.equal(m.length, 1, key + ' in v2.js'); return JSON.parse(m[0][1]); };
const NAME = 'notes #1.txt';

async function open() {
  const sent = [];
  const api = (method, p, search) => {
    if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', fwversion: '2.0.0-beta.900+abc1234', restart_needs_power_cut: false } };
    if (p.endsWith('/listfiles')) {
      if (/delete=/.test(search)) { sent.push('delete ' + decodeURIComponent(/delete=([^&]*)/.exec(search)[1])); return { ok: true }; }
      return [{ name: NAME, size: 120, type: 'file' }, { name: 'v2.html.gz', size: 900, type: 'file' }, { usedBytes: 1020, totalBytes: 786432, freeBytes: 785412 }];
    }
    return undefined;
  };
  // Restart and Wi-Fi reset are plain form posts: 204 keeps the page open, so the second click is on the same page.
  const asset = (p, q, s) => { if (!/^\/(ReBoot|ResetWireless)$/.test(p)) return false; sent.push(p); s.writeHead(204); s.end(); return true; };
  const beforeScript = `window.__q = []; window.__yes = false; window.confirm = (m) => { window.__q.push(String(m)); return window.__yes; }; window.alert = (m) => { window.__q.push('ALERT ' + m); };`;
  return { h: await startPage({ api, asset, beforeScript, page: '/FSexplorer.html' }), sent };
}

for (const c of [
  { what: 'ReBoot', sel: `.fs-action-card input[value="ReBoot"]`, text: () => en('sys_reboot_confirm'), sends: '/ReBoot' },
  { what: 'Reset Wireless', sel: `.fs-action-card input[value="Reset Wireless"]`, text: () => en('sys_wifi_confirm'), sends: '/ResetWireless' },
  { what: 'Delete', sel: `.delete-link`, text: () => en('fs_delete_confirm').replace('{{name}}', NAME), sends: 'delete ' + NAME },
]) {
  test(`${c.what} asks first; Cancel sends nothing, OK sends one request`, { skip, timeout: 90000 }, async () => {
    const { h, sent } = await open();
    const click = async () => { await h.evalJs(`document.querySelector(${JSON.stringify(c.sel)}).click()`); await sleep(1500); };
    try {
      assert.ok(await h.until(`document.querySelectorAll('.delete-link').length > 0`, 20000), 'the file list');
      assert.equal(await h.evalJs(`document.querySelectorAll('.delete-link').length`), 1, 'a protected file has no Delete');
      await click();
      assert.deepEqual(await h.evalJs('window.__q'), [c.text()]); assert.deepEqual(sent, [], 'Cancel');
      await h.evalJs('window.__yes = true'); await click();
      assert.deepEqual(await h.evalJs('window.__q'), [c.text(), c.text()], 'the button works again'); assert.deepEqual(sent, [c.sends], 'OK');
    } finally { await h.close(); }
  });
}
