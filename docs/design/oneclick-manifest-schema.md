# One-click upgrade: release manifest schema (version 1)

TASK-3240, ADR-321 (Accepted, Robert DM 1578183021792591953). Written by otgw-poc-dev, 2026-12-04. The web UI task (TASK-3241) builds on
this file. The fixtures `tests/fixtures/oneclick/manifest-good.json` and `channels-good.json` are the same shapes with real-looking
values; the host test `tests/test_release_manifest.py` pins them.

## Where the files live (the Pages branch of the repository)

```
channels.json                       newest stable and newest beta
releases/<tag>/manifest.json        one per kept release
releases/<tag>/app.bin              the app image  (the bytes of OTGW-firmware-esp32-combo-<semver>+<githash>.ino.bin)
releases/<tag>/fs.bin               the filesystem image (the bytes of ...littlefs.bin)
```

Only the newest release per channel is kept. Nothing else is published there: no settings, no secrets, no per-device data
(ADR-321 decision 7). Every path in the two JSON files is relative to the directory of the file that names it.

## `manifest.json`

```json
{
  "schema": 1,
  "version": "2.0.0-beta.532",
  "tag": "v2.0.0-beta.532",
  "githash": "dd9cb0a",
  "channel": "beta",
  "prerelease": true,
  "release_url": "https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0-beta.532",
  "target": "esp32-combo",
  "partition_layout": "safeboot3",
  "needs_usb_from": null,
  "files": [
    {"name": "app.bin", "role": "app", "size": 2279776, "sha256": "<64 lowercase hex>"},
    {"name": "fs.bin",  "role": "fs",  "size": 655360,  "sha256": "<64 lowercase hex>"}
  ]
}
```

| Field | Type | Rule |
|---|---|---|
| `schema` | integer | `1`. A reader that does not know the number shows the "manifest unreadable" fallback (ADR-321 decision 9). |
| `version` | string | The semver without the build part, as the firmware reports it: `2.0.0-beta.532` or `2.0.0`. |
| `tag` | string | `v` + `version`. |
| `githash` | string | 7 to 40 lowercase hex characters: the commit the images were built from. For traceability only; the UI does not use it to decide. |
| `channel` | string | `"stable"` or `"beta"`. |
| `prerelease` | boolean | `true` exactly when `channel` is `"beta"` (the GitHub prerelease flag). A manifest where the two disagree is invalid. |
| `release_url` | string | The GitHub release page: the manual fallback (option C). The UI may also derive it from `tag`. |
| `target` | string | `"esp32-combo"` (the only 2.x image). |
| `partition_layout` | string | The partition table the images need, for example `"safeboot3"` (ADR-316). A unit with another layout is shown the USB text and no install button. |
| `needs_usb_from` | string or `null` | **This file is the definition** (the wording of ADR-321, which stays unedited, is ambiguous; confirmed by otgw-architect, relayed by the coordinator 2026-12-04 00:40). The value is the **oldest version that can take this release over WiFi**. A unit running a version strictly **lower** than it needs a USB flash first (`running < needs_usb_from` means USB; equal or higher may update over WiFi, semver precedence, a pre-release is lower than its release). `null`: no unit of the 2.x line needs USB. Example: "beta.504 or older: USB only" is `"needs_usb_from": "2.0.0-beta.505"`. The publish script exposes the comparison as `needs_usb(running, needs_usb_from)`; the test pins `<`, not `<=`. |
| `files` | array | Exactly one entry per role, `app` and `fs`. |
| `files[].name` | string | File name next to `manifest.json`: letters, digits, `.`, `-`, `_`; no `/`, no `..`. |
| `files[].role` | string | `"app"` or `"fs"`. The UI installs only what the manifest lists, by role, never by guessing from a name. |
| `files[].size` | integer | Bytes, greater than 0. The UI checks it before it hashes. |
| `files[].sha256` | string | SHA-256 of the file, 64 lowercase hex characters. |

A manifest with an unknown extra field is still valid (readers ignore what they do not know); a missing or mistyped field above makes it invalid.

## `channels.json`

```json
{
  "schema": 1,
  "stable": {"version": "2.0.0", "tag": "v2.0.0", "manifest": "releases/v2.0.0/manifest.json"},
  "beta":   {"version": "2.0.0-beta.532", "tag": "v2.0.0-beta.532", "manifest": "releases/v2.0.0-beta.532/manifest.json"}
}
```

`stable` and `beta` are each an object or `null` (no release in that channel yet). `manifest` is the path of that release's
`manifest.json`; its `version` and `tag` must equal the ones in the manifest it points to.

An entry may also have `"label": "RC3"`, the name of a release candidate: `RC` and one or two digits. `beta_publish.py --label RC3`
writes it, and puts it in front of the theme in the GitHub release title, where the notice in the header reads it. The next release
without `--label` has none. The update page ignores a label in any other form; firmware before beta.867 ignores the field.

## What the publish step guarantees (TASK-3240)

1. Every `sha256` and `size` in a manifest is that of the file next to it, re-read from the published location after the write.
2. `channels.json` points only at manifests that exist and agree with it.
3. A 2.x release without its manifest and images on the Pages branch, or with a mismatch, is refused by the publish gate before the
   release is announced. The GitHub release assets and `SHA256SUMS` are not touched by this step.
