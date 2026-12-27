"""Darts Advanced Analytics Dashboard — Editorial Dark-Blue Edition.

Starten mit:
    uv run streamlit run app/dashboard.py
"""

from __future__ import annotations

import duckdb
import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from darts_stats.config import SILVER_DIR
from darts_stats.db import query_pl
from darts_stats.ingestion.wm_2027_scraper import fetch_and_cache_wm_2027
from darts_stats.metrics.bonus_metrics import (
    bounce_back_tilt_index,
    pdc_power_scoring_and_control,
)
from darts_stats.metrics.champion_dna import champion_dna_analysis
from darts_stats.metrics.functional_double import functional_double_rate
from darts_stats.metrics.level_scaling import (
    performance_by_opponent_avg,
    performance_by_opponent_rank,
    real_pdc_woe_by_opponent_rank,
)
from darts_stats.metrics.match_excitement import rank_matches_by_excitement
from darts_stats.metrics.match_rating import player_match_rating_v1
from darts_stats.metrics.open_data_insights import favorite_doubles_profile
from darts_stats.metrics.opponent_effect import opponent_over_underperformance
from darts_stats.metrics.opponent_reaction import (
    functional_double_after_opponent_error,
    punish_weak_opponent_visit,
    response_to_strong_opponent_visit,
)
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
from darts_stats.metrics.wm_live_engine import (
    compute_wm_session_scores,
    evaluate_live_set_match,
    load_wm_live_data,
)

st.set_page_config(
    page_title="Darts Analytics Studio",
    layout="wide",
    initial_sidebar_state="expanded",
)

# -----------------------------------------------------------------------------
# EDITORIAL DARK-BLUE THEME (kein Standard-Template, keine Emojis)
# -----------------------------------------------------------------------------
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', 'Segoe UI', system-ui, sans-serif;
    }
    .stApp {
        background: radial-gradient(ellipse at 18% 0%, #111D38 0%, #070B14 52%, #050810 100%);
    }
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B1222 0%, #070B14 100%);
        border-right: 1px solid rgba(96, 165, 250, 0.14);
    }
    .header-kicker {
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: #60A5FA;
        margin-bottom: 0.2rem;
    }
    .header-title {
        font-size: 1.95rem;
        font-weight: 700;
        color: #F8FAFC;
        letter-spacing: -0.025em;
        margin: 0 0 0.25rem 0;
        line-height: 1.15;
    }
    .header-sub {
        font-size: 0.92rem;
        color: #94A3B8;
        margin-bottom: 1.1rem;
    }
    .filter-pill-bar {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin-bottom: 1.1rem;
    }
    .filter-pill {
        background: rgba(30, 58, 138, 0.24);
        border: 1px solid rgba(96, 165, 250, 0.25);
        color: #BFDBFE;
        font-size: 0.75rem;
        font-weight: 500;
        padding: 0.22rem 0.65rem;
        border-radius: 999px;
        letter-spacing: 0.01em;
    }
    .section-kicker {
        font-size: 0.70rem;
        font-weight: 700;
        letter-spacing: 0.12em;
        text-transform: uppercase;
        color: #60A5FA;
        margin-bottom: 0.1rem;
    }
    .section-title {
        font-size: 1.18rem;
        font-weight: 600;
        color: #F1F5F9;
        margin: 0 0 0.2rem 0;
    }
    .section-note {
        font-size: 0.84rem;
        color: #94A3B8;
        margin-bottom: 0.6rem;
    }
    div[data-testid="stMetric"] {
        background: linear-gradient(155deg, rgba(15, 23, 42, 0.92), rgba(11, 18, 34, 0.96));
        border: 1px solid rgba(96, 165, 250, 0.18);
        border-top: 2px solid #3B82F6;
        border-radius: 0.55rem;
        padding: 0.9rem 1.05rem;
        font-variant-numeric: tabular-nums;
    }
    div[data-testid="stMetric"] label {
        color: #94A3B8 !important;
        font-size: 0.76rem !important;
        font-weight: 600 !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {
        color: #F8FAFC !important;
        font-size: 1.45rem !important;
        font-weight: 700 !important;
    }
    button[data-baseweb="tab"] {
        font-size: 0.86rem !important;
        font-weight: 600 !important;
        color: #94A3B8 !important;
        letter-spacing: 0.01em;
        padding-bottom: 0.65rem !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #93C5FD !important;
    }
    div[data-testid="stPopover"] button {
        border: 1px solid rgba(96, 165, 250, 0.30) !important;
        background: rgba(15, 23, 42, 0.85) !important;
        color: #93C5FD !important;
        font-size: 0.78rem !important;
        font-weight: 600 !important;
        padding: 0.25rem 0.75rem !important;
    }
    div[data-testid="stPopover"] button:hover {
        border-color: #60A5FA !important;
        color: #F8FAFC !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def style_fig(fig: go.Figure, height: int = 440) -> go.Figure:
    """Einheitliches dunkles Editorial-Blue-Design fuer alle Plotly-Charts."""
    fig.update_layout(
        template="plotly_dark",
        height=height,
        paper_bgcolor="rgba(11, 18, 34, 0.82)",
        plot_bgcolor="rgba(7, 11, 20, 0.72)",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#CBD5E1", "size": 12},
        title={"font": {"size": 14, "color": "#F8FAFC"}, "x": 0.01},
        margin={"l": 18, "r": 18, "t": 48, "b": 22},
        xaxis={
            "gridcolor": "rgba(148, 163, 184, 0.09)",
            "zerolinecolor": "rgba(148, 163, 184, 0.24)",
            "linecolor": "rgba(148, 163, 184, 0.14)",
        },
        yaxis={
            "gridcolor": "rgba(148, 163, 184, 0.09)",
            "zerolinecolor": "rgba(148, 163, 184, 0.24)",
            "linecolor": "rgba(148, 163, 184, 0.14)",
        },
        legend={
            "bgcolor": "rgba(11, 18, 34, 0.65)",
            "bordercolor": "rgba(96, 165, 250, 0.16)",
            "borderwidth": 1,
            "font": {"size": 11},
        },
        hoverlabel={
            "bgcolor": "#0F172A",
            "bordercolor": "#3B82F6",
            "font": {"color": "#F8FAFC", "size": 12},
        },
    )
    return fig


def section_header(kicker: str, title: str, subtitle: str, explain_md: str) -> None:
    """Eleganter Abschnitts-Header mit integriertem Explain-Popover (nativ gerendertes Markdown)."""
    c_title, c_pop = st.columns([5.5, 1.0], vertical_alignment="center")
    with c_title:
        st.markdown(
            f'<div class="section-kicker">{kicker}</div>'
            f'<div class="section-title">{title}</div>'
            f'<div class="section-note">{subtitle}</div>',
            unsafe_allow_html=True,
        )
    with c_pop, st.popover("Explain", width="stretch"):
        st.markdown(explain_md)


@st.cache_resource
def get_db() -> duckdb.DuckDBPyConnection:
    """Erstellt eine In-Memory-DuckDB mit Views direkt auf 02_silver/*.parquet (keine Datei-Locks!)."""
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


def filter_displayed_players(
    df: pl.DataFrame,
    allowed_players: set[str],
    max_display_rank: int | None,
    selected_players: list[str],
    name_col: str = "player_name",
) -> pl.DataFrame:
    out = df.filter(pl.col(name_col).is_in(allowed_players))
    if max_display_rank is not None and "world_rank" in out.columns:
        out = out.filter(pl.col("world_rank") <= max_display_rank)
    if selected_players:
        out = out.filter(pl.col(name_col).is_in(selected_players))
    return out


def main() -> None:
    con = get_db()

    # -------------------------------------------------------------------------
    # SIDEBAR: KLARE TRENNUNG VON DATENBASIS-FILTERN & ANZEIGE-FILTERN
    # -------------------------------------------------------------------------
    st.sidebar.markdown('<div class="header-kicker">Filter-Kontrolle</div>', unsafe_allow_html=True)

    # 1) Turnier- & Zeit-Scope (Datenbasis)
    st.sidebar.markdown("**1. Turnier- & Zeit-Basis**")
    tour_label_map = {
        "Alle Turniere": "all",
        "Nur Major-Turniere": "majors",
        "Nur TV-Turniere (inkl. Majors & ET)": "tv",
        "Nur Floor / ProTour": "floor",
    }
    selected_tour_label = st.sidebar.selectbox(
        "Turnier-Kategorie",
        options=list(tour_label_map.keys()),
        index=0,
    )
    tournament_scope = tour_label_map[selected_tour_label]

    seasons = get_available_seasons(con)
    season_options: list[str | int] = ["Alle Jahre"] + seasons
    selected_season_opt = st.sidebar.selectbox(
        "Jahr / Saison (PDC Open Data)",
        options=season_options,
        index=1 if len(season_options) > 1 else 0,
    )
    selected_season: int | None = (
        None if selected_season_opt == "Alle Jahre" else int(selected_season_opt)
    )

    # 2) Gegner-Qualitaet (WER fliesst in die Berechnung ein?)
    st.sidebar.markdown("**2. Gegner-Qualitaet (Datenbasis)**")
    rank_map = {
        "Alle Gegner": None,
        "Nur gegen Top 8": 8,
        "Nur gegen Top 16": 16,
        "Nur gegen Top 20": 20,
        "Nur gegen Top 32": 32,
    }
    selected_opp_rank_label = st.sidebar.selectbox(
        "Einbezogene Gegner (Order of Merit)",
        options=list(rank_map.keys()),
        index=0,
        help="Steuert, welche Spiele in die Kennzahlen einfliessen (z. B. nur Duelle gegen Top-16- oder Top-20-Spieler).",
    )
    max_opp_rank = rank_map[selected_opp_rank_label]

    # 3) Angezeigte Spieler (Fokus)
    st.sidebar.markdown("**3. Angezeigte Spieler (Fokus)**")
    display_rank_map = {
        "Alle Spieler": None,
        "Top 8 Weltrangliste": 8,
        "Top 16 Weltrangliste": 16,
        "Top 20 Weltrangliste": 20,
        "Top 32 Weltrangliste": 32,
        "Top 64 Weltrangliste (PDC Open Data)": 64,
    }
    selected_disp_rank_label = st.sidebar.selectbox(
        "Ranglisten-Filter (angezeigte Spieler)",
        options=list(display_rank_map.keys()),
        index=0,
    )
    max_display_rank = display_rank_map[selected_disp_rank_label]

    min_avg = st.sidebar.slider(
        "Min. 3-Dart-Average",
        min_value=75.0,
        max_value=102.0,
        value=85.0,
        step=0.5,
    )

    min_matches = st.sidebar.slider(
        "Min. Spiele (Stichprobe)",
        min_value=1,
        max_value=40,
        value=5,
        step=1,
        help="Mindestanzahl an Matches im gewaehlten Turnier- & Gegner-Filter.",
    )

    all_s2_players = get_stage2_players(con)
    selected_players = st.sidebar.multiselect(
        "Einzelne Spieler herausgreifen (leer = alle)",
        options=all_s2_players,
        default=[],
    )

    st.sidebar.divider()
    st.sidebar.caption(
        "Datenbasis: Echte PDC Open Data (bis 2026, inkl. Order of Merit & Major-Splits) "
        "sowie auf echten 2026er PDC-Top-32-Parametern kalibrierte Match- & Visit-Logs."
    )

    # -------------------------------------------------------------------------
    # HEADER & ACTIVE FILTER PILLS
    # -------------------------------------------------------------------------
    st.markdown(
        '<div class="header-kicker">Performance Telemetry • Stage 1 & Stage 2</div>'
        '<div class="header-title">Darts Analytics Studio</div>'
        '<div class="header-sub">Kontextbasierte Metriken fuer Gegner-Einfluss, Druck-Resilienz, '
        'Punish-Effizienz und Match-Qualitaet.</div>',
        unsafe_allow_html=True,
    )

    pills = [
        f"Turnier: {selected_tour_label}",
        f"Gegner-Basis: {selected_opp_rank_label}",
        f"Spieler-Fokus: {selected_disp_rank_label}",
        f"Min. Avg: {min_avg:.1f}",
        f"Min. Spiele: {min_matches}",
        f"PDC-Jahr: {selected_season_opt}",
    ]
    st.markdown(
        '<div class="filter-pill-bar">'
        + "".join(f'<span class="filter-pill">{p}</span>' for p in pills)
        + "</div>",
        unsafe_allow_html=True,
    )

    # -------------------------------------------------------------------------
    # LIVE-ABFRAGEN (ALLE CHARTS REAGIEREN SOFORT AUF ALLE FILTER)
    # -------------------------------------------------------------------------
    df_rating_all = player_match_rating_v1(
        con,
        min_visits=20,
        min_matches=min_matches,
        tournament_scope=tournament_scope,
        max_opp_rank=max_opp_rank,
    )
    allowed_s2_players = set(
        df_rating_all.filter(pl.col("overall_avg") >= min_avg)["player_name"].to_list()
    )

    df_rating = filter_displayed_players(
        df_rating_all, allowed_s2_players, max_display_rank, selected_players
    )
    df_opp = filter_displayed_players(
        opponent_over_underperformance(
            con,
            min_matches=min_matches,
            tournament_scope=tournament_scope,
            max_opp_rank=max_opp_rank,
        ),
        allowed_s2_players,
        max_display_rank,
        selected_players,
    )
    df_func = filter_displayed_players(
        functional_double_rate(
            con,
            min_double_visits=max(5, min_matches * 2),
            tournament_scope=tournament_scope,
            max_opp_rank=max_opp_rank,
            min_matches=min_matches,
        ),
        allowed_s2_players,
        max_display_rank,
        selected_players,
    )
    df_punish = filter_displayed_players(
        punish_after_opponent_missed_double(
            con,
            min_punish_double_visits=max(3, min_matches),
            tournament_scope=tournament_scope,
            max_opp_rank=max_opp_rank,
            min_matches=min_matches,
        ),
        allowed_s2_players,
        max_display_rank,
        selected_players,
    )
    df_tilt = filter_displayed_players(
        bounce_back_tilt_index(
            con,
            low_threshold=45,
            min_low_events=max(3, min_matches),
            tournament_scope=tournament_scope,
            max_opp_rank=max_opp_rank,
            min_matches=min_matches,
        ),
        allowed_s2_players,
        max_display_rank,
        selected_players,
    )
    df_pdc_power = pdc_power_scoring_and_control(
        con,
        season=selected_season,
        tournament_scope=tournament_scope,
        max_world_rank=max_display_rank,
        min_matches=min_matches,
        min_est_avg=min_avg,
    )
    if selected_players:
        df_pdc_power = df_pdc_power.filter(pl.col("name").is_in(selected_players))

    # KPI-Leiste
    k1, k2, k3, k4 = st.columns(4)
    if len(df_rating) > 0:
        r0 = df_rating.row(0, named=True)
        k1.metric("Top Match Rating v1", f"{r0['match_rating_v1']:.1f} / 100", r0["player_name"])
    else:
        k1.metric("Top Match Rating v1", "—", "Filter lockern")

    if len(df_opp) > 0:
        o0 = df_opp.row(0, named=True)
        k2.metric(
            "Gegner-Avg-Effekt",
            f"{o0['over_under_quotient']:.3f} ({o0['avg_delta_pts']:+.2f})",
            o0["player_name"],
        )
    else:
        k2.metric("Gegner-Avg-Effekt", "—", "Filter lockern")

    if len(df_punish) > 0:
        p0 = df_punish.row(0, named=True)
        k3.metric("Top Punish Score", f"{p0['punish_score']:.1f} / 100", p0["player_name"])
    else:
        k3.metric("Top Punish Score", "—", "Filter lockern")

    if len(df_pdc_power) > 0:
        cl_val = df_pdc_power.filter(
            pl.col("clutch_delta_pp").is_not_null() & (pl.col("clutch_attempts") >= 8)
        ).sort("clutch_delta_pp", descending=True)
        if len(cl_val) > 0:
            c0 = cl_val.row(0, named=True)
            k4.metric(
                f"PDC Clutch-Delta ({selected_season_opt})",
                f"{c0['clutch_delta_pp']:+.1f} pp",
                c0["name"],
            )
        else:
            k4.metric("PDC Clutch-Delta", "—", "Zu wenig Clutch-Darts")
    else:
        k4.metric("PDC Clutch-Delta", "—", "Filter lockern")

    st.markdown("<div style='height:0.5rem'></div>", unsafe_allow_html=True)

    # -------------------------------------------------------------------------
    # 11 KLARE TABS OHNE EMOJIS (WM 2027 LIVE & SESSIONS + ALLE WEITEREN TABS)
    # -------------------------------------------------------------------------
    tab_wm, tab_mrank, tab_dna, tab1, tab2, tab_lvl, tab3, tab4, tab_trans, tab5, tab6 = st.tabs(
        [
            "WM 2027 Live & Sessions",
            "Match-Ranking (Excitement)",
            "Champion-DNA",
            "Match Rating v1",
            "Gegner-Effekt",
            "Level-Scaling",
            "Druck-Swing & Functional",
            "Punish (Doppelfehler)",
            "Finish-Uebergang",
            "Gegner-Aufnahmen & Tilt",
            "Echte PDC Open Data",
        ]
    )

    # =========================================================================
    # TAB WM 2027: LIVE SATZMODUS-ENGINE (LMEI) & SESSION SCORES
    # =========================================================================
    with tab_wm:
        section_header(
            "2027 PDC World Darts Championship • Alexandra Palace • Satzmodus Live",
            "WM 2027 Live-Tracker & Session-Ranking",
            "Echtzeit-Bewertung im WM-Satzmodus (inkl. 2-Legs-Vorsprung Tie-Break im Entscheidungssatz), Live-Spannungskurve, 5-Saeulen-Profil und WM-Session-Scores.",
            """
            **Besonderheiten des WM-Satzmodus:**
            - **Zwei-Ebenen-Win-Probability:** Normale Saetze gehen *First to 3 Legs*; der Entscheidungssatz nutzt die echte WM-Tie-Break-Regel (*2 Legs Vorsprung bis 5:5 Sudden Death*).
            - **Live-Leverage (`0–100`):** Misst, wie stark *genau das aktuell laufende Leg* die Match-Siegwahrscheinlichkeit verschiebt (bei `2:2` in Satz 5 oder im Tie-Break explodiert die Leverage!).
            - **Live Watch-Now Score (`LMEI`):** `45 % Running Quality & Drama (mit Early-Leg-Shrinkage) + 35 % Live-Leverage + 20 % WM-Prestige`.
            - **Live-Feed-Anbindung:** Aktualisiert sich per `@st.fragment(run_every="5s")` automatisch aus `data/01_raw/wm_2027_live.json` oder einer optionalen Live-JSON-URL (z. B. eigener DartConnect-/Sportradar-/Autodarts-Proxy).
            - **WM Session Score:** Arithmetischer Durchschnitt aller Match-Ranking-Scores einer gespielten WM-Session.
            """,
        )

        lc1, lc2, lc3 = st.columns([1.6, 1.0, 1.0])
        with lc1:
            live_feed_url = st.text_input(
                "Optional: Externe Live-JSON-URL (leer = Live-Daten von dartn.de)",
                value="",
                placeholder="https://.../live_match.json",
                key="wm_live_url",
            )
        with lc2:
            st.markdown("<div style='height:1.65rem'></div>", unsafe_allow_html=True)
            if st.button("Jetzt live von dartn.de laden", width="stretch", key="btn_dartn_refresh"):
                try:
                    st.session_state.wm_dartn_data = fetch_and_cache_wm_2027(force_refresh=True)
                    st.session_state.pop("wm_live_override", None)
                    st.success("Aktuelle WM-2027-Ergebnisse frisch von dartn.de geladen!")
                except OSError as exc:
                    st.warning(f"Live-Abruf fehlgeschlagen ({exc}). Nutze lokalen Cache.")
        with lc3:
            st.markdown("<div style='height:1.65rem'></div>", unsafe_allow_html=True)
            auto_refresh_live = st.checkbox(
                "Live Auto-Refresh (alle 5 Sek.)",
                value=True,
                key="wm_auto_refresh",
            )

        # Lade echte WM-2027-Daten (alle 25+ Sessions & 98+ Spiele von dartn.de Cache / Live)
        if "wm_dartn_data" not in st.session_state:
            try:
                st.session_state.wm_dartn_data = fetch_and_cache_wm_2027(force_refresh=False)
            except OSError:
                st.session_state.wm_dartn_data = load_wm_live_data(feed_url=None)
        wm_full_data = st.session_state.wm_dartn_data

        # Echte 2026er PDC-Averages als Lookup fuer die WM-Spieler laden
        avg_lookup_rows = query_pl(
            con,
            """
            SELECT LOWER(name) AS lname, ROUND(501.0 / NULLIF(darts_per_leg_won, 0) * 3.0, 2) AS avg_est
            FROM open_player_seasons
            WHERE season = 2026 AND scope = 'all' AND darts_per_leg_won IS NOT NULL
            """,
        )
        player_avg_lookup = {
            r["lname"]: float(r["avg_est"])
            for r in avg_lookup_rows.to_dicts()
            if r["lname"] and r["avg_est"]
        }

        @st.fragment(run_every="5s" if auto_refresh_live else None)
        def render_wm_live_panel() -> None:
            if live_feed_url and live_feed_url.strip().startswith(("http://", "https://")):
                try:
                    wm_data = load_wm_live_data(feed_url=live_feed_url)
                except (OSError, ValueError) as exc:
                    st.warning(f"Externe Live-URL nicht erreichbar ({exc}). Nutze dartn.de-Daten.")
                    wm_data = wm_full_data
            else:
                wm_data = wm_full_data

            if not wm_data.get("live_match"):
                st.info("Aktuell kein offenes Live-Spiel im Feed gefunden.")
                return

            feed_stamp = (wm_data.get("last_updated"), wm_data["live_match"].get("match_id"))
            if (
                "wm_live_override" not in st.session_state
                or st.session_state.get("wm_live_feed_stamp") != feed_stamp
            ):
                st.session_state.wm_live_override = wm_data["live_match"]
                st.session_state.wm_live_feed_stamp = feed_stamp

            live_match = st.session_state.wm_live_override
            res = evaluate_live_set_match(live_match)

            # Deutlicher Live-Match-Titel + Alarm-Pills
            st.markdown(
                f'<div class="section-kicker">AKTUELLES / NAECHSTES LIVE-SPIEL (QUELLE: DARTN.DE) • {live_match["session_label"]}</div>'
                f'<div class="section-title">{live_match["player1_name"]} ({res["sets_p1"]}) vs. '
                f'({res["sets_p2"]}) {live_match["player2_name"]}  —  Best of {live_match["best_of_sets"]} Sets</div>',
                unsafe_allow_html=True,
            )
            alert_html = "".join(
                f'<span class="filter-pill" style="border-color:#38BDF8; color:#F8FAFC; background:rgba(56,189,248,0.22);">{a}</span>'
                for a in res["alerts"]
            )
            st.markdown(
                f'<div class="filter-pill-bar">{alert_html}'
                f'<span class="filter-pill">{live_match["round"]} • Aktueller Satz: {res["legs_p1"]}:{res["legs_p2"]} Legs</span>'
                f"</div>",
                unsafe_allow_html=True,
            )

            lk1, lk2, lk3, lk4 = st.columns(4)
            lk1.metric(
                "Live Watch-Now Score",
                f"{res['live_watch_now_score']:.1f} / 100",
                f"Leverage: {res['live_leverage']:.1f} / 100",
                delta_color="off",
            )
            lk2.metric(
                "Satzstand",
                f"{res['sets_p1']} : {res['sets_p2']}",
                f"Aktueller Satz: {res['legs_p1']}:{res['legs_p2']} Legs",
                delta_color="off",
            )
            lk3.metric(
                "Live Averages",
                f"{live_match['player1_avg']:.2f} vs {live_match['player2_avg']:.2f}",
                f"Parity-Avg: {res['parity_avg']:.2f}",
                delta_color="off",
            )
            lk4.metric(
                "Gespielte Legs",
                f"{res['total_legs_played']} Legs",
                f"Ziel: {res['sets_to_win']} Saetze",
                delta_color="off",
            )

            t_b1, t_b2, t_b3, t_b4 = st.columns([1.2, 1.2, 1.1, 1.5])
            with t_b1:
                if st.button(f"+ Leg fuer {live_match['player1_name']}", width="stretch"):
                    updated = dict(live_match)
                    new_legs = list(live_match["legs"])
                    next_idx = len(new_legs) + 1
                    curr_set = res["sets_p1"] + res["sets_p2"] + 1
                    new_legs.append(
                        {"leg_idx": next_idx, "set_no": curr_set, "winner": 1, "darts": 14, "is_break": next_idx % 2 == 0, "high_co": 0}
                    )
                    updated["legs"] = new_legs
                    st.session_state.wm_live_override = updated
                    st.rerun()
            with t_b2:
                if st.button(f"+ Leg fuer {live_match['player2_name']}", width="stretch"):
                    updated = dict(live_match)
                    new_legs = list(live_match["legs"])
                    next_idx = len(new_legs) + 1
                    curr_set = res["sets_p1"] + res["sets_p2"] + 1
                    new_legs.append(
                        {"leg_idx": next_idx, "set_no": curr_set, "winner": 2, "darts": 14, "is_break": next_idx % 2 == 1, "high_co": 0}
                    )
                    updated["legs"] = new_legs
                    st.session_state.wm_live_override = updated
                    st.rerun()
            with t_b3:
                if st.button("Reset Live-Stand", width="stretch"):
                    st.session_state.wm_live_override = wm_data["live_match"]
                    st.rerun()
            with t_b4:
                st.caption(f"Stand Feed: `{wm_data.get('last_updated', 'live')}` • Satzmodus-Win-Prob aktiv")

            c_live_wp, c_live_rad = st.columns([1.35, 1.0], gap="large")
            with c_live_wp:
                curve_pd = res["curve_df"].to_pandas()
                fig_lwp = px.line(
                    curve_pd,
                    x="leg_idx",
                    y="wp_p1_pct",
                    markers=True,
                    title=f"Live Satzmodus-Spannungskurve: Win-Prob {live_match['player1_name']} (%)",
                    labels={"leg_idx": "Gespieltes Leg", "wp_p1_pct": f"Win-Prob {live_match['player1_name']} (%)"},
                    hover_data=["set_no", "sets_str", "legs_str", "leg_winner", "darts", "high_co"],
                )
                fig_lwp.update_traces(line={"color": "#38BDF8", "width": 2.6}, marker={"size": 7})
                fig_lwp.add_hline(y=50, line_dash="dash", line_color="#64748B")
                for _, b_row in curve_pd[curve_pd["set_boundary"]].iterrows():
                    fig_lwp.add_vline(
                        x=float(b_row["leg_idx"]),
                        line_dash="dot",
                        line_color="rgba(96, 165, 250, 0.45)",
                        annotation_text=f"Satz {int(b_row['set_no'])} ({b_row['sets_str']})",
                        annotation_position="top right",
                        annotation_font={"size": 10, "color": "#93C5FD"},
                    )
                fig_lwp.update_yaxes(range=[0, 100])
                st.plotly_chart(style_fig(fig_lwp, height=400), width="stretch")

            with c_live_rad:
                p_dict = res["pillars"]
                cats = list(p_dict.keys())
                vals = list(p_dict.values())
                fig_lrad = go.Figure()
                fig_lrad.add_trace(
                    go.Scatterpolar(
                        r=vals + [vals[0]],
                        theta=cats + [cats[0]],
                        fill="toself",
                        line={"color": "#60A5FA", "width": 2.5},
                        name=f"Live ({res['live_watch_now_score']:.1f})",
                    )
                )
                fig_lrad.update_layout(
                    title="Live 5-Saeulen-Profil (Satzmodus)",
                    polar={
                        "bgcolor": "rgba(7, 11, 20, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.18)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.18)"},
                    },
                )
                st.plotly_chart(style_fig(fig_lrad, height=400), width="stretch")

        render_wm_live_panel()

        st.divider()

        # --- VOLLSTAENDIGE WM 2027 SPIEL-RANGLISTE (ALLE 98+ ECHTEN WM-SPIELE) ---
        df_wm_sessions, df_wm_matches = compute_wm_session_scores(wm_full_data, player_avg_lookup)

        section_header(
            f"WM 2027 • {len(df_wm_matches)} gespielte Partien (Quelle: dartn.de)",
            "WM 2027 Spiel-Rangliste (alle bisherigen WM-Spiele im Satzmodus)",
            "Alle bisherigen Spiele der Darts-WM 2027 (11.12. bis heute) mit echten Satz-Legs, Tie-Breaks & Sudden-Death-Legs.",
            """
            Berechnet aus den echten **Satz-fuer-Satz-Leg-Ergebnissen** (`dartn.de`) fuer jedes WM-2027-Spiel:
            - **Satz-Verlauf & GEI:** Satz-Enge, Fuehrungswechsel, Comebacks, Final-Set Tie-Break & Sudden Death (`6:5` / `5:6`).
            - **Leg-Intensitaet:** Anzahl `3:2`-Satz-Decider & Legs pro Satz.
            - **Upset- & Niveau-Faktor:** Verknuepft mit den echten 2026er PDC-Saisondaten & Setzlisten.
            """,
        )

        wm_f1, wm_f2, wm_f3 = st.columns([1.2, 1.2, 1.4])
        with wm_f1:
            wm_round_opts = ["Alle Runden"] + sorted(df_wm_matches["round"].unique().to_list())
            wm_round_sel = st.selectbox("WM-Runde filtern:", options=wm_round_opts, index=0, key="wm_round_sel")
        with wm_f2:
            wm_sort_mode = st.radio(
                "Sortierung:",
                options=["Beste Spiele (Score)", "Letzte Spiele (Datum)"],
                horizontal=True,
                key="wm_m_sort",
            )
        with wm_f3:
            wm_search = st.text_input("Spieler suchen (z. B. Doets, Wattimena, Littler):", value="", key="wm_search")

        df_wm_m_view = df_wm_matches
        if wm_round_sel != "Alle Runden":
            df_wm_m_view = df_wm_m_view.filter(pl.col("round") == wm_round_sel)
        if wm_search.strip():
            needle = wm_search.strip().lower()
            df_wm_m_view = df_wm_m_view.filter(pl.col("match_label").str.to_lowercase().str.contains(needle))

        if wm_sort_mode.startswith("Letzte"):
            df_wm_m_view = df_wm_m_view.sort(["date", "match_id"], descending=[True, True])
        else:
            df_wm_m_view = df_wm_m_view.sort("match_score", descending=True)

        wm_match_sel = st.dataframe(
            df_wm_m_view.with_row_index("#", offset=1)
            .select(
                [
                    "#",
                    pl.col("date").alias("Datum"),
                    pl.col("round").alias("Runde"),
                    pl.col("match_score").alias("Score"),
                    pl.col("match_label").alias("Match (Saetze)"),
                    pl.col("set_scores_str").alias("Satz-Legs"),
                    pl.col("total_legs").alias("Legs"),
                    pl.col("set_deciders").alias("3:2 Saetze"),
                    pl.col("sudden_death").alias("Sudden Death"),
                    pl.col("tiebreak").alias("Tie-Break"),
                    pl.col("upset").alias("Upset"),
                ]
            )
            .to_pandas(),
            width="stretch",
            hide_index=True,
            height=360,
            on_select="rerun",
            selection_mode="single-row",
            key="wm_all_matches_table",
        )

        # Detail-KPIs & 5-Saeulen-Radar fuer das angeklickte WM-2027-Spiel
        sel_wm_m = wm_match_sel.selection.rows if wm_match_sel and wm_match_sel.selection else []
        wm_m_idx = sel_wm_m[0] if sel_wm_m else 0
        if len(df_wm_m_view) > 0:
            wm_m_idx = min(wm_m_idx, len(df_wm_m_view) - 1)
            wm_focus = df_wm_m_view.row(wm_m_idx, named=True)
            wk1, wk2, wk3, wk4 = st.columns(4)
            wk1.metric("WM Match Score", f"{wm_focus['match_score']:.1f} / 100", wm_focus["round"], delta_color="off")
            wk2.metric("Match-Laenge", f"{wm_focus['total_legs']} Legs", f"{wm_focus['set_deciders']}x 3:2-Saetze", delta_color="off")
            wk3.metric("Satz-Ergebnisse", wm_focus["match_label"], wm_focus["set_scores_str"], delta_color="off")
            wk4.metric(
                "Drama-Status",
                "Sudden Death!" if wm_focus["sudden_death"] else ("Tie-Break" if wm_focus["tiebreak"] else "Regulaer"),
                "Upset!" if wm_focus["upset"] else f"Comeback: {wm_focus['comeback_sets']} Saetze",
                delta_color="off",
            )

        st.divider()

        # --- VOLLSTAENDIGE WM 2027 SESSION-RANGLISTE (ALLE 25+ SESSIONS) ---
        section_header(
            f"WM 2027 • {len(df_wm_sessions)} gespielte Sessions",
            "WM 2027 Session-Rangliste (Durchschnitt der Match-Scores pro Session)",
            "Alle bisherigen Sessions der WM 2027 im Ranking. Klick auf einen Balken, eine Tabellenzeile oder Auswahl im Menue zeigt alle Einzelspiele dieser Session.",
            """
            **WM Session Score:** Arithmetischer Durchschnitt aller Satzmodus-Match-Scores einer Session
            (z. B. alle 4 Spiele einer Nachmittags- oder Abend-Session).
            """,
        )

        # Lookup fuer alle Sessions (inkl. eventuell noch ausstehender/Live-Spiele)
        sess_raw_by_id = {s["session_id"]: s for s in wm_full_data.get("sessions", [])}
        sess_id_list = df_wm_sessions["session_id"].to_list()
        sess_name_to_id = dict(
            zip(df_wm_sessions["session_name"].to_list(), sess_id_list, strict=False)
        )
        if (
            "wm_active_session_id" not in st.session_state
            or st.session_state["wm_active_session_id"] not in sess_id_list
        ):
            st.session_state["wm_active_session_id"] = sess_id_list[0]

        c_s_bar, c_s_tbl = st.columns([1.15, 1.25], gap="large")
        with c_s_bar:
            fig_sess = px.bar(
                df_wm_sessions.head(15).to_pandas(),
                x="session_score",
                y="session_name",
                orientation="h",
                color="session_score",
                color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#93C5FD"]],
                text="session_score",
                title="Top 15 WM-2027-Sessions (Klick auf Balken oeffnet Spiele)",
                labels={"session_score": "Session Score (0–100)", "session_name": ""},
                hover_data=["matches_count", "best_match", "best_match_score", "total_legs", "decider_sets"],
            )
            fig_sess.update_layout(yaxis={"categoryorder": "total ascending"})
            bar_sel = st.plotly_chart(
                style_fig(fig_sess, height=440),
                width="stretch",
                on_select="rerun",
                selection_mode="points",
                key="wm_session_bar",
            )

        with c_s_tbl:
            st.markdown("**Alle WM-2027-Sessions (Zeile anklicken fuer Einzelspiele):**")
            sess_sel = st.dataframe(
                df_wm_sessions.with_row_index("Rang", offset=1)
                .select(
                    [
                        "Rang",
                        pl.col("session_name").alias("Session"),
                        pl.col("session_score").alias("Session Score"),
                        pl.col("matches_count").alias("Spiele"),
                        pl.col("best_match").alias("Top-Spiel"),
                        pl.col("total_legs").alias("Legs"),
                    ]
                )
                .to_pandas(),
                width="stretch",
                hide_index=True,
                height=390,
                on_select="rerun",
                selection_mode="single-row",
                key="wm_session_table",
            )

        # Synchronisiere Klick auf Balken, Tabellenzeile oder direkte Session-Auswahl
        bar_pts = bar_sel.selection.points if bar_sel and bar_sel.selection else []
        bar_clicked_name = str(bar_pts[0].get("y")) if bar_pts and bar_pts[0].get("y") else None
        bar_clicked_id = sess_name_to_id.get(bar_clicked_name) if bar_clicked_name else None

        sel_s_rows = sess_sel.selection.rows if sess_sel and sess_sel.selection else []
        tbl_clicked_id = (
            sess_id_list[sel_s_rows[0]]
            if sel_s_rows and 0 <= sel_s_rows[0] < len(sess_id_list)
            else None
        )

        if bar_clicked_id and bar_clicked_id != st.session_state.get("_wm_prev_bar_sid"):
            st.session_state["wm_active_session_id"] = bar_clicked_id
            st.session_state["wm_session_dropdown"] = bar_clicked_id
        st.session_state["_wm_prev_bar_sid"] = bar_clicked_id

        if tbl_clicked_id and tbl_clicked_id != st.session_state.get("_wm_prev_tbl_sid"):
            st.session_state["wm_active_session_id"] = tbl_clicked_id
            st.session_state["wm_session_dropdown"] = tbl_clicked_id
        st.session_state["_wm_prev_tbl_sid"] = tbl_clicked_id

        # Direkt-Auswahlbox (immer synchron mit Balken- & Tabellenklick)
        sess_label_map = {
            row["session_id"]: f"#{idx + 1} | {row['session_name']} — Score {row['session_score']:.1f} ({row['matches_count']} Spiele)"
            for idx, row in enumerate(df_wm_sessions.to_dicts())
        }
        cur_sid = st.session_state["wm_active_session_id"]
        cur_idx = sess_id_list.index(cur_sid) if cur_sid in sess_id_list else 0
        picked_sid = st.selectbox(
            "Session-Detailansicht (oder oben Balken / Tabellenzeile anklicken):",
            options=sess_id_list,
            index=cur_idx,
            format_func=lambda sid: sess_label_map.get(sid, sid),
            key="wm_session_dropdown",
        )
        if picked_sid != st.session_state.get("_wm_prev_drop_sid"):
            st.session_state["wm_active_session_id"] = picked_sid
        st.session_state["_wm_prev_drop_sid"] = picked_sid

        active_sid = st.session_state["wm_active_session_id"]
        chosen_sess = df_wm_sessions.filter(pl.col("session_id") == active_sid).row(0, named=True)
        df_sess_detail = df_wm_matches.filter(pl.col("session_id") == active_sid).sort(
            "match_score", descending=True
        )

        st.markdown(
            f'<div class="header-kicker">Session-Detailansicht • {chosen_sess["date"]}</div>'
            f'<div style="font-size:1.25rem;font-weight:700;color:#F8FAFC;margin-bottom:0.4rem;">'
            f'{chosen_sess["session_name"]}</div>',
            unsafe_allow_html=True,
        )
        sk1, sk2, sk3, sk4 = st.columns(4)
        sk1.metric("Session Score", f"{chosen_sess['session_score']:.1f} / 100", "Durchschnitt aller Spiele", delta_color="off")
        sk2.metric("Spiele in Session", f"{chosen_sess['matches_count']}", f"{chosen_sess['decider_sets']}x 3:2-Saetze", delta_color="off")
        sk3.metric("Gesamt-Legs", f"{chosen_sess['total_legs']}", f"Schnitt {chosen_sess['total_legs'] / max(1, chosen_sess['matches_count']):.1f} Legs/Spiel", delta_color="off")
        sk4.metric("Top-Spiel der Session", f"{chosen_sess['best_match_score']:.1f} / 100", chosen_sess["best_match"], delta_color="off")

        st.dataframe(
            df_sess_detail.with_row_index("#", offset=1)
            .select(
                [
                    "#",
                    pl.col("match_label").alias("Match (Saetze)"),
                    pl.col("match_score").alias("Match Score"),
                    pl.col("set_scores_str").alias("Satz-Legs"),
                    pl.col("total_legs").alias("Legs"),
                    pl.col("set_deciders").alias("3:2 Saetze"),
                    pl.col("pillar_suspense").alias("Satz-Drama"),
                    pl.col("pillar_leg_drama").alias("Leg-Intensitaet"),
                    pl.col("sudden_death").alias("Sudden Death"),
                    pl.col("tiebreak").alias("Tie-Break"),
                    pl.col("upset").alias("Upset"),
                ]
            )
            .to_pandas(),
            width="stretch",
            hide_index=True,
        )

        raw_sess_obj = sess_raw_by_id.get(active_sid, {})
        upcoming_in_sess = raw_sess_obj.get("upcoming", [])
        if upcoming_in_sess:
            up_labels = ", ".join(f"{u['player1']} vs. {u['player2']}" for u in upcoming_in_sess)
            st.caption(f"Noch ausstehend / Live in dieser Session: {up_labels}")

    # =========================================================================
    # TAB MATCH-RANKING: MATCH ENTERTAINMENT & QUALITY SCORE (MEQS 0-100)
    # =========================================================================
    with tab_mrank:
        section_header(
            "Stufe 2 • Match Entertainment & Quality Score (MEQS 0–100)",
            "Match-Ranking: Die besten & spannendsten Spiele",
            "Bewertet jedes Spiel aus 18 Telemetrie-Features in 5 Saeulen: Verlauf & Matchdarts, Leg-Intensitaet, Spielniveau & Crescendo, Highlights sowie Buehnen-Prestige.",
            """
            **Wie funktioniert der Match Entertainment & Quality Score (MEQS 0–100)?**
            1. **Spannung & Match-Verlauf (35 %):** Ergebnis-Enge, Deciding Leg/Tie-Break, **beide Spieler mit Matchdarts / ueberlebte Matchdarts**, Fuehrungswechsel, Comeback-Tiefe und kumulierte **Win-Probability-Swings (Game Excitement Index / GEI)**.
            2. **Leg-zu-Leg-Intensitaet (20 %):** **Dual-Double-Legs (%)** (beide werfen im selben Leg auf Doppel), **Kopf-an-Kopf-Aufnahmen (%)** (`<= 60` Punkte Abstand im Endbereich), **3.-Dart-Checkouts (%)** (Checkout mit dem letzten Dart in der Hand) und **Re-Breaks**.
            3. **Spielniveau & Crescendo (20 %):** **Parity-adjustierter Average** (`0,6 * min(Avg) + 0,4 * max(Avg)` – belohnt beidseitige Weltklasse statt einseitiger 108:82-Blowouts), 180er/12-Darter-Dichte und **Crescendo-Effekt** (Steigerung des Niveaus im letzten Match-Drittel wie bei *Doets vs. Smith*).
            4. **Highlight-Momente & Clutch-Finishes (10 %):** **9-Darter**, `100+` und `140+`-Checkouts (extra gewichtet, wenn der Gegner schon auf Finish wartet oder im Decider) sowie **Back-to-Back-180er**.
            5. **Wichtigkeit & Buehnen-Prestige (15 %, flexibel einstellbar):** Turnier-Tier (WM > Major > Premier League > European Tour > ProTour Floor) + Runde (Finale bis Runde 1).
            """,
        )

        # Lokale Filterleiste fuer Jahr, Turnier, Runde, Spieler, Score-Architektur & Prestige-Gewicht
        f_col0, f_col1, f_col2, f_col3, f_col4 = st.columns([0.9, 1.2, 1.0, 1.15, 1.35])
        avail_match_years: list[str | int] = ["Alle Jahre"] + [
            int(y)
            for y in query_pl(
                con,
                "SELECT DISTINCT CAST(EXTRACT(YEAR FROM match_date) AS INTEGER) AS yr FROM matches ORDER BY yr DESC",
            )["yr"].to_list()
        ]
        avail_tournaments = ["Alle"] + query_pl(
            con, "SELECT DISTINCT tournament FROM matches ORDER BY tournament"
        )["tournament"].to_list()
        avail_stages = ["Alle", "Final", "Semi-Final", "Quarter-Final", "Last 16", "Last 32", "Last 64"]

        with f_col0:
            mr_year_opt = st.selectbox("Jahr:", options=avail_match_years, index=0)
            mr_year_filter: int | None = None if mr_year_opt == "Alle Jahre" else int(mr_year_opt)
        with f_col1:
            mr_tour_filter = st.selectbox("Turnier filtern:", options=avail_tournaments, index=0)
        with f_col2:
            mr_stage_filter = st.selectbox("Runde filtern:", options=avail_stages, index=0)
        with f_col3:
            mr_player_filter = st.selectbox(
                "Beteiligter Spieler:", options=["Alle"] + all_s2_players, index=0
            )
        with f_col4:
            score_model_map = {
                "5-Saeulen Hybrid-Score (Empfohlen)": "match_score",
                "Pure On-Board Score (0 % Prestige)": "score_pure_onboard",
                "Drama / Krimi-GEI Score": "score_drama_krimi",
                "Multiplikativer Gatekeeper-Score": "score_multiplicative",
            }
            chosen_model_label = st.selectbox(
                "Score-Architektur:", options=list(score_model_map.keys()), index=0
            )
            active_score_col = score_model_map[chosen_model_label]

        opt_c1, opt_c2 = st.columns([1.5, 2.0])
        with opt_c1:
            prestige_pct = st.slider(
                "Prestige-Gewichtung im Hybrid-Score (%)",
                min_value=0,
                max_value=30,
                value=15,
                step=5,
                help="Steuert, wie stark Turniergroesse (z. B. WM) und Runde (z. B. Finale) in den Hybrid-Score einfliessen.",
            )
        with opt_c2:
            inc_bench = st.checkbox(
                "Historische Referenz-Klassiker als Benchmark einblenden (Doets-Smith, Humphries-Cullen, Littler-Humphries)",
                value=True,
            )

        df_mrank = rank_matches_by_excitement(
            con,
            tournament_scope=tournament_scope,
            year=mr_year_filter,
            tournament_name=mr_tour_filter,
            stage_filter=mr_stage_filter,
            player_filter=mr_player_filter,
            include_benchmarks=inc_bench,
            prestige_weight=prestige_pct / 100.0,
            limit=250,
        ).with_columns(
            pl.when(pl.col(active_score_col) >= 80)
            .then(pl.lit("All-Time Classic"))
            .when(pl.col(active_score_col) >= 70)
            .then(pl.lit("Top-Match"))
            .when(pl.col(active_score_col) >= 58)
            .then(pl.lit("Sehenswert"))
            .when(pl.col(active_score_col) >= 45)
            .then(pl.lit("Solide"))
            .otherwise(pl.lit("Einseitig"))
            .alias("bewertung_tier")
        )

        # Umschalter: Letzte Spiele (chronologisch) vs. Bestenliste (Score)
        list_sort_mode = st.radio(
            "Sortierung der Match-Liste:",
            options=["Letzte Spiele (Neueste zuerst)", "Bestenliste (Hoechster Score zuerst)"],
            index=0,
            horizontal=True,
        )
        if list_sort_mode.startswith("Letzte"):
            df_mrank_display = df_mrank.sort(["match_date", active_score_col], descending=[True, True])
        else:
            df_mrank_display = df_mrank.sort(active_score_col, descending=True)

        if len(df_mrank_display) == 0:
            st.info("Keine Spiele fuer diese Filterkombination gefunden.")
        else:
            # --- 1. ANKLICKBARE MATCH-LISTE (LETZTE SPIELE ODER BESTENLISTE) ---
            st.markdown(
                '<div class="section-kicker">Interaktive Match-Uebersicht • Zeile anklicken fuer Detail-Stats</div>'
                f'<div class="section-title">{list_sort_mode}</div>',
                unsafe_allow_html=True,
            )

            df_list_view = (
                df_mrank_display.with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("match_date").alias("Datum"),
                        pl.col(active_score_col).alias("Score"),
                        pl.col("bewertung_tier").alias("Einstufung"),
                        pl.col("tournament").alias("Turnier"),
                        pl.col("stage").alias("Runde"),
                        pl.col("match_label").alias("Match"),
                        pl.col("total_legs").alias("Legs"),
                        pl.col("player1_avg").alias("Avg 1"),
                        pl.col("player2_avg").alias("Avg 2"),
                        pl.col("both_had_match_darts").alias("Beide Matchdarts"),
                        pl.col("dual_double_leg_pct").alias("Dual-Doppel %"),
                        pl.col("clutch_ton_checkouts").alias("Clutch 100+"),
                    ]
                )
            )

            selection = st.dataframe(
                df_list_view.to_pandas(),
                width="stretch",
                hide_index=True,
                height=340,
                on_select="rerun",
                selection_mode="single-row",
                key="match_ranking_table",
            )

            selected_rows = selection.selection.rows if selection and selection.selection else []
            selected_idx = selected_rows[0] if selected_rows else 0
            if selected_idx >= len(df_mrank_display):
                selected_idx = 0
            focus_r = df_mrank_display.row(selected_idx, named=True)

            st.divider()

            # --- 2. MATCH-DETAIL-INSPECTOR FUER DAS ANGEKLICKTE SPIEL ---
            section_header(
                f"Detail-Analyse • Rang #{selected_idx + 1} • {focus_r['tournament']} ({focus_r['stage']})",
                f"{focus_r['match_label']}  —  Score: {focus_r[active_score_col]:.1f} / 100",
                f"Averages: {focus_r['player1_name']} {focus_r['player1_avg']:.2f} vs. {focus_r['player2_name']} {focus_r['player2_avg']:.2f} "
                f"(Parity-Avg: {focus_r['parity_adj_avg']:.2f} | Datum: {focus_r['match_date']})",
                """
                Zeigt fuer das in der Liste angeklickte Spiel alle Detail-Kennzahlen, die **5-Saeulen-DNA**
                (`Spannung & Verlauf`, `Leg-Intensitaet`, `Niveau & Crescendo`, `Highlights & Clutch`, `Buehnen-Prestige`)
                sowie die **Leg-fuer-Leg-Spannungskurve** (Verlauf der In-Match-Siegwahrscheinlichkeit).
                """,
            )

            # Detail-KPI-Karten in 2 breiten 4er-Reihen (vollstaendig lesbar ohne Abschneiden)
            dk1, dk2, dk3, dk4 = st.columns(4)
            dk1.metric(
                "Match Score",
                f"{focus_r[active_score_col]:.1f} / 100",
                f"On-Board: {focus_r['score_pure_onboard']:.1f}",
                delta_color="off",
            )
            dk2.metric(
                "Match-Laenge",
                f"{focus_r['total_legs']} Legs",
                f"Stand {focus_r['player1_legs']}:{focus_r['player2_legs']}",
                delta_color="off",
            )
            dk3.metric(
                "Matchdarts",
                f"Beide ({focus_r['survived_match_darts']} abgew.)" if focus_r["both_had_match_darts"] else "Einseitig",
                f"Comeback: {focus_r['max_comeback_deficit']} Legs",
                delta_color="off",
            )
            dk4.metric(
                "Dual-Double-Legs",
                f"{focus_r['dual_double_leg_pct']:.1f} %",
                f"Kopf-an-Kopf: {focus_r['neck_and_neck_pct']:.1f} %",
                delta_color="off",
            )

            dk5, dk6, dk7, dk8 = st.columns(4)
            dk5.metric(
                "3.-Dart-Checkouts",
                f"{focus_r['third_dart_checkout_pct']:.1f} %",
                f"GEI-Swing: {focus_r['norm_wp_gei']:.2f}",
                delta_color="off",
            )
            dk6.metric(
                "100+ Finishes",
                f"{focus_r['ton_plus_checkouts']} ({focus_r['clutch_ton_checkouts']} Clutch)",
                f"Max Checkout: {focus_r['highest_checkout']}",
                delta_color="off",
            )
            dk7.metric(
                "180er gesamt",
                f"{focus_r['total_180s']}x 180",
                f"{focus_r['rate_180_per_leg']:.2f} pro Leg",
                delta_color="off",
            )
            dk8.metric(
                "Crescendo Endphase",
                f"{focus_r['crescendo_avg_delta']:+.2f} Avg",
                f"Parity-Avg: {focus_r['parity_adj_avg']:.2f}",
                delta_color="off",
            )

            c_mrad, c_mwp = st.columns([1.0, 1.3], gap="large")
            with c_mrad:
                m_cats = [
                    "Spannung & Verlauf",
                    "Leg-Intensitaet",
                    "Niveau & Crescendo",
                    "Highlights & Clutch",
                    "Buehnen-Prestige",
                ]
                vals = [
                    focus_r["pillar_suspense"],
                    focus_r["pillar_leg_drama"],
                    focus_r["pillar_quality"],
                    focus_r["pillar_highlights"],
                    focus_r["pillar_prestige"],
                ]
                fig_mrad = go.Figure()
                fig_mrad.add_trace(
                    go.Scatterpolar(
                        r=vals + [vals[0]],
                        theta=m_cats + [m_cats[0]],
                        fill="toself",
                        line={"color": "#60A5FA", "width": 2.5},
                        name=focus_r["match_label"],
                    )
                )
                fig_mrad.update_layout(
                    title="5-Saeulen-Profil des gewaehlten Spiels",
                    polar={
                        "bgcolor": "rgba(7, 11, 20, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.18)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.18)"},
                    },
                )
                st.plotly_chart(style_fig(fig_mrad, height=390), width="stretch")

            with c_mwp:
                # Leg-fuer-Leg Win-Probability-Kurve des angeklickten Spiels
                df_leg_curve = query_pl(
                    con,
                    """
                    WITH tl AS (
                        SELECT
                            l.leg_number,
                            l.darts_thrown_winner,
                            CASE WHEN l.winner_id = m.player1_id THEN m.player1_name ELSE m.player2_name END AS leg_winner,
                            SUM(CASE WHEN l.winner_id = m.player1_id THEN 1 ELSE 0 END)
                                OVER (ORDER BY l.leg_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS p1_legs,
                            SUM(CASE WHEN l.winner_id = m.player2_id THEN 1 ELSE 0 END)
                                OVER (ORDER BY l.leg_number ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS p2_legs,
                            GREATEST(m.player1_legs, m.player2_legs) AS target_legs
                        FROM legs l
                        JOIN matches m ON l.match_id = m.match_id
                        WHERE l.match_id = ?
                        ORDER BY l.leg_number
                    )
                    SELECT
                        leg_number,
                        p1_legs,
                        p2_legs,
                        leg_winner,
                        darts_thrown_winner,
                        CAST(p1_legs AS VARCHAR) || ':' || CAST(p2_legs AS VARCHAR) AS score_str,
                        ROUND(
                            100.0 / (
                                1.0 + EXP(
                                    -1.35 * (p1_legs - p2_legs)
                                    / SQRT(GREATEST(1.0, target_legs * 2.0 - (p1_legs + p2_legs)))
                                )
                            ),
                            1
                        ) AS p1_win_prob_pct
                    FROM tl
                    """,
                    [focus_r["match_id"]],
                )
                if len(df_leg_curve) > 0:
                    fig_wp = px.line(
                        df_leg_curve.to_pandas(),
                        x="leg_number",
                        y="p1_win_prob_pct",
                        markers=True,
                        title=f"Spannungskurve: Siegwahrscheinlichkeit {focus_r['player1_name']} (%) pro Leg",
                        labels={"leg_number": "Leg", "p1_win_prob_pct": f"Win-Prob {focus_r['player1_name']} (%)"},
                        hover_data=["score_str", "leg_winner", "darts_thrown_winner"],
                    )
                    fig_wp.update_traces(line={"color": "#38BDF8", "width": 2.5}, marker={"size": 7})
                    fig_wp.add_hline(y=50, line_dash="dash", line_color="#64748B")
                    fig_wp.update_yaxes(range=[0, 100])
                    st.plotly_chart(style_fig(fig_wp, height=390), width="stretch")

            st.divider()

            # --- 3. TOP-20 BALKEN-RANKING & ARCHETYPEN-QUADRANT ---
            df_top_m = df_mrank.sort(active_score_col, descending=True).head(20).with_columns(
                (
                    pl.col("tournament")
                    + " ("
                    + pl.col("stage")
                    + ") • "
                    + pl.col("match_label")
                ).alias("display_match")
            )

            fig_mlead = px.bar(
                df_top_m.to_pandas(),
                x=active_score_col,
                y="display_match",
                orientation="h",
                color="tournament_tier",
                color_discrete_map={
                    "Major": "#60A5FA",
                    "European Tour": "#34D399",
                    "ProTour / Floor": "#64748B",
                },
                text=active_score_col,
                title=f"Top 20 Spiele nach {chosen_model_label}",
                labels={
                    active_score_col: "Match Score (0–100)",
                    "display_match": "",
                    "tournament_tier": "Kategorie",
                },
                hover_data=[
                    "player1_avg",
                    "player2_avg",
                    "both_had_match_darts",
                    "survived_match_darts",
                    "dual_double_leg_pct",
                    "third_dart_checkout_pct",
                    "clutch_ton_checkouts",
                    "nine_darters",
                    "crescendo_avg_delta",
                ],
            )
            fig_mlead.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_mlead, height=540), width="stretch")

            # --- Quadranten-Matrix: Spielniveau vs. Drama ---
            df_quad = df_mrank.head(120).with_columns(
                (0.65 * pl.col("pillar_suspense") + 0.35 * pl.col("pillar_leg_drama"))
                .round(1)
                .alias("combined_drama")
            )
            fig_mquad = px.scatter(
                df_quad.to_pandas(),
                x="pillar_quality",
                y="combined_drama",
                size=active_score_col,
                color="tournament_tier",
                color_discrete_map={
                    "Major": "#60A5FA",
                    "European Tour": "#34D399",
                    "ProTour / Floor": "#64748B",
                },
                hover_name="match_label",
                title="Match-Archetypen: Spielniveau & Crescendo (X) vs. Spannung & Leg-Intensitaet (Y)",
                labels={
                    "pillar_quality": "Spielniveau & Crescendo (0–100)",
                    "combined_drama": "Spannung & Leg-Intensitaet (0–100)",
                    "tournament_tier": "Kategorie",
                },
                hover_data=["tournament", "stage", "player1_avg", "player2_avg", "both_had_match_darts", active_score_col],
            )
            fig_mquad.add_vline(x=55, line_dash="dash", line_color="#475569")
            fig_mquad.add_hline(y=55, line_dash="dash", line_color="#475569")
            st.plotly_chart(style_fig(fig_mquad, height=460), width="stretch")

            with st.expander("Alle Roh-Features & alle 4 Score-Modelle (Export-Ansicht)", expanded=False):
                st.dataframe(df_mrank_display.to_pandas(), width="stretch", hide_index=True)

        st.divider()

        # --- 4. SCHNELL-BEWERTUNG FUER EIN GERADE BEENDETES TV-SPIEL (Z. B. WATTIMENA VS. GAWLAS) ---
        with st.expander("Gerade beendetes Spiel sofort bewerten (Schnell-Rechner fuer TV-Eckdaten)", expanded=False):
            st.caption(
                "Wenn gerade ein Spiel im TV zu Ende gegangen ist (z. B. WM: Wattimena vs. Gawlas) und noch kein "
                "Visit-Export vorliegt, kannst du hier die Match-Eckdaten eingeben und sofort den MEQS-Score berechnen."
            )
            q1, q2, q3, q4 = st.columns(4)
            with q1:
                qm_tour = st.selectbox(
                    "Turnier",
                    ["World Championship", "Premier League", "Major (sonstige)", "European Tour", "ProTour / Floor"],
                    index=0,
                    key="qm_tour",
                )
                qm_stage = st.selectbox(
                    "Runde",
                    ["Final", "Semi-Final", "Quarter-Final", "Last 16", "Last 32", "Last 64"],
                    index=4,
                    key="qm_stage",
                )
            with q2:
                qm_p1 = st.text_input("Spieler 1", value="Jermaine Wattimena", key="qm_p1")
                qm_p2 = st.text_input("Spieler 2", value="Adam Gawlas", key="qm_p2")
            with q3:
                qm_s1 = st.number_input("Saetze/Legs Spieler 1", min_value=0, max_value=30, value=4, key="qm_s1")
                qm_s2 = st.number_input("Saetze/Legs Spieler 2", min_value=0, max_value=30, value=2, key="qm_s2")
                qm_avg1 = st.number_input("Average Spieler 1", min_value=60.0, max_value=125.0, value=93.5, step=0.1, key="qm_a1")
                qm_avg2 = st.number_input("Average Spieler 2", min_value=60.0, max_value=125.0, value=90.8, step=0.1, key="qm_a2")
            with q4:
                qm_both_md = st.checkbox("Beide hatten Matchdarts?", value=False, key="qm_bmd")
                qm_tons = st.number_input("100+ Checkouts gesamt", min_value=0, max_value=15, value=2, key="qm_tons")
                qm_180s = st.number_input("180er gesamt", min_value=0, max_value=45, value=9, key="qm_180")
                qm_9d = st.checkbox("9-Darter im Match?", value=False, key="qm_9d")

            w_s, l_s = max(qm_s1, qm_s2), min(qm_s1, qm_s2)
            closeness_q = max(0.0, min(1.0, 1.0 - (w_s - l_s - 1) / max(1.0, w_s - 1)))
            p_susp = min(
                100.0,
                42.0 * (closeness_q**1.5)
                + (16.0 if (w_s - l_s) == 1 else 0.0)
                + (26.0 if qm_both_md else 0.0)
                + 14.0 * closeness_q,
            )
            p_avg = 0.6 * min(qm_avg1, qm_avg2) + 0.4 * max(qm_avg1, qm_avg2)
            p_qual = min(100.0, max(0.0, (p_avg - 83.0) / 19.5 * 80.0 + min(20.0, qm_180s * 1.4)))
            p_high = min(100.0, (55.0 if qm_9d else 0.0) + min(45.0, qm_tons * 12.0))
            tour_pts = {"World Championship": 65.0, "Premier League": 54.0, "Major (sonstige)": 52.0, "European Tour": 35.0, "ProTour / Floor": 14.0}[qm_tour]
            stage_pts = {"Final": 35.0, "Semi-Final": 27.0, "Quarter-Final": 20.0, "Last 16": 14.0, "Last 32": 8.0, "Last 64": 4.0}[qm_stage]
            p_pres = min(100.0, tour_pts + stage_pts)
            q_score = round(0.42 * p_susp + 0.30 * p_qual + 0.13 * p_high + 0.15 * p_pres, 1)

            r_c1, r_c2, r_c3, r_c4, r_c5 = st.columns(5)
            r_c1.metric(f"{qm_p1} {qm_s1}:{qm_s2} {qm_p2}", f"{q_score:.1f} / 100")
            r_c2.metric("Spannung", f"{p_susp:.1f}")
            r_c3.metric("Spielniveau", f"{p_qual:.1f}")
            r_c4.metric("Highlights", f"{p_high:.1f}")
            r_c5.metric("Prestige", f"{p_pres:.1f}")

    # =========================================================================
    # TAB 0: CHAMPION-DNA (WARUM TOP-SPIELER GEWINNEN – 100 % ECHTE PDC-DATEN)
    # =========================================================================
    with tab_dna:
        section_header(
            "100 % Echte PDC-Daten • Empirische Erfolgs-Analyse",
            "Champion-DNA: Warum Weltklasse-Spieler Titel gewinnen (und reine High-Scorer nicht)",
            "Loest das 'Nijman-Paradoxon': Was unterscheidet Littler, Humphries, Price, MVG & Anderson von starken Floor-Scorern?",
            """
            **Hintergrund der Analyse (auf Basis aller echten PDC-Tabellen bis 2026):**
            Spieler wie **Wessel Nijman** (`72,0 %` Gesamtsiegquote, `124,0` Floor Hold+Break) oder **Chris Dobey** (`120,1` Floor Hold+Break)
            haben herausragende Roh- und Floor-Werte, gewinnen aber kaum grosse TV-Spiele gegen die Weltspitze.

            Unsere Korrelations- und Split-Analyse zeigt **5 entscheidende Faktoren**, in denen echte Champions meilenweit vorne liegen:
            1. **Top-10-Siegquote (25 %):** Direkte H2H-Siegquote gegen Top-10-Spieler (nur Littler `69,4 %`, MVG `61,5 %`, Humphries `55,8 %` und Price `51,0 %` liegen ueber `50 %` — Nijman faellt um `-40,1 pp` auf `31,9 %`!).
            2. **TV Hold+Break-Dominanz & Stage-Retention (25 %):** Leg-Kontrolle auf der TV-Buehne statt nur auf dem ProTour-Floor (Nijman verliert auf TV `-23,7` Hold+Break-Punkte, Dobey `-28,1`, waehrend Littler `115,9`, Humphries `110,2`, Price `110,0` und Wade `109,6` halten).
            3. **12-Darter Kill-Shot-Ceiling (20 %):** Anteil gewonnener Legs in `<= 12 Darts`. Auf dem Floor reichen konstante 15-Darter; gegen Top-5-Anwerfer auf TV braucht man 11–12-Darter zum Break (Littler `24,4 %`, Humphries `19,2 %`, Anderson `18,7 %` vs. Nijman `14,1 %`).
            4. **TV Coin-Flip Clutch-Rate (15 %):** Siegquote in engen TV-Spielen (`Vorab-Siegwahrscheinlichkeit <= 55 %` aus 8.841 echten TV-Spielen): Littler `71,4 %`, Anderson `56,5 %`, Wade `55,0 %`, MVG `52,5 %` vs. Nijman `27,3 %`, Heta `28,1 %`, Rock `32,8 %`.
            5. **Match-Timing-Effizienz & Power-to-Low Ratio (15 %):** `Match-Siegquote minus Leg-Siegquote` (Spearman-Korrelation `rho = +0,701` mit dem Weltranglisten-Preisgeld!) kombiniert mit dem Verhaeltnis aus `140+`-Aufnahmen zu `< 60`-Ausreissern (nur Top-Champions werfen mehr `140+` als `< 60`!).
            """,
        )

        c_dna_opt1, c_dna_opt2 = st.columns([1.4, 2.0])
        with c_dna_opt1:
            dna_window = st.radio(
                "Zeitfenster fuer Saison-Metriken:",
                options=["2025–2026 (Empfohlen)", "2024–2026 (3 Jahre)", "Gewaehltes Sidebar-Jahr"],
                horizontal=True,
            )
        with c_dna_opt2:
            show_dna_names = st.checkbox("Spielernamen in allen Quadranten-Scattern anzeigen", value=True, key="dna_names")

        if dna_window.startswith("2025"):
            dna_seasons = [2025, 2026]
        elif dna_window.startswith("2024"):
            dna_seasons = [2024, 2025, 2026]
        else:
            dna_seasons = [selected_season] if selected_season is not None else [2024, 2025, 2026]

        df_dna = champion_dna_analysis(
            con,
            seasons=dna_seasons,
            max_world_rank=max_display_rank or 40,
            min_matches=min_matches,
            min_est_avg=min_avg,
        )
        if selected_players:
            df_dna = df_dna.filter(pl.col("name").is_in(selected_players))

        if len(df_dna) == 0:
            st.info("Keine Spieler fuer diese Filterkombination gefunden (Min. Average oder Min. Spiele etwas senken).")
        else:
            # --- 1. Champion DNA Ranking + 5-Pillar Radar (inkl. Nijman-Vergleich) ---
            c_dna_bar, c_dna_rad = st.columns([1.25, 1.0], gap="large")
            with c_dna_bar:
                fig_dna = px.bar(
                    df_dna.head(25).to_pandas(),
                    x="champion_dna_score",
                    y="name",
                    orientation="h",
                    color="player_archetype",
                    color_discrete_map={
                        "Elite-Champion": "#60A5FA",
                        "Stage-Spezialist": "#34D399",
                        "Tour-Contender": "#475569",
                        "Floor-Dominator (TV-Drop)": "#F43F5E",
                    },
                    text="champion_dna_score",
                    title="Champion-DNA-Index (0–100) & Spielertyp-Klassifikation",
                    labels={
                        "champion_dna_score": "Champion-DNA-Index",
                        "name": "",
                        "player_archetype": "Archetyp",
                    },
                    hover_data=[
                        "world_rank",
                        "win_pct_vs_top10",
                        "tv_hold_break",
                        "floor_hold_break",
                        "legs_12_pct",
                        "tv_coinflip_win_pct",
                    ],
                )
                fig_dna.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_dna, height=540), width="stretch")

            with c_dna_rad:
                avail_dna_names = df_dna["name"].to_list()
                preferred_defaults = [
                    p
                    for p in ["Luke Littler", "Luke Humphries", "Michael van Gerwen", "Wessel Nijman"]
                    if p in avail_dna_names
                ]
                if not preferred_defaults:
                    preferred_defaults = avail_dna_names[:3]
                dna_compare = st.multiselect(
                    "Direktvergleich im 5-Saeulen-Profil (z. B. Champions vs. Nijman):",
                    options=avail_dna_names,
                    default=preferred_defaults,
                    max_selections=5,
                )
                if dna_compare:
                    dna_cats = [
                        "Top-10 Siegquote",
                        "TV Hold+Break",
                        "12-Darter Ceiling",
                        "TV Coin-Flip Clutch",
                        "Timing & Power/Low",
                    ]
                    dna_colors = ["#60A5FA", "#34D399", "#A78BFA", "#F43F5E", "#FBBF24"]
                    fig_dna_rad = go.Figure()
                    for idx, pname in enumerate(dna_compare):
                        r = df_dna.filter(pl.col("name") == pname).row(0, named=True)
                        vals = [
                            r["pillar_top10"],
                            r["pillar_tv_control"],
                            r["pillar_ceiling_12"],
                            r["pillar_tv_clutch"],
                            r["pillar_timing_consistency"],
                        ]
                        fig_dna_rad.add_trace(
                            go.Scatterpolar(
                                r=vals + [vals[0]],
                                theta=dna_cats + [dna_cats[0]],
                                fill="toself",
                                line={"color": dna_colors[idx % len(dna_colors)], "width": 2},
                                name=f"#{r['world_rank']} {pname} ({r['champion_dna_score']:.1f})",
                            )
                        )
                    fig_dna_rad.update_layout(
                        title="5-Saeulen Champion-DNA-Radar",
                        polar={
                            "bgcolor": "rgba(7, 11, 20, 0.72)",
                            "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.18)"},
                            "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.18)"},
                        },
                    )
                    st.plotly_chart(style_fig(fig_dna_rad, height=470), width="stretch")

            st.divider()

            # --- 2. Das Nijman-Paradoxon: Floor Hold+Break vs. TV Hold+Break ---
            section_header(
                "Faktor 1 • Buehnen-Stabilitaet (Stage Retention)",
                "Das 'Nijman-Paradoxon': Floor-Dominanz vs. TV-Buehnen-Dominanz",
                "Spieler unterhalb der gestrichelten Diagonale brechen auf TV-Buehnen im Vergleich zum ProTour-Floor ein.",
                """
                **Wie liest man diesen Quadranten-Plot?**
                - **X-Achse (`Floor Hold+Break`):** Summe aus Anwurf-Haltequote und Breakquote auf dem ProTour-Floor (ohne Kameras/Publikum).
                - **Y-Achse (`TV Hold+Break`):** Dieselbe Kennzahl auf grossen TV-Buehnen.
                - **Gestrichelte Linie (`TV = Floor`):** Wer nahe oder ueber der Linie liegt (z. B. **James Wade**, **Gary Anderson**, **Martin Schindler**, **Nathan Aspinall**), bringt 100 % seines Niveaus auf die Buehne.
                - **Rechts unten (rot):** Starke Floor-Dominatoren wie **Wessel Nijman** (`124,0` Floor -> `100,3` TV) oder **Chris Dobey** (`120,1` -> `92,0`), die auf der TV-Buehne ueber 20 Punkte verlieren.
                - **Rechts oben (blau):** **Luke Littler**, **Luke Humphries**, **Gerwyn Price** — selbst mit leichtem TV-Abschlag wegen staerkerer Gegner bleiben sie auf TV klar ueber `110`!
                """,
            )
            df_stage_valid = df_dna.filter(
                pl.col("floor_hold_break").is_not_null() & pl.col("tv_hold_break").is_not_null()
            )
            if len(df_stage_valid) > 0:
                fig_paradox = px.scatter(
                    df_stage_valid.to_pandas(),
                    x="floor_hold_break",
                    y="tv_hold_break",
                    color="player_archetype",
                    size="champion_dna_score",
                    color_discrete_map={
                        "Elite-Champion": "#60A5FA",
                        "Stage-Spezialist": "#34D399",
                        "Tour-Contender": "#64748B",
                        "Floor-Dominator (TV-Drop)": "#F43F5E",
                    },
                    text="name" if show_dna_names else None,
                    hover_name="name",
                    title="Floor Hold+Break vs. TV Hold+Break (Diagonale = kein Buehnen-Abfall)",
                    labels={
                        "floor_hold_break": "ProTour Floor: Hold % + Break %",
                        "tv_hold_break": "TV-Buehne: Hold % + Break %",
                        "player_archetype": "Archetyp",
                    },
                    hover_data=["world_rank", "stage_hb_retention", "floor_win_pct", "tv_win_pct"],
                )
                if show_dna_names:
                    fig_paradox.update_traces(textposition="top center", textfont={"size": 10.5, "color": "#E2E8F0"})
                fig_paradox.add_shape(
                    type="line",
                    x0=88,
                    y0=88,
                    x1=132,
                    y1=132,
                    line={"color": "rgba(148, 163, 184, 0.35)", "dash": "dash"},
                )
                st.plotly_chart(style_fig(fig_paradox, height=500), width="stretch")

            st.divider()

            # --- 3. Top-10-Barriere & TV Coin-Flip Clutch ---
            section_header(
                "Faktor 2 & 3 • Gegner-Ceiling & Enge TV-Matches",
                "Bilanz gegen die Top 10 & Siegquote in engen TV-Duellen (Coin-Flips)",
                "Links: Wer schlaegt tatsaechlich Top-10-Spieler? Rechts: Wer gewinnt 50/50- und Aussenseiter-Matches auf TV?",
                """
                **Warum diese beiden Kennzahlen Champions entlarven:**
                - **Siegquote gegen Top 10 (`win_pct_vs_top10`):** Nur vier Spieler weltweit gewinnen langfristig mehr als die Haelfte ihrer Spiele gegen Top-10-Gegner (**Littler, MVG, Humphries, Price**). Bemerkenswert: **MVG** hat gegen die Top 10 sogar eine hoehere Siegquote (`61,5 %`) als im Saisonschnitt!
                - **TV Coin-Flip Siegquote (`tv_coinflip_win_pct`):** Ausgewertet ueber 8.841 echte TV-Matches mit Vorab-Wahrscheinlichkeiten (`<= 55 %`, also ausgeglichene Duelle auf Augenhoehe). Hier trennt sich Nervenstaerke (**Littler `71 %`, Anderson `57 %`, Wade `55 %`, MVG `53 %`**) radikal von Top-Scorern mit TV-Blockade (**Nijman `27 %`, Heta `28 %`, Rock `33 %`**).
                """,
            )
            c_t10, c_cf = st.columns(2, gap="large")
            with c_t10:
                df_t10_plot = df_dna.filter(pl.col("win_pct_vs_top10").is_not_null()).sort("win_pct_vs_top10", descending=True).head(20)
                fig_t10 = px.bar(
                    df_t10_plot.to_pandas(),
                    x="win_pct_vs_top10",
                    y="name",
                    orientation="h",
                    color="top10_dropoff_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#60A5FA"]],
                    color_continuous_midpoint=-18.0,
                    text="win_pct_vs_top10",
                    title="Direkte H2H-Siegquote gegen Top-10-Spieler (%)",
                    labels={"win_pct_vs_top10": "Siegquote vs. Top 10 (%)", "name": "", "top10_dropoff_pp": "Drop vs. Gesamt"},
                    hover_data=["world_rank", "top10_dropoff_pp"],
                )
                fig_t10.add_vline(x=50, line_dash="dash", line_color="#60A5FA")
                fig_t10.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_t10, height=480), width="stretch")

            with c_cf:
                df_cf_plot = df_dna.filter(pl.col("tv_coinflip_win_pct").is_not_null()).sort("tv_coinflip_win_pct", descending=True).head(20)
                fig_cf = px.bar(
                    df_cf_plot.to_pandas(),
                    x="tv_coinflip_win_pct",
                    y="name",
                    orientation="h",
                    color="tv_woe_pct",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#34D399"]],
                    color_continuous_midpoint=0.0,
                    text="tv_coinflip_win_pct",
                    title="TV Coin-Flip & Underdog-Siegquote (Vorab-Win-Prob <= 55 %)",
                    labels={"tv_coinflip_win_pct": "TV Coin-Flip Siegquote (%)", "name": "", "tv_woe_pct": "TV WoE (%)"},
                    hover_data=["world_rank", "tv_woe_pct"],
                )
                fig_cf.add_vline(x=50, line_dash="dash", line_color="#34D399")
                fig_cf.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_cf, height=480), width="stretch")

            st.divider()

            # --- 4. 12-Darter Explosion Ceiling & Match-Timing Efficiency ---
            section_header(
                "Faktor 4 & 5 • Explosions-Ceiling & Leg-Timing",
                "12-Darter Kill-Shot-Anteil & Match-Timing-Effizienz",
                "Warum konstante 15-Darter gegen Top-5-Spieler nicht reichen – und wer die entscheidenden Legs gewinnt.",
                """
                - **Links (12-Darter Ceiling):** Gegen Rang #60 auf dem Floor gewinnt ein konstanter 15-Darter fast jedes Leg. Gegen Littler oder Humphries bei deren Anwurf verliert ein 15-Darter, weil sie selbst in 12–14 Darts checken! Nur wer regelmaessig **<= 12-Darter** einstreut (`legs_12_pct`), kann Top-Spieler auf TV breaken.
                - **Rechts (Match-Timing & Power-to-Low):**
                  - **X-Achse (`Power-to-Low Ratio`):** Verhaeltnis `140+-Aufnahmen / <60-Aufnahmen` (`> 1,0` heisst: mehr 140+/180er als Ausreisser unter 60!).
                  - **Y-Achse (`Match-Timing-Effizienz`):** `Match-Siegquote minus Leg-Siegquote` (`rho = +0,701` Korrelation mit dem Weltranglisten-Preisgeld!). Zeigt, wer enge Spiele 6:5 zieht, statt nur schwache Gegner 6:0 abzuschiessen.
                """,
            )
            c_c12, c_tim = st.columns(2, gap="large")
            with c_c12:
                fig_c12 = px.scatter(
                    df_dna.to_pandas(),
                    x="legs_15_pct",
                    y="legs_12_pct",
                    color="player_archetype",
                    size="champion_dna_score",
                    color_discrete_map={
                        "Elite-Champion": "#60A5FA",
                        "Stage-Spezialist": "#34D399",
                        "Tour-Contender": "#64748B",
                        "Floor-Dominator (TV-Drop)": "#F43F5E",
                    },
                    text="name" if show_dna_names else None,
                    hover_name="name",
                    title="15-Darter-Basis vs. 12-Darter-Explosionsrate (%)",
                    labels={
                        "legs_15_pct": "Gewonnene Legs in <= 15 Darts (%)",
                        "legs_12_pct": "Gewonnene Legs in <= 12 Darts (%)",
                    },
                    hover_data=["ceiling_12_share_of_15_pct", "world_rank"],
                )
                if show_dna_names:
                    fig_c12.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
                st.plotly_chart(style_fig(fig_c12, height=460), width="stretch")

            with c_tim:
                fig_tim = px.scatter(
                    df_dna.to_pandas(),
                    x="power_to_low_ratio",
                    y="match_timing_eff_pp",
                    color="player_archetype",
                    size="champion_dna_score",
                    color_discrete_map={
                        "Elite-Champion": "#60A5FA",
                        "Stage-Spezialist": "#34D399",
                        "Tour-Contender": "#64748B",
                        "Floor-Dominator (TV-Drop)": "#F43F5E",
                    },
                    text="name" if show_dna_names else None,
                    hover_name="name",
                    title="Power-to-Low Ratio (140+ / <60) vs. Match-Timing-Effizienz",
                    labels={
                        "power_to_low_ratio": "Power-to-Low Ratio (140+ pro <60-Aufnahme)",
                        "match_timing_eff_pp": "Match-Siegquote minus Leg-Siegquote (pp)",
                    },
                    hover_data=["world_rank", "est_winning_avg"],
                )
                if show_dna_names:
                    fig_tim.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
                fig_tim.add_vline(x=1.0, line_dash="dash", line_color="#64748B")
                st.plotly_chart(style_fig(fig_tim, height=460), width="stretch")

            with st.expander("Vollstaendige Datentabelle: Champion-DNA & Nijman-Paradoxon", expanded=False):
                st.dataframe(df_dna.to_pandas(), width="stretch", hide_index=True)

    # =========================================================================
    # TAB 1: MATCH RATING V1
    # =========================================================================
    with tab1:
        section_header(
            "Stufe 2 • Multi-Faktor-Rating",
            "Match Rating v1 (0–100)",
            "Gewichtete Leistungsbewertung aus Unpressured Scoring, Functional Finishing, Clutch und Konstanz.",
            """
            **Was misst das Match Rating v1?**
            Ein kontextbasiertes Rating von **0 bis 100**, das vier Saeulen kombiniert:
            - **40 % Unpressured Scoring:** 3-Dart-Average bei Restscore `> 170` (ohne Doppel-Pech).
            - **30 % Finishing-Effizienz:** Functional Doppelquote (Checkouts pro Doppel-Aufnahme).
            - **20 % Clutch-Faktor:** Functional Doppelquote unter Druck (Gegner `< 100` oder Deciding Leg).
            - **10 % Konstanz / Floor:** Anteil `100+`-Aufnahmen minus Ausreisser `< 45` im Scoring.

            **Filter:** Reagiert live auf Turnier-Kategorie (`Nur Majors`), Gegner-Qualitaet (`vs. Top 16`) und Min. Spiele.
            """,
        )
        if len(df_rating) == 0:
            st.info("Keine Spieler fuer die aktuellen Filter gefunden. Bitte Min. Spiele oder Average etwas lockern.")
        else:
            fig_mr = px.bar(
                df_rating.head(20).to_pandas(),
                x="match_rating_v1",
                y="player_name",
                orientation="h",
                color="match_rating_v1",
                color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#93C5FD"]],
                text="match_rating_v1",
                title="Top Spieler nach Match Rating v1",
                labels={"match_rating_v1": "Match Rating v1", "player_name": ""},
                hover_data=[
                    "world_rank",
                    "matches_played",
                    "overall_avg",
                    "scoring_avg_gt170",
                    "functional_double_pct",
                    "clutch_func_dbl_pct",
                ],
            )
            fig_mr.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_mr, height=480), width="stretch")

            section_header(
                "Profilvergleich",
                "4-Saeulen-Radar",
                "Direkter Vergleich der Staerken- und Schwaechenprofile ausgewaehlter Spieler.",
                """
                **Lesart:**
                - **Scoring (>170)** & **Konstanz** zeigen die rohe Scoring-Dominanz.
                - **Finishing** & **Clutch** zeigen, wer enge Legs und Drucksituationen entscheidet.
                """,
            )
            default_radar = df_rating["player_name"].head(3).to_list()
            radar_players = st.multiselect(
                "Spieler im Radar vergleichen (max. 5):",
                options=df_rating["player_name"].to_list(),
                default=default_radar,
                max_selections=5,
            )
            if radar_players:
                categories = ["Scoring (>170)", "Finishing (Func.)", "Clutch", "Konstanz"]
                palette = ["#60A5FA", "#34D399", "#A78BFA", "#F472B6", "#FBBF24"]
                fig_rad = go.Figure()
                for i, pname in enumerate(radar_players):
                    row = df_rating.filter(pl.col("player_name") == pname).row(0, named=True)
                    vals = [
                        row["rating_scoring"],
                        row["rating_finishing"],
                        row["rating_clutch"],
                        row["rating_consistency"],
                    ]
                    fig_rad.add_trace(
                        go.Scatterpolar(
                            r=vals + [vals[0]],
                            theta=categories + [categories[0]],
                            fill="toself",
                            line={"color": palette[i % len(palette)], "width": 2},
                            name=f"#{row['world_rank']} {pname} ({row['match_rating_v1']:.1f})",
                        )
                    )
                fig_rad.update_layout(
                    polar={
                        "bgcolor": "rgba(7, 11, 20, 0.72)",
                        "radialaxis": {
                            "visible": True,
                            "range": [0, 100],
                            "gridcolor": "rgba(96, 165, 250, 0.18)",
                        },
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.18)"},
                    }
                )
                st.plotly_chart(style_fig(fig_rad, height=420), width="stretch")

            with st.expander("Datentabelle: Match Rating v1", expanded=False):
                st.dataframe(df_rating.to_pandas(), width="stretch", hide_index=True)

    # =========================================================================
    # TAB 2: GEGNER-EFFEKT (AVERAGE & CHECKOUT-QUOTE)
    # =========================================================================
    with tab2:
        section_header(
            "Stufe 1 • Gegner-Impact (Average & Doppelquote)",
            "Gegner Over-/Underperformance gegen Spieler A",
            "Misst, wie stark Average und Checkout-Quote der Gegner gegen Spieler A von ihrem eigenen Jahresschnitt abweichen.",
            """
            **Wie wird gerechnet (ohne Selbst-Leakage)?**
            Fuer jedes Match von Spieler A gegen Gegner B wird B's Leistung gegen A mit B's eigenem
            Jahresschnitt aus *allen anderen Matches* verglichen (gewichtet nach gespielten Legs bzw. Doppel-Darts):
            - **Average-Quotient** = `Gegner-Avg gegen A / Gegner-Jahres-Avg`
            - **Checkout-Quotient** = `Gegner-Doppelquote gegen A / Gegner-Jahres-Doppelquote`

            **Interpretation:**
            - **Quotient `< 1.00` (negatives Delta):** Gegner spielen **schwaecher** als normal gegen Spieler A.
            - **Quotient `> 1.00` (positives Delta):** Gegner spielen **besser** als normal gegen Spieler A.

            **Tipp:** Nutze links **Turnier-Kategorie = Nur Major-Turniere** und **Einbezogene Gegner = Nur gegen Top 20 / Top 32**!
            """,
        )
        if len(df_opp) == 0:
            st.info("Keine Daten fuer diese Kombination aus Turnier-, Gegner-Ranglisten- und Min.-Spiele-Filter.")
        else:
            opp_display_mode = st.radio(
                "Darstellung der Abweichung:",
                options=["Absolute Abweichung (Punkte / pp)", "Relative Abweichung / Delta (%)"],
                index=0,
                horizontal=True,
            )
            df_opp_plot = df_opp.with_columns(
                [
                    ((pl.col("over_under_quotient") - 1.0) * 100.0).round(2).alias("avg_rel_delta_pct"),
                    ((pl.col("opp_dbl_quotient") - 1.0) * 100.0).round(2).alias("dbl_rel_delta_pct"),
                ]
            )
            is_abs = opp_display_mode.startswith("Absolute")
            avg_col = "avg_delta_pts" if is_abs else "avg_rel_delta_pct"
            dbl_col = "opp_dbl_delta_pp" if is_abs else "dbl_rel_delta_pct"
            avg_label = "Absolute Abweichung Gegner-Avg (Punkte)" if is_abs else "Relative Abweichung Gegner-Avg (%)"
            dbl_label = "Absolute Abweichung Gegner-Checkout (pp)" if is_abs else "Relative Abweichung Gegner-Checkout (%)"

            c_left, c_right = st.columns(2, gap="large")
            with c_left:
                fig_opp_avg = px.bar(
                    df_opp_plot.sort(avg_col).head(20).to_pandas(),
                    x=avg_col,
                    y="player_name",
                    orientation="h",
                    color="over_under_quotient",
                    color_continuous_scale=[[0, "#34D399"], [0.5, "#334155"], [1, "#F43F5E"]],
                    color_continuous_midpoint=1.0,
                    text=avg_col,
                    title=f"Gegner-Average vs. Jahres-Baseline ({'Absolut' if is_abs else 'Relativ %'})",
                    labels={avg_col: avg_label, "player_name": ""},
                    hover_data=[
                        "world_rank",
                        "opp_avg_vs_player",
                        "opp_baseline_avg",
                        "avg_delta_pts",
                        "over_under_quotient",
                        "matches_played",
                    ],
                )
                fig_opp_avg.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_opp_avg.update_layout(yaxis={"categoryorder": "total descending"})
                st.plotly_chart(style_fig(fig_opp_avg, height=500), width="stretch")

            with c_right:
                fig_opp_dbl = px.bar(
                    df_opp_plot.sort(dbl_col).head(20).to_pandas(),
                    x=dbl_col,
                    y="player_name",
                    orientation="h",
                    color="opp_dbl_quotient",
                    color_continuous_scale=[[0, "#34D399"], [0.5, "#334155"], [1, "#F43F5E"]],
                    color_continuous_midpoint=1.0,
                    text=dbl_col,
                    title=f"Gegner-Checkout-Quote vs. Jahres-Baseline ({'Absolut' if is_abs else 'Relativ %'})",
                    labels={dbl_col: dbl_label, "player_name": ""},
                    hover_data=[
                        "world_rank",
                        "opp_dbl_pct_vs_player",
                        "opp_baseline_dbl_pct",
                        "opp_dbl_delta_pp",
                        "opp_dbl_quotient",
                        "matches_played",
                    ],
                )
                fig_opp_dbl.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_opp_dbl.update_layout(yaxis={"categoryorder": "total descending"})
                st.plotly_chart(style_fig(fig_opp_dbl, height=500), width="stretch")

            # Kombi-Matrix: Average-Effekt vs. Checkout-Effekt
            show_names_opp = st.checkbox("Spielernamen im Kombi-Scatter anzeigen", value=True, key="opp_names")
            fig_opp_sc = px.scatter(
                df_opp_plot.to_pandas(),
                x=avg_col,
                y=dbl_col,
                size="matches_played",
                color="over_under_quotient",
                color_continuous_scale="Blues_r",
                text="player_name" if show_names_opp else None,
                hover_name="player_name",
                title=f"Kombi-Matrix: Gegner Average vs. Gegner Checkout ({'Absolut' if is_abs else 'Relativ %'})",
                labels={avg_col: avg_label, dbl_col: dbl_label},
                hover_data=["world_rank", "matches_played", "opp_avg_vs_player", "opp_dbl_pct_vs_player"],
            )
            if show_names_opp:
                fig_opp_sc.update_traces(textposition="top center", textfont={"size": 11, "color": "#E2E8F0"})
            fig_opp_sc.add_vline(x=0, line_dash="dash", line_color="#475569")
            fig_opp_sc.add_hline(y=0, line_dash="dash", line_color="#475569")
            st.plotly_chart(style_fig(fig_opp_sc, height=450), width="stretch")

            with st.expander("Datentabelle: Gegner-Effekt (Average & Checkout)", expanded=False):
                st.dataframe(df_opp.to_pandas(), width="stretch", hide_index=True)

    # =========================================================================
    # TAB LEVEL-SCALING: EIGENE LEISTUNG JE NACH GEGNER-RANG & GEGNER-AVERAGE
    # =========================================================================
    with tab_lvl:
        section_header(
            "Stufe 1 & Echte PDC-TV-Daten • Adaptivitaet",
            "Eigenes Spielniveau nach Gegner-Weltrangliste (Top 8 vs. Rang 17–32)",
            "Spielt ein Spieler gegen Top-8-Gegner besser ('Big-Game-Elevator') oder baut er gegen die Weltspitze ab ('Frontrunner')?",
            """
            **Unterschied zum Tab 'Gegner-Effekt':**
            Waehrend *Gegner-Effekt* misst, wie sich **der Gegner** gegen Spieler A veraendert, misst *Level-Scaling*,
            wie sich **die eigene Leistung von Spieler A** (eigener Match-Average & eigene Doppelquote) je nach Qualitaet des Gegners verschiebt:
            - **`top8_vs_lower_avg_delta` > 0:** Spieler A steigert seinen eigenen Average gegen Top-8-Spieler im Vergleich zu Duellen gegen Rang 17–32.
            - **`top8_vs_lower_avg_delta` < 0:** Spieler A glaenzt vor allem gegen tiefer platzierte Gegner, verliert gegen Top-8-Druck aber Punkte im eigenen Spiel.
            """,
        )

        df_rk_buckets_raw, df_rk_sum_raw = performance_by_opponent_rank(
            con,
            tournament_scope=tournament_scope,
            min_matches_total=max(4, min_matches),
        )
        df_rk_sum = filter_displayed_players(
            df_rk_sum_raw, allowed_s2_players, max_display_rank, selected_players
        )
        df_rk_buckets = filter_displayed_players(
            df_rk_buckets_raw, allowed_s2_players, max_display_rank, selected_players
        )

        lvl_metric_mode = st.radio(
            "Eigene Kennzahl nach Gegner-Rangliste:",
            options=["Eigener 3-Dart-Average", "Eigene Doppelquote (%)"],
            horizontal=True,
        )

        if len(df_rk_sum) == 0:
            st.info("Zu wenige Spiele ueber verschiedene Gegner-Ranglisten-Stufen fuer die aktuellen Filter.")
        else:
            c_rk1, c_rk2 = st.columns([1.15, 1.0], gap="large")
            is_avg_mode = lvl_metric_mode.startswith("Eigener 3-Dart")
            delta_col = "top8_vs_lower_avg_delta" if is_avg_mode else "top8_vs_lower_dbl_delta_pp"
            bucket_val_col = "own_avg" if is_avg_mode else "own_dbl_pct"

            with c_rk1:
                fig_rk_d = px.bar(
                    df_rk_sum.sort(delta_col, descending=True).head(22).to_pandas(),
                    x=delta_col,
                    y="player_name",
                    orientation="h",
                    color=delta_col,
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#60A5FA"]],
                    color_continuous_midpoint=0.0,
                    text=delta_col,
                    title=(
                        "Eigener Average: Gegen Top 8 minus gegen Rang 17–32 (Punkte)"
                        if is_avg_mode
                        else "Eigene Doppelquote: Gegen Top 8 minus gegen Rang 17–32 (pp)"
                    ),
                    labels={delta_col: "Delta vs. Top 8", "player_name": ""},
                    hover_data=[
                        "world_rank",
                        "avg_vs_top8",
                        "avg_vs_rank17_32",
                        "dbl_vs_top8_pct",
                        "dbl_vs_rank17_32_pct",
                        "matches_played",
                    ],
                )
                fig_rk_d.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_rk_d.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_rk_d, height=490), width="stretch")

            with c_rk2:
                if len(df_rk_buckets) > 0:
                    piv_rk = (
                        df_rk_buckets.pivot(
                            on="opp_rank_tier",
                            index="player_name",
                            values=bucket_val_col,
                        )
                        .to_pandas()
                        .set_index("player_name")
                    )
                    piv_rk = piv_rk.reindex(sorted(piv_rk.columns), axis=1)
                    fig_rk_hm = px.imshow(
                        piv_rk,
                        text_auto=".1f",
                        color_continuous_scale="Blues",
                        aspect="auto",
                        title=f"Heatmap: {lvl_metric_mode} je Gegner-Ranglisten-Stufe",
                    )
                    st.plotly_chart(style_fig(fig_rk_hm, height=490), width="stretch")

        st.divider()

        # --- 2. Eigene Performance nach Gegner-Match-Average & Pace-Coupling r ---
        section_header(
            "Stufe 1 • Pace-Matching & Mitzieh-Effekt",
            "Eigenes Niveau nach Tages-Average des Gegners & Pace-Coupling-Korrelation",
            "Waechst ein Spieler mit einem heissen Gegner (>= 96 Avg) mit – oder spielt er wie ein Metronom unabhaengig vom Gegner?",
            """
            **Zwei spannende Konzepte:**
            1. **Hot- vs. Cold-Opponent-Delta (`hot_vs_cold_avg_delta`):**
               Eigener Match-Average, wenn der Gegner im selben Spiel heiss laeuft (`>= Hot-Schwelle`), minus eigener Average,
               wenn der Gegner schwach spielt (`< Cold-Schwelle`).
            2. **Pace-Coupling-Korrelation `r(Eigener Avg, Gegner Avg)` (Bonus-Idee):**
               - **`r > +0,20` ('Mitzieher / Pace-Scaler'):** Braucht und nutzt starkes Gegner-Tempo, um selbst ans Limit zu kommen.
               - **`r ~ 0,00` ('Metronom'):** Wirft seinen Stiefel voellig unabhaengig vom Gegner herunter.
               - **`r < -0,20` ('Frontrunner'):** Spielt frei auf, wenn der Gegner schwach ist, verkrampft aber bei starkem Gegenwind.
            """,
        )

        c_sl1, c_sl2, c_sl3 = st.columns([1.2, 1.2, 1.2])
        with c_sl1:
            hot_opp_th = st.slider("Schwelle 'Heisser Gegner' (Avg >=", 93.0, 101.0, 96.0, 0.5)
        with c_sl2:
            cold_opp_th = st.slider("Schwelle 'Kalter Gegner' (Avg <", 85.0, 93.0, 90.0, 0.5)
        with c_sl3:
            show_pace_names = st.checkbox("Namen im Pace-Coupling-Scatter anzeigen", value=True, key="pace_names")

        df_opp_avg_scale = filter_displayed_players(
            performance_by_opponent_avg(
                con,
                hot_threshold=hot_opp_th,
                cold_threshold=cold_opp_th,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_matches=max(4, min_matches),
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )

        if len(df_opp_avg_scale) == 0:
            st.info("Keine ausreichenden Spiele in beiden Gegner-Average-Zonen fuer diese Schwellenwerte.")
        else:
            c_pa1, c_pa2 = st.columns(2, gap="large")
            with c_pa1:
                fig_hot = px.bar(
                    df_opp_avg_scale.head(20).to_pandas(),
                    x="hot_vs_cold_avg_delta",
                    y="player_name",
                    orientation="h",
                    color="hot_vs_cold_avg_delta",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#34D399"]],
                    color_continuous_midpoint=0.0,
                    text="hot_vs_cold_avg_delta",
                    title=f"Eigener Avg bei Gegner >= {hot_opp_th:.1f} minus Gegner < {cold_opp_th:.1f}",
                    labels={"hot_vs_cold_avg_delta": "Eigenes Avg-Delta (Punkte)", "player_name": ""},
                    hover_data=["avg_vs_hot_opp", "avg_vs_cold_opp", "pace_coupling_corr", "matches_played"],
                )
                fig_hot.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_hot.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_hot, height=460), width="stretch")

            with c_pa2:
                fig_corr = px.scatter(
                    df_opp_avg_scale.to_pandas(),
                    x="pace_coupling_corr",
                    y="hot_vs_cold_avg_delta",
                    size="matches_played",
                    color="overall_own_avg",
                    color_continuous_scale="Blues",
                    text="player_name" if show_pace_names else None,
                    hover_name="player_name",
                    title="Pace-Coupling-Matrix: Korrelation r(Eigener Avg, Gegner Avg) vs. Hot-Delta",
                    labels={
                        "pace_coupling_corr": "Pace-Coupling Korrelation (r)",
                        "hot_vs_cold_avg_delta": "Avg-Delta Heisser vs. Kalter Gegner",
                        "overall_own_avg": "Eigener Avg",
                    },
                    hover_data=["world_rank", "avg_vs_hot_opp", "avg_vs_cold_opp"],
                )
                if show_pace_names:
                    fig_corr.update_traces(textposition="top center", textfont={"size": 10.5, "color": "#E2E8F0"})
                fig_corr.add_vline(x=0, line_dash="dash", line_color="#475569")
                fig_corr.add_hline(y=0, line_dash="dash", line_color="#475569")
                st.plotly_chart(style_fig(fig_corr, height=460), width="stretch")

        st.divider()

        # --- 3. Echte PDC-TV-Daten: Wins Over Expected vs Top 8 vs Outside Top 16 ---
        section_header(
            "100 % Echte PDC-TV-Daten • 8.841 TV-Matches",
            "Echte PDC Big-Game-Elevation: Wins Over Expected gegen Top 8 vs. ausserhalb Top 16",
            "Wer uebertrifft auf echten PDC-TV-Buehnen die Vorab-Erwartung speziell gegen Top-8-Gegner?",
            """
            Berechnet direkt aus den **8.841 echten PDC-TV-Spielen** (`open_predictions_backtest`, ab 2023):
            Vergleicht `Wins Over Expected (%)` gegen **Top-8-Weltranglistenspieler** mit `Wins Over Expected (%)`
            gegen Spieler ausserhalb der Top 16 (`big_game_elevation_woe_pp`).
            """,
        )
        df_real_woe = real_pdc_woe_by_opponent_rank(con, start_year=2023, min_tv_matches=10)
        if max_display_rank is not None:
            df_real_woe = df_real_woe.filter(pl.col("world_rank") <= max_display_rank)
        if selected_players:
            df_real_woe = df_real_woe.filter(pl.col("name").is_in(selected_players))

        if len(df_real_woe) > 0:
            fig_rwoe = px.bar(
                df_real_woe.head(22).to_pandas(),
                x="woe_vs_top8_pct",
                y="name",
                orientation="h",
                color="big_game_elevation_woe_pp",
                color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#60A5FA"]],
                color_continuous_midpoint=0.0,
                text="woe_vs_top8_pct",
                title="Echte PDC-TV-Daten: Wins Over Expected (%) speziell gegen Top-8-Gegner",
                labels={
                    "woe_vs_top8_pct": "TV Wins Over Expected vs. Top 8 (%)",
                    "name": "",
                    "big_game_elevation_woe_pp": "Elevation vs. Rang 17+",
                },
                hover_data=["world_rank", "matches_vs_top8", "win_pct_vs_top8", "woe_vs_outside_top16_pct"],
            )
            fig_rwoe.add_vline(x=0, line_dash="dash", line_color="#64748B")
            fig_rwoe.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_rwoe, height=460), width="stretch")

    # =========================================================================
    # TAB 3: DRUCK-SWING & FUNCTIONAL DOUBLE
    # =========================================================================
    with tab3:
        section_header(
            "Stufe 2 • Druck-Resilienz",
            "Groesste Veraenderung der Checkout-Quote: Unter Druck vs. Ohne Druck",
            "Waehle die Druck-Definition und sieh sofort, wer unter Druck zulegt und wer am staerksten einbricht.",
            """
            **Was misst der Pressure Swing?**
            Differenz der **Functional Doppelquote** in Drucksituationen minus der Quote ohne Druck (`Gegner > 170`):
            `Pressure Swing (pp) = Functional Double % (Druck) - Functional Double % (Gegner > 170)`

            - **Positiv (blau/gruen):** Spieler steigert seine Checkout-Quote unter Druck.
            - **Negativ (rot):** Spieler verliert unter Druck deutlich an Effizienz.
            """,
        )
        pressure_modes = {
            "Gegner < 60 Punkte": "opp_lt_60",
            "Gegner < 100 Punkte": "opp_lt_100",
            "Gegner auf 1-Dart-Finish (<=40/50)": "opp_1dart",
            "Deciding Leg": "deciding_leg",
        }
        chosen_p_label = st.radio(
            "Druck-Definition:",
            options=list(pressure_modes.keys()),
            horizontal=True,
        )
        chosen_p_mode = pressure_modes[chosen_p_label]

        df_pressure = filter_displayed_players(
            pressure_checkout_summary(
                con,
                min_pressure_visits=max(3, min_matches),
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_matches=min_matches,
                pressure_mode=chosen_p_mode,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )
        df_pressure_buckets = filter_displayed_players(
            pressure_checkout_buckets(
                con,
                min_visits_per_bucket=3,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )

        if len(df_pressure) == 0:
            st.info("Zu wenige Druck-Aufnahmen fuer die aktuellen Filter.")
        else:
            c_sw, c_hm = st.columns([1.15, 1.0], gap="large")
            with c_sw:
                fig_swing = px.bar(
                    df_pressure.to_pandas(),
                    x="pressure_swing_pp",
                    y="player_name",
                    orientation="h",
                    color="pressure_swing_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    text="pressure_swing_pp",
                    title=f"Pressure Swing ({chosen_p_label} vs. Gegner > 170)",
                    labels={"pressure_swing_pp": "Delta Checkout-Quote (pp)", "player_name": ""},
                    hover_data=[
                        "func_dbl_pressure_pct",
                        "func_dbl_no_pressure_pct",
                        "visits_under_pressure",
                        "visits_no_pressure",
                    ],
                )
                fig_swing.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_swing.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_swing, height=500), width="stretch")

            with c_hm:
                if len(df_pressure_buckets) > 0:
                    piv = (
                        df_pressure_buckets.pivot(
                            on="pressure_bucket",
                            index="player_name",
                            values="functional_double_pct",
                        )
                        .to_pandas()
                        .set_index("player_name")
                    )
                    piv = piv.reindex(sorted(piv.columns), axis=1)
                    fig_hm = px.imshow(
                        piv,
                        text_auto=".1f",
                        color_continuous_scale="Blues",
                        aspect="auto",
                        title="Heatmap: Functional Double % ueber alle 5 Druck-Stufen",
                    )
                    st.plotly_chart(style_fig(fig_hm, height=500), width="stretch")

        st.divider()

        section_header(
            "Stufe 2 • Abschluss-Effizienz",
            "Functional Doppelquote vs. Klassische Doppelquote",
            "Vergleicht die Abschlussquote pro Aufnahme (Functional) mit der klassischen Trefferquote pro Dart.",
            """
            **Functional Doppelquote:** `Checkouts / Aufnahmen mit >= 1 Doppel-Dart`.
            Wer bei 32 Punkten erst mit dem 3. Dart checkt, hat klassisch `33,3 %`, aber funktional `100 %` —
            denn das Leg ist in derselben Aufnahme gewonnen.
            """,
        )
        if len(df_func) > 0:
            df_func_long = (
                df_func.head(20)
                .select(["player_name", "functional_double_pct", "classic_double_pct"])
                .unpivot(
                    index="player_name",
                    on=["functional_double_pct", "classic_double_pct"],
                    variable_name="Metrik",
                    value_name="Quote (%)",
                )
                .with_columns(
                    pl.when(pl.col("Metrik") == "functional_double_pct")
                    .then(pl.lit("Functional Doppelquote (pro Aufnahme)"))
                    .otherwise(pl.lit("Klassische Doppelquote (pro Dart)"))
                    .alias("Metrik")
                )
            )
            fig_func = px.bar(
                df_func_long.to_pandas(),
                x="player_name",
                y="Quote (%)",
                color="Metrik",
                barmode="group",
                color_discrete_sequence=["#60A5FA", "#334155"],
                title="Functional vs. Klassische Doppelquote (Top 20)",
            )
            fig_func.update_layout(xaxis_tickangle=-35)
            st.plotly_chart(style_fig(fig_func, height=400), width="stretch")

    # =========================================================================
    # TAB 4: PUNISH SCORE (NACH GEGNER-DOPPELFEEHLER)
    # =========================================================================
    with tab4:
        section_header(
            "Stufe 2 • Echte PDC xCO-Gewichtung",
            "Punish-Checkout nach vergebenen Gegner-Doppeln",
            "Misst, wie konsequent ein Spieler checkt, direkt nachdem der Gegner mindestens 1 Dart auf Doppel verworfen hat.",
            """
            **Szenario:** Der Gegner hatte in der unmittelbar vorherigen Aufnahme Darts auf Doppel und hat verfehlt.
            Jetzt kommst du ans Board.

            **Kennzahlen:**
            - **Punish Finish Rate (%):** Checkout-Quote ueber alle finishbaren Restscores (`<= 170`, kein Bogey).
            - **xCO-Delta (pp):** Tatsaechliche Punish-Quote minus **echte empirische PDC-Erwartungsquote** (`open_checkout_by_score`).
              Ein 121er Punish-Checkout wiegt deutlich schwerer als eine 32.
            - **Punish Score (0–100):** `50` = Tour-Erwartungswert, `> 65` = eiskalter Punisher, `< 40` = laesst Gegner am Leben.
            """,
        )
        if len(df_punish) == 0:
            st.info("Keine Punish-Daten fuer die aktuellen Filter gefunden.")
        else:
            show_names_pun = st.checkbox("Spielernamen im Scatter anzeigen", value=True, key="pun_names")
            fig_pun = px.scatter(
                df_punish.to_pandas(),
                x="punish_finish_rate_pct",
                y="punish_xco_delta_pp",
                size="punish_finish_chances",
                color="punish_score",
                color_continuous_scale=[[0, "#1E293B"], [0.5, "#3B82F6"], [1, "#34D399"]],
                text="player_name" if show_names_pun else None,
                hover_name="player_name",
                title="Punish-Matrix: Tatsaechliche Quote vs. Ueberperformance gegen PDC-Erwartungswert",
                labels={
                    "punish_finish_rate_pct": "Punish Finish Rate (%)",
                    "punish_xco_delta_pp": "xCO-Delta vs. PDC-Erwartung (pp)",
                    "punish_score": "Punish Score",
                },
                hover_data=[
                    "world_rank",
                    "punish_finish_chances",
                    "punish_checkouts",
                    "expected_finish_rate_pct",
                    "punish_func_dbl_pct",
                    "normal_func_dbl_pct",
                ],
            )
            if show_names_pun:
                fig_pun.update_traces(textposition="top center", textfont={"size": 11, "color": "#E2E8F0"})
            fig_pun.add_hline(y=0, line_dash="dash", line_color="#64748B")
            st.plotly_chart(style_fig(fig_pun, height=480), width="stretch")

            df_pun_bar = (
                df_punish.head(20)
                .select(["player_name", "punish_func_dbl_pct", "normal_func_dbl_pct"])
                .unpivot(
                    index="player_name",
                    on=["punish_func_dbl_pct", "normal_func_dbl_pct"],
                    variable_name="Typ",
                    value_name="Functional Double (%)",
                )
                .with_columns(
                    pl.when(pl.col("Typ") == "punish_func_dbl_pct")
                    .then(pl.lit("Direkt nach Gegner-Doppelfehler"))
                    .otherwise(pl.lit("Normale Doppelchancen"))
                    .alias("Typ")
                )
            )
            fig_pun_bar = px.bar(
                df_pun_bar.to_pandas(),
                x="player_name",
                y="Functional Double (%)",
                color="Typ",
                barmode="group",
                color_discrete_sequence=["#38BDF8", "#334155"],
                title="Functional Double % direkt nach Gegner-Doppelfehler vs. Normal",
            )
            fig_pun_bar.update_layout(xaxis_tickangle=-35)
            st.plotly_chart(style_fig(fig_pun_bar, height=390), width="stretch")

            with st.expander("Datentabelle: Punish Score", expanded=False):
                st.dataframe(df_punish.to_pandas(), width="stretch", hide_index=True)

    # =========================================================================
    # TAB FINISH-UEBERGANG & SETUP-SCHOCK (BEIDE RICHTUNGEN + FLOW-BONUS)
    # =========================================================================
    with tab_trans:
        section_header(
            "Stufe 2 • Uebergang in den Finishbereich (Transition Telemetry)",
            "Checkout-Veraenderung nach starkem Uebergang in den Finishbereich",
            "Beide Richtungen: (1) Meine Checkout-Quote nach starkem Gegner-Setup & (2) Gegner-Checkout-Quote nach meinem starken Setup.",
            """
            **Was ist ein 'starker Uebergang in den Finishbereich' (Transition Shot)?**
            Ein Spieler startet ausserhalb des Zielbereichs (`Restscore > Ziel-Schwelle`) und stellt sich mit einer
            starken Aufnahme (`>= 100` / `120` / `135` Punkte) in einem Zug direkt auf ein gefährliches Finish (`<= 60` oder `<= 40`).

            **Warum ist das psychologisch anders als normaler Druck?**
            Eben schien der Gegner bei `180` Rest noch weit weg — ploetzlich wirft er `140` auf `40` Rest!
            Dieser ploetzliche **Momentum-Schock** wirkt in zwei Richtungen:
            1. **Meine Shock-Resilienz (links):** Bleibt meine Functional Doppelquote stabil, wenn der Gegner sich gerade stark gestellt hat?
            2. **Mein Setup-Schock auf den Gegner (rechts):** Wie stark bricht die Checkout-Quote *meines Gegners* ein (`negatives Delta = starker Druck`), wenn *ich* mich direkt vor seinem Wurf stark auf ein Finish stelle?
            """,
        )

        c_tr1, c_tr2, c_tr3 = st.columns([1.3, 1.3, 1.1])
        with c_tr1:
            trans_min_pts = st.radio(
                "Mindest-Aufnahme fuer 'guten Uebergang':",
                options=[100, 120, 135],
                format_func=lambda x: f">= {x} Punkte",
                horizontal=True,
            )
        with c_tr2:
            trans_max_leave = st.radio(
                "Gestellter Finish-Bereich:",
                options=[60, 40],
                format_func=lambda x: f"Rest <= {x} (Top-Finish)" if x == 40 else f"Rest <= {x} Punkte",
                horizontal=True,
            )
        with c_tr3:
            show_trans_names = st.checkbox("Namen im Quadranten anzeigen", value=True, key="tr_names")

        df_my_res = filter_displayed_players(
            checkout_after_opponent_transition(
                con,
                min_transition_points=trans_min_pts,
                max_leave_score=trans_max_leave,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_shock_visits=max(3, min_matches // 2),
                min_matches=min_matches,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )
        df_opp_shock = filter_displayed_players(
            opponent_checkout_after_my_transition(
                con,
                min_transition_points=trans_min_pts,
                max_leave_score=trans_max_leave,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_induced_visits=max(3, min_matches // 2),
                min_matches=min_matches,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )

        col_tr_l, col_tr_r = st.columns(2, gap="large")
        with col_tr_l:
            if len(df_my_res) == 0:
                st.info("Zu wenige Transition-Events des Gegners bei den aktuellen Filtern.")
            else:
                fig_res = px.bar(
                    df_my_res.head(20).to_pandas(),
                    x="transition_resilience_delta_pp",
                    y="player_name",
                    orientation="h",
                    color="transition_resilience_delta_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#60A5FA"]],
                    color_continuous_midpoint=0.0,
                    text="transition_resilience_delta_pp",
                    title="1) Meine Checkout-Veraenderung nach Gegner-Uebergang (pp)",
                    labels={"transition_resilience_delta_pp": "Mein Functional-Double-Delta (pp)", "player_name": ""},
                    hover_data=[
                        "func_dbl_after_opp_transition_pct",
                        "func_dbl_baseline_pct",
                        "shock_double_visits",
                    ],
                )
                fig_res.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_res.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_res, height=480), width="stretch")

        with col_tr_r:
            if len(df_opp_shock) == 0:
                st.info("Zu wenige eigene Transition-Events vor Gegner-Doppeln bei aktuellen Filtern.")
            else:
                fig_shk = px.bar(
                    df_opp_shock.head(20).to_pandas(),
                    x="opp_checkout_delta_pp",
                    y="player_name",
                    orientation="h",
                    color="opp_checkout_delta_pp",
                    color_continuous_scale=[[0, "#34D399"], [0.5, "#334155"], [1, "#F43F5E"]],
                    color_continuous_midpoint=0.0,
                    text="opp_checkout_delta_pp",
                    title="2) Gegner-Checkout-Veraenderung nach MEINEM Uebergang (pp)",
                    labels={"opp_checkout_delta_pp": "Gegner Functional-Double-Delta (pp)", "player_name": ""},
                    hover_data=[
                        "opp_func_dbl_after_my_transition_pct",
                        "opp_func_dbl_normal_pct",
                        "induced_pressure_visits",
                    ],
                )
                fig_shk.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_shk.update_layout(yaxis={"categoryorder": "total descending"})
                st.plotly_chart(style_fig(fig_shk, height=480), width="stretch")

        # Kombi-Quadrant aus beiden Richtungen
        if len(df_my_res) > 0 and len(df_opp_shock) > 0:
            df_tr_comb = df_my_res.join(
                df_opp_shock.select(
                    ["player_id", "opp_checkout_delta_pp", "opp_func_dbl_after_my_transition_pct"]
                ),
                on="player_id",
                how="inner",
            ).with_columns((-pl.col("opp_checkout_delta_pp")).round(2).alias("setup_intimidation_effect_pp"))

            if len(df_tr_comb) > 0:
                fig_tr_q = px.scatter(
                    df_tr_comb.to_pandas(),
                    x="transition_resilience_delta_pp",
                    y="setup_intimidation_effect_pp",
                    size="shock_double_visits",
                    color="func_dbl_after_opp_transition_pct",
                    color_continuous_scale="Blues",
                    text="player_name" if show_trans_names else None,
                    hover_name="player_name",
                    title="Transition-Dominanz-Quadrant: Eigene Schock-Resilienz (X) vs. Ausgeloester Gegner-Einbruch (Y)",
                    labels={
                        "transition_resilience_delta_pp": "Meine Resilienz nach Gegner-Setup (pp)",
                        "setup_intimidation_effect_pp": "Gegner-Checkout-Verlust nach meinem Setup (+pp = Gegner bricht ein)",
                        "func_dbl_after_opp_transition_pct": "Meine Quote (%)",
                    },
                    hover_data=["world_rank", "opp_checkout_delta_pp"],
                )
                if show_trans_names:
                    fig_tr_q.update_traces(textposition="top center", textfont={"size": 10.5, "color": "#E2E8F0"})
                fig_tr_q.add_vline(x=0, line_dash="dash", line_color="#475569")
                fig_tr_q.add_hline(y=0, line_dash="dash", line_color="#475569")
                st.plotly_chart(style_fig(fig_tr_q, height=450), width="stretch")

        st.divider()

        # --- Bonus aus der Transition-Idee: Eigener Flow-Checkout & Setup-Architekt ---
        section_header(
            "Stufe 2 • Weiterentwickelte Transition-Stats (Bonus)",
            "Eigener 'Flow-Checkout-Boost' & Transition-Architekt-Quote (171–240 -> 1-Dart-Doppel)",
            "Links: Nehme ich den Rhythmus meines eigenen starken Setups ins naechste Checkout mit? Rechts: Wer stellt sich am saubersten Tops/D16?",
            """
            **Zwei direkte Weiterentwicklungen deiner Uebergangs-Idee:**
            1. **Eigener Flow-Checkout-Boost (`flow_boost_delta_pp`):**
               Vergleicht meine Functional Doppelquote in der Aufnahme *nachdem ich mir das Finish selbst mit einer starken `100+`-Transition gestellt habe*
               mit meiner Doppelquote, wenn ich mich nur langsam/holprig in den Finishbereich geschleppt habe.
            2. **Transition-Architekt-Quote (`prime_leave_architect_pct`):**
               In wie viel Prozent aller Aufnahmen aus der hohen Setup-Zone (`171–240` Rest) landet der Spieler in einem einzigen Besuch
               direkt auf einem **sauberen 1-Dart-Doppel (`<= 40` gerade oder `50`)**?
            """,
        )
        df_flow = filter_displayed_players(
            own_flow_checkout_and_setup_architect(
                con,
                min_transition_points=trans_min_pts,
                max_leave_score=trans_max_leave,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_flow_visits=max(3, min_matches // 2),
                min_matches=min_matches,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )
        if len(df_flow) > 0:
            c_fl1, c_fl2 = st.columns(2, gap="large")
            with c_fl1:
                fig_fl = px.bar(
                    df_flow.sort("flow_boost_delta_pp", descending=True).head(20).to_pandas(),
                    x="flow_boost_delta_pp",
                    y="player_name",
                    orientation="h",
                    color="flow_boost_delta_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#60A5FA"]],
                    color_continuous_midpoint=0.0,
                    text="flow_boost_delta_pp",
                    title="Eigener Flow-Checkout-Boost nach eigenem starken Setup (pp)",
                    labels={"flow_boost_delta_pp": "Flow-Boost Delta (pp)", "player_name": ""},
                    hover_data=["flow_func_dbl_pct", "non_flow_func_dbl_pct", "flow_double_visits"],
                )
                fig_fl.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_fl.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_fl, height=450), width="stretch")

            with c_fl2:
                fig_arch = px.bar(
                    df_flow.sort("prime_leave_architect_pct", descending=True).head(20).to_pandas(),
                    x="prime_leave_architect_pct",
                    y="player_name",
                    orientation="h",
                    color="prime_leave_architect_pct",
                    color_continuous_scale="Blues",
                    text="prime_leave_architect_pct",
                    title="Transition-Architekt: Direkt auf 1-Dart-Doppel aus 171–240 (%)",
                    labels={"prime_leave_architect_pct": "1-Dart-Leave-Quote (%)", "player_name": ""},
                    hover_data=["setup_zone_visits", "world_rank"],
                )
                fig_arch.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_arch, height=450), width="stretch")

    # =========================================================================
    # TAB 5: REAKTION AUF STARKE & SCHWACHE GEGNER-AUFNAHMEN + TILT-INDEX
    # =========================================================================
    with tab5:
        section_header(
            "Stufe 2 • Psychologie & Momentum",
            "Reaktion auf starke & schwache Gegner-Aufnahmen",
            "Wie stark steigt oder faellt der eigene Scoring-Average direkt nach einer Top- oder Flop-Aufnahme des Gegners?",
            """
            **Zwei komplementaere Momentum-Metriken (nur Scoring-Phase, Rest > 170):**
            1. **Nach starker Gegner-Aufnahme (`>= 140`, `>= 170` oder `180`):**
               Vergleicht den eigenen Scoring-Average unmittelbar nach einer gegnerischen Big-Score-Aufnahme mit dem Normal-Scoring.
               *Positives Delta = Spieler laesst sich pushen und kontert stark. Negatives Delta = Spieler wird nervoes.*
            2. **Schwache Gegner-Aufnahme bestrafen (`< 45` oder `< 60`):**
               Misst, ob ein Spieler sofort Kapital schlaegt, wenn der Gegner gerade eine schwache Aufnahme geworfen hat.
            """,
        )

        c_sel1, c_sel2 = st.columns(2)
        with c_sel1:
            strong_thresh = st.radio(
                "Starke Gegner-Aufnahme definieren als:",
                options=[140, 170, 180],
                format_func=lambda x: f"Gegner = {x}" if x == 180 else f"Gegner >= {x}",
                horizontal=True,
            )
        with c_sel2:
            weak_thresh = st.radio(
                "Schwache Gegner-Aufnahme definieren als:",
                options=[45, 60],
                format_func=lambda x: f"Gegner < {x} Punkte",
                horizontal=True,
            )

        df_strong = filter_displayed_players(
            response_to_strong_opponent_visit(
                con,
                min_opp_points=strong_thresh,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_events=5 if strong_thresh == 180 else 10,
                min_matches=min_matches,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )
        df_weak = filter_displayed_players(
            punish_weak_opponent_visit(
                con,
                max_opp_points=weak_thresh,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_events=10,
                min_matches=min_matches,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )

        col_s, col_w = st.columns(2, gap="large")
        with col_s:
            if len(df_strong) == 0:
                st.info(f"Zu wenige Events fuer Gegner >= {strong_thresh} bei aktuellen Filtern.")
            else:
                fig_st = px.bar(
                    df_strong.head(20).to_pandas(),
                    x="response_delta_pts",
                    y="player_name",
                    orientation="h",
                    color="response_delta_pts",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#60A5FA"]],
                    color_continuous_midpoint=0.0,
                    text="response_delta_pts",
                    title=f"Eigene Antwort nach Gegner >= {strong_thresh} (Avg-Delta)",
                    labels={"response_delta_pts": "Scoring-Delta (Punkte)", "player_name": ""},
                    hover_data=["avg_after_strong_opp", "avg_after_normal_opp", "strong_opp_events"],
                )
                fig_st.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_st.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_st, height=480), width="stretch")

        with col_w:
            if len(df_weak) == 0:
                st.info(f"Zu wenige Events fuer Gegner < {weak_thresh} bei aktuellen Filtern.")
            else:
                fig_wk = px.bar(
                    df_weak.head(20).to_pandas(),
                    x="punish_weak_delta_pts",
                    y="player_name",
                    orientation="h",
                    color="punish_weak_delta_pts",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#34D399"]],
                    color_continuous_midpoint=0.0,
                    text="punish_weak_delta_pts",
                    title=f"Bestrafung nach Gegner < {weak_thresh} (Avg-Delta)",
                    labels={"punish_weak_delta_pts": "Scoring-Delta (Punkte)", "player_name": ""},
                    hover_data=["avg_after_weak_opp", "avg_after_normal_opp", "weak_opp_events"],
                )
                fig_wk.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_wk.update_layout(yaxis={"categoryorder": "total ascending"})
                st.plotly_chart(style_fig(fig_wk, height=480), width="stretch")

        st.divider()

        section_header(
            "Stufe 2 • Klinisches Bestrafen",
            "Functional Doppelquote nach Gegnerfehler",
            "Misst, wie oft ein Spieler seine Doppel-Aufnahme zumacht, direkt nachdem der Gegner ein Doppel verworfen oder schwach (< 45 / < 60) gescort hat.",
            """
            **Was zaehlt als Gegnerfehler?**
            Die unmittelbar vorherige Aufnahme des Gegners war entweder:
            1. **Vergebener Doppel-Dart** (`opp_missed_double_prev_visit = True`), **oder**
            2. **Schwache Aufnahme** unter dem gewaehlten Schwellenwert (`< 45` oder `< 60`).

            **Formel:** `Checkouts / Doppel-Aufnahmen direkt nach Gegnerfehler` (Functional Doppelquote)
            im Vergleich zu normalen Doppel-Aufnahmen (`error_vs_normal_dbl_pp`).
            """,
        )
        df_err_dbl = filter_displayed_players(
            functional_double_after_opponent_error(
                con,
                max_opp_points=weak_thresh,
                tournament_scope=tournament_scope,
                max_opp_rank=max_opp_rank,
                min_error_double_visits=max(3, min_matches),
                min_matches=min_matches,
            ),
            allowed_s2_players,
            max_display_rank,
            selected_players,
        )
        if len(df_err_dbl) == 0:
            st.info("Zu wenige Doppel-Aufnahmen nach Gegnerfehlern bei diesen Filtern.")
        else:
            df_err_long = (
                df_err_dbl.head(20)
                .select(["player_name", "func_dbl_after_opp_error_pct", "func_dbl_normal_pct"])
                .unpivot(
                    index="player_name",
                    on=["func_dbl_after_opp_error_pct", "func_dbl_normal_pct"],
                    variable_name="Situation",
                    value_name="Functional Double (%)",
                )
                .with_columns(
                    pl.when(pl.col("Situation") == "func_dbl_after_opp_error_pct")
                    .then(pl.lit(f"Nach Gegnerfehler (Doppel-Miss oder <{weak_thresh})"))
                    .otherwise(pl.lit("Ohne vorherigen Gegnerfehler"))
                    .alias("Situation")
                )
            )
            fig_err_dbl = px.bar(
                df_err_long.to_pandas(),
                x="player_name",
                y="Functional Double (%)",
                color="Situation",
                barmode="group",
                color_discrete_sequence=["#34D399", "#334155"],
                title="Functional Doppelquote nach Gegnerfehler vs. Normal (Top 20)",
            )
            fig_err_dbl.update_layout(xaxis_tickangle=-35)
            st.plotly_chart(style_fig(fig_err_dbl, height=400), width="stretch")

        st.divider()

        section_header(
            "Stufe 2 • Eigene Fehler-Verarbeitung",
            "Bounce-Back / Tilt-Index (nach eigener Aufnahme < 45)",
            "Misst, wie gut ein Spieler in seiner naechsten eigenen Aufnahme einen eigenen Ausreisser (< 45) ausbuegelt.",
            """
            **Formel:** `Eigener Scoring-Avg nach eigener <45er Aufnahme` minus `Eigener Scoring-Avg nach >=45er Aufnahme`.
            Positiv = starker Konter; Negativ = Anfaelligkeit fuer Folgefehler (Tilt).
            """,
        )
        if len(df_tilt) > 0:
            fig_tilt = px.bar(
                df_tilt.head(20).to_pandas(),
                x="bounce_back_delta_pts",
                y="player_name",
                orientation="h",
                color="bounce_back_delta_pts",
                color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                color_continuous_midpoint=0.0,
                text="bounce_back_delta_pts",
                title="Bounce-Back Delta nach eigener schwacher Aufnahme (< 45)",
                labels={"bounce_back_delta_pts": "Scoring-Delta (Punkte)", "player_name": ""},
                hover_data=["avg_after_low_visit", "avg_after_normal_visit", "low_visit_events"],
            )
            fig_tilt.add_vline(x=0, line_dash="dash", line_color="#64748B")
            fig_tilt.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_tilt, height=420), width="stretch")

    # =========================================================================
    # TAB 6: ECHTE PDC OPEN DATA (NACH JAHR, MAJORS & WELTRANGLISTE FILTERBAR)
    # =========================================================================
    with tab6:
        section_header(
            f"100 % Echte PDC-Daten • {selected_season_opt} • {selected_tour_label}",
            "Power-Scoring, Leg-Kontrolle & Clutch-Doppel",
            "Direkt aus den echten PDC-Saison-, Major-Split- und Order-of-Merit-Daten.",
            """
            **Datenbasis:** 100 % echte PDC-Turnierdaten (`darts-analytics-open-data`), verknuepft mit der
            echten **PDC Order of Merit Weltrangliste** und echten **Major-/TV-/Floor-Splits**.

            - **Hold % vs. Break %:** Rechts oben stehen die dominantesten Spieler (`Hold + Break > 120` = Weltspitze).
            - **Blasengroesse:** Anteil gewonnener Legs in `<= 15 Darts`.
            - **Farbe:** Anteil der Aufnahmen mit `140+` Punkten (`140–179` & `180`).
            """,
        )

        if len(df_pdc_power) == 0:
            st.info("Keine echten PDC-Daten fuer diese Filterkombination (z. B. Min. Spiele bei Majors etwas senken).")
        else:
            c_opt1, c_opt2 = st.columns([1.2, 2.5])
            with c_opt1:
                show_names_hb = st.checkbox("Spielernamen an den Kreisen anzeigen", value=True, key="hb_names")
            with c_opt2:
                max_bubbles = st.slider("Anzahl Spieler im Hold/Break-Chart", 10, 40, 25)

            top_power = df_pdc_power.head(max_bubbles)
            fig_hb = px.scatter(
                top_power.to_pandas(),
                x="hold_pct",
                y="break_pct",
                size="legs_15_pct",
                color="rate_140_plus_pct",
                color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#38BDF8"], [1, "#34D399"]],
                text="name" if show_names_hb else None,
                hover_name="name",
                title=f"Hold- vs. Break-Dominanz ({selected_season_opt} • {selected_tour_label})",
                labels={
                    "hold_pct": "Hold-Quote (%)",
                    "break_pct": "Break-Quote (%)",
                    "rate_140_plus_pct": "140+ Rate (%)",
                    "legs_15_pct": "15-Darter (%)",
                },
                hover_data=["world_rank", "season", "est_winning_avg", "rate_180_pct", "dbl_pct", "matches"],
            )
            if show_names_hb:
                fig_hb.update_traces(
                    textposition="top center",
                    textfont={"size": 10.5, "color": "#E2E8F0"},
                )
            st.plotly_chart(style_fig(fig_hb, height=520), width="stretch")

            # Clutch-Doppel (Deciding Legs)
            df_clutch_real = (
                df_pdc_power.filter(
                    pl.col("clutch_delta_pp").is_not_null() & (pl.col("clutch_attempts") >= 8)
                )
                .sort("clutch_delta_pp", descending=True)
                .head(20)
            )
            if len(df_clutch_real) > 0:
                fig_cl = px.bar(
                    df_clutch_real.to_pandas(),
                    x="name",
                    y="clutch_delta_pp",
                    color="clutch_delta_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    title=f"Echte PDC Deciding-Leg Clutch-Doppelquote minus Normal-Doppelquote ({selected_season_opt} • {selected_tour_label})",
                    labels={"name": "", "clutch_delta_pp": "Clutch-Delta (pp)"},
                    hover_data=["world_rank", "dbl_pct", "clutch_pct", "clutch_attempts", "est_winning_avg"],
                )
                fig_cl.update_layout(xaxis_tickangle=-35)
                st.plotly_chart(style_fig(fig_cl, height=400), width="stretch")

        st.divider()

        section_header(
            "Echte PDC Detail-Profile",
            "Lieblingsdoppel-Profil & Empirische Checkout-Kurve (2–170)",
            "Trefferquoten pro Doppelfeld fuer einzelne Spieler und reale PDC-Erfolgswahrscheinlichkeit jedes Restscores.",
            """
            - **Links:** Zeigt fuer einen ausgewaehlten Spieler die echten Trefferquoten auf `D20`, `D16`, `D8`, `DB` usw.
            - **Rechts:** Zeigt die empirische Checkout-Quote ueber Hunderttausende echte PDC-Aufnahmen von Rest `2` bis `170`
              inkl. rot markierter Bogey-Zahlen (`169, 168, 166, 165, 163, 162, 159`).
            """,
        )
        c_left, c_right = st.columns(2, gap="large")
        with c_left:
            dbl_season = selected_season or 2026
            avail_dbl_players = query_pl(
                con,
                """
                SELECT DISTINCT name
                FROM open_player_doubles
                WHERE season = ?
                GROUP BY name
                HAVING SUM(attempts) >= 80
                ORDER BY name
                """,
                [dbl_season],
            )["name"].to_list()
            if avail_dbl_players:
                default_idx = (
                    avail_dbl_players.index("Luke Littler")
                    if "Luke Littler" in avail_dbl_players
                    else 0
                )
                chosen_p = st.selectbox(
                    f"Spieler fuer Doppel-Profil ({dbl_season}):",
                    options=avail_dbl_players,
                    index=default_idx,
                )
                df_dbl_prof = favorite_doubles_profile(con, chosen_p, season=dbl_season).head(10)
                fig_dbl = px.bar(
                    df_dbl_prof.to_pandas(),
                    x="target",
                    y="hit_pct",
                    color="attempts",
                    text="hit_pct",
                    color_continuous_scale=[[0, "#1E3A8A"], [1, "#60A5FA"]],
                    title=f"Top 10 Doppelfelder: {chosen_p} ({dbl_season})",
                    labels={"target": "Doppelfeld", "hit_pct": "Trefferquote (%)", "attempts": "Versuche"},
                )
                st.plotly_chart(style_fig(fig_dbl, height=370), width="stretch")

        with c_right:
            df_co = query_pl(
                con,
                """
                SELECT
                    CAST(score_left AS INTEGER) AS score_left,
                    CAST(checkout_pct AS DOUBLE) AS checkout_pct,
                    CASE WHEN bogey THEN 'Bogey-Zahl' ELSE 'Finishbar' END AS status
                FROM open_checkout_by_score
                ORDER BY score_left
                """,
            )
            fig_co = px.scatter(
                df_co.to_pandas(),
                x="score_left",
                y="checkout_pct",
                color="status",
                color_discrete_map={"Finishbar": "#60A5FA", "Bogey-Zahl": "#F43F5E"},
                title="Empirische PDC Checkout-Wahrscheinlichkeit (Rest 2–170)",
                labels={"score_left": "Restscore", "checkout_pct": "Checkout-Quote (%)"},
            )
            st.plotly_chart(style_fig(fig_co, height=420), width="stretch")


if __name__ == "__main__":
    main()
