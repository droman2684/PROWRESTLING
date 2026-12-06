# Oversized Scrolling Ring, Remodeled Crowd & Innovative Combat System Plan

## Part 1: Oversized Scrolling Ring (True Arcade Panning Camera)
- **Panoramic High-Res Stadium Canvas (`2048×1152`):**
  - Bake all 6 promotion stadiums at a much closer zoom (`half_height ~ 68–72`, `~1,480px` wide ring mat) on a `2048×1152` canvas — **wider and taller than the `1280×720` viewport**, just like the 1991 *WWF WrestleFest* arcade cabinet.
  - **You no longer see all 4 corners at once:** the camera smoothly pans horizontally and vertically to track the wrestlers' midpoint (with lead-ahead on rope runs & Irish whips, and tight dramatic zoom-ins on lock-ups, finishers, and pins).
  - Fighters stand at full monumental arcade hero scale (`~270–290px` tall) with zero upscaling blur.

## Part 2: Remodeled, Natural-Behavior 3D Crowd
- **Visual Remodel (`render3d/crowd.py`):**
  - Upgrade fan meshes with better head/neck/shoulder/arm silhouettes, varied hair/caps, classic 90s wrestling tees, foam fingers, and **printed fan signs** (`"HULKAMANIA"`, `"WOO!"`, `"nWo"`, `"HITMAN"`, `"RIP"`, `"VADER TIME"`).
  - Add realistic **stadium spotlight falloff** (bright ring canvas, moody darker arena seating) so fighters pop off the background with crisp contrast.
- **Calm Idle → Reactive Pop Behavior (No Constant Bobbing!):**
  - **Calm State (Frame 0):** Fans sit/stand naturally still during normal pacing & lock-ups (zero robotic looping).
  - **Leaning / Clapping (Frame 1):** Triggered only during sustained momentum streaks, rope runs, or building heat.
  - **Full Arena Eruption (Frame 2):** Triggered ONLY on heavy slams, near-falls (2.9 kickouts), finishers, blood/table breaks, and victories (standing, arms raised, signs waving, flashbulbs popping).

---

## Part 3: Innovative Fight & Match System — *"Ring Psychology & Tactical Arcade"*

Designed to combine the **instant pickup-and-play joy of WWF WrestleFest** with the **deep drama and strategy of No Mercy / Fire Pro** — eliminating mindless button-mashing.

### 1. Skill-Based "Read & Chain" Grapple System (No Button Mashing)
- **Sweet-Spot Lock-Up:** Entering a collar-and-elbow tie-up shows a crisp 0.45s timing pulse instead of mashing. Better timing + higher stamina/momentum seizes **Grapple Control**.
- **3-Way Tactical Chain from Control:**
  - **Quick Snap (Punch/Kick):** Fast knee, chop, or eye rake — safe, builds wear, hard to counter.
  - **Position Shift (Transition):** Spin behind for **Rear Waistlock** (unlocks German Suplex, Back Drop, Full Nelson, Cobra Clutch, Sleeper) or **Irish Whip** to ropes/turnbuckle.
  - **Commit Throw / Slam:** Big damage + crowd pop, but exposes a brief readable **Counter Window** if used while opponent is still Fresh.
- **Readable Reversals (No Mercy-style Flash):** Pressing Guard right on a heavy strike or slam telegraph executes a **live animated counter** (duck clothesline → schoolboy roll-up; block suplex → counter suplex; catch kick → dragon screw!).

### 2. Targeted Limb Damage & Visual Selling (Head / Torso / Legs)
- Every strike, slam, and hold damages **Head**, **Torso**, or **Legs** (tracked cleanly per wrestler).
- **Gameplay Payoff:**
  - **Head wear** slows reversal windows and extends dizzy stuns (sets up DDT, Sweet Chin Music, Piledriver, Sleeper).
  - **Torso wear** drains stamina faster and slows kickout recovery (sets up Powerbomb, Chokeslam, Banzai Drop, Earthquake Splash).
  - **Leg wear** slows running speed and **doubles submission pressure** on leg-lock finishers (Sharpshooter, Figure-Four, Scorpion Deathlock, Boston Crab).

### 3. The "3-Act Match Drama" & "2.99" Kickout Timing System
- **Natural Match Pacing:** Early moves establish control and build **Crowd Heat**; heavy finishers attempted too early are easier to reverse or kick out of.
- **Heartbeat Kickout Mini-Game (Zero Mashing):** When pinned, a sleek horizontal **1–2–3 Heartbeat Timing Bar** appears with a moving needle and shrinking green/gold kickout zone.
  - Hit the **Green Zone** → clean kickout at 1 or 2.
  - Hit the razor-thin **Gold "2.99" Zone** right before the 3rd slap → **Dramatic Near-Fall Kickout**, referee shock reaction, crowd erupts, and defender gains a burst of **Fighting Spirit**!

### 4. Archetype "Fighting Spirit" Comebacks (Once Per Match)
When pushed into **Danger (>65% damage)**, landing a timed reversal or taunt triggers a signature legend comeback tailored to their archetype:
- **Icon / Showman (Hogan, Warrior, Sting):** *"Hulk-Up / No-Sell"* — shrugs off the next 2 strikes with zero stun, instant momentum surge!
- **Powerhouse / Giant (Vader, Andre, Yokozuna, Sid, Nash):** *"Juggernaut Armor"* — unstoppable heavy strikes & slam damage boost for 5s.
- **Technician (Bret, Owen, Perfect, Flair, Bulldog):** *"Chain Mastery"* — widened reversal window + bonus submission lock pressure.
- **Brawler / Heel (Jake, Hall, DiBiase, Rude, Slaughter):** *"Dirty Turnaround"* — quick brass-knucks / eye-poke / low-blow stun when ref is out of line-of-sight.

### 5. Live Ring-Position Spots (Powered by Our Larger Scrolling Ring!)
- **Turnbuckle Corner Spots:** Whipping a worn opponent into any of the 4 giant corners unlocks **Corner 10-Punch**, **Corner Splash**, and **Top-Rope Superplex**.
- **Rope-Break Crawl:** During submissions near the ropes, the defender can visibly crawl toward the bottom rope — reaching it forces the Referee's 5-count rope break!
- **Ringside & Apron Action:** Panning smoothly outside the giant ring lets wrestlers brawl on the floor, slam on the steel steps, or hit dives over the top rope.

---

## Proposed Implementation Phases
1. **Phase A — Oversized `2048×1152` Scrolling Ring + Remodeled Calm/Reactive 3D Crowd:** Upgrade `crowd.py` + `bake_arcade2d_arenas.py` + panning/zooming camera in `renderer2d.py`.
2. **Phase B — Timing-Based Lock-Ups, Reversal Windows & Heartbeat 2.99 Pin Kickout:** Replace mashing with skill timing & counter flashes in `sim_grapple.py` / `match_manager.py` / `hud3d.py`.
3. **Phase C — Targeted Limb Damage (Head/Torso/Legs) + Archetype Comebacks:** Wire limb health, selling effects, submission bonuses, and once-per-match Fighting Spirit surges.
4. **Phase D — Corner Spots, Rope-Break Crawl & Final Polish/Desktop Build:** Full verification gate across all 44 legends & 8 match modes, rebuild & deploy to Desktop.
