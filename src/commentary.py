"""RC5: Dynamic 2-Man Play-by-Play Commentary Ticker Engine.

Classic Golden-Era broadcast duo ("GORILLA" Play-by-Play & "THE BRAIN" Heel Color)
reacting live to finishers, near-falls, reversals, comeback surges, weapon crashes,
steel steps, cage dives, ladder spots, hot tags, and match victories with priority
deduplication and sleek broadcast lower-third rendering.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import Any

import pygame

WINDOW_W, WINDOW_H = 1280, 720


@dataclass
class CommentaryLine:
    speaker: str       # "GORILLA" or "BRAIN"
    text: str
    priority: int
    duration: float
    parts: list = field(default_factory=list)   # WRC9.1: [("t", text) | ("s", slot)] for the voice


EVENT_LINES: dict[str, list[tuple[str, str, str]]] = {
    "match_start": [
        ("GORILLA", "THE BELL HAS RUNG! WE ARE UNDERWAY HERE AT {arena}!", "BRAIN: Don't blink, Monsoon — this one's gonna get ugly fast!"),
        ("GORILLA", "HAPPENING LIVE AT {arena}! {a} AND {b} LOCK EYES!", "BRAIN: My money's on whoever bends the rules first!"),
    ],
    "finisher": [
        ("GORILLA", "OH MY GOODNESS!! {a} CONNECTS WITH {move}!!", "BRAIN: STOP THE MATCH! SOMEBODY CALL AN AMBULANCE!"),
        ("GORILLA", "WILL YOU STOP?! {a} JUST PLANTED {b} WITH {move}!!", "BRAIN: THAT'S ALL SHE WROTE — HOOK THE LEG!"),
    ],
    "critical_finisher": [
        ("GORILLA", "GOOD NIGHT IRENE!! CRITICAL {move} BY {a}!!", "BRAIN: HE JUST DROVE HIM STRAIGHT THROUGH THE CANVAS!!"),
        ("GORILLA", "THE IMPACT SHOOK THE WHOLE BUILDING!! {move}!!", "BRAIN: THAT ONE FELT LIKE A FREIGHT TRAIN!"),
    ],
    "table_break": [
        ("GORILLA", "THROUGH THE ANNOUNCE TABLE!! RIGHT IN OUR LAPS!!", "BRAIN: HEY! WATCH THE MONITORS!! MY SUIT IS RUINED!!"),
        ("GORILLA", "GOOD LORD!! {a} PUT {b} STRAIGHT THROUGH THE BROADCAST DESK!!", "BRAIN: WILL SOMEBODY GET SECURITY OUT HERE?!"),
    ],
    "steel_steps": [
        ("GORILLA", "CRASH INTO THE SOLID STEEL RING STEPS!!", "BRAIN: THOSE STEPS WEIGH 200 POUNDS! THAT'S GOTTA HURT!"),
    ],
    "weapon_hit": [
        ("GORILLA", "OH!! A VICIOUS {move} SHOT BY {a}!!", "BRAIN: LEGAL OR NOT, THAT'S EFFECTIVE STRATEGY!"),
        ("GORILLA", "WHAT A CRACK!! {a} UNLOADS WITH THE {move}!!", "BRAIN: THE REFEREE DIDN'T SEE A THING — PLAY ON!"),
    ],
    "near_fall_29": [
        ("GORILLA", "ONE! TWO! HE GOT HIM — NO!! {b} GOT A SHOULDER UP AT 2.9!!", "BRAIN: THAT WAS THREE!! THE REF'S COUNTING IN SLOW MOTION!"),
        ("GORILLA", "WHAT HEART!! {b} REFUSES TO STAY DOWN!!", "BRAIN: UNBELIEVABLE — HOW MUCH PUNISHMENT CAN HE TAKE?!"),
    ],
    "comeback": [
        ("GORILLA", "WAIT A SECOND!! {a} IS SHAKING IT OFF — {move}!!", "BRAIN: OH NO, NOT THIS AGAIN! STOP HIM BEFORE HE GETS ROLLING!"),
    ],
    "reversal": [
        ("GORILLA", "WHAT A COUNTER BY {a}!! TEXTBOOK WRESTLING!", "BRAIN: PURE LUCK — HE BARELY ESCAPED THAT ONE!"),
    ],
    "too_heavy": [
        ("GORILLA", "{b} IS JUST TOO HEAVY!! {a}'S BACK GAVE OUT!", "BRAIN: WHAT WAS HE THINKING TRYING TO HOIST THAT GIANT?!"),
    ],
    "rope_break": [
        ("GORILLA", "FOOT ON THE BOTTOM ROPE!! SMART RING AWARENESS BY {b}!", "BRAIN: BREAK THE HOLD, REF — THAT'S BY THE BOOK!"),
    ],
    "top_dive": [
        ("GORILLA", "HIGH-RISK MANEUVER FROM THE TOP ROPE BY {a}!!", "BRAIN: IF HE MISSES THAT, IT'S LIKE JUMPING OFF A ROOF!"),
    ],
    "cage_dive": [
        ("GORILLA", "ARE YOU KIDDING ME?! {a} LEAPS OFF THE TOP OF THE 18-FT STEEL CAGE!!", "BRAIN: HE'S LOST HIS MIND!! THIS IS HUMAN DEMOLITION!"),
    ],
    "hot_tag": [
        ("GORILLA", "HOT TAG MADE!! {a} EXPLODES INTO THE RING LIKE A HOUSE AFIRE!!", "BRAIN: GET OUT OF THE WAY! FRESH MAN COMING THROUGH!"),
    ],
    "dirty_pin": [
        ("GORILLA", "WILL YOU STOP?! {a} HAS {move} FOR EXTRA LEVERAGE!!", "BRAIN: PURE RING AWARENESS, MONSOON! NOTHING ILLEGAL ABOUT GRAVITY!"),
        ("GORILLA", "OH COME ON, REF! {a} IS CHEATING WITH {move}!!", "BRAIN: THAT'S VETERAN INSTINCT! COUNT FASTER, REFEREE!"),
    ],
    "dirty_pin_caught": [
        ("GORILLA", "CAUGHT RED-HANDED!! THE REFEREE SPOTTED {a}'S CHEATING!!", "BRAIN: THAT REF IS BLIND! {a} WAS JUST KEEPING HIS BALANCE!"),
    ],
    "grapple_foul": [
        ("GORILLA", "A BLATANT {move} BY {a}!! COME ON, REFEREE!!", "BRAIN: HIS HAND SLIPPED, MONSOON! STOP ACCUSING AN INNOCENT MAN!"),
    ],
    "heel_bailout": [
        ("GORILLA", "{a} BAILS OUT TO THE FLOOR TO STALL FOR TIME!!", "BRAIN: THAT'S CALLED RING GENERALSHIP, MONSOON! TAKE A BREATHER!"),
    ],
    "limb_work": [
        ("GORILLA", "{a} IS METHODICALLY TARGETING THE {move} OF {b}!!", "BRAIN: TEXTBOOK STRATEGY! SOFTEN IT UP FOR THE FINISH!"),
    ],
    "signature_taunt": [
        ("GORILLA", "{a} FIRES UP THE CROWD HERE AT {arena}!!", "BRAIN: QUIT SHOWBOATING AND FINISH THE MATCH!"),
    ],
    "victory": [
        ("GORILLA", "IT'S OVER!! {a} TAKES THE VICTORY HERE AT {arena}!!", "BRAIN: WHAT A BATTLE — THE CROWD GOT THEIR MONEY'S WORTH TONIGHT!"),
    ],
    "fed_blood_feud": [
        ("GORILLA", "THE HATRED IS PALPABLE!! {a} AND {b} COLLIDE IN THIS BITTER RIVALRY!!", "BRAIN: FORGET WRESTLING — THESE TWO WANT TO TEAR EACH OTHER APART!"),
        ("GORILLA", "MONTHS OF BAD BLOOD BOIL OVER RIGHT NOW AT {arena}!!", "BRAIN: STAY OUT OF THEIR WAY, REF — THIS ONE'S PERSONAL!"),
    ],
    "fed_title_defense": [
        ("GORILLA", "CHAMPIONSHIP GOLD IS ON THE LINE!! {move} RIGHT HERE AT {arena}!!", "BRAIN: HEAVY IS THE HEAD THAT WEARS THE CROWN, MONSOON!"),
    ],
    "fed_hot_streak": [
        ("GORILLA", "{a} ENTERS RIDING AN UNSTOPPABLE WINNING STREAK!!", "BRAIN: MOMENTUM LIKE THAT MAKES {a} DANGEROUS FROM THE OPENING BELL!"),
    ],
    "fed_post_beatdown": [
        ("GORILLA", "OH COME ON!! A VICIOUS POST-MATCH BEATDOWN AFTER THE BELL!!", "BRAIN: SEND A MESSAGE THEY'LL NEVER FORGET! I LOVE IT!"),
    ],
    "fed_post_run_in": [
        ("GORILLA", "WAIT A SECOND!! RIVAL RUN-IN AFTER THE BELL — CHAOS IN THE RING!!", "BRAIN: SECURITY! SOMEBODY GET OUT HERE BEFORE THEY WRECK THE ARENA!"),
    ],
    "fed_post_handshake": [
        ("GORILLA", "WHAT SPORTSMANSHIP! A HANDSHAKE OF MUTUAL RESPECT AFTER A WAR!!", "BRAIN: BAH! SHAKE HANDS ON YOUR OWN TIME — HIT HIM WITH A CLOTHESLINE!"),
    ],
}

# Sprint 2: Alignment-aware Bobby "The Brain" Heenan color commentary (backs heels, roasts faces!)
BRAIN_HEEL_FOLLOWUPS: dict[str, list[str]] = {
    "finisher": [
        "THAT'S MY KIND OF WRESTLER! {a} JUST TAUGHT {b} A LESSON!",
        "BEAUTIFUL! {a} IS A TACTICAL GENIUS — RING THE BELL!",
    ],
    "weapon_hit": [
        "LEGAL OR NOT, {a} KNOWS HOW TO WIN! I LOVE IT!",
        "THE REFEREE DIDN'T SEE A THING — BRILLIANT WORK BY {a}!",
    ],
    "signature_taunt": [
        "LISTEN TO THESE JEALOUS HUMANOIDS BOOING GREATNESS!",
        "{a} HAS EVERY RIGHT TO BRAG — LOOK AT THAT SPECIMEN!",
    ],
    "victory": [
        "FINALLY, SOME CLASS IN THIS ARENA! {a} PROVED EVERYBODY WRONG!",
        "WHAT A MASTERPIECE BY {a}! I TOLD YOU SO, MONSOON!",
    ],
}

BRAIN_FACE_FOLLOWUPS: dict[str, list[str]] = {
    "finisher": [
        "OH, WILL SOMEBODY STOP THIS HUMANOID?! {b} WAS ROBBED!",
        "PURE LUCK BY {a} — {b} SLIPPED ON THE CANVAS!",
    ],
    "comeback": [
        "OH NO, NOT THIS AGAIN! STOP {a} BEFORE THESE FANS GO CRAZY!",
        "GIVE ME A BREAK! SOMEBODY HIT {a} WITH A CHAIR ALREADY!",
    ],
    "signature_taunt": [
        "QUIT PANDERING TO THESE HAM-AND-EGGERS, {a}!",
        "WILL YOU LOOK AT THAT SHOW-OFF? MAKES ME SICK!",
    ],
    "victory": [
        "A COMPLETE FLUKE! {b} DESERVES AN IMMEDIATE REMATCH!",
        "OH, GET ME OUT OF HERE! THESE FANS DON'T KNOW REAL WRESTLING!",
    ],
}

# Sprint 2: Iconic Legend-Specific Finisher Play-by-Play Calls
LEGEND_FINISHER_LINES: dict[str, tuple[str, str]] = {
    "bret":     ("THE EXCELLENCE OF EXECUTION LOCKS IN THE SHARPSHOOTER!!", "BRAIN: NOBODY ESCAPES THAT HOLD — HE'S GOT THE LEGS WRAPPED TIGHT!"),
    "flair":    ("WOOOO!! THE NATURE BOY SPINS INTO THE FIGURE-FOUR!!", "BRAIN: THAT'S THE GREATEST WRESTLER ALIVE SHOWING PURE ARTISTRY!"),
    "hogan":      ("HULKAMANIA IS RUNNING WILD — ATOMIC LEG DROP!!", "BRAIN: OH NO, NOT THE LEG DROP! COVER YOUR EARS, MONSOON!"),
    "undertaker": ("THE LIGHTS DIM — TOMBSTONE PILEDRIVER!! REST IN PEACE!!", "BRAIN: NOBODY GETS UP FROM THAT, MONSOON! CALL THE UNDERTAKER A HEARSE!"),
    "austin":   ("STONE COLD STUNNER!! STONE COLD STUNNER!!", "BRAIN: HE NEARLY TOOK {b}'S JAW CLEAN OFF!"),
    "rock":     ("THE MOST ELECTRIFYING MOVE — ROCK BOTTOM!!", "BRAIN: HE DROVE {b} STRAIGHT THROUGH THE CANVAS!"),
    "hbk":      ("HE TUNED UP THE BAND — SWEET CHIN MUSIC RIGHT ON THE JAW!!", "BRAIN: LIGHTS OUT! {b} DOESN'T EVEN KNOW WHAT CITY HE'S IN!"),
    "macho":      ("OOOOH YEAH!! MACHO MAN FROM THE TOP WITH THE ELBOW DROP!!", "BRAIN: THAT'S LIKE GETTING HIT BY A GRAND PIANO!"),
    "warrior":    ("THE POWER OF THE ULTIMATE WARRIOR — GORILLA PRESS AND THE BIG SPLASH!!", "BRAIN: SOMEBODY GET A STRAITJACKET! HE JUST LAUNCHED {b} INTO ORBIT!"),
    "dibiase":  ("THE MILLION DOLLAR DREAM IS LOCKED IN TIGHT!!", "BRAIN: EVERYBODY'S GOT A PRICE — AND {b} IS GOING TO SLEEP!"),
    "perfect":  ("FISHERMAN SUPLEX BRIDGED — THE PERFECT-PLEX!!", "BRAIN: ABSOLUTELY FLAWLESS! YOU CAN'T TEACH PERFECTION, MONSOON!"),
    "yokozuna": ("600 POUNDS COMING DOWN — THE BANZAI DROP!!", "BRAIN: GOOD GRIEF! THAT RING IS GONNA COLLAPSE!"),
    "ddp":      ("BANG!! DIAMOND CUTTER OUTTA NOWHERE!!", "BRAIN: WHERE DID THAT COME FROM?! HE NEVER SAW IT COMING!"),
    "rude":     ("THE RAVISHING ONE HITS THE RUDE AWAKENING!!", "BRAIN: WHAT A NECKBREAKER! KEEP THE CAMERAS ON RICK RUDE!"),
    "booker":   ("CAN YOU DIG IT?! SCISSOR KICK CONNECTS!!", "BRAIN: FIVE-TIME CHAMP JUST DROVE {b}'S FACE INTO THE MAT!"),
    "andre":    ("THE EIGHTH WONDER OF THE WORLD — GIANT ELBOW DROP!!", "BRAIN: CALL A STRUCTURAL ENGINEER, MONSOON! THE RING JUST BUCKLED!"),
    "goldberg": ("SPEAR AND THE JACKHAMMER!! WHO'S NEXT?!", "BRAIN: NOBODY ON EARTH KICKS OUT OF THAT! PURE DESTRUCTION!"),
    "lesnar":   ("THE BEAST INCARNATE CONNECTS WITH THE F5!!", "BRAIN: {b} JUST TOOK A ONE-WAY FLIGHT TO SUPLEX CITY!"),
    "angle":    ("OLYMPIC GOLD MEDALIST LOCKS IN THE ANKLE LOCK!!", "BRAIN: HE'S GONNA SNAP THAT ANKLE CLEAN IN HALF! TAP OUT!"),
    "triple_h": ("DOUBLE UNDERHOOK — THE PEDIGREE!!", "BRAIN: GAME OVER, MONSOON! {b}'S FACE JUST MET THE CANVAS!"),
    "kane":     ("STRAIGHT FROM THE DEPTHS OF HELL — CHOKESLAM!!", "BRAIN: THE BIG RED MACHINE JUST BURIED {b} SIX FEET UNDER!"),
    "mankind":  ("THE MANDIBLE CLAW IS LOCKED IN!!", "BRAIN: GET THAT FILTHY HAND OUT OF {b}'S MOUTH, REF!"),
    "cmpunk":   ("UP ON THE SHOULDERS — GO TO SLEEP!!", "BRAIN: GOODNIGHT {b}! THE BEST IN THE WORLD JUST STRUCK!"),
    "razor":    ("THE BAD GUY HOISTS HIM HIGH — RAZOR'S EDGE!!", "BRAIN: SAY GOODNIGHT TO {b}, CHICO!"),
    "diesel":   ("BIG DADDY COOL WITH THE JACKKNIFE POWERBOMB!!", "BRAIN: SEVEN FEET OF POWER JUST DROPPED {b} THROUGH THE MAT!"),
    "hollywood_hogan": ("HOLLYWOOD LEG DROP FOR THE nWo!!", "BRAIN: NEW WORLD ORDER 4-LIFE, MONSOON! LOVE IT!"),
    "bulldog":    ("DAVEY BOY SMITH HOISTS HIM UP — RUNNING POWERSLAM!!", "BRAIN: WHAT INCREDIBLE POWER FROM THE BRITISH BULLDOG!"),
    "doink":      ("DOINK FROM THE TOP WITH THE WHOOPIE CUSHION!!", "BRAIN: HAHAHA! THE JOKE'S ON {b} TONIGHT!"),
    # Batches 3–12 Complete 36-Legend Signature Play-by-Play Calls
    "sting":      ("THE STINGER STRIKES — SCORPION DEATH DROP!!", "BRAIN: GOOD NIGHT {b}! HE DROVE THE BACK OF HIS HEAD THROUGH THE MAT!"),
    "vader":      ("IT'S VADER TIME!! 450 POUNDS OF MASTODON — VADER BOMB!!", "BRAIN: SOMEBODY CALL A MEDIC! THERE'S NOTHING LEFT OF {b}!"),
    "jake":       ("HE'S CALLING FOR IT — THE SNAKE DDT!!", "BRAIN: LIGHTS OUT, MONSOON! NOBODY ON EARTH SURVIVES JAKE'S DDT!"),
    "owen":       ("THE KING OF HARTS LOCKS IN THE SHARPSHOOTER!!", "BRAIN: EVEN BETTER THAN HIS BROTHER! TAP OUT, {b}!"),
    "bambam":     ("THE BEAST FROM THE EAST — GREETINGS FROM ASBURY PARK!!", "BRAIN: NEARLY 400 POUNDS DRIVING {b} STRAIGHT INTO THE CANVAS!"),
    "bundy":      ("458 POUNDS OF AVALANCHE SPLASH!! HE WANTS A FIVE-COUNT!!", "BRAIN: COUNT TO FIVE, REF! {b} IS FLATTENED LIKE A PANCAKE!"),
    "earthquake": ("THE RING IS SHAKING — EARTHQUAKE SPLASH!!", "BRAIN: 8.5 ON THE RICHTER SCALE! THAT RING JUST SANK TWO INCHES!"),
    "sid":        ("WHO'S THE MAN?! SYCHO POWERBOMB RIGHT THROUGH THE MAT!!", "BRAIN: PURE UNBRIDLED DESTRUCTION FROM SYCHO SID!"),
    "bossman":    ("HARD TIME FOR {b} — SPINNING BOSS MAN SLAM!!", "BRAIN: LAW AND ORDER JUST PLANTED {b} FLAT ON HIS BACK!"),
    "hawk":       ("WHAT A RUSH!! DOOMSDAY DEVICE OFF THE TOP ROPE!!", "BRAIN: HE NEARLY TOOK {b}'S HEAD CLEAN OFF HIS SHOULDERS!"),
    "animal":     ("LEGION OF DOOM POWER — MONSTER LOD POWERSLAM!!", "BRAIN: YOU CAN'T STOP A FREIGHT TRAIN LIKE ROAD WARRIOR ANIMAL!"),
    "ax":         ("HERE COMES THE AX — DEMOLITION DECAPITATION!!", "BRAIN: TOTAL DEMOLITION, MONSOON! RING THE BELL!"),
    "smash":      ("HERE COMES THE SMASHER — CRUSHING SMASH POWERSLAM!!", "BRAIN: HE JUST DROVE {b} CLEAN THROUGH THE FLOORBOARDS!"),
    "anvil":      ("THE ANVIL FLATTENER!! WHAT UNBELIEVABLE STRENGTH!!", "BRAIN: AHAHAHA! JIM NEIDHART JUST SQUASHED {b} FLAT!"),
    "irs":        ("PAY YOUR TAXES!! I.R.S. CONNECTS WITH THE WRITE-OFF!!", "BRAIN: DEDUCTIBLE PAIN, MONSOON! {b} JUST GOT AUDITED!"),
    "jannetty":   ("HIGH-FLYING ROCKER DROPPER RIGHT ON THE FACE!!", "BRAIN: MARTY JANNETTY PLANTED {b} FACE-FIRST IN A FLASH!"),
    "brutus":     ("STRUTTING AND CUTTING — THE SLEEPER HOLD IS LOCKED IN!!", "BRAIN: GOODNIGHT {b}! BETTER HIDE THE SHEARS, MONSOON!"),
    "duggan":     ("HOOOOO!! HACKSAW DROPS LOW — THREE-POINT STANCE CLOTHESLINE!!", "BRAIN: LIKE GETTING HIT BY AN 18-WHEELER, TOUGH GUY!"),
    "tito":       ("ARRIBA!! EL MATADOR SPINS INTO THE FIGURE-FOUR LEGLOCK!!", "BRAIN: TITO SANTANA HAS THAT LEG WRAPPED UP TIGHT!"),
    "honky":      ("THE GREATEST INTERCONTINENTAL CHAMPION — SHAKE RATTLE & ROLL!!", "BRAIN: THANK YOU VERY MUCH! {b} IS ALL SHOOK UP!"),
    "mountie":    ("THE MOUNTIE ALWAYS GETS HIS MAN — SHOCK STICK SLAM!!", "BRAIN: HIGH VOLTAGE FROM THE MOUNTIE! THAT ONE LIT UP THE ARENA!"),
    "tatanka":    ("THE WAR DANCE — EXPLOSIVE SAMOAN DROP BY TATANKA!!", "BRAIN: END OF THE TRAIL FOR {b}! WHAT A CRASH!"),
    "danroman":   ("THE ROMAN EMPIRE STRIKES — THUNDEROUS ROMAN POWERBOMB!!", "BRAIN: ABSOLUTE CHAMPIONSHIP DOMINANCE! HOOK THE LEG!"),
}


class CommentaryEngine:
    """Priority-aware 2-Man Play-by-Play & Color Commentary Ticker with non-spam cooldowns."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng: random.Random = rng if rng is not None else random.Random(1993)
        self.enabled: bool = True
        self.current: CommentaryLine | None = None
        self.followup: CommentaryLine | None = None
        self.timer: float = 0.0
        self.history: list[tuple[str, str]] = []
        self._event_cd: dict[str, float] = {}
        self._speaker_font: pygame.font.Font | None = None
        self._text_font: pygame.font.Font | None = None

    def reset(self) -> None:
        self.current = None
        self.followup = None
        self.timer = 0.0
        self.history.clear()
        self._event_cd.clear()

    def trigger(
        self,
        event_key: str,
        *,
        a: str = "",
        b: str = "",
        move: str = "",
        arena: str = "THE ARENA",
        priority: int = 50,
        cooldown: float = 2.6,
        crowd_fx=None,
        a_align: str = "",
        b_align: str = "",
        a_id: str = "",
        b_id: str = "",
    ) -> bool:
        """Emit a play-by-play call (plus alignment-aware heel color follow-up) if priority & cooldown allow."""
        if not self.enabled or event_key not in EVENT_LINES:
            return False
        if self._event_cd.get(event_key, 0.0) > 0.0:
            return False
        if self.current is not None and self.timer > 0.45 and priority < self.current.priority:
            return False

        fmt = {
            "a": (a or "THE CHALLENGER").upper(),
            "b": (b or "HIS OPPONENT").upper(),
            "move": (move or "SIGNATURE MOVE").upper(),
            "arena": (arena or "THE ARENA").upper(),
        }

        aid_lo = (a_id or "").lower()
        if event_key == "finisher" and aid_lo in LEGEND_FINISHER_LINES:
            spk = "GORILLA"
            tmpl, follow_raw = LEGEND_FINISHER_LINES[aid_lo]
        else:
            choices = EVENT_LINES[event_key]
            spk, tmpl, follow_raw = self.rng.choice(choices)

        # Sprint 2: Bobby "The Brain" Heenan favors Heels & roasts Faces!
        if a_align == "heel" and event_key in BRAIN_HEEL_FOLLOWUPS:
            follow_raw = "BRAIN: " + self.rng.choice(BRAIN_HEEL_FOLLOWUPS[event_key])
        elif a_align == "face" and event_key in BRAIN_FACE_FOLLOWUPS:
            follow_raw = "BRAIN: " + self.rng.choice(BRAIN_FACE_FOLLOWUPS[event_key])

        line_txt = tmpl.format(**fmt)
        from voice_bank import pieces as _pieces
        self.current = CommentaryLine(speaker=spk, text=line_txt, priority=int(priority), duration=2.85,
                                      parts=_pieces(tmpl, fmt))
        self.timer = self.current.duration
        self.history.append((spk, line_txt))
        if len(self.history) > 32:
            self.history.pop(0)

        if follow_raw and (priority >= 55 or event_key == "match_start"):
            f_spk, _, f_txt = follow_raw.partition(":")
            f_spk = f_spk.strip() or "BRAIN"
            f_tmpl = f_txt.strip()
            f_txt = f_tmpl.format(**fmt)
            self.followup = CommentaryLine(speaker=f_spk, text=f_txt, priority=max(20, priority - 15), duration=2.45,
                                           parts=_pieces(f_tmpl, fmt))
        else:
            self.followup = None

        self._event_cd[event_key] = float(cooldown)
        if crowd_fx is not None and hasattr(crowd_fx, "trigger_commentator"):
            crowd_fx.trigger_commentator("shock" if priority >= 80 else "point", 1.15)
        return True

    def update(self, dt: float) -> None:
        for k in list(self._event_cd.keys()):
            rem = self._event_cd[k] - dt
            if rem <= 0.0:
                self._event_cd.pop(k, None)
            else:
                self._event_cd[k] = rem
        if self.current is not None:
            self.timer -= dt
            if self.timer <= 0.0:
                if self.followup is not None:
                    self.current = self.followup
                    self.followup = None
                    self.timer = self.current.duration
                    self.history.append((self.current.speaker, self.current.text))
                    if len(self.history) > 32:
                        self.history.pop(0)
                else:
                    self.current = None
                    self.timer = 0.0

    def draw(self, surf: pygame.Surface, y_bottom: int = WINDOW_H - 30) -> None:
        """Render a crisp translucent lower-third PPV broadcast commentary ticker above hints."""
        if not self.enabled or self.current is None:
            return
        from ui_kit import THEME, draw_slant, font as _uifont, render_spaced
        if self._speaker_font is None:
            self._speaker_font = _uifont(11)
            self._text_font = _uifont(14)

        alpha = max(0, min(255, int(255 * min(1.0, self.timer / 0.30))))
        ck = (self.current.speaker, self.current.text, y_bottom)
        cached = getattr(self, "_pill_cache", None)
        if cached is not None and cached[0] == ck:
            cached[1].set_alpha(alpha)
            surf.blit(cached[1], cached[2])
            return
        is_gorilla = (self.current.speaker == "GORILLA")
        badge_bg = THEME["gold"] if is_gorilla else THEME["accent"]
        badge_fg = (14, 14, 18) if is_gorilla else (255, 255, 255)

        max_w = 900
        bar_h = 28
        skew = 10
        spk_s = render_spaced(self._speaker_font, self.current.speaker.upper(), badge_fg, 2)
        txt_s = self._text_font.render(self.current.text, True, (246, 246, 250))
        badge_w = spk_s.get_width() + 30
        max_tw = max_w - badge_w - 36
        if txt_s.get_width() > max_tw > 0:
            nh = max(8, int(round(txt_s.get_height() * (max_tw / float(txt_s.get_width())))))
            txt_s = pygame.transform.smoothscale(txt_s, (max_tw, nh))
        bar_w = min(max_w, badge_w + txt_s.get_width() + 36)
        bx = WINDOW_W // 2 - bar_w // 2
        by = y_bottom - bar_h

        pill = pygame.Surface((bar_w + 2, bar_h + 2), pygame.SRCALPHA)
        draw_slant(pill, pygame.Rect(0, 0, bar_w, bar_h), (8, 8, 12), skew, alpha=220)
        pygame.draw.rect(pill, (255, 255, 255, 40), (skew, 0, bar_w - skew, 1))
        draw_slant(pill, pygame.Rect(0, 0, badge_w, bar_h), badge_bg, skew)
        pill.blit(spk_s, ((badge_w - spk_s.get_width()) // 2, (bar_h - spk_s.get_height()) // 2))
        pill.blit(txt_s, (badge_w + 12, (bar_h - txt_s.get_height()) // 2))
        self._pill_cache = (ck, pill, (bx, by))
        pill.set_alpha(alpha)
        surf.blit(pill, (bx, by))

    def draw_3d(self, surf: pygame.Surface, y_bottom: int | None = None) -> bool:
        """Broadcast lower-third commentary ticker rendered in studio_ui style for the 3D overlay."""
        if not self.enabled or self.current is None or self.timer <= 0.0:
            return False
        from render3d import studio_ui as UI
        u = UI.scale(surf)
        W, H = surf.get_size()
        yb = int(y_bottom) if y_bottom is not None else (H - int(54 * u))
        alpha = max(0, min(255, int(255 * min(1.0, self.timer / 0.28))))
        spk = str(self.current.speaker or "GORILLA").upper()
        txt = str(self.current.text or "")
        is_gorilla = (spk == "GORILLA")
        badge_col = UI.GOLD if is_gorilla else UI.CRIMSON
        badge_fg = (12, 12, 16) if is_gorilla else UI.WHITE

        fs = max(11, int(13 * u))
        spk_fs = max(10, int(11 * u))
        max_txt_w = int(W * 0.64)
        while len(txt) > 16 and UI.text_w(txt, fs, "Bold") > max_txt_w:
            txt = txt[:-4].rstrip() + "..."
        badge_w = max(int(86 * u), UI.text_w(spk, spk_fs, "ExtraBold") + int(22 * u))
        bar_w = min(int(W * 0.78), badge_w + UI.text_w(txt, fs, "Bold") + int(34 * u))
        bar_h = max(24, int(30 * u))

        pill = pygame.Surface((bar_w, bar_h), pygame.SRCALPHA)
        pygame.draw.rect(pill, (12, 14, 22, 226), (0, 0, bar_w, bar_h), border_radius=int(6 * u))
        pygame.draw.rect(pill, (*badge_col, 255), (0, 0, badge_w, bar_h), border_radius=int(6 * u))
        pygame.draw.rect(pill, (*badge_col, 255), (0, 0, bar_w, bar_h), 1, border_radius=int(6 * u))
        UI.text(pill, badge_w // 2, bar_h // 2, spk, spk_fs, badge_fg, "ExtraBold", anchor="center", shadow=False)
        UI.text(pill, badge_w + int(12 * u), bar_h // 2, txt, fs, UI.WHITE, "Bold", anchor="midleft", shadow=False)
        pill.set_alpha(alpha)
        surf.blit(pill, (W // 2 - bar_w // 2, yb - bar_h))
        return True
