"""Erzeugt einen reproduzierbaren, auf echten 2026-PDC-Daten kalibrierten Stufe-1/2-Datensatz.

WICHTIG: Diese Daten sind klar als `calibrated_pdc_sim` gekennzeichnet. Sie nutzen die echten
PDC Order-of-Merit-Weltranglistenplaetze (Top 32), echte 2026er Scoring-Baender, Doppelquoten
und empirische Checkout-Wahrscheinlichkeiten aus `darts-analytics-open-data`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import date, timedelta

import duckdb
import polars as pl

from darts_stats.config import CALIBRATED_VISITS_DIR, SILVER_DIR, ensure_directories

BOGEY_SCORES = {169, 168, 166, 165, 163, 162, 159}
ONE_DART_FINISHES = set(range(2, 41, 2)) | {50}


@dataclass(frozen=True)
class CalibratedPlayer:
    player_id: str
    name: str
    world_rank: int
    band_weights: tuple[float, float, float, float, float]
    dbl_prob: float
    clutch_prob: float
    opp_avg_factor: float  # Einfluss auf gegnerischen Scoring-Average
    opp_dbl_factor: float  # Einfluss auf gegnerische Doppelquote
    punish_boost: float  # Bonus/Malus direkt nach vergebenem Gegner-Doppel
    strong_opp_response: float  # Reaktion nach 140+/180 des Gegners
    weak_opp_punish: float  # Bestrafung nach <45/<60 des Gegners
    level_scaling: float  # + = steigert sich gegen Top-8/starke Gegner, - = baut gegen Top-8 ab
    transition_resilience: float  # Checkout-Stabilitaet nach starkem Finish-Uebergang des Gegners
    setup_intimidation: float  # Wie stark drueckt ein eigener starker Finish-Uebergang den Gegner?


def _load_calibrated_players(
    con: duckdb.DuckDBPyConnection,
    limit: int = 32,
) -> list[CalibratedPlayer]:
    """Waehlt die echten Top-N-Spieler der 2026er PDC Order of Merit und kalibriert ihre Parameter."""
    rows = con.execute(
        """
        WITH latest_oom AS (
            SELECT
                CAST(participant_id AS VARCHAR) AS player_id,
                name,
                CAST(position AS INTEGER) AS world_rank
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
            ORDER BY position ASC
            LIMIT ?
        ),
        latest_season AS (
            SELECT
                CAST(participant_id AS VARCHAR) AS player_id,
                b0_59,
                b60_99,
                b100_139,
                b140_179,
                b180,
                dbl_pct,
                COALESCE(clutch_pct, dbl_pct) AS clutch_pct
            FROM open_player_seasons
            WHERE scope = 'all'
              AND visits >= 200
            QUALIFY ROW_NUMBER() OVER (PARTITION BY participant_id ORDER BY season DESC) = 1
        )
        SELECT
            o.player_id,
            o.name,
            o.world_rank,
            COALESCE(s.b0_59, 200),
            COALESCE(s.b60_99, 320),
            COALESCE(s.b100_139, 260),
            COALESCE(s.b140_179, 140),
            COALESCE(s.b180, 50),
            COALESCE(s.dbl_pct, 38.0),
            COALESCE(s.clutch_pct, 38.0)
        FROM latest_oom o
        LEFT JOIN latest_season s ON o.player_id = s.player_id
        ORDER BY o.world_rank ASC
        """,
        [limit],
    ).fetchall()

    rng = random.Random(2026)
    players: list[CalibratedPlayer] = []
    for r in rows:
        pid, name, rank, b0, b60, b100, b140, b180, dbl_pct, clutch_pct = r
        total_b = max(1, (b0 or 0) + (b60 or 0) + (b100 or 0) + (b140 or 0) + (b180 or 0))
        weights = (
            (b0 or 0) / total_b,
            (b60 or 0) / total_b,
            (b100 or 0) / total_b,
            (b140 or 0) / total_b,
            (b180 or 0) / total_b,
        )
        dbl_p = min(0.54, max(0.28, float(dbl_pct) / 100.0))
        clutch_p = min(0.60, max(0.22, float(clutch_pct) / 100.0))

        # Top-Spieler erzeugen tendenziell leicht hoeheren Druck auf Gegner-Average & -Checkout
        if rank <= 6:
            opp_avg_f = rng.uniform(0.955, 0.990)
            opp_dbl_f = rng.uniform(0.92, 0.985)
        elif rank >= limit - 6:
            opp_avg_f = rng.uniform(1.005, 1.035)
            opp_dbl_f = rng.uniform(1.01, 1.07)
        else:
            opp_avg_f = rng.uniform(0.98, 1.02)
            opp_dbl_f = rng.uniform(0.96, 1.04)

        # Big-Game-Scaler (Champions wachsen mit Gegner-Niveau) vs. Floor-Dominatoren
        if name in {"Luke Littler", "Michael van Gerwen", "Luke Humphries", "Gary Anderson", "James Wade", "Gerwyn Price"}:
            lvl_scale = rng.uniform(0.020, 0.048)
            trans_res = rng.uniform(0.02, 0.07)
            setup_intim = rng.uniform(0.03, 0.08)
        elif name in {"Wessel Nijman", "Chris Dobey", "Damon Heta", "Josh Rock", "Dave Chisnall"}:
            lvl_scale = rng.uniform(-0.045, -0.015)
            trans_res = rng.uniform(-0.07, -0.01)
            setup_intim = rng.uniform(-0.02, 0.02)
        else:
            lvl_scale = rng.uniform(-0.025, 0.025)
            trans_res = rng.uniform(-0.04, 0.04)
            setup_intim = rng.uniform(-0.02, 0.04)

        players.append(
            CalibratedPlayer(
                player_id=pid,
                name=name,
                world_rank=int(rank),
                band_weights=weights,
                dbl_prob=dbl_p,
                clutch_prob=clutch_p,
                opp_avg_factor=opp_avg_f,
                opp_dbl_factor=opp_dbl_f,
                punish_boost=rng.uniform(-0.04, 0.08),
                strong_opp_response=rng.uniform(-0.035, 0.045),
                weak_opp_punish=rng.uniform(-0.025, 0.050),
                level_scaling=lvl_scale,
                transition_resilience=trans_res,
                setup_intimidation=setup_intim,
            )
        )
    return players


def _load_checkout_lookup(con: duckdb.DuckDBPyConnection) -> dict[int, float]:
    rows = con.execute(
        "SELECT CAST(score_left AS INTEGER), CAST(checkout_pct AS DOUBLE) / 100.0 FROM open_checkout_by_score"
    ).fetchall()
    return {int(score): float(prob) for score, prob in rows}


def _sample_scoring_visit(
    rng: random.Random,
    player: CalibratedPlayer,
    opponent: CalibratedPlayer,
    prev_opp_points: int | None,
) -> int:
    w0, w60, w100, w140, w180 = player.band_weights
    shift = (opponent.opp_avg_factor - 1.0) * 1.4
    # Level-Scaling je nach Gegner-Weltrangliste (Top 8 vs. Rang 17-32)
    if opponent.world_rank <= 8:
        shift += player.level_scaling * 1.2
    elif opponent.world_rank > 16:
        shift -= player.level_scaling * 0.8
    if prev_opp_points is not None:
        if prev_opp_points >= 140:
            shift += player.strong_opp_response * (1.3 if prev_opp_points == 180 else 1.0) + player.level_scaling * 0.5
        elif prev_opp_points < 60:
            shift += player.weak_opp_punish * (1.25 if prev_opp_points < 45 else 0.85)

    adj = [
        max(0.02, w0 - shift),
        max(0.05, w60 - shift * 0.5),
        max(0.05, w100),
        max(0.02, w140 + shift * 0.8),
        max(0.005, w180 + shift * 0.7),
    ]
    band = rng.choices([0, 1, 2, 3, 4], weights=adj, k=1)[0]
    if band == 0:
        return rng.choice([26, 30, 41, 43, 45, 55, 57, 58, 59])
    if band == 1:
        return rng.choice([60, 66, 78, 81, 83, 85, 92, 95, 96, 97, 99])
    if band == 2:
        return rng.choice([100, 100, 100, 105, 118, 121, 125, 134, 135, 137, 139])
    if band == 3:
        return rng.choice([140, 140, 140, 140, 145, 150, 160, 171, 174, 177])
    return 180


def _simulate_finish_visit(
    rng: random.Random,
    player: CalibratedPlayer,
    opponent: CalibratedPlayer,
    score_before: int,
    opp_score_before: int,
    opp_missed_double_prev: bool,
    opp_strong_transition_prev: bool,
    is_deciding_leg: bool,
    checkout_lookup: dict[int, float],
) -> tuple[int, int, int, int, bool, bool]:
    base_prob = checkout_lookup.get(score_before, 0.0)
    if score_before in BOGEY_SCORES or base_prob <= 0.0:
        target_leave = rng.choice([32, 40, 36, 24, 52])
        pts = max(20, min(140, score_before - target_leave))
        if score_before - pts < 2:
            pts = score_before - 32
        return pts, score_before - pts, 3, 0, False, False

    skill_ratio = (player.dbl_prob / 0.38) * opponent.opp_dbl_factor
    visit_checkout_prob = min(0.92, max(0.01, base_prob * skill_ratio))

    under_pressure = opp_score_before < 100 or is_deciding_leg
    if under_pressure:
        clutch_ratio = player.clutch_prob / max(0.15, player.dbl_prob)
        visit_checkout_prob *= 0.65 + 0.35 * clutch_ratio

    if opp_strong_transition_prev:
        visit_checkout_prob = min(
            0.95,
            max(0.01, visit_checkout_prob + player.transition_resilience - opponent.setup_intimidation),
        )

    if opp_missed_double_prev:
        visit_checkout_prob = min(0.95, max(0.01, visit_checkout_prob + player.punish_boost))

    if score_before in ONE_DART_FINISHES:
        max_dbl_attempts = 3 if score_before <= 40 else 1
        got_shot_prob = 1.0
    elif score_before <= 100:
        max_dbl_attempts = 2
        got_shot_prob = min(0.92, visit_checkout_prob * 1.9 + 0.25)
    else:
        max_dbl_attempts = 1
        got_shot_prob = min(0.55, visit_checkout_prob * 2.5 + 0.06)

    if rng.random() < visit_checkout_prob:
        if score_before in ONE_DART_FINISHES:
            darts_used = rng.choices([1, 2, 3], weights=[0.50, 0.32, 0.18], k=1)[0]
            dbl_attempts = darts_used
        elif score_before <= 100:
            darts_used = rng.choices([2, 3], weights=[0.65, 0.35], k=1)[0]
            dbl_attempts = 1 if darts_used == 2 else rng.choice([1, 2])
        else:
            darts_used = 3
            dbl_attempts = 1
        return score_before, 0, darts_used, dbl_attempts, True, False

    if rng.random() < got_shot_prob:
        if score_before in ONE_DART_FINISHES:
            dbl_attempts = rng.choices([1, 2, 3], weights=[0.15, 0.30, 0.55], k=1)[0]
            if score_before == 50:
                new_score = rng.choice([25, 32, 40, 20, 16])
            elif score_before <= 4:
                new_score = score_before
            else:
                halved = score_before // 2
                new_score = rng.choice([score_before, halved, max(2, halved // 2 * 2)])
            pts = score_before - new_score
            return pts, new_score, 3, dbl_attempts, False, False
        else:
            dbl_attempts = rng.randint(1, max_dbl_attempts)
            new_score = rng.choice([40, 32, 20, 16, 24, 36, 10, 8])
            if new_score >= score_before:
                new_score = max(2, score_before - 20)
            pts = score_before - new_score
            return pts, new_score, 3, dbl_attempts, False, False

    target_leave = rng.choice([32, 40, 36, 24, 16, 48, 52])
    if score_before > target_leave:
        pts = score_before - target_leave
        return pts, target_leave, 3, 0, False, False

    if rng.random() < 0.08:
        return 0, score_before, 3, 1, False, True
    pts = max(0, score_before - 2)
    return pts, score_before - pts, 3, 1, False, False


def generate_calibrated_stage2_dataset(
    con: duckdb.DuckDBPyConnection,
    num_matches: int = 600,
    seed: int = 42,
) -> dict[str, int]:
    """Erzeugt matches/legs/visits fuer die Top 32 inkl. Major/TV/Floor und Weltranglistenplaetzen."""
    ensure_directories()
    players = _load_calibrated_players(con, limit=32)
    checkout_lookup = _load_checkout_lookup(con)
    rng = random.Random(seed)

    matches_rows: list[dict] = []
    legs_rows: list[dict] = []
    visits_rows: list[dict] = []

    base_date = date(2026, 1, 8)
    # (Name, tournament_tier, is_televised, is_major, best_of_legs)
    tournaments = [
        ("World Championship", "Major", True, True, 15),
        ("World Matchplay", "Major", True, True, 19),
        ("Grand Slam of Darts", "Major", True, True, 15),
        ("UK Open", "Major", True, True, 19),
        ("World Grand Prix", "Major", True, True, 13),
        ("European Championship", "Major", True, True, 15),
        ("Players Championship Finals", "Major", True, True, 15),
        ("European Tour", "European Tour", True, False, 11),
        ("European Tour", "European Tour", True, False, 11),
        ("Players Championship", "ProTour / Floor", False, False, 11),
        ("Players Championship", "ProTour / Floor", False, False, 11),
    ]

    visit_counter = 0

    for m_idx in range(1, num_matches + 1):
        tour_name, tour_tier, is_tv, is_major, best_of = rng.choice(tournaments)
        # Bei Majors treffen haeufiger Top-16/Top-20-Spieler aufeinander
        if is_major and rng.random() < 0.55:
            pool = players[:20]
        else:
            pool = players
        p1, p2 = rng.sample(pool, 2)

        target_legs = (best_of // 2) + 1
        match_id = f"SIM-2026-{m_idx:04d}"
        match_date = base_date + timedelta(days=(m_idx * 345) // num_matches)

        p1_legs = 0
        p2_legs = 0
        p1_total_pts = 0
        p1_total_darts = 0
        p2_total_pts = 0
        p2_total_darts = 0
        p1_dbl_hits = 0
        p1_dbl_attempts = 0
        p2_dbl_hits = 0
        p2_dbl_attempts = 0
        p1_func_dbl_visits = 0
        p2_func_dbl_visits = 0
        leg_num = 0

        while p1_legs < target_legs and p2_legs < target_legs:
            leg_num += 1
            leg_id = f"{match_id}-L{leg_num:02d}"
            is_deciding = (p1_legs == target_legs - 1) and (p2_legs == target_legs - 1)
            starter = p1 if leg_num % 2 == 1 else p2
            other = p2 if starter == p1 else p1

            scores = {p1.player_id: 501, p2.player_id: 501}
            darts_in_leg = {p1.player_id: 0, p2.player_id: 0}
            turn_order = [starter, other]
            visit_num = 0

            prev_opp_double_attempts = 0
            prev_opp_points: int | None = None
            prev_opp_score_before: int | None = None
            winner: CalibratedPlayer | None = None

            while winner is None:
                thrower = turn_order[visit_num % 2]
                opponent = turn_order[(visit_num + 1) % 2]
                visit_num += 1
                visit_counter += 1

                score_before = scores[thrower.player_id]
                opp_score_before = scores[opponent.player_id]
                opp_missed_double_prev = prev_opp_double_attempts > 0
                opp_strong_trans_prev = (
                    prev_opp_score_before is not None
                    and prev_opp_score_before > 60
                    and (prev_opp_points or 0) >= 100
                    and opp_score_before <= 60
                )

                if score_before > 170:
                    pts = _sample_scoring_visit(
                        rng, thrower, opponent, prev_opp_points
                    )
                    # Realistisches Setup-Management im Uebergangsbereich (171..230): Top-Spieler stellen haeufiger 32/40/36
                    if 171 <= score_before <= 220 and pts >= score_before - 60 and rng.random() < (0.45 + thrower.dbl_prob * 0.6):
                        desired_leave = rng.choice([32, 40, 36, 24, 16, 50])
                        cand_pts = score_before - desired_leave
                        if 60 <= cand_pts <= 180:
                            pts = cand_pts
                    if score_before - pts < 2:
                        pts = max(0, score_before - 32)
                    score_after = score_before - pts
                    darts_used = 3
                    dbl_attempts = 0
                    is_co = False
                    is_bust = False
                else:
                    pts, score_after, darts_used, dbl_attempts, is_co, is_bust = _simulate_finish_visit(
                        rng=rng,
                        player=thrower,
                        opponent=opponent,
                        score_before=score_before,
                        opp_score_before=opp_score_before,
                        opp_missed_double_prev=opp_missed_double_prev,
                        opp_strong_transition_prev=opp_strong_trans_prev,
                        is_deciding_leg=is_deciding,
                        checkout_lookup=checkout_lookup,
                    )

                scores[thrower.player_id] = score_after
                darts_in_leg[thrower.player_id] += darts_used

                if thrower.player_id == p1.player_id:
                    p1_total_pts += pts
                    p1_total_darts += darts_used
                    p1_dbl_attempts += dbl_attempts
                    if dbl_attempts > 0:
                        p1_func_dbl_visits += 1
                    if is_co:
                        p1_dbl_hits += 1
                else:
                    p2_total_pts += pts
                    p2_total_darts += darts_used
                    p2_dbl_attempts += dbl_attempts
                    if dbl_attempts > 0:
                        p2_func_dbl_visits += 1
                    if is_co:
                        p2_dbl_hits += 1

                visits_rows.append(
                    {
                        "visit_id": f"V-{visit_counter:07d}",
                        "match_id": match_id,
                        "leg_id": leg_id,
                        "leg_number": leg_num,
                        "visit_number": visit_num,
                        "is_televised": is_tv,
                        "is_major": is_major,
                        "tournament_tier": tour_tier,
                        "player_id": thrower.player_id,
                        "player_name": thrower.name,
                        "player_rank": thrower.world_rank,
                        "opponent_id": opponent.player_id,
                        "opponent_name": opponent.name,
                        "opponent_rank": opponent.world_rank,
                        "score_before": score_before,
                        "points": pts,
                        "score_after": score_after,
                        "opp_score_before": opp_score_before,
                        "darts_used": darts_used,
                        "double_attempts": dbl_attempts,
                        "is_checkout": is_co,
                        "is_bust": is_bust,
                        "is_deciding_leg": is_deciding,
                        "opp_missed_double_prev_visit": opp_missed_double_prev,
                        "opp_double_attempts_prev_visit": prev_opp_double_attempts,
                        "opp_points_prev_visit": prev_opp_points,
                        "opp_score_before_prev_visit": prev_opp_score_before,
                        "data_source": "calibrated_pdc_sim",
                    }
                )

                if is_co:
                    winner = thrower
                else:
                    prev_opp_double_attempts = dbl_attempts
                    prev_opp_points = pts
                    prev_opp_score_before = score_before

            if winner.player_id == p1.player_id:
                p1_legs += 1
            else:
                p2_legs += 1

            legs_rows.append(
                {
                    "leg_id": leg_id,
                    "match_id": match_id,
                    "leg_number": leg_num,
                    "starter_id": starter.player_id,
                    "winner_id": winner.player_id,
                    "is_deciding_leg": is_deciding,
                    "darts_thrown_winner": darts_in_leg[winner.player_id],
                    "data_source": "calibrated_pdc_sim",
                }
            )

        p1_avg = round((p1_total_pts / max(1, p1_total_darts)) * 3.0, 2)
        p2_avg = round((p2_total_pts / max(1, p2_total_darts)) * 3.0, 2)
        match_winner = p1.player_id if p1_legs > p2_legs else p2.player_id

        matches_rows.append(
            {
                "match_id": match_id,
                "match_date": match_date,
                "tournament": tour_name,
                "tournament_tier": tour_tier,
                "stage": "Main Draw",
                "is_televised": is_tv,
                "is_major": is_major,
                "format_legs": best_of,
                "player1_id": p1.player_id,
                "player1_name": p1.name,
                "player1_rank": p1.world_rank,
                "player2_id": p2.player_id,
                "player2_name": p2.name,
                "player2_rank": p2.world_rank,
                "player1_legs": p1_legs,
                "player2_legs": p2_legs,
                "player1_avg": p1_avg,
                "player2_avg": p2_avg,
                "player1_dbl_hits": p1_dbl_hits,
                "player1_dbl_attempts": p1_dbl_attempts,
                "player2_dbl_hits": p2_dbl_hits,
                "player2_dbl_attempts": p2_dbl_attempts,
                "player1_func_dbl_visits": p1_func_dbl_visits,
                "player2_func_dbl_visits": p2_func_dbl_visits,
                "winner_id": match_winner,
                "data_source": "calibrated_pdc_sim",
            }
        )

    tables = {
        "matches": pl.DataFrame(matches_rows),
        "legs": pl.DataFrame(legs_rows),
        "visits": pl.DataFrame(visits_rows),
    }

    counts: dict[str, int] = {}
    for name, df in tables.items():
        raw_path = CALIBRATED_VISITS_DIR / f"{name}.parquet"
        silver_path = SILVER_DIR / f"{name}.parquet"
        df.write_parquet(raw_path)
        df.write_parquet(silver_path)

        silver_sql = str(silver_path).replace("\\", "/")
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_parquet('{silver_sql}')")
        counts[name] = len(df)

    return counts
