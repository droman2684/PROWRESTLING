# Retired: the browser front office (WRC12.1)

`web_app.py` served a second management shell in the browser (http://127.0.0.1:8765) beside the
game's own menus. Decision 1 of the AAA RC plan: one in-game UI. Everything it did is in the game:

| Browser desk | In the game (Federation hub unless noted) |
| --- | --- |
| Quick match builder | Title > Exhibition (types, rings, difficulty, control mode) |
| Tonight's Card: edit, swap sides, move slot | CARD tab: change wrestler, swap, move slot |
| Sim match / sim all / auto-book / advance | CARD tab: SIM, SIM ALL, AUTO-BOOK, ADVANCE |
| Play a slot in 3D, result synced | CARD tab: PLAY / WATCH (same process, no sync step) |
| 12-month calendar, PPV ring per month, pre-book | ALMANAC tab: month strip, ring cycle, 1-click pre-booking |
| Roster: alignment, #1 contender, crown | ROSTER tab: alignment toggle, set contender, crown single / tag |
| Ratings table and move lists | ROSTER tab ratings; pause menu move list in a match |
| Rivalries: create, actions | RIVALRIES tab: new, promo, blood feud, post-match angles, end |
| Titles: book a defence | TITLES tab |
| Settings, new federation, save slots | SETTINGS tab; slot switcher |

The files are kept here for reference; nothing imports them. `test_web_pc_desk_gate.py` was its gate.
