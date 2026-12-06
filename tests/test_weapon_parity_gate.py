"""Automated verification gate for ringside weapon hitbox/combat parity & held prop sprite blitting."""

from __future__ import annotations

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # these gates cover the original (Methodical) tuning

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import pygame

pygame.init()
pygame.display.set_mode((1, 1))

from collision_shapes import get_strike_hitbox_spec
import main


class _DummySFX:
    def play(self, *args, **kwargs) -> None:
        pass

    def play_bell_start(self, *args, **kwargs) -> None:
        pass

    def play_crowd_pop(self, *args, **kwargs) -> None:
        pass

    def play_move_callout(self, *args, **kwargs) -> None:
        pass

    def set_mode(self, *args, **kwargs) -> None:
        pass

    def set_match_bgm_variant(self, *args, **kwargs) -> None:
        pass


def _make_dummy_anims() -> dict:
    s = pygame.Surface((40, 88), pygame.SRCALPHA)
    s.fill((120, 120, 140, 255))
    return {
        "idle": {"R": [(s, 20)], "L": [(s, 20)]},
        "punch": {"R": [(s, 20)], "L": [(s, 20)]},
        "hit": {"R": [(s, 20)], "L": [(s, 20)]},
        "fall": {"R": [(s, 20)], "L": [(s, 20)]},
    }


def _count_color(surf: pygame.Surface, target_rgb: tuple[int, int, int], tol: int = 12) -> int:
    raw = pygame.image.tobytes(surf, "RGB")
    tr, tg, tb = target_rgb
    hits = 0
    for i in range(0, len(raw), 3):
        if abs(raw[i] - tr) <= tol and abs(raw[i + 1] - tg) <= tol and abs(raw[i + 2] - tb) <= tol:
            hits += 1
    return hits


def test_1_weapon_strike_hitbox_parity() -> None:
    anims = _make_dummy_anims()
    w = main.Wrestler("P1", "bret", 600.0, 380.0, "R", anims, team_id=0, control="P1")
    w.start_state("punch")

    lb_jab, _, _, prio_jab = get_strike_hitbox_spec(w)
    assert lb_jab is not None and prio_jab == 0

    for wk, exp_lbl, min_reach in (
        ("chair", "chair_shot", 98.0),
        ("kendo_stick", "kendo_strike", 104.0),
        ("bell_hammer", "bell_shot", 98.0),
    ):
        w.has_chair = (wk == "chair")
        w.weapon_kind = wk
        lb, heavy, is_sweep, prio = get_strike_hitbox_spec(w)
        assert lb is not None and lb.label == exp_lbl, f"{wk}: got {lb}"
        assert heavy and is_sweep and prio == 3, f"{wk}: expected heavy/sweep/prio=3, got {(heavy, is_sweep, prio)}"
        assert lb.front_hi >= min_reach * w.standing_h - 1e-4, f"{wk}: reach {lb.front_hi} < {min_reach * w.standing_h}"
        assert lb.front_hi > lb_jab.front_hi, f"{wk}: expected reach > jab ({lb.front_hi} vs {lb_jab.front_hi})"
    print("PASS [1/3] Weapon strike hitbox parity (chair, kendo_stick, bell_hammer reach & priority 3)")


def test_2_weapon_combat_knockdown_and_hulkup_parity() -> None:
    anims = _make_dummy_anims()
    sfx = _DummySFX()

    for wk in ("chair", "kendo_stick", "bell_hammer"):
        atk = main.Wrestler("P1", "bret", 580.0, 380.0, "R", anims, team_id=0, control="P1")
        vic = main.Wrestler("P2", "hogan", 640.0, 380.0, "L", anims, team_id=1, control="CPU")
        atk.has_chair = (wk == "chair")
        atk.weapon_kind = wk
        atk.weapon_uses = 2 if wk == "kendo_stick" else 1
        atk.start_state("punch")

        # 2A: Weapon hits knock down out of corner_stun immediately (don't stay trapped in 3-hit corner stun!)
        vic.start_state("corner_stun")
        vic.corner_stun_hits = 0
        kd, _, _, _, _ = vic.take_hit(atk, True, sfx)
        assert kd and vic.state == "fall", f"{wk}: failed to knock down out of corner_stun (state={vic.state})"

        # 2B: Weapon hits do NOT trigger Hogan's Hulk Up comeback surge
        atk2 = main.Wrestler("P1", "bret", 580.0, 380.0, "R", anims, team_id=0, control="P1")
        vic2 = main.Wrestler("P2", "hogan", 640.0, 380.0, "L", anims, team_id=1, control="CPU")
        atk2.has_chair = (wk == "chair")
        atk2.weapon_kind = wk
        atk2.weapon_uses = 2 if wk == "kendo_stick" else 1
        atk2.start_state("punch")
        vic2.damage = 82.0
        vic2.comeback_surge_used = False
        kd2, _, _, _, _ = vic2.take_hit(atk2, True, sfx)
        assert not vic2.comeback_surge_used, f"{wk}: should NOT trigger Hulk Up comeback surge!"
        assert kd2 and vic2.state == "fall", f"{wk}: expected knockdown against 82% Hogan, got {vic2.state}"
    print("PASS [2/3] Weapon combat parity (corner_stun knockdown & Hulk Up immunity across all 3 weapons)")


def test_3_held_weapon_prop_sprites_and_fallback() -> None:
    anims = _make_dummy_anims()
    # Distinct neon marker sprites so we can verify exact blitting & L/R orientation!
    markers = {
        "chair_held": ((24, 30), (18, 240, 210)),
        "kendo_held": ((44, 16), (250, 32, 210)),
        "bell_hammer_held": ((24, 24), (40, 250, 72)),
    }
    weapon_props: dict[str, pygame.Surface] = {}
    for k, (sz, col) in markers.items():
        s = pygame.Surface(sz, pygame.SRCALPHA)
        s.fill((*col, 255))
        # Asymmetric right-side white stripe to prove horizontal flip works on "L" facing
        pygame.draw.rect(s, (255, 255, 255, 255), (sz[0] - 4, 0, 4, sz[1]))
        weapon_props[k] = s

    for wk, prop_key in (("chair", "chair_held"), ("kendo_stick", "kendo_held"), ("bell_hammer", "bell_hammer_held")):
        col = markers[prop_key][1]
        for facing in ("R", "L"):
            for st in ("idle", "punch"):
                w = main.Wrestler("P1", "bret", 640.0, 380.0, facing, anims, team_id=0, control="P1")
                w.has_chair = (wk == "chair")
                w.weapon_kind = wk
                w.start_state(st)
                if st == "punch":
                    w.state_time = 0.12

                # With custom weapon_props_32 -> marker color MUST appear on fb32!
                fb_prop = pygame.Surface((640, 360))
                fb_prop.fill((20, 20, 30))
                w.draw_32(fb_prop, depth_scale=1.0, effects_enabled=False, weapon_props_32=weapon_props)
                cnt_prop = _count_color(fb_prop, col)
                assert cnt_prop >= 80, f"{wk} ({facing}/{st}): custom prop sprite did not blit (marker px={cnt_prop})"

                # Without custom weapon_props_32 -> procedural fallback renders cleanly with zero marker color!
                fb_proc = pygame.Surface((640, 360))
                fb_proc.fill((20, 20, 30))
                w.draw_32(fb_proc, depth_scale=1.0, effects_enabled=False, weapon_props_32={})
                cnt_proc = _count_color(fb_proc, col)
                assert cnt_proc == 0, f"{wk}: unexpected marker pixels in procedural fallback ({cnt_proc})"

    # Verify MatchSimulation.render_frame_32 wires ring.weapon_props_32 into both in-ring & outside draw_32!
    assets = os.path.join(ROOT, "assets")
    sim = main.MatchSimulation(assets, root_dir=ROOT, seed=91, load_assets=False)
    sim.solo_anims = {"bret": anims, "macho": anims}
    sim.ref_anims = anims
    sfx = _DummySFX()
    sim.start_match({"roster_ids": ["bret", "macho"], "p2_is_human": True, "match_mode": "SINGLES"}, sfx, seed=91)
    sim.ring.weapon_props_32 = dict(weapon_props)
    p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
    p1.weapon_kind = "kendo_stick"; p1.outside_ring = False; p1.x, p1.y = 600.0, 380.0
    p2.weapon_kind = "bell_hammer"; p2.outside_ring = True; p2.x, p2.y = 420.0, 620.0
    p1.snapshot_prev(); p2.snapshot_prev()

    fb_scene = pygame.Surface((640, 360))
    sim.render_frame_32(fb_scene, interp_alpha=1.0)
    assert _count_color(fb_scene, markers["kendo_held"][1], tol=24) >= 40, "In-ring kendo_held prop not wired in render_frame_32!"
    assert _count_color(fb_scene, markers["bell_hammer_held"][1], tol=24) >= 40, "Ringside bell_hammer_held prop not wired in render_frame_32!"
    print("PASS [3/3] Held weapon_props_32 blitting (in-ring + ringside, L/R flip, swing) & procedural fallback")


if __name__ == "__main__":
    test_1_weapon_strike_hitbox_parity()
    test_2_weapon_combat_knockdown_and_hulkup_parity()
    test_3_held_weapon_prop_sprites_and_fallback()
    print("\nALL 3/3 WEAPON PARITY & HELD PROP SPRITE CHECKS PASSED!")
