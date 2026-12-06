"""Per-wrestler motion style for live characters (render3d.live_rig): how each legend stands, walks,
turns and kicks. Lengths are fractions of the wrestler's own height, so a 70 in cruiserweight and
a 79 in heavyweight both look right.

    stance_w     feet apart in the fighting stance (ankle to ankle)
    walk_w       feet apart while walking (each foot tracks under its hip, not on a tightrope)
    toe_out      degrees each foot turns out in the stance
    bounce       light bounce on the toes when squared up (x the default)
    bounce_hz    its rate
    turn_tau     seconds: how quickly the body turns to a new facing
    stride       walk step length (x); shorter means quicker steps at the same speed
    kick_high    front kick to the chest instead of the gut
    chamber      how high the knee comes up in a front kick (x hip height)
"""
from __future__ import annotations

DEFAULT = {"foot_len": 1.0, "foot_h": 1.0, "stance_w": 0.24, "walk_w": 0.10, "toe_out": 12.0, "bounce": 1.0, "bounce_hz": 2.1,
           "turn_tau": 0.075, "stride": 1.0, "kick_high": False, "chamber": 1.0}

STYLES = {
    # Owen Hart: a light, springy technician-kicker - bouncy on his toes, quick short steps, snaps
    # round fast, kicks high
    "owen": {"foot_len": 0.86, "foot_h": 0.88, "stance_w": 0.235, "walk_w": 0.09, "toe_out": 10.0, "bounce": 1.7, "bounce_hz": 2.6,
             "turn_tau": 0.05, "stride": 0.86, "kick_high": True, "chamber": 1.12},
    # Hulk Hogan: big, heavy and planted - a wide base, little bounce, slower turns, long steps
    "hogan": {"stance_w": 0.26, "walk_w": 0.11, "toe_out": 15.0, "bounce": 0.55, "bounce_hz": 1.8,
              "turn_tau": 0.09, "stride": 1.06, "chamber": 0.92},
    # Bret Hart: the Excellence of Execution - compact and precise, a measured stance, little
    # wasted motion, neat steps
    "bret": {"stance_w": 0.235, "walk_w": 0.095, "toe_out": 10.0, "bounce": 0.75, "bounce_hz": 2.0,
             "turn_tau": 0.065, "stride": 0.95, "chamber": 1.0},
    # Mr. Perfect: smooth, cocky, athletic - a balanced stance, a little swagger in the bounce,
    # quick hands, unhurried steps
    "perfect": {"stance_w": 0.24, "walk_w": 0.10, "toe_out": 12.0, "bounce": 0.9, "bounce_hz": 2.2,
                "turn_tau": 0.065, "stride": 1.0, "chamber": 1.05},
    # Million Dollar Man: smug, heavy-set and unhurried - a planted, slightly wide base, very little
    # bounce, deliberate turns and steps
    "dibiase": {"stance_w": 0.25, "walk_w": 0.105, "toe_out": 14.0, "bounce": 0.6, "bounce_hz": 1.9,
                "turn_tau": 0.08, "stride": 1.02, "chamber": 0.95},
    # Ultimate Warrior: explosive and restless - wide, bouncing, quick to turn
    "warrior": {"stance_w": 0.25, "walk_w": 0.10, "toe_out": 13.0, "bounce": 1.3, "bounce_hz": 2.4,
                "turn_tau": 0.06, "stride": 1.0},
    # Shawn Michaels (HBK): electric showstopper - light bouncy feet, lightning pivot, high superkicks
    "hbk": {"stance_w": 0.235, "walk_w": 0.095, "toe_out": 11.0, "bounce": 1.5, "bounce_hz": 2.5,
            "turn_tau": 0.052, "stride": 0.92, "kick_high": True, "chamber": 1.15},
    # Macho Man Randy Savage: coiled, intense, athletic brawler-technician - snappy steps & quick pivot
    "macho": {"stance_w": 0.245, "walk_w": 0.10, "toe_out": 13.0, "bounce": 1.25, "bounce_hz": 2.35,
              "turn_tau": 0.058, "stride": 0.96, "kick_high": False, "chamber": 1.04},
}


def get(legend, key: str):
    st = STYLES.get(str(legend), {})
    return st.get(key, DEFAULT[key])
