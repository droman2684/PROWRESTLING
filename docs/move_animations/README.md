# Wrestling Move Animation Roadmap (40 Moves • 8 Packs × 5 Moves)

Master production index of wrestling move animations to build for **Front Page Sports: Pro Wrestling**, ordered strictly from **most common every-match staples** (Pack 01) to **signature finishers and PPV spectacles** (Pack 08).

---

## Global Technical Standards (All 8 Packs)

Every animation pack is authored for our authoritative **60 Hz fixed-timestep 32-bit arcade engine** (`src/grapple_moves_v2.py`, `src/move_engine.py`, `src/sprite_32bit.py`):

- **Sprite Scale & Aesthetic:** Native 640×360 framebuffer (`~92px` tall standing baseline at `1.0x`), crisp 5-bit/channel PS1/Saturn/CPS-2 pixel shading with a 1px dark arcade outline (`#100E16`), **zero blurry RGB morphing**.
- **Chroma Key Background:** Flat solid `#FF00FF` magenta background for all new additive sprite sheets (zero drop shadows baked into cells).
- **Additive Cache Safety:** All new move sheets MUST load as **additive sidecar packs** (following `fg_v2` / `mg_v2` / `hg_v2` / `cg_v2` conventions) so `CACHE_VERSION == 26` and all 330 shipped baseline PNG SHA-256 hashes remain untouched.
- **Weight-Class & Alignment Integration:** Each move notes its eligible weight classes (`cruiser`, `heavy`, `super_heavy`), alignment affinity (`face`, `heel`, `tweener`), and Sprint 2 **3-Zone Limb Wear** target (`head`, `torso`, `legs`).
- **Already Synchronized in v2 (Excluded from Duplication):** Body Slam, Backbreaker, DDT, Irish Whip, Vertical Suplex, Piledriver, Headbutt, Powerbomb, Spinebuster, Swinging Neckbreaker, Razor's Edge, Spear, and F5 already have 60 Hz tick-authored v2 sheets (`MASTER_GRAPPLE_MOVE_REGISTRY.md`). Moves marked *(v2 Upgrade)* below currently rely on legacy single-pose or rotated sprites and need dedicated synchronized frames.

---

## Animation Packs Index (5 Moves Per File)

| Pack | File | Focus | Included Moves (5 per file) |
|---:|---|---|---|
| **01** | [01_common_bread_and_butter_basics.md](01_common_bread_and_butter_basics.md) | **Most Common Every-Match Basics** *(seen 5–15× per bout)* | 1. Knife-Edge Chop · 2. Running Clothesline/Lariat · 3. Snapmare · 4. Arm Drag · 5. Hip Toss *(v2 Upgrade)* |
| **02** | [02_common_running_and_rebounds.md](02_common_running_and_rebounds.md) | **Running, Rope-Rebound & Counters** | 6. Big Boot · 7. Flying Dropkick *(v2 Upgrade)* · 8. Shoulder Tackle · 9. Running Bulldog · 10. Lou Thesz Press |
| **03** | [03_core_classic_grapples_and_slams.md](03_core_classic_grapples_and_slams.md) | **Mid-Match Slams & Throws** | 11. Scoop Powerslam · 12. Sidewalk Slam · 13. Samoan Drop · 14. Snap Suplex · 15. Atomic Drop *(v2 Upgrade)* |
| **04** | [04_rear_waistlock_and_technical.md](04_rear_waistlock_and_technical.md) | **Rear Waistlock & Technical Suplexes** | 16. German Suplex · 17. Belly-to-Belly Suplex · 18. Back Suplex *(v2 Upgrade)* · 19. Russian Leg Sweep · 20. Full Nelson Slam |
| **05** | [05_ground_wear_and_submissions.md](05_ground_wear_and_submissions.md) | **Ground Attacks & Classic Submissions** | 21. Running Leg Drop · 22. Bionic Elbow / Fist Drop · 23. Boston Crab · 24. Camel Clutch · 25. Abdominal Stretch *(+ Rope Cheat)* |
| **06** | [06_corner_and_high_flying.md](06_corner_and_high_flying.md) | **Corner Spots & Top-Rope Aerials** | 26. Corner 10-Punch Mount · 27. Stinger Splash / Avalanche · 28. Superplex · 29. Flying Crossbody · 30. Frog Splash |
| **07** | [07_heel_tactics_and_tag_double_teams.md](07_heel_tactics_and_tag_double_teams.md) | **Heel Cheats & Tag Team Double Teams** | 31. Low Blow *(Behind Ref)* · 32. Eye Rake *(v2 Upgrade)* · 33. Back Rake & Hair Slam · 34. Double Clothesline · 35. Hart Attack *(Tag Finisher)* |
| **08** | [08_iconic_finishers_and_specials.md](08_iconic_finishers_and_specials.md) | **Flagship Finishers & PPV Spectacles** | 36. Chokeslam · 37. Tombstone Piledriver · 38. Stone Cold Stunner *(v2)* · 39. Sweet Chin Music *(v2)* · 40. Diamond Cutter *(v2)* |

---

## Recommended Production Order

1. **Packs 01 & 02 first:** Immediate visual payoff in the first 30 seconds of every single match (strikes, rope rebounds, arm drags, snapmares, big boots, clotheslines).
2. **Packs 03 & 04 next:** Fills out the mid-match grapple & rear-waistlock identity so technicians, brawlers, and powerhouses feel completely distinct.
3. **Packs 05 & 06:** Completes ground selling, limb-targeting submission chains, corner drama, and high-flyer aerial payoffs.
4. **Packs 07 & 08:** Delivers signature heel heat, authentic Tag Team double-teams, and show-stopping PPV finisher highlights for Instant Replay!
