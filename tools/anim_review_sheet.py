"""WRC6 gate: an animation review sheet of every paired move.

Every grapple in render3d.grapple_library is stepped at 60 fps on live rigs, and these are measured
on the skinned models:

  pops      one-frame bone jumps (Hips, Head, hands, feet of both men) of 3 in or more that are 2.5
            times both neighbours' moves (the blend audit's rule); a bounce or impact frame is not
            exempt
  slides    an attacker boot on the mat (within 1 in) that moves more than 1.5 in in one frame
  floating  a gripping hand off the victim's skin by more than 3 cm, or a victim laid on the mat
            (outside a bounce) more than 3 cm off it (tools/contact_audit.py)

With --sheet, contact-sheet pages are rendered too: four frames per move (set-up, lift, impact,
sell) with the move's numbers, seven moves per page.

    python tools/anim_review_sheet.py [--pair hogan:vader] [--sheet DIR] [--json out.json]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

BONES = ("Hips", "Head", "LeftHand", "RightHand", "LeftFoot", "RightFoot")
POP_IN, POP_RATIO, POP_FLOOR = 3.0, 2.5, 0.4
SLIDE_IN = 1.5
ORIGIN = (0.0, 0.0, 44.0, 1.5707963)
FLOOR = 44.0


def _frames(gdef, fps: float = 60.0):
    n = max(8, int(round(gdef.duration_s * fps * gdef.end_p)))
    return [gdef.end_p * i / n for i in range(n + 1)]


def audit_move(gid: str, a: str, v: str) -> dict:
    from render3d import grapple_library as GL
    from render3d.live_rig import get_live_rig
    gdef = GL.get_grapple(gid)
    ar, vr = get_live_rig(a), get_live_rig(v)
    track = []
    slides = []
    prev_feet = None
    gs: dict = {}                       # the move's grip memory, as the game keeps it per interaction
    for p in _frames(gdef):
        r = GL.evaluate_grapple_pair(gdef, p, ar, vr, ORIGIN, FLOOR, t_clock=p * gdef.duration_s, grip_state=gs)
        pos = []
        for rig, skin, foot, face in ((ar, r["atk_skin"], r["atk_foot"], r["atk_facing"]),
                                      (vr, r["vic_skin"], r["vic_foot"], r["vic_facing"])):
            pos += [GL._bone_world_pos(rig, skin, foot, face, b) for b in BONES]
        pos = np.array(pos)
        track.append((p, pos))
        feet = pos[4:6]
        if prev_feet is not None:
            for k in range(2):
                if feet[k][2] - FLOOR < 4.5 and prev_feet[k][2] - FLOOR < 4.5:     # ankle bone ~3.5 in up
                    slides.append(float(np.linalg.norm(feet[k][:2] - prev_feet[k][:2])))
        prev_feet = feet
    pops = []
    for i in range(1, len(track) - 1):
        d0 = np.linalg.norm(track[i][1] - track[i - 1][1], axis=1)
        d1 = np.linalg.norm(track[i + 1][1] - track[i][1], axis=1)
        dm = np.linalg.norm(track[i - 1][1] - track[i - 2][1], axis=1) if i >= 2 else d0 * 0
        for b in range(len(d0)):
            nb = max(dm[b], d1[b], POP_FLOOR)
            if d0[b] >= POP_IN and d0[b] >= POP_RATIO * nb:
                who = "atk" if b < len(BONES) else "vic"
                pops.append({"p": round(track[i][0], 3), "bone": f"{who}:{BONES[b % len(BONES)]}", "jump_in": round(float(d0[b]), 2)})
    return {"gid": gid, "pair": f"{a}:{v}", "frames": len(track), "pops": pops,
            "slide_max_in": round(max(slides, default=0.0), 2),
            "slides": sum(s > SLIDE_IN for s in slides)}


def audit_all(pairs=(("hogan", "vader"), ("hbk", "hogan")), verbose: bool = True) -> dict:
    from render3d import grapple_library as GL
    import contact_audit as CA
    moves = []
    for gid in GL.GRAPPLE_LIBRARY:
        for a, v in pairs:
            moves.append(audit_move(gid, a, v))
    contact = CA.audit(pairs=tuple(pairs), verbose=False)
    floating = [r for r in contact["rows"] if r["err_cm"] > 3.0]
    res = {"moves": moves, "pops": sum(len(m["pops"]) for m in moves), "slides": sum(m["slides"] for m in moves),
           "floating": len(floating), "floating_rows": floating, "contact_n": contact["hand_n"] + contact["mat_n"]}
    if verbose:
        print(f"{len(GL.GRAPPLE_LIBRARY)} moves x {len(pairs)} pairs: {res['pops']} pops, {res['slides']} boot slides, "
              f"{res['floating']}/{res['contact_n']} floating contacts")
        for m in moves:
            if m["pops"] or m["slides"]:
                print(f"  {m['gid']:26s} {m['pair']:12s} pops {[(x['p'], x['bone'], x['jump_in']) for x in m['pops']][:4]} "
                      f"slides {m['slides']} (max {m['slide_max_in']} in)")
        for r in floating[:10]:
            print(f"  floating {r['err_cm']} cm {r['kind']} {r['gid']} {r['pair']} p={r['p']} {r['side']}")
    return res


def render_sheet(out_dir: Path, pair=("hogan", "vader"), stats: dict | None = None) -> list:
    """Contact-sheet pages: four frames per move, seven moves per page."""
    import pygame
    import moderngl
    from render3d import grapple_library as GL, sim_bridge as SB
    from render3d.camera import Camera
    from render3d.live_rig import get_live_rig
    from render3d.renderer import WrestlingRenderer
    pygame.init()
    out_dir.mkdir(parents=True, exist_ok=True)
    tile = (360, 240)
    ctx = moderngl.create_standalone_context(require=330)
    r = WrestlingRenderer(ctx, size=tile)
    r.set_ring_theme("wwf")
    font = pygame.font.SysFont("arial", 15, bold=True)
    ar, vr = get_live_rig(pair[0]), get_live_rig(pair[1])
    gids = list(GL.GRAPPLE_LIBRARY)
    per = 7
    pages = []
    for pg in range(0, len(gids), per):
        sheet = pygame.Surface((tile[0] * 4 + 220, tile[1] * per))
        sheet.fill((20, 20, 24))
        for row, gid in enumerate(gids[pg:pg + per]):
            gdef = GL.get_grapple(gid)
            keys = [0.12, 0.55, gdef.impact_p, min(gdef.end_p, gdef.impact_p + 0.2)]
            for col, p in enumerate(keys):
                res = GL.evaluate_grapple_pair(gdef, p, ar, vr, ORIGIN, FLOOR, t_clock=p * gdef.duration_s)
                live = [{"legend": pair[0], "skin": res["atk_skin"], "foot": res["atk_foot"], "facing": res["atk_facing"],
                         "fist": SB._grip_fists(res["atk_hands"], res.get("grip_w", 1.0))},
                        {"legend": pair[1], "skin": res["vic_skin"], "foot": res["vic_foot"], "facing": res["vic_facing"]}]
                cx = (res["atk_foot"][0] + res["vic_foot"][0]) / 2
                cy = (res["atk_foot"][1] + res["vic_foot"][1]) / 2
                cam = Camera(half_height=62.0)
                cam.target = (cx, cy, FLOOR + 40.0)
                cam.azimuth_deg = -35.0
                cam.elevation_deg = 18.0
                r.render(cam, [], live=live)
                img = pygame.transform.flip(pygame.image.frombytes(r.read_pixels(), tile, "RGB"), False, True)
                sheet.blit(img, (col * tile[0], row * tile[1]))
                sheet.blit(font.render(f"p={p:.2f}", True, (255, 255, 120)), (col * tile[0] + 6, row * tile[1] + 4))
            m = next((x for x in (stats or {}).get("moves", []) if x["gid"] == gid and x["pair"] == f"{pair[0]}:{pair[1]}"), None)
            lines = [gid, gdef.display_name[:22]]
            if m:
                lines += [f"pops {len(m['pops'])}", f"slides {m['slides']}", f"max step {m['slide_max_in']} in"]
            fl = [x for x in (stats or {}).get("floating_rows", []) if x["gid"] == gid]
            if stats:
                lines.append(f"floating {len(fl)}")
            for k, ln in enumerate(lines):
                sheet.blit(font.render(ln, True, (230, 230, 230)), (tile[0] * 4 + 10, row * tile[1] + 10 + 20 * k))
        path = out_dir / f"review_{pg // per + 1:02d}.png"
        pygame.image.save(sheet, str(path))
        pages.append(path)
    return pages


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default="")
    ap.add_argument("--pair", default="hogan:vader")
    ap.add_argument("--json", default="")
    a = ap.parse_args()
    res = audit_all()
    if a.sheet:
        for pth in render_sheet(Path(a.sheet), tuple(a.pair.split(":")), res):
            print("sheet", pth)
    if a.json:
        Path(a.json).write_text(json.dumps({k: v for k, v in res.items() if k != "floating_rows"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
