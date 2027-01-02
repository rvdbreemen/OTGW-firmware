---
id: TASK-4045
title: 'Treat a modulation outside 0-100 as unknown in gas use, self-tune and capacity'
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-01T20:28:00Z'
updated_date: '2027-01-02T18:46:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
field_updated_at:
  content: '2027-01-02T17:37:00.197Z'
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 20:23 (GitHub #758, Immergas): modulation can be outside 0-100 (e.g. -100 at TP=0 and 126 at TP=80). In 2.x code: 126 counts as full capacity (SATcontrol.ino:7081-7083); -100 can give negative gas use on MQTT (:6838-6839); the self-tune curve uses it (:3768-3772); CS only via solar gain (off by default). Task: treat modulation outside 0-100 as unknown in gas use, self-tune and capacity. Self-tune/solar gain are SAT behaviour -> put to Sergeant D first. See TASK-4044 and register entry 728.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After Sergeant D's answer to Q-IM17, SAT treats a relative modulation outside 0-100 according to the chosen option in power/energy, capacity, self-tune, boiler status/reliability and the boiler-does-little rule; a host test is red on the old code. (The non-SAT fixes, MQTT gas consumption never negative and the faithful raw display, are split to TASK-4074 and do not block this task.)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (OMP-architect, op coordinator-opdracht): nieuwe veldevidence uit GitHub #758, comment 8312326833 (smoth90, 2027-01-02T17:18:12Z, https://github.com/rvdbreemen/OTGW-firmware/issues/758#issuecomment-8312326833; maintainer-ack 8312579164). Capture: otgw-log-2027-01-02T17-10-19.txt (attachment https://github.com/user-attachments/files/37107457/otgw-log-2027-01-02T17-10-19.txt, 994.476 bytes, 12.084 regels; lokale kopie OTGW-field-data/_evidence/gh758_2027-01-02_smoth90_otgw-log-2027-01-02T17-10-19.txt). Setup: firmware 1.7.10 + PIC 6.8, Immergas Victrix Tera 28. Twee sessies in een bestand: regels 6-10083 (dec, CAR V2-thermostaat, 4940 Thermostaat-regels, 0 R/T-frames voor TSP 12) en regels 10084-12084 (2 jan 18:02-18:10 lokaal, geen thermostaat: 0 Thermostaat-regels, 92 eigen R-frames met TSP 12, 90 daarvan herhalingen van ~elke 5 s; HA SAT-integratie 5.2.2). GEVERIFIEERD IN DE CAPTURE rond de wijziging van parameter 12 (tijden lokaal): 10331 18:03:03.537890 Write-Ack 12=80; 10333 18:03:04.539479 Read-Ack 17 RelModLevel=126.00%; 10349 18:03:07.529642 Write-Ack 14 MaxRelModLevelSetting (100); 10372 18:03:13.629979 R 12=0; 10373 18:03:14.506108 Write-Ack 12=0; 10390 18:03:17.637211 R TSet=59.00 C; 10395 18:03:20.498942 Read-Ack 17=-100.00%; 10410 18:03:22.629188 R 14 MaxRelModLevelSetting=0.00%; 10411 18:03:23.490678 Write-Ack 14=0. Flow 60 C, vlam aan. FEITEN UIT DE HELE CAPTURE: sessie dec heeft 186 van de ID17 Read-acks op 105.00% (en verder normale 0..100-waarden); sessie 2 jan heeft 31 ID17 Read-acks en alle 31 zijn buiten 0-100: -100.00% (27x) en 126.00% (4x), geen enkele normale waarde. BOORDOORDEEL: (1) ID17 flipt naar -100 op 18:03:20.498942, 2,131 s VOORDAT de gateway ID14=0 aanvraagt (18:03:22.629188) en 2,992 s voor de Write-Ack van 14=0 (18:03:23.490678), en 5,993 s na de Write-Ack van 12=0 (18:03:14.506108, 6,869 s na R 12=0) -> in deze capture volgt ID17 boilerparameter 12 (TSP 11:12), niet ID14. De TSet-wijziging 58->59 C (18:03:17.637211, 2,862 s voor de flip) is niet de oorzaak: in de jan-1-reeksen van de issue flipte ID17 terwijl TSet 56 C bleef en flow/vlam constant bleven. (2) De ketel zendt deze waarden zelf: sessie dec (CAR V2, geen param-12 writes) geeft dezelfde ruwe patronen (105=0x6900, 126=0x7E00, -100=0x9C00) en sessie 2 jan (alleen SAT-integratie, geen thermostaat) ook; de f8.8-decodering in 1.7.10 (en onze weergave) is correct; -100.00% is de getrouwe weergave van 0x9C00. (3) Voor TASK-4045: buiten 0-100 is 'unknown' voor gasverbruik, self-tune en capaciteit; niet clampen naar 0/100 voor regel/verbruik (126 als 100% capaciteit telt nu in SATcontrol.ino:7081-7083 en -100 geeft negatief gasverbruik op MQTT). De waarden coderen een boilerstatus (parameter 12 = 80/0), geen echte modulatie. (4) Weergave: getrouw tonen (-100.00%, 126.00%) is correct; de optionele '0% tonen met ruwe waarde in het log'-schakelaar van smoth90 is een aparte UI-keuze, niet nodig voor deze taak (Robert beslist of die ooit komt). (5) Zijopmerking: de herhaalde TP=11:12-writes (92 in 8 min) zijn de HA SAT-integratie, niet onze firmware; vergelijk onze eigen TP-writes voordat je dat overneemt. (6) Open voor Sergeant D (SAT-gedrag, AC1): wat betekenen -100/126 precies in het Immergas CAR V2-protocol (minimum-vermogen/protocol-mismatch), en bevestigt hij 'buiten 0-100 = onbekend' voor SATs gasverbruik/capaciteit/self-tune; de markeringsvraag (weergave) kan apart naar Robert.

2027-01-02 (OMP-architect, coordinator 17:33): split. Non-SAT parts that are wrong now go to TASK-4074 (MQTT sat/consumption and sat/consumption_dhw never negative/above max at -100/126; raw ID17 display stays faithful; no SAT control/self-tune/power/capacity/status change there). This task keeps only the SAT behaviour question and waits for Sergeant D's answer to Q-IM17 (draft OTGW-field-data/_comms/q_im17_relative_modulation_draft_20270102.md): A outside 0-100 = unknown, SAT does not use the reading for power/energy, gas consumption, self-tune, boiler status or capacity and keeps the last valid value or waits for the next valid one (advice); B clamp to 0-100 (-100=0%, 126=100%); C raw (-100 below minimum, 126=126% capacity). Current dev line numbers for the SAT uses (the line numbers in the 2027-01-01 description are from an older dev): satUpdatePowerEnergy clamp SATcontrol.ino:7104-7107 (126 -> 100% capacity, negative -> 0/min); sat/consumption formula :6861-6862 (non-SAT, TASK-4074); satGetActualModulation() :3790-3794 casts float to uint8_t (negative out of range UB; 126 -> 126) used for the self-tune input :10221; satUpdateModulationReliability() :7404 (skips NaN/negative, accepts 126); satUpdateBoilerStatus() :1165 (modulation used for status); boiler-does-little rule :9177 (modulation <= 20% while flame on); self-tune min-mod exclusion :7957 (!(relMod > minMod)). Optional 0% display is a UI choice for Robert, kept separate and not asked now.

2027-01-02 18:22 (smoth90 capture, audited): the boiler reports 105% for 5.5 min (186x, 21:02-21:07), flame+CH on, in a session without TSP12 traffic, supply already above setpoint (48->51 at 47); out-of-range therefore does not depend on parameter 12 alone. Falls under Sergeant D's running answer on the treatment outside 0-100 (Q-IM17); no new question.

2027-01-02 18:44 (entry 759, Q-IM17b): Sergeant D: the values -100..126 are an Immergas issue, not ours; no TP tweak (entry 233 cap 80 stays, no TP task). Our decision A: SAT/consumption treat a relative modulation outside 0..100 as invalid/unknown; sat/power that counts 126 as 100 is corrected here; no Immergas condition; raw display faithful (TASK-4074 point 1, ADR-441). Scope narrowed to SAT use outside 0..100 and the sat/power 126=100 correction.
<!-- SECTION:NOTES:END -->
