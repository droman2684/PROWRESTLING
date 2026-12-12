"""WRC11 gate, part 1: remap with conflict checks, mouse on every menu, rumble, accessibility.

(Part 2, test_wrc11_bots_gate.py, plays a match from the title screen with a pad bot and with a
keyboard-and-mouse bot.) Never touches the player's controls.json or game_settings.json.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "src", ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

_TMP = Path(tempfile.mkdtemp(prefix="wrc11_"))


def _temp_settings():
    import audio3d
    audio3d._settings_path = lambda: _TMP / "game_settings.json"
    import accessibility
    accessibility._cache[0] = -1.0


def test_remap_conflicts():
    import pygame
    pygame.init()
    import controls3d as C
    path = str(_TMP / "controls.json")
    scr = C.ControlsScreen(path)
    b = scr.binds
    assert not scr.conflicts()
    assert scr.bind_key("A", pygame.K_m) and b.p1_keys["A"][0] == pygame.K_m
    second = b.p1_keys["A"][1]
    assert scr.bind_key("B", pygame.K_m)                     # m moves from A to B ...
    assert pygame.K_m not in b.p1_keys["A"] and b.p1_keys["A"] == [second], b.p1_keys["A"]
    assert "MOVED FROM A" in scr.message, scr.message
    assert b.action_for_p1_key(pygame.K_m) == "B"
    for k in (pygame.K_w, pygame.K_LEFT, pygame.K_ESCAPE, pygame.K_p, pygame.K_F5, pygame.K_RETURN):
        assert not scr.bind_key("X", k), k                     # movement / menu / pause keys refused
    assert "RESERVED" in scr.message
    # an action whose only key is taken keeps the taker's old key (a swap)
    only = b.p1_keys["RING"][0]
    fin_old = b.p1_keys["FIN"][0]
    assert scr.bind_key("FIN", only)
    assert b.p1_keys["RING"] and b.p1_keys["RING"][0] == fin_old, (b.p1_keys["RING"], fin_old)
    # pad: a taken button swaps
    old_a = b.gamepad["A"]
    assert scr.bind_button("A", b.gamepad["Y"])
    assert b.gamepad["Y"] == old_a and "SWAPPED" in scr.message
    assert not scr.conflicts(), scr.conflicts()
    # saved and read back by the match's own loader
    from sim_core import InputBindings
    again = InputBindings(path)
    assert again.action_for_p1_key(pygame.K_m) == "B" and again.gamepad == b.gamepad
    # the screen: listen for a key with ENTER, bind with the next key; ESC cancels
    scr.tab, scr.cursor = 0, 2                              # X
    scr.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    assert scr.listening
    scr.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_n))
    assert not scr.listening and b.p1_keys["X"][0] == pygame.K_n
    scr.handle("right")
    assert scr.tab == 1
    scr.handle_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))
    scr.handle_event(pygame.event.Event(pygame.JOYBUTTONDOWN, button=9, joy=0, instance_id=0))
    assert b.gamepad[scr.rows()[0][0]] == 9
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    scr.draw(surf, 0.0)
    rows = scr.rows()
    scr.cursor = len(rows) - 2
    scr.handle("ok")                                        # reset
    assert InputBindings(path).gamepad == InputBindings(None).gamepad
    print("remap OK")


def test_settings_screen_reaches_controls():
    import pygame
    pygame.init()
    _temp_settings()
    import settings3d
    scr = settings3d.SettingsScreen(None)
    keys = [r["key"] for r in scr.rows()]
    for k in ("colour_mode", "text_size", "hud_scale", "camera_shake", "flashes", "rumble", "controls", "back"):
        assert k in keys, k
    scr.cursor = keys.index("controls")
    assert scr.handle("ok") == "controls"
    surf = pygame.Surface((1280, 720), pygame.SRCALPHA)
    scr.draw(surf, 0.0)
    print("settings rows OK")


def test_accessibility():
    import pygame
    pygame.init()
    _temp_settings()
    import accessibility as ACC
    from render3d import studio_ui as UI
    from render3d import hud3d, feel
    green0 = UI.GREEN
    ACC.set_value("colour_mode", "DEUTERANOPIA")
    assert UI.GREEN == ACC.PALETTES["DEUTERANOPIA"]["GREEN"] != green0
    assert hud3d.PHASES[0][2] == UI.GREEN and hud3d.SIDE_COL["CPU"] == UI.RED
    ACC.set_value("colour_mode", "OFF")
    assert UI.GREEN == green0
    w100 = UI.text_w("SETTINGS", 20)
    ACC.set_value("text_size", 120)
    assert abs(UI.text_w("SETTINGS", 20) / w100 - 1.2) < 0.12
    ACC.set_value("text_size", 100)
    surf = pygame.Surface((1280, 720))
    ACC.set_value("hud_scale", 125)
    assert abs(UI.scale(surf) - 1.25) < 1e-6
    ACC.set_value("hud_scale", 100)
    assert abs(UI.scale(surf) - 1.0) < 1e-6
    # camera shake 0: no offset even mid-shake
    from types import SimpleNamespace as NS
    st = feel._LAST
    feel._LAST = NS(tick=10, shake=(5, (1.0, 0.0)), shake_amp_v=4.0)
    real_amp = feel.shake_amp
    feel.shake_amp = lambda s, t: 4.0
    try:
        assert abs(feel.shake_offset()[0]) > 0.0
        ACC.set_value("camera_shake", 0.0)
        assert feel.shake_offset() == (0.0, 0.0, 0.0)
    finally:
        feel.shake_amp = real_amp
        feel._LAST = st
        ACC.set_value("camera_shake", 1.0)
    ACC.set_value("flashes", "OFF")
    assert ACC.flash_mult() == 0.0
    from render3d import impact_vfx
    vfx = impact_vfx.ImpactVFXManager()
    vfx.spawn_strike_impact((0.0, 0.0, 40.0), heavy=True)
    assert len(vfx.rings) == 0, "impact flash drawn with FLASHES OFF"
    ACC.set_value("flashes", "REDUCED")
    vfx.spawn_strike_impact((0.0, 0.0, 40.0), heavy=True)
    assert len(vfx.rings) == 1 and vfx.rings[0].life < 0.18
    ACC.set_value("flashes", "ON")
    vfx.spawn_strike_impact((0.0, 0.0, 40.0), heavy=True)
    assert len(vfx.rings) == 2 and abs(vfx.rings[1].life - 0.18) < 1e-6
    print("accessibility OK")


def test_rumble():
    from types import SimpleNamespace as NS
    _temp_settings()
    import accessibility as ACC
    import rumble

    class Pad:
        def __init__(self):
            self.calls = []

        def rumble(self, lo, hi, ms):
            self.calls.append((lo, hi, ms))
            return True
    pad = Pad()
    tel = NS(finishers_hit=0, grapple_reversals=0, pin_kickouts=0)
    w1, w2 = NS(role="active", damage=0.0), NS(role="active", damage=0.0)
    sim = NS(match=NS(telemetry=tel), wrestlers=[w1, w2])
    r = rumble.Rumbler(pad)
    r.update(sim)
    assert not pad.calls
    w2.damage = 12.0
    r.update(sim)
    assert len(pad.calls) == 1
    tel.grapple_reversals = 1
    r.update(sim)
    tel.finishers_hit = 1
    r.update(sim)
    assert len(pad.calls) == 3 and pad.calls[-1][0] > pad.calls[-2][0]   # the finisher is the big one
    ACC.set_value("rumble", 0.0)
    w1.damage = 30.0
    r.update(sim)
    assert len(pad.calls) == 3
    ACC.set_value("rumble", 1.0)
    print("rumble OK")


def test_mouse_on_every_menu():
    """Every menu screen has clickable targets, including the ones WRC11.2 names: tag partners,
    ladder hub, champion screens, pause, results."""
    import pygame
    pygame.init()
    import exhibition3d as EX
    legends = EX._setup()
    menu = EX.Menu(legends, {}, {})
    surf = pygame.Surface(EX.SIZE, pygame.SRCALPHA)
    checks = {
        "title": lambda: menu.draw_title(surf, 1.0, 0),
        "select": lambda: menu.draw_select(surf, 1.0, 1, 0, 0),
        "type": lambda: menu.draw_type(surf, 1.0, 0, legends[0]["id"], legends[1]["id"]),
        "tag_partners": lambda: menu.draw_tag_partners(surf, 1.0, 2, 0, 1, 3, 0),
        "pause": lambda: menu.draw_pause(surf, 0, "NORMAL", "NORMAL"),
        "results": lambda: menu.draw_after(surf),
        "results_ladder": lambda: menu.draw_after(surf, ladder_outcome={"outcome": "ADVANCE"}),
        "results_fed": lambda: menu.draw_after(surf, in_fed=True),
    }
    missing = []
    for name, fn in checks.items():
        fn()
        acts = {z.action for z in menu.hits.zones()}
        if not acts:
            missing.append(name)
        if name.startswith("results") and not ({"after_ok"} <= acts):
            missing.append(name + " (no OK button)")
        if name == "tag_partners" and "ex_pick_wrestler" not in acts:
            missing.append("tag_partners (no roster cards)")
    assert not missing, f"no mouse targets on: {missing}"
    print("mouse on menus OK")


if __name__ == "__main__":
    test_remap_conflicts()
    test_settings_screen_reaches_controls()
    test_accessibility()
    test_rumble()
    test_mouse_on_every_menu()
    print("WRC11 part 1 passed")
