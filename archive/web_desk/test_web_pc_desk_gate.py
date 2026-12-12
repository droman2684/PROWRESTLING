"""Automated verification gate for the PC Browser Front Office (web_app.py + web_ui/index.html)."""
from __future__ import annotations

import json
import sys
import tempfile
import threading
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import web_app as WA


def _http_get(url: str):
    with urllib.request.urlopen(url, timeout=5) as resp:
        return resp.status, resp.read(), resp.headers.get("Content-Type", "")


def _http_post(url: str, payload: dict):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_pc_browser_front_office():
    # WRC2.3: the web desk's federation store lives in a temp folder, never the user's real save
    import federation3d as FED
    tmp = tempfile.TemporaryDirectory()
    WA._FED_STORE = FED.FederationStore(path=Path(tmp.name) / "federation_3d_save.json")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), WA._Handler)
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        # 1. HTML SPA & Logo serve cleanly
        st_h, body_h, ctype_h = _http_get(f"{base}/")
        assert st_h == 200 and "text/html" in ctype_h and b"Empire Sports Pro Wrestling" in body_h
        st_l, body_l, ctype_l = _http_get(f"{base}/logo.png")
        assert st_l == 200 and "image/png" in ctype_l and len(body_l) > 10000

        # 2. /api/state returns full 28-legend roster with 0-99 ratings, movelists & 12-month x 4-week calendar
        st_s, body_s, _ = _http_get(f"{base}/api/state")
        assert st_s == 200
        state = json.loads(body_s.decode("utf-8"))
        assert len(state["roster"]) >= 28
        assert all("ovr" in w and len(w["movelist"]) == 6 for w in state["roster"])
        cal = state["federation"]["calendar"]
        assert len(cal) == 12
        assert all(len(m["weeks"]) == 4 for m in cal)
        assert len(state["federation"]["card"]) >= 3

        # 3. Inline match editing, calendar PPV ring cycle & pre-booking work cleanly via JSON API
        st_e, res_e = _http_post(f"{base}/api/fed/edit-match", {"slot": 0, "mode": "hiac", "p1": "hogan", "p2": "bret"})
        assert st_e == 200 and res_e["ok"]
        c0 = res_e["state"]["federation"]["card"][0]
        assert c0["mode"] == "hiac" and c0["p1"] == "hogan" and c0["p2"] == "bret"

        st_c, res_c = _http_post(f"{base}/api/fed/calendar/prebook", {"month": 12, "kind": "world"})
        assert st_c == 200 and res_c["ok"]
        m12 = next(m for m in res_c["state"]["federation"]["calendar"] if m["month"] == 12)
        assert len(m12["prebooked"]) >= 1
        _http_post(f"{base}/api/fed/calendar/prebook", {"month": 12, "kind": "clear"})
        print(f"  [PASS] PC Browser Front Office verified on :{port} ({len(state['roster'])} legends, 12x4 calendar, inline card editor)")
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    print("Running PC Browser Front Office Gate...")
    test_pc_browser_front_office()
    print("ALL PC BROWSER FRONT OFFICE GATES PASSED!")
