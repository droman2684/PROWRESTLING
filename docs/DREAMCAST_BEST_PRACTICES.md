# Best practices from Fire Pro Wrestling D and WWF Attitude (WRC23)

What two Dreamcast wrestling games do well, and what of it went into this game. Only timing and design
lessons are used: no code, art, sound or motion data from either disc is in this repo.

**How sure is it?**
- *Measured*: read from the game's data or recorded from the running game.
- *Inferred*: the best reading of the evidence, not proven.

Fire Pro D figures come from the earlier research in `D:\RomanEntertainmentSystem\DreamcastProjects\FireProWrestlingD\research`,
most of it checked against the running game; it runs at 60 ticks a second. WWF Attitude was studied for this
RC: its motion archive, plus a recording of one match (4,394 frames per wrestler, 173 clips played).

## Fire Pro Wrestling D

| Practice | Evidence (measured) |
|---|---|
| Strikes have a readable wind-up, a short hit and a long recovery | Median of 205 strikes: 17 ticks start-up, 6 active, 17 recovery (0.67 s in all). High kicks 21 and 47 ticks to start-up and end |
| Heavier moves take much longer | Taking hold to landing: snapmare 28 ticks, arm whip 39, DDT 62, body slam 88, German 95, suplex 146, powerbomb 161, piledriver 187 |
| The landing is held | 27–43 ticks after impact before the next action |
| Lock-ups are timing, not mashing | The first press after the 34-tick animation wins; pressing early locks you out for 32 ticks |
| Down time follows damage | (last damage + lost health) / 256 ticks. Heavy falls stop at 159 and the rest becomes groggy standing time (typically 27–46 ticks) |
| Big moves tire the man doing them | Every move costs breath by its size; low breath slows his walk |
| Finishers matter | One finisher and up to four signatures, each with a bonus |
| Fresh men reverse more | Reversal odds rise with the defender's health |
| Tension comes from the count | A kick-out sets remaining down time against the count, with a spirit reserve |
| The CPU acts by situation | Percentage tables by position and by the opponent's health; it taunts only when he will be down a while |

## WWF Attitude

| Practice | Evidence |
|---|---|
| Every action is a full-body clip | Measured: 1,436 files, 20-joint motion banks; each wrestler has his own bank of about 41–56 clips |
| Action clips play to the end | Measured: idles and holds are cut short, moves are not |
| Few clips start in the middle | Measured: nearly all start at the first frame, so each move keeps its wind-up |
| Actions last about as long as real ones | Measured: clips run at 30 frames a second; the middle half last 0.67–2.0 s |
| Moves are organised by situation | Measured: 482 move names grouped as ready, dizzy, running, whipped, tie-up, behind, on the mat (head, side, feet), corner, turnbuckle |
| Lengths of single named moves | *Not known*: the names don't line up with the clip order, so none are quoted |

## What both agree on

1. Weight is time. Big moves are slower, and the landing is held.
2. Wind-up, hit, recovery: the player must be able to see a strike coming.
3. A move plays in full. Cutting it short is what looks fake.
4. Knockdowns last long enough to read, and the man gets up in stages.
5. Damage shows in the body: longer downs, groggy standing, slower walking.
6. A wrestler's own moves and situations give him his character.

## What went into the game

Both feels (Classic and Methodical) have these, so every 3D match type does.

| Practice | Change | RC |
|---|---|---|
| 2 | The arm or leg is fastest as it lands, with the hips leading; strikes are longer (Classic jab 0.32 s, was 0.24) | WRC23.1 |
| 2 | A running strike's last steps are timed to the hit, so the boot no longer goes past the man | WRC23.1 |
| 1, 3 | Throws are timed by weight. Methodical: snapmare 0.8 s, slam 1.4, suplex 1.9, piledriver 2.1. Classic plays about three quarters of that | WRC23.2 |
| 1 | Falls speed up like falls; a piledriver victim topples instead of swinging back upright | WRC23.2 |
| 4 | Knockdowns after throws were 0.4–0.7 s in every 3D match because of a bug; now about 1.3 s, and get-ups 1.25 s (Classic medians) | WRC23.3 |
| 5 | Moves cost breath; a worn man gets up groggy after a big move | WRC23.4 |
| 6 | Finishers hit 35 % harder than their size | WRC23.4 |

We are deliberately quicker than Fire Pro D: its piledriver takes 3.1 s to land, ours 1.6 s in Classic.

## Already in the game

- The CPU picks bigger moves as the opponent wears down, and taunts only over a downed man.
- A gassed man is slower and easier to reverse (WRC16.2).
- The lock-up can be played by timing instead of mashing (an option since WRC18.1).

## Not taken yet

- **Situations:** groggy and whipped opponents have few moves of their own here.
- **One clip per move:** some moves share an animation, and Eye Rake has none.
