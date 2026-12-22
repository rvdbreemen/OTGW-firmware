// TASK-3607 AC1: the SAT header at phone and desktop width. The Enabled switch stays beside the title (never on a line
// of its own under it) and the status pill never breaks over two lines, in all five languages and with every pill and
// switch text the page can show. OTGW_DATA_DIR=<dir> serves an older data dir (old-vs-fix runs).
// Run: node --test tests/webui/sat-head-phone-3607.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME, DATA, sleep } from './lib/page-harness.mjs';
import { i18nEn } from './lib/i18n-en.mjs';

const skip = !CHROME && 'no Chrome';
const PACKS = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'i18n');
const STATUS = { enabled: true, active: true, control_mode: 1, room_temp: 20.9, target_temp: 21.0, final_setpoint: 32.0, flame: false, boiler_status: 'idle' };
const PILL = ['off', 'sat_pill_stopped', 'sat_pill_paused', 'sat_pill_waiting', 'heating', 'idle'];
const LABEL = ['enabled', 'disabled', 'sat_enable_takeover'];

const api = (m, p) => {
  if (p.endsWith('/v2/sat/status')) return STATUS;
  if (p.endsWith('/v2/health')) return { health: { otcommandinterface: 'PIC', otgwconnected: true, wifirssi: -60 } };
  if (p.endsWith('/v2/device/info')) return { device: { hostname: 'otgw', otdirectavailable: false, otcommandinterface: 'PIC', fwversion: '2.0.0-beta.720+synthetic' } };
  return {};
};
const asset = (p, q, s) => {
  const m = p.match(/^\/i18n\/([a-z]+)\.json$/);
  if (!m || !fs.existsSync(path.join(PACKS, m[1] + '.json'))) return false;
  s.writeHead(200, { 'content-type': 'application/json' }); s.end(fs.readFileSync(path.join(PACKS, m[1] + '.json'))); return true;
};
// Italian is a remote pack (GitHub Pages): that one URL is answered with the file of the tree.
const REMOTE_IT = `;(function(){var real=window.fetch,pack=${JSON.stringify(fs.readFileSync(path.join(PACKS, 'it.json'), 'utf8'))};window.fetch=function(u,i){var s=String(u&&u.url||u);if(/github\\.io\\/.*it\\.json/.test(s))return Promise.resolve(new Response(pack,{status:200}));if(/github\\.io/.test(s))return Promise.resolve(new Response('{}',{status:200}));return real(u,i);};})();`;

// every pill and switch text of the language, written into the header one combination at a time
const MEASURE = (pills, labels) => `(function(){
  var head = document.querySelector('#page-sat .sat-head'), title = head.querySelector('.sat-title'), pill = document.getElementById('satPill'),
      sw = head.querySelector('.sat-switch'), lbl = document.getElementById('satEnableLbl'), bad = [];
  ${JSON.stringify(pills)}.forEach(function (pt) { ${JSON.stringify(labels)}.forEach(function (lt) {
    pill.textContent = pt; lbl.textContent = lt;
    var t = title.getBoundingClientRect(), s = sw.getBoundingClientRect(), p = pill.getBoundingClientRect(), h = head.getBoundingClientRect(), why = [];
    if (s.top >= t.bottom - 1 || s.left < t.right - 1) why.push('switch not beside the title');
    if (p.height > 26) why.push('pill breaks (' + Math.round(p.height) + ' px)');
    if (p.right > s.left + 1 && p.top < s.bottom && p.bottom > s.top) why.push('pill under the switch');
    if (s.right > h.right + 1 || document.documentElement.scrollWidth > window.innerWidth + 1) why.push('overflow');
    if (why.length) bad.push(pt + ' / ' + lt + ': ' + why.join(', '));
  }); });
  return JSON.stringify(bad);
})()`;

async function dictionary(h, lang) {
  if (lang !== 'en') return JSON.parse(fs.readFileSync(path.join(PACKS, lang + '.json'), 'utf8')).tools;
  return i18nEn(fs.readFileSync(path.join(DATA, 'v2.js'), 'utf8')).EN.tools;
}

for (const lang of ['en', 'nl', 'de', 'el', 'it']) {
  for (const width of [360, 375, 1280]) {
    test(`${lang} ${width}px: switch beside the title, pill on one line`, { skip, timeout: 90000 }, async () => {
      const h = await startPage({ api, asset, width, height: 900,
        beforeScript: `try{localStorage.setItem('otgw.lang','${lang}')}catch(e){}` + (lang === 'it' ? REMOTE_IT : '') });
      try {
        const tools = await dictionary(h, lang);
        assert.ok(await h.until(`!!document.querySelector('.connsum')`, 40000), 'v2.js started');
        assert.ok(await h.until(`document.getElementById('satEnableLbl') && document.querySelector('.seg[data-page="sat"]') && ${lang === 'en' ? 'true' : `!/^Settings$/.test(document.querySelector('.seg[data-page="settings"]').textContent.trim())`}`, 30000), 'language applied');
        await h.evalJs(`document.querySelector('.seg[data-page="sat"]').click()`);
        await sleep(900);
        await h.evalJs(`(function(){ var x = document.getElementById('satOnbBack'); if (x) x.remove(); })()`);
        const pills = PILL.map((k) => tools[k]), labels = LABEL.map((k) => tools[k]);
        assert.ok(pills.every(Boolean) && labels.every(Boolean), 'all header texts found in the pack');
        assert.deepEqual(JSON.parse(await h.evalJs(MEASURE(pills, labels))), []);
        assert.deepEqual(h.exceptions, []);
      } finally { await h.close(); }
    });
  }
}
