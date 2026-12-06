"""Empire Sports Pro Wrestling — PC Browser Front Office & 3D Match Launcher.

Provides a fast, zero-dependency local HTTP + JSON API (default http://127.0.0.1:8765)
serving a clean PC sports-management browser interface (modeled on FPS Baseball's
browser view) for:
  - Exhibition Quick Match Builder (all 28 3D legends, 8 match types, 6 rings, difficulty)
  - Federation Mode Booker Desk (inline table editing for Tonight's Card, Play/Watch/Sim)
  - 12-Month x 4-Week Visual Federation Calendar (weekly TV shows + Saturday PPVs + Pre-Booking)
  - Sortable Roster & 0–99 Ratings Table + Direction + A/B/X Move List Inspector
  - Rivalries, Championships & Settings / Save Slots
  - Direct launch of the real 3D OpenGL match window with automatic Federation result sync
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import difficulty3d as D3
import federation3d as FED
import movesets as MS
import ratings as RAT
import roster as ROST
from render3d.ring_themes import RING_THEMES

WEB_UI_DIR = SRC_DIR / "web_ui"
DEFAULT_PORT = 8765

# Live match launcher state (serialized cleanly across requests)
_LOCK = threading.RLock()
_FED_STORE: Optional[FED.FederationStore] = None
_ACTIVE_MATCH: Optional[Dict[str, Any]] = None


def _legend_ids() -> List[str]:
    live_dir = ROOT / "build" / "live"
    ids = sorted(
        p.stem for p in live_dir.glob("*.npz")
        if p.stem in ROST.ROSTER_BY_ID
    )
    return ids or ["hogan", "bret", "hbk", "warrior", "macho", "undertaker", "flair", "dibiase"]


def _store() -> FED.FederationStore:
    global _FED_STORE
    if _FED_STORE is None:
        _FED_STORE = FED.FederationStore()
    return _FED_STORE


def _fed_state() -> FED.FederationState:
    st = _store()
    if st.state is None:
        st.state = FED.new_federation(_legend_ids())
        st.save()
    return st.state


def _roster_payload(fst: FED.FederationState) -> List[Dict[str, Any]]:
    rows = []
    for lid in _legend_ids():
        ent = ROST.ROSTER_BY_ID.get(lid, {})
        r = RAT.get_ratings(lid, ent)
        w, l = fst.record_for(lid)
        arch_lbl, mrows = MS.pause_movelist_rows(lid)
        rows.append({
            "id": lid,
            "name": str(ent.get("name", lid.upper())),
            "nickname": str(ent.get("nickname", "")),
            "finisher": str(ent.get("finisher", "")),
            "alignment": fst.alignment_for(lid),
            "wins": w,
            "losses": l,
            "ovr": r.ovr,
            "pwr": r.pwr,
            "spd": r.spd,
            "tec": r.tec,
            "tou": r.tou,
            "sub": r.sub,
            "stm": r.stm,
            "cha": r.cha,
            "archetype": arch_lbl,
            "movelist": [
                {"input": row[0], "neutral": row[1], "toward": row[2], "away": row[3], "side": row[4]}
                for row in mrows
            ],
        })
    return rows


def _calendar_payload(fst: FED.FederationState) -> List[Dict[str, Any]]:
    months = []
    for ppv in FED.PPV_CALENDAR:
        m_no = int(ppv["month"])
        shows_m = fst.shows_for_month(m_no)
        pre_list = fst.prebooked_matches_for(m_no)
        weeks = []
        for wk in range(1, 5):
            is_today_mon = (m_no == fst.month and wk == fst.week and not fst.is_ppv)
            is_past_mon = (m_no < fst.month) or (m_no == fst.month and (wk < fst.week or (wk == fst.week and fst.is_ppv)))
            mon_arch = next((s for s in shows_m if s.get("show_kind") != "ppv" and int(s.get("week", 0)) == wk), None)
            weeks.append({
                "week": wk,
                "show_name": fst.weekly_show_name,
                "status": "today" if is_today_mon else ("completed" if is_past_mon else "upcoming"),
                "avg_stars": round(float(mon_arch.get("avg_stars", 0.0)), 2) if mon_arch else None,
                "results": list(mon_arch.get("results") or []) if mon_arch else [],
                "match_count": len(fst.card) if is_today_mon else (len(mon_arch.get("results") or []) if mon_arch else 4),
            })
        ppv_arch = next((s for s in reversed(shows_m) if s.get("show_kind") == "ppv"), None)
        is_today_ppv = (m_no == fst.month and fst.is_ppv)
        is_past_ppv = (m_no < fst.month)
        months.append({
            "month": m_no,
            "month_name": FED.MONTH_NAMES[m_no - 1],
            "month_short": FED.MONTH_NAMES[m_no - 1][:3].upper(),
            "is_current": (m_no == fst.month),
            "is_completed": is_past_ppv,
            "ppv_name": str(ppv["name"]),
            "ppv_tagline": str(ppv["tagline"]),
            "ppv_theme_mode": str(ppv["theme_mode"]),
            "ppv_ring": fst.ppv_ring_for(m_no),
            "ppv_status": "today" if is_today_ppv else ("completed" if is_past_ppv else "upcoming"),
            "ppv_avg_stars": round(float(ppv_arch.get("avg_stars", 0.0)), 2) if ppv_arch else None,
            "ppv_results": list(ppv_arch.get("results") or []) if ppv_arch else [],
            "prebooked": [
                {
                    "mode": pm.mode,
                    "p1": pm.p1,
                    "p2": pm.p2,
                    "p1_partner": pm.p1_partner,
                    "p2_partner": pm.p2_partner,
                    "title_id": pm.title_id,
                }
                for pm in pre_list
            ],
            "weeks": weeks,
        })
    return months


def _serialize_state() -> Dict[str, Any]:
    with _LOCK:
        fst = _fed_state()
        st = _store()
        # Poll any finished 3D match process and sync result automatically!
        _poll_active_match_locked()
        card_rows = []
        for idx, m in enumerate(fst.card):
            riv = fst.find_rivalry_for_match(m)
            card_rows.append({
                "slot": idx,
                "label": m.label,
                "mode": m.mode,
                "mode_label": FED.MODE_LABELS.get(m.mode, m.mode.upper()),
                "p1": m.p1,
                "p2": m.p2,
                "p1_partner": m.p1_partner,
                "p2_partner": m.p2_partner,
                "title_id": m.title_id,
                "pre_angle": m.pre_angle,
                "post_angle": m.post_angle,
                "played": bool(m.played),
                "winner_id": m.winner_id,
                "stars": round(float(m.stars), 2) if m.played else None,
                "method": str(getattr(m, "method", "")),
                "rivalry_heat": riv.heat if riv is not None else None,
                "rivalry_label": riv.intensity_label() if riv is not None else None,
            })

        titles = []
        for bid in ("world", "ic", "tag"):
            b = fst.titles.get(bid)
            if b is None:
                continue
            titles.append({
                "id": bid,
                "name": b.name,
                "holder_id": str(getattr(b, "holder", "")),
                "holder_label": b.holder_label(),
                "defenses": b.defenses,
                "contenders": fst.contender_rankings(bid, limit=6),
                "history": list(reversed(b.history[-6:])),
            })

        rivalries = [
            {
                "id": r.rivalry_id,
                "kind": r.kind,
                "side_a": list(r.side_a),
                "side_b": list(r.side_b),
                "heat": r.heat,
                "intensity": r.intensity_label(),
                "title_id": r.title_id,
                "target_ppv_month": r.target_ppv_month,
            }
            for r in fst.active_rivalries()
        ]

        return {
            "app_title": "Empire Sports Pro Wrestling",
            "difficulty": D3.saved(),
            "difficulties": list(D3.LEVELS),
            "modes": [
                {"id": k, "label": FED.MODE_LABELS.get(k, k.upper())}
                for k in ("singles", "tag", "cage", "hiac", "ladder", "lms", "fca", "tables", "rumble")
            ],
            "bookable_modes": [
                {"id": k, "label": FED.MODE_LABELS.get(k, k.upper())}
                for k in FED.BOOKABLE_MODES
            ],
            "rings": [{"id": r["id"], "name": r["name"], "subtitle": r["subtitle"]} for r in RING_THEMES],
            "pre_angles": [{"id": k, "label": FED.PRE_ANGLE_LABELS[k], "heat": FED.PRE_ANGLE_HEAT[k]} for k in FED.PRE_ANGLES],
            "post_angles": [{"id": k, "label": FED.POST_ANGLE_LABELS[k], "heat": FED.POST_ANGLE_HEAT[k]} for k in FED.POST_ANGLES],
            "federation": {
                "fed_name": fst.fed_name,
                "weekly_show_name": fst.weekly_show_name,
                "year": fst.year,
                "month": fst.month,
                "week": fst.week,
                "is_ppv": bool(fst.is_ppv),
                "date_label": fst.date_label(),
                "show_name": fst.show_name(),
                "ai_difficulty": fst.ai_difficulty,
                "card_complete": bool(fst.card_complete()),
                "show_avg_stars": round(float(fst.show_avg_stars()), 2),
                "card": card_rows,
                "titles": titles,
                "rivalries": rivalries,
                "calendar": _calendar_payload(fst),
                "active_slot": st.active_slot,
            },
            "roster": _roster_payload(fst),
            "active_match": {
                "running": _ACTIVE_MATCH is not None,
                "label": _ACTIVE_MATCH.get("label", "") if _ACTIVE_MATCH else "",
            },
        }


def _poll_active_match_locked() -> Optional[Dict[str, Any]]:
    global _ACTIVE_MATCH
    if _ACTIVE_MATCH is None:
        return None
    proc = _ACTIVE_MATCH["proc"]
    if proc.poll() is None:
        return None
    meta = _ACTIVE_MATCH
    _ACTIVE_MATCH = None
    res_path = Path(meta["result_out"])
    outcome = None
    if res_path.exists():
        try:
            data = json.loads(res_path.read_text(encoding="utf-8"))
            if data.get("completed") and meta.get("fed_slot") is not None:
                fst = _fed_state()
                win_id = str(data.get("winner_id") or "")
                if win_id:
                    outcome = fst.record_match_result(
                        int(meta["fed_slot"]),
                        win_id,
                        stars=float(data.get("stars", 3.5)),
                        method=str(data.get("method", "Pinfall")),
                    )
                    _store().save()
        except Exception:
            pass
        try:
            res_path.unlink(missing_ok=True)
        except Exception:
            pass
    return outcome


def _launch_3d_match(params: Dict[str, Any]) -> Dict[str, Any]:
    global _ACTIVE_MATCH
    with _LOCK:
        _poll_active_match_locked()
        if _ACTIVE_MATCH is not None:
            return {"ok": False, "error": "A 3D match window is already open."}
        p1 = str(params.get("p1", "hogan"))
        p2 = str(params.get("p2", "bret"))
        mode = str(params.get("mode", "singles"))
        ring = str(params.get("ring", "wwf"))
        diff = D3.normalize(params.get("difficulty", D3.saved()))
        cpu_only = bool(params.get("cpu_only", False))
        p1_partner = params.get("p1_partner")
        p2_partner = params.get("p2_partner")
        fed_slot = params.get("fed_slot")

        tmp = tempfile.NamedTemporaryFile(prefix="espw_res_", suffix=".json", delete=False)
        tmp.close()
        res_path = tmp.name

        py = sys.executable
        cmd = [
            py, str(SRC_DIR / "play3d.py"),
            "--proto",
            "--p1", p1,
            "--p2", p2,
            "--mode", mode,
            "--ring", ring,
            "--difficulty", diff,
            "--seed", str(int(time.time()) % 99999),
            "--result-out", res_path,
        ]
        if p1_partner:
            cmd += ["--p1-partner", str(p1_partner)]
        if p2_partner:
            cmd += ["--p2-partner", str(p2_partner)]
        if cpu_only:
            cmd += ["--cpu"]

        proc = subprocess.Popen(cmd, cwd=str(ROOT))
        _ACTIVE_MATCH = {
            "proc": proc,
            "result_out": res_path,
            "fed_slot": fed_slot,
            "label": f"{p1.upper()} vs {p2.upper()} ({mode.upper()})",
        }
        return {"ok": True, "launched": _ACTIVE_MATCH["label"]}


def handle_api_post(path: str, body: Dict[str, Any]) -> Dict[str, Any]:
    with _LOCK:
        fst = _fed_state()
        st = _store()
        if path == "/api/match/launch":
            return _launch_3d_match(body)
        if path == "/api/difficulty":
            lvl = D3.save(str(body.get("difficulty", "NORMAL")))
            fst.ai_difficulty = lvl
            st.save()
            return {"ok": True, "difficulty": lvl, "state": _serialize_state()}
        if path == "/api/fed/edit-match":
            slot = int(body["slot"])
            bm = fst.card[slot]
            if "mode" in body:
                fst.set_match_mode(slot, str(body["mode"]))
            if "title_id" in body:
                fst.set_match_title(slot, body["title_id"] or None)
            if "p1" in body and body["p1"]:
                bm.p1 = str(body["p1"])
            if "p2" in body and body["p2"]:
                bm.p2 = str(body["p2"])
            if "p1_partner" in body and body["p1_partner"]:
                bm.p1_partner = str(body["p1_partner"])
            if "p2_partner" in body and body["p2_partner"]:
                bm.p2_partner = str(body["p2_partner"])
            if "pre_angle" in body or "post_angle" in body:
                fst.set_match_angles(slot, pre_angle=body.get("pre_angle"), post_angle=body.get("post_angle"))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/swap-sides":
            fst.swap_match_sides(int(body["slot"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/move-slot":
            fst.swap_match_slots(int(body["from"]), int(body["to"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/sim-match":
            slot = int(body["slot"])
            fst.sim_match(slot)
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/sim-all":
            fst.sim_all_remaining()
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/autobook":
            fst.autobook_card()
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/advance":
            fst.advance_show()
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/play-slot":
            slot = int(body["slot"])
            side = body.get("play_side", 0)
            bm = fst.card[slot]
            p1, p2 = (bm.p1, bm.p2) if side != 1 else (bm.p2, bm.p1)
            p1p, p2p = (bm.p1_partner, bm.p2_partner) if side != 1 else (bm.p2_partner, bm.p1_partner)
            return _launch_3d_match({
                "p1": p1, "p2": p2, "p1_partner": p1p, "p2_partner": p2p,
                "mode": bm.mode, "ring": fst.ppv_ring_for(fst.month) if fst.is_ppv else "wwf",
                "difficulty": fst.ai_difficulty, "cpu_only": (side is None),
                "fed_slot": slot,
            })
        if path == "/api/fed/calendar/ring":
            m_no = int(body["month"])
            fst.cycle_ppv_ring(m_no)
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/calendar/prebook":
            m_no = int(body["month"])
            kind = str(body.get("kind", "world"))
            if kind == "world":
                ch = fst.title_holder("world") or "hogan"
                cands = fst.contender_rankings("world", limit=1)
                opp = cands[0]["id"] if cands else ("bret" if ch != "bret" else "macho")
                fst.prebook_ppv_match(m_no, "singles", ch, opp, title_id="world", label="WORLD TITLE MAIN EVENT")
            elif kind == "tag":
                tms = fst.tag_teams
                t1 = tms[0] if len(tms) >= 1 else None
                t2 = tms[1] if len(tms) >= 2 else None
                if t1 and t2:
                    fst.prebook_ppv_match(m_no, "tag", t1.members[0], t2.members[0],
                                          p1_partner=t1.members[1], p2_partner=t2.members[1],
                                          title_id="tag", label="WORLD TAG TEAM TITLES")
            elif kind == "feud":
                rivs = sorted(fst.active_rivalries(), key=lambda r: r.heat, reverse=True)
                if rivs:
                    r0 = rivs[0]
                    fst.prebook_ppv_match(m_no, "cage" if r0.heat >= 75 else "singles",
                                          r0.side_a[0], r0.side_b[0], label="BLOOD FEUD BLOWOFF")
            elif kind == "clear":
                fst.clear_prebooked_ppv(m_no)
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/roster/align":
            fst.toggle_alignment(str(body["id"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/roster/contender":
            fst.set_manual_contender(str(body["belt"]), str(body["id"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/roster/crown":
            fst.crown_champion(str(body["belt"]), str(body["id"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/title/book":
            fst.book_title_defense(str(body["belt"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/rivalry/create":
            fst.create_rivalry(
                kind="singles",
                side_a=[str(body["p1"])],
                side_b=[str(body["p2"])],
                heat=int(body.get("heat", 60)),
                target_ppv_month=int(body.get("month", fst.month)),
            )
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/rivalry/action":
            rid = str(body["id"])
            act = str(body["action"])
            if act == "promo":
                fst.cut_rivalry_promo(rid)
            elif act == "book":
                fst.book_rivalry_on_card(rid)
            elif act == "end":
                fst.end_rivalry(rid)
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/settings":
            if body.get("fed_name"):
                fst.fed_name = str(body["fed_name"]).strip()[:36]
            if body.get("weekly_show_name"):
                fst.weekly_show_name = str(body["weekly_show_name"]).strip()[:36]
            if body.get("ai_difficulty"):
                fst.ai_difficulty = D3.save(str(body["ai_difficulty"]))
            st.save()
            return {"ok": True, "state": _serialize_state()}
        if path == "/api/fed/new":
            st.state = FED.new_federation(_legend_ids())
            st.save()
            return {"ok": True, "state": _serialize_state()}
        return {"ok": False, "error": f"Unknown API endpoint: {path}"}


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        return  # quiet console

    def _send_json(self, obj: Any, status: int = 200) -> None:
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/state":
            self._send_json(_serialize_state())
            return
        if parsed.path in ("/", "/index.html"):
            idx = WEB_UI_DIR / "index.html"
            raw = idx.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            return
        if parsed.path == "/logo.png":
            lp = ROOT / "assets" / "ui3d" / "logo_fps_wrestling.png"
            if lp.exists():
                raw = lp.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        clen = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(clen) if clen > 0 else b"{}"
        try:
            body = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            body = {}
        try:
            res = handle_api_post(parsed.path, body)
            self._send_json(res, status=200 if res.get("ok", True) else 400)
        except Exception as e:
            self._send_json({"ok": False, "error": str(e)}, status=500)


def start_server(port: int = DEFAULT_PORT, open_browser: bool = True) -> None:
    srv = ThreadingHTTPServer(("127.0.0.1", port), _Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"Empire Sports Pro Wrestling PC Desk running at {url}")
    print("Close this window or press Ctrl+C to stop.")
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    p = DEFAULT_PORT
    if "--port" in sys.argv:
        idx = sys.argv.index("--port")
        if idx + 1 < len(sys.argv):
            p = int(sys.argv[idx + 1])
    start_server(port=p, open_browser=("--no-browser" not in sys.argv))
