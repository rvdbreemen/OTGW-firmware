# Questions for Sergeant D: SAT weekly schedule (TASK-2001)

Status on 2027-01-02: questions 1 to 3 are answered, and Early Stop (his own proposal) is worked out; questions 4 to 6 are open. Question 4 is to be asked now (Robert, 2027-01-02 21:35); questions 5 and 6 are not posted. Design: [weekly-schedule-design-2027-01-01.md](../weekly-schedule-design-2027-01-01.md), sections 4.6 and 6. The register entries named there hold his words.

Order for the open ones: one question per message, the next one when he has answered. The comms session posts, after the coordinator has approved the text. Each answer is recorded in the decision register before code follows.

## Where the open questions stand (checked 2027-01-02, 21:20 local)

Read from #dev-sat-mqtt, the decision register and the tasks on origin/dev. None of questions 4 to 6 has been posted.

- **He was told everything is answered.** BlueFlame wrote at 12:59 UTC that all weekly schedule questions for 2.2.0 are answered, and at 15:51 UTC the same for Early Stop. Questions 4 to 6 arrive as new questions and should say so.
- **Question 4 is WS4 in the register and is on hold.** It has no row yet; the note in open-questions says it waits for a week of field data from 2.0.2 and newer (architect review of PR #759, 2027-01-02). Robert's word that the self-tune problem must be solved before the schedule ships stands next to that hold. Robert decided on 2027-01-02 at 21:35 local, in the session: "Vraag 4: Nu stellen volgens R2." The hold is lifted; the text to post is below.
- **Question 4 changes a rule he chose a week ago.** The settle rule (2 hours and within 0.3 C, at most 4 hours) is Q-SETTLE1 option B, chosen by Sergeant D and Robert on 2026-12-26 (entry 707, TASK-3575, ADR-412), after a first answer A, no gate (entry 706). The question should name that.
- **Question 5 names a tester.** The architect review asks to ask that person first, before the house is named in a public question.
- **Question 6 has no row in the register.** Its point 3 (the period with the schedule off) is the scope of the time limit, which the register leaves to Robert (row Q-WS2) and which is AC1 of TASK-3510. Robert on 2027-01-02 at 21:35 local, in the session: "Taak 3510 in 2.2.0". One question per message: five points are five messages, or fewer points.

## Answered by Sergeant D on 2027-01-02

| # | Question | His answer | We had advised |
|---|---|---|---|
| 1 | What does a switch point hold? | B: a preset (Comfort, Eco, Sleep, Home, Away) or its own temperature (entry 729). Activity is left out on our advice, because the window pause uses it | B |
| 2 | How long does a manual change last? | His own model (entries 730 and 732): a checkbox "Keep manual override until next schedule change"; unchecked, a slider "Manual override period" from 15 minutes to 12 hours in steps of 15 minutes, 0 hours not possible | A (until the next point, plus a Hold button) |
| 3 | A switch point during an open-window pause? | A: the pause stays; at closing SAT uses the temperature of the new point (entry 733) | A |

## Early Stop (proposed by Sergeant D on 2027-01-02, entries 735 to 742)

A checkbox, off by default (Robert, entry 742). In the last duty cycle before a scheduled switch point to a lower setpoint (15 minutes at 4 cycles per hour, 20 at 3 for a gas boiler; a heat pump or hybrid uses its own cycle period), SAT starts no new heating cycle when the heating flame is off, and holds until the switch point. It works only in PWM mode, a running cycle is not cut short, and a hot-water burn is not a heating flame. A skipped cycle counts as a no-heat cycle and starts the self-tune settling wait of ADR-412. The full rule set is in the design, section 4.6. His six questions are answered; one reading of ours is still to confirm (question 6, point 5).

Early Stop touches question 4: each skip starts the same settling wait that question 4 is about, so the rule chosen there also decides what the self-tune does after a skip.

## Question 4: what the self-tune learns from with a schedule or a night setback

Robert decided on 2027-01-01 that this must be solved before the schedule ships, the night setback included, and on 2027-01-02 that the question is asked now. Results: [sim-2001](../sim-2001/README.md), section "Fix study".

Text to post (1645 characters, one message; the coordinator approves, the comms session posts). It says that it comes after "all answered", and it names his own rule of 2026-12-26 (entry 707).

> @sergeantd One more question about the weekly schedule, about the curve self-tune. For 2.2.0. We wrote that all schedule questions were answered; this one came out of our simulation after that.
>
> On 26 December you chose the rule that tuning hours do not count after a target change of 0.5 °C or more, until 2 hours have passed and the room is within 0.3 °C, at most 4 hours. In a simulated slow house (for example underfloor heating, well insulated) that is not enough. With a schedule or a night setback a good curve of 0.8 ended as high as 2.6.
>
> The cause: the tuning signal is almost only the P term of the PID, about 20 °C of water per °C of room error. A room that is still 0.35 °C below the target reads as a curve that is 7 °C too low. A slow house spends hours in that last stretch.
>
> What should the self-tune do?
>
> A) Add a rule: an hour does not count while the room error changed more than 0.03 °C in the last hour. In the simulation the drift stops (1 of 16 cases, against 9 with the rule of today). With a busy schedule in a slow house the self-tune then mostly pauses.
> B) A, plus a message to the user: "too few steady hours with this schedule", with the advice to tune at a fixed target first. Our recommendation.
> C) Change the signal itself, so that the P term on a moving room is not in it. We did not simulate this; it touches your warm-up and floating design.
> D) Keep the rule of today and accept the drift.
>
> This is a simulation with our real control code, not a measurement in a real house. Report: https://claude.ai/artifact/VBm6YsZUdoPFkhQD7qwQcu
>
> Which one do you prefer, or do you see a form of C that we should simulate?

Background that is not in the post: we tried four kinds of rule on the real control loop, in houses of 40 to 200 hours, and the best one also at 20 hours. The rules of Alex's advisor (within 0.2 C, 30 minutes) and of Versatile Thermostat (wait 4.5 to 36 hours) did not pass in the slow houses either. We do not advise D.

## Question 5: a slow house to test with

> Do you know a house that reacts slowly, for example with underfloor heating, that could make a capture with a night setback and self-tune on? Robert suggests a tester's house. That would show whether the simulation is right.

## Question 6: the open points of the manual override

> You chose a checkbox "Keep manual override until next schedule change" and a slider "Manual override period". Five details are still open:
>
> 1. Default for a new installation: checkbox on (until the next switch point), or off with a period, and which period?
> 2. A restart during a period: does the rest of the period continue, or does SAT return to the schedule?
> 3. The schedule is switched off: does the period still end a manual change, and to which temperature does SAT return?
> 4. Is a separate Hold button (stop switching until Resume) still wanted next to the checkbox and slider?
> 5. A period that runs past a switch point: we read your model so that this point is not applied while the period runs. The target then does not drop at that point, so Early Stop has no window there. Is that right?
>
> Our proposal: 1 checkbox on; 2 the rest continues, and we store the end as a clock time, so a restart does not lengthen the period; 3 with the schedule off a manual change simply stays; 4 keep Hold, for a day at home or a holiday; 5 yes, no Early Stop window while a period runs past the point. Agree, or what would you change?

Points 2 and 5 follow the design of 2027-01-02, section 4.2 (two scheduler rules, end stored as UTC time) and section 4.6, rule 4.
