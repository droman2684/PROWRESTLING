"""Phase 3 Combat Handoff Verification Gate:
1. All 8 live 3D legend grapple kits across damage phases 0/1/2 (24.9/25.0/49.9/50.0) & distinct TA/TB/TX.
2. Lock-up mash rate cap (5 Hz), immediate move latching, and one-time 200 ms timed leverage surge.
3. Single-attempt Lift Reversal (early fail, valid counter, late fail, no infinite reversal loops) + live GUARD hook.
4. Contextual 360° Rear Waistlock -> German Suplex (both facing directions).
5. Signature Integrations: Bret Hart Backbreaker -> Ground Sharpshooter & Mr. Perfect Perfect-Plex -> Bridge Pin.
"""
from __future__ import annotations

import os as _os_feel
_os_feel.environ.setdefault("FPSPW_FEEL", "METHODICAL")   # this gate covers the original (Methodical) tuning

import math
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import prototype as PR


def test_legend_kits_and_toward_distinctness() -> None:
    legends = ("hogan", "bret", "owen", "perfect", "warrior", "dibiase", "hbk", "macho")
    # Damage phase boundary checks
    assert PR.damage_phase(SimpleNamespace(damage=24.9)) == 0
    assert PR.damage_phase(SimpleNamespace(damage=25.0)) == 1
    assert PR.damage_phase(SimpleNamespace(damage=49.9)) == 1
    assert PR.damage_phase(SimpleNamespace(damage=50.0)) == 2

    # Distinct TA / TB / TX moves across every damage phase for baseline kit
    for dmg in (0.0, 30.0, 60.0):
        dfn = SimpleNamespace(damage=dmg)
        moves = {PR.grapple_move(b, dfn)[0] for b in ("TA", "TB", "TX")}
        assert len(moves) == 3, f"TA/TB/TX collapsed at dmg={dmg}: {moves}"

    # Verify all 8 live legends have distinct kit signatures and every override is allowed
    kits_seen = set()
    for lid in legends:
        atk = SimpleNamespace(roster_id=lid, momentum=0.0, finisher_name="FIN")
        sig = []
        for dmg in (10.0, 35.0, 65.0):
            dfn = SimpleNamespace(damage=dmg)
            for b in ("A", "B", "X", "TA", "TB", "TX"):
                mv, tier = PR.grapple_move(b, dfn, atk)
                assert mv in PR.ALLOWED, f"{lid} ({b}, dmg={dmg}) produced unallowed move {mv}"
                sig.append(mv)
        kits_seen.add(tuple(sig))
    assert len(kits_seen) == len(legends), "Every live legend must have a unique grapple signature!"
    # Specific signature checks
    assert PR.grapple_move("B", SimpleNamespace(damage=35.0), SimpleNamespace(roster_id="bret", momentum=0.0))[0] == "BACKBREAKER"
    assert PR.grapple_move("X", SimpleNamespace(damage=60.0), SimpleNamespace(roster_id="perfect", momentum=0.0))[0] == "PERFECT-PLEX"
    assert PR.grapple_move("TA", SimpleNamespace(damage=10.0), SimpleNamespace(roster_id="dibiase", momentum=0.0))[0] == "EYE RAKE"
    print("[PASS] 1. All 8 live legend grapple kits, phase boundaries (25/50) & distinct TA/TB/TX")


def test_mash_rate_cap_and_leverage_window() -> None:
    # WRC2.2: the limiter is a token bucket (prototype.mash_press): presses faster than
    # MASH_HUMAN_MAX_HZ earn partial credit, so sustained spam saturates at the cap instead of the old
    # hard 0.20 s gap. These checks test that contract.
    def fresh():
        p1 = SimpleNamespace(x=0.0, y=0.0, power_mult=1.0, damage=0.0, stamina=100.0)
        p2 = SimpleNamespace(x=50.0, y=0.0, power_mult=1.0, damage=0.0, stamina=100.0)
        return p1, SimpleNamespace(p1=p1, p2=p2, sim_tie_t=0.30, proto_mash=0.0, proto_last={})

    p1, it = fresh()
    base = PR.MASH_PER_PRESS * PR.mash_strength(p1)
    PR.mash_press(it, p1, "A", 0.0, 0.0)
    assert it.proto_mash > 0.0 and it.proto_last[id(p1)] == "A", "first press counts and latches A"
    # a press 0.05 s later earns only partial credit but still latches the new choice ("TB")
    m1 = it.proto_mash
    it.sim_tie_t = 0.35
    PR.mash_press(it, p1, "B", 1.0, 0.0)
    assert it.proto_mash - m1 < base * 0.5, "a 20 Hz press earns no more than partial credit"
    assert it.proto_last[id(p1)] == "TB", "Move choice must still latch during rate-cap cooldown!"

    # sustained 20 Hz spam for 0.6 s earns no more than the 5 Hz cap allows (one full bucket + 0.6 s of refill)
    saved = PR.MASH_LEVERAGE_WINDOW
    PR.MASH_LEVERAGE_WINDOW = (99.0, 99.0)              # leave the surge out of this count
    try:
        p1, it = fresh()
        t = 0.30
        while t <= 0.90 + 1e-9:
            it.sim_tie_t = t
            PR.mash_press(it, p1, "A", 0.0, 0.0)
            t += 0.05
    finally:
        PR.MASH_LEVERAGE_WINDOW = saved
    presses = it.proto_mash / base
    cap = 1.0 + 0.60 * PR.MASH_HUMAN_MAX_HZ
    assert presses <= cap + 1e-6, f"Rate cap failed to throttle 20Hz spam! ({presses:.2f} > {cap:.2f} presses)"
    assert presses >= cap * 0.8, f"spam should saturate near the cap ({presses:.2f} of {cap:.2f})"

    # the timed leverage surge (1.75x) fires once per lock-up
    p1, it = fresh()
    it.sim_tie_t = 0.65
    PR.mash_press(it, p1, "X", 0.0, 0.0)                # full bucket inside the window: 1 + 0.75 surge
    assert math.isclose(it.proto_mash, base * PR.MASH_LEVERAGE_MULT, rel_tol=1e-5),         f"Expected 1.75x surge, got {it.proto_mash / base:.2f}x"
    m_before = it.proto_mash
    it.sim_tie_t = 0.79                                 # still inside the window, 0.14 s of refill
    PR.mash_press(it, p1, "A", 0.0, 0.0)
    refill = min(1.0, 0.14 * PR.MASH_HUMAN_MAX_HZ)
    assert math.isclose(it.proto_mash - m_before, base * refill, rel_tol=1e-5), "Timed leverage surge fired twice!"
    print("[PASS] 2. Lock-up mash token bucket (5Hz cap), immediate move latch & one-time 1.75x leverage surge")


def test_lift_reversal_unit_and_live() -> None:
    import play3d

    PR.install()
    sim, sfx = play3d.make_match("hogan", "bret", seed=41, headless=True)
    atk, dfn = sim.wrestlers[0], sim.wrestlers[1]

    def _mk_throw(t_elapsed: float):
        return SimpleNamespace(
            done=False, kind="grapple", phase="throw",
            winner=atk, loser=dfn, move_name="BODY SLAM", timer=t_elapsed,
            move_tick=5, impact_fired=False, secondary_impact_fired=False,
            damage_applied=False, defender_released=False, sim_result="landed",
            throw_start_atk=(atk.x, atk.y, 0.0), throw_start_vic=(dfn.x, dfn.y, 0.0),
        )

    # 1. Early input (< 0.04s) fails and consumes the single attempt!
    it_early = _mk_throw(0.01)
    assert PR.try_lift_reversal(it_early, dfn, sfx) is False
    it_early.timer = 0.12
    assert PR.try_lift_reversal(it_early, dfn, sfx) is False, "Second attempt after early miss must fail!"

    # 2. Late input (> 0.24s) fails cleanly
    it_late = _mk_throw(0.30)
    assert PR.try_lift_reversal(it_late, dfn, sfx) is False

    # 3. Valid input (0.12s) cleanly reverses into ARM DRAG, swaps winner/loser, and blocks double-reversal!
    it_ok = _mk_throw(0.12)
    assert PR.try_lift_reversal(it_ok, dfn, sfx) is True
    assert it_ok.winner is dfn and it_ok.loser is atk and it_ok.move_name == "ARM DRAG"
    assert it_ok.timer == 0.0 and it_ok.proto_is_reversal is True
    # Chain wrestling (C3): the original attacker may reverse the reversal once, inside a shorter
    # window - and then nobody can (no infinite reversal loop)
    it_ok.timer = 0.12
    assert PR.try_lift_reversal(it_ok, atk, sfx) is True, "one reversal of a reversal is allowed"
    assert it_ok.winner is atk and it_ok.proto_rev_depth == 2
    it_ok.timer = 0.10
    assert PR.try_lift_reversal(it_ok, dfn, sfx) is False, "no third reversal"

    # 4. Live MatchSimulation GUARD dispatch triggers lift reversal
    sim.match.interactions.append(_mk_throw(0.14))
    sim.handle_action(dfn, "GUARD", 0.0, 0.0, sfx)
    it_live = sim.match.interactions[-1]
    assert it_live.winner is dfn and it_live.move_name == "ARM DRAG"
    print("[PASS] 3. Lift reversal (early/late reject, valid counter, no infinite loops & live GUARD hook)")


def test_rear_waistlock_german_suplex() -> None:
    import play3d
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

    PR.install()
    for face_right in (True, False):
        sim, sfx = play3d.make_match("owen", "hogan", seed=55, headless=True)
        p1, p2 = sim.wrestlers[0], sim.wrestlers[1]
        p2.control = "P2"
        p2.damage = 35.0
        sgn = 1.0 if face_right else -1.0
        ang = 0.0 if face_right else math.pi
        p1.x, p1.y = CENTER_X - sgn * 16.0 * PX_PER_IN, CENTER_Y
        p2.x, p2.y = CENTER_X + sgn * 16.0 * PX_PER_IN, CENTER_Y
        p1.set_facing_angle(ang)
        p2.set_facing_angle(ang)  # p2 faces AWAY from p1 -> rear waistlock!
        ok = sim.match.try_grapple(p1, p2, sfx)
        assert ok, f"Rear grapple failed (face_right={face_right})"
        it = sim.match.interactions[-1]
        assert it.grapple_stance == "rear", f"Expected rear waistlock, got {it.grapple_stance}"
        # Advance into tie & execute X -> GERMAN SUPLEX!
        import sim_grapple as SG
        mv, _tier = SG.pick_move(it, p1, p2, "X", 0.0, sim.match)
        assert mv == "GERMAN SUPLEX", f"Rear waistlock X resolved to {mv}, expected GERMAN SUPLEX"
    print("[PASS] 4. Contextual 360-deg Rear Waistlock -> German Suplex (both facing directions)")


def test_signature_bret_sharpshooter_and_perfect_plex_bridge() -> None:
    import play3d
    from sim_style import CENTER_X, CENTER_Y, PX_PER_IN

    PR.install()
    # A. Bret Hart: Backbreaker (worn B) -> Ground X + stick up -> SHARPSHOOTER!
    sim, sfx = play3d.make_match("bret", "macho", seed=61, headless=True)
    bret, macho = sim.wrestlers[0], sim.wrestlers[1]
    macho.control = "P2"
    macho.damage = 48.0
    bret.x, bret.y = CENTER_X - 10.0 * PX_PER_IN, CENTER_Y
    macho.x, macho.y = CENTER_X + 10.0 * PX_PER_IN, CENTER_Y
    macho.start_state("down")
    macho.down_duration = 3.0
    sim.handle_action(bret, "X", 0.0, -1.0, sfx)
    sub_its = [i for i in sim.match.interactions if not i.done and i.kind == "submission"]
    assert len(sub_its) == 1 and sub_its[0].move_name == "SHARPSHOOTER", f"Expected SHARPSHOOTER, got {sub_its}"

    # B. Mr. Perfect: Perfect-Plex -> automatic Bridge Pin transition!
    sim2, sfx2 = play3d.make_match("perfect", "hbk", seed=62, headless=True)
    perf, hbk = sim2.wrestlers[0], sim2.wrestlers[1]
    hbk.control = "P2"
    hbk.damage = 62.0
    perf.x, perf.y = CENTER_X - 12.0 * PX_PER_IN, CENTER_Y
    hbk.x, hbk.y = CENTER_X + 12.0 * PX_PER_IN, CENTER_Y
    perf.set_facing_angle(0.0)
    hbk.set_facing_angle(math.pi)
    from match_manager import Interaction
    it_p = Interaction("grapple", sim2.match.paired_anims, sim2.match.grapple_mode, rng=sim2.match.rng)
    it_p.p1 = it_p.winner = perf
    it_p.p2 = it_p.loser = hbk
    it_p.start_throw("PERFECT-PLEX", sfx2, sim2.match, allow_reverse=False)
    sim2.match.interactions.append(it_p)
    saw_bridge_pin = False
    for t in range(1, 260):
        sim2.step_fixed_tick(t, (0.0, 0.0, False), (0.0, 0.0, False), sfx2)
        if any(i.kind == "pin" and not i.done and i.actor is perf for i in sim2.match.interactions):
            saw_bridge_pin = True
            assert getattr(perf, "proto_bridge_pin", False) is True
            break
    assert saw_bridge_pin, "PERFECT-PLEX did not transition automatically into a bridging pin!"
    print("[PASS] 5. Signature integrations: Bret Ground Sharpshooter & Perfect-Plex -> Bridge Pin")


def main() -> None:
    test_legend_kits_and_toward_distinctness()
    test_mash_rate_cap_and_leverage_window()
    test_lift_reversal_unit_and_live()
    test_rear_waistlock_german_suplex()
    test_signature_bret_sharpshooter_and_perfect_plex_bridge()
    print("\nALL 5 PHASE-3 COMBAT HANDOFF GATES PASSED!")


if __name__ == "__main__":
    main()
