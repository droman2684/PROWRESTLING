"""Run every paired move through the real match simulation and record its frames.

    .venv\\Scripts\\python tools\\move_inventory.py [--json out.json] [--report]

For each move (MOVE_DEFS + PAIRED_MOVE_SPECS + finishers) a Classic headless match starts the throw
directly and records, every tick: attacker/victim pose names, body angles, heights, forward offsets
and the grip type. The result drives the 3D paired-move library (render3d/move_poses.py) and its
coverage report. Always runs muted.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import main  # noqa: E402
from grapple_moves_v2 import PAIRED_MOVE_SPECS  # noqa: E402
from moves import MOVE_DEFS  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

SKIP = {"IRISH WHIP"}           # a release into a rope run, not a paired body move


def all_moves() -> list[str]:
    names = set(MOVE_DEFS) | set(PAIRED_MOVE_SPECS)
    return sorted(n for n in names if n not in SKIP)


def record_move(name: str, seed: int = 1) -> dict:
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": ["hogan", "bret"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=seed)
    p1, p2 = sim.wrestlers[:2]
    p1.x, p1.y, p2.x, p2.y = 600.0, 385.0, 662.0, 385.0
    p2.damage = 60.0
    if not sim.match.try_grapple(p1, p2, sfx):
        return {"error": "no grapple"}
    it = sim.match.interaction_for(p1)
    it.winner, it.loser = p1, p2
    try:
        it.start_throw(name, sfx, sim.match, allow_reverse=False)
    except Exception as exc:  # moves that only exist as submissions etc.
        return {"error": f"{type(exc).__name__}: {exc}"}
    frames = []
    for _ in range(60 * 8):
        sim.clock.tick += 1
        try:
            sim.step_fixed_tick(sim.clock.tick, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
        except KeyError as exc:      # holds / ground drops are not throwable via start_throw
            return {"error": f"not a throw ({exc})", "frames": []}
        mf = it.last_move_frame
        if mf is not None:
            frames.append({
                "atk_pose": mf.atk_pose, "vic_pose": mf.vic_pose, "grip": getattr(mf, "grip", "none"),
                "atk_angle": int(mf.atk_angle), "vic_angle": int(mf.vic_angle),
                "atk_z": round(float(mf.atk_z), 1), "vic_z": round(float(mf.vic_z), 1),
                "atk_dx": round(float(mf.atk_dx), 1), "vic_dx": round(float(mf.vic_dx), 1),
                "vic_same_facing": bool(mf.vic_same_facing),
            })
        if it.done:
            break
    return {"frames": frames, "kind": it.kind, "ticks": len(frames)}


def build_inventory() -> dict:
    inv = {}
    for n in all_moves():
        inv[n] = record_move(n)
    return inv


def pose_vocabulary(inv: dict) -> dict:
    """pose name -> {"role": atk/vic, "moves": [...], "max_angle": deg, "max_z": px, "grips": [...]}"""
    vocab: dict = {}
    for mv, rec in inv.items():
        for f in rec.get("frames", []):
            for role in ("atk", "vic"):
                p = f[f"{role}_pose"]
                if not p:
                    continue
                v = vocab.setdefault(p, {"roles": set(), "moves": set(), "max_angle": 0, "max_z": 0.0, "grips": set()})
                v["roles"].add(role)
                v["moves"].add(mv)
                v["max_angle"] = max(v["max_angle"], abs(((f[f"{role}_angle"] + 180) % 360) - 180))
                v["max_z"] = max(v["max_z"], f[f"{role}_z"])
                v["grips"].add(f["grip"])
    return vocab


def main_cli():
    inv = build_inventory()
    vocab = pose_vocabulary(inv)
    if "--json" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--json") + 1])
        out.write_text(json.dumps(inv, indent=1), encoding="utf-8")
        print("wrote", out)
    ok = sum(1 for r in inv.values() if r.get("frames"))
    print(f"moves recorded: {ok}/{len(inv)}   distinct poses: {len(vocab)}")
    if "--report" in sys.argv:
        for p, v in sorted(vocab.items()):
            print(f"  {p:28s} {'/'.join(sorted(v['roles'])):7s} z<={v['max_z']:6.1f} ang<={v['max_angle']:3d} "
                  f"grips={','.join(sorted(v['grips']))} moves={len(v['moves'])}")
        bad = {k: v["error"] for k, v in inv.items() if "error" in v or not v.get("frames")}
        if bad:
            print("not recorded:", bad)


if __name__ == "__main__":
    main_cli()
