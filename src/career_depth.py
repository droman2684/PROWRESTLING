"""WRC12.3 Career depth: storylines, injuries, contracts and a visible championship path.

All state lives in CareerState.depth (a plain dict, saved with the career), so older saves load with
an empty one and fill in on the next week. The career code calls:

  after_match(st, won, damage_taken, mode, stars)   after every Career match (played or simmed)
  weekly(st, rng)                                   when the calendar moves on
  injury_mods(st)                                   attribute penalties while working hurt
  title_path(st)                                    the steps from here to a championship
"""
from __future__ import annotations

import random
from typing import Any

# --- injuries -----------------------------------------------------------------------------------
INJURIES = {            # body area -> (names, weeks range, attribute hits)
    "head": (("CONCUSSION", "BROKEN NOSE"), (2, 4), {"toughness": -6, "charisma": -2}),
    "torso": (("CRACKED RIBS", "TORN PEC", "HERNIATED DISC"), (2, 6), {"strength": -7, "grappling": -5}),
    "legs": (("SPRAINED ANKLE", "TORN MENISCUS", "BAD KNEE"), (2, 6), {"speed": -8, "aerial": -6}),
}
HARD_MODES = {"nodq", "lms", "fca", "cage", "hiac", "ladder", "hardcore"}

# --- contracts ----------------------------------------------------------------------------------
CONTRACT_WEEKS = (26, 52)          # a deal runs 26-52 weeks
OFFER_WEEKS_LEFT = 2               # offers arrive with this many weeks left

# --- storylines ---------------------------------------------------------------------------------
# Each arc: beats in order. A beat completes when its test passes on a match result:
#   ("win", n)        win n of the matches while the beat is open
#   ("streak", n)     reach a win streak of n
#   ("beat_rival", 1) beat the current rival
#   ("ppv_win", 1)    win on a PPV
# A beat that is open too long (patience matches) fails and the arc ends (a different ending headline).
STORYLINES = (
    {"id": "underdog", "title": "THE UNDERDOG RUN", "when": lambda st: st.overness < 45,
     "beats": (("win", 2, "{me} STUNS THE LOCKER ROOM WITH BACK-TO-BACK WINS!"),
               ("streak", 4, "{me} IS ON A FOUR-MATCH TEAR. THE FANS ARE BELIEVING!"),
               ("ppv_win", 1, "THE UNDERDOG DOES IT ON PAY-PER-VIEW! {me} IS FOR REAL!")),
     "reward": {"overness": 12, "rank": 3, "sp": 3}, "fail": "THE UNDERDOG RUN IS OVER FOR {me}... FOR NOW."},
    {"id": "grudge", "title": "SETTLING THE SCORE", "when": lambda st: st.rivalry is not None,
     "beats": (("beat_rival", 1, "{me} GETS ONE BACK ON {rival}!"),
               ("win", 2, "{me} REFUSES TO LET {rival} GET INSIDE THEIR HEAD!"),
               ("ppv_win", 1, "{me} ENDS IT WITH {rival} ON THE BIGGEST STAGE!")),
     "reward": {"overness": 10, "rank": 2, "cash": 1500}, "fail": "{rival} HAS {me}'S NUMBER. THE FEUD COOLS."},
    {"id": "monster", "title": "THE MONSTER ON THE HUNT", "when": lambda st: st.attrs.get("strength", 0) >= 78,
     "beats": (("streak", 3, "NOBODY CAN STOP {me}! THREE STRAIGHT DESTRUCTIONS!"),
               ("win", 3, "{me} LEAVES A TRAIL OF BODIES. WHO IS NEXT?"),
               ("ppv_win", 1, "{me} FEASTS ON PAY-PER-VIEW. THE MONSTER WANTS GOLD!")),
     "reward": {"overness": 9, "rank": 4, "sp": 2}, "fail": "{me} HAS BEEN SLAIN. THE AURA IS GONE."},
    {"id": "redemption", "title": "THE ROAD TO REDEMPTION", "when": lambda st: st.losses > st.wins,
     "beats": (("win", 1, "{me} SNAPS OUT OF THE SLUMP!"),
               ("win", 2, "{me} STRINGS TOGETHER WINS. THE OLD FIRE IS BACK!"),
               ("streak", 3, "REDEMPTION! {me} IS ROLLING AGAIN!")),
     "reward": {"overness": 8, "rank": 2, "cash": 1000}, "fail": "THE SLUMP CONTINUES FOR {me}."},
    {"id": "gold", "title": "CHASING GOLD", "when": lambda st: not st.titles_held(),
     "beats": (("win", 2, "{me} MAKES A STATEMENT IN THE TITLE PICTURE!"),
               ("streak", 3, "{me} DEMANDS A CHAMPIONSHIP MATCH!"),
               ("ppv_win", 1, "{me} TAKES THE BIG WIN AND THE TITLE SHOT THAT COMES WITH IT!")),
     "reward": {"overness": 8, "rank": 5, "title_shot": True}, "fail": "THE TITLE PICTURE MOVES ON WITHOUT {me}."},
)
STORY_BY_ID = {s["id"]: s for s in STORYLINES}
PATIENCE = 5                         # matches a beat may stay open

# WRC19.3: Choice-driven mid-arc storyline beats surfaced when beat 1 completes
STORY_DILEMMAS: dict[str, dict[str, Any]] = {
    "underdog": {
        "title": "STORYLINE CROSSROADS: THE UNDERDOG'S NEXT MOVE",
        "body": "The crowd is buzzing behind {me}'s surprise run! A Hall of Fame veteran offers to corner you — or you can stand completely alone.",
        "choices": [
            {"label": "ACCEPT VETERAN MENTORSHIP (+3 SP, +10 FACE, +6 OVERNESS)", "story_choice": "mentor",
             "sp": 3, "align": 10, "overness": 6,
             "headline": "THE LOCKER ROOM RALLIES BEHIND {me} AS A LEGEND STEPS INTO THEIR CORNER!"},
            {"label": "WALK ALONE & CALL OUT THE TOP DOG (+$2,000, +10 OVERNESS, +15 HEAT)", "story_choice": "lone_wolf",
             "cash": 2000, "overness": 10, "heat": 15, "align": -4,
             "headline": "{me} DECLARES THEY NEED NOBODY — CALLING OUT THE ENTIRE ROSTER!"},
        ],
    },
    "grudge": {
        "title": "STORYLINE CROSSROADS: ESCALATE THE BLOOD FEUD",
        "body": "{me} vs {rival} is the hottest angle on television! Management wants to know how you want to turn up the heat before the PPV blowoff.",
        "choices": [
            {"label": "DEMAND NO DQ STREET FIGHT (+$3,000, +10 OVERNESS, +20 HEAT, NO DQ)", "story_choice": "extreme",
             "cash": 3000, "overness": 10, "heat": 20, "force_mode": "nodq", "align": -8,
             "headline": "NO RULES! {me} DEMANDS A STREET FIGHT AGAINST {rival}!!"},
            {"label": "CHALLENGE INSIDE STEEL CAGE (+$3,500, +8 FACE, +18 HEAT, CAGE)", "story_choice": "cage",
             "cash": 3500, "overness": 8, "heat": 18, "force_mode": "cage", "align": 8,
             "headline": "NOWHERE TO RUN! {me} CHALLENGES {rival} INSIDE THE STEEL CAGE!"},
        ],
    },
    "monster": {
        "title": "STORYLINE CROSSROADS: UNLEASH THE MONSTER",
        "body": "Backstage interviewers are terrified of {me}'s destructive streak. Do you smash through the locker room or hold the championship committee hostage?",
        "choices": [
            {"label": "ISSUE AN OPEN DESTRUCTION CHALLENGE (+4 SP, +10 OVERNESS, -12 HEEL)", "story_choice": "destroyer",
             "sp": 4, "overness": 10, "align": -12, "heat": 16,
             "headline": "{me} TEARS UP THE BACKSTAGE AREA — DEMANDING FRESH VICTIMS!"},
            {"label": "DEMAND CHAMPIONSHIP CONTENDERSHIP (+$2,500, +2 RANK PUSH, +6 OVERNESS)", "story_choice": "contender",
             "cash": 2500, "overness": 6, "rank_delta": 2,
             "headline": "THE COMMITTEE BOWS TO {me}'S DOMINANCE — SURGING UP THE RANKINGS!"},
        ],
    },
    "redemption": {
        "title": "STORYLINE CROSSROADS: THE COMEBACK TRAIL",
        "body": "{me} finally broke the slump! Now the fans are watching closely to see if the old fire is truly back.",
        "choices": [
            {"label": "GRIND IN THE GYM — PURE WRESTLING (+4 SP, +14 FACE, -10 FATIGUE)", "story_choice": "pure",
             "sp": 4, "align": 14, "fatigue": -10, "overness": 6,
             "headline": "INSPIRED! {me} DEDICATES THE COMEBACK RUN TO THE FANS!"},
            {"label": "TAKE SHORTCUTS TO WIN AT ANY COST (+$3,200, -18 HEEL, +10 OVERNESS)", "story_choice": "ruthless",
             "cash": 3200, "align": -18, "overness": 10, "heat": 14,
             "headline": "A NEW MEAN STREAK! {me} VOWS NEVER TO LOSE AGAIN — BY ANY MEANS!"},
        ],
    },
    "gold": {
        "title": "STORYLINE CROSSROADS: CLAIMING THE #1 SPOT",
        "body": "Championship gold is within reach for {me}! The promoter offers two ways to prove you deserve the next title shot.",
        "choices": [
            {"label": "LADDER SHOWCASE FOR THE SPOTLIGHT (+$3,500, +10 OVERNESS, LADDER)", "story_choice": "ladder",
             "cash": 3500, "overness": 10, "force_mode": "ladder", "sp": 2,
             "headline": "HIGH STAKES! {me} CLIMBS THE LADDER TO PROVE CHAMPIONSHIP WORTH!"},
            {"label": "SIGN A CHAMPIONSHIP BONUS CLAUSE (+$4,500, +2 RANK PUSH, +5 OVERNESS)", "story_choice": "clause",
             "cash": 4500, "overness": 5, "rank_delta": 2,
             "headline": "{me} LOCKS IN A CHAMPIONSHIP CONTENDER CLAUSE WITH MANAGEMENT!"},
        ],
    },
}


def depth(st) -> dict[str, Any]:
    d = getattr(st, "depth", None)
    if not isinstance(d, dict):
        d = {}
        st.depth = d
    d.setdefault("injury", None)          # {"area","name","weeks","mods"}
    d.setdefault("injury_log", [])
    d.setdefault("contract", None)        # {"weeks","pay","brand"}
    d.setdefault("story", None)           # {"id","beat","open","count","rival","branch"}
    d.setdefault("stories_done", [])
    d.setdefault("title_shot", False)
    d.setdefault("pending_story_dilemma", None)
    return d


def _fmt(st, txt: str) -> str:
    import career3d as C3
    rival = C3._name_of(st.rivalry.rival_id) if st.rivalry is not None else "THE RIVAL"
    return txt.format(me=st.player_name, rival=rival)


# --- contracts ------------------------------------------------------------------------------------
def pay_per_show(st) -> int:
    return int(150 + st.overness * 6 + max(0, st.ovr - 60) * 5)


def ensure_contract(st) -> dict:
    d = depth(st)
    if d["contract"] is None:
        d["contract"] = {"weeks": 52, "pay": pay_per_show(st), "brand": "EMPIRE"}
    return d["contract"]


def contract_offers(st) -> dict:
    """A dilemma (career3d's backstage choice) with three deals."""
    base = pay_per_show(st)
    return {
        "title": "CONTRACT TALKS",
        "kind": "contract",
        "body": f"{st.player_name}'S DEAL IS UP IN {OFFER_WEEKS_LEFT} WEEKS. THREE OFFERS ARE ON THE TABLE.",
        "choices": [
            {"label": f"RE-SIGN: 52 WEEKS, ${int(base * 1.10):,}/SHOW", "contract": {"weeks": 52, "pay": int(base * 1.10)},
             "headline": "{me} RE-SIGNS LONG TERM! THE FACE OF THE COMPANY STAYS PUT!", "overness": 2},
            {"label": f"SHORT DEAL: 26 WEEKS, ${int(base * 1.30):,}/SHOW", "contract": {"weeks": 26, "pay": int(base * 1.30)},
             "headline": "{me} SIGNS A SHORT, RICH DEAL. THE BETTING STARTS ON THE NEXT NEGOTIATION.", "cash": 500},
            {"label": f"BIG SIGNING BONUS: 52 WEEKS, ${int(base * 0.85):,}/SHOW + $6,000",
             "contract": {"weeks": 52, "pay": int(base * 0.85)}, "cash": 6000,
             "headline": "{me} TAKES THE SIGNING BONUS! $6,000 UP FRONT!"},
        ],
    }


def apply_contract_choice(st, choice: dict) -> None:
    c = choice.get("contract")
    if isinstance(c, dict):
        d = depth(st)
        d["contract"] = {"weeks": int(c.get("weeks", 52)), "pay": int(c.get("pay", pay_per_show(st))),
                         "brand": "EMPIRE"}


# --- injuries -------------------------------------------------------------------------------------
def injury_mods(st) -> dict[str, int]:
    inj = depth(st).get("injury")
    return dict(inj.get("mods") or {}) if isinstance(inj, dict) else {}


def _maybe_injure(st, damage_taken: float, mode: str, rng: random.Random) -> str | None:
    d = depth(st)
    if d["injury"] is not None:
        return None
    wear = {"head": st.wear_head, "torso": st.wear_torso, "legs": st.wear_legs}
    area = max(wear, key=wear.get)
    w = wear[area]
    # Chance rises with wear past 55, hard damage and hardcore matches; fresh bodies almost never break
    p = max(0.0, (w - 60.0) / 100.0) * 0.20 + max(0.0, damage_taken - 75.0) / 600.0
    if str(mode) in HARD_MODES:
        p += 0.02
    if rng.random() >= min(0.25, p):
        return None
    setattr(st, f"wear_{area}", max(0.0, w - 35.0))     # the time out lets the rest of the body recover
    names, (lo, hi), mods = INJURIES[area]
    name = rng.choice(names)
    weeks = rng.randint(lo, hi)
    d["injury"] = {"area": area, "name": name, "weeks": weeks, "mods": dict(mods)}
    d["injury_log"] = (d["injury_log"] + [f"Y{st.year} {name} ({weeks} WK)"])[-12:]
    return f"INJURY REPORT: {st.player_name} SUFFERS A {name}! OUT OF FORM FOR {weeks} WEEKS."


# --- storylines -----------------------------------------------------------------------------------
def _start_story(st, rng: random.Random) -> str | None:
    d = depth(st)
    done = set(d["stories_done"][-3:])
    cands = [s for s in STORYLINES if s["id"] not in done and s["when"](st)]
    if not cands:
        return None
    s = rng.choice(cands)
    d["story"] = {"id": s["id"], "beat": 0, "open": 0, "count": 0,
                  "rival": st.rivalry.rival_id if st.rivalry is not None else ""}
    return f"NEW STORYLINE: {s['title']}!"


def _beat_passes(st, kind: str, n: int, won: bool, count: int, is_ppv: bool, beat_rival: bool) -> bool:
    if kind == "win":
        return count >= n
    if kind == "streak":
        return st.streak >= n
    if kind == "beat_rival":
        return beat_rival
    if kind == "ppv_win":
        return won and is_ppv
    return False


def _story_step(st, won: bool, is_ppv: bool, opp_id: str) -> list[str]:
    import career3d as C3
    d = depth(st)
    sto = d.get("story")
    if not sto:
        return []
    s = STORY_BY_ID.get(sto["id"])
    if s is None:
        d["story"] = None
        return []
    out = []
    sto["open"] += 1
    if won:
        sto["count"] += 1
    kind, n, line = s["beats"][sto["beat"]]
    beat_rival = won and bool(sto.get("rival")) and opp_id == sto.get("rival")
    if _beat_passes(st, kind, n, won, sto["count"], is_ppv, beat_rival):
        out.append(_fmt(st, line))
        sto["beat"] += 1
        sto["open"] = sto["count"] = 0
        # WRC19.3: Trigger choice-driven storyline crossroads after completing Beat 1
        if sto["beat"] == 1 and not sto.get("branch") and sto["id"] in STORY_DILEMMAS:
            d["pending_story_dilemma"] = sto["id"]
        if sto["beat"] >= len(s["beats"]):
            rw = dict(s["reward"])
            if sto.get("branch"):
                # Branching choice bonus on storyline climax!
                rw["overness"] = int(rw.get("overness", 0)) + 3
                rw["cash"] = int(rw.get("cash", 0)) + 1200
            st.overness = min(100, st.overness + int(rw.get("overness", 0)))
            st.sp += int(rw.get("sp", 0))
            st.cash += int(rw.get("cash", 0))
            for div in ("world", "ic"):
                if rw.get("rank") and st.player_id in (st.rankings.get(div) or []):
                    C3._promote_ranking(st, div, int(rw["rank"]))
                    break
            if rw.get("title_shot"):
                d["title_shot"] = True
                out.append(f"{st.player_name} HAS EARNED A CHAMPIONSHIP MATCH!")
            out.append(f"STORYLINE COMPLETE: {s['title']}")
            d["stories_done"] = (d["stories_done"] + [s["id"]])[-8:]
            d["story"] = None
            d["pending_story_dilemma"] = None
    elif sto["open"] >= PATIENCE:
        out.append(_fmt(st, s["fail"]))
        d["stories_done"] = (d["stories_done"] + [s["id"]])[-8:]
        d["story"] = None
        d["pending_story_dilemma"] = None
    return out


def story_dilemma(st) -> dict | None:
    """WRC19.3: Build the choice-driven mid-arc storyline dilemma if one is pending."""
    d = depth(st)
    sid = d.get("pending_story_dilemma")
    if not sid or sid not in STORY_DILEMMAS:
        return None
    tpl = STORY_DILEMMAS[sid]
    d["pending_story_dilemma"] = None
    return {
        "id": f"story_{sid}",
        "kind": "story",
        "title": tpl["title"],
        "body": _fmt(st, tpl["body"]),
        "choices": [dict(c) for c in tpl["choices"]],
    }


def apply_story_choice(st, choice: dict) -> None:
    """WRC19.3: Persist the player's branching storyline choice on the active arc."""
    branch = choice.get("story_choice")
    if not branch:
        return
    d = depth(st)
    sto = d.get("story")
    if isinstance(sto, dict):
        sto["branch"] = str(branch)


def story_view(st) -> dict | None:
    sto = depth(st).get("story")
    if not sto:
        return None
    s = STORY_BY_ID.get(sto["id"])
    if s is None:
        return None
    labels = {"win": "WIN {n}", "streak": "{n}-MATCH STREAK", "beat_rival": "BEAT YOUR RIVAL", "ppv_win": "WIN ON PAY-PER-VIEW"}
    beats = [{"label": labels[k].format(n=n), "done": i < sto["beat"], "current": i == sto["beat"]}
             for i, (k, n, _l) in enumerate(s["beats"])]
    return {"title": s["title"], "beats": beats, "open": sto["open"], "patience": PATIENCE,
            "count": sto["count"]}


# --- championship path ----------------------------------------------------------------------------
def title_path(st) -> list[dict]:
    """The steps from here to the World title, each {label, done}. The next open step is the goal."""
    held = st.titles_held()
    tier_n, _ = st.division_tier
    world_rank = st.rank_in("world") if hasattr(st, "rank_in") else 99
    ic_rank = st.rank_in("ic") if hasattr(st, "rank_in") else 99
    d = depth(st)
    steps = [
        {"label": "BREAK INTO THE IC TOP 10", "done": ic_rank <= 10 or world_rank <= 10 or bool(held)},
        {"label": "WIN THE INTERCONTINENTAL TITLE", "done": "ic" in held or "world" in held or tier_n >= 3},
        {"label": "BREAK INTO THE WORLD TOP 5", "done": world_rank <= 5 or "world" in held},
        {"label": "EARN A WORLD TITLE SHOT (#1 CONTENDER, RUMBLE OR STORYLINE)",
         "done": world_rank <= 1 or bool(d.get("title_shot")) or st.royal_rumble_winner_year == st.year
         or "world" in held},
        {"label": "WIN THE WORLD HEAVYWEIGHT TITLE", "done": "world" in held},
        {"label": "DEFEND IT FIVE TIMES", "done": "world" in held and int(st.reign_defenses.get("world", 0)) >= 5},
    ]
    return steps


# --- the hooks ------------------------------------------------------------------------------------
def after_match(st, won: bool, damage_taken: float, mode: str, is_ppv: bool, opp_id: str,
                rng: random.Random) -> list[str]:
    """News lines for this result: injuries, story beats, pay."""
    out = []
    c = ensure_contract(st)
    st.cash += int(c["pay"])
    hurt = _maybe_injure(st, float(damage_taken), mode, rng)
    if hurt:
        out.append(hurt)
    out.extend(_story_step(st, bool(won), bool(is_ppv), str(opp_id)))
    if won and is_ppv and depth(st).get("title_shot") and st.titles_held():
        depth(st)["title_shot"] = False
    return out


def weekly(st, rng: random.Random) -> tuple[list[str], dict | None]:
    """News lines for the new week, and a contract dilemma to show (or None)."""
    out = []
    d = depth(st)
    inj = d.get("injury")
    if isinstance(inj, dict):
        inj["weeks"] = int(inj["weeks"]) - 1
        if inj["weeks"] <= 0:
            out.append(f"{st.player_name} IS BACK TO FULL STRENGTH AFTER THE {inj['name']}!")
            d["injury"] = None
    c = ensure_contract(st)
    c["weeks"] = int(c["weeks"]) - 1
    dilemma = None
    if c["weeks"] == OFFER_WEEKS_LEFT:
        dilemma = contract_offers(st)
    elif c["weeks"] <= 0:                     # offers ignored: the default re-sign
        apply_contract_choice(st, contract_offers(st)["choices"][0])
        out.append(f"{st.player_name} RE-SIGNS ON THE STANDARD DEAL.")
    if d.get("story") is None and st.total_weeks % 2 == 0:
        line = _start_story(st, rng)
        if line:
            out.append(line)
    if dilemma is None and d.get("pending_story_dilemma"):
        dilemma = story_dilemma(st)
    return out, dilemma


def heal_injury(st) -> str | None:
    """The REHAB weekly action: halves the time an injury has left."""
    d = depth(st)
    inj = d.get("injury")
    if not isinstance(inj, dict):
        return None
    inj["weeks"] = int(inj["weeks"]) // 2
    if inj["weeks"] <= 0:
        d["injury"] = None
        return f"REHAB COMPLETE! {st.player_name} IS CLEARED: THE {inj['name']} HAS HEALED!"
    return f"REHAB: THE {inj['name']} WILL HEAL IN {inj['weeks']} WEEKS"
