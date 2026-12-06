# Empire Pro Wrestling — Plan for a More Interactive, Competitive & Action-Packed Match

**Goal:** Elevate every 3D match from a good simulation into an electric, back-and-forth, edge-of-your-seat pro wrestling contest — rewarding timing, counters, crowd psychology, near-falls, and environmental drama without sacrificing realistic human movement or existing controls.

---

## Pillar 1 — Active Defensive & Counterplay Loop (Make Every Second Interactive)

Currently, defending relies primarily on static blocking or waiting out hit-stun. Adding crisp, readable defensive skill windows makes both offense and defense thrilling:

1. **Timed Reversal / Counter Window (Skill-Based, Never Spammy):**
   - Add a **140 ms parry/reversal window** (`B` or `X` just as an incoming strike enters its active window or on grapple lock-up contact).
   - **Strike Reversal:** Deflects the blow into a crisp **arm-drag, duck-under waistlock, or stun counter-punch** with a brief flash/SFX callout (`"REVERSAL!!"`), swinging momentum immediately.
   - **Grapple Counter-Chain:** During lock-ups and early throw wind-ups (`u < 0.25`), allow a single timed counter press (scaled by remaining stamina and wear) to flip a Suplex into a counter-Suplex or shove-off into ropes.
   - **Anti-Spam Penalty:** Pressing reversal too early locks out the window for `0.45 s` so players read animations instead of mashing.
2. **Active Kick-Out & Submission Escape Mini-Mechanics:**
   - **Pinfall Kick-Out Bar:** On a cover, display a crisp broadcast **Kick-Out Tension Meter** in `hud3d.py` with a shrinking sweet spot based on damage. Hitting the zone at **2.9** triggers a dramatic **2.9 Near-Fall Kick-Out** (crowd explosion, commentary pop, dramatic shoulder-up animation, and a brief adrenaline surge!).
   - **Submission Rope-Crawl:** While locked in a hold (`SHARPSHOOTER`, `SLEEPER`, etc.), let the victim actively **crawl toward the nearest rope** using directional input (`stick` + tap `A`/`X` to fight the hold), while the attacker pulls them back toward center ring. Reaching the rope triggers an authentic **Referee 5-Count Rope Break**!

---

## Pillar 2 — Dynamic Match Pacing & "3-Act Wrestling Psychology" (`ai_brain.py` + `match_manager.py`)

Real classic matches build organically instead of repeating the same pace from bell to bell:

| Match Act | Trigger | Pacing & AI Behavior | Crowd & Audio |
|---|---|---|---|
| **Act 1: Feel-Out & Chain Wrestling** | `0–35%` combined damage | Circling, lock-ups, wristlocks, quick jabs, Irish whips, shoulder blocks, clean rope breaks. AI tests distance and blocks intelligently. | Steady buzz, pops on clean counters & whips. |
| **Act 2: Heat, Comebacks & Signature Spots** | `35–75%` damage | Heavier strikes, suplexes, corner turnbuckle attacks, ringside brawling (in FCA/HIAC), top-rope dives, and **Signature Moves** when momentum hits 70%. | Rising chants, gasps on big slams, louder crowd swell. |
| **Act 3: Climax, False Finishes & Finishers** | `75%+` damage or post-2.9 kick-out | **Fighting Spirit / Adrenaline Surge** comebacks, finisher setups (`SPECIAL!` meter full), desperate reversals, dramatic 2.9 near-falls, and high-stakes climbs/dives in Cage/HIAC/Tables. | Standing ovation roar, peak arena reverb, dramatic camera zoom kicks. |

### Concrete AI Upgrades (`src/ai_brain.py`):
- **Archetype-Driven Tactics:** Powerhouses (`hogan`, `vader`, `bundy`, `warrior`) stalk, cut off the ring, and set up Irish whip clotheslines & power slams; Technicians (`bret`, `owen`, `perfect`) bait whiffs, counter-grapple, and work toward submissions; Showstoppers (`hbk`, `macho`, `jannetty`) use rope rebounds, superkicks, and top-rope dives.
- **Anti-Stalemate Aggression Director:** If neither wrestler lands an offensive move for `4.0 s`, AI shifts decisively into a ring-cutting strike, whip, or lock-up attempt — zero dead air!
- **Rubber-Band Comeback Drama (Fair, Transparent):** When a wrestler is down big on damage, landing 2 consecutive counters or a signature strike triggers a brief **Comeback Window** (extra stamina regen + faster strike cancel) so matches stay nail-bitingly competitive.

---

## Pillar 3 — Momentum, Signatures & Finisher Payoffs (`combat_rules.py` + `hud3d.py`)

1. **Visible Momentum -> Signature -> Finisher Escalation:**
   - Reward **variety** (mixing strikes, whips, grapples, rope rebounds, and reversals fills Momentum 1.5× faster; repeating the same punch 4× in a row yields diminishing Momentum).
   - **Taunt Risk/Reward:** Taunting (`T` / `R3`) while an opponent is downed grants a crisp `+18%` Momentum burst and crowd pop — but leaves you vulnerable if they kip-up!
   - **Finisher Readiness:** At `100%` Momentum, the wrestler's HUD bar pulses gold (`FINISHER READY!`), unlocking a signature finisher window (`X+A` or grapple + `Y`) with dedicated camera angle punch-in, impact VFX, and elevated pinfall probability.
2. **Stamina as a Real Tactical Resource:**
   - Sprinting, heavy whiffs, and chained combos drain stamina; briefly pausing or landing a clean counter restores it.
   - Low stamina slightly slows recovery (creating natural sell windows and counter opportunities) without making controls feel sluggish.

---

## Pillar 4 — Ring & Environment Interactivity

1. **Interactive Rope Rebounds & Whip Counters:**
   - During an **Irish Whip** (`rope_run` -> `rope_brace` -> `rope_rebound`), give the attacker a crisp timing window to hit **Clothesline / Back Body Drop / Big Boot / Spinebuster** as the opponent rebounds, AND give the rebounding wrestler a timing window to hit a **Running Flying Forearm / Crossbody / Dropkick** right back!
2. **Corner Turnbuckle & Apron Drama:**
   - Whipping an opponent into a corner sets up **Corner Splash / 10-Punch Mount / Superplex** opportunities; escaping a corner whip lets the defender leap to the top rope or reverse the whip.
3. **Specialty Match Escalation:**
   - **Steel Cage:** Opponent can rush over and **pull a climber off the cage wall** into a huge super-slam back onto the mat!
   - **Hell in a Cell:** Ringside brawling into the Cell walls (already live!) + future **Cell-door break-out / Cell-wall drag & ringside weapon pulls** from under the apron!
   - **Tables / FCA / LMS:** Contextual weapon/table setups near corners and ringside for huge highlight-reel finishes.

---

## Pillar 5 — Broadcast Presentation & Feel Polish

- **Micro-Hitstop & Impact Audio Layering:** Crisp 2–4 frame hitstop on heavy strikes and slams paired with layered mat thud + crowd gasp + commentary callout.
- **2.9 Near-Fall Presentation:** Dramatic slow-mo micro-beat + camera push-in on count 2.5–2.9, followed by an explosive crowd pop on kick-out.
- **On-Screen Contextual Prompts (Minimal, Clean):** Subtle, non-intrusive keycap hints (`[Y] CLIMB CAGE`, `[A] REVERSAL!`, `[Y] FINISHER!`, `TAP [A] KICK OUT!`) that appear only when relevant so every player immediately discovers the full interactive depth.

---

## Recommended Implementation Roadmap (Phased & Test-Gated)

| Phase | Scope | Core Files | Exit Gate |
|---|---|---|---|
| **Phase 1** | Timed Reversal Window (strike/grapple parry + anti-spam lockout) & Whip-Rebound Counter Clash | `combat_rules.py`, `match_manager.py`, `strike_combat.py`, `main.py` | Deterministic reversal gate test + zero duplicate damage |
| **Phase 2** | Active Pin Kick-Out Tension Bar (2.9 near-falls) & Submission Rope-Crawl + 5-Count Break | `match_manager.py`, `hud3d.py`, `sim_bridge.py` | Pin kick-out & rope-break automated gate |
| **Phase 3** | 3-Act AI Director, Archetype Tactics & Anti-Stalemate Engine | `ai_brain.py`, `sim_ai.py` | 10-match CPU-vs-CPU telemetry: avg match rating >= 4.0★, 2+ near-falls/match |
| **Phase 4** | Momentum Variety Bonus, Taunt Risk/Reward, Corner Spots & Cage Wall Pull-Down | `main.py`, `match_modes3d.py`, `hud3d.py` | Full regression suite + live playtest sign-off |
