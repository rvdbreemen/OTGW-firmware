---
id: "ADR-439"
title: "SAT stops when an outside controller no longer confirms it, if the user asks for that"
status: "Accepted"
date: "2026-12-31"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
topics:
  - "sat"
  - "external controller"
  - "fail-safe"
  - "mqtt"
  - "rest api"
aliases:
  - "GH #757"
  - "TASK-3986"
  - "SAT confirmation timeout"
components:
  - "SAT outside confirmation"
symbols:
  - "satHandleEnabled"
  - "satDisable"
  - "satMqttFallbackStep"
  - "satRestartStep"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-439 SAT stops when an outside controller no longer confirms it, if the user asks for that

## Status

Accepted, 2026-12-31.

## Status History

```yaml
status_history:
  - date: 2026-12-31
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-31
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Accepted by Robert on 2026-12-31: answer A to question Q39 (direct message 1588097659112136715), \"Akkoord\" to the points made more precise (1588107486295105567), \"Akkoord\" to the three additions (1588107659142500395) and \"A\" to question Q39b about the same three additions (1588108104946679930): a confirmation with the setting at 0 is accepted while SAT is on, the block after a stop ends when the setting goes to 0, and the setting has no MQTT command. The full form of the MQTT topic was added after his remark in the same messages."
    changed_via: adr-kit lifecycle
```

## Context

Terms: SAT (Smart Autotune Thermostat), the heating control in the firmware; PIC (programmable interface controller), the chip on the Original OTGW (OpenTherm Gateway); OT-Direct, the part of the firmware that talks OpenTherm itself on the OTGW32; MQTT (Message Queuing Telemetry Transport), the message protocol that Home Assistant uses; REST (Representational State Transfer), the web interface for programs. `CS=` sets the flow temperature, `CH=` switches central heating on or off, `MM=` limits the modulation. "Hand back" means that SAT sends `CS=0`, `CH=1` and `MM=T`, so that the thermostat decides again. "Entry" is a numbered decision in the SAT register.

In GH #757 a user describes a house with several zones. An outside controller keeps the schedules and sends the target temperature to SAT and to the radiator valves. A wired thermostat stays connected as a backup. When that controller stops, SAT goes on with the last target for as long as the gateway runs. The user asks for an option: the controller confirms now and then that SAT must go on, and when the confirmations stop, SAT hands back to the thermostat, says why, and stays off until somebody switches it on.

The PIC already has such a rule for a plain `CS=` of 8 °C or higher: it expires when nobody repeats it. SAT hides that rule, because SAT repeats `CS=` itself (`satPicCSKeepalive()`), whether or not the outside controller still lives.

What the firmware does today, at c36d85f62 in `src/OTGW-firmware/`:

- **Nothing tells SAT that the controller is gone.** A working MQTT connection only says that the broker is there. The setting `SATmqttfallback` works the other way round: SAT is switched on when MQTT is lost (`satMqttFallbackStep()`, `SATcontrol.ino:9155`).
- **SAT pauses and resumes by itself** when OpenTherm, the outside temperature or the flow temperature is missing (`satOtLinkStep()`, `satRestartStep()`; entries 79, 121 and 472). A safety trip stops SAT until somebody switches it on, but a restart of the gateway forgets the trip (`initSAT()`).
- **A retained `enabled` message is obeyed.** `satHandleEnabled()` (`SATcontrol.ino:4543`) does not look whether the broker kept the message. The gateway connects with a clean session (`MQTTstuff.ino:1763`), so it gets every retained message again after each reconnect.
- **Who may switch SAT on:** over REST everybody on the network, or only who knows the password when one is set (the check for every POST in `processAPI()`, ADR-056); over MQTT everybody whom the broker allows to write the topic.

## Decision

SAT gets an optional confirmation timeout, off by default. When it is on and no fresh confirmation arrives in time, SAT is switched off as if the user did it, the reason is shown, and only somebody who switches SAT on brings it back.

### The setting

1. `SATconfirmtimeout`, in whole minutes. 0 is off and is the default: nothing changes for anybody who does not use it. Other values are 2 to 240. A value of 1 becomes 2, a value above 240 becomes 240.
2. The manual advises 15 minutes, and a controller that confirms every 5 minutes. A restart of Home Assistant or one lost message then does not stop the heating.

### The confirmation

3. There are two ways: `POST /api/v2/sat/confirm` without a body, and the MQTT topic `{TopTopic}/set/{UniqueId}/sat/confirm` with the payload `1`. That is the form of every SAT command (`docs/api/MQTT.md`), for example `OTGW/set/otgw-AABBCCDDEEFF/sat/confirm`; this ADR writes it short as `set/<node>/sat/confirm`.
4. **Only this message counts.** A new target, a repeated `enabled`, a room temperature, a working MQTT connection or an open web page is no confirmation. They can all go on while the controller no longer decides anything.
5. **Only a fresh message counts.** A retained message is refused and logged. The gateway knows such a message by the mark that the broker puts on it. A message that is sent as retained while the gateway is already connected arrives without that mark, so its first delivery counts as fresh; the repeats after a reconnect do not. The time counts from the moment of arrival, on the clock that starts with the gateway (`millis()`), so a correction of the date and time does not matter.
6. **Who may confirm:** exactly who may switch SAT on. Over REST the password of ADR-056 applies, over MQTT the rights on the broker. The gateway does not know who the sender is. With two controllers, each of them keeps SAT going.
7. There is no minimum interval. A confirmation that comes early only starts the period again. It writes nothing to flash and publishes nothing, so a controller that confirms often costs little.
8. A confirmation never switches SAT on. While SAT is off, REST answers 409 with the reason, and MQTT logs one line. While SAT is on and the setting is 0, a confirmation is accepted and the answer says that the timeout is off, so that a controller does not think that it is guarded.

### The period

9. A full period starts when the gateway starts with SAT on, when SAT is switched on, when the setting goes from 0 to another value, and at each confirmation. After a restart the 60 silent seconds of point 11 are part of the period. A change from one value to another keeps the time of the last confirmation.
10. The period runs on while SAT is on, also while SAT has handed back for another reason (OpenTherm, outside temperature, flow temperature), after a safety trip, and during hot water. A missing measurement says nothing about the controller.
    The rule does not apply when `SATmqttfallback` has switched SAT on while `SATenabled` is off. The user chose that takeover for the time that MQTT is gone, and a controller on MQTT cannot confirm then. It ends when MQTT comes back. A confirmation over REST gets 409 during it.
11. **After a restart of the gateway SAT waits for the first confirmation.** This applies when `SATenabled` was on when the gateway started. When somebody switches SAT on later, point 9 applies: a full period and no wait.
    - The first 60 seconds stay as they are today: SAT sends nothing (entry 388). A confirmation in that time counts, and then there is no hand-back for this rule.
    - Without one SAT hands back once after those 60 seconds, also when its stored state is valid. Today it does not hand back in that case (entry 129).
    - While it waits, SAT sends no heating commands and no room setpoint of its own. With `SATpushsetpoint` on, the `TC=` that goes out at the start today waits for the first confirmation too. Otherwise the backup thermostat would get the old target of SAT.
    - **The frost guard works during the wait**, as during the other hand-backs. The code of today would hold it back (`SATcontrol.ino:3441-3443`): SAT counts as in control while it is on and none of three flags is set. The hand-back of the wait must count there too.
    - **A boiler fault wins over the wait**, as over the other hand-backs (ADR-344): SAT sends the fault stop, `CS=10` and `CH=0`. When the fault is gone and there is still no confirmation, SAT hands back again. The period runs on during the fault.
    - When the confirmation comes, SAT starts with the rules for a restart that exist today. If none comes within one period, point 12 applies. Otherwise a gateway that restarts often would keep SAT going without a controller.

### When the confirmation does not come

12. The loop task switches `SATenabled` off through the normal setting. This is stored, so it is still off after a restart. All rules for a switch-off by the user apply:
    - the hand-back goes out once; `SH=` and `SW=` go back to their old values and a pushed room setpoint is cleared (entry 240);
    - when SAT had already handed back for OpenTherm, the outside temperature, the flow temperature or the wait of point 11, it is not sent a second time. `satDisable()` knows the first three today; the wait is added. After a safety trip it is sent once more, as at a switch-off by the user today. That does no harm;
    - the PIC gets no more `CS=` from SAT, so a fault stop that runs at that moment ends too, and the thermostat is in control while the fault lasts (question 3);
    - the frost guard goes on with its rules for SAT switched off (ADR-379).
13. **No other command goes out.** Commands that SAT refused earlier (ADR-380) were not kept and are not sent now. After the switch-off the gateway accepts commands from outside again, as always with SAT off. A `CS=` then has the expiry of the PIC or of OT-Direct. One message changes its meaning then, as always with SAT off (ADR-248): a target on `set/<node>/sat/climate_target` goes to the thermostat as `TT=`. The gateway cannot see whether a person or the controller sent it, so for a live message this does not change. A retained message comes back after each reconnect, also when the controller is dead. While the setting is not 0 and SAT is off, a retained message on that topic is therefore refused and logged. The manual tells controllers to use `set/<node>/sat/target`, which only SAT reads.
14. **`SATmqttfallback` may not switch SAT on again** after this stop, also not after a restart. Otherwise a dead broker would first stop SAT and then start it. This block ends when somebody switches SAT on, or when the setting goes to 0.
15. **Switching on must be a new act.** While the setting is not 0, a retained `enabled` message that says "on" is refused and logged. A live message, the web page, the settings and REST work as today. The first delivery of a message that is sent as retained counts as live, as in point 5. A switch-on starts a new full period and clears the reason. When the setting goes to 0 while SAT is off, a retained "on" works again as today, so it can start SAT at the next reconnect. The manual says so. The setting gets no MQTT command of its own: a retained 0 would take the protection away at each reconnect.

### What the user sees

16. `/api/v2/sat/status` gets `confirm_timeout_min`, `confirm_state` (`off` when the setting is 0, `inactive` when SAT is off for another reason than this rule, `waiting` after a restart, `ok`, `expired`), `confirm_remaining_s` and `stop_reason` (empty or `confirmation_missing`).
17. MQTT gets the retained topics `sat/confirm_state` and `sat/stop_reason`, published on a change and with the usual repeat (ADR-111). Home Assistant shows a problem sensor for `expired`. The remaining seconds are not published.
18. The reason is stored with the settings, so the page still shows after a restart why SAT is off. The page has a button to switch SAT on.
19. SAT writes a line in its log at a stop, at a refused retained message, and when it waits or goes on after a restart. A normal confirmation gives a debug line only.
20. The page warns at the setting when no thermostat is seen on the bus: after a stop nobody asks for heat then, and only the frost guard is left. The setting is not refused.

## Decision Contract

### Must

- Judge the period in one place, on the loop task. The REST and MQTT handlers only note that a confirmation arrived, because they run on other tasks.
- Stop through `updateSetting("SATenabled", ...)`, so that there is one way to switch SAT off.
- Compare `millis()` values by subtraction, so that the wrap after 49.7 days does no harm. Read the time of the last confirmation first and `millis()` after it. In the other order a confirmation that lands between the two reads lies after "now", the difference is almost 49.7 days, and SAT stops because of a confirmation. If 0 means "none", store a real 0 as 1.
- Check a stop against the last confirmation at the moment of the decision. A confirmation that arrived before it wins, one that arrives after it does not bring SAT back.
- Keep two states for the wait after a restart: "SAT waits" and "the wait has handed back".
  - Only four things end "SAT waits": a confirmation, the end of the period, `SATenabled` going off, and the setting going to 0. An OpenTherm loss, a flash and a boiler fault do not end it. `satDisable()` also runs at an OpenTherm loss and at the start of a flash, so it must not clear this state. Otherwise SAT starts without a confirmation when OpenTherm is back.
  - "The wait has handed back" counts as a hand-back for the frost guard (the owner check at `SATcontrol.ino:3441`) and for `satDisable()` (the check for an earlier hand-back). Without it a house without heat has no frost guard for up to 240 minutes. The frost guard must look at this state and not at "SAT waits": it looks at a boiler fault only while SAT is in control, so in a cold room it would send `CS=30` against the fault stop.
- Let a boiler fault end the wait's hand-back and send the fault stop (ADR-344), and hand back again after the fault while there is no confirmation. The fault clears "the wait has handed back", as it does for the other hand-backs (`SATcontrol.ino:5259-5265`), and SAT goes on waiting. If that state stays set, a stop during the fault sends no `CS=0`, `CH=1` and `MM=T`, and the boiler keeps `CS=10` and `CH=0` with SAT off.
- Send the first hand-back of the wait as the boot decision does today, with `satSendRelease(false)` (`SATcontrol.ino:5222-5225`), and not through `satDisable()`. That one sets the PID (proportional-integral-derivative) controller to zero (`:5011`), and point 11 lets SAT start with its restored state. The hand-back after a boiler fault works as at the other gates.
- Hold back the `TC=` of the start until the first confirmation.
- Keep reading the flow temperature during the wait, as during the hand-back for a missing flow temperature. On a PIC board SAT asks for it itself with `PM=25` when the thermostat does not; that is a read, not a heating command. Without it the flow temperature counts as missing, 360 seconds after the start when none came in and 60 seconds after the last good value otherwise. SAT then hands back once more at the confirmation and starts later. A call of `satPm25PollStep()` in the wait is not enough: its own check (`SATcontrol.ino:2267`) must know that SAT waits. OT-Direct reads the flow temperature during the wait already; there only the status "no slot" (`:2246`) needs it. This is a technical choice of ours; it was not put to Sergeant D.
- Keep every path as it is today while the setting is 0, the handling of a retained `enabled` included.
- In a SAT simulation: the same period and the same stop, and no command on the bus.

### Must Not

- Count anything but the confirmation message as a confirmation.
- Resume SAT by itself after this stop.
- Use the safety trip for this stop: a restart forgets it.
- Send `CS=`, `CH=` or `MM=` for this rule in another way than the normal hand-back. The fault stop and the frost guard keep their own commands.

### Exceptions

- **During a flash** the control loop stands still, so no stop is decided. After an update of the gateway itself it restarts, and point 11 applies. After an upgrade of the PIC or a broken upload it goes on without a restart: the period has run on, a confirmation that came in meanwhile counts, and the first pass after the flash decides.
- **A boiler fault** does not delay the stop. It works like a switch-off by the user during a fault. This differs from the hand-backs of ADR-333 and ADR-344, where SAT stays on.

### Verification

Guideline-level (ADR-080): no gate of its own. Nothing is built and nothing has run. The tests below are the plan.

On a computer, on the real code:

- setting 0: the commands and topics are the same as before, with and without confirmations;
- a confirmation just before the end keeps SAT on; none gives one hand-back, `SATenabled` off and the reason;
- a target, a repeated `enabled`, a room temperature and a retained confirmation do not start the period again;
- a retained `enabled` after a stop does not switch SAT on; a live one does;
- after a stop a target on `sat/target` sends nothing to the bus;
- a stop during a hand-back, the wait included, sends no second hand-back; a stop during a boiler fault equals a switch-off then: `CS=0`, `CH=1` and `MM=T` once, and no `CS=10` after it;
- a boiler fault during the wait, and the period ends during that fault: the same three commands go out. With "the wait has handed back" still set this test fails;
- a boiler fault during the wait with the room at 5 °C and no thermostat that asks for heat: no `CS=30`;
- a restart with a valid stored state, then the first confirmation: SAT starts with the restored PID state;
- a setting of 2 minutes and a restart without a confirmation: the stop comes 2 minutes after the start of the gateway;
- OpenTherm lost for more than 30 seconds and back during the wait: SAT sends no `CS=` of its own and waits on, and the frost guard works again;
- SAT off when the gateway starts and switched on later: a full period and no wait;
- a confirmation that lands between the two reads of the time: SAT stays on;
- an upgrade of the PIC longer than the period, with a confirmation during it: SAT stays on; without one it stops at the first pass after it;
- a confirmation while the setting is 0: accepted, and the answer says that the timeout is off;
- frost during the wait: room at 5 °C, no thermostat that asks for heat: `CS=30` goes out. Without the new state this test fails;
- a boiler fault during the wait: `CS=10` and `CH=0`, with the other commands of the fault stop today (`MM=` with the configured maximum, ADR-347; a hot-water draw goes first); after the fault one hand-back, and the period did not start again;
- `SATpushsetpoint` on: no `TC=` during the wait, one after the first confirmation;
- a PIC board whose thermostat never reads the flow temperature, a wait of more than 360 seconds: `PM=25` goes out during the wait, and SAT starts at the confirmation without a hand-back for a missing flow temperature;
- a confirmation in the first 60 seconds after a restart: no hand-back for this rule;
- after a stop a retained `sat/climate_target` sends no `TT=`, a live one does;
- `SATmqttfallback` on and the broker gone: SAT stops and stays off, also after a restart; with `SATenabled` off from the start the takeover runs without a period;
- a restart without a confirmation: one hand-back, then the stop after one period;
- the wrap of `millis()` and a jump of the clock.

On a gateway, one of each board: the frame log shows the hand-back once, and after it the thermostat's own values reach the boiler. REST with a password: 401 without it.

In the field: the reporter of GH #757, or another tester with a wired thermostat, stops the controller on purpose. The recording shows the stop at the right time, the reason and the thermostat in control. Then the controller comes back, and SAT stays off until it is switched on.

## Alternatives Considered

- **Do nothing; the controller switches SAT off before it stops.** That works for a planned stop, not for a crash, and that is the case the user describes.
- **Take the MQTT connection or the last message as proof.** No change for the controller, but the broker can live while the controller is dead, and a sensor can go on sending while nobody decides. The user says this in the request too.
- **Pause SAT and resume at the next confirmation,** like the hand-back for a missing outside temperature. Less work for the user after a short failure. The request asks for an explicit switch-on, and a controller that comes and goes would start and stop the boiler.
- **Use the safety trip.** It stops SAT until somebody switches it on and exists already, but it is gone after a restart.
- **Go on for one period after a restart instead of waiting.** The boiler sees less change after a restart, as entries 121 and 129 want. But each restart then gives a dead controller a new period. Sergeant D chose the wait (question 2).
- **A number in the confirmation that the controller must copy from the gateway.** It also stops a message that waited somewhere on its way. Such a message can keep SAT going for one period at most, and the number makes each automation harder. It can be added later.
- **A timeout in seconds, like the PIC.** One minute is too short for a restart of Home Assistant, and each miss needs a person to switch SAT on again.
- **A schedule per zone in the firmware.** That takes away the need for the controller, but it is a much larger change and does not answer the request.

## Consequences

**Positive:**

- A controller that dies no longer leaves SAT with an old target for days. The thermostat in the room takes over after a time that the user chose.
- The stop uses a path that exists and is tested: the switch-off by the user.
- With the setting on, a retained `enabled` no longer clears a safety trip at each reconnect, as it does today.

**Negative:**

- After a stop somebody has to switch SAT on. A controller that does this by itself takes away the protection, and the gateway cannot see that.
- With the setting on, each restart of the gateway gives the boiler to the thermostat until the next confirmation, so up to 5 minutes with the advice of point 2.
- A confirmation proves that something sends it, not that the controller decides well. The manual says: send it from the part that decides, after it has decided.
- Without a thermostat a stop means no heating. Only the frost guard is left, and that needs a room temperature.
- After a stop during a boiler fault the frost guard can send `CS=30` and `CH=1` in a cold room when no thermostat asks for heat, because with SAT off it does not look at the fault. That is the same as today when the user switches SAT off during a fault.
- A controller that still sends live targets to `sat/climate_target` after a stop changes the setpoint of the backup thermostat (point 13).
- One more setting, one REST route, one command topic and two state topics. The cost in memory and image was not measured.

**Risks and mitigations:**

- *Risk*: a retained `enabled` on the broker switches SAT on again after a stop. *Mitigation*: point 15, with a test.
- *Risk*: a user picks a timeout that is too short and sits in the cold. *Mitigation*: at least 2 minutes, the advice of 15, a visible reason and a problem sensor.

## Open Questions

- [x] 1. Robert: do we take this up, and for which release? Answer: yes, after the open work of 2.0.3, in the feature window (2.1.x). Robert chose option A of this question on 2026-12-31 (direct message of 07:08 UTC, "A"; matched to this question by the coordinator). He wants it as a feature in a minor release, under the name "Remote SAT control", with a reference to GH #757 and with the design shown to the user who asked for it. Feedback from that user that changes a decision here goes into a new ADR.
- [x] 2. Sergeant D: what does SAT do after a restart of the gateway, with the setting on? Answer of 2026-12-31: option A, SAT hands back to the thermostat and waits for the first confirmation (point 11; entry 724 of the SAT register). The rejected option B was to go on as today, with one full period from the restart. For users of this setting this changes entry 129: with a valid stored state SAT now goes on after a restart without a hand-back. The frost guard, the fault stop and the reading of the flow temperature during the wait were not part of the question. They follow the rules that exist for the other hand-backs.
- [x] 3. Sergeant D: is a stop by this rule equal to a switch-off by the user, also in a boiler fault (points 10 and 12)? Answer of 2026-12-31: option A, exactly the same. SAT sends `CS=0`, `CH=1` and `MM=T` once, the fault stop ends, and the thermostat is in control, also while the fault lasts. Only an explicit switch-on brings SAT back. The rejected option B was to keep the fault stop until the fault is gone and to hand back then. The first version of this question (entry 724) said by mistake that the fault stop goes on after the stop. This answer is to the corrected question and replaces that part (entry 725).

## Related Decisions

- **ADR-056**: followed. The confirmation has the same protection as every other POST.
- **ADR-111**: followed for the new topics.
- **ADR-179 and ADR-380**: unchanged. They hold while SAT is on, so also while it waits for a confirmation.
- **ADR-248**: followed for live messages. It decides where a target of the Home Assistant card goes. New is that a retained target is refused while SAT is off and the setting is not 0 (point 13).
- **ADR-333, ADR-338 and ADR-371**: unchanged. Those are pauses from which SAT comes back by itself; this stop is not.
- **ADR-344, ADR-347 and ADR-379**: unchanged. The fault stop and the frost guard keep their rules, and both also apply during the wait of point 11.
- **SAT register**: entry 240 (what goes back at a switch-off) is followed. Entries 79, 471, 472 and 624 (resume after a pause) are about other causes and do not conflict. Entries 121, 129 and 388 (what SAT does after a restart) are about the same moment as point 11. Entry 724 decides it for users of this setting; without the setting they stay as they are.

## References

- GH #757; TASK-3986.
- `SATcontrol.ino:4543` (`satHandleEnabled()`), `:4967` (`satDisable()`), `:5207` (`satRestartStep()`), `:9155` (`satMqttFallbackStep()`), `:9475` (SAT off in the control loop), `:3441` (owner check of the frost guard), `:5233` (`TC=` at the start), `:2233` (`satPm25PollStep()`), `:5259` (fault during a hand-back); `settingStuff.ino:1447` (`SATenabled`); `MQTTstuff.ino:709` and `:1763` (retained messages and the clean session), `_satClimateTargetCmd()`; `restAPI.ino:436` (`checkHttpAuth()`).
- PIC `CS=`: <https://otgw.tclcode.com/firmware.html#cmdcs>.
