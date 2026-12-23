// TASK-3631: /update warns, before the jump into safe mode (the safeboot updater), that safe mode does not come up
// over Ethernet. Tester report 2026-12-21 (fw 642): after "Restart into the firmware updater" on an OTGW32 on
// Ethernet the unit was not found at its address. The safeboot app has no Ethernet driver
// (safeboot/platformio.ini lib_deps: Update, WebServer, Preferences): it joins the stored WiFi
// (safeboot/src/main.cpp:197-201, 30 s wait) or opens the AP '<hostname>-safeboot' (main.cpp:204-209).
// Decision (coordinator 2026-12-21, option B for 2.0.0): text before the jump: safe mode works over WiFi or the AP
// <hostname>-safeboot after 30 s, not over Ethernet.
//
// Runs the REAL first <script id='updLogic'> of update.html (U.safebootNetNote) and pins that the page script shows
// that text both in the one-action notes and in the manual "Restart into the firmware updater" box and its confirm.
// Old-vs-fix: OTGW_UPDATE_HTML points at another copy; the parent commit's page fails every test here.
// The last two tests run the real page in Chrome against a fake gateway (synthetic data); OTGW_SHOT=<prefix> writes
// screenshots of the Ethernet and the WiFi case.
// Run: node --test tests/webui/update-safeboot-ethernet-3631.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html');
const page = fs.readFileSync(PAGE, 'utf8').replace(/\r\n/g, '\n');
const open = "<script id='updLogic'>";
const LOGIC = page.slice(page.indexOf(open) + open.length, page.indexOf('</script>', page.indexOf(open)));
const U = new Function(LOGIC + '\nreturn OTGWUpd;')();
const PAGE_JS = page.slice(page.indexOf('</script>', page.indexOf(open)));

test('logic exposes safebootNetNote', () => {
  assert.equal(typeof U.safebootNetNote, 'function');
});

test('Ethernet unit: the note names WiFi, the AP <hostname>-safeboot, 30 s and not over Ethernet', () => {
  const t = U.safebootNetNote({ ok: true, net: 'Ethernet', host: 'otgw-test' });
  assert.match(t, /WiFi/);
  assert.match(t, /"otgw-test-safeboot"/);
  assert.match(t, /30 s/);
  assert.match(t, /not over Ethernet/);
});

test('TASK-3726: the note says what a unit without stored WiFi needs to finish, only on Ethernet', () => {
  const t = U.safebootNetNote({ ok: true, net: 'Ethernet', host: 'x' });
  assert.match(t, /No WiFi saved on this unit\?/);
  assert.match(t, /laptop or phone with WiFi that has these files/);
  assert.match(t, /open this page again and choose the same files/);
  assert.match(t, /USB with flash_otgw/);
  assert.doesNotMatch(U.safebootNetNote({ ok: true, net: 'WiFi', host: 'x' }), /No WiFi saved/);
});

test('Ethernet unit without a reported hostname falls back to OTGW2', () => {
  assert.match(U.safebootNetNote({ ok: true, net: 'Ethernet', host: '' }), /"OTGW2-safeboot"/);
});

test('WiFi unit and an unread snapshot: no note', () => {
  assert.equal(U.safebootNetNote({ ok: true, net: 'WiFi', host: 'x' }), '');
  assert.equal(U.safebootNetNote({ ok: false }), '');
  assert.equal(U.safebootNetNote(null), '');
});

test('one-action notes use the note on an Ethernet unit', () => {
  assert.match(PAGE_JS, /note\(U\.safebootNetNote\(s\), 'warn'\)/);
});

test('manual box shows the note and puts it in the confirm before POST safeboot', () => {
  const i = PAGE_JS.indexOf('function applyManual(info)');
  assert.ok(i > 0, 'applyManual missing');
  const body = PAGE_JS.slice(i, PAGE_JS.indexOf("fetch('safeboot'", i));
  assert.match(body, /U\.safebootNetNote\(info\)/, 'note not computed before the jump');
  assert.match(body, /confirm\([^;]*netNote/, 'confirm text does not carry the note');
});

// ---- the real page in Chrome, synthetic unit
const skip = CHROME ? false : 'no Chrome found';
const PAGE_BYTES = fs.readFileSync(PAGE);
const dev = (net) => ({ device: { fwversion: '2.0.0-beta.693+abc1234', hostname: 'bench', ipaddress: '127.0.0.1', networkmode: net,
  board: 'esp32-combo', hardware_type: 'otgw32', safeboot_available: true, app_ota_available: false,
  partition_layout: 'safeboot3', partition_layout_expected: 'safeboot3' } });
function gateway(net) {
  const api = (method, p) => {
    if (p === '/api/v2/device/info') return dev(net);
    if (p === '/api/v2/filesystem/hash-check') return { filesystem_check: { match: true, fw_hash: 'abc1234', fs_hash: 'abc1234' } };
    return {};
  };
  const asset = (p, q, s) => {
    if (p === '/update' && q.method === 'GET') { s.writeHead(200, { 'content-type': 'text/html' }); s.end(PAGE_BYTES); return true; }
    return false;
  };
  return { api, asset };
}
const shot = async (h, name) => { if (process.env.OTGW_SHOT) await h.shot(process.env.OTGW_SHOT + '-' + name + '.png'); };
const COUNT = `(function(){ var t = document.body.innerText, n = 0, i = -1; while ((i = t.indexOf('not over Ethernet', i + 1)) >= 0) n++;
  var box = document.getElementById('manual');   // applyManual() replaces #fwForm by its box inside this details
  return JSON.stringify({ n: n, ap: t.indexOf('"bench-safeboot"') >= 0, btn: t.indexOf('Restart into the firmware updater') >= 0,
    manual: !!(box && box.innerText.indexOf('not over Ethernet') >= 0) }); })()`;

for (const net of ['Ethernet', 'WiFi']) {
  test('page in Chrome, unit on ' + net, { skip, timeout: 90000 }, async () => {
    const gw = gateway(net);
    const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update', width: 1280 });
    try {
      assert.ok(await h.until(`/runs 2\\.0\\.0-beta\\.693/.test(document.getElementById('unitInfo').textContent)`, 60000),
        'unit line: ' + (await h.evalJs(`document.getElementById('unitInfo').textContent`)));
      await h.evalJs(`(function(){ document.getElementById('manual').open = true; return 1; })()`);   // Advanced: the manual forms
      const r = JSON.parse(await h.evalJs(COUNT));
      assert.equal(r.btn, true, 'manual safe-mode button shown');
      if (net === 'Ethernet') {
        assert.ok(r.n >= 2, 'note in the one-action notes and in the manual box: ' + JSON.stringify(r));
        assert.equal(r.ap, true, JSON.stringify(r)); assert.equal(r.manual, true, JSON.stringify(r));
      } else {
        assert.equal(r.n, 0, JSON.stringify(r)); assert.equal(r.ap, false);
      }
      assert.equal((await h.exceptions).length, 0);
      await shot(h, 'update-safeboot-' + net.toLowerCase() + '-top');
      await h.evalJs(`(function(){ var b = Array.prototype.filter.call(document.querySelectorAll('button'), function (x) { return x.textContent === 'Restart into the firmware updater'; })[0]; if (b) b.scrollIntoView({ block: 'center' }); return 1; })()`);
      await shot(h, 'update-safeboot-' + net.toLowerCase() + '-manual');
      // TASK-3726: the stored-WiFi sentence, on the page and in the confirm dialog (confirm answers no: nothing is posted)
      const s = JSON.parse(await h.evalJs(`(function(){ var said = ''; window.confirm = function (m) { said = m; return false; };
        var b = Array.prototype.filter.call(document.querySelectorAll('button'), function (x) { return x.textContent === 'Restart into the firmware updater'; })[0];
        b.click();
        return JSON.stringify({ page: document.getElementById('manual').innerText.indexOf('No WiFi saved on this unit?') >= 0,
          confirm: said.indexOf('No WiFi saved on this unit?') >= 0, asked: said.length > 0 }); })()`));
      assert.equal(s.asked, true, 'confirm dialog asked');
      assert.equal(s.page, net === 'Ethernet', 'sentence in the page warning: ' + JSON.stringify(s));
      assert.equal(s.confirm, net === 'Ethernet', 'sentence in the confirm dialog: ' + JSON.stringify(s));
    } finally { await h.close(); }
  });
}
