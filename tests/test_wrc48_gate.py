"""WRC48 gate: a computer wrestler rolls away from what is coming down on him.

  away       a drop, a stomp or a dive misses the man who rolls, he goes away from it, and the crowd hears of it
  fair       he needs time to see it (0.10 s at least), does it once in a knockdown, seldomer the more beaten he is and
             by the difficulty; never when seated, by the ropes with no room, or stunned by a finisher
  on the mat a man on the mat cannot attack: his mash used to put him on his feet with a knee drop in one frame
  leg drop   lands sitting on the mat (it hung 30 in over it)
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["FPSPW_FEEL"] = "CLASSIC"
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[1]
for p in ("src", "tools"):
    sys.path.insert(0, str(ROOT / p))

FAILS: list[str] = []
ATTACKS = ("stomp", "elbow_drop", "knee_drop", "leg_drop", "fist_drop", "dive")


def check(ok, msg):
    print(f"  {'PASS' if ok else 'FAIL'} {msg}")
    if not ok:
        FAILS.append(msg)


def play(att: str, seed: int, chance: float = 1.0, off=(0.0, -26.0), at=(0.0, 0.0), damage=0.0, seated=False, stunned=False):
    """A player's attack on a computer wrestler lying down: (frame of the roll, damage done, inches moved from the attacker, said, hips)"""
    from play3d import make_match
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN as K
    sim, sfx = make_match("hogan", "bret", seed, headless=True)
    a, v = sim.wrestlers[:2]
    a.control, v.control, v.diff_roll = "P1", "CPU", chance

    def tick():
        sim.step_fixed_tick(sim.clock.tick + 1, (0, 0, False), (0, 0, False), sfx)
        sim.clock.tick += 1
    v.x, v.y = CENTER_X + at[0] * K, CENTER_Y + at[1] * K
    v.set_facing_angle(0.0)
    v.damage = damage
    v.start_state("down")
    v.down_duration, v.mat_over_asked = 5.0, True
    a.x, a.y = v.x + off[0] * K, v.y + off[1] * K
    for _ in range(45):
        a.vx = a.vy = 0.0
        tick()
    if seated:
        v.down_duration = v.state_time + 0.5
        tick()
        assert v.sim_seated
    if stunned:
        v.finisher_stun_timer = 3.0
    a.x, a.y = v.x + off[0] * K, v.y + off[1] * K
    a.face_toward(v.x, v.y)
    hurt, x0, y0 = v.damage, v.x, v.y
    if att == "dive":
        a.x, a.y = v.x - 150.0, v.y + off[1] * K * 0.3
        a.start_state("dive")
        a.z, a.vz, a.vx, a.vy = 130.0, 160.0, 200.0, 0.0
    else:
        getattr(a, "trigger_" + att)(v, sfx)
    ax, ay = a.x, a.y
    roll, done, said, rolls, was, states = None, 0.0, False, 0, "", []
    for f in range(75):
        tick()
        if v.state == "down_roll" and was != "down_roll":
            rolls += 1
            roll = f if roll is None else roll
        was = v.state
        states.append(was)
        done = max(done, v.damage - hurt)
        said = said or any("ROLLS AWAY" in c.text for c in sim.callouts)
    far = (((v.x - ax) ** 2 + (v.y - ay) ** 2) ** 0.5 - ((x0 - ax) ** 2 + (y0 - ay) ** 2) ** 0.5) / K
    return roll, done, far, said, states


def main() -> int:
    import match_harness
    match_harness.setup()
    import difficulty3d as D
    import mat_work
    for att in ATTACKS:
        R = [play(att, s, off=(0.0, -26.0 if s % 2 else 26.0)) for s in range(5, 11)]
        got = [r for r in R if r[0] is not None]
        ok = len(got) >= (3 if att in ("stomp", "knee_drop") else 6)
        check(ok and all(r[1] == 0.0 and r[3] for r in got) and (att == "dive" or all(r[2] > 20.0 for r in got)),
              f"{att}: rolls from {len(got)} of 6, none of them hurt, {min(r[2] for r in got) if got else 0:.0f} in further off at least")
        check(all(r[0] >= 5 for r in got), f"{att}: moves {min([r[0] for r in got] or [0]) + 1} frames after it starts at the soonest (>= 6)")
        check(all(set(r[4]) <= {"down", "down_roll", "getup"} for r in R if r[1] == 0.0), f"{att}: he stays on the mat, no attack out of a roll")
        r = play(att, 5, chance=0.0)
        check(r[0] is None and r[1] > 0.0, f"{att}: the man who does not roll is hit")
    check(play("elbow_drop", 5, seated=True)[0] is None, "sitting up: he does not roll")
    check(play("elbow_drop", 5, stunned=True)[0] is None, "stunned by a finisher: he does not roll")
    check(play("elbow_drop", 5, at=(0.0, 104.0))[0] is None, "no room to the ropes: he does not roll")

    # both on the mat: the one who mashes to get up stays down
    from play3d import make_match
    sim, sfx = make_match("hogan", "bret", 5, headless=True)
    a, v = sim.wrestlers[:2]
    a.control = v.control = "P1"
    a.x, a.y = v.x + 60.0, v.y
    bad = []
    for state in ("down", "down_roll"):
        for btn in ("A", "B", "Y", "X"):
            v.start_state("down")
            a.start_state("down")
            a.down_duration = v.down_duration = 5.0
            a.down_roll_cd = 0.0
            if state == "down_roll":
                a.trigger_down_roll(1.0, sfx)
            sim.handle_action(a, btn, 0.0, 0.0, sfx)
            if a.state != state:
                bad.append((state, btn, a.state))
    check(not bad, f"both men down: no button gets him up in one frame {bad}")

    from types import SimpleNamespace as N

    def share(chance, damage):
        n = 0
        for s in range(400):
            w = N(mat_roll_rest=0.0, mat_threat=None, mat_dodged=False, sim_seated=False, finisher_stun_timer=0.0, outside_ring=False,
                  damage=damage, diff_roll=chance, team_id=1, x=0.0, y=0.0, z=0.0, state_time=0.0)
            foe = N(role="active", team_id=0, state="elbow_drop", attack_has_hit=False, x=10.0, y=0.0, state_time=0.0, prev_state_time=0.0,
                    combo_step=0, attack_momentum=False, attack_hit_ids=set(), z=0.0)
            mat_work.cpu_roll(w, [foe], 1 / 60, random.Random(s))
            n += bool(w.mat_threat[1])
        return n / 400
    lv = [share(D.TUNING[x]["cpu_roll"], 30.0) for x in D.LEVELS]
    check(lv == sorted(lv) and lv[0] <= 0.15 and 0.15 <= lv[1] <= 0.35 and lv[3] <= 0.65,
          "tries by level at 30 damage " + " / ".join(f"{100 * x:.0f}" for x in lv) + " % (rising; EASY <= 15, NORMAL 15-35, LEGEND <= 65)")
    fresh, worn = share(0.5, 0.0), share(0.5, 100.0)
    check(worn < 0.6 * fresh, f"beaten he tries {100 * worn:.0f} % of the time, fresh {100 * fresh:.0f} %")

    import numpy as np
    from render3d.live_rig import get_live_rig
    from render3d import choreo, poses as P, sim_bridge as SB
    for lg in ("hogan", "vader", "bret"):
        rig = get_live_rig(lg)
        s = rig.skin_mats(SB._drop_shape(P, choreo, "leg_drop", False, 0.0), ground=True)
        z = [float(rig.bone_world(b, s, np.eye(4))[2]) for b in ("Hips", "LeftFoot", "RightFoot")]
        check(z[0] < 16.0 and max(z[1:]) < 14.0, f"{lg}: the leg drop lands sitting, hips {z[0]:.0f} in up (it was 33), boots {max(z[1:]):.0f}")
    print(f"\nWRC48 GATE: {'ALL CHECKS PASSED' if not FAILS else f'{len(FAILS)} FAILURE(S)'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
