// TASK-3840: one tap on the flash arrow opens one question with the file, the version on the PIC and the version of the file.
// Cancel sends nothing, OK sends exactly one upgrade request. Drives the REAL v2.html/v2.js in headless Chrome against a fake
// device with invented data; no PIC is involved, the request is answered here.
// Red on the old page: the first tap only armed the button for 3 seconds and showed no question.
//
// OTGW_TEXT_OUT=<file> writes the literal question of every language to that file.
//
// Run: node --test tests/webui/pic-flash-confirm-3840.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, sleep } from './lib/page-harness.mjs';

const skip = !CHROME && 'no Chrome';
const I18N = process.env.OTGW_I18N_DIR || path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'i18n');
const NAME = 'gateway #1.hex';
const text = (current, version) => `Flash ${NAME} onto the PIC?\n\nOn the PIC now: ${current}\nIn this file: ${version}\n\n` +
  'A bad flash can brick the PIC. Keep the power on until it is finished.';

// Italian is not on the gateway: the page fetches it from GitHub Pages (I18N_REMOTE). Here that address gives the pack of this repository, nothing leaves the computer.
const PAGES = `(() => { const f = window.fetch.bind(window); window.fetch = (u, o) => { const s = String(u && u.url || u); if (!/^https:\\/\\/rvdbreemen\\.github\\.io\\//.test(s)) return f(u, o); const m = /\\/([a-z]{2})\\.json$/.exec(s); return m ? f('/i18n/' + m[1] + '.json') : Promise.reject(new TypeError('no network in this test')); }; })();`;
const pack = (lang) => JSON.parse(fs.readFileSync(path.join(I18N, lang + '.json'), 'utf8'));

async function open(pic, version, lang = 'en') {
  const sent = [];
  const api = (method, p) => {
    if (p.endsWith('/v2/device/info')) return { device: { fwversion: '2.0.0-beta.1', otcommandinterface: 'PIC', picavailable: true, picdeviceid: '16F1847', ...pic } };
    if (p.endsWith('/v2/firmware/files')) return [{ name: NAME, version, size: 14336 }];
    if (p.endsWith('/v2/pic/update-check')) return { pic_update: { status: 'ready', current: '6.5', latest: '6.5', update_available: false } };
    return undefined;
  };
  const asset = (p, q, s) => {
    const m = /^\/i18n\/([a-z]{2})\.json$/.exec(p);
    if (m && fs.existsSync(path.join(I18N, m[1] + '.json'))) { s.writeHead(200, { 'content-type': 'application/json' }); s.end(JSON.stringify(pack(m[1]))); return true; }
    if (p !== '/pic') return false; sent.push(q.url); s.writeHead(200); s.end('ok'); return true;
  };
  const beforeScript = PAGES + `try { localStorage.setItem('otgw.lang', '${lang}'); } catch (e) {} window.__q = []; window.__yes = false; window.confirm = (m) => { window.__q.push(String(m)); return window.__yes; };`;
  const h = await startPage({ api, asset, beforeScript });
  try {
    await h.evalJs(`document.querySelector('.seg[data-page="advanced"]').click()`);
    assert.ok(await h.until(`document.querySelectorAll('#picFiles .picrow:not(.head) .picbtn').length === 3`, 20000), 'the file row');
    if (lang !== 'en') {
      const title = pack(lang).adv.pic_flash_title.replace('{{name}}', NAME);
      assert.ok(await h.until(`(document.querySelectorAll('#picFiles .picrow:not(.head) .picbtn')[1] || {}).title === ${JSON.stringify(title)}`, 20000), 'the page in ' + lang);
    }
  } catch (e) { await h.close(); throw e; }
  const tap = async () => { await h.evalJs(`document.querySelectorAll('#picFiles .picrow:not(.head) .picbtn')[1].click()`); await sleep(800); };
  const look = () => h.evalJs(`(function () { var b = document.querySelectorAll('#picFiles .picrow:not(.head) .picbtn')[1]; return [b.textContent, b.className, b.title]; })()`);
  return { h, sent, tap, look };
}

test('Cancel sends nothing, OK sends one upgrade request', { skip, timeout: 90000 }, async () => {
  const { h, sent, tap, look } = await open({ picfwtype: 'gateway', picfwversion: '6.5' }, '6.6');
  try {
    const before = await look();
    await tap();
    assert.deepEqual(await h.evalJs('window.__q'), [text('gateway 6.5', '6.6')]);
    assert.deepEqual(sent, [], 'Cancel'); assert.deepEqual(await look(), before, 'the arrow keeps its look');
    await h.evalJs('window.__yes = true'); await tap();
    assert.equal(await h.evalJs('window.__q.length'), 2, 'the button works again');
    assert.deepEqual(sent, ['/pic?action=upgrade&name=' + encodeURIComponent(NAME)], 'OK');
    await tap();
    assert.equal(await h.evalJs('window.__q.length'), 2, 'no question while a flash runs'); assert.equal(sent.length, 1);
    assert.deepEqual(h.exceptions, []);
  } finally { await h.close(); }
});

for (const c of [
  { what: 'no PIC values and no file version', pic: {}, version: '', want: ['unknown', 'unknown'] },
  { what: 'the start values of the firmware', pic: { picfwtype: 'no pic found', picfwversion: 'no pic found' }, version: '?', want: ['unknown', 'unknown'] },
  { what: 'only the type is known', pic: { picfwtype: 'gateway', picfwversion: '?' }, version: 'v6.6', want: ['gateway', '6.6'] },
  { what: 'only the version is known', pic: { picfwtype: 'unknown', picfwversion: '6.5' }, version: '6.6', want: ['6.5', '6.6'] },
]) {
  test(`a missing value reads "unknown": ${c.what}`, { skip, timeout: 90000 }, async () => {
    const { h, sent, tap } = await open(c.pic, c.version);
    try { await tap(); assert.deepEqual(await h.evalJs('window.__q'), [text(...c.want)]); assert.deepEqual(sent, []); } finally { await h.close(); }
  });
}

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  test(`${lang}: the question on the page, with a known PIC and with a PIC that was not read yet`, { skip, timeout: 120000 }, async () => {
    const adv = lang === 'en' ? null : pack(lang).adv, unknown = lang === 'en' ? 'unknown' : pack(lang).core.fs_unknown;
    if (adv) assert.ok(!('pic_flash_confirm_title' in adv), 'the old tooltip text is gone');
    // The page makes a straight apostrophe of a pack from the internet a curly one.
    const curl = (x) => x.replace(/'/g, '\u2019');
    const want = (cur, ver) => adv ? (adv.pic_flash_confirm || 'no text in the pack').replace('{{name}}', NAME).replace('{{current}}', cur).replace('{{version}}', ver) : text(cur, ver);
    for (const c of [
      { pic: { picfwtype: 'gateway', picfwversion: '6.5' }, want: want('gateway 6.5', '6.6') },
      { pic: { picfwtype: 'no pic found', picfwversion: 'no pic found' }, want: want(unknown, '6.6') },
    ]) {
      const { h, sent, tap } = await open(c.pic, '6.6', lang);
      try {
        await tap(); const q = await h.evalJs('window.__q');
        assert.equal(q.length, 1, 'one question');
        if (process.env.OTGW_TEXT_OUT) fs.appendFileSync(process.env.OTGW_TEXT_OUT, `== ${lang}, PIC reports "${c.pic.picfwversion}"\n${q[0]}\n\n`);
        assert.equal(curl(q[0]), curl(c.want)); assert.equal(q[0].split('\n').length, 6, 'the lines of the question');
        assert.ok(!/\{\{|undefined|no pic found/.test(q[0]), q[0]); assert.deepEqual(sent, []);
      } finally { await h.close(); }
    }
  });
}
