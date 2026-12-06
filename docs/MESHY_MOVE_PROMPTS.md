# Meshy animation prompts: 15 basic moves

Use these with Meshy's animation on the rigged wrestler GLBs it made (Hogan, Bret, Owen, Mr. Perfect,
Warrior, Million Dollar Man). Each clip comes back into the game the same way the jab, front kick,
stomp and elbow did:

```
.venv\Scripts\python tools\learn_punch.py  <file.glb>                       (straight punches)
.venv\Scripts\python tools\learn_kick.py   <file.glb> --action <clip name>  (kicks)
.venv\Scripts\python tools\learn_strike.py <file.glb> --stomp <clip> --elbow <clip>
```

The tools only learn the motion (timing, body turn, weight shift, limb paths). The game scales it to each
wrestler and aims it at the opponent, so any one wrestler's model works for every move.

**Already learned (no prompt needed):** right cross (Right_Jab_from_Guard), front kick (Simple_Kick),
stomp (STOMP), elbow strike (Elbow_Strike). Walking and Running are also in the Million Dollar Man file.

## Rules for every prompt

These keep the clips usable. They are repeated inside each prompt so you can paste a prompt on its own.

- **One wrestler, alone.** Meshy animates one character, so moves that need a partner are mimed at an
  imaginary opponent.
- **In place.** The pelvis ends where it started. A step in and back out is fine; travelling across the
  floor is not.
- **Starts and ends in the fighting guard,** held for about half a second at each end: orthodox stance,
  left foot forward, knees soft, both fists up by the chin.
- **Orthodox and right-sided** unless the prompt says otherwise: punches and kicks with the right
  hand / right (rear) leg.
- **One action, played once,** not looped and not repeated.
- **Realistic speed:** about 1.5–2.5 seconds in total.
- Name each clip as shown (the name you pass to `--action`).

---

### 1. Jab (lead hand) — clip `Left_Jab`
> A professional wrestler in an orthodox boxing guard, fists up by the chin, left foot forward. He throws
> one quick left jab: a small step in with the left foot, the left arm snaps fully straight to chin height
> with the shoulder turning slightly in, the right fist stays glued to his chin, then the left hand comes
> straight back to guard and he steps back to his starting spot. In place, single punch, no loop. Starts
> and ends in the guard, holding still for half a second at each end.

### 2. Right hook — clip `Right_Hook`
> A professional wrestler in an orthodox guard, fists up. He throws one right hook to the head: he loads
> his weight onto the right leg, then turns his hips and shoulders hard to the left, the right arm bent
> at 90 degrees and the elbow raised level with the fist, swinging horizontally across in front of his
> face. The right heel pivots outward. He follows through slightly, then returns to guard. Left hand
> stays up by the chin. In place, one punch, no loop. Starts and ends in the guard, holding still.

### 3. Right uppercut — clip `Right_Uppercut`
> A professional wrestler in an orthodox guard. He dips his knees and drops the right fist to the hip,
> then drives up through the legs and turns the hips, bringing the right fist straight up in a tight
> vertical arc to chin height, the elbow close to the body and the palm facing him. He rises onto the
> ball of the right foot, then settles back into the guard. Left hand stays at the chin. In place, one
> punch, no loop. Starts and ends in the guard, holding still.

### 4. Body punch — clip `Body_Punch`
> A professional wrestler in an orthodox guard. He bends his knees to drop his level and throws a short
> right hook to the opponent's ribs, at the height of his own stomach, turning the hips into it with the
> head moved off to the left. Then he comes back up into the guard. Left hand protects the chin the
> whole time. In place, one punch, no loop. Starts and ends in the guard, holding still.

### 5. Roundhouse kick — clip `Roundhouse_Kick`
> A professional wrestler in an orthodox guard. He throws one right roundhouse kick to the ribs: the
> right knee lifts and swings round from the side, the left (support) foot pivots 90 degrees on its ball,
> the hips turn over, and the shin whips horizontally across at waist height. The arms swing for
> balance, then he re-chambers the knee and sets the right foot back down where it started, back in the
> guard. In place, one kick, no loop. Starts and ends in the guard, holding still.

### 6. Knee strike — clip `Knee_Strike`
> A professional wrestler in an orthodox guard. He reaches forward with both hands as if grabbing an
> opponent's head, then pulls the hands down while driving the right knee straight up to chest height,
> the hips thrusting forward and the body leaning back a little. Then he lowers the right foot back to
> where it started and returns to the guard. In place, one knee, no loop. Starts and ends in the guard,
> holding still.

### 7. Running clothesline — clip `Clothesline`
> A professional wrestler running forward three strides, in place (on a treadmill; the body does not
> travel). On the third stride he swings his straight right arm out sideways at neck height, like a bar
> swinging through, turning his shoulders into it. He leans into it hard, follows through, and slows to
> a stop back in a fighting guard. One swing, no loop. Ends in the guard, holding still.

### 8. Dropkick — clip `Dropkick`
> A professional wrestler jumps off both feet and kicks both feet straight forward together at chest
> height, the body horizontal in the air, legs together and fully extended, arms back. He falls and
> lands flat on his back on the mat, then rolls onto his side and gets up to a standing fighting guard.
> In place, one dropkick, no loop. Starts in a fighting guard, ends standing in the guard.

### 9. Elbow drop — clip `Elbow_Drop`
> A professional wrestler standing over a fallen opponent. He hops up off both feet, turns his body
> sideways, bends the right arm with the elbow pointing down, and falls onto the mat on his right side,
> driving the point of the elbow into the floor in front of him. He lies there for a moment, then gets
> up to standing. In place, one drop, no loop. Starts standing, ends standing in a fighting guard.

### 10. Leg drop — clip `Leg_Drop`
> A professional wrestler standing. He jumps up and swings the right leg straight out in front at hip
> height, the body tilting back so he falls and lands seated on the mat with the back of the right
> thigh slamming down across an imaginary opponent lying in front of him, arms back to break the fall.
> He sits for a moment, then gets up to standing. In place, one leg drop, no loop. Starts standing, ends
> standing in a fighting guard.

### 11. Block — clip `Block`
> A professional wrestler in an orthodox guard raises both forearms in front of his face, tucks his chin,
> and absorbs a heavy blow: the forearms and head jolt backward, he takes a half step back with the right
> foot, then recovers forward into the guard. In place, one block, no loop. Starts and ends in the guard,
> holding still.

### 12. Hit to the head (selling a punch) — clip `Head_Hit`
> A professional wrestler in a fighting guard takes a big punch to the left side of his jaw: his head
> snaps hard to the right and back, the shoulders follow, he staggers one step back and to the side, arms
> loose, shakes it off, and comes back up into the fighting guard. In place, one reaction, no loop.
> Starts and ends in the guard, holding still.

### 13. Hit to the body (selling a body blow) — clip `Body_Hit`
> A professional wrestler in a fighting guard takes a hard blow to the stomach: he doubles over forward
> at the waist, both arms clutching his midsection, knees buckling slightly, steps back once, then
> straightens up slowly into the fighting guard. In place, one reaction, no loop. Starts and ends in the
> guard, holding still.

### 14. Back bump (taking a fall) — clip `Back_Bump`
> A professional wrestler standing in a fighting guard is knocked off his feet backward: he falls flat on
> his back, tucking the chin, slapping the mat with both arms spread out at 45 degrees to break the fall,
> legs up slightly, and the body bounces once on impact. He lies still on his back for about a second.
> In place, one fall, no loop. Starts standing in the guard, ends lying flat on his back.

### 15. Get up from the back — clip `Get_Up`
> A professional wrestler lying flat on his back, worn out. He rolls onto his side, pushes up onto his
> hands and knees, brings one foot under him to one knee, rests his hands on his knees, and stands up
> slowly, ending in a fighting guard, fists up. In place, one get-up, no loop. Starts lying still on his
> back for half a second, ends standing in the guard, holding still.

---

## After Meshy

- Download each animated GLB to `C:\Users\droma\Downloads` and tell me the file and which moves it holds.
  As with the Million Dollar Man file, one GLB can hold several clips.
- Each move needs a learning step and a slot in the game, so it's one at a time:
  - punches: the jab, hook, uppercut and body punch;
  - kicks: the roundhouse and knee;
  - running moves: the clothesline and dropkick;
  - ground moves: the elbow drop and leg drop;
  - the block;
  - reactions: the head hit and body hit;
  - the fall and the get-up.
- If a clip comes back travelling across the floor or looping, regenerate it with "in place, no loop"
  moved to the front of the prompt.
