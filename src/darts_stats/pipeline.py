"""End-to-End Medallion Pipeline: Raw -> Silver -> Gold fuer Phase 1 & Phase 2."""

from __future__ import annotations

import duckdb
import polars as pl

from darts_stats.config import GOLD_DIR, ensure_directories
from darts_stats.db import get_connection
from darts_stats.ingestion.calibrated_stage2_generator import generate_calibrated_stage2_dataset
from darts_stats.ingestion.open_data import ingest_open_data
from darts_stats.metrics.champion_dna import champion_dna_analysis
from darts_stats.metrics.functional_double import functional_double_rate
from darts_stats.metrics.level_scaling import (
    performance_by_opponent_avg,
    performance_by_opponent_rank,
)
from darts_stats.metrics.match_excitement import rank_matches_by_excitement
from darts_stats.metrics.open_data_insights import clutch_vs_normal_doubles
from darts_stats.metrics.opponent_effect import opponent_over_underperformance
from darts_stats.metrics.pressure_checkout import (
    pressure_checkout_buckets,
    pressure_checkout_summary,
)
from darts_stats.metrics.punish_missed_double import punish_after_opponent_missed_double
from darts_stats.metrics.transition_effects import (
    checkout_after_opponent_transition,
    opponent_checkout_after_my_transition,
    own_flow_checkout_and_setup_architect,
)


def _save_gold(name: str, df: pl.DataFrame) -> None:
    """Speichert eine Gold-Metrik sowohl als Parquet (fuer DuckDB/Polars) als auch als CSV."""
    df.write_parquet(GOLD_DIR / f"{name}.parquet")
    df.write_csv(GOLD_DIR / f"{name}.csv")


def run_pipeline(num_sim_matches: int = 600, seed: int = 42) -> dict[str, pl.DataFrame]:
    """Fuehrt die gesamte Pipeline aus und gibt alle Gold-Tabellen als Polars DataFrames zurueck."""
    ensure_directories()
    try:
        con = get_connection()
    except duckdb.IOException:
        print("Hinweis: data/darts.duckdb ist gerade gesperrt – nutze In-Memory-DuckDB fuer Silver/Gold-Parquet.")
        con = duckdb.connect(":memory:")
    try:
        print("=== 1. INGESTION: Echte PDC Open Data (Darts Nightly) -> Silver ===")
        open_counts = ingest_open_data(con)
        for tbl, cnt in open_counts.items():
            print(f"  - {tbl}: {cnt:,} Zeilen")

        print("\n=== 2. INGESTION: Kalibrierte Stufe-1/2-Daten (2026 PDC-Parameter) -> Silver ===")
        stage2_counts = generate_calibrated_stage2_dataset(con, num_matches=num_sim_matches, seed=seed)
        for tbl, cnt in stage2_counts.items():
            print(f"  - {tbl}: {cnt:,} Zeilen")

        print("\n=== 3. GOLD METRIKEN BERECHNEN ===")
        _, rank_scaling_summary = performance_by_opponent_rank(con, min_matches_total=5)
        gold_tables: dict[str, pl.DataFrame] = {
            "pdc_real_champion_dna": champion_dna_analysis(con, seasons=[2025, 2026], max_world_rank=40),
            "pdc_real_clutch_doubles": clutch_vs_normal_doubles(con, season=2026),
            "stage1_opponent_over_under": opponent_over_underperformance(con, min_matches=5),
            "stage1_level_scaling_by_rank": rank_scaling_summary,
            "stage1_level_scaling_by_opp_avg": performance_by_opponent_avg(con, min_matches=5),
            "stage2_functional_double": functional_double_rate(con, min_double_visits=20, min_matches=5),
            "stage2_pressure_summary": pressure_checkout_summary(con, min_pressure_visits=15, min_matches=5),
            "stage2_pressure_buckets": pressure_checkout_buckets(con, min_visits_per_bucket=10),
            "stage2_punish_missed_double": punish_after_opponent_missed_double(
                con, min_punish_double_visits=10, min_matches=5
            ),
            "stage2_transition_my_resilience": checkout_after_opponent_transition(
                con, min_shock_visits=5, min_matches=5
            ),
            "stage2_transition_opp_shock": opponent_checkout_after_my_transition(
                con, min_induced_visits=5, min_matches=5
            ),
            "stage2_transition_flow_architect": own_flow_checkout_and_setup_architect(
                con, min_flow_visits=5, min_matches=5
            ),
            "stage2_match_excitement_ranking": rank_matches_by_excitement(con, limit=650),
        }

        for name, df in gold_tables.items():
            _save_gold(name, df)
            print(f"  - Gold gespeichert: {name} ({len(df)} Zeilen)")

        print("\n" + "=" * 80)
        print("A) ECHTE PDC 2026 OPEN DATA: Top 8 Clutch-vs-Normal Doppel-Delta (Deciding Legs)")
        print("=" * 80)
        print(gold_tables["pdc_real_clutch_doubles"].head(8))

        print("\n" + "=" * 80)
        print("B) STUFE 1 (Kalibriert): Gegner Over-/Underperformance gegen Spieler A")
        print("   (Quotient < 1.00 = Gegner spielen schwaecher als ihr eigener Schnitt)")
        print("=" * 80)
        print(gold_tables["stage1_opponent_over_under"].head(8))

        print("\n" + "=" * 80)
        print("C) STUFE 2 (Kalibriert): Functional Doppelquote vs. Klassische Doppelquote")
        print("=" * 80)
        print(gold_tables["stage2_functional_double"].head(8))

        print("\n" + "=" * 80)
        print("D) STUFE 2 (Kalibriert): Checkout unter Druck (Gegner < 60 / < 100 vs. > 170)")
        print("=" * 80)
        print(gold_tables["stage2_pressure_summary"].head(8))

        print("\n" + "=" * 80)
        print("E) STUFE 2 (Kalibriert): PUNISH SCORE nach vergebenen Gegner-Doppel-Darts")
        print("=" * 80)
        print(gold_tables["stage2_punish_missed_double"].head(8))

        return gold_tables
    finally:
        con.close()


if __name__ == "__main__":
    run_pipeline()
