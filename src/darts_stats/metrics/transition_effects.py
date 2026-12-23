"""Stufe 2 (Visit-Level): Finish-Transition-Psychologie & Setup-Schock-Effekte.

Analysiert den Uebergang in den Finishbereich (Transition Shot: Start z. B. > 130 oder > 170,
starke Aufnahme >= 100 Punkte direkt auf ein gefährliches Finish <= 60 bzw. <= 40/50):

1. **Shock-Pressure Resilienz (Gegner macht starken Uebergang -> Meine Checkout-Quote danach):**
   Wie stabil checke ich, wenn der Gegner sich unmittelbar vor meinem Wurf aus der Distanz
   ploetzlich mit einem starken Setup direkt auf ein Finish stellt?
2. **Setup-Schock / Einschuechterungs-Effekt (Ich mache starken Uebergang -> Gegner-Checkout danach):**
   Wie stark druecke ich die Checkout-Quote des Gegners nach unten, wenn ich mich direkt vor
   seinem Finish-Versuch mit einer starken Aufnahme in den Finishbereich stelle?
3. **Bonus – Eigener Flow-Checkout & Transition-Architekt-Quote:**
   - Checke ich in der naechsten Aufnahme besser, wenn ich mir mein Finish zuvor selbst mit
     einem starken Uebergang (>= 100 Pkt.) gestellt habe ('Flow-Checkout')?
   - Wie oft gelingt aus der Setup-Zone (171–240) in einer Aufnahme direkt der Sprung auf ein
     sauberes 1-Dart-Doppel (<= 40 gerade oder 50)?
"""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import visit_scope_where


def checkout_after_opponent_transition(
    con: duckdb.DuckDBPyConnection,
    min_transition_points: int = 100,
    max_leave_score: int = 60,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_shock_visits: int = 5,
    min_matches: int = 1,
) -> pl.DataFrame:
    """1) Meine Functional & Classic Doppelquote direkt nach einem starken Finish-Uebergang des Gegners."""
    where_sql = visit_scope_where(tournament_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        WITH tagged AS (
            SELECT
                match_id,
                player_id,
                player_name,
                player_rank,
                double_attempts,
                is_checkout,
                (
                    opp_score_before_prev_visit IS NOT NULL
                    AND opp_score_before_prev_visit > ?
                    AND opp_points_prev_visit >= ?
                    AND opp_score_before <= ?
                ) AS opp_strong_transition
            FROM visits
            WHERE {where_sql}
              AND double_attempts > 0
        )
        SELECT
            player_id,
            player_name,
            MIN(player_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN opp_strong_transition THEN 1 ELSE 0 END) AS shock_double_visits,
            SUM(CASE WHEN opp_strong_transition AND is_checkout THEN 1 ELSE 0 END) AS shock_checkouts,
            ROUND(
                100.0 * SUM(CASE WHEN opp_strong_transition AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN opp_strong_transition THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_after_opp_transition_pct,
            SUM(CASE WHEN NOT opp_strong_transition THEN 1 ELSE 0 END) AS baseline_double_visits,
            ROUND(
                100.0 * SUM(CASE WHEN NOT opp_strong_transition AND is_checkout THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN NOT opp_strong_transition THEN 1 ELSE 0 END), 0),
                2
            ) AS func_dbl_baseline_pct,
            ROUND(
                (100.0 * SUM(CASE WHEN opp_strong_transition AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN opp_strong_transition THEN 1 ELSE 0 END), 0))
                -
                (100.0 * SUM(CASE WHEN NOT opp_strong_transition AND is_checkout THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN NOT opp_strong_transition THEN 1 ELSE 0 END), 0)),
                2
            ) AS transition_resilience_delta_pp
        FROM tagged
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN opp_strong_transition THEN 1 ELSE 0 END) >= ?
        ORDER BY transition_resilience_delta_pp DESC
        """,
        [max_leave_score, min_transition_points, max_leave_score, min_matches, min_shock_visits],
    )


def opponent_checkout_after_my_transition(
    con: duckdb.DuckDBPyConnection,
    min_transition_points: int = 100,
    max_leave_score: int = 60,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_induced_visits: int = 5,
    min_matches: int = 1,
) -> pl.DataFrame:
    """2) Gegner-Checkout-Quote direkt nachdem ICH einen starken Uebergang in den Finishbereich gespielt habe.

    Hinweis zur Perspektive: Wir betrachten die Doppel-Aufnahmen des GEGNERS (`v.opponent_id` ist dann
    unser betrachteter Spieler A, der in `t-1` den starken Transition-Shot gespielt hat!).
    Negatives `opp_checkout_drop_pp` => Gegner verkrampft / checkt schlechter nach meinem starken Setup!
    """
    # Filterung: `player_rank` in der Zeile ist der werfende Gegner -> muss <= max_opp_rank sein!
    clauses = []
    scope = tournament_scope.lower()
    if scope == "majors":
        clauses.append("is_major = TRUE")
    elif scope == "tv":
        clauses.append("is_televised = TRUE")
    elif scope == "floor":
        clauses.append("is_televised = FALSE")
    else:
        clauses.append("1 = 1")
    if max_opp_rank is not None:
        clauses.append(f"player_rank <= {int(max_opp_rank)}")
    where_sql = " AND ".join(clauses)

    return query_pl(
        con,
        f"""
        WITH opp_throws AS (
            SELECT
                match_id,
                -- Der Spieler, der den Transition-Druck ERZEUGT hat, ist in dieser Aufnahme `opponent_id`!
                opponent_id AS player_id,
                opponent_name AS player_name,
                opponent_rank AS world_rank,
                double_attempts AS opp_double_attempts,
                is_checkout AS opp_checked_out,
                (
                    opp_score_before_prev_visit IS NOT NULL
                    AND opp_score_before_prev_visit > ?
                    AND opp_points_prev_visit >= ?
                    AND opp_score_before <= ?
                ) AS my_strong_transition_prev
            FROM visits
            WHERE {where_sql}
              AND double_attempts > 0
        )
        SELECT
            player_id,
            player_name,
            MIN(world_rank) AS world_rank,
            COUNT(DISTINCT match_id) AS matches_played,
            SUM(CASE WHEN my_strong_transition_prev THEN 1 ELSE 0 END) AS induced_pressure_visits,
            ROUND(
                100.0 * SUM(CASE WHEN my_strong_transition_prev AND opp_checked_out THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN my_strong_transition_prev THEN 1 ELSE 0 END), 0),
                2
            ) AS opp_func_dbl_after_my_transition_pct,
            SUM(CASE WHEN NOT my_strong_transition_prev THEN 1 ELSE 0 END) AS opp_normal_visits,
            ROUND(
                100.0 * SUM(CASE WHEN NOT my_strong_transition_prev AND opp_checked_out THEN 1 ELSE 0 END)
                / NULLIF(SUM(CASE WHEN NOT my_strong_transition_prev THEN 1 ELSE 0 END), 0),
                2
            ) AS opp_func_dbl_normal_pct,
            ROUND(
                (100.0 * SUM(CASE WHEN my_strong_transition_prev AND opp_checked_out THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN my_strong_transition_prev THEN 1 ELSE 0 END), 0))
                -
                (100.0 * SUM(CASE WHEN NOT my_strong_transition_prev AND opp_checked_out THEN 1 ELSE 0 END)
                 / NULLIF(SUM(CASE WHEN NOT my_strong_transition_prev THEN 1 ELSE 0 END), 0)),
                2
            ) AS opp_checkout_delta_pp
        FROM opp_throws
        GROUP BY player_id, player_name
        HAVING COUNT(DISTINCT match_id) >= ?
           AND SUM(CASE WHEN my_strong_transition_prev THEN 1 ELSE 0 END) >= ?
        ORDER BY opp_checkout_delta_pp ASC
        """,
        [max_leave_score, min_transition_points, max_leave_score, min_matches, min_induced_visits],
    )


def own_flow_checkout_and_setup_architect(
    con: duckdb.DuckDBPyConnection,
    min_transition_points: int = 100,
    max_leave_score: int = 60,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_flow_visits: int = 5,
    min_matches: int = 1,
) -> pl.DataFrame:
    """3) Bonus: Eigene 'Flow-Checkout-Quote' nach eigenem starken Setup + Setup-Architekt-Quote (171-240 -> 1-Dart-Doppel)."""
    where_sql = visit_scope_where(tournament_scope, max_opp_rank)
    return query_pl(
        con,
        f"""
        WITH with_own_prev AS (
            SELECT
                match_id,
                player_id,
                player_name,
                player_rank,
                score_before,
                points,
                score_after,
                double_attempts,
                is_checkout,
                LAG(score_before) OVER (PARTITION BY leg_id, player_id ORDER BY visit_number) AS prev_own_score_before,
                LAG(points) OVER (PARTITION BY leg_id, player_id ORDER BY visit_number) AS prev_own_points
            FROM visits
            WHERE {where_sql}
        ),
        flow_agg AS (
            SELECT
                player_id,
                player_name,
                MIN(player_rank) AS world_rank,
                COUNT(DISTINCT match_id) AS matches_played,
                -- Eigene Doppel-Aufnahmen nach eigenem starken Setup vs. sonstigen Doppel-Aufnahmen
                SUM(
                    CASE
                        WHEN double_attempts > 0
                             AND score_before <= ?
                             AND prev_own_score_before > ?
                             AND prev_own_points >= ?
                        THEN 1 ELSE 0
                    END
                ) AS flow_double_visits,
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN double_attempts > 0
                                 AND score_before <= ?
                                 AND prev_own_score_before > ?
                                 AND prev_own_points >= ?
                                 AND is_checkout
                            THEN 1 ELSE 0
                        END
                    )
                    / NULLIF(
                        SUM(
                            CASE
                                WHEN double_attempts > 0
                                     AND score_before <= ?
                                     AND prev_own_score_before > ?
                                     AND prev_own_points >= ?
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ),
                    2
                ) AS flow_func_dbl_pct,
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN double_attempts > 0
                                 AND NOT (
                                     score_before <= ?
                                     AND COALESCE(prev_own_score_before, 0) > ?
                                     AND COALESCE(prev_own_points, 0) >= ?
                                 )
                                 AND is_checkout
                            THEN 1 ELSE 0
                        END
                    )
                    / NULLIF(
                        SUM(
                            CASE
                                WHEN double_attempts > 0
                                     AND NOT (
                                         score_before <= ?
                                         AND COALESCE(prev_own_score_before, 0) > ?
                                         AND COALESCE(prev_own_points, 0) >= ?
                                     )
                                THEN 1 ELSE 0
                            END
                        ),
                        0
                    ),
                    2
                ) AS non_flow_func_dbl_pct,
                -- Transition-Architekt: Aus 171..240 direkt auf 1-Dart-Finish (<=40 gerade oder 50) stellen
                SUM(CASE WHEN score_before BETWEEN 171 AND 240 THEN 1 ELSE 0 END) AS setup_zone_visits,
                ROUND(
                    100.0 * SUM(
                        CASE
                            WHEN score_before BETWEEN 171 AND 240
                                 AND (score_after = 50 OR (score_after BETWEEN 2 AND 40 AND score_after % 2 = 0))
                            THEN 1 ELSE 0
                        END
                    )
                    / NULLIF(SUM(CASE WHEN score_before BETWEEN 171 AND 240 THEN 1 ELSE 0 END), 0),
                    2
                ) AS prime_leave_architect_pct
            FROM with_own_prev
            GROUP BY player_id, player_name
        )
        SELECT
            *,
            ROUND(flow_func_dbl_pct - non_flow_func_dbl_pct, 2) AS flow_boost_delta_pp
        FROM flow_agg
        WHERE matches_played >= ?
          AND flow_double_visits >= ?
        ORDER BY flow_boost_delta_pp DESC
        """,
        [
            max_leave_score,
            max_leave_score,
            min_transition_points,
            max_leave_score,
            max_leave_score,
            min_transition_points,
            max_leave_score,
            max_leave_score,
            min_transition_points,
            max_leave_score,
            max_leave_score,
            min_transition_points,
            max_leave_score,
            max_leave_score,
            min_transition_points,
            min_matches,
            min_flow_visits,
        ],
    )
