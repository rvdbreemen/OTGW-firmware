// TASK-3383 (ADR-341): "Repair web files" on /update. The page logic (first <script id='updLogic'> of
// src/OTGW-firmware/webui/update.html) runs under node, no Chrome; nothing is re-implemented here. The DOM wiring is
// tested in update-repair-ui-3383.test.mjs (real page, fake Pages origin, fake gateway).
//
// The case: the unit runs the newest release of its channel (same version AND same githash as the Pages manifest) but its
// web files do not match the firmware (hash-check says match=false), for example after an update whose second step, the
// web files, never finished. The GitHub source then offers a web-files-only repair instead of "There is no newer release".
//
// What this proves: which unit and release pairs get the offer (and which do not), that preparing the repair downloads and
// checks only the filesystem image, that the plan starts at the filesystem step, and that the engine does no safeboot
// handover and no firmware upload, and ends only when hash-check reports match=true with fs_hash equal to the release hash.
// What it does not prove: the browser wiring (update-repair-ui-3383.test.mjs) and a real unit (bench).
//
// Run: node --test tests/webui/update-repair-3383.test.mjs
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

const VER = '2.0.0-beta.603', GH = '178e48e', RUN = VER + '+' + GH, OLDFS = 'aaaaaaa';
const LONG = GH + 'f'.repeat(33);   // a 40 character githash that starts with the unit's 7 characters
const mkFs = (hash) => { const b = new Uint8Array(0xA0000); b.set(Buffer.from('littlefs'), 4104); b.set(Buffer.from('OTGW-firmware ' + VER + '+' + hash + ' version.hash\0'), 8192); return b; };
const FS = mkFs(GH);
const manifest = (over = {}) => U.ghManifest(Object.assign({ schema: 1, version: VER, tag: 'v' + VER, githash: GH, channel: 'beta', prerelease: true, target: 'esp32-combo', partition_layout: 'safeboot3', needs_usb_from: null,
  files: [{ name: 'app.bin', role: 'app', size: 2290000, sha256: 'a'.repeat(64) }, { name: 'fs.bin', role: 'fs', size: FS.length, sha256: ref(FS) }] }, over)).m;
const chans = (s, b) => U.ghChannels({ schema: 1, stable: s && { version: s, tag: 'v' + s, manifest: 'releases/v' + s + '/manifest.json' }, beta: b && { version: b, tag: 'v' + b, manifest: 'releases/v' + b + '/manifest.json' } }).channels;
const unit = (over = {}) => Object.assign({ ok: true, ver: RUN, fsMatch: false, fsHash: OLDFS, sb: true, appOta: false, hw: 'otgw32', layout: 'safeboot3', layoutWant: 'safeboot3' }, over);

// ---- which release is a repair candidate (ADR-341 Decision 1, first and third bullet)
test('pick: the newest release of an allowed channel is a candidate only when it has the running version', () => {
  const pick = (c, running, beta) => { const r = U.ghRepairPick(c, running, beta); return r && r.version; };
  assert.equal(pick(chans(null, VER), RUN, true), VER, 'a beta unit on the newest beta');
  assert.equal(pick(chans('2.0.0', null), '2.0.0+abc1234', false), '2.0.0', 'a stable unit on the newest stable');
  assert.equal(pick(chans(null, VER), RUN, false), null, 'betas not allowed: no candidate from the beta channel');
  assert.equal(pick(chans(null, '2.0.0-beta.604'), RUN, true), null, 'a newer release exists: the normal update offer handles it, not the repair');
  assert.equal(pick(chans(null, '2.0.0-beta.600'), RUN, true), null, 'never an older release');
  assert.equal(pick(chans('2.0.0', VER), RUN, true), null, 'the stable 2.0.0 is newer than the beta: it is the normal offer');
  assert.equal(pick(chans(null, null), RUN, true), null);
});

// ---- the unit and release pair (ADR-341 Decision 1: match=false, version, githash prefix, USB rules)
test('fits: match=false, the same version and the same githash', () => {
  assert.equal(U.ghRepairFits(manifest(), unit()), true);
});
test('fits: the githash is a prefix compare, 7 characters on the unit against 7 to 40 in the manifest', () => {
  assert.equal(U.ghRepairFits(manifest({ githash: LONG }), unit()), true);
  assert.equal(U.ghRepairFits(manifest({ githash: '178e48f' }), unit()), false, 'one character off');
  assert.equal(U.ghRepairFits(manifest({ githash: 'f' + GH.slice(1) + 'f'.repeat(32) }), unit()), false, 'the manifest hash must START with the unit hash');
});
test('fits: another githash with the same version (a local build) gets no offer', () => {
  assert.equal(U.ghRepairFits(manifest({ githash: 'abcdef0' }), unit()), false);
});
test('fits: the web files match, or could not be checked, or the unit could not be read: no offer', () => {
  assert.equal(U.ghRepairFits(manifest(), unit({ fsMatch: true })), false, 'match=true keeps "There is no newer release" (ADR-321 item 4)');
  assert.equal(U.ghRepairFits(manifest(), unit({ fsMatch: null })), false, 'unknown is not a mismatch');
  assert.equal(U.ghRepairFits(manifest(), { ok: false }), false);
  assert.equal(U.ghRepairFits(manifest(), unit({ ver: VER })), false, 'a running version without a githash cannot be compared');
});
test('fits: another version is not a repair, even with the same githash', () => {
  assert.equal(U.ghRepairFits(manifest({ version: '2.0.0-beta.604', tag: 'v2.0.0-beta.604' }), unit()), false);
  assert.equal(U.ghRepairFits(manifest(), unit({ ver: '2.0.0-beta.602+' + GH })), false);
});

// ---- preparing the repair downloads only the filesystem image
function fakeIo(tweak = {}) {
  const d = { gh: [], req: [] };
  d.io = {
    req: () => { d.req.push(1); return Promise.reject({ kind: 'net' }); },
    gh: (url) => {
      d.gh.push(url);
      let u8 = tweak.image || FS;
      if (tweak.flip) { u8 = u8.slice(); u8[u8.length - 1] ^= 1; }
      return Promise.resolve(u8);
    }
  };
  return d;
}
const DIR = 'https://example.test/otgw/releases/v' + VER + '/';
const prep = async (m, tweak) => { const d = fakeIo(tweak); const r = await U.ghPrepare(d.io, DIR, m, undefined, 'fs'); return { r, d }; };

test('prepare: only fs.bin is downloaded, checked, and nothing reaches the unit; E is what the unit reports, G is 7 characters', async () => {
  const { r, d } = await prep(manifest());
  assert.equal(r.ok, true, JSON.stringify(r.msg));
  assert.deepEqual(d.gh, [DIR + 'fs.bin'], 'no app.bin');
  assert.equal(d.req.length, 0);
  assert.equal(r.r.E, RUN);
  assert.equal(r.r.G, GH);
  assert.ok(!r.r.app, 'a repair carries no firmware image');
  assert.deepEqual(r.r.warns, []);
});
test('prepare: a 40 character manifest githash still gives the 7 character G and the unit\'s own E', async () => {
  const { r } = await prep(manifest({ githash: LONG }));
  assert.equal(r.ok, true, JSON.stringify(r.msg));
  assert.equal(r.r.G, GH);
  assert.equal(r.r.E, RUN);
});
test('prepare: a flipped byte stops with the checksum text, an image of another build or another kind is not used', async () => {
  let x = await prep(manifest(), { flip: true });
  assert.equal(x.r.ok, false); assert.equal(x.r.code, 'hash');
  const other = mkFs('bbbbbbb'), m = manifest();
  m.fs.sha256 = ref(other);
  x = await prep(m, { image: other });
  assert.equal(x.r.ok, false, 'a filesystem stamped with another build hash would fail the final check, so it is not sent');
  assert.equal(x.r.code, 'mismatch');
  const app = new Uint8Array(FS.length); app[0] = 0xE9;
  const m2 = manifest(); m2.fs.sha256 = ref(app);
  x = await prep(m2, { image: app });
  assert.equal(x.r.ok, false); assert.equal(x.r.code, 'image');
  assert.equal(x.d.req.length, 0);
});

// ---- the plan starts at the filesystem step
test('plan: the repair starts at from=fs, with no firmware to send and no block', async () => {
  const { r } = await prep(manifest());
  const p = U.planFor(unit(), r.r, '192.168.1.5');
  assert.equal(p.from, 'fs');
  assert.equal(p.block, '');
  assert.match(p.info, /Only the web files will be installed/);
});

// ---- the updater can only be reached by IP address: the GitHub install refuses otherwise (the same rule as planFor's start)
test('canUpdater: only an IPv4 page, on a unit that reports the updater and no app slot, and planFor agrees', () => {
  assert.equal(U.canUpdater(unit(), '192.168.1.5'), true);
  assert.equal(U.canUpdater(unit(), 'otgw.local'), false, 'a hostname page');
  assert.equal(U.canUpdater(unit({ sb: false }), '192.168.1.5'), false);
  assert.equal(U.canUpdater(unit({ appOta: true }), '192.168.1.5'), false);
  assert.equal(U.canUpdater({ ok: false }, '192.168.1.5'), false);
  for (const [s, host] of [[unit(), '192.168.1.5'], [unit(), 'otgw.local'], [unit({ sb: false }), '192.168.1.5']]) {
    const r = { E: RUN, G: GH, slug: 'esp32-combo', warns: [], layout: '', app: { u8: { length: 1 } }, fs: { u8: { length: 1 } } };
    assert.equal(U.planFor(s, r, host).start, U.canUpdater(s, host));
  }
});

// ---- the engine: no handover, no firmware upload, ends only on a matching filesystem
function makeUnit(o = {}) {
  const d = { clock: 0, mode: 'up', fsHash: OLDFS, log: [], timeline: [], posts: [] };
  const at = (ms, fn) => d.timeline.push({ at: d.clock + ms, fn });
  const advance = () => { d.timeline.sort((a, b) => a.at - b.at); while (d.timeline.length && d.timeline[0].at <= d.clock) d.timeline.shift().fn(); };
  const json = (x) => ({ status: 200, text: JSON.stringify(x) });
  function handle(method, url, opt) {
    const u = url.split('?')[0], q = url.split('?')[1] || '';
    d.log.push(method + ' ' + url);
    if (d.mode === 'down') throw { kind: opt.timeout < 5000 ? 'timeout' : 'net', sentAll: false };
    if (method === 'POST') d.posts.push(url);
    if (u === '/api/v2/device/info') return json({ device: { fwversion: RUN, hostname: 'OTGW', ipaddress: '192.168.1.5', networkmode: 'WiFi', board: 'x', hardware_type: 'otgw32', safeboot_available: true, app_ota_available: false } });
    if (u === '/api/v2/filesystem/hash-check') return json({ filesystem_check: { match: o.staleMatch ? true : d.fsHash === GH, fw_hash: GH, fs_hash: d.fsHash } });   // staleMatch: match=true but fs_hash is not the release hash
    if (u === '/api/v2/health') return json({ health: { status: 'UP' } });
    if (method === 'POST' && u === '/update' && q.indexOf('cmd=100') >= 0) {
      assert.equal(opt.form.field, 'filesystem');
      assert.match(q, /size=655360/);
      at(3000, () => { d.mode = 'down'; });
      at(20000, () => { d.mode = 'up'; if (!o.badWrite) d.fsHash = GH; });
      return { status: 200, text: '<html>Flashing successful!</html>' };
    }
    return { status: 404, text: 'FileNotFound\r\n' };
  }
  d.io = {
    now: () => d.clock,
    sleep: (ms) => { d.clock += ms; advance(); return Promise.resolve(); },
    req: async (method, url, opt = {}) => {
      d.clock += 40; advance();
      await Promise.resolve();
      const r = handle(method, url, opt);
      if (opt.onProgress && opt.form) opt.onProgress(opt.form.blob.size, opt.form.blob.size);
      return r;
    }
  };
  d.ui = { steps: [], says: [], step(s) { this.steps.push(s); }, say(t) { this.says.push(t); }, progress() {} };
  return d;
}
const ctxFor = (r) => ({ fs: { blob: { size: 655360 }, name: 'fs.littlefs.bin', size: 655360 }, E: r.E, G: r.G, host: 'OTGW', ip: '192.168.1.5' });
async function repairRun(L, o = {}, manifestOver = {}) {
  const d = makeUnit(o);
  const pr = await L.ghPrepare(fakeIo().io, DIR, L.ghManifest(Object.assign({ schema: 1, version: VER, tag: 'v' + VER, githash: GH, channel: 'beta', prerelease: true, target: 'esp32-combo', partition_layout: 'safeboot3', needs_usb_from: null,
    files: [{ name: 'app.bin', role: 'app', size: 2290000, sha256: 'a'.repeat(64) }, { name: 'fs.bin', role: 'fs', size: FS.length, sha256: ref(FS) }] }, manifestOver)).m, undefined, 'fs');
  assert.equal(pr.ok, true, JSON.stringify(pr.msg));
  const res = await L.run(d.io, d.ui, ctxFor(pr.r), 'fs');
  return { d, res };
}

test('engine: the repair writes only the filesystem: no safeboot handover, no firmware upload, steps fs then verify', async () => {
  const { d, res } = await repairRun(U);
  assert.deepEqual(res, { ok: true });
  assert.deepEqual(d.posts, ['/update?cmd=100&size=655360'], 'the only change to the unit is the filesystem upload');
  assert.ok(!d.log.some((l) => /safeboot/.test(l)), 'no request to /safeboot');
  assert.deepEqual(d.ui.steps.filter((s, i, a) => a.indexOf(s) === i), ['fs', 'verify']);
  assert.equal(d.fsHash, GH);
});
test('engine: done only on match=true with fs_hash equal to the release hash; a write that did not take stops with a Try again text', async () => {
  const { d, res } = await repairRun(U, { badWrite: true });
  assert.equal(res.ok, false);
  assert.equal(res.code, 'fsmismatch');
  assert.match(res.rec, /Try again/);
  assert.equal(d.fsHash, OLDFS);
});
test('engine: a 40 character manifest githash still ends ok (G is the 7 characters the unit reports)', async () => {
  const { res } = await repairRun(U, {}, { githash: LONG });
  assert.deepEqual(res, { ok: true });
});

// ---- mutants: every condition of the offer and of the download must be able to go red on its own
const mutant = (from, to) => { assert.ok(LOGIC.split(from).length === 2, 'mutation site not unique: ' + from); return load(LOGIC.replace(from, to)); };
test('mutant: an offer that ignores match=false (or the unknown state) is caught', () => {
  const bad = mutant("s.fsMatch !== false || ", "");
  assert.equal(bad.ghRepairFits(manifest(), unit({ fsMatch: true })), true, 'the mutant offers a repair when the web files match');
  assert.equal(U.ghRepairFits(manifest(), unit({ fsMatch: true })), false);
});
test('mutant: an offer that does not compare the githash (a local build with the same version) is caught', () => {
  const bad = mutant("if (h.indexOf(g) !== 0 && g.indexOf(h) !== 0) return false;", "");
  assert.equal(bad.ghRepairFits(manifest({ githash: 'abcdef0' }), unit()), true, 'the mutant offers a repair for another build');
  assert.equal(U.ghRepairFits(manifest({ githash: 'abcdef0' }), unit()), false);
});
test('mutant: a repair that downloads the firmware too, or sends an image of another build, is caught', async () => {
  const bad = mutant("(only === 'fs' ? Promise.resolve() : one(m.app))", "one(m.app)");
  const d = fakeIo(); await bad.ghPrepare(d.io, DIR, manifest(), undefined, 'fs');
  assert.ok(d.gh.some((u) => /app\.bin$/.test(u)), 'the mutant fetches app.bin');
  const bad2 = mutant("if (!has(got.fs, m.githash.slice(0, 7))) return", "if (false) return");
  const other = mkFs('bbbbbbb'), m = manifest(); m.fs.sha256 = ref(other);
  const d2 = fakeIo({ image: other }); const r2 = await bad2.ghPrepare(d2.io, DIR, m, undefined, 'fs');
  assert.equal(r2.ok, true, 'the mutant accepts a filesystem of another build');
});
test('mutant: a repair that ends on the first poll without comparing fs_hash is caught', async () => {
  const bad = mutant("if (m && m.match === true && m.fs_hash === c.G) return true;", "if (m && m.match === true) return true;");
  const { res } = await repairRun(bad, { badWrite: true, staleMatch: true });
  assert.equal(res.ok, true, 'the mutant calls an unchanged filesystem a success');
  const real = await repairRun(U, { badWrite: true, staleMatch: true });
  assert.equal(real.res.ok, false, 'match=true with another fs_hash is not done');
  assert.equal(real.res.code, 'fsmismatch');
});
