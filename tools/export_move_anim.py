"""Export one paired move as solved skeleton animation for inspection in Blender.

    .venv\\Scripts\\python tools\\export_move_anim.py "VERTICAL SUPLEX" [--out build/moves/vertical_suplex.json]
    then:
    blender --python tools/blender3d/import_move_anim.py -- build/moves/vertical_suplex.json

The move runs in a muted SIM3D match; every tick both wrestlers are posed exactly as the game draws
them (render3d.sim_bridge + move_poses, contact IK included) and their 52-bone skinning matrices are
written out with world placement and attire colours. The Blender script rebuilds both bodies as
rigged meshes and keyframes them, so a move can be scrubbed, inspected and compared frame by frame.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402

import main  # noqa: E402
from render3d import sim_bridge as SB  # noqa: E402
from render3d.renderer import MODELS_DIR  # noqa: E402
from render3d.rig_solver import RuntimeRigSolver  # noqa: E402
from test_phase1_simulation_gate import DummySFX  # noqa: E402

_SOLVERS: dict = {}


def solver_for(build: str) -> RuntimeRigSolver:
    if build not in _SOLVERS:
        d = np.load(MODELS_DIR / f"wrestler_{build}.npz")
        names = [str(x) for x in d["joint_names"]]
        _SOLVERS[build] = RuntimeRigSolver({n: d["joint_pos"][i] for i, n in enumerate(names)})
    return _SOLVERS[build]


def export(move: str, p1: str = "hogan", p2: str = "bret", seed: int = 3) -> dict:
    sim = main.MatchSimulation(assets_dir=str(ROOT / "assets"), root_dir=str(ROOT), seed=seed, load_assets=False)
    sfx = DummySFX()
    sim.start_match({"roster_ids": [p1, p2], "p2_is_human": True, "match_mode": "SINGLES", "sim_style": "sim3d"},
                    sfx, seed=seed)
    a, b = sim.wrestlers[:2]
    a.x, a.y, b.x, b.y = 610.0, 360.0, 672.0, 360.0
    a.set_facing_angle(0.0)
    b.set_facing_angle(math.pi)
    if not sim.match.try_grapple(a, b, sfx):
        raise RuntimeError("could not start the grapple")
    it = sim.match.interaction_for(a)
    it.winner, it.loser = a, b
    it.start_throw(move, sfx, sim.match, allow_reverse=False)
    frames = []
    while not it.done and len(frames) < 900:
        sim.clock.tick += 1
        sim.step_fixed_tick(sim.clock.tick, (0, 0, False), (0, 0, False), sfx)
        row = []
        for act in SB.actors_for(sim)[:2]:
            mats, _ = solver_for(act.look.build).solve(act.joints)
            row.append({"build": act.look.build, "x": act.x, "y": act.y, "z": act.z, "facing": act.facing,
                        "scale": act.look.scale, "mats": np.round(mats.reshape(len(mats), 16), 5).tolist()})
        frames.append(row)
    looks = []
    for w in (a, b):
        lk = SB.look_for(w)
        looks.append({"name": w.name, "build": lk.build, "skin": lk.skin, "trunks": lk.trunks, "boots": lk.boots,
                      "kneepads": lk.kneepads, "hair": lk.hair, "trim": lk.trim})
    return {"move": move, "fps": 60, "looks": looks, "frames": frames}


def main_cli():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    move = sys.argv[1]
    slug = re.sub(r"[^a-z0-9]+", "_", move.lower()).strip("_")
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else ROOT / "build" / "moves" / f"{slug}.json"
    data = export(move)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data), encoding="utf-8")
    print(f"wrote {out} ({len(data['frames'])} frames)")


if __name__ == "__main__":
    main_cli()
