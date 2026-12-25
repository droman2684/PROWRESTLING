"""WRC2: run the RC gate list and report every failure.

    python tests/run_all_gates.py              # every required gate, 4 at a time
    python tests/run_all_gates.py -j 1         # one at a time
    python tests/run_all_gates.py --deferred   # also run the deferred gates (reported, never counted)
    python tests/run_all_gates.py --only render3d_rc12 tag_team3d

Exit code: 0 when every required gate passed, 1 otherwise. Unlike the old runner it never stops at the
first failure: it prints a table of every gate, then the tail of each failing gate's output.

GATES is the curated list: gates that guard the 3D game, all expected green. DEFERRED gates measure
something a later RC owns; they move back into GATES when that RC lands. Gates for the archived 2D
game were retired to tests/retired_2d/ (WRC2.1, see the README there).

The user's save and settings files sit in the repo root and some gates write there. The runner backs
them up first, restores any that a gate changed, and counts that as a failure; a gate that changes a
tracked file fails the run too.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS_DIR = ROOT / "tests"
TIMEOUT_S = 900

GATES = (
    # simulation core shared by the 3D game
    "test_phase1_simulation_gate.py",
    "test_opponent_facing_lock_gate.py",
    "test_weapon_parity_gate.py",
    "test_classic_feel_gate.py",
    "test_competitive_action_gate.py",
    "test_render3d_phase9_gate.py",          # WRC5.1: back from deferred
    "test_wrc5_counters_gate.py",            # WRC5.2
    "test_wrc5_archetype_moves_gate.py",     # WRC5.3
    "test_wrc5_rules_gate.py",               # WRC5.5
    "test_wrc5_balance_gate.py",             # WRC5.6
    "test_wrc6_foot_lock_gate.py",           # WRC6.1
    "test_wrc6_walk_gait_gate.py",           # WRC6.3
    "test_wrc6_blend_gate.py",               # WRC6.4
    "test_wrc6_contact_gate.py",             # WRC6.5
    "test_wrc6_hand_shape_gate.py",          # WRC6.6
    "test_wrc6_review_sheet_gate.py",        # WRC6 RC gate
    "test_leg_realism_gate.py",              # after 2.0: leg and foot realism pass
    "test_difficulty_tools_gate.py",         # WRC7: back from deferred
    "test_wrc7_ai_bench_gate.py",            # WRC7.1
    "test_wrc7_tag_tactics_gate.py",         # WRC7.2
    "test_wrc7_multiman_tactics_gate.py",    # WRC7.3
    "test_wrc7_pacing_gate.py",              # WRC7.4
    "test_wrc8_occlusion_gate.py",           # WRC8.1
    "test_wrc8_ref_count_gate.py",           # WRC8.2
    "test_wrc8_crowd_gate.py",               # WRC8.3
    "test_wrc8_visual_baselines_gate.py",    # WRC8.4
    "test_wrc9_broadcast_gate.py",           # WRC9
    "test_wrc10_audio_gate.py",              # WRC10
    "test_wrc11_controls_gate.py",    # WRC11
    "test_wrc11_bots_gate.py",        # WRC11: pad and keyboard+mouse bots, title to result
    "test_wrc12_gate.py",             # WRC12: one shell, booker, Career / Federation depth, saves, soak
    "test_wrc13_roster_gate.py",      # WRC13: one roster, editor, created wrestlers everywhere, import/export
    "test_wrc14_release_gate.py",     # WRC14: presets, slim build, ready marker, installer
    "test_wrc14_perf_gate.py",        # WRC14: frame and load budgets (in SERIAL: runs alone)
    "test_wrc15_release_gate.py",     # WRC15: rules at many seeds, long runs, old saves, playtests, release
    "test_wrc16_gate.py",             # WRC16: 3D weapons & desk, real GASSED, rating calibration, UI & copy honesty
    "test_wrc17_gate.py",             # WRC17: silent-booth ticker (no TTS), 5x commentary & psychology, 14 themes
    "test_wrc18_gate.py",             # WRC18: timing lock-up, 6-drill Dojo, close-up move/pin fixes & ref legs
    "test_wrc19_gate.py",             # WRC19: Elimination Chamber dome/pods, Titantron/truss/signs, 3D managers & Career beats
    "test_wrc20_gate.py",             # WRC20: Deepened CAW (two-tone, moveset, finisher, pose, theme), modular ui3d & perf
    "test_wrc25_gate.py",             # WRC25: grips, heads beside bodies, one drawing of each man, clean blends
    "test_wrc26_gate.py",             # WRC26: Eye Rake, Chokehold, kits for all, moves on groggy and whipped men
    "test_wrc27_gate.py",             # WRC27: captured bumps, get-ups and strike bodies
    "test_wrc28_gate.py",             # WRC28: no parachute under a raised arm
    "test_wrc29_gate.py",             # WRC29: the low TV camera
    "test_wrc30_gate.py",             # WRC30: the move announced is the move shown
    "test_wrc31_gate.py",             # WRC31: strikes connect; NORMAL counters rarely
    "test_wrc32_gate.py",             # WRC32: set-up, big move, his turn; fewer falls
    "test_wrc33_gate.py",             # WRC33: cage climb and escape; Superplex, Full Nelson Slam, Hair-Pull
    "test_wrc34_gate.py",             # WRC34: match music, 30 s entrances, own songs and pictures, the big screen
    "test_wrc35_gate.py",             # WRC35: walking from the hips, in every direction
    "test_wrc36_gate.py",             # WRC36: the run, the whole body, ropes included
    "test_wrc37_gate.py",             # WRC37: the arcade's own music, whole tunes in its own order
    "test_wrc38_gate.py",             # WRC38: the referee: his stride, his count, his scenes
    "test_wrc38_moves_gate.py",       # WRC38.3: steps, trailing limbs, breath and settle between a move's keys
    "test_wrc39_gate.py",             # WRC39: no slow motion on finishers; comebacks that turn a match
    "test_wrc42_gate.py",             # WRC42: the referee stops smoothly; nothing left to load in an entrance
    "test_wrc43_gate.py",
    "test_wrc44_gate.py",             # WRC44: hands that close finger by finger; a crowd of real people
    "test_wrc45_gate.py",             # WRC45: through the ropes as a man can; ropes that bodies bend
    "test_wrc47_mat_gate.py",         # WRC47: rolls that turn him over, get-ups that start from how he lies, no skating
    "test_wrc48_gate.py",             # WRC48: the CPU rolls away from drops, stomps and dives; no attacks off the mat
    "test_wrc49_gate.py",             # WRC49: getting up on hands, knees and boots that hold him; no arm behind his back
    "test_wrc40_gate.py",             # WRC40: the frame-time savings change nothing that is drawn
    "test_wrc24_gate.py",             # WRC24: elbows, shoulders, spine and neck inside human ranges
    "test_wrc23_gate.py",             # WRC23: human timing: strikes, throw weight, knockdowns, breath & groggy
    "test_wrc22_gate.py",             # WRC22: the arcade app's Title Ladder & 1-4 player Royal Rumble
    "test_wrc21_gate.py",             # WRC21: Movement & Animation Realism Overhaul (foot roll, weight-class, load-bearing grapples, clavicles, landings)
    "test_active_roster_gate.py",     # WRC13.1: rewritten for the one roster source
    "test_ratings_impact_gate.py",
    "test_chain_wrestling_gate.py",
    "test_archetype_movesets_gate.py",
    "test_wrestler_identity_gate.py",
    "test_striking_mechanics_gate.py",
    "test_grappling_mechanics_gate.py",
    "test_combat_handoff_phase3_gate.py",
    "test_non_grapple_env_gate.py",
    "test_running_kick_dropkick_gate.py",
    "test_human_movement_audit_gate.py",
    "test_p0_movement_realism_gate.py",
    "test_3d_depth_phases12_gate.py",
    # 3D renderer phases and RCs
    "test_render3d_phase1_gate.py",
    "test_render3d_phase2_gate.py",
    "test_render3d_phase3_gate.py",
    "test_render3d_phase45_gate.py",
    "test_render3d_phase67_gate.py",
    "test_render3d_phase8_gate.py",
    "test_render3d_phase10_gate.py",
    "test_render3d_rc3_rc4_gate.py",
    "test_render3d_rc5_rc6_gate.py",
    "test_render3d_rc7_gate.py",
    "test_render3d_rc10_gate.py",
    "test_render3d_rc11_gate.py",
    "test_render3d_rc12_gate.py",
    # AAA-1 to AAA-7 and finishers
    "test_aaa1_unification_and_broadcast_gate.py",
    "test_aaa2_combat_physics_ref_gate.py",
    "test_aaa3_hdr_visuals_camera_gate.py",
    "test_aaa4_broadcast_replay_hud_gate.py",
    "test_aaa5_multiman_coop_ux_gate.py",
    "test_aaa6_universe_caw_booker_gate.py",
    "test_finisher_batch1_gate.py",
    "test_finisher_batch2_gate.py",
    "test_finisher_all36_gate.py",
    # modes, presentation and audio
    "test_match_modes3d_gate.py",
    "test_tag_team3d_gate.py",
    "test_title_ladder3d_gate.py",
    "test_career3d_gate.py",
    "test_federation_rumble3d_gate.py",
    "test_entrances3d_gate.py",
    "test_crowd_audio3d_gate.py",
    "test_wrestlefest_audio_fidelity_gate.py",
    "test_menu_2k_ui_gate.py",
    "test_desktop_ui_calendar_gate.py",
)

# Gates that time real rendering: run alone after the parallel batch, so other gates' load can't fail them.
SERIAL = ("test_3d_depth_phases12_gate.py",
          "test_wrc14_perf_gate.py")       # WRC14: 60 fps at 1080p, load budgets

# Gates that measure what a later RC fixes: run with --deferred, reported but not counted.
DEFERRED: dict = {}   # WRC13 settled the last two (see tests/retired_2d/README.md for rc1_rc2)

# The old runner set FPSPW_FULL_ROSTER for content gates; the 3D gates run as the game does.
ACTIVE_ROSTER_GATES = ("test_render3d_", "test_classic_feel_gate", "test_active_roster_gate",
                       "test_striking_mechanics_gate", "test_grappling_mechanics_gate")


def gate_env(script: str) -> dict:
    env = dict(os.environ)
    env.setdefault("SDL_AUDIODRIVER", "dummy")      # always test on mute
    # WRC13: each gate gets an empty roster folder (created wrestlers, edits, exports), so the player's
    # roster never leaks into a gate and one gate's created wrestlers never reach another
    env["FPSPW_ROSTER_DIR"] = tempfile.mkdtemp(prefix="gate_roster_")
    # WRC15: saves and settings (game_settings.json, controls.json, the mode saves) go to an empty folder too
    env["FPSPW_USER_DIR"] = tempfile.mkdtemp(prefix="gate_user_")
    env.setdefault("SDL_VIDEODRIVER", "dummy")
    env["PYTHONIOENCODING"] = "utf-8"
    if not script.startswith(ACTIVE_ROSTER_GATES):
        env["FPSPW_FULL_ROSTER"] = "1"
    else:
        env.pop("FPSPW_FULL_ROSTER", None)
    return env


def user_files() -> list[Path]:
    """The user's local saves and settings in the repo root (the git-ignored *.json there)."""
    return sorted(p for p in ROOT.glob("*.json") if p.is_file())


def _digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else ""


def tracked_changes() -> set[str]:
    """Tracked files that differ from HEAD (a gate must not leave any behind)."""
    r = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=str(ROOT),
                       capture_output=True, text=True)
    return set(r.stdout.splitlines()) if r.returncode == 0 else set()


def _kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    else:
        try:
            os.killpg(pid, 9)
        except OSError:
            pass


def run_gate(script: str) -> dict:
    t0 = time.perf_counter()
    kw = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    proc = subprocess.Popen([sys.executable, str(TESTS_DIR / script)], cwd=str(ROOT), env=gate_env(script),
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    try:
        out, _ = proc.communicate(timeout=TIMEOUT_S)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        _kill_tree(proc.pid)                  # the whole tree: a hung child must not hold the pipe open
        try:
            out, _ = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            out = b""
        code = "timeout"
    return {"gate": script, "code": code, "secs": time.perf_counter() - t0,
            "out": (out or b"").decode("utf-8", errors="replace")}


def main() -> int:
    ap = argparse.ArgumentParser(description="Run the RC gate list")
    ap.add_argument("-j", "--jobs", type=int, default=4)
    ap.add_argument("--deferred", action="store_true", help="also run the deferred gates (not counted)")
    ap.add_argument("--only", nargs="*", help="run only gates whose names contain these words")
    a = ap.parse_args()

    missing = [g for g in (*GATES, *DEFERRED) if not (TESTS_DIR / g).exists()]
    if missing:
        print(f"missing gate files: {missing}")
        return 1
    gates = list(GATES) + (list(DEFERRED) if a.deferred else [])
    if a.only:
        gates = [g for g in gates if any(w in g for w in a.only)]

    backup = Path(tempfile.mkdtemp(prefix="gates_user_files_"))
    before = {}
    for p in user_files():
        shutil.copy2(p, backup / p.name)
        before[p.name] = _digest(p)

    git_before = tracked_changes()
    t0 = time.perf_counter()
    try:
        results = []

        def report(res: dict) -> None:
            ok = res["code"] == 0
            tag = "pass" if ok else ("TIME" if res["code"] == "timeout" else "FAIL")
            note = f"  (deferred: {DEFERRED[res['gate']]})" if res["gate"] in DEFERRED else ""
            alone = "  (run alone)" if res["gate"] in SERIAL else ""
            print(f"{tag}  {res['secs']:6.1f}s  {res['gate']}{note}{alone}", flush=True)
            results.append(res)

        with ThreadPoolExecutor(max(1, a.jobs)) as ex:
            for res in ex.map(run_gate, [g for g in gates if g not in SERIAL]):
                report(res)
        for g in (g for g in gates if g in SERIAL):
            report(run_gate(g))
    finally:
        changed = []
        for name, digest in before.items():
            p = ROOT / name
            if _digest(p) != digest:
                shutil.copy2(backup / name, p)
                changed.append(name)
        new = sorted(set(p.name for p in user_files()) - set(before))
        shutil.rmtree(backup, ignore_errors=True)

    dirtied = sorted(tracked_changes() - git_before)
    failed = [r for r in results if r["code"] != 0 and r["gate"] not in DEFERRED]
    for r in failed:
        tail = "\n".join(r["out"].strip().splitlines()[-25:])
        print(f"\n================ {r['gate']} (exit {r['code']}) ================\n{tail}")
    if changed:
        print(f"\nA gate changed the user's files {changed}; they were restored from the backup.")
    if new:
        print(f"\nNote: gates left new files in the repo root: {new}")
    req = [r for r in results if r["gate"] not in DEFERRED]
    print(f"\n{len(req) - len(failed)}/{len(req)} required gates passed in {time.perf_counter() - t0:.0f}s"
          + (f"; {len(results) - len(req)} deferred gates run, not counted" if a.deferred else ""))
    return 1 if (failed or changed or dirtied) else 0


if __name__ == "__main__":
    sys.exit(main())
