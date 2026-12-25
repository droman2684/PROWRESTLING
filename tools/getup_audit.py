"""WRC49: every way off the mat, joint by joint against what a body can do, and as a film strip.

    python tools/getup_audit.py                         # the table
    python tools/getup_audit.py --sheet DIR [--only back_l] [--legend hogan]
"""
from __future__ import annotations

import argparse
import os
import sys
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "CLASSIC")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    if str(ROOT / p) not in sys.path:
        sys.path.insert(0, str(ROOT / p))

import numpy as np  # noqa: E402

CASES = [(f"back_{s}{e}", False, f) for s in "lr" for e in ("", "_slow") for f in (False, True)] \
    + [(f"{w}_{s}{e}", True, False) for w in ("front", "bear") for s in "lr" for e in ("", "_slow")]


def film(legend: str, clip: str, prone: bool, flat: bool, draw=None, damage: float = 40.0) -> list:
    """The get-up through the live path: [(u, live item, world matrix)]. draw(sim, (u, item, matrix)): each frame."""
    import mat_work
    from play3d import make_match
    from render3d import footwork as FW, recovery as R, sim_bridge as SB
    from render3d.camera import CameraDirector
    from sim_style import CENTER_X, CENTER_Y
    from render3d import mat_motion as MM
    was, sits = (mat_work.turns_over, R.pick_rise), MM.sits_right
    mat_work.turns_over, R.pick_rise = (lambda w: False), (lambda w, *_: clip + (R.lies(w) if prone else ""))
    try:
        SB._LIVE_FW.clear()
        sim, sfx = make_match(legend, "undertaker", 5, headless=True)
        w, o = sim.wrestlers[:2]
        w.control, o.control = "P1", "P2"
        cam = CameraDirector(aspect=16 / 9)
        cam.snap(SB.focus_points(sim))
        out = []

        def tick():
            o.x, o.y, o.vx, o.vy = CENTER_X + 230, CENTER_Y - 150, 0.0, 0.0
            sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
            sim.clock.tick += 1
            SB.scene(sim, cam.update(1 / 60, SB.focus_points(sim)))
            return next(i for i in SB.take_live() if i["legend"] == legend)
        for _ in range(12):
            tick()
        w.x, w.y, w.damage = CENTER_X - 20, CENTER_Y, damage
        w.set_facing_angle(0.0)
        MM.sits_right = lambda _: "_r" in clip
        w.start_state("down")
        w.down_prone = prone
        if flat:
            w.down_duration = 5.0
        for n in range(600):
            if flat and n == 40:
                w.start_state("getup")
            it = tick()
            if w.state == "getup":
                M = np.eye(4)
                M[:3, :3], M[:3, 3] = FW._rot(float(it["facing"])), it["foot"]
                out.append((w.state_time / max(1e-3, float(getattr(w, "getup_dur", 0.7))), it, M))
                if draw:
                    draw(sim, out[-1])
            elif out:
                break
        return out
    finally:
        (mat_work.turns_over, R.pick_rise), MM.sits_right = was, sits


def joints(F, legend: str) -> dict:
    """{(check, side): [degrees a frame]}"""
    import joint_audit as JA
    import leg_audit as LA
    from render3d.live_rig import get_live_rig
    rig = get_live_rig(legend)
    ref, lref, out = JA.Ref(rig), LA.RigRef(rig), defaultdict(list)
    for _, it, M in F:
        for k, v in JA.measure(it["skin"], ref).items():
            out[k].append(v)
        for s, m in LA.measure_rot(it["skin"], lref).items():
            for k, v in m.items():
                out[k, s].append(abs(v))
    return out


MASS = (("Hips", "Spine2", 0.497), ("Head", "Head", 0.081), ("LeftArm", "LeftForeArm", 0.028), ("RightArm", "RightForeArm", 0.028),
        ("LeftForeArm", "LeftHand", 0.022), ("RightForeArm", "RightHand", 0.022), ("LeftUpLeg", "LeftLeg", 0.100),
        ("RightUpLeg", "RightLeg", 0.100), ("LeftLeg", "LeftFoot", 0.061), ("RightLeg", "RightFoot", 0.061))
TOUCH = 1.3                               # in: this close to the mat is on it


class Body:
    """The drawn skin by part: how high each part is, and where his weight is over what he stands on."""

    def __init__(self, rig):
        self.rig = rig
        self.p4 = np.hstack([rig.pos.astype(float), np.ones((len(rig.pos), 1))])
        parts = {"handL": ("LeftHand",), "handR": ("RightHand",), "footL": ("LeftFoot", "LeftToeBase"), "footR": ("RightFoot", "RightToeBase"),
                 "shinL": ("LeftLeg",), "shinR": ("RightLeg",), "foreL": ("LeftForeArm",), "foreR": ("RightForeArm",),
                 "seat": ("Hips", "LeftUpLeg", "RightUpLeg"), "trunk": ("Hips", "Spine", "Spine1", "Spine2")}
        self.part = {k: np.nonzero(rig._dom(v))[0] for k, v in parts.items()}
        self.part = {k: v[::max(1, len(v) // 150)] for k, v in self.part.items()}

    def skin(self, S, ids):
        r = self.rig
        return sum(r.bw[ids, k, None] * np.einsum("nij,nj->ni", S[r.bi[ids, k]], self.p4[ids])[:, :3] for k in range(4))

    def measure(self, it, M) -> dict:
        S, r, out, near = it["skin"], self.rig, {}, []
        for k, ids in self.part.items():
            X = self.skin(S, ids)
            out[k] = float(X[:, 2].min())
            near.append(X[X[:, 2] < TOUCH, :2])
        B = {n: r.bone_world(n, S, np.eye(4)) for n in {x for m in MASS for x in m[:2]} | {"Neck"}}
        com = sum(w * 0.5 * (B[a] + B[b]) for a, b, w in MASS)
        out["off"] = _outside(np.concatenate(near), com[:2])
        side = B["RightArm"] - B["LeftArm"]
        side = side / np.linalg.norm(side)
        up = B["Neck"] - B["Hips"]
        up = up - side * float(up @ side)
        up = up / np.linalg.norm(up)
        fwd = np.cross(up, side)
        for s, sx in (("Left", -1.0), ("Right", 1.0)):
            el, ha = B[s + "ForeArm"] - B[s + "Arm"], B[s + "Hand"] - B[s + "Arm"]
            out["el_back" + s[0]] = float(-(el @ fwd)) / float(np.linalg.norm(el))      # 0 beside him, 1 straight behind
            out["ha_back" + s[0]] = float(-(ha @ fwd))
            out["ha_out" + s[0]] = float(ha @ side) * sx
            out["ha_up" + s[0]] = float(ha @ up)
        out["world"] = {k: (M @ np.append(B[k], 1.0))[:3] for k in ("LeftHand", "RightHand", "LeftFoot", "RightFoot", "Head", "Hips")}
        return out


def _outside(P, c) -> float:
    """How far the point c is outside the hull of the points P (0: inside)."""
    if len(P) < 3:
        return 99.0
    P = np.unique(np.round(P, 2), axis=0)
    P = P[np.lexsort((P[:, 1], P[:, 0]))]

    def half(pts):
        h = []
        for p in pts:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (p[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (p[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(p)
        return h[:-1]
    H = np.array(half(P) + half(P[::-1]))
    d, inside = 1e9, True
    for a, b in zip(H, np.roll(H, -1, axis=0)):
        e, q = b - a, c - a
        inside = inside and e[0] * q[1] - e[1] * q[0] >= 0
        t = max(0.0, min(1.0, float(q @ e) / max(1e-9, float(e @ e))))
        d = min(d, float(np.linalg.norm(q - e * t)))
    return 0.0 if inside else d


def trace(legend: str, cases, every: int = 5) -> None:
    from render3d.live_rig import get_live_rig
    B = Body(get_live_rig(legend))
    for clip, prone, flat in cases:
        print(f"--- {clip}{' flat' if flat else ''}\n   u   off | hand z L R | elbow back L R | hand back L R | out L R | up L R | foot z L R | shin L R | seat trunk")
        for i, (u, it, M) in enumerate(film(legend, clip, prone, flat)):
            if i % every == 0:
                m = B.measure(it, M)
                print(f"{u:.2f} {m['off']:5.1f} | {m['handL']:4.1f} {m['handR']:4.1f} | {m['el_backL']:+.2f} {m['el_backR']:+.2f} | {m['ha_backL']:+5.1f} {m['ha_backR']:+5.1f}"
                      f" | {m['ha_outL']:+5.1f} {m['ha_outR']:+5.1f} | {m['ha_upL']:+5.1f} {m['ha_upR']:+5.1f} | {m['footL']:4.1f} {m['footR']:4.1f} | {m['shinL']:4.1f} {m['shinR']:4.1f} | {m['seat']:4.1f} {m['trunk']:4.1f}")


def summary(legend: str, cases) -> dict:
    """{(clip, flat): the worst of what must hold}: planted hands and boots off the mat and sliding, anything under it,
    arms behind him, balance."""
    from render3d import getup_moves as GM, recovery as R
    from render3d.live_rig import get_live_rig
    B, out = Body(get_live_rig(legend)), {}
    for clip, prone, flat in cases:
        F, w = film(legend, clip, prone, flat), defaultdict(float)
        name = clip + (R.lies(SimpleNamespace(roster_id=legend)) if prone else "")          # (as film() names it)
        last = {}
        for u, it, M in F:
            m, on = B.measure(it, M), R.holds(name, u, prone, flat)
            w["under"] = max(w["under"], *(-m[k] for k in ("handL", "handR", "footL", "footR", "shinL", "shinR", "foreL", "foreR", "seat", "trunk")))
            for s, side in (("L", "Left"), ("R", "Right")):
                w["elbow_back"] = max(w["elbow_back"], m["el_back" + s])
                w["hand_behind"] = max(w["hand_behind"], m["ha_back" + s])
                for part, bone, held in (("hand", "Hand", on["palms"].get(s, (0.0,))[0] >= 1.0),
                                         ("foot", "Foot", (on.get("legs") or {}).get(s, (0.0, 0.0)) == (1.0, 1.0))):
                    p, was = m["world"][side + bone], last.get((part, s))
                    if held:
                        w[part + "_gap"] = max(w[part + "_gap"], m[part + s])
                        if was is not None:
                            w[part + "_slide"] += float(np.linalg.norm((p - was)[:2]))
                    last[part, s] = p if held else None
            w["off"] += m["off"] > 3.0
        w["off"] = w["off"] / max(1, len(F))
        out[clip, flat] = dict(w)
    return out


def limits() -> dict:
    import joint_audit as JA
    return {**JA.LIMITS, "hip_twist": 45.0, "knee_side": 10.0, "knee_twist": 35.0, "foot_roll": 25.0, "foot_turn": 25.0}


def table(legend: str, cases) -> dict:
    lim, res = limits(), {}
    for clip, prone, flat in cases:
        F = film(legend, clip, prone, flat)
        m = joints(F, legend)
        rows = []
        for (k, s), v in m.items():
            if k in lim and max(v) > lim[k]:
                over = [i for i, x in enumerate(v) if x > lim[k]]
                rows.append(f"{k}{'' if s == '-' else ' ' + s[0]} {max(v):.0f}/{lim[k]:.0f} u{F[over[0]][0]:.2f}-{F[over[-1]][0]:.2f} ({len(over)}f)")
        res[clip, flat] = m
        print(f"{clip}{' flat' if flat else ''} [{len(F)} frames]: " + ("; ".join(rows) or "within range"), flush=True)
    return res


def sheet(legend: str, cases, where: str, cols: int = 7, size=(420, 380)) -> None:
    import moderngl
    import pygame
    from render3d import sim_bridge as SB
    from render3d.camera import Camera
    from render3d.renderer import WrestlingRenderer
    pygame.init()
    r = WrestlingRenderer(moderngl.create_standalone_context(require=330), size=size)
    r.set_ring_theme("wwf")
    font = pygame.font.Font(None, 26)
    Path(where).mkdir(parents=True, exist_ok=True)
    for clip, prone, flat in cases:
        shots = []

        def draw(sim, f):
            SB.feed_ropes(r.ropes, sim)
            r.update(1 / 60)
            if f[0] < (len(shots) + 0.0) / (2 * cols - 1) * 0.985:
                return
            x, y, z = (float(v) for v in f[1]["foot"])
            cell = []
            fwd = float(np.degrees(np.arctan2(f[2][1, 1], f[2][0, 1])))
            for off in VIEWS:
                cam = Camera(target=(x, y, z + 30.0), azimuth_deg=fwd + off, elevation_deg=16.0, half_height=46.0)
                r.render(cam, [], sprites=[], live=[f[1]])
                s = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), size, "RGB"), False, True)
                cell.append(s)
            shots.append((f[0], cell))
        film(legend, clip, prone, flat, draw)
        W, H = size
        rows = (len(shots) + cols - 1) // cols
        out = pygame.Surface((W * cols, H * rows * len(VIEWS)))
        for i, (u, cell) in enumerate(shots):
            for v, s in enumerate(cell):
                at = (W * (i % cols), H * ((i // cols) * len(VIEWS) + v))
                out.blit(s, at)
                out.blit(font.render(f"{u:.2f}", True, (255, 255, 0)), (at[0] + 6, at[1] + 6))
        p = Path(where) / f"{legend}_{clip}{'_flat' if flat else ''}.png"
        pygame.image.save(pygame.transform.smoothscale(out, (out.get_width() * 2 // 3, out.get_height() * 2 // 3)), str(p))
        print("saved", p, flush=True)


VIEWS = (90.0, -35.0)                    # his left side; his front, from his right


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--legend", default="hogan")
    ap.add_argument("--only", default="")
    ap.add_argument("--sheet", default="")
    ap.add_argument("--trace", action="store_true", help="hands, elbows, boots and balance every few frames")
    ap.add_argument("--summary", action="store_true", help="the worst of each way up")
    a = ap.parse_args()
    import match_harness
    match_harness.setup()
    cases = [c for c in CASES if not a.only or c[0] in a.only.split(",")]
    if a.summary:
        for k, v in summary(a.legend, cases).items():
            print(f"{k[0]}{' flat' if k[1] else ''}: " + "  ".join(f"{n} {x:.2f}" for n, x in v.items()))
    elif a.trace:
        trace(a.legend, cases)
    elif a.sheet:
        sheet(a.legend, cases, a.sheet)
    else:
        table(a.legend, cases)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
