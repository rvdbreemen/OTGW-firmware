// TASK-3320: the /update page in a real Chrome against a fake gateway whose device/info answers 503.
// The real update.html runs. The logic of the retry itself is covered by update-snapshot-retry-3320;
// this file covers the page wiring: the intake (GitHub box and file picker) stays visible when the
// unit cannot be read, the message names the cause, and one 503 followed by a 200 ends with the
// normal 'Unit ... runs ...' line. OTGW_SHOT=<prefix> also writes screenshots (synthetic data).
// Run: node --test tests/webui/update-preflight-page-3320.test.mjs   (one Chrome; each test closes it)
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

// failFirst: how many device/info answers are 503 before the 200 (Infinity = always).
function gateway(failFirst) {
  const seen = { info: 0 };
  const api = (method, p) => {
    if (p === '/api/v2/device/info') {
      seen.info++;
      // the harness answers /api/ itself: __status makes the request fail with that status and the object is the body
      return seen.info <= failFirst ? { __status: 503, error: 'low memory', retry_after: 1 } : DEV;
    }
    if (p === '/api/v2/filesystem/hash-check') return { filesystem_check: { match: true, fw_hash: 'abc1234', fs_hash: 'abc1234' } };
    return {};
  };
  const asset = (p, q, s) => {
    if (p === '/update' && q.method === 'GET') { s.writeHead(200, { 'content-type': 'text/html' }); s.end(PAGE); return true; }
    return false;
  };
  return { api, asset, seen };
}

const shot = async (h, name) => { if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-' + name + '.png'); };

for (const width of [320, 1280]) {
  test('unit always busy at ' + width + ' px: intake stays visible, the message names the cause, Update stays off', { skip, timeout: 90000 }, async () => {
    const gw = gateway(Infinity);
    const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width });
    try {
      assert.ok(await h.until(`document.getElementById('unitInfo').textContent.indexOf('Could not read the unit') === 0`, 60000),
        'the not-ok message: ' + (await h.evalJs(`document.getElementById('unitInfo').textContent`)));
      const r = JSON.parse(await h.evalJs(`JSON.stringify({ info: document.getElementById('unitInfo').textContent,
        intake: document.getElementById('oneIntake').offsetParent !== null, gh: document.getElementById('ghBox').offsetParent !== null,
        picker: document.getElementById('oneFiles').offsetParent !== null || document.getElementById('dropZone').offsetParent !== null,
        warn: document.getElementById('oneWarn').textContent, start: document.getElementById('oneStart').disabled })`));
      assert.match(r.info, /busy \(HTTP 503/); assert.match(r.info, /Tried 3 times/);
      assert.equal(r.intake, true, 'oneIntake visible'); assert.equal(r.gh, true, 'GitHub box visible'); assert.equal(r.picker, true, 'file picker visible');
      assert.match(r.warn, /one-action update is off/); assert.equal(r.start, true, 'Update stays off');
      assert.equal(gw.seen.info, 3, 'three reads');
      assert.equal((await h.exceptions).length, 0);
      await shot(h, 'update-busy-' + width);
    } finally { await h.close(); }
  });
}

test('one 503 then a 200: the normal unit line and no warning', { skip, timeout: 90000 }, async () => {
  const gw = gateway(1);
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width: 1280 });
  try {
    assert.ok(await h.until(`/runs 2\\.0\\.0-beta\\.566/.test(document.getElementById('unitInfo').textContent)`, 60000),
      'the unit line: ' + (await h.evalJs(`document.getElementById('unitInfo').textContent`)));
    assert.equal(await h.evalJs(`document.getElementById('oneWarn').textContent.indexOf('one-action update is off')`), -1);
    assert.equal(gw.seen.info, 2);
    await shot(h, 'update-recovered-1280');
  } finally { await h.close(); }
});
