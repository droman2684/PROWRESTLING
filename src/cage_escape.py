"""WRC33: winning a cage match by escape. Over the top rail, down the outside, both feet on the floor.

Filling the escape bar on top takes him over the rail: from there nobody can pull him back. He climbs
down the outside for OUT_S seconds, and the match is over when he lands on the floor.
"""
from __future__ import annotations

from render3d import ring_spec as RS

OUT_S = 2.3                   # from the top rail to the floor
APRON_AT = 0.82               # share of it spent climbing down to the apron; then the hop to the floor
LAND_IN = RS.RING_HALF + RS.APRON_OUT + 16.0      # inches from the middle of the ring to where he lands
_NORMALS = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "back": (0.0, -1.0), "front": (0.0, 1.0)}    # sim: y down


def is_out(w) -> bool:
    return float(getattr(w, "cage_out_t", 0.0)) > 0.0


def _win(sim, w, sfx) -> None:
    from main import active_enemies
    sfx.play_bell_finish()
    sfx.play_crowd_pop(1.0)
    sfx.set_mode("victory")
    opp = next((e for e in active_enemies(w, sim.wrestlers)), None)
    sim.telemetry.record_moment(f"{w.name} ESCAPES OVER THE TOP OF THE STEEL CAGE!!", 90)
    sim.match.finalize_victory(w, opp, f"CAGE ESCAPE!!  {w.name} CLIMBS OVER THE TOP!", sim.wrestlers, sfx,
                               elapsed=sim.match_elapsed, reason="cage_escape")


def over_the_top(sim, w, sfx) -> None:
    """The escape bar is full."""
    if not getattr(w, "is_sim3d", False):
        _win(sim, w, sfx)
        return
    if is_out(w):
        return
    w.cage_out_t = 1e-4
    w.cage_escape_prog = 1.0
    sim.match.flash_banner(f"{w.name} IS OVER THE TOP!!", 1.6)
    sfx.play("crowd_ooh")
    sim.crowd_fx.trigger_pop(0.95)


def step(sim, w, dt: float, sfx) -> None:
    """Down the outside; the match ends when his feet touch the floor."""
    if not is_out(w) or sim.match.is_victory:
        return
    if str(w.state) != "cage_top":
        w.cage_out_t = 0.0
        return
    before = w.cage_out_t
    w.cage_out_t = before + dt
    if int(before / 0.42) != int(w.cage_out_t / 0.42) and w.cage_out_t < OUT_S * APRON_AT:
        sfx.play("cage_climb", x=w.x)
        sim.ring.trigger_cage_shake(8.0)
    if w.cage_out_t < OUT_S:
        return
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN
    nx, ny = _NORMALS.get(str(w.cage_wall or "right"), (1.0, 0.0))
    if nx:
        w.x = CENTER_X + nx * LAND_IN * PX_PER_IN
    else:
        w.y = CENTER_Y + ny * LAND_IN * PX_PER_IN
    w.z = w.vx = w.vy = w.vz = 0.0
    w.outside_ring = True
    w.cage_out_t = 0.0
    _win(sim, w, sfx)
