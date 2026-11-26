# WrestleFest Audio Extraction and Integration
## Master execution specification for Antigravity
Version 2.0 | Windows-first | Engine-agnostic | Evidence-driven

## 1. Mission

Use the supplied WWF WrestleFest arcade ROM as a reference to recover audio samples, catalog synthesized sounds and music, establish the original sound-command and gameplay-event relationships, and improve the existing wrestling game's audio fidelity. Preserve the target game's graphics, roster, controls, gameplay logic and unrelated functionality. This is an audio research and integration project, not a new game.

The agent must distinguish **extracting sound**, **reproducing playback**, and **reproducing event timing**. A correct slam sample played at the wrong frame is a failed fidelity result. Never invent sample IDs, ROM offsets, sound commands, clock rates or event mappings. This specification is a plan, not a report of completed ROM inspection.

### Execution objective
Integrate recovered WrestleFest sounds directly into the existing game's normal audio pipeline. Make the new audio the default in the playable game. Run all phases continuously, using technical checks rather than user approval gates. Ask only for missing inputs or genuine blockers. Preserve the baseline through version control or a backup, not mandatory runtime profiles.

## 2. First-run prompt and folder discovery

Copy this prompt into Antigravity after placing this file in the workspace:

> Read WrestleFest_Audio_Extraction_and_Integration_v2.md in full and execute the entire project from A00 through A14. Ask me only for missing paths to my existing wrestling game, WrestleFest ROM, research workspace, and optional previous research or MAME installation. Automatically discover the engine, build system, audio assets and event architecture. Download and configure missing tools from official sources. Extract and catalog the original WrestleFest audio, trace sound commands, measure frame-level timing, compare against my current game, and integrate the recovered audio directly into the game as its default audio. Continue through every phase without waiting for approval between steps. Build, run, test and fix the implementation. Preserve existing graphics, controls and unrelated gameplay. Use verified evidence rather than invented mappings; retain existing sounds for events that cannot yet be mapped. Maintain persistent progress and report genuine blockers, unresolved findings and the final playable build location.

Create `config/project.local.json` (ignored by Git) with the following fields, replacing nulls with user-confirmed absolute paths:

```json
{
  "target_game_root": null,
  "rom_path": null,
  "rom_directory": null,
  "research_root": null,
  "prior_research_root": null,
  "mame_executable": null,
  "mame_source_root": null,
  "rom_set": "wwfwfest",
  "target_engine": null,
  "target_build_command": null,
  "target_test_command": null
}
```

Resolve and validate paths; reject output paths inside ROM archives or accidental overlap with source directories. Inventory file types, engine manifests, build scripts, audio resources, audio event dispatchers, animation markers, physics/game loop, save states, and existing tests. Record Git commit and dirty state; never reset user changes. Hash ROM ZIP and individual entries with SHA-256; record exact MAME version and source revision. Install missing tools as needed and record changes. Request assistance only if permissions or missing inputs prevent execution.

## 3. Required tools and installation

Use official sources. Verify release hashes/signatures where provided, record versions and installation paths, and avoid unattended administrator changes. Prefer a pinned stable MAME release and matching source tag. Windows PowerShell examples below are templates; resolve actual executable paths. Do not assume commands succeeded without checking exit codes and output.

| Tool | Official source | Role |
|---|---|---|
| MAME | https://www.mamedev.org/release.html | Emulation, debugger, WAV recording, Lua |
| MAME source | https://github.com/mamedev/mame | Authoritative driver, chip implementation and routing |
| Python 3 | https://www.python.org/downloads/ | Extraction, manifests, analysis, tests |
| Git | https://git-scm.com/downloads | Source revisions and rollback |
| FFmpeg | https://ffmpeg.org/download.html | Audio inspection, conversion and synchronized review |
| Ghidra (optional initially) | https://github.com/NationalSecurityAgency/ghidra/releases | Main CPU and sound CPU disassembly |
| Audacity (optional) | https://www.audacityteam.org/download/ | Manual waveform listening and inspection |
| MAME documentation | https://docs.mamedev.org/ | Version-specific debugger, Lua and CLI APIs |

Install MAME by downloading the official Windows binary and extracting it to a dedicated tools directory. Install Python and Git using official installers; enable PATH if desired. For FFmpeg use a Windows build linked from its official download page. For Ghidra, read the selected release's installation guide and install its required JDK from a trusted vendor; do not guess the Java version. No custom MAME compilation is required initially.

```powershell
# Run in the research root after tools are installed.
python --version
git --version
ffmpeg -version
ffprobe -version
& $Mame -help
& $Mame -listfull wwfwfest
& $Mame -rompath $RomDir -verifyroms wwfwfest
& $Mame -listxml wwfwfest | Set-Content -Encoding utf8 rom_machine.xml
python -m venv .venv
& .\.venv\Scripts\python.exe -m pip install numpy scipy soundfile pytest
& .\.venv\Scripts\python.exe -m pip freeze | Set-Content requirements.lock.txt
```

Set `$Mame` and `$RomDir` from validated configuration first. Verify the exact set name; regional variants may differ. If ROM verification fails, report missing or mismatched files; do not substitute another set silently. Use `-showusage` and the matching documentation to verify CLI flags. Clone MAME source if needed (large repository); alternatively obtain the matching release source archive. Locate the driver using `git grep -n wwfwfest` or a local source search, not a guessed path. Optional Ghidra analysis must use the verified CPU architecture, ROM interleave, memory map and endianness. If building custom MAME becomes necessary, follow the matching official compilation instructions at https://docs.mamedev.org/initialsetup/compilingmame.html and isolate patches from upstream.

## 4. Research architecture and artifacts

```text
research_root/
  config/project.local.json
  docs/STATUS.md
  docs/DECISIONS.md
  docs/TOOLCHAIN.md
  docs/TARGET_AUDIO_AUDIT.md
  docs/HARDWARE_AUDIO_MAP.md
  docs/AUDIO_GAP_REPORT.md
  docs/INTEGRATION_PLAN.md
  evidence/rom_manifest.json
  evidence/driver_references.json
  evidence/traces/
  evidence/scenarios/
  evidence/recordings/
  audio/raw_samples/
  audio/command_captures/
  audio/processed/
  manifests/sample_catalog.csv
  manifests/sound_commands.json
  manifests/event_map.json
  manifests/audio_pack.json
  tools/
  tests/
  reports/
```

Keep raw ROMs, temporary captures, memory dumps and generated research intermediates separate from runtime assets. Store code, schemas, reports and tests in organized directories. Every phase records inputs, tool versions, commands, outputs, hashes, evidence references, uncertainties and gate status in STATUS.md. Evidence classifications: VERIFIED (direct code/runtime evidence), OBSERVED (measured output), INFERRED (hypothesis), UNKNOWN. Use verified or observed mappings for integration; retain existing sounds for unresolved events.

## 5. Technical extraction strategy

WrestleFest is expected to use a Motorola 68000 main CPU, Z80 sound CPU, YM2151 FM synthesis and OKI MSM6295 ADPCM playback. Confirm the exact hardware, clocks, pin settings, bank mapping, stereo/mono routing, gains and interrupt/latch behavior from the matching MAME driver and runtime. Treat this as a starting hypothesis until verified.

### 5.1 Direct sample ROM decoding

Use the driver ROM definitions to identify the sample region, filenames, offsets, interleaving, reloads and banks. Reconstruct the logical region exactly as MAME sees it; a ZIP entry is not necessarily a complete chip address space. Implement `tools/extract_oki.py` with a dry-run inventory and explicit bank mapping. Standard MSM6295 tables commonly contain 8-byte entries with three-byte start and end addresses; verify address masks, inclusive end semantics, nibble order and table bounds against the matching MAME implementation. Validate each entry before decoding; reject out-of-range or malformed entries and log reasons. Preserve aliases and duplicate IDs in the catalog even when waveform hashes match.

Implement the ADPCM decoder using the documented chip algorithm or a compatible implementation. Match predictor initialization, step-index evolution, clipping, output scaling and nibble order. Derive native sample rate from the verified chip clock and divider/pin configuration, not from a guessed 8 kHz value. Keep native-rate mono PCM WAVs and untouched sample data hashes. Do not normalize, denoise, trim or resample the archival copy. Use synthetic test vectors and compare selected outputs against isolated MAME chip playback; document any amplitude or rounding differences.

### 5.2 Synthesized audio and sound commands

YM2151 music and effects are generated by chip register writes, not stored as ready-made WAVs. Trace main CPU writes to the sound latch, sound CPU reads, command dispatch, YM register writes and OKI commands. Distinguish sound command IDs from OKI sample IDs and multi-command protocols. Identify valid commands from disassembly and observed gameplay; do not blindly write arbitrary values to hardware or assume every byte is a sound ID.

Use a repeatable save state or reset state, invoke a verified command through its normal dispatch path, capture audio, and reset between trials. Record start/stop commands, loops, bank changes, volume, channel allocation and priority. Where feasible, isolate chip output via verified mixer controls or an instrumented MAME build. Do not claim that a mixed recording is an isolated stem. Preserve loop boundaries and document fade or stop behavior. Keep emulator-specific extraction code separate from the target runtime.

### 5.3 Runtime recording

```powershell
& $Mame wwfwfest -rompath $RomDir -window -debug -wavwrite "$Research\evidence\recordings\baseline.wav"
```

Set `$Research` from the configuration and create directories first. Confirm the flag on the installed version. MAME WAV recording is a mixed reference capture; verify its sample rate and channels using `ffprobe`. For deterministic scenarios use save states, controlled inputs and frame callbacks where supported. Capture native frame screenshots and a machine-readable frame log. If Lua cannot expose audio streams or exact chip timestamps, use debugger traces or a minimal source patch that logs emulated time and relevant chip writes. Keep wall-clock time separate from emulated time. Never rely on screen recording alone for exact sound trigger timing.

### 5.4 Synchronization and signal analysis

Record frame number, emulated timestamp, gameplay state, input, animation frame, event, command ID, chip write, first audible onset and sample end. Derive frame duration from the actual emulated screen timing. Map timestamps to PCM sample indices using the recorded output rate and a calibrated capture origin. Measure command-to-output latency separately from gameplay-event-to-command latency. Use waveform cross-correlation and energy/onset detection with manual listening verification; repeated or overlapping effects may make automated matching ambiguous. Record confidence and uncertainty bounds. Compare native PCM and resampled output only after documenting the conversion.

## 6. Catalog and runtime data contracts

`sample_catalog.csv` columns: asset_id, rom_set, region, bank, sample_id, start_offset, end_offset, native_rate_hz, channels, duration_ms, pcm_sha256, relative_path, description, confidence, evidence_id.

`sound_commands.json`: each record contains command_id (hex string), protocol/context, chip_targets, sample_ids, observed_scenarios, loop_behavior, stop_command, priority, gain, evidence_ids, confidence. Unknown fields are null, not invented defaults.

`event_map.json` example schema (illustrative, not measured):

```json
{
  "event": "combat.slam.impact",
  "reference_command": null,
  "asset_ids": [],
  "trigger_anchor": "verified_impact_event",
  "offset_emulated_ms": null,
  "priority": null,
  "cooldown_ms": null,
  "concurrency_group": "impact",
  "confidence": "UNKNOWN",
  "evidence_ids": [],
  "fallback_event": "combat.impact.generic"
}
```

`audio_pack.json` must identify pack version, provenance, file hashes, format, event-map version, and compatible target builds. Validate paths relative to pack root and reject traversal. No absolute user paths in shipped manifests. Missing assets must degrade gracefully to existing fallback or silence with a diagnostic; never crash gameplay.

## 7. Target audio integration design

Discover the actual engine before selecting APIs. For Godot, investigate AudioStreamPlayer/AudioStreamPlayer2D, buses and animation/event callbacks; for Unity, inspect AudioSource, AudioMixer and existing event systems; for other engines use their native equivalents. These are options, not assumptions about the target.

Introduce or adapt a single semantic audio event interface, e.g. `emit_audio(event_id, simulation_tick, actor_id, context)`. Dispatch from authoritative gameplay events, not arbitrary render callbacks. Use stable event-instance IDs to prevent duplicate playback from repeated animation callbacks, rollback or resimulation. Distinguish player-specific effects, global announcer/music, crowd loops and UI. Preserve pause, slow motion, scene transitions and existing volume controls. Avoid changing collision, damage or animation timing merely to align a sound; report underlying gameplay discrepancies to the fidelity audit.

Provide separate buses for impact, voice, crowd, music and UI where supported. Derive gain, panning, channel limits, interruption, retrigger and loop behavior from evidence; keep user-facing volume controls. Preload short effects and avoid disk I/O on the simulation thread. Stream long music where appropriate. Preserve archival files; generate target-format assets with deterministic conversion scripts, retaining native-rate originals. Do not apply automatic loudness normalization to every sample; it can destroy the reference mix. Use lossless WAV for short effects where practical, and engine-supported compressed formats for long tracks if appropriate. Document resampling, fades, loop points and any intentional deviations.

Import processed audio into the existing game's asset directory using its native importer. Route verified events to WrestleFest assets by default. Keep existing assets available for unresolved events and preserve the pre-change build or commit for comparison. No separate audio profiles are required. Add debug telemetry showing event, asset, simulation tick, enqueue time, playback start where measurable, voice count and suppression reason. Ensure the packaged game plays the imported assets without MAME or the source ROM.


## 8. Execution phases and full prompts

Execute sequentially and automatically advance when technical checks pass. A00–A10 establish the baseline and research evidence; A11 consolidates implementation tasks; A12–A14 implement, test and deliver. Independent tasks may continue when another task is blocked. Record reproducible commands, evidence paths, test output and unresolved issues. Fix failures and rerun tests before marking a phase complete. Do not wait for user sign-off between phases.

### A00 — Environment and project discovery
**Prompt:** Read sections 1–4. Request missing paths, identify engine/build system, inventory existing audio and prior research, establish a Git baseline without disturbing user changes, install missing tools, verify ROM set and tool versions, and create the manifest and directory structure. Record every command and result. Capture the baseline before modifying audio.

**Deliverables:** project.local.json, TOOLCHAIN.md, ROM manifest, target inventory, baseline commit and STATUS.md. **Gate:** verified ROM or explicit blocker, runnable target or documented blocker, working tools and research workspace.

### A01 — Existing game audio audit
**Prompt:** Inspect the target's source and assets. Trace every audio call site to its originating event, identify animation markers, duplicated dispatch, timing model, mixer buses, asset formats, preload behavior, latency and missing sounds. Capture a playable baseline with synchronized logs and audio. Identify any prior Royal Rumble assumptions. Do not tune anything.

**Deliverables:** TARGET_AUDIO_AUDIT.md, source file/line references, event inventory, baseline captures. **Gate:** reproducible baseline and mapped major audio pathways.

### A02 — Reference hardware and ROM mapping
**Prompt:** Inspect matching MAME driver and chip implementations. Confirm CPU architecture, sound latch, IRQs, ROM regions, banks, clocks, divider, routing and gains. Produce a verified memory map and cite exact source revision/file/line. Separate main CPU commands, Z80 dispatch and chip writes. Use Ghidra if runtime tracing is insufficient.

**Deliverables:** HARDWARE_AUDIO_MAP.md, driver references, ROM region map. **Gate:** verified sample region and sound path, or documented gaps with next experiments.

### A03 — Direct sample extractor
**Prompt:** Implement the validated OKI decoder described in section 5.1. Reconstruct logical ROM regions, enumerate valid table entries and banks, export native WAVs, record hashes and invalid entries, and write unit tests for bounds, nibble order, predictor and clipping. Compare representative samples with MAME playback. Do not normalize archival files.

**Deliverables:** extractor, raw samples, catalog, test vectors and comparison report. **Gate:** deterministic repeated hashes, no out-of-bounds reads, verified playback comparison or explicit unresolved mismatch.

### A04 — Sound command tracing
**Prompt:** Build a MAME debugger/Lua trace workflow using verified addresses and version-specific APIs. Log main CPU sound writes, Z80 reads and dispatch, chip commands and emulated timestamps. Capture representative gameplay and identify command protocols. Do not brute-force unknown commands. Document trace overhead and any missing visibility.

**Deliverables:** trace scripts, address map, command catalog, example traces. **Gate:** reproducible command-to-chip evidence for representative effects and music.

### A05 — Isolated playback and synthesized audio
**Prompt:** Build a repeatable command playback harness using verified valid commands and reset/save-state isolation. Capture individual effects, voices, music and loops where present. Identify stop/retrigger behavior and chip routing. Use mixer isolation or minimal emulator instrumentation if required. Label mixed captures accurately.

**Deliverables:** command recordings, playback harness, loop metadata, coverage report. **Gate:** reproducible captures with provenance; unresolved commands remain unknown.

### A06 — Audio catalog and listening review
**Prompt:** Merge sample and command catalogs. Create a local listening index with stable IDs, waveform thumbnails if useful, duration, hashes, source, aliases and confidence. Classify sounds by listening and observed use, not filename guesses. Keep raw and processed assets separate. Flag ambiguous sounds.

**Deliverables:** searchable catalog, local preview utility, duplicate/alias report. **Gate:** every exported asset has provenance and a unique stable ID; classifications are evidence-labeled.

### A07 — Frame-synchronized scenario capture
**Prompt:** Build deterministic scenarios for movement, punch hit/miss, kick, grapple initiation, grapple contest, throw, slam, landing, knockdown, recovery, rope bounce, corner interactions, pin/count/kickout, elimination, bell, match start/end, crowd changes and menu events where supported. Record frame logs, controller inputs, screenshots, sound commands and PCM. Repeat each scenario at least three times where deterministic; test different wrestlers and contexts. Mark unsupported actions not applicable.

**Deliverables:** scenario definitions, replay scripts, synchronized evidence and coverage matrix. **Gate:** calibrated timebase and reproducible traces; document nondeterminism and capture limitations.

### A08 — Timing, mix and priority analysis
**Prompt:** For each scenario, map gameplay events to command IDs and audible onset. Measure event-to-command and command-to-output delays, durations, overlaps, gains, loops, retrigger, interruption and channel limits. Use waveform matching plus manual listening. Record uncertainty, variation and exact evidence. Do not infer a universal rule from one move.

**Deliverables:** event_map.json, timing CSV, mix/priority report, uncertainty notes. **Gate:** major impact, voice, crowd and music events mapped or explicitly unresolved.

### A09 — Side-by-side target comparison
**Prompt:** Replay equivalent scenarios in the target game without changing behavior. Compare event timing in milliseconds and normalized reference frames, audio onset, impact alignment, missing/extra sounds, mix balance and voice contention. Align scenarios by semantic event rather than raw animation frame index. Produce synchronized A/B recordings and a ranked discrepancy report with source-level root causes.

**Deliverables:** AUDIO_GAP_REPORT.md, comparison captures, metrics and root-cause references. **Gate:** findings distinguish audio problems from underlying animation/gameplay problems; no unsupported claims.

### A10 — Integration design and asset pipeline
**Prompt:** Design the smallest compatible target audio changes. Specify event interface, asset manifest, conversion scripts, mixer routing, latency handling, fallback behavior, loop support, deduplication and regression tests. Build extraction and import tooling and validate schemas. Identify target asset paths and import settings. Estimate risk and rollback strategy.

**Deliverables:** INTEGRATION_PLAN.md, asset pipeline, schemas, proposed diffs and test plan. **Gate:** design addresses ranked gaps and preserves existing gameplay; implementation plan is ready.

### A11 — Implementation readiness and task ordering
**Prompt:** Consolidate verified findings into an actionable implementation queue. Prioritize impact effects, voices, crowd, music and UI according to measured gaps. Establish baseline-derived tolerances and a rollback point. Resolve missing mappings through additional experiments where feasible. Proceed automatically to A12; keep existing sounds for unresolved events.

**Deliverables:** implementation queue, baseline reference, acceptance metrics. **Gate:** actionable mappings and reproducible tests exist for the first implementation batch.

### A12 — Direct game integration
**Prompt:** Implement the integration plan in the existing game. Reuse its audio architecture where possible, add semantic event routing where necessary, import recovered WAVs and synthesized recordings into the native asset pipeline, and assign verified mappings as the default. Integrate impact effects, voice/referee, crowd, music and UI in separate reviewable changes. Retain existing sounds for unmapped events. Implement loop handling, gain, priority, deduplication and debug telemetry. Run tests after each batch and fix failures. Do not change gameplay rules or animation assets to compensate for audio mismatches.

**Deliverables:** working source changes, imported assets, event mappings, tests and playable build. **Gate:** game builds and plays with WrestleFest audio by default; no unrelated regressions.

### A13 — Automated fidelity and regression tests
**Prompt:** Run the recorded scenarios against baseline and revised builds. Compare event order, onset timing, duration, overlap, voice allocation, loop behavior and mix. Test missing/corrupt assets, repeated events, pause/resume, match restart, scene transitions, volume controls and performance. Verify gameplay traces remain unchanged for equivalent deterministic inputs. Verify the playable build contains and loads the expected audio assets without requiring the ROM or MAME at runtime.

**Deliverables:** machine-readable results, A/B recordings, performance metrics, packaged asset validation. **Gate:** technical tolerances met or deviations documented; no gameplay regressions.

### A14 — Human playtesting and handoff
**Prompt:** Provide a playable build or run instructions and baseline comparison recordings. Ask the user to assess impact, responsiveness, crowd atmosphere, voice timing, repetition and mix fatigue. Record feedback and propose narrow changes; update mappings when supported by evidence. Deliver final documentation, asset provenance, reproducible extraction commands, tests and rollback instructions.

**Deliverables:** final report, build instructions, user feedback, known limitations, rollback guide. **Gate:** playable build and successful smoke tests; record user feedback when available.

## 9. Acceptance criteria and test design

Adjust proposed tolerances for the target engine and capture precision. Aim for gameplay-event-to-audio onset within one reference frame for transferable effects, after accounting for measured output latency. Require exact event ordering and no duplicate events in deterministic tests. Compare durations within one reference frame or documented conversion tolerance. Loop seams should have no unintended gap/click; preserve intentional reference discontinuities. Measure mixer peak/clipping, relative gain and channel contention against reference, not arbitrary loudness targets. Measure latency distributions (median, p95, max) and CPU/frame-time impact; report hardware and buffer settings. Use a baseline-derived performance budget rather than invented thresholds.

Minimum automated tests: malformed ROM table; bank bounds; decoder vectors; deterministic hashes; catalog schema; missing asset fallback; invalid manifest path; event deduplication; priority/voice limits; loop stop; pause/resume; default audio loading; packaged asset availability; unchanged gameplay state trace. Use synthetic fixtures for decoder unit tests and extracted assets for local integration tests.

## 10. Session continuity and completion

At the end of each phase update STATUS.md with phase ID, status (NOT_STARTED/IN_PROGRESS/BLOCKED/PASS), commands, evidence, test results, decisions, remaining uncertainties and next prompt. Resume by reading configuration, STATUS.md and the relevant evidence; do not repeat passed work unless inputs or versions changed. Invalidate affected downstream results if ROM, emulator version, target commit or mapping changes. Never mark PASS solely because a report exists.

Final handoff must include the extraction utilities, catalog, timing and command maps, comparison evidence, integration code, reproducible build/test instructions, asset import instructions, known gaps, provenance manifest and rollback instructions. The user should be able to rebuild the audio library from their ROM without manually naming every sample.

## 11. Relationship to Wrestling Gameplay Fidelity Audit

This specification expands the audio phase of the broader audit. Share scenario IDs, frame clocks, wrestler state definitions and evidence references with that project. If a slam sound is late because the target's impact animation or damage event is late, report that as a gameplay discrepancy instead of hiding it with an arbitrary audio offset. The audio project can run independently, but any gameplay change belongs in the broader gameplay audit.
