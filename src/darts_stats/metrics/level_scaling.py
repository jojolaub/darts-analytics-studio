"""Stufe 1 & Echte PDC-Daten: Leistungs-Skalierung nach Gegner-Rangliste & Gegner-Average.

Untersucht das Phaenomen 'Spielt ein Spieler mit dem Niveau des Gegners mit?':
1. Eigener Average & eigene Doppelquote aufgeschluesselt nach Gegner-Weltrangliste (Top 8 / 9-16 / 17-32).
2. Eigener Average & eigene Doppelquote nach Tagesform/Match-Average des Gegners (Hot >= 97 / Solid / Cold)
   inkl. Pace-Coupling-Korrelation r(Eigener Avg, Gegner Avg) ('Mitzieher' vs. 'Metronom' vs. 'Frontrunner').
3. 100 % Echte PDC-TV-Daten: Wins Over Expected (%) nach Gegner-Weltranglisten-Tier aus 8.841 TV-Spielen.
"""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl
from darts_stats.metrics._filters import tournament_where_clause


def performance_by_opponent_rank(
    con: duckdb.DuckDBPyConnection,
    tournament_scope: str = "all",
    min_matches_total: int = 5,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Berechnet die eigene Performance je Gegner-Ranglisten-Bucket + Zusammenfassungs-Delta.

    Returns:
        (buckets_df, summary_df)
    """
    scope_cond = tournament_where_clause(tournament_scope)
    base_cte = f"""
        WITH pm AS (
            SELECT
                match_id,
                player1_id AS player_id,
                player1_name AS player_name,
                player1_rank AS world_rank,
                player2_rank AS opp_rank,
                player1_avg AS own_avg,
                player2_avg AS opp_avg,
                player1_dbl_hits AS own_dbl_hits,
                player1_dbl_attempts AS own_dbl_att,
                CASE WHEN winner_id = player1_id THEN 1 ELSE 0 END AS won,
                (player1_legs + player2_legs) AS total_legs
            FROM matches
            WHERE {scope_cond}
            UNION ALL
            SELECT
                match_id,
                player2_id AS player_id,
                player2_name AS player_name,
                player2_rank AS world_rank,
                player1_rank AS opp_rank,
                player2_avg AS own_avg,
                player1_avg AS opp_avg,
                player2_dbl_hits AS own_dbl_hits,
                player2_dbl_attempts AS own_dbl_att,
                CASE WHEN winner_id = player2_id THEN 1 ELSE 0 END AS won,
                (player1_legs + player2_legs) AS total_legs
            FROM matches
            WHERE {scope_cond}
        ),
        bucketed AS (
            SELECT
                *,
                CASE
                    WHEN opp_rank <= 8 THEN '1_vs_Top_8 (1-8)'
                    WHEN opp_rank <= 16 THEN '2_vs_Top_16 (9-16)'
                    ELSE '3_vs_Top_32 (17-32)'
                END AS opp_rank_tier
            FROM pm
        )
    """

    buckets_df = query_pl(
        con,
        base_cte
        + """
        SELECT
            player_id,
            player_name,
            MIN(world_rank) AS world_rank,
            opp_rank_tier,
            COUNT(*) AS matches_in_tier,
            ROUND(SUM(own_avg * total_legs) / NULLIF(SUM(total_legs), 0), 2) AS own_avg,
            ROUND(100.0 * SUM(own_dbl_hits) / NULLIF(SUM(own_dbl_att), 0), 2) AS own_dbl_pct,
            ROUND(100.0 * SUM(won) / COUNT(*), 1) AS win_pct
        FROM bucketed
        GROUP BY player_id, player_name, opp_rank_tier
        ORDER BY MIN(world_rank), opp_rank_tier
        """,
    )

    summary_df = query_pl(
        con,
        base_cte
        + """
        SELECT
            player_id,
            player_name,
            MIN(world_rank) AS world_rank,
            COUNT(*) AS matches_played,
            ROUND(SUM(own_avg * total_legs) / NULLIF(SUM(total_legs), 0), 2) AS overall_own_avg,
            ROUND(
                SUM(CASE WHEN opp_rank <= 8 THEN own_avg * total_legs END)
                / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN total_legs END), 0),
                2
            ) AS avg_vs_top8,
            ROUND(
                SUM(CASE WHEN opp_rank > 16 THEN own_avg * total_legs END)
                / NULLIF(SUM(CASE WHEN opp_rank > 16 THEN total_legs END), 0),
                2
            ) AS avg_vs_rank17_32,
            ROUND(
                (SUM(CASE WHEN opp_rank <= 8 THEN own_avg * total_legs END)
                 / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN total_legs END), 0))
                -
                (SUM(CASE WHEN opp_rank > 16 THEN own_avg * total_legs END)
                 / NULLIF(SUM(CASE WHEN opp_rank > 16 THEN total_legs END), 0)),
                2
            ) AS top8_vs_lower_avg_delta,
            ROUND(
                100.0 * SUM(CASE WHEN opp_rank <= 8 THEN own_dbl_hits END)
                / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN own_dbl_att END), 0),
                2
            ) AS dbl_vs_top8_pct,
            ROUND(
                100.0 * SUM(CASE WHEN opp_rank > 16 THEN own_dbl_hits END)
                / NULLIF(SUM(CASE WHEN opp_rank > 16 THEN own_dbl_att END), 0),
                2
            ) AS dbl_vs_rank17_32_pct,
            ROUND(
                (100.0 * SUM(CASE WHEN opp_rank <= 8 THEN own_dbl_hits END)
                 / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN own_dbl_att END), 0))
                -
                (100.0 * SUM(CASE WHEN opp_rank > 16 THEN own_dbl_hits END)
                 / NULLIF(SUM(CASE WHEN opp_rank > 16 THEN own_dbl_att END), 0)),
                2
            ) AS top8_vs_lower_dbl_delta_pp
        FROM bucketed
        GROUP BY player_id, player_name
        HAVING COUNT(*) >= ?
           AND SUM(CASE WHEN opp_rank <= 8 THEN 1 ELSE 0 END) >= 2
           AND SUM(CASE WHEN opp_rank > 16 THEN 1 ELSE 0 END) >= 2
        ORDER BY top8_vs_lower_avg_delta DESC
        """,
        [min_matches_total],
    )
    return buckets_df, summary_df


def performance_by_opponent_avg(
    con: duckdb.DuckDBPyConnection,
    hot_threshold: float = 96.0,
    cold_threshold: float = 90.0,
    tournament_scope: str = "all",
    max_opp_rank: int | None = None,
    min_matches: int = 5,
) -> pl.DataFrame:
    """Misst, wie sich der eigene Average & die Doppelquote je nach Tages-Average des Gegners veraendern.

    Berechnet zusaetzlich die **Pace-Coupling-Korrelation `r`** zwischen eigenem Match-Average
    und Gegner-Match-Average:
    - `r > +0.20`: 'Mitzieher / Big-Pace-Scaler' (waechst mit starkem Gegner-Tempo mit).
    - `r ~ 0.00`: 'Metronom' (spielt sein Stiefel unabhaengig vom Gegner runter).
    - `r < -0.20`: 'Frontrunner' (glaenzt gegen schwache Gegner, verliert Rhythmus bei Gegenwehr).
    """
    scope_cond = tournament_where_clause(tournament_scope)
    rank_cond = f"AND opp_rank <= {int(max_opp_rank)}" if max_opp_rank is not None else ""

    return query_pl(
        con,
        f"""
        WITH pm AS (
            SELECT
                match_id,
                player1_id AS player_id,
                player1_name AS player_name,
                player1_rank AS world_rank,
                player2_rank AS opp_rank,
                player1_avg AS own_avg,
                player2_avg AS opp_avg,
                player1_dbl_hits AS own_dbl_hits,
                player1_dbl_attempts AS own_dbl_att,
                (player1_legs + player2_legs) AS total_legs
            FROM matches
            WHERE {scope_cond}
            UNION ALL
            SELECT
                match_id,
                player2_id AS player_id,
                player2_name AS player_name,
                player2_rank AS world_rank,
                player1_rank AS opp_rank,
                player2_avg AS own_avg,
                player1_avg AS opp_avg,
                player2_dbl_hits AS own_dbl_hits,
                player2_dbl_attempts AS own_dbl_att,
                (player1_legs + player2_legs) AS total_legs
            FROM matches
            WHERE {scope_cond}
        )
        SELECT
            player_id,
            player_name,
            MIN(world_rank) AS world_rank,
            COUNT(*) AS matches_played,
            ROUND(AVG(own_avg), 2) AS overall_own_avg,
            SUM(CASE WHEN opp_avg >= ? THEN 1 ELSE 0 END) AS matches_vs_hot_opp,
            ROUND(AVG(CASE WHEN opp_avg >= ? THEN own_avg END), 2) AS avg_vs_hot_opp,
            ROUND(AVG(CASE WHEN opp_avg >= ? AND opp_avg < ? THEN own_avg END), 2) AS avg_vs_mid_opp,
            SUM(CASE WHEN opp_avg < ? THEN 1 ELSE 0 END) AS matches_vs_cold_opp,
            ROUND(AVG(CASE WHEN opp_avg < ? THEN own_avg END), 2) AS avg_vs_cold_opp,
            ROUND(
                AVG(CASE WHEN opp_avg >= ? THEN own_avg END)
                - AVG(CASE WHEN opp_avg < ? THEN own_avg END),
                2
            ) AS hot_vs_cold_avg_delta,
            ROUND(
                100.0 * SUM(CASE WHEN opp_avg >= ? THEN own_dbl_hits END)
                / NULLIF(SUM(CASE WHEN opp_avg >= ? THEN own_dbl_att END), 0),
                2
            ) AS dbl_vs_hot_opp_pct,
            ROUND(
                100.0 * SUM(CASE WHEN opp_avg < ? THEN own_dbl_hits END)
                / NULLIF(SUM(CASE WHEN opp_avg < ? THEN own_dbl_att END), 0),
                2
            ) AS dbl_vs_cold_opp_pct,
            ROUND(COALESCE(CORR(own_avg, opp_avg), 0.0), 3) AS pace_coupling_corr
        FROM pm
        WHERE 1 = 1 {rank_cond}
        GROUP BY player_id, player_name
        HAVING COUNT(*) >= ?
           AND SUM(CASE WHEN opp_avg >= ? THEN 1 ELSE 0 END) >= 2
           AND SUM(CASE WHEN opp_avg < ? THEN 1 ELSE 0 END) >= 2
        ORDER BY hot_vs_cold_avg_delta DESC
        """,
        [
            hot_threshold,
            hot_threshold,
            cold_threshold,
            hot_threshold,
            cold_threshold,
            cold_threshold,
            hot_threshold,
            cold_threshold,
            hot_threshold,
            hot_threshold,
            cold_threshold,
            cold_threshold,
            min_matches,
            hot_threshold,
            cold_threshold,
        ],
    )


def real_pdc_woe_by_opponent_rank(
    con: duckdb.DuckDBPyConnection,
    start_year: int = 2023,
    min_tv_matches: int = 12,
) -> pl.DataFrame:
    """100 % Echte PDC-TV-Daten: Wins Over Expected (%) je Gegner-Rangliste (Top 8 vs. Rang 17+)."""
    return query_pl(
        con,
        """
        WITH oom AS (
            SELECT
                participant_id,
                name,
                CAST(position AS INTEGER) AS world_rank
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
        ),
        bt AS (
            SELECT
                p1_id AS pid,
                p2_id AS opp_id,
                p1_win_prob AS win_prob,
                CAST(p1_won AS INTEGER) AS won,
                EXTRACT(YEAR FROM CAST(date AS DATE)) AS yr
            FROM open_predictions_backtest
            UNION ALL
            SELECT
                p2_id AS pid,
                p1_id AS opp_id,
                1.0 - p1_win_prob AS win_prob,
                1 - CAST(p1_won AS INTEGER) AS won,
                EXTRACT(YEAR FROM CAST(date AS DATE)) AS yr
            FROM open_predictions_backtest
        ),
        joined AS (
            SELECT
                p.world_rank,
                p.name,
                COALESCE(op.world_rank, 65) AS opp_rank,
                bt.win_prob,
                bt.won
            FROM bt
            JOIN oom p ON bt.pid = p.participant_id
            LEFT JOIN oom op ON bt.opp_id = op.participant_id
            WHERE bt.yr >= ?
              AND p.world_rank <= 40
        )
        SELECT
            world_rank,
            name,
            COUNT(*) AS tv_matches,
            SUM(CASE WHEN opp_rank <= 8 THEN 1 ELSE 0 END) AS matches_vs_top8,
            ROUND(
                100.0 * SUM(CASE WHEN opp_rank <= 8 THEN won ELSE 0 END)
                / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN 1 ELSE 0 END), 0),
                1
            ) AS win_pct_vs_top8,
            ROUND(
                100.0 * (
                    SUM(CASE WHEN opp_rank <= 8 THEN won ELSE 0 END)
                    - SUM(CASE WHEN opp_rank <= 8 THEN win_prob ELSE 0 END)
                ) / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN 1 ELSE 0 END), 0),
                2
            ) AS woe_vs_top8_pct,
            ROUND(
                100.0 * (
                    SUM(CASE WHEN opp_rank > 16 THEN won ELSE 0 END)
                    - SUM(CASE WHEN opp_rank > 16 THEN win_prob ELSE 0 END)
                ) / NULLIF(SUM(CASE WHEN opp_rank > 16 THEN 1 ELSE 0 END), 0),
                2
            ) AS woe_vs_outside_top16_pct,
            ROUND(
                100.0 * (
                    SUM(CASE WHEN opp_rank <= 8 THEN won ELSE 0 END)
                    - SUM(CASE WHEN opp_rank <= 8 THEN win_prob ELSE 0 END)
                ) / NULLIF(SUM(CASE WHEN opp_rank <= 8 THEN 1 ELSE 0 END), 0)
                -
                100.0 * (
                    SUM(CASE WHEN opp_rank > 16 THEN won ELSE 0 END)
                    - SUM(CASE WHEN opp_rank > 16 THEN win_prob ELSE 0 END)
                ) / NULLIF(SUM(CASE WHEN opp_rank > 16 THEN 1 ELSE 0 END), 0),
                2
            ) AS big_game_elevation_woe_pp
        FROM joined
        GROUP BY world_rank, name
        HAVING COUNT(*) >= ?
           AND SUM(CASE WHEN opp_rank <= 8 THEN 1 ELSE 0 END) >= 3
           AND SUM(CASE WHEN opp_rank > 16 THEN 1 ELSE 0 END) >= 3
        ORDER BY woe_vs_top8_pct DESC
        """,
        [start_year, min_tv_matches],
    )


def performance_vs_pit_top_n(
    con: duckdb.DuckDBPyConnection,
    top_n: int = 16,
    tournament_scope: str = "all",
    year: int | None = None,
    min_matches_top_n: int = 2,
    min_matches_rest: int = 2,
) -> pl.DataFrame:
    """Berechnet Average- & Doppelquoten-Anstieg/-Drop gegen Point-in-Time Top-N-Gegner am Spieltag.

    Nutzt DuckDB ASOF LEFT JOIN auf `open_order_of_merit` (`month_end <= match_date`),
    sodass exakt die Weltranglisten-Position des Gegners zum Zeitpunkt des jeweiligen Spiels zaehlt.
    Vergleicht die leg-gewichtete Leistung gegen `opp_pit_rank <= top_n` mit dem sonstigen Schnitt (`> top_n`)
    sowie dem Gesamt-Average.
    """
    scope_cond = tournament_where_clause(tournament_scope)
    year_cond = "AND CAST(EXTRACT(YEAR FROM CAST(match_date AS DATE)) AS INTEGER) = ?" if year is not None else ""
    params: list[object] = []
    if year is not None:
        params.append(int(year))
    if year is not None:
        params.append(int(year))
    params.extend([int(top_n), int(min_matches_top_n), int(min_matches_rest)])

    return query_pl(
        con,
        f"""
        WITH oom_dated AS (
            SELECT
                CAST(month_end AS DATE) AS rank_date,
                name,
                CAST(position AS INTEGER) AS position
            FROM open_order_of_merit
        ),
        pm AS (
            SELECT
                match_id,
                CAST(match_date AS DATE) AS match_date,
                player1_id AS player_id,
                player1_name AS player_name,
                player1_rank AS world_rank,
                player2_name AS opp_name,
                player2_rank AS static_opp_rank,
                player1_avg AS own_avg,
                player1_dbl_hits AS own_dbl_hits,
                player1_dbl_attempts AS own_dbl_att,
                (player1_legs + player2_legs) AS total_legs,
                CASE WHEN winner_id = player1_id THEN 1 ELSE 0 END AS won
            FROM matches
            WHERE {scope_cond} {year_cond}
            UNION ALL
            SELECT
                match_id,
                CAST(match_date AS DATE) AS match_date,
                player2_id AS player_id,
                player2_name AS player_name,
                player2_rank AS world_rank,
                player1_name AS opp_name,
                player1_rank AS static_opp_rank,
                player2_avg AS own_avg,
                player2_dbl_hits AS own_dbl_hits,
                player2_dbl_attempts AS own_dbl_att,
                (player1_legs + player2_legs) AS total_legs,
                CASE WHEN winner_id = player2_id THEN 1 ELSE 0 END AS won
            FROM matches
            WHERE {scope_cond} {year_cond}
        ),
        pit AS (
            SELECT
                m.*,
                COALESCE(o.position, m.static_opp_rank) AS opp_pit_rank,
                CASE WHEN COALESCE(o.position, m.static_opp_rank) <= ? THEN 1 ELSE 0 END AS is_top_n
            FROM pm m
            ASOF LEFT JOIN oom_dated o
                ON m.opp_name = o.name AND m.match_date >= o.rank_date
        ),
        agg AS (
            SELECT
                player_id,
                player_name,
                MIN(world_rank) AS world_rank,
                COUNT(*) AS matches_total,
                SUM(is_top_n) AS matches_vs_top_n,
                SUM(1 - is_top_n) AS matches_vs_rest,
                ROUND(AVG(CASE WHEN is_top_n = 1 THEN opp_pit_rank END), 1) AS avg_opp_pit_rank_top_n,
                ROUND(
                    SUM(own_avg * total_legs) / NULLIF(SUM(total_legs), 0),
                    2
                ) AS overall_avg,
                ROUND(
                    SUM(CASE WHEN is_top_n = 1 THEN own_avg * total_legs ELSE 0.0 END)
                    / NULLIF(SUM(CASE WHEN is_top_n = 1 THEN total_legs ELSE 0 END), 0),
                    2
                ) AS avg_vs_top_n,
                ROUND(
                    SUM(CASE WHEN is_top_n = 0 THEN own_avg * total_legs ELSE 0.0 END)
                    / NULLIF(SUM(CASE WHEN is_top_n = 0 THEN total_legs ELSE 0 END), 0),
                    2
                ) AS avg_vs_rest,
                ROUND(
                    100.0 * SUM(own_dbl_hits) / NULLIF(SUM(own_dbl_att), 0),
                    2
                ) AS overall_dbl_pct,
                ROUND(
                    100.0 * SUM(CASE WHEN is_top_n = 1 THEN own_dbl_hits ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN is_top_n = 1 THEN own_dbl_att ELSE 0 END), 0),
                    2
                ) AS dbl_vs_top_n_pct,
                ROUND(
                    100.0 * SUM(CASE WHEN is_top_n = 0 THEN own_dbl_hits ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN is_top_n = 0 THEN own_dbl_att ELSE 0 END), 0),
                    2
                ) AS dbl_vs_rest_pct,
                ROUND(100.0 * AVG(CASE WHEN is_top_n = 1 THEN won END), 1) AS win_pct_vs_top_n
            FROM pit
            GROUP BY player_id, player_name
            HAVING SUM(is_top_n) >= ? AND SUM(1 - is_top_n) >= ?
        )
        SELECT
            *,
            ROUND(avg_vs_top_n - avg_vs_rest, 2) AS avg_delta_vs_rest,
            ROUND(avg_vs_top_n - overall_avg, 2) AS avg_delta_vs_overall,
            ROUND(dbl_vs_top_n_pct - dbl_vs_rest_pct, 2) AS dbl_delta_vs_rest_pp,
            ROUND(dbl_vs_top_n_pct - overall_dbl_pct, 2) AS dbl_delta_vs_overall_pp
        FROM agg
        ORDER BY avg_delta_vs_rest DESC
        """,
        params,
    )

