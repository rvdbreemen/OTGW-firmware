/// <reference path="../pb_data/types.d.ts" />

// TASK-3010 (Robert 2026-11-21, option B): a gateway's identity is its telemetry ID (10 lowercase base32 characters,
// SHA-256 of MAC + a secret kept on the gateway), not otgw-<MAC>. The uid rule accepts that form only, so no MAC can
// be stored as an identity any more; the label stays empty (no gateway name).
migrate((app) => {
  const devices = app.findCollectionByNameOrId("devices");
  const uid = devices.fields.getByName("uid");
  uid.pattern = "^[a-z2-7]{10}$";
  uid.min = 10;
  uid.max = 10;
  app.save(devices);
}, (app) => {
  const devices = app.findCollectionByNameOrId("devices");
  const uid = devices.fields.getByName("uid");
  uid.pattern = "^otgw-[0-9a-f]{12}$";
  uid.min = 17;
  uid.max = 17;
  app.save(devices);
});
