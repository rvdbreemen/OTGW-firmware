// TASK-3241 AC4 + AC7 (C1): the "Update from GitHub" check of /update, opened from a plain-http page on a LAN IP (not localhost,
// the shape of a real gateway page), against the REAL GitHub Pages site. It runs the real update.html in a real Chrome and reads
// the requests from the browser's own network log.
//
// What this proves for Chrome: the check is two plain cross-origin GETs (channels.json, one manifest.json), no preflight, no
// credentials, no referrer, both answered 200 with Access-Control-Allow-Origin: *, and the page shows a release it can offer.
// What it does NOT prove: Firefox or Safari, the response headers of a real gateway (the page here is served by a fake one),
// and the install path. It needs internet, so it is skipped unless OTGW_REAL_PAGES=1.
//
// Run: OTGW_REAL_PAGES=1 node --test tests/webui/update-github-real-pages-3241.test.mjs   (one Chrome; closed in finally)
// Optional: OTGW_LAN_IP=<address> to choose the interface, OTGW_SMOKE_OUT=<dir> to keep the evidence as JSON.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { startPage } from './lib/page-harness.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PAGE = fs.readFileSync(process.env.OTGW_UPDATE_HTML || path.join(HERE, '..', '..', 'src', 'OTGW-firmware', 'webui', 'update.html'));
const PAGES_HOST = 'rvdbreemen.github.io';

function lanIp() {
  if (process.env.OTGW_LAN_IP) return process.env.OTGW_LAN_IP;
  for (const list of Object.values(os.networkInterfaces())) {
    for (const i of list || []) if (i.family === 'IPv4' && !i.internal && /^(192\.168\.|10\.)/.test(i.address)) return i.address;
  }
  return null;
}
const IP = lanIp();
const skip = process.env.OTGW_REAL_PAGES !== '1' ? 'set OTGW_REAL_PAGES=1 (needs internet)' : (IP ? false : 'no private LAN address found');

// a fake gateway that reports a beta build older than any release on Pages but new enough to skip the USB rule (beta.522), and records every request the page makes to it
function gateway(seen) {
  const dev = { device: { fwversion: '2.0.0-beta.540+aaaaaaa', hostname: 'smoke', ipaddress: IP, networkmode: 'WiFi', board: 'x', hardware_type: 'otgw32',
    safeboot_available: true, app_ota_available: false, partition_layout: 'safeboot3' } };
  const api = (method, p) => {
    seen.push(method + ' ' + p);
    if (p === '/api/v2/device/info') return dev;
    if (p === '/api/v2/filesystem/hash-check') return { filesystem_check: { match: true, fw_hash: 'aaaaaaa', fs_hash: 'aaaaaaa' } };
    return {};
  };
  const asset = (p, q, s) => {
    if (p === '/update' && q.method === 'GET') { s.writeHead(200, { 'content-type': 'text/html' }); s.end(PAGE); return true; }
    if (['/settings.ini', '/safeboot', '/update', '/info'].includes(p)) { seen.push(q.method + ' ' + p); s.writeHead(500, { 'content-type': 'text/plain' }); s.end('stop here (test)'); return true; }
    return false;
  };
  return { api, asset };
}

test('C1 real Pages: from a plain-http LAN-IP page the check is two simple cross-origin GETs and offers a release', { skip, timeout: 120000 }, async () => {
  const seen = [], gw = gateway(seen);
  const h = await startPage({ api: gw.api, asset: gw.asset, page: '/update#github', width: 900, host: IP });
  try {
    const where = await h.evalJs(`location.protocol + '//' + location.host`);
    assert.equal(where, 'http://' + IP + ':' + h.PORT, 'the page is served from the LAN address');
    assert.ok(!/^(localhost|127\.)/.test(await h.evalJs(`location.hostname`)), 'not a localhost page');
    assert.equal(await h.evalJs(`window.isSecureContext`), false, 'a plain-http LAN page is not a secure context, like a gateway page');

    const ok = await h.until(`document.getElementById('ghInstall').offsetParent !== null`, 60000);
    const result = await h.evalJs(`document.getElementById('ghResult').textContent`);
    const err = await h.evalJs(`document.getElementById('ghErr').textContent`);
    assert.ok(ok, 'the install button appears: ' + result + ' | ' + err);
    assert.match(result, /is available/, 'the check offers a release');

    // what the browser really sent and received, from its own network log
    const ev = h.events.filter((m) => m.params);
    const reqs = ev.filter((m) => m.method === 'Network.requestWillBeSent' && new URL(m.params.request.url).host === PAGES_HOST);
    const byId = (id) => ({
      extra: ev.find((m) => m.method === 'Network.requestWillBeSentExtraInfo' && m.params.requestId === id),
      resp: ev.find((m) => m.method === 'Network.responseReceived' && m.params.requestId === id),
      respExtra: ev.find((m) => m.method === 'Network.responseReceivedExtraInfo' && m.params.requestId === id),
      failed: ev.find((m) => m.method === 'Network.loadingFailed' && m.params.requestId === id),
    });
    const rows = reqs.map((m) => {
      const x = byId(m.params.requestId), hd = (o) => Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [k.toLowerCase(), v]));
      const sent = hd(x.extra && x.extra.params.headers);
      const got = hd(x.resp && x.resp.params.response.headers);
      return { method: m.params.request.method, url: m.params.request.url, referrerPolicy: m.params.request.referrerPolicy,
        status: x.resp ? x.resp.params.response.status : null, failed: !!x.failed,
        sent: { origin: sent.origin || null, referer: sent.referer || null, cookie: sent.cookie || null, authorization: sent.authorization || null,
          'sec-fetch-mode': sent['sec-fetch-mode'] || null, 'sec-fetch-site': sent['sec-fetch-site'] || null },
        gotAcao: got['access-control-allow-origin'] || null, cookiesSent: x.extra ? (x.extra.params.associatedCookies || []).length : null };
    });
    const urls = rows.map((r) => r.method + ' ' + new URL(r.url).pathname);
    assert.equal(urls.length, 2, 'exactly two requests to Pages: ' + urls.join(' | '));
    assert.equal(urls[0], 'GET /OTGW-firmware/channels.json');
    assert.match(urls[1], /^GET \/OTGW-firmware\/releases\/v[^/]+\/manifest\.json$/);
    assert.equal(ev.filter((m) => m.method === 'Network.requestWillBeSent' && m.params.request.method === 'OPTIONS').length, 0, 'no preflight');
    for (const r of rows) {
      assert.equal(r.status, 200, r.url);
      assert.equal(r.failed, false, r.url);
      assert.equal(r.gotAcao, '*', 'Pages allows any origin: ' + r.url);
      assert.equal(r.sent.origin, 'http://' + IP + ':' + h.PORT, 'the browser names the LAN page as the origin');
      assert.equal(r.sent.referer, null, 'no referrer');
      assert.equal(r.sent.cookie, null, 'no cookie');
      assert.equal(r.sent.authorization, null, 'no credentials');
      assert.equal(r.sent['sec-fetch-mode'], 'cors');
      assert.equal(r.sent['sec-fetch-site'], 'cross-site');
      assert.equal(r.cookiesSent, 0);
    }
    const toGateway = seen.filter((l) => !/^GET \/api\/v2\/(device\/info|filesystem\/hash-check)$/.test(l) && l !== 'GET /update');
    assert.deepEqual(toGateway, [], 'looking for a release changes nothing on the unit and fetches nothing else from it');
    assert.deepEqual(h.exceptions, []);

    const evidence = { page: where, secureContext: false, result, rows, gatewayRequests: seen, chrome: await h.evalJs(`navigator.userAgent`) };
    if (process.env.OTGW_SMOKE_OUT) {
      fs.mkdirSync(process.env.OTGW_SMOKE_OUT, { recursive: true });
      fs.writeFileSync(path.join(process.env.OTGW_SMOKE_OUT, 'c1-real-pages-chrome.json'), JSON.stringify(evidence, null, 2));
      await h.shot(path.join(process.env.OTGW_SMOKE_OUT, 'c1-real-pages-chrome.png'));
    }
    console.log('EVIDENCE ' + JSON.stringify(evidence));
  } finally { await h.close(); }
});
