"""Senior Data Science: Point-in-Time Weltranglisten- & Big-Game-Performance-Engine.

Nutzt DuckDB ASOF LEFT JOIN auf alle 384 historischen Monats-Weltranglisten (1995-2026)
und 8.841 echte PDC-TV-Spiele (2015-2026), um fuer JEDES Match die exakt damalige
Order-of-Merit-Position beider Spieler am Spieltag zu berechnen — ohne End-of-Season-Leakage.
"""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.db import query_pl

# Offizielle PDC-Turnier-Preisgeld-Gewichtung (log-skaliert nach Gesamt-Preisgeld & Prestige)
PRIZE_WEIGHT_SQL = """
CASE series
    WHEN 'world-championship' THEN 2.50
    WHEN 'world-matchplay' THEN 1.65
    WHEN 'premier-league' THEN 1.60
    WHEN 'grand-slam' THEN 1.50
    WHEN 'world-grand-prix' THEN 1.40
    WHEN 'uk-open' THEN 1.35
    WHEN 'european-championship' THEN 1.30
    WHEN 'players-championship-finals' THEN 1.25
    WHEN 'masters' THEN 1.15
    WHEN 'the-masters' THEN 1.15
    WHEN 'world-series-finals' THEN 1.10
    WHEN 'champions-league' THEN 1.10
    ELSE 0.75
END
"""

SERIES_DISPLAY: dict[str, str] = {
    "world-championship": "World Championship (WM)",
    "world-matchplay": "World Matchplay",
    "premier-league": "Premier League",
    "grand-slam": "Grand Slam of Darts",
    "world-grand-prix": "World Grand Prix",
    "uk-open": "UK Open",
    "european-championship": "European Championship",
    "players-championship-finals": "PC Finals",
    "masters": "The Masters",
    "the-masters": "The Masters",
    "world-series-finals": "World Series Finals",
    "world-series": "World Series",
    "world-cup": "World Cup",
    "champions-league": "Champions League",
    "world-youth-championship": "World Youth",
    "north-american-darts-championship": "North American",
}


def _series_where_clause(series_filter: str) -> str:
    if series_filter == "wm":
        return "AND series = 'world-championship'"
    if series_filter == "mega_majors":
        return "AND series IN ('world-championship', 'world-matchplay', 'premier-league', 'grand-slam', 'world-grand-prix')"
    if series_filter == "ranked_majors":
        return "AND series IN ('world-championship', 'world-matchplay', 'grand-slam', 'world-grand-prix', 'uk-open', 'european-championship', 'players-championship-finals')"
    return ""


def big_game_player_scores(
    con: duckdb.DuckDBPyConnection,
    start_year: int = 2015,
    end_year: int = 2026,
    series_filter: str = "all",
    min_matches: int = 15,
    max_current_rank: int | None = None,
) -> pl.DataFrame:
    """Berechnet Point-in-Time Big-Game-Performance-Score (BGPS 0-100), Upset-Resistenz & WM-Faktor.

    Komponenten:
      - Exact Point-in-Time ASOF JOIN (month_end <= match_date) fuer Spieler & Gegner
      - Stakes-Gewicht W = prize_weight(series) * opp_difficulty(opp_pit_rank)
      - Empirical-Bayes Shrinkage fuer kleine Stichproben
      - Giant-Slayer Alpha (vs. PIT Top 16), Anti-Banana-Skin (vs. Unterklassige >=15 Plaetze dahinter),
        Ally Pally Boost (WM vs. Rest-TV) und Stakes-Gradient (Tier-1 Mega-Majors vs. kleinere TV-Turniere).
    """
    series_clause = _series_where_clause(series_filter)
    cur_rank_clause = "AND COALESCE(cur.position, 9999) <= ?" if max_current_rank is not None else ""
    params: list[object] = [int(start_year), int(end_year), int(start_year), int(end_year)]
    if max_current_rank is not None:
        params.append(int(max_current_rank))
    params.append(int(min_matches))

    sql = f"""
        WITH oom_dated AS (
            SELECT
                CAST(month_end AS DATE) AS rank_date,
                participant_id,
                CAST(position AS INTEGER) AS position,
                CAST(money AS BIGINT) AS money
            FROM open_order_of_merit
        ),
        latest_oom AS (
            SELECT participant_id, CAST(position AS INTEGER) AS position, CAST(money AS BIGINT) AS money
            FROM open_order_of_merit
            WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
        ),
        m_both AS (
            SELECT
                fixture_id,
                CAST(date AS DATE) AS match_date,
                CAST(EXTRACT(YEAR FROM CAST(date AS DATE)) AS INTEGER) AS yr,
                series,
                p1_id AS player_id,
                p2_id AS opp_id,
                CAST(p1_win_prob AS DOUBLE) AS win_prob,
                CAST(p1_won AS INTEGER) AS won
            FROM open_predictions_backtest
            WHERE CAST(EXTRACT(YEAR FROM CAST(date AS DATE)) AS INTEGER) BETWEEN ? AND ?
              {series_clause}
            UNION ALL
            SELECT
                fixture_id,
                CAST(date AS DATE) AS match_date,
                CAST(EXTRACT(YEAR FROM CAST(date AS DATE)) AS INTEGER) AS yr,
                series,
                p2_id AS player_id,
                p1_id AS opp_id,
                1.0 - CAST(p1_win_prob AS DOUBLE) AS win_prob,
                1 - CAST(p1_won AS INTEGER) AS won
            FROM open_predictions_backtest
            WHERE CAST(EXTRACT(YEAR FROM CAST(date AS DATE)) AS INTEGER) BETWEEN ? AND ?
              {series_clause}
        ),
        pit1 AS (
            SELECT m.*, o.position AS pit_rank, o.money AS pit_money
            FROM m_both m
            ASOF LEFT JOIN oom_dated o
                ON m.player_id = o.participant_id AND m.match_date >= o.rank_date
        ),
        pit AS (
            SELECT
                p.*,
                o2.position AS opp_pit_rank,
                o2.money AS opp_pit_money,
                {PRIZE_WEIGHT_SQL} AS prize_weight,
                CASE
                    WHEN o2.position IS NULL THEN 0.55
                    ELSE GREATEST(0.50, 2.05 - 0.32 * LN(CAST(o2.position AS DOUBLE)))
                END AS opp_quality_weight
            FROM pit1 p
            ASOF LEFT JOIN oom_dated o2
                ON p.opp_id = o2.participant_id AND p.match_date >= o2.rank_date
        ),
        enriched AS (
            SELECT
                *,
                prize_weight * opp_quality_weight AS stakes_weight,
                -- Unterklassiger Gegner am Spieltag: >= 15 Plaetze hinter Spieler & ausserhalb Top 16
                CASE
                    WHEN COALESCE(opp_pit_rank, 128) >= COALESCE(pit_rank, 64) + 15
                     AND COALESCE(opp_pit_rank, 128) > 16
                    THEN 1 ELSE 0
                END AS is_lower_opp,
                -- Schwerer Gegner am Spieltag: Point-in-Time Top 16
                CASE WHEN opp_pit_rank IS NOT NULL AND opp_pit_rank <= 16 THEN 1 ELSE 0 END AS is_top16_opp,
                -- Schwererer Gegner als man selbst (zum Spielzeitpunkt besser gerankt)
                CASE
                    WHEN opp_pit_rank IS NOT NULL AND (pit_rank IS NULL OR opp_pit_rank < pit_rank)
                    THEN 1 ELSE 0
                END AS is_higher_ranked_opp,
                -- Klarer Favorit (Pre-Match Win-Prob >= 65 %)
                CASE WHEN win_prob >= 0.65 THEN 1 ELSE 0 END AS is_clear_fav,
                -- Tier-1 Mega-Majors (WM, Matchplay, Premier League, Grand Slam)
                CASE WHEN prize_weight >= 1.50 THEN 1 ELSE 0 END AS is_mega_stakes
            FROM pit
        ),
        agg AS (
            SELECT
                e.player_id,
                pl.name,
                COALESCE(cur.position, 999) AS current_rank,
                COUNT(*) AS tv_matches,
                SUM(e.won) AS tv_wins,
                ROUND(100.0 * AVG(e.won), 1) AS tv_win_pct,
                ROUND(AVG(COALESCE(e.pit_rank, 80)), 1) AS avg_own_pit_rank,
                ROUND(AVG(COALESCE(e.opp_pit_rank, 80)), 1) AS avg_opp_pit_rank,

                -- 1) Preisgeld- & Gegner-gewichtete Kernwerte
                ROUND(100.0 * SUM(e.won * e.stakes_weight) / NULLIF(SUM(e.stakes_weight), 0), 2) AS weighted_win_pct,
                ROUND(100.0 * SUM((e.won - e.win_prob) * e.stakes_weight) / NULLIF(SUM(e.stakes_weight), 0), 2) AS stakes_woe_raw_pp,

                -- 2) Heavyweight (gegen Point-in-Time Top-16-Gegner)
                SUM(e.is_top16_opp) AS n_vs_pit_top16,
                ROUND(100.0 * AVG(CASE WHEN e.is_top16_opp = 1 THEN e.won END), 1) AS win_vs_pit_top16_pct,
                ROUND(100.0 * AVG(CASE WHEN e.is_top16_opp = 1 THEN e.won - e.win_prob END), 1) AS woe_vs_pit_top16_pp,

                -- 3) Gegen zum Spielzeitpunkt besser gerankte Gegner (Underdog-Rank)
                SUM(e.is_higher_ranked_opp) AS n_vs_higher_rank,
                ROUND(100.0 * AVG(CASE WHEN e.is_higher_ranked_opp = 1 THEN e.won END), 1) AS win_vs_higher_rank_pct,

                -- 4) Anti-Banana-Skin (gegen unterklassige Gegner >=15 Plaetze dahinter & >Top16)
                SUM(e.is_lower_opp) AS n_vs_lower_opp,
                ROUND(100.0 * AVG(CASE WHEN e.is_lower_opp = 1 THEN e.won END), 1) AS win_vs_lower_opp_pct,
                ROUND(100.0 * AVG(CASE WHEN e.is_lower_opp = 1 THEN e.won - e.win_prob END), 1) AS woe_vs_lower_opp_pp,

                -- 5) Favoriten-Upset-Schock (Verlustquote als >=65%-Favorit, gewichtet mit Schwere win_prob)
                SUM(e.is_clear_fav) AS n_as_clear_fav,
                ROUND(
                    100.0 * SUM(CASE WHEN e.is_clear_fav = 1 AND e.won = 0 THEN e.win_prob ELSE 0.0 END)
                    / NULLIF(SUM(CASE WHEN e.is_clear_fav = 1 THEN e.win_prob ELSE 0.0 END), 0),
                    1
                ) AS banana_skin_shock_pct,

                -- 6) WM-Faktor (Ally Pally Elevation & WM-Tiefe)
                SUM(CASE WHEN e.series = 'world-championship' THEN 1 ELSE 0 END) AS wm_matches,
                COUNT(DISTINCT CASE WHEN e.series = 'world-championship' THEN e.yr END) AS wm_editions,
                ROUND(
                    SUM(CASE WHEN e.series = 'world-championship' THEN e.won ELSE 0 END) * 1.0
                    / NULLIF(COUNT(DISTINCT CASE WHEN e.series = 'world-championship' THEN e.yr END), 0),
                    2
                ) AS wm_wins_per_edition,
                ROUND(100.0 * AVG(CASE WHEN e.series = 'world-championship' THEN e.won END), 1) AS wm_win_pct,
                ROUND(100.0 * AVG(CASE WHEN e.series = 'world-championship' THEN e.won - e.win_prob END), 1) AS wm_woe_pp,
                ROUND(100.0 * AVG(CASE WHEN e.series != 'world-championship' THEN e.won - e.win_prob END), 1) AS non_wm_woe_pp,

                -- 7) Preisgeld-Elastizitaet (Stakes-Gradient: Mega-Majors minus kleinere TV-Events)
                ROUND(100.0 * AVG(CASE WHEN e.is_mega_stakes = 1 THEN e.won - e.win_prob END), 1) AS mega_stakes_woe_pp,
                ROUND(100.0 * AVG(CASE WHEN e.is_mega_stakes = 0 THEN e.won - e.win_prob END), 1) AS small_tv_woe_pp
            FROM enriched e
            JOIN open_players pl ON e.player_id = pl.participant_id
            LEFT JOIN latest_oom cur ON e.player_id = cur.participant_id
            WHERE 1=1
              {cur_rank_clause}
            GROUP BY e.player_id, pl.name, cur.position
            HAVING COUNT(*) >= ?
        )
        SELECT
            *,
            -- Empirical-Bayes-geschrumpftes Stakes-WoE (k=12) verhindert Ausreisser bei kleiner Stichprobe
            ROUND(stakes_woe_raw_pp * (CAST(tv_matches AS DOUBLE) / (CAST(tv_matches AS DOUBLE) + 12.0)), 2) AS stakes_woe_eb_pp,
            ROUND(COALESCE(wm_woe_pp, 0.0) - COALESCE(non_wm_woe_pp, 0.0), 1) AS ally_pally_boost_pp,
            ROUND(COALESCE(mega_stakes_woe_pp, 0.0) - COALESCE(small_tv_woe_pp, 0.0), 1) AS stakes_gradient_pp
        FROM agg
    """
    df = query_pl(con, sql, params)
    if len(df) == 0:
        return df

    # 4-Saeulen-Scoring (0..100) + Archetyp-Klassifikation in Polars (clean & testbar)
    out = df.with_columns(
        [
            # Saeule 1 (35 %): Preisgeld- & Gegner-gewichtete Siegquote (30 % -> 0, 76 % -> 100)
            (((pl.col("weighted_win_pct") - 30.0) / 46.0) * 100.0)
            .clip(0.0, 100.0)
            .round(1)
            .alias("pillar_weighted_win"),
            # Saeule 2 (30 %): EB-geschrumpfte Stakes-Ueberperformance (-12 pp -> 0, +12 pp -> 100)
            (((pl.col("stakes_woe_eb_pp") + 12.0) / 24.0) * 100.0)
            .clip(0.0, 100.0)
            .round(1)
            .alias("pillar_stakes_alpha"),
            # Saeule 3 (20 %): Heavyweight-Performance vs. Point-in-Time Top 16
            (
                0.55 * (((pl.col("win_vs_pit_top16_pct").fill_null(35.0) - 20.0) / 52.0) * 100.0).clip(0.0, 100.0)
                + 0.45 * (((pl.col("woe_vs_pit_top16_pp").fill_null(0.0) + 15.0) / 30.0) * 100.0).clip(0.0, 100.0)
            )
            .round(1)
            .alias("pillar_heavyweight"),
            # Saeule 4 (15 %): Anti-Banana-Skin / Favoriten-Sicherheit
            (
                0.55 * (((pl.col("win_vs_lower_opp_pct").fill_null(65.0) - 45.0) / 48.0) * 100.0).clip(0.0, 100.0)
                + 0.45 * (((40.0 - pl.col("banana_skin_shock_pct").fill_null(25.0)) / 32.0) * 100.0).clip(0.0, 100.0)
            )
            .round(1)
            .alias("pillar_anti_banana"),
        ]
    ).with_columns(
        [
            (
                0.35 * pl.col("pillar_weighted_win")
                + 0.30 * pl.col("pillar_stakes_alpha")
                + 0.20 * pl.col("pillar_heavyweight")
                + 0.15 * pl.col("pillar_anti_banana")
            )
            .round(1)
            .alias("big_game_score"),
            pl.when(
                (pl.col("woe_vs_pit_top16_pp").fill_null(-99.0) >= 0.0)
                & (pl.col("win_vs_lower_opp_pct").fill_null(0.0) >= 75.0)
            )
            .then(pl.lit("Unstoppable Elite"))
            .when(pl.col("woe_vs_pit_top16_pp").fill_null(-99.0) >= 0.0)
            .then(pl.lit("Giant-Slayer / Big-Game-Jaeger"))
            .when(pl.col("win_vs_lower_opp_pct").fill_null(0.0) >= 72.0)
            .then(pl.lit("Flat-Track Bully"))
            .otherwise(pl.lit("Upset-Anfaellig"))
            .alias("big_game_archetype"),
        ]
    )
    return out.sort("big_game_score", descending=True)


def player_pit_match_extremes(
    con: duckdb.DuckDBPyConnection,
    player_name: str,
    start_year: int = 2015,
    end_year: int = 2026,
    series_filter: str = "all",
    limit: int = 10,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    """Liefert fuer einen Spieler die schwersten Point-in-Time Siege & bittersten Banana-Skin-Niederlagen."""
    series_clause = _series_where_clause(series_filter)
    base_sql = f"""
        WITH oom_dated AS (
            SELECT CAST(month_end AS DATE) AS rank_date, participant_id, CAST(position AS INTEGER) AS position
            FROM open_order_of_merit
        ),
        m_both AS (
            SELECT
                CAST(date AS DATE) AS match_date,
                series,
                p1_id AS player_id,
                p2_id AS opp_id,
                CAST(p1_win_prob AS DOUBLE) AS win_prob,
                CAST(p1_won AS INTEGER) AS won
            FROM open_predictions_backtest
            WHERE CAST(EXTRACT(YEAR FROM CAST(date AS DATE)) AS INTEGER) BETWEEN ? AND ?
              {series_clause}
            UNION ALL
            SELECT
                CAST(date AS DATE) AS match_date,
                series,
                p2_id AS player_id,
                p1_id AS opp_id,
                1.0 - CAST(p1_win_prob AS DOUBLE) AS win_prob,
                1 - CAST(p1_won AS INTEGER) AS won
            FROM open_predictions_backtest
            WHERE CAST(EXTRACT(YEAR FROM CAST(date AS DATE)) AS INTEGER) BETWEEN ? AND ?
              {series_clause}
        ),
        target_p AS (
            SELECT participant_id FROM open_players WHERE name = ? LIMIT 1
        ),
        pit1 AS (
            SELECT m.*, o.position AS pit_rank
            FROM m_both m
            JOIN target_p tp ON m.player_id = tp.participant_id
            ASOF LEFT JOIN oom_dated o
                ON m.player_id = o.participant_id AND m.match_date >= o.rank_date
        ),
        pit AS (
            SELECT
                p.match_date,
                p.series,
                {PRIZE_WEIGHT_SQL} AS prize_weight,
                p.pit_rank,
                opp.name AS opponent,
                o2.position AS opp_pit_rank,
                ROUND(100.0 * p.win_prob, 1) AS win_prob_pct,
                p.won
            FROM pit1 p
            JOIN open_players opp ON p.opp_id = opp.participant_id
            ASOF LEFT JOIN oom_dated o2
                ON p.opp_id = o2.participant_id AND p.match_date >= o2.rank_date
        )
    """
    params = [int(start_year), int(end_year), int(start_year), int(end_year), player_name]

    scalps_sql = (
        base_sql
        + """
        SELECT
            CAST(match_date AS VARCHAR) AS match_date,
            series,
            COALESCE(CAST(pit_rank AS VARCHAR), 'Unset') AS own_pit_rank,
            opponent,
            COALESCE(CAST(opp_pit_rank AS VARCHAR), 'Unset') AS opp_pit_rank,
            win_prob_pct,
            ROUND((100.0 - win_prob_pct) * prize_weight, 1) AS scalp_value
        FROM pit
        WHERE won = 1
        ORDER BY scalp_value DESC, win_prob_pct ASC
        LIMIT ?
        """
    )
    bananas_sql = (
        base_sql
        + """
        SELECT
            CAST(match_date AS VARCHAR) AS match_date,
            series,
            COALESCE(CAST(pit_rank AS VARCHAR), 'Unset') AS own_pit_rank,
            opponent,
            COALESCE(CAST(opp_pit_rank AS VARCHAR), 'Unset') AS opp_pit_rank,
            win_prob_pct,
            ROUND(win_prob_pct * prize_weight, 1) AS shock_value
        FROM pit
        WHERE won = 0
        ORDER BY shock_value DESC, win_prob_pct DESC
        LIMIT ?
        """
    )

    df_scalps = query_pl(con, scalps_sql, [*params, int(limit)])
    df_bananas = query_pl(con, bananas_sql, [*params, int(limit)])

    if len(df_scalps) > 0:
        df_scalps = df_scalps.with_columns(
            pl.col("series").replace_strict(SERIES_DISPLAY, default=pl.col("series")).alias("tournament")
        )
    if len(df_bananas) > 0:
        df_bananas = df_bananas.with_columns(
            pl.col("series").replace_strict(SERIES_DISPLAY, default=pl.col("series")).alias("tournament")
        )
    return df_scalps, df_bananas
