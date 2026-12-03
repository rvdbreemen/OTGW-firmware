// TASK-3241 (ADR-321) new path: the GitHub source on /update. Runs the REAL first <script id='updLogic'> of
// src/OTGW-firmware/webui/update.html under node (no Chrome). Manual-path tests M1-M4 are in update-manual-unchanged.test.mjs.
// Mapping to docs/design/oneclick-update-research-and-tests.md section 6.2: N2 (SHA-256), N2b, N3 (integrity), N4 (downgrade),
// N5 (backup) and so on are added here step by step; each is written red first, then green, and has a mutant.
//
// Run: node --test tests/webui/update-github-source.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.join(HERE, '..', '..');
const PAGE = process.env.OTGW_UPDATE_HTML || path.join(ROOT, 'src', 'OTGW-firmware', 'webui', 'update.html');
const page = fs.readFileSync(PAGE, 'utf8');
const open = "<script id='updLogic'>";
const LOGIC = page.slice(page.indexOf(open) + open.length, page.indexOf('</script>', page.indexOf(open)));
const load = (text = LOGIC) => new Function(text + '\nreturn OTGWUpd;')();
const U = load();
const ref = (u8) => crypto.createHash('sha256').update(u8).digest('hex');

// ---- N2: SHA-256 without crypto.subtle (http:// has none; ADR-321)
test('N2: the page logic does not use crypto.subtle (it is undefined on http:// off localhost)', () => {
  assert.ok(!/crypto\.subtle|\bsubtle\b/.test(LOGIC));
});
test('N2: NIST vectors', () => {
  const h = (s) => U.sha256Hex(new TextEncoder().encode(s));
  assert.equal(h(''), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
  assert.equal(h('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  assert.equal(h('abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq'), '248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1');
  assert.equal(U.sha256Hex(new Uint8Array(1000000).fill(0x61)), 'cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0');
});
test('N2: every length 0 to 300 equals the reference', () => {
  for (let n = 0; n <= 300; n++) {
    const b = crypto.randomBytes(n);
    assert.equal(U.sha256Hex(new Uint8Array(b)), ref(b), 'length ' + n);
  }
});
test('N2: 2.2 MB in random chunk sizes equals the reference, and the chunking does not matter', () => {
  const big = crypto.randomBytes(2279776), u8 = new Uint8Array(big);
  const s = new U.Sha256();
  for (let o = 0; o < u8.length;) { const k = 1 + Math.floor(Math.random() * 70000); s.update(u8.subarray(o, Math.min(u8.length, o + k))); o += k; }
  assert.equal(s.hex(), ref(big));
});
test('N2 mutant: a wrong rotation constant or padding is caught by the vectors', () => {
  const bad1 = load(LOGIC.replace('(x>>>7)|(x<<25)', '(x>>>7)|(x<<24)'));
  assert.notEqual(bad1.sha256Hex(new TextEncoder().encode('abc')), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  const bad2 = load(LOGIC.replace('tail[0] = 0x80', 'tail[0] = 0x81'));
  assert.notEqual(bad2.sha256Hex(new Uint8Array(0)), 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855');
});

// ---- version order, release choice (N1, N4)
test('N1/N4: version order is prerelease-aware and ignores the +hash', () => {
  const c = U.cmpVer;
  assert.equal(c('2.0.0-beta.504', '2.0.0-beta.505'), -1);
  assert.equal(c('2.0.0-beta.505', '2.0.0'), -1);
  assert.equal(c('2.0.0', '2.0.0-beta.999'), 1);
  assert.equal(c('2.0.0-alpha.900', '2.0.0-beta.1'), -1);
  assert.equal(c('2.0.0-beta.10', '2.0.0-beta.9'), 1);
  assert.equal(c('2.0.1', '2.0.0'), 1);
  assert.equal(c('2.1.0-beta.1', '2.0.9'), 1);
  assert.equal(c('2.0.0-beta.532+dd9cb0a', '2.0.0-beta.532'), 0);
  assert.equal(c('nonsense', '2.0.0'), null);
});
const ch = (s, b) => ({ schema: 1, stable: s && { version: s, tag: 'v' + s, manifest: 'releases/v' + s + '/manifest.json' }, beta: b && { version: b, tag: 'v' + b, manifest: 'releases/v' + b + '/manifest.json' } });
test('N1: the pick offers only a newer release, and a beta only when Show beta releases is on', () => {
  const pick = (c, running, beta) => { const r = U.ghChoose(U.ghChannels(c).channels, running, beta); return r && r.version; };
  assert.equal(pick(ch('2.0.0', '2.0.1-beta.3'), '2.0.0-beta.532+abc1234', false), '2.0.0');
  assert.equal(pick(ch('2.0.0', '2.0.1-beta.3'), '2.0.0-beta.532+abc1234', true), '2.0.1-beta.3');
  assert.equal(pick(ch('2.0.0', '2.0.0-beta.600'), '2.0.0-beta.532', true), '2.0.0', 'a stable newer than the beta wins');
  assert.equal(pick(ch(null, '2.0.0-beta.600'), '2.0.0', true), null, 'a stable gateway is never offered a lower beta');
  assert.equal(pick(ch(null, '2.0.0-beta.600'), '2.0.0-beta.532', false), null, 'beta off: no beta, even for a beta gateway');
  assert.equal(pick(ch('2.0.0', null), '2.0.0', false), null, 'the same version is not offered again');
  assert.equal(pick(ch('1.9.0', null), '2.0.0', false), null, 'an older release is never offered');
  assert.equal(pick(ch(null, null), '2.0.0', true), null);
});
test('N1 mutant: a picker that ignores the version order offers an older release', () => {
  const bad = load(LOGIC.replace('cmpVer(c.version, running) === 1 &&', 'true &&'));
  assert.equal((bad.ghChoose(bad.ghChannels(ch('1.9.0', null)).channels, '2.0.0', false) || {}).version, '1.9.0');
});

// ---- documents from the Pages site: channels.json and manifest.json (poc-dev's schema v1, docs/design/oneclick-manifest-schema.md)
const FIX = (n) => JSON.parse(fs.readFileSync(path.join(ROOT, 'tests', 'fixtures', 'oneclick', n), 'utf8'));
test('manifest: the schema v1 fixtures are accepted', () => {
  assert.equal(U.ghChannels(FIX('channels-good.json')).ok, true);
  const m = U.ghManifest(FIX('manifest-good.json'));
  assert.equal(m.ok, true, JSON.stringify(m));
  assert.equal(m.m.files.length, 2);
});
test('manifest: every missing or mistyped field, an unknown schema and an unsafe name are refused', () => {
  const bad = (f) => { const j = FIX('manifest-good.json'); f(j); return U.ghManifest(j); };
  for (const [name, f] of Object.entries({
    schema2: (j) => { j.schema = 2; }, noVersion: (j) => { delete j.version; }, tagMismatch: (j) => { j.tag = 'v9.9.9'; },
    betaFlag: (j) => { j.prerelease = false; }, channel: (j) => { j.channel = 'nightly'; }, hash: (j) => { j.githash = 'XYZ'; },
    noLayout: (j) => { delete j.partition_layout; }, noTarget: (j) => { j.target = 5; }, usbFrom: (j) => { j.needs_usb_from = 7; },
    oneFile: (j) => { j.files.pop(); }, twoApps: (j) => { j.files[1].role = 'app'; }, sizeStr: (j) => { j.files[0].size = '17'; },
    sizeZero: (j) => { j.files[0].size = 0; }, sizeFloat: (j) => { j.files[0].size = 1.5; }, shaUpper: (j) => { j.files[0].sha256 = j.files[0].sha256.toUpperCase(); },
    shaShort: (j) => { j.files[0].sha256 = 'abc'; }, slash: (j) => { j.files[0].name = 'x/app.bin'; }, dots: (j) => { j.files[0].name = '..'; },
    url: (j) => { j.files[0].name = 'https://evil.example/app.bin'; }
  })) {
    const r = bad(f);
    assert.equal(r.ok, false, name + ' was accepted');
    assert.ok(r.why && r.why.length > 5, name + ' has no reason');
  }
  assert.equal(U.ghChannels({ schema: 1, stable: { version: '2.0.0', tag: 'v2.0.0', manifest: '../x/manifest.json' }, beta: null }).ok, false);
  assert.equal(U.ghChannels({ schema: 3, stable: null, beta: null }).ok, false);
  assert.equal(U.ghChannels('nope').ok, false);
});

// ---- download, integrity (N2b, N3) and the USB rules. io.gh reads GitHub; io.req is the unit and must stay silent.
const mkApp = (ver, extra = '') => { const t = Buffer.from('OTGW-firmware ' + ver + ' ' + extra + '\0'); const b = new Uint8Array(0x100 + t.length); b[0] = 0xE9; b[12] = 9; b[0x20] = 0x32; b[0x21] = 0x54; b[0x22] = 0xCD; b[0x23] = 0xAB; b.set(t, 0x100); return b; };
const mkFs = (hash) => { const b = new Uint8Array(0xA0000); b.set(Buffer.from('littlefs'), 4104); b.set(Buffer.from('OTGW-firmware 2.0.0-beta.532+' + hash + ' version.hash\0'), 8192); return b; };
function release(over = {}) {
  const app = mkApp('2.0.0-beta.532+dd9cb0a', 'otgw-layout=safeboot3'), fsi = mkFs('dd9cb0a');
  const m = FIX('manifest-good.json');
  m.files[0].size = app.length; m.files[0].sha256 = ref(app); m.files[1].size = fsi.length; m.files[1].sha256 = ref(fsi);
  Object.assign(m, over);
  return { m, app, fsi };
}
function fakeIo(rel, tweak = {}) {
  const d = { gh: [], req: [] };
  d.io = {
    req: () => { d.req.push(1); return Promise.reject({ kind: 'net' }); },
    gh: (url) => {
      d.gh.push(url);
      if (tweak.net) return Promise.reject(new Error('Failed to fetch'));
      let u8 = url.endsWith('app.bin') ? rel.app : rel.fsi;
      if (tweak.flip && url.endsWith(tweak.flip)) { u8 = u8.slice(); u8[u8.length - 1] ^= 1; }
      if (tweak.trunc && url.endsWith(tweak.trunc)) u8 = u8.slice(0, u8.length - 1);
      return Promise.resolve(u8);
    }
  };
  return d;
}
const DIR = 'https://example.test/otgw/releases/v2.0.0-beta.532/';
async function prep(rel, tweak, L = U) { const d = fakeIo(rel, tweak); const r = await L.ghPrepare(d.io, DIR, L.ghManifest(rel.m).m); return { r, d }; }

test('N2b: files that match the manifest are downloaded from the manifest directory and judged by the manual path code', async () => {
  const { r, d } = await prep(release());
  assert.equal(r.ok, true, JSON.stringify(r.msg));
  assert.deepEqual(d.gh, [DIR + 'app.bin', DIR + 'fs.bin']);
  assert.equal(r.r.E, '2.0.0-beta.532+dd9cb0a');
  assert.equal(r.r.G, 'dd9cb0a');
  assert.equal(r.r.layout, 'safeboot3');
  assert.equal(r.r.slug, 'esp32-combo');
  assert.equal(d.req.length, 0, 'preparing a release never touches the unit');
});
test('N3: one flipped byte, a short file or no network stops before any request to the unit', async () => {
  for (const [name, tweak, code] of [['flipped app', { flip: 'app.bin' }, 'hash'], ['flipped fs', { flip: 'fs.bin' }, 'hash'], ['short app', { trunc: 'app.bin' }, 'size'], ['no network', { net: true }, 'net']]) {
    const { r, d } = await prep(release(), tweak);
    assert.equal(r.ok, false, name);
    assert.equal(r.code, code, name);
    assert.ok(r.msg && r.rec, name + ' has a message and a recovery');
    assert.equal(d.req.length, 0, name + ': a request reached the unit');
  }
});
test('N3: a manifest that disagrees with the image (version or githash) is refused', async () => {
  for (const over of [{ githash: 'abcdef0' }, { version: '2.0.0-beta.533', tag: 'v2.0.0-beta.533' }]) {
    const rel = release(over);
    const { r, d } = await prep(rel);
    assert.equal(r.ok, false, JSON.stringify(over));
    assert.equal(r.code, 'mismatch');
    assert.equal(d.req.length, 0);
  }
});
test('N3: a USB image behind a correct checksum is refused by the same classify as the manual path', async () => {
  const rel = release(); const usb = new Uint8Array(4096); usb[0] = 0xE9;
  rel.app = usb; rel.m.files[0].size = usb.length; rel.m.files[0].sha256 = ref(usb);
  const { r } = await prep(rel);
  assert.equal(r.ok, false);
  assert.equal(r.code, 'image');
  assert.match(r.msg, /USB image/);
});
test('N3 mutant: a build that skips the checksum compare accepts the flipped byte', async () => {
  const bad = load(LOGIC.replace(/if \(sha !== f\.sha256\)/, 'if (false)'));
  const { r } = await prep(release(), { flip: 'app.bin' }, bad);
  assert.equal(r.ok, true, 'the mutant must differ from the real code');
  const real = await prep(release(), { flip: 'app.bin' });
  assert.equal(real.r.ok, false);
});
test('N3 mutant: a build that skips the size compare accepts a short file with a matching hash', async () => {
  const rel = release(); const short = rel.app.slice(0, rel.app.length - 1);
  // a short app is also damaged for classify, so use the size field itself: the manifest claims one byte more than the file has
  rel.m.files[0].size = rel.app.length + 1;
  const real = await prep(rel); assert.equal(real.r.code, 'size');
  const bad = load(LOGIC.replace(/if \(u8\.length !== f\.size\)/, 'if (false)'));
  const m = await prep(rel, {}, bad); assert.notEqual(m.r.code, 'size');
  void short;
});

const unit = (ver, layout) => ({ ok: true, ver, layout });
test('N4: the layout and needs_usb_from rules show the USB text and no install', () => {
  const m = U.ghManifest(release().m).m;
  assert.equal(U.ghBlock(m, unit('2.0.0-beta.520+aaaaaaa', 'safeboot3')), '');
  assert.match(U.ghBlock(m, unit('2.0.0-beta.520+aaaaaaa', 'safeboot2')), /safeboot3.*safeboot2.*USB/);
  assert.equal(U.ghBlock(m, unit('2.0.0-beta.520+aaaaaaa', '')), '', 'a unit that reports no layout is not blocked');
  const n = U.ghManifest(release({ needs_usb_from: '2.0.0-beta.505' }).m).m;
  assert.match(U.ghBlock(n, unit('2.0.0-beta.504+aaaaaaa', 'safeboot3')), /2\.0\.0-beta\.505.*USB/);
  assert.equal(U.ghBlock(n, unit('2.0.0-beta.505+aaaaaaa', 'safeboot3')), '', 'equal is WiFi');
  assert.equal(U.ghBlock(n, unit('2.0.0', 'safeboot3')), '', 'higher is WiFi');
});
test('N4 mutant: a build without the needs_usb_from rule offers the install to a unit that needs USB', () => {
  const bad = load(LOGIC.replace("cmpVer(s.ver, m.needsUsbFrom) === -1", 'false'));
  const n = bad.ghManifest(release({ needs_usb_from: '2.0.0-beta.505' }).m).m;
  assert.equal(bad.ghBlock(n, unit('2.0.0-beta.504+aaaaaaa', 'safeboot3')), '');
});
