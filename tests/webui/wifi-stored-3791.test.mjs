// TASK-3791 criterion 4: Advanced > Debug has one line that says whether a WiFi network is stored, in every language, and no
// line with older firmware that lacks the field. The line names no network. Real page in headless Chrome, fake gateway.
// OTGW_DATA_DIR at an older copy of data/ shows it red. Run: node --test tests/webui/wifi-stored-3791.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage, CHROME } from './lib/page-harness.mjs';
import { packAsset } from './lib/sat-rail-fixture.mjs';

const PACKS = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'i18n');
// The Italian pack is not on the gateway: the page fetches it from outside. This serves the copy in the repository.
const REMOTE_IT = `;(function(){var real=window.fetch,pack=${JSON.stringify(fs.readFileSync(path.join(PACKS, 'it.json'), 'utf8'))};window.fetch=function(u,i){var s=String(u&&u.url||u);if(/github\\.io\\/.*it\\.json/.test(s))return Promise.resolve(new Response(pack,{status:200}));if(/github\\.io/.test(s))return Promise.resolve(new Response('{}',{status:200}));return real(u,i);};})();`;
const LINE = { en: ['Wi-Fi network stored', 'Yes', 'No'], nl: ['Wi-Fi-netwerk opgeslagen', 'Ja', 'Nee'], de: ['WLAN-Netz gespeichert', 'Ja', 'Nein'],
  el: ['Αποθηκευμένο δίκτυο Wi-Fi', 'Ναι', 'Όχι'], it: ['Rete Wi-Fi memorizzata', 'Sì', 'No'] };

async function rows(lang, stored) {
  const h = await startPage({ asset: packAsset, beforeScript: `localStorage.setItem('otgw.lang', '${lang}');` + (lang === 'it' ? REMOTE_IT : ''), api: (m, p) => {
    if (!p.endsWith('/v2/device/info')) return undefined;
    const d = { hostname: 'otgw-test', ipaddress: '192.0.2.10', ssid: 'Wired', wifiquality_text: 'Wired', fwversion: '2.0.0' };
    if (stored !== undefined) d.wifi_stored = stored;
    return { device: d };
  } });
  try {
    assert.ok(await h.until('window.OTGWv2', 40000), 'page');
    await h.evalJs(`document.querySelector('button.seg[data-page="advanced"]').click(); document.querySelector('.subtab[data-adv="debug"]').click(); 1`);
    assert.ok(await h.until(`/otgw-test/.test(document.getElementById('dbgGroups').textContent)`, 40000), 'the debug groups');
    // TASK-4024: the pack can come in after the answer; the page sets lang in the same step as it draws the rows again.
    assert.ok(await h.until(`document.documentElement.lang === '${lang}'`, 40000), 'the language pack');
    const r = await h.evalJs(`Array.from(document.querySelectorAll('#dbgGroups .devinfo-group')).map(function (g) { return Array.from(g.children).map(function (c) { return c.innerText || c.textContent; }).join('\\n'); })`);
    if (process.env.OTGW_SHOT) { await h.evalJs(`document.getElementById('dbgGroups').scrollIntoView(); 1`); await h.shot(process.env.OTGW_SHOT + '/' + lang + '-' + stored + '.png'); }
    assert.deepEqual(h.exceptions, []);
    return r;
  } finally { await h.close(); }
}
for (const [lang, [label, yes, no]] of Object.entries(LINE)) test('the line in ' + lang, { skip: !CHROME && 'no Chrome' }, async () => {
  for (const [stored, word] of lang === 'en' ? [[true, yes], [false, no]] : [[true, yes]]) {
    const hits = (await rows(lang, stored)).filter((g) => g.includes(label));
    assert.equal(hits.length, 1, 'one group has the line');
    assert.match(hits[0].replace(/\s+/g, ' '), new RegExp(label + ':? ' + word + '( |$)'));
  }
});
test('no line with older firmware, and never the bare key', { skip: !CHROME && 'no Chrome' }, async () => {
  assert.doesNotMatch((await rows('en', undefined)).join('\n'), /network stored|wifi_stored/i);
  assert.doesNotMatch((await rows('en', true)).join('\n'), /wifi_stored/);
});
