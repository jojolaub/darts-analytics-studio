"""Ebene 2: Big-Game & Point-in-Time Upset Intelligence (100 % echte PDC-TV-Daten 2015-2026)."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from darts_stats.metrics.big_game_intelligence import (
    big_game_player_scores,
    player_pit_match_extremes,
)
from darts_stats.ui.context import DashboardContext
from darts_stats.ui.theme import render_hero_kpi, render_subview_header, style_fig

BG_ARCHETYPE_COLORS = {
    "Unstoppable Elite": "#38BDF8",
    "Giant-Slayer / Big-Game-Jaeger": "#10B981",
    "Flat-Track Bully": "#F59E0B",
    "Upset-Anfaellig": "#F43F5E",
}


def render_big_game(ctx: DashboardContext) -> None:
    """Rendert Point-in-Time Big-Game-Score, Giant-Slayer vs. Banana-Skin & Spieler-Duell-Log."""
    c_sub, c_flt = st.columns([4.7, 1.3], vertical_alignment="center")
    with c_sub:
        subview = st.pills(
            "Big-Game Ansicht",
            options=["Big-Game Score (BGPS)", "Giant-Slayer vs. Banana-Skin", "Spieler-Duell & Upset-Log"],
            default="Big-Game Score (BGPS)",
            required=True,
            label_visibility="collapsed",
            key="bg_subview_pill",
        )

    era_map = {
        "2015–2026 (All-Time TV)": (2015, 2026),
        "2020–2026 (7 Jahre)": (2020, 2026),
        "2022–2026 (Modern Era)": (2022, 2026),
        "2024–2026 (Aktuell)": (2024, 2026),
    }
    series_map = {
        "Alle TV-Turniere (Preisgeld-gewichtet)": "all",
        "Nur Mega-Majors (WM, Matchplay, PL, GS, WGP)": "mega_majors",
        "Nur Ranked Majors (Order of Merit)": "ranked_majors",
        "Nur World Championship (Ally Pally)": "wm",
    }

    with c_flt, st.popover("Zeitraum / Turnier", width="stretch"):
        era_lbl = st.selectbox("Zeitraum:", options=list(era_map.keys()), index=0, key="bg_era")
        ser_lbl = st.selectbox("Turnier-Filter:", options=list(series_map.keys()), index=0, key="bg_ser")
        rank_opts = {"Alle Spieler": None, "Aktuelle Top 16": 16, "Aktuelle Top 32": 32, "Aktuelle Top 64": 64}
        cur_rk_lbl = st.selectbox("Spieler-Fokus (akt. OoM):", options=list(rank_opts.keys()), index=2, key="bg_cur_rk")
        min_tv_m = st.slider("Min. TV-Spiele:", 5, 60, 20 if ser_lbl.startswith("Alle") else 8, 1, key="bg_min_m")
        show_names = st.checkbox("Spielernamen im Quadranten", value=True, key="bg_names")

    start_yr, end_yr = era_map[era_lbl]
    ser_code = series_map[ser_lbl]
    df_bg = big_game_player_scores(
        ctx.con,
        start_year=start_yr,
        end_year=end_yr,
        series_filter=ser_code,
        min_matches=int(min_tv_m),
        max_current_rank=rank_opts[cur_rk_lbl],
    )
    if ctx.selected_players and len(df_bg) > 0:
        df_bg = df_bg.filter(pl.col("name").is_in(ctx.selected_players))

    if len(df_bg) == 0:
        st.info("Keine Spieler fuer diese Zeitraum-/Filterkombination gefunden (Min. TV-Spiele etwas senken).")
        return

    # =========================================================================
    # SUBVIEW 1: BIG-GAME PERFORMANCE SCORE (BGPS 0-100) + 4-SAEULEN RADAR
    # =========================================================================
    if subview == "Big-Game Score (BGPS)":
        render_subview_header(
            f"100 % Echte PDC-TV-Daten • Point-in-Time Weltrangliste (ASOF JOIN) • {era_lbl}",
            "Big-Game Performance Score (BGPS 0–100): Preisgeld- & Gegner-gewichtete Weltklasse",
            "Jedes Match wird mit der exakt damaligen Weltranglisten-Position beider Spieler am Spieltag und dem Turnier-Preisgeld gewichtet.",
            r"""
            **Methodik (Point-in-Time ohne End-of-Season-Leakage):**
            Fuer jedes der **8.841 echten TV-Matches (2015–2026)** wird per `ASOF LEFT JOIN` auf alle **384 historischen Monats-Weltranglisten**
            die exakt damalige Position beider Spieler am Spieltag ermittelt ($t_{\text{rank}} \le t_{\text{match}}$).

            **Stakes-Gewicht pro Spiel $i$:**
            $$W_i = w_{\text{prize}}(\text{series}_i) \cdot \max\!\left(0{,}50,\; 2{,}05 - 0{,}32 \cdot \ln(\text{opp\_pit\_rank}_i)\right)$$

            **Gewichtete Siegquote & Empirical-Bayes Stakes-Alpha ($y_i \in \{0,1\}$, $\hat{p}_i = \text{Pre-Match WinProb}$):**
            $$\text{Win}_{\text{gew}} = 100 \cdot \frac{\sum_{i=1}^{N} W_i \cdot y_i}{\sum_{i=1}^{N} W_i}, \qquad \alpha_{\text{EB}} = 100 \cdot \frac{N}{N + 12} \cdot \frac{\sum_{i=1}^{N} W_i \cdot (y_i - \hat{p}_i)}{\sum_{i=1}^{N} W_i}$$

            **Vollstaendige BGPS-Gesamtformel (0–100):**
            $$\text{BGPS} = 0{,}35 \cdot S_{\text{win}} + 0{,}30 \cdot S_{\alpha} + 0{,}20 \cdot S_{\text{heavy}} + 0{,}15 \cdot S_{\text{anti}}$$

            *Hinweis zu Balkenfarbe vs. Score:* Die **Laenge** ist der 4-Saeulen-`BGPS`; die **Farbe (Archetyp)** kommt aus dem 2D-Quadranten (`WoE vs. PIT Top 16` & `Siegquote vs. Unterklassige`).
            """,
        )

        # 4 Hero-KPIs
        top_bg = df_bg.row(0, named=True)
        wm_cands = df_bg.filter(pl.col("wm_matches") >= 8).sort("ally_pally_boost_pp", descending=True)
        top_wm = wm_cands.row(0, named=True) if len(wm_cands) > 0 else top_bg
        grad_cands = df_bg.filter(pl.col("tv_matches") >= 25).sort("stakes_gradient_pp", descending=True)
        top_grad = grad_cands.row(0, named=True) if len(grad_cands) > 0 else top_bg
        anti_cands = df_bg.filter(pl.col("n_vs_lower_opp") >= 10).sort("win_vs_lower_opp_pct", descending=True)
        top_anti = anti_cands.row(0, named=True) if len(anti_cands) > 0 else top_bg

        k1, k2, k3, k4 = st.columns(4, gap="small")
        with k1:
            render_hero_kpi(
                "Big-Game Score #1",
                f"{top_bg['big_game_score']:.1f} / 100",
                f"{top_bg['name']} • {top_bg['big_game_archetype']}",
                accent="#38BDF8",
            )
        with k2:
            render_hero_kpi(
                "Ally-Pally-Boost #1 (WM)",
                f"{top_wm['ally_pally_boost_pp']:+.1f} pp",
                f"{top_wm['name']} (WM WoE: {top_wm['wm_woe_pp']:+.1f} pp • {top_wm['wm_matches']} Sp.)",
                accent="#10B981",
            )
        with k3:
            render_hero_kpi(
                "Preisgeld-Elastizitaet #1",
                f"{top_grad['stakes_gradient_pp']:+.1f} pp",
                f"{top_grad['name']} (Mega-Majors vs. kl. TV)",
                accent="#60A5FA",
            )
        with k4:
            render_hero_kpi(
                "Beste Anti-Banana-Skin",
                f"{top_anti['win_vs_lower_opp_pct']:.1f} %",
                f"{top_anti['name']} vs. Unterklassige ({top_anti['n_vs_lower_opp']} Sp.)",
                accent="#F59E0B",
            )

        c_l, c_r = st.columns([1.2, 1.0], gap="medium")
        with c_l:
            fig_bg = px.bar(
                df_bg.head(18).to_pandas(),
                x="big_game_score",
                y="name",
                orientation="h",
                color="big_game_archetype",
                color_discrete_map=BG_ARCHETYPE_COLORS,
                text="big_game_score",
                title="Top 18 Big-Game Performance Score (BGPS 0–100)",
                labels={"big_game_score": "BGPS (0–100)", "name": "", "big_game_archetype": "Archetyp"},
                hover_data=[
                    "tv_matches",
                    "weighted_win_pct",
                    "stakes_woe_eb_pp",
                    "win_vs_pit_top16_pct",
                    "win_vs_lower_opp_pct",
                    "wm_woe_pp",
                ],
            )
            fig_bg.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(style_fig(fig_bg, height=ctx.chart_h), width="stretch")

        with c_r:
            avail = df_bg["name"].to_list()
            defaults = [p for p in ["Gary Anderson", "Gerwyn Price", "Luke Littler", "Luke Humphries"] if p in avail] or avail[:4]
            picked = st.multiselect(
                "Direktvergleich im 4-Saeulen Big-Game-Radar (max. 5):",
                options=avail,
                default=defaults,
                max_selections=5,
                key="bg_radar_cmp",
            )
            if picked:
                cats = ["Gew. Siegquote", "Stakes-Alpha (WoE)", "Heavyweight (Top 16)", "Anti-Banana-Skin"]
                pal = ["#10B981", "#F43F5E", "#38BDF8", "#A78BFA", "#F59E0B"]
                fig_rad = go.Figure()
                for idx, pname in enumerate(picked):
                    r = df_bg.filter(pl.col("name") == pname).row(0, named=True)
                    vals = [
                        r["pillar_weighted_win"],
                        r["pillar_stakes_alpha"],
                        r["pillar_heavyweight"],
                        r["pillar_anti_banana"],
                    ]
                    fig_rad.add_trace(
                        go.Scatterpolar(
                            r=vals + [vals[0]],
                            theta=cats + [cats[0]],
                            fill="toself",
                            line={"color": pal[idx % len(pal)], "width": 2.2},
                            name=f"{pname} ({r['big_game_score']:.1f})",
                        )
                    )
                fig_rad.update_layout(
                    title="4-Saeulen Big-Game-Profil (Point-in-Time)",
                    polar={
                        "bgcolor": "rgba(6, 10, 21, 0.72)",
                        "radialaxis": {"visible": True, "range": [0, 100], "gridcolor": "rgba(96, 165, 250, 0.16)"},
                        "angularaxis": {"gridcolor": "rgba(96, 165, 250, 0.16)"},
                    },
                )
                st.plotly_chart(style_fig(fig_rad, height=ctx.chart_h - 48), width="stretch")

    # =========================================================================
    # SUBVIEW 2: GIANT-SLAYER VS. BANANA-SKIN + WM-FAKTOR / STAKES-GRADIENT
    # =========================================================================
    elif subview == "Giant-Slayer vs. Banana-Skin":
        render_subview_header(
            f"Point-in-Time Upset-Analyse • {era_lbl}",
            "Giant-Slayer vs. Banana-Skin Matrix & Ally-Pally-Faktor (WM)",
            "Links: Wer schlaegt Top-16-Gegner (Y) und stolpert nie gegen Unterklassige (X)? Rechts: WM-Elevation oder Preisgeld-Elastizitaet.",
            r"""
            **Mathematische Definitionen:**
            - **Anti-Banana-Skin (X):** $\text{Win}_{\text{lower}} = \frac{100}{|L|} \sum_{i \in L} y_i$ ueber alle Spiele $L$ mit $\text{opp\_pit\_rank}_i \ge \text{pit\_rank}_i + 15$ und $\text{opp\_pit\_rank}_i > 16$.
            - **Heavyweight-Alpha (Y):** $\text{WoE}_{\text{Top16}} = \frac{100}{|T|} \sum_{i \in T} (y_i - \hat{p}_i)$ ueber alle Spiele $T$ gegen Point-in-Time Top 16.
            - **Ally-Pally-Boost & Stakes-Gradient:**
            $$\Delta_{\text{WM}} = \text{WoE}_{\text{WM}} - \text{WoE}_{\text{Rest-TV}}, \qquad \Delta_{\text{Stakes}} = \text{WoE}_{w_{\text{prize}} \ge 1{,}50} - \text{WoE}_{w_{\text{prize}} < 1{,}50}$$
            - **Banana-Skin-Schock (Favorit $\hat{p}_i \ge 0{,}65$):**
            $$\text{Shock} = 100 \cdot \frac{\sum_{i \in F} \hat{p}_i \cdot (1 - y_i)}{\sum_{i \in F} \hat{p}_i}$$
            """,
        )

        c_l, c_r = st.columns([1.12, 1.05], gap="medium")
        with c_l:
            df_q = df_bg.filter(
                pl.col("win_vs_lower_opp_pct").is_not_null() & pl.col("woe_vs_pit_top16_pp").is_not_null()
            )
            if len(df_q) > 0:
                fig_q = px.scatter(
                    df_q.to_pandas(),
                    x="win_vs_lower_opp_pct",
                    y="woe_vs_pit_top16_pp",
                    size="tv_matches",
                    color="big_game_archetype",
                    color_discrete_map=BG_ARCHETYPE_COLORS,
                    text="name" if show_names else None,
                    hover_name="name",
                    title="Anti-Banana-Skin (X) vs. Heavyweight-Alpha gegen PIT Top 16 (Y)",
                    labels={
                        "win_vs_lower_opp_pct": "Siegquote vs. Unterklassige >=15 Pl. dahinter (%)",
                        "woe_vs_pit_top16_pp": "WoE vs. Point-in-Time Top 16 (pp)",
                        "big_game_archetype": "Archetyp",
                    },
                    hover_data=["tv_matches", "win_vs_pit_top16_pct", "banana_skin_shock_pct", "wm_woe_pp", "big_game_score"],
                )
                if show_names:
                    fig_q.update_traces(textposition="top center", textfont={"size": 10, "color": "#E2E8F0"})
                fig_q.add_vline(x=75.0, line_dash="dash", line_color="#475569")
                fig_q.add_hline(y=0.0, line_dash="dash", line_color="#475569")
                st.plotly_chart(style_fig(fig_q, height=ctx.chart_h_tall), width="stretch")

        with c_r:
            r_mode = st.pills(
                "Rechte Analyse",
                options=["WM-Faktor (Ally Pally WoE)", "Stakes-Gradient (Preisgeld)", "Banana-Skin-Schock (%)"],
                default="WM-Faktor (Ally Pally WoE)",
                required=True,
                label_visibility="collapsed",
                key="bg_right_mode",
            )
            if r_mode.startswith("WM-Faktor"):
                df_wm = df_bg.filter(pl.col("wm_matches") >= 6).sort("wm_woe_pp", descending=True).head(18)
                fig_r = px.bar(
                    df_wm.to_pandas(),
                    x="wm_woe_pp",
                    y="name",
                    orientation="h",
                    color="ally_pally_boost_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#10B981"]],
                    color_continuous_midpoint=0.0,
                    text="wm_woe_pp",
                    title="World Championship Wins Over Expected (pp) • Farbe = Boost vs. Rest-TV",
                    labels={"wm_woe_pp": "WM WoE (pp)", "name": "", "ally_pally_boost_pp": "WM-Boost"},
                    hover_data=["wm_matches", "wm_win_pct", "wm_wins_per_edition", "non_wm_woe_pp"],
                )
                fig_r.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_r.update_layout(yaxis={"categoryorder": "total ascending"})
            elif r_mode.startswith("Stakes"):
                df_st = df_bg.filter(pl.col("tv_matches") >= 20).sort("stakes_gradient_pp", descending=True).head(18)
                fig_r = px.bar(
                    df_st.to_pandas(),
                    x="stakes_gradient_pp",
                    y="name",
                    orientation="h",
                    color="stakes_gradient_pp",
                    color_continuous_scale=[[0, "#F43F5E"], [0.5, "#334155"], [1, "#38BDF8"]],
                    color_continuous_midpoint=0.0,
                    text="stakes_gradient_pp",
                    title="Preisgeld-Elastizitaet: Mega-Majors WoE minus kl. TV-Events (pp)",
                    labels={"stakes_gradient_pp": "Stakes-Gradient (pp)", "name": ""},
                    hover_data=["mega_stakes_woe_pp", "small_tv_woe_pp", "big_game_score"],
                )
                fig_r.add_vline(x=0, line_dash="dash", line_color="#64748B")
                fig_r.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)
            else:
                df_bs = df_bg.filter(pl.col("n_as_clear_fav") >= 8).sort("banana_skin_shock_pct", descending=True).head(18)
                fig_r = px.bar(
                    df_bs.to_pandas(),
                    x="banana_skin_shock_pct",
                    y="name",
                    orientation="h",
                    color="banana_skin_shock_pct",
                    color_continuous_scale=[[0, "#10B981"], [0.5, "#F59E0B"], [1, "#F43F5E"]],
                    text="banana_skin_shock_pct",
                    title="Banana-Skin-Schock: Gewichtete Verlustquote als >=65%-Favorit (%)",
                    labels={"banana_skin_shock_pct": "Favoriten-Upset-Schock (%)", "name": ""},
                    hover_data=["n_as_clear_fav", "win_vs_lower_opp_pct", "big_game_score"],
                )
                fig_r.update_layout(yaxis={"categoryorder": "total ascending"}, coloraxis_showscale=False)

            st.plotly_chart(style_fig(fig_r, height=ctx.chart_h_tall - 38), width="stretch")

    # =========================================================================
    # SUBVIEW 3: SPIELER-DUELL (Z. B. ANDERSON VS. PRICE) & POINT-IN-TIME UPSET-LOG
    # =========================================================================
    else:
        render_subview_header(
            f"Point-in-Time Beweis-Log • {era_lbl}",
            "Direktvergleich & Historische Point-in-Time Scalps / Banana-Skin-Upsets",
            "Vergleiche zwei Spieler direkt (z. B. Gary Anderson vs. Gerwyn Price) und pruefe jedes einzelne Match mit damaliger Weltrangliste.",
            r"""
            **Point-in-Time Extremwert-Formeln ($w_{\text{prize}}$ = Turnier-Preisgeldgewicht):**
            $$\text{Scalp-Value}_i = (100 - 100 \cdot \hat{p}_i) \cdot w_{\text{prize}}(\text{series}_i) \quad (\text{bei } y_i = 1)$$
            $$\text{Shock-Value}_i = (100 \cdot \hat{p}_i) \cdot w_{\text{prize}}(\text{series}_i) \quad (\text{bei } y_i = 0)$$
            - **Eig. # & Geg. #:** Exakte Order-of-Merit-Positionen am Tag des Spiels ($t_{\text{rank}} \le t_{\text{match}}$).
            """,
        )

        avail_names = sorted(df_bg["name"].to_list())
        idx_a = avail_names.index("Gary Anderson") if "Gary Anderson" in avail_names else 0
        idx_b = avail_names.index("Gerwyn Price") if "Gerwyn Price" in avail_names else min(1, len(avail_names) - 1)

        c_p1, c_p2, c_focus = st.columns([1.2, 1.2, 1.3])
        with c_p1:
            player_a = st.selectbox("Spieler A:", options=avail_names, index=idx_a, key="bg_duel_a")
        with c_p2:
            player_b = st.selectbox("Spieler B:", options=avail_names, index=idx_b, key="bg_duel_b")
        with c_focus:
            log_target = st.radio(
                "Match-Log anzeigen fuer:",
                options=[player_a, player_b],
                horizontal=True,
                key="bg_log_target",
            )

        # Kompakte Vergleichstabelle Spieler A vs. Spieler B
        df_cmp = df_bg.filter(pl.col("name").is_in([player_a, player_b])).select(
            [
                pl.col("name").alias("Spieler"),
                pl.col("big_game_score").alias("BGPS"),
                pl.col("big_game_archetype").alias("Archetyp"),
                pl.col("tv_matches").alias("TV-Sp."),
                pl.col("wm_woe_pp").alias("WM WoE (pp)"),
                pl.col("wm_wins_per_edition").alias("WM Siege/Jahr"),
                pl.col("win_vs_pit_top16_pct").alias("Vs PIT Top 16 (%)"),
                pl.col("win_vs_lower_opp_pct").alias("Vs Unterkl. (%)"),
                pl.col("banana_skin_shock_pct").alias("Upset-Schock (%)"),
                pl.col("stakes_gradient_pp").alias("Stakes-Grad. (pp)"),
            ]
        )
        st.dataframe(df_cmp.to_pandas(), width="stretch", hide_index=True, height=112)

        df_scalps, df_bananas = player_pit_match_extremes(
            ctx.con,
            player_name=log_target,
            start_year=start_yr,
            end_year=end_yr,
            series_filter=ser_code,
            limit=10,
        )

        c_sc, c_bn = st.columns(2, gap="medium")
        with c_sc, st.container(border=True):
            st.markdown(
                f'<div class="panel-kicker">Schwerste Point-in-Time Siege</div>'
                f'<div class="panel-title">Top 10 Scalps: {log_target}</div>',
                unsafe_allow_html=True,
            )
            if len(df_scalps) > 0:
                st.dataframe(
                    df_scalps.select(
                        [
                            pl.col("match_date").alias("Datum"),
                            pl.col("tournament").alias("Turnier"),
                            pl.col("own_pit_rank").alias("Eig. #"),
                            pl.col("opponent").alias("Gegner"),
                            pl.col("opp_pit_rank").alias("Geg. #"),
                            pl.col("win_prob_pct").alias("WinProb %"),
                            pl.col("scalp_value").alias("Scalp"),
                        ]
                    ).to_pandas(),
                    width="stretch",
                    hide_index=True,
                    height=265,
                )
            else:
                st.info("Keine Siege in diesem Zeitraum.")

        with c_bn, st.container(border=True):
            st.markdown(
                f'<div class="panel-kicker">Bitterste Favoriten-Niederlagen</div>'
                f'<div class="panel-title">Top 10 Banana-Skins: {log_target}</div>',
                unsafe_allow_html=True,
            )
            if len(df_bananas) > 0:
                st.dataframe(
                    df_bananas.select(
                        [
                            pl.col("match_date").alias("Datum"),
                            pl.col("tournament").alias("Turnier"),
                            pl.col("own_pit_rank").alias("Eig. #"),
                            pl.col("opponent").alias("Gegner"),
                            pl.col("opp_pit_rank").alias("Geg. #"),
                            pl.col("win_prob_pct").alias("Fav. %"),
                            pl.col("shock_value").alias("Schock"),
                        ]
                    ).to_pandas(),
                    width="stretch",
                    hide_index=True,
                    height=265,
                )
            else:
                st.info("Keine Niederlagen in diesem Zeitraum.")
