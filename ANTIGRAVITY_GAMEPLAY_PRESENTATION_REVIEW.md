# Antigravity handoff: full gameplay and presentation review

**Superseded for execution:** The completed audit and prioritized implementation prompts are in [`research/gameplay_presentation_review/AUDIT_AND_EXECUTION_PLAN.md`](research/gameplay_presentation_review/AUDIT_AND_EXECUTION_PLAN.md). Use that document as the primary handoff. This file remains the original review brief.

## Mission

Review **Front Page Sports: Pro Wrestling** as a complete player experience, from launch to the final result and next match. Identify what works, what is broken or confusing, and what would make the game feel like a major wrestling pay-per-view. Deliver an evidence-backed, prioritized plan that covers gameplay, the entire menu system, in-match HUDs, ring entrances, and the atmosphere of a big event.

This is a **review and planning assignment first**. Do not silently redesign or implement the game during the audit. Produce concrete, reviewable recommendations and a phased implementation backlog. Distinguish existing functionality from proposals, and distinguish verified observations from assumptions. If a feature or screen is missing, document that explicitly instead of describing it as if it exists.

## Project starting points

- Workspace: `D:\FrontPageSportsProWrestling`. Run `start.bat` from the project root; it prefers `.venv\Scripts\python.exe` and falls back to `python`. Dependencies are in `requirements.txt`.
- Core game and HUD: `src/main.py`; selection and match setup: `src/select_screen.py`; career hub and progression: `src/career_mode.py`.
- Gameplay: `src/match_manager.py`, `src/sim_core.py`, `src/collision.py`, `src/combat_rules.py`, `src/move_engine.py`, `src/ai_brain.py`, `src/rumble_manager.py`, and `src/moves.py`.
- Presentation: `src/ring.py`, `src/referee.py`, `src/sfx.py`, `src/audio_dsp.py`, animation/sprite modules, and `assets/`.
- Existing plans: `DEVELOPMENT_PLAN.md`, `GAMEPLAY_IMPROVEMENT_PLAN.md`, and `AAA_ANIMATION_PLAN.md`. Existing automated checks are in `tests/`.
- Read `research/wrestlefest_audit/SESSION_HANDOFF.md`, `PROGRESS_TRACKER.md`, and the phase 05 verification before drawing conclusions about the recent gameplay work. That handoff reports an outstanding **G06 human playtest**. Treat its results as historical claims to verify, and do not mark human sign-off complete without the actual player's confirmation.
- `GAMEPLAY_IMPROVEMENT_PLAN.md` contains older findings and a different reference priority. Reconcile it with the newer audit and current code; do not assume either document describes the current build perfectly.

The source indicates a setup screen, career hub, multiple match types and HUD variants; inventory and verify the actual options and reachable flows in the running build. Do not assume a title screen, entrance sequence, settings screen, or PPV package exists just because it is included in this review.

## Ground rules and evidence

1. Inspect the current workspace and preserve existing work, assets, saves, and ROMs. Record the baseline and any local changes before beginning. Do not overwrite a career save during testing; use an isolated copy or temporary working directory and document the method.
2. Run the actual game, navigate it, and play representative matches when the environment permits. Source inspection and screenshots alone cannot establish game feel. If a controller, audio device, display, or human opponent is unavailable, record the limitation and the remaining manual test instead of claiming a pass.
3. Capture representative screenshots or video and timestamped notes where practical. For every material finding, provide the screen/mode, exact steps or inputs, expected and actual behavior, impact, and a source path or capture. Label findings **observed**, **code-supported**, or **unverified**. Separate defects from subjective design recommendations.
4. Preserve the game's arcade identity and recent gameplay work. Do not promise exact fidelity to a reference without measured evidence. A cinematic effect must not conceal inputs, combat, important HUD information, or match outcomes.
5. Evaluate the complete flow with keyboard and controller where available, including navigation, back/cancel, focus, repeat input, disabled/unavailable actions, and recovery from interruptions. Test audio as well as visuals. Note resolution, scaling, frame rate, input devices, versions, and settings used.
6. Prefer achievable improvements based on existing architecture and available assets. Identify art, audio, licensing, design, and engineering dependencies; do not assume access to licensed music, footage, logos, or new assets. Note where original or placeholder content is needed.

## Review plan and acceptance criteria

### 1. Baseline and player journey

Map every reachable screen and transition: launch, title/attract if present, match setup, roster and player selection, career, match start, entrances if present, pause, match result, rematch, return to menus, and exit. Include error or empty states, save/continue/new career, and settings/help if present. Record missing flows and places where players can get trapped, lose context, or accidentally overwrite progress.

**Deliverable:** a screen and transition inventory, annotated journey map, test environment, and baseline captures. Mark each flow tested, partially tested, unavailable, or absent.

### 2. Gameplay and match quality

Play singles first, then sample every available match type and ruleset, including tag, multi-person/Rumble, cage, ladder or weapons where exposed, and career. Verify the actual mode list rather than relying on old plans. Cover human versus CPU, two-player where possible, and a crowded match. Examine:

- Responsiveness, movement, targeting, readable contact, strikes, grapple and reversal choices, ropes/corners, ground actions, pins, submissions, referee, win conditions, and recovery from interruptions.
- Animation continuity, wrestler alignment and facing, hit reactions, impact/audio synchronization, camera framing, screen clutter, AI behavior, match pacing and comeback opportunities.
- Mode-specific rules, legal participants, entrances/eliminations where applicable, results, save progression, and repeat play. Note softlocks, unfair situations, controller conflicts, performance drops, and edge-of-ring/crowded scenarios.
- The reported G06 playtest scenarios: singles Hogan versus Perfect and a crowded match, including the F10 camera comparison, A+B run chord, walk-in grapple, and slam bounce. Report subjective observations separately from actual human sign-off.

**Deliverable:** reproducible issue list, mode coverage matrix, and a ranked gameplay feel assessment with suggested fixes and verification scenarios. Run relevant existing tests and report actual results, including failures and untested cases.

### 3. Complete menu and navigation system

Review hierarchy and clarity from launch through setup, roster selection, career, pause, results, and return paths. Check discoverability of modes, rules and controls; defaults; player/CPU assignment; selection feedback; focus states; back/cancel; rematch; persistent settings and saves; readable text; scaling; controller and keyboard parity; and consistency of visual language and sound. Include any missing screens or options as explicitly labeled proposals.

**Deliverable:** current screen map, usability issues, and a proposed end-to-end menu structure with screen-by-screen purpose, primary actions, navigation and states. Include a practical transition plan that preserves working flows and saves.

### 4. HUD and in-match broadcast graphics

Inspect every HUD variant and mode at typical and crowded moments, including tag legal status, multi-person identification, match clock, health/momentum/spirit, pin counts, prompts, career/title information, results, and any context indicators that actually exist. Exercise camera and HUD toggles where available. Check contrast, hierarchy, placement, overlap with wrestlers and ropes, small text, safe margins, color-independent identification, correctness, and behavior at different resolutions.

**Deliverable:** annotated screenshots and a proposed HUD specification for singles, tag and crowded matches, including what information appears, when, where, and how it changes. Recommend optional visibility/accessibility settings and reduced-motion behavior; make graphics subordinate to gameplay readability.

### 5. Ring entrances and match introductions

Determine whether entrances, introductions, walkouts, music, announcer calls, stage/ramp, wrestler-specific poses, nameplates and skip controls exist and work. Inspect singles, tag, career/title matches and timed Rumble arrivals separately. For missing or incomplete sequences, propose a staged solution with graceful fallbacks and no assumed new assets.

**Deliverable:** an entrance storyboard and state/transition outline: pre-match card, entrance order, wrestler identity, audio/crowd cues, walkout or compact alternative, ring arrival, introduction, bell, skip and interruption behavior. Specify multi-person timing, controller ownership, repeat-play length, asset needs, and a reduced-motion/shortened option. Test that skipping never changes the match setup or desynchronizes audio and gameplay.

### 6. Big PPV feel

Assess the full event arc: event branding and venue, arena/stage and crowd, match card, title stakes, graphics, introductions, lighting, commentary or announcer cues where available, music, crowd reactions, bell, near-falls, finish, victory, championship presentation, and post-match transition. Differentiate everyday matches from a major event without slowing every repeat match.

**Deliverable:** a cohesive PPV presentation brief and a moment-by-moment show rundown. Propose a minimum viable package using current assets, then optional upgrades. Include triggers and priority rules for sound, graphics and effects; performance budgets to measure rather than invented performance claims; accessibility/skip controls; and how the presentation varies by arena, match type and title stakes.

### 7. Consolidation and implementation roadmap

Rank findings by player impact and urgency, with severity, frequency, confidence, affected modes, evidence, likely cause, dependencies, effort estimate, and acceptance test. Separate gameplay correctness from presentation polish and identify quick wins versus structural work. Sequence implementation into small milestones: critical match completion and navigation, readable core HUD, coherent pre/post-match flow, entrances, then expanded PPV polish; adjust ordering based on evidence. Include regression risks, measurable checks, asset requests, and open decisions.

**Review completion gate:** all reachable flows and exposed modes are accounted for; each is tested or explicitly marked as limited, unavailable, or absent. Major claims have evidence, proposed changes have acceptance criteria, and outstanding manual playtests are clearly identified. Do not call the review a human gameplay sign-off.

## Copy-and-paste prompts for Antigravity

Use these in order. Each prompt should update the same review package and carry unresolved findings forward. If context runs short, leave a handoff containing completed work, evidence paths, limitations, and the next action.

### Prompt 1 — Establish the baseline

> Work in `D:\FrontPageSportsProWrestling`. Read `ANTIGRAVITY_GAMEPLAY_PRESENTATION_REVIEW.md` and the current plans and recent WrestleFest audit handoff. Inventory the current project, launch procedure, screens, modes, input methods, saves, assets, and existing tests. Launch the game if possible, capture baseline evidence, and map the complete player journey. Verify what actually exists; flag missing or inaccessible features and testing limitations. Preserve existing work and isolate career saves. Create a review package under `research/gameplay_presentation_review/` with a coverage matrix, evidence index, and findings log. Do not implement changes yet.

### Prompt 2 — Gameplay deep dive

> Continue the review package. Play and inspect singles first, then every exposed mode, career, and representative crowded matches. Evaluate controls, gameplay feel, collision, animation, AI, rules, pacing, wins, transitions, and performance. Exercise the G06 scenarios described in the handoff without claiming the player's sign-off. Run relevant existing tests and record exact results. For each issue supply reproducible steps, expected and actual behavior, impact, evidence, confidence, and a practical acceptance test. Separate defects from preferences and note anything you could not test.

### Prompt 3 — Menus and HUDs

> Continue the review package. Audit the entire reachable menu and navigation system and all in-match HUD variants using keyboard and controller where available. Include setup, roster/player assignment, career and saves, pause, results, rematch, settings/help if present, and all back/exit paths. Inspect readability and behavior in singles, tag, career, and crowded matches. Capture and annotate representative screens. Produce the current screen map, prioritized issues, a proposed menu hierarchy, and a mode-specific HUD specification. Mark missing screens as proposals and document any untested inputs or resolutions.

### Prompt 4 — Entrances and PPV presentation

> Continue the review package. Audit actual pre-match, entrance, in-match atmosphere, victory and post-match presentation, including visuals, sound, crowd, timing, transitions, title stakes, and skip behavior. Identify what exists and what does not. Create a practical entrance storyboard and a complete major-PPV show rundown for singles, tag, career/title matches and Rumble arrivals. Recommend an achievable first version using current assets and optional later upgrades, including original/placeholder asset needs, audio fallbacks, accessibility, repeat-play pacing, and verification criteria.

### Prompt 5 — Prioritize and hand off

> Consolidate all findings into a final executive assessment and a phased implementation backlog. Include evidence links, coverage and limitations, severity and effort, dependencies, specific acceptance criteria, regression checks, and outstanding player decisions. Resolve contradictions between old plans, the recent audit, and the current build with evidence. Provide a recommended first implementation slice with affected files and tests. Do not implement or report human playtest sign-off as complete unless separately authorized and actually obtained.

### Optional prompt 6 — Implement an approved slice

> Implement the specific roadmap slice I select. First inspect the relevant current code and preserve existing changes. Make the smallest cohesive improvement that satisfies its documented acceptance criteria; update the review package if the design changes. Run focused automated checks and a representative manual visual/audio/controller pass where available, record actual results and limitations, and provide before/after evidence. Keep other backlog items separate.

## Suggested review package

```text
research/gameplay_presentation_review/
  00_BASELINE_AND_COVERAGE.md
  01_GAMEPLAY_FINDINGS.md
  02_MENUS_AND_HUD.md
  03_ENTRANCES_AND_PPV.md
  04_PRIORITIZED_ROADMAP.md
  EVIDENCE_INDEX.md
  evidence/                 # screenshots, clips, logs, and annotations as available
```

For each finding use: **ID · severity · observed/code-supported/unverified · mode/screen · steps · expected/actual · player impact · evidence · likely cause · recommendation · acceptance test · status**. If an observation cannot be reproduced, say so and retain the original evidence. Keep implementation estimates and proposed designs clearly separate from verified behavior.
