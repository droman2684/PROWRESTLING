"""Export a set of game poses for one legend as solved 52-bone skinning matrices (for the Blender
pre-rendered sprite pipeline, tools/blender3d/render_sprites.py).

    .venv\\Scripts\\python tools\\export_pose_set.py hogan [--out build/sprites/hogan_poses.json]

Each clip is a list of frames; every frame is posed exactly as the 3D game poses it (render3d.poses),
solved onto that legend's own body (render3d.rig_solver).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402

from render3d import move_poses as MP  # noqa: E402
from render3d import poses as P  # noqa: E402
from render3d.appearance import look_for_entry  # noqa: E402
from render3d.renderer import MODELS_DIR  # noqa: E402
from render3d.rig_solver import RuntimeRigSolver  # noqa: E402
from roster import ROSTER_BY_ID  # noqa: E402


def clips(seed: int) -> dict:
    return {
        "stance": [P.wrestling_stance(i * 0.35, seed) for i in range(4)],
        "walk": [P.walk(i / 8.0) for i in range(8)],
        "run": [P.run(i / 6.0) for i in range(6)],
        "punch": [P.wrestling_punch(p, "R", 0.8) for p in (0.0, 0.08, 0.16, 0.22, 0.27, 0.34, 0.45, 0.65, 0.85)],
        "kick": [P.front_kick(p) for p in (0.0, 0.07, 0.13, 0.19, 0.25, 0.34, 0.46, 0.62, 0.8)],
        "body_hit": [P.body_hit(p, 1.0, 1.0) for p in (0.0, 0.07, 0.14, 0.3, 0.55, 0.8)],
        "fall": [P.fall_back(i / 7.0) for i in range(8)],
        "big_boot": [P.big_boot(p) for p in (0.0, 0.15, 0.30, 0.55)],
        "hit": [P.hit_react(p, 1.0, 1.0) for p in (0.0, 0.06, 0.12, 0.3, 0.55, 0.8)],
        "down": [P.sell_down(t, 0.5, seed) for t in (0.0, 1.0)],
        "taunt": [P.post_move_pose("finisher", 1.0, 2.2, seed)],
        # prototype additions
        "tie": [P.tie_struggle(i * 0.4, 29.0, seed, 1.0) for i in range(6)],
        "getup": [P.getup(i / 7.0) for i in range(8)],
        "elbow_drop": [MP.drop_pose("elbow_drop", z) for z in (20.0, 2.0)],
        "cover": [MP.cover_poses()[1]],
    }


# Moves rendered for the Hogan vs Warrior prototype (render3d.choreo choreography)
PROTO_MOVES = ("SNAPMARE", "ARM DRAG", "HEADBUTT", "HIP TOSS", "BODY SLAM", "VERTICAL SUPLEX", "BACKBREAKER",
               "PILEDRIVER", "ATOMIC DROP", "ATOMIC LEG DROP", "GORILLA PRESS")
MOVE_SAMPLES = 12
MOVES_OVERRIDE: tuple = ()          # --moves "BODY SLAM" (the prototype's basics set)


def move_slug(move: str, role: str) -> str:
    import re
    return "mv-" + re.sub(r"[^a-z0-9]+", "-", move.lower()).strip("-") + "-" + role


def move_clips() -> dict:
    """Per move, MOVE_SAMPLES frames over the choreography for each body (figure space)."""
    import math
    from render3d import choreo
    from render3d.renderer import Look
    out = {}
    for mv in (MOVES_OVERRIDE or PROTO_MOVES):
        keys = choreo.keys_for(mv)
        end = keys[-1].p
        atk, vic = [], []
        for i in range(MOVE_SAMPLES):
            p = end * i / (MOVE_SAMPLES - 1)
            a, v = choreo.actors(mv, p, (0.0, 0.0, 0.0, math.pi / 2), (0.0, 26.0, 0.0, -math.pi / 2), Look(), Look())
            # joints relative to each actor's own origin and facing (what the sprite is drawn from)
            atk.append({k: tuple(c) for k, c in a.joints.items()})
            vj = {k: (c[0], c[1], c[2] + v.z) for k, c in v.joints.items()}
            vic.append(vj)
        out[move_slug(mv, "atk")] = atk
        out[move_slug(mv, "vic")] = vic
    return out


def export(legend: str, joints_path: str | None = None) -> dict:
    entry = ROSTER_BY_ID[legend]
    look = look_for_entry(entry, overrides={})
    if joints_path:
        # fitted skeleton of an imported character (tools/blender3d/import_character.py)
        import json as _json
        fitted = _json.loads(Path(joints_path).read_text(encoding="utf-8"))
        solver = RuntimeRigSolver({n: np.asarray(p, float) for n, p in fitted.items()})
    else:
        d = np.load(MODELS_DIR / f"wrestler_{look.build}.npz")
        names = [str(x) for x in d["joint_names"]]
        solver = RuntimeRigSolver({n: d["joint_pos"][i] for i, n in enumerate(names)})
    out = {}
    for name, frames in clips(7).items():
        out[name] = []
        for j in frames:
            mats, _ = solver.solve(j)
            out[name].append(np.round(mats.reshape(len(mats), 16), 5).tolist())
    lk = {k: (list(v) if isinstance(v, tuple) else v) for k, v in look.__dict__.items()}
    allc = dict(clips(7))
    allc.update(move_clips())
    joints = {name: [{k: [round(float(c), 4) for c in v] for k, v in j.items()} for j in frames]
              for name, frames in allc.items()}
    return {"legend": legend, "name": entry["name"], "build": look.build, "look": lk, "clips": out,
            "joints": joints, "fig_pelvis_z": float(P.pose()["pelvis"][2]),
            "noground": [c for c in joints if c.startswith("mv-") or c in ("elbow_drop",)]}


def main(argv) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 1
    legend = argv[1]
    global MOVE_SAMPLES, MOVES_OVERRIDE
    if "--samples" in argv:
        MOVE_SAMPLES = int(argv[argv.index("--samples") + 1])
    if "--moves" in argv:
        MOVES_OVERRIDE = tuple(m.strip() for m in argv[argv.index("--moves") + 1].split(","))
        if "BODY SLAM" in MOVES_OVERRIDE:
            from render3d import choreo
            choreo.BODY_SLAM_CARRY = ((8, 56), (9, 57))     # sprite prototype: across the shoulders
            choreo._CACHE.clear()
        if "VERTICAL SUPLEX" in MOVES_OVERRIDE:
            from render3d import choreo
            choreo.SUPLEX_DELAYED = True                    # sprite prototype: the held, delayed suplex
            choreo._CACHE.clear()
    out = Path(argv[argv.index("--out") + 1]) if "--out" in argv else ROOT / "build" / "sprites" / f"{legend}_poses.json"
    data = export(legend, argv[argv.index("--joints") + 1] if "--joints" in argv else None)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data), encoding="utf-8")
    print(f"wrote {out}: " + ", ".join(f"{k} x{len(v)}" for k, v in data["clips"].items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
