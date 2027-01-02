# One-time USB migration to the new partition layout (2.x)

> Applies to 2.0.0-beta.522 and newer. What was run on a unit is marked as such; everything else in "Not verified" below has not been tried.

One release of the 2.x line changes how the flash memory of the ESP32-S3 is divided. The firmware part gets 128 KB more room (2368 KB instead of 2240 KB) and the file part gets 128 KB less (640 KB instead of 768 KB). A unit that is already running cannot move its own partition table over WiFi, so this change needs **one USB cable session per unit**. After that session, firmware updates go over WiFi again, as before.

This guide is for units that run beta.504 or an older 2.x beta. A new unit, or one you flash from scratch over USB anyway, does not need it.

## Do I need it?

Open `http://<unit ip>/api/v2/device/info` and look at `partition_layout` and `partition_layout_expected`.

| You see | Meaning |
|---|---|
| `partition_layout` missing, `legacy`, `safeboot` or `safeboot2` | Old layout (`safeboot2` is the 2304 KB table that only the two bench units ran). Migrate once before you install beta.522 or newer. |
| `safeboot3` | New layout. Nothing to do. |
| `unknown` | The unit reports a table the firmware does not know. Ask for help before you flash anything. |

The two fields exist since beta.496. A unit on beta.474 or older does not show them: treat it as the old layout.

It concerns every unit on a 4 MB ESP32-S3 board that was set up before beta.522: the OT-Direct board and an Original OTGW with an S3 Mini or S3 Mini Pro.

**What the unit does if you update through the browser anyway** (ADR-298, the sections on the fallback, NOT VERIFIED on a unit): the `/update` page and `scripts/ota_flash.py` read a marker (`otgw-layout=...`) from the image and refuse an image built for the other layout. A unit that skipped the earlier release (the one that only reports the layout) cannot check that marker: the new firmware can then land on the old layout, runs with its old 768 KB file system and settings intact but with old web files, warns at boot (telnet) and on the update page that a USB migration is needed, and refuses further images for the other layout. Nothing is erased in that case. Migrate as below.

## What you need

- The unit's USB cable, plugged into your computer (a data cable, not a charge-only one).
- The flash zip of beta.522, unpacked into its own folder. It holds `flash_otgw.sh`, `flash_otgw.bat` and two migration images (`*-migrate-0x0.bin` and `*-migrate-rest.bin`).
- The unit's IP address (or name) and, if you set one, its admin password.

Do not use a plain full flash (`merged-full`) for this: it erases everything, including the WiFi credentials.

## Steps

1. Keep your own copy of `http://<unit ip>/settings.ini` (open it in a browser and save it). The tool saves one too, but a second copy costs nothing.
2. Unpack the flash zip and open a terminal in that folder.
3. Run the migration:

   - Linux and macOS: `./flash_otgw.sh --migrate --host <unit ip>`
   - Windows: `flash_otgw.bat --migrate --host <unit ip>`

   Add `--password <pw>` when the unit has an admin password. Add `--port <serial port>` when the tool cannot find the board on its own. When the zip holds several migration images (they are board specific), pick yours with `--bin <file>-migrate-0x0.bin`.
4. Wait. The tool does these things in this order:
   1. Downloads `settings.ini` and a few runtime files over HTTP into a `backup/<ip>-<date>` folder next to the script. If the download of `settings.ini` fails or is empty, it stops and writes nothing to the unit.
   2. Writes the two migration images over USB (the first at 0x0, the second around the area that holds the WiFi credentials, so they stay).
   3. Waits for the unit to answer, and until it has settled (this can take longer than 3 minutes): the message is "Unit is back and settled" (three `device/info` checks in a row with the same boot counter).
   4. Uploads `settings.ini` and the runtime files back (the `settings.ini` upload is retried up to 5 times with a growing pause; each failed try prints the curl exit code and the HTTP code), reads `/settings.ini` back before the restart, restarts the unit and compares again. If the settings do not hold, it makes one more round and then stops with `[ERROR] The settings were NOT restored: the unit runs on defaults`. It then prints the command for the hand restore: `curl -F "upload=@<backup>/settings.ini;filename=settings.ini" "http://<unit ip>/upload?path=/"`, then open `http://<unit ip>/ReBoot` and compare `/settings.ini` with the backup.
5. When the tool prints "Migration done", open `http://<unit ip>/api/v2/device/info`. `partition_layout` should now read `safeboot3`, equal to `partition_layout_expected`. Leave the unit alone for five minutes and check that the boot counter does not move.

From here on the unit takes firmware updates over WiFi through the `/update` page.

**Update beta.504 or older ONLY with this USB tool (`flash_otgw --migrate`); do not use the update page of the safeboot updater.**

Good to know: a `settings.ini` that you upload by hand is only used after a restart. Until then `device/info` shows `settings_reboot_pending` as `true`, and a settings change through the REST API answers 409 "settings.ini was replaced by an upload; reboot to apply it". The tool uploads through a temporary file, so a cut upload leaves your current `settings.ini` untouched; a partial `settings.upl` file can stay in the root until the next restart.

## What is kept and what is lost

| Item | After migration |
|---|---|
| WiFi credentials | Kept (written around). |
| `settings.ini` | Restored by the tool and compared per key. |
| SAT state files, the 7-day advice file, sensor labels, markers, reboot counter and reboot log | Saved and restored by the tool when they exist (11 files in `MIGRATE_KEEP_FILES`, `flash_otgw.sh:358`). A file that is missing on the unit is skipped; a failed upload of one of them is reported and the unit starts with its default for it. |
| Anything else in the file part | Expected to be lost: the tool saves only the files listed above, and the file part is smaller and rewritten (read from the tool's source, NOT VERIFIED on a unit). Keep your own copies of files you uploaded by hand. |

With `--no-backup` the tool saves nothing and the unit comes back with default settings (WiFi still kept). Use it only when the unit cannot be reached over the network.

## If something goes wrong

- **The tool stops before writing** ("Could not download settings.ini. Stopped, nothing written."): the unit is untouched. Check the address, the password and that the unit answers in a browser, then run the command again.
- **"The unit did not come back at http://<ip>/. Saved settings: <folder>"**: the images were written, but the unit does not answer. Give it a few minutes, check your router for its address (it may have changed), and power-cycle it once. When the unit has a fixed IP address in its own settings, the tool first looks for it at that address and at `otgw2.local`, and then asks you for the address it has now. When it is reachable, restore `settings.ini` from the folder the tool named, through the web UI file upload or the `/update` page. Running `--migrate` again is the only other step this guide recommends.
- **"Upload of settings.ini failed"**, **"The settings were NOT restored: the unit runs on defaults"** or a key that differs after the comparison: the unit runs on default settings (hostname OTGW2, no MQTT, SAT off) until you restore `settings.ini` by hand from the backup folder: `curl -F "upload=@<backup>/settings.ini;filename=settings.ini" "http://<unit ip>/upload?path=/"`, then open `http://<unit ip>/ReBoot`. On the bench (3 December 2026, beta.504 to the new build) a hand upload kept all settings. Your WiFi login stays, because it is kept in the NVS part the tool does not overwrite.
- **"This unit uses the <layout> partition layout; these images are for <layout>"** when you try a firmware update with `--update` (`flash_otgw.sh:539-541`): the unit is on another layout than the images. For `legacy`, `safeboot` or `safeboot2` the tool says to run `./flash_otgw.sh --migrate --host <device ip>` first.

## Troubleshooting: PowerShell 7 and esptool on Windows

If you start `flash_otgw.bat` from a PowerShell 7 window and the tool downloads esptool itself, unpacking can fail with `Cannot find an overload for "ExtractToDirectory"` and then `[ERROR] Extracted archive did not contain esptool.exe`. The PowerShell 7 module path leaks into the Windows PowerShell 5.1 call the tool makes. Start the `.bat` from Command Prompt (cmd.exe) or by double-click, where unpacking works, or put `esptool.exe` next to `flash_otgw.bat`. Not new in this beta; it exists in beta.504 too.

## Troubleshooting: settings or SAT files not back after `--migrate`

On 2 December 2026 the tool was run on two bench units with the beta.521 candidate build, which had the old layout 2304 KB / 704 KB (not the final 2368 KB / 640 KB, so these runs do not prove the final layout): exit code 0, all 215 settings keys equal after the restore, and on one unit the two `/sat` files back with identical checksums. An earlier test build (beta.516) lost the settings on this step; that was fixed before beta.521.

What `--migrate` is meant to do with your data: save `settings.ini` and the 11 runtime files over HTTP first (`flash_otgw.sh:358-376`), write the two images, wait for the unit to settle, then run one restore round (`restore_cycle`, `:441-470`): upload `settings.ini` with retries, read it back before the restart, upload the saved files, restart, and compare `settings.ini` before and after key by key (the compare is the function at `:30-58`). When a round does not hold, the tool runs one more round (`:474-479`) and then stops (`:480-483`).

- **The exit code is the verdict.** `0` means the migration and the comparison went through. `1` means a failure: `settings.ini` could not be saved or was empty (nothing written), the unit did not come back, or the settings were not restored after two rounds (`The settings were NOT restored`, `:481`). `2` means a bad argument or a missing image. A script that wraps the tool must treat anything other than `0` as failed. A failed upload of one runtime file is only a warning (`:458`) and does not change the exit code: read the output for `Upload of ... failed`.
- **`[ERROR] The settings were NOT restored: the unit runs on defaults`** (`:481`): the tool tried two rounds (each with up to 5 upload tries, a read-back before the restart and a compare after it) and the unit still shows other values, or lacks keys (`[ERROR] Settings changed after the restore: <keys>` names them, `:55`). It prints the hand command and exits `1`. Keys the firmware has retired on purpose are not counted. What to do: run the printed hand command (`curl -F "upload=@<backup folder>/settings.ini;filename=settings.ini" "http://<unit ip>/upload?path=/"`), open `http://<unit ip>/ReBoot` and compare `/settings.ini` with the backup, or upload the saved `settings.ini` through the web UI file upload. Do not run `--migrate` again just for this: the layout is already new.
- **SAT files and the `/sat` directory.** Two of the saved files live in `/sat/` (`/sat/sat_preset.json`, `/sat/sat_hcr.json`). The upload creates the `/sat` directory when it is missing (TASK-3195), so they come back even on a unit that has no `/sat` yet. If after a migration those two files are missing, check the output for `Upload of /sat/... failed` and upload them by hand from `<backup folder>/keep/sat/`. The other SAT files sit in the root and are uploaded there.
- **Check after the run:** `http://<ip>/settings.ini` and your SAT page show your values again, and `partition_layout` reads `safeboot3`. If the exit code was not `0`, assume nothing came back and restore by hand.

## Going back to the previous release

NOT VERIFIED: this has not been tried on a unit; a bench run (the rollback pair) is planned. What the design says (ADR-298): a rollback with the old release's full merged image brings the old layout back and boots, and a full flash erases the WiFi credentials and all settings. An older tool run with `--update` on a migrated unit is expected to be refused. Plan for it: going back after the migration costs a full erase and a new WiFi setup. Keep your settings backup.

## Not verified

The migration was run on bench units with the Windows tool (see above). Nobody has tried the following on a unit yet. Do not rely on them.

- VERIFIED once on one unit: On 3 December the new tool was run once on one bench unit with the release zip 12779e4. Step A: the unit was put back on the beta.504 layout over USB (settings uploaded again by hand, as the old tool needs); 215 settings keys were kept after a reboot and the settings diff was empty. Step B, the public path: the tool from the new package, run with `--migrate` against that beta.504 layout unit, printed "Settings restored and verified (every saved key is back)" on the first try; the settings diff against before was empty, the layout read `safeboot3`, the githash 12779e4, the crash log was empty and the remote delivery was connected. An OTA update with the same build followed: it went through and the restart counter rose by 2. A 9.5 minute watch after that (16:01 to 16:10) answered 58 of 58 checks, with no restart, no crash log and a lowest free memory of 15.9 KB. This is one clean run of the new tool on one unit; the two earlier runs, with the old tool, did not hold. It was not tried on other computers or other Windows set-ups. The `.sh` of the retry change was tested with a fake unit only (`tests/test_flash_migrate_restore_retry.py`).
- NOT VERIFIED: that the update page refuses an image on a beta.504 layout unit; this is covered by host tests only.

- NOT VERIFIED: what a unit shows when the USB write stops halfway (cable pulled, power lost). There is no recovery step in this guide beyond running `--migrate` again.
- NOT VERIFIED: going back to the old layout (see above) and whether the older tool can do it.
- NOT VERIFIED: the unit that skipped the earlier release and updated through the browser (the fallback text above is from ADR-298, not from a run).
- NOT VERIFIED: the exact output text of the tool on a real unit, apart from the lines quoted above, which come from the tool's source.
- NOT VERIFIED: Linux and macOS runs of the migration (the two bench runs used the Windows tool).

## Notes per system

- **Linux:** your user may need access to the serial port (usually the `dialout` group).
- **macOS:** the tool downloads its own esptool on the first run. [NOT VERIFIED on a Mac for this migration.]
- **Windows:** run `flash_otgw.bat` from a normal Command Prompt or PowerShell in the unpacked folder.

## Where to ask

Post in the beta channel or open a GitHub issue, with the output of the tool and the content of `device/info`. Do not paste your `settings.ini`: it holds passwords.
