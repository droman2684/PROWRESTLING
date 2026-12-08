"""AAA-6: Real 3D In-Ring Storyline Angle & Promo Cutscene Director.

Renders live 3D pre-match and post-match storyline segments (Staredowns, Mic Callouts,
Ambush Attacks, Post-Match Beatdowns, Rival Run-Ins, Handshakes & MITB Cash-Ins)
with dramatic broadcast close-ups, lower-third dialogue lines (including Claude Booker 2.0
promo scripts!), crowd reactions, and instant skip.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Any

import pygame

from render3d import ring_spec as RS
from render3d.renderer import Camera


ANGLE_TYPES: frozenset[str] = frozenset({
    "promo", "staredown", "callout", "ambush", "beatdown", "run_in", "handshake", "mitb_cashin",
})


@dataclass
class AngleBeat:
    speaker_id: str
    speaker_name: str
    line: str
    duration_s: float = 2.6
    action: str = "talk"   # "talk" | "stare" | "attack" | "handshake" | "cashin"


class AngleDirector3D:
    """Plays 3D in-ring promo / ambush / run-in / cash-in cutscenes with dialogue & close-up camera."""

    def __init__(
        self,
        angle_kind: str,
        actor_a_id: str,
        actor_b_id: str,
        *,
        actor_a_name: str = "",
        actor_b_name: str = "",
        beats: list[AngleBeat] | None = None,
        show_name: str = "MONDAY NIGHT WRESTLING",
    ) -> None:
        self.kind: str = str(angle_kind or "promo").lower()
        self.actor_a_id: str = str(actor_a_id)
        self.actor_b_id: str = str(actor_b_id)
        self.actor_a_name: str = (actor_a_name or actor_a_id).upper()
        self.actor_b_name: str = (actor_b_name or actor_b_id).upper()
        self.show_name: str = str(show_name).upper()
        self.beats: list[AngleBeat] = list(beats) if beats else self._default_beats()
        self.beat_idx: int = 0
        self.beat_t: float = 0.0
        self.total_t: float = 0.0
        self.done: bool = False
        self.cam = Camera(
            target=(0.0, 0.0, RS.MAT_H + 44.0),
            azimuth_deg=-78.0,
            elevation_deg=22.0,
            half_height=68.0,
            projection="perspective",
            fov_deg=28.0,
        )

    def _default_beats(self) -> list[AngleBeat]:
        a, b = self.actor_a_name, self.actor_b_name
        if self.kind == "ambush":
            return [
                AngleBeat(self.actor_a_id, a, f"{a} BLINDSIDES {b} BEFORE THE OPENING BELL!!", 2.2, "attack"),
                AngleBeat(self.actor_b_id, b, f"{b} FIGHTS BACK — THIS ONE'S ALREADY OUT OF CONTROL!", 2.0, "stare"),
            ]
        if self.kind == "beatdown":
            return [
                AngleBeat(self.actor_a_id, a, f"{a} ISN'T DONE YET — POST-MATCH BEATDOWN!!", 2.4, "attack"),
            ]
        if self.kind == "run_in":
            return [
                AngleBeat(self.actor_a_id, a, f"WAIT A SECOND!! {a} STORMS THE RING TO CONFRONT {b}!!", 2.5, "attack"),
            ]
        if self.kind == "handshake":
            return [
                AngleBeat(self.actor_a_id, a, f"MUTUAL RESPECT IN THE CENTER OF THE RING BETWEEN {a} AND {b}!", 2.4, "handshake"),
            ]
        if self.kind == "mitb_cashin":
            return [
                AngleBeat(self.actor_a_id, a, f"WAIT A MINUTE!! {a} IS CASHING IN THE BRIEFCASE RIGHT NOW!!", 2.6, "cashin"),
                AngleBeat(self.actor_b_id, b, f"THE CHAMPION {b} IS STUNNED — RING THE BELL!!", 2.2, "stare"),
            ]
        return [
            AngleBeat(self.actor_a_id, a, f"{a}: TONIGHT AT {self.show_name}, I'M GOING TO PROVE WHO RUNS THIS RING!", 2.8, "talk"),
            AngleBeat(self.actor_b_id, b, f"{b}: ENOUGH TALK — STEP UP AND SETTLE IT RIGHT HERE!", 2.6, "stare"),
        ]

    @property
    def current_beat(self) -> AngleBeat | None:
        if self.done or self.beat_idx >= len(self.beats):
            return None
        return self.beats[self.beat_idx]

    def skip(self) -> None:
        self.done = True

    def advance_beat(self) -> None:
        self.beat_idx += 1
        self.beat_t = 0.0
        if self.beat_idx >= len(self.beats):
            self.done = True

    def update(self, dt: float) -> None:
        if self.done:
            return
        dt = max(0.0, min(0.05, float(dt)))
        self.total_t += dt
        self.beat_t += dt
        b = self.current_beat
        if b is None:
            self.done = True
            return
        # Dramatic broadcast camera orbit focused on the active speaker
        focus_x = -24.0 if b.speaker_id == self.actor_a_id else 24.0
        self.cam.target = (focus_x * 0.65, 0.0, RS.MAT_H + 44.0)
        self.cam.azimuth_deg = -78.0 + math.sin(self.total_t * 0.7) * 14.0
        if self.beat_t >= b.duration_s:
            self.advance_beat()

    def build_live_items(self) -> list[dict]:
        """The two wrestlers face to face in mid-ring, breathing in their stance, with the referee off
        to the side. exhibition3d renders these every frame of an angle; the method was missing, so
        every Career angle (weekly promos, pre/post-match angles, MITB cash-ins) crashed (WRC3)."""
        from render3d import alive, poses as P
        from render3d.live_rig import get_live_rig
        F = float(RS.MAT_H)
        b = self.current_beat
        speaker = b.speaker_id if b is not None else self.actor_a_id
        items: list[dict] = []
        cast = ((self.actor_a_id, (-36.0, 0.0, F), 0.0), (self.actor_b_id, (36.0, 0.0, F), math.pi))
        for i, (lid, foot, facing) in enumerate(cast):
            try:
                rig = get_live_rig(lid)
            except Exception:
                continue                     # no 3D model for this id (e.g. an unregistered created wrestler)
            j = alive.apply(P.stance(0.0), "stance", self.total_t + i * 0.7, f"angle-{lid}-{i}", wear=0.0)
            items.append({"legend": lid, "skin": rig.skin_mats(j, ground=True), "foot": foot, "facing": facing,
                          "fist": (0.7, 0.7) if lid == speaker else (0.4, 0.4), "joints": j})
        try:
            ref = get_live_rig("referee")
            rj = alive.apply(P.stance(0.0), "stance", self.total_t, "angle-referee", wear=0.0)
            items.append({"legend": "referee", "skin": ref.skin_mats(rj, ground=True), "foot": (10.0, 70.0, F),
                          "facing": -math.pi / 2, "fist": (0.0, 0.0), "joints": rj})
        except Exception:
            pass
        return items

    def draw_overlay(self, surface: pygame.Surface) -> None:
        """Render cinematic letterbox + lower-third promo dialogue chyron."""
        b = self.current_beat
        if b is None:
            return
        from render3d import studio_ui as UI
        u = UI.scale(surface)
        W, H = surface.get_size()
        bh = int(32 * u)
        pygame.draw.rect(surface, (8, 9, 14, 236), (0, 0, W, bh))
        pygame.draw.rect(surface, (8, 9, 14, 236), (0, H - bh, W, bh))
        UI.text(surface, int(24 * u), bh // 2, f"{self.show_name}  •  {self.kind.upper()} SEGMENT",
                int(12 * u), UI.GOLD, "ExtraBold", anchor="midleft", shadow=False)
        UI.text(surface, W - int(24 * u), bh // 2, "ENTER / A  SKIP", int(11 * u),
                UI.MUTED, "SemiBold", anchor="midright", shadow=False)

        pw, ph = int(860 * u), int(92 * u)
        r = UI.panel(surface, (W // 2 - pw // 2, H - bh - ph - int(14 * u), pw, ph),
                     alpha=236, radius=int(8 * u), edge=UI.GOLD, top_rule=UI.CRIMSON)
        UI.tag(surface, r.left + int(18 * u), r.top + int(22 * u), b.speaker_name, UI.CRIMSON, int(13 * u), anchor="midleft")
        UI.text(surface, r.left + int(18 * u), r.top + int(56 * u), b.line[:96], int(16 * u),
                UI.WHITE, "Bold", anchor="midleft", shadow=False)
