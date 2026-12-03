/// <reference path="../pb_data/types.d.ts" />

// Robert 2026-12-02 (answer A, via the coordinator): the consent text and ADR-302 decision 3 say the client IP is never
// collected, so PocketBase request logs stop storing it (logs.logIP, which covers userIP and remoteIP). The Cloudflare
// header stays trusted: the per-IP rate limits still need the real client address in memory; it is just not written.
// Existing _logs rows are not touched here; they expire with logs.maxDays (7).
migrate((app) => {
  const settings = app.settings();
  settings.logs.logIP = false;
  app.save(settings);
}, (app) => {
  const settings = app.settings();
  settings.logs.logIP = true;
  app.save(settings);
});
