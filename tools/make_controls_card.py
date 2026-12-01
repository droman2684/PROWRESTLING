"""Render the SIM 3D controls reference card from the game's live key bindings.

    python tools/make_controls_card.py            -> docs/controls_sim3d.png
Reads controls.json (if you remapped keys) through sim_core.InputBindings, so the card always
matches the game.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import pygame  # noqa: E402

pygame.init()
from sim_core import InputBindings  # noqa: E402

W, H = 1800, 1120
BG, PANEL, EDGE = (14, 17, 26), (26, 31, 46), (64, 74, 104)
GOLD, WHITE, DIM, RED, BLUE, GREEN = (255, 204, 60), (240, 242, 248), (160, 168, 190), (232, 72, 72), (90, 160, 255), (110, 210, 130)
PAD = {"A": ((96, 196, 96), "A"), "B": ((220, 70, 70), "B"), "X": ((70, 130, 230), "X"), "Y": ((232, 190, 50), "Y"),
       "RING": ((120, 128, 150), "LB"), "FIN": ((120, 128, 150), "RB"), "GUARD": ((120, 128, 150), "LT"),
       "TARGET": ((120, 128, 150), "L3"), "TAUNT": ((120, 128, 150), "R3"), "START": ((120, 128, 150), "START")}


def font(size, bold=True):
    for name in ("Segoe UI", "Arial", None):
        try:
            return pygame.font.SysFont(name, size, bold=bold) if name else pygame.font.Font(None, size + 6)
        except Exception:
            continue


def key_name(code) -> str:
    n = pygame.key.name(code).upper()
    return {"LEFT SHIFT": "L-SHIFT", "RIGHT CTRL": "R-CTRL", "SPACE": "SPACE"}.get(n, n)


def main() -> int:
    b = InputBindings(str(ROOT / "controls.json"))
    keys = {a: " / ".join(key_name(k) for k in v) for a, v in b.p1_keys.items()}
    surf = pygame.Surface((W, H))
    surf.fill(BG)
    f_title, f_h, f_b, f_s, f_k = font(44), font(26), font(21, False), font(17, False), font(19)

    def text(s, x, y, f=f_b, c=WHITE):
        img = f.render(s, True, c)
        surf.blit(img, (x, y))
        return img.get_width()

    def keycap(label, x, y, c=(52, 60, 86)):
        img = f_k.render(label, True, WHITE)
        r = pygame.Rect(x, y, max(44, img.get_width() + 18), 32)
        pygame.draw.rect(surf, c, r, border_radius=7)
        pygame.draw.rect(surf, (110, 120, 150), r, 2, border_radius=7)
        surf.blit(img, (r.centerx - img.get_width() // 2, r.centery - img.get_height() // 2))
        return r.width

    def padbtn(action, x, y):
        col, lab = PAD[action]
        r = 16 if len(lab) == 1 else 0
        if r:
            pygame.draw.circle(surf, col, (x + 16, y + 16), 16)
            img = f_k.render(lab, True, (10, 10, 14))
            surf.blit(img, (x + 16 - img.get_width() // 2, y + 16 - img.get_height() // 2))
            return 34
        return keycap(lab, x, y, (70, 76, 96))

    def panel(x, y, w, h, title, col=GOLD):
        pygame.draw.rect(surf, PANEL, (x, y, w, h), border_radius=14)
        pygame.draw.rect(surf, EDGE, (x, y, w, h), 2, border_radius=14)
        pygame.draw.rect(surf, col, (x, y, 8, h), border_top_left_radius=14, border_bottom_left_radius=14)
        text(title, x + 24, y + 14, f_h, col)

    def row(x, y, action, desc, sub=None):
        cx = x + 24
        cx += keycap(keys.get(action, action), cx, y) + 10
        if action in PAD:
            cx += padbtn(action, cx, y) + 14
        else:
            cx += 14
        text(desc, max(cx, x + 300), y + 4)
        if sub:
            text(sub, max(cx, x + 300), y + 30, f_s, DIM)
        return 58 if sub else 44

    text("FRONT PAGE SPORTS PRO WRESTLING  —  SIM 3D CONTROLS", 40, 26, f_title, GOLD)
    text("Keyboard (Player 1)  •  Gamepad (Xbox layout).  Movement is camera-relative: push up to walk up the screen.",
         42, 84, f_b, DIM)

    # ---- column 1
    x, y, w = 40, 130, 840
    panel(x, y, w, 250, "MOVE & STRIKE", BLUE)
    yy = y + 58
    cx = x + 24
    for k in ("W", "A", "S", "D"):
        cx += keycap(k, cx, yy) + 6
    cx += keycap("ARROWS", cx + 8, yy) + 22
    cx += keycap("L-STICK", cx, yy, (70, 76, 96)) + 14
    text("Walk / circle", cx, yy + 4)
    yy += 46
    yy += row(x, yy, "A", "Punch (standing)  •  pulls up a downed opponent at the head")
    yy += row(x, yy, "B", "Kick (standing)")
    yy += row(x, yy, "Y", "Run off the ropes  •  Irish whip from a lock-up")

    y2 = y + 270
    panel(x, y2, w, 350, "LOCK-UP (THE CORE OF THE GAME)", GOLD)
    yy = y2 + 58
    yy += row(x, yy, "X", "Walk in and lock up (collar-and-elbow tie-up)")
    text("In the tie-up, press a button at the right moment. Timing wins the lock-up.", x + 24, yy + 4, f_b, WHITE)
    yy += 36
    for act, desc in (("A", "Weak move  (always available)"), ("B", "Medium move  (opponent softened up)"),
                      ("X", "Strong move  (opponent worn down)"), ("FIN", "Finisher  (full momentum, opponent badly hurt)")):
        yy += row(x, yy, act, desc)
    text("Hold a direction while pressing to pick the move.  Too early or too late = reversed.",
         x + 24, yy + 2, f_s, DIM)

    y3 = y2 + 370
    panel(x, y3, w, 280, "PINS, SUBMISSIONS & ESCAPES", RED)
    yy = y3 + 58
    text("Pin: stand at the opponent's SIDE and press", x + 24, yy + 4)
    keycap(keys["X"], x + 470, yy)
    padbtn("X", x + 470 + 60, yy)
    yy += 48
    text("Kick out: tap any button JUST BEFORE the ref's hand hits the mat.", x + 24, yy, f_b, WHITE)
    yy += 32
    text("Each count gives one window — the more hurt you are, the tighter it gets.", x + 24, yy, f_s, DIM)
    yy += 36
    text("Submissions: tap buttons to fight out; holds only force a tap-out once you are badly hurt.",
         x + 24, yy, f_b, WHITE)
    yy += 32
    text("Count-out: 20 count outside the ring. Get back in before 20.", x + 24, yy, f_s, DIM)

    # ---- column 2
    x, w = 920, 840
    panel(x, y, w, 470, "OPPONENT DOWN — WHERE YOU STAND PICKS THE MOVE", GREEN)
    cols = (("", 24), ("AT THE HEAD", 210), ("AT THE FEET", 420), ("AT THE SIDE", 630))
    yy = y + 60
    for lab, ox in cols:
        text(lab, x + ox, yy, f_k, GOLD)
    table = (
        ("A", ("Pull up", "Stomp", "Stomp")),
        ("B", ("Fist drop", "Knee drop", "Elbow drop")),
        ("X", ("Camel clutch", "Boston crab", "PIN (cover)")),
        ("Y", ("Elbow drop", "Leg drop", "Leg drop")),
    )
    yy += 38
    for act, moves in table:
        cx = x + 24
        cx += keycap(keys[act], cx, yy) + 8
        padbtn(act, cx, yy)
        for (lab, ox), mv in zip(cols[1:], moves):
            text(mv, x + ox, yy + 4, f_b, RED if "PIN" in mv else WHITE)
        yy += 48
    yy += 6
    text("SITTING UP (end of a knockdown):", x + 24, yy, f_k, GOLD)
    yy += 34
    text("A pull up  •  B stomp  •  Y elbow drop", x + 24, yy, f_b)
    yy += 30
    text("X camel clutch from BEHIND  •  pull up from the front", x + 24, yy, f_b)
    yy += 40
    text("Downed wrestlers stay down longer as damage builds — no health bars: watch how they sell.",
         x + 24, yy, f_s, DIM)

    y4 = y + 490
    panel(x, y4, w, 380, "EVERYTHING ELSE", (200, 140, 255))
    yy = y4 + 58
    yy += row(x, yy, "GUARD", "Guard / block  •  break up a pin")
    yy += row(x, yy, "RING", "Ropes & ring: in / out, climb, tag partner")
    yy += row(x, yy, "FIN", "Finisher (needs full momentum)")
    yy += row(x, yy, "TAUNT", "Taunt  (builds momentum, leaves you open)")
    yy += row(x, yy, "TARGET", "Switch target (multi-man, Rumble)")
    cx = x + 24
    cx += keycap("ESC", cx, yy) + 10
    cx += padbtn("START", cx, yy) + 14
    text("Pause menu", max(cx, x + 300), yy + 4)

    text("Options > MATCH VIEW: SIM 3D to play in 3D.  Remap keys in Options > Controls & Key Remap, then re-run "
         "tools/make_controls_card.py.", 40, H - 44, f_s, DIM)

    out = ROOT / "docs" / "controls_sim3d.png"
    out.parent.mkdir(exist_ok=True)
    pygame.image.save(surf, str(out))
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
