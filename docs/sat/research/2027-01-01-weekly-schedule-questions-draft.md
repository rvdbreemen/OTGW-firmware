# Questions for Sergeant D: SAT weekly schedule (TASK-2001)

Status: draft, not posted. Design: [weekly-schedule-design-2027-01-01.md](../weekly-schedule-design-2027-01-01.md), section 6.
Robert agreed on 2027-01-01 that the four recommendations go to Sergeant D as proposals ("Ja akkoord"). That is not yet his go to build.

Order: one question per message, the next one when he has answered. The comms session posts, after the coordinator has approved the text, queued the questions and set the "questions left" line and the question ids. Each answer is recorded in the decision register before code follows.

## Question 1: what a switch point holds

> @sergeantd (real mention when posted): N questions left (this one included), all for 2.1.0.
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

## Question 4: the curve self-tune (hold until the simulation has run)

Held on purpose: the cost is known per change (2 to 4 hours that do not count), but not what it does to the heating curve over weeks. Fill in the numbers first.

> After a target change of 0.5 C or more, the curve self-tune skips 2 to 4 hours. With 4 switch points a day that is 8 to 16 hours per day. In our simulation: (result with and without a schedule).
>
> A) Accept it. The self-tune learns more slowly with a schedule.
> B) Use another rule for scheduled changes.
>
> We recommend A, unless the simulation shows that the curve no longer settles. Which one?
