"""Ebene 2: Gesamtstats ueber alle Spieler (Doppelfelder, Checkouts >100/>160, Tour-Trends & Leg-Laengen)."""

from __future__ import annotations

import plotly.express as px
import polars as pl
import streamlit as st

from darts_stats.db import query_pl
from darts_stats.metrics.global_stats import (
    SERIES_LABELS,
    filtered_visit_checkout_leaderboard,
    global_checkout_leaderboard,
    global_doubles_leaderboard,
    global_leg_length_distribution,
    global_season_trends,
    global_tour_summary_kpis,
    global_tournament_series_comparison,
)
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_hero_kpi, render_subview_header, style_fig


def _render_doubles_subview(ctx: DashboardContext) -> None:
    """Sub-View 1: Tourweite Doppelfelder-Statistiken (beste Quoten & Spielanteile)."""
    c_hdr, c_flt = st.columns([4.8, 1.3], vertical_alignment="center")
    with c_flt, st.popover("Doppel-Filter", width="stretch"):
        dbl_season_opt = st.selectbox(
            "Jahr (Echte PDC-Daten):",
            options=["Alle Jahre (Gesamt)", 2026, 2025, 2024, 2023],
            index=0 if ctx.selected_season is None else ([2026, 2025, 2024, 2023].index(ctx.selected_season) + 1 if ctx.selected_season in [2026, 2025, 2024, 2023] else 0),
            key="gs_dbl_season",
        )
        rank_opts = {
            "Alle Tour-Spieler": None,
            "Nur Top 16 Weltrangliste": 16,
            "Nur Top 32 Weltrangliste": 32,
            "Nur Top 64 Weltrangliste": 64,
        }
        dbl_rank_lbl = st.selectbox("Spieler-Kreis:", options=list(rank_opts.keys()), index=0, key="gs_dbl_rank")
        min_att = st.select_slider("Mindest-Versuche pro Doppel:", options=[50, 200, 500, 1000, 3000], value=500, key="gs_dbl_min")

    dbl_season: int | None = None if dbl_season_opt == "Alle Jahre (Gesamt)" else int(dbl_season_opt)
    dbl_max_rank = rank_opts[dbl_rank_lbl]

    with c_hdr:
        render_subview_header(
            f"100 % Echte PDC-Daten • {dbl_season_opt} • {dbl_rank_lbl}",
            "Doppelfelder gesamt: Welche Doppel haben die beste Trefferquote?",
            "Vergleicht die echten PDC-Trefferquoten und Versuchsanteile aller Doppelfelder (D20, D16, D8, D10, D4, DB ...).",
            """
            **Berechnung (100 % echte PDC-Daten aus `open_player_doubles`):**
            - **Trefferquote (%):** `sum(Treffer) / sum(Versuche) * 100` ueber alle Spieler im gewaehlten Jahr & Ranglisten-Kreis.
            - **Anteil aller Doppel-Darts (%):** `Versuche auf dieses Doppelfeld / Summe aller Doppel-Versuche * 100`.
            - **Hinweis zu 'Alle Jahre':** Nutzt exakt die offizielle PDC-Gesamtzeile (`season = 0`), damit keine Saison doppelt gezaehlt wird.
            """,
        )

    df_dbl = global_doubles_leaderboard(
        ctx.con,
        season=dbl_season,
        max_world_rank=dbl_max_rank,
        min_attempts=min_att,
    )
    if len(df_dbl) == 0:
        st.info("Keine Doppelfeld-Daten fuer diese Filterkombination (Mindest-Versuche senken).")
        return

    # 4 Hero-KPIs fuer Doppelfelder gesamt
    best_r = df_dbl.row(0, named=True)
    most_r = df_dbl.sort("total_attempts", descending=True).row(0, named=True)
    tot_hits = int(df_dbl["total_hits"].sum())
    tot_att = int(df_dbl["total_attempts"].sum())
    overall_pct = round(100.0 * tot_hits / max(1, tot_att), 2)
    db_rows = df_dbl.filter(pl.col("target") == "DB")
    db_txt = f"{db_rows.row(0, named=True)['hit_pct']:.2f} %" if len(db_rows) > 0 else "—"
    db_sub = f"{int(db_rows.row(0, named=True)['total_attempts']):,} Versuche".replace(",", ".") if len(db_rows) > 0 else "Unter Min.-Versuchen"

    k1, k2, k3, k4 = st.columns(4, gap="small")
    with k1:
        render_hero_kpi(
            "Bestes Doppelfeld (Quote)",
            f"{best_r['target']} — {best_r['hit_pct']:.2f} %",
            f"{int(best_r['total_hits']):,} / {int(best_r['total_attempts']):,} Versuche".replace(",", "."),
            accent="#10B981",
        )
    with k2:
        render_hero_kpi(
            "Meistgespieltes Doppel",
            f"{most_r['target']} ({most_r['share_of_attempts_pct']:.1f} %)",
            f"Quote: {most_r['hit_pct']:.2f} % • {int(most_r['total_attempts']):,} Darts".replace(",", "."),
            accent="#38BDF8",
        )
    with k3:
        render_hero_kpi(
            "Gesamt-Doppelquote",
            f"{overall_pct:.2f} %",
            f"{tot_hits:,} Treffer aus {tot_att:,} Versuchen".replace(",", "."),
            accent="#60A5FA",
        )
    with k4:
        render_hero_kpi("Bullseye (DB) Quote", db_txt, db_sub, accent="#F59E0B")

    c_l, c_r = st.columns([1.15, 1.05], gap="medium")
    with c_l:
        fig_dbar = px.bar(
            df_dbl.head(16).to_pandas(),
            x="hit_pct",
            y="target",
            orientation="h",
            color="hit_pct",
            color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#10B981"]],
            text="hit_pct",
            title="Top 16 Doppelfelder nach Trefferquote (%)",
            labels={"hit_pct": "Trefferquote (%)", "target": ""},
            hover_data=["total_attempts", "total_hits", "share_of_attempts_pct", "players_count"],
        )
        fig_dbar.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig_dbar, height=ctx.chart_h), width="stretch")

    with c_r:
        right_mode = st.pills(
            "Rechte Ansicht",
            options=["Volumen vs. Quote (Scatter)", "Komplette Tabelle"],
            default="Volumen vs. Quote (Scatter)",
            required=True,
            label_visibility="collapsed",
            key="gs_dbl_right_pill",
        )
        if right_mode.startswith("Volumen"):
            fig_dsc = px.scatter(
                df_dbl.to_pandas(),
                x="share_of_attempts_pct",
                y="hit_pct",
                size="total_attempts",
                color="hit_pct",
                color_continuous_scale=[[0, "#F43F5E"], [0.5, "#38BDF8"], [1, "#10B981"]],
                text="target",
                hover_name="target",
                title="Spielanteil (%) vs. Trefferquote (%)",
                labels={"share_of_attempts_pct": "Anteil aller Doppel-Darts (%)", "hit_pct": "Trefferquote (%)"},
                hover_data=["total_attempts", "total_hits", "players_count"],
            )
            fig_dsc.update_traces(textposition="top center", textfont={"size": 10.5, "color": "#E2E8F0"})
            fig_dsc.add_hline(y=overall_pct, line_dash="dash", line_color="#64748B")
            fig_dsc.update_layout(coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig_dsc, height=ctx.chart_h - 38), width="stretch")
        else:
            st.dataframe(
                df_dbl.with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("target").alias("Doppel"),
                        pl.col("hit_pct").alias("Quote (%)"),
                        pl.col("share_of_attempts_pct").alias("Anteil (%)"),
                        pl.col("total_hits").alias("Treffer"),
                        pl.col("total_attempts").alias("Versuche"),
                        pl.col("players_count").alias("Spieler"),
                    ]
                )
                .to_pandas(),
                width="stretch",
                hide_index=True,
                height=ctx.chart_h - 38,
            )


def _render_checkouts_subview(ctx: DashboardContext) -> None:
    """Sub-View 2: Beste Checkout-Quoten nach Restscore (filterbar nach >100, >160, Turnier, Jahr)."""
    presets: dict[str, tuple[int, int]] = {
        "Alle (2–170)": (2, 170),
        "1-Dart (<=50)": (2, 50),
        "2-Dart (41–100)": (41, 100),
        "> 100 (High)": (101, 170),
        "> 130": (131, 170),
        "> 150": (151, 170),
        "> 160 (Big Fish)": (161, 170),
    }

    c_pre, c_flt = st.columns([4.8, 1.3], vertical_alignment="center")
    with c_pre:
        chosen_preset = st.pills(
            "Checkout-Bereich",
            options=list(presets.keys()),
            default="> 100 (High)",
            required=True,
            label_visibility="collapsed",
            key="gs_co_preset",
        )
    p_min, p_max = presets[chosen_preset]

    avail_tours = ["Alle"] + query_pl(ctx.con, "SELECT DISTINCT tournament FROM matches ORDER BY tournament")["tournament"].to_list()
    avail_years: list[str | int] = ["Alle Jahre"] + [
        int(y)
        for y in query_pl(
            ctx.con,
            "SELECT DISTINCT CAST(EXTRACT(YEAR FROM match_date) AS INTEGER) AS yr FROM matches ORDER BY yr DESC",
        )["yr"].to_list()
    ]

    with c_flt, st.popover("Turnier / Bereich", width="stretch"):
        co_source = st.radio(
            "Datenbasis:",
            options=["100 % Echte PDC Gesamt (alle Spiele)", "Nach Turnier & Jahr (Visit-Logs)"],
            index=0,
            key="gs_co_src",
        )
        use_custom_range = st.checkbox("Eigenen Restscore-Bereich nutzen", value=False, key="gs_co_custom_on")
        custom_range = st.slider("Restscore-Spanne:", 2, 170, (p_min, p_max), key="gs_co_custom_rng")
        co_tour = st.selectbox("Turnier (bei Visit-Logs):", options=avail_tours, index=0, key="gs_co_tour")
        co_yr_opt = st.selectbox("Jahr (bei Visit-Logs):", options=avail_years, index=0, key="gs_co_yr")
        co_min_vis = st.number_input("Min. Aufnahmen pro Restscore:", min_value=1, max_value=1000, value=100 if co_source.startswith("100") else 5, key="gs_co_minv")

    lo, hi = custom_range if use_custom_range else (p_min, p_max)
    is_pdc_global = co_source.startswith("100")

    if is_pdc_global:
        df_co = global_checkout_leaderboard(
            ctx.con,
            min_score=lo,
            max_score=hi,
            only_finishable=True,
            min_visits=int(co_min_vis),
        )
        subtitle = f"Echte PDC-Erfolgsquoten aller finishbaren Restscores zwischen {lo} und {hi} (ohne Bogeys) inkl. Standard-Route."
        kicker = f"100 % Echte PDC-Daten • Restscore {lo}–{hi} • {len(df_co)} Finish-Zahlen"
    else:
        co_yr: int | None = None if co_yr_opt == "Alle Jahre" else int(co_yr_opt)
        df_co = filtered_visit_checkout_leaderboard(
            ctx.con,
            min_score=lo,
            max_score=hi,
            tournament_scope=ctx.tournament_scope,
            tournament_name=co_tour,
            year=co_yr,
            max_opp_rank=ctx.max_opp_rank,
            min_visits=int(co_min_vis),
        )
        subtitle = f"Visit-Log-Checkouts fuer {co_tour} ({co_yr_opt} | {ctx.selected_tour_label}) im Bereich {lo}–{hi}."
        kicker = f"Turnier-/Jahr-Filter • {co_tour} • Restscore {lo}–{hi} • {len(df_co)} Finish-Zahlen"

    render_subview_header(
        kicker,
        f"Beste Checkouts im Bereich {lo}–{hi} (sortiert nach Checkout-Quote)",
        subtitle,
        """
        **Berechnung der Checkout-Quoten:**
        - **Checkout-Quote (%):** `Anzahl erfolgreicher Checkouts / Anzahl Aufnahmen auf diesem Restscore * 100`.
        - **Bust (%):** `Anzahl ueberworfener Aufnahmen (Busts) / Anzahl Aufnahmen auf diesem Restscore * 100`.
        - **100 % Echte PDC Gesamt (`open_checkout_by_score`):** Empirische Quoten ueber Hunderttausende echte PDC-Aufnahmen (ohne die 7 Bogey-Zahlen `169, 168, 166, 165, 163, 162, 159`) inkl. Standard-Finishweg (`Standard-Route`).
        - **Nach Turnier & Jahr (Visit-Logs):** Berechnet dieselben Quoten live gefiltert auf Turnier, Jahr, Major/TV/Floor und Gegner-Qualitaet.
        """,
    )

    if len(df_co) == 0:
        st.info("Keine Checkouts fuer diesen Bereich / Filter gefunden (Min. Aufnahmen im Popover senken).")
        return

    df_plot = df_co.with_columns(pl.col("score_left").cast(pl.Utf8).alias("score_label"))

    c_l, c_r = st.columns([1.12, 1.08], gap="medium")
    with c_l:
        top_n = min(18, len(df_plot))
        fig_co = px.bar(
            df_plot.head(top_n).to_pandas(),
            x="checkout_pct",
            y="score_label",
            orientation="h",
            color="checkout_pct",
            color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#38BDF8"]],
            text="checkout_pct",
            title=f"Top {top_n} Checkouts ({lo}–{hi}) nach Erfolgsquote (%)",
            labels={"checkout_pct": "Checkout-Quote (%)", "score_label": "Rest"},
            hover_data=["visits", "checked_out", "bust_pct", "standard_route"],
        )
        fig_co.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
        st.plotly_chart(style_fig(fig_co, height=ctx.chart_h_tall), width="stretch")

    with c_r:
        r_pick = st.pills(
            "Rechte Checkout-Ansicht",
            options=["Tabelle + Standard-Route", "Bust-Risiko & Verlauf"],
            default="Tabelle + Standard-Route",
            required=True,
            label_visibility="collapsed",
            key="gs_co_right_pill",
        )
        if r_pick.startswith("Tabelle"):
            cols = [
                "#",
                pl.col("score_left").alias("Rest"),
                pl.col("checkout_pct").alias("Quote (%)"),
                pl.col("checked_out").alias("Checkouts"),
                pl.col("visits").alias("Versuche"),
                pl.col("bust_pct").alias("Bust (%)"),
                pl.col("standard_route").alias("Standard-Route"),
            ]
            st.dataframe(
                df_co.with_row_index("#", offset=1).select(cols).to_pandas(),
                width="stretch",
                hide_index=True,
                height=ctx.chart_h_tall - 38,
            )
        else:
            fig_sc = px.scatter(
                df_co.to_pandas(),
                x="score_left",
                y="checkout_pct",
                size="visits",
                color="bust_pct",
                color_continuous_scale=[[0, "#38BDF8"], [0.5, "#F59E0B"], [1, "#F43F5E"]],
                hover_name="score_left",
                title=f"Checkout-Quote (%) & Bust-Risiko ueber Rest {lo}–{hi}",
                labels={"score_left": "Restscore", "checkout_pct": "Checkout-Quote (%)", "bust_pct": "Bust %"},
                hover_data=["visits", "checked_out", "standard_route"],
            )
            st.plotly_chart(style_fig(fig_sc, height=ctx.chart_h_tall - 38), width="stretch")


def _render_tour_trends_subview(ctx: DashboardContext) -> None:
    """Sub-View 3: Tour-Gesamt-KPIs, Turnierserien-Vergleich, Saison-Entwicklung & Leg-Laengen."""
    c_hdr, c_flt = st.columns([4.8, 1.3], vertical_alignment="center")
    series_keys = list(SERIES_LABELS.keys())
    with c_flt, st.popover("Turnier / Jahr", width="stretch"):
        chosen_series = st.selectbox(
            "Turnier-Serie / Scope:",
            options=series_keys,
            index=0,
            format_func=lambda k: SERIES_LABELS[k],
            key="gs_tour_series",
        )
        tour_year_opt = st.selectbox(
            "Jahr:",
            options=["Alle Jahre (Gesamt)", 2026, 2025, 2024, 2023],
            index=0,
            key="gs_tour_yr",
        )

    tour_year: int | None = None if tour_year_opt == "Alle Jahre (Gesamt)" else int(tour_year_opt)
    kpis = global_tour_summary_kpis(ctx.con, series_key=chosen_series, season=tour_year)

    with c_hdr:
        render_subview_header(
            f"100 % Echte PDC Tour-Statistiken • {SERIES_LABELS[chosen_series]} • {tour_year_opt}",
            "Tour-Gesamtstats: Scoring, Anwurf-Vorteil, Turnier-Vergleich & Leg-Laengen",
            "Makro-Kennzahlen ueber alle PDC-Spieler hinweg — filterbar nach Turnierserie (WM, Premier League, Matchplay, ET, Floor) und Jahr.",
            """
            **Berechnung der Tour-Gesamtstats (100 % echte PDC-Daten):**
            - **Tour Winning-Avg:** `501 * 3 / gewichteter Durchschnitt(Darts pro gewonnenem Leg)`.
            - **Tour-Doppelquote & Decider-Clutch:** `sum(Treffer) / sum(Versuche) * 100` (gesamt bzw. nur in Deciding Legs).
            - **180er- & 140+-Rate:** `sum(180) / sum(Aufnahmen)` bzw. `(sum(140-179) + sum(180)) / sum(Aufnahmen)`.
            - **Anwurf-Vorteil (`Hold %`):** `sum(Holds) / sum(Legs bei eigenem Anwurf) * 100` (Gegenstueck: `Break % = sum(Breaks) / sum(Legs gegen Anwurf)`).
            - **12-/15-Darter-Anteil:** Anteil aller gewonnenen Legs, die in `<= 12` bzw. `<= 15` Darts beendet wurden.
            - **Leg-Laengen (`TV vs. Floor`):** Exakte prozentuale Verteilung gewonnener Legs von `9` bis `24+` Darts aus `open_leg_lengths`.
            """,
        )

    if not kpis:
        st.info("Keine Tour-Daten fuer diese Auswahl verfuegbar.")
        return

    # 5 Tour-Hero-KPIs
    k1, k2, k3, k4, k5 = st.columns(5, gap="small")
    with k1:
        render_hero_kpi(
            "Tour Winning-Avg",
            f"{kpis['est_win_avg']:.2f}",
            f"{int(kpis['matches_est']):,} Matches • {int(kpis['visits_total']):,} Aufn.".replace(",", "."),
            accent="#38BDF8",
        )
    with k2:
        render_hero_kpi(
            "Tour-Doppelquote",
            f"{kpis['dbl_pct']:.2f} %",
            f"Decider-Clutch: {kpis['clutch_dbl_pct']:.2f} %",
            accent="#10B981",
        )
    with k3:
        render_hero_kpi(
            "180er & 140+ Rate",
            f"{kpis['rate_180_pct']:.2f} % (180)",
            f"140+ Anteil: {kpis['rate_140_plus_pct']:.2f} % aller Aufn.",
            accent="#60A5FA",
        )
    with k4:
        render_hero_kpi(
            "Anwurf-Vorteil (Hold)",
            f"{kpis['hold_pct']:.2f} %",
            f"Break-Quote: {kpis['break_pct']:.2f} %",
            accent="#818CF8",
        )
    with k5:
        render_hero_kpi(
            "12- & 15-Darter",
            f"{kpis['legs_15_pct']:.1f} % <=15",
            f"<= 12 Darts: {kpis['legs_12_pct']:.1f} % der gew. Legs",
            accent="#F59E0B",
        )

    c_l, c_r = st.columns([1.1, 1.05], gap="medium")
    with c_l:
        l_pick = st.pills(
            "Linke Tour-Ansicht",
            options=["Turnier-Serien Vergleich", "Saison-Trend (2023–2026)"],
            default="Turnier-Serien Vergleich",
            required=True,
            label_visibility="collapsed",
            key="gs_tour_l_pill",
        )
        if l_pick.startswith("Turnier"):
            m_map = {
                "Winning-Avg": "est_win_avg",
                "Doppel %": "dbl_pct",
                "180er %": "rate_180_pct",
                "Hold %": "hold_pct",
                "12-Darter %": "legs_12_pct",
            }
            m_lbl = st.radio("Kennzahl:", list(m_map.keys()), horizontal=True, key="gs_ser_m")
            m_col = m_map[m_lbl]
            df_ser = global_tournament_series_comparison(ctx.con, season=tour_year).sort(m_col, descending=True)
            fig_ser = px.bar(
                df_ser.to_pandas(),
                x=m_col,
                y="series_label",
                orientation="h",
                color=m_col,
                color_continuous_scale=[[0, "#1E3A8A"], [0.5, "#3B82F6"], [1, "#38BDF8"]],
                text=m_col,
                title=f"Turnier-Serien im Vergleich ({m_lbl})",
                labels={m_col: m_lbl, "series_label": ""},
                hover_data=["matches_est", "est_win_avg", "dbl_pct", "rate_180_pct", "hold_pct"],
            )
            fig_ser.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig_ser, height=ctx.chart_h - 46), width="stretch")
        else:
            df_tr = global_season_trends(ctx.con)
            df_tr_long = (
                df_tr.select(["season", "dbl_pct", "rate_140_plus_pct", "legs_12_pct"])
                .unpivot(index="season", on=["dbl_pct", "rate_140_plus_pct", "legs_12_pct"], variable_name="Metrik", value_name="Wert (%)")
                .with_columns(
                    pl.col("Metrik").replace_strict(
                        {"dbl_pct": "Doppelquote (%)", "rate_140_plus_pct": "140+ Rate (%)", "legs_12_pct": "<=12-Darter (%)"}
                    )
                )
            )
            fig_tr = px.line(
                df_tr_long.to_pandas(),
                x="season",
                y="Wert (%)",
                color="Metrik",
                markers=True,
                color_discrete_sequence=["#38BDF8", "#10B981", "#F59E0B"],
                title="PDC Tour-Entwicklung 2023–2026 (%)",
                labels={"season": "Saison"},
            )
            fig_tr.update_xaxes(dtick=1)
            st.plotly_chart(style_fig(fig_tr, height=ctx.chart_h - 14), width="stretch")

    with c_r:
        r_pick = st.pills(
            "Rechte Tour-Ansicht",
            options=["Leg-Laengen (TV vs. Floor)", "Scoring-Verteilung (Aufnahmen)"],
            default="Leg-Laengen (TV vs. Floor)",
            required=True,
            label_visibility="collapsed",
            key="gs_tour_r_pill",
        )
        if r_pick.startswith("Leg"):
            ll_season = tour_year if tour_year in {2024, 2025, 2026} else None
            df_ll = global_leg_length_distribution(ctx.con, season=ll_season, stage="all")
            if len(df_ll) > 0:
                fig_ll = px.bar(
                    df_ll.to_pandas(),
                    x="darts_label",
                    y="share_pct",
                    color="stage_label",
                    barmode="group",
                    color_discrete_map={"TV-Buehne": "#38BDF8", "ProTour Floor": "#334155"},
                    title=f"Verteilung gewonnener Legs nach Darts ({ll_season or '2024–2026'})",
                    labels={"darts_label": "Darts pro gewonnenem Leg", "share_pct": "Anteil (%)", "stage_label": "Buehne"},
                    hover_data=["legs"],
                )
                st.plotly_chart(style_fig(fig_ll, height=ctx.chart_h - 14), width="stretch")
            else:
                st.info("Keine Leg-Laengen-Daten fuer dieses Jahr.")
        else:
            buckets = [
                ("0–59", float(kpis["rate_0_59_pct"]), "#64748B"),
                ("60–99", float(kpis["rate_60_99_pct"]), "#475569"),
                ("100–139", float(kpis["rate_100_139_pct"]), "#3B82F6"),
                ("140–179", round(float(kpis["rate_140_plus_pct"]) - float(kpis["rate_180_pct"]), 2), "#38BDF8"),
                ("180", float(kpis["rate_180_pct"]), "#10B981"),
            ]
            df_bk = pl.DataFrame({"Zone": [b[0] for b in buckets], "Anteil (%)": [b[1] for b in buckets]})
            fig_bk = px.bar(
                df_bk.to_pandas(),
                x="Zone",
                y="Anteil (%)",
                color="Zone",
                color_discrete_map={b[0]: b[2] for b in buckets},
                text="Anteil (%)",
                title=f"Scoring-Verteilung aller Aufnahmen ({SERIES_LABELS[chosen_series]})",
            )
            fig_bk.update_layout(showlegend=False)
            st.plotly_chart(style_fig(fig_bk, height=ctx.chart_h - 14), width="stretch")


def render_global_stats(ctx: DashboardContext) -> None:
    """Haupteinstieg fuer den Workspace 'Gesamtstats' (3 Zero-Scroll Sub-Views)."""
    subview = st.pills(
        "Gesamtstats Ansicht",
        options=["Doppelfelder gesamt", "Checkouts (>100 / >160)", "Tour-Trends & Leg-Laengen"],
        default="Doppelfelder gesamt",
        required=True,
        label_visibility="collapsed",
        key="gs_subview_pill",
    )

    if subview == "Doppelfelder gesamt":
        _render_doubles_subview(ctx)
    elif subview.startswith("Checkouts"):
        _render_checkouts_subview(ctx)
    else:
        _render_tour_trends_subview(ctx)
