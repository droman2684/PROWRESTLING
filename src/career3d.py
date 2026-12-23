"""Empire Pro Wrestling 3D — Superstar Career Mode Engine (`CM-1` through `CM-4` + `CM-6`).

Single-superstar RPG Career Mode ("Road to the Hall of Fame") natively integrated with:
  - All 36 live 3D legends AND custom 3D Rookie CAWs (`caw3d.py`, starting at 68 OVR)
  - All 36 bespoke live 3D finishers (`grapple_library.py` + `finisher_library.py`)
  - Full 4 weeks/month x 12 PPVs/year calendar (`federation3d.PPV_CALENDAR`) + TV Quick-Sim
  - 7 RPG Attributes (`68 -> 99 OVR`), Skill Points (`SP`), Cash Purse (`$`), 8 Unlockable Perks,
    5 Ringside Managers, Limb Wear/Fatigue, and Dynamic Face/Heel Alignment (`-100 .. +100`)
  - Weekly Backstage Actions, Live 3D Promos (`AngleDirector3D`), Branching Dilemmas,
    4-Week Rivalry Escalation, World/IC/Tag Top-10 Rankings, Royal Rumble -> WrestleMania,
    Money in the Bank Cash-In, Background World Sim, and Hall of Fame Induction (`hall_of_fame_3d.json`)
  - 3 Persistent JSON Save Slots (`career_3d_slot1..3.json`)
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import json
from pathlib import Path
import random
from typing import Any, Optional

import federation3d as FED

MAX_CAREER_SLOTS: int = 3
CAREER_SAVE_PREFIX: str = "career_3d_slot"
HOF_FILENAME: str = "hall_of_fame_3d.json"

ATTR_NAMES: tuple[str, ...] = (
    "strength", "grappling", "striking", "speed", "toughness", "aerial", "charisma",
)
ATTR_LABELS: dict[str, str] = {
    "strength": "STRENGTH",
    "grappling": "GRAPPLING",
    "striking": "STRIKING",
    "speed": "SPEED",
    "toughness": "TOUGHNESS",
    "aerial": "AERIAL",
    "charisma": "CHARISMA",
}

ARCHETYPE_TEMPLATES: dict[str, dict[str, Any]] = {
    "powerhouse": {
        "label": "POWERHOUSE", "weight_class": "heavy", "base_legend": "hogan",
        "stats": {"strength": 76, "grappling": 68, "striking": 67, "speed": 63, "toughness": 74, "aerial": 58, "charisma": 70},
        "finisher": "ATOMIC LEG DROP", "finisher_type": "impact",
    },
    "technician": {
        "label": "TECHNICIAN", "weight_class": "heavy", "base_legend": "bret",
        "stats": {"strength": 66, "grappling": 76, "striking": 68, "speed": 70, "toughness": 70, "aerial": 64, "charisma": 64},
        "finisher": "SHARPSHOOTER", "finisher_type": "submission",
    },
    "showstopper": {
        "label": "SHOWSTOPPER", "weight_class": "cruiser", "base_legend": "hbk",
        "stats": {"strength": 62, "grappling": 68, "striking": 70, "speed": 74, "toughness": 64, "aerial": 76, "charisma": 74},
        "finisher": "SWEET CHIN MUSIC", "finisher_type": "impact",
    },
    "brawler": {
        "label": "BRAWLER", "weight_class": "heavy", "base_legend": "bossman",
        "stats": {"strength": 72, "grappling": 65, "striking": 75, "speed": 66, "toughness": 74, "aerial": 58, "charisma": 66},
        "finisher": "BOSS MAN SLAM", "finisher_type": "impact",
    },
    "giant": {
        "label": "GIANT", "weight_class": "super_heavy", "base_legend": "vader",
        "stats": {"strength": 80, "grappling": 66, "striking": 70, "speed": 56, "toughness": 78, "aerial": 55, "charisma": 65},
        "finisher": "VADER BOMB", "finisher_type": "impact",
    },
    "dirty_heel": {
        "label": "DIRTY HEEL", "weight_class": "heavy", "base_legend": "flair",
        "stats": {"strength": 64, "grappling": 72, "striking": 66, "speed": 68, "toughness": 70, "aerial": 62, "charisma": 76},
        "finisher": "FIGURE-FOUR", "finisher_type": "submission",
    },
}

CAREER_PERKS: tuple[dict[str, Any], ...] = (
    {"id": "iron_chin",         "name": "IRON CHIN",         "cost": 3500, "ov_req": 15, "desc": "Wider 2.9 kick-out survival & -10% incoming finisher stun"},
    {"id": "showstopper",       "name": "SHOWSTOPPER",       "cost": 4000, "ov_req": 20, "desc": "+0.40 Star Rating bonus & +15% Purse on 4+ star bouts"},
    {"id": "crowd_darling",     "name": "CROWD DARLING",     "cost": 3000, "ov_req": 15, "desc": "+25% Momentum build from strikes, taunts & big moves"},
    {"id": "submission_master", "name": "SUBMISSION MASTER", "cost": 4500, "ov_req": 30, "desc": "Tighter opponent submission escape & +20% limb wear"},
    {"id": "hardcore_legend",   "name": "HARDCORE LEGEND",   "cost": 4500, "ov_req": 25, "desc": "+25% damage in No DQ, Ladder, Cage & HIAC"},
    {"id": "giant_killer",      "name": "GIANT KILLER",      "cost": 5500, "ov_req": 40, "desc": "Breaks Super-Heavyweight armor & +12% slam power"},
    {"id": "second_wind",       "name": "SECOND WIND",       "cost": 5000, "ov_req": 35, "desc": "Start matches +14% Momentum & stronger Fighting Spirit"},
    {"id": "dirty_strategist",  "name": "DIRTY STRATEGIST",  "cost": 4000, "ov_req": 25, "desc": "Heel advantage: opponent starts +8% dmg & slower DQ"},
)
PERKS_BY_ID: dict[str, dict[str, Any]] = {p["id"]: p for p in CAREER_PERKS}
MAX_EQUIPPED_PERKS: int = 3

CAREER_MANAGERS: tuple[dict[str, Any], ...] = (
    {"id": "NONE",        "name": "SOLO (NO MANAGER)",    "cost": 0,    "ov_req": 0,  "align": "ANY",  "perk": "Pure solo competition"},
    {"id": "ELIZABETH",   "name": "MISS ELIZABETH",       "cost": 4000, "ov_req": 20, "align": "FACE", "perk": "+15 Starting Momentum & +2 Overness per win"},
    {"id": "JIMMY_HART",  "name": "JIMMY HART",           "cost": 5000, "ov_req": 25, "align": "ANY",  "perk": "Megaphone Distraction: Foe starts +8% dmg"},
    {"id": "HEENAN",      "name": "BOBBY 'THE BRAIN'",    "cost": 6500, "ov_req": 35, "align": "HEEL", "perk": "Blocks rival ambushes, +12 Mom & +15% Purse"},
    {"id": "MR_FUJI",     "name": "MR. FUJI",             "cost": 7500, "ov_req": 45, "align": "HEEL", "perk": "Ceremonial Salt: Foe starts +12% dmg & +10 Heat"},
    {"id": "PAUL_BEARER", "name": "PAUL BEARER",          "cost": 8000, "ov_req": 50, "align": "ANY",  "perk": "Power of the Urn: -12% incoming dmg & +18 Mom"},
)
MANAGERS_BY_ID: dict[str, dict[str, Any]] = {m["id"]: m for m in CAREER_MANAGERS}

WEEKLY_ACTIONS: tuple[dict[str, Any], ...] = (
    {"id": "promo_face",  "label": "BABYFACE PROMO (3D)",  "cost": 0,   "angle": "promo",   "desc": "+6 Overness, +10 Face, +14 Start Momentum"},
    {"id": "promo_heel",  "label": "HEEL PROMO (3D)",      "cost": 0,   "angle": "promo",   "desc": "+5 Overness, -12 Heel, +$1,800 Merch Heat"},
    {"id": "callout",     "label": "CALL OUT RIVAL (3D)",  "cost": 0,   "angle": "callout", "desc": "+18 Rivalry Heat, +1 Rank Push (Run-In Risk!)"},
    {"id": "ambush",      "label": "BACKSTAGE AMBUSH (3D)","cost": 0,   "angle": "ambush",  "desc": "Foe starts +12% dmg, +16 Heat, -14 Heel"},
    {"id": "turn_align",  "label": "SHOCKING TURN (3D)",   "cost": 0,   "angle": "callout", "desc": "Flip Face<->Heel! +14 Overness & Instant Feud"},
    {"id": "rehab",       "label": "REST & MEDICAL REHAB", "cost": 600, "angle": None,      "desc": "Clears -25 Fatigue & -22 Limb Wear before PPV"},
    {"id": "gym_spar",    "label": "INTENSIVE GYM CAMP",   "cost": 800, "angle": None,      "desc": "Gain +4 Skill Points immediately (+6 Fatigue)"},
    {"id": "media",       "label": "MEDIA & SPONSOR TOUR", "cost": 0,   "angle": None,      "desc": "+$2,400 Cash Purse & +4 Overness (+5 Fatigue)"},
)
WEEKLY_ACTIONS_BY_ID: dict[str, dict[str, Any]] = {a["id"]: a for a in WEEKLY_ACTIONS}

HOF_MILESTONES: tuple[dict[str, str], ...] = (
    {"id": "first_win",              "label": "FIRST VICTORY",          "desc": "Win your first official televised match"},
    {"id": "five_win_streak",        "label": "UNSTOPPABLE STREAK",     "desc": "Win 5 consecutive matches"},
    {"id": "five_star_classic",      "label": "5-STAR SHOWSTOPPER",     "desc": "Deliver a 4.5+ star classic bout"},
    {"id": "ic_champion",            "label": "WORKHORSE CHAMPION",     "desc": "Capture the Intercontinental Championship"},
    {"id": "tag_champion",           "label": "TAG TEAM DYNASTY",       "desc": "Capture the World Tag Team Championships"},
    {"id": "world_champion",         "label": "WORLD HEAVYWEIGHT CHAMP","desc": "Capture the World Heavyweight Championship"},
    {"id": "royal_rumble_winner",    "label": "ROYAL RUMBLE WINNER",    "desc": "Outlast the field to win the Royal Rumble"},
    {"id": "wrestlemania_main_event","label": "WRESTLEMANIA MOMENT",    "desc": "Win a championship match at WrestleMania"},
    {"id": "ten_title_defenses",     "label": "FIGHTING CHAMPION",      "desc": "Accumulate 10 total successful title defenses"},
    {"id": "ovr_90_legend",          "label": "90+ OVR MEGASTAR",       "desc": "Train your Superstar to 90+ Overall Rating"},
)
HOF_REQUIRED_COUNT: int = 6

CAREER_DILEMMAS: tuple[dict[str, Any], ...] = (
    {
        "id": "heel_stable_offer",
        "title": "BACKSTAGE OFFER: JOIN THE MILLION DOLLAR SYNDICATE",
        "body": "A top heel faction wants your muscle to dominate Monday Night Wrestling — big money, guaranteed heat.",
        "choices": [
            {"label": "JOIN THE SYNDICATE (+$4,000, -25 HEEL, +10 OVERNESS)", "cash": 4000, "align": -25, "overness": 10, "sp": 2, "heat": 15, "headline": "{me} SHOCKS THE WORLD — JOINS THE HEEL SYNDICATE!!"},
            {"label": "SPIT IN THEIR FACE (+18 FACE, +8 OVERNESS, +20 HEAT)", "cash": 0, "align": 18, "overness": 8, "sp": 3, "heat": 20, "headline": "{me} REJECTS THE SYNDICATE — WAR IS DECLARED!!"},
        ],
    },
    {
        "id": "cage_grudge_challenge",
        "title": "PROMOTER BONUS: ESCALATE TO STEEL CAGE",
        "body": "The arena is sold out! Management is offering a huge gate bonus if you lock your rival inside the 15-foot Steel Cage.",
        "choices": [
            {"label": "SIGN THE CAGE CONTRACT (+$3,500, +10 OVERNESS, CAGE MATCH)", "cash": 3500, "align": 4, "overness": 10, "sp": 2, "heat": 18, "force_mode": "cage", "headline": "SIGNED! {me} LOCKS {opp} INSIDE THE STEEL CAGE!!"},
            {"label": "KEEP IT PURE WRESTLING (+3 SP, -8 FATIGUE)", "cash": 500, "align": 6, "overness": 3, "sp": 3, "fatigue": -8, "headline": "{me} INSISTS ON SETTLING IT WRESTLING-STYLE!"},
        ],
    },
    {
        "id": "fighting_hurt",
        "title": "TRAINER'S ROOM: MEDICAL CLEARANCE CALL",
        "body": "Your ribs are taped up tight after last week's war. The doctor suggests sitting out or working a lighter bout.",
        "choices": [
            {"label": "TAPE 'EM UP & FIGHT HURT (+12 OVERNESS, +15 FACE, +4 SP)", "cash": 1500, "align": 15, "overness": 12, "sp": 4, "fatigue": 6, "headline": "WHAT HEART! {me} REFUSES TO BACK DOWN DESPITE INJURIES!!"},
            {"label": "TAKE FULL MEDICAL RECOVERY (-28 FATIGUE, -25 WEAR)", "cash": -500, "align": 0, "overness": -2, "sp": 1, "fatigue": -28, "wear": -25, "headline": "{me} TAKES SMART MEDICAL RECOVERY AHEAD OF THE PPV."},
        ],
    },
    {
        "id": "tag_partner_jealousy",
        "title": "LOCKER ROOM TENSION: PARTNER WANTS THE SPOTLIGHT",
        "body": "Your tag partner {partner} feels overshadowed by your singles momentum. How do you handle the locker room confrontation?",
        "choices": [
            {"label": "SHAKE HANDS & BOOK TAG TITLE PUSH (+12 FACE, +6 OVERNESS)", "cash": 1000, "align": 12, "overness": 6, "sp": 2, "force_mode": "tag", "headline": "{me} & {partner} UNITE FOR A WORLD TAG TEAM RUN!!"},
            {"label": "SUPERKICK YOUR PARTNER! (-28 HEEL, +15 OVERNESS, MEGA FEUD!)", "cash": 2000, "align": -28, "overness": 15, "sp": 3, "heat": 30, "betray_partner": True, "headline": "BETRAYAL!! {me} TURNS ON {partner} IN SHOCKING FASHION!!"},
        ],
    },
    {
        "id": "nodq_brawl_bonus",
        "title": "TV RATINGS WAR: EXTREME RULES MAIN EVENT",
        "body": "The rival network is airing a loaded card tonight. The boss wants chairs, steel, and chaos to win the ratings war!",
        "choices": [
            {"label": "MAKE IT NO DQ / EXTREME (+$3,000, +3 SP, +10 OVERNESS)", "cash": 3000, "align": -4, "overness": 10, "sp": 3, "heat": 14, "force_mode": "nodq", "headline": "ANYTHING GOES! {me} STEPPING INTO EXTREME RULES TONIGHT!!"},
            {"label": "STEAL THE SHOW WITH A WRESTLING CLINIC (+4 SP, +6 OVERNESS)", "cash": 1200, "align": 8, "overness": 6, "sp": 4, "headline": "{me} VOWS A 5-STAR WRESTLING CLASSIC TO WIN THE RATINGS!"},
        ],
    },
    # WRC19.3: Expanded Golden-Era Backstage Dilemmas (16 total)
    {
        "id": "manager_interference_gambit",
        "title": "RINGSIDE SCHEMING: LOADED FOREIGN OBJECT",
        "body": "Backstage before the bell against {opp}, someone slips a roll of quarters near your gear bag. Do you play dirty or toss it?",
        "choices": [
            {"label": "HIDE IT IN THE TIGHTS (+$2,200, -18 HEEL, +12 HEAT)", "cash": 2200, "align": -18, "overness": 6, "sp": 2, "heat": 12, "headline": "CONTROVERSY! {me} ACCUSED OF BENDING EVERY RULE AGAINST {opp}!!"},
            {"label": "THROW IT BACK & FIGHT CLEAN (+16 FACE, +8 OVERNESS, +3 SP)", "cash": 800, "align": 16, "overness": 8, "sp": 3, "headline": "PURE CLASS! {me} REFUSES SHORTCUTS AND VOWS TO BEAT {opp} FAIR!"},
        ],
    },
    {
        "id": "charity_media_gala",
        "title": "PRIMETIME TALK SHOW & CHARITY GALA",
        "body": "A national morning show wants {me} live on air tomorrow, right before your clash with {opp}. Great publicity, tough travel.",
        "choices": [
            {"label": "WORK THE GALA & SIGN AUTOGRAPHS (+$3,200, +14 FACE, +9 OVERNESS)", "cash": 3200, "align": 14, "overness": 9, "fatigue": 7, "headline": "{me} WINS OVER AMERICA ON NATIONAL TELEVISION!!"},
            {"label": "SKIP PRESS & STAY LOCKED IN THE GYM (+4 SP, -10 FATIGUE)", "cash": 0, "align": -2, "overness": 2, "sp": 4, "fatigue": -10, "headline": "ALL BUSINESS: {me} LOCKS INTO CHAMPIONSHIP TRAINING CAMP."},
        ],
    },
    {
        "id": "ladder_spotlight_gamble",
        "title": "PROMOTER GAMBLE: LADDER MATCH SHOWCASE",
        "body": "The arena cameras are rolling for a special broadcast. Management offers a fat check if you put your body on the line in a Ladder Match against {opp}.",
        "choices": [
            {"label": "SIGN THE LADDER CONTRACT (+$4,000, +12 OVERNESS, LADDER)", "cash": 4000, "align": 6, "overness": 12, "sp": 2, "heat": 16, "force_mode": "ladder", "headline": "HIGH RISK! {me} & {opp} TO COLLIDE IN A LADDER MATCH TONIGHT!!"},
            {"label": "PROTECT YOUR BODY FOR THE PPV (-12 FATIGUE, +2 SP)", "cash": 600, "align": 0, "overness": 2, "sp": 2, "fatigue": -12, "headline": "{me} PLAYS IT SMART AND SAVES THE BIG STUNTS FOR PAY-PER-VIEW."},
        ],
    },
    {
        "id": "legend_mentor_session",
        "title": "OLD-SCHOOL LEGEND VISITS THE LOCKER ROOM",
        "body": "A grizzled territory Hall of Famer pulls {me} aside to teach ring psychology and counter-grappling before you face {opp}.",
        "choices": [
            {"label": "PAY FOR PRIVATE RING CLINIC (-$1,000, +6 SP, +4 OVERNESS)", "cash": -1000, "align": 6, "overness": 4, "sp": 6, "headline": "{me} SHARPENS OLD-SCHOOL RING CRAFT WITH A WRESTLING LEGEND!"},
            {"label": "BRUSH HIM OFF ON CAMERA (-14 HEEL, +9 OVERNESS, +$1,500)", "cash": 1500, "align": -14, "overness": 9, "sp": 1, "heat": 10, "headline": "DISRESPECT! {me} TELLS A HALL OF FAMER THE FUTURE IS NOW!!"},
        ],
    },
    {
        "id": "locker_room_court",
        "title": "WRESTLER'S COURT: LOCKER ROOM DISPUTE",
        "body": "Rookies in the back are arguing over locker room etiquette and travel tabs. The veterans look to {me} to set the tone.",
        "choices": [
            {"label": "PICK UP THE DINNER TAB (-$1,200, +14 FACE, +7 OVERNESS, +2 SP)", "cash": -1200, "align": 14, "overness": 7, "sp": 2, "headline": "LOCKER ROOM LEADER: {me} EARNS THE RESPECT OF THE ENTIRE ROSTER!"},
            {"label": "DEMAND FIRST-CLASS TREATMENT (+$2,500, -16 HEEL, +6 OVERNESS)", "cash": 2500, "align": -16, "overness": 6, "headline": "{me} DECLARES THEMSELVES ABOVE LOCKER ROOM POLITICS!"},
        ],
    },
    {
        "id": "merch_royalty_clash",
        "title": "MERCHANDISE STAND: T-SHIRT ROYALTY SPLIT",
        "body": "Your shirts are flying off the arena racks! The front office wants to push a flashy new catchphrase design right away.",
        "choices": [
            {"label": "NEGOTIATE MAXIMUM CASH ROYALTY (+$4,500, +4 OVERNESS)", "cash": 4500, "align": -6, "overness": 4, "headline": "BIG PAYDAY! {me}'S MERCHANDISE SETS ARENA SALES RECORDS!"},
            {"label": "GIVE SHIRTS TO FRONT-ROW FANS (+$1,200, +16 FACE, +11 OVERNESS)", "cash": 1200, "align": 16, "overness": 11, "headline": "THE CROWD GOES WILD AS {me} TOSSES GEAR TO THE FRONT ROW!!"},
        ],
    },
    {
        "id": "falls_count_anywhere_brawl",
        "title": "PARKING LOT CONFRONTATION WITH {opp}",
        "body": "{opp} nearly ran into your rental car outside the arena! Security barely pulled you apart — officials ask how to settle it.",
        "choices": [
            {"label": "MAKE IT FALLS COUNT ANYWHERE (+$2,800, +10 OVERNESS, +18 HEAT)", "cash": 2800, "align": 4, "overness": 10, "sp": 2, "heat": 18, "force_mode": "fca", "headline": "UNSANCTIONED CHAOS! {me} VS {opp} IS NOW FALLS COUNT ANYWHERE!!"},
            {"label": "FINE {opp} & KEEP YOUR COMPOSURE (+$1,800, +3 SP, -6 FATIGUE)", "cash": 1800, "align": 8, "overness": 4, "sp": 3, "fatigue": -6, "headline": "{me} KEEPS COOL HEAD AS {opp} IS FINED BY CHAMPIONSHIP OFFICIALS."},
        ],
    },
    {
        "id": "open_challenge_spotlight",
        "title": "CHAMPIONSHIP COMMITTEE: RANKINGS AUDIT",
        "body": "The broadcast desk is debating whether {me} deserves a jump in the top-10 rankings. They offer you live microphone time tonight.",
        "choices": [
            {"label": "CUT A FIERY TITLE-SHOT PROMO (+2 RANK PUSH, +8 OVERNESS, +12 HEAT)", "cash": 1000, "align": 6, "overness": 8, "heat": 12, "rank_delta": 2, "headline": "{me} STEALS THE MIC AND SURGES UP THE CHAMPIONSHIP RANKINGS!!"},
            {"label": "LET YOUR RING WORK DO THE TALKING (+4 SP, +6 FACE, +5 OVERNESS)", "cash": 1500, "align": 6, "overness": 5, "sp": 4, "headline": "{me} ANSWERS THE CRITICS WITH RELENTLESS IN-RING INTENSITY!"},
        ],
    },
    {
        "id": "last_man_standing_dare",
        "title": "BACKSTAGE DARE: LAST MAN STANDING",
        "body": "{opp} mocked your stamina in a taped vignette, claiming you cannot survive a ten-count war. Do you take the bait?",
        "choices": [
            {"label": "ACCEPT LAST MAN STANDING (+$3,600, +11 OVERNESS, +20 HEAT, LMS)", "cash": 3600, "align": 8, "overness": 11, "sp": 3, "heat": 20, "force_mode": "lms", "headline": "BRUTAL STIPULATION! {me} ACCEPTS {opp}'S LAST MAN STANDING DARE!!"},
            {"label": "LAUGH IT OFF & CONSERVE ENERGY (+2 SP, -15 FATIGUE, -10 WEAR)", "cash": 800, "align": -4, "overness": 3, "sp": 2, "fatigue": -15, "wear": -10, "headline": "{me} REFUSES TO PLAY {opp}'S MIND GAMES BEFORE THE BIG SHOW."},
        ],
    },
    {
        "id": "foreign_tour_offer",
        "title": "OVERSEAS SUPER-SHOW INVITATION",
        "body": "A sister promotion in Tokyo wants {me} for a grueling weekend exhibition card — massive purse and technical seasoning, heavy jet lag.",
        "choices": [
            {"label": "FLY TO TOKYO FOR THE SUPER-SHOW (+$4,200, +5 SP, +12 FATIGUE)", "cash": 4200, "align": 4, "overness": 8, "sp": 5, "fatigue": 12, "headline": "INTERNATIONAL STAR! {me} TEARS THE HOUSE DOWN ON THE TOKYO TOUR!!"},
            {"label": "REST AT HOME & PREP FOR MONDAY (-20 FATIGUE, -16 WEAR)", "cash": 500, "align": 0, "overness": 1, "fatigue": -20, "wear": -16, "headline": "{me} STAYS FRESH ON HOME SOIL AHEAD OF MONDAY NIGHT WRESTLING."},
        ],
    },
    {
        "id": "sponsor_energy_drink",
        "title": "CORPORATE SPONSORSHIP: PRIME-TIME COMMERCIAL",
        "body": "A mega-brand wants to sponsor your ring entrance — huge check, though die-hard fans might call you a corporate sellout.",
        "choices": [
            {"label": "SIGN THE CORPORATE DEAL (+$5,000, -14 HEEL, +6 OVERNESS)", "cash": 5000, "align": -14, "overness": 6, "headline": "BIG MONEY! {me} INKS A BLOCKBUSTER CORPORATE ENDORSEMENT!!"},
            {"label": "STAY TRUE TO THE FANS (+18 FACE, +9 OVERNESS, +2 SP)", "cash": 1000, "align": 18, "overness": 9, "sp": 2, "headline": "NO SELLOUT! {me} TURNS DOWN BIG MONEY TO STAY LOYAL TO THE FANS!!"},
        ],
    },
)


def _resolve_save_path(filename: str) -> Path:
    try:
        from app_paths import resolve_save_path
        return Path(resolve_save_path(filename))
    except Exception:
        return Path(__file__).resolve().parents[1] / filename


def career_slot_path(slot: int, root_dir: Path | None = None) -> Path:
    s = max(1, min(MAX_CAREER_SLOTS, int(slot)))
    fname = f"{CAREER_SAVE_PREFIX}{s}.json"
    return (root_dir / fname) if root_dir is not None else _resolve_save_path(fname)


def hof_save_path(root_dir: Path | None = None) -> Path:
    return (root_dir / HOF_FILENAME) if root_dir is not None else _resolve_save_path(HOF_FILENAME)


def all_36_finisher_choices() -> list[tuple[str, str, str]]:
    """Return [(finisher_name, finisher_type, legend_name), ...] across all 36 live 3D legends."""
    import roster as R
    seen: set[str] = set()
    out: list[tuple[str, str, str]] = []
    for rid in R.three_d_ids():
        ent = R.ROSTER_BY_ID[rid]
        fn = str(ent["finisher"]).upper()
        if fn not in seen:
            seen.add(fn)
            out.append((fn, str(ent.get("finisher_type", "impact")), str(ent["name"])))
    return out


@dataclass
class CareerObjective:
    obj_id: str
    label: str
    reward_sp: int = 1
    reward_cash: int = 600
    primary: bool = False
    completed: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CareerObjective":
        return cls(
            obj_id=str(d.get("obj_id", "win")),
            label=str(d.get("label", "WIN THE MATCH")),
            reward_sp=int(d.get("reward_sp", 1)),
            reward_cash=int(d.get("reward_cash", 600)),
            primary=bool(d.get("primary", False)),
            completed=bool(d.get("completed", False)),
        )


@dataclass
class CareerMatchCard:
    opponent_id: str
    partner_id: str | None = None
    opp_partner_id: str | None = None
    mode: str = "singles"              # singles | tag | nodq | cage | ladder | tables | fca | lms | hiac | rumble
    title_id: str | None = None        # None | "ic" | "world" | "tag" | "mitb"
    is_ppv: bool = False
    show_name: str = "MONDAY NIGHT WRESTLING"
    ring_theme: str = "wwf"
    label: str = "TV SHOWCASE"
    difficulty: str = "NORMAL"
    rivalry_heat: int = 0
    is_title_shot: bool = False
    is_cash_in: bool = False
    objectives: list[CareerObjective] = field(default_factory=list)
    pre_angle: str | None = None       # None | "promo" | "callout" | "ambush" | "run_in" | "mitb_cashin"
    opp_start_dmg: float = 0.0
    player_start_mom: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["objectives"] = [o.to_dict() for o in self.objectives]
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CareerMatchCard":
        return cls(
            opponent_id=str(d.get("opponent_id", "bret")),
            partner_id=d.get("partner_id"),
            opp_partner_id=d.get("opp_partner_id"),
            mode="nodq" if str(d.get("mode", "singles")) == "tables" else str(d.get("mode", "singles")),  # Tables cut
            title_id=d.get("title_id"),
            is_ppv=bool(d.get("is_ppv", False)),
            show_name=str(d.get("show_name", "MONDAY NIGHT WRESTLING")),
            ring_theme=str(d.get("ring_theme", "wwf")),
            label=str(d.get("label", "TV SHOWCASE")),
            difficulty=str(d.get("difficulty", "NORMAL")),
            rivalry_heat=int(d.get("rivalry_heat", 0)),
            is_title_shot=bool(d.get("is_title_shot", False)),
            is_cash_in=bool(d.get("is_cash_in", False)),
            objectives=[CareerObjective.from_dict(x) for x in (d.get("objectives") or [])],
            pre_angle=d.get("pre_angle"),
            opp_start_dmg=float(d.get("opp_start_dmg", 0.0)),
            player_start_mom=float(d.get("player_start_mom", 0.0)),
        )


@dataclass
class CareerRivalry:
    rival_id: str
    heat: int = 25                     # 0..100
    weeks_active: int = 1
    reason: str = "RISING TENSION"
    blowoff_month: int = 1

    def intensity(self) -> str:
        if self.heat >= 80:
            return "BLOOD FEUD"
        if self.heat >= 55:
            return "HEATED RIVALRY"
        if self.heat >= 30:
            return "BUILDING HEAT"
        return "SPARK"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CareerRivalry":
        return cls(
            rival_id=str(d.get("rival_id", "rude")),
            heat=max(0, min(100, int(d.get("heat", 25)))),
            weeks_active=max(1, int(d.get("weeks_active", 1))),
            reason=str(d.get("reason", "RISING TENSION")),
            blowoff_month=max(1, min(12, int(d.get("blowoff_month", 1)))),
        )


@dataclass
class CareerRecap:
    won: bool
    opponent_id: str
    opponent_name: str
    show_name: str
    mode: str
    method: str
    stars: float
    sp_earned: int
    cash_earned: int
    overness_delta: int
    align_delta: int
    objectives: list[CareerObjective]
    title_event: str = ""
    rank_change: str = ""
    new_milestones: list[str] = field(default_factory=list)
    post_angle: str | None = None
    post_angle_actor: str | None = None
    headline: str = ""
    simmed: bool = False


@dataclass
class CareerState:
    slot: int = 1
    player_id: str = "hogan"
    player_name: str = "HULK HOGAN"
    nickname: str = "THE IMMORTAL"
    is_caw: bool = False
    base_legend: str = "hogan"
    archetype: str = "powerhouse"
    finisher: str = "ATOMIC LEG DROP"
    finisher_type: str = "impact"
    secondary_finisher: str = ""
    secondary_finisher_type: str = "impact"
    attire_rgb: list[int] = field(default_factory=lambda: [220, 42, 46])
    pyro_rgb: list[int] = field(default_factory=lambda: [255, 208, 56])

    # Calendar (Full 4 weeks/month x 12 PPVs/year)
    year: int = 1
    month: int = 1                     # 1..12
    week: int = 1                      # 1..4 (week 4 = Monthly PPV!)
    total_weeks: int = 1
    difficulty: str = "NORMAL"

    # RPG Progression
    attrs: dict[str, int] = field(default_factory=lambda: {
        "strength": 70, "grappling": 68, "striking": 68, "speed": 68,
        "toughness": 70, "aerial": 64, "charisma": 68,
    })
    sp: int = 4
    cash: int = 2500
    overness: int = 12                 # 0..100
    alignment: int = 40                # -100 Pure Heel .. +100 Pure Babyface
    fatigue: float = 0.0               # 0..100
    wear_head: float = 0.0             # 0..100
    wear_torso: float = 0.0
    wear_legs: float = 0.0

    # Perks, Manager & Allies
    unlocked_perks: list[str] = field(default_factory=list)
    equipped_perks: list[str] = field(default_factory=list)
    unlocked_managers: list[str] = field(default_factory=lambda: ["NONE"])
    manager_id: str = "NONE"
    tag_partner_id: str = "macho"

    # Records & Titles
    wins: int = 0
    losses: int = 0
    streak: int = 0
    best_streak: int = 0
    best_stars: float = 0.0
    stars_sum: float = 0.0
    matches_played: int = 0
    finishers_hit_total: int = 0
    title_defenses_total: int = 0
    royal_rumble_winner_year: int = 0  # Year player won Rumble -> guarantees WrestleMania World Title Shot!
    mitb_holder: bool = False          # Holds Money in the Bank Briefcase!
    champions: dict[str, Any] = field(default_factory=lambda: {
        "world": "hogan", "ic": "perfect", "tag": ["hawk", "animal"],
    })
    reign_defenses: dict[str, int] = field(default_factory=lambda: {"world": 0, "ic": 0, "tag": 0})
    rankings: dict[str, list[str]] = field(default_factory=dict)

    # Weekly Loop & Story
    rivalry: Optional[CareerRivalry] = None
    next_match: Optional[CareerMatchCard] = None
    weekly_action_used: bool = False
    weekly_action_id: str = ""
    pending_dilemma: Optional[dict[str, Any]] = None
    news_wire: list[str] = field(default_factory=list)
    milestones: list[str] = field(default_factory=list)
    hof_inducted: bool = False
    seed: int = 1993
    depth: dict[str, Any] = field(default_factory=dict)   # WRC12.3 career_depth: story, injury, contract

    @property
    def ovr(self) -> int:
        vals = [int(self.attrs.get(k, 68)) for k in ATTR_NAMES]
        return max(55, min(99, int(round(sum(vals) / len(vals)))))

    @property
    def is_ppv(self) -> bool:
        return int(self.week) >= 4

    @property
    def alignment_label(self) -> str:
        if self.alignment >= 45:
            return "PURE BABYFACE"
        if self.alignment >= 10:
            return "FAN FAVORITE"
        if self.alignment <= -45:
            return "TOP HEEL"
        if self.alignment <= -10:
            return "RULEBREAKER"
        return "TWEENER"

    @property
    def division_tier(self) -> tuple[int, str]:
        if self.holds_title("world"):
            return 4, "WORLD HEAVYWEIGHT CHAMPION"
        if self.rank_in("world") <= 5 or self.overness >= 72:
            return 4, "MAIN EVENT MEGASTAR"
        if self.holds_title("ic") or self.holds_title("tag"):
            return 3, "CHAMPIONSHIP CONTENDER"
        if self.rank_in("ic") <= 6 or self.overness >= 35:
            return 2, "INTERCONTINENTAL CHASE"
        return 1, "PROVING GROUND ROOKIE"

    def show_info(self) -> dict[str, Any]:
        ppv = FED.PPV_CALENDAR[(self.month - 1) % len(FED.PPV_CALENDAR)]
        if self.is_ppv:
            return {"name": ppv["name"], "ring": ppv["ring"], "is_ppv": True, "theme_mode": ppv["theme_mode"], "tagline": ppv["tagline"]}
        return {
            "name": f"MONDAY NIGHT WRESTLING  •  WK {self.week}",
            "ring": "wwf" if (self.month % 2 == 1) else "wcw",
            "is_ppv": False,
            "theme_mode": "singles",
            "tagline": f"ROAD TO {ppv['name']}",
        }

    def holds_title(self, title_id: str) -> bool:
        h = self.champions.get(title_id)
        if title_id == "tag":
            return isinstance(h, list) and self.player_id in h
        return str(h or "") == self.player_id

    def titles_held(self) -> list[str]:
        return [t for t in ("world", "ic", "tag") if self.holds_title(t)]

    def rank_in(self, div: str) -> int:
        lst = self.rankings.get(div, [])
        if self.holds_title(div):
            return 0
        try:
            return lst.index(self.player_id) + 1
        except ValueError:
            return 11

    def upgrade_cost(self, attr: str) -> tuple[int, int]:
        v = int(self.attrs.get(attr, 68))
        if v >= 99:
            return 999, 999999
        sp_c = 1 + max(0, (v - 66) // 5)
        cash_c = 350 + max(0, (v - 64) * 55)
        return sp_c, cash_c

    def can_induct_hof(self) -> bool:
        return (not self.hof_inducted) and len(self.milestones) >= HOF_REQUIRED_COUNT

    def add_news(self, text: str) -> None:
        s = str(text).strip()
        if not s:
            return
        self.news_wire.insert(0, f"Y{self.year} M{self.month}W{self.week}: {s}")
        self.news_wire = self.news_wire[:24]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        import save_schema
        d["version"] = save_schema.CURRENT["career"]           # WRC12.5
        d["rivalry"] = self.rivalry.to_dict() if self.rivalry else None
        d["next_match"] = self.next_match.to_dict() if self.next_match else None
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CareerState":
        import save_schema
        d = save_schema.migrate("career", d)                   # WRC12.5
        st = cls(
            slot=int(d.get("slot", 1)),
            player_id=str(d.get("player_id", "hogan")),
            player_name=str(d.get("player_name", "HULK HOGAN")),
            nickname=str(d.get("nickname", "THE IMMORTAL")),
            is_caw=bool(d.get("is_caw", False)),
            base_legend=str(d.get("base_legend", "hogan")),
            archetype=str(d.get("archetype", "powerhouse")),
            finisher=str(d.get("finisher", "ATOMIC LEG DROP")),
            finisher_type=str(d.get("finisher_type", "impact")),
            secondary_finisher=str(d.get("secondary_finisher", "")),
            secondary_finisher_type=str(d.get("secondary_finisher_type", "impact")),
            attire_rgb=[int(x) for x in (d.get("attire_rgb") or [220, 42, 46])[:3]],
            pyro_rgb=[int(x) for x in (d.get("pyro_rgb") or [255, 208, 56])[:3]],
            year=int(d.get("year", 1)),
            month=max(1, min(12, int(d.get("month", 1)))),
            week=max(1, min(4, int(d.get("week", 1)))),
            total_weeks=int(d.get("total_weeks", 1)),
            difficulty=str(d.get("difficulty", "NORMAL")),
            attrs={k: int((d.get("attrs") or {}).get(k, 68)) for k in ATTR_NAMES},
            sp=int(d.get("sp", 4)),
            cash=int(d.get("cash", 2500)),
            overness=max(0, min(100, int(d.get("overness", 12)))),
            alignment=max(-100, min(100, int(d.get("alignment", 40)))),
            fatigue=float(d.get("fatigue", 0.0)),
            wear_head=float(d.get("wear_head", 0.0)),
            wear_torso=float(d.get("wear_torso", 0.0)),
            wear_legs=float(d.get("wear_legs", 0.0)),
            unlocked_perks=list(d.get("unlocked_perks") or []),
            equipped_perks=list(d.get("equipped_perks") or [])[:MAX_EQUIPPED_PERKS],
            unlocked_managers=list(d.get("unlocked_managers") or ["NONE"]),
            manager_id=str(d.get("manager_id", "NONE")),
            tag_partner_id=str(d.get("tag_partner_id", "macho")),
            wins=int(d.get("wins", 0)),
            losses=int(d.get("losses", 0)),
            streak=int(d.get("streak", 0)),
            best_streak=int(d.get("best_streak", 0)),
            best_stars=float(d.get("best_stars", 0.0)),
            stars_sum=float(d.get("stars_sum", 0.0)),
            matches_played=int(d.get("matches_played", 0)),
            finishers_hit_total=int(d.get("finishers_hit_total", 0)),
            title_defenses_total=int(d.get("title_defenses_total", 0)),
            royal_rumble_winner_year=int(d.get("royal_rumble_winner_year", 0)),
            mitb_holder=bool(d.get("mitb_holder", False)),
            champions=dict(d.get("champions") or {"world": "hogan", "ic": "perfect", "tag": ["hawk", "animal"]}),
            reign_defenses={k: int(v) for k, v in (d.get("reign_defenses") or {"world": 0, "ic": 0, "tag": 0}).items()},
            rankings={k: list(v) for k, v in (d.get("rankings") or {}).items()},
            rivalry=CareerRivalry.from_dict(d["rivalry"]) if isinstance(d.get("rivalry"), dict) else None,
            next_match=CareerMatchCard.from_dict(d["next_match"]) if isinstance(d.get("next_match"), dict) else None,
            weekly_action_used=bool(d.get("weekly_action_used", False)),
            weekly_action_id=str(d.get("weekly_action_id", "")),
            pending_dilemma=d.get("pending_dilemma") if isinstance(d.get("pending_dilemma"), dict) else None,
            news_wire=list(d.get("news_wire") or []),
            milestones=list(d.get("milestones") or []),
            hof_inducted=bool(d.get("hof_inducted", False)),
            seed=int(d.get("seed", 1993)),
            depth=dict(d.get("depth") or {}),
        )
        return st


# ---------------------------------------------------------------------------
# Superstar Roster / CAW Registration & Live Combat Modifier Application
# ---------------------------------------------------------------------------

def ensure_career_superstar_registered(st: CareerState) -> None:
    """Register Rookie CAW into live roster, CAW store, and LiveRig alias so it plays in full 3D!"""
    if not st.is_caw:
        # Also allow Legend career players to reflect custom-equipped finisher!
        try:
            import roster as R
            if st.player_id in R.ROSTER_BY_ID and st.finisher:
                R.ROSTER_BY_ID[st.player_id]["finisher"] = st.finisher
                R.ROSTER_BY_ID[st.player_id]["finisher_type"] = st.finisher_type
        except Exception:
            pass
        return
    try:
        from caw3d import CAWProfile, CreationSuiteStore
        prof = CAWProfile(
            caw_id=st.player_id,
            name=st.player_name,
            nickname=st.nickname,
            base_legend=st.base_legend,
            alignment="FACE" if st.alignment >= 0 else "HEEL",
            weight_class=ARCHETYPE_TEMPLATES.get(st.archetype, {}).get("weight_class", "heavy"),
            archetype=st.archetype,
            finisher=st.finisher,
            finisher_type=st.finisher_type,
            attire_rgb=tuple(st.attire_rgb[:3]),
            pyro_rgb=tuple(st.pyro_rgb[:3]),
            strength=st.attrs["strength"],
            grappling=st.attrs["grappling"],
            striking=st.attrs["striking"],
            speed=st.attrs["speed"],
            toughness=st.attrs["toughness"],
            aerial=st.attrs["aerial"],
            charisma=st.attrs["charisma"],
        )
        CreationSuiteStore.register_in_roster(prof)
        # Register live 3D rig alias & prototype whitelist!
        from render3d import sim_bridge as SB
        SB.register_live_alias(st.player_id, st.base_legend)
        try:
            import prototype as PR
            PR.allow_legends(SB.LIVE_LEGENDS)
        except Exception:
            pass
    except Exception:
        pass


def apply_career_modifiers_to_sim(st: CareerState, sim, player_w, opp_w=None) -> None:
    """Apply live RPG Attributes, Perks, Manager bonuses, Pre-Match Ambush & Limb Wear to MatchSimulation."""
    if player_w is None:
        return
    ensure_career_superstar_registered(st)
    player_w.finisher_name = st.finisher
    player_w.finisher_type = st.finisher_type
    player_w.alignment = "face" if st.alignment >= 0 else "heel"

    import career_depth                         # WRC12.3: working hurt costs attributes
    A = dict(st.attrs)
    for k_i, v_i in career_depth.injury_mods(st).items():
        A[k_i] = int(A.get(k_i, 70)) + int(v_i)

    # 1. Attribute scaling around 82 baseline
    str_s = 1.0 + (A["strength"] - 80) * 0.0065
    spd_s = 1.0 + (A["speed"] - 80) * 0.0055
    tgh_s = 1.0 + (A["toughness"] - 80) * 0.0060
    cha_s = 1.0 + (A["charisma"] - 80) * 0.0070
    player_w.power = max(0.72, min(1.38, float(getattr(player_w, "power", 1.0)) * str_s))
    player_w.speed = max(0.75, min(1.32, float(getattr(player_w, "speed", 1.0)) * spd_s))
    player_w.career_toughness_mult = max(0.78, min(1.32, tgh_s))
    player_w.career_mom_mult = max(0.80, min(1.45, cha_s))
    player_w.career_perks = set(st.equipped_perks)

    # 2. Equipped Perks
    if "crowd_darling" in st.equipped_perks:
        player_w.career_mom_mult *= 1.25
    if "giant_killer" in st.equipped_perks:
        player_w.power *= 1.12
    if "second_wind" in st.equipped_perks:
        player_w.add_momentum(14.0, flat=True)
    if "hardcore_legend" in st.equipped_perks and st.next_match is not None and st.next_match.mode in ("nodq", "cage", "ladder", "tables", "hiac", "fca"):
        player_w.power *= 1.18
    if "dirty_strategist" in st.equipped_perks and opp_w is not None:
        opp_w.damage = min(99.0, float(getattr(opp_w, "damage", 0.0)) + 8.0)

    # 3. Ringside Manager Perks & WRC19.3 3D Ringside Manager attachment
    mgr = str(st.manager_id or "NONE").upper()
    if sim is not None:
        sim.career_manager = mgr if mgr != "NONE" else "NONE"
    if mgr == "ELIZABETH":
        player_w.add_momentum(15.0, flat=True)
    elif mgr == "JIMMY_HART" and opp_w is not None:
        opp_w.damage = min(99.0, float(getattr(opp_w, "damage", 0.0)) + 8.0)
    elif mgr == "HEENAN":
        player_w.add_momentum(12.0, flat=True)
    elif mgr == "MR_FUJI" and opp_w is not None:
        opp_w.damage = min(99.0, float(getattr(opp_w, "damage", 0.0)) + 12.0)
    elif mgr == "PAUL_BEARER":
        player_w.add_momentum(18.0, flat=True)
        player_w.career_toughness_mult *= 1.12

    # 4. Pre-Match Weekly Action Bonuses (Promo Momentum / Ambush Damage)
    if st.next_match is not None:
        if st.next_match.player_start_mom > 0.0:
            player_w.add_momentum(float(st.next_match.player_start_mom), flat=True)
        if st.next_match.opp_start_dmg > 0.0 and opp_w is not None:
            opp_w.damage = min(99.0, float(getattr(opp_w, "damage", 0.0)) + float(st.next_match.opp_start_dmg))
        if st.next_match.rivalry_heat > 0 and getattr(sim.match, "atmosphere", None) is not None:
            sim.match.atmosphere.add_heat(min(55.0, float(st.next_match.rivalry_heat) * 0.55))

    # 5. Carry-over Wear & Fatigue (slight starting damage/limb wear if fighting hurt!)
    if st.fatigue >= 45.0:
        player_w.damage = min(35.0, float(getattr(player_w, "damage", 0.0)) + (st.fatigue - 40.0) * 0.25)
    if hasattr(player_w, "limb_wear") and isinstance(player_w.limb_wear, dict):
        player_w.limb_wear["head"] = max(float(player_w.limb_wear.get("head", 0.0)), st.wear_head * 0.35)
        player_w.limb_wear["torso"] = max(float(player_w.limb_wear.get("torso", 0.0)), st.wear_torso * 0.35)
        player_w.limb_wear["legs"] = max(float(player_w.limb_wear.get("legs", 0.0)), st.wear_legs * 0.35)


# ---------------------------------------------------------------------------
# Core Career Engine Operations (Onboarding, Weekly Loop, Matches, World Sim)
# ---------------------------------------------------------------------------

def _all_opponent_ids(player_id: str) -> list[str]:
    import roster as R
    return [rid for rid in R.game_ids() if rid != player_id]


def _name_of(rid: str) -> str:
    import roster as R
    ent = R.ROSTER_BY_ID.get(rid)
    return str(ent["name"]).upper() if ent else str(rid).upper()


def _init_rankings(player_id: str, is_caw: bool, rng: random.Random) -> tuple[dict[str, Any], dict[str, list[str]]]:
    pool = _all_opponent_ids(player_id)
    world_champ = "hogan" if player_id != "hogan" else "undertaker"
    ic_champ = "perfect" if player_id != "perfect" else "bret"
    tag_champs = ["hawk", "animal"] if player_id not in ("hawk", "animal") else ["ax", "smash"]
    champions = {"world": world_champ, "ic": ic_champ, "tag": list(tag_champs)}

    w_pool = [r for r in pool if r != world_champ]
    rng.shuffle(w_pool)
    ic_pool = [r for r in pool if r != ic_champ]
    rng.shuffle(ic_pool)
    t_pool = [r for r in pool if r not in tag_champs]
    rng.shuffle(t_pool)

    # Rookie CAW starts #10 in IC, unranked in World; Legend starts #6 in IC & #7 in World
    ic_rank = ic_pool[:9] + [player_id] if is_caw else (ic_pool[:5] + [player_id] + ic_pool[5:9])
    w_rank = w_pool[:10] if is_caw else (w_pool[:6] + [player_id] + w_pool[6:9])
    t_rank = t_pool[:7] + [player_id] + t_pool[7:9]
    return champions, {"world": w_rank[:10], "ic": ic_rank[:10], "tag": t_rank[:10]}


def _pick_partner(player_id: str, rng: random.Random) -> str:
    from career_mode import DEFAULT_TAG_PARTNERS
    p = DEFAULT_TAG_PARTNERS.get(player_id)
    opps = _all_opponent_ids(player_id)
    if p and p in opps:
        return p
    return rng.choice(opps)


def _generate_objectives(st: CareerState, mode: str, title_id: str | None, is_ppv: bool) -> list[CareerObjective]:
    rng = random.Random(st.seed + st.total_weeks * 131 + st.matches_played * 17)
    objs = [
        CareerObjective("win", "WIN THE MATCH", reward_sp=2 if is_ppv else 1, reward_cash=1600 if is_ppv else 900, primary=True),
    ]
    bonus_pool = [
        CareerObjective("finisher", f"CONNECT WITH {st.finisher[:20]}", reward_sp=1, reward_cash=750),
        CareerObjective("stars_35", "EARN 3.5+ STAR MATCH RATING", reward_sp=2, reward_cash=1100),
        CareerObjective("clean_win", "WIN UNDER 75% DAMAGE TAKEN", reward_sp=1, reward_cash=800),
        CareerObjective("high_momentum", "BUILD 100% MOMENTUM TWICE", reward_sp=1, reward_cash=700),
    ]
    if title_id:
        bonus_pool.insert(0, CareerObjective("stars_40", "DELIVER A 4.0+ STAR TITLE CLASSIC", reward_sp=2, reward_cash=1500))
    if mode in ("nodq", "tables", "ladder", "cage", "hiac", "fca"):
        bonus_pool.insert(0, CareerObjective("extreme_spot", "WIN THE STIPULATION WAR", reward_sp=2, reward_cash=1200))
    rng.shuffle(bonus_pool)
    objs.extend(bonus_pool[:2])
    return objs


def generate_next_match(st: CareerState, *, force_title_id: str | None = None, force_mode: str | None = None, is_cash_in: bool = False) -> CareerMatchCard:
    """Book the player's next Career match based on calendar, rankings, rivalries & PPV calendar."""
    rng = random.Random(st.seed + st.total_weeks * 97 + st.month * 31 + st.week * 7)
    sinfo = st.show_info()
    is_ppv = bool(sinfo["is_ppv"])
    opps = _all_opponent_ids(st.player_id)

    mode = force_mode or "singles"
    title_id = force_title_id
    opp_id = None
    partner_id = None
    opp_partner_id = None
    label = "MONDAY NIGHT SHOWCASE"
    heat = st.rivalry.heat if st.rivalry else 0

    if is_cash_in and st.mitb_holder:
        title_id = "world"
        opp_id = str(st.champions.get("world", "hogan"))
        if opp_id == st.player_id:
            opp_id = rng.choice(opps)
        mode = "singles"
        label = "MONEY IN THE BANK CASH-IN!!"
    elif is_ppv and st.month == 1 and not st.holds_title("world") and force_title_id is None:
        # Month 1 Royal Rumble!
        mode = "rumble"
        opp_id = rng.choice(opps)
        label = "20-MAN ROYAL RUMBLE  •  WINNER HEADLINES WRESTLEMANIA"
    elif is_ppv and st.month == 3 and st.royal_rumble_winner_year == st.year and not st.holds_title("world"):
        # Month 3 WrestleMania Main Event earned via Royal Rumble!
        title_id = "world"
        opp_id = str(st.champions.get("world", "hogan"))
        if opp_id == st.player_id:
            opp_id = rng.choice(opps)
        mode = "singles"
        label = "WRESTLEMANIA MAIN EVENT  •  WORLD HEAVYWEIGHT TITLE"
    elif is_ppv and force_title_id is None and not is_cash_in and st.depth.get("title_shot") \
            and not st.holds_title("world") and st.month not in (1, 3):
        # WRC12.3: a storyline (CHASING GOLD) earned a championship match on the next PPV
        title_id = "world"
        opp_id = str(st.champions.get("world", "hogan"))
        if opp_id == st.player_id:
            opp_id = rng.choice(opps)
        mode = "singles"
        label = "STORYLINE PAYOFF  •  WORLD HEAVYWEIGHT TITLE SHOT"
        st.depth["title_shot"] = False
    elif is_ppv and st.month == 8 and not st.mitb_holder and force_title_id is None and not st.holds_title("world") and st.overness >= 30:
        # Month 8 SummerSlam MITB Ladder Opportunity!
        mode = "ladder"
        title_id = "mitb"
        opp_id = st.rivalry.rival_id if st.rivalry else rng.choice(opps)
        label = "MONEY IN THE BANK LADDER MATCH"
    elif title_id in ("world", "ic", "tag"):
        if title_id == "tag":
            mode = "tag"
            partner_id = st.tag_partner_id if st.tag_partner_id in opps else _pick_partner(st.player_id, rng)
            t_ch = st.champions.get("tag", ["hawk", "animal"])
            if st.holds_title("tag"):
                rem = [x for x in opps if x != partner_id]
                opp_id, opp_partner_id = rem[0], rem[1]
                label = "WORLD TAG TEAM TITLE DEFENSE"
            else:
                opp_id = t_ch[0] if t_ch[0] != st.player_id else opps[0]
                opp_partner_id = t_ch[1] if len(t_ch) > 1 and t_ch[1] != st.player_id else opps[1]
                label = "WORLD TAG TEAM CHAMPIONSHIP"
        else:
            if st.holds_title(title_id):
                # Defending against top contender or active rival
                rank_list = [x for x in st.rankings.get(title_id, opps) if x != st.player_id]
                opp_id = st.rivalry.rival_id if (st.rivalry and st.rivalry.heat >= 50) else (rank_list[0] if rank_list else rng.choice(opps))
                label = f"{FED.TITLE_DEFS[title_id]['short']} DEFENSE"
            else:
                opp_id = str(st.champions.get(title_id, rng.choice(opps)))
                if opp_id == st.player_id:
                    opp_id = rng.choice(opps)
                label = f"{FED.TITLE_DEFS[title_id]['short']} MATCH"
    elif is_ppv:
        # Monthly PPV: automatically defend a held title, chase a title if ranked #1-#2, or settle active rivalry!
        if st.holds_title("world"):
            title_id = "world"
            rank_list = [x for x in st.rankings.get("world", opps) if x != st.player_id]
            opp_id = st.rivalry.rival_id if (st.rivalry and st.rivalry.heat >= 45) else (rank_list[0] if rank_list else rng.choice(opps))
            label = f"{sinfo['name']}  •  WORLD TITLE DEFENSE"
        elif st.holds_title("ic"):
            title_id = "ic"
            rank_list = [x for x in st.rankings.get("ic", opps) if x != st.player_id]
            opp_id = st.rivalry.rival_id if (st.rivalry and st.rivalry.heat >= 45) else (rank_list[0] if rank_list else rng.choice(opps))
            label = f"{sinfo['name']}  •  IC TITLE DEFENSE"
        elif st.rank_in("world") <= 2:
            title_id = "world"
            opp_id = str(st.champions.get("world", rng.choice(opps)))
            label = f"{sinfo['name']}  •  WORLD HEAVYWEIGHT TITLE SHOT!"
        elif st.rank_in("ic") <= 2:
            title_id = "ic"
            opp_id = str(st.champions.get("ic", rng.choice(opps)))
            label = f"{sinfo['name']}  •  INTERCONTINENTAL TITLE SHOT!"
        else:
            opp_id = st.rivalry.rival_id if st.rivalry else rng.choice(opps)
            label = f"{sinfo['name']}  •  GRUDGE BLOWOFF"
        # Escalate PPV stipulation with rivalry heat or PPV theme!
        if force_mode is None and mode == "singles":
            if heat >= 80:
                mode = rng.choice(("hiac", "cage", "lms"))
            elif heat >= 55:
                mode = rng.choice(("cage", "nodq", "fca"))
            elif sinfo["theme_mode"] in ("cage", "nodq", "fca", "lms"):
                mode = sinfo["theme_mode"]
    else:
        # Weekly TV match: rivalry escalation, rankings bout, or occasional tag showcase
        if st.rivalry is not None and (st.week == 3 or rng.random() < 0.65):
            opp_id = st.rivalry.rival_id
            label = f"RIVALRY CLASH  •  {st.rivalry.intensity()}"
            if force_mode is None and st.rivalry.heat >= 60 and st.week == 3:
                mode = rng.choice(("nodq", "fca"))
        else:
            div = "world" if st.rank_in("world") <= 8 else "ic"
            rlist = [x for x in st.rankings.get(div, opps) if x != st.player_id]
            opp_id = rng.choice(rlist[:6]) if rlist else rng.choice(opps)
            label = "MAIN EVENT CONTENDER BOUT" if div == "world" else "IC RANKINGS SHOWCASE"

    if opp_id is None or opp_id == st.player_id:
        opp_id = rng.choice(opps)

    if mode == "tag" and (partner_id is None or opp_partner_id is None):
        partner_id = st.tag_partner_id if (st.tag_partner_id in opps and st.tag_partner_id != opp_id) else next((x for x in opps if x != opp_id), opps[0])
        opp_partner_id = next((x for x in opps if x not in (opp_id, partner_id)), opps[-1])

    # Difficulty scales naturally with PPV / Title / Tier
    diff = st.difficulty
    if is_ppv and title_id == "world" and diff == "EASY":
        diff = "NORMAL"

    card = CareerMatchCard(
        opponent_id=opp_id,
        partner_id=partner_id,
        opp_partner_id=opp_partner_id,
        mode=mode,
        title_id=title_id,
        is_ppv=is_ppv,
        show_name=sinfo["name"],
        ring_theme=sinfo["ring"],
        label=label,
        difficulty=diff,
        rivalry_heat=heat,
        is_title_shot=bool(title_id in ("world", "ic", "tag", "mitb")),
        is_cash_in=bool(is_cash_in),
        objectives=_generate_objectives(st, mode, title_id, is_ppv),
        pre_angle="mitb_cashin" if is_cash_in else None,
        opp_start_dmg=22.0 if is_cash_in else 0.0,
    )
    st.next_match = card
    return card


def create_caw_career(
    slot: int,
    name: str,
    nickname: str = "THE RISING STAR",
    archetype: str = "powerhouse",
    alignment: str = "FACE",
    base_legend: str | None = None,
    finisher: str | None = None,
    finisher_type: str | None = None,
    attire_rgb: tuple[int, int, int] = (220, 42, 46),
    pyro_rgb: tuple[int, int, int] = (255, 208, 56),
    difficulty: str = "NORMAL",
) -> CareerState:
    tpl = ARCHETYPE_TEMPLATES.get(archetype, ARCHETYPE_TEMPLATES["powerhouse"])
    clean_name = (name or "ROOKIE STAR").strip().upper()[:20]
    import re
    slug = re.sub(r"[^a-z0-9]+", "_", clean_name.lower()).strip("_") or "rookie"
    caw_id = f"caw_s{slot}_{slug[:14]}"
    rng = random.Random(abs(hash((slot, clean_name, archetype))) % (1 << 30))
    champions, rankings = _init_rankings(caw_id, is_caw=True, rng=rng)
    st = CareerState(
        slot=slot,
        player_id=caw_id,
        player_name=clean_name,
        nickname=(nickname or "THE RISING STAR").strip().upper()[:28],
        is_caw=True,
        base_legend=base_legend or tpl["base_legend"],
        archetype=archetype,
        finisher=(finisher or tpl["finisher"]).upper(),
        finisher_type=finisher_type or tpl["finisher_type"],
        attire_rgb=list(attire_rgb),
        pyro_rgb=list(pyro_rgb),
        difficulty=difficulty,
        attrs=dict(tpl["stats"]),
        sp=4,
        cash=2500,
        overness=10,
        alignment=45 if alignment.upper() == "FACE" else -45,
        tag_partner_id=_pick_partner(caw_id, rng),
        champions=champions,
        rankings=rankings,
        seed=rng.randrange(1 << 24),
    )
    ensure_career_superstar_registered(st)
    st.add_news(f"ROOKIE SENSATION {st.player_name} SIGNS WITH EMPIRE PRO WRESTLING!!")
    generate_next_match(st)
    return st


def create_legend_career(slot: int, legend_id: str, difficulty: str = "NORMAL") -> CareerState:
    import roster as R
    ent = R.ROSTER_BY_ID.get(legend_id, R.ROSTER_BY_ID["hogan"])
    rid = str(ent["id"])
    rng = random.Random(abs(hash((slot, rid))) % (1 << 30))
    champions, rankings = _init_rankings(rid, is_caw=False, rng=rng)
    align_str = FED.DEFAULT_ALIGNMENTS.get(rid, str(ent.get("alignment", "face")).upper())
    pwr = float(ent.get("power", 1.0))
    spd = float(ent.get("speed", 1.0))
    base_str = max(68, min(95, int(round(78 + (pwr - 1.0) * 65))))
    base_spd = max(64, min(94, int(round(78 + (spd - 1.0) * 65))))
    attrs = {
        "strength": base_str,
        "grappling": max(70, min(94, int(round(80 + (pwr - 0.95) * 28)))),
        "striking": max(70, min(93, int(round(79 + (spd - 0.95) * 26)))),
        "speed": base_spd,
        "toughness": max(72, min(95, int(round(80 + (pwr - 0.95) * 35)))),
        "aerial": max(62, min(93, int(round(72 + (spd - 0.95) * 45)))),
        "charisma": 84,
    }
    st = CareerState(
        slot=slot,
        player_id=rid,
        player_name=str(ent["name"]).upper(),
        nickname=str(ent.get("nickname", "THE LEGEND")).upper(),
        is_caw=False,
        base_legend=rid,
        archetype=str(ent.get("ai_style", "powerhouse")),
        finisher=str(ent["finisher"]).upper(),
        finisher_type=str(ent.get("finisher_type", "impact")),
        difficulty=difficulty,
        attrs=attrs,
        sp=3,
        cash=4500,
        overness=38,
        alignment=55 if align_str.upper() == "FACE" else -55,
        tag_partner_id=_pick_partner(rid, rng),
        champions=champions,
        rankings=rankings,
        seed=rng.randrange(1 << 24),
    )
    st.add_news(f"{st.player_name} LAUNCHES A NEW CHAMPIONSHIP CAMPAIGN IN YEAR 1!")
    generate_next_match(st)
    return st


def upgrade_attribute(st: CareerState, attr: str) -> tuple[bool, str]:
    if attr not in ATTR_NAMES:
        return False, "Unknown attribute"
    cur = int(st.attrs.get(attr, 68))
    if cur >= 99:
        return False, f"{ATTR_LABELS[attr]} ALREADY MAXED (99)!"
    sp_c, cash_c = st.upgrade_cost(attr)
    if st.sp < sp_c:
        return False, f"NEED {sp_c} SP (HAVE {st.sp})"
    if st.cash < cash_c:
        return False, f"NEED ${cash_c:,} (HAVE ${st.cash:,})"
    st.sp -= sp_c
    st.cash -= cash_c
    st.attrs[attr] = min(99, cur + 2)
    ensure_career_superstar_registered(st)
    if st.ovr >= 90 and "ovr_90_legend" not in st.milestones:
        st.milestones.append("ovr_90_legend")
        st.add_news(f"MILESTONE UNLOCKED: {st.player_name} REACHES {st.ovr} OVR MEGASTAR STATUS!!")
    return True, f"{ATTR_LABELS[attr]} UPGRADED TO {st.attrs[attr]} (OVR {st.ovr})"


def toggle_or_buy_perk(st: CareerState, perk_id: str) -> tuple[bool, str]:
    p = PERKS_BY_ID.get(perk_id)
    if p is None:
        return False, "Unknown perk"
    if perk_id in st.equipped_perks:
        st.equipped_perks.remove(perk_id)
        return True, f"UNEQUIPPED {p['name']}"
    if perk_id not in st.unlocked_perks:
        if st.overness < p["ov_req"]:
            return False, f"REQUIRES {p['ov_req']} OVERNESS"
        if st.cash < p["cost"]:
            return False, f"NEED ${p['cost']:,}"
        st.cash -= p["cost"]
        st.unlocked_perks.append(perk_id)
    if len(st.equipped_perks) >= MAX_EQUIPPED_PERKS:
        st.equipped_perks.pop(0)
    st.equipped_perks.append(perk_id)
    return True, f"EQUIPPED {p['name']}!"


def hire_or_select_manager(st: CareerState, mgr_id: str) -> tuple[bool, str]:
    m = MANAGERS_BY_ID.get(mgr_id)
    if m is None:
        return False, "Unknown manager"
    if mgr_id not in st.unlocked_managers:
        if st.overness < m["ov_req"]:
            return False, f"REQUIRES {m['ov_req']} OVERNESS"
        if st.cash < m["cost"]:
            return False, f"NEED ${m['cost']:,}"
        st.cash -= m["cost"]
        st.unlocked_managers.append(mgr_id)
    st.manager_id = mgr_id
    st.add_news(f"{st.player_name} SIGNS {m['name']} AS RINGSIDE MANAGER!" if mgr_id != "NONE" else f"{st.player_name} GOES SOLO WITHOUT A MANAGER.")
    return True, f"MANAGER SET: {m['name']}"


def set_career_finisher(st: CareerState, finisher_name: str, finisher_type: str = "impact") -> tuple[bool, str]:
    st.finisher = str(finisher_name).upper()
    st.finisher_type = str(finisher_type).lower()
    ensure_career_superstar_registered(st)
    return True, f"FINISHER SET: {st.finisher}"


def build_promo_angle(st: CareerState, action_id: str):
    """Build a live 3D `AngleDirector3D` cutscene for the selected weekly promo/ambush action."""
    from render3d.angle_director import AngleDirector3D, AngleBeat
    opp_id = st.next_match.opponent_id if st.next_match else (st.rivalry.rival_id if st.rivalry else "hogan")
    me_rig = st.base_legend if st.is_caw else st.player_id
    opp_nm = _name_of(opp_id)
    me_nm = st.player_name
    show_nm = st.show_info()["name"]

    if action_id == "promo_face":
        beats = [
            AngleBeat(me_rig, me_nm, f"LISTEN TO THESE FANS HERE TONIGHT AT {show_nm}!!", 2.3, "talk"),
            AngleBeat(me_rig, me_nm, f"{opp_nm}, STEP IN THE RING — WE'RE GOING TO STEAL THE SHOW!", 2.4, "talk"),
        ]
        kind = "promo"
    elif action_id == "promo_heel":
        beats = [
            AngleBeat(me_rig, me_nm, "SHUT YOUR MOUTHS! NONE OF YOU DESERVE TO WATCH GREATNESS!", 2.4, "talk"),
            AngleBeat(me_rig, me_nm, f"TONIGHT, {opp_nm} LEARNS WHO REALLY RUNS THIS FEDERATION!", 2.4, "talk"),
        ]
        kind = "promo"
    elif action_id == "callout":
        beats = [
            AngleBeat(me_rig, me_nm, f"{opp_nm}!! GET OUT HERE RIGHT NOW AND FACE ME MAN-TO-MAN!", 2.3, "talk"),
            AngleBeat(opp_id, opp_nm, f"YOU ASKED FOR IT, {me_nm} — I'M GOING TO END YOUR CAREER!", 2.4, "stare"),
        ]
        kind = "callout"
    elif action_id == "turn_align":
        turned_heel = (st.alignment < 0)
        line1 = "I CARRIED THESE UNGRATEFUL FANS LONG ENOUGH — IT'S ALL ABOUT ME NOW!!" if turned_heel else "I WAS WRONG — FROM TONIGHT ON, I FIGHT FOR EVERY FAN IN THIS ARENA!!"
        beats = [
            AngleBeat(me_rig, me_nm, line1, 2.6, "talk"),
            AngleBeat(opp_id, opp_nm, f"WHAT A SHOCKING TURN BY {me_nm}!! THE ARENA HAS EXPLODED!!", 2.3, "stare"),
        ]
        kind = "callout"
    else:  # ambush
        beats = [
            AngleBeat(me_rig, me_nm, f"{me_nm} BLINDSIDES {opp_nm} BEFORE THE BELL EVEN RINGS!!", 2.3, "attack"),
            AngleBeat(opp_id, opp_nm, f"{opp_nm} IS ROCKED EARLY — OFFICIALS ARE SCRAMBLING!", 2.1, "stare"),
        ]
        kind = "ambush"
    return AngleDirector3D(kind, me_rig, opp_id, actor_a_name=me_nm, actor_b_name=opp_nm, beats=beats, show_name=show_nm)


def perform_weekly_action(st: CareerState, action_id: str) -> tuple[bool, str, Any]:
    """Execute the player's 1 weekly backstage/promo action. Returns (ok, message, optional AngleDirector3D)."""
    if st.weekly_action_used:
        return False, "WEEKLY ACTION ALREADY USED THIS WEEK", None
    act = WEEKLY_ACTIONS_BY_ID.get(action_id)
    if act is None:
        return False, "Unknown weekly action", None
    if act["cost"] > 0 and st.cash < act["cost"]:
        return False, f"NEED ${act['cost']:,} FOR {act['label']}", None
    if st.next_match is None:
        generate_next_match(st)

    st.cash -= act["cost"]
    st.weekly_action_used = True
    st.weekly_action_id = action_id
    opp_id = st.next_match.opponent_id
    opp_nm = _name_of(opp_id)
    angle = None

    if action_id == "promo_face":
        st.overness = min(100, st.overness + 6)
        st.alignment = min(100, st.alignment + 10)
        st.next_match.player_start_mom += 14.0
        st.add_news(f"{st.player_name} FIRES UP THE CROWD WITH A PASSIONATE BABYFACE PROMO!")
        angle = build_promo_angle(st, action_id)
        msg = "+6 OVERNESS, +10 FACE, +14 START MOMENTUM!"
    elif action_id == "promo_heel":
        st.overness = min(100, st.overness + 5)
        st.alignment = max(-100, st.alignment - 12)
        st.cash += 1800
        st.add_news(f"{st.player_name} DRAWS NUCLEAR HEAT ROASTING THE FANS & {opp_nm}!")
        angle = build_promo_angle(st, action_id)
        msg = "+5 OVERNESS, -12 HEEL, +$1,800 MERCH HEAT!"
    elif action_id == "callout":
        if st.rivalry is None or st.rivalry.rival_id != opp_id:
            st.rivalry = CareerRivalry(rival_id=opp_id, heat=36, weeks_active=1, reason="MIC CALLOUT", blowoff_month=st.month)
        else:
            st.rivalry.heat = min(100, st.rivalry.heat + 18)
        st.next_match.rivalry_heat = st.rivalry.heat
        st.overness = min(100, st.overness + 4)
        st.add_news(f"{st.player_name} CALLS OUT {opp_nm} FACE-TO-FACE — HEAT AT {st.rivalry.heat}!")
        angle = build_promo_angle(st, action_id)
        msg = f"RIVALRY HEAT SURGED TO {st.rivalry.heat}!"
    elif action_id == "ambush":
        st.alignment = max(-100, st.alignment - 14)
        st.next_match.opp_start_dmg += 12.0
        if st.rivalry is None or st.rivalry.rival_id != opp_id:
            st.rivalry = CareerRivalry(rival_id=opp_id, heat=42, weeks_active=1, reason="PRE-BELL AMBUSH", blowoff_month=st.month)
        else:
            st.rivalry.heat = min(100, st.rivalry.heat + 16)
        st.next_match.rivalry_heat = st.rivalry.heat
        st.add_news(f"CHAOS! {st.player_name} AMBUSHES {opp_nm} BACKSTAGE BEFORE THE MATCH!")
        angle = build_promo_angle(st, action_id)
        msg = f"{opp_nm} STARTS +12% DAMAGED! (-14 HEEL)"
    elif action_id == "turn_align":
        st.alignment = -65 if st.alignment >= 0 else 65
        st.overness = min(100, st.overness + 14)
        st.rivalry = CareerRivalry(rival_id=opp_id, heat=65, weeks_active=1, reason="SHOCKING TURN", blowoff_month=st.month)
        st.next_match.rivalry_heat = 65
        turn_lbl = "HEEL TURN" if st.alignment < 0 else "FACE REDEMPTION"
        st.add_news(f"BLOCKBUSTER {turn_lbl}!! {st.player_name} SHOCKS THE ENTIRE WRESTLING WORLD!")
        angle = build_promo_angle(st, action_id)
        msg = f"SHOCKING {turn_lbl}! +14 OVERNESS!"
    elif action_id == "rehab":
        st.fatigue = max(0.0, st.fatigue - 25.0)
        st.wear_head = max(0.0, st.wear_head - 22.0)
        st.wear_torso = max(0.0, st.wear_torso - 22.0)
        st.wear_legs = max(0.0, st.wear_legs - 22.0)
        st.add_news(f"{st.player_name} COMPLETES FULL MEDICAL REHAB & ICE BATH RECOVERY.")
        msg = "REHAB COMPLETE! -25 FATIGUE & -22 LIMB WEAR!"
        import career_depth
        healed = career_depth.heal_injury(st)    # WRC12.3: halves an injury's time out
        if healed:
            msg = healed
    elif action_id == "gym_spar":
        st.sp += 4
        st.fatigue = min(100.0, st.fatigue + 6.0)
        st.add_news(f"{st.player_name} CRUSHES AN INTENSIVE TRAINING CAMP (+4 SP).")
        msg = "+4 SKILL POINTS EARNED!"
    else:  # media
        st.cash += 2400
        st.overness = min(100, st.overness + 4)
        st.fatigue = min(100.0, st.fatigue + 5.0)
        st.add_news(f"{st.player_name} DRAWS HUGE RATINGS ON THE NATIONAL MEDIA TOUR (+$2,400).")
        msg = "+$2,400 PURSE & +4 OVERNESS!"

    return True, msg, angle


def resolve_dilemma(st: CareerState, choice_idx: int) -> str:
    """Resolve the active backstage dilemma and return headline string."""
    dil = st.pending_dilemma
    if not dil:
        return ""
    choices = dil.get("choices") or []
    ch = choices[max(0, min(len(choices) - 1, int(choice_idx)))]
    if ch.get("contract"):
        import career_depth                      # WRC12.3: contract talks
        career_depth.apply_contract_choice(st, ch)
    if ch.get("story_choice"):
        import career_depth                      # WRC19.3: branching storyline choice
        career_depth.apply_story_choice(st, ch)
    st.cash = max(0, st.cash + int(ch.get("cash", 0)))
    st.alignment = max(-100, min(100, st.alignment + int(ch.get("align", 0))))
    st.overness = max(0, min(100, st.overness + int(ch.get("overness", 0))))
    st.sp += int(ch.get("sp", 0))
    if ch.get("rank_delta"):
        div = "world" if (st.overness >= 45 or st.holds_title("ic") or st.rank_in("world") <= 10) else "ic"
        _promote_ranking(st, div, int(ch["rank_delta"]))
    st.fatigue = max(0.0, min(100.0, st.fatigue + float(ch.get("fatigue", 0.0))))
    wear_d = float(ch.get("wear", 0.0))
    if wear_d != 0.0:
        st.wear_head = max(0.0, min(100.0, st.wear_head + wear_d))
        st.wear_torso = max(0.0, min(100.0, st.wear_torso + wear_d))
        st.wear_legs = max(0.0, min(100.0, st.wear_legs + wear_d))
    if ch.get("betray_partner"):
        rival_p = st.tag_partner_id
        st.rivalry = CareerRivalry(rival_id=rival_p, heat=72, weeks_active=1, reason="TAG PARTNER BETRAYAL", blowoff_month=st.month)
        if st.next_match is not None:
            st.next_match.opponent_id = rival_p
            st.next_match.rivalry_heat = 72
            st.next_match.label = "PARTNER BETRAYAL GRUDGE MATCH!"
        rng = random.Random(st.seed + st.total_weeks * 19)
        st.tag_partner_id = next((x for x in _all_opponent_ids(st.player_id) if x != rival_p), "macho")
    elif ch.get("force_mode") and st.next_match is not None:
        st.next_match.mode = str(ch["force_mode"])
        if st.next_match.mode == "tag":
            st.next_match.partner_id = st.tag_partner_id
            opps = [x for x in _all_opponent_ids(st.player_id) if x not in (st.next_match.opponent_id, st.tag_partner_id)]
            st.next_match.opp_partner_id = opps[0] if opps else "rude"
    if ch.get("heat") and st.next_match is not None:
        opp_id = st.next_match.opponent_id
        if st.rivalry is None:
            st.rivalry = CareerRivalry(rival_id=opp_id, heat=min(100, 25 + int(ch["heat"])), weeks_active=1, reason="BACKSTAGE CLASH", blowoff_month=st.month)
        else:
            st.rivalry.heat = min(100, st.rivalry.heat + int(ch["heat"]))
        st.next_match.rivalry_heat = st.rivalry.heat

    opp_nm = _name_of(st.next_match.opponent_id if st.next_match else "hogan")
    part_nm = _name_of(st.tag_partner_id)
    rival_nm = _name_of(st.rivalry.rival_id) if st.rivalry is not None else opp_nm
    hl = str(ch.get("headline", "{me} MAKES A BOLD BACKSTAGE MOVE!")).format(
        me=st.player_name, opp=opp_nm, partner=part_nm, rival=rival_nm
    )
    st.add_news(hl)
    st.pending_dilemma = None
    return hl


def _promote_ranking(st: CareerState, div: str, steps: int) -> str:
    if st.holds_title(div):
        return ""
    lst = list(st.rankings.get(div, []))
    if st.player_id not in lst:
        if steps > 0 and (div == "ic" or st.overness >= 40):
            lst = (lst[:9] + [st.player_id])[:10]
            st.rankings[div] = lst
            return f"ENTERED {div.upper()} TOP 10 (#10)!"
        return ""
    old_i = lst.index(st.player_id)
    new_i = max(0, min(len(lst) - 1, old_i - steps))
    if new_i != old_i:
        lst.pop(old_i)
        lst.insert(new_i, st.player_id)
        st.rankings[div] = lst
        verb = "CLIMBED" if new_i < old_i else "DROPPED"
        return f"{verb} TO #{new_i + 1} IN {div.upper()} RANKINGS!"
    return ""


def _sim_background_world(st: CareerState, rng: random.Random) -> None:
    """Simulate the rest of the 35-legend world each week so titles & rankings feel alive."""
    opps = _all_opponent_ids(st.player_id)
    for div in ("ic", "world"):
        if not st.holds_title(div) and st.is_ppv and rng.random() < 0.24:
            rlist = [x for x in st.rankings.get(div, opps) if x != st.player_id]
            if rlist:
                chal = rlist[0]
                old_ch = str(st.champions.get(div, ""))
                if chal != old_ch:
                    st.champions[div] = chal
                    st.reign_defenses[div] = 0
                    st.add_news(f"TITLE CHANGE! {_name_of(chal)} DEFEATS {_name_of(old_ch)} FOR THE {FED.TITLE_DEFS[div]['short']}!!")
        # Slight weekly ranking shuffle among AI contenders
        lst = list(st.rankings.get(div, []))
        if len(lst) >= 4:
            i = rng.randrange(0, len(lst) - 1)
            if lst[i] != st.player_id and lst[i + 1] != st.player_id:
                lst[i], lst[i + 1] = lst[i + 1], lst[i]
                st.rankings[div] = lst


def record_career_match_result(
    st: CareerState,
    *,
    won: bool,
    stars: float,
    method: str = "PINFALL",
    finishers_hit: int = 0,
    player_damage_taken: float = 40.0,
    momentum_fills: int = 1,
    simmed: bool = False,
) -> CareerRecap:
    """Apply match outcome, evaluate objectives, award SP/Cash/Overness, update titles/rankings/HOF & advance calendar."""
    card = st.next_match or generate_next_match(st)
    rng = random.Random(st.seed + st.total_weeks * 43 + st.matches_played * 11)
    eff_stars = min(5.0, float(stars) + (0.40 if "showstopper" in st.equipped_perks else 0.0))

    # 1. Evaluate Live Match Objectives
    obj_sp = 0
    obj_cash = 0
    for o in card.objectives:
        ok = False
        if o.obj_id == "win":
            ok = bool(won)
        elif o.obj_id == "finisher":
            ok = int(finishers_hit) >= 1
        elif o.obj_id == "stars_35":
            ok = eff_stars >= 3.5
        elif o.obj_id == "stars_40":
            ok = eff_stars >= 4.0
        elif o.obj_id == "clean_win":
            ok = bool(won and player_damage_taken < 75.0)
        elif o.obj_id == "high_momentum":
            ok = int(momentum_fills) >= 2
        elif o.obj_id == "extreme_spot":
            ok = bool(won)
        o.completed = ok
        if ok:
            obj_sp += o.reward_sp
            obj_cash += o.reward_cash

    # 2. Compute SP, Purse, Overness & Alignment deltas
    ppv_mult = 1.8 if card.is_ppv else 1.0
    title_mult = 1.35 if card.title_id else 1.0
    base_sp = (2 if won else 1) + (2 if eff_stars >= 4.0 else (1 if eff_stars >= 3.0 else 0)) + (1 if card.is_ppv else 0)
    sp_earned = base_sp + obj_sp
    base_cash = int((1400 if won else 700) * ppv_mult * title_mult * (0.75 + 0.25 * eff_stars))
    if "showstopper" in st.equipped_perks and eff_stars >= 4.0:
        base_cash = int(base_cash * 1.15)
    if st.manager_id == "HEENAN":
        base_cash = int(base_cash * 1.15)
    cash_earned = base_cash + obj_cash
    ov_delta = (4 if won else -1) + (3 if eff_stars >= 4.0 else (1 if eff_stars >= 3.0 else 0)) + (2 if card.is_ppv and won else 0)
    if st.manager_id == "ELIZABETH" and won:
        ov_delta += 2
    if st.fatigue >= 50.0 and won:
        ov_delta += 4  # Fighting hurt bonus!
    align_delta = 2 if (won and st.alignment >= 0) else (-2 if (won and st.alignment < 0) else 0)

    # 3. Update Career Stats & Records
    st.sp += sp_earned
    st.cash += cash_earned
    st.overness = max(0, min(100, st.overness + ov_delta))
    st.alignment = max(-100, min(100, st.alignment + align_delta))
    st.matches_played += 1
    st.finishers_hit_total += int(finishers_hit)
    st.stars_sum += eff_stars
    st.best_stars = max(st.best_stars, eff_stars)
    if won:
        st.wins += 1
        st.streak += 1
        st.best_streak = max(st.best_streak, st.streak)
    else:
        st.losses += 1
        st.streak = 0

    # Accumulate realistic wear & fatigue
    st.fatigue = min(100.0, st.fatigue + (14.0 if card.is_ppv or card.mode in ("cage", "hiac", "ladder", "tables", "nodq") else 8.0))
    wear_inc = max(4.0, player_damage_taken * 0.14)
    st.wear_head = min(100.0, st.wear_head + wear_inc * 0.8)
    st.wear_torso = min(100.0, st.wear_torso + wear_inc)
    st.wear_legs = min(100.0, st.wear_legs + wear_inc * 0.7)

    # 4. Titles, Royal Rumble, MITB & Rankings
    title_event = ""
    rank_change = ""
    opp_nm = _name_of(card.opponent_id)

    if card.mode == "rumble" and won:
        st.royal_rumble_winner_year = st.year
        title_event = "ROYAL RUMBLE WINNER!! WRESTLEMANIA MAIN EVENT LOCKED IN!"
        st.add_news(f"{st.player_name} WINS THE ROYAL RUMBLE AND PUNCHES THEIR TICKET TO WRESTLEMANIA!!")
        _promote_ranking(st, "world", 5)
    elif card.title_id == "mitb" and won:
        st.mitb_holder = True
        title_event = "MR. MONEY IN THE BANK!! CASH IN FOR A WORLD TITLE SHOT ANYTIME!"
        st.add_news(f"{st.player_name} UNHOOKS THE MONEY IN THE BANK BRIEFCASE AT {card.show_name}!!")
    elif card.title_id in ("world", "ic", "tag"):
        tid = card.title_id
        if card.is_cash_in:
            st.mitb_holder = False
        if won:
            if st.holds_title(tid):
                st.reign_defenses[tid] = int(st.reign_defenses.get(tid, 0)) + 1
                st.title_defenses_total += 1
                title_event = f"RETAINED {FED.TITLE_DEFS[tid]['short']} (DEFENSE #{st.reign_defenses[tid]})!"
            else:
                if tid == "tag":
                    st.champions["tag"] = [st.player_id, card.partner_id or st.tag_partner_id]
                else:
                    st.champions[tid] = st.player_id
                st.reign_defenses[tid] = 0
                title_event = f"NEW {FED.TITLE_DEFS[tid]['short']} CHAMPION!!"
                st.add_news(f"NEW CHAMPION!! {st.player_name} DEFEATS {opp_nm} FOR THE {FED.TITLE_DEFS[tid]['short']}!!")
        else:
            if st.holds_title(tid):
                if tid == "tag":
                    st.champions["tag"] = [card.opponent_id, card.opp_partner_id or "animal"]
                else:
                    st.champions[tid] = card.opponent_id
                st.reign_defenses[tid] = 0
                title_event = f"LOST {FED.TITLE_DEFS[tid]['short']} TO {opp_nm}!"
                st.add_news(f"HEARTBREAK! {st.player_name} DROPS THE {FED.TITLE_DEFS[tid]['short']} TO {opp_nm}!")

    if not title_event:
        div = "world" if (st.overness >= 45 or st.holds_title("ic") or st.rank_in("world") <= 10) else "ic"
        rc = _promote_ranking(st, div, 2 if (won and card.is_ppv) else (1 if won else -1))
        if div == "ic" and st.overness >= 40 and st.rank_in("world") > 10:
            rc2 = _promote_ranking(st, "world", 1)
            rc = rc2 or rc
        rank_change = rc

    # 5. Rivalry Progression & Post-Match 3D Angle
    post_angle = None
    post_actor = card.opponent_id
    if st.rivalry is not None and st.rivalry.rival_id == card.opponent_id:
        if card.is_ppv and st.rivalry.weeks_active >= 2:
            # Blowoff resolved cleanly!
            post_angle = "handshake" if (won and st.alignment >= 25) else "beatdown"
            st.add_news(f"RIVALRY BLOWOFF SETTLED AT {card.show_name}: {st.player_name} {'CONQUERS' if won else 'FALLS TO'} {opp_nm}!")
            st.rivalry = None
        else:
            st.rivalry.weeks_active += 1
            st.rivalry.heat = min(100, st.rivalry.heat + (14 if not won else 10))
            if st.rivalry.heat >= 55:
                post_angle = "beatdown" if not won else "run_in"
    elif not won or eff_stars >= 3.8:
        if st.rivalry is None and rng.random() < 0.45:
            st.rivalry = CareerRivalry(
                rival_id=card.opponent_id,
                heat=35,
                weeks_active=1,
                reason="HEATED REMATCH" if not won else "SHOWSTEALING CLASH",
                blowoff_month=st.month,
            )
            post_angle = "staredown"

    # 6. Check All 10 Hall of Fame Milestones!
    new_ms: list[str] = []
    def _unlock(mid: str) -> None:
        if mid not in st.milestones:
            st.milestones.append(mid)
            new_ms.append(mid)
            m_lbl = next((x["label"] for x in HOF_MILESTONES if x["id"] == mid), mid)
            st.add_news(f"HALL OF FAME MILESTONE UNLOCKED: {m_lbl}!!")

    if st.wins >= 1:
        _unlock("first_win")
    if st.best_streak >= 5:
        _unlock("five_win_streak")
    if eff_stars >= 4.5:
        _unlock("five_star_classic")
    if st.holds_title("ic"):
        _unlock("ic_champion")
    if st.holds_title("tag"):
        _unlock("tag_champion")
    if st.holds_title("world"):
        _unlock("world_champion")
    if st.royal_rumble_winner_year > 0:
        _unlock("royal_rumble_winner")
    if card.is_ppv and st.month == 3 and card.title_id in ("world", "ic", "tag") and won:
        _unlock("wrestlemania_main_event")
    if st.title_defenses_total >= 10:
        _unlock("ten_title_defenses")
    if st.ovr >= 90:
        _unlock("ovr_90_legend")

    # 7. Advance Calendar (Week 1->2->3->4 -> Next Month/Year) + Background World Sim + Next Dilemma!
    headline = f"{st.player_name} {'DEFEATS' if won else 'FALLS TO'} {opp_nm} ({eff_stars:.1f} STARS) AT {card.show_name}!"
    st.add_news(headline)
    import career_depth                          # WRC12.3: pay, injuries, storyline beats
    for line in career_depth.after_match(st, won, float(player_damage_taken), card.mode, card.is_ppv,
                                         card.opponent_id, rng):
        st.add_news(line)
    _sim_background_world(st, rng)

    st.total_weeks += 1
    if st.week < 4:
        st.week += 1
    else:
        st.week = 1
        if st.month < 12:
            st.month += 1
        else:
            st.month = 1
            st.year += 1
            st.add_news(f"WELCOME TO YEAR {st.year}! THE ROAD TO ROYAL RUMBLE BEGINS ANEW!")
    st.weekly_action_used = False
    st.weekly_action_id = ""
    generate_next_match(st)

    # WRC12.3: injuries heal, contracts run down (talks are a dilemma), storylines start
    wk_news, contract_talks = career_depth.weekly(st, rng)
    for line in wk_news:
        st.add_news(line)
    # Trigger an interactive backstage dilemma every ~3rd week on TV!
    if contract_talks is not None:
        st.pending_dilemma = contract_talks
    elif not st.is_ppv and st.total_weeks % 3 == 0:
        tpl = rng.choice(CAREER_DILEMMAS)
        opp_n = _name_of(st.next_match.opponent_id)
        part_n = _name_of(st.tag_partner_id)
        fmt = {"me": st.player_name, "opp": opp_n, "partner": part_n}
        dil = dict(tpl)
        dil["title"] = str(tpl["title"]).format(**fmt)
        dil["body"] = str(tpl["body"]).format(**fmt)
        dil["choices"] = [{**c, "label": str(c["label"]).format(**fmt)} for c in tpl["choices"]]
        st.pending_dilemma = dil
    else:
        st.pending_dilemma = None

    return CareerRecap(
        won=bool(won),
        opponent_id=card.opponent_id,
        opponent_name=opp_nm,
        show_name=card.show_name,
        mode=card.mode,
        method=method,
        stars=round(eff_stars, 2),
        sp_earned=sp_earned,
        cash_earned=cash_earned,
        overness_delta=ov_delta,
        align_delta=align_delta,
        objectives=list(card.objectives),
        title_event=title_event,
        rank_change=rank_change,
        new_milestones=new_ms,
        post_angle=post_angle,
        post_angle_actor=post_actor,
        headline=headline,
        simmed=simmed,
    )


def quick_sim_tv_match(st: CareerState) -> tuple[bool, CareerRecap | str]:
    """Quick-Sim the current non-PPV Monday Night TV match using OVR, Fatigue, Perks & Momentum."""
    if st.next_match is None:
        generate_next_match(st)
    if st.is_ppv:
        return False, "PPV MAIN EVENTS MUST BE PLAYED LIVE IN THE RING!"
    card = st.next_match
    rng = random.Random(st.seed + st.total_weeks * 211 + st.matches_played * 7)
    opp_ovr = 82
    try:
        import ratings as RT
        opp_ovr = int(RT.overall(card.opponent_id))
    except Exception:
        pass
    my_score = st.ovr + (6.0 if st.manager_id != "NONE" else 0.0) + (4.0 * len(st.equipped_perks)) - (st.fatigue * 0.18) + (card.opp_start_dmg * 0.4)
    win_prob = max(0.18, min(0.90, 0.52 + (my_score - opp_ovr) * 0.022))
    won = rng.random() < win_prob
    stars = round(max(2.2, min(4.8, 2.7 + (st.ovr - 65) * 0.03 + rng.uniform(-0.35, 0.85))), 2)
    fin_hits = 1 if (won and rng.random() < 0.78) else 0
    recap = record_career_match_result(
        st,
        won=won,
        stars=stars,
        method="SUBMISSION" if (won and st.finisher_type == "submission") else "PINFALL",
        finishers_hit=fin_hits,
        player_damage_taken=rng.uniform(28.0, 72.0),
        momentum_fills=2 if stars >= 3.6 else 1,
        simmed=True,
    )
    return True, recap


def challenge_for_title(st: CareerState, title_id: str) -> tuple[bool, str]:
    """Book an immediate Championship Challenge when ranked #1-#3 (or Tag challenge)."""
    if title_id not in ("world", "ic", "tag"):
        return False, "Invalid title"
    if st.holds_title(title_id):
        generate_next_match(st, force_title_id=title_id)
        return True, f"OPEN CHALLENGE BOOKED — DEFENDING {FED.TITLE_DEFS[title_id]['short']}!"
    rk = st.rank_in(title_id)
    if title_id != "tag" and rk > 3:
        return False, f"MUST BE RANKED #1-#3 IN {title_id.upper()} (CURRENTLY #{rk})"
    generate_next_match(st, force_title_id=title_id)
    return True, f"TITLE SHOT BOOKED: {FED.TITLE_DEFS[title_id]['short']}!!"


def trigger_mitb_cash_in(st: CareerState) -> tuple[bool, str]:
    """Cash in the Money in the Bank Briefcase for an immediate World Heavyweight Title shot!"""
    if not st.mitb_holder:
        return False, "YOU DO NOT HOLD THE MONEY IN THE BANK BRIEFCASE!"
    if st.holds_title("world"):
        return False, "YOU ARE ALREADY THE WORLD HEAVYWEIGHT CHAMPION!"
    generate_next_match(st, force_title_id="world", is_cash_in=True)
    st.add_news(f"CASH-IN ALERT!! {st.player_name} IS CASHING IN MONEY IN THE BANK FOR THE WORLD TITLE!!")
    return True, "MONEY IN THE BANK CASH-IN LOCKED IN! ENTER THE RING!"


def induct_into_hall_of_fame(st: CareerState, root_dir: Path | None = None) -> tuple[bool, str]:
    """Induct a qualified Career Superstar into the permanent Hall of Fame (`hall_of_fame_3d.json`)."""
    if not st.can_induct_hof():
        return False, f"UNLOCK {HOF_REQUIRED_COUNT} MILESTONES TO QUALIFY ({len(st.milestones)}/{HOF_REQUIRED_COUNT})"
    st.hof_inducted = True
    st.add_news(f"IMMORTALIZED!! {st.player_name} IS INDUCTED INTO THE EMPIRE HALL OF FAME!!")
    path = hof_save_path(root_dir)
    entries: list[dict[str, Any]] = []
    try:
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                entries = raw
    except Exception:
        entries = []
    plaque = {
        "player_id": st.player_id,
        "player_name": st.player_name,
        "nickname": st.nickname,
        "ovr": st.ovr,
        "years": st.year,
        "record": f"{st.wins}-{st.losses}",
        "best_stars": round(st.best_stars, 2),
        "titles_held": st.titles_held(),
        "title_defenses": st.title_defenses_total,
        "milestones": len(st.milestones),
        "finisher": st.finisher,
    }
    entries = [e for e in entries if e.get("player_id") != st.player_id]
    entries.insert(0, plaque)
    try:
        path.write_text(json.dumps(entries[:24], indent=2), encoding="utf-8")
    except Exception:
        pass
    return True, f"WELCOME TO THE HALL OF FAME, {st.player_name}!!"


def load_hall_of_fame(root_dir: Path | None = None) -> list[dict[str, Any]]:
    path = hof_save_path(root_dir)
    try:
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, list):
                return raw
    except Exception:
        pass
    return []


# ---------------------------------------------------------------------------
# Persistent 3-Slot Career Store
# ---------------------------------------------------------------------------

class CareerStore:
    """Manages 3 persistent Career Mode save slots with clean JSON persistence."""

    def __init__(self, root_dir: Path | None = None) -> None:
        self.root_dir: Path | None = root_dir
        self.active_slot: int = 1
        self.state: Optional[CareerState] = None
        self.load_first_available()

    def slot_summary(self, slot: int) -> Optional[dict[str, Any]]:
        p = career_slot_path(slot, self.root_dir)
        if not p.exists():
            return None
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return None
            st = CareerState.from_dict(raw)
            return {
                "slot": slot,
                "player_id": st.player_id,
                "base_legend": st.base_legend,
                "player_name": st.player_name,
                "ovr": st.ovr,
                "year": st.year,
                "month": st.month,
                "week": st.week,
                "record": f"{st.wins}-{st.losses}",
                "titles": st.titles_held(),
                "is_caw": st.is_caw,
                "hof": st.hof_inducted,
            }
        except Exception:
            return None

    def load_slot(self, slot: int) -> Optional[CareerState]:
        p = career_slot_path(slot, self.root_dir)
        if not p.exists():
            return None
        try:
            raw = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                st = CareerState.from_dict(raw)
                st.slot = slot
                ensure_career_superstar_registered(st)
                if st.next_match is None:
                    generate_next_match(st)
                self.active_slot = slot
                self.state = st
                return st
        except Exception:
            pass
        return None

    def load_first_available(self) -> Optional[CareerState]:
        for s in range(1, MAX_CAREER_SLOTS + 1):
            st = self.load_slot(s)
            if st is not None:
                return st
        return None

    def save(self, st: Optional[CareerState] = None) -> bool:
        target = st or self.state
        if target is None:
            return False
        self.state = target
        self.active_slot = target.slot
        p = career_slot_path(target.slot, self.root_dir)
        try:
            p.write_text(json.dumps(target.to_dict(), indent=2), encoding="utf-8")
            return True
        except Exception:
            return False

    def delete_slot(self, slot: int) -> None:
        p = career_slot_path(slot, self.root_dir)
        try:
            if p.exists():
                p.unlink()
        except Exception:
            pass
        if self.state is not None and self.state.slot == slot:
            self.state = None
