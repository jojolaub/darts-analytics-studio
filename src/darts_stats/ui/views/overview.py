"""Ebene 1: Hauptuebersichtsseite (Zero-Scroll Command Center & Bento-Grid)."""

from __future__ import annotations

import html

import plotly.express as px
import polars as pl
import streamlit as st

from darts_stats.db import query_pl
from darts_stats.ingestion.wm_2027_scraper import fetch_and_cache_wm_2027
from darts_stats.metrics.champion_dna import champion_dna_analysis
from darts_stats.metrics.opponent_effect import opponent_over_underperformance
from darts_stats.metrics.punish_missed_double import punish_after_opponent_missed_double
from darts_stats.metrics.wm_live_engine import compute_wm_session_scores
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_hero_kpi, style_fig


def _jump_to_cb(section_name: str, subview_key: str | None = None, subview_val: str | None = None) -> None:
    """On-Click-Callback: laeuft VOR Widget-Instanziierung, vermeidet StreamlitWidgetAlreadyInstantiatedError."""
    st.session_state["nav_workspace"] = section_name
    if subview_key and subview_val:
        st.session_state[subview_key] = subview_val


def render_overview(ctx: DashboardContext) -> None:
    """Rendert die kompakte Hauptuebersicht — alle wichtigen KPIs & Ebenen auf einem Bildschirm."""
    # Daten fuer die 5 Hero-KPIs & 3 Bento-Karten (leichtgewichtig & schnell)
    wm_data = fetch_and_cache_wm_2027(force_refresh=False)
    df_avg_lkp = query_pl(
        ctx.con,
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

    df_dna = champion_dna_analysis(
        ctx.con,
        seasons=[2025, 2026],
        max_world_rank=ctx.max_display_rank or 40,
        min_matches=ctx.min_matches,
        min_est_avg=ctx.min_avg,
    )
    if ctx.selected_players:
        df_dna = df_dna.filter(pl.col("name").is_in(ctx.selected_players))

    df_opp = ctx.filter_players(
        opponent_over_underperformance(
            ctx.con,
            min_matches=ctx.min_matches,
            tournament_scope=ctx.tournament_scope,
            max_opp_rank=ctx.max_opp_rank,
        )
    )
    df_punish = ctx.filter_players(
        punish_after_opponent_missed_double(
            ctx.con,
            min_punish_double_visits=max(3, ctx.min_matches),
            tournament_scope=ctx.tournament_scope,
            max_opp_rank=ctx.max_opp_rank,
            min_matches=ctx.min_matches,
        )
    )

    # -------------------------------------------------------------------------
    # REIHE 1: 5 HERO KPI KARTEN (ALLE KERN-SIGNALWERTE AUF EINEN BLICK)
    # -------------------------------------------------------------------------
    k1, k2, k3, k4, k5 = st.columns(5, gap="small")
    with k1:
        live_m = wm_data.get("live_match") or {}
        p1_live = live_m.get("player1_name") or live_m.get("player1")
        p2_live = live_m.get("player2_name") or live_m.get("player2")
        if p1_live and p2_live:
            render_hero_kpi(
                "WM 2027 • Live / Naechstes",
                f"{p1_live} vs. {p2_live}",
                f"{live_m.get('round', 'WM 2027')} • {len(df_wm_matches)} Spiele geladen",
                accent="#10B981",
            )
        else:
            render_hero_kpi("WM 2027 • Spiele", f"{len(df_wm_matches)} Partien", f"{len(df_wm_sess)} Sessions", accent="#10B981")

    with k2:
        if len(df_wm_sess) > 0:
            s0 = df_wm_sess.row(0, named=True)
            render_hero_kpi(
                "WM 2027 • Top-Session",
                f"{s0['session_score']:.1f} / 100",
                s0["session_name"],
                accent="#38BDF8",
            )
        else:
            render_hero_kpi("WM 2027 • Top-Session", "—", "Keine Daten", accent="#38BDF8")

    with k3:
        if len(df_dna) > 0:
            d0 = df_dna.row(0, named=True)
            render_hero_kpi(
                "Champion-DNA #1 (PDC)",
                f"{d0['champion_dna_score']:.1f} / 100",
                f"#{d0['world_rank']} {d0['name']} • {d0['player_archetype']}",
                accent="#60A5FA",
            )
        else:
            render_hero_kpi("Champion-DNA #1", "—", "Filter lockern", accent="#60A5FA")

    with k4:
        if len(df_opp) > 0:
            o0 = df_opp.row(0, named=True)
            render_hero_kpi(
                "Gegner-Avg-Druck #1",
                f"{o0['avg_delta_pts']:+.2f} Pkt",
                f"{o0['player_name']} (Quotient {o0['over_under_quotient']:.3f})",
                accent="#818CF8",
            )
        else:
            render_hero_kpi("Gegner-Avg-Druck", "—", "Filter lockern", accent="#818CF8")

    with k5:
        if len(df_punish) > 0:
            p0 = df_punish.row(0, named=True)
            render_hero_kpi(
                "Top Punish Score",
                f"{p0['punish_score']:.1f} / 100",
                f"{p0['player_name']} ({p0['punish_xco_delta_pp']:+.1f} pp xCO)",
                accent="#34D399",
            )
        else:
            render_hero_kpi("Top Punish Score", "—", "Filter lockern", accent="#34D399")

    # -------------------------------------------------------------------------
    # REIHE 2: 3-SPALTEN BENTO COCKPIT (ZERO-SCROLL VOLLANSICHT)
    # -------------------------------------------------------------------------
    b_left, b_mid, b_right = st.columns([1.22, 1.18, 1.05], gap="medium")

    # --- BENTO 1: WM 2027 TOP-MATCHES & TOP-SESSIONS ---
    with b_left, st.container(border=True):
        h1, h2 = st.columns([3.0, 1.3], vertical_alignment="center")
        with h1:
            st.markdown(
                '<div class="panel-kicker">2027 PDC World Championship</div>'
                '<div class="panel-title">WM 2027 Highlights & Sessions</div>',
                unsafe_allow_html=True,
            )
        with h2:
            st.button(
                "WM Studio ->",
                key="ov_btn_wm",
                width="stretch",
                type="primary",
                on_click=_jump_to_cb,
                args=("WM 2027",),
            )

        wm_quick_tab = st.pills(
            "WM Schnellansicht",
            options=["Top-Matches", "Top-Sessions", "Letzte Spiele"],
            default="Top-Matches",
            required=True,
            label_visibility="collapsed",
            key="ov_wm_pill",
        )
        if wm_quick_tab == "Top-Matches":
            df_ov_m = (
                df_wm_matches.sort("match_score", descending=True)
                .head(8)
                .with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("match_score").alias("Score"),
                        pl.col("match_label").alias("Match (Saetze)"),
                        pl.col("total_legs").alias("Legs"),
                        pl.col("round").alias("Runde"),
                    ]
                )
            )
            st.dataframe(df_ov_m.to_pandas(), width="stretch", hide_index=True, height=318)
        elif wm_quick_tab == "Top-Sessions":
            df_ov_s = (
                df_wm_sess.head(8)
                .with_row_index("#", offset=1)
                .select(
                    [
                        "#",
                        pl.col("session_score").alias("Score"),
                        pl.col("session_name").alias("Session"),
                        pl.col("matches_count").alias("Sp."),
                    ]
                )
            )
            st.dataframe(df_ov_s.to_pandas(), width="stretch", hide_index=True, height=318)
        else:
            df_ov_rec = (
                df_wm_matches.sort(["date", "match_id"], descending=[True, True])
                .head(8)
                .select(
                    [
                        pl.col("date").alias("Datum"),
                        pl.col("match_score").alias("Score"),
                        pl.col("match_label").alias("Match"),
                        pl.col("set_scores_str").alias("Satz-Legs"),
                    ]
                )
            )
            st.dataframe(df_ov_rec.to_pandas(), width="stretch", hide_index=True, height=318)

    # --- BENTO 2: CHAMPION-DNA & MATCH RATING KOMPAKT-VISUAL ---
    with b_mid, st.container(border=True):
        m1, m2 = st.columns([3.0, 1.3], vertical_alignment="center")
        with m1:
            st.markdown(
                '<div class="panel-kicker">Echte PDC-Daten & Stufe 2</div>'
                '<div class="panel-title">Spieler-Elite im Vergleich</div>',
                unsafe_allow_html=True,
            )
        with m2:
            st.button(
                "Spieler-DNA ->",
                key="ov_btn_dna",
                width="stretch",
                on_click=_jump_to_cb,
                args=("Spieler-DNA",),
            )

        viz_pick = st.pills(
            "Elite Visual",
            options=["Champion-DNA", "Match Rating v1", "Gegner-Druck"],
            default="Champion-DNA",
            required=True,
            label_visibility="collapsed",
            key="ov_viz_pill",
        )
        if viz_pick == "Champion-DNA" and len(df_dna) > 0:
            fig_ov = px.bar(
                df_dna.head(10).to_pandas(),
                x="champion_dna_score",
                y="name",
                orientation="h",
                color="player_archetype",
                color_discrete_map={
                    "Elite-Champion": "#38BDF8",
                    "Stage-Spezialist": "#10B981",
                    "Tour-Contender": "#64748B",
                    "Floor-Dominator (TV-Drop)": "#F43F5E",
                },
                text="champion_dna_score",
                labels={"champion_dna_score": "Champion-DNA (0–100)", "name": "", "player_archetype": ""},
            )
            fig_ov.update_layout(yaxis={"categoryorder": "total ascending"}, showlegend=False)
            st.plotly_chart(style_fig(fig_ov, height=318), width="stretch")
        elif viz_pick == "Match Rating v1" and len(ctx.df_rating) > 0:
            fig_ov = px.bar(
                ctx.df_rating.head(10).to_pandas(),
                x="match_rating_v1",
                y="player_name",
                orientation="h",
                color="match_rating_v1",
                color_continuous_scale=[[0, "#1E3A8A"], [1, "#38BDF8"]],
                text="match_rating_v1",
                labels={"match_rating_v1": "Match Rating v1", "player_name": ""},
            )
            fig_ov.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig_ov, height=318), width="stretch")
        elif len(df_opp) > 0:
            fig_ov = px.bar(
                df_opp.sort("avg_delta_pts").head(10).to_pandas(),
                x="avg_delta_pts",
                y="player_name",
                orientation="h",
                color="avg_delta_pts",
                color_continuous_scale=[[0, "#10B981"], [0.5, "#334155"], [1, "#F43F5E"]],
                color_continuous_midpoint=0.0,
                text="avg_delta_pts",
                labels={"avg_delta_pts": "Gegner-Avg-Abweichung (Pkt)", "player_name": ""},
            )
            fig_ov.add_vline(x=0, line_dash="dash", line_color="#64748B")
            fig_ov.update_layout(yaxis={"categoryorder": "total descending"}, coloraxis_showscale=False)
            st.plotly_chart(style_fig(fig_ov, height=318), width="stretch")
        else:
            st.info("Filter etwas lockern fuer Spieler-Vergleich.")

    # --- BENTO 3: EBENEN-NAVIGATOR (DIREKTZUGRIFF IN ALLE KATEGORIEN) ---
    with b_right, st.container(border=True):
        c_n1, c_n2 = st.columns([3.0, 1.1], vertical_alignment="center")
        with c_n1:
            st.markdown(
                '<div class="panel-kicker">Analyse-Ebenen</div>'
                '<div class="panel-title">Direkteinstieg nach Kategorie</div>',
                unsafe_allow_html=True,
            )
        with c_n2, st.popover("Explain", width="stretch"):
            st.markdown(
                """
                **Berechnung der 5 Hero-KPIs auf der Startseite:**
                - **WM 2027 • Live / Naechstes:** Automatisch erkannte naechste/laufende Partie aus den echten `dartn.de`-Sessions.
                - **WM 2027 • Top-Session:** Hoechster **Session Score** = arithmetischer Durchschnitt aller Satzmodus-Match-Scores einer WM-Session.
                - **Champion-DNA #1 (PDC):** 5-Saeulen-Index (`0–100`) aus Top-10-Siegquote (`25 %`), TV Hold+Break (`25 %`), 12-Darter-Ceiling (`20 %`), TV Coin-Flip-Clutch (`15 %`) & Match-Timing (`15 %`).
                - **Gegner-Avg-Druck #1:** `Gegner-Avg gegen Spieler A minus Gegner-Jahres-Avg` (ohne Selbst-Leakage; negativ = Gegner spielt schwaecher als normal).
                - **Top Punish Score:** `50 + 2.5 * xCO-Delta` (`0–100`) — Checkout-Ueberperformance direkt nach einem vergebenen Gegner-Doppel gegenueber dem echten PDC-Erwartungswert (`open_checkout_by_score`).
                """
            )
        categories = [
            (
                "WM 2027",
                "#10B981",
                "WM 2027 Live & Sessions",
                f"{len(df_wm_matches)} echte Spiele, {len(df_wm_sess)} Sessions, Satzmodus-Kurve & Live-Feed.",
            ),
            (
                "Gesamtstats",
                "#F59E0B",
                "Tour-Gesamtstats (Doppel & Checkouts)",
                "Beste Doppelfelder, Checkouts (>100 / >160), Turnier-Serien & Leg-Laengen.",
            ),
            (
                "Big-Game",
                "#EC4899",
                "Big-Game & Point-in-Time Upsets",
                "Preisgeld-Score, Giant-Slayer vs. Banana-Skin, WM-Faktor & PIT-Match-Log.",
            ),
            (
                "Match-Ranking",
                "#38BDF8",
                "Match-Ranking (MEQS 0–100)",
                "5-Saeulen-Score, Leg-Spannungskurven, Matchdarts, Archetypen & TV-Rechner.",
            ),
            (
                "Spieler-DNA",
                "#60A5FA",
                "Champion-DNA & Match Rating",
                "Nijman-Paradoxon (Floor vs. TV), 12-Darter Ceiling, Top-10-Bilanz & Rating v1.",
            ),
            (
                "Gegner & Druck",
                "#818CF8",
                "Gegner-Impact, Druck & Punish",
                "Over-/Underperformance, Level-Scaling, Pressure-Swing, Transition & Tilt.",
            ),
            (
                "PDC Open Data",
                "#34D399",
                "100 % Echte PDC Open Data",
                "Hold- vs. Break-Dominanz, Deciding-Leg-Clutch, Doppel-Profile & Checkout-Kurve.",
            ),
        ]
        for nav_target, accent, title, desc in categories:
            c_info, c_go = st.columns([3.4, 0.9], vertical_alignment="center")
            with c_info:
                st.markdown(
                    f'<div class="cat-card" style="--cat-accent:{accent};">'
                    f'<div class="cat-card-title">{html.escape(title)}</div>'
                    f'<div class="cat-card-desc">{html.escape(desc)}</div>'
                    f"</div>",
                    unsafe_allow_html=True,
                )
            with c_go:
                st.button(
                    "Oeffnen",
                    key=f"ov_go_{nav_target}",
                    width="stretch",
                    on_click=_jump_to_cb,
                    args=(nav_target,),
                )
