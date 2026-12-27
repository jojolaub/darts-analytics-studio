"""WM 2027 Satzmodus Live-Engine (LMEI 0-100) & Session-Score-Auswertung.

Besonderheiten des WM-Satzmodus (gegenueber normalem Leg-Modus):
1. Zwei-Ebenen-Win-Probability:
   - Ebene 1 (Satz): Normale Saetze gehen First-to-3 Legs; der Entscheidungssatz (Deciding Set)
     nutzt die WM-Tie-Break-Regel (2 Legs Vorsprung bis 5:5 Sudden Death!).
   - Ebene 2 (Match): Best of 5 / 7 / 9 / 11 / 13 Saetze.
2. Live-Leverage (LI):
   - Misst, wie stark *genau das aktuell laufende Leg* die Match-Siegwahrscheinlichkeit verschiebt.
   - Ein 2:2-Satz-Decider oder ein Tie-Break-Leg im Entscheidungssatz erzeugt maximale Leverage!
3. Live Watch-Now Score (LMEI 0-100):
   - Kombiniert Running Quality & Drama (mit Early-Leg-Shrinkage), Live Leverage & Urgency
     sowie WM-Prestige.
4. WM Session Score:
   - Durchschnitt der Satzmodus-Match-Scores aller Spiele einer gespielten WM-Session.
"""

from __future__ import annotations

import json
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Any

import polars as pl

from darts_stats.config import RAW_DIR

WM_LIVE_FILE = RAW_DIR / "wm_2027_live.json"


@lru_cache(maxsize=4096)
def set_win_prob(l1: int, l2: int, is_deciding_set: bool = False, p_leg: float = 0.5) -> float:
    """Exakte Wahrscheinlichkeit, dass Spieler 1 den aktuellen WM-Satz gewinnt."""
    if not is_deciding_set:
        if l1 >= 3:
            return 1.0
        if l2 >= 3:
            return 0.0
        return p_leg * set_win_prob(l1 + 1, l2, False, p_leg) + (1.0 - p_leg) * set_win_prob(
            l1, l2 + 1, False, p_leg
        )

    # Entscheidungssatz (WM Tie-Break: 2 Legs Vorsprung ab 2:2, Sudden Death bei 5:5 -> Sieger bei 6!)
    if l1 >= 6:
        return 1.0
    if l2 >= 6:
        return 0.0
    if l1 >= 3 and (l1 - l2) >= 2:
        return 1.0
    if l2 >= 3 and (l2 - l1) >= 2:
        return 0.0
    return p_leg * set_win_prob(l1 + 1, l2, True, p_leg) + (1.0 - p_leg) * set_win_prob(
        l1, l2 + 1, True, p_leg
    )


@lru_cache(maxsize=4096)
def match_win_prob_sets(
    s1: int,
    s2: int,
    l1: int,
    l2: int,
    sets_to_win: int,
    p_leg: float = 0.5,
) -> float:
    """Exakte 2-stufige Match-Siegwahrscheinlichkeit im WM-Satzmodus."""
    if s1 >= sets_to_win:
        return 1.0
    if s2 >= sets_to_win:
        return 0.0

    is_deciding_set = (s1 == sets_to_win - 1) and (s2 == sets_to_win - 1)
    p_set_now = set_win_prob(l1, l2, is_deciding_set, p_leg)

    p_if_win_set = match_win_prob_sets(s1 + 1, s2, 0, 0, sets_to_win, p_leg)
    p_if_lose_set = match_win_prob_sets(s1, s2 + 1, 0, 0, sets_to_win, p_leg)
    return p_set_now * p_if_win_set + (1.0 - p_set_now) * p_if_lose_set


def leg_leverage_sets(
    s1: int,
    s2: int,
    l1: int,
    l2: int,
    sets_to_win: int,
    p_leg: float = 0.5,
) -> float:
    """Berechnet die Leverage (0.0..1.0): Wie stark veraendert das naechste Leg die Match-Win-Prob?"""
    if s1 >= sets_to_win or s2 >= sets_to_win:
        return 0.0
    is_dec = (s1 == sets_to_win - 1) and (s2 == sets_to_win - 1)

    # Zustand wenn P1 das aktuelle Leg gewinnt
    if (not is_dec and l1 + 1 >= 3) or (is_dec and ((l1 + 1 >= 6) or (l1 + 1 >= 3 and (l1 + 1 - l2) >= 2))):
        wp_p1_leg = match_win_prob_sets(s1 + 1, s2, 0, 0, sets_to_win, p_leg)
    else:
        wp_p1_leg = match_win_prob_sets(s1, s2, l1 + 1, l2, sets_to_win, p_leg)

    # Zustand wenn P2 das aktuelle Leg gewinnt
    if (not is_dec and l2 + 1 >= 3) or (is_dec and ((l2 + 1 >= 6) or (l2 + 1 >= 3 and (l2 + 1 - l1) >= 2))):
        wp_p2_leg = match_win_prob_sets(s1, s2 + 1, 0, 0, sets_to_win, p_leg)
    else:
        wp_p2_leg = match_win_prob_sets(s1, s2, l1, l2 + 1, sets_to_win, p_leg)

    return abs(wp_p1_leg - wp_p2_leg)


def load_wm_live_data(
    feed_url: str | None = None,
    local_path: Path | None = None,
) -> dict[str, Any]:
    """Laedt WM-2027-Live- & Session-Daten entweder von einer Live-JSON-URL oder lokal."""
    if feed_url and feed_url.strip().startswith(("http://", "https://")):
        req = urllib.request.Request(feed_url.strip(), headers={"User-Agent": "DartsAnalyticsStudio/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    path = local_path or WM_LIVE_FILE
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def evaluate_live_set_match(live: dict[str, Any]) -> dict[str, Any]:
    """Berechnet Live Watch-Now Score (LMEI), 5-Saeulen-Profil und Satzmodus-Spannungskurve."""
    best_of_sets = int(live.get("best_of_sets", 7))
    sets_to_win = (best_of_sets // 2) + 1
    legs = live.get("legs", [])

    # Chronologischen Satz- & Leg-Verlauf samt exakter Satzmodus-Win-Probability aufbauen
    s1, s2 = 0, 0
    l1, l2 = 0, 0
    curve_rows: list[dict[str, Any]] = [
        {
            "leg_idx": 0,
            "set_no": 1,
            "sets_str": "0:0",
            "legs_str": "0:0",
            "wp_p1_pct": 50.0,
            "leg_winner": "Start",
            "darts": 0,
            "high_co": 0,
            "set_boundary": False,
        }
    ]
    prev_wp = 0.5
    gei_sum = 0.0
    set_deciders = 0
    rebreaks = 0
    prev_break = False

    for leg in legs:
        is_dec_set = (s1 == sets_to_win - 1) and (s2 == sets_to_win - 1)
        if leg["winner"] == 1:
            l1 += 1
        else:
            l2 += 1

        if l1 == 2 and l2 == 2:
            set_deciders += 1

        is_brk = bool(leg.get("is_break", False))
        if is_brk and prev_break:
            rebreaks += 1
        prev_break = is_brk

        # Pruefen, ob der Satz beendet ist
        set_won = False
        if not is_dec_set:
            if l1 >= 3:
                s1 += 1
                l1, l2 = 0, 0
                set_won = True
            elif l2 >= 3:
                s2 += 1
                l1, l2 = 0, 0
                set_won = True
        else:
            if l1 >= 6 or (l1 >= 3 and (l1 - l2) >= 2):
                s1 += 1
                l1, l2 = 0, 0
                set_won = True
            elif l2 >= 6 or (l2 >= 3 and (l2 - l1) >= 2):
                s2 += 1
                l1, l2 = 0, 0
                set_won = True

        wp_now = match_win_prob_sets(s1, s2, l1, l2, sets_to_win, 0.5)
        gei_sum += abs(wp_now - prev_wp)
        prev_wp = wp_now

        winner_name = live["player1_name"] if leg["winner"] == 1 else live["player2_name"]
        curve_rows.append(
            {
                "leg_idx": int(leg["leg_idx"]),
                "set_no": int(leg["set_no"]),
                "sets_str": f"{s1}:{s2}",
                "legs_str": f"{l1}:{l2}",
                "wp_p1_pct": round(wp_now * 100.0, 1),
                "leg_winner": winner_name,
                "darts": int(leg.get("darts", 15)),
                "high_co": int(leg.get("high_co", 0)),
                "set_boundary": set_won,
            }
        )

    n_legs = max(1, len(legs))
    shrinkage = n_legs / (n_legs + 3.0)  # Early-Leg-Shrinkage
    gei_per_leg = gei_sum / n_legs

    # Live-Leverage des aktuell laufenden Legs
    curr_lev = leg_leverage_sets(s1, s2, l1, l2, sets_to_win, 0.5)
    # Typische max. Leverage liegt bei 1.0 (Sudden Death Match-Decider); 0.25+ ist schon sehr heiss
    live_leverage_score = min(100.0, curr_lev * 140.0)

    is_dec_set_now = (s1 == sets_to_win - 1) and (s2 == sets_to_win - 1)
    is_set_decider_now = (l1 == 2 and l2 == 2) or (is_dec_set_now and l1 >= 2 and l2 >= 2)
    is_match_finished = s1 >= sets_to_win or s2 >= sets_to_win
    both_in_finish = int(live.get("p1_score_now", 501)) <= 100 and int(live.get("p2_score_now", 501)) <= 100

    # Alerts bestimmen
    alerts: list[str] = []
    if is_match_finished:
        alerts.append("MATCH BEENDET")
    else:
        if live.get("active_match_darts") or (is_dec_set_now and (l1 >= 2 or l2 >= 2)):
            alerts.append("MATCH-DART-ZONE")
        if is_dec_set_now and (l1 >= 3 or l2 >= 3):
            alerts.append("FINAL-SET TIE-BREAK")
        elif is_set_decider_now:
            alerts.append("SATZ-DECIDER (2:2)")
        if both_in_finish:
            alerts.append("BEIDE IM FINISH (<100)")
    if not alerts:
        alerts.append("LAUFENDES WM-MATCH")

    # 5 Live-Saeulen (0..100)
    set_closeness = 1.0 - abs(s1 - s2) / max(1.0, float(sets_to_win))
    raw_susp = min(
        100.0,
        35.0 * set_closeness
        + 0.40 * live_leverage_score
        + min(18.0, gei_per_leg * 160.0)
        + (14.0 if live.get("both_had_match_darts") else 0.0)
        + (10.0 if both_in_finish and not is_match_finished else 0.0),
    )
    pillar_suspense = round(50.0 * (1.0 - shrinkage) + raw_susp * shrinkage, 1)

    dual_dbl = float(live.get("dual_double_leg_pct", 45.0))
    third_co = float(live.get("third_dart_checkout_pct", 25.0))
    pillar_leg_drama = round(
        min(
            100.0,
            0.45 * min(100.0, dual_dbl * 1.75)
            + 0.25 * min(100.0, third_co * 2.3)
            + 0.15 * min(100.0, set_deciders * 28.0)
            + 0.15 * min(100.0, (rebreaks / n_legs) * 450.0),
        ),
        1,
    )

    avg1 = float(live.get("player1_avg", 94.0))
    avg2 = float(live.get("player2_avg", 94.0))
    parity_avg = 0.60 * min(avg1, avg2) + 0.40 * max(avg1, avg2)
    last3_avg = float(live.get("last_3_legs_avg", parity_avg))
    momentum_delta = last3_avg - parity_avg
    rate_180 = float(live.get("total_180s", 0)) / n_legs
    pillar_quality = round(
        min(
            100.0,
            max(
                0.0,
                0.62 * min(100.0, max(0.0, (parity_avg - 83.0) / 19.5 * 100.0))
                + 0.23 * min(100.0, rate_180 / 0.70 * 100.0)
                + 0.15 * min(100.0, max(0.0, 55.0 + momentum_delta * 6.0)),
            ),
        ),
        1,
    )

    pillar_highlights = round(
        min(
            100.0,
            (55.0 if int(live.get("nine_darters", 0)) > 0 else 0.0)
            + min(40.0, int(live.get("clutch_ton_checkouts", 0)) * 18.0)
            + min(25.0, int(live.get("ton_plus_checkouts", 0)) * 8.0),
        ),
        1,
    )

    stage_order = int(live.get("stage_order", 2))
    stage_pts = {6: 35.0, 5: 27.0, 4: 20.0, 3: 14.0, 2: 8.0, 1: 4.0}.get(stage_order, 8.0)
    pillar_prestige = round(min(100.0, 65.0 + stage_pts), 1)

    running_score = (
        0.35 * pillar_suspense
        + 0.20 * pillar_leg_drama
        + 0.25 * pillar_quality
        + 0.20 * pillar_highlights
    )
    live_watch_now_score = round(
        0.45 * running_score + 0.35 * live_leverage_score + 0.20 * pillar_prestige,
        1,
    )

    return {
        "sets_p1": s1,
        "sets_p2": s2,
        "legs_p1": l1,
        "legs_p2": l2,
        "total_legs_played": len(legs),
        "sets_to_win": sets_to_win,
        "parity_avg": round(parity_avg, 2),
        "momentum_delta": round(momentum_delta, 2),
        "live_leverage": round(live_leverage_score, 1),
        "live_watch_now_score": live_watch_now_score,
        "alerts": alerts,
        "is_deciding_set": is_dec_set_now,
        "pillars": {
            "Spannung & Live-Leverage": pillar_suspense,
            "Leg-Intensitaet": pillar_leg_drama,
            "Niveau & Momentum": pillar_quality,
            "Highlights & Clutch": pillar_highlights,
            "WM-Prestige": pillar_prestige,
        },
        "curve_df": pl.DataFrame(curve_rows),
    }


def score_wm_set_match(
    m: dict[str, Any],
    player_avg_lookup: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Bewertet ein abgeschlossenes WM-Match im echten Satzmodus (inkl. Satz-Legs, Tie-Break, Sudden Death & GEI)."""
    s1, s2 = int(m["sets_p1"]), int(m["sets_p2"])
    w_s, l_s = max(s1, s2), min(s1, s2)
    best_of = int(m.get("best_of_sets", 5))
    sets_to_win = (best_of // 2) + 1
    set_leg_scores: list[list[int]] = m.get("set_leg_scores", [])
    total_legs = int(m.get("total_legs", sum(a + b for a, b in set_leg_scores) or (s1 + s2) * 4))
    set_deciders = int(m.get("set_deciders", sum(1 for a, b in set_leg_scores if a >= 2 and b >= 2)))
    is_tiebreak = bool(m.get("deciding_set_tiebreak", False))
    is_sudden_death = bool(m.get("is_sudden_death", False))

    # Satz-fuer-Satz Verlauf: GEI-Win-Prob-Swings, Fuehrungswechsel & Comeback-Tiefe
    cur_s1, cur_s2 = 0, 0
    prev_wp = 0.5
    gei_sets = 0.0
    max_comeback_sets = 0
    lead_changes = 0
    prev_sign = 0
    winner_side = 1 if s1 > s2 else 2

    for a, b in set_leg_scores:
        if a > b:
            cur_s1 += 1
        else:
            cur_s2 += 1
        wp = match_win_prob_sets(cur_s1, cur_s2, 0, 0, sets_to_win, 0.5)
        gei_sets += abs(wp - prev_wp)
        prev_wp = wp
        sign = 1 if cur_s1 > cur_s2 else (-1 if cur_s2 > cur_s1 else 0)
        if sign != 0 and prev_sign != 0 and sign != prev_sign:
            lead_changes += 1
        if sign != 0:
            prev_sign = sign
        deficit = (cur_s2 - cur_s1) if winner_side == 1 else (cur_s1 - cur_s2)
        max_comeback_sets = max(max_comeback_sets, deficit)

    # Fallback-Averages aus echten 2026er PDC-Saisondaten falls Match-Average im HTML nicht dabei steht
    lookup = player_avg_lookup or {}
    avg1 = float(m.get("avg_p1") or lookup.get(m["player1"].lower(), 92.5))
    avg2 = float(m.get("avg_p2") or lookup.get(m["player2"].lower(), 91.5))
    parity_avg = 0.60 * min(avg1, avg2) + 0.40 * max(avg1, avg2)

    # Upset-Faktor (Ungesetzter schlaegt Top-Seed!)
    seed1 = m.get("player1_seed")
    seed2 = m.get("player2_seed")
    upset_bonus = 0.0
    if winner_side == 1 and seed2 is not None and (seed1 is None or seed1 > seed2 + 8):
        upset_bonus = 14.0 if seed2 <= 8 else (9.0 if seed2 <= 16 else 5.0)
    elif winner_side == 2 and seed1 is not None and (seed2 is None or seed2 > seed1 + 8):
        upset_bonus = 14.0 if seed1 <= 8 else (9.0 if seed1 <= 16 else 5.0)

    set_closeness = max(0.0, min(1.0, 1.0 - (w_s - l_s - 1) / max(1.0, w_s - 1)))

    # 1) Spannung & Satz-Verlauf (0..100)
    p_susp = min(
        100.0,
        30.0 * (set_closeness**1.35)
        + (16.0 if (w_s - l_s) == 1 else 0.0)
        + (14.0 if is_tiebreak else 0.0)
        + (14.0 if is_sudden_death else 0.0)
        + (16.0 if m.get("both_match_darts") else 0.0)
        + min(16.0, gei_sets * 10.5)
        + min(12.0, max_comeback_sets * 5.0 + lead_changes * 4.0)
        + min(8.0, max(0.0, (total_legs - 11) * 0.5)),
    )

    # 2) Satz- & Leg-Intensitaet (Anteil 3:2-Satz-Decider & Legs pro Satz!)
    n_sets_played = max(1, s1 + s2)
    legs_per_set = total_legs / n_sets_played
    set_decider_ratio = set_deciders / n_sets_played
    p_leg = min(
        100.0,
        55.0 * min(1.0, set_decider_ratio * 1.45)
        + 45.0 * min(1.0, max(0.0, (legs_per_set - 3.0) / 1.8)),
    )

    # 3) Spielniveau (Parity-Average & Spieler-Kaliber)
    p_qual = min(100.0, max(0.0, (parity_avg - 82.0) / 20.0 * 100.0))

    # 4) Drama-Highlights (Sudden Death, Tiebreak, Upset, Comeback, 100+ Finishes)
    p_high = min(
        100.0,
        (45.0 if is_sudden_death else (24.0 if is_tiebreak else 0.0))
        + upset_bonus * 2.2
        + min(25.0, max_comeback_sets * 12.0)
        + min(30.0, int(m.get("ton_plus_co", 0)) * 7.0),
    )

    # 5) WM-Prestige nach Runde
    stage_pts = {7: 35.0, 6: 30.0, 5: 24.0, 4: 18.0, 3: 13.0, 2: 8.0, 1: 4.0}.get(int(m.get("stage_order", 1)), 6.0)
    p_pres = min(100.0, 65.0 + stage_pts)

    score = round(0.38 * p_susp + 0.22 * p_leg + 0.15 * p_qual + 0.12 * p_high + 0.13 * p_pres, 1)
    set_scores_str = ", ".join(f"{a}:{b}" for a, b in set_leg_scores)
    return {
        "match_id": m["match_id"],
        "round": m.get("round", "1. Runde"),
        "match_label": f"{m['player1']} {s1}:{s2} {m['player2']}",
        "player1": m["player1"],
        "player2": m["player2"],
        "sets_p1": s1,
        "sets_p2": s2,
        "set_scores_str": set_scores_str,
        "format": f"Bo{best_of} Sets",
        "total_legs": total_legs,
        "set_deciders": set_deciders,
        "avg_p1": round(avg1, 2),
        "avg_p2": round(avg2, 2),
        "parity_avg": round(parity_avg, 2),
        "tiebreak": is_tiebreak,
        "sudden_death": is_sudden_death,
        "comeback_sets": max_comeback_sets,
        "upset": upset_bonus > 0,
        "match_score": score,
        "pillar_suspense": round(p_susp, 1),
        "pillar_leg_drama": round(p_leg, 1),
        "pillar_quality": round(p_qual, 1),
        "pillar_highlights": round(p_high, 1),
        "pillar_prestige": round(p_pres, 1),
        "set_leg_scores": set_leg_scores,
        "best_of_sets": best_of,
    }


def compute_wm_session_scores(
    data: dict[str, Any],
    player_avg_lookup: dict[str, float] | None = None,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Berechnet pro WM-2027-Session den Session Score (Durchschnitt der Match-Rankings)."""
    session_rows: list[dict[str, Any]] = []
    all_matches_rows: list[dict[str, Any]] = []

    for sess in data.get("sessions", []):
        scored_matches = [score_wm_set_match(m, player_avg_lookup) for m in sess.get("matches", [])]
        if not scored_matches:
            continue
        scores = [sm["match_score"] for sm in scored_matches]
        best_m = max(scored_matches, key=lambda x: x["match_score"])
        session_rows.append(
            {
                "session_id": sess["session_id"],
                "date": sess["date"],
                "session_name": sess["session_name"],
                "round": sess["round"],
                "matches_count": len(scored_matches),
                "session_score": round(sum(scores) / len(scores), 1),
                "best_match_score": best_m["match_score"],
                "best_match": best_m["match_label"],
                "total_legs": sum(sm["total_legs"] for sm in scored_matches),
                "decider_sets": sum(sm["set_deciders"] for sm in scored_matches),
            }
        )
        for sm in scored_matches:
            all_matches_rows.append(
                {
                    "session_id": sess["session_id"],
                    "session_name": sess["session_name"],
                    "date": sess["date"],
                    **{k: v for k, v in sm.items() if k != "set_leg_scores"},
                }
            )

    df_sessions = pl.DataFrame(session_rows).sort("session_score", descending=True)
    df_matches = pl.DataFrame(all_matches_rows).sort("match_score", descending=True)
    return df_sessions, df_matches
