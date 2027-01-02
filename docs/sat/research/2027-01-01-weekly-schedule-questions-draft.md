# Questions for Sergeant D: SAT weekly schedule (TASK-2001)

Status: draft, not posted. Design: [weekly-schedule-design-2027-01-01.md](../weekly-schedule-design-2027-01-01.md), section 6.
Robert agreed on 2027-01-01 that the four recommendations go to Sergeant D as proposals ("Ja akkoord"). That is not yet his go to build.

Order: one question per message, the next one when he has answered. The comms session posts, after the coordinator has approved the text, queued the questions and set the "questions left" line and the question ids. Each answer is recorded in the decision register before code follows.

## Question 1: what a switch point holds

> @sergeantd (real mention when posted): N questions left (this one included), all for 2.2.0.
>
> You proposed a weekly scheduler for the room setpoint. We have a design: 7 days, up to 8 switch points per day, steps of 15 minutes, copy a day to other days. What should a switch point set?
>
> A) A preset only (Comfort, Eco, Sleep ...). Change the Comfort temperature once and the whole week follows.
> B) A preset or its own temperature, for example Comfort at 06:30 and 20.5 at 17:00.
>
> We recommend B. Which one?

## Question 2: a manual change while the schedule runs

> The schedule is on and somebody changes the temperature by hand, on the thermostat, in the web UI or in Home Assistant. How long does that stay?
>
> A) Until the next switch point. A Hold button keeps it longer.
> B) Until the user presses Resume schedule.
>
> We recommend A. Remeha eTwist and Plugwise Anna do this, and tado and Honeywell offer it. Which one?

## Question 3: a switch point while the window is open

> SAT has paused heating because a window is open, and the schedule reaches a switch point, for example Comfort at 06:30. What should happen?
>
> A) The pause stays. When the window closes, SAT takes the temperature of the new switch point.
> B) The switch point ends the pause and SAT heats with the window open. This is what a preset chosen by hand does today, and that stays as it is.
>
> We recommend A. Which one?

## Question 4: what the self-tune learns from with a schedule or a night setback

Robert decided on 2027-01-01 that this must be solved before the schedule ships, the night setback included. Results: [sim-2001](../sim-2001/README.md), section "Fix study".

> We found why a slow house gets a wrong curve after target changes. The self-tune signal is almost only the P term of the PID: about 20 C of water per C of room error. An hour in which the room is still 0.35 C below the target reads as a curve that is 7 C too low, and 0.2 C above it as 4 C too high. The rule of today lets hours count once the room is within 0.3 C, and a slow house spends hours in that last stretch. In our model a good curve of 0.8 ended as high as 2.6.
>
> We tried four kinds of rule on the real control loop, in houses of 20 to 200 hours. A rule that skips the hours in which the room is still moving (the error changed more than 0.03 C in the last hour) stops the drift: 1 of 16 cases against 9 today. It does not make learning work with a busy schedule: hardly any hour is left, and a curve that starts far too high stays there. The rules of Alex's advisor (within 0.2 C, 30 minutes) and of Versatile Thermostat (wait 4.5 to 36 hours) did not pass in the slow houses either.
>
> A) Add the room-moving rule to the rule of today. The harm stops; with a busy schedule the self-tune mostly pauses.
> B) A plus a message to the user: "too few steady hours with this schedule", with the advice to tune at a fixed target first.
> C) Change the signal itself, so that the P term on a moving room is not in it. We did not simulate this; it touches your warm-up and floating design.
> D) Keep today and accept the drift.
>
> We advise B, and we do not advise D. Which one, or do you see a form of C that we should simulate?

## Question 5: a slow house to test with

> Do you know a house that reacts slowly, for example with underfloor heating, that could make a capture with a night setback and self-tune on? Robert suggests gruijter's house. That would show whether the simulation is right.
