"""3D paired-move library: turns the sim's per-tick move frames into 3D body poses with contact.

The match simulation already authors every paired move tick by tick (move_engine.MoveFrameState):
each frame names an attacker pose and a victim pose (455 distinct names across 75 moves), their
heights, forward offsets and the grip that joins them. This module turns those frames into 3D:

  1. Classification - every pose name maps to a body class by its wording (e.g. "vic_splex_inv_1"
     -> inverted, "tomb_scoop" -> lift, "vic_cut_faceplant" -> landed face down). `classify()`
     never guesses silently: names that only match the generic fallback are reported by
     `coverage()` and the gate requires none.
  2. Orientation - airborne victims rotate through the move by family: suplex family goes over the
     attacker's head (0 -> 180 -> 270 deg), slams land on the back (0 -> -90), bulldog / cutter /
     stunner family lands face first (0 -> +90). Progress is the move's time to its impact tick.
  3. Contact - the attacker's hands are placed on the victim's actual body by IK for the frame's
     grip (collar, waist, facelock, wrist, cradle, shoulder, overhead), so bodies connect at any
     size matchup.
"""
from __future__ import annotations

import math
import re

from render3d import poses as P

# ---------------------------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------------------------
VIC_RULES = (
    ("vic_down_face", r"prone"),
    ("vic_horizontal", r"crucifix|arms_open"),
    ("vic_arc", r"pre_imp|release_diag|spin|rot_up|tilt|turn_|curl|toeoff|tip_away|diag_up"),
    ("vic_upright", r"exposed|react|stagger|cslam_kick|corner_stun"),
    ("vic_inverted", r"inv|invert|vert|tomb_(inverted|flip|drop)|piledr"),
    ("vic_down_face", r"faceplant|skid|slump|cut_faceplant|bdog_faceplant|crumple"),
    ("vic_down", r"impact|mat_bounce|flatten|crush|squash|collapse|groan|pinned|cover|mat_slap|spike|"
                 r"rebound|tailbone|frog|flattened|swslam_impact"),
    ("vic_perch", r"splex_perch|splex_lock_top|splex_dazed_top"),
    ("vic_horizontal", r"overhead|flat|horiz|cradled|drape|press|pslam_perched|tuck|hart_held|samoan"),
    ("vic_arc", r"arc|flip|whip|launch|air|shoot|apex|desc|fall|soar|lift|hoist|roll|snap|hiptoss|drop|"
                r"neck_snap|chin_snap|lean|dazed"),
    ("vic_lifted", r"hoisted|dangling|hugged|caught|trapped|mounted|perched|load"),
    ("vic_seated", r"seat|sit"),
    ("vic_kneel", r"kneel"),
    ("vic_bent", r"facelock|gut|fold|bend|drag|hooked|yank|blinded|grope|exhaust|brace|clutch"),
    ("vic_upright", r"choked|hit|flinch|jolt|limp|held|c10|lariat|erake|dt_|scm|xbody|thesz|"
                    r"vic_csplash|grapple|idle|dizzy|down|getup"),
)
ATK_RULES = (
    ("atk_lift", r"^fin_\d+$|fireman_load|step_set"),
    ("atk_taunt", r"smirk|ref_peek|dust_hands"),
    ("atk_strike", r"extend|_strike|contact|_cock|hb_"),
    ("atk_kneel", r"rib_clutch"),
    ("atk_sit", r"descend|follow|arc_\d"),
    ("atk_grip", r"ddt_lean|withdraw|leg_trip"),
    ("atk_air", r"frog_bounce"),
    ("atk_strike_kick", r"kick|stomp|knee_spike|knee_cock|knee"),
    ("atk_strike", r"punch|chop|swipe|rake|fist|thrust|smash|club|elbow|headbutt|slap"),
    ("atk_run", r"run|charge|backpedal|dash|rebound"),
    ("atk_air", r"leap|soar|launch|jump|burst|dive|fly|air"),
    ("atk_climb", r"climb|hop_off"),
    ("atk_taunt", r"taunt|flex|laugh|glare|pump|plead|celebr|pose|stand|crucifix_flex|point"),
    ("atk_bridge", r"bridge|arch"),
    ("atk_cover", r"cover|mount|posture|pin_cross|pin"),
    ("atk_kneel", r"kneel|crouch|squat|impact_low|kneel_sep|kip"),
    ("atk_sit", r"sit|seat|land|fall|drop|lie|roll|sitout|impact|recoil|recovery|kipup"),
    ("atk_lift", r"hoist|lift|press|carry|overhead|apex|hold_tall|hold|perch|rise|spin|pivot|turn|"
                 r"whip|hurl|toss|throw|release|drive|slam|step_up|swing|invert|scoop|tuck|strain|"
                 r"settle|cradle|flip|coil"),
    ("atk_grip", r"grab|lock|clinch|hook|cinch|clasp|catch|prep|ready|grip|pull|yank|wrench|choke|duck|"
                 r"waist|facelock|collar|tie|grapple|hug|sync|wind|shove|lunge|reach|brace|drag|"
                 r"sweep|cross|trap"),
    ("atk_stance", r"idle|getup|down|hit|dizzy|gut|fall|corner|walk|stance"),
)
FALLBACK = {"vic": "vic_upright_fallback", "atk": "atk_stance_fallback"}

_CACHE: dict[tuple[str, str], str] = {}


def classify(name: str, role: str) -> str:
    key = (name, role)
    if key in _CACHE:
        return _CACHE[key]
    rules = VIC_RULES if role == "vic" else ATK_RULES
    out = FALLBACK[role]
    for cls, pat in rules:
        if re.search(pat, name or ""):
            out = cls
            break
    _CACHE[key] = out
    return out


def coverage(inventory: dict) -> dict:
    """{'moves': n, 'poses': n, 'fallback': [(role, name)], 'by_class': {...}} for a move inventory
    from tools/move_inventory.py."""
    seen, fb, by = set(), [], {}
    for rec in inventory.values():
        for f in rec.get("frames", []):
            for role in ("atk", "vic"):
                n = f[f"{role}_pose"]
                if (role, n) in seen:
                    continue
                seen.add((role, n))
                c = classify(n, role)
                by[c] = by.get(c, 0) + 1
                if c.endswith("_fallback"):
                    fb.append((role, n))
    return {"moves": sum(1 for r in inventory.values() if r.get("frames")), "poses": len(seen),
            "fallback": sorted(fb), "by_class": by}


# ---------------------------------------------------------------------------------------------
# Move families (orientation through the air)
# ---------------------------------------------------------------------------------------------
OVER_MOVES = re.compile(r"SUPLEX|BELLY|GERMAN|BACK DROP|SNAPMARE|ARM DRAG|HIP TOSS|EXPLODER|SUPERPLEX|T-BONE")
FACEFIRST_MOVES = re.compile(r"BULLDOG|STUNNER|CUTTER|DDT|FACEBUSTER|F5|DIAMOND|ROCK BOTTOM|HAIR-PULL")


def move_family(move_name: str) -> str:
    n = (move_name or "").upper()
    if FACEFIRST_MOVES.search(n):
        return "facefirst"
    if OVER_MOVES.search(n):
        return "over"
    return "slam"


def arc_tilt(move_name: str, progress: float) -> float:
    """Victim pitch (deg) along an airborne arc: + tips forward (head toward the attacker side)."""
    s = max(0.0, min(1.0, progress))
    s = s * s * (3.0 - 2.0 * s)
    fam = move_family(move_name)
    if fam == "over":
        return 270.0 * s
    if fam == "facefirst":
        return 90.0 * s
    return -90.0 * s


def landed_face_down(move_name: str) -> bool:
    return move_family(move_name) == "facefirst"


# ---------------------------------------------------------------------------------------------
# Pose builders
# ---------------------------------------------------------------------------------------------
def _limp_straight():
    return P.pose(lean=0, legs=((6, 10), (-4, 14)), arms=((20, 28, 24), (14, 22, 30)), stance_w=4.0,
                  head_pitch=-4.0, ground=False)


def victim_pose(cls: str, move_name: str, progress: float, t: float):
    if cls == "vic_inverted":
        return P.tilt(_limp_straight(), 180.0)
    if cls == "vic_down_face":
        return P.down_face_down()
    if cls == "vic_down":
        return P.down_face_down() if landed_face_down(move_name) else P.down_face_up(t * 0.3)
    if cls == "vic_horizontal":
        return P.tilt(_limp_straight(), -90.0)
    if cls == "vic_perch":
        return P.getup(0.33)
    if cls == "vic_arc":
        return P.tilt(_limp_straight(), arc_tilt(move_name, progress))
    if cls == "vic_lifted":
        return P.pose(lean=-6, legs=((18, 40), (8, 30)), arms=((40, 30, 50), (40, 30, 50)), stance_w=3.0,
                      head_pitch=10.0, ground=False)
    if cls == "vic_seated":
        return P.getup(0.33)
    if cls == "vic_kneel":
        return P.getup(0.62)
    if cls == "vic_bent":
        return P.pose(lean=72, legs=((24, 30), (10, 22)), arms=((14, 16, 30), (20, 14, 26)), stance_w=7.0,
                      head_pitch=20.0)
    return P.hit_recoil(0.6)            # upright held / fallback


def attacker_pose(cls: str, t: float, victim_high: bool):
    if cls == "atk_strike_kick":
        return P.kick(0.5)
    if cls == "atk_strike":
        return P.punch(0.45 + 0.1 * math.sin(t * 9.0))
    if cls == "atk_run":
        return P.run((t * 1.6) % 1.0)
    if cls == "atk_air":
        return P.pose(lean=-10, legs=((70, 100), (60, 110)), arms=((120, 30, 30), (120, 30, 30)), stance_w=5.0,
                      ground=False)
    if cls == "atk_climb":
        return P.pose(lean=10, legs=((60, 80), (10, 20)), arms=((150, 10, 30), (120, 14, 40)), stance_w=3.0)
    if cls == "atk_taunt":
        return P.pose(lean=-4, legs=((4, 8), (-4, 6)), arms=((165, 30, 20), (160, 34, 24)), stance_w=7,
                      head_pitch=-14)
    if cls == "atk_bridge":
        return P.tilt(P.pose(lean=-60, legs=((-30, 90), (-30, 90)), arms=((180, 20, 20), (180, 20, 20)),
                             stance_w=8.0, ground=False), -40.0)
    if cls == "atk_cover":
        # WRC18.3: Clean lateral chest press resting on knees above the pinned opponent (no leg/torso overlap)
        j = P.tilt(P.pose(lean=14, legs=((68, 108), (54, 96)), arms=((62, 16, 46), (56, 22, 42)),
                          stance_w=10.0, head_pitch=16.0, ground=False), 62.0)
        return {k: (v[0], v[1], v[2] + 9.5) for k, v in j.items()}
    if cls == "atk_kneel":
        return P.getup(0.62)
    if cls == "atk_sit":
        return P.getup(0.33)
    if cls == "atk_lift":
        if victim_high:
            return P.pose(lean=-4, legs=((18, 26), (-6, 14)), arms=((170, 18, 16), (165, 22, 20)), stance_w=9.0,
                          head_pitch=-12.0)
        return P.pose(lean=8, legs=((26, 36), (-4, 20)), arms=((70, 16, 70), (70, 16, 70)), stance_w=10.0)
    if cls == "atk_grip":
        return P.tie_up(1.0)
    return P.stance(t * 0.3)


# ---------------------------------------------------------------------------------------------
# Contact IK (hands on the victim's body)
# ---------------------------------------------------------------------------------------------
GRIP_POINTS = {
    "collar": ("neck", "chest"),
    "facelock": ("head", "neck"),
    "waist": ("pelvis", "belly"),
    "wrist": ("haL", "haR"),
    "cradle": ("chest", "knL"),
    "shoulder": ("pelvis", "chest"),
    "overhead": ("chest", "knR"),
}
LIFT_GRIP = "waist"


def world_joints(joints: dict, x: float, y: float, z: float, facing: float, scale: float = 1.0) -> dict:
    """Figure-space joints -> world inches, matching renderer.model_matrix (figure faces +y)."""
    a = facing - math.pi / 2.0
    c, s = math.cos(a), math.sin(a)
    out = {}
    for k, (jx, jy, jz) in joints.items():
        jx, jy, jz = jx * scale, jy * scale, jz * scale
        out[k] = (x + jx * c - jy * s, y + jx * s + jy * c, z + jz)
    return out


def to_figure(p, x: float, y: float, z: float, facing: float, scale: float = 1.0):
    a = facing - math.pi / 2.0
    c, s = math.cos(a), math.sin(a)
    dx, dy, dz = p[0] - x, p[1] - y, p[2] - z
    return ((dx * c + dy * s) / scale, (-dx * s + dy * c) / scale, dz / scale)


# RC3 surface grips: (joint, (right, front, up) offset in the victim's own body frame, side rule)
#   side rule "around": front/back sign picked AWAY from the attacker (hands reach round the body)
#             "near":   picked TOWARD the attacker (supporting / holding the near side)
#             "fixed":  offset as written
SURFACE_GRIPS = {
    "collar":   (("neck", (-3.2, -3.6, 1.0), "around"), ("elL", (0.0, 0.0, 0.0), "fixed")),
    "facelock": (("head", (0.0, -5.0, -0.6), "around"), ("neck", (4.6, 2.6, -0.4), "near")),
    "waist":    (("pelvis", (-9.0, -1.5, 3.5), "around"), ("pelvis", (9.0, -1.5, 3.5), "around")),
    "cradle":   (("chest", (0.0, -8.8, 0.0), "near"), ("knL", (0.0, -3.4, 2.0), "near")),
    "shoulder": (("pelvis", (0.0, -8.6, 2.0), "near"), ("chest", (0.0, 9.0, 0.0), "around")),
    "overhead": (("chest", (0.0, 9.0, 0.0), "near"), ("knR", (0.0, 3.4, 2.0), "near")),
    "wrist":    (("haL", (0.0, 0.0, 0.0), "fixed"), ("haR", (0.0, 0.0, 0.0), "fixed")),
}


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _unit(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / n, v[1] / n, v[2] / n)


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def surface_grip_points(grip: str, vic_world: dict, atk_center) -> tuple | None:
    """World-space (left hand, right hand) targets on the victim's body surface for `grip`."""
    spec = SURFACE_GRIPS.get(grip)
    if spec is None:
        return None
    up = _unit(_sub(vic_world["neck"], vic_world["pelvis"]))
    right = _sub(vic_world["shR"], vic_world["shL"])
    d = sum(right[i] * up[i] for i in range(3))
    right = _unit(tuple(right[i] - up[i] * d for i in range(3)))
    fwd = _cross(up, right)
    out = []
    for joint, (ox, oy, oz), rule in spec:
        base = vic_world[joint]
        if rule != "fixed":
            to_atk = _sub(atk_center, base)
            toward = sum(to_atk[i] * fwd[i] for i in range(3)) > 0.0
            want_front = toward if rule == "near" else not toward
            oy = abs(oy) if want_front else -abs(oy)
        out.append(tuple(base[i] + right[i] * ox + fwd[i] * oy + up[i] * oz for i in range(3)))
    return tuple(out)


def apply_grip(atk_joints: dict, atk_xf: tuple, vic_world: dict, grip: str) -> dict:
    """Place the attacker's hands on the victim's grip points (IK targets in the attacker's frame).
    atk_xf = (x, y, z, facing, scale) of the attacker actor in world inches."""
    pts = GRIP_POINTS.get(grip)
    if not pts:
        return atk_joints
    j = dict(atk_joints)
    x, y, z, f, sc = atk_xf
    aw = world_joints({"chest": atk_joints["chest"]}, x, y, z, f, sc)["chest"]
    surf = surface_grip_points(grip, vic_world, aw) if all(k in vic_world for k in ("neck", "pelvis", "shL", "shR")) else None
    # Lean in: when a grip is beyond arm's reach, the upper body bends toward it (up to 6 in).
    tgts = []
    for idx, (side, key, sgn) in enumerate((("L", pts[0], -1.0), ("R", pts[1], 1.0))):
        if key in vic_world:
            tgts.append((side, to_figure(surf[idx] if surf is not None else vic_world[key], x, y, z, f, sc)))
    over = [(t, math.dist(j["sh" + sd], t) - 23.0) for sd, t in tgts]
    over = [(t, e) for t, e in over if e > 0.0 and t[2] < j["chest"][2] - 2.0]   # reaching down / out only
    if over:
        e = min(6.0, max(o for _, o in over))
        cx = sum(t[0] for t, _ in over) / len(over) - j["chest"][0]
        cy = sum(t[1] for t, _ in over) / len(over) - j["chest"][1]
        cz = sum(t[2] for t, _ in over) / len(over) - j["chest"][2]
        n = math.sqrt(cx * cx + cy * cy + cz * cz) or 1.0
        for name, share in (("chest", 0.8), ("neck", 0.9), ("head", 0.9), ("shL", 1.0), ("shR", 1.0),
                            ("elL", 1.0), ("elR", 1.0), ("belly", 0.4)):
            q = j[name]
            j[name] = (q[0] + cx / n * e * share, q[1] + cy / n * e * share, q[2] + cz / n * e * share)
    for idx, (side, key, sgn) in enumerate((("L", pts[0], -1.0), ("R", pts[1], 1.0))):
        if key not in vic_world:
            continue
        tgt_w = surf[idx] if surf is not None else vic_world[key]
        tgt = to_figure(tgt_w, x, y, z, f, sc)
        sh = j["sh" + side]
        # keep targets reachable: clamp to ~0.97 arm length from the shoulder
        reach = 23.5
        d = math.dist(sh, tgt)
        if d > reach:
            k = reach / d
            tgt = (sh[0] + (tgt[0] - sh[0]) * k, sh[1] + (tgt[1] - sh[1]) * k, sh[2] + (tgt[2] - sh[2]) * k)
        j["ha" + side] = tgt
        j["el" + side] = ((sh[0] + tgt[0]) / 2 + sgn * 4.5, (sh[1] + tgt[1]) / 2 - 1.5, (sh[2] + tgt[2]) / 2 - 4.0)
    return j


# ---------------------------------------------------------------------------------------------
# Holds, covers, pull-ups and ground drops (non-throw paired states)
# ---------------------------------------------------------------------------------------------
HOLD_GRIPS = {
    # move -> (victim pose kind, attacker pose kind, attacker offset along victim facing (in), grip pts)
    "BOSTON CRAB": ("prone", "crab", -44.0, ("anL", "anR")),
    "CAMEL CLUTCH": ("prone", "camel", -6.0, ("head", "head")),
    "ABDOMINAL STRETCH": ("stretch", "stretch", -10.0, ("chest", "hipL")),
    "FIGURE-FOUR": ("fig4", "fig4", -40.0, ("knL", "knR")),
    "FIGURE FOUR": ("fig4", "fig4", -40.0, ("knL", "knR")),
    "SHARPSHOOTER": ("sharp", "sharp", -30.0, ("anL", "anR")),
}
FINISHER_HOLD = ("prone", "crab", -44.0, ("knL", "knR"))


def hold_poses(move_name: str, t: float):
    """(victim joints, attacker joints, grip points, attacker offset) for a submission hold."""
    vk, ak, off, pts = HOLD_GRIPS.get((move_name or "").upper(), FINISHER_HOLD)
    wobble = math.sin(t * 6.0) * 2.0
    if vk == "fig4":
        # face up, legs up and crossed in the attacker's grapevine; arms flailing / slapping the mat
        vj = P.tilt(P.pose(lean=0, legs=((34, 20), (30, 26)), arms=((60 + 30 * math.sin(t * 3.0), 50, 30),
                                                                  (100, 40, 20)),
                           stance_w=2.0, head_pitch=-20.0 + 10.0 * math.sin(t * 4.0), ground=False), -90.0)
        aj = P.tilt(P.pose(lean=-10, legs=((70, 60), (80, 30)), arms=((40, 60, 30), (40, 60, 30)), stance_w=4.0,
                           head_pitch=-10.0 + wobble * 3.0, ground=False), -78.0)
        return vj, aj, pts, off
    if vk == "sharp":
        # WRC18.3: face down, legs crossed & folded back; attacker sits back gripping BOTH crossed ankles cleanly
        vj = P.tilt(P.pose(lean=-14, legs=((-50, 80), (-60, 70)), arms=((150, 40, 30), (150, 40, 30)),
                           stance_w=1.0, head_pitch=-34.0 + 6.0 * math.sin(t * 3.0), ground=False), 90.0)
        aj = P.pose(lean=-22 + wobble, legs=((42, 74), (32, 66)), arms=((44, -8, 66), (44, -8, 66)), stance_w=11.0,
                    head_pitch=-14.0)
        return vj, aj, pts, off
    if vk == "prone" and ak == "crab":
        # legs folded up behind the back, ankles held at the attacker's waist
        vj = P.tilt(P.pose(lean=-10, legs=((-55, 75), (-55, 75)), arms=((150, 40, 30), (150, 40, 30)),
                           stance_w=6.0, head_pitch=-30.0, ground=False), 90.0)
    elif vk == "prone":
        vj = P.down_face_down()
    else:
        vj = P.pose(lean=40, legs=((14, 20), (-6, 14)), arms=((100, 40, 40), (30, 10, 20)), stance_w=8.0,
                    twist=25.0, head_pitch=10.0)
    if ak == "crab":
        aj = P.pose(lean=-14 + wobble, legs=((28, 50), (16, 40)), arms=((60, 10, 40), (60, 10, 40)), stance_w=9.0,
                    head_pitch=-10.0)
    elif ak == "camel":
        aj = P.getup(0.33)
    else:
        aj = P.pose(lean=12, legs=((18, 26), (-6, 18)), arms=((80, 20, 60), (60, 30, 70)), stance_w=10.0)
    return vj, aj, pts, off


def cover_poses():
    return P.down_face_up(), attacker_pose("atk_cover", 0.0, False), ("chest", "chest")


def drop_pose(state: str, z_in: float):
    """Attacker diving onto a downed opponent: elbow / knee / fist drops fall face-first, the leg
    drop sits out with one leg across."""
    if state == "leg_drop":
        j = P.pose(lean=-10, legs=((88, 0), (60, 40)), arms=((60, 40, 20), (60, 40, 20)), stance_w=4.0, ground=False)
        return P.tilt(j, -40.0 if z_in > 6.0 else -70.0)
    if state == "knee_drop":
        return P.getup(0.62) if z_in < 6.0 else P.pose(lean=10, legs=((80, 120), (30, 60)), arms=((60, 30, 40), (60, 30, 40)),
                                                        ground=False)
    j = P.pose(lean=0, legs=((10, 30), (-10, 40)), arms=((100, 20, 120, 0.8), (40, 40, 30)), stance_w=4.0, ground=False)
    return P.tilt(j, 70.0 if z_in > 6.0 else 85.0)


def pull_poses(progress: float):
    s = max(0.0, min(1.0, progress))
    vj = P.lerp_pose(P.down_face_up(), P.hit_recoil(0.6), s)
    aj = P.pose(lean=40 - 30 * s, legs=((30, 50), (6, 30)), arms=((60 - 20 * s, 10, 30), (40, 30, 60)), stance_w=9.0,
                head_pitch=10.0)
    return vj, aj, ("head", "neck")
