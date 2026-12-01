"""Deterministic High-Res 16-Frame Per-Legend Signature Finisher Synthesizer (`assets/<id>_finisher16.png`).

Generates a bespoke 4x4 (16-frame) signature finisher sheet (`fin_00..fin_15`) tailored
directly to EACH of the 24 Legends' actual finisher family:
  - Superkick (HBK: Sweet Chin Music)
  - Scissor Kick (Booker T: Scissor Kick)
  - Stunner (Stone Cold: Stone Cold Stunner)
  - Cutter (DDP: Diamond Cutter)
  - Snake DDT (Jake Roberts: Snake DDT)
  - Reverse DDT (Sting: Scorpion Death Drop)
  - Rude Awakening (Rick Rude: Rude Awakening)
  - Rock Bottom (The Rock: Rock Bottom)
  - Crucifix Bomb (Scott Hall: Outsider's Edge)
  - Powerbomb (Kevin Nash: Jackknife Powerbomb, Sycho Sid: Sycho Powerbomb)
  - Gorilla Press (Ultimate Warrior: Gorilla Press)
  - Fireman's Carry (John Cena: Attitude Adjustment)
  - Atomic Leg Drop (Hulk Hogan: Atomic Leg Drop)
  - Macho Elbow Drop (Macho Man: Macho Elbow Drop)
  - Splash / Banzai Drop (Earthquake: Earthquake Splash, Yokozuna: Banzai Drop)
  - Perfect-Plex (Mr. Perfect: Perfect-Plex)
  - Submissions: Sharpshooter (Bret & Owen), Figure-Four (Flair), Torture Rack (Luger),
                 Sleeper Hold (Piper), Million Dollar Dream (DiBiase)

Layout (all 16 frames cleanly grounded or centered per pose):
  Row 0 (fin_00..03): Signature setup / crowd cue / windup
  Row 1 (fin_04..07): Lift / leap / transition / lock-in
  Row 2 (fin_08..11): Climax peak / impact crash / 4-beat submission torque loop
  Row 3 (fin_12..15): Follow-through, post-finisher victory taunt & KO victim accents

Usage:
  python src/finisher16_synth.py --pilot
  python src/finisher16_synth.py --all
"""

from __future__ import annotations

import argparse
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
ASSETS = os.path.join(ROOT, "assets")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

from aerial_ground16_synth import (
    _make_dive_apex,
    _make_dive_drop,
    _make_dive_launch,
    _make_dropkick,
    _make_elbow_dive,
    _make_elbow_impact,
    _make_elbow_jump,
)
from grapple16_synth import (
    CHROMA_GREEN,
    _clean_specks,
    _compose_clinch_knee,
    _compose_mat_bounce,
    _compose_piledriver_sit,
    _compose_suplex_bridge,
    _extract_highres_3x5_cells,
    _rigid_pivot_pose,
    _scale_to_h,
    _scale_xy,
    _trim,
)
from roster import ROSTER, ROSTER_BY_ID

CELL_W = 340
CELL_H = 290
SHEET_W = CELL_W * 4  # 1360 <= 1600 -> exact 1:1 scale!
SHEET_H = CELL_H * 4  # 1160
PILOT_IDS = ("hbk", "austin", "hogan", "bret", "hall", "macho")


def _rot(surf: pygame.Surface, deg: float, sc: float = 1.0) -> pygame.Surface:
    return _clean_specks(_trim(pygame.transform.rotozoom(surf, deg, sc).convert_alpha()))


def _pack_finisher_4x4(frames_16: list[pygame.Surface], out_path: str) -> str:
    sheet = pygame.Surface((SHEET_W, SHEET_H), pygame.SRCALPHA)
    sheet.fill((*CHROMA_GREEN, 255))
    pad = 14
    max_cw = CELL_W - pad * 2
    max_ch = CELL_H - pad * 2
    for idx in range(16):
        spr = frames_16[idx]
        sw, sh = spr.get_size()
        if sw > max_cw or sh > max_ch:
            fit = min(max_cw / float(max(1, sw)), max_ch / float(max(1, sh)))
            spr = _scale_xy(spr, fit, fit)
            sw, sh = spr.get_size()
        ridx, cidx = divmod(idx, 4)
        cx, cy = cidx * CELL_W, ridx * CELL_H
        px = cx + (CELL_W - sw) // 2
        # Horizontal / airborne poses center vertically; grounded poses sit cleanly on baseline!
        if sw > sh * 1.15:
            py = cy + (CELL_H - sh) // 2
        else:
            py = cy + CELL_H - pad - sh
        sheet.blit(spr, (px, py))

    rgb_out = pygame.Surface((SHEET_W, SHEET_H))
    rgb_out.fill(CHROMA_GREEN)
    rgb_out.blit(sheet, (0, 0))
    pygame.image.save(rgb_out, out_path)
    return out_path


def synthesize_wrestler_finisher16(wid: str, assets_dir: str = ASSETS) -> str:
    """Generate customized 16-frame `assets/<wid>_finisher16.png` for this legend's exact finisher!"""
    entry = ROSTER_BY_ID[wid]
    fin_name = entry["finisher"]
    keep_green = bool(entry.get("preserve_bright_green", False))
    is_bret_r2c4 = bool(wid in ("bret", "owen") and entry.get("grapple_r2c4"))
    b_raw = _extract_highres_3x5_cells(os.path.join(assets_dir, entry["sheet"]), preserve_bright_green=keep_green)
    b0, b1, b2 = b_raw[0], b_raw[1], b_raw[2]

    idle_h = b0[0].get_height()
    idle_b = _scale_to_h(b0[0], idle_h)
    w3_b = _scale_to_h(b0[3], idle_h)
    r1_b = _scale_to_h(b0[4], idle_h)
    r2_b = _scale_to_h(b1[0], idle_h)
    pw_b = _scale_to_h(b1[1], idle_h)
    pe_b = _scale_to_h(b1[2], idle_h)
    ke_b = _scale_to_h(b1[3], idle_h)
    g_b = _scale_to_h(b2[4] if is_bret_r2c4 else b1[4], idle_h)
    l_b = _scale_to_h(b2[0], idle_h)
    h_b = _scale_to_h(b2[1], idle_h)
    fall_raw = b2[2]
    down_raw = b2[3]

    # Shared building blocks tailored from this exact wrestler's own sprites
    sit_pose = _compose_piledriver_sit(g_b, down_raw, idle_h)
    knee_pose = _compose_clinch_knee(pw_b, b1[3], idle_h)
    bridge_pose = _compose_suplex_bridge(l_b)
    taunt_pose = _rigid_pivot_pose(l_b, torso_deg=7.0, lower_sy=1.00, upper_sy=1.04, leg_spread=0.16)
    ko_flip = _rot(fall_raw, 28.0, 0.94)
    ko_bounce = _compose_mat_bounce(down_raw)

    if fin_name == "SWEET CHIN MUSIC":
        # Tuning Up The Band stomps -> sprint -> sky-high spinning Superkick blast -> showstopper pose!
        frames = [
            _rigid_pivot_pose(knee_pose, torso_deg=6.0, lower_sy=1.00),
            _rigid_pivot_pose(w3_b, torso_deg=-14.0, lower_sy=0.88, leg_spread=0.18),
            _rigid_pivot_pose(knee_pose, torso_deg=10.0, lower_sy=1.00),
            _rigid_pivot_pose(w3_b, torso_deg=-18.0, lower_sy=0.86, leg_spread=0.22),
            _rigid_pivot_pose(r1_b, torso_deg=-10.0, lower_sy=0.96, leg_spread=0.16),
            _rigid_pivot_pose(r2_b, torso_deg=-13.0, lower_sy=0.95, leg_spread=0.18),
            _rigid_pivot_pose(knee_pose, torso_deg=12.0, lower_sy=0.98),
            _rot(_scale_xy(ke_b, 1.02, 1.00), 10.0),
            _rot(_scale_xy(ke_b, 1.08, 1.00), 18.0),
            _rot(_scale_xy(ke_b, 1.14, 1.00), 26.0),  # Peak chin-shattering Superkick!
            _rot(_scale_xy(ke_b, 1.10, 1.00), 20.0),
            _rot(_scale_xy(ke_b, 1.02, 1.00), 8.0),
            _rigid_pivot_pose(idle_b, torso_deg=6.0, lower_sy=0.96, leg_spread=0.14),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name == "SCISSOR KICK":
        # Booker T charging leap -> split-leg airborne Scissor Kick chop -> landing crouch -> 5-time salute!
        frames = [
            _rigid_pivot_pose(idle_b, torso_deg=-8.0, lower_sy=0.92, leg_spread=0.14),
            _rigid_pivot_pose(r1_b, torso_deg=-10.0, lower_sy=0.95, leg_spread=0.16),
            _rigid_pivot_pose(r2_b, torso_deg=-12.0, lower_sy=0.94, leg_spread=0.18),
            _rigid_pivot_pose(g_b, torso_deg=-16.0, lower_sy=0.80, leg_spread=0.22),
            _rigid_pivot_pose(r2_b, torso_deg=-14.0, lower_sy=0.92, leg_spread=0.20),
            _make_dive_launch(l_b),
            _rot(_scale_xy(ke_b, 1.04, 1.00), 18.0),
            _rot(_scale_xy(ke_b, 1.08, 1.00), -6.0),
            _rot(_scale_xy(ke_b, 1.12, 1.00), -18.0),  # Peak airborne downward axe-kick chop!
            _rot(_scale_xy(ke_b, 1.10, 1.00), -28.0),
            _rigid_pivot_pose(w3_b, torso_deg=-20.0, lower_sy=0.80, leg_spread=0.24),
            _rigid_pivot_pose(g_b, torso_deg=-22.0, lower_sy=0.76, leg_spread=0.24),
            _rigid_pivot_pose(idle_b, torso_deg=4.0, lower_sy=0.96, leg_spread=0.12),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("STONE COLD STUNNER", "X-FACTOR"):
        # Gut kick -> facelock turn -> airborne leap -> explosive sit-out jawbreaker -> rattlesnake salute!
        frames = [
            _rot(_scale_xy(ke_b, 1.04, 1.00), -4.0),  # Classic Austin gut kick!
            _rot(_scale_xy(ke_b, 1.08, 1.00), 4.0),
            _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.94, leg_spread=0.16, arm_extend=0.12),
            _rigid_pivot_pose(g_b, torso_deg=-16.0, lower_sy=0.88, leg_spread=0.20, arm_extend=-0.06),
            _rigid_pivot_pose(g_b, torso_deg=6.0, lower_sy=0.92, leg_spread=0.18),
            _rigid_pivot_pose(g_b, torso_deg=14.0, lower_sy=0.88, leg_spread=0.22),
            _rot(sit_pose, 10.0, 1.00),
            _rot(sit_pose, 4.0, 1.02),
            _rot(sit_pose, -4.0, 1.04),  # Airborne Stunner drop!
            _scale_xy(sit_pose, 1.06, 0.94),
            _scale_xy(sit_pose, 1.10, 0.88),  # Hard sit-out jawbreaker crash!
            _rot(sit_pose, 14.0, 0.98),
            _clean_specks(_trim(_scale_xy(down_raw, 0.98, 1.02))),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("DIAMOND CUTTER", "SNAKE DDT", "SCORPION DEATH DROP", "RUDE AWAKENING", "SHAKE RATTLE & ROLL", "THE STROKE", "THE WRITE-OFF", "SHATTERED DREAMS", "PEDIGREE"):
        # High-velocity horizontal / arching neck-snap & DDT spike family!
        back_tilt = 1 if fin_name in ("SNAKE DDT", "SCORPION DEATH DROP") else -1
        frames = [
            _rigid_pivot_pose(g_b, torso_deg=-12.0, lower_sy=0.94, leg_spread=0.16),
            _rigid_pivot_pose(l_b, torso_deg=4.0, lower_sy=0.96, leg_spread=0.14),  # Signature diamond/cobra/swivel cue!
            _rigid_pivot_pose(l_b, torso_deg=-8.0, lower_sy=0.94, leg_spread=0.18),
            _rigid_pivot_pose(g_b, torso_deg=-18.0, lower_sy=0.84, leg_spread=0.22),
            _rigid_pivot_pose(g_b, torso_deg=14.0, lower_sy=0.86, leg_spread=0.22),
            _rigid_pivot_pose(g_b, torso_deg=20.0, lower_sy=0.82, leg_spread=0.24),
            _rot(g_b, 32.0 * back_tilt if back_tilt > 0 else 28.0),
            _rot(l_b, 44.0),
            _rot(l_b, 62.0),  # Horizontal airborne Cutter / DDT / Neckbreaker flight!
            _rot(l_b, 78.0),
            _rot(l_b, 90.0),  # Flat horizontal mat spike impact!
            _clean_specks(_trim(_scale_xy(down_raw, 1.04, 0.92))),
            _clean_specks(_trim(down_raw)),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("ROCK BOTTOM", "BOSS MAN SLAM", "ANVIL FLATTENER", "CHOKESLAM"):
        # Arm-under-chest scoop -> explosive high side-slam lift -> sky apex hang -> devastating mat plant!
        frames = [
            _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.94, leg_spread=0.16),
            _rigid_pivot_pose(g_b, torso_deg=-18.0, lower_sy=0.84, leg_spread=0.22, arm_extend=0.10),
            _rigid_pivot_pose(g_b, torso_deg=-24.0, lower_sy=0.76, leg_spread=0.26, arm_extend=0.12),
            _rigid_pivot_pose(l_b, torso_deg=-6.0, lower_sy=0.90, leg_spread=0.18),
            _rigid_pivot_pose(l_b, torso_deg=-2.0, lower_sy=0.96, upper_sy=1.02, leg_spread=0.16),
            _rigid_pivot_pose(l_b, torso_deg=6.0, lower_sy=1.00, upper_sy=1.05, leg_spread=0.16),
            _rigid_pivot_pose(l_b, torso_deg=10.0, lower_sy=1.02, upper_sy=1.06, leg_spread=0.18),
            _rot(l_b, -12.0, 1.02),  # High airborne Rock Bottom hang!
            _rot(l_b, -24.0, 1.00),
            _rigid_pivot_pose(pe_b, torso_deg=-22.0, lower_sy=0.82, leg_spread=0.24, arm_extend=0.14),
            _rigid_pivot_pose(g_b, torso_deg=-28.0, lower_sy=0.72, leg_spread=0.28, arm_extend=0.14),  # Driving mat plant!
            _rigid_pivot_pose(g_b, torso_deg=-16.0, lower_sy=0.84, leg_spread=0.20),
            _rigid_pivot_pose(idle_b, torso_deg=4.0, lower_sy=0.98, leg_spread=0.12),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("OUTSIDER'S EDGE", "RAZOR'S EDGE", "JACKKNIFE POWERBOMB", "SYCHO POWERBOMB", "GORILLA PRESS", "ATTITUDE ADJUSTMENT", "F5", "GO TO SLEEP", "RUNNING POWERSLAM", "VOODOO SHOULDERBREAKER"):
        # Overhead Powerbomb / Crucifix / Gorilla Press / AA powerhouse slam family!
        is_sit = (fin_name == "SYCHO POWERBOMB")
        frames = [
            _rigid_pivot_pose(g_b, torso_deg=-16.0, lower_sy=0.88, leg_spread=0.18),
            _rigid_pivot_pose(g_b, torso_deg=-24.0, lower_sy=0.76, leg_spread=0.24, arm_extend=0.10),
            _rigid_pivot_pose(knee_pose if is_sit else l_b, torso_deg=-6.0, lower_sy=0.94, leg_spread=0.16),
            _rigid_pivot_pose(g_b, torso_deg=-22.0, lower_sy=0.74, leg_spread=0.26),
            _rigid_pivot_pose(g_b, torso_deg=-14.0, lower_sy=0.84, leg_spread=0.22),
            _rigid_pivot_pose(l_b, torso_deg=-4.0, lower_sy=0.94, leg_spread=0.16),
            _rigid_pivot_pose(l_b, torso_deg=2.0, lower_sy=1.00, upper_sy=1.03, leg_spread=0.14),
            _rigid_pivot_pose(l_b, torso_deg=6.0, lower_sy=1.02, upper_sy=1.06, width_sx=1.04, leg_spread=0.18),  # Towering hoist!
            _rigid_pivot_pose(l_b, torso_deg=10.0, lower_sy=1.04, upper_sy=1.08, width_sx=1.06, leg_spread=0.20),  # Sky-high apex!
            _rigid_pivot_pose(l_b, torso_deg=-8.0, lower_sy=0.98, upper_sy=1.04, leg_spread=0.20),  # Forward launch!
            _scale_xy(sit_pose, 1.06, 0.94) if is_sit else _rigid_pivot_pose(pe_b, torso_deg=-22.0, lower_sy=0.82, leg_spread=0.26, arm_extend=0.16),
            sit_pose if is_sit else _rigid_pivot_pose(g_b, torso_deg=-24.0, lower_sy=0.78, leg_spread=0.24),
            sit_pose if is_sit else _rigid_pivot_pose(idle_b, torso_deg=4.0, lower_sy=0.98),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("ATOMIC LEG DROP", "HOLLYWOOD LEG DROP"):
        # Hulk Hogan rope dash -> sky-high horizontal atomic leg swing -> seated leg-drop crash -> Hulkamania!
        leg_swing = _make_dropkick(ke_b)
        frames = [
            taunt_pose,
            _rigid_pivot_pose(r1_b, torso_deg=-8.0, lower_sy=0.96, leg_spread=0.14),
            _rigid_pivot_pose(r2_b, torso_deg=-12.0, lower_sy=0.94, leg_spread=0.18),
            _rigid_pivot_pose(r1_b, torso_deg=-14.0, lower_sy=0.92, leg_spread=0.20),
            _rigid_pivot_pose(l_b, torso_deg=-10.0, lower_sy=0.82, leg_spread=0.16),
            _rot(ke_b, 14.0),
            _rot(ke_b, 28.0),
            leg_swing,  # Sky-high Atomic Leg Swing!
            _rot(ke_b, 42.0, 1.02),
            _rot(sit_pose, 16.0, 1.02),
            _scale_xy(sit_pose, 1.10, 0.88),  # Seated Atomic Leg Drop mat impact!
            _scale_xy(sit_pose, 1.04, 0.94),
            _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.90),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name == "MACHO ELBOW DROP":
        # Macho Man skyward finger point -> soaring launch -> iconic horizontal Elbow Drop -> Ooooh Yeah!
        e_jmp = _make_elbow_jump(l_b)
        e_div = _make_elbow_dive(pw_b, fall_raw)
        e_imp = _make_elbow_impact(pw_b)
        frames = [
            _rigid_pivot_pose(l_b, torso_deg=4.0, lower_sy=0.98, upper_sy=1.04),
            taunt_pose,
            _rigid_pivot_pose(g_b, torso_deg=-18.0, lower_sy=0.76, leg_spread=0.20),
            e_jmp,
            _make_dive_launch(l_b),
            _rot(e_div, 18.0),
            _make_dive_apex(l_b),
            e_div,  # Iconic Macho Elbow horizontal soar!
            _rot(e_div, -10.0, 1.02),
            _make_dive_drop(l_b),
            e_imp,  # Hard elbow crash!
            _scale_xy(e_imp, 1.04, 0.90),
            sit_pose,
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("EARTHQUAKE SPLASH", "BANZAI DROP", "WHOOPIE CUSHION", "GIANT ELBOW DROP"):
        # Super-heavyweight seismic stomps / corner poise -> towering seated drop -> mat crater!
        frames = [
            _rigid_pivot_pose(knee_pose, torso_deg=6.0, lower_sy=0.98),
            _rigid_pivot_pose(w3_b, torso_deg=-14.0, lower_sy=0.86, leg_spread=0.22),
            _rigid_pivot_pose(knee_pose, torso_deg=10.0, lower_sy=0.98),
            _rigid_pivot_pose(w3_b, torso_deg=-18.0, lower_sy=0.84, leg_spread=0.24),
            _rigid_pivot_pose(g_b, torso_deg=-22.0, lower_sy=0.76, leg_spread=0.24),
            _rigid_pivot_pose(r1_b, torso_deg=-10.0, lower_sy=0.94, leg_spread=0.16),
            _make_dive_launch(l_b),
            _rot(sit_pose, 10.0, 1.04),  # Towering airborne sit-down hover!
            _rot(sit_pose, -6.0, 1.06),
            _scale_xy(sit_pose, 1.06, 1.00),
            _scale_xy(sit_pose, 1.14, 0.86),  # Earth-shattering mat crush!
            _scale_xy(sit_pose, 1.08, 0.92),
            _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.88),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    elif fin_name == "ISABEL'S EDGE":
        # Striker Super Combo: High Peek-a-Boo Guard -> Bob-Weave -> Body Blow Lunge -> Jab -> Heavy Cross -> SKY-HIGH KNOCKOUT UPPERCUT!
        from sprite_loader import _key_out_chroma_green_global

        guard_b = idle_b
        body_b = _rigid_pivot_pose(pe_b, torso_deg=-18.0, lower_sy=0.80, leg_spread=0.22, arm_extend=0.12)
        ex_path = os.path.join(assets_dir, f"{os.path.splitext(entry['sheet'])[0].replace('_firepro', '')}_boxer_extras.png")
        if os.path.exists(ex_path):
            ex_raw = pygame.image.load(ex_path)
            ex_k, ex_w, ex_h = _key_out_chroma_green_global(ex_raw, strip_grid=False, preserve_bright_green=keep_green)
            half_w = ex_w // 2
            c0 = _clean_specks(_trim(ex_k.subsurface(pygame.Rect(4, 4, half_w - 8, ex_h - 8)).copy()))
            c1 = _clean_specks(_trim(ex_k.subsurface(pygame.Rect(half_w + 4, 4, ex_w - half_w - 8, ex_h - 8)).copy()))
            if c0.get_height() > 24:
                guard_b = _scale_to_h(c0, idle_h)
            if c1.get_height() > 24:
                body_b = _scale_to_h(c1, int(round(idle_h * 0.80)))

        frames = [
            _rigid_pivot_pose(guard_b, torso_deg=4.0, lower_sy=0.98, leg_spread=0.06),       # fin_00: Tight High Guard
            _rigid_pivot_pose(r1_b, torso_deg=-8.0, lower_sy=0.90, leg_spread=0.14),         # fin_01: Bob & Weave Slip
            _rigid_pivot_pose(body_b, torso_deg=-4.0, lower_sy=0.98),                        # fin_02: Body Blow Lunge!
            _rigid_pivot_pose(body_b, torso_deg=-11.0, lower_sy=0.93),                       # fin_03: Deep Rib Rip!
            _rigid_pivot_pose(pw_b, torso_deg=-6.0, lower_sy=0.98, arm_extend=0.10),         # fin_04: Snapping Left Jab!
            _rigid_pivot_pose(pe_b, torso_deg=-12.0, lower_sy=0.95, arm_extend=0.16),        # fin_05: Heavy Right Cross!
            _rigid_pivot_pose(r1_b, torso_deg=-14.0, lower_sy=0.84, leg_spread=0.18),        # fin_06: Deep Coil Crouch!
            _rigid_pivot_pose(ke_b, torso_deg=-8.0, lower_sy=0.90, leg_spread=0.14),         # fin_07: Rising Uppercut Launch!
            _rot(_scale_xy(ke_b, 1.04, 1.03), -4.0),                                         # fin_08: Chin-Lift Drive!
            _rot(_scale_xy(ke_b, 1.10, 1.08), -12.0),                                        # fin_09: ISABEL'S EDGE PEAK UPPERCUT!!
            _rot(_scale_xy(ke_b, 1.06, 1.04), -6.0),                                         # fin_10: Skyward Follow-Through!
            _rigid_pivot_pose(guard_b, torso_deg=6.0, lower_sy=0.98, leg_spread=0.10),       # fin_11: Boxer Reset Stance!
            _rigid_pivot_pose(idle_b, torso_deg=5.0, lower_sy=0.98, leg_spread=0.12),        # fin_12: Confident Stance
            taunt_pose,                                                                       # fin_13: Arms-Up Victory Shout!
            ko_flip,
            ko_bounce,
        ]
    elif fin_name in ("PERFECT-PLEX", "JACKHAMMER"):
        # Fisherman cradle -> high vertical suplex -> crisp arched bridging pin hold!
        frames = [
            _rigid_pivot_pose(g_b, torso_deg=-14.0, lower_sy=0.92, leg_spread=0.18),
            _rigid_pivot_pose(g_b, torso_deg=-22.0, lower_sy=0.80, leg_spread=0.22),
            _rigid_pivot_pose(g_b, torso_deg=-26.0, lower_sy=0.74, leg_spread=0.24),
            _rigid_pivot_pose(l_b, torso_deg=-4.0, lower_sy=0.90, leg_spread=0.16),
            _rigid_pivot_pose(l_b, torso_deg=4.0, lower_sy=0.96, leg_spread=0.16),
            _rigid_pivot_pose(l_b, torso_deg=12.0, lower_sy=0.98, upper_sy=1.04, leg_spread=0.18),
            _rigid_pivot_pose(l_b, torso_deg=18.0, lower_sy=1.00, upper_sy=1.05, leg_spread=0.18),
            _rot(l_b, 26.0),
            _rot(l_b, 38.0),
            bridge_pose,  # High-arch Perfect-Plex bridge!
            _rot(bridge_pose, 18.0),  # Locked-leg bridging pin hold!
            _rot(bridge_pose, 26.0),
            _clean_specks(_trim(down_raw)),
            taunt_pose,
            ko_flip,
            ko_bounce,
        ]
    else:
        # 5 SIGNATURE SUBMISSIONS (Sharpshooter, Figure-Four, Torture Rack, Sleeper Hold, Million Dollar Dream!)
        if fin_name == "TORTURE RACK":
            frames = [
                _rigid_pivot_pose(g_b, torso_deg=-22.0, lower_sy=0.78, leg_spread=0.22),
                _rigid_pivot_pose(g_b, torso_deg=-16.0, lower_sy=0.84, leg_spread=0.20),
                _rigid_pivot_pose(l_b, torso_deg=-6.0, lower_sy=0.90, leg_spread=0.18),
                _rigid_pivot_pose(l_b, torso_deg=0.0, lower_sy=0.96, leg_spread=0.16),
                _rigid_pivot_pose(l_b, torso_deg=4.0, lower_sy=0.98, upper_sy=1.02, leg_spread=0.18),
                _rigid_pivot_pose(l_b, torso_deg=6.0, lower_sy=1.00, upper_sy=1.04, leg_spread=0.18),
                _rigid_pivot_pose(l_b, torso_deg=8.0, lower_sy=1.02, upper_sy=1.06, leg_spread=0.20),
                _rigid_pivot_pose(l_b, torso_deg=2.0, lower_sy=0.96, upper_sy=1.04, width_sx=1.04, leg_spread=0.20),
                # 4-beat Torture Rack overhead shoulder bounce loop (fin_08..11)
                _rigid_pivot_pose(l_b, torso_deg=0.0, lower_sy=0.94, width_sx=1.06, leg_spread=0.22),
                _rigid_pivot_pose(l_b, torso_deg=8.0, lower_sy=1.02, upper_sy=1.06, width_sx=1.04, leg_spread=0.18),
                _rigid_pivot_pose(l_b, torso_deg=12.0, lower_sy=1.04, upper_sy=1.08, width_sx=1.06, leg_spread=0.20),
                _rigid_pivot_pose(l_b, torso_deg=-4.0, lower_sy=0.92, width_sx=1.06, leg_spread=0.24),
                _rigid_pivot_pose(idle_b, torso_deg=4.0),
                taunt_pose,
                ko_flip,
                ko_bounce,
            ]
        elif fin_name in ("FIGURE-FOUR", "ANKLE LOCK"):
            frames = [
                _rigid_pivot_pose(g_b, torso_deg=-24.0, lower_sy=0.78, leg_spread=0.22),
                _rigid_pivot_pose(g_b, torso_deg=-18.0, lower_sy=0.82, leg_spread=0.24),
                _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.86, leg_spread=0.22),
                _rot(sit_pose, -6.0),
                _rot(sit_pose, 0.0),
                _rot(sit_pose, 6.0),
                _rot(sit_pose, 10.0),
                _rot(sit_pose, 14.0),
                # 4-beat seated Figure-Four Leglock wrench & bridge loop (fin_08..11)
                _rot(sit_pose, 8.0),
                _rot(sit_pose, 18.0, 1.02),
                _rot(sit_pose, 26.0, 1.04),
                _rot(sit_pose, 4.0),
                _rigid_pivot_pose(idle_b, torso_deg=6.0),
                taunt_pose,
                ko_flip,
                ko_bounce,
            ]
        elif fin_name in ("SLEEPER HOLD", "MILLION DOLLAR DREAM", "COBRA CLUTCH", "MANDIBLE CLAW", "CONVICT CHOKEHOLD"):
            frames = [
                _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.94, leg_spread=0.16, arm_extend=0.12),
                _rigid_pivot_pose(g_b, torso_deg=-6.0, lower_sy=0.92, leg_spread=0.18, arm_extend=0.06),
                _rigid_pivot_pose(g_b, torso_deg=2.0, lower_sy=0.92, leg_spread=0.20),
                _rigid_pivot_pose(g_b, torso_deg=8.0, lower_sy=0.90, leg_spread=0.20),
                _rigid_pivot_pose(g_b, torso_deg=10.0, lower_sy=0.88, leg_spread=0.22),
                _rigid_pivot_pose(g_b, torso_deg=14.0, lower_sy=0.86, leg_spread=0.24),
                _rigid_pivot_pose(g_b, torso_deg=16.0, lower_sy=0.85, leg_spread=0.24),
                _rigid_pivot_pose(g_b, torso_deg=12.0, lower_sy=0.88, leg_spread=0.22),
                # 4-beat Sleeper / Cobra Clutch lean-back torque loop (fin_08..11)
                _rigid_pivot_pose(g_b, torso_deg=10.0, lower_sy=0.90, leg_spread=0.20),
                _rigid_pivot_pose(g_b, torso_deg=20.0, lower_sy=0.86, leg_spread=0.24, arm_extend=-0.06),
                _rigid_pivot_pose(g_b, torso_deg=26.0, lower_sy=0.84, leg_spread=0.26, arm_extend=-0.08),
                _rigid_pivot_pose(g_b, torso_deg=6.0, lower_sy=0.92, leg_spread=0.18),
                _rigid_pivot_pose(idle_b, torso_deg=4.0),
                taunt_pose,
                ko_flip,
                ko_bounce,
            ]
        else:
            # SHARPSHOOTER (Bret Hart & Owen Hart: step-through -> leg-cross -> dramatic flip -> sit-back torque!)
            frames = [
                _rigid_pivot_pose(g_b, torso_deg=-24.0, lower_sy=0.80, leg_spread=0.20, arm_extend=0.12),
                _rigid_pivot_pose(g_b, torso_deg=-20.0, lower_sy=0.84, leg_spread=0.22, arm_extend=0.08),
                _rigid_pivot_pose(g_b, torso_deg=-10.0, lower_sy=0.88, leg_spread=0.22),
                _rigid_pivot_pose(g_b, torso_deg=0.0, lower_sy=0.90, leg_spread=0.22),
                _rigid_pivot_pose(g_b, torso_deg=8.0, lower_sy=0.88, leg_spread=0.24),
                _rigid_pivot_pose(g_b, torso_deg=14.0, lower_sy=0.84, leg_spread=0.24),
                _rigid_pivot_pose(g_b, torso_deg=18.0, lower_sy=0.80, leg_spread=0.26),
                _rigid_pivot_pose(g_b, torso_deg=20.0, lower_sy=0.78, leg_spread=0.26),
                # 4-beat Sharpshooter deep sit-back torque arch loop (fin_08..11)
                _rigid_pivot_pose(g_b, torso_deg=14.0, lower_sy=0.82, leg_spread=0.24),
                _rigid_pivot_pose(g_b, torso_deg=22.0, lower_sy=0.76, leg_spread=0.26, arm_extend=-0.06),
                _rigid_pivot_pose(g_b, torso_deg=28.0, lower_sy=0.72, leg_spread=0.28, arm_extend=-0.08),
                _rigid_pivot_pose(g_b, torso_deg=10.0, lower_sy=0.86, leg_spread=0.22),
                _rigid_pivot_pose(idle_b, torso_deg=4.0),
                taunt_pose,
                ko_flip,
                ko_bounce,
            ]

    return _pack_finisher_4x4(frames, os.path.join(assets_dir, f"{wid}_finisher16.png"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Synthesize 16-Frame Signature Finisher sheets.")
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()

    pygame.init()
    pygame.display.set_mode((1, 1))
    targets = [e["id"] for e in ROSTER] if args.all else (list(args.ids) if args.ids else list(PILOT_IDS))
    for wid in targets:
        f = synthesize_wrestler_finisher16(wid, ASSETS)
        print(f"  [OK] {wid:10s} ({ROSTER_BY_ID[wid]['finisher']:20s}) -> {os.path.basename(f)}")
    print(f"Synthesized finisher16 for {len(targets)} legends cleanly!")


if __name__ == "__main__":
    main()
