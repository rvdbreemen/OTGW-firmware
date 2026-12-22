# Question Q-SETTLE1 for Sergeant D: settle gate after a target change (TASK-3575 AC3), version 5

Status: draft, not posted. Held until Sergeant D posts again. It replaces the draft of 2026-12-18 in this folder.
Change against the text held since 2026-12-21: option C said that a one-sided gate is something he rejected before. The entry
behind it (174) is a decision of the maintainer, not his, so the sentence now names the maintainer.

## Check against the register (up to entry 693, 2026-12-22)

| Entry | What it touches | Result |
|---|---|---|
| 174 | one-sided exclusion of hours, rejected by the maintainer | speaks against C; named in the text |
| 302 to 306 | warm-up and floating phase | tension with B: the morning heat-up is part of the warm-up signal |
| 340, 343 | an hour counts at 90 percent clean ticks of the expected 120; the morning warm-up stays in | tension with B, named in the text; 343 replaces 341 |
| 552, 591 | 12 counted hours | unchanged; a gate makes them take longer to collect |
| 689 | step size stays as built | no conflict |
| 690 | the gate is in scope for 2.0.0 if he agrees | named in the text |
| 691, 692, 693 | cold cutoff code task, source ranking, valves question | not related |

The count in the first line must be set when it is posted: Q-3304a (simulator only) is also in the queue.

## Message

> @sergeantd (real mention when posted): 1 question left (this one included): this one for 2.0.0.
>
> Q-SETTLE1 (curve self-tune): should the self-tune skip the hours right after the target temperature changes?
>
> Today those hours count, for example the morning heat-up after a night setback. In our simulation (a simple house, 120 days, no field data yet) a constant target settles the curve coefficient in about 4 steps. With a 3 C night setback it never settles: 130 to 190 steps, swinging between about 1.6 and 2.0, because the morning hours read much higher than the night hours. With a 1.5 C setback and room noise of 0.2 to 0.4 C it still makes 54 to 75 steps.
>
> A) No gate. Count all hours as today. With a night setback or a noisy room the coefficient keeps moving up and down.
> B) Gate both ways. After a target change of 0.5 C or more, hours do not count until 2 hours have passed and the room is within 0.3 C of the target, for at most 4 hours. In the simulation the setback cases came back to about the constant-target result. Cost: about a quarter to a third of the time is gated, so the 12 counted hours take longer to fill, and it also drops the morning heat-up after a night setback, which your earlier decision (entry 340) chose to keep. The 0.5 C, 0.3 C and 4 hour limits are our proposal and are not simulated.
> C) Gate only after a downward change. In the simulation it is worse than B when the room is noisy (47 to 67 steps against 4 to 26), and it is one-sided, which Robert rejected before (entry 174).
>
> We recommend B. Robert decided that a change here goes into 2.0.0 (so B or C ship in the stable; A changes nothing).
>
> If we have no answer in 24 hours we follow our recommendation and tell you. You can always correct it. Which one?
