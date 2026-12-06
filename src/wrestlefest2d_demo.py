"""Empire Sports Pro Wrestling — Full WrestleFest 2D HD Demo (Hogan vs. Vader).

End-to-end playable WrestleFest 2D experience powered by the real `MatchSimulation`
engine (`src/main.py`, `ring.py`, `arena_atmosphere.py`, `referee.py`, `match_manager.py`,
`hud_renderer.py`, `sfx.py`), upgraded with HD 2D sprites baked directly from the
live 3D Hogan, Vader, and Referee models!

Flow:
  1. WrestleFest Arcade Match Setup (Pick Hogan or Vader, Ring Theme, Match Mode, Difficulty)
  2. Live WrestleFest Match (Full Ring, Animated Crowd, Flashbulbs, HD Referee, Commentary, HUD)
  3. Pause Menu (Resume / Move List / Rematch / Setup) & Post-Match Victory + Rematch

Run:
    python src/wrestlefest2d_demo.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import pygame

from main import (
    MatchSimulation,
    FIXED_DT,
    WINDOW_W,
    WINDOW_H,
    draw_hud,
)
RENDER_W, RENDER_H = 640, 360
from movesets import pause_movelist_rows
from ratings import get_ratings
from sfx import SoundBank
from wrestlefest2d_arena import NativeHDArena
from wrestlefest2d_hd import disable_pixel_paired_anims, draw_hd_actors, enforce_hd_ring_bounds, load_hd_sheet

RING_THEMES = (
    "CLASSIC WWF",
    "WCW NITRO",
    "NWO SOULED OUT",
    "ECW ARENA",
    "TNA IMPACT",
    "AEW DYNAMITE",
)
MATCH_MODES = ("SINGLES", "STEEL CAGE", "NO DQ", "LAST MAN STANDING")
DIFFICULTIES = ("EASY", "NORMAL", "HARD", "LEGEND")


def _draw_setup_screen(
    screen: pygame.Surface,
    font_sm,
    font_md,
    font_lg,
    font_xl,
    p1_idx: int,
    ring_idx: int,
    mode_idx: int,
    diff_idx: int,
    focus: int,
    t: float,
    hogan_preview: pygame.Surface | None,
    vader_preview: pygame.Surface | None,
) -> dict[str, pygame.Rect]:
    """Crisp WrestleFest arcade pre-match screen with full Mouse + Keyboard + Controller support."""
    hits: dict[str, pygame.Rect] = {}
    screen.fill((10, 14, 28))

    # Subtle diagonal stadium beams
    for bx in (180, 520, 760, 1100):
        pygame.draw.polygon(screen, (18, 26, 52), [(bx, 0), (bx + 90, 0), (bx - 120, WINDOW_H), (bx - 210, WINDOW_H)])

    # Top WrestleFest banner
    hdr = pygame.Rect(0, 0, WINDOW_W, 92)
    pygame.draw.rect(screen, (14, 22, 46), hdr)
    pygame.draw.line(screen, (238, 194, 58), (0, 92), (WINDOW_W, 92), 3)
    title = font_xl.render("EMPIRE SPORTS PRO WRESTLING  •  2D HD WRESTLEFEST", True, (255, 224, 86))
    sub = font_sm.render("BAKED FROM LIVE 3D LEGENDS  •  FULL RING, CROWD, REFEREE, COMMENTARY & GAMEPLAY", True, (182, 200, 232))
    screen.blit(title, title.get_rect(midtop=(WINDOW_W // 2, 16)))
    screen.blit(sub, sub.get_rect(midtop=(WINDOW_W // 2, 62)))

    # Left & Right Wrestler Showcase Cards
    fighters = (
        ("hogan", "HULK HOGAN", hogan_preview, (235, 194, 48)),
        ("vader", "BIG VAN VADER", vader_preview, (226, 62, 62)),
    )
    for idx, (lid, name, prev, accent) in enumerate(fighters):
        is_p1 = (idx == p1_idx)
        cx = 235 if idx == 0 else WINDOW_W - 235
        card = pygame.Rect(cx - 175, 126, 350, 390)
        hits[f"pick_{idx}"] = card
        pygame.draw.rect(screen, (18, 26, 50), card, border_radius=12)
        pygame.draw.rect(screen, (255, 224, 86) if is_p1 else (56, 72, 116), card, 3 if is_p1 else 2, border_radius=12)
        badge_txt = "PLAYER 1" if is_p1 else "CPU OPPONENT"
        badge_col = (46, 138, 245) if is_p1 else (196, 52, 58)
        b_rect = pygame.Rect(card.centerx - 82, card.top + 14, 164, 28)
        pygame.draw.rect(screen, badge_col, b_rect, border_radius=14)
        bt = font_sm.render(badge_txt, True, (255, 255, 255))
        screen.blit(bt, bt.get_rect(center=b_rect.center))

        if prev is not None:
            pw, ph = prev.get_size()
            sc = min(220.0 / max(1.0, ph), 1.15)
            big = pygame.transform.smoothscale(prev, (int(pw * sc), int(ph * sc)))
            screen.blit(big, big.get_rect(midbottom=(card.centerx, card.bottom - 72)))

        nm = font_lg.render(name, True, accent if is_p1 else (232, 238, 250))
        screen.blit(nm, nm.get_rect(midtop=(card.centerx, card.bottom - 62)))
        rat = get_ratings(lid)
        r_txt = font_sm.render(f"OVR {rat.ovr}  |  PWR {rat.pwr}  TEC {rat.tec}  TOU {rat.tou}", True, (186, 198, 224))
        screen.blit(r_txt, r_txt.get_rect(midtop=(card.centerx, card.bottom - 26)))

    # Center Match Configuration Panel
    mid = pygame.Rect(WINDOW_W // 2 - 210, 126, 420, 390)
    pygame.draw.rect(screen, (16, 22, 42), mid, border_radius=12)
    pygame.draw.rect(screen, (72, 92, 146), mid, 2, border_radius=12)
    m_hdr = font_md.render("MATCH SETTINGS", True, (255, 224, 86))
    screen.blit(m_hdr, m_hdr.get_rect(midtop=(mid.centerx, mid.top + 16)))

    rows = [
        ("PLAY AS", "HULK HOGAN" if p1_idx == 0 else "BIG VAN VADER", "row_p1"),
        ("RING THEME", RING_THEMES[ring_idx], "row_ring"),
        ("MATCH MODE", MATCH_MODES[mode_idx], "row_mode"),
        ("AI DIFFICULTY", DIFFICULTIES[diff_idx], "row_diff"),
    ]
    for i, (lbl, val, key) in enumerate(rows):
        rr = pygame.Rect(mid.left + 20, mid.top + 62 + i * 62, mid.w - 40, 48)
        hits[key] = rr
        sel = (focus == i)
        pygame.draw.rect(screen, (32, 48, 92) if sel else (22, 30, 56), rr, border_radius=8)
        pygame.draw.rect(screen, (255, 224, 86) if sel else (54, 70, 112), rr, 2, border_radius=8)
        lt = font_sm.render(lbl, True, (176, 192, 222))
        vt = font_md.render(f"<  {val}  >" if sel else val, True, (255, 224, 86) if sel else (242, 246, 255))
        screen.blit(lt, (rr.left + 14, rr.top + 6))
        screen.blit(vt, (rr.left + 14, rr.top + 22))

    # Big Start Match Button
    go_r = pygame.Rect(mid.left + 26, mid.bottom - 72, mid.w - 52, 54)
    hits["start"] = go_r
    sel_go = (focus == 4)
    pygame.draw.rect(screen, (42, 152, 78) if sel_go else (32, 118, 62), go_r, border_radius=10)
    pygame.draw.rect(screen, (255, 224, 86) if sel_go else (112, 226, 146), go_r, 3 if sel_go else 2, border_radius=10)
    gt = font_lg.render("RING THE BELL!  >", True, (255, 255, 255))
    screen.blit(gt, gt.get_rect(center=go_r.center))

    # Bottom controls strip
    bar = pygame.Rect(0, WINDOW_H - 40, WINDOW_W, 40)
    pygame.draw.rect(screen, (10, 14, 24), bar)
    hint = font_sm.render(
        "CLICK ANY OPTION OR USE ARROWS + ENTER   |   IN-MATCH: WASD/Arrows Move, Z/J Punch, X/K Kick, C/L Grapple/Pin, V/I Run/Whip, Space Finisher, ESC Pause",
        True, (186, 198, 222),
    )
    screen.blit(hint, hint.get_rect(center=bar.center))
    return hits


def _draw_pause_overlay(screen, font_sm, font_md, font_lg, cursor: int, show_moves: bool, p1_id: str) -> dict[str, pygame.Rect]:
    hits: dict[str, pygame.Rect] = {}
    veil = pygame.Surface((WINDOW_W, WINDOW_H), pygame.SRCALPHA)
    veil.fill((6, 10, 22, 175))
    screen.blit(veil, (0, 0))

    if show_moves:
        arch_lbl, mrows = pause_movelist_rows(p1_id)
        box = pygame.Rect(WINDOW_W // 2 - 470, WINDOW_H // 2 - 210, 940, 420)
        pygame.draw.rect(screen, (14, 20, 40), box, border_radius=12)
        pygame.draw.rect(screen, (255, 224, 86), box, 2, border_radius=12)
        hdr = font_md.render(f"{p1_id.upper()}  •  {arch_lbl}  •  MOVE LIST", True, (255, 224, 86))
        screen.blit(hdr, hdr.get_rect(midtop=(box.centerx, box.top + 16)))
        cols = (("INPUT", 24), ("NEUTRAL", 155), ("TOWARD", 350), ("AWAY", 545), ("SIDE", 740))
        for clbl, cx in cols:
            screen.blit(font_sm.render(clbl, True, (156, 174, 210)), (box.left + cx, box.top + 54))
        for ri, row in enumerate(mrows):
            ry = box.top + 82 + ri * 46
            if ri % 2 == 0:
                pygame.draw.rect(screen, (22, 30, 56), (box.left + 16, ry - 4, box.w - 32, 38), border_radius=6)
            for ci, val in enumerate(row):
                col = (255, 224, 86) if ci == 0 else (240, 244, 255)
                screen.blit(font_sm.render(str(val)[:21], True, col), (box.left + cols[ci][1], ry + 6))
        bk = pygame.Rect(box.centerx - 100, box.bottom - 48, 200, 34)
        hits["moves_back"] = bk
        pygame.draw.rect(screen, (52, 74, 128), bk, border_radius=8)
        screen.blit(font_sm.render("< BACK TO PAUSE", True, (255, 255, 255)), font_sm.render("< BACK TO PAUSE", True, (255, 255, 255)).get_rect(center=bk.center))
        return hits

    opts = (("RESUME MATCH", "resume"), ("MOVE LIST", "moves"), ("REMATCH", "rematch"), ("MATCH SETUP", "setup"), ("QUIT", "quit"))
    box = pygame.Rect(WINDOW_W // 2 - 220, WINDOW_H // 2 - 175, 440, 350)
    pygame.draw.rect(screen, (14, 20, 40), box, border_radius=12)
    pygame.draw.rect(screen, (255, 224, 86), box, 2, border_radius=12)
    pt = font_lg.render("PAUSED", True, (255, 224, 86))
    screen.blit(pt, pt.get_rect(midtop=(box.centerx, box.top + 18)))
    for i, (lbl, act) in enumerate(opts):
        rr = pygame.Rect(box.left + 26, box.top + 74 + i * 50, box.w - 52, 40)
        hits[f"p_{act}"] = rr
        sel = (i == cursor)
        pygame.draw.rect(screen, (36, 56, 108) if sel else (22, 30, 56), rr, border_radius=8)
        pygame.draw.rect(screen, (255, 224, 86) if sel else (56, 72, 112), rr, 2, border_radius=8)
        lt = font_md.render(lbl, True, (255, 255, 255) if sel else (196, 208, 232))
        screen.blit(lt, lt.get_rect(center=rr.center))
    return hits


def _build_mini_heads(sim: MatchSimulation) -> dict[str, pygame.Surface]:
    heads: dict[str, pygame.Surface] = {}
    for w in sim.wrestlers:
        sheet = load_hd_sheet(w.roster_id)
        if sheet is not None:
            s = sheet["idle"]["R"][0][0]
            # Crop head/upper torso for crisp broadcast nameplate portrait
            crop_h = max(16, int(s.get_height() * 0.42))
            sub = s.subsurface((0, 0, s.get_width(), crop_h)).copy()
            heads[w.roster_id] = pygame.transform.smoothscale(sub, (38, 38))
    return heads


def _render_hd_wrestlefest_scene(
    screen: pygame.Surface,
    arena_hd: NativeHDArena,
    sim: MatchSimulation,
    callout_font,
    font_md,
    font_sm,
    font_xl,
    mini_heads: dict[str, pygame.Surface],
    dt: float = 0.016,
) -> None:
    """Render 100% NATIVE 1280x720 HD WrestleFest arena, crowd, ring, ropes & smooth HD fighters."""
    cam = sim.camera
    ox, oy = 0, 0
    if not sim.reduced_motion and not sim.clock.is_paused:
        if sim.hit_stop > 0.0:
            ox, oy = sim.rng_hub.fx.choice((-3, 3)), sim.rng_hub.fx.choice((-3, 3))
        elif sim.shake_timer > 0.0:
            ox = int(sim.rng_hub.fx.uniform(-sim.shake_mag * 1.6, sim.shake_mag * 1.6))
            oy = int(sim.rng_hub.fx.uniform(-sim.shake_mag * 1.6, sim.shake_mag * 1.6))

    # 1. Native 1280x720 HD Arena, Crowd, Flashbulbs, Spotlights, Mat, Apron, Back & Side Ropes
    arena_hd.draw_back(screen, sim, ox=ox, oy=oy, dt=dt)

    # 2. Native 1280x720 HD Hogan, Vader & Referee (phase-synced 8-12 frame smooth animations!)
    draw_hd_actors(screen, sim, ox=ox, oy=oy)

    # 3. Native 1280x720 HD Foreground Ropes, Front Posts & Optional Steel Cage
    arena_hd.draw_front(screen, sim, ox=ox, oy=oy)

    # 4. Native HD Shockwaves, Dust Puffs, Hit Sparks, Callouts, Match UI & Broadcast HUD
    if sim.effects_enabled:
        for wv in sim.waves:
            wx, wy = cam.world_to_screen(getattr(wv, "x", 640.0), getattr(wv, "y", 360.0))
            frac = max(0.0, min(1.0, getattr(wv, "age", 0.0) / max(0.05, getattr(wv, "dur", 0.35))))
            rad = max(8, int(round((14.0 + frac * 64.0) * cam.zoom)))
            pygame.draw.ellipse(screen, (235, 240, 255), (int(wx) - rad + ox, int(wy) - rad // 3 + oy, rad * 2, max(6, rad * 2 // 3)), 2)
        for ds in sim.dusts:
            dx_d, dy_d = cam.world_to_screen(getattr(ds, "x", 640.0), getattr(ds, "y", 360.0))
            frac = max(0.0, min(1.0, getattr(ds, "age", 0.0) / max(0.05, getattr(ds, "dur", 0.4))))
            rad = max(3, int(round((10.0 * (1.0 - frac * 0.6)) * cam.zoom)))
            pygame.draw.circle(screen, (215, 222, 234), (int(dx_d) + ox, int(dy_d) + oy), rad)
        for sp in sim.sparks:
            spx, spy = cam.world_to_screen(getattr(sp, "x", 640.0), getattr(sp, "y", 360.0))
            rad = max(6, int(round(20 * (1.0 - getattr(sp, "age", 0.0) / max(0.05, getattr(sp, "dur", 0.25))))))
            pygame.draw.circle(screen, (255, 240, 140), (int(spx) + ox, int(spy) + oy), rad, 3)
    for cl in sim.callouts:
        cl.draw(screen, callout_font, camera=cam)
    sim.match.draw_ui(screen, font_md, font_xl, multi_man=False, camera=cam)
    draw_hud(
        screen, sim.wrestlers, mini_heads, sim.match_elapsed, sim.match_mode,
        sim.gauntlet_streak, sim.match.ringout_count, font_md, font_sm,
        ring_theme=sim.ring_theme, hud_mode=sim.hud_mode, rules=sim.rules,
        falls_score=sim.match.falls_score,
    )


def run(screenshot_path: str | None = None) -> None:
    pygame.init()
    if screenshot_path:
        screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), pygame.HIDDEN)
    else:
        screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        pygame.display.set_caption("Empire Sports Pro Wrestling — 2D HD WrestleFest Demo (Hogan vs. Vader)")
    pygame.joystick.init()
    joys = [pygame.joystick.Joystick(i) for i in range(pygame.joystick.get_count())]

    font_sm = pygame.font.SysFont("segoeui", 14, bold=True)
    font_md = pygame.font.SysFont("segoeui", 20, bold=True)
    font_lg = pygame.font.SysFont("segoeui", 28, bold=True)
    font_xl = pygame.font.SysFont("segoeui", 32, bold=True)
    callout_font = pygame.font.SysFont("segoeui", 22, bold=True)

    arena_hd = NativeHDArena()
    sfx = SoundBank()
    if screenshot_path:
        sfx.sfx_volume = 0.0
    sim = MatchSimulation(str(ROOT / "assets"), root_dir=str(ROOT), seed=42)

    hogan_sh = load_hd_sheet("hogan")
    vader_sh = load_hd_sheet("vader")
    hogan_prev = hogan_sh["idle"]["R"][0][0] if hogan_sh else None
    vader_prev = vader_sh["idle"]["L"][0][0] if vader_sh else None

    p1_idx, ring_idx, mode_idx, diff_idx = 0, 0, 0, 1
    focus = 4
    screen_mode = "setup"
    paused = False
    pause_cursor = 0
    pause_moves = False
    mini_heads: dict[str, pygame.Surface] = {}

    def start_bout() -> None:
        nonlocal screen_mode, paused, pause_moves, mini_heads
        p1_id = "hogan" if p1_idx == 0 else "vader"
        p2_id = "vader" if p1_idx == 0 else "hogan"
        cfg = {
            "roster_ids": [p1_id, p2_id],
            "controls": ["P1", "CPU"],
            "match_mode": MATCH_MODES[mode_idx],
            "ring_theme": RING_THEMES[ring_idx],
            "ai_difficulty": DIFFICULTIES[diff_idx],
        }
        sim.start_match(cfg, sfx, play_start_bell=True)
        disable_pixel_paired_anims(sim)
        mini_heads = _build_mini_heads(sim)
        paused = False
        pause_moves = False
        screen_mode = "match"

    if screenshot_path:
        start_bout()
        # Step 45 ticks into live action so both wrestlers + referee + crowd are in dynamic positions
        for tk in range(1, 46):
            sim.step_fixed_tick(tk, (1.0, 0.0, False), (0.0, 0.0, False), sfx)
            enforce_hd_ring_bounds(sim)
        sim.push_edge("P1", "B", 1.0, 0.0)
        for tk in range(46, 56):
            sim.step_fixed_tick(tk, (0.0, 0.0, False), (0.0, 0.0, False), sfx)
            enforce_hd_ring_bounds(sim)
        _render_hd_wrestlefest_scene(
            screen, arena_hd, sim, callout_font, font_md, font_sm, font_xl, mini_heads,
        )
        pygame.image.save(screen, screenshot_path)
        print(f"[SAVED] Full WrestleFest 2D HD screenshot -> {screenshot_path}")
        pygame.quit()
        return

    clock = pygame.time.Clock()
    acc = 0.0
    t_now = 0.0
    setup_hits: dict[str, pygame.Rect] = {}
    pause_hits: dict[str, pygame.Rect] = {}
    running = True

    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        t_now += dt

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif screen_mode == "setup":
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    mx, my = ev.pos
                    if setup_hits.get("pick_0", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        p1_idx = 0
                    elif setup_hits.get("pick_1", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        p1_idx = 1
                    elif setup_hits.get("row_p1", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        p1_idx = 1 - p1_idx
                        focus = 0
                    elif setup_hits.get("row_ring", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        ring_idx = (ring_idx + 1) % len(RING_THEMES)
                        focus = 1
                    elif setup_hits.get("row_mode", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        mode_idx = (mode_idx + 1) % len(MATCH_MODES)
                        focus = 2
                    elif setup_hits.get("row_diff", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        diff_idx = (diff_idx + 1) % len(DIFFICULTIES)
                        focus = 3
                    elif setup_hits.get("start", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                        start_bout()
                elif ev.type == pygame.KEYDOWN:
                    if ev.key == pygame.K_ESCAPE:
                        running = False
                    elif ev.key in (pygame.K_UP, pygame.K_w):
                        focus = (focus - 1) % 5
                    elif ev.key in (pygame.K_DOWN, pygame.K_s):
                        focus = (focus + 1) % 5
                    elif ev.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                        step = 1 if ev.key in (pygame.K_RIGHT, pygame.K_d) else -1
                        if focus == 0:
                            p1_idx = (p1_idx + step) % 2
                        elif focus == 1:
                            ring_idx = (ring_idx + step) % len(RING_THEMES)
                        elif focus == 2:
                            mode_idx = (mode_idx + step) % len(MATCH_MODES)
                        elif focus == 3:
                            diff_idx = (diff_idx + step) % len(DIFFICULTIES)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                        start_bout()
                elif ev.type == pygame.JOYBUTTONDOWN:
                    if ev.button in (0, 7):
                        start_bout()
            else:
                # In-match or paused
                if paused:
                    if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        mx, my = ev.pos
                        if pause_moves and pause_hits.get("moves_back", pygame.Rect(0, 0, 0, 0)).collidepoint(mx, my):
                            pause_moves = False
                        else:
                            for act_k, rect in pause_hits.items():
                                if rect.collidepoint(mx, my):
                                    if act_k == "p_resume":
                                        paused = False
                                    elif act_k == "p_moves":
                                        pause_moves = True
                                    elif act_k == "p_rematch":
                                        start_bout()
                                    elif act_k == "p_setup":
                                        paused = False
                                        screen_mode = "setup"
                                    elif act_k == "p_quit":
                                        running = False
                    elif ev.type == pygame.KEYDOWN:
                        if pause_moves:
                            if ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_BACKSPACE):
                                pause_moves = False
                        elif ev.key in (pygame.K_ESCAPE, pygame.K_p):
                            paused = False
                        elif ev.key in (pygame.K_UP, pygame.K_w):
                            pause_cursor = (pause_cursor - 1) % 5
                        elif ev.key in (pygame.K_DOWN, pygame.K_s):
                            pause_cursor = (pause_cursor + 1) % 5
                        elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                            if pause_cursor == 0:
                                paused = False
                            elif pause_cursor == 1:
                                pause_moves = True
                            elif pause_cursor == 2:
                                start_bout()
                            elif pause_cursor == 3:
                                paused = False
                                screen_mode = "setup"
                            elif pause_cursor == 4:
                                running = False
                else:
                    # Live match edge inputs
                    keys_now = pygame.key.get_pressed()
                    mx_i = (1.0 if (keys_now[pygame.K_d] or keys_now[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys_now[pygame.K_a] or keys_now[pygame.K_LEFT]) else 0.0)
                    my_i = (1.0 if (keys_now[pygame.K_s] or keys_now[pygame.K_DOWN]) else 0.0) - (1.0 if (keys_now[pygame.K_w] or keys_now[pygame.K_UP]) else 0.0)
                    if ev.type == pygame.KEYDOWN:
                        if ev.key in (pygame.K_ESCAPE, pygame.K_p):
                            paused = True
                            pause_cursor = 0
                            pause_moves = False
                        elif sim.match.is_victory and ev.key in (pygame.K_RETURN, pygame.K_r):
                            start_bout()
                        elif ev.key in (pygame.K_j, pygame.K_z):
                            sim.push_edge("P1", "A", mx_i, my_i)
                        elif ev.key in (pygame.K_k, pygame.K_x):
                            sim.push_edge("P1", "B", mx_i, my_i)
                        elif ev.key in (pygame.K_l, pygame.K_c):
                            sim.push_edge("P1", "X", mx_i, my_i)
                        elif ev.key in (pygame.K_i, pygame.K_v):
                            sim.push_edge("P1", "Y", mx_i, my_i)
                        elif ev.key == pygame.K_SPACE:
                            sim.push_edge("P1", "FIN", mx_i, my_i)
                        elif ev.key == pygame.K_e:
                            sim.push_edge("P1", "RING", mx_i, my_i)
                        elif ev.key == pygame.K_t:
                            sim.push_edge("P1", "TAUNT", mx_i, my_i)
                    elif ev.type == pygame.JOYBUTTONDOWN:
                        if ev.button == 7:
                            paused = True
                            pause_cursor = 0
                        elif sim.match.is_victory and ev.button == 0:
                            start_bout()
                        else:
                            bmap = {0: "A", 1: "B", 2: "X", 3: "Y", 4: "RING", 5: "FIN"}
                            if ev.button in bmap:
                                sim.push_edge("P1", bmap[ev.button], mx_i, my_i)

        if screen_mode == "setup":
            setup_hits = _draw_setup_screen(
                screen, font_sm, font_md, font_lg, font_xl,
                p1_idx, ring_idx, mode_idx, diff_idx, focus, t_now, hogan_prev, vader_prev,
            )
        else:
            if not paused:
                keys = pygame.key.get_pressed()
                mx = (1.0 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0.0) - (1.0 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0.0)
                my = (1.0 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0.0) - (1.0 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0.0)
                guard = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
                if joys and abs(mx) < 0.1 and abs(my) < 0.1:
                    ax0, ax1 = joys[0].get_axis(0), joys[0].get_axis(1)
                    if abs(ax0) > 0.25:
                        mx = ax0
                    if abs(ax1) > 0.25:
                        my = ax1
                acc += dt
                while acc >= FIXED_DT:
                    sim.step_fixed_tick(sim.clock.tick + 1, (mx, my, guard), (0.0, 0.0, False), sfx)
                    enforce_hd_ring_bounds(sim)
                    sim.clock.tick += 1
                    acc -= FIXED_DT

            _render_hd_wrestlefest_scene(
                screen, arena_hd, sim, callout_font, font_md, font_sm, font_xl, mini_heads, dt=dt,
            )
            if sim.match.is_victory and not paused:
                pr = pygame.Rect(WINDOW_W // 2 - 230, 82, 460, 32)
                pygame.draw.rect(screen, (14, 20, 40), pr, border_radius=8)
                pygame.draw.rect(screen, (255, 224, 86), pr, 2, border_radius=8)
                pt = font_sm.render("ENTER / R: REMATCH   |   ESC: PAUSE / SETUP", True, (255, 224, 86))
                screen.blit(pt, pt.get_rect(center=pr.center))
            if paused:
                p1_id = sim.wrestlers[0].roster_id if sim.wrestlers else "hogan"
                pause_hits = _draw_pause_overlay(screen, font_sm, font_md, font_lg, pause_cursor, pause_moves, p1_id)

        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    ss = sys.argv[2] if len(sys.argv) >= 3 and sys.argv[1] == "--screenshot" else None
    run(screenshot_path=ss)
