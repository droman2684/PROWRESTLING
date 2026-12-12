"""WRC9.1 / 9.2: the voices of a match: the commentary booth and the ring announcer.

Kept on the sim object, so every new match starts fresh. Call tick() once a frame (entrance and
match) and draw() onto the HUD overlay. Reads the match, never changes it: the simulation plays
out the same with the voices on or off.
"""
from __future__ import annotations

RESULT_DELAY_S = 1.2


class _Pres:
    def __init__(self, sfx):
        from voice_bank import VoicePlayer
        from ring_announcer import Announcer
        self.player = VoicePlayer(sfx)
        self.announcer = Announcer(self.player)
        self.intro = False
        self.result = False
        self.in_match = False
        self.t_vic = None


def state(sim, sfx=None) -> _Pres:
    st = getattr(sim, "_present_voice", None)
    if st is None:
        st = _Pres(sfx)
        try:
            sim._present_voice = st
        except Exception:
            pass
    return st


def tick(sim, sfx, dt: float, commentary: bool = True, title: bool = False, title_change: bool = False,
         in_match: bool = True) -> None:
    """in_match False during the entrances (the introductions); from the first match tick on, an
    introduction not yet said is dropped (entrances skipped), the call on screen finishes."""
    if sim is None:
        return
    from ring_announcer import intro_calls, result_calls
    st = state(sim, sfx)
    if in_match and not st.in_match:
        st.in_match = True
        if not st.intro:
            st.intro = True              # straight to the bell: no introductions
        st.announcer.queue.clear()
    if not st.intro:
        st.intro = True
        st.announcer.announce(intro_calls(sim, title=title))
    m = getattr(sim, "match", None)
    if m is not None and getattr(m, "is_victory", False) and not st.result:
        st.t_vic = (st.t_vic or 0.0) + dt
        if st.t_vic >= RESULT_DELAY_S:
            st.result = True
            st.announcer.clear()
            st.announcer.announce(result_calls(sim, title_change=title_change))
    st.player.enabled = bool(commentary)
    if commentary and not st.announcer.current:          # the booth lays out while the announcer talks
        st.player.update(getattr(sim, "commentary", None))
    st.announcer.update(dt)


def draw(surf, sim) -> bool:
    st = getattr(sim, "_present_voice", None) if sim is not None else None
    over = bool(getattr(getattr(sim, "match", None), "is_victory", False)) if sim is not None else False
    return bool(st is not None and st.announcer.draw(surf, over=over))
