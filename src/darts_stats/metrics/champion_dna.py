"""Champion-DNA & Elite-Differenzierung auf 100 % echten PDC-Daten.

Beantwortet empirisch die Frage, warum Weltklasse-Champions (Littler, Humphries, Price, MVG,
Anderson, Clayton, Wade) grosse Titel und Top-Spiele gewinnen, waehrend reine High-Scorer
("Floor-Monster" wie Wessel Nijman oder Chris Dobey) trotz starker Gesamt-Averages auf der
grossen Buehne gegen Top-Gegner abfallen.
"""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl


def champion_dna_analysis(
    con: duckdb.DuckDBPyConnection,
    seasons: list[int] | None = None,
    max_world_rank: int | None = 40,
    min_matches: int = 20,
    min_est_avg: float = 85.0,
) -> pl.DataFrame:
    """Berechnet den Champion-DNA-Index (0-100) und alle 6 Elite-Differenzierungs-Metriken.

    Die 5 empirischen Saeulen des Champion-DNA-Index:
    1. Top-10-Siegquote (25 %): Direkte H2H-Bilanz gegen die Top 10 der Order of Merit.
    2. TV Hold+Break-Dominanz (25 %): Leg-Kontrolle auf TV-Buehnen (im Kontrast zum Floor).
    3. 12-Darter Kill-Shot-Ceiling (20 %): Anteil gewonnener Legs in <= 12 Darts (notwendig fuer Breaks gegen Elite).
    4. TV Coin-Flip Siegquote (15 %): Siegquote in engen TV-Matches / als leichter Aussenseiter (Vorab-Win-Prob <= 55 %).
    5. Match-Timing & Power-to-Low (15 %): (Match-Siegquote minus Leg-Siegquote) + Ratio aus 140+-Aufnahmen zu <60-Ausreissern.
    """
    active_seasons = seasons if seasons else [2025, 2026]
    seasons_sql = ", ".join(str(int(s)) for s in active_seasons)
    # Fuer TV-Splits nutzen wir mindestens ein 2-3-Jahres-Fenster um die gewaehlten Saisons, falls nur 1 Jahr gewaehlt ist,
    # oder exakt die gewaehlten Saisons, wenn mehrere gewaehlt wurden.
    min_s = min(active_seasons)
    max_s = max(active_seasons)
    bt_start_year = max(2023, min_s - 1) if len(active_seasons) == 1 else min_s
    rank_filter = f"AND position <= {int(max_world_rank)}" if max_world_rank is not None else ""

    return query_pl(
        con,
        f"""
        WITH oom AS (
            SELECT
                participant_id,
                name,
                CAST(position AS INTEGER) AS world_rank,
                CAST(money AS BIGINT) AS prize_money_gbp
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
              {rank_filter}
        ),
        top10_ids AS (
            SELECT participant_id
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
              AND position <= 10
        ),
        season_agg AS (
            SELECT
                participant_id,
                SUM(matches) AS matches,
                SUM(wins) AS wins,
                ROUND(
                    501.0 / NULLIF(
                        SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0),
                        0
                    ) * 3.0,
                    2
                ) AS est_winning_avg,
                ROUND(SUM(darts_per_leg_won * legs_won_tracked) / NULLIF(SUM(legs_won_tracked), 0), 2)
                    AS darts_per_leg_won,
                ROUND(100.0 * SUM(wins) / NULLIF(SUM(matches), 0), 1) AS overall_win_pct,
                ROUND(100.0 * SUM(legs_won) / NULLIF(SUM(legs_won + legs_lost), 0), 1) AS overall_leg_win_pct,
                -- Metrik 1: Match-Timing-Effizienz (rho = +0.701 mit Preisgeld)
                ROUND(
                    100.0 * SUM(wins) / NULLIF(SUM(matches), 0)
                    - 100.0 * SUM(legs_won) / NULLIF(SUM(legs_won + legs_lost), 0),
                    2
                ) AS match_timing_eff_pp,
                -- Metrik 2: 12-Darter Explosion Ceiling
                ROUND(100.0 * SUM(legs_12) / NULLIF(SUM(legs_won_tracked), 0), 2) AS legs_12_pct,
                ROUND(100.0 * SUM(legs_15) / NULLIF(SUM(legs_won_tracked), 0), 1) AS legs_15_pct,
                ROUND(100.0 * SUM(legs_12) / NULLIF(SUM(legs_15), 0), 1) AS ceiling_12_share_of_15_pct,
                -- Metrik 3: Power-to-Low Ratio (140+ Aufnahmen pro <60 Ausreisser)
                ROUND(CAST(SUM(b140_179 + b180) AS DOUBLE) / NULLIF(SUM(b0_59), 0), 3)
                    AS power_to_low_ratio,
                ROUND(100.0 * SUM(dbl_hits) / NULLIF(SUM(dbl_attempts), 0), 2) AS dbl_pct,
                ROUND(100.0 * SUM(deciding_won) / NULLIF(SUM(deciding_legs), 0), 1) AS deciding_win_pct
            FROM open_player_seasons
            WHERE scope = 'all'
              AND season IN ({seasons_sql})
            GROUP BY participant_id
        ),
        tv_split AS (
            SELECT
                participant_id,
                SUM(matches) AS tv_matches,
                ROUND(100.0 * SUM(wins) / NULLIF(SUM(matches), 0), 1) AS tv_win_pct,
                ROUND(
                    100.0 * SUM(holds) / NULLIF(SUM(legs_on_throw), 0)
                    + 100.0 * SUM(breaks) / NULLIF(SUM(legs_against_throw), 0),
                    1
                ) AS tv_hold_break
            FROM open_player_splits
            WHERE split = 'stage'
              AND split_value = 'tv'
              AND season BETWEEN {bt_start_year} AND {max_s}
            GROUP BY participant_id
        ),
        floor_split AS (
            SELECT
                participant_id,
                SUM(matches) AS floor_matches,
                ROUND(100.0 * SUM(wins) / NULLIF(SUM(matches), 0), 1) AS floor_win_pct,
                ROUND(
                    100.0 * SUM(holds) / NULLIF(SUM(legs_on_throw), 0)
                    + 100.0 * SUM(breaks) / NULLIF(SUM(legs_against_throw), 0),
                    1
                ) AS floor_hold_break
            FROM open_player_splits
            WHERE split = 'stage'
              AND split_value = 'floor'
              AND season BETWEEN {bt_start_year} AND {max_s}
            GROUP BY participant_id
        ),
        h2h_top10 AS (
            SELECT
                pid AS participant_id,
                SUM(matches) AS matches_vs_top10,
                ROUND(100.0 * SUM(wins) / NULLIF(SUM(matches), 0), 1) AS win_pct_vs_top10
            FROM (
                SELECT player_a AS pid, player_b AS opp_id, matches, wins_a AS wins FROM open_head_to_head
                UNION ALL
                SELECT player_b AS pid, player_a AS opp_id, matches, wins_b AS wins FROM open_head_to_head
            )
            WHERE opp_id IN (SELECT participant_id FROM top10_ids)
            GROUP BY pid
        ),
        tv_backtest AS (
            SELECT
                pid AS participant_id,
                COUNT(*) AS tv_tracked_matches,
                ROUND(SUM(won) - SUM(win_prob), 2) AS tv_wins_over_expected,
                ROUND(100.0 * (SUM(won) - SUM(win_prob)) / NULLIF(COUNT(*), 0), 2) AS tv_woe_pct,
                SUM(CASE WHEN win_prob <= 0.55 THEN 1 ELSE 0 END) AS tv_coinflip_matches,
                ROUND(
                    100.0 * SUM(CASE WHEN win_prob <= 0.55 THEN won ELSE 0 END)
                    / NULLIF(SUM(CASE WHEN win_prob <= 0.55 THEN 1 ELSE 0 END), 0),
                    1
                ) AS tv_coinflip_win_pct
            FROM (
                SELECT
                    p1_id AS pid,
                    p1_win_prob AS win_prob,
                    CAST(p1_won AS INTEGER) AS won,
                    EXTRACT(YEAR FROM CAST(date AS DATE)) AS yr
                FROM open_predictions_backtest
                UNION ALL
                SELECT
                    p2_id AS pid,
                    1.0 - p1_win_prob AS win_prob,
                    1 - CAST(p1_won AS INTEGER) AS won,
                    EXTRACT(YEAR FROM CAST(date AS DATE)) AS yr
                FROM open_predictions_backtest
            )
            WHERE yr BETWEEN {bt_start_year} AND {max_s}
            GROUP BY pid
        ),
        scored AS (
            SELECT
                o.world_rank,
                o.name,
                o.prize_money_gbp,
                s.matches,
                s.est_winning_avg,
                s.darts_per_leg_won,
                s.overall_win_pct,
                s.overall_leg_win_pct,
                s.match_timing_eff_pp,
                s.legs_12_pct,
                s.legs_15_pct,
                s.ceiling_12_share_of_15_pct,
                s.power_to_low_ratio,
                fl.floor_win_pct,
                tv.tv_win_pct,
                ROUND(tv.tv_win_pct - fl.floor_win_pct, 1) AS stage_win_retention_pp,
                fl.floor_hold_break,
                tv.tv_hold_break,
                ROUND(tv.tv_hold_break - fl.floor_hold_break, 1) AS stage_hb_retention,
                h.matches_vs_top10,
                h.win_pct_vs_top10,
                ROUND(h.win_pct_vs_top10 - s.overall_win_pct, 1) AS top10_dropoff_pp,
                bt.tv_wins_over_expected,
                bt.tv_woe_pct,
                bt.tv_coinflip_matches,
                bt.tv_coinflip_win_pct,
                -- Normierte Teilsaeulen (0..100) fuer den Champion-DNA-Index
                LEAST(100.0, GREATEST(0.0, (COALESCE(h.win_pct_vs_top10, 30.0) - 25.0) / 45.0 * 100.0))
                    AS pillar_top10,
                LEAST(100.0, GREATEST(0.0, (COALESCE(tv.tv_hold_break, 88.0) - 88.0) / 28.0 * 100.0))
                    AS pillar_tv_control,
                LEAST(100.0, GREATEST(0.0, (s.legs_12_pct - 8.0) / 16.0 * 100.0))
                    AS pillar_ceiling_12,
                LEAST(100.0, GREATEST(0.0, (COALESCE(bt.tv_coinflip_win_pct, 30.0) - 22.0) / 45.0 * 100.0))
                    AS pillar_tv_clutch,
                LEAST(
                    100.0,
                    GREATEST(
                        0.0,
                        0.5 * LEAST(100.0, GREATEST(0.0, (s.power_to_low_ratio - 0.60) / 0.60 * 100.0))
                        + 0.5 * LEAST(100.0, GREATEST(0.0, (s.match_timing_eff_pp - 3.0) / 15.0 * 100.0))
                    )
                ) AS pillar_timing_consistency
            FROM oom o
            JOIN season_agg s ON o.participant_id = s.participant_id
            LEFT JOIN tv_split tv ON o.participant_id = tv.participant_id
            LEFT JOIN floor_split fl ON o.participant_id = fl.participant_id
            LEFT JOIN h2h_top10 h ON o.participant_id = h.participant_id
            LEFT JOIN tv_backtest bt ON o.participant_id = bt.participant_id
            WHERE s.matches >= ?
              AND s.est_winning_avg >= ?
        )
        SELECT
            world_rank,
            name,
            prize_money_gbp,
            matches,
            est_winning_avg,
            ROUND(
                0.25 * pillar_top10
                + 0.25 * pillar_tv_control
                + 0.20 * pillar_ceiling_12
                + 0.15 * pillar_tv_clutch
                + 0.15 * pillar_timing_consistency,
                1
            ) AS champion_dna_score,
            CASE
                WHEN COALESCE(tv_hold_break, 0) >= 105 AND COALESCE(win_pct_vs_top10, 0) >= 48
                    THEN 'Elite-Champion'
                WHEN COALESCE(floor_hold_break, 0) >= 112 AND COALESCE(stage_hb_retention, 0) <= -14
                    THEN 'Floor-Dominator (TV-Drop)'
                WHEN COALESCE(stage_hb_retention, -99) >= -2 AND COALESCE(tv_hold_break, 0) >= 104
                    THEN 'Stage-Spezialist'
                ELSE 'Tour-Contender'
            END AS player_archetype,
            win_pct_vs_top10,
            top10_dropoff_pp,
            floor_hold_break,
            tv_hold_break,
            stage_hb_retention,
            floor_win_pct,
            tv_win_pct,
            stage_win_retention_pp,
            legs_12_pct,
            legs_15_pct,
            ceiling_12_share_of_15_pct,
            tv_coinflip_win_pct,
            tv_woe_pct,
            match_timing_eff_pp,
            power_to_low_ratio,
            ROUND(pillar_top10, 1) AS pillar_top10,
            ROUND(pillar_tv_control, 1) AS pillar_tv_control,
            ROUND(pillar_ceiling_12, 1) AS pillar_ceiling_12,
            ROUND(pillar_tv_clutch, 1) AS pillar_tv_clutch,
            ROUND(pillar_timing_consistency, 1) AS pillar_timing_consistency
        FROM scored
        ORDER BY champion_dna_score DESC
        """,
        [min_matches, min_est_avg],
    )
