"""WRC30: throws that used to borrow another move's animation, or played an old choreography without
hand contact. Each is the move its name says. Merged into grapple_library.GRAPPLE_LIBRARY.

Frame: the attacker starts at (0, 0) facing +y. vrot = (pitch, roll, yaw): yaw 180 faces him, 0 faces
away (he is behind); pitch -90 / 270 is flat on the back, +90 face down.
"""
from __future__ import annotations

from dataclasses import replace


def poses(mk) -> dict:
    return {
        # Back Drop: bent double under him, then thrown up straight
        "atk_backdrop_low":  lambda: mk(lean=72, legs=((44, 66), (24, 52)), arms=((52, 16, 40), (52, 16, 40)), stance_w=11, head_pitch=-10),
        "atk_backdrop_up":   lambda: mk(lean=-12, legs=((16, 24), (0, 16)), arms=((150, 30, 26), (150, 30, 26)), stance_w=11, head_pitch=-14),
        # Belly-to-Belly: the bear hug, then arched right back with him on the chest
        "atk_hug":           lambda: mk(lean=6, legs=((34, 52), (16, 42)), arms=((74, 20, 84), (74, 20, 84)), stance_w=11),
        "atk_hug_arch":      lambda: mk(lean=-30, legs=((30, 56), (24, 52)), arms=((88, 18, 78), (88, 18, 78)), stance_w=11, head_pitch=-20),
        "vic_hugged":        lambda: mk(lean=4, legs=((14, 24), (2, 20)), arms=((70, 44, 50), (70, 44, 50)), stance_w=6),
        # Headbutt
        "atk_butt_back":     lambda: mk(lean=-14, legs=((16, 26), (-8, 18)), arms=((80, 20, 66), (80, 20, 66)), stance_w=9, head_pitch=-16),
        "atk_butt_hit":      lambda: mk(lean=26, legs=((28, 38), (-6, 20)), arms=((74, 22, 84), (74, 22, 84)), stance_w=10, head_pitch=20),
        # Swinging Neckbreaker: bent back over the shoulder, hips sinking under him
        "vic_neck_bow":      lambda: mk(lean=-26, legs=((34, 54), (26, 48)), arms=((98, 56, 32), (96, 54, 30)), stance_w=8, head_pitch=-34),
        # rocked by a blow to the head: the knees give, the hips stay under him
        "vic_rocked":        lambda: mk(lean=-8, legs=((22, 32), (4, 26)), arms=((54, 40, 60), (54, 40, 60)), stance_w=8, head_pitch=-22),
        "vic_reel":          lambda: mk(lean=-14, legs=((24, 38), (8, 32)), arms=((78, 52, 34), (74, 48, 30)), stance_w=9, head_pitch=-28),
        # Knee Lift: the head pulled down, the knee driven up into the ribs
        "atk_knee_load":     lambda: mk(lean=8, legs=((22, 32), (-10, 26)), arms=((78, 18, 58), (78, 18, 58)), stance_w=9),
        "atk_knee_drive":    lambda: mk(lean=-8, legs=((2, 10), (96, 98)), arms=((66, 18, 74), (66, 18, 74)), stance_w=7),
        "vic_knee_held":     lambda: mk(lean=44, legs=((22, 30), (4, 24)), arms=((40, 20, 52), (40, 20, 52)), stance_w=8, head_pitch=10),
        "vic_knee_sell":     lambda: mk(lean=58, legs=((26, 40), (10, 32)), arms=((26, 10, 104), (26, 10, 104)), stance_w=9, head_pitch=4),
        # Clubbing Forearm: wound up high, brought down across the shoulder blades
        "atk_club_up":       lambda: mk(lean=-4, legs=((22, 28), (-4, 18)), arms=((60, 22, 56), (152, 26, 58)), stance_w=10, twist=-22, head_pitch=6),
        "atk_club_down":     lambda: mk(lean=22, legs=((30, 44), (-6, 24)), arms=((50, 26, 60), (72, 14, 44)), stance_w=11, twist=20),
        "vic_club_sell":     lambda: mk(lean=54, legs=((34, 54), (18, 44)), arms=((48, 34, 40), (48, 34, 40)), stance_w=9, head_pitch=26),
        # European Uppercut: dips, then the forearm comes up under the chin
        "atk_upper_load":    lambda: mk(lean=24, legs=((34, 50), (4, 36)), arms=((66, 18, 60), (-14, 16, 84)), stance_w=10, twist=-26),
        "atk_upper_hit":     lambda: mk(lean=-2, legs=((22, 22), (-6, 14)), arms=((30, 26, 70), (118, 6, 104)), stance_w=10, twist=26, head_pitch=-6),
        # Atomic Drop: sat up on the knee, then walking it off holding the seat of his trunks
        "vic_atomic_seat":   lambda: mk(lean=-8, legs=((72, 58), (66, 54)), arms=((60, 50, 40), (60, 50, 40)), stance_w=9, head_pitch=-20, ground=False),
        "vic_atomic_sell":   lambda: mk(lean=-12, legs=((22, 30), (-6, 20)), arms=((-34, 20, 44), (-34, 20, 44)), stance_w=9, head_pitch=-24),
        # Russian Leg Sweep: his near leg hooked and swept from under him
        "atk_leg_hook":      lambda: mk(lean=-6, legs=((8, 16), (30, 16)), arms=((60, 6, 80), (88, 62, 20)), stance_w=6),
        "vic_leg_hooked":    lambda: mk(lean=-10, legs=((40, 26), (6, 18)), arms=((40, 50, 30), (60, 60, 30)), stance_w=6),
        # Full Nelson Slam: arms under his and hands locked behind the neck; hoisted, thrown down flat
        "atk_nelson":        lambda: mk(lean=4, legs=((24, 38), (10, 30)), arms=((104, 30, 92), (104, 30, 92)), stance_w=11),
        "atk_nelson_up":     lambda: mk(lean=-14, legs=((16, 24), (0, 16)), arms=((122, 32, 74), (122, 32, 74)), stance_w=12, head_pitch=6),
        "atk_nelson_throw":  lambda: mk(lean=44, legs=((50, 74), (14, 58)), arms=((74, 24, 22), (74, 24, 22)), stance_w=12),
        "vic_nelson":        lambda: mk(lean=10, legs=((14, 24), (0, 18)), arms=((66, 96, 52), (66, 96, 52)), stance_w=8, head_pitch=26),
        "vic_nelson_up":     lambda: mk(lean=4, legs=((48, 52), (30, 46)), arms=((70, 104, 40), (70, 104, 40)), stance_w=9, head_pitch=22),
        # Hair-Pull Mat Slam: a fistful of hair, wrenched up on his toes, then dragged down on his face
        "atk_hair_grab":     lambda: mk(lean=8, legs=((22, 30), (-2, 18)), arms=((92, 14, 62), (92, 14, 62)), stance_w=9),
        "atk_hair_wrench":   lambda: mk(lean=-10, legs=((14, 20), (-8, 16)), arms=((112, 14, 66), (112, 14, 66)), stance_w=10, twist=-14),
        "atk_hair_slam":     lambda: mk(lean=62, legs=((62, 92), (30, 84)), arms=((58, 14, 14), (58, 14, 14)), stance_w=12, head_pitch=-14),
        "vic_hair_held":     lambda: mk(lean=-6, legs=((14, 22), (-2, 16)), arms=((104, 24, 96), (104, 24, 96)), stance_w=8, head_pitch=-24),
        "vic_hair_dragged":  lambda: mk(lean=30, legs=((10, 26), (-10, 34)), arms=((82, 34, 40), (82, 34, 40)), stance_w=8, head_pitch=10),
        # Superplex: slumped on the pads, sat on the top turnbuckle, hung upside down off the second rope
        "vic_corner_slump":  lambda: mk(lean=-12, legs=((26, 44), (18, 38)), arms=((56, 84, 24), (56, 84, 24)), stance_w=8, head_pitch=20),
        "vic_top_seat":      lambda: mk(lean=22, legs=((82, 82), (76, 78)), arms=((34, 40, 40), (34, 40, 40)), stance_w=10, head_pitch=16, ground=False),
        "atk_corner_climb":  lambda: mk(lean=20, legs=((74, 92), (30, 50)), arms=((84, 22, 60), (84, 22, 60)), stance_w=9, ground=False),
        "atk_rope_stand":    lambda: mk(lean=8, legs=((26, 44), (20, 40)), arms=((104, 24, 66), (104, 24, 66)), stance_w=11, ground=False),
        "atk_rope_hoist":    lambda: mk(lean=-8, legs=((12, 20), (6, 16)), arms=((156, 20, 18), (156, 20, 18)), stance_w=11, ground=False),
        "atk_plex_fall":     lambda: mk(lean=-12, legs=((22, 34), (10, 28)), arms=((150, 22, 22), (150, 22, 22)), stance_w=9, ground=False),
        # Running Bulldog: off his feet with the head tucked, landing sat down
        "atk_bulldog_air":   lambda: mk(lean=10, legs=((62, 50), (40, 60)), arms=((60, 50, 30), (70, 30, 60)), stance_w=8, ground=False),
    }


def sockets(grip, vb, sc, sp1, sp2, neck, head, right, fwd, up, near_sign):
    """(left, right) hand targets on the victim for this module's grips, or None."""
    if grip == "bearhug":                   # both arms round him, hands clasped in the small of the back
        ns = near_sign(sp1)
        return (sp1 - right * (4.2 * sc) - fwd * (ns * 4.4 * sc), sp1 + right * (4.2 * sc) - fwd * (ns * 4.4 * sc))
    if grip == "backdrop":                  # a hand on the front of each thigh, heaving him over
        out = [0.45 * vb(s + "UpLeg") + 0.55 * vb(s + "Leg") for s in ("Left", "Right")]
        return out[0] + fwd * (4.0 * sc), out[1] + fwd * (4.0 * sc)
    if grip == "head_clasp":                # a hand on each side of the head
        return head - right * (3.6 * sc), head + right * (3.6 * sc)
    if grip == "side_hug":                  # beside him: one arm behind the neck to the far shoulder, one across the chest
        return sp2 - right * (4.0 * sc) + fwd * (5.0 * sc), vb("RightArm") - fwd * (2.6 * sc) + up * (1.0 * sc)
    if grip == "full_nelson":               # from behind: hands locked on the back of the neck
        back = neck + up * (2.2 * sc) - fwd * (3.6 * sc)
        return back - right * (1.8 * sc), back + right * (1.8 * sc)
    if grip == "hair":                      # a fist either side of the crown
        crown = head + up * (6.2 * sc) - fwd * (1.0 * sc)
        return crown - right * (2.0 * sc), crown + right * (2.0 * sc)
    if grip == "chinlock":                  # Camel Clutch: hands clasped under the chin
        return neck - right * (1.8 * sc) + fwd * (4.0 * sc) + up * (2.4 * sc), neck + right * (1.8 * sc) + fwd * (4.0 * sc) + up * (2.4 * sc)
    return None


TWO_HAND = ("bearhug", "backdrop", "head_clasp", "chinlock", "full_nelson", "hair")


def build(GD, KF, lib: dict) -> dict:
    N, U = (0, 0), None
    st = dict(aground=True, vic_standing=True)

    def d(gid, name, cat, tier, pat, dur, dmg, shake, phases, heavy=True, sfx="slam_heavy", stop=5):
        return GD(move_id=gid, display_name=name, category=cat, tier=tier, patterns=(pat,), duration_s=dur, damage=dmg,
                  stamina_cost=7.5, sfx_impact=sfx, camera_shake_in=shake, hit_stop_frames=stop, heavy=heavy, phases=tuple(phases))

    out = {
        # he runs or is pulled in, goes over the bent back and lands flat behind
        "back_drop": d("back_drop", "Back Drop", "throw", "medium", r"^(HIGH )?BACK ?(BODY )?DROP$", 1.40, 8.0, 2.0, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 28, U), (0, 0, 180), grip=None, grip_w=0.0, **st),
            KF(0.30, "atk_backdrop_low", "vic_bent", (0, 0, U), N, (0, 25, U), (0, 0, 180), grip="backdrop", grip_w=1.0, ease="out", **st),
            KF(0.56, "atk_backdrop_low", "vic_flail", (0, 1, U), N, (0, 4, 62), (92, 0, 180), grip="backdrop", grip_w=0.6, ease="out"),
            KF(0.76, "atk_backdrop_up", "vic_flail", (0, 2, U), N, (0, -22, 78), (180, 0, 180), grip=None, grip_w=0.0, ease="out"),
            KF(1.00, "atk_backdrop_up", "vic_flat", (0, 3, U), N, (0, -50, 8), (270, 0, 180), grip=None, grip_w=0.0, ease="in", vground=True),
            KF(1.28, "atk_stance", "vic_flat", (0, 3, U), N, (0, -52, 8), (270, 0, 180), grip=None, grip_w=0.0, vground=True, bounce=1.2))),
        # chest to chest, thrown overhead: he never hangs upright as in a vertical suplex
        "belly_to_belly": d("belly_to_belly", "Belly-to-Belly Suplex", "suplex", "strong", r"BELLY.TO.BELLY", 1.45, 9.8, 2.2, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 22, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.26, "atk_hug", "vic_hugged", (0, 1, U), N, (0, 15, U), (0, 0, 180), grip="bearhug", grip_w=1.0, ease="out", **st),
            KF(0.52, "atk_hug_arch", "vic_hugged", (0, 0, U), (-8, 0), (0, 10, 50), (26, 0, 180), grip="bearhug", grip_w=1.0, ease="out"),
            KF(0.78, "atk_hug_arch", "vic_flail", (0, -6, 26), (-48, 0), (0, -16, 50), (140, 0, 180), grip="bearhug", grip_w=0.7, ease="in", aground=False),
            KF(1.00, "atk_lying", "vic_flat", (-9, -8, 6), (-90, 0), (12, -46, 8), (270, 0, 180), grip=None, grip_w=0.0, ease="in", vground=True),
            KF(1.30, "atk_lying", "vic_flat", (-10, -8, 6), (-90, 0), (14, -48, 8), (270, 0, 180), grip=None, grip_w=0.0, vground=True, bounce=1.0))),
        # the quick one: straight over, no hang at the top
        "snap_suplex": d("snap_suplex", "Snap Suplex", "suplex", "medium", r"SNAP SUPLEX", 1.10, 8.4, 1.9, (
            KF(0.00, "atk_stance", "vic_bent", (0, 0, U), N, (0, 26, U), (0, 0, 180), grip="facelock", grip_w=1.0, **st),
            KF(0.30, "atk_squat", "vic_bent_deep", (0, 3, U), N, (0, 22, U), (0, 0, 180), grip="facelock", grip_w=1.0, ease="out", **st),
            KF(0.66, "atk_bridge", "vic_piked", (0, -2, 28), (-34, 0), (0, 2, 54), (150, 0, 180), grip="facelock", grip_w=1.0, ease="in", aground=False),
            KF(1.00, "atk_lying", "vic_flat", (-8, -8, 6), (-90, 0), (14, -44, 6), (270, 0, 180), grip=None, grip_w=0.0, ease="in", vground=True),
            KF(1.28, "atk_lying", "vic_flat", (-9, -8, 6), (-90, 0), (16, -46, 6), (270, 0, 180), grip=None, grip_w=0.0, vground=True, bounce=0.9))),
        # stays on his feet: both do
        "headbutt": d("headbutt", "Headbutt", "strike", "weak", r"HEAD ?BUTT", 1.00, 5.0, 0.6, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 24, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.55, "atk_butt_back", "vic_stand", (0, -1, U), N, (0, 22, U), (0, 0, 180), grip="head_clasp", grip_w=1.0, ease="out", **st),
            KF(1.00, "atk_butt_hit", "vic_rocked", (0, 1, U), N, (0, 25, U), (0, 0, 180), grip="head_clasp", grip_w=1.0, ease="snap", **st),
            KF(1.40, "atk_stance", "vic_reel", (0, 0, U), N, (0, 34, U), (0, 0, 180), grip=None, grip_w=0.0, ease="out", **st),
            KF(2.00, "atk_stance", "vic_dazed_turn", (0, -1, U), N, (0, 38, U), (0, 0, 180), grip=None, grip_w=0.0, **st)), False, "punch_1", 3),
        # WRC32: set-up blows from the clinch. Both men stay up.
        "knee_lift": d("knee_lift", "Knee Lift", "strike", "weak", r"KNEE LIFT", 1.00, 4.6, 0.7, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 24, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.50, "atk_knee_load", "vic_knee_held", (0, -4, U), N, (0, 30, U), (0, 0, 180), grip="collar", grip_w=1.0, ease="out", **st),
            KF(1.00, "atk_knee_drive", "vic_knee_held", (0, 1, U), N, (0, 29, U), (0, 0, 180), grip="collar", grip_w=1.0, ease="snap", **st),
            KF(1.35, "atk_stance", "vic_knee_sell", (0, 0, U), N, (0, 37, U), (0, 0, 180), grip=None, grip_w=0.0, ease="out", **st),
            KF(2.00, "atk_stance", "vic_dazed_turn", (0, -1, U), N, (0, 38, U), (0, 0, 180), grip=None, grip_w=0.0, **st)), False, "kick", 3),
        "clubbing_forearm": d("clubbing_forearm", "Clubbing Forearm", "strike", "weak", r"CLUBBING FOREARM", 1.00, 4.4, 0.7, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 24, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.55, "atk_club_up", "vic_knee_held", (0, -2, U), N, (0, 33, U), (0, 0, 180), grip=None, grip_w=0.0, ease="out", **st),
            KF(1.00, "atk_club_down", "vic_club_sell", (0, 1, U), N, (0, 35, U), (0, 0, 180), grip=None, grip_w=0.0, ease="snap", **st),
            KF(1.40, "atk_stance", "vic_club_sell", (0, 0, U), N, (0, 37, U), (0, 0, 180), grip=None, grip_w=0.0, ease="out", **st),
            KF(2.00, "atk_stance", "vic_dazed_turn", (0, -1, U), N, (0, 39, U), (0, 0, 180), grip=None, grip_w=0.0, **st)), False, "punch_1", 3),
        "european_uppercut": d("european_uppercut", "European Uppercut", "strike", "weak", r"EUROPEAN UPPERCUT", 1.00, 4.8, 0.7, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 24, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.55, "atk_upper_load", "vic_stand", (0, -1, U), N, (0, 25, U), (0, 0, 180), grip=None, grip_w=0.0, ease="out", **st),
            KF(1.00, "atk_upper_hit", "vic_rocked", (0, 3, U), N, (0, 24, U), (0, 0, 180), grip=None, grip_w=0.0, ease="snap", **st),
            KF(1.35, "atk_stance", "vic_reel", (0, 0, U), N, (0, 33, U), (0, 0, 180), grip=None, grip_w=0.0, ease="out", **st),
            KF(2.00, "atk_stance", "vic_dazed_turn", (0, -1, U), N, (0, 38, U), (0, 0, 180), grip=None, grip_w=0.0, **st)), False, "punch_1", 3),
        # from behind: hoisted, tailbone down across the knee, hobbles away
        "atomic_drop": d("atomic_drop", "Atomic Drop", "breaker", "medium", r"^(INVERTED )?ATOMIC DROP|MANHATTAN DROP", 1.35, 7.6, 1.6, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 18, U), (0, 0, 0), grip="rear_waist", grip_w=1.0, **st),
            KF(0.28, "atk_squat", "vic_stand", (0, 1, U), N, (0, 15, U), (0, 0, 0), grip="rear_waist", grip_w=1.0, ease="out", **st),
            KF(0.64, "atk_carry", "vic_atomic_seat", (0, 1, U), N, (0, 14, 58), (-8, 0, 0), grip="rear_waist", grip_w=1.0, ease="out"),
            KF(1.00, "atk_kneel", "vic_atomic_seat", (0, 1, U), N, (-2, 16, 29), (0, 0, 0), grip="rear_waist", grip_w=1.0, ease="snap"),
            KF(1.34, "atk_kneel", "vic_atomic_sell", (0, 0, U), N, (0, 30, U), (0, 0, 0), grip=None, grip_w=0.0, ease="out", **st),
            KF(1.80, "atk_stance", "vic_atomic_sell", (0, 0, U), N, (0, 40, U), (0, 0, 0), grip=None, grip_w=0.0, **st)), False),
        # front facelock, swung round him, both down on their backs
        "swinging_neckbreaker": d("swinging_neckbreaker", "Swinging Neckbreaker", "breaker", "strong", r"NECK ?BREAKER", 1.40, 9.0, 2.0, (
            KF(0.00, "atk_stance", "vic_bent", (0, 0, U), N, (0, 25, U), (0, 0, 180), grip="facelock", grip_w=1.0, **st),
            KF(0.32, "atk_neck_lock", "vic_bent", (0, 1, U), N, (2, 21, U), (0, 0, 200), grip="facelock", grip_w=1.0, ease="out", turn=20.0, **st),
            KF(0.68, "atk_neck_lock", "vic_neck_bow", (0, 0, U), (-6, 0), (4, 15, U), (-16, 0, 360), grip="neckbreaker_lock", grip_w=1.0, turn=130.0, aground=True),
            KF(1.00, "atk_lying", "vic_flat", (-12, -10, 6), (-90, 0), (12, 20, 8), (-90, 0, 360), grip="neckbreaker_lock", grip_w=0.35, ease="snap", vground=True, turn=180.0),
            KF(1.30, "atk_lying", "vic_flat", (-14, -12, 6), (-90, 0), (14, 22, 8), (-90, 0, 360), grip=None, grip_w=0.0, vground=True, turn=180.0, bounce=1.0))),
        # side by side, near leg hooked, both straight back
        "russian_leg_sweep": d("russian_leg_sweep", "Russian Leg Sweep", "throw", "medium", r"LEG ?SWEEP", 1.25, 7.8, 1.8, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (13, 6, U), (0, 0, 0), grip="side_hug", grip_w=1.0, **st),
            KF(0.42, "atk_leg_hook", "vic_leg_hooked", (0, 0, U), N, (13, 2, U), (0, 0, 0), grip="side_hug", grip_w=1.0, ease="out", **st),
            KF(0.70, "atk_leg_hook", "vic_leg_hooked", (0, -6, 30), (-34, 0), (14, -5, 30), (-34, 0, 0), grip="side_hug", grip_w=0.8, ease="in", aground=False),
            KF(1.00, "atk_lying", "vic_flat", (0, -14, 6), (-90, 0), (17, -12, 6), (-90, 0, 0), grip=None, grip_w=0.0, ease="in", vground=True),
            KF(1.30, "atk_lying", "vic_flat", (0, -14, 6), (-90, 0), (18, -12, 6), (-90, 0, 0), grip=None, grip_w=0.0, vground=True, bounce=0.8))),
        # the head under his arm, taken over the hip, and held on the mat
        "headlock_takedown": d("headlock_takedown", "Headlock Takedown", "throw", "weak", r"HEADLOCK", 1.15, 5.5, 1.3, (
            KF(0.00, "atk_stance", "vic_bent", (0, 0, U), N, (-9, 4, U), (0, 0, 0), grip="head_clasp", grip_w=1.0, **st),
            KF(0.36, "atk_squat", "vic_bent", (0, 2, U), N, (-7, 5, U), (0, 0, 0), grip="head_clasp", grip_w=1.0, ease="out", **st),
            KF(0.68, "atk_turn", "vic_tuck", (0, 2, U), N, (-2, 15, 44), (150, 0, 0), grip="head_clasp", grip_w=0.7, ease="out"),
            KF(1.00, "atk_kneel", "vic_flat", (0, 0, U), N, (0, 36, 8), (270, 0, 0), grip="head_clasp", grip_w=0.4, ease="in", vground=True),
            KF(1.28, "atk_kneel", "vic_flat", (0, 0, U), N, (0, 37, 8), (270, 0, 0), grip=None, grip_w=0.0, vground=True, bounce=0.6)), False, "slam", 3),
        # WRC33: spun round, both arms threaded under his, lifted off the mat and thrown down on his back
        "full_nelson_slam": d("full_nelson_slam", "Full Nelson Slam", "slam", "strong", r"FULL NELSON", 1.55, 10.0, 2.3, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 24, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.24, "atk_stance", "vic_stand", (0, 0, U), N, (0, 18, U), (0, 0, 0), grip="full_nelson", grip_w=0.5, ease="out", **st),
            KF(0.42, "atk_nelson", "vic_nelson", (0, 1, U), N, (0, 13, U), (0, 0, 0), grip="full_nelson", grip_w=1.0, ease="out", **st),
            KF(0.68, "atk_nelson_up", "vic_nelson_up", (0, 1, U), N, (0, 13, 58), (-10, 0, 0), grip="full_nelson", grip_w=1.0, ease="out"),
            KF(0.78, "atk_nelson_up", "vic_nelson_up", (0, 1, U), N, (0, 14, 58), (-18, 0, 0), grip="full_nelson", grip_w=1.0),
            KF(1.00, "atk_nelson_throw", "vic_flat", (0, 0, U), N, (0, 46, 8), (-90, 0, 0), grip=None, grip_w=0.0, ease="in", vground=True),
            KF(1.32, "atk_stance", "vic_flat", (0, -2, U), N, (0, 47, 8), (-90, 0, 0), grip=None, grip_w=0.0, ease="out", vground=True, bounce=1.1))),
        # a fistful of hair, up on his toes, then dragged down as he backs away: his face goes into the mat
        "hair_pull_mat_slam": d("hair_pull_mat_slam", "Hair-Pull Mat Slam", "driver", "weak", r"HAIR.PULL|MAT SLAM", 1.05, 6.2, 1.4, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (0, 24, U), (0, 0, 180), grip="collar", grip_w=1.0, **st),
            KF(0.34, "atk_hair_grab", "vic_hair_held", (0, 0, U), N, (0, 21, U), (0, 0, 180), grip="hair", grip_w=1.0, ease="out", **st),
            KF(0.56, "atk_hair_wrench", "vic_hair_held", (-3, -2, U), N, (0, 20, U), (0, 0, 180), grip="hair", grip_w=1.0, **st),
            KF(0.80, "atk_hair_slam", "vic_hair_dragged", (-4, -13, U), N, (0, 22, 28), (40, 0, 180), grip="hair", grip_w=1.0, ease="in"),
            KF(1.00, "atk_hair_slam", "vic_prone", (-5, -24, U), N, (0, 26, 8), (90, 0, 180), grip="hair", grip_w=0.8, ease="in", vground=True),
            KF(1.34, "atk_stance", "vic_prone", (-6, -27, U), N, (0, 26, 8), (90, 0, 180), grip=None, grip_w=0.0, ease="out", vground=True, bounce=0.7)), True, "slam", 4),
        # in the corner: sat up top, up after him, both over backwards into the ring
        "superplex": d("superplex", "Superplex", "suplex", "strong", r"SUPER ?PLEX", 2.40, 12.5, 3.0, (
            KF(0.00, "atk_stance", "vic_corner_slump", (0, 0, U), N, (0, 28, U), (0, 0, 180), grip="collar", grip_w=0.6, **st),
            KF(0.10, "atk_squat", "vic_corner_slump", (0, 8, U), N, (0, 30, U), (0, 0, 180), grip="waist", grip_w=1.0, ease="out", **st),
            KF(0.26, "atk_carry", "vic_top_seat", (0, 25, U), N, (0, 45, 55), (0, 0, 180), grip="waist", grip_w=1.0, ease="out"),
            KF(0.40, "atk_corner_climb", "vic_top_seat", (0, 28, 58), N, (0, 46, 55), (6, 0, 180), grip="facelock", grip_w=0.8, aground=False),
            KF(0.52, "atk_rope_stand", "vic_top_seat", (0, 29, 72), N, (0, 45, 58), (16, 0, 180), grip="facelock", grip_w=1.0, ease="out", aground=False),
            KF(0.68, "atk_rope_hoist", "vic_piked", (0, 27, 76), (-6, 0), (0, 31, 112), (172, 0, 180), grip="facelock", grip_w=1.0, ease="out", aground=False),
            KF(0.76, "atk_rope_hoist", "vic_piked", (0, 23, 76), (-16, 0), (0, 23, 114), (186, 0, 180), grip="facelock", grip_w=1.0, aground=False),
            KF(0.90, "atk_plex_fall", "vic_piked", (0, 3, 48), (-62, 0), (4, -21, 70), (238, 0, 180), grip="facelock", grip_w=0.8, ease="in", aground=False),
            KF(1.00, "atk_lying", "vic_flat", (-9, -8, 6), (-90, 0), (14, -46, 6), (270, 0, 180), grip=None, grip_w=0.0, ease="in", vground=True),
            KF(1.22, "atk_lying", "vic_flat", (-10, -8, 6), (-90, 0), (16, -48, 6), (270, 0, 180), grip=None, grip_w=0.0, vground=True, bounce=1.4))),
        # run alongside, head tucked, jump and sit out: his face goes into the mat
        "running_bulldog": d("running_bulldog", "Running Bulldog", "driver", "medium", r"BULLDOG", 1.20, 8.6, 1.9, (
            KF(0.00, "atk_stance", "vic_stand", (0, 0, U), N, (12, 6, U), (0, 0, 0), grip="head_clasp", grip_w=0.6, **st),
            KF(0.36, "atk_sprint", "vic_bent", (0, 8, U), N, (12, 6, U), (0, 0, 0), grip="head_clasp", grip_w=1.0, ease="out", **st),
            KF(0.72, "atk_bulldog_air", "vic_flail", (0, 34, 38), (-8, 0), (12, 14, 32), (52, 0, 0), grip="head_clasp", grip_w=0.7, ease="out", aground=False),
            KF(1.00, "atk_sit", "vic_prone", (-2, 46, 8), N, (13, 24, 8), (90, 0, 0), grip="head_clasp", grip_w=0.3, ease="in", vground=True),
            KF(1.28, "atk_sit", "vic_prone", (-2, 46, 8), N, (13, 24, 8), (90, 0, 0), grip=None, grip_w=0.0, vground=True, bounce=0.7))),
    }
    # already in the library under a finisher's name: caught, swung round and driven down
    out["sidewalk_slam"] = replace(lib["boss_man_slam"], move_id="sidewalk_slam", display_name="Sidewalk Slam", category="slam",
                                   tier="strong", patterns=(r"SIDEWALK SLAM|SIDE SLAM",), duration_s=1.45, damage=9.4,
                                   sfx_impact="slam_heavy", camera_shake_in=2.2, hit_stop_frames=5)
    out["scoop_powerslam"] = replace(lib["smash_powerslam"], move_id="scoop_powerslam", display_name="Scoop Powerslam", category="slam",
                                     tier="strong", patterns=(r"POWER ?SLAM",), duration_s=1.40, damage=9.6,
                                     sfx_impact="slam_heavy", camera_shake_in=2.2, hit_stop_frames=5)
    return out
