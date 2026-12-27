---
id: TASK-3738
title: >-
  SAT: test setting "After a heating stop", continue in PWM or start in
  continuous
status: In Progress
assignee: []
created_date: '2026-12-23T11:42:31Z'
updated_date: '2026-12-27T08:04:29Z'
field_updated_at:
  content: '2026-12-27T08:04:29.794Z'
  status: '2026-12-27T08:04:29.794Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3705000
workflow_history:
  - at: '2026-12-24T11:53:41Z'
    checked: {ac: [8]}
  - at: '2026-12-27T08:04:29Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A temporary setting to compare both behaviours after a full heating-off (cold cutoff, all valves closed, summer simmer). Robert, 2026-12-23 12:31: "Kan je het een instelling maken hoe je terugkomt na het stoppen? Dus of je terugkomt in PWM of Continous mode, zodat we het kunnen testen?"
Default = the present behaviour (entry 593, ADR-323), so that decision stays in force for everybody who does not touch the setting. A gateway restart keeps coming back in continuous (entry 594).
Robert, interactive 2026-12-23 12:34: "ja, 2.0.0 na RC1 en NEE gaat niet langs Sergeant D." So no question to Sergeant D and no post about it. Start after RC1.
Starting points in the code: satPwmPauseOnHeaterOff() SATcontrol.ino:1954, satPwmResumeAfterHeaterOff() :1989, pause calls :9065 (fault stop), :9119, :9137, :9392.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The SAT settings page, group "Burner cycling (PWM)", has "After a heating stop" with "Continue in PWM" (default) and "Start in continuous"; also in REST and MQTT settings, saved across a restart, and a settings file without the key gives the default
- [ ] #2 With the default, a host test on the real code shows the same sequence as before the change for all seven stops
- [ ] #3 With "Start in continuous", a host test on the real code shows that after each of the seven stops the first heating start runs in continuous, and that the hourly start counter is kept
- [ ] #4 The tolerance-band stop, a hot-water draw and a gateway restart behave the same in both settings (host test)
- [x] #5 The plan states what the setting does for the fault stop and the three hand-backs (ADR-338, ADR-347, ADR-371), and Robert has confirmed that choice before code
- [ ] #6 The SAT status or log shows which setting was used at a resume, so that a recording can be split per setting
- [ ] #7 The manual says that it is a test setting and how to compare: same boiler, a few days per setting, number of starts, burn length, room temperature
- [x] #8 A follow-up task to choose one behaviour and remove the setting exists before the stable release notes are written
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
register entry before code, after AC5 is answered; the register push needs Robert's yes

Scope for AC5, Robert, typed in the coordinator session, 14:38 local 2026-12-23 (register entry 697, option C, all stops): "De nieuwe instelling moet het mogelijk maken dat een gebruiker ipv PWM na een stop, zelf kan kiezen voor Continue. Dat moet dan voor alle stops gelden, daarmee bepaal je dus alleen het gedrag na een stop. Default is PWM, en de keuze van de gebruiker kan continue zijn. Dit ga je NIET voorleggen aan SergeantD. Dit moet een experimentele instelling zijn." So seven stops: cold cutoff, all valves closed, summer simmer, boiler fault stop, and the hand-backs for a missing outside temperature, a missing flow temperature and an OpenTherm loss. Nothing changes during a stop. The default must be proven unchanged for all seven. Label it experimental in the web UI and the manual. Proposed ADR-374 holds the design; it waits for Robert's acceptance.

2026-12-24: AC2 and AC3 count all seven stops. Robert, interactive in the coordinator session, 12:33 on 2026-12-24: "Ja, zeven stops (Recommended)". The seven, from ADR-374 (section Terms): cold cutoff, all valves closed, summer simmer, the boiler fault stop, and the hand-backs to the thermostat for a missing outside temperature, a missing flow temperature and an OpenTherm loss. Old text of AC2: With the default, a host test on the real code shows the same sequence as before the change for the three full heating-off paths Old text of AC3: With "Start in continuous", a host test on the real code shows that after each of the three paths the first heating start runs in continuous, and that the hourly start counter is kept

AC8 (otgw-docs, 2026-12-24): the follow-up task is TASK-3816, milestone 2.0.0.

Robert, interactive in the coordinator session, 2026-12-27, to the question what to do with this task, which is not in RC4: "Toch in 2.0.0" (08:49), and on the order: "RC4 nu, daarna RC5 (Recommended)" (08:50). So it stays in 2.0.0 and goes into the next candidate (RC5). The three days of the stable run start again on RC5. It is built and tested as beta.1016 according to the coordinator; its criteria are ticked when the evidence is in and the code is on dev.

beta.1019 (note of otgw-dev, 2026-12-27). Robert, interactive in the coordinator session on 27 December, on the question 2.0.0 or 2.0.1 (relayed by the coordinator, 08:57): "Toch in 2.0.0". It goes into RC5. The code is of the SAT session (bdd14cfe9, beta.864), carried over to beta.1014 by otgw-dev-2 (cd2ba347e, beta.1016) and now on the code of RC4 (beta.1017) with the same lines.

What it does. The setting "After a heating stop" (SATafterstop, default 0) is read in one place, satPwmResumeAfterHeaterOff(), at the end of the pause. 0: SAT goes on in PWM after its off time, as before. 1: the first control tick with heating on changes to continuous and that same tick sends the continuous setpoint. The hourly start counter is kept. During the stop nothing changes. Register entry 697, ADR-374.

Evidence. tests/test_sat_after_stop_3738.py compiles the real SATcontrol.ino: 9 tests green, one of them with wrong variants that must fail. #2: test_default_is_the_same_as_before_for_all_seven_stops. #3: test_continuous_after_all_seven_stops. #4: test_other_pauses_are_the_same_in_both_settings. #1 without the restart: test_settings_whole_number_3782.py, tests/webui/sat-after-stop-3738.test.mjs, tests/webui/sat-after-stop-page-3738.test.mjs (browser). #6: the log lines at the stop and at the end of it, after_stop in the SAT status and sat/after_stop. #7: manual, chapter 5 (English and Dutch). otgw-dev-2 ran 149 test files that name the changed functions on cd2ba347e: all green, 4 tests skipped.

Not proven yet. Nothing has run on a gateway: that the setting is still there after a restart and that a settings file without the key gives 0 (#1), and the log lines on a real gateway (#6). Request: OTGW-field-data/_comms/bench-request-3738-after-stop.md. The static RAM and the size of the image are not measured yet.
<!-- SECTION:NOTES:END -->
