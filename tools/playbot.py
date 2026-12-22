"""Play the real 3D game from the title screen with scripted keys (WRC3 feature truth pass).

Each scenario runs the real game loop (exhibition3d.run) in its own process, drives the menus like a
player would, waits for screens to appear, saves screenshots for a human to look at, and fails with a
reason if a screen never comes (a dead end) or the game raises. Matches are played CPU vs CPU (F8).

    python tools/playbot.py --list
    python tools/playbot.py exhibition:singles exhibition:tag --out shots/
    python tools/playbot.py --all --out shots/ --json results.json

Playthroughs are muted (SDL dummy audio driver) unless PLAYBOT_SOUND=1.

The game saves into its user data folder (the checkout when run from source), so run career and
federation scenarios in a scratch clone, not in a checkout with saves you care about.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FPS = 60                     # frames per second the waits assume (the loop runs up to 144)


class BotFail(Exception):
    pass


class Bot:
    """Wraps a scenario generator: called once a frame by exhibition3d.run(bot=...)."""

    def __init__(self, scenario, out_dir: Path, name: str):
        self.out_dir = out_dir
        self.name = name
        self.frame = 0
        self.state = ""
        self.sim = None
        self.L: dict = {}
        self.log: list[str] = []
        self.shots: list[str] = []
        self.result: dict = {"scenario": name, "ok": False}
        self.error: str | None = None
        self._gen = scenario(self)

    def __call__(self, frame, state, sim, run_locals):
        self.frame, self.state, self.sim, self.L = frame, state, sim, run_locals
        if self.error is not None:
            return ["quit"]
        try:
            acts = next(self._gen)
        except StopIteration:
            self.result["ok"] = True
            return ["quit"]
        except BotFail as e:
            self.error = str(e)
            self.note(f"FAIL: {e}")
            self.shot("fail")
            return [("shot", self.shots[-1]), "quit"]
        return acts or []

    # --- helpers a scenario uses with `yield from` -------------------------------------------------
    def note(self, msg: str) -> None:
        self.log.append(f"[{self.frame:6d} {self.state}] {msg}")

    def shot(self, label: str) -> str:
        p = str(self.out_dir / f"{self.name.replace(':', '_')}_{len(self.shots):02d}_{label}.png")
        self.shots.append(p)
        return p

    def snap(self, label: str):
        yield [("shot", self.shot(label))]

    def wait(self, frames: int):
        for _ in range(int(frames)):
            yield []

    def wait_s(self, seconds: float):
        """Wait in real time: the loop runs up to 144 fps, so frame counts are not seconds (WRC14)."""
        import time as _t
        t_end = _t.perf_counter() + float(seconds)
        while _t.perf_counter() < t_end:
            yield []

    def press(self, key, after: int = 8):
        yield [key]
        yield from self.wait(after)

    def until(self, cond, seconds: float, what: str):
        for _ in range(int(seconds * FPS)):
            if cond():
                return
            yield []
        raise BotFail(f"timed out after {seconds:.0f}s waiting for {what} (screen '{self.state}')")

    def at(self, *states: str, seconds: float = 10.0):
        yield from self.until(lambda: self.state in states, seconds, " or ".join(states))
        self.note(f"reached {self.state}")

    def zones(self):
        menu = self.L.get("menu")
        hits = getattr(menu, "hits", None)
        return hits.zones() if hits is not None else []

    def actions(self) -> list[str]:
        """The clickable actions on this screen, with payloads, as 'action' or 'action=payload'."""
        out = []
        for z in self.zones():
            a = z.action if z.payload is None else f"{z.action}={z.payload}"
            if a not in out:
                out.append(a)
        return out

    def click_action(self, action: str, payload=None, after: int = 10, required: bool = True):
        """Click the centre of the zone with this action (and payload, if given), like a player would."""
        for _ in range(30):                       # zones are rebuilt each frame: allow a few frames
            z = next((z for z in reversed(self.zones()) if z.action == action
                      and (payload is None or z.payload == payload)), None)
            if z is not None:
                ww, wh = self.L.get("win_sz", (1280, 720))
                x, y = z.rect.center
                yield [("click", int(x * ww / 1280), int(y * wh / 720))]
                yield from self.wait(after)
                return True
            yield []
        if required:
            raise BotFail(f"no '{action}'{'' if payload is None else '=' + str(payload)} button on screen "
                          f"'{self.state}' (has: {', '.join(self.actions()[:30])})")
        return False

    def cursor_to(self, var: str, target: int, key_next, seconds: float = 6.0):
        """Press key_next until run's local `var` equals target."""
        for _ in range(int(seconds * FPS / 4)):
            if int(self.L.get(var, -1)) == int(target):
                return
            yield from self.press(key_next, after=3)
        raise BotFail(f"{var} never reached {target} (at {self.L.get(var)})")


# ------------------------------------------------------------------------------------------------
def _pg():
    import pygame
    return pygame


def set_cpu_vs_cpu(bot: Bot):
    pg = _pg()
    yield from bot.at("main")
    for _ in range(4):
        if bot.L.get("ex_control_mode") == "CPU_CPU":
            break
        yield from bot.press(pg.K_F8, after=6)
    if bot.L.get("ex_control_mode") != "CPU_CPU":
        raise BotFail(f"F8 never reached CPU vs CPU (at {bot.L.get('ex_control_mode')})")
    bot.note("control mode CPU vs CPU")


def autopilot(bot: Bot) -> None:
    """Hand the human-controlled wrestlers to the CPU (Title Ladder, Career and Federation always give
    P1 to the player; the bot tests the flow around the match, not its own fighting)."""
    for w in getattr(bot.sim, "wrestlers", ()) or ():
        if getattr(w, "control", "") in ("P1", "P2"):
            w.control = "CPU"


def watch_match(bot: Bot, cap_s: float, label: str, auto: bool = False, shots: bool = True):
    """From entrance or match: skip the entrance, watch to the result, screenshot along the way."""
    pg = _pg()
    yield from bot.at("entrance", "match", "career_angle", seconds=20)
    if bot.state == "career_angle":
        yield from bot.until(lambda: bot.state != "career_angle", 60, "the pre-match angle to end")
        yield from bot.at("entrance", "match", seconds=20)
    if bot.state == "entrance":
        yield from bot.wait(90)
        if shots:
            yield from bot.snap("entrance")
        yield from bot.press(pg.K_ESCAPE, after=20)
        yield from bot.at("match", seconds=15)
    if auto:
        autopilot(bot)
    r = bot.L.get("r")
    if r is not None and "renderer" not in bot.result:
        bot.result["renderer"] = {"hdr_active": getattr(r, "hdr_active", None), "hdr_bloom": getattr(r, "hdr_bloom", None),
                                  "gl": str((getattr(bot.L.get("ctx"), "info", None) or {}).get("GL_RENDERER", ""))}
    yield from bot.wait(4 * FPS)
    if shots:
        yield from bot.snap("match")
    t0 = bot.frame
    mid = False
    import time as _t
    t_cap = _t.perf_counter() + cap_s           # real seconds (the loop runs up to 144 fps, WRC15)
    while True:
        if _t.perf_counter() > t_cap:
            raise BotFail(f"no result after {cap_s:.0f}s of {label}")
        sim = bot.sim
        if bot.state != "match":
            raise BotFail(f"left the match screen to '{bot.state}' before a result")
        m = getattr(sim, "match", None)
        if m is not None and getattr(m, "is_victory", False):
            break
        if getattr(getattr(sim, "rumble", None), "p1_eliminated_menu", False):
            yield from bot.press(pg.K_RETURN, after=10)     # Rumble: P1 out -> keep watching
            continue
        if auto:
            autopilot(bot)
        if shots and not mid and bot.frame - t0 > 45 * FPS:
            mid = True
            yield from bot.snap("midmatch")
            continue
        yield []
    m = bot.sim.match
    w = getattr(m, "winner", None)
    bot.result.update(winner=getattr(w, "name", None), game_minutes=round(float(getattr(bot.sim, "match_elapsed", 0.0)) / 60.0, 2),
                      real_seconds=round(cap_s - (t_cap - _t.perf_counter()), 1), rating=getattr(getattr(m, "sim_rating", None), "stars", None))
    bot.result["reason"] = getattr(m, "_bot_reason", None)
    tm = getattr(bot.sim, "telemetry", None)
    if tm is not None:
        t = {k: v for k, v in vars(tm).items() if isinstance(v, int) and not isinstance(v, bool) and v}
        t["distinct_moves"] = len(getattr(tm, "distinct_moves", ()) or ())
        t["best_moment"] = getattr(tm, "best_moment", "")
        bot.result.setdefault("matches", []).append(t)
    bot.note(f"result: {bot.result['winner']} after {bot.result['game_minutes']} game min ({bot.result['reason']})")
    yield from bot.wait_s(3.0)           # real time: the result screen takes input after 1.5 s
    if shots:
        yield from bot.snap("result")


def exhibition(mode: str, cap_s: float = 480.0, rule: str | None = None):
    def scenario(bot: Bot):
        pg = _pg()
        import exhibition3d as EX
        idx = [m[3] for m in EX.MATCH_TYPES].index(mode)
        yield from bot.wait(30)
        yield from set_cpu_vs_cpu(bot)
        yield from bot.snap("title")
        yield from bot.cursor_to("main_cursor", 0, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("select")
        yield from bot.press(pg.K_RETURN)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("type")
        yield from bot.cursor_to("type_cursor", idx, pg.K_RIGHT)
        if rule is not None:
            yield from bot.click_action("ex_rule_toggle", rule)
            cr = bot.L.get("ex_custom_rules")
            bot.result["rules"] = {k: getattr(cr, k, None) for k in (
                "dq_enabled", "win_pin", "win_sub", "win_ko", "falls_to_win", "iron_man_mins", "starting_momentum")}
            bot.note(f"rule {rule}: {bot.result['rules']}")
        yield from bot.snap("type")
        yield from bot.press(pg.K_RETURN)
        if mode == "tag":
            yield from bot.at("tag_partners")
            yield from bot.press(pg.K_RETURN)
            yield from bot.press(pg.K_RETURN)
        yield from bot.at("ring")
        yield from bot.press(pg.K_RETURN)
        yield from watch_match(bot, cap_s, mode)
        m = bot.sim.match
        bot.result["victory_reason"] = getattr(m, "_bot_reason", None)
        bot.result["banner"] = getattr(m, "_bot_banner", None)
        bot.result["falls"] = dict(getattr(m, "falls_score", {}) or {})
        # leave: Esc from the result screen must land on a menu, not a dead end
        yield from bot.press(pg.K_ESCAPE, after=30)
        yield from bot.until(lambda: bot.state not in ("match", "entrance"), 10, "a menu after leaving the result")
        bot.note(f"left to {bot.state}")
        bot.result["left_to"] = bot.state
        yield from bot.snap("after")
    return scenario


def discover(bot: Bot):
    """List the clickable actions on the Career and Federation screens (for writing scenarios)."""
    pg = _pg()
    yield from bot.wait(30)
    for title_idx, label in ((1, "career"), (3, "federation")):
        yield from bot.at("main")
        yield from bot.cursor_to("main_cursor", title_idx, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=20)
        bot.note(f"{label} screen {bot.state}: {bot.actions()}")
        yield from bot.snap(label)
        if label == "career":
            yield from bot.click_action("career_new_legend", required=False)
            yield from bot.wait(20)
            bot.note(f"career next {bot.state}: {bot.actions()}")
            yield from bot.snap("career_new")
        else:
            for tab in range(7):
                ok = yield from bot.click_action("fed_tab", tab, required=False)
                if not ok:
                    break
                yield from bot.wait(15)
                bot.note(f"fed tab {tab} {bot.state}: {bot.actions()}")
                yield from bot.snap(f"fed_tab{tab}")
        for _ in range(3):
            if bot.state == "main":
                break
            yield from bot.press(pg.K_ESCAPE, after=20)


def need_scratch():
    if not os.environ.get("PLAYBOT_SCRATCH"):
        raise BotFail("this scenario writes saves: run it in a scratch clone with PLAYBOT_SCRATCH=1")


def title_ladder(max_bouts: int = 45):          # WRC22: 35 opponents, plus rematches
    def scenario(bot: Bot):
        pg = _pg()
        need_scratch()
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.cursor_to("main_cursor", 2, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=20)
        if bot.state != "ladder_select":                      # an earlier run: start over
            yield from bot.at("ladder_hub", "ladder_champ")
            yield from bot.cursor_to("hub_cursor", 1, pg.K_RIGHT)
            yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("ladder_select")
        yield from bot.snap("select")
        yield from bot.press(pg.K_RETURN, after=20)
        bouts, log = 0, []
        while bouts < max_bouts:
            yield from bot.at("ladder_hub", "ladder_champ", seconds=20)
            run_obj = bot.L["store"].active_run
            if bouts == 0 or bot.state == "ladder_champ":
                yield from bot.snap(bot.state)
            if run_obj is None or getattr(run_obj, "reign_ended", False):
                bot.note("reign ended")
                break
            yield from bot.cursor_to("hub_cursor", 0, pg.K_RIGHT)
            yield from bot.press(pg.K_RETURN, after=15)
            yield from bot.at("ring")
            yield from bot.press(pg.K_RETURN, after=15)
            yield from watch_match(bot, 480, "ladder bout", auto=True, shots=(bouts == 0))
            bouts += 1
            out = dict(bot.L.get("ladder_outcome") or {})
            log.append(out.get("outcome"))
            bot.note(f"bout {bouts}: {out.get('outcome')} rung {getattr(run_obj, 'rung', None)}")
            yield from bot.press(pg.K_ESCAPE, after=40)
            if bot.state in ("match", "entrance"):
                yield from bot.press(pg.K_RETURN, after=40)
            if out.get("outcome") == "LOSS_RETRY" and bot.state == "match":
                continue
        bot.result["bouts"] = log
        bot.result["champion"] = bool(getattr(bot.L["store"].active_run, "is_champion", False))
    return scenario


def career_year():
    def scenario(bot: Bot):
        pg = _pg()
        need_scratch()
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.cursor_to("main_cursor", 1, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("career_slots")
        yield from bot.click_action("career_new_legend", 1)
        yield from bot.at("career_new_legend")
        yield from bot.click_action("career_legend_pick", 0)
        yield from bot.click_action("career_legend_confirm")
        yield from bot.at("career_hub", "career_dilemma")
        cs = bot.L["career_store"]
        y0 = cs.state.year
        yield from bot.snap("hub")
        weeks, ppvs, shots_taken = [], 0, set()
        for _ in range(140):
            st = cs.state
            if st.year > y0:
                break
            if bot.state == "career_dilemma":
                if "dilemma" not in shots_taken:
                    shots_taken.add("dilemma")
                    yield from bot.snap("dilemma")
                yield from bot.click_action("career_dilemma_choice", 0)
                continue
            if bot.state == "career_angle":
                yield from bot.until(lambda: bot.state != "career_angle", 60, "the angle to end")
                continue
            if bot.state == "career_recap":
                if "recap" not in shots_taken:
                    shots_taken.add("recap")
                    yield from bot.snap("recap")
                yield from bot.click_action("career_recap_continue")
                continue
            if bot.state != "career_hub":
                raise BotFail(f"unexpected screen '{bot.state}' in the career loop")
            ym = (st.year, st.month, st.week)
            if st.is_ppv:
                yield from bot.click_action("career_tab", 0)
                yield from bot.click_action("career_play_match")
                yield from watch_match(bot, 600, "career PPV", auto=True, shots=(ppvs == 0))
                ppvs += 1
                yield from bot.press(pg.K_RETURN, after=40)
                yield from bot.until(lambda: bot.state not in ("match", "entrance"), 20, "the post-match screen")
                weeks.append((ym, "ppv", bot.result.get("winner")))
            else:
                yield from bot.click_action("career_tab", 0)
                yield from bot.click_action("career_quick_sim")
                weeks.append((ym, "sim", None))
            bot.note(f"Y{ym[0]} M{ym[1]} W{ym[2]} {weeks[-1][1]} -> now Y{cs.state.year} M{cs.state.month} W{cs.state.week}")
            if len(weeks) >= 2 and weeks[-1][0] == weeks[-2][0]:
                raise BotFail(f"the week did not advance from Y{ym[0]} M{ym[1]} W{ym[2]}")
        else:
            raise BotFail("no new year after 140 steps")
        yield from bot.snap("year_end")
        st = cs.state
        bot.result.update(weeks=len(weeks), ppvs_played=ppvs, year=st.year,
                          titles=[t for t in ("world", "ic", "tag") if st.holds_title(t)],
                          overness=getattr(st, "overness", None))
    return scenario


def federation_year():
    def scenario(bot: Bot):
        pg = _pg()
        need_scratch()
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.cursor_to("main_cursor", 3, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("fed_hub")
        fs = bot.L["fed_store"]
        y0 = fs.state.year
        yield from bot.snap("hub")
        shows, ppvs = [], 0
        for _ in range(120):
            st = fs.state
            if st.year > y0:
                break
            if bot.state != "fed_hub":
                raise BotFail(f"unexpected screen '{bot.state}' in the federation loop")
            yield from bot.click_action("fed_tab", 0)
            ym = (st.year, st.month, st.week)
            was_ppv = st.is_ppv            # week 4 holds the TV show, then the Sunday PPV: same week, new show
            if not st.card:
                yield from bot.click_action("fed_autobook")
            st = fs.state
            bot.note(f"Y{ym[0]} M{ym[1]} W{ym[2]}: ppv={st.is_ppv} card={len(st.card)} "
                     f"played={sum(1 for m in st.card if m.played)} complete={st.card_complete()}")
            if st.is_ppv and not st.card_complete():
                slot = next(i for i, m in enumerate(st.card) if not m.played)
                yield from bot.click_action("fed_watch", slot)
                yield from watch_match(bot, 600, "federation PPV match", auto=True, shots=(ppvs == 0))
                ppvs += 1
                yield from bot.press(pg.K_RETURN, after=40)
                yield from bot.until(lambda: bot.state not in ("match", "entrance"), 20, "the hub after the match")
            if not fs.state.card_complete():
                yield from bot.click_action("fed_sim_all")
            if not fs.state.card_complete():
                raise BotFail(f"card not complete after Sim All in Y{ym[0]} M{ym[1]} W{ym[2]}")
            if ppvs == 1 and st.is_ppv:
                yield from bot.snap("ppv_card")
            yield from bot.click_action("fed_advance")
            yield from bot.wait(20)
            shows.append((ym, "ppv" if was_ppv else "tv"))
            now = (fs.state.year, fs.state.month, fs.state.week)
            bot.note(f"Y{ym[0]} M{ym[1]} W{ym[2]} {'PPV' if was_ppv else 'TV'} -> now Y{now[0]} M{now[1]} W{now[2]}"
                     f"{' PPV' if fs.state.is_ppv else ''}")
            if now == ym and fs.state.is_ppv == was_ppv:
                raise BotFail(f"Advance did not move on from Y{ym[0]} M{ym[1]} W{ym[2]}")
        else:
            raise BotFail("no new year after 120 shows")
        yield from bot.snap("year_end")
        bot.result.update(shows=len(shows), ppvs_watched=ppvs)
    return scenario


def two_player(mode_label: str):
    """1P vs 2P or 2P co-op tag: the P2 wrestler is human-controlled and P2's keys act on him."""
    def scenario(bot: Bot):
        pg = _pg()
        target = "1P_2P" if mode_label == "versus" else "2P_COOP_TAG"
        yield from bot.wait(30)
        yield from bot.at("main")
        for _ in range(4):
            if bot.L.get("ex_control_mode") == target:
                break
            yield from bot.press(pg.K_F8, after=6)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("select")
        yield from bot.press(pg.K_RETURN)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("type")
        if mode_label == "coop":
            yield from bot.cursor_to("type_cursor", 1, pg.K_RIGHT)
            yield from bot.press(pg.K_RETURN)
            yield from bot.at("tag_partners")
            yield from bot.press(pg.K_RETURN)
            yield from bot.press(pg.K_RETURN)
        else:
            yield from bot.press(pg.K_RETURN)
        yield from bot.at("ring")
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("entrance", "match", seconds=20)
        if bot.state == "entrance":
            yield from bot.press(pg.K_ESCAPE, after=20)
            yield from bot.at("match")
        yield from bot.wait(3 * FPS)
        ctl = [getattr(w, "control", "") for w in bot.sim.wrestlers]
        bot.result["controls"] = ctl
        bot.note(f"controls {ctl}")
        if "P2" not in ctl:
            raise BotFail(f"no P2-controlled wrestler ({ctl})")
        p2 = next(w for w in bot.sim.wrestlers if w.control == "P2")
        p1 = next(w for w in bot.sim.wrestlers if w.control == "P1")
        checks = {}
        keys = ((pg.K_u, "punch U"), (pg.K_o, "kick O"), (pg.K_p, "grapple P"))
        if mode_label == "coop":
            # co-op tag: P2 is P1's partner, starting on the apron, so his strikes rightly do nothing yet
            if getattr(p2, "team_id", None) != getattr(p1, "team_id", None):
                raise BotFail("co-op: P2 is not on P1's team")
            checks["P2 on P1's team"] = "yes"
            keys = ((pg.K_p, "grapple P"),)
        for key, name in keys:
            if key == pg.K_p and mode_label == "versus":
                # a lock-up needs the opponent in reach; the bot can't walk, so it stands P2 next to P1
                import math as _m
                p2.x, p2.y = p1.x + 100.0, p1.y
                if hasattr(p2, "set_facing_angle"):
                    p2.set_facing_angle(_m.pi)
                yield from bot.wait(2)
            before = (str(p2.state), int(getattr(p2, "attacks_thrown", 0) or 0))
            yield [key]
            got = None
            for _ in range(40):
                if bot.L.get("paused"):
                    got = "PAUSED THE GAME"
                    break
                if str(p2.state) != before[0] and str(p2.state) not in ("walk", "idle"):
                    got = str(p2.state)
                    break
                yield []
            if got is None and mode_label == "coop" and not bot.L.get("paused"):
                got = "no pause (P2 on the apron)"
            checks[name] = got
            bot.note(f"P2 {name}: {got}")
            if bot.L.get("paused"):
                yield from bot.snap("paused_by_p2")
                yield from bot.press(pg.K_ESCAPE, after=20)
            yield from bot.wait(60)
        bot.result["p2_keys"] = checks
        yield from bot.snap("match")
        bad = [k for k, v in checks.items() if v is None or v == "PAUSED THE GAME"]
        if bad:
            raise BotFail(f"P2 keys did nothing or misfired: {', '.join(f'{k} -> {checks[k]}' for k in bad)}")
    return scenario


# Buttons the crawler leaves alone: they start matches (covered by the other scenarios), quit, delete
# or replace saves, or call the Claude CLI.
CRAWL_SKIP = ("quick_start", "pick_ring", "play", "watch", "start", "resume", "quit", "delete", "fed_new", "claude",
              "fed_back", "career_back_title", "ex_back_main", "challenge_title", "mitb_cashin",
              "ladder_hub_btn", "ladder_champ_btn", "induct_hof", "fed_switch_slot", "wiz_preset",
              "focus_input", "career_to_slots", "career_new_caw", "career_new_legend", "career_slot_focus",
              "ladder_pick", "fed_sim", "fed_advance", "fed_autobook")


def _enter(bot: Bot, screen: str):
    """From the title screen, go to one of the crawled screens."""
    pg = _pg()
    yield from bot.at("main", seconds=20)
    if screen in ("select", "type", "ring"):
        yield from bot.cursor_to("main_cursor", 0, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("select")
        if screen in ("type", "ring"):
            yield from bot.press(pg.K_RETURN)
            yield from bot.press(pg.K_RETURN)
            yield from bot.at("type")
        if screen == "ring":
            yield from bot.press(pg.K_RETURN)
            yield from bot.at("ring")
    elif screen == "ladder_select":
        yield from bot.cursor_to("main_cursor", 2, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=15)
        if bot.state != "ladder_select":
            yield from bot.cursor_to("hub_cursor", 1, pg.K_RIGHT)
            yield from bot.press(pg.K_RETURN, after=15)
        yield from bot.at("ladder_select")
    elif screen.startswith("career"):
        yield from bot.cursor_to("main_cursor", 1, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=15)
        yield from bot.at("career_slots")
        if screen == "career_hub":
            if "career_slot_resume=1" in bot.actions() or any(a.startswith("career_slot_resume") for a in bot.actions()):
                yield from bot.click_action("career_slot_resume", None)
            else:
                yield from bot.click_action("career_new_legend", 1)
                yield from bot.click_action("career_legend_pick", 0)
                yield from bot.click_action("career_legend_confirm")
            yield from bot.at("career_hub", "career_dilemma")
            if bot.state == "career_dilemma":
                yield from bot.click_action("career_dilemma_choice", 0)
            yield from bot.at("career_hub")
    elif screen.startswith("fed_tab"):
        yield from bot.cursor_to("main_cursor", 3, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=15)
        yield from bot.at("fed_hub")
        yield from bot.click_action("fed_tab", int(screen[-1]))


def _home(bot: Bot):
    """Back to the title screen with Esc (counts as a dead end if Esc can't get there)."""
    pg = _pg()
    for _ in range(6):
        if bot.state == "main":
            return
        if bot.state in ("entrance", "match"):
            raise BotFail(f"a menu button started a match ({bot.state})")
        yield from bot.press(pg.K_ESCAPE, after=15)
    if bot.state != "main":
        raise BotFail(f"Esc never got back to the title screen from '{bot.state}' (dead end)")


def menu_crawl():
    def scenario(bot: Bot):
        need_scratch()
        yield from bot.wait(30)
        screens = ["select", "type", "ring", "ladder_select", "career_slots", "career_hub"] + [f"fed_tab{i}" for i in range(6)]
        clicked, moved = 0, {}
        for scr in screens:
            yield from _enter(bot, scr)
            here = bot.state
            yield from bot.snap(scr)
            acts = [a for a in bot.actions() if not any(k in a.split("=")[0] for k in CRAWL_SKIP)]
            # one of each action (the first payload), so 36 wrestler cards don't take 36 clicks
            firsts, seen_names = [], set()
            for a in acts:
                nm = a.split("=")[0]
                if nm not in seen_names:
                    seen_names.add(nm)
                    firsts.append(a)
            bot.note(f"{scr}: clicking {len(firsts)} of {len(acts)} buttons: {firsts}")
            for a in firsts:
                nm, _, pay = a.partition("=")
                z = next((z for z in bot.zones() if z.action == nm and (not pay or str(z.payload) == pay)), None)
                if z is None:
                    continue
                yield from bot.click_action(nm, z.payload, after=12, required=False)
                clicked += 1
                if bot.state != here:
                    moved[f"{scr}:{a}"] = bot.state
                    yield from _home(bot)
                    yield from _enter(bot, scr)
            yield from _home(bot)
        bot.result.update(clicked=clicked, moved=moved)
        bot.note(f"clicked {clicked} buttons; {len(moved)} changed screen: {moved}")
    return scenario


def career_promo():
    """Career weekly promo: the angle scene plays and returns to the hub."""
    def scenario(bot: Bot):
        need_scratch()
        pg = _pg()
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.cursor_to("main_cursor", 1, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=15)
        yield from bot.at("career_slots")
        free = [a for a in bot.actions() if a.startswith("career_new_legend=")]
        if not free:
            raise BotFail("no empty career slot for a fresh career")
        yield from bot.click_action("career_new_legend", int(free[0].split("=")[1]))
        yield from bot.click_action("career_legend_pick", 0)
        yield from bot.click_action("career_legend_confirm")
        yield from bot.at("career_hub", "career_dilemma")
        yield from bot.click_action("career_tab", 0)
        acts = [a for a in bot.actions() if a.startswith("career_weekly_action")]
        bot.note(f"weekly actions: {acts}")
        if not acts:
            raise BotFail("no weekly actions on the career hub")
        for a in acts[:1]:                     # one action a week: the first promo
            nm, _, pay = a.partition("=")
            yield from bot.click_action(nm, pay, after=20)
            bot.note(f"{a} -> {bot.state}")
            if bot.state == "career_angle":
                yield from bot.wait(70)
                yield from bot.snap(f"angle_{pay}")
                yield from bot.until(lambda: bot.state != "career_angle", 40, "the angle to end")
                bot.note(f"angle ended -> {bot.state}")
    return scenario


def career_hub_shot():
    def scenario(bot: Bot):
        need_scratch()
        yield from bot.wait(30)
        yield from _enter(bot, "career_hub")
        for tab in range(5):
            yield from bot.click_action("career_tab", tab, after=20)
            yield from bot.snap(f"hub_tab{tab}")
    return scenario


def multi_menu(mode: str = "triple"):
    """WRC5.4: the multi-man modes are reached from the Exhibition type screen's second page, by mouse."""
    def scenario(bot: Bot):
        yield from bot.wait(30)
        yield from _enter(bot, "type")
        yield from bot.snap("type_page1")
        yield from bot.click_action("ex_type_page", 1, after=10)
        yield from bot.snap("type_page2")
        import exhibition3d as EX
        idx = next(i for i, m in enumerate(EX.MATCH_TYPES) if m[3] == mode)
        yield from bot.click_action("ex_pick_type", idx, after=15)
        yield from bot.at("ring")
        z = next(z for z in bot.zones() if z.action == "ex_pick_ring")
        yield from bot.click_action("ex_pick_ring", z.payload, after=20)
        yield from bot.until(lambda: bot.state in ("entrance", "match"), 20, "the match to start")
        bot.note(f"{mode}: {len(bot.sim.wrestlers)} wrestlers, {bot.sim.match_mode}")
        for w in bot.sim.wrestlers:
            w.control = "CPU"
        yield from watch_match(bot, 900, mode, auto=True, shots=True)
    return scenario


def setup_toolbar():
    """WRC3: the setup toolbar's control-mode and Rumble-size buttons change what the match uses."""
    def scenario(bot: Bot):
        yield from bot.wait(30)
        yield from _enter(bot, "type")
        seen = []
        for _ in range(4):
            yield from bot.click_action("ex_cycle_ctrl", after=8)
            seen.append(bot.L["ex_control_mode"])
        yield from bot.click_action("ex_cycle_ctrl", after=8)     # back round to 1P_2P for the shot
        yield from bot.click_action("ex_cycle_rumble", after=8)
        size = bot.L["ex_rumble_size_idx"]
        yield from bot.snap("toolbar")
        bot.note(f"control modes cycled: {seen}; rumble size index now {size}")
        if seen != ["1P_2P", "2P_COOP_TAG", "CPU_CPU", "1P_CPU"]:
            raise BotFail(f"control mode button cycled {seen}")
        if size != 2:
            raise BotFail(f"Rumble size index {size}, expected 2 (30-man)")
    return scenario


def header_shots():
    """Screens with a back button in the header band (WRC3: the button covered the title)."""
    def scenario(bot: Bot):
        pg = _pg()
        need_scratch()
        yield from bot.wait(30)
        yield from _enter(bot, "ladder_select")
        yield from bot.snap("ladder_select")
        yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("ladder_hub", "ladder_champ")
        yield from bot.snap(bot.state)
        yield from _home(bot)
        yield from _enter(bot, "career_slots")
        yield from bot.snap("career_slots")
        for act in ("career_new_legend", "career_new_caw"):
            z = next((z for z in bot.zones() if z.action == act), None)
            if z is not None:
                yield from bot.click_action(act, z.payload, after=20)
                yield from bot.snap(f"{act}_{bot.state}")
                yield from bot.press(pg.K_ESCAPE, after=20)
                if bot.state != "career_slots":
                    yield from _home(bot)
                    yield from _enter(bot, "career_slots")
        yield from _home(bot)
    return scenario


def career_match():
    """One Career TV match from the hub to the recap and back."""
    def scenario(bot: Bot):
        pg = _pg()
        need_scratch()
        yield from bot.wait(30)
        yield from _enter(bot, "career_hub")
        yield from bot.click_action("career_tab", 0)
        yield from bot.click_action("career_play_match", after=20)
        yield from watch_match(bot, 600, "career match", auto=True, shots=True)
        yield from bot.press(pg.K_RETURN, after=30)
        yield from bot.until(lambda: bot.state in ("career_recap", "career_angle"), 20, "the recap")
        if bot.state == "career_angle":
            yield from bot.until(lambda: bot.state != "career_angle", 40, "the angle to end")
        yield from bot.snap(bot.state)
        bot.note(f"after the match: {bot.state}")
    return scenario


def fed_shots():
    def scenario(bot: Bot):
        need_scratch()
        yield from bot.wait(30)
        for tab in range(6):
            yield from _enter(bot, f"fed_tab{tab}")
            bot.L["menu"].mouse_pos = (-1, -1)
            yield from bot.wait(10)
            yield from bot.snap(f"fed_tab{tab}")
            yield from _home(bot)
    return scenario


def career_gym():
    """CM-2: buy a stat, equip a perk, hire a manager, cycle the finisher; check what each costs and does."""
    def scenario(bot: Bot):
        need_scratch()
        yield from bot.wait(30)
        yield from _enter(bot, "career_hub")
        yield from bot.click_action("career_tab", 1, after=15)
        cs = bot.L["career_store"]
        st = cs.state
        def snap_state():
            return dict(sp=st.sp, cash=st.cash, ovr=st.ovr, perks=list(st.equipped_perks),
                        manager=getattr(st, "manager_id", getattr(st, "manager", None)), fin=st.finisher)
        steps = {}
        for act in ("career_upgrade_attr", "career_toggle_perk", "career_hire_manager", "career_cycle_finisher"):
            z = next((z for z in bot.zones() if z.action == act and str(z.payload).lower() not in ("none", "solo")), None)                 or next((z for z in bot.zones() if z.action == act), None)
            if z is None:
                steps[act] = "no button"
                continue
            before = snap_state()
            yield from bot.click_action(act, z.payload, after=15)
            after = snap_state()
            steps[f"{act}={z.payload}"] = {k: (before[k], after[k]) for k in before if before[k] != after[k]} or "no change"
        yield from bot.snap("gym")
        bot.result["gym"] = steps
        for k, v in steps.items():
            bot.note(f"{k}: {v}")
    return scenario


def multiman(mode: str):
    """WRC3.2: a multi-man mode no menu offers yet (WRC5.4), started through the game's own new_match and
    played CPU vs CPU in the real window to a finish."""
    def scenario(bot: Bot):
        yield from bot.wait(30)
        yield from bot.at("main")
        bot.L["new_match"]("hogan", "undertaker", mode=mode, cpu_only=True)
        en = bot.L.get("entrance")
        yield [("state", "entrance" if (en is not None and not en.done) else "match")]
        yield from bot.wait(5)
        bot.note(f"{mode}: {len(bot.sim.wrestlers)} wrestlers, sim mode {bot.sim.match_mode}")
        yield from watch_match(bot, 900, mode, auto=True, shots=True)
    return scenario


class VirtualPad:
    """WRC11: a controller the game polls like a real one (axes, D-pad, rumble)."""

    def __init__(self):
        self.axes = [0.0] * 6
        self.hat = (0, 0)
        self.rumbles: list = []
        self.polls = 0

    def get_init(self): return True
    def init(self): pass
    def get_name(self): return "WRC11 virtual pad"
    def get_instance_id(self): return 0
    def get_numaxes(self): return 6
    def get_numhats(self): return 1
    def get_numbuttons(self): return 12
    def get_button(self, i): return False
    def get_hat(self, i): return self.hat
    def stop_rumble(self): pass

    def get_axis(self, i):
        self.polls += 1
        return self.axes[i]

    def rumble(self, lo, hi, ms):
        self.rumbles.append((round(lo, 2), round(hi, 2), int(ms)))
        return True


def _toward_opponent(bot: Bot):
    """The stick direction (screen-relative, like a player's thumb) that walks P1 at the nearest foe."""
    from render3d.sim_bridge import stick_to_sim
    sim, director = bot.sim, bot.L.get("director")
    ws = [w for w in getattr(sim, "wrestlers", ()) if getattr(w, "role", "active") == "active"]
    me = next((w for w in ws if getattr(w, "control", "") == "P1"), None)
    foes = [w for w in ws if w is not me]
    if me is None or not foes or director is None:
        return 0.0, 0.0, 999.0
    foe = min(foes, key=lambda w: math.hypot(w.x - me.x, w.y - me.y))
    dx, dy = foe.x - me.x, foe.y - me.y
    dist = math.hypot(dx, dy)
    best, bd = (0.0, 0.0), -9.0
    for k in range(16):
        a = k * math.pi / 8
        sx, sy = math.cos(a), math.sin(a)
        gx, gy = stick_to_sim(sx, sy, director.cam)
        d = (gx * dx + gy * dy) / max(1e-6, dist * math.hypot(gx, gy))
        if d > bd:
            best, bd = (sx, sy), d
    return best[0], best[1], dist


def _play_to_result(bot: Bot, act, cap_s: float):
    """P1 fights through the bot's own inputs (act(frame, near) -> actions) until the match is decided."""
    yield from bot.at("entrance", "match", seconds=20)
    if bot.state == "entrance":
        yield from bot.wait(60)
        yield from act("skip", False)
        yield from bot.at("match", seconds=15)
    foe0 = None
    import time as _t
    t_cap = _t.perf_counter() + cap_s           # real seconds (WRC15)
    i = -1
    while True:
        i += 1
        if _t.perf_counter() > t_cap:
            raise BotFail(f"no result after {cap_s:.0f}s")
        if bot.state != "match":
            raise BotFail(f"left the match to '{bot.state}' before a result")
        m = bot.sim.match
        if getattr(m, "is_victory", False):
            break
        if foe0 is None:
            foe0 = [w for w in bot.sim.wrestlers if getattr(w, "control", "") != "P1"]
        yield from act(i, True)
    w = getattr(bot.sim.match, "winner", None)
    bot.result["winner"] = getattr(w, "name", None)
    bot.result["p1_won"] = getattr(w, "control", "") == "P1"
    bot.result["foe_damage"] = round(max(float(getattr(f, "damage", 0.0)) for f in foe0), 1)
    bot.note(f"result: {bot.result['winner']} (P1 won: {bot.result['p1_won']}, foe damage {bot.result['foe_damage']})")
    yield from bot.wait_s(2.5)              # the result screen takes input after 1.5 s (real time)
    yield from bot.snap("result")


def rumble_mode(players: int):
    """WRC22: title > ROYAL RUMBLE with 1-4 players (P3 / P4 on virtual controllers): pick, start, and each
    player's button reaches his own wrestler; the pause menu's restart keeps the players."""
    def scenario(bot: Bot):
        pg = _pg()
        import exhibition3d as EX
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.snap("title")
        pads = [VirtualPad() for _ in range(max(0, players - 2))]
        for i, p in enumerate(pads):
            p.get_instance_id = lambda i=i: 100 + i
        hub = bot.L["mp_hub"]
        hub.pads, hub.refresh_pads = pads, (lambda: pads)
        yield from bot.cursor_to("main_cursor", [t[2] for t in EX.TITLE_TILES].index("rumble"), pg.K_DOWN)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("rumble_select")
        yield from bot.press(getattr(pg, f"K_{players}"))
        for i in range(players):
            yield from bot.press(pg.K_RIGHT)
            if i == players - 1:
                yield from bot.snap("select")
            yield from bot.press(pg.K_RETURN)
        yield from bot.at("ring")
        yield from bot.snap("ring")
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("entrance", "match", seconds=20)
        if bot.state == "entrance":
            yield from bot.wait(60)
            yield from bot.press(pg.K_ESCAPE, after=20)
            yield from bot.at("match", seconds=15)
        want = [f"P{i + 1}" for i in range(players)]
        for round_ in ("match", "restart"):
            yield from bot.wait_s(2.0)
            got = sorted(w.control for w in bot.sim.wrestlers if w.control != "CPU")
            if got != want:
                raise BotFail(f"{round_}: players {got}, expected {want}")
            yield from bot.snap(round_)
            for who in want:
                me = next(w for w in bot.sim.wrestlers if w.control == who)
                hit = False
                for _ in range(12):                      # he may be mid-stagger from somebody's punch
                    if who in ("P1", "P2"):
                        yield [pg.K_z if who == "P1" else pg.K_u]
                    else:
                        pg.event.post(pg.event.Event(pg.JOYBUTTONDOWN, button=0, joy=int(who[1]) - 3,
                                                     instance_id=97 + int(who[1])))
                    for _ in range(25):
                        hit = hit or str(me.state) == "punch"
                        yield []
                    if hit:
                        break
                bot.note(f"{round_}: {who} punch {'landed on his own wrestler' if hit else 'never came'}")
                if not hit:
                    raise BotFail(f"{round_}: {who}'s punch button did nothing ({me.state})")
            if round_ == "match":
                yield from bot.press(pg.K_ESCAPE, after=20)
                yield from bot.snap("pause")
                yield from bot.press(pg.K_UP)            # QUIT is last, RESTART above it
                yield from bot.press(pg.K_UP)
                yield from bot.press(pg.K_RETURN, after=30)
                yield from bot.at("match", seconds=15)
        yield from bot.press(pg.K_ESCAPE, after=20)
        yield from bot.press(pg.K_UP)
        yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("rumble_select")
        yield from bot.press(pg.K_ESCAPE)
        yield from bot.at("main")
    return scenario


def two_pads():
    """WRC22: 1P vs 2P with two controllers: each pad's button reaches only its own wrestler."""
    def scenario(bot: Bot):
        pg = _pg()
        pads = [VirtualPad(), VirtualPad()]
        for i, p in enumerate(pads):
            p.get_instance_id = lambda i=i: 100 + i
        yield from bot.wait(30)
        yield from bot.at("main")
        hub = bot.L["mp_hub"]
        hub.pads, hub.refresh_pads = pads, (lambda: pads)
        for _ in range(4):
            if bot.L.get("ex_control_mode") == "1P_2P":
                break
            yield from bot.press(pg.K_F8, after=6)
        for screen in ("select", "select", "type", "ring"):
            yield from bot.press(pg.K_RETURN)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("entrance", "match", seconds=20)
        if bot.state == "entrance":
            yield from bot.press(pg.K_ESCAPE, after=20)
            yield from bot.at("match")
        yield from bot.wait_s(2.0)
        sim, sent = bot.sim, []
        orig = sim.push_edge
        sim.push_edge = lambda player, btn, *a, **k: (sent.append((player, btn)), orig(player, btn, *a, **k))[1]
        for i in (0, 1):
            sent.clear()
            pg.event.post(pg.event.Event(pg.JOYBUTTONDOWN, button=0, joy=i, instance_id=100 + i))
            yield from bot.wait(60)
            bot.note(f"pad {i + 1} A -> {sent}")
            if [p for p, _ in sent] != [f"P{i + 1}"]:
                raise BotFail(f"pad {i + 1}'s button went to {sent}")
    return scenario


def ladder_screens():
    """WRC22: the Title Ladder's select, hub (scrolled both ways, late in a run) and first bout."""
    def scenario(bot: Bot):
        pg = _pg()
        need_scratch()
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.cursor_to("main_cursor", 2, pg.K_DOWN)
        yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("ladder_select")
        yield from bot.press(pg.K_RIGHT)
        yield from bot.snap("select")
        yield from bot.press(pg.K_RETURN, after=20)
        yield from bot.at("ladder_hub")
        yield from bot.snap("hub_start")
        yield from bot.click_action("ladder_scroll", 6)
        yield from bot.press(pg.K_UP)
        yield from bot.snap("hub_scrolled")
        run_obj = bot.L["store"].active_run
        if bot.L["menu"]._ladder_window(run_obj)[0] != 7:
            raise BotFail("the ladder did not scroll by the button and the key")
        run_obj.current_idx = run_obj.total_rungs - 1
        for r in run_obj.rungs[:-1]:
            r.update(completed=True, stars=3.5)
        yield from bot.wait(10)
        yield from bot.snap("hub_final")
        run_obj.current_idx = 2
        for r in run_obj.rungs[2:]:
            r.update(completed=False, stars=0.0)
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("ring")
        yield from bot.snap("ring")
        yield from bot.press(pg.K_RETURN)
        yield from bot.at("entrance", "match", seconds=20)
        yield from bot.wait(30)
        yield from bot.press(pg.K_ESCAPE, after=20)
        yield from bot.at("match", seconds=15)
        yield from bot.wait_s(3.0)
        yield from bot.snap("bout")
        if bot.sim.match_mode != "STEEL CAGE":
            raise BotFail(f"match 3 should be a cage match, got {bot.sim.match_mode}")
    return scenario


def pad_match():
    """WRC11 gate: a controller-only player goes from the title screen to a match result and back."""
    def scenario(bot: Bot):
        import exhibition3d as EX
        pad = VirtualPad()
        yield [("pad", pad)]
        yield from bot.wait(30)
        yield from bot.at("main")
        for _ in range(12):                                   # D-pad to EXHIBITION
            if int(bot.L.get("main_cursor", -1)) == 0:
                break
            yield [("hat", 0, 1)]
            yield from bot.wait(4)
        yield from bot.press(("joy", 0))
        yield from bot.at("select")
        yield from bot.press(("joy", 0))
        yield from bot.press(("joy", 0))
        yield from bot.at("type")
        idx = [m[3] for m in EX.MATCH_TYPES].index("singles")
        for _ in range(20):
            if int(bot.L.get("type_cursor", -1)) == idx:
                break
            yield [("hat", 1, 0)]
            yield from bot.wait(4)
        yield from bot.press(("joy", 0))
        yield from bot.at("ring")
        yield from bot.press(("joy", 0))
        moves = []

        def act(i, live):
            if i == "skip":
                yield [("joy", 1)]                           # B: skip the entrances
                return
            if not moves:                                     # the player's own bindings (controls.json)
                moves.extend(bot.sim.bindings.gamepad[a] for a in ("A", "X", "B", "Y"))
            sx, sy, dist = _toward_opponent(bot)
            pad.axes[0], pad.axes[1] = (sx, sy) if dist > 34 else (0.0, 0.0)
            yield [("joy", moves[(i // 6) % len(moves)])] if dist < 150 and i % 6 == 0 else []
        yield from _play_to_result(bot, act, cap_s=420)
        bot.result["axis_polls"] = pad.polls
        bot.result["rumbles"] = len(pad.rumbles)
        pad.axes[0] = pad.axes[1] = 0.0
        yield from bot.press(("joy", 1), after=30)            # B: back to the menus
        yield from bot.until(lambda: bot.state not in ("match", "entrance"), 10, "a menu after the result")
        bot.result["left_to"] = bot.state
    return scenario


def kbm_match():
    """WRC11 gate: keyboard and mouse: menus by mouse, the match on the keyboard, results by mouse."""
    def scenario(bot: Bot):
        pg = _pg()
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.click_action("main_tile", 0)
        yield from bot.at("select")
        yield from bot.click_action("ex_cycle_wrestler", (1, 1))
        yield from bot.click_action("ex_nav", "type")
        yield from bot.at("type")
        yield from bot.click_action("ex_pick_type", 0)
        yield from bot.at("ring")
        yield from bot.click_action("ex_pick_ring", 1)
        moves = []

        def act(i, live):
            if i == "skip":
                yield [pg.K_ESCAPE]
                return
            if not moves:
                moves.extend(bot.sim.bindings.p1_keys[a][0] for a in ("A", "X", "B", "Y"))
            sx, sy, dist = _toward_opponent(bot)
            held = set()
            if dist > 34:
                if sx > 0.38: held.add(pg.K_d)
                if sx < -0.38: held.add(pg.K_a)
                if sy > 0.38: held.add(pg.K_s)
                if sy < -0.38: held.add(pg.K_w)
            out = [("hold", held)]
            if dist < 150 and i % 6 == 0:
                out.append(moves[(i // 6) % len(moves)])
            yield out
        yield from _play_to_result(bot, act, cap_s=420)
        yield [("hold", ())]
        acts = bot.actions()
        bot.result["result_buttons"] = [a for a in acts if a.startswith("after_")]
        yield from bot.click_action("after_back", after=30)
        yield from bot.until(lambda: bot.state not in ("match", "entrance"), 10, "a menu after clicking the result button")
        bot.result["left_to"] = bot.state
    return scenario


def create_wrestler(mode: str = "singles"):
    """WRC13 gate: main menu > ROSTER > CREATE WRESTLER (typed name, a body), restyle them, then play
    `mode` as them from the Exhibition select to a result. Run with FPSPW_ROSTER_DIR set (the gate does)."""
    def scenario(bot: Bot):
        import exhibition3d as EX
        import roster as RO
        pg = _pg()
        yield from bot.wait(30)
        yield from bot.at("main")
        roster_tile = [t[2] for t in EX.TITLE_TILES].index("roster")
        yield from bot.click_action("main_tile", roster_tile)
        yield from bot.at("roster")
        scr = bot.L["roster_screen"]
        yield from bot.press(pg.K_UP)
        yield from bot.press(pg.K_UP)                         # list row 0: + CREATE WRESTLER
        yield from bot.press(pg.K_RETURN)
        yield [("text", "Iron Duke")]
        yield from bot.wait(4)
        for _ in range(3):
            yield from bot.press(pg.K_RIGHT)                  # a different body
        yield from bot.snap("roster_create")
        yield from bot.press(pg.K_RETURN, after=20)
        cid = scr.selected()
        if not cid or not cid.startswith("caw_"):
            raise BotFail(f"no created wrestler selected after CREATE ({cid})")
        bot.result["created"] = cid
        bot.result["base"] = RO.ROSTER_BY_ID[cid].get("base_legend")
        for _ in range(5):
            yield from bot.press(pg.K_DOWN)                   # NAME > NICKNAME > ALIGN > FINISHER > TYPE > ATTIRE
        for _ in range(3):
            yield from bot.press(pg.K_RIGHT)                  # a new attire colour
        bot.result["attire"] = list(RO.ROSTER_BY_ID[cid].get("attire_rgb") or ())
        yield from bot.wait(20)
        yield from bot.snap("roster_fields")
        yield from bot.press(pg.K_ESCAPE)
        yield from bot.press(pg.K_ESCAPE, after=20)
        yield from bot.at("main", seconds=60)                 # portraits for the new wrestler render on the way out
        yield from bot.snap("title_with_roster")
        yield from bot.click_action("main_tile", 0)
        yield from bot.at("select")
        legends = bot.L["legends"]
        idx = next((i for i, e in enumerate(legends) if e["id"] == cid), None)
        if idx is None:
            raise BotFail("the created wrestler is not on the Exhibition select")
        for _ in range(len(legends)):
            if legends[int(bot.L.get("p1_pick", 0)) % len(legends)]["id"] == cid:
                break
            yield from bot.click_action("ex_cycle_wrestler", (0, -1))
        if legends[int(bot.L.get("p1_pick", 0)) % len(legends)]["id"] != cid:
            raise BotFail("could not pick the created wrestler")
        yield from bot.snap("select_created")
        yield from bot.click_action("ex_nav", "type")
        yield from bot.at("type")
        idx_t = [m[3] for m in EX.MATCH_TYPES].index(mode)
        yield from bot.click_action("ex_pick_type", idx_t)
        yield from bot.at("ring", "tag_partners", seconds=10)
        while bot.state == "tag_partners":
            yield from bot.press(pg.K_RETURN, after=10)
        yield from bot.at("ring")
        yield from bot.click_action("ex_pick_ring", 1)
        shots = [0]

        def act(i, live):
            if i == "skip":
                yield [pg.K_ESCAPE]
                return
            if i in (240, 900):
                shots[0] += 1
                yield [("shot", str(bot.out_dir / f"{bot.name.replace(':', '_')}_match{shots[0]}.png"))]
                return
            yield []
        yield from bot.at("entrance", "match", seconds=20)
        for w in bot.sim.wrestlers:
            if getattr(w, "control", "") == "P1":
                w.control = "CPU"                             # let the CPU fight for the created wrestler
        bot.result["in_match"] = [w.roster_id for w in bot.sim.wrestlers]
        yield from _play_to_result(bot, act, cap_s=900)
        yield from bot.press(pg.K_ESCAPE, after=30)
        yield from bot.until(lambda: bot.state not in ("match", "entrance"), 10, "a menu after the result")
    return scenario


def menus_fresh():
    """WRC13 gate: SETTINGS, CONTROLS and ROSTER open straight from the title screen (before any
    match: SETTINGS used to crash there, the loop treated it as a match screen) and come back."""
    def scenario(bot: Bot):
        import exhibition3d as EX
        pg = _pg()
        tiles = [t[2] for t in EX.TITLE_TILES]
        yield from bot.wait(30)
        yield from bot.at("main")
        yield from bot.click_action("main_tile", tiles.index("settings"))
        yield from bot.at("settings")
        yield from bot.wait(20)
        yield from bot.snap("settings")
        rows = bot.L["settings_screen"].rows() if hasattr(bot.L["settings_screen"], "rows") else []
        ci = next((i for i, r in enumerate(rows) if (r.get("key") if isinstance(r, dict) else None) == "controls"), None)
        if ci is not None:
            bot.L["settings_screen"].cursor = ci
            yield from bot.press(pg.K_RETURN, after=20)
            yield from bot.at("controls")
            yield from bot.snap("controls")
            yield from bot.press(pg.K_ESCAPE, after=20)
            yield from bot.at("settings")
        bot.result["controls_opened"] = ci is not None
        yield from bot.press(pg.K_ESCAPE, after=20)
        yield from bot.at("main")
        yield from bot.click_action("main_tile", tiles.index("roster"))
        yield from bot.at("roster")
        yield from bot.wait(20)
        yield from bot.snap("roster")
        yield from bot.press(pg.K_ESCAPE, after=20)
        yield from bot.at("main", seconds=30)
        bot.result["ok"] = True
        yield ["quit"]
    return scenario


SCENARIOS: dict = {"pad_match": lambda: pad_match(), "kbm_match": lambda: kbm_match(),
                   "menus_fresh": lambda: menus_fresh(),
                   **{f"create_wrestler:{m}": (lambda m=m: create_wrestler(m)) for m in ("singles", "tag")},
                   "career_gym": lambda: career_gym(),
                   **{f"multi_menu:{m}": (lambda m=m: multi_menu(m)) for m in ("triple", "fatal4", "chamber", "survivor", "wargames")},
                   **{f"multi:{m}": (lambda m=m: multiman(m)) for m in ("triple", "fatal4", "chamber", "survivor", "wargames")}, "fed_shots": lambda: fed_shots(), "career_match": lambda: career_match(), "header_shots": lambda: header_shots(), "setup_toolbar": lambda: setup_toolbar(), "discover": lambda: discover, "menu_crawl": lambda: menu_crawl(), "career_promo": lambda: career_promo(),
                   "career_hub_shot": lambda: career_hub_shot(),
                   "ladder": lambda: title_ladder(), "ladder_screens": lambda: ladder_screens(), "2p:pads": lambda: two_pads(),
                   **{f"rumble_mode:{k}": (lambda k=k: rumble_mode(k)) for k in (1, 2, 3, 4)},
                   "career_year": lambda: career_year(),
                   "federation_year": lambda: federation_year(),
                   "2p:versus": lambda: two_player("versus"),
                   "2p:coop": lambda: two_player("coop")}
for _r in ("nodq", "ko_only", "sub_only", "two_of_three", "iron_man", "finisher_start"):
    SCENARIOS[f"rules:{_r}"] = (lambda r=_r: exhibition("singles", cap_s=600.0, rule=r))
for _m in ("singles", "tag", "rumble", "cage", "ladder", "nodq", "lms", "fca", "hiac"):
    SCENARIOS[f"exhibition:{_m}"] = (lambda m=_m: exhibition(m, cap_s=900.0 if m == "rumble" else 480.0))


# ------------------------------------------------------------------------------------------------
def _count_presentation() -> dict:
    """Count what the presentation layer did during the run: sounds asked for (muted, but still
    called), instant replays, commentary lines and impact effects. Evidence for the truth table."""
    seen: dict = {"sounds": {}, "replays": {}, "commentary": {}, "vfx": {}}

    def bump(kind, key):
        seen[kind][key] = seen[kind].get(key, 0) + 1

    def wrap(cls, meth, kind, keyf, only_true=False):
        orig = getattr(cls, meth)

        def w(self, *a, **k):
            r = orig(self, *a, **k)
            if not only_true or r:
                bump(kind, keyf(a, k))
            return r
        setattr(cls, meth, w)

    seen["music"] = {}
    try:
        import audio3d as _A
        _orig_music, _last = _A.music, [None]

        def music(scene, *a, **k):              # counts each change of scene (title, menu, entrance, victory)
            if scene and scene != _last[0]:
                bump("music", str(scene))
            _last[0] = scene
            return _orig_music(scene, *a, **k)
        _A.music = music
    except Exception:
        pass
    try:
        import sfx as _S
        wrap(_S.SoundBank, "play", "sounds", lambda a, k: str(a[0] if a else k.get("name")))
    except Exception:
        pass
    try:
        from render3d import replay3d as _R
        wrap(_R.InstantReplay3D, "trigger", "replays", lambda a, k: str(a[0] if a else k.get("label", "INSTANT REPLAY")), True)
    except Exception:
        pass
    try:
        import commentary as _C
        wrap(_C.CommentaryEngine, "trigger", "commentary", lambda a, k: str(a[0] if a else k.get("event_key")))
    except Exception:
        pass
    try:
        from render3d import impact_vfx as _V
        for m in [m for m in dir(_V.ImpactVFXManager) if m.startswith("spawn_")]:
            wrap(_V.ImpactVFXManager, m, "vfx", (lambda mm: (lambda a, k: mm))(m))
    except Exception:
        pass
    return seen


def run_one(name: str, out_dir: Path) -> dict:
    """Run one scenario in this process (the game loop needs a fresh pygame each time)."""
    sys.path.insert(0, str(ROOT / "src"))
    os.chdir(str(ROOT))
    os.environ.setdefault("SDL_VIDEO_WINDOW_POS", "-4000,40")     # off screen, still rendered
    if not os.environ.get("PLAYBOT_SOUND"):
        os.environ["SDL_AUDIODRIVER"] = "dummy"                    # muted (set PLAYBOT_SOUND=1 to hear it);
                                                                   # the player's volume settings are untouched
    import exhibition3d as EX
    import match_manager as MM
    _fin = MM.MatchManager.finalize_victory

    def finalize_victory(self, winner, loser, banner, *a, **k):     # keep how the match ended
        self._bot_reason = k.get("reason", a[3] if len(a) > 3 else "")
        self._bot_banner = banner
        return _fin(self, winner, loser, banner, *a, **k)
    MM.MatchManager.finalize_victory = finalize_victory
    seen = _count_presentation()
    bot = Bot(SCENARIOS[name](), out_dir, name)
    t0 = time.perf_counter()
    try:
        EX.run(0, bot=bot)
    except SystemExit:
        pass
    except Exception:
        bot.error = "game raised: " + traceback.format_exc(limit=8)
    if bot.error is None and not bot.result.get("ok"):
        bot.error = f"game loop ended early on screen '{bot.state}'"
    bot.result["seen"] = {k: dict(sorted(v.items(), key=lambda kv: -kv[1])) for k, v in seen.items()}
    bot.result.update(ok=bot.error is None, error=bot.error, log=bot.log, shots=bot.shots,
                      wall_s=round(time.perf_counter() - t0, 1))
    return bot.result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scenarios", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "screenshots" / "playbot"))
    ap.add_argument("--json", default=None)
    ap.add_argument("--one", default=None, help=argparse.SUPPRESS)      # child process: run this one
    a = ap.parse_args()
    if a.list:
        print("\n".join(SCENARIOS))
        return 0
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.one:
        res = run_one(a.one, out)
        print("PLAYBOT_RESULT " + json.dumps(res))
        return 0 if res["ok"] else 1
    names = list(SCENARIOS) if a.all else a.scenarios
    results = []
    for n in names:
        if n not in SCENARIOS:
            print(f"unknown scenario {n}; --list shows them")
            return 2
        p = subprocess.run([sys.executable, __file__, "--one", n, "--out", str(out)],
                           capture_output=True, text=True, cwd=str(ROOT))
        line = next((l for l in p.stdout.splitlines() if l.startswith("PLAYBOT_RESULT ")), None)
        res = json.loads(line[len("PLAYBOT_RESULT "):]) if line else {
            "scenario": n, "ok": False, "error": f"process exit {p.returncode}: {(p.stderr or p.stdout)[-1500:]}"}
        results.append(res)
        tag = "ok  " if res["ok"] else "FAIL"
        extra = f"{res.get('winner')} in {res.get('game_minutes')} game min, left to {res.get('left_to')}" if res["ok"] \
            else (res.get("error") or "")[-400:]
        print(f"{tag} {n:24s} {extra}", flush=True)
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1), encoding="utf-8")
    bad = [r for r in results if not r["ok"]]
    print(f"\n{len(results) - len(bad)}/{len(results)} scenarios passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
