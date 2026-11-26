# AAA-Level 2D Wrestling Animation Plan

This document outlines the technical architecture implemented to push **Front Page Sports: Pro Wrestling** toward **AAA 2D fighting/wrestling animation fluidity** (Capcom CPS3 / Fire Pro Wrestling World / King of Fighters XIII standards).

---

## 1. Motion Pipeline (`src/animator.py`)
1. **Anticipation → Snap → Overshoot → Settle Curves:**
   - Every strike, stomp, jump, and landing applies subtle, non-distorting **squash-and-stretch** (`scale_x`, `scale_y`) anchored at the wrestler's feet so impacts feel heavy and organic rather than rigid cutouts.
2. **Optical Afterimage / Motion-Smear Trails:**
   - High-velocity moves (running off the ropes, punches, kicks, superkicks, top-rope dives, and signature finishers) emit translucent tinted **motion afterimages** (2–4 fading ghost frames) and crisp **arcing strike-smear swooshes** at the point of attack — the classic AAA 2D technique that bridges keyframes at 60 FPS.
3. **Foot-Locked Stride Kinematics:**
   - Every sprite frame is anchored to its bottom-foot center-of-mass (`foot_x`) with smooth sinusoidal stride lift and torso lean, eliminating foot-sliding and pixel jitter.
4. **Dynamic Arena Camera:**
   - Smooth spring-damped camera pan and subtle zoom-in (`1.00×` → `1.07×`) during grapples, pinfalls, submissions, and finishers, plus directional hit-stop & impact shake.

## 2. Visual Parity Across Ring, Referee & Arena
1. **Fire Pro-Quality 15-Frame Referee (`assets/referee_firepro.png`):**
   - Replaces procedural shapes with a full 15-frame hand-painted Fire Pro referee sprite sheet (alert stance, 3-frame walk, 2-frame sprint, kneel-down, **mat-slap 1-2-3 count**, bell wave, rope-break signal, submission check, and arm-raise victory).
2. **Live Animated Arena Crowd (`assets/arena_crowd_bg.png` + Camera Flashes):**
   - Packed 1990s PPV arena backdrop with animated crowd energy bobbing during big slams/finishers and sparkling **camera flash bulbs** popping throughout the stands on knockdowns, finishers, and 3-counts.

## 3. 14-Legend Roster Expansion
- **Original 10:** Bret Hart, Owen Hart, Hulk Hogan, Ultimate Warrior, Ric Flair, Sting, Scott Hall (nWo), Kevin Nash (nWo), Shawn Michaels, Stone Cold Steve Austin.
- **New 4:** **The Rock** (*Rock Bottom*), **Diamond Dallas Page** (*Diamond Cutter*), **Booker T** (*Scissor Kick*), **Roddy Piper** (*Sleeper Hold* submission).
