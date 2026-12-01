# Universe Mode 2.0 + Menu Redesign Plan

Goal: grow the Booking Desk into a full Universe mode (brands, defined weekly shows, a season calendar,
championships manager, rivalries and face/heel alignment), and rebuild every menu screen in the style of
current wrestling games (tab bar, card carousels, device-aware button prompts, breadcrumbs).

## Decisions (agreed)

| Topic | Decision |
| :--- | :--- |
| Default brand setup | **Monday Night War**: WWF (Raw + Superstars) vs WCW (Nitro + Thunder). Single-brand WWF and Invasion (WWF / WCW / nWo) offered as presets. |
| Season length | **48 weeks**: 12 months x 4 weeks, one PPV per month. Career mode keeps its own 12-week season. |
| Names | **Classic real show and PPV names**, all renameable. |
| Rivalries | **Yes**: stages (Spark, Build, Climax, Blow-off), intensity, PPV payoff, face/heel alignment and allies. |
| Non-match segments | **No** (no promos / attacks as card items). Rivalries progress through matches. |
| Menu redesign scope | **Every screen**: home, match setup, career, King of the Ring, Supercard, options, controls and all Universe screens. |

## Universe save v2 (data model)

```
Universe
  settings     { season_weeks = 48, weeks_per_month = 4, start_year, difficulty, grapple_mode }
  brands[]     { id, name, short, colour, roster[] }
  titles{}     { id -> name, belt_art, kind: singles|tag, brand_id | "shared", tier, active }
  show_defs[]  { id, name, brand_ids[], type: weekly|ppv, weekday, month, week_of_month, match_slots, arena }
  calendar     generated per season from show_defs: (year, week, weekday) -> show_id
  superstars{} { brand_id, division, alignment: face|heel|tweener, pop, mom, w/l/d, allies[] }
  rivalries[]  { a, b, stage, intensity, payoff_show }
  history[]    played shows (rating, audience, results)
```

v1 saves migrate automatically: one brand (WWF) holding everyone, existing titles become title records,
one weekly show plus the classic PPVs.

## Build order

| Step | Work | Size |
| :- | :--- | :- |
| 1 | Shared UI kit: tab bar, carousel, device-aware prompt bar, list + preview panel, breadcrumbs, transitions | M |
| 2 | New tabbed main menu (Play / Universe / Career / Events / Create / Options) + Continue card | M |
| 3 | Universe save v2 + presets + season calendar generator + automatic v1 migration | M |
| 4 | Brands, draft and trades | L |
| 5 | Show editor + Monday Night War preset wired into booking | M |
| 6 | Calendar view, sim to date, book future cards in advance | L |
| 7 | Universe hub (left list + live preview) wiring every Universe section | M |
| 8 | Championships manager + custom titles (WCW / nWo become presets) | M |
| 9 | Rivalries 2.0 + face/heel alignment + allies | L |
| 10 | Rebuild match setup, career hub, KOTR, Supercard, options, controls in the new style | L |
| 11 | Optional: injuries, end-of-year awards, news ticker | S-M |

Each step ships with a headless gate test (in the style of `tests/test_booking_mode_gate.py`) and
rendered screenshots for review.

## Status

- [x] Step 1: UI kit (`src/ui_kit.py`)
- [x] Step 2: tabbed main menu (`HomeScreen` in `src/menu_system.py`; Continue, Quick Match, New Universe / New Career)
- [x] Step 3: Universe save v2 (`src/universe_model.py`; `BookingState` v2 fields + v1 migration)
- [x] Step 4: brands, draft and trades (`src/universe_brands.py`; `BrandDraft` snake draft, 1-for-1 trades, brand CRUD & presets)
- [x] Step 5: show editor + Monday Night War preset wired into booking (`src/universe_shows.py`; multi-show 48-week progression, brand-aware auto-booking & picker)
- [x] Step 6: calendar view, sim to date & book future cards in advance (`src/universe_calendar.py`; 12-month grid, `scheduled_cards`, `sim_to_date`)
- [x] Step 7: Universe hub (`src/universe_hub.py`; left list + live preview wiring every Universe section, reachable from Home -> UNIVERSE HUB)
- [ ] Step 8: championships manager + custom titles (WCW / nWo become presets) — tracked in `docs/BACKLOG.md`
- [ ] Step 9: rivalries 2.0 + face/heel alignment + allies — tracked in `docs/BACKLOG.md`
- [ ] Step 10: rebuild match setup, career hub, KOTR, Supercard, options, controls in the new style — tracked in `docs/BACKLOG.md`
- [ ] Step 11 (optional): injuries, end-of-year awards, news ticker — tracked in `docs/BACKLOG.md`

Gates: `tests/test_universe2_foundation_gate.py` (steps 1-3), `tests/test_universe2_steps4_7_gate.py` (steps 4-7).
