"""Darts Analytics Studio — Broadcast Cockpit Edition (Multi-Level, Zero-Scroll & Vollbild).

Starten mit:
    uv run streamlit run app/dashboard.py
"""

from __future__ import annotations

import duckdb
import polars as pl
import streamlit as st

from darts_stats.config import SILVER_DIR
from darts_stats.db import query_pl
from darts_stats.metrics.match_rating import player_match_rating_v1
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import inject_cockpit_theme, render_fullscreen_button
from darts_stats.ui.views.big_game import render_big_game
from darts_stats.ui.views.global_stats import render_global_stats
from darts_stats.ui.views.match_ranking import render_match_ranking
from darts_stats.ui.views.opponent_pressure import render_opponent_pressure
from darts_stats.ui.views.overview import render_overview
from darts_stats.ui.views.pdc_open import render_pdc_open_data
from darts_stats.ui.views.player_dna import render_player_dna
from darts_stats.ui.views.wm_2027 import render_wm_2027

st.set_page_config(
    page_title="Darts Analytics Studio",
    layout="wide",
    initial_sidebar_state="collapsed",
)

WORKSPACES = [
    "Uebersicht",
    "WM 2027",
    "Gesamtstats",
    "Big-Game",
    "Match-Ranking",
    "Spieler-DNA",
    "Gegner & Druck",
    "PDC Open Data",
]


@st.cache_resource
def get_db() -> duckdb.DuckDBPyConnection:
    """In-Memory-DuckDB mit Views direkt auf 02_silver/*.parquet (keine Datei-Locks)."""
    parquet_files = sorted(SILVER_DIR.glob("*.parquet"))
    if not parquet_files:
        st.error(
            f"Keine Silver-Parquet-Dateien in `{SILVER_DIR}` gefunden. "
            "Bitte fuehre zuerst `uv run python -m darts_stats.pipeline` aus."
        )
        st.stop()
    con = duckdb.connect(":memory:")
    for pq in parquet_files:
        tbl = pq.stem
        pq_sql = str(pq).replace("\\", "/")
        con.execute(f"CREATE OR REPLACE VIEW {tbl} AS SELECT * FROM read_parquet('{pq_sql}')")
    return con


def get_available_seasons(con: duckdb.DuckDBPyConnection) -> list[int]:
    df = query_pl(
        con,
        "SELECT DISTINCT season FROM open_player_seasons WHERE season IS NOT NULL ORDER BY season DESC",
    )
    return [int(s) for s in df["season"].to_list()]


def get_stage2_players(con: duckdb.DuckDBPyConnection) -> list[str]:
    df = query_pl(
        con,
        "SELECT player_name FROM visits GROUP BY player_name ORDER BY MIN(player_rank), player_name",
    )
    return df["player_name"].to_list()


def main() -> None:
    con = get_db()

    # Initialisiere Default-Filter & Cockpit-Status im Session State
    if "nav_workspace" not in st.session_state or st.session_state["nav_workspace"] not in WORKSPACES:
        st.session_state["nav_workspace"] = "Uebersicht"
    if "cockpit_mode" not in st.session_state:
        st.session_state["cockpit_mode"] = True

    inject_cockpit_theme(cockpit_mode=bool(st.session_state["cockpit_mode"]))

    seasons = get_available_seasons(con)
    season_options: list[str | int] = ["Alle Jahre"] + seasons
    all_s2_players = get_stage2_players(con)

    tour_label_map = {
        "Alle Turniere": "all",
        "Nur Major-Turniere": "majors",
        "Nur TV-Turniere (inkl. Majors & ET)": "tv",
        "Nur Floor / ProTour": "floor",
    }
    rank_map = {
        "Alle Gegner": None,
        "Nur gegen Top 8": 8,
        "Nur gegen Top 16": 16,
        "Nur gegen Top 20": 20,
        "Nur gegen Top 32": 32,
    }
    display_rank_map = {
        "Alle Spieler": None,
        "Top 8 Weltrangliste": 8,
        "Top 16 Weltrangliste": 16,
        "Top 20 Weltrangliste": 20,
        "Top 32 Weltrangliste": 32,
        "Top 64 Weltrangliste (PDC Open Data)": 64,
    }

    # -------------------------------------------------------------------------
    # TOP COMMAND BAR (BRAND + EBENE-1-NAVIGATION + FILTER-POPOVER + VOLLBILD)
    # -------------------------------------------------------------------------
    c_brand, c_nav, c_flt, c_fs = st.columns([1.22, 5.26, 0.72, 0.72], vertical_alignment="center")

    with c_brand:
        st.markdown(
            """
            <div class="brand-wrap">
                <div class="brand-mark">DA</div>
                <div>
                    <div class="brand-title">Darts Analytics</div>
                    <div class="brand-sub">Telemetry Cockpit</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c_nav:
        active_workspace = st.segmented_control(
            "Hauptnavigation",
            options=WORKSPACES,
            required=True,
            label_visibility="collapsed",
            width="stretch",
            key="nav_workspace",
        )

    with c_flt, st.popover("Filter", width="stretch"):
        st.markdown("**Globale Daten- & Anzeige-Filter**")
        f_col1, f_col2 = st.columns(2)
        with f_col1:
            selected_tour_label = st.selectbox(
                "Turnier-Kategorie",
                options=list(tour_label_map.keys()),
                index=0,
                key="flt_tour",
            )
            selected_season_opt = st.selectbox(
                "Jahr / Saison (PDC Open Data)",
                options=season_options,
                index=1 if len(season_options) > 1 else 0,
                key="flt_season",
            )
            selected_opp_rank_label = st.selectbox(
                "Einbezogene Gegner (Order of Merit)",
                options=list(rank_map.keys()),
                index=0,
                key="flt_opp_rank",
            )
        with f_col2:
            selected_disp_rank_label = st.selectbox(
                "Angezeigte Spieler (Rangliste)",
                options=list(display_rank_map.keys()),
                index=0,
                key="flt_disp_rank",
            )
            min_avg = st.slider("Min. 3-Dart-Average", 75.0, 102.0, 85.0, 0.5, key="flt_min_avg")
            min_matches = st.slider("Min. Spiele (Stichprobe)", 1, 40, 5, 1, key="flt_min_matches")

        selected_players = st.multiselect(
            "Einzelne Spieler herausgreifen (leer = alle)",
            options=all_s2_players,
            default=[],
            key="flt_players",
        )
        st.divider()
        st.toggle(
            "Zero-Scroll Cockpit-Modus (kompakte Hoehen fuer Vollbild)",
            key="cockpit_mode",
        )

    with c_fs:
        render_fullscreen_button()

    # Optional: Dezente Info-Sidebar (standardmaessig eingeklappt fuer maximale Breite)
    with st.sidebar:
        st.markdown('<div class="panel-kicker">Studio Architektur</div>', unsafe_allow_html=True)
        st.markdown("**Darts Analytics Cockpit**")
        st.caption(
            "Alle Filter liegen oben rechts im Button **Filter**, damit dir 100 % der Bildschirmbreite "
            "fuer nebeneinander liegende Charts im Vollbild zur Verfuegung stehen."
        )
        st.divider()
        st.markdown("**Datenquellen**")
        st.caption(
            "- **WM 2027 Live & Sessions:** `dartn.de` (98+ Spiele, 25+ Sessions)\n"
            "- **PDC Open Data:** Echte Saison-, Major- & Order-of-Merit-Daten bis 2026\n"
            "- **Stufe-2-Telemetrie:** Auf 2026er PDC-Top-32 kalibrierte Match- & Visit-Logs"
        )

    tournament_scope = tour_label_map[selected_tour_label]
    selected_season: int | None = None if selected_season_opt == "Alle Jahre" else int(selected_season_opt)
    max_opp_rank = rank_map[selected_opp_rank_label]
    max_display_rank = display_rank_map[selected_disp_rank_label]

    # Kompakte aktive Filter-Statuszeile (zeigt sofort, was aktiv ist)
    active_pills = [
        f"Turnier: {selected_tour_label}",
        f"Gegner: {selected_opp_rank_label}",
        f"Fokus: {selected_disp_rank_label}",
        f"Min. Avg {min_avg:.1f}",
        f"Min. {min_matches} Sp.",
        f"PDC-Jahr: {selected_season_opt}",
    ]
    if selected_players:
        active_pills.append(f"Spieler: {', '.join(selected_players[:3])}{' ...' if len(selected_players) > 3 else ''}")

    st.markdown(
        '<div class="filter-pill-bar">'
        + "".join(f'<span class="filter-pill">{p}</span>' for p in active_pills)
        + "</div>",
        unsafe_allow_html=True,
    )

    # Basis-Spielermenge (schnell & wiederverwendbar fuer alle Views)
    df_rating_all = player_match_rating_v1(
        con,
        min_visits=20,
        min_matches=min_matches,
        tournament_scope=tournament_scope,
        max_opp_rank=max_opp_rank,
    )
    allowed_s2_players = set(df_rating_all.filter(pl.col("overall_avg") >= min_avg)["player_name"].to_list())

    ctx = DashboardContext(
        con=con,
        tournament_scope=tournament_scope,
        selected_tour_label=selected_tour_label,
        selected_season=selected_season,
        selected_season_opt=selected_season_opt,
        max_opp_rank=max_opp_rank,
        selected_opp_rank_label=selected_opp_rank_label,
        max_display_rank=max_display_rank,
        selected_disp_rank_label=selected_disp_rank_label,
        min_avg=min_avg,
        min_matches=min_matches,
        selected_players=selected_players,
        all_s2_players=all_s2_players,
        allowed_s2_players=allowed_s2_players,
        df_rating_all=df_rating_all,
        df_rating=pl.DataFrame(),
        cockpit_mode=bool(st.session_state["cockpit_mode"]),
    )
    ctx.df_rating = ctx.filter_players(df_rating_all)

    # -------------------------------------------------------------------------
    # LAZY ROUTER (NUR DIE AKTIVE EBENE WIRD BERECHNET -> 4X SCHNELLER!)
    # -------------------------------------------------------------------------
    if active_workspace == "Uebersicht":
        render_overview(ctx)
    elif active_workspace == "WM 2027":
        render_wm_2027(ctx)
    elif active_workspace == "Gesamtstats":
        render_global_stats(ctx)
    elif active_workspace == "Big-Game":
        render_big_game(ctx)
    elif active_workspace == "Match-Ranking":
        render_match_ranking(ctx)
    elif active_workspace == "Spieler-DNA":
        render_player_dna(ctx)
    elif active_workspace == "Gegner & Druck":
        render_opponent_pressure(ctx)
    elif active_workspace == "PDC Open Data":
        render_pdc_open_data(ctx)


if __name__ == "__main__":
    main()
