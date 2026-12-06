# Automated Test, Stress-Test & Regression Results (Striking + Paired Grappling)

**Test Environment:** Windows, Python 3.13.13 (`.venv`), `pygame-ce 2.5.8`, `moderngl 5.13.0`, `numpy`  
**Overall Result:** **25 / 25 verification gate suites PASSED (0 failures, 0 regressions)** in 463.5s, plus Striking Lab 6/6 contact-frame overlay verification, Grappling Lab 27/27 overlay capture, and live `play3d.py` headless match smoke test.

---

## 1. Striking Mechanics & Biomechanical Verification Gate (`8 / 8 PASS`)

**Command:**
```powershell
D:\FrontPageSportsProWrestling\.venv\Scripts\python.exe D:\FrontPageSportsProWrestling\tests\test_striking_mechanics_gate.py
```

| # | Sub-Gate | Verified Scope & Measured Results | Status |
|---:|---|---|---|
| 1 | Library Completeness & Timing | All **22/22 strikes** (6 foundational + 12 expanded + 4 running strikes); valid anticipation/execution/follow-through/recovery phases, contact inside active window, whiff duration > hit duration. | **PASS** |
| 2 | State Machine Lifecycle & Input Buffering | Full 7-state jab lifecycle; mid-swing buffered `straight_punch` never snaps mid-swing and fires cleanly at `cancel_window_u`. | **PASS** |
| 3 | Hitbox Timing, Range, Facing, Posture, Block & Duplicate Prevention | Never hits early; clean hit at `contact_u`; duplicate prevention; out-of-range/behind-back miss; standing vs grounded posture rules; blocking chip damage; `low_kick` bypasses high guard. | **PASS** |
| 4 | Frame-Rate Independence | `front_kick` contact timing across 30 / 60 / 120 Hz: **`0.267s / 0.267s / 0.258s`**. | **PASS** |
| 5 | Anatomical Joint Limits, Foot Stability & Multi-Build Scaling | 3 builds (`owen` 70", `bret` 72", `hogan` 79") × 22 strikes + 9 reactions: 0 NaN/Inf, elbows `[28°, 173°]`, knees `[25°, 175°]`, support-foot XY slide ≤ `0.35 in`, Z drift ≤ `1.85 in`. | **PASS** |
| 6 | 420-Strike Continuous Combat Stress Test | 420 consecutive full-lifecycle strikes: **`hits=239, blocks=76, whiffs=105, 0 corruptions, 0 NaN/Inf`**. | **PASS** |
| 7 | Live SIM3D `MatchSimulation` Integration | Real `MatchSimulation` + `prototype.install()` + `sim_bridge.scene()` + `LiveRig.skin_mats()` over 240 ticks (`dmg=1.3`, 4 distinct strikes). | **PASS** |
| 8 | Southpaw Mirror, Directional/Running Bindings, Counter-Hit, Guard-Break, SFX & VFX | Verified `mirror_x=True` southpaw symmetry, directional & running move routing, `knockdown_on_counter` bonus, low-stamina heavy guard-break, procedural DSP stems (`slap_0`, `club_0`, `body_hit_0`), and `ImpactVFXManager` bursts/dust. | **PASS** |

---

## 2. Paired Grappling & Submission Verification Gate (`4 / 4 PASS`)

**Command:**
```powershell
D:\FrontPageSportsProWrestling\.venv\Scripts\python.exe D:\FrontPageSportsProWrestling\tests\test_grappling_mechanics_gate.py
```

| # | Sub-Gate | Verified Scope & Measured Results | Status |
|---:|---|---|---|
| 1 | Library Completeness & SIM3D Pattern Resolution | All **12 paired grapple throws + 4 live 3D submissions + lock-up**; priority-ordered SIM3D move-name matching (`GERMAN SUPLEX` → `german_suplex`, `CHOKESLAM` → `chokeslam`, etc.). | **PASS** |
| 2 | Dual-Rig Biomechanics, Surface-Socket IK, Flush Landings & 9" Height Mismatch | Tested `hogan` (79") vs `bret` (72") AND `owen` (70") vs `hogan` (79") across all 12 throws + 4 subs + lock-up: 0 NaN/Inf, 0 mat penetration (`min_z >= -1.2 in`), standing bent setups grounded (`<= 2.5 in`), flush mat impact (`<= 1.8 in`), elbows `[26°, 174°]`, Surface-Socket IK lock-on (`0.88–5.54 in`). | **PASS** |
| 3 | 120-Grapple Continuous Paired Stress Test | 120 consecutive paired throws across 3 rotating wrestler builds (**720 paired poses evaluated**, 0 NaN/Inf). | **PASS** |
| 4 | Live SIM3D `MatchSimulation` Paired Lock-Up & Throw Integration | Real `MatchSimulation` + `prototype.install()` + `sim_bridge.rig_pair_sprites()` entered lock-up, won tug-of-war, executed paired `BODY SLAM` with live `LiveRig` IK, 0 NaN/Inf. | **PASS** |

---

## 3. Full 25-Gate Regression Suite Results

**Command:**
```powershell
D:\FrontPageSportsProWrestling\.venv\Scripts\python.exe D:\FrontPageSportsProWrestling\scratch\run_regression.py
```

| # | Test Suite | Duration | Result |
|---:|---|---:|---|
| 1 | `test_striking_mechanics_gate.py` | 8.43s | **PASS** |
| 2 | `test_grappling_mechanics_gate.py` | 7.87s | **PASS** |
| 3 | `test_wrestlefest_audio_fidelity_gate.py` | 3.19s | **PASS** |
| 4 | `test_render3d_phase1_gate.py` | 2.79s | **PASS** |
| 5 | `test_render3d_phase2_gate.py` | 2.47s | **PASS** |
| 6 | `test_render3d_phase3_gate.py` | 8.04s | **PASS** |
| 7 | `test_render3d_phase45_gate.py` | 72.88s | **PASS** |
| 8 | `test_render3d_phase67_gate.py` | 12.24s | **PASS** |
| 9 | `test_render3d_phase8_gate.py` | 115.40s | **PASS** |
| 10 | `test_render3d_phase9_gate.py` | 17.47s | **PASS** |
| 11 | `test_render3d_phase10_gate.py` | 25.34s | **PASS** |
| 12 | `test_render3d_rc1_rc2_gate.py` | 16.10s | **PASS** |
| 13 | `test_render3d_rc3_rc4_gate.py` | 18.14s | **PASS** |
| 14 | `test_render3d_rc5_rc6_gate.py` | 0.69s | **PASS** |
| 15 | `test_render3d_rc7_gate.py` | 5.93s | **PASS** |
| 16 | `test_render3d_rc8_rc9_gate.py` | 2.26s | **PASS** |
| 17 | `test_render3d_rc10_gate.py` | 32.70s | **PASS** |
| 18 | `test_render3d_rc11_gate.py` | 38.48s | **PASS** |
| 19 | `test_render3d_rc12_gate.py` | 7.19s | **PASS** |
| 20 | `test_active_roster_gate.py` | 6.47s | **PASS** |
| 21 | `test_phase1_simulation_gate.py` | 7.43s | **PASS** |
| 22 | `test_phase2_contact_gate.py` | 7.84s | **PASS** |
| 23 | `test_phase3_singles_gate.py` | 13.44s | **PASS** |
| 24 | `test_phase4_animation_gate.py` | 24.76s | **PASS** |
| 25 | `test_opponent_facing_lock_gate.py` | 5.91s | **PASS** |
| | **TOTAL** | **463.5s** | **25 / 25 PASS** |
