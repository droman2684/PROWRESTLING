"""Claude CLI Head Booker Bridge for Empire Sports Pro Wrestling Federation Mode.

Connects Federation Mode directly to the local `claude` CLI (`claude -p`) in a
non-blocking background thread so the player can book tonight's card, ignite or
escalate rivalries, book pre/post-match angles, turn wrestlers Face/Heel, create
custom Tag Teams, promote #1 Contenders, and pre-book future PPVs using natural
language prompts.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
from typing import Any, Callable, Optional

import federation3d as FED
import roster


PROMPT_PRESETS: tuple[tuple[str, str], ...] = (
    (
        "BOOK TONIGHT (ALL-OUT)",
        "Book all open matches on tonight's card with high-drama matchups, at least one championship defense or grudge match, and fitting pre/post-match angles.",
    ),
    (
        "IGNITE 2 BLOOD FEUDS",
        "Start 2 iconic new rivalries (one singles feud and one tag team feud) with high heat and book the hottest feud into tonight's Main Event with an ambush or beatdown.",
    ),
    (
        "TAG SHOWDOWN + NEW DUO",
        "Form an unexpected heel Tag Team from two singles stars with a great team name, then book a World Tag Team Championship match on tonight's card.",
    ),
    (
        "SHOCKING HEEL TURN",
        "Turn a top babyface HEEL, ignite a bitter Blood Feud with their biggest rival, and book them in tonight's Main Event with a post-match beatdown.",
    ),
    (
        "ROAD TO WRESTLEMANIA",
        "Pre-book two dream marquee matches for WrestleMania (Month 3), promote a fresh #1 World Title contender, and build tonight's show around the rivalry.",
    ),
    (
        "ATTITUDE CHAOS NIGHT",
        "Turn tonight's unplayed card into pure chaos: Tables Match, Falls Count Anywhere, and a Steel Cage Main Event with rival run-ins and high rivalry heat.",
    ),
)


def find_claude_cli() -> Optional[str]:
    """Locate the local `claude` CLI executable even when launched from a Desktop shortcut."""
    env_override = os.environ.get("EPW_CLAUDE_CLI", "").strip()
    if env_override and Path(env_override).exists():
        return env_override
    found = shutil.which("claude")
    if found:
        return found
    home = Path.home()
    candidates = [
        home / ".local" / "bin" / "claude.exe",
        home / ".local" / "bin" / "claude",
        home / ".claude" / "local" / "claude.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "claude" / "claude.exe",
        Path(os.environ.get("APPDATA", "")) / "npm" / "claude.cmd",
    ]
    for p in candidates:
        if p and p.is_file():
            return str(p)
    return None


def _resolve_legend_id(raw: Any, valid_pool: list[str]) -> Optional[str]:
    """Resolve an ID or natural name (e.g. 'Rick Rude', 'Hulk Hogan', 'Macho Man') to a valid 3D legend ID."""
    if not raw:
        return None
    s = str(raw).strip().lower()
    if s in valid_pool:
        return s
    # Exact or substring match against roster names & nicknames
    norm = re.sub(r"[^a-z0-9]+", " ", s).strip()
    aliases = {
        "hulk hogan": "hogan", "immortal": "hogan",
        "macho man": "macho", "randy savage": "macho", "savage": "macho",
        "bret hart": "bret", "hitman": "bret",
        "owen hart": "owen",
        "shawn michaels": "hbk", "heartbreak kid": "hbk",
        "marty jannetty": "jannetty",
        "undertaker": "undertaker", "the undertaker": "undertaker", "taker": "undertaker",
        "ultimate warrior": "warrior",
        "mr perfect": "perfect", "curt hennig": "perfect",
        "ted dibiase": "dibiase", "million dollar man": "dibiase",
        "rick rude": "rude", "ravishing rick rude": "rude",
        "the mountie": "mountie", "jacques rougeau": "mountie",
        "razor ramon": "razor", "razor": "razor", "dan roman": "danroman",
        "big boss man": "bossman", "boss man": "bossman",
        "road warrior hawk": "hawk", "road warrior animal": "animal",
        "demolition ax": "ax", "demolition smash": "smash", "smasher": "smash",
        "bam bam bigelow": "bambam", "bam bam": "bambam",
        "king kong bundy": "bundy",
        "brutus beefcake": "brutus", "the barber": "brutus",
        "hacksaw jim duggan": "duggan", "jim duggan": "duggan", "hacksaw": "duggan",
        "tito santana": "tito", "el matador": "tito",
        "honky tonk man": "honky", "honky tonk": "honky",
        "vader": "vader", "big van vader": "vader",
        "jim neidhart": "anvil", "the anvil": "anvil", "neidhart": "anvil",
        "irwin r schyster": "irs", "i r s": "irs", "mike rotunda": "irs",
        "ric flair": "flair", "nature boy": "flair", "sting": "sting",
        "jake roberts": "jake", "jake the snake": "jake",
        "british bulldog": "bulldog", "davey boy smith": "bulldog",
        "earthquake": "earthquake", "sid justice": "sid", "psycho sid": "sid",
        "diesel": "diesel", "kevin nash": "diesel", "tatanka": "tatanka",
    }
    if norm in aliases and aliases[norm] in valid_pool:
        return aliases[norm]
    for lid in valid_pool:
        ent = roster.ROSTER_BY_ID.get(lid, {})
        nm = re.sub(r"[^a-z0-9]+", " ", str(ent.get("name", "")).lower()).strip()
        if norm == nm or (len(norm) >= 4 and norm in nm):
            return lid
    return None


def build_booker_prompt(fed_state: FED.FederationState, user_prompt: str) -> str:
    """Build a compact, structured Head Booker prompt grounded in the exact live FederationState."""
    pool = list(roster.three_d_ids())
    roster_lines = []
    for lid in pool:
        ent = roster.ROSTER_BY_ID.get(lid, {})
        w, l = fed_state.record_for(lid)
        al = fed_state.alignment_for(lid)
        roster_lines.append(f"{lid}={ent.get('name', lid)} ({al}, {w}-{l})")

    card_lines = []
    for m in fed_state.card:
        status = "PLAYED-LOCKED" if m.played else "OPEN"
        parts = f"{m.p1}" + (f"&{m.p1_partner}" if m.mode == "tag" and m.p1_partner else "")
        parts += f" vs {m.p2}" + (f"&{m.p2_partner}" if m.mode == "tag" and m.p2_partner else "")
        card_lines.append(
            f"slot {m.slot_idx} ({m.label}, {status}): mode={m.mode}, {parts}, title={m.title_id}, pre={m.pre_angle}, post={m.post_angle}"
        )

    riv_lines = [
        f"{r.rivalry_id}: {r.kind} {r.side_a} vs {r.side_b}, heat={r.heat}, title={r.title_id}, ppv_m={r.target_ppv_month}"
        for r in fed_state.active_rivalries()
    ]
    team_lines = [
        f"{t.team_id}: {t.name} ({t.members[0]}+{t.members[1]}, {t.alignment}, {t.wins}-{t.losses})"
        for t in fed_state.active_teams()
    ]
    w_champ = fed_state.title_holder("world")
    ic_champ = fed_state.title_holder("ic")
    t_c1, t_c2 = fed_state.title_holders("tag")
    tag_belt = fed_state.titles.get("tag")
    tag_nm = tag_belt.holder_label() if tag_belt else f"{t_c1}&{t_c2}"

    return (
        "You are the Head Booker AI for Empire Sports Pro Wrestling (Golden/New Gen Era 3D Wrestling Federation).\n"
        "Translate the promoter's request into a valid JSON booking plan using ONLY the exact roster IDs below.\n\n"
        f"FEDERATION: {fed_state.fed_name} | SHOW: {fed_state.show_name()} | DATE: {fed_state.date_label()}\n"
        f"CHAMPIONS: world={w_champ} | ic={ic_champ} | tag={tag_nm} ({t_c1}+{t_c2})\n"
        f"VALID ROSTER IDS ({len(pool)}): " + ", ".join(roster_lines) + "\n"
        "CURRENT CARD (do NOT modify PLAYED-LOCKED slots):\n  " + "\n  ".join(card_lines) + "\n"
        "ACTIVE RIVALRIES: " + ("; ".join(riv_lines) if riv_lines else "none") + "\n"
        "ACTIVE TAG TEAMS: " + ("; ".join(team_lines) if team_lines else "none") + "\n"
        "VALID MODES: singles, nodq, tag, cage, hiac, ladder, lms, fca, tables, rumble\n"
        "VALID TITLES: null, world, ic, tag (tag ONLY for mode=tag; world/ic ONLY for singles/nodq/cage/hiac/ladder/lms/fca/tables; champion must be in the match)\n"
        "VALID PRE_ANGLES: none, staredown, callout, ambush\n"
        "VALID POST_ANGLES: none, handshake, beatdown, run_in\n"
        "PPV MONTHS: 1=Royal Rumble, 2=Elimination Chamber, 3=WrestleMania, 4=Spring Stampede, 5=King of the Ring, "
        "6=Great American Bash, 7=Bash at the Beach, 8=SummerSlam, 9=Fall Brawl WarGames, 10=Halloween Havoc, 11=Survivor Series, 12=Starrcade\n\n"
        f"PROMOTER REQUEST: {user_prompt.strip()}\n\n"
        "Return ONLY raw JSON (no markdown, no explanation outside JSON) matching this schema (omit or leave empty arrays for unused keys):\n"
        "{\n"
        '  "booker_note": "1-2 sentence energetic pro-wrestling booker summary of what you booked",\n'
        '  "card_slots": [{"slot_idx": 0, "mode": "singles", "p1": "id", "p2": "id", "p1_partner": null, "p2_partner": null, "title_id": null, "pre_angle": "none", "post_angle": "none"}],\n'
        '  "create_rivalries": [{"kind": "singles", "side_a": ["id"], "side_b": ["id"], "heat": 65, "title_id": null, "target_ppv_month": 3}],\n'
        '  "escalate_rivalries": [{"rivalry_id": "riv_1", "delta": 15, "beat": "Short storyline beat"}],\n'
        '  "end_rivalries": [{"rivalry_id": "riv_1", "reason": "Short reason"}],\n'
        '  "create_teams": [{"member_a": "id", "member_b": "id", "name": "TEAM NAME", "tagline": "TAGLINE", "alignment": "HEEL"}],\n'
        '  "turns": [{"id": "id", "alignment": "HEEL"}],\n'
        '  "set_contenders": [{"belt_id": "world", "target_id": "id_or_team_id"}],\n'
        '  "prebook_ppv": [{"month": 3, "mode": "cage", "p1": "id", "p2": "id", "p1_partner": null, "p2_partner": null, "title_id": "world", "label": "WRESTLEMANIA MAIN EVENT"}],\n'
        '  "headlines": ["Optional short wire headline"]\n'
        "}\n"
    )


def extract_json_object(raw_stdout: str) -> dict[str, Any]:
    """Extract the inner booking JSON object from `claude -p --output-format json` or raw text."""
    text = str(raw_stdout or "").strip()
    if not text:
        raise ValueError("Claude CLI returned empty output.")

    # Step 1: unwrap Claude CLI JSON envelope if present
    inner = text
    try:
        env = json.loads(text)
        if isinstance(env, dict):
            if env.get("is_error"):
                raise ValueError(str(env.get("result") or "Claude CLI reported an error."))
            if isinstance(env.get("structured_output"), dict):
                return env["structured_output"]
            if "result" in env and isinstance(env["result"], str):
                inner = env["result"].strip()
            elif any(k in env for k in ("card_slots", "create_rivalries", "booker_note", "turns", "create_teams", "prebook_ppv")):
                return env
    except json.JSONDecodeError:
        pass

    # Step 2: strip markdown code fences (```json ... ```)
    inner = re.sub(r"^```(?:json)?\s*", "", inner.strip(), flags=re.IGNORECASE)
    inner = re.sub(r"\s*```$", "", inner.strip())

    # Step 3: parse direct JSON or locate outermost {...}
    try:
        obj = json.loads(inner)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    start = inner.find("{")
    end = inner.rfind("}")
    if start != -1 and end > start:
        obj = json.loads(inner[start : end + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError("Could not parse JSON booking plan from Claude CLI output.")


def apply_booking_plan(fed_state: FED.FederationState, plan: dict[str, Any]) -> dict[str, Any]:
    """Validate and apply a Claude JSON booking plan onto `fed_state` safely."""
    pool = list(roster.three_d_ids())
    changes: list[str] = []

    # 1. Face / Heel Turns
    for tr in (plan.get("turns") or []):
        if not isinstance(tr, dict):
            continue
        lid = _resolve_legend_id(tr.get("id"), pool)
        tgt_al = str(tr.get("alignment", "")).upper()
        if lid and tgt_al in ("FACE", "HEEL") and fed_state.alignment_for(lid) != tgt_al:
            fed_state.toggle_alignment(lid)
            changes.append(f"TURNED {FED._legend_name(lid)} {tgt_al}")

    # 2. Create Custom Tag Teams
    created_teams_by_name: dict[str, str] = {}
    for tm in (plan.get("create_teams") or []):
        if not isinstance(tm, dict):
            continue
        ma = _resolve_legend_id(tm.get("member_a"), pool)
        mb = _resolve_legend_id(tm.get("member_b"), pool)
        if ma and mb and ma != mb:
            obj = fed_state.create_team(
                ma, mb,
                name=str(tm.get("name") or ""),
                tagline=str(tm.get("tagline") or ""),
                alignment=str(tm.get("alignment") or "FACE"),
            )
            if obj is not None:
                created_teams_by_name[obj.name.upper()] = obj.team_id
                changes.append(f"FORMED TEAM: {obj.name}")

    # 3. End / Escalate / Create Rivalries
    for er in (plan.get("end_rivalries") or []):
        if not isinstance(er, dict):
            continue
        rid = str(er.get("rivalry_id") or "")
        if rid and fed_state.end_rivalry(rid, str(er.get("reason") or "BOOKER CONCLUDED FEUD").upper()):
            changes.append(f"ENDED RIVALRY {rid}")

    for esc in (plan.get("escalate_rivalries") or []):
        if not isinstance(esc, dict):
            continue
        rid = str(esc.get("rivalry_id") or "")
        delta = int(esc.get("delta", 12))
        beat = str(esc.get("beat") or "STORYLINE ESCALATION").upper()[:64]
        r_obj = fed_state.escalate_rivalry(rid, delta, beat)
        if r_obj is not None:
            changes.append(f"ESCALATED {r_obj.label()} -> HEAT {r_obj.heat}")

    for cr in (plan.get("create_rivalries") or []):
        if not isinstance(cr, dict):
            continue
        sa = [x for x in (_resolve_legend_id(v, pool) for v in (cr.get("side_a") or [])) if x]
        sb = [x for x in (_resolve_legend_id(v, pool) for v in (cr.get("side_b") or [])) if x]
        if sa and sb and not (set(sa) & set(sb)):
            kind = "tag" if (str(cr.get("kind", "")).lower() == "tag" or len(sa) >= 2 or len(sb) >= 2) else "singles"
            tid = cr.get("title_id")
            if tid not in FED.TITLE_DEFS:
                tid = None
            if kind == "tag" and tid in ("world", "ic"):
                tid = None
            if kind == "singles" and tid == "tag":
                tid = None
            r_obj = fed_state.create_rivalry(
                sa[:2] if kind == "tag" else sa[:1],
                sb[:2] if kind == "tag" else sb[:1],
                kind=kind,
                heat=int(cr.get("heat", 55)),
                title_id=tid,
                target_ppv_month=int(cr.get("target_ppv_month", ((fed_state.month) % 12) + 1)),
            )
            if r_obj is not None:
                changes.append(f"NEW FEUD: {r_obj.label()} (HEAT {r_obj.heat})")

    # 4. #1 Contender Promotions
    for sc in (plan.get("set_contenders") or []):
        if not isinstance(sc, dict):
            continue
        bid = str(sc.get("belt_id") or "").lower()
        tgt = str(sc.get("target_id") or "")
        if bid in ("world", "ic"):
            lid = _resolve_legend_id(tgt, pool)
            if lid and fed_state.set_number_one_contender(bid, lid):
                changes.append(f"#1 {bid.upper()} CONTENDER: {FED._legend_name(lid)}")
        elif bid == "tag":
            tid = tgt
            if fed_state.get_team(tid) is None:
                tid = created_teams_by_name.get(tgt.upper(), "")
                if not tid:
                    for t in fed_state.active_teams():
                        if t.name.upper() == tgt.upper():
                            tid = t.team_id
                            break
            if tid and fed_state.set_number_one_contender("tag", tid):
                tm_obj = fed_state.get_team(tid)
                changes.append(f"#1 TAG CONTENDERS: {tm_obj.name if tm_obj else tid}")

    # 6. AAA-6 Claude Booker 2.0: In-Ring Promo Scripts, Custom Commentary & MITB Cash-In!
    for pr in (plan.get("promo_scripts") or []):
        if isinstance(pr, dict) and pr.get("line"):
            spk = _resolve_legend_id(pr.get("speaker"), pool) or str(pr.get("speaker") or "hogan")
            tgt = _resolve_legend_id(pr.get("target"), pool) or ""
            fed_state.pending_promos.append({
                "speaker": spk,
                "target": tgt,
                "line": str(pr.get("line", ""))[:120],
                "kind": str(pr.get("kind", "promo")),
            })
            changes.append(f"SCRIPTED PROMO: {FED._legend_name(spk)}")
    for cl in (plan.get("custom_commentary") or []):
        if isinstance(cl, str) and cl.strip():
            fed_state.custom_commentary.append(cl.strip()[:120])
            changes.append("ADDED CUSTOM COMMENTARY")
    if plan.get("mitb_holder"):
        mh = _resolve_legend_id(plan.get("mitb_holder"), pool)
        if mh:
            fed_state.mitb_holder = mh
            changes.append(f"MITB BRIEFCASE: {FED._legend_name(mh)}")

    # 5. Tonight's Card Slots (respecting already-played slots!)
    n_slots = len(fed_state.card)
    for sl in (plan.get("card_slots") or []):
        if not isinstance(sl, dict):
            continue
        try:
            idx = int(sl.get("slot_idx", -1))
        except (TypeError, ValueError):
            continue
        if not (0 <= idx < n_slots) or fed_state.card[idx].played:
            continue
        mode = str(sl.get("mode", fed_state.card[idx].mode)).lower()
        if mode in FED.BOOKABLE_MODES:
            fed_state.set_match_mode(idx, mode)
        p1 = _resolve_legend_id(sl.get("p1"), pool)
        p2 = _resolve_legend_id(sl.get("p2"), pool)
        if p1:
            fed_state.set_wrestler(idx, "p1", p1)
        if p2 and mode != "rumble":
            fed_state.set_wrestler(idx, "p2", p2)
        if fed_state.card[idx].mode == "tag":
            p1p = _resolve_legend_id(sl.get("p1_partner"), pool)
            p2p = _resolve_legend_id(sl.get("p2_partner"), pool)
            if p1p:
                fed_state.set_wrestler(idx, "p1_partner", p1p)
            if p2p:
                fed_state.set_wrestler(idx, "p2_partner", p2p)
        if "title_id" in sl:
            raw_t = sl.get("title_id")
            fed_state.set_match_title(idx, str(raw_t).lower() if raw_t else None)
        pre_a = str(sl.get("pre_angle", "none")).lower()
        post_a = str(sl.get("post_angle", "none")).lower()
        fed_state.set_match_angles(
            idx,
            pre_angle=pre_a if pre_a in FED.PRE_ANGLES else None,
            post_angle=post_a if post_a in FED.POST_ANGLES else None,
        )
        bm = fed_state.card[idx]
        t_suffix = f" [{bm.title_id.upper()} TITLE]" if bm.title_id else ""
        changes.append(f"SLOT {idx + 1}: {FED.MODE_LABELS.get(bm.mode, bm.mode.upper())} — {FED._legend_name(bm.p1)} VS {FED._legend_name(bm.p2)}{t_suffix}")

    # 6. Pre-Book Upcoming PPVs
    for pb in (plan.get("prebook_ppv") or []):
        if not isinstance(pb, dict):
            continue
        try:
            m_no = max(1, min(12, int(pb.get("month", 3))))
        except (TypeError, ValueError):
            continue
        mode = str(pb.get("mode", "singles")).lower()
        if mode not in FED.BOOKABLE_MODES:
            mode = "singles"
        p1 = _resolve_legend_id(pb.get("p1"), pool)
        p2 = _resolve_legend_id(pb.get("p2"), pool)
        p1p = _resolve_legend_id(pb.get("p1_partner"), pool) if mode == "tag" else None
        p2p = _resolve_legend_id(pb.get("p2_partner"), pool) if mode == "tag" else None
        tid = str(pb.get("title_id")).lower() if pb.get("title_id") else None
        if tid not in FED.TITLE_DEFS:
            tid = None
        if p1 and p2 and p1 != p2:
            if fed_state.prebook_ppv_match(
                m_no, mode, p1, p2,
                p1_partner=p1p, p2_partner=p2p, title_id=tid,
                label=str(pb.get("label") or "CLAUDE PRE-BOOKED"),
            ):
                ppv_nm = FED.PPV_CALENDAR[(m_no - 1) % 12]["name"]
                changes.append(f"PRE-BOOKED {ppv_nm}: {FED._legend_name(p1)} VS {FED._legend_name(p2)}")

    # 7. Custom Wire Headlines
    for hl in (plan.get("headlines") or [])[:3]:
        s_hl = str(hl or "").strip().upper()
        if s_hl:
            fed_state._push_news(f"CLAUDE WIRE: {s_hl[:72]}")

    fed_state._link_card_rivalries()
    note = str(plan.get("booker_note") or "BOOKING PLAN APPLIED TO FEDERATION!").strip()
    return {"booker_note": note, "changes": changes}


def run_claude_cli(
    prompt: str,
    *,
    cli_path: Optional[str] = None,
    timeout_s: float = 45.0,
) -> dict[str, Any]:
    """Execute `claude -p` cleanly with zero tools & return the parsed JSON booking plan."""
    exe = cli_path or find_claude_cli()
    if not exe:
        raise FileNotFoundError("Claude CLI (`claude.exe`) not found on PATH or ~/.local/bin.")

    cmd = [
        exe,
        "-p",
        "--tools", "",
        "--no-session-persistence",
        "--disable-slash-commands",
        "--no-chrome",
        "--effort", "low",
        "--output-format", "json",
    ]
    kwargs: dict[str, Any] = {
        "input": prompt,
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": float(timeout_s),
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)

    proc = subprocess.run(cmd, **kwargs)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise RuntimeError(f"Claude CLI failed: {err[:240]}")
    return extract_json_object(proc.stdout)


class ClaudeBookerSession:
    """Non-blocking background worker for in-game Claude CLI booking inside the 3D render loop."""

    def __init__(self, runner: Optional[Callable[[str], dict[str, Any]]] = None) -> None:
        self.cli_path: Optional[str] = find_claude_cli()
        self._runner = runner or (lambda prompt: run_claude_cli(prompt, cli_path=self.cli_path))
        self._lock = threading.Lock()
        self.status: str = "idle"      # "idle" | "running" | "done" | "error"
        self.started_at: float = 0.0
        self.pending_plan: Optional[dict[str, Any]] = None
        self.last_prompt: str = ""
        self.last_note: str = ""
        self.last_changes: list[str] = []
        self.error_msg: str = ""
        self.history: list[dict[str, Any]] = []
        self._undo_stack: list[dict[str, Any]] = []

    def can_undo(self) -> bool:
        return bool(self._undo_stack)

    def undo_last_plan(self, fed_state: FED.FederationState) -> bool:
        """AAA-6: Roll back the most recently applied Claude Booker plan cleanly."""
        if not self._undo_stack:
            return False
        snap = self._undo_stack.pop()
        restored = FED.FederationState.from_dict(snap)
        fed_state.__dict__.update(restored.__dict__)
        return True

    @property
    def available(self) -> bool:
        return bool(self.cli_path)

    def refresh_cli(self) -> bool:
        self.cli_path = find_claude_cli()
        return bool(self.cli_path)

    def submit(self, fed_state: FED.FederationState, user_prompt: str) -> bool:
        clean_p = str(user_prompt or "").strip()
        if not clean_p:
            return False
        with self._lock:
            if self.status == "running":
                return False
            self.status = "running"
            self.started_at = time.perf_counter()
            self.pending_plan = None
            self.error_msg = ""
            self.last_prompt = clean_p
        full_prompt = build_booker_prompt(fed_state, clean_p)

        def _worker() -> None:
            try:
                plan = self._runner(full_prompt)
                with self._lock:
                    self.pending_plan = plan
                    self.status = "done"
            except Exception as exc:
                with self._lock:
                    self.error_msg = str(exc)
                    self.status = "error"

        t = threading.Thread(target=_worker, daemon=True, name="epw-claude-booker")
        t.start()
        return True

    def poll_apply(self, fed_state: FED.FederationState) -> Optional[dict[str, Any]]:
        """Called every frame from the main UI thread; applies any finished plan thread-safely."""
        plan: Optional[dict[str, Any]] = None
        with self._lock:
            if self.status == "done" and self.pending_plan is not None:
                plan = self.pending_plan
                self.pending_plan = None
                self.status = "idle"
        if plan is None:
            return None
        self._undo_stack.append(fed_state.to_dict())
        self._undo_stack = self._undo_stack[-5:]
        res = apply_booking_plan(fed_state, plan)
        self.last_note = res["booker_note"]
        self.last_changes = list(res["changes"])
        self.history.insert(0, {
            "prompt": self.last_prompt,
            "note": self.last_note,
            "changes": list(self.last_changes),
        })
        self.history = self.history[:8]
        return res


def main() -> None:
    """Optional terminal shortcut: `python src/claude_booker.py "Book Hogan vs Rude in a Steel Cage"`."""
    import sys
    if len(sys.argv) < 2:
        print("Usage: python src/claude_booker.py \"<booking prompt>\" [--slot 1]")
        return
    slot = 1
    args = list(sys.argv[1:])
    if "--slot" in args:
        i = args.index("--slot")
        slot = int(args[i + 1])
        del args[i : i + 2]
    prompt_txt = " ".join(args).strip()
    store = FED.FederationStore(slot=slot)
    fst = store.ensure_active()
    plan = run_claude_cli(build_booker_prompt(fst, prompt_txt))
    res = apply_booking_plan(fst, plan)
    store.save()
    print(f"CLAUDE BOOKER: {res['booker_note']}")
    for ch in res["changes"]:
        print(f"  - {ch}")


if __name__ == "__main__":
    main()
