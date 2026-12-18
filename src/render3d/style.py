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
           "turn_tau": 0.075, "stride": 1.0, "kick_high": False, "chamber": 1.0,
           "step_dur": 0.175, "bank_gain": 0.95, "brake_gain": 1.0}

# WRC21.1: Weight-class locomotion cadence profiles (snappy cruiserweights -> planted heavyweights -> 400+ lb super-heavies)
WEIGHT_CLASS_PROFILES = {
    "cruiser":     {"turn_tau": 0.052, "step_dur": 0.135, "bank_gain": 1.25, "brake_gain": 1.15},
    "heavy":       {"turn_tau": 0.075, "step_dur": 0.175, "bank_gain": 0.95, "brake_gain": 1.00},
    "super_heavy": {"turn_tau": 0.115, "step_dur": 0.225, "bank_gain": 0.62, "brake_gain": 1.35},
}

_CRUISER_IDS = frozenset({
    "owen", "hbk", "jannetty", "tito", "bret", "rey", "eddie", "jericho", "malenko", "bryan", "lita",
})
_SUPER_HEAVY_IDS = frozenset({
    "vader", "bundy", "undertaker", "bambam", "bossman", "animal", "andre", "yokozuna",
    "earthquake", "sid", "diesel", "kane", "bigshow", "markhenry", "viscera",
})
_WEIGHT_CLASS_CACHE: dict[str, str] = {}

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
    # Marty Jannetty: high-octane Rocker flyer - ultra-springy on his toes, quick steps, snappy high kicks
    "jannetty": {"stance_w": 0.23, "walk_w": 0.092, "toe_out": 10.5, "bounce": 1.65, "bounce_hz": 2.6,
                 "turn_tau": 0.050, "stride": 0.90, "kick_high": True, "chamber": 1.15},
    # Macho Man Randy Savage: coiled, intense, athletic brawler-technician - snappy steps & quick pivot
    "macho": {"stance_w": 0.245, "walk_w": 0.10, "toe_out": 13.0, "bounce": 1.25, "bounce_hz": 2.35,
              "turn_tau": 0.058, "stride": 0.96, "kick_high": False, "chamber": 1.04},
    # The Undertaker: towering 6'10" Phenom - dead-calm, stalking heavy stride, minimal bounce, menacing turns
    "undertaker": {"stance_w": 0.255, "walk_w": 0.105, "toe_out": 14.0, "bounce": 0.35, "bounce_hz": 1.5,
                   "turn_tau": 0.108, "stride": 1.08, "kick_high": False, "chamber": 0.94},
    # Big Boss Man: massive 6'6" Cobb County powerhouse - wide planted base, surprisingly brisk heavy brawler
    "bossman": {"stance_w": 0.255, "walk_w": 0.105, "toe_out": 14.0, "bounce": 0.70, "bounce_hz": 2.0,
                "turn_tau": 0.095, "stride": 1.02, "kick_high": False, "chamber": 0.96},
    # Vader: 450 lb Mastodon super-heavyweight - extra-wide planted base, thunderous heavy strides
    "vader": {"stance_w": 0.27, "walk_w": 0.115, "toe_out": 16.0, "bounce": 0.45, "bounce_hz": 1.65,
              "turn_tau": 0.118, "stride": 1.04, "kick_high": False, "chamber": 0.88},
    # King Kong Bundy: 458 lb Walking Condominium - immovable wide base, slow menacing turns & heavy stomps
    "bundy": {"stance_w": 0.275, "walk_w": 0.12, "toe_out": 16.0, "bounce": 0.35, "bounce_hz": 1.5,
              "turn_tau": 0.125, "stride": 1.02, "kick_high": False, "chamber": 0.85},
    # Honky Tonk Man: cocky Elvis-swagger heel - rhythmic hip-bounce, strutting steps, sly quick turns
    "honky": {"stance_w": 0.24, "walk_w": 0.098, "toe_out": 13.0, "bounce": 1.15, "bounce_hz": 2.3,
              "turn_tau": 0.068, "stride": 0.96, "kick_high": False, "chamber": 0.98},
    # Bam Bam Bigelow: surprisingly agile 390 lb Beast From The East - quick heavy pivots, bouncy monster!
    "bambam": {"stance_w": 0.265, "walk_w": 0.11, "toe_out": 15.0, "bounce": 0.85, "bounce_hz": 2.1,
               "turn_tau": 0.072, "stride": 1.02, "kick_high": False, "chamber": 0.96},
    # Hacksaw Jim Duggan: rugged patriotic brawler - wide tough base, heavy forward charge, gritty turns
    "duggan": {"stance_w": 0.255, "walk_w": 0.108, "toe_out": 14.5, "bounce": 0.80, "bounce_hz": 2.05,
               "turn_tau": 0.076, "stride": 1.02, "kick_high": False, "chamber": 0.95},
    # Tito Santana: fiery agile Matador technician - quick rhythmic footwork, snappy pivots & flying forearms!
    "tito": {"stance_w": 0.238, "walk_w": 0.095, "toe_out": 11.0, "bounce": 1.35, "bounce_hz": 2.4,
             "turn_tau": 0.056, "stride": 0.94, "kick_high": True, "chamber": 1.08},
    # Road Warrior Hawk: explosive high-impact Legion of Doom powerhouse - coiled intense bounce & violent charge
    "hawk": {"stance_w": 0.26, "walk_w": 0.108, "toe_out": 15.0, "bounce": 1.15, "bounce_hz": 2.35,
             "turn_tau": 0.068, "stride": 1.02, "kick_high": False, "chamber": 0.96},
    # Road Warrior Animal: sheer brute-force tank - extra-wide planted power base & thunderous heavy strides
    "animal": {"stance_w": 0.268, "walk_w": 0.114, "toe_out": 15.5, "bounce": 0.72, "bounce_hz": 1.95,
               "turn_tau": 0.098, "stride": 1.04, "kick_high": False, "chamber": 0.92},
    # Demolition Ax: menacing heavy-metal brawler - broad ominous prowl & clubbing forward weight
    "ax": {"stance_w": 0.264, "walk_w": 0.112, "toe_out": 15.0, "bounce": 0.78, "bounce_hz": 1.95,
           "turn_tau": 0.078, "stride": 1.03, "kick_high": False, "chamber": 0.93},
    # Demolition Smash: relentless bruising powerhouse - crisp heavy steps & bruising clubbing cadence
    "smash": {"stance_w": 0.258, "walk_w": 0.108, "toe_out": 14.5, "bounce": 0.92, "bounce_hz": 2.15,
              "turn_tau": 0.072, "stride": 1.01, "kick_high": False, "chamber": 0.95},
    # Brutus "The Barber" Beefcake: flamboyant strutting powerhouse - swagger bounce & brisk crowd-pleasing turns
    "brutus": {"stance_w": 0.248, "walk_w": 0.102, "toe_out": 13.5, "bounce": 1.05, "bounce_hz": 2.2,
               "turn_tau": 0.068, "stride": 0.98, "kick_high": False, "chamber": 0.98},
    # "Ravishing" Rick Rude: chiseled swagger heel - athletic coiled stance, crisp pivots & arrogant hip rhythm
    "rude": {"stance_w": 0.242, "walk_w": 0.098, "toe_out": 13.0, "bounce": 1.10, "bounce_hz": 2.25,
             "turn_tau": 0.062, "stride": 0.99, "kick_high": True, "chamber": 1.04},
    # The Mountie: pompous law-and-order heel - upright brisk marching strut & sharp jabbing pivots
    # Razor Ramon: slow cocky swagger, wide loose stance
    "razor": {"stance_w": 0.250, "walk_w": 0.104, "toe_out": 15.0, "bounce": 0.80, "bounce_hz": 1.75,
              "turn_tau": 0.070, "stride": 1.00, "kick_high": False, "chamber": 1.00},
    # Dan Roman: planted, squared-up brawler
    "danroman": {"stance_w": 0.246, "walk_w": 0.100, "toe_out": 13.0, "bounce": 0.85, "bounce_hz": 1.90,
                 "turn_tau": 0.066, "stride": 0.98, "kick_high": False, "chamber": 1.00},
    "mountie": {"stance_w": 0.236, "walk_w": 0.096, "toe_out": 12.0, "bounce": 0.95, "bounce_hz": 2.15,
                "turn_tau": 0.064, "stride": 0.97, "kick_high": False, "chamber": 1.00},
}


def weight_class(legend) -> str:
    """Return 'cruiser', 'heavy', or 'super_heavy' for a legend or CAW id (cached)."""
    k = str(legend or "").strip().lower()
    if k in _WEIGHT_CLASS_CACHE:
        return _WEIGHT_CLASS_CACHE[k]
    if k in _SUPER_HEAVY_IDS:
        wc = "super_heavy"
    elif k in _CRUISER_IDS:
        wc = "cruiser"
    else:
        wc = "heavy"
        try:
            import roster as _roster
            w = _roster.by_id(k) if hasattr(_roster, "by_id") else None
            if w is not None:
                lbs = float(getattr(w, "weight_lbs", getattr(w, "weight", 250)) or 250)
                if lbs >= 315.0:
                    wc = "super_heavy"
                elif lbs <= 235.0:
                    wc = "cruiser"
        except Exception:
            pass
    _WEIGHT_CLASS_CACHE[k] = wc
    return wc


def get(legend, key: str):
    k = str(legend or "")
    st = STYLES.get(k, {})
    if key in st:
        return st[key]
    wc_prof = WEIGHT_CLASS_PROFILES.get(weight_class(k), {})
    if key in wc_prof:
        return wc_prof[key]
    return DEFAULT[key]
