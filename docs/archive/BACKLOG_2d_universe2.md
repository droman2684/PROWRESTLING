# Project Backlog — Front Page Sports: Pro Wrestling (Archived 2D Universe 2.0 Plan)

> **Archived:** Superseded on 2026-12-17 by the official 3D Post-2.0 RC Backlog in `docs/BACKLOG.md` (`WRC16`–`WRC20`). Kept for historical reference (this document described the archived 2D `ui_kit.py` / `Universe Mode 2.0` work).

---

Active backlog items for **Universe Mode 2.0 + Menu Redesign** (continuing from [UNIVERSE_2_PLAN.md](../UNIVERSE_2_PLAN.md), where Steps 1–7 are complete and verified).

---

## High Priority — Universe Mode 2.0 Core

### 1. Step 8 — Championships Manager & Custom Titles
- **Size:** M
- **Goal:** Promote championship management into a dedicated Universe section where every title is a first-class record rather than hardcoded optional toggles.
- **Scope:**
  - Create a dedicated Championships Manager UI (built on `src/ui_kit.py`, wired into `UniverseHubView` and `BookingScreen`).
  - Turn `WCW` and `NWO` belts into standard title presets alongside `WORLD`, `IC`, and `TAG`.
  - Allow creating **custom titles** (custom name, belt art style, singles vs. tag, tier: World / Midcard / Tag, assigned brand or `"shared"`, active/retired toggle).
  - Support assigning/reassigning titles to brands (or shared cross-brand), vacating/awarding titles, editing divisions/contenders, and viewing per-title reign history & defense records.
  - Auto-enable brand-appropriate preset titles (e.g. WCW World Title for `MONDAY_NIGHT_WAR`, nWo World Title for `INVASION`) while keeping save v2 migration backward-compatible.
- **Verification:** Headless gate test (`tests/test_universe2_step8_titles_gate.py`) + rendered screenshots in `research/universe2/` + update `tests/run_all_gates.py`.

### 2. Step 9 — Rivalries 2.0, Face/Heel Alignment & Allies
- **Size:** L
- **Goal:** Upgrade simple rivalry heat integers into structured multi-stage storylines with alignment dynamics and tag/faction allies.
- **Scope:**
  - Migrate/extend `BookingState.rivalries` into structured rivalry records: `{a, b, stage: Spark|Build|Climax|Blow-off, intensity, payoff_show, brand, active}` (auto-migrating existing integer heat maps cleanly).
  - Rivalry progression through matches only (no non-match promo/attack segments, per agreed plan): weekly clashes advance stage & intensity; PPV Blow-off matches deliver star-rating & popularity bonuses and resolve the feud cleanly.
  - Rivalries Manager UI: view active feuds per brand, manually start/end rivalries, pick target PPV payoff show, and highlight rivalry bouts on the Booking Desk card.
  - Alignment & Allies editor on superstar dossiers: turn superstars `Face` / `Heel` / `Tweener` and link/unlink `allies[]` (influencing tag team pairings, auto-booking face-vs-heel matchups, and rivalry heat multipliers).
- **Verification:** Headless gate test (`tests/test_universe2_step9_rivalries_gate.py`) + rendered screenshots + update `tests/run_all_gates.py`.

---

## Medium Priority — Menu Redesign Completion

### 3. Step 10 — Restyle Remaining Screens in the `ui_kit` Visual Language
- **Size:** L
- **Goal:** Bring every remaining game screen onto the unified `src/ui_kit.py` system (`draw_page_header` breadcrumbs, `TabBar`, `Carousel`, `VerticalList`, `draw_panel`, device-aware `draw_prompt_bar`, `Transition`, and full mouse + keyboard + gamepad parity).
- **Screens to rebuild:**
  - Match Setup & Wrestler Select (`src/select_screen.py`)
  - Championship Career Hub (`src/career_mode.py`)
  - King of the Ring Tournament Hub (`src/tournament_mode.py`)
  - Supercard / Book-Your-Own-PPV (`src/ppv_show_mode.py`)
  - Options & Controls / Key Remap (`src/menu_system.py`)
  - Create-a-Legend Studio & Hall of Fame (`src/custom_legends.py`, `src/hall_of_fame_ui.py`)
- **Verification:** Preserve all existing M1 / Career / RC3–RC6 gates, add a menu-parity gate with keyboard/mouse/gamepad checks, and capture before/after review screenshots.

---

## Stretch / Optional Polish

### 4. Step 11 — Universe Immersion Extras (Optional)
- **Size:** S–M
- **Items:**
  - **Injuries & Recovery:** High-damage / stipulation matches carry a toggleable injury risk that sidelines a superstar for 1–4 weeks (removed from auto-booking until cleared).
  - **End-of-Year Awards:** Season-end awards ceremony at Week 48 (Wrestler of the Year, Match of the Year, Tag Team of the Year, Show of the Year, Brand of the Year) persisted into History / Hall of Fame.
  - **Universe News Ticker:** Live scrolling headline ticker on the Universe Hub & Booking Desk announcing title changes, trades, draft picks, rivalry climaxes, and 5-star classics.

---

## Completed Recently (Reference)
- [x] **Steps 1–3:** Shared UI kit (`src/ui_kit.py`), tabbed Home menu (`src/menu_system.py`), Universe save v2 & 48-week calendar model (`src/universe_model.py`). Gate: `tests/test_universe2_foundation_gate.py`.
- [x] **Steps 4–7:** Brands/Snake Draft/Trades (`src/universe_brands.py`), Show Editor + Monday Night War brand-aware booking (`src/universe_shows.py`), 48-Week Calendar + Sim-to-Date + Advance Card Pre-Booking (`src/universe_calendar.py`), and Universe Hub (`src/universe_hub.py`). Gate: `tests/test_universe2_steps4_7_gate.py`.
