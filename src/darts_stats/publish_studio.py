"""Berechnet alle Gold-Analytics-Datasets des Darts Analytics Studio aus 02_silver/*.parquet
und publiziert sie in `public.studio_snapshots` in Supabase (via PostgREST oder SQL-Export).

Starten:
    uv run python -m darts_stats.publish_studio
"""

from __future__ import annotations

import argparse
import json
import math
from datetime import date, datetime
from pathlib import Path
from typing import Any

import duckdb
import polars as pl

from darts_stats.config import SILVER_DIR
from darts_stats.db import query_pl
from darts_stats.ingestion.wm_2027_scraper import fetch_and_cache_wm_2027
from darts_stats.metrics.big_game_intelligence import big_game_player_scores
from darts_stats.metrics.champion_dna import champion_dna_analysis
from darts_stats.metrics.functional_double import functional_double_rate
from darts_stats.metrics.global_stats import (
    global_checkout_leaderboard,
    global_doubles_leaderboard,
    global_leg_length_distribution,
    global_season_trends,
    global_tour_summary_kpis,
)
from darts_stats.metrics.match_excitement import rank_matches_by_excitement
from darts_stats.metrics.match_rating import player_match_rating_v1
from darts_stats.metrics.opponent_effect import opponent_over_underperformance
from darts_stats.metrics.pressure_checkout import pressure_checkout_summary
from darts_stats.metrics.punish_missed_double import punish_after_opponent_missed_double
from darts_stats.metrics.wm_live_engine import compute_wm_session_scores
from darts_stats.supabase_sync import SupabaseConfig, SupabaseRestClient


def _clean_value(v: Any) -> Any:
    """Konvertiert Polars/Python-Typen sauber in JSON-serialisierbare Werte ohne NaN/Inf."""
    if v is None:
        return None
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 3)
    if isinstance(v, (date, datetime)):
        return v.isoformat()
    if isinstance(v, (list, tuple)):
        return [_clean_value(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _clean_value(val) for k, val in v.items()}
    return v


def _df_to_records(df: pl.DataFrame, limit: int | None = None) -> list[dict[str, Any]]:
    sub = df.head(limit) if limit is not None else df
    return [
        {k: _clean_value(v) for k, v in row.items()}
        for row in sub.iter_rows(named=True)
    ]


def open_silver_duckdb() -> duckdb.DuckDBPyConnection:
    parquet_files = sorted(SILVER_DIR.glob("*.parquet"))
    if not parquet_files:
        raise FileNotFoundError(
            f"Keine Silver-Parquet-Dateien in {SILVER_DIR} gefunden. "
            "Fuehre zuerst `uv run python -m darts_stats.pipeline` aus."
        )
    con = duckdb.connect(":memory:")
    for pq in parquet_files:
        pq_sql = str(pq).replace("\\", "/")
        con.execute(f"CREATE OR REPLACE VIEW {pq.stem} AS SELECT * FROM read_parquet('{pq_sql}')")
    return con


def build_studio_snapshots(
    con: duckdb.DuckDBPyConnection,
    refresh_wm: bool = False,
) -> list[dict[str, Any]]:
    """Erzeugt alle kuratierten Studio-Snapshots fuer Mobile & Web."""
    snapshots: list[dict[str, Any]] = []

    def add(key: str, title: str, category: str, payload: Any) -> None:
        row_count = len(payload) if isinstance(payload, list) else 1
        snapshots.append(
            {
                "dataset_key": key,
                "title": title,
                "category": category,
                "row_count": row_count,
                "payload": payload,
            }
        )

    # 1. Match Rating v1 (4 Saeulen)
    df_rating = player_match_rating_v1(con, min_visits=20, min_matches=1)
    add("match_rating_v1", "Match Rating v1 (4 Saeulen)", "spieler_dna", _df_to_records(df_rating, 64))

    # 2. Match-Ranking (MEQS 0-100) — ALLE Matches (inkl. Schindler vs. Ratajski!)
    df_meqs = rank_matches_by_excitement(con, limit=1000)
    meqs_cols = [
        c
        for c in [
            "match_id",
            "match_date",
            "tournament",
            "stage",
            "is_major",
            "is_televised",
            "player1_name",
            "player1_rank",
            "player2_name",
            "player2_rank",
            "player1_legs",
            "player2_legs",
            "player1_avg",
            "player2_avg",
            "parity_adj_avg",
            "total_180s",
            "ton_plus_checkouts",
            "highest_checkout",
            "norm_wp_gei",
            "pillar_suspense",
            "pillar_leg_drama",
            "pillar_quality",
            "pillar_highlights",
            "pillar_prestige",
            "match_score",
            "score_pure_onboard",
            "score_drama_krimi",
            "score_multiplicative",
        ]
        if c in df_meqs.columns
    ]
    add("match_ranking", "Match-Ranking (MEQS 0-100)", "match_ranking", _df_to_records(df_meqs.select(meqs_cols)))

    # 3. Big-Game Intelligence (BGPS) — NUR Solo-Spieler (keine World-Cup-Paare mit '/')
    df_bg = big_game_player_scores(con, start_year=2015, end_year=2026, min_matches=15)
    df_bg = df_bg.filter(~pl.col("name").str.contains("/"))
    bg_cols = [
        c
        for c in [
            "name",
            "current_rank",
            "tv_matches",
            "tv_win_pct",
            "weighted_win_pct",
            "stakes_woe_eb_pp",
            "woe_vs_pit_top16_pp",
            "banana_skin_shock_pct",
            "ally_pally_boost_pp",
            "big_game_score",
            "big_game_archetype",
        ]
        if c in df_bg.columns
    ]
    add("big_game_scores", "Big-Game Intelligence (BGPS Solo)", "big_game", _df_to_records(df_bg.select(bg_cols), 80))

    # 4. Champion DNA
    try:
        df_dna = champion_dna_analysis(con, seasons=[2025, 2026], max_world_rank=64, min_matches=5, min_est_avg=80.0)
        dna_cols = [
            c
            for c in [
                "world_rank",
                "name",
                "est_winning_avg",
                "champion_dna_score",
                "player_archetype",
                "win_pct_vs_top10",
                "tv_hold_break",
                "legs_12_pct",
                "tv_woe_pct",
                "pillar_top10",
                "pillar_tv_control",
                "pillar_ceiling_12",
                "pillar_tv_clutch",
                "pillar_timing_consistency",
            ]
            if c in df_dna.columns
        ]
        add("champion_dna", "Champion DNA (2025-2026)", "spieler_dna", _df_to_records(df_dna.select(dna_cols), 64))
    except (duckdb.Error, ValueError, KeyError, OSError):
        add("champion_dna", "Champion DNA (2025-2026)", "spieler_dna", [])

    # 5. Gegner-Effekt, Functional Double, Pressure & Punish (Alle Gegner)
    df_opp = opponent_over_underperformance(con, min_matches=3)
    add("opponent_effect", "Gegner Over-/Underperformance", "gegner_druck", _df_to_records(df_opp, 64))

    df_fd = functional_double_rate(con, min_double_visits=10)
    add("functional_double", "Functional vs. Classical Double%", "gegner_druck", _df_to_records(df_fd, 64))

    df_press = pressure_checkout_summary(con, min_pressure_visits=5)
    add("pressure_checkout", "Checkout unter Druck", "gegner_druck", _df_to_records(df_press, 64))

    df_punish = punish_after_opponent_missed_double(con, min_punish_double_visits=5)
    add("punish_missed_double", "Punish-Checkout nach Gegner-Doppelfehler", "gegner_druck", _df_to_records(df_punish, 64))

    # 5b. Exakte Gegner-Ranglisten-Slices (Top 8, Top 16, Top 32) fuer echte Visit-Level-Filterung
    opp_slices: dict[str, dict[str, Any]] = {}
    for rk in (8, 16, 32):
        key = f"top{rk}"
        opp_slices[key] = {
            "match_rating_v1": _df_to_records(
                player_match_rating_v1(con, min_visits=10, min_matches=1, max_opp_rank=rk), 40
            ),
            "opponent_effect": _df_to_records(
                opponent_over_underperformance(con, min_matches=2, max_opp_rank=rk), 40
            ),
            "functional_double": _df_to_records(
                functional_double_rate(con, min_double_visits=5, max_opp_rank=rk), 40
            ),
            "pressure_checkout": _df_to_records(
                pressure_checkout_summary(con, min_pressure_visits=3, max_opp_rank=rk), 40
            ),
            "punish_missed_double": _df_to_records(
                punish_after_opponent_missed_double(con, min_punish_double_visits=3, max_opp_rank=rk), 40
            ),
        }
    add("opp_rank_slices", "Exakte Gegner-Ranglisten-Slices (Top 8/16/32)", "gegner_druck", opp_slices)

    # 6. Gesamtstats & PDC Open Data
    try:
        tour_kpis = global_tour_summary_kpis(con)
        add("global_tour_kpis", "Tour-weite KPIs", "gesamtstats", _clean_value(tour_kpis))
    except (duckdb.Error, ValueError, KeyError, OSError):
        add("global_tour_kpis", "Tour-weite KPIs", "gesamtstats", {})

    try:
        df_dbl = global_doubles_leaderboard(con, season=None, min_attempts=200)
        add("global_doubles", "Doppelfelder-Leaderboard (PDC)", "gesamtstats", _df_to_records(df_dbl, 30))
    except (duckdb.Error, ValueError, KeyError, OSError):
        add("global_doubles", "Doppelfelder-Leaderboard (PDC)", "gesamtstats", [])

    df_co = global_checkout_leaderboard(con, min_score=100, max_score=170, min_visits=50)
    add("global_checkouts", "High-Checkout Leaderboard (100+)", "gesamtstats", _df_to_records(df_co, 50))

    try:
        df_ll = global_leg_length_distribution(con)
        add("global_leg_lengths", "Leg-Laengen-Verteilung (Darts)", "gesamtstats", _df_to_records(df_ll, 30))
    except (duckdb.Error, ValueError, KeyError, OSError):
        add("global_leg_lengths", "Leg-Laengen-Verteilung (Darts)", "gesamtstats", [])

    try:
        df_trends = global_season_trends(con)
        add("global_season_trends", "Tour-Saison-Trends", "gesamtstats", _df_to_records(df_trends, 30))
    except (duckdb.Error, ValueError, KeyError, OSError):
        add("global_season_trends", "Tour-Saison-Trends", "gesamtstats", [])

    # 7. Empirische PDC Checkout-Kurve (2..170) & Order of Merit
    df_curve = query_pl(
        con,
        """
        SELECT score_left AS score,
               visits AS attempts,
               checked_out AS checkouts,
               ROUND(checkout_pct, 2) AS checkout_pct,
               bogey,
               standard_route
        FROM open_checkout_by_score
        WHERE score_left BETWEEN 2 AND 170
        ORDER BY score_left
        """,
    )
    add("open_checkout_curve", "PDC Empirische Checkout-Kurve (2-170)", "pdc_open", _df_to_records(df_curve, 170))

    df_oom = query_pl(
        con,
        """
        SELECT position AS rank, name, money AS prize_money
        FROM open_order_of_merit
        WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
        ORDER BY position
        LIMIT 64
        """,
    )
    add("open_order_of_merit", "PDC Order of Merit (Top 64)", "pdc_open", _df_to_records(df_oom, 64))

    # 8. WM 2027 Live Engine — ALLE Sessions & ALLE Matches inkl. 5 Saeulen
    try:
        wm_data = fetch_and_cache_wm_2027(force_refresh=refresh_wm)
        df_avg_lkp = query_pl(
            con,
            """
            SELECT o.name, ROUND(501.0 * 3.0 / NULLIF(s.darts_per_leg_won, 0), 2) AS est_avg
            FROM open_player_seasons s
            JOIN (
                SELECT participant_id, name FROM open_order_of_merit
                WHERE month_end = (SELECT MAX(month_end) FROM open_order_of_merit)
            ) o ON s.participant_id = o.participant_id
            WHERE s.season = 2026 AND s.scope = 'all' AND s.darts_per_leg_won > 0
            """,
        )
        avg_lookup = dict(zip(df_avg_lkp["name"].to_list(), df_avg_lkp["est_avg"].to_list(), strict=False))
        df_wm_sess, df_wm_matches = compute_wm_session_scores(wm_data, avg_lookup)
        wm_m_cols = [
            c
            for c in [
                "session_id",
                "session_name",
                "date",
                "round",
                "player1",
                "player2",
                "sets_p1",
                "sets_p2",
                "set_scores_str",
                "avg_p1",
                "avg_p2",
                "parity_avg",
                "total_legs",
                "set_deciders",
                "upset",
                "match_score",
                "pillar_suspense",
                "pillar_leg_drama",
                "pillar_quality",
                "pillar_highlights",
                "pillar_prestige",
            ]
            if c in df_wm_matches.columns
        ]
        add("wm_2027_sessions", "WM 2027 Session-Ranking", "wm_2027", _df_to_records(df_wm_sess))
        add("wm_2027_matches", "WM 2027 Matches", "wm_2027", _df_to_records(df_wm_matches.select(wm_m_cols)))
    except (duckdb.Error, ValueError, KeyError, OSError):
        add("wm_2027_sessions", "WM 2027 Session-Ranking", "wm_2027", [])
        add("wm_2027_matches", "WM 2027 Matches", "wm_2027", [])

    return snapshots


def export_snapshots_sql(snapshots: list[dict[str, Any]], out_path: Path) -> None:
    lines: list[str] = []
    for snap in snapshots:
        key = snap["dataset_key"].replace("'", "''")
        title = snap["title"].replace("'", "''")
        cat = snap["category"].replace("'", "''")
        rc = int(snap["row_count"])
        payload_json = json.dumps(snap["payload"], ensure_ascii=False).replace("'", "''")
        lines.append(
            f"insert into public.studio_snapshots (dataset_key, title, category, row_count, payload) "
            f"values ('{key}', '{title}', '{cat}', {rc}, '{payload_json}'::jsonb) "
            f"on conflict (dataset_key) do update set "
            f"title = excluded.title, category = excluded.category, "
            f"row_count = excluded.row_count, payload = excluded.payload, updated_at = now();"
        )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish Darts Analytics Studio Gold snapshots to Supabase.")
    parser.add_argument("--export-sql", type=Path, default=None, help="Optional: export upsert SQL to file.")
    parser.add_argument("--refresh-wm", action="store_true", help="Fetch latest WM 2027 matches live from dartn.de.")
    args = parser.parse_args()

    con = open_silver_duckdb()
    try:
        snapshots = build_studio_snapshots(con, refresh_wm=args.refresh_wm)
    finally:
        con.close()

    for s in snapshots:
        print(f"  - {s['dataset_key']:24s} ({s['category']:14s}): {s['row_count']} rows")

    if args.export_sql is not None:
        export_snapshots_sql(snapshots, args.export_sql)
        print(f"Exported SQL to {args.export_sql}")
        return

    cfg = SupabaseConfig.from_env()
    client = SupabaseRestClient(cfg)
    client.upsert_rows("studio_snapshots", snapshots, on_conflict="dataset_key", batch_size=5)
    print(f"Published {len(snapshots)} studio snapshots to Supabase.")


if __name__ == "__main__":
    main()
