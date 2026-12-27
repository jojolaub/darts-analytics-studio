"""Gemeinsamer Dashboard-Kontext, Filterzustand und Hilfsfunktionen."""

from __future__ import annotations

from dataclasses import dataclass

import duckdb
import polars as pl


@dataclass
class DashboardContext:
    """Buendelt DB-Verbindung, aktive Filter und Viewport-Einstellungen fuer alle Views."""

    con: duckdb.DuckDBPyConnection
    tournament_scope: str
    selected_tour_label: str
    selected_season: int | None
    selected_season_opt: str | int
    max_opp_rank: int | None
    selected_opp_rank_label: str
    max_display_rank: int | None
    selected_disp_rank_label: str
    min_avg: float
    min_matches: int
    selected_players: list[str]
    all_s2_players: list[str]
    allowed_s2_players: set[str]
    df_rating_all: pl.DataFrame
    df_rating: pl.DataFrame
    cockpit_mode: bool = True

    @property
    def chart_h(self) -> int:
        """Optimierte Standard-Charthoehe fuer Zero-Scroll-Cockpit vs. Komfort-Ansicht."""
        return 390 if self.cockpit_mode else 490

    @property
    def chart_h_tall(self) -> int:
        return 455 if self.cockpit_mode else 540

    @property
    def chart_h_compact(self) -> int:
        return 320 if self.cockpit_mode else 410

    @property
    def table_h(self) -> int:
        return 370 if self.cockpit_mode else 460

    def filter_players(self, df: pl.DataFrame, name_col: str = "player_name") -> pl.DataFrame:
        """Wendet die aktiven Anzeige-Filter (Min. Avg, Rangliste, Spielerauswahl) an."""
        if len(df) == 0:
            return df
        out = df.filter(pl.col(name_col).is_in(self.allowed_s2_players))
        if self.max_display_rank is not None and "world_rank" in out.columns:
            out = out.filter(pl.col("world_rank") <= self.max_display_rank)
        if self.selected_players:
            out = out.filter(pl.col(name_col).is_in(self.selected_players))
        return out
