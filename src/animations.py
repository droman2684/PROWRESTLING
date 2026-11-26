"""60 FPS Skeletal Keyframe Animation Library for Solo Moves, Two-Body Synchronized Grapples, Finishers & Referee."""

from __future__ import annotations

import math
from skeleton import Pose, ease_out_cubic, lerp_pose, smoothstep


def _eval_track(keyframes: list[tuple[float, Pose]], p: float) -> Pose:
    """Evaluate a piecewise-smooth keyframe timeline at normalized progress p in [0, 1]."""
    p = max(0.0, min(1.0, p))
    if p <= keyframes[0][0]:
        return keyframes[0][1].copy()
    for i in range(len(keyframes) - 1):
        t0, p0 = keyframes[i]
        t1, p1 = keyframes[i + 1]
        if p <= t1:
            local = 0.0 if t1 <= t0 else (p - t0) / (t1 - t0)
            return lerp_pose(p0, p1, local, ease=True)
    return keyframes[-1][1].copy()


# =============================================================================
#  SOLO WRESTLER ANIMATIONS (60 FPS CONTINUOUS KINEMATICS)
# =============================================================================

BASE_STANCE = Pose(
    root_dx=0.0, root_dy=-41.0, body_angle=0.0, torso_bend=9.0,
    shoulder_twist=0.14, head_tilt=-3.0,
    f_hip=22.0, f_knee=-24.0, f_ankle=2.0,
    b_hip=-22.0, b_knee=-16.0, b_ankle=38.0,
    f_shldr=4.0, f_elbow=112.0,
    b_shldr=48.0, b_elbow=84.0,
    expr="neutral",
)


def evaluate_solo_pose(
    state: str,
    state_time: float,
    anim_time: float,
    anim_dist: float,
    combo_step: int = 0,
    attack_momentum: bool = False,
    has_chair: bool = False,
    is_chop: bool = False,
    gut_hit: bool = False,
    z_height: float = 0.0,
) -> Pose:
    """Compute the exact 60 FPS Pose for any solo wrestler state."""

    # 1. Breathing athletic fighting stance
    if state == "idle":
        bob = math.sin(anim_time * 5.2)
        sway = math.sin(anim_time * 2.6)
        p = BASE_STANCE.copy()
        p.root_dy = -41.0 + bob * 1.4
        p.torso_bend = 9.0 + bob * 2.2
        p.f_hip = 22.0 + bob * 2.5
        p.f_knee = -24.0 - bob * 4.5
        p.b_hip = -22.0 - bob * 2.0
        p.b_knee = -16.0 - bob * 3.5
        p.f_shldr = 4.0 + bob * 4.0 + sway * 2.0
        p.f_elbow = 112.0 - bob * 3.5
        p.b_shldr = 48.0 - bob * 3.5
        p.b_elbow = 84.0 + bob * 3.0
        if has_chair:
            p.f_shldr = 52.0 + bob * 3.0
            p.f_elbow = 55.0
            p.b_shldr = 44.0
            p.b_elbow = 62.0
            p.chair_angle = 138.0 + bob * 4.0
        return p

    # 2. Distance-locked pro-wrestling stalk walk (zero foot-sliding!)
    if state == "walk":
        ph = anim_dist * 0.072  # 1 full stride cycle every ~87 px traveled
        s = math.sin(ph)
        c = math.cos(ph)
        f_lift = max(0.0, c)
        b_lift = max(0.0, -c)
        p = Pose(
            root_dx=0.0,
            root_dy=-41.5 + abs(s) * 2.4,
            body_angle=0.0,
            torso_bend=13.0 + abs(s) * 2.0,
            shoulder_twist=-s * 0.32,
            head_tilt=-6.0,
            f_hip=s * 30.0 + f_lift * 14.0,
            f_knee=-14.0 - f_lift * 34.0 - max(0.0, -s) * 16.0,
            f_ankle=12.0,
            b_hip=-s * 30.0 + b_lift * 14.0,
            b_knee=-14.0 - b_lift * 34.0 - max(0.0, s) * 16.0,
            b_ankle=12.0,
            f_shldr=26.0 - s * 22.0,
            f_elbow=84.0 + s * 10.0,
            b_shldr=24.0 + s * 22.0,
            b_elbow=88.0 - s * 10.0,
            expr="fierce",
        )
        if has_chair:
            p.f_shldr = 54.0 - s * 6.0
            p.f_elbow = 54.0
            p.b_shldr = 44.0
            p.b_elbow = 62.0
            p.chair_angle = 135.0 + s * 6.0
        return p

    # 3. High-speed Sprint / Running the Ropes / Rebound!
    if state in ("run", "rope_run", "rope_rebound"):
        ph = anim_dist * 0.095
        s = math.sin(ph)
        c = math.cos(ph)
        f_lift = max(0.0, c)
        b_lift = max(0.0, -c)
        rebound_arch = -14.0 * max(0.0, 1.0 - state_time / 0.16) if state == "rope_rebound" else 0.0
        return Pose(
            root_dx=0.0,
            root_dy=-39.5 + abs(s) * 4.5,
            body_angle=0.0,
            torso_bend=25.0 + rebound_arch + abs(s) * 3.0,
            shoulder_twist=-s * 0.48,
            head_tilt=-12.0,
            f_hip=s * 48.0 + f_lift * 24.0,
            f_knee=-20.0 - f_lift * 54.0 - max(0.0, -s) * 28.0,
            f_ankle=16.0,
            b_hip=-s * 48.0 + b_lift * 24.0,
            b_knee=-20.0 - b_lift * 54.0 - max(0.0, s) * 28.0,
            b_ankle=16.0,
            f_shldr=18.0 - s * 52.0,
            f_elbow=96.0 + s * 12.0,
            b_shldr=18.0 + s * 52.0,
            b_elbow=96.0 - s * 12.0,
            expr="shout" if state != "run" else "fierce",
            chair_angle=(130.0 if has_chair else None),
        )

    # 4. Active High Guard / Block!
    if state == "block":
        return Pose(
            root_dx=-2.0, root_dy=-38.5, body_angle=0.0, torso_bend=16.0,
            shoulder_twist=0.30, head_tilt=12.0,
            f_hip=26.0, f_knee=-32.0, f_ankle=8.0,
            b_hip=-24.0, b_knee=-22.0, b_ankle=42.0,
            f_shldr=56.0, f_elbow=108.0,
            b_shldr=48.0, b_elbow=112.0,
            expr="grit",
        )

    # 5. Steel Chair Overhead Bash!
    if state == "punch" and has_chair:
        p = min(1.0, state_time / 0.30)
        return _eval_track([
            (0.00, Pose(root_dy=-41.0, torso_bend=-8.0, shoulder_twist=-0.3, f_hip=24, f_knee=-26, b_hip=-22, b_knee=-18, f_shldr=158, f_elbow=26, b_shldr=152, b_elbow=30, expr="shout", chair_angle=195.0)),
            (0.28, Pose(root_dy=-42.0, torso_bend=-14.0, shoulder_twist=-0.4, f_hip=26, f_knee=-28, b_hip=-24, b_knee=-18, f_shldr=174, f_elbow=16, b_shldr=168, b_elbow=22, expr="shout", chair_angle=210.0)),
            (0.54, Pose(root_dx=5.0, root_dy=-39.0, torso_bend=28.0, shoulder_twist=0.65, f_hip=34, f_knee=-38, b_hip=-28, b_knee=-14, f_shldr=72, f_elbow=12, b_shldr=66, b_elbow=16, expr="shout", chair_angle=76.0)),
            (1.00, Pose(root_dy=-41.0, torso_bend=12.0, shoulder_twist=0.2, f_hip=22, f_knee=-24, b_hip=-20, b_knee=-16, f_shldr=50, f_elbow=54, b_shldr=44, b_elbow=60, expr="fierce", chair_angle=132.0)),
        ], p)

    # 6. Running Clothesline / Lariat!
    if state == "punch" and attack_momentum:
        p = min(1.0, state_time / 0.30)
        return _eval_track([
            (0.00, Pose(root_dy=-40.0, torso_bend=22.0, shoulder_twist=-0.55, f_hip=34, f_knee=-32, b_hip=-32, b_knee=-20, f_shldr=-32, f_elbow=45, b_shldr=45, b_elbow=75, expr="shout")),
            (0.32, Pose(root_dx=6.0, root_dy=-39.0, torso_bend=24.0, shoulder_twist=0.95, f_hip=36, f_knee=-36, b_hip=-38, b_knee=-14, f_shldr=92, f_elbow=4, b_shldr=-42, b_elbow=65, expr="shout")),
            (0.72, Pose(root_dx=4.0, root_dy=-40.0, torso_bend=18.0, shoulder_twist=0.60, f_hip=28, f_knee=-28, b_hip=-28, b_knee=-18, f_shldr=104, f_elbow=12, b_shldr=-25, b_elbow=78, expr="fierce")),
            (1.00, BASE_STANCE),
        ], p)

    # 7. 3-Hit Punch / Chop Combo!
    if state == "punch":
        p = min(1.0, state_time / 0.28)
        if combo_step == 0:
            # Snapping Lead Jab / Ric Flair Knife-Edge Chop!
            return _eval_track([
                (0.00, BASE_STANCE),
                (0.18, Pose(root_dy=-40.5, torso_bend=10.0, shoulder_twist=-0.35, f_hip=24, f_knee=-26, b_hip=-22, b_knee=-16, f_shldr=-14, f_elbow=92, b_shldr=38, b_elbow=84, expr="fierce", f_hand_open=is_chop)),
                (0.42, Pose(root_dx=5.0, root_dy=-40.0, torso_bend=18.0, shoulder_twist=0.82, f_hip=30, f_knee=-32, b_hip=-26, b_knee=-12, f_shldr=94, f_elbow=4, b_shldr=-16, b_elbow=96, expr="shout", f_hand_open=is_chop)),
                (0.68, Pose(root_dx=3.0, root_dy=-40.5, torso_bend=15.0, shoulder_twist=0.55, f_hip=26, f_knee=-28, b_hip=-22, b_knee=-15, f_shldr=84, f_elbow=22, b_shldr=-6, b_elbow=92, expr="fierce", f_hand_open=is_chop)),
                (1.00, BASE_STANCE),
            ], p)
        elif combo_step == 1:
            # Heavy Stepping Backhand / Cross!
            return _eval_track([
                (0.00, BASE_STANCE),
                (0.20, Pose(root_dy=-40.0, torso_bend=6.0, shoulder_twist=0.45, f_hip=24, f_knee=-26, b_hip=-22, b_knee=-18, f_shldr=42, f_elbow=96, b_shldr=-30, b_elbow=72, expr="fierce")),
                (0.45, Pose(root_dx=6.0, root_dy=-39.5, torso_bend=22.0, shoulder_twist=-0.80, f_hip=34, f_knee=-36, b_hip=-30, b_knee=-10, f_shldr=-24, f_elbow=86, b_shldr=98, b_elbow=4, expr="shout")),
                (0.75, Pose(root_dx=3.0, root_dy=-40.5, torso_bend=16.0, shoulder_twist=-0.35, f_hip=26, f_knee=-28, b_hip=-24, b_knee=-14, f_shldr=6, f_elbow=90, b_shldr=78, b_elbow=28, expr="fierce")),
                (1.00, BASE_STANCE),
            ], p)
        else:
            # Combo Finisher: Devastating Haymaker / Uppercut Hook!
            return _eval_track([
                (0.00, BASE_STANCE),
                (0.22, Pose(root_dx=-3.0, root_dy=-38.0, torso_bend=14.0, shoulder_twist=-0.60, f_hip=28, f_knee=-36, b_hip=-26, b_knee=-24, f_shldr=-44, f_elbow=62, b_shldr=34, b_elbow=94, expr="grit")),
                (0.48, Pose(root_dx=7.0, root_dy=-42.5, torso_bend=4.0, shoulder_twist=0.95, head_tilt=-10.0, f_hip=32, f_knee=-26, b_hip=-30, b_knee=-8, f_shldr=116, f_elbow=16, b_shldr=-36, b_elbow=84, expr="shout")),
                (0.78, Pose(root_dx=4.0, root_dy=-41.5, torso_bend=10.0, shoulder_twist=0.50, f_hip=26, f_knee=-26, b_hip=-24, b_knee=-14, f_shldr=98, f_elbow=34, b_shldr=-12, b_elbow=88, expr="fierce")),
                (1.00, BASE_STANCE),
            ], p)

    # 8. Running Flying Dropkick!! (Horizontal airborne double-boot missile!)
    if state == "kick" and attack_momentum:
        p = min(1.0, state_time / 0.36)
        return _eval_track([
            (0.00, Pose(root_dy=-42.0, body_angle=-12.0, torso_bend=18.0, f_hip=42, f_knee=-55, b_hip=-24, b_knee=-35, f_shldr=45, f_elbow=60, b_shldr=-35, b_elbow=60, expr="shout")),
            (0.28, Pose(root_dx=4.0, root_dy=-56.0, body_angle=64.0, torso_bend=-8.0, f_hip=38, f_knee=-8, b_hip=26, b_knee=-14, f_shldr=-38, f_elbow=20, b_shldr=-52, b_elbow=30, expr="shout")),
            (0.62, Pose(root_dx=6.0, root_dy=-52.0, body_angle=74.0, torso_bend=-10.0, f_hip=32, f_knee=-6, b_hip=22, b_knee=-12, f_shldr=-46, f_elbow=18, b_shldr=-60, b_elbow=26, expr="shout")),
            (0.86, Pose(root_dy=-30.0, body_angle=22.0, torso_bend=16.0, f_hip=42, f_knee=-52, b_hip=-16, b_knee=-42, f_shldr=32, f_elbow=48, b_shldr=12, b_elbow=65, expr="grit")),
            (1.00, BASE_STANCE),
        ], p)

    # 9. Standing High Big Boot / Snap Kick!
    if state == "kick":
        p = min(1.0, state_time / 0.36)
        return _eval_track([
            (0.00, BASE_STANCE),
            (0.20, Pose(root_dy=-41.0, torso_bend=-6.0, f_hip=72, f_knee=-78, f_ankle=-12, b_hip=-10, b_knee=-14, b_ankle=24, f_shldr=26, f_elbow=96, b_shldr=38, b_elbow=86, expr="fierce")),
            (0.46, Pose(root_dx=4.0, root_dy=-42.0, torso_bend=-18.0, shoulder_twist=0.50, head_tilt=12.0, f_hip=102, f_knee=-6, f_ankle=-14, b_hip=-16, b_knee=-8, b_ankle=24, f_shldr=-24, f_elbow=72, b_shldr=56, b_elbow=74, expr="shout")),
            (0.72, Pose(root_dx=2.0, root_dy=-41.5, torso_bend=-10.0, shoulder_twist=0.30, f_hip=78, f_knee=-32, f_ankle=-8, b_hip=-14, b_knee=-12, b_ankle=26, f_shldr=-4, f_elbow=84, b_shldr=40, b_elbow=84, expr="fierce")),
            (1.00, BASE_STANCE),
        ], p)

    # 10. Ground Stomp on downed opponent!
    if state == "stomp":
        p = min(1.0, state_time / 0.32)
        return _eval_track([
            (0.00, BASE_STANCE),
            (0.32, Pose(root_dy=-43.0, torso_bend=6.0, f_hip=82, f_knee=-86, f_ankle=-16, b_hip=-10, b_knee=-12, b_ankle=22, f_shldr=62, f_elbow=54, b_shldr=48, b_elbow=62, expr="shout")),
            (0.58, Pose(root_dx=4.0, root_dy=-39.0, torso_bend=22.0, f_hip=28, f_knee=-14, f_ankle=-12, b_hip=-24, b_knee=-20, b_ankle=38, f_shldr=18, f_elbow=72, b_shldr=-14, b_elbow=80, expr="shout")),
            (1.00, BASE_STANCE),
        ], p)

    # 11. Top Turnbuckle Perch!
    if state == "top_rope":
        b = math.sin(anim_time * 7.5)
        return Pose(
            root_dy=-36.0 + b * 2.0, body_angle=0.0, torso_bend=20.0,
            f_hip=42, f_knee=-64, f_ankle=22,
            b_hip=-14, b_knee=-48, b_ankle=52,
            f_shldr=132 + b * 14, f_elbow=32,
            b_shldr=122 - b * 14, b_elbow=38,
            expr="shout",
        )

    # 12. Soaring Diving Elbow Drop / Flying Splash!
    if state == "dive":
        return Pose(
            root_dy=-34.0, body_angle=-78.0, torso_bend=10.0, head_tilt=18.0,
            f_hip=12, f_knee=-32, b_hip=-18, b_knee=-28,
            f_shldr=56, f_elbow=98,   # Iconic bent Macho Elbow pointed straight down!
            b_shldr=-36, b_elbow=45,
            expr="shout",
        )

    # 13. Expressive Hit Reactions (Face Snap-Back vs Hunched Gut-Kick Fold!)
    if state == "hit":
        p = min(1.0, state_time / 0.24)
        if gut_hit:
            return _eval_track([
                (0.00, Pose(root_dx=-4.0, root_dy=-37.0, torso_bend=44.0, head_tilt=22.0, f_hip=28, f_knee=-44, b_hip=-22, b_knee=-28, f_shldr=38, f_elbow=68, b_shldr=30, b_elbow=72, expr="pain")),
                (0.55, Pose(root_dx=-6.0, root_dy=-36.0, torso_bend=48.0, head_tilt=28.0, f_hip=30, f_knee=-48, b_hip=-24, b_knee=-32, f_shldr=32, f_elbow=74, b_shldr=24, b_elbow=78, expr="pain")),
                (1.00, BASE_STANCE),
            ], p)
        return _eval_track([
            (0.00, Pose(root_dx=-5.0, root_dy=-41.0, torso_bend=-22.0, head_tilt=-34.0, shoulder_twist=-0.35, f_hip=18, f_knee=-20, b_hip=-24, b_knee=-18, f_shldr=-24, f_elbow=54, b_shldr=48, b_elbow=58, expr="pain", f_hand_open=True)),
            (0.50, Pose(root_dx=-8.0, root_dy=-40.0, torso_bend=-26.0, head_tilt=-38.0, shoulder_twist=-0.45, f_hip=14, f_knee=-24, b_hip=-28, b_knee=-22, f_shldr=-32, f_elbow=48, b_shldr=58, b_elbow=48, expr="pain", f_hand_open=True)),
            (1.00, BASE_STANCE),
        ], p)

    # 14. Airborne Knockdown Tumble!
    if state == "fall":
        t = min(1.0, state_time / 0.45)
        ang = 24.0 + 66.0 * ease_out_cubic(t)
        return Pose(
            root_dy=-36.0 + 22.0 * t,
            body_angle=ang,
            torso_bend=-12.0,
            head_tilt=-22.0,
            f_hip=24.0 * (1.0 - t) + 12.0,
            f_knee=-32.0 + 14.0 * t,
            b_hip=-12.0 + 18.0 * t,
            b_knee=-26.0 + 12.0 * t,
            f_shldr=128.0 - 45.0 * t,
            f_elbow=28.0,
            b_shldr=142.0 - 52.0 * t,
            b_elbow=24.0,
            expr="pain",
            f_hand_open=True,
            b_hand_open=True,
        )

    # 15. Down on Canvas (subtle breathing / writhing + initial mat impact bounce!)
    if state == "down":
        bounce = math.sin(min(1.0, state_time / 0.18) * math.pi) * 4.5 if state_time < 0.18 else 0.0
        writhe = math.sin(anim_time * 3.8)
        return Pose(
            root_dx=-4.0,
            root_dy=-9.5 - bounce,
            body_angle=88.0,
            torso_bend=-4.0 + writhe * 3.0,
            head_tilt=-14.0 + writhe * 6.0,
            f_hip=16.0 + writhe * 5.0,
            f_knee=-28.0 - writhe * 6.0,
            f_ankle=8.0,
            b_hip=6.0 - writhe * 4.0,
            b_knee=-14.0,
            b_ankle=10.0,
            f_shldr=42.0 + writhe * 8.0,
            f_elbow=68.0,
            b_shldr=132.0 - writhe * 6.0,
            b_elbow=30.0,
            expr="ko" if state_time > 0.25 else "pain",
            f_hand_open=True,
            b_hand_open=True,
        )

    # 16. Gradual Get-Up (push up onto hand -> climb to knee -> rise groggily!)
    if state == "getup":
        p = min(1.0, state_time / 0.48)
        return _eval_track([
            (0.00, Pose(root_dy=-10.0, body_angle=84.0, torso_bend=8.0, f_hip=18, f_knee=-34, b_hip=8, b_knee=-22, f_shldr=54, f_elbow=54, b_shldr=70, b_elbow=42, expr="grit")),
            (0.38, Pose(root_dy=-22.0, body_angle=34.0, torso_bend=34.0, f_hip=56, f_knee=-86, b_hip=-12, b_knee=-68, f_shldr=46, f_elbow=18, b_shldr=32, b_elbow=28, expr="grit")),
            (0.72, Pose(root_dy=-33.0, body_angle=8.0, torso_bend=28.0, f_hip=38, f_knee=-56, b_hip=-24, b_knee=-34, f_shldr=34, f_elbow=68, b_shldr=22, b_elbow=76, expr="fierce")),
            (1.00, BASE_STANCE),
        ], p)

    # 17. Victory Celebration (pumping fists to the roaring PPV crowd!)
    if state == "celebrate":
        b = math.sin(anim_time * 7.2)
        return Pose(
            root_dy=-42.5 - abs(b) * 2.5,
            body_angle=0.0,
            torso_bend=-8.0,
            head_tilt=-12.0,
            f_hip=18.0, f_knee=-16.0, f_ankle=2.0,
            b_hip=-18.0, b_knee=-14.0, b_ankle=28.0,
            f_shldr=154.0 + b * 14.0, f_elbow=18.0 - b * 8.0,
            b_shldr=148.0 - b * 14.0, b_elbow=22.0 + b * 8.0,
            expr="shout",
        )

    # Fallback grapple ready
    if state in ("grapple", "pull_atk", "sub_atk"):
        return Pose(
            root_dy=-39.0, body_angle=0.0, torso_bend=22.0,
            f_hip=26, f_knee=-34, b_hip=-24, b_knee=-24,
            f_shldr=82, f_elbow=32, b_shldr=74, b_elbow=40,
            expr="grit", f_hand_open=True, b_hand_open=True,
        )

    return BASE_STANCE.copy()


# =============================================================================
#  TWO-BODY SYNCHRONIZED GRAPPLE, THROW, PIN & FINISHER CHOREOGRAPHY
# =============================================================================

def evaluate_paired_poses(
    move_key: str,
    p: float,
    meter: float = 0.0,
    timer: float = 0.0,
) -> tuple[Pose, float, float, Pose, float, float, bool]:
    """Return synchronized (atk_pose, atk_dx, atk_z, vic_pose, vic_dx, vic_z, vic_faces_same).

    All dx values are in attacker-facing units (+dx is forward in front of attacker).
    vic_faces_same: False means victim faces attacker (normal); True means victim faces same way as attacker.
    """
    p = max(0.0, min(1.0, p))

    # 1. COLLAR-AND-ELBOW LOCK-UP (Dynamic Tug-of-War!)
    if move_key == "LOCKUP":
        strain = math.sin(timer * 18.0) * 3.0
        push = meter * 16.0
        atk = Pose(
            root_dy=-39.0, torso_bend=22.0 - meter * 6.0, head_tilt=12.0,
            f_hip=28, f_knee=-36, b_hip=-28, b_knee=-22,
            f_shldr=82 + strain, f_elbow=22,
            b_shldr=68 - strain, b_elbow=32,
            expr="grit", f_hand_open=True, b_hand_open=True,
        )
        vic = Pose(
            root_dy=-39.0, torso_bend=22.0 + meter * 6.0, head_tilt=12.0,
            f_hip=28, f_knee=-36, b_hip=-28, b_knee=-22,
            f_shldr=82 - strain, f_elbow=22,
            b_shldr=68 + strain, b_elbow=32,
            expr="grit", f_hand_open=True, b_hand_open=True,
        )
        return atk, -38.0 + push, 0.0, vic, 38.0 + push, 0.0, False

    # 2. HAIR PULL-UP (Grab downed opponent's hair & haul them up to lock-up!)
    if move_key == "HAIR PULL":
        atk = _eval_track([
            (0.00, Pose(root_dy=-34.0, torso_bend=48.0, f_hip=34, f_knee=-48, b_hip=-28, b_knee=-30, f_shldr=56, f_elbow=22, b_shldr=48, b_elbow=28, expr="fierce", f_hand_open=True)),
            (0.55, Pose(root_dy=-38.0, torso_bend=26.0, f_hip=26, f_knee=-34, b_hip=-24, b_knee=-22, f_shldr=84, f_elbow=32, b_shldr=76, b_elbow=40, expr="shout", f_hand_open=True)),
            (1.00, Pose(root_dy=-39.0, torso_bend=20.0, f_hip=24, f_knee=-30, b_hip=-22, b_knee=-20, f_shldr=88, f_elbow=30, b_shldr=78, b_elbow=38, expr="grit", f_hand_open=True)),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-10.0, body_angle=86.0, f_hip=16, f_knee=-28, b_hip=8, b_knee=-18, f_shldr=48, f_elbow=60, b_shldr=92, b_elbow=40, expr="pain")),
            (0.45, Pose(root_dy=-24.0, body_angle=34.0, torso_bend=24.0, head_tilt=-18.0, f_hip=48, f_knee=-76, b_hip=-12, b_knee=-58, f_shldr=42, f_elbow=54, b_shldr=32, b_elbow=62, expr="pain")),
            (1.00, Pose(root_dy=-39.0, body_angle=0.0, torso_bend=16.0, head_tilt=-12.0, f_hip=22, f_knee=-28, b_hip=-20, b_knee=-20, f_shldr=62, f_elbow=48, b_shldr=54, b_elbow=54, expr="pain")),
        ], p)
        return atk, -34.0 + 8.0 * p, 0.0, vic, 16.0 + 10.0 * p, 0.0, False

    # 3. PINFALL COVER (Lateral press hooking far leg!)
    if move_key == "PIN":
        wiggle = math.sin(timer * 9.0) * 2.5
        atk = Pose(
            root_dy=-18.0 + wiggle * 0.4, body_angle=-42.0, torso_bend=14.0,
            f_hip=38, f_knee=-62, b_hip=-16, b_knee=-48,
            f_shldr=52, f_elbow=58, b_shldr=40, b_elbow=64,
            expr="grit", f_hand_open=True,
        )
        vic = Pose(
            root_dy=-9.5, body_angle=88.0, torso_bend=-2.0 + wiggle, head_tilt=-10.0,
            f_hip=58.0 + wiggle * 2.0, f_knee=-64.0, b_hip=10.0, b_knee=-16.0,
            f_shldr=118.0 + wiggle * 3.0, f_elbow=24.0, b_shldr=135.0, b_elbow=20.0,
            expr="pain",
        )
        return atk, -14.0, 0.0, vic, 10.0, 0.0, False

    # 4. IRISH WHIP (Grab wrist -> pivot -> hurl opponent into ropes!)
    if move_key == "IRISH WHIP":
        atk = _eval_track([
            (0.00, Pose(root_dy=-39.0, torso_bend=20.0, shoulder_twist=-0.35, f_hip=26, f_knee=-32, b_hip=-24, b_knee=-20, f_shldr=84, f_elbow=30, b_shldr=72, b_elbow=42, expr="grit", f_hand_open=True)),
            (0.55, Pose(root_dy=-39.5, torso_bend=22.0, shoulder_twist=0.85, f_hip=32, f_knee=-36, b_hip=-28, b_knee=-16, f_shldr=98, f_elbow=8, b_shldr=-24, b_elbow=68, expr="shout", f_hand_open=True)),
            (1.00, BASE_STANCE),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-39.0, torso_bend=22.0, f_hip=22, f_knee=-28, b_hip=-22, b_knee=-18, f_shldr=72, f_elbow=36, b_shldr=62, b_elbow=44, expr="pain")),
            (1.00, Pose(root_dy=-40.0, torso_bend=28.0, f_hip=38, f_knee=-36, b_hip=-36, b_knee=-24, f_shldr=32, f_elbow=72, b_shldr=-28, b_elbow=74, expr="pain")),
        ], p)
        return atk, -24.0, 0.0, vic, 28.0 + 78.0 * smoothstep(p), 0.0, p > 0.35

    # 5. BODY SLAM / POWERSLAM / GORILLA PRESS / ROCK BOTTOM!
    if move_key in ("BODY SLAM", "POWERSLAM", "GORILLA PRESS", "ROCK BOTTOM"):
        high_press = (move_key == "GORILLA PRESS")
        atk_drops = (move_key in ("POWERSLAM", "ROCK BOTTOM"))
        peak_z = 136.0 if high_press else 116.0
        atk = _eval_track([
            (0.00, Pose(root_dy=-35.0, torso_bend=38.0, f_hip=34, f_knee=-48, b_hip=-28, b_knee=-32, f_shldr=72, f_elbow=36, b_shldr=64, b_elbow=42, expr="grit", f_hand_open=True)),
            (0.36, Pose(root_dy=-42.0, torso_bend=-8.0, f_hip=22, f_knee=-20, b_hip=-22, b_knee=-18, f_shldr=164 if high_press else 112, f_elbow=12 if high_press else 42, b_shldr=156 if high_press else 104, b_elbow=16 if high_press else 46, expr="shout", f_hand_open=True)),
            (0.60, Pose(root_dy=-43.0, torso_bend=-12.0, f_hip=24, f_knee=-22, b_hip=-22, b_knee=-18, f_shldr=170 if high_press else 120, f_elbow=10 if high_press else 38, b_shldr=162 if high_press else 112, b_elbow=14 if high_press else 42, expr="shout", f_hand_open=True)),
            (0.80, Pose(root_dy=-26.0 if atk_drops else -36.0, body_angle=-28.0 if atk_drops else 0.0, torso_bend=38.0, f_hip=34, f_knee=-48, b_hip=-32, b_knee=-26, f_shldr=56, f_elbow=28, b_shldr=48, b_elbow=34, expr="shout")),
            (1.00, Pose(root_dy=-22.0 if atk_drops else -40.0, body_angle=-36.0 if atk_drops else 0.0, torso_bend=22.0, f_hip=28, f_knee=-36, b_hip=-26, b_knee=-20, f_shldr=42, f_elbow=62, b_shldr=30, b_elbow=72, expr="fierce")),
        ], p)
        kick_v = math.sin(p * 26.0) * 16.0 if 0.25 < p < 0.72 else 0.0
        vic = _eval_track([
            (0.00, Pose(root_dy=-38.0, body_angle=8.0, torso_bend=22.0, f_hip=24, f_knee=-32, b_hip=-20, b_knee=-22, f_shldr=72, f_elbow=34, b_shldr=62, b_elbow=42, expr="pain")),
            (0.36, Pose(root_dy=-20.0, body_angle=88.0, torso_bend=-6.0, f_hip=22 + kick_v, f_knee=-36, b_hip=-14 - kick_v, b_knee=-28, f_shldr=124, f_elbow=34, b_shldr=138, b_elbow=28, expr="pain", f_hand_open=True)),
            (0.60, Pose(root_dy=-20.0, body_angle=92.0, torso_bend=-8.0, f_hip=18 - kick_v, f_knee=-30, b_hip=-12 + kick_v, b_knee=-24, f_shldr=132, f_elbow=28, b_shldr=142, b_elbow=24, expr="pain", f_hand_open=True)),
            (0.78, Pose(root_dy=-11.0, body_angle=88.0, torso_bend=-6.0, f_hip=14, f_knee=-22, b_hip=6, b_knee=-14, f_shldr=126, f_elbow=24, b_shldr=136, b_elbow=22, expr="pain")),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, torso_bend=-2.0, f_hip=16, f_knee=-26, b_hip=8, b_knee=-16, f_shldr=116, f_elbow=34, b_shldr=128, b_elbow=28, expr="ko")),
        ], p)
        if p < 0.36:
            t = smoothstep(p / 0.36)
            v_dx = 30.0 * (1.0 - t)
            v_z = peak_z * t
        elif p < 0.60:
            v_dx, v_z = 2.0, peak_z
        elif p < 0.78:
            t = ease_out_cubic((p - 0.60) / 0.18)
            v_dx = 2.0 + 62.0 * t
            v_z = peak_z * (1.0 - t * t)
        else:
            t = (p - 0.78) / 0.22
            v_dx = 64.0
            v_z = math.sin(t * math.pi) * 14.0
        a_dx = -16.0 + (28.0 * smoothstep(max(0.0, (p - 0.58) / 0.25)) if atk_drops else 0.0)
        return atk, a_dx, 0.0, vic, v_dx, v_z, False

    # 6. VERTICAL SUPLEX! (Front facelock -> vertical upside-down apex stall -> bridging arch slam!)
    if move_key == "SUPLEX":
        atk = _eval_track([
            (0.00, Pose(root_dy=-36.0, torso_bend=34.0, f_hip=30, f_knee=-44, b_hip=-26, b_knee=-28, f_shldr=82, f_elbow=36, b_shldr=74, b_elbow=44, expr="grit")),
            (0.36, Pose(root_dy=-42.0, torso_bend=-12.0, f_hip=20, f_knee=-18, b_hip=-24, b_knee=-16, f_shldr=142, f_elbow=24, b_shldr=134, b_elbow=30, expr="shout")),
            (0.62, Pose(root_dy=-42.5, torso_bend=-18.0, f_hip=22, f_knee=-20, b_hip=-26, b_knee=-18, f_shldr=148, f_elbow=20, b_shldr=140, b_elbow=26, expr="shout")),
            (0.80, Pose(root_dy=-14.0, body_angle=82.0, torso_bend=-16.0, f_hip=32, f_knee=-54, b_hip=24, b_knee=-48, f_shldr=118, f_elbow=42, b_shldr=112, b_elbow=46, expr="shout")),
            (1.00, Pose(root_dy=-11.0, body_angle=86.0, torso_bend=-6.0, f_hip=22, f_knee=-38, b_hip=14, b_knee=-32, f_shldr=84, f_elbow=54, b_shldr=76, b_elbow=58, expr="grit")),
        ], p)
        kick_v = math.sin(p * 28.0) * 14.0 if 0.30 < p < 0.64 else 0.0
        vic = _eval_track([
            (0.00, Pose(root_dy=-37.0, body_angle=6.0, torso_bend=32.0, f_hip=22, f_knee=-30, b_hip=-20, b_knee=-24, f_shldr=76, f_elbow=42, b_shldr=68, b_elbow=48, expr="pain")),
            (0.36, Pose(root_dy=-44.0, body_angle=176.0, torso_bend=-6.0, f_hip=14 + kick_v, f_knee=-24, b_hip=-10 - kick_v, b_knee=-20, f_shldr=42, f_elbow=48, b_shldr=34, b_elbow=54, expr="pain")),
            (0.62, Pose(root_dy=-44.0, body_angle=182.0, torso_bend=-8.0, f_hip=12 - kick_v, f_knee=-22, b_hip=-12 + kick_v, b_knee=-20, f_shldr=38, f_elbow=44, b_shldr=30, b_elbow=48, expr="pain")),
            (0.80, Pose(root_dy=-11.0, body_angle=88.0, torso_bend=-6.0, f_hip=16, f_knee=-24, b_hip=8, b_knee=-16, f_shldr=126, f_elbow=24, b_shldr=136, b_elbow=22, expr="pain")),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, torso_bend=-2.0, f_hip=14, f_knee=-22, b_hip=6, b_knee=-14, f_shldr=118, f_elbow=32, b_shldr=126, b_elbow=28, expr="ko")),
        ], p)
        if p < 0.36:
            t = smoothstep(p / 0.36)
            v_dx = 30.0 * (1.0 - t) + 12.0 * t
            v_z = 92.0 * t
            a_dx = -16.0
        elif p < 0.62:
            v_dx, v_z, a_dx = 12.0, 92.0, -16.0
        elif p < 0.80:
            t = ease_out_cubic((p - 0.62) / 0.18)
            v_dx = 12.0 - 88.0 * t
            v_z = 92.0 * (1.0 - t * t)
            a_dx = -16.0 - 22.0 * t
        else:
            t = (p - 0.80) / 0.20
            v_dx = -76.0
            v_z = math.sin(t * math.pi) * 14.0
            a_dx = -38.0
        return atk, a_dx, 0.0, vic, v_dx, v_z, p >= 0.72

    # 7. PILEDRIVER! (Inverted head between thighs -> lift -> hop -> sit-out skull spike!)
    if move_key == "PILEDRIVER":
        atk = _eval_track([
            (0.00, Pose(root_dy=-34.0, torso_bend=44.0, f_hip=34, f_knee=-52, b_hip=-28, b_knee=-32, f_shldr=64, f_elbow=34, b_shldr=56, b_elbow=40, expr="grit")),
            (0.42, Pose(root_dy=-41.0, torso_bend=8.0, f_hip=24, f_knee=-26, b_hip=-24, b_knee=-22, f_shldr=82, f_elbow=48, b_shldr=74, b_elbow=54, expr="shout")),
            (0.64, Pose(root_dy=-44.0, torso_bend=4.0, f_hip=28, f_knee=-34, b_hip=-26, b_knee=-30, f_shldr=84, f_elbow=46, b_shldr=78, b_elbow=52, expr="shout")),
            (0.78, Pose(root_dy=-14.0, body_angle=8.0, torso_bend=14.0, f_hip=84, f_knee=-16, b_hip=72, b_knee=-22, f_shldr=68, f_elbow=44, b_shldr=62, b_elbow=50, expr="shout")),
            (1.00, Pose(root_dy=-15.0, body_angle=12.0, torso_bend=12.0, f_hip=80, f_knee=-18, b_hip=68, b_knee=-24, f_shldr=52, f_elbow=58, b_shldr=44, b_elbow=62, expr="fierce")),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-34.0, body_angle=0.0, torso_bend=64.0, f_hip=24, f_knee=-32, b_hip=-22, b_knee=-26, f_shldr=48, f_elbow=56, b_shldr=40, b_elbow=60, expr="pain")),
            (0.42, Pose(root_dy=-44.0, body_angle=180.0, torso_bend=0.0, f_hip=12, f_knee=-24, b_hip=-12, b_knee=-22, f_shldr=34, f_elbow=46, b_shldr=28, b_elbow=52, expr="pain")),
            (0.64, Pose(root_dy=-44.0, body_angle=180.0, torso_bend=0.0, f_hip=16, f_knee=-26, b_hip=-14, b_knee=-24, f_shldr=34, f_elbow=46, b_shldr=28, b_elbow=52, expr="pain")),
            (0.78, Pose(root_dy=-42.0, body_angle=176.0, torso_bend=-8.0, f_hip=28, f_knee=-38, b_hip=-24, b_knee=-34, f_shldr=110, f_elbow=26, b_shldr=122, b_elbow=22, expr="pain")),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, torso_bend=-2.0, f_hip=14, f_knee=-24, b_hip=6, b_knee=-14, f_shldr=122, f_elbow=28, b_shldr=130, b_elbow=26, expr="ko")),
        ], p)
        if p < 0.42:
            t = smoothstep(p / 0.42)
            v_z = 48.0 * t
            a_z = 0.0
            v_dx = 24.0 - 12.0 * t
        elif p < 0.64:
            t = math.sin(((p - 0.42) / 0.22) * math.pi)
            v_z = 48.0 + 22.0 * t
            a_z = 18.0 * t
            v_dx = 12.0
        elif p < 0.78:
            t = ease_out_cubic((p - 0.64) / 0.14)
            v_z = 48.0 * (1.0 - t)
            a_z = 0.0
            v_dx = 12.0 + 4.0 * t
        else:
            t = (p - 0.78) / 0.22
            v_z = math.sin(t * math.pi) * 20.0
            a_z = 0.0
            v_dx = 16.0 + 28.0 * t
        return atk, -18.0, a_z, vic, v_dx, v_z, False

    # 8. DDT / SCORPION DEATH DROP / NECKBREAKER / DIAMOND CUTTER / STONE COLD STUNNER!
    if move_key in ("DDT", "SCORPION DEATH DROP", "NECKBREAKER", "DIAMOND CUTTER", "STONE COLD STUNNER"):
        stunner = (move_key == "STONE COLD STUNNER")
        atk = _eval_track([
            (0.00, Pose(root_dy=-38.0, torso_bend=26.0, f_hip=26, f_knee=-34, b_hip=-24, b_knee=-22, f_shldr=82, f_elbow=48, b_shldr=74, b_elbow=54, expr="grit")),
            (0.38, Pose(root_dy=-41.0, torso_bend=6.0, f_hip=32, f_knee=-32, b_hip=-22, b_knee=-18, f_shldr=94, f_elbow=54, b_shldr=86, b_elbow=60, expr="shout")),
            (0.72, Pose(root_dy=-14.0, body_angle=16.0 if stunner else 82.0, torso_bend=10.0, f_hip=78 if stunner else 28, f_knee=-16 if stunner else -32, b_hip=68 if stunner else 16, b_knee=-20, f_shldr=74, f_elbow=52, b_shldr=66, b_elbow=58, expr="shout")),
            (1.00, Pose(root_dy=-13.0, body_angle=22.0 if stunner else 86.0, torso_bend=8.0, f_hip=72 if stunner else 18, f_knee=-20, b_hip=60 if stunner else 10, b_knee=-20, f_shldr=58, f_elbow=60, b_shldr=48, b_elbow=64, expr="fierce")),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-37.0, torso_bend=34.0, f_hip=24, f_knee=-32, b_hip=-22, b_knee=-24, f_shldr=68, f_elbow=44, b_shldr=58, b_elbow=52, expr="pain")),
            (0.38, Pose(root_dy=-38.0, torso_bend=42.0, f_hip=26, f_knee=-36, b_hip=-24, b_knee=-28, f_shldr=54, f_elbow=52, b_shldr=48, b_elbow=58, expr="pain")),
            (0.72, Pose(root_dy=-22.0 if stunner else -12.0, body_angle=44.0 if stunner else -84.0, torso_bend=-18.0, head_tilt=-30.0, f_hip=32, f_knee=-28, b_hip=-16, b_knee=-22, f_shldr=136, f_elbow=22, b_shldr=148, b_elbow=18, expr="pain", f_hand_open=True)),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, torso_bend=-4.0, f_hip=18, f_knee=-26, b_hip=8, b_knee=-18, f_shldr=126, f_elbow=28, b_shldr=136, b_elbow=24, expr="ko")),
        ], p)
        t_drop = smoothstep(max(0.0, (p - 0.38) / 0.34))
        bounce = math.sin(max(0.0, (p - 0.72) / 0.28) * math.pi) * (26.0 if stunner else 14.0)
        a_dx = -16.0 - 18.0 * t_drop
        v_dx = 24.0 + (34.0 if stunner else 18.0) * t_drop
        return atk, a_dx, 0.0, vic, v_dx, bounce, False

    # 9. BACK BODY DROP / BELLY-TO-BELLY SUPLEX! (Explosive overhead arc flip!)
    if move_key in ("BACK DROP", "BELLY-TO-BELLY"):
        atk = _eval_track([
            (0.00, Pose(root_dy=-33.0, torso_bend=44.0, f_hip=36, f_knee=-54, b_hip=-30, b_knee=-34, f_shldr=68, f_elbow=38, b_shldr=62, b_elbow=44, expr="grit")),
            (0.45, Pose(root_dy=-43.0, torso_bend=-20.0, f_hip=18, f_knee=-14, b_hip=-24, b_knee=-14, f_shldr=156, f_elbow=18, b_shldr=148, b_elbow=24, expr="shout")),
            (0.74, Pose(root_dy=-41.0, torso_bend=-12.0, f_hip=20, f_knee=-20, b_hip=-22, b_knee=-18, f_shldr=134, f_elbow=32, b_shldr=126, b_elbow=38, expr="shout")),
            (1.00, BASE_STANCE),
        ], p)
        t_arc = smoothstep(min(1.0, p / 0.74))
        vic_ang = 10.0 + 258.0 * t_arc if p < 0.74 else 88.0
        v_dx = 28.0 - 98.0 * t_arc
        v_z = math.sin(t_arc * math.pi) * 96.0 if p < 0.74 else math.sin(((p - 0.74) / 0.26) * math.pi) * 14.0
        vic = Pose(
            root_dy=-20.0 if p < 0.74 else -9.5,
            body_angle=vic_ang,
            torso_bend=-10.0,
            f_hip=24, f_knee=-32, b_hip=-14, b_knee=-26,
            f_shldr=136, f_elbow=22, b_shldr=146, b_elbow=18,
            expr="pain" if p < 0.85 else "ko", f_hand_open=True, b_hand_open=True,
        )
        return atk, 18.0 * t_arc, 0.0, vic, v_dx, v_z, p >= 0.50

    # 10. JACKKNIFE POWERBOMB / OUTSIDER'S EDGE!
    if move_key in ("JACKKNIFE POWERBOMB", "OUTSIDER'S EDGE"):
        atk = _eval_track([
            (0.00, Pose(root_dy=-35.0, torso_bend=40.0, f_hip=32, f_knee=-48, b_hip=-26, b_knee=-30, f_shldr=68, f_elbow=36, b_shldr=60, b_elbow=42, expr="grit")),
            (0.45, Pose(root_dy=-43.0, torso_bend=-8.0, f_hip=22, f_knee=-18, b_hip=-24, b_knee=-16, f_shldr=158, f_elbow=14, b_shldr=152, b_elbow=18, expr="shout")),
            (0.64, Pose(root_dy=-43.5, torso_bend=-10.0, f_hip=24, f_knee=-20, b_hip=-24, b_knee=-16, f_shldr=162, f_elbow=12, b_shldr=156, b_elbow=16, expr="shout")),
            (0.80, Pose(root_dy=-34.0, torso_bend=38.0, f_hip=36, f_knee=-52, b_hip=-32, b_knee=-28, f_shldr=48, f_elbow=16, b_shldr=42, b_elbow=20, expr="shout")),
            (1.00, BASE_STANCE),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-34.0, torso_bend=54.0, f_hip=24, f_knee=-34, b_hip=-20, b_knee=-26, f_shldr=56, f_elbow=50, b_shldr=48, b_elbow=54, expr="pain")),
            (0.45, Pose(root_dy=-28.0, body_angle=22.0, torso_bend=-14.0, f_hip=58, f_knee=-68, b_hip=42, b_knee=-56, f_shldr=134, f_elbow=26, b_shldr=142, b_elbow=22, expr="pain")),
            (0.64, Pose(root_dy=-28.0, body_angle=34.0, torso_bend=-16.0, f_hip=54, f_knee=-62, b_hip=38, b_knee=-52, f_shldr=138, f_elbow=24, b_shldr=146, b_elbow=20, expr="pain")),
            (0.80, Pose(root_dy=-10.5, body_angle=88.0, torso_bend=-8.0, f_hip=24, f_knee=-28, b_hip=12, b_knee=-18, f_shldr=132, f_elbow=20, b_shldr=140, b_elbow=18, expr="pain")),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, f_hip=16, f_knee=-24, b_hip=8, b_knee=-14, f_shldr=118, f_elbow=30, b_shldr=128, b_elbow=26, expr="ko")),
        ], p)
        if p < 0.45:
            t = smoothstep(p / 0.45)
            v_dx, v_z = 22.0 * (1.0 - t), 86.0 * t
        elif p < 0.64:
            v_dx, v_z = 0.0, 86.0
        elif p < 0.80:
            t = ease_out_cubic((p - 0.64) / 0.16)
            v_dx, v_z = 72.0 * t, 86.0 * (1.0 - t * t)
        else:
            t = (p - 0.80) / 0.20
            v_dx, v_z = 72.0, math.sin(t * math.pi) * 18.0
        return atk, -22.0, 0.0, vic, v_dx, v_z, False

    # 11. SWEET CHIN MUSIC / SCISSOR KICK! (Lightning Superkick to the Jaw!)
    if move_key in ("SWEET CHIN MUSIC", "SCISSOR KICK"):
        atk = _eval_track([
            (0.00, Pose(root_dy=-41.0, torso_bend=8.0, f_hip=26, f_knee=-30, b_hip=-24, b_knee=-20, f_shldr=34, f_elbow=90, b_shldr=20, b_elbow=96, expr="fierce")),
            (0.32, Pose(root_dy=-42.0, torso_bend=-8.0, f_hip=78, f_knee=-86, b_hip=-12, b_knee=-16, f_shldr=24, f_elbow=92, b_shldr=42, b_elbow=82, expr="shout")),
            (0.62, Pose(root_dx=8.0, root_dy=-42.5, torso_bend=-28.0, shoulder_twist=0.65, head_tilt=18.0, f_hip=112, f_knee=-4, f_ankle=-16, b_hip=-22, b_knee=-10, f_shldr=-36, f_elbow=62, b_shldr=64, b_elbow=66, expr="shout")),
            (1.00, BASE_STANCE),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-40.0, torso_bend=12.0, f_hip=20, f_knee=-26, b_hip=-20, b_knee=-20, f_shldr=42, f_elbow=74, b_shldr=28, b_elbow=82, expr="grit")),
            (0.58, Pose(root_dy=-40.0, torso_bend=10.0, f_hip=20, f_knee=-26, b_hip=-20, b_knee=-20, f_shldr=42, f_elbow=74, b_shldr=28, b_elbow=82, expr="pain")),
            (0.76, Pose(root_dy=-38.0, body_angle=48.0, torso_bend=-24.0, head_tilt=-38.0, f_hip=26, f_knee=-24, b_hip=-16, b_knee=-18, f_shldr=142, f_elbow=18, b_shldr=154, b_elbow=14, expr="pain", f_hand_open=True)),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, f_hip=16, f_knee=-24, b_hip=8, b_knee=-14, f_shldr=124, f_elbow=26, b_shldr=136, b_elbow=22, expr="ko")),
        ], p)
        t_fly = smoothstep(max(0.0, (p - 0.60) / 0.40))
        v_dx = 46.0 + 52.0 * t_fly
        v_z = math.sin(t_fly * math.pi) * 44.0
        return atk, -22.0, 0.0, vic, v_dx, v_z, False

    # 12. ATOMIC LEG DROP! (Hulk Hogan high leap & horizontal leg smash!)
    if move_key == "ATOMIC LEG DROP":
        atk = _eval_track([
            (0.00, Pose(root_dy=-39.0, torso_bend=22.0, f_hip=34, f_knee=-42, b_hip=-28, b_knee=-24, f_shldr=44, f_elbow=76, b_shldr=-24, b_elbow=76, expr="shout")),
            (0.44, Pose(root_dy=-30.0, body_angle=34.0, torso_bend=-8.0, f_hip=72, f_knee=-8, b_hip=-12, b_knee=-44, f_shldr=124, f_elbow=28, b_shldr=134, b_elbow=24, expr="shout")),
            (0.76, Pose(root_dy=-14.0, body_angle=22.0, torso_bend=10.0, f_hip=86, f_knee=-6, b_hip=42, b_knee=-54, f_shldr=48, f_elbow=42, b_shldr=-24, b_elbow=54, expr="shout")),
            (1.00, Pose(root_dy=-15.0, body_angle=24.0, torso_bend=12.0, f_hip=82, f_knee=-10, b_hip=40, b_knee=-52, f_shldr=38, f_elbow=54, b_shldr=-18, b_elbow=58, expr="fierce")),
        ], p)
        vic = Pose(
            root_dy=-9.5, body_angle=88.0, torso_bend=-4.0,
            f_hip=18, f_knee=-24, b_hip=8, b_knee=-16,
            f_shldr=124, f_elbow=28, b_shldr=134, b_elbow=22,
            expr="pain" if p < 0.85 else "ko",
        )
        t_jump = min(1.0, p / 0.76)
        a_z = math.sin(t_jump * math.pi) * 68.0 if p < 0.76 else 0.0
        a_dx = -34.0 + 48.0 * smoothstep(t_jump)
        v_z = math.sin(max(0.0, (p - 0.76) / 0.24) * math.pi) * 16.0
        return atk, a_dx, a_z, vic, 36.0, v_z, False

    # 13. ATOMIC DROP! (Lift from behind -> drop tailbone onto raised knee!)
    if move_key == "ATOMIC DROP":
        atk = _eval_track([
            (0.00, Pose(root_dy=-35.0, torso_bend=34.0, f_hip=32, f_knee=-46, b_hip=-26, b_knee=-28, f_shldr=72, f_elbow=42, b_shldr=66, b_elbow=48, expr="grit")),
            (0.45, Pose(root_dy=-42.0, torso_bend=-4.0, f_hip=26, f_knee=-24, b_hip=-24, b_knee=-20, f_shldr=118, f_elbow=44, b_shldr=112, b_elbow=48, expr="shout")),
            (0.72, Pose(root_dy=-39.0, torso_bend=10.0, f_hip=86, f_knee=-88, b_hip=-20, b_knee=-18, f_shldr=62, f_elbow=52, b_shldr=56, b_elbow=56, expr="shout")),
            (1.00, BASE_STANCE),
        ], p)
        vic = _eval_track([
            (0.00, Pose(root_dy=-38.0, torso_bend=16.0, f_hip=22, f_knee=-28, b_hip=-20, b_knee=-22, f_shldr=48, f_elbow=68, b_shldr=38, b_elbow=74, expr="pain")),
            (0.45, Pose(root_dy=-36.0, torso_bend=-10.0, f_hip=18, f_knee=-24, b_hip=-14, b_knee=-20, f_shldr=128, f_elbow=28, b_shldr=136, b_elbow=24, expr="pain")),
            (0.72, Pose(root_dy=-36.0, torso_bend=-26.0, head_tilt=-32.0, f_hip=34, f_knee=-44, b_hip=18, b_knee=-38, f_shldr=142, f_elbow=22, b_shldr=150, b_elbow=18, expr="pain", f_hand_open=True)),
            (1.00, Pose(root_dy=-9.5, body_angle=88.0, f_hip=16, f_knee=-24, b_hip=8, b_knee=-16, f_shldr=122, f_elbow=28, b_shldr=130, b_elbow=24, expr="ko")),
        ], p)
        t_lift = math.sin(min(1.0, p / 0.72) * math.pi)
        v_z = 48.0 * t_lift if p < 0.72 else math.sin(((p - 0.72) / 0.28) * math.pi) * 24.0
        v_dx = 22.0 + 34.0 * smoothstep(max(0.0, (p - 0.65) / 0.35))
        return atk, -18.0, 0.0, vic, v_dx, v_z, True

    # 14. SIGNATURE SUBMISSIONS: SHARPSHOOTER / FIGURE-FOUR / SLEEPER HOLD!
    if move_key in ("SHARPSHOOTER", "FIGURE-FOUR", "SLEEPER HOLD"):
        torque = math.sin(timer * 10.0) * 4.5
        if move_key == "SLEEPER HOLD":
            atk = Pose(
                root_dy=-39.0, torso_bend=-6.0 - torque * 0.6,
                f_hip=26, f_knee=-34, b_hip=-26, b_knee=-24,
                f_shldr=92 + torque, f_elbow=74, b_shldr=82, b_elbow=82,
                expr="grit",
            )
            vic = Pose(
                root_dy=-37.0, torso_bend=-12.0 - torque * 0.5, head_tilt=-16.0,
                f_hip=28, f_knee=-42, b_hip=-24, b_knee=-34,
                f_shldr=114 + torque * 2.0, f_elbow=32, b_shldr=96 - torque * 2.0, b_elbow=44,
                expr="pain", f_hand_open=True, b_hand_open=True,
            )
            return atk, -16.0, 0.0, vic, 8.0, 0.0, True
        # Sharpshooter / Figure-Four: Attacker leans far back wrenching victim's locked legs!
        atk = Pose(
            root_dy=-34.0, body_angle=0.0, torso_bend=-28.0 - torque,
            f_hip=38, f_knee=-58, b_hip=-28, b_knee=-46,
            f_shldr=64 + torque, f_elbow=54, b_shldr=56 + torque, b_elbow=60,
            expr="shout",
        )
        vic = Pose(
            root_dy=-11.0, body_angle=-82.0, torso_bend=-26.0 - torque,
            head_tilt=-22.0,
            f_hip=12, f_knee=-78, b_hip=-6, b_knee=-68,
            f_shldr=118 + torque * 3.0, f_elbow=22, b_shldr=104 - torque * 3.0, b_elbow=28,
            expr="pain", f_hand_open=True, b_hand_open=True,
        )
        return atk, -22.0, 0.0, vic, 16.0, 0.0, True

    # Default fallback -> Body Slam
    return evaluate_paired_poses("BODY SLAM", p, meter, timer)


# =============================================================================
#  60 FPS ARTICULATED REFEREE ANIMATIONS
# =============================================================================

def evaluate_referee_pose(state: str, anim_time: float, anim_dist: float, slap_timer: float) -> Pose:
    """Compute crisp 60 FPS skeletal pose for the Referee (walk, run, kneel, mat slap 1-2-3!)."""
    if state == "walk":
        ph = anim_dist * 0.08
        s = math.sin(ph)
        c = math.cos(ph)
        return Pose(
            root_dy=-41.0 + abs(s) * 2.0, torso_bend=10.0, shoulder_twist=-s * 0.28,
            f_hip=s * 28.0 + max(0.0, c) * 12.0, f_knee=-14.0 - max(0.0, c) * 30.0,
            b_hip=-s * 28.0 + max(0.0, -c) * 12.0, b_knee=-14.0 - max(0.0, -c) * 30.0,
            f_shldr=16.0 - s * 22.0, f_elbow=58.0,
            b_shldr=16.0 + s * 22.0, b_elbow=62.0,
            expr="neutral", f_hand_open=True, b_hand_open=True,
        )
    if state == "run":
        ph = anim_dist * 0.10
        s = math.sin(ph)
        c = math.cos(ph)
        return Pose(
            root_dy=-39.5 + abs(s) * 4.0, torso_bend=24.0, shoulder_twist=-s * 0.45,
            f_hip=s * 44.0 + max(0.0, c) * 22.0, f_knee=-18.0 - max(0.0, c) * 50.0,
            b_hip=-s * 44.0 + max(0.0, -c) * 22.0, b_knee=-18.0 - max(0.0, -c) * 50.0,
            f_shldr=14.0 - s * 46.0, f_elbow=88.0,
            b_shldr=14.0 + s * 46.0, b_elbow=88.0,
            expr="fierce", f_hand_open=True,
        )
    if state == "slap_down":
        # Explosive hand-up -> mat-slap arc!
        p = 1.0 - min(1.0, slap_timer / 0.36)
        return _eval_track([
            (0.00, Pose(root_dy=-24.0, torso_bend=28.0, f_hip=56, f_knee=-94, b_hip=-16, b_knee=-78, f_shldr=154, f_elbow=14, b_shldr=42, b_elbow=34, expr="shout", f_hand_open=True)),
            (0.32, Pose(root_dy=-21.0, torso_bend=48.0, f_hip=58, f_knee=-96, b_hip=-18, b_knee=-80, f_shldr=38, f_elbow=8, b_shldr=36, b_elbow=38, expr="shout", f_hand_open=True)),
            (1.00, Pose(root_dy=-23.0, torso_bend=36.0, f_hip=56, f_knee=-94, b_hip=-16, b_knee=-78, f_shldr=122, f_elbow=22, b_shldr=40, b_elbow=36, expr="fierce", f_hand_open=True)),
        ], p)
    if state in ("kneel", "slap_up"):
        lift = 148.0 if state == "slap_up" else 98.0
        return Pose(
            root_dy=-23.0, torso_bend=34.0,
            f_hip=56, f_knee=-94, b_hip=-16, b_knee=-78,
            f_shldr=lift, f_elbow=18, b_shldr=40, b_elbow=38,
            expr="fierce", f_hand_open=True,
        )
    if state == "sub_check":
        b = math.sin(anim_time * 6.0) * 6.0
        return Pose(
            root_dy=-28.0, torso_bend=42.0 + b * 0.5,
            f_hip=44, f_knee=-68, b_hip=-24, b_knee=-52,
            f_shldr=72 + b, f_elbow=28, b_shldr=54, b_elbow=42,
            expr="shout", f_hand_open=True, b_hand_open=True,
        )
    if state == "victory":
        b = math.sin(anim_time * 5.0) * 10.0
        return Pose(
            root_dy=-41.0, torso_bend=-4.0,
            f_hip=16, f_knee=-16, b_hip=-16, b_knee=-16,
            f_shldr=158 + b, f_elbow=14, b_shldr=34, b_elbow=54,
            expr="shout", f_hand_open=True,
        )
    # Alert referee idle stance
    bob = math.sin(anim_time * 4.2)
    return Pose(
        root_dy=-41.0 + bob * 1.2, torso_bend=10.0,
        f_hip=18, f_knee=-20, b_hip=-18, b_knee=-16,
        f_shldr=36 + bob * 4.0, f_elbow=54,
        b_shldr=26 - bob * 4.0, b_elbow=62,
        expr="neutral", f_hand_open=True, b_hand_open=True,
    )
