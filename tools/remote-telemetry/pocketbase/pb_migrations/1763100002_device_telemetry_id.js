/// <reference path="../pb_data/types.d.ts" />

// TASK-3010 (Robert 2026-11-21, option B): a gateway's identity is its telemetry ID (10 lowercase base32 characters,
// SHA-256 of MAC + a secret kept on the gateway), not otgw-<MAC>. TRANSITION (coordinator 2026-11-21): the rule
// accepts both forms so gateways still on the old firmware are not refused the moment it is deployed; a later
// migration drops the otgw-<MAC> form once no gateway enrolls with it (until then a MAC can still be an identity).
migrate((app) => {
  const devices = app.findCollectionByNameOrId("devices");
  const uid = devices.fields.getByName("uid");
  uid.pattern = "^(otgw-[0-9a-f]{12}|[a-z2-7]{10})$";
  uid.min = 10;
  uid.max = 17;
  app.save(devices);
}, (app) => {
  const devices = app.findCollectionByNameOrId("devices");
  const uid = devices.fields.getByName("uid");
  uid.pattern = "^otgw-[0-9a-f]{12}$";
  uid.min = 17;
  uid.max = 17;
  app.save(devices);
});
