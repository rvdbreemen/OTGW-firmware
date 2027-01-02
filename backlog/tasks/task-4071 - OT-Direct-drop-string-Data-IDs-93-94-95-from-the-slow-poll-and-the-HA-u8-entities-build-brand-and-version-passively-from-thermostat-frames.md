---
id: TASK-4071
title: >-
  OTGW32/OT-Direct identity: read 93/94/95 + 2/126 + 3/127 (passive 15 min, then
  active), expose everywhere
status: In Progress
assignee:
  - '@claude-dev'
created_date: '2027-01-02T15:04:53Z'
updated_date: '2027-01-02T20:45:12Z'
field_updated_at:
  content: '2027-01-02T20:45:12.969Z'
labels:
  - firmware
  - otgw32
  - privacy
milestone: 2.2.0
dependencies: []
priority: medium
type: bug
ordinal: 3917000
workflow_history:
  - at: '2027-01-02T15:05:37Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's final 93/94/95 plan (entries 744-758, 2027-01-02). First build (OTGW32 / OT-Direct identity + strings; no WebUI table, no bus takeover, no PIC in this task). After a reboot everything shows Unknown, not seen / not_read_yet (no old values). ID 3 is asked directly after the start. 15 min passive (no other own questions) with passive capture of ID 2/126 (T WRITE-DATA) and 3/127 and 93/94/95 (request-answer pairing); then active: read 127 when missing; 3 and 127 again once a day; 2/126 passive only, never forced (not in master mode); strings 93 then 94 then 95 conform OpenTherm spec v4.2 5.3.2 (index 0 -> length -> end probes L+1 and L -> missing 1..L-1; cap 50; min 93>=2 94>=2 95>=1; printable ASCII; counter boiler reject; both end probes before publishing; retries 10/20/40/80 max 5; cap 160; statuses; PM= manual). Active read starts ~15 min after boot (<=30 min; duration free). Gateway fair-turn rule + cache answer route (one-time MsgID 28/25 sec <=30 s) and master 1/10s after the first round behind commands/MsgID 0/25. No estimate of the thermostat from its pattern of IDs: that is TASK-4080. Outputs: REST (identity + /api/v2/messages/93|94|95 text/text_status), MQTT decoded + raw otmessage (all frames), HA 3 diagnostic text sensors Boiler Brand/Brand Version/Brand Serial Number + identity, remote telemetry all frames unchanged incl. 95 (no masking/skipping, contiguous sequence), local OT log; initial state Unknown, not seen; tests red/green; docs MQTT/HA/openapi/privacy. Owner @claude-dev; milestone 2.2.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a reboot identity shows Unknown, not seen / not_read_yet; no old values are shown.
- [ ] #2 15 min passive phase (the only own question is ID 3) captures ID 2/126 (T WRITE-DATA), 3/127 and 93/94/95 by request-answer pairing.
- [ ] #3 ID 3 is asked directly after the start. The active phase starts after the 15 minutes and within 30 min after boot, and reads 127 when it was not seen yet. Both follow criterion 8; 2/126 is never forced.
- [ ] #4 Strings 93, 94, 95 are read conform OpenTherm spec v4.2 5.3.2 (index 0 length, end probes L+1 and L, cap 50, printable ASCII, counter boiler reject, max 5 retries, cap 160, statuses).
- [ ] #5 Gateway fair turns and cache answer route (one-time MsgID 28/25 sec <=30 s); master 1/10s after first round. No estimate of the thermostat is built.
- [ ] #6 REST, MQTT (decoded + raw otmessage), HA 3 diagnostic text sensors, remote telemetry (all frames incl. 95, contiguous) and local OT log show brand, version and serial.
- [ ] #7 Tests red on old code and green on the change; docs MQTT/HA/openapi/privacy updated.
- [ ] #8 IDs 3 and 127 are out of the 10-minute OT-Direct table. In each boot the gateway asks each one until two answers are equal, so that one damaged frame never becomes a brand. Unknown-DataID counts as an answer, Data-Invalid does not. While the boiler is silent or the answers differ, the wait between two tries doubles from 10 s up to at most 600 s. After that it asks again once a day, after a change of mode (gateway, master, loopback) or GW=R has cleared the kept answers, and when a later answer differs from the kept one. What used the repeated answer before is listed in the notes, and it still works.
- [ ] #9 The MQTT values of 3 and 127 are not retained. They are published again when MQTT connects for the first time after a start of the gateway, when Home Assistant reports "online", and after a long outage of the broker together with the announcement of the entities.
- [ ] #10 The consent text of remote telemetry names the serial number of the boiler and CONSENT_VER_CURRENT goes from 1 to 2, in the same build that first records MsgID 95. A gateway whose user said yes to version 1 sends nothing until the user answers once more; a No stays final. Robert approved the new text before it landed. The two changed sentences get new keys in the language packs, so an older pack never shows the old text with version 2. Tests cover both states and an older pack
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (coordinator + Claude-dev review): AC6 (optional one-shot) split to TASK-4072, waits for Robert's answer; assignee @claude-dev, Claude-dev-22 reviews. Passive pairing counts the gateway's own R-frame request (PM=93/94) as paired request. ID 95 stays out of structured outputs, HA, MQTT decoded, REST, dashboard API and remote telemetry; the recorder keeps its frame sequence: mask the data word or skip before a sequence number is assigned, never drop after numbering (RemoteTelemetryDevice.h:915 ff; debug lines via the tee filtered the same way). Manual PM=95 keeps working for the local user with the answer only in the local log (not refused).

2027-01-02 (coordinator 16:20): HA discovery gets two diagnostic text sensors Boiler Brand and Boiler Brand Version, announced only when the complete text arrived; AC2/AC3 updated.

2027-01-02 16:43 Robert DM 1588960385300561994 (17:41 local): 'Taak 4071: goed dat je het omgebouwd hebt naar passief. Echter: het moet tenminste 1x en na de reboot binnen 30minuten uitgelezen worden.' Addition to TASK-4071 (ADR-440, passive 93/94): read brand and version at least once, and within 30 minutes after a reboot.

2027-01-02 (Robert DM 1588960385300561994, 17:41 local, entry 743): 'Taak 4071: goed dat je het omgebouwd hebt naar passief. Echter: het moet tenminste 1x en na de reboot binnen 30minuten uitgelezen worden.' Requirement: 93 and 94 are read actively at least once per boot and within 30 minutes after every reboot when the complete texts are not already present from passive frames; never 95; free scheduler turns only (master mode and gateway free slots; never pre-empts a thermostat frame); asks index 0..position HB inclusive (cap 49); stops on data-invalid/UNKNOWN-DATAID/timeout; retries until complete or refused; no periodic repeat; status shows not read yet beyond 30 minutes and continues at the first free turn. TASK-4072 (optional one-shot, default off) is folded into this task and can be closed as superseded. Open question in ADR-440: whether pre-empting a thermostat frame is allowed when no free turn appears within 30 minutes (advice: no).

2027-01-02 16:46 Robert DM 1588961258282029240 (17:46 local): 'Lees de specificatie van OpenTherm en kijk hoe je de 95 moet uitlezen. Doe me een voorstel voordat je ook maar iets doet.' Read the OpenTherm specification and propose how to read ID 95 before doing anything (ID 95 changes on hold).

2027-01-02 18:03 Robert DM 1588980988887830570 (19:03 local): 'Akkoord met deze verdeelregel. Je mag er ook langer dan 30min over doen. Het proces moet na 30min van de reboot starten.' Agreed with the distribution rule; the read may take longer than 30 minutes; the process must START within 30 minutes after the reboot.

2027-01-02 19:04 Robert DMs (BlueFlame): (1) 1588981284300922914: 'De uitkomsten van 93 + 94 MOET wel degelijk in remote telemetry, home assitant, etc. komen.' (93/94 do go into remote telemetry, HA, etc.; 95 never); (2) 1588981319067639866 'Ja, dat klopt.' (process starts within 30 min after reboot; reading may take longer); (3) 1588981418057400351 'Ja, mee eens.' (cache answer route for the 2 of 7 without a free turn, only for this read after start).

2027-01-02 19:05-19:07 Robert DMs (BlueFlame): (1) 1588981634592538737: design for reading 93/94/95 as a whole conform the OpenTherm spec requested; (2) 1588981804784816212: 'Je mag niets coden rond msgid 93/94/95 zonder mijn go. Ik wil eerst een duidelijk plan.' Nothing may be coded around 93/94/95 without his go; plan first; (3) 1588981855338893444: 'Ja, ik wil 95, ook in remote telemetry, home assistant en MQTT.' 95 IS wanted everywhere; '95 never' is withdrawn; (4) 1588982126886391871: OTGW32 first; taking over the bus as Master to speed up is allowed.

2027-01-02 19:25-19:26 Robert DMs: (1) 1588986607891910768: full intent for 93/94/95 + 2/126 + 3/127 (safe passive phase -> active read; everything in MQTT/HA, REST, Remote Telemetry; after reboot 'Unknown, not seen.'; recognition in WebUI + backend dashboard; complete proposal first 2/126+3/127 then 93/94+95; PIC and OTGW32; temporary Master mode allowed); (2) 1588986768068448538: carry out the dashboard rollout now.

2027-01-02 19:27 Robert DM 1588987125553168659: serial number 95 plus the expansion of brand/version/serial in the statistics belong in the dashboard plan, as part of the read of 93/94/95, 2/126, 3/127.

2027-01-02 19:38 Robert DM 1588989828299624550: points 1-5 approved (complete proposal; 15 min passive; cost of brand table in firmware or LittleFS known first; thermostat passive, boiler ID active, heuristic default ON; bus takeover quietly); points 6-8 missing in the DM and must be resent.

Milestone 2.2.0 by OMP-Coordinator, 2027-01-02 19:58: the field still said 2.1.0.

Robert, typed in the coordinator session on 2027-01-02 at 20:07: "De werkwijze van hoe 3 en 127 uitgelezen worden in de OTGW32 modus is overgenomen van een ander. Dat patroon mag je alleen handhaven als het zinvol is, het lijkt mij overbodig om statische gegevens elke 10minuten opnieuw uit te lezen overigens." So criterion 3 now says once per boot, and criterion 8 is new. OMP-Coordinator made it: once after the start, and out of the periodic table. To check while building: every user of the cached answers of 3 and 127, and the turn times of ADR-378, because the table gets shorter.

Robert, Discord DM 1588999759085965457, 2027-01-02 20:17: "A." His answer to the question whether a thermostat without ID 2 gets an estimate (DM 1588996864227807374): A is not to build it now, and to keep it as a separate task for later. The estimate is out of the description and of criterion 5; it is now TASK-4080.

Criterion 8 changed on 2027-01-02 at 20:36, decision of Claude-dev passed on by OMP-Coordinator: the exception for a change of mode and GW=R, asking until there is an answer, and publishing again on MQTT. To settle while building: which restart the last one means (gateway, broker or Home Assistant), and how long the gateway waits between two tries when the boiler stays silent.

Waits for the yes of Robert, criteria 2 and 3 not changed. Proposal of Claude-dev: ask ID 3 once directly after the start, and ID 127 after the 15 minutes. Reason, checked in the code: with the manufacturer on Auto, SAT takes the brand and its special settings from ID 3 (OTGW-Core.ino:3533, SATcontrol.ino:281), so without this SAT can run up to 15 minutes without them. OTDirect.ino:891 also uses the answer on ID 3 to see whether a boiler is present. Robert approved 15 minutes without own questions (DM 1588989828299624550), and the proposal he approved says that 3 and 127 are asked only when they have not come by after 15 minutes (DM 1588987811426603164).

Criterion 8, second change on 2027-01-02 at 20:38, from Claude-dashboard-builder and Claude-dev through OMP-Coordinator: two equal answers, and a weekly repeat so that the value on the dashboard does not run out after the 30 days of ADR-302. The weekly repeat is their reading of "alleen handhaven als het zinvol is" (Robert, 20:07); Robert has been told "once after the start" and has not seen the weekly repeat yet.

Claude-dev, 2027-01-02 20:44: answers on the two open points, now in criteria 8 and 9 (criterion 9 is split off from 8). Criterion 3 no longer says "once per boot", so that it agrees with criterion 8. The wait before ID 3 is a fixed number in the code; it stays at 15 minutes until Robert has answered.

Robert, Discord DMs of 2027-01-02, 20:44 and 20:45, on the question about ID 3 and the weekly repeat (DM 1589006052047720619). 1589006474678509770: "het mag vaker dan 1x per week, 1x per dag is just fine." 1589006565078339840: "en ja, de gatway mag ID 3 direct naar de start gelijk opvragen." 1589006649530646720: "zodat je zo snel mogelijk de ketel kan herkennen." So criteria 2, 3 and 8 and the description now say: ID 3 directly after the start, 127 after the 15 minutes, and both again once a day. This closes the point that waited for him.

Robert, Discord DM 1589015673135435971, 2027-01-02 21:20: "A", to the question of DM 1589012446469685328. A there is: "het serienummer in de toestemmingstekst noemen en de tekstversie naar 2 ophogen: iedereen die ja zei krijgt de vraag een keer opnieuw en tot het antwoord stuurt die gateway niets (tijdelijk minder units in het dashboard)". Brand and version (93 and 94) were not part of the question. This is criterion 10. The mechanism exists: RemoteTelemetryPolicy.h consentCurrent() and askAgainForConsent(), so only the number and the text change. The tests test_location_devicerecord_3341.py and test_location_setting_3341.py expect version 1 and change along. The exact wording still goes to Robert.

The text of consent version 2 is approved. Robert, Discord DM 1589017478225338460, 2027-01-02 21:28: "Ja", a reply to DM 1589017138910199892 (the reply field was read through the API by OMP-BlueFlame). Two changes in the English text, the rest stays word for word:

1. dlg_sent, after "flame on or off)": ", the brand, version and serial number of your boiler when it reports them". 2. dlg_masked, last sentence: "The data is pseudonymous, not anonymous: the ID, the serial number of your boiler, the rounded location and the times your heating runs can together point to one household."

Any other wording needs a new yes of Robert. Criterion 10 stays open until the code with the text, the version and the tests is there.

Criterion 10, new keys (found by Claude-architect, checked in the code): the web page may load a language pack of another release (v2.js, i18nRemoteTags() and loadRemotePack()), t() takes a text from the pack before the built-in English one, and all 21 packs hold a copy of the English dlg_sent and dlg_masked. With the same keys somebody could say yes to version 2 while reading the old sentence.

The six raw sensors of 93, 94 and 95 stay, next to the three text sensors. Robert, Discord DM 1589020530449584230, 2027-01-02 21:40: "A", a reply to DM 1589020402167058657; his own question before it, 21:37 (DM 1589019774766293056): "Waarom laten we niet de waarden van 93, 94 en 95 gewoon staan als sensoren. Dat is onze ruwe aanpak, naast de nieuwe tekst sensoren." So the clean-up of those six entities and topics leaves the code. His yes to ADR-440 (21:33, DM 1589018782691627291) holds with this change.
<!-- SECTION:NOTES:END -->
